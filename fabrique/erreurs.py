"""Catégorisation des erreurs fournisseur et relance bornée (PLAN Phase 6, P6-C5)."""

import time
from typing import Callable, TypeVar

from fabrique.logs import FournisseurError

T = TypeVar("T")

# 3 tentatives au total (1 essai + 2 relances), attente progressive entre les essais —
# jamais pour une erreur permanente (clé invalide, quota épuisé).
NB_TENTATIVES_MAX = 3
DELAIS_SECONDES: tuple[float, ...] = (1.0, 3.0)


def _code_statut(exc: Exception) -> int | None:
    """Code HTTP porté par l'exception, qu'elle vienne du SDK Anthropic
    (`exc.status_code`) ou de `requests` (`exc.response.status_code`) — None si
    l'exception ne porte aucune réponse (ex. panne réseau, délai dépassé)."""
    code = getattr(exc, "status_code", None)
    if code is not None:
        return code
    reponse = getattr(exc, "response", None)
    if reponse is not None:
        return getattr(reponse, "status_code", None)
    return None


def categoriser_erreur(exc: Exception) -> str:
    """"transitoire" (réseau, 429, 5xx — relance automatique) ; "cle_invalide" (401/403) ;
    "quota_epuise" (402) ; "autre" (tout le reste, pas de relance, message générique)."""
    code = _code_statut(exc)
    if code is None:
        return "transitoire"
    if code == 402:
        return "quota_epuise"
    if code in (401, 403):
        return "cle_invalide"
    if code == 429 or 500 <= code < 600:
        return "transitoire"
    return "autre"


def appeler_avec_tentatives(appel: Callable[[], T], fournisseur: str, etape: str) -> T:
    """Exécute `appel` (fonction sans argument) avec au plus NB_TENTATIVES_MAX essais —
    seules les erreurs "transitoires" sont relancées, avec une attente progressive
    (DELAIS_SECONDES). Une FournisseurError déjà levée par `appel` (ex. filtre de
    sécurité fal.ai) est toujours propagée immédiatement, sans relance ni recatégorisation."""
    for tentative in range(NB_TENTATIVES_MAX):
        try:
            return appel()
        except FournisseurError:
            raise
        except Exception as exc:
            categorie = categoriser_erreur(exc)
            derniere_tentative = tentative == NB_TENTATIVES_MAX - 1
            if categorie != "transitoire" or derniere_tentative:
                raise FournisseurError(fournisseur, etape, str(exc), categorie=categorie) from exc
            time.sleep(DELAIS_SECONDES[tentative])
    raise AssertionError("boucle de tentatives terminée sans résultat")  # jamais atteint
