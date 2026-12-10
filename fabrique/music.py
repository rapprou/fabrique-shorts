import random
from pathlib import Path

EXTENSIONS_AUDIO = {".mp3", ".wav", ".m4a", ".ogg"}

MUSIQUE_RACINE = Path(__file__).resolve().parent.parent / "assets" / "music"
NOM_FICHIER_LICENCES = "LICENCES.md"


class PisteIntrouvableError(Exception):
    """Levée quand --musique NOM (PLAN Phase 10) ne correspond à aucun fichier audio du
    dossier — jamais quand le choix reste aléatoire (nom=None)."""


class PisteSansLicenceError(Exception):
    """Levée quand une piste du dossier musique n'a pas de ligne dans LICENCES.md (PLAN
    Phase 10, décision de cadrage du 2026-12-10) — vérifiée en pré-contrôle, avant tout
    appel payant. Un dossier vide ou absent ne lève jamais cette erreur."""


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


def _fichiers_references_dans_licences(dossier: Path) -> set[str]:
    """Noms de fichiers présents en première colonne du tableau de `LICENCES.md` (PLAN
    Phase 10) — tableau à colonnes fixes : Fichier, Titre, Auteur, URL, Licence, Date.
    Un `LICENCES.md` absent n'a aucune piste référencée."""
    chemin_licences = dossier / NOM_FICHIER_LICENCES
    if not chemin_licences.exists():
        return set()

    references: set[str] = set()
    for ligne in chemin_licences.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne.startswith("|"):
            continue
        premiere_colonne = ligne.strip("|").split("|")[0].strip()
        # En-tête ("Fichier") et ligne de séparation ("---") ne sont pas des pistes.
        if not premiere_colonne or premiere_colonne == "Fichier" or set(premiere_colonne) <= {"-"}:
            continue
        references.add(premiere_colonne)
    return references


def pistes_sans_licence(dossier: Path = MUSIQUE_RACINE) -> list[str]:
    """Fichiers audio du dossier musique absents de LICENCES.md (PLAN Phase 10) — un
    dossier vide ou absent retourne toujours une liste vide, sans jamais bloquer."""
    fichiers = {f.name for f in _morceaux(dossier)}
    references = _fichiers_references_dans_licences(dossier)
    return sorted(fichiers - references)


def verifier_licences_musique(dossier: Path = MUSIQUE_RACINE) -> None:
    """Lève PisteSansLicenceError si une piste du dossier n'a pas sa ligne dans
    LICENCES.md — appelé en pré-contrôle (PLAN Phase 10), avant tout appel payant."""
    manquantes = pistes_sans_licence(dossier)
    if manquantes:
        raise PisteSansLicenceError(
            f"piste(s) sans ligne dans {dossier / NOM_FICHIER_LICENCES} : {', '.join(manquantes)}."
        )
