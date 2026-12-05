"""P2-C4 : le script est régénéré silencieusement AVANT d'être affiché si sa durée
estimée est hors tolérance, au plus 2 fois, sans générer de voix. S'il reste hors
tolérance après ces tentatives, il est quand même affiché, avec un avertissement clair.
Couvre 15, 30 et 60 secondes."""

from unittest.mock import patch

import pytest

from fabrique import config
from fabrique.script import Plan


def _plans_de_n_mots(n: int, visuel: str = "Un bureau.") -> list[Plan]:
    texte = " ".join(["mot"] * n) + "."
    return [Plan(numero=1, texte=texte, visuel=visuel)]


@pytest.mark.parametrize("duree", [15, 30, 60])
def test_duree_estimee_hors_tolerance_est_regeneree_silencieusement_avant_affichage(
    duree, tmp_path, capsys, monkeypatch
):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    budget = config.budget_mots(duree)
    plans_trop_longs = _plans_de_n_mots(budget * 3)  # largement hors tolérance
    plans_corrects = _plans_de_n_mots(budget)  # dans la tolérance

    with (
        patch("fabrique.cli.generer_script", side_effect=[plans_trop_longs, plans_corrects]) as script_mock,
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}) as voix_mock,
        patch("fabrique.cli.duree_audio", return_value=float(duree)),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles", "--duree", str(duree)])

    assert code == 0
    assert script_mock.call_count == 2, "une seule régénération silencieuse attendue ici"
    voix_mock.assert_called_once()  # la voix n'est générée que pour le script finalement affiché

    sortie = capsys.readouterr().out
    assert "Avertissement" not in sortie  # la tolérance est atteinte avant d'épuiser les essais
    assert "Script proposé" in sortie


@pytest.mark.parametrize("duree", [15, 30, 60])
def test_duree_toujours_hors_tolerance_est_affichee_avec_avertissement(duree, tmp_path, capsys, monkeypatch):
    # Garde-fou : pas de boucle infinie. Après le nombre maximal de régénérations
    # silencieuses, le script est montré quand même, avec un avertissement clair.
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    budget = config.budget_mots(duree)
    plans_toujours_trop_longs = _plans_de_n_mots(budget * 3)

    with (
        patch("fabrique.cli.generer_script", return_value=plans_toujours_trop_longs) as script_mock,
        patch("fabrique.cli.demander_validation", return_value="a"),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles", "--duree", str(duree)])

    assert code == 0
    # 1 essai initial + 2 régénérations silencieuses au plus = 3 appels maximum.
    assert script_mock.call_count == 3
    sortie = capsys.readouterr().out
    assert "Avertissement" in sortie
    assert "hors tolérance" in sortie
    assert "abandonnée" in sortie


@pytest.mark.parametrize("duree", [15, 30, 60])
def test_duree_dans_la_tolerance_des_le_premier_essai_nest_pas_regeneree(duree, tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    budget = config.budget_mots(duree)
    plans_ok = _plans_de_n_mots(budget)

    with (
        patch("fabrique.cli.generer_script", return_value=plans_ok) as script_mock,
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}),
        patch("fabrique.cli.duree_audio", return_value=float(duree)),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles", "--duree", str(duree)])

    assert code == 0
    script_mock.assert_called_once()


def test_script_tronque_est_regenere_et_jamais_affiche(tmp_path, capsys, monkeypatch):
    from fabrique.script import ScriptTronqueError

    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    plan_correct = _plans_de_n_mots(config.budget_mots(30))

    with (
        patch(
            "fabrique.cli.generer_script",
            side_effect=[ScriptTronqueError([Plan(numero=1, texte="Phrase inache", visuel="")]), plan_correct],
        ) as script_mock,
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}),
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles"])

    assert code == 0
    assert script_mock.call_count == 2
    sortie = capsys.readouterr().out
    assert "Phrase inache" not in sortie  # le script tronqué n'est jamais montré


def test_script_toujours_tronque_arrete_proprement_sans_jamais_afficher(tmp_path, capsys, monkeypatch):
    from fabrique.script import ScriptTronqueError

    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with patch(
        "fabrique.cli.generer_script",
        side_effect=ScriptTronqueError([Plan(numero=1, texte="Phrase inache", visuel="")]),
    ) as script_mock:
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles"])

    assert code == 1
    assert script_mock.call_count == 3  # 1 essai initial + 2 régénérations, jamais affiché
    erreur = capsys.readouterr().err
    assert "Anthropic (script)" in erreur
    assert "Phrase inache" not in erreur
