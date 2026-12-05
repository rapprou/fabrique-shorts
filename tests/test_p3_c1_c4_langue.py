"""P3-C1 à P3-C4 : langue configurable (français par défaut, espagnol d'Espagne en
option). P3-C4 : une voix incohérente avec la langue demandée est refusée avant tout
appel fournisseur (ni script, ni voix, ni image)."""
from unittest.mock import patch

from fabrique.script import Plan

# ~90 mots (MOTS_PAR_SECONDE=3.0 -> ~30s estimées, dans la tolérance par défaut) : évite
# de solliciter le mécanisme de régénération de script, hors sujet pour ces tests.
PLANS_EXEMPLE_FR = [Plan(numero=1, texte="Un plan " + " ".join(["mot"] * 88) + ".")]
PLANS_EXEMPLE_ES = [Plan(numero=1, texte="Un plan " + " ".join(["palabra"] * 88) + ".")]


def test_p3_c1_production_en_espagnol_transmet_la_langue_au_script(tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE_ES) as script_mock,
        patch("fabrique.cli.corriger_script_mots") as correction_mots_mock,  # filet de sécurité
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}),
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "las abejas", "--langue", "es"])

    assert code == 0
    script_mock.assert_called_once()
    assert script_mock.call_args.args[2] == "es"
    correction_mots_mock.assert_not_called()


def test_p3_c2_production_en_espagnol_utilise_la_voix_espagnole_par_defaut(tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE_ES),
        patch("fabrique.cli.corriger_script_mots") as correction_mots_mock,
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}) as voix_mock,
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "las abejas", "--langue", "es"])

    assert code == 0
    voix_mock.assert_called_once()
    assert voix_mock.call_args.args[2] == "es-ES-Standard-E"
    correction_mots_mock.assert_not_called()


def test_p3_c3_sans_langue_precisee_le_francais_reste_inchange(tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE_FR) as script_mock,
        patch("fabrique.cli.corriger_script_mots") as correction_mots_mock,
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}) as voix_mock,
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles"])

    assert code == 0
    assert script_mock.call_args.args[2] == "fr"
    assert voix_mock.call_args.args[2] == "fr-FR-Standard-A"
    correction_mots_mock.assert_not_called()


def test_p3_c4_voix_incoherente_avec_la_langue_est_refusee_avant_tout_appel(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with (
        patch("fabrique.cli.generer_script") as script_mock,
        patch("fabrique.cli.generer_voix_pour_plans") as voix_mock,
        patch("fabrique.cli.generer_images_pour_plans") as images_mock,
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles", "--langue", "es", "--voix", "fr-FR-Standard-A"])

    assert code == 1
    erreur = capsys.readouterr().err
    assert "fr-FR-Standard-A" in erreur
    assert "es" in erreur
    script_mock.assert_not_called()
    voix_mock.assert_not_called()
    images_mock.assert_not_called()
