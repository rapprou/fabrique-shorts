import pytest

from fabrique.cli import main, parse_args


def test_sujet_vide_retourne_erreur(capsys):
    code = main(["--sujet", "   "])
    assert code == 1
    assert "vide" in capsys.readouterr().err


def test_sujet_requis():
    with pytest.raises(SystemExit):
        parse_args([])
