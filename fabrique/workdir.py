import json
import os
import re
import unicodedata
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

OUTPUT_ROOT = Path(__file__).resolve().parent.parent / "output"

REGLAGES_FILENAME = "reglages.json"
VIDEO_FILENAME = "video.mp4"
VERROU_FILENAME = ".lock"

_MOTIF_HORODATAGE = re.compile(r"^\d{8}-\d{6}-")


class DossierVerrouilleError(Exception):
    """Un autre processus travaille déjà sur ce dossier (PLAN Phase 5) — un seul
    processus à la fois ne reprend jamais un dossier en cours d'écriture."""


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


def sauvegarder_reglages(dossier: Path, sujet: str, duree_visee: float, langue: str, voix: str) -> Path:
    chemin = dossier / REGLAGES_FILENAME
    chemin.write_text(
        json.dumps(
            {"sujet": sujet, "duree_visee": duree_visee, "langue": langue, "voix": voix},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return chemin


def charger_reglages(dossier: Path) -> dict | None:
    chemin = dossier / REGLAGES_FILENAME
    if not chemin.exists():
        return None
    return json.loads(chemin.read_text(encoding="utf-8"))


def _dossier_correspond_au_slug(nom_dossier: str, slug: str) -> bool:
    m = _MOTIF_HORODATAGE.match(nom_dossier)
    if not m:
        return False
    reste = nom_dossier[m.end() :]
    if reste == slug:
        return True
    prefixe = f"{slug}-"
    return reste.startswith(prefixe) and reste[len(prefixe) :].isdigit()


def trouver_dossiers_pour_sujet(sujet: str, racine: Path | None = None) -> list[Path]:
    """Dossiers déjà existants pour ce sujet (terminés ou non), du plus récent au plus
    ancien (PLAN Phase 5, P5-C1). Le nom de dossier (horodatage + slug) sert de premier
    filtre ; quand reglages.json est présent, le sujet exact qu'il mémorise lève
    l'ambiguïté d'un slug qui coïnciderait avec un autre sujet (ex. "phase" / "phase 2").
    Les dossiers anciens sans reglages.json restent trouvables via le seul nom."""
    if racine is None:
        racine = OUTPUT_ROOT
    if not racine.exists():
        return []

    slug = slugify(sujet)
    candidats = []
    for dossier in racine.iterdir():
        if not dossier.is_dir() or not _dossier_correspond_au_slug(dossier.name, slug):
            continue
        reglages = charger_reglages(dossier)
        if reglages is not None and reglages.get("sujet") != sujet:
            continue
        candidats.append(dossier)
    return sorted(candidats, reverse=True)


def _age_jours(dossier: Path, maintenant: datetime) -> float:
    horodatage = datetime.strptime(_MOTIF_HORODATAGE.match(dossier.name).group()[:-1], "%Y%m%d-%H%M%S")
    return (maintenant - horodatage).total_seconds() / 86400


def candidats_recents(candidats: list[Path], fenetre_jours: float) -> list[Path]:
    """Sous-ensemble de `candidats` dont l'horodatage date de moins de `fenetre_jours`
    (PLAN Phase 8, P8-C4) — utilisé uniquement pour alléger le message annonçant combien
    de dossiers inachevés correspondent à un sujet ; ne change jamais le choix du dossier
    repris (toujours le plus récent, quel que soit son âge)."""
    maintenant = datetime.now()
    return [dossier for dossier in candidats if _age_jours(dossier, maintenant) <= fenetre_jours]


def _pid_actif(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def est_verrouille(dossier: Path) -> bool:
    chemin = dossier / VERROU_FILENAME
    if not chemin.exists():
        return False
    try:
        pid = int(chemin.read_text().strip())
    except ValueError:
        return False
    return pid != os.getpid() and _pid_actif(pid)


@contextmanager
def verrouiller(dossier: Path):
    if est_verrouille(dossier):
        raise DossierVerrouilleError(f"le dossier {dossier} est déjà utilisé par un autre lancement en cours")
    chemin = dossier / VERROU_FILENAME
    chemin.write_text(str(os.getpid()), encoding="utf-8")
    try:
        yield
    finally:
        chemin.unlink(missing_ok=True)
