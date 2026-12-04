"""P2-C4 corrigé : budget de mots + plafond de plans donnés dès le premier essai, et
contrôle du nombre de mots avant affichage (régénération silencieuse si nettement hors
budget, sans générer de voix). Couvre 15, 30 et 60 secondes."""

import pytest
from unittest.mock import patch

from fabrique import config
from fabrique.script import Plan


def _plans_de_n_mots(n: int) -> list[Plan]:
    texte = " ".join(["mot"] * n)
    return [Plan(numero=1, texte=texte, visuel="Un bureau.")]


@pytest.mark.parametrize("duree", [15, 30, 60])
def test_script_nettement_trop_long_est_regenere_silencieusement_avant_affichage(duree, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    budget = config.budget_mots(duree)
    plans_trop_longs = _plans_de_n_mots(int(budget * 2))  # largement > seuil de 1.5x
    plans_corrects = _plans_de_n_mots(int(budget * 0.8))  # dans le budget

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
    assert script_mock.call_count == 2, "le script trop long doit déclencher une seule régénération silencieuse"
    # La voix n'est générée qu'une fois, pour le script finalement affiché et validé.
    voix_mock.assert_called_once()

    sortie = capsys.readouterr().out
    assert "mot " * int(budget * 2) not in sortie  # la version trop longue n'a jamais été montrée
    assert "Script proposé" in sortie


@pytest.mark.parametrize("duree", [15, 30, 60])
def test_script_toujours_trop_long_apres_le_plafond_est_quand_meme_affiche(duree, tmp_path, capsys, monkeypatch):
    # Garde-fou : pas de boucle infinie d'appels silencieux. Après le nombre maximal de
    # régénérations silencieuses, le script est montré tel quel pour que l'utilisateur
    # puisse réécrire ou abandonner lui-même.
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    budget = config.budget_mots(duree)
    plans_toujours_trop_longs = _plans_de_n_mots(int(budget * 2))

    with (
        patch("fabrique.cli.generer_script", return_value=plans_toujours_trop_longs) as script_mock,
        patch("fabrique.cli.demander_validation", return_value="a"),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles", "--duree", str(duree)])

    assert code == 0
    # 1 appel initial + 2 régénérations silencieuses au plus = 3 appels maximum.
    assert script_mock.call_count == 3
    assert "abandonnée" in capsys.readouterr().out


@pytest.mark.parametrize("duree", [15, 30, 60])
def test_script_dans_le_budget_des_le_premier_essai_nest_pas_regenere(duree, tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    budget = config.budget_mots(duree)
    plans_ok = _plans_de_n_mots(int(budget * 0.8))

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
