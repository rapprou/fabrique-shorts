"""Garde-fou : bloque tout accès réseau réel pendant les tests.

Un oubli de mock a déjà laissé passer de vrais appels à l'API Anthropic pendant une
exécution de la suite (coût réel, bien que faible). Ce fixture autouse fait échouer
immédiatement tout test qui tenterait une connexion réseau non mockée, plutôt que de
la laisser aboutir en silence.
"""

import socket

import pytest


class AccesReseauBloqueError(RuntimeError):
    pass


def _connexion_bloquee(*args, **kwargs):
    raise AccesReseauBloqueError(
        "Accès réseau bloqué pendant les tests — un test ne doit jamais appeler un vrai "
        "fournisseur. Mock l'appel réseau concerné (requests.post/get, le client Anthropic, etc.)."
    )


@pytest.fixture(autouse=True)
def bloquer_acces_reseau(monkeypatch):
    monkeypatch.setattr(socket.socket, "connect", _connexion_bloquee)
    monkeypatch.setattr(socket, "create_connection", _connexion_bloquee)


@pytest.fixture(autouse=True)
def cles_api_par_defaut(monkeypatch):
    """Clés fictives par défaut pour tous les tests (PLAN Phase 6) : la vérification des
    3 clés au démarrage de main() ne doit jamais dépendre d'un .env local — un test qui
    veut vérifier le cas « clé manquante » écrase explicitement l'une d'elles."""
    monkeypatch.setattr("fabrique.config.ANTHROPIC_API_KEY", "fausse-cle-anthropic")
    monkeypatch.setattr("fabrique.config.GOOGLE_TTS_API_KEY", "fausse-cle-google")
    monkeypatch.setattr("fabrique.config.FAL_KEY", "fausse-cle-fal")


@pytest.fixture(autouse=True)
def pas_de_vrai_sleep(monkeypatch):
    """Aucune tentative fournisseur ne doit vraiment attendre pendant les tests (PLAN
    Phase 6, « aucun vrai sleep ») — un test dédié à la relance peut toujours vérifier
    les délais via les arguments d'appel du mock."""
    monkeypatch.setattr("fabrique.erreurs.time.sleep", lambda secondes: None)
