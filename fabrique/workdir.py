import re
import unicodedata
from datetime import datetime
from pathlib import Path

OUTPUT_ROOT = Path(__file__).resolve().parent.parent / "output"


def slugify(sujet: str) -> str:
    normalise = unicodedata.normalize("NFKD", sujet).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", normalise).strip("-").lower()
    return slug[:50] or "sujet"


def create_workdir(sujet: str, racine: Path | None = None) -> Path:
    if racine is None:
        racine = OUTPUT_ROOT
    base = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{slugify(sujet)}"
    dossier = racine / base
    compteur = 1
    while dossier.exists():
        compteur += 1
        dossier = racine / f"{base}-{compteur}"
    dossier.mkdir(parents=True)
    return dossier
