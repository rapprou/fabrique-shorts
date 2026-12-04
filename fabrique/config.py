import os

from dotenv import load_dotenv

load_dotenv()

SCRIPT_PROVIDER = os.environ.get("SCRIPT_PROVIDER", "anthropic")
VOICE_PROVIDER = os.environ.get("VOICE_PROVIDER", "google_tts")
IMAGE_PROVIDER = os.environ.get("IMAGE_PROVIDER", "fal")

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
GOOGLE_TTS_API_KEY = os.environ.get("GOOGLE_TTS_API_KEY")
FAL_KEY = os.environ.get("FAL_KEY")

VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
IMAGE_WIDTH = 576
IMAGE_HEIGHT = 1024
DUREE_VISEE_SECONDES = 30
DUREE_MIN_SECONDES = 15
DUREE_MAX_SECONDES = 60
MOTS_PAR_SECONDE = 2.5

SOUS_TITRE_MARGE_BASSE_PX = int(os.environ.get("SOUS_TITRE_MARGE_BASSE_PX", "350"))
SOUS_TITRE_OPACITE_BANDEAU = float(os.environ.get("SOUS_TITRE_OPACITE_BANDEAU", "0.45"))


def tolerance_duree_secondes(duree_visee: float) -> float:
    """± la plus grande valeur entre 5 secondes et 10 % de la durée visée (PLAN Phase 2)."""
    return max(5.0, duree_visee * 0.10)
