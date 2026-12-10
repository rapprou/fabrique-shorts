from unittest.mock import patch

from fabrique.script import Plan

# ~90 mots (MOTS_PAR_SECONDE=3.0 -> ~30s estimées, dans la tolérance par défaut) : évite
# de solliciter le mécanisme de régénération de script, hors sujet pour ce test.
PLANS_EXEMPLE = [Plan(numero=1, texte="Un plan " + " ".join(["mot"] * 88) + ".")]


def test_voix_demandee_est_transmise_a_la_generation_de_voix(tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE),
        patch("fabrique.cli.corriger_script_mots") as correction_mots_mock,  # filet de sécurité
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch(
            "fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}
        ) as voix_mock,
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin", "--voix", "fr-FR-Standard-B"])

    assert code == 0
    voix_mock.assert_called_once()
    assert voix_mock.call_args.args[2] == "fr-FR-Standard-B"
    correction_mots_mock.assert_not_called()
