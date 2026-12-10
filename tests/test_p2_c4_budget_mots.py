"""P2-C4 : le script est régénéré silencieusement AVANT d'être affiché si sa durée
estimée est hors tolérance, au plus 2 fois, sans générer de voix. À partir de la 2e
tentative, l'ajustement reçoit le script précédent et l'écart de mots à combler
(corriger_script_mots), au lieu de repartir de zéro. Parmi toutes les tentatives, le
script le plus proche de la cible est retenu — pas forcément la dernière. S'il reste
hors tolérance après les tentatives, il est quand même affiché, avec un avertissement
clair. Couvre 15, 30 et 60 secondes."""

from unittest.mock import patch

import pytest

from fabrique import config
from fabrique.script import Plan, ScriptTronqueError


def _plans_de_n_mots(n: int, visuel: str = "Un bureau.") -> list[Plan]:
    texte = " ".join(["mot"] * n) + "."
    return [Plan(numero=1, texte=texte, visuel=visuel)]


@pytest.mark.parametrize("duree", [15, 30, 60])
def test_duree_estimee_hors_tolerance_est_ajustee_a_partir_du_script_precedent(
    duree, tmp_path, capsys, monkeypatch
):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    budget = config.budget_mots(duree)
    plans_trop_longs = _plans_de_n_mots(budget * 3)  # largement hors tolérance
    plans_corrects = _plans_de_n_mots(budget)  # dans la tolérance

    with (
        patch("fabrique.cli.generer_script", return_value=plans_trop_longs) as script_mock,
        patch("fabrique.cli.corriger_script_mots", return_value=plans_corrects) as correction_mock,
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}) as voix_mock,
        patch("fabrique.cli.duree_audio", return_value=float(duree)),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin", "--duree", str(duree)])

    assert code == 0
    # 1er essai : generer_script (mocké côté CLI). 2e essai : corriger_script_mots, avec
    # le script précédent (pas repartir de zéro) — jamais un second appel à generer_script.
    script_mock.assert_called_once()
    correction_mock.assert_called_once()
    assert correction_mock.call_args.args[1] == plans_trop_longs  # script précédent transmis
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
        patch("fabrique.cli.corriger_script_mots", return_value=plans_toujours_trop_longs) as correction_mock,
        patch("fabrique.cli.demander_validation", return_value="a"),
        patch("fabrique.cli.verifier_licences_musique"),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin", "--duree", str(duree)])

    assert code == 0
    script_mock.assert_called_once()  # 1 seul essai initial
    assert correction_mock.call_count == 2  # puis 2 ajustements incrémentaux au plus
    sortie = capsys.readouterr().out
    assert "Avertissement" in sortie
    assert "hors tolérance" in sortie
    assert "abandonnée" in sortie


@pytest.mark.parametrize("duree", [15, 30, 60])
def test_duree_dans_la_tolerance_des_le_premier_essai_nest_pas_ajustee(duree, tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    budget = config.budget_mots(duree)
    plans_ok = _plans_de_n_mots(budget)

    with (
        patch("fabrique.cli.generer_script", return_value=plans_ok) as script_mock,
        patch("fabrique.cli.corriger_script_mots") as correction_mock,
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}),
        patch("fabrique.cli.duree_audio", return_value=float(duree)),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin", "--duree", str(duree)])

    assert code == 0
    script_mock.assert_called_once()
    correction_mock.assert_not_called()


def test_garde_le_script_le_plus_proche_de_la_cible_pas_le_dernier(tmp_path, capsys, monkeypatch):
    # Point 3 : parmi les tentatives, le script le plus proche de la cible (30s) est
    # retenu, même si une tentative ultérieure est pire.
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    budget = config.budget_mots(30)

    plans_tres_loin = _plans_de_n_mots(budget * 3)  # 1er essai : très loin de la cible
    plans_proches = _plans_de_n_mots(budget)  # 2e essai (ajustement) : dans la tolérance

    with (
        patch("fabrique.cli.generer_script", return_value=plans_tres_loin),
        patch("fabrique.cli.corriger_script_mots", return_value=plans_proches),
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}),
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin", "--duree", "30"])

    assert code == 0
    sortie = capsys.readouterr().out
    # Le script affiché est bien plans_proches (dans la tolérance dès le 2e essai),
    # pas plans_tres_loin : la tolérance est atteinte avant d'épuiser les tentatives.
    assert "Avertissement" not in sortie


def test_quand_la_derniere_tentative_est_pire_la_meilleure_est_quand_meme_retenue(tmp_path, capsys, monkeypatch):
    # Cible 30s (tolérance ±5s). 1er essai très loin (100s). 2e essai (ajustement) à 40s
    # (toujours hors tolérance, mais le plus proche). 3e essai (dernier, ajustement) à
    # 50s : PIRE que le 2e. Le script affiché/retourné doit être celui du 2e essai.
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    plans_tres_loin = _plans_de_n_mots(300)  # ~100s estimées
    plans_40s = _plans_de_n_mots(120)  # ~40s estimées (le plus proche de 30s)
    plans_50s = _plans_de_n_mots(150)  # ~50s estimées (pire)

    with (
        patch("fabrique.cli.generer_script", return_value=plans_tres_loin),
        patch("fabrique.cli.corriger_script_mots", side_effect=[plans_40s, plans_50s]),
        patch("fabrique.cli.demander_validation", return_value="a"),
        patch("fabrique.cli.verifier_licences_musique"),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin", "--duree", "30"])

    assert code == 0
    sortie = capsys.readouterr().out
    assert "~40 secondes" in sortie  # le script affiché est bien celui à ~40s, pas ~50s
    assert "~50 secondes" not in sortie
    assert "durée estimée ~40s" in sortie  # l'avertissement porte aussi sur le meilleur essai


def test_script_tronque_est_regenere_et_jamais_affiche(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    plan_correct = _plans_de_n_mots(config.budget_mots(30))

    with (
        patch(
            "fabrique.cli.generer_script",
            side_effect=[ScriptTronqueError([Plan(numero=1, texte="Phrase inache", visuel="")]), plan_correct],
        ) as script_mock,
        patch("fabrique.cli.corriger_script_mots") as correction_mock,
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}),
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    assert script_mock.call_count == 2  # la troncature redemande via generer_script, pas corriger_script_mots
    correction_mock.assert_not_called()
    sortie = capsys.readouterr().out
    assert "Phrase inache" not in sortie  # le script tronqué n'est jamais montré


def test_script_toujours_tronque_arrete_proprement_sans_jamais_afficher(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with (
        patch(
            "fabrique.cli.generer_script",
            side_effect=ScriptTronqueError([Plan(numero=1, texte="Phrase inache", visuel="")]),
        ) as script_mock,
        patch("fabrique.cli.corriger_script_mots") as correction_mock,
        patch("fabrique.cli.verifier_licences_musique"),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 1
    assert script_mock.call_count == 3  # 1 essai initial + 2 régénérations, jamais affiché
    correction_mock.assert_not_called()
    erreur = capsys.readouterr().err
    assert "Anthropic (script)" in erreur
    assert "Phrase inache" not in erreur
