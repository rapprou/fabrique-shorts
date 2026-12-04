import json
from unittest.mock import patch

from fabrique.script import Plan

PLANS_EXEMPLE = [Plan(numero=1, texte="Un plan"), Plan(numero=2, texte="Un autre plan")]


def _patches_bout_en_bout(chemin_sortie_attendu):
    def fausse_assembler_video(plans, chemins_images, chemins_voix, chemin_musique, chemin_sortie):
        chemin_sortie.write_bytes(b"faux-mp4")
        return chemin_sortie

    return [
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE),
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: "voix1", 2: "voix2"}),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: "img1", 2: "img2"}),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.assembler_video", side_effect=fausse_assembler_video),
    ]


def test_valider_le_script_produit_une_video_et_affiche_le_chemin(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    patches = _patches_bout_en_bout(None)
    with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5]:
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles"])

    assert code == 0
    sortie = capsys.readouterr().out
    assert "Vidéo produite :" in sortie
    fichiers_produits = list(tmp_path.glob("*/video.mp4"))
    assert len(fichiers_produits) == 1
    assert fichiers_produits[0].exists()

    dossier = fichiers_produits[0].parent
    script_sauvegarde = json.loads((dossier / "script.json").read_text(encoding="utf-8"))
    assert script_sauvegarde == [
        {"numero": 1, "texte": "Un plan"},
        {"numero": 2, "texte": "Un autre plan"},
    ]


def test_deux_productions_du_meme_sujet_ne_s_ecrasent_pas(tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    patches = _patches_bout_en_bout(None)
    from fabrique.cli import main

    with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5]:
        main(["--sujet", "même sujet"])
        main(["--sujet", "même sujet"])

    fichiers_produits = list(tmp_path.glob("*/video.mp4"))
    assert len(fichiers_produits) == 2


def test_abandonner_le_script_ne_produit_aucune_video(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE),
        patch("fabrique.cli.demander_validation", return_value="a"),
        patch("fabrique.cli.generer_voix_pour_plans") as voix_mock,
        patch("fabrique.cli.generer_images_pour_plans") as images_mock,
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles"])

    assert code == 0
    assert "abandonnée" in capsys.readouterr().out
    voix_mock.assert_not_called()
    images_mock.assert_not_called()
    assert list(tmp_path.glob("**/video.mp4")) == []
