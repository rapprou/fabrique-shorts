import pytest

from fabrique.cli import main, parse_args


def test_sujet_vide_retourne_erreur(capsys):
    code = main(["--sujet", "   "])
    assert code == 1
    assert "vide" in capsys.readouterr().err


def test_sujet_requis():
    with pytest.raises(SystemExit):
        parse_args([])


def test_sujet_non_requis_avec_lister_voix():
    args = parse_args(["--lister-voix"])
    assert args.lister_voix is True


def test_lister_voix_affiche_la_liste_et_ne_requiert_pas_de_sujet(capsys):
    code = main(["--lister-voix"])
    assert code == 0
    sortie = capsys.readouterr().out
    assert "fr-FR-Standard-A" in sortie


def test_duree_hors_bornes_retourne_erreur(capsys):
    code = main(["--sujet", "les abeilles", "--duree", "5"])
    assert code == 1
    assert "durée" in capsys.readouterr().err.lower()


def test_duree_trop_longue_retourne_erreur(capsys):
    code = main(["--sujet", "les abeilles", "--duree", "90"])
    assert code == 1
    assert "durée" in capsys.readouterr().err.lower()
