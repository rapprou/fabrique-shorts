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
