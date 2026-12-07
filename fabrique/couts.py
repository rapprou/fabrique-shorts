"""Coût estimé des appels fournisseurs, persistant dans cout.json à côté de script.json
(PLAN Phase 6). Toujours une ESTIMATION (usage mesuré × tarif de fabrique.config, lui-même
sourcé dans docs/fournisseurs.md) — jamais une facture réelle. Le fichier n'est jamais
écrasé : chaque appel s'ajoute aux entrées déjà présentes, pour survivre à la reprise
d'une production (PLAN Phase 5) à travers plusieurs lancements du même dossier.

Depuis la Phase 7 (fournisseur configurable par rôle), chaque entrée porte aussi
`nom_fournisseur` : les unités de facturation diffèrent d'un fournisseur à l'autre pour
un même rôle (ex. images facturées au mégapixel chez fal.ai, au token chez OpenAI) — le
tarif appliqué dépend donc du couple (rôle, fournisseur), pas seulement du rôle. Les
entrées écrites avant la Phase 7 n'ont pas ce champ : elles sont rattachées au
fournisseur par défaut du rôle à cette date (seul fournisseur existant alors)."""

import json
from pathlib import Path

from fabrique import config

FICHIER_COUT = "cout.json"

# Fournisseur par défaut de chaque rôle (PLAN Phase 1/2/3) — utilisé pour les entrées de
# cout.json écrites avant l'ajout du champ nom_fournisseur (Phase 7).
FOURNISSEUR_PAR_DEFAUT = {"script": "anthropic", "voix": "google_tts", "images": "fal"}


def _chemin(dossier: Path) -> Path:
    return dossier / FICHIER_COUT


def _charger(dossier: Path) -> list[dict]:
    chemin = _chemin(dossier)
    if not chemin.exists():
        return []
    return json.loads(chemin.read_text(encoding="utf-8"))


def _ajouter(dossier: Path, entree: dict) -> None:
    entrees = _charger(dossier)
    entrees.append(entree)
    _chemin(dossier).write_text(json.dumps(entrees, ensure_ascii=False, indent=2), encoding="utf-8")


def enregistrer_script(dossier: Path, nom_fournisseur: str, tokens_entree: int, tokens_sortie: int) -> None:
    _ajouter(
        dossier,
        {
            "fournisseur": "script",
            "nom_fournisseur": nom_fournisseur,
            "tokens_entree": tokens_entree,
            "tokens_sortie": tokens_sortie,
        },
    )


def enregistrer_voix(dossier: Path, nom_fournisseur: str, nb_caracteres: int) -> None:
    _ajouter(dossier, {"fournisseur": "voix", "nom_fournisseur": nom_fournisseur, "caracteres": nb_caracteres})


def enregistrer_images(dossier: Path, nom_fournisseur: str, **usage: float) -> None:
    """usage : champs propres au fournisseur (ex. megapixels=... pour fal.ai,
    tokens_entree=..., tokens_sortie=... pour OpenAI) — voir _cout_usd ci-dessous."""
    _ajouter(dossier, {"fournisseur": "images", "nom_fournisseur": nom_fournisseur, **usage})


def deverser_script(dossier: Path, accumulateur: list[tuple[str, int, int]]) -> None:
    """Persiste dans cout.json les appels script accumulés en mémoire (une génération de
    script peut avoir lieu avant qu'un dossier n'existe, PLAN Phase 1 P1-C3 : une
    production abandonnée ne crée jamais de fichier) puis vide l'accumulateur, pour ne
    jamais compter deux fois le même appel si cette fonction est rappelée."""
    for nom_fournisseur, tokens_entree, tokens_sortie in accumulateur:
        enregistrer_script(dossier, nom_fournisseur, tokens_entree, tokens_sortie)
    accumulateur.clear()


def _cout_usd(entree: dict) -> float:
    role = entree["fournisseur"]
    nom = entree.get("nom_fournisseur", FOURNISSEUR_PAR_DEFAUT.get(role))

    if role == "script" and nom == "anthropic":
        return (
            entree["tokens_entree"] * config.PRIX_SCRIPT_ENTREE_USD_PAR_TOKEN
            + entree["tokens_sortie"] * config.PRIX_SCRIPT_SORTIE_USD_PAR_TOKEN
        )
    if role == "script" and nom == "openai":
        return (
            entree["tokens_entree"] * config.PRIX_SCRIPT_OPENAI_ENTREE_USD_PAR_TOKEN
            + entree["tokens_sortie"] * config.PRIX_SCRIPT_OPENAI_SORTIE_USD_PAR_TOKEN
        )
    if role == "voix" and nom == "google_tts":
        return entree["caracteres"] * config.PRIX_VOIX_USD_PAR_CARACTERE
    if role == "voix" and nom == "openai":
        return entree["caracteres"] * config.PRIX_VOIX_OPENAI_USD_PAR_CARACTERE
    if role == "images" and nom == "fal":
        return entree["megapixels"] * config.PRIX_IMAGE_USD_PAR_MEGAPIXEL
    if role == "images" and nom == "openai":
        return (
            entree["tokens_entree"] * config.PRIX_IMAGE_OPENAI_ENTREE_USD_PAR_TOKEN
            + entree["tokens_sortie"] * config.PRIX_IMAGE_OPENAI_SORTIE_USD_PAR_TOKEN
        )
    raise ValueError(f"combinaison rôle/fournisseur inconnue pour le calcul du coût : {role}/{nom}")


def cout_total_eur(dossier: Path) -> float:
    """Somme de toutes les entrées de cout.json (tous les lancements et tous les
    fournisseurs confondus), convertie en euros au taux configuré — toujours une
    estimation."""
    total_usd = sum(_cout_usd(entree) for entree in _charger(dossier))
    return total_usd * config.TAUX_USD_VERS_EUR
