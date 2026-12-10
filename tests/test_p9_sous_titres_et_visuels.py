"""PLAN Phase 9 : câblage CLI de l'option sans sous-titres, de la position et du style
(P9-C1 à C5), et du rappel YouTube Studio pour les images OpenAI (P9-C8). P9-C6
(consigne VISUEL) est couvert dans tests/test_script.py, P9-C7 (repli couleur) dans
tests/test_mise_en_page.py, à côté des modules qu'ils vérifient."""

import pytest
from contextlib import ExitStack
from unittest.mock import MagicMock, patch

from fabrique import video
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


# --- parse_args : nouveaux réglages -------------------------------------------------


def test_parse_args_sans_sous_titres_absent_par_defaut():
    args = parse_args(["--sujet", "les abeilles du jardin"])
    assert args.sans_sous_titres is False


def test_parse_args_position_sous_titre_defaut_bas():
    args = parse_args(["--sujet", "les abeilles du jardin"])
    assert args.position_sous_titre == video.POSITION_PAR_DEFAUT == "bas"


def test_parse_args_style_sous_titre_defaut():
    args = parse_args(["--sujet", "les abeilles du jardin"])
    assert args.style_sous_titre == video.STYLE_PAR_DEFAUT == "defaut"


def test_parse_args_position_sous_titre_invalide_refusee():
    with pytest.raises(SystemExit):
        parse_args(["--sujet", "les abeilles du jardin", "--position-sous-titre", "milieu"])


def test_parse_args_style_sous_titre_invalide_refuse():
    with pytest.raises(SystemExit):
        parse_args(["--sujet", "les abeilles du jardin", "--style-sous-titre", "bidule"])


def test_parse_args_lister_styles_sous_titre_ne_requiert_pas_de_sujet():
    args = parse_args(["--lister-styles-sous-titre"])
    assert args.lister_styles_sous_titre is True


# --- --lister-styles-sous-titre -----------------------------------------------------


def test_lister_styles_sous_titre_affiche_les_styles_et_quitte(capsys):
    code = main(["--lister-styles-sous-titre"])
    assert code == 0
    sortie = capsys.readouterr().out
    assert "defaut" in sortie
    assert "contraste" in sortie


# --- P9-C1 : sans sous-titres --------------------------------------------------------


def test_sans_sous_titres_propage_a_assembler_video(tmp_path, monkeypatch):
    code, assembler_mock = _lancer_main_mocke(
        tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin", "--sans-sous-titres"]
    )
    assert code == 0
    _, kwargs = assembler_mock.call_args
    assert kwargs["sous_titres_actifs"] is False


def test_sous_titres_actifs_par_defaut_sans_loption(tmp_path, monkeypatch):
    code, assembler_mock = _lancer_main_mocke(tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin"])
    assert code == 0
    _, kwargs = assembler_mock.call_args
    assert kwargs["sous_titres_actifs"] is True


# --- P9-C3 : position ----------------------------------------------------------------


def test_position_sous_titre_haut_propage_a_assembler_video(tmp_path, monkeypatch):
    code, assembler_mock = _lancer_main_mocke(
        tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin", "--position-sous-titre", "haut"]
    )
    assert code == 0
    _, kwargs = assembler_mock.call_args
    assert kwargs["position_sous_titre"] == "haut"


def test_position_sous_titre_bas_par_defaut(tmp_path, monkeypatch):
    code, assembler_mock = _lancer_main_mocke(tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin"])
    assert code == 0
    _, kwargs = assembler_mock.call_args
    assert kwargs["position_sous_titre"] == "bas"


# --- P9-C4/C5 : style ----------------------------------------------------------------


def test_style_sous_titre_contraste_propage_a_assembler_video(tmp_path, monkeypatch):
    code, assembler_mock = _lancer_main_mocke(
        tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin", "--style-sous-titre", "contraste"]
    )
    assert code == 0
    _, kwargs = assembler_mock.call_args
    assert kwargs["style"] == "contraste"


def test_style_sous_titre_defaut_par_defaut(tmp_path, monkeypatch):
    code, assembler_mock = _lancer_main_mocke(tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin"])
    assert code == 0
    _, kwargs = assembler_mock.call_args
    assert kwargs["style"] == "defaut"


# --- P9-C8 : rappel YouTube Studio ----------------------------------------------------


def test_rappel_youtube_studio_affiche_si_image_provider_openai(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("fabrique.cli.config.IMAGE_PROVIDER", "openai")
    monkeypatch.setattr("fabrique.cli.config.OPENAI_API_KEY", "une-cle")
    code, _ = _lancer_main_mocke(tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin"])
    assert code == 0
    sortie = capsys.readouterr().out
    assert "contenu généré par IA" in sortie
    assert "YouTube Studio" in sortie


def test_rappel_youtube_studio_absent_si_image_provider_fal_par_defaut(tmp_path, monkeypatch, capsys):
    code, _ = _lancer_main_mocke(tmp_path, monkeypatch, ["--sujet", "les abeilles du jardin"])
    assert code == 0
    sortie = capsys.readouterr().out
    assert "YouTube Studio" not in sortie
