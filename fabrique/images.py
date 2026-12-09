import base64
import shutil
import subprocess
from pathlib import Path

import requests

from fabrique import config, couts, erreurs
from fabrique.logs import FournisseurError, log_etape
from fabrique.script import Plan

API_URL_FAL = "https://fal.run/fal-ai/flux/schnell"
API_URL_OPENAI = "https://api.openai.com/v1/images/generations"
MODELE_OPENAI = "gpt-image-2"
# Taille portrait la plus proche des presets OpenAI (1024x1024, 1024x1536, 1536x1024) —
# un écart de ratio avec le format cible (576x1024) est toléré, comme pour fal.ai : la
# mise en page (Phase 4) redimensionne en contain-fit, sans jamais rogner ni déformer.
TAILLE_OPENAI = "1024x1536"

# Gabarit imposé par le code. Illustration plate, fond uni, style simple — l'identité
# visuelle de la Fabrique, jamais une photographie. Le thème du plan vient du champ
# "visuel" du script, désormais un seul objet concret et simple (PLAN Phase 8) — jamais le
# texte parlé (narration), jamais un mot ou un visage à faire figurer. Remplace l'ancien
# style d'infographie abstraite (formes géométriques, pictogrammes) sur l'hypothèse qu'un
# objet concret est plus facile à rendre fidèlement pour un modèle distillé comme Flux
# schnell (voir docs/PLAN.md, Observations non planifiées — à confirmer par un essai réel).
# Texte, étiquette, marque et logo sont ici interdits explicitement, par exception
# délibérée à la formulation uniquement positive des autres consignes du projet — demandé
# explicitement pour ce gabarit plutôt qu'évité en silence. Même gabarit pour fal.ai et
# OpenAI (Phase 7).
GABARIT_PROMPT_IMAGE = (
    "Illustration plate, fond uni, style simple et épuré, représentant un seul objet "
    "concret et reconnaissable. Aucun texte, aucune étiquette, aucune marque, aucun logo. "
    "Sujet : {sujet}"
)
MAX_REGENERATIONS_IMAGE = 2

# Fournisseurs d'images reconnus (PLAN Phase 7) — "fal" reste le défaut, choisi par
# IMAGE_PROVIDER ; rien ne change si ce réglage n'est pas configuré. Un fournisseur sans
# mécanisme de sécurité/modération équivalent reconnu n'est jamais utilisé (voir
# erreur_fournisseur_configure) — FOURNISSEURS_AVEC_FILTRE_SECURITE doit toujours égaler
# FOURNISSEURS_CONNUS ; tout nouveau fournisseur sans mécanisme vérifié doit être ajouté
# à CONNUS sans être ajouté à AVEC_FILTRE_SECURITE, pour être refusé explicitement.
FOURNISSEURS_CONNUS = ("fal", "openai")
FOURNISSEURS_AVEC_FILTRE_SECURITE = ("fal", "openai")


class ImageRefuseeParSecuriteError(FournisseurError):
    """Le fournisseur d'images a refusé le contenu par sécurité/modération (ex.
    "moderation_blocked" côté OpenAI) — traitée comme une image refusée par un humain :
    régénération automatique bornée (voir _generer_image_resiliente), jamais un
    plantage, jamais une acceptation silencieuse (PLAN Phase 7). N'est levée que par les
    fournisseurs qui exposent ce mécanisme ; fal.ai continue de lever un FournisseurError
    "ordinaire" pour son filtre `has_nsfw_concepts` (comportement inchangé, arrêt
    immédiat — voir _appeler_fal)."""

    def __init__(self, fournisseur: str, detail: str):
        super().__init__(fournisseur, "génération d'image", detail, categorie="autre")


def erreur_fournisseur_configure() -> str | None:
    """None si IMAGE_PROVIDER est reconnu ET dispose d'un mécanisme de sécurité
    équivalent reconnu, sinon un message clair en français (PLAN Phase 7) — vérifié
    avant tout appel."""
    if config.IMAGE_PROVIDER not in FOURNISSEURS_CONNUS:
        return (
            f"IMAGE_PROVIDER « {config.IMAGE_PROVIDER} » inconnu "
            f"(valeurs possibles : {', '.join(FOURNISSEURS_CONNUS)})"
        )
    if config.IMAGE_PROVIDER not in FOURNISSEURS_AVEC_FILTRE_SECURITE:
        return (
            f"IMAGE_PROVIDER « {config.IMAGE_PROVIDER} » n'a pas de mécanisme de sécurité "
            "équivalent reconnu : refus de l'utiliser pour la génération d'images."
        )
    return None


def cle_manquante_pour_fournisseur() -> str | None:
    """Nom de la variable de clé manquante pour le fournisseur d'images configuré, ou
    None si tout est en ordre — jamais la valeur de la clé (PLAN Phase 7)."""
    if config.IMAGE_PROVIDER == "fal":
        return None if config.FAL_KEY else "FAL_KEY"
    if config.IMAGE_PROVIDER == "openai":
        return None if config.OPENAI_API_KEY else "OPENAI_API_KEY"
    return None  # fournisseur inconnu : signalé par erreur_fournisseur_configure()


def _appeler_fal(prompt: str) -> tuple[bytes, dict]:
    if not config.FAL_KEY:
        raise FournisseurError("fal.ai (images)", "génération d'image", "FAL_KEY manquante", categorie="cle_invalide")

    payload = {
        "prompt": prompt,
        "image_size": {"width": config.IMAGE_WIDTH, "height": config.IMAGE_HEIGHT},
        "num_images": 1,
        # Forcé explicitement, jamais laissé à une valeur par défaut implicite.
        "enable_safety_checker": True,
        "num_inference_steps": config.IMAGE_NUM_INFERENCE_STEPS,
    }
    headers = {"Authorization": f"Key {config.FAL_KEY}"}

    def appel():
        reponse = requests.post(API_URL_FAL, json=payload, headers=headers, timeout=60)
        reponse.raise_for_status()
        donnees = reponse.json()

        if any(donnees.get("has_nsfw_concepts", [])):
            # Comportement inchangé (Phase 1) : arrêt immédiat, jamais traité comme une
            # image "refusée" à régénérer automatiquement — voir ImageRefuseeParSecuriteError.
            raise FournisseurError(
                "fal.ai (images)",
                "génération d'image",
                "image signalée par le filtre de sécurité fal.ai, jamais utilisée",
            )

        url_image = donnees["images"][0]["url"]
        image_reponse = requests.get(url_image, timeout=60)
        image_reponse.raise_for_status()
        return image_reponse

    image_reponse = erreurs.appeler_avec_tentatives(appel, "fal.ai (images)", "génération d'image")
    return image_reponse.content, {"megapixels": config.megapixels_image()}


def _est_bloque_par_moderation(reponse) -> bool:
    try:
        corps = reponse.json()
    except ValueError:
        return False
    code = str((corps.get("error") or {}).get("code") or "")
    return "moderation" in code.lower()


def _appeler_openai_image(prompt: str) -> tuple[bytes, dict]:
    if not config.OPENAI_API_KEY:
        raise FournisseurError(
            "OpenAI (images)", "génération d'image", "OPENAI_API_KEY manquante", categorie="cle_invalide"
        )

    payload = {
        "model": MODELE_OPENAI,
        "prompt": prompt,
        "size": TAILLE_OPENAI,
        "n": 1,
        # Forcé explicitement, jamais laissé à une valeur par défaut implicite.
        "moderation": "auto",
    }
    headers = {"Authorization": f"Bearer {config.OPENAI_API_KEY}"}

    def appel():
        reponse = requests.post(API_URL_OPENAI, json=payload, headers=headers, timeout=60)
        if not reponse.ok and _est_bloque_par_moderation(reponse):
            raise ImageRefuseeParSecuriteError(
                "OpenAI (images)", "image refusée par la modération OpenAI, jamais utilisée"
            )
        reponse.raise_for_status()
        return reponse

    reponse = erreurs.appeler_avec_tentatives(appel, "OpenAI (images)", "génération d'image")
    donnees = reponse.json()
    contenu = base64.b64decode(donnees["data"][0]["b64_json"])
    usage = donnees.get("usage", {})
    return contenu, {
        "tokens_entree": usage.get("input_tokens", 0),
        "tokens_sortie": usage.get("output_tokens", 0),
    }


def _appeler_fournisseur(prompt: str) -> tuple[bytes, str, dict]:
    if config.IMAGE_PROVIDER == "fal":
        contenu, usage = _appeler_fal(prompt)
        return contenu, "fal", usage
    if config.IMAGE_PROVIDER == "openai":
        contenu, usage = _appeler_openai_image(prompt)
        return contenu, "openai", usage
    raise FournisseurError("Configuration", "choix du fournisseur d'images", erreur_fournisseur_configure())


def generer_image(sujet_visuel: str, chemin_sortie: Path) -> Path:
    prompt = GABARIT_PROMPT_IMAGE.format(sujet=sujet_visuel)
    contenu, nom_fournisseur, usage = _appeler_fournisseur(prompt)
    chemin_sortie.write_bytes(contenu)
    couts.enregistrer_images(chemin_sortie.parent, nom_fournisseur, **usage)
    return chemin_sortie


def _generer_image_resiliente(sujet_visuel: str, chemin_sortie: Path) -> None:
    """Génère une image en traitant un refus de sécurité du fournisseur (ex. modération
    OpenAI) comme une image refusée : régénération automatique bornée à
    MAX_REGENERATIONS_IMAGE, jamais un plantage de la production, jamais une acceptation
    silencieuse (PLAN Phase 7). Le filtre de sécurité fal.ai reste un arrêt immédiat,
    inchangé (il ne lève jamais ImageRefuseeParSecuriteError)."""
    essais = 0
    while True:
        try:
            generer_image(sujet_visuel, chemin_sortie)
            return
        except ImageRefuseeParSecuriteError:
            if essais >= MAX_REGENERATIONS_IMAGE:
                raise FournisseurError(
                    "images",
                    "génération d'image",
                    f"image refusée par le filtre de sécurité après {essais} régénération(s), "
                    "production arrêtée",
                )
            essais += 1
            log_etape(
                f"Image refusée par le filtre de sécurité — nouvelle génération "
                f"({essais}/{MAX_REGENERATIONS_IMAGE})..."
            )


def chemin_image(dossier: Path, numero: int) -> Path:
    return dossier / f"image_plan_{numero}.png"


def images_manquantes(plans: list[Plan], dossier: Path, forcer: bool = False) -> list[Plan]:
    """Plans dont l'image sera réellement générée (donc facturée) si on lance la
    production maintenant — utilisé pour annoncer le coût estimé avant l'appel (PLAN
    Phase 6) sans dupliquer la logique de saut des fichiers déjà présents."""
    return [plan for plan in plans if forcer or not chemin_image(dossier, plan.numero).exists()]


def generer_images_pour_plans(plans: list[Plan], dossier: Path, forcer: bool = False) -> dict[int, Path]:
    """forcer=False (par défaut) : un fichier image déjà présent n'est jamais régénéré —
    y compris remplacé à la main par l'utilisateur (PLAN Phase 5, reprise d'une
    production inachevée). forcer=True régénère tout, utilisé quand un réglage affectant
    le script (donc les visuels) a changé."""
    chemins: dict[int, Path] = {}
    for plan in plans:
        chemin = chemin_image(dossier, plan.numero)
        if forcer or not chemin.exists():
            _generer_image_resiliente(plan.visuel, chemin)
        chemins[plan.numero] = chemin
    return chemins


def _montrer_et_demander(numero: int, chemin: Path, ouverture_disponible: bool) -> str:
    print(f"\nImage du plan {numero} : {chemin}")
    if ouverture_disponible:
        subprocess.run(["open", str(chemin)], check=False)
    else:
        print("(ouverture automatique indisponible — ouvre le fichier manuellement)")
    reponse = input(
        f'Taper "accepter" pour valider l\'image du plan {numero}, '
        '"tout accepter" pour valider celle-ci et toutes les suivantes sans redemander, '
        "autre chose pour refuser : "
    )
    return reponse.strip().lower()


def _confirmer_tout_accepter() -> str:
    reponse = input(
        'Cela validera toutes les images sans les revoir. Taper "oui" pour confirmer, '
        "autre chose pour revenir à la validation image par image : "
    )
    return reponse.strip().lower()


def valider_et_regenerer_images(plans: list[Plan], chemins_images: dict[int, Path]) -> bool:
    """Montre chaque image et exige une réponse "accepter" explicite (toute autre réponse,
    y compris vide, vaut refus) — "tout accepter" demande une confirmation explicite
    ("oui") avant de valider l'image courante et toutes les suivantes sans redemander
    (PLAN Phase 5, confirmation ajoutée en Phase 8 P8-C5) ; toute autre réponse à cette
    confirmation revient à la validation image par image, sans compter ni acceptation ni
    refus. Une image refusée est régénérée — même filtre de sécurité, même validation —
    au plus MAX_REGENERATIONS_IMAGE fois pour ce plan avant d'abandonner la production."""
    plans_par_numero = {plan.numero: plan for plan in plans}
    ouverture_disponible = shutil.which("open") is not None
    tout_accepter = False

    for numero in sorted(chemins_images):
        essais = 0
        while True:
            if tout_accepter:
                accepte = True
            else:
                reponse = _montrer_et_demander(numero, chemins_images[numero], ouverture_disponible)
                if reponse == "tout accepter":
                    if _confirmer_tout_accepter() != "oui":
                        continue  # retour à la validation image par image, rien décidé
                    tout_accepter = True
                    accepte = True
                else:
                    accepte = reponse == "accepter"
            if accepte:
                break
            if essais >= MAX_REGENERATIONS_IMAGE:
                print(
                    f"\nImage du plan {numero} refusée après {essais} régénération(s). "
                    "Production arrêtée."
                )
                return False
            essais += 1
            print(f"Image du plan {numero} refusée — nouvelle génération ({essais}/{MAX_REGENERATIONS_IMAGE})...")
            _generer_image_resiliente(plans_par_numero[numero].visuel, chemins_images[numero])

    return True
