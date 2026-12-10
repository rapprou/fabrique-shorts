from unittest.mock import patch

from fabrique.script import Plan

# TEXTE_SCRIPT_TROP_LONG : 90 mots, mesuré à 45.0s (duree_audio) -> débit réel 2.0 mots/s
# pour cette voix. TEXTE_SCRIPT_CORRIGE : 60 mots, soit 30s à ce débit réel (et non au
# débit générique MOTS_PAR_SECONDE=3.0) : passe le contrôle de durée ESTIMÉE avant
# affichage (_script_fiable) sans déclencher de régénération supplémentaire ; seul le
# contrôle de durée MESURÉE sur la voix (duree_audio, objet de ces tests) doit jouer un
# rôle ici.
TEXTE_SCRIPT_TROP_LONG = "Script trop long " + " ".join(["mot"] * 87) + "."
TEXTE_SCRIPT_CORRIGE = "Script corrigé " + " ".join(["mot"] * 58) + "."

PLANS_INITIAUX = [Plan(numero=1, texte=TEXTE_SCRIPT_TROP_LONG, visuel="Un bloc bleu.")]
PLANS_CORRIGES = [Plan(numero=1, texte=TEXTE_SCRIPT_CORRIGE, visuel="Un bloc vert.")]


def test_duree_hors_tolerance_regenere_le_script_et_revalide_avant_la_voix(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_INITIAUX),
        # Validation initiale, puis validation du script corrigé.
        patch("fabrique.cli.demander_validation", side_effect=["v", "v"]),
        patch("fabrique.cli.corriger_script_pour_duree", return_value=PLANS_CORRIGES) as correction_mock,
        patch("fabrique.cli.corriger_script_mots") as correction_mots_mock,  # filet de sécurité
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}) as voix_mock,
        # Premier essai : 45s (hors tolérance pour une cible de 30s) ; après correction : 30s (dans la tolérance).
        patch("fabrique.cli.duree_audio", side_effect=[45.0, 30.0]),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i1.png"}) as images_mock,
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    correction_mock.assert_called_once()
    _, kwargs = correction_mock.call_args
    # corriger_script_pour_duree(sujet, plans, duree_visee, duree_mesuree)
    assert correction_mock.call_args.args[2] == 30
    assert correction_mock.call_args.args[3] == 45.0

    assert voix_mock.call_count == 2, "la voix doit être régénérée une fois après correction"
    assert images_mock.call_count == 1, "les images ne doivent être générées qu'une fois la durée dans la tolérance"

    sortie = capsys.readouterr().out
    assert "Script corrigé" in sortie  # le script corrigé a bien été réaffiché pour validation
    correction_mots_mock.assert_not_called()


def test_duree_toujours_hors_tolerance_apres_correction_arrete_sans_image_ni_video(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_INITIAUX),
        patch("fabrique.cli.demander_validation", side_effect=["v", "v"]),
        patch("fabrique.cli.corriger_script_pour_duree", return_value=PLANS_CORRIGES),
        patch("fabrique.cli.corriger_script_mots") as correction_mots_mock,  # filet de sécurité
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}),
        # Hors tolérance avant ET après la correction.
        patch("fabrique.cli.duree_audio", side_effect=[45.0, 44.0]),
        patch("fabrique.cli.generer_images_pour_plans") as images_mock,
        patch("fabrique.cli.assembler_video") as video_mock,
        patch("fabrique.cli.verifier_licences_musique"),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 1
    erreur = capsys.readouterr().err
    assert "hors tolérance" in erreur
    images_mock.assert_not_called()
    video_mock.assert_not_called()
    correction_mots_mock.assert_not_called()
    assert list(tmp_path.glob("**/video.mp4")) == []


def test_abandon_pendant_la_validation_du_script_corrige_arrete_proprement(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_INITIAUX),
        # Validation initiale, puis abandon sur le script corrigé.
        patch("fabrique.cli.demander_validation", side_effect=["v", "a"]),
        patch("fabrique.cli.corriger_script_pour_duree", return_value=PLANS_CORRIGES),
        patch("fabrique.cli.corriger_script_mots") as correction_mots_mock,  # filet de sécurité
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}) as voix_mock,
        patch("fabrique.cli.duree_audio", return_value=45.0),
        patch("fabrique.cli.generer_images_pour_plans") as images_mock,
        patch("fabrique.cli.verifier_licences_musique"),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    assert "abandonnée" in capsys.readouterr().out
    assert voix_mock.call_count == 1, "pas de nouvelle génération de voix après abandon"
    images_mock.assert_not_called()
    correction_mots_mock.assert_not_called()
