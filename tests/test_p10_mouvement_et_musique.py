"""PLAN Phase 10 : câblage CLI du mouvement (Ken Burns, --sans-mouvement) et de la
musique de fond (--musique, --sans-musique, licences, rappel)."""

from contextlib import ExitStack
from unittest.mock import MagicMock, patch

import pytest

from fabrique.cli import main, parse_args
from fabrique.music import PisteIntrouvableError, PisteSansLicenceError
from fabrique.script import Plan

PLANS_EXEMPLE = [Plan(numero=1, texte="Un plan " + " ".join(["mot"] * 88) + ".", visuel="Une tasse.")]


def _patches_bout_en_bout():
    assembler_mock = MagicMock(side_effect=lambda *a, **k: a[4].write_bytes(b"faux-mp4") or a[4])
    return assembler_mock, [
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE),
        patch("fabrique.cli.corriger_script_mots"),
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: "voix1"}),
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: "img1"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
    ]


def _lancer_main_mocke(tmp_path, monkeypatch, argv, assembler_mock=None, patches=None):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    if assembler_mock is None:
        assembler_mock, patches = _patches_bout_en_bout()
    with ExitStack() as pile:
        for p in patches:
            pile.enter_context(p)
        pile.enter_context(patch("fabrique.cli.assembler_video", assembler_mock))
        code = main(argv)
    return code, assembler_mock


# --- parse_args ----------------------------------------------------------------------


def test_parse_args_sans_mouvement_absent_par_defaut():
    args = parse_args(["--sujet", "les abeilles du jardin"])
    assert args.sans_mouvement is False


# --- P10-C1/C2 : mouvement actif par défaut, désactivable ----------------------------


def test_mouvement_actif_par_defaut_sans_loption(tmp_path, monkeypatch):
    code, assembler_mock = _lancer_main_mocke(tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin"])
    assert code == 0
    _, kwargs = assembler_mock.call_args
    assert kwargs["mouvement_actif"] is True


def test_sans_mouvement_propage_a_assembler_video(tmp_path, monkeypatch):
    code, assembler_mock = _lancer_main_mocke(
        tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin", "--sans-mouvement"]
    )
    assert code == 0
    _, kwargs = assembler_mock.call_args
    assert kwargs["mouvement_actif"] is False


# --- Choix explicite de la musique (PLAN Phase 10, --musique/--sans-musique) ---------


def _lancer_avec_musique_mock(tmp_path, monkeypatch, argv, musique_mock):
    assembler_mock, patches = _patches_bout_en_bout()
    patches[7] = patch("fabrique.cli.choisir_musique", musique_mock)
    return _lancer_main_mocke(tmp_path, monkeypatch, argv, assembler_mock, patches)


def test_parse_args_musique_absente_par_defaut():
    args = parse_args(["--sujet", "les abeilles du jardin"])
    assert args.musique is None
    assert args.sans_musique is False


def test_parse_args_musique_et_sans_musique_mutuellement_exclusifs():
    with pytest.raises(SystemExit):
        parse_args(["--sujet", "les abeilles du jardin", "--musique", "ambiance", "--sans-musique"])


def test_sans_musique_najamais_appelle_choisir_musique(tmp_path, monkeypatch):
    musique_mock = MagicMock(side_effect=AssertionError("ne doit pas être appelé avec --sans-musique"))
    code, assembler_mock = _lancer_avec_musique_mock(
        tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin", "--sans-musique"], musique_mock
    )
    assert code == 0
    musique_mock.assert_not_called()
    args, _ = assembler_mock.call_args
    assert args[3] is None  # chemin_musique, 4e argument positionnel d'assembler_video


def test_musique_nom_propage_a_choisir_musique(tmp_path, monkeypatch):
    musique_mock = MagicMock(return_value="chemin/vers/ambiance.mp3")
    code, assembler_mock = _lancer_avec_musique_mock(
        tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin", "--musique", "ambiance"], musique_mock
    )
    assert code == 0
    for appel in musique_mock.call_args_list:
        assert appel.kwargs.get("nom") == "ambiance"
    args, _ = assembler_mock.call_args
    assert args[3] == "chemin/vers/ambiance.mp3"


def test_musique_introuvable_arrete_avant_tout_appel_payant(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    with (
        patch("fabrique.cli.choisir_musique", side_effect=PisteIntrouvableError("piste « x » introuvable.")),
        patch("fabrique.cli.generer_script") as script_mock,
    ):
        code = main(["--sujet", "les abeilles du jardin", "--musique", "x"])

    assert code == 1
    script_mock.assert_not_called()
    assert "introuvable" in capsys.readouterr().err


# --- LICENCES.md : blocage avant tout appel payant (PLAN Phase 10, option b) ---------


def test_piste_sans_licence_arrete_avant_tout_appel_payant(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    with (
        patch("fabrique.cli.verifier_licences_musique", side_effect=PisteSansLicenceError("orpheline.mp3 sans licence.")),
        patch("fabrique.cli.generer_script") as script_mock,
    ):
        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 1
    script_mock.assert_not_called()
    assert "sans licence" in capsys.readouterr().err


def test_sans_musique_evite_la_verification_des_licences(tmp_path, monkeypatch):
    musique_mock = MagicMock(side_effect=AssertionError("ne doit pas être appelé avec --sans-musique"))
    assembler_mock, patches = _patches_bout_en_bout()
    patches[8] = patch("fabrique.cli.verifier_licences_musique", musique_mock)
    code, _ = _lancer_main_mocke(
        tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin", "--sans-musique"], assembler_mock, patches
    )
    assert code == 0
    musique_mock.assert_not_called()


# --- Rappel de vérification de licence (PLAN Phase 10) ------------------------------


def test_rappel_licence_affiche_si_musique_utilisee(tmp_path, monkeypatch, capsys):
    musique_mock = MagicMock(return_value="chemin/vers/ambiance.mp3")
    assembler_mock, patches = _patches_bout_en_bout()
    patches[7] = patch("fabrique.cli.choisir_musique", musique_mock)
    code, _ = _lancer_main_mocke(
        tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin"], assembler_mock, patches
    )
    assert code == 0
    assert "vérifier la licence" in capsys.readouterr().out


def test_rappel_licence_absent_sans_musique(tmp_path, monkeypatch, capsys):
    code, _ = _lancer_main_mocke(tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin"])
    assert code == 0
    assert "vérifier la licence" not in capsys.readouterr().out


def test_rappel_licence_absent_avec_sans_musique(tmp_path, monkeypatch, capsys):
    code, _ = _lancer_main_mocke(tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin", "--sans-musique"])
    assert code == 0
    assert "vérifier la licence" not in capsys.readouterr().out
