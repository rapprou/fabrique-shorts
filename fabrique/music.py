import random
from pathlib import Path

EXTENSIONS_AUDIO = {".mp3", ".wav", ".m4a", ".ogg"}

MUSIQUE_RACINE = Path(__file__).resolve().parent.parent / "assets" / "music"


class PisteIntrouvableError(Exception):
    """Levée quand --musique NOM (PLAN Phase 10) ne correspond à aucun fichier audio du
    dossier — jamais quand le choix reste aléatoire (nom=None)."""


def _morceaux(dossier: Path) -> list[Path]:
    if not dossier.exists():
        return []
    return [f for f in dossier.iterdir() if f.is_file() and f.suffix.lower() in EXTENSIONS_AUDIO]


def choisir_musique(dossier: Path = MUSIQUE_RACINE, nom: str | None = None) -> Path | None:
    """nom (PLAN Phase 10, --musique) : impose une piste précise, par son nom de fichier
    ou son nom sans extension — lève PisteIntrouvableError si elle n'existe pas. Sans
    nom (défaut, inchangé) : une piste aléatoire parmi celles du dossier, ou None si le
    dossier est vide ou absent."""
    morceaux = _morceaux(dossier)

    if nom is not None:
        correspondance = [f for f in morceaux if f.name == nom or f.stem == nom]
        if not correspondance:
            raise PisteIntrouvableError(f"piste « {nom} » introuvable dans {dossier}.")
        return correspondance[0]

    if not morceaux:
        return None
    return random.choice(morceaux)
