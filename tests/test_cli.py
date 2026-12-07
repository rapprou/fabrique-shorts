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


def test_lister_voix_sans_langue_ne_montre_que_le_francais(capsys):
    code = main(["--lister-voix"])
    assert code == 0
    sortie = capsys.readouterr().out
    assert "es-ES" not in sortie


def test_lister_voix_es_ne_montre_que_l_espagnol(capsys):
    code = main(["--lister-voix", "--langue", "es"])
    assert code == 0
    sortie = capsys.readouterr().out
    assert "es-ES-Standard-E" in sortie
    assert "fr-FR" not in sortie


def test_nouveau_absent_par_defaut():
    args = parse_args(["--sujet", "les abeilles du jardin"])
    assert args.nouveau is False


def test_nouveau_active_avec_le_flag():
    args = parse_args(["--sujet", "les abeilles du jardin", "--nouveau"])
    assert args.nouveau is True


def test_langue_invalide_retourne_erreur():
    with pytest.raises(SystemExit):
        parse_args(["--sujet", "les abeilles du jardin", "--langue", "de"])


def test_duree_hors_bornes_retourne_erreur(capsys):
    code = main(["--sujet", "les abeilles du jardin", "--duree", "5"])
    assert code == 1
    assert "durée" in capsys.readouterr().err.lower()


def test_duree_trop_longue_retourne_erreur(capsys):
    code = main(["--sujet", "les abeilles du jardin", "--duree", "90"])
    assert code == 1
    assert "durée" in capsys.readouterr().err.lower()
