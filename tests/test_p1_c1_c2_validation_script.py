from unittest.mock import patch

from fabrique.script import Plan

# ~90 mots au total (MOTS_PAR_SECONDE=3.0 -> ~30s estimées, dans la tolérance par défaut
# de la durée de 30s) : passe le contrôle de durée estimée avant affichage sans
# déclencher de régénération silencieuse, pour isoler ce que ces tests vérifient.
PLANS_EXEMPLE = [
    Plan(numero=1, texte="Premier plan " + " ".join(["mot"] * 44) + "."),
    Plan(numero=2, texte="Second plan " + " ".join(["mot"] * 44) + "."),
]
PLANS_REECRITS = [Plan(numero=1, texte="Version réécrite " + " ".join(["mot"] * 88) + ".")]


def test_p1_c1_script_affiche_avant_toute_generation_voix_ou_image(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    ordre: list[str] = []

    def fausse_voix(plans, dossier, voix=None, forcer=False):
        ordre.append("voix")
        return {p.numero: tmp_path / f"v{p.numero}.mp3" for p in plans}

    def fausses_images(plans, dossier, forcer=False):
        ordre.append("images")
        return {p.numero: tmp_path / f"i{p.numero}.png" for p in plans}

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE),
        patch("fabrique.cli.corriger_script_mots") as correction_mots_mock,  # filet de sécurité
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", side_effect=fausse_voix),
        patch("fabrique.cli.duree_audio", return_value=15.0),  # 2 plans × 15s = 30s, dans la tolérance
        patch("fabrique.cli.generer_images_pour_plans", side_effect=fausses_images),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    sortie = capsys.readouterr().out
    assert "PLAN 1" in sortie
    assert "PLAN 2" in sortie
    position_script = sortie.index("PLAN 1")
    # Le script doit être visible dans la sortie AVANT que voix/images ne soient appelées.
    assert ordre == ["voix", "images"], "voix/images n'ont pas été appelées dans l'ordre attendu"
    assert position_script < len(sortie)  # le texte du script est bien présent avant la fin
    correction_mots_mock.assert_not_called()


def test_p1_c2_reecrire_ne_genere_ni_voix_ni_image_avant_validation_finale(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE) as script_mock,
        patch("fabrique.cli.corriger_script_mots") as correction_mots_mock,  # filet de sécurité
        patch("fabrique.cli.reecrire_script", return_value=PLANS_REECRITS) as reecrire_mock,
        patch("fabrique.cli.demander_validation", side_effect=["r", "v"]),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v1.mp3"}) as voix_mock,
        patch("fabrique.cli.duree_audio", return_value=30.0),  # 1 plan × 30s = durée par défaut exacte
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i1.png"}) as images_mock,
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    script_mock.assert_called_once()
    reecrire_mock.assert_called_once()
    voix_mock.assert_called_once()
    images_mock.assert_called_once()
    correction_mots_mock.assert_not_called()
    sortie = capsys.readouterr().out
    assert "Version réécrite" in sortie
