import base64
from dataclasses import dataclass
from pathlib import Path

import requests
from moviepy import AudioFileClip

from fabrique import config, couts, erreurs
from fabrique.logs import FournisseurError
from fabrique.script import Plan

API_URL = "https://texttospeech.googleapis.com/v1/text:synthesize"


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


class LangueVoixIncoherenteError(Exception):
    """La voix demandée ne correspond pas à la langue demandée (PLAN Phase 3, P3-C4) —
    levée avant tout appel fournisseur, jamais après."""


def lister_voix(langue: str = config.LANGUE_PAR_DEFAUT) -> list[Voix]:
    return VOIX_PAR_LANGUE[langue]


def voix_par_defaut(langue: str) -> str:
    return VOIX_PAR_DEFAUT_PAR_LANGUE[langue]


def _code_langue_depuis_voix(voix: str) -> str:
    # Convention Google : "<languageCode>-<famille>-<identifiant>", ex.
    # "fr-FR-Standard-A" -> "fr-FR", "es-ES-Standard-E" -> "es-ES".
    morceaux = voix.split("-")
    return "-".join(morceaux[:2])


def valider_coherence_langue_voix(langue: str, voix: str) -> None:
    code_attendu = {"fr": "fr-FR", "es": "es-ES"}[langue]
    if _code_langue_depuis_voix(voix) != code_attendu:
        raise LangueVoixIncoherenteError(
            f"La voix « {voix} » ne correspond pas à la langue demandée ({langue}) — "
            f"attendu un nom de voix commençant par « {code_attendu}- »."
        )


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
        reponse = requests.post(API_URL, params={"key": config.GOOGLE_TTS_API_KEY}, json=payload, timeout=30)
        reponse.raise_for_status()
        return reponse

    reponse = erreurs.appeler_avec_tentatives(appel, "Google Cloud TTS (voix)", "synthèse vocale")

    audio_base64 = reponse.json().get("audioContent")
    if not audio_base64:
        raise FournisseurError("Google Cloud TTS (voix)", "synthèse vocale", "réponse sans audio")
    return base64.b64decode(audio_base64)


def generer_voix(texte: str, chemin_sortie: Path, voix: str = VOIX_PAR_DEFAUT) -> Path:
    chemin_sortie.write_bytes(_appeler_google_tts(texte, voix))
    couts.enregistrer_voix(chemin_sortie.parent, len(texte))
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
