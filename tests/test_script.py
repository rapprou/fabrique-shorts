from unittest.mock import MagicMock, patch

import pytest

from fabrique.logs import FournisseurError
from fabrique.script import Plan, _parser_plans, generer_script, reecrire_script

TEXTE_EXEMPLE = """PLAN 1: Les abeilles parlent un langage secret.
PLAN 2: Elles dansent pour indiquer où trouver des fleurs.
PLAN 3: Ce langage a été décrypté par les scientifiques."""


def _fausse_reponse(texte: str) -> MagicMock:
    bloc = MagicMock()
    bloc.text = texte
    reponse = MagicMock()
    reponse.content = [bloc]
    return reponse


def test_parser_plans_decoupe_correctement():
    plans = _parser_plans(TEXTE_EXEMPLE)
    assert len(plans) == 3
    assert plans[0] == Plan(numero=1, texte="Les abeilles parlent un langage secret.")


def test_generer_script_sujet_vide_leve_erreur():
    with pytest.raises(ValueError):
        generer_script("   ")


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_generer_script_appelle_anthropic_et_retourne_des_plans(anthropic_cls):
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(TEXTE_EXEMPLE)

    plans = generer_script("les abeilles")

    assert len(plans) == 3
    anthropic_cls.return_value.messages.create.assert_called_once()


@patch("fabrique.script.config.ANTHROPIC_API_KEY", None)
def test_generer_script_sans_cle_leve_fournisseur_error():
    with pytest.raises(FournisseurError):
        generer_script("les abeilles")


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_appel_qui_echoue_leve_fournisseur_error_sans_stack_trace_brute(anthropic_cls):
    anthropic_cls.return_value.messages.create.side_effect = RuntimeError("panne réseau")

    with pytest.raises(FournisseurError):
        generer_script("les abeilles")


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_reecrire_script_redemande_un_script(anthropic_cls):
    autre_texte = "PLAN 1: Nouvelle version.\nPLAN 2: Encore meilleure."
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(autre_texte)

    plans_precedents = [Plan(numero=1, texte="ancien texte")]
    nouveaux_plans = reecrire_script("les abeilles", plans_precedents)

    assert len(nouveaux_plans) == 2
    assert nouveaux_plans[0].texte == "Nouvelle version."
