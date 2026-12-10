from unittest.mock import patch

from fabrique.script import Plan

# ~90 mots (MOTS_PAR_SECONDE=3.0 -> ~30s estimées, dans la tolérance par défaut) : évite
# de solliciter le mécanisme de régénération de script, hors sujet pour ce test.
PLANS_EXEMPLE = [Plan(numero=1, texte="Un plan " + " ".join(["mot"] * 88) + ".")]


def test_image_refusee_arrete_sans_assembler_ni_video(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE),
        patch("fabrique.cli.corriger_script_mots") as correction_mots_mock,  # filet de sécurité
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}),
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=False),
        patch("fabrique.cli.choisir_musique") as musique_mock,
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video") as video_mock,
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    assert "refusée" in capsys.readouterr().out
    musique_mock.assert_not_called()
    video_mock.assert_not_called()
    correction_mots_mock.assert_not_called()
    assert list(tmp_path.glob("**/video.mp4")) == []
