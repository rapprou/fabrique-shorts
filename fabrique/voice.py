import base64
from pathlib import Path

import requests
from moviepy import AudioFileClip

from fabrique import config
from fabrique.logs import FournisseurError
from fabrique.script import Plan

API_URL = "https://texttospeech.googleapis.com/v1/text:synthesize"
VOIX_PAR_DEFAUT = "fr-FR-Standard-A"
LANGUE_PAR_DEFAUT = "fr-FR"


def _appeler_google_tts(texte: str) -> bytes:
    if not config.GOOGLE_TTS_API_KEY:
        raise FournisseurError("Google Cloud TTS (voix)", "synthèse vocale", "GOOGLE_TTS_API_KEY manquante")

    payload = {
        "input": {"text": texte},
        "voice": {"languageCode": LANGUE_PAR_DEFAUT, "name": VOIX_PAR_DEFAUT},
        "audioConfig": {"audioEncoding": "MP3"},
    }
    try:
        reponse = requests.post(API_URL, params={"key": config.GOOGLE_TTS_API_KEY}, json=payload, timeout=30)
        reponse.raise_for_status()
    except Exception as exc:
        raise FournisseurError("Google Cloud TTS (voix)", "synthèse vocale", str(exc)) from exc

    audio_base64 = reponse.json().get("audioContent")
    if not audio_base64:
        raise FournisseurError("Google Cloud TTS (voix)", "synthèse vocale", "réponse sans audio")
    return base64.b64decode(audio_base64)


def generer_voix(texte: str, chemin_sortie: Path) -> Path:
    chemin_sortie.write_bytes(_appeler_google_tts(texte))
    return chemin_sortie


def duree_audio(chemin: Path) -> float:
    with AudioFileClip(str(chemin)) as clip:
        return clip.duration


def generer_voix_pour_plans(plans: list[Plan], dossier: Path) -> dict[int, Path]:
    chemins: dict[int, Path] = {}
    for plan in plans:
        chemin = dossier / f"voix_plan_{plan.numero}.mp3"
        generer_voix(plan.texte, chemin)
        chemins[plan.numero] = chemin
    return chemins
