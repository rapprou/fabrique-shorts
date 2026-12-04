import random
from pathlib import Path

EXTENSIONS_AUDIO = {".mp3", ".wav", ".m4a", ".ogg"}

MUSIQUE_RACINE = Path(__file__).resolve().parent.parent / "assets" / "music"


def choisir_musique(dossier: Path = MUSIQUE_RACINE) -> Path | None:
    if not dossier.exists():
        return None
    morceaux = [f for f in dossier.iterdir() if f.is_file() and f.suffix.lower() in EXTENSIONS_AUDIO]
    if not morceaux:
        return None
    return random.choice(morceaux)
