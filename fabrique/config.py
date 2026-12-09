import math
import os

from dotenv import load_dotenv

load_dotenv()

SCRIPT_PROVIDER = os.environ.get("SCRIPT_PROVIDER", "anthropic")
VOICE_PROVIDER = os.environ.get("VOICE_PROVIDER", "google_tts")
IMAGE_PROVIDER = os.environ.get("IMAGE_PROVIDER", "fal")

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
GOOGLE_TTS_API_KEY = os.environ.get("GOOGLE_TTS_API_KEY")
FAL_KEY = os.environ.get("FAL_KEY")
# Fournisseur alternatif pour les 3 rôles (PLAN Phase 7) : une seule clé.
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")

VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
IMAGE_WIDTH = 576
IMAGE_HEIGHT = 1024
# Nombre d'étapes de génération pour Flux schnell (défaut fal.ai : 4, optimisé pour la
# vitesse plutôt que la fidélité au prompt). Un essai à la hausse, sans coût
# supplémentaire (facturation au mégapixel, pas aux étapes), pour voir si l'adhérence au
# prompt s'améliore face aux dérives constatées (objets hors sujet).
IMAGE_NUM_INFERENCE_STEPS = int(os.environ.get("IMAGE_NUM_INFERENCE_STEPS", "6"))
DUREE_VISEE_SECONDES = 30
DUREE_MIN_SECONDES = 15
DUREE_MAX_SECONDES = 60
# Français calibré sur deux productions réelles (voix fr-FR-Standard-A et -B) : 194 mots
# pour 64,752 s de voix mesurée, soit ~2,995 mots/s — remplace l'ancienne estimation de
# 2,5 mots/s qui sous-estimait systématiquement le débit réel de la voix off.
# Espagnol provisoire (PLAN Phase 3) : un essai réel a mesuré ~2,8 mots/s (débit plus
# lent que le français, cohérence formelle "usted" comprise) — à recalibrer dès qu'un
# essai réel espagnol fiable (script dans la plage) sera disponible.
MOTS_PAR_SECONDE_PAR_LANGUE: dict[str, float] = {
    "fr": 3.0,
    "es": 2.8,
}
MOTS_PAR_SECONDE = MOTS_PAR_SECONDE_PAR_LANGUE["fr"]  # rétrocompatibilité, usage français
SECONDES_PAR_PLAN = 4

# 40px par défaut (PLAN Phase 4) : la zone sous-titre reste proportionnée à 2 lignes de
# texte, sans grand vide en dessous — l'ancienne valeur (350) datait du bandeau posé sur
# l'image plein cadre, où une grande marge gardait le texte loin du bord de l'écran.
SOUS_TITRE_MARGE_BASSE_PX = int(os.environ.get("SOUS_TITRE_MARGE_BASSE_PX", "40"))
# Couleur pleine (PLAN Phase 4) : les zones image et sous-titre ne se chevauchant plus,
# une opacité n'a plus de sens (rien en dessous à travers quoi voir) — remplace
# l'ancienne SOUS_TITRE_OPACITE_BANDEAU. Sombre mais pas un noir pur, par défaut.
SOUS_TITRE_COULEUR_BANDEAU = os.environ.get("SOUS_TITRE_COULEUR_BANDEAU", "#1A1F2B")
# Fond autour de l'image réduite dans sa zone (PLAN Phase 4), utilisé seulement quand
# l'image n'a pas de couleur dominante simple (voir fabrique.video._couleur_fond_image) —
# jamais un noir brut, par choix explicite.
IMAGE_FOND_COULEUR_SECOURS = os.environ.get("IMAGE_FOND_COULEUR_SECOURS", "#2E2E2E")


def couleur_rgb_depuis_hex(valeur: str) -> tuple[int, int, int]:
    valeur = valeur.lstrip("#")
    return tuple(int(valeur[i : i + 2], 16) for i in (0, 2, 4))

LANGUE_PAR_DEFAUT = "fr"
LANGUES_DISPONIBLES = ("fr", "es")

# Nom à afficher et consigne de registre (vouvoiement / usted), données au modèle de
# script pour chaque langue (PLAN Phase 3). Le débit de parole (MOTS_PAR_SECONDE) reste
# le même pour les deux langues : calibré sur des mesures réelles en français, repris
# provisoirement pour l'espagnol faute de mesure réelle équivalente — à recalibrer après
# un premier test réel en espagnol (même principe que la Phase 2, débit réel mesuré).
LANGUES = {
    "fr": {
        "nom": "français",
        "consigne_registre": "en vouvoiement (« vous »), de façon cohérente sur tout le script",
    },
    "es": {
        "nom": "espagnol d'Espagne (es-ES)",
        "consigne_registre": "en « usted », de forma coherente en todo el guion",
    },
}


def tolerance_duree_secondes(duree_visee: float) -> float:
    """± la plus grande valeur entre 5 secondes et 10 % de la durée visée (PLAN Phase 2)."""
    return max(5.0, duree_visee * 0.10)


def mots_par_seconde(langue: str = LANGUE_PAR_DEFAUT) -> float:
    """Débit de parole par langue — voir MOTS_PAR_SECONDE_PAR_LANGUE ci-dessus."""
    return MOTS_PAR_SECONDE_PAR_LANGUE[langue]


def budget_mots(duree_visee: float, langue: str = LANGUE_PAR_DEFAUT) -> int:
    """Budget de mots total pour le texte des plans, donné au modèle dès le premier essai,
    déduit du débit de parole de la langue demandée."""
    return round(duree_visee * mots_par_seconde(langue))


def nb_plans_max(duree_visee: float) -> int:
    """Plafond large de plans, utilisé pour dimensionner max_tokens (marge de sécurité) —
    pas la cible envoyée au modèle, voir nb_plans_cible ci-dessous."""
    return max(1, int(duree_visee // SECONDES_PAR_PLAN))


# Un plan précis (pas seulement un plafond) évite que le modèle ne reste sur son nombre
# de plans habituel (ex. 5) quelle que soit la durée demandée — observé en réel à 60s
# (5 plans, scripts trop courts malgré plusieurs tentatives de correction).
MOTS_MIN_PAR_PLAN = 20
MOTS_MAX_PAR_PLAN = 25


def nb_plans_pour_mots(nb_mots: int) -> int:
    """Nombre de plans précis déduit d'un nombre de mots total et de la taille de plan
    cible — factorisé pour être réutilisable avec un budget de mots autre que celui du
    débit générique (ex. débit réel mesuré pour une production donnée)."""
    moyenne_mots_par_plan = (MOTS_MIN_PAR_PLAN + MOTS_MAX_PAR_PLAN) / 2
    return max(1, round(nb_mots / moyenne_mots_par_plan))


def nb_plans_cible(duree_visee: float, langue: str = LANGUE_PAR_DEFAUT) -> int:
    """Nombre de plans précis déduit du budget de mots et d'une taille de plan cible
    (repère vérifié : 60s ≈ 180 mots, soit 8 plans de 20-25 mots, en français)."""
    return nb_plans_pour_mots(budget_mots(duree_visee, langue))


# Constantes du calcul de max_tokens (voir max_tokens_script ci-dessous). L'ajout des
# lignes VISUEL a doublé le contenu à produire par plan sans que max_tokens suive : un
# script de 60s (jusqu'à 15 plans) tronquait en pleine phrase avec l'ancien plafond fixe.
MOTS_VISUEL_PAR_PLAN = 15  # gabarit large pour "une phrase" de description visuelle
TOKENS_PAR_MOT = 1.5  # estimation haute pour du français (évite de sous-provisionner)
TOKENS_FORMATAGE_PAR_PLAN = 8  # "PLAN n: ", "VISUEL n: ", retours à la ligne
MARGE_MAX_TOKENS = 1.3  # 30 % de marge de sécurité
MAX_TOKENS_PLANCHER = 600  # jamais en dessous de la valeur qui fonctionnait pour 15-30s


def max_tokens_script(duree_visee: float, langue: str = LANGUE_PAR_DEFAUT) -> int:
    """max_tokens calculé à partir de la durée visée, avec une marge pour les lignes
    VISUEL — remplace l'ancien plafond fixe de 600 tokens, indépendant de la durée."""
    mots_texte = budget_mots(duree_visee, langue)
    mots_visuel = nb_plans_max(duree_visee) * MOTS_VISUEL_PAR_PLAN
    tokens_contenu = (mots_texte + mots_visuel) * TOKENS_PAR_MOT
    tokens_formatage = nb_plans_max(duree_visee) * TOKENS_FORMATAGE_PAR_PLAN
    return max(MAX_TOKENS_PLANCHER, round((tokens_contenu + tokens_formatage) * MARGE_MAX_TOKENS))


# --- Coût estimé (PLAN Phase 6) --------------------------------------------------------
# Tarifs sourcés et vérifiés dans docs/fournisseurs.md (jamais codés en dur sans cette
# source), configurables par variable d'environnement pour suivre une évolution tarifaire
# sans toucher au code. Le coût affiché est toujours une ESTIMATION (usage mesuré ×
# tarif), jamais une facture réelle.
PRIX_SCRIPT_ENTREE_USD_PAR_TOKEN = float(os.environ.get("PRIX_SCRIPT_ENTREE_USD_PAR_TOKEN", str(0.10 / 1_000_000)))
PRIX_SCRIPT_SORTIE_USD_PAR_TOKEN = float(os.environ.get("PRIX_SCRIPT_SORTIE_USD_PAR_TOKEN", str(0.50 / 1_000_000)))
PRIX_VOIX_USD_PAR_CARACTERE = float(os.environ.get("PRIX_VOIX_USD_PAR_CARACTERE", str(4 / 1_000_000)))
PRIX_IMAGE_USD_PAR_MEGAPIXEL = float(os.environ.get("PRIX_IMAGE_USD_PAR_MEGAPIXEL", "0.003"))
TAUX_USD_VERS_EUR = float(os.environ.get("TAUX_USD_VERS_EUR", "0.92"))

# Budget indicatif par vidéo et seuil de blocage (multiple du budget) avant lequel une
# confirmation o/n est exigée pour la génération des images (PLAN Phase 6).
BUDGET_EUR_PAR_VIDEO = float(os.environ.get("BUDGET_EUR_PAR_VIDEO", "0.20"))
MULTIPLICATEUR_ALERTE_BUDGET = float(os.environ.get("MULTIPLICATEUR_ALERTE_BUDGET", "2.0"))

# Seuil de l'heuristique "sujet trop vague" (PLAN Phase 6, P6-C4) : nombre minimal de
# mots (suites de lettres, chiffres et ponctuation exclus) attendus dans le sujet.
SUJET_MOTS_SIGNIFICATIFS_MIN = int(os.environ.get("SUJET_MOTS_SIGNIFICATIFS_MIN", "3"))


def megapixels_image() -> float:
    """Mégapixels facturés pour une image (fal.ai arrondit au mégapixel supérieur)."""
    return math.ceil(IMAGE_WIDTH * IMAGE_HEIGHT / 1_000_000)


# --- Fournisseur alternatif OpenAI (PLAN Phase 7) --------------------------------------
# Tarifs sourcés et vérifiés dans docs/fournisseurs.md (developers.openai.com/api/docs/pricing,
# 2026-12-07). Unités de facturation différentes de celles des fournisseurs par défaut :
# la voix se facture au caractère comme Google (prix différent), mais l'image se facture
# au token comme le script, pas au mégapixel comme fal.ai — fabrique/couts.py applique le
# bon modèle de tarif selon le (rôle, fournisseur) de chaque entrée.
PRIX_SCRIPT_OPENAI_ENTREE_USD_PAR_TOKEN = float(
    os.environ.get("PRIX_SCRIPT_OPENAI_ENTREE_USD_PAR_TOKEN", str(0.15 / 1_000_000))
)
PRIX_SCRIPT_OPENAI_SORTIE_USD_PAR_TOKEN = float(
    os.environ.get("PRIX_SCRIPT_OPENAI_SORTIE_USD_PAR_TOKEN", str(0.60 / 1_000_000))
)
PRIX_VOIX_OPENAI_USD_PAR_CARACTERE = float(os.environ.get("PRIX_VOIX_OPENAI_USD_PAR_CARACTERE", str(15 / 1_000_000)))
PRIX_IMAGE_OPENAI_ENTREE_USD_PAR_TOKEN = float(
    os.environ.get("PRIX_IMAGE_OPENAI_ENTREE_USD_PAR_TOKEN", str(8 / 1_000_000))
)
PRIX_IMAGE_OPENAI_SORTIE_USD_PAR_TOKEN = float(
    os.environ.get("PRIX_IMAGE_OPENAI_SORTIE_USD_PAR_TOKEN", str(30 / 1_000_000))
)

# --- Message de reprise moins bruyant (PLAN Phase 8, P8-C4) ----------------------------
# Les dossiers inachevés de plus de cette fenêtre ne sont plus comptés ni annoncés dans le
# message "N dossiers inachevés trouvés" — le choix du dossier repris (toujours le plus
# récent) ne change jamais, quel que soit son âge.
FENETRE_DOSSIERS_INACHEVES_JOURS = float(os.environ.get("FENETRE_DOSSIERS_INACHEVES_JOURS", "7"))
