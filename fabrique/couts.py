"""Coût estimé des appels fournisseurs, persistant dans cout.json à côté de script.json
(PLAN Phase 6). Toujours une ESTIMATION (usage mesuré × tarif de fabrique.config, lui-même
sourcé dans docs/fournisseurs.md) — jamais une facture réelle. Le fichier n'est jamais
écrasé : chaque appel s'ajoute aux entrées déjà présentes, pour survivre à la reprise
d'une production (PLAN Phase 5) à travers plusieurs lancements du même dossier."""

import json
from pathlib import Path

from fabrique import config

FICHIER_COUT = "cout.json"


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


def enregistrer_script(dossier: Path, tokens_entree: int, tokens_sortie: int) -> None:
    _ajouter(dossier, {"fournisseur": "script", "tokens_entree": tokens_entree, "tokens_sortie": tokens_sortie})


def enregistrer_voix(dossier: Path, nb_caracteres: int) -> None:
    _ajouter(dossier, {"fournisseur": "voix", "caracteres": nb_caracteres})


def enregistrer_images(dossier: Path, nb_megapixels: float) -> None:
    _ajouter(dossier, {"fournisseur": "images", "megapixels": nb_megapixels})


def deverser_script(dossier: Path, accumulateur: list[tuple[int, int]]) -> None:
    """Persiste dans cout.json les appels script accumulés en mémoire (une génération de
    script peut avoir lieu avant qu'un dossier n'existe, PLAN Phase 1 P1-C3 : une
    production abandonnée ne crée jamais de fichier) puis vide l'accumulateur, pour ne
    jamais compter deux fois le même appel si cette fonction est rappelée."""
    for tokens_entree, tokens_sortie in accumulateur:
        enregistrer_script(dossier, tokens_entree, tokens_sortie)
    accumulateur.clear()


def cout_total_eur(dossier: Path) -> float:
    """Somme de toutes les entrées de cout.json (tous les lancements confondus),
    convertie en euros au taux configuré — toujours une estimation."""
    total_usd = 0.0
    for entree in _charger(dossier):
        if entree["fournisseur"] == "script":
            total_usd += entree["tokens_entree"] * config.PRIX_SCRIPT_ENTREE_USD_PAR_TOKEN
            total_usd += entree["tokens_sortie"] * config.PRIX_SCRIPT_SORTIE_USD_PAR_TOKEN
        elif entree["fournisseur"] == "voix":
            total_usd += entree["caracteres"] * config.PRIX_VOIX_USD_PAR_CARACTERE
        elif entree["fournisseur"] == "images":
            total_usd += entree["megapixels"] * config.PRIX_IMAGE_USD_PAR_MEGAPIXEL
    return total_usd * config.TAUX_USD_VERS_EUR
