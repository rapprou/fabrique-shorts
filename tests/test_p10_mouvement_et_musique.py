"""PLAN Phase 10 : câblage CLI du mouvement (Ken Burns, --sans-mouvement) et de la
musique de fond (--musique, --sans-musique, licences, rappel)."""

from contextlib import ExitStack
from unittest.mock import MagicMock, patch

from fabrique.cli import main, parse_args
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
