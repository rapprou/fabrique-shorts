import base64
from dataclasses import dataclass
from pathlib import Path

import requests
from moviepy import AudioFileClip

from fabrique import config, couts, erreurs
from fabrique.logs import FournisseurError
from fabrique.script import Plan

API_URL_GOOGLE = "https://texttospeech.googleapis.com/v1/text:synthesize"
API_URL_OPENAI = "https://api.openai.com/v1/audio/speech"
MODELE_OPENAI = "tts-1"

# Fournisseurs de voix reconnus (PLAN Phase 7) — "google_tts" reste le défaut, choisi par
# VOICE_PROVIDER ; rien ne change si ce réglage n'est pas configuré.
FOURNISSEURS_CONNUS = ("google_tts", "openai")


@dataclass(frozen=True)
class Voix:
    nom: str
    genre: str


# Voix françaises inchangées depuis la Phase 1/2. Voix espagnoles (es-ES) confirmées par
# un appel réel à voices:list (métadonnées seulement) : seules E, F, G et H existent en
# catégorie Standard pour es-ES (pas de A-D, malgré ce qu'indiquent certaines pages de
# documentation) — 2 hommes (E, G) et 2 femmes (F, H).
VOIX_FR: list[Voix] = [
    Voix(nom="fr-FR-Standard-A", genre="femme"),
    Voix(nom="fr-FR-Standard-B", genre="homme"),
    Voix(nom="fr-FR-Standard-C", genre="femme"),
    Voix(nom="fr-FR-Standard-D", genre="homme"),
]
VOIX_ES: list[Voix] = [
    Voix(nom="es-ES-Standard-E", genre="homme"),
    Voix(nom="es-ES-Standard-F", genre="femme"),
    Voix(nom="es-ES-Standard-G", genre="homme"),
    Voix(nom="es-ES-Standard-H", genre="femme"),
]
VOIX_PAR_LANGUE: dict[str, list[Voix]] = {"fr": VOIX_FR, "es": VOIX_ES}
VOIX_PAR_DEFAUT_PAR_LANGUE: dict[str, str] = {"fr": VOIX_FR[0].nom, "es": VOIX_ES[0].nom}
VOIX_PAR_DEFAUT = VOIX_PAR_DEFAUT_PAR_LANGUE[config.LANGUE_PAR_DEFAUT]

# Voix OpenAI (PLAN Phase 7) : noms génériques, pas de code langue dans le nom — le
# modèle lit le texte dans la langue du texte lui-même, pas dans celle du nom de la voix.
# Un seul catalogue, partagé entre fr et es (contrairement à Google, qui a un catalogue
# distinct par langue).
VOIX_OPENAI: list[Voix] = [
    Voix(nom="alloy", genre="homme"),
    Voix(nom="nova", genre="femme"),
    Voix(nom="onyx", genre="homme"),
    Voix(nom="shimmer", genre="femme"),
]
VOIX_OPENAI_PAR_DEFAUT = VOIX_OPENAI[0].nom


class LangueVoixIncoherenteError(Exception):
    """La voix demandée ne correspond pas à la langue demandée (PLAN Phase 3, P3-C4), ou
    n'est pas reconnue par le fournisseur de voix configuré (PLAN Phase 7) — levée avant
    tout appel fournisseur, jamais après."""


def lister_voix(langue: str = config.LANGUE_PAR_DEFAUT) -> list[Voix]:
    if config.VOICE_PROVIDER == "openai":
        return VOIX_OPENAI
    return VOIX_PAR_LANGUE[langue]


def voix_par_defaut(langue: str) -> str:
    if config.VOICE_PROVIDER == "openai":
        return VOIX_OPENAI_PAR_DEFAUT
    return VOIX_PAR_DEFAUT_PAR_LANGUE[langue]


def _code_langue_depuis_voix(voix: str) -> str:
    # Convention Google : "<languageCode>-<famille>-<identifiant>", ex.
    # "fr-FR-Standard-A" -> "fr-FR", "es-ES-Standard-E" -> "es-ES".
    morceaux = voix.split("-")
    return "-".join(morceaux[:2])


def valider_coherence_langue_voix(langue: str, voix: str) -> None:
    if config.VOICE_PROVIDER == "openai":
        # Pas de code langue dans le nom (voix multilingue) : la seule cohérence
        # vérifiable est que la voix appartienne au catalogue OpenAI.
        noms_valides = [v.nom for v in VOIX_OPENAI]
        if voix not in noms_valides:
            raise LangueVoixIncoherenteError(
                f"La voix « {voix} » n'est pas reconnue pour le fournisseur OpenAI "
                f"(voix disponibles : {', '.join(noms_valides)})."
            )
        return

    code_attendu = {"fr": "fr-FR", "es": "es-ES"}[langue]
    if _code_langue_depuis_voix(voix) != code_attendu:
        raise LangueVoixIncoherenteError(
            f"La voix « {voix} » ne correspond pas à la langue demandée ({langue}) — "
            f"attendu un nom de voix commençant par « {code_attendu}- »."
        )


def erreur_fournisseur_configure() -> str | None:
    """None si VOICE_PROVIDER est reconnu, sinon un message clair en français nommant le
    réglage et ses valeurs possibles (PLAN Phase 7) — vérifié avant tout appel."""
    if config.VOICE_PROVIDER not in FOURNISSEURS_CONNUS:
        return (
            f"VOICE_PROVIDER « {config.VOICE_PROVIDER} » inconnu "
            f"(valeurs possibles : {', '.join(FOURNISSEURS_CONNUS)})"
        )
    return None


def cle_manquante_pour_fournisseur() -> str | None:
    """Nom de la variable de clé manquante pour le fournisseur de voix configuré, ou None
    si tout est en ordre — jamais la valeur de la clé (PLAN Phase 7)."""
    if config.VOICE_PROVIDER == "google_tts":
        return None if config.GOOGLE_TTS_API_KEY else "GOOGLE_TTS_API_KEY"
    if config.VOICE_PROVIDER == "openai":
        return None if config.OPENAI_API_KEY else "OPENAI_API_KEY"
    return None  # fournisseur inconnu : signalé par erreur_fournisseur_configure()


def _appeler_google_tts(texte: str, voix: str) -> bytes:
    if not config.GOOGLE_TTS_API_KEY:
        raise FournisseurError(
            "Google Cloud TTS (voix)", "synthèse vocale", "GOOGLE_TTS_API_KEY manquante", categorie="cle_invalide"
        )

    payload = {
        "input": {"text": texte},
        "voice": {"languageCode": _code_langue_depuis_voix(voix), "name": voix},
        "audioConfig": {"audioEncoding": "MP3"},
    }

    def appel():
        # La clé voyage en paramètre d'URL (params=), pas en en-tête : une exception
        # réseau peut donc inclure l'URL complète, clé comprise — FournisseurError la
        # rédige systématiquement (voir fabrique.logs.rediger_cle, PLAN Phase 6).
        reponse = requests.post(API_URL_GOOGLE, params={"key": config.GOOGLE_TTS_API_KEY}, json=payload, timeout=30)
        reponse.raise_for_status()
        return reponse

    reponse = erreurs.appeler_avec_tentatives(appel, "Google Cloud TTS (voix)", "synthèse vocale")

    audio_base64 = reponse.json().get("audioContent")
    if not audio_base64:
        raise FournisseurError("Google Cloud TTS (voix)", "synthèse vocale", "réponse sans audio")
    return base64.b64decode(audio_base64)


def _appeler_openai_tts(texte: str, voix: str) -> bytes:
    if not config.OPENAI_API_KEY:
        raise FournisseurError(
            "OpenAI (voix)", "synthèse vocale", "OPENAI_API_KEY manquante", categorie="cle_invalide"
        )

    payload = {"model": MODELE_OPENAI, "input": texte, "voice": voix, "response_format": "mp3"}
    headers = {"Authorization": f"Bearer {config.OPENAI_API_KEY}"}

    def appel():
        reponse = requests.post(API_URL_OPENAI, json=payload, headers=headers, timeout=30)
        reponse.raise_for_status()
        return reponse

    # L'API OpenAI renvoie l'audio brut directement (pas de JSON à décoder, contrairement
    # à Google qui encode en base64 dans une enveloppe JSON).
    reponse = erreurs.appeler_avec_tentatives(appel, "OpenAI (voix)", "synthèse vocale")
    return reponse.content


def _appeler_fournisseur(texte: str, voix: str) -> bytes:
    if config.VOICE_PROVIDER == "google_tts":
        return _appeler_google_tts(texte, voix)
    if config.VOICE_PROVIDER == "openai":
        return _appeler_openai_tts(texte, voix)
    raise FournisseurError("Configuration", "choix du fournisseur de voix", erreur_fournisseur_configure())


def generer_voix(texte: str, chemin_sortie: Path, voix: str = VOIX_PAR_DEFAUT) -> Path:
    chemin_sortie.write_bytes(_appeler_fournisseur(texte, voix))
    couts.enregistrer_voix(chemin_sortie.parent, config.VOICE_PROVIDER, len(texte))
    return chemin_sortie


def duree_audio(chemin: Path) -> float:
    with AudioFileClip(str(chemin)) as clip:
        return clip.duration


def generer_voix_pour_plans(
    plans: list[Plan], dossier: Path, voix: str = VOIX_PAR_DEFAUT, forcer: bool = False
) -> dict[int, Path]:
    """forcer=False (par défaut) : un fichier voix déjà présent n'est jamais régénéré
    (PLAN Phase 5, reprise d'une production inachevée). forcer=True régénère tout,
    utilisé quand un réglage affectant la voix a changé."""
    chemins: dict[int, Path] = {}
    for plan in plans:
        chemin = dossier / f"voix_plan_{plan.numero}.mp3"
        if forcer or not chemin.exists():
            generer_voix(plan.texte, chemin, voix)
        chemins[plan.numero] = chemin
    return chemins
