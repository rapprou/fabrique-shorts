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
# Calibré sur deux productions réelles (voix fr-FR-Standard-A et -B) : 194 mots pour
# 64,752 s de voix mesurée, soit ~2,995 mots/s — remplace l'ancienne estimation de 2,5
# mots/s qui sous-estimait systématiquement le débit réel de la voix off.
MOTS_PAR_SECONDE = 3.0
SECONDES_PAR_PLAN = 4

SOUS_TITRE_MARGE_BASSE_PX = int(os.environ.get("SOUS_TITRE_MARGE_BASSE_PX", "350"))
SOUS_TITRE_OPACITE_BANDEAU = float(os.environ.get("SOUS_TITRE_OPACITE_BANDEAU", "0.45"))


def tolerance_duree_secondes(duree_visee: float) -> float:
    """± la plus grande valeur entre 5 secondes et 10 % de la durée visée (PLAN Phase 2)."""
    return max(5.0, duree_visee * 0.10)


def budget_mots(duree_visee: float) -> int:
    """Budget de mots total pour le texte des plans, donné au modèle dès le premier essai."""
    return round(duree_visee * MOTS_PAR_SECONDE)


def nb_plans_max(duree_visee: float) -> int:
    """Nombre maximum de plans, à raison d'environ un plan toutes les SECONDES_PAR_PLAN secondes."""
    return max(1, int(duree_visee // SECONDES_PAR_PLAN))
