"""PLAN Phase 5 : reprise d'une production inachevée, remplacement manuel d'image,
dossier jamais écrasé, confirmation avant tout nouvel appel payant si un réglage change."""
from unittest.mock import patch

from fabrique import workdir
from fabrique.script import Plan, sauvegarder_script

PLANS_EXEMPLE = [Plan(numero=1, texte="Un plan " + " ".join(["mot"] * 88) + ".", visuel="Un bloc bleu.")]


def test_p5_c1_reprend_script_et_voix_sans_les_regenerer(tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    dossier = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, dossier)
    workdir.sauvegarder_reglages(dossier, "les abeilles du jardin", 30, "fr", "fr-FR-Standard-A")
    (dossier / "voix_plan_1.mp3").write_bytes(b"voix-existante")

    with (
        patch("fabrique.cli.generer_script") as script_mock,
        patch("fabrique.cli.corriger_script_mots") as correction_mock,
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: dossier / "voix_plan_1.mp3"}) as voix_mock,
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: dossier / "image_plan_1.png"}) as images_mock,
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    script_mock.assert_not_called()
    correction_mock.assert_not_called()
    voix_mock.assert_called_once()
    assert voix_mock.call_args.kwargs.get("forcer", False) is False
    images_mock.assert_called_once()
    assert images_mock.call_args.kwargs.get("forcer", False) is False


def test_p5_c2_image_supprimee_est_seule_regeneree(tmp_path):
    # Couvre la mécanique CLI (forcer=False) ; le comportement fin par-fichier de
    # generer_images_pour_plans est testé dans tests/test_images.py.
    dossier = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, dossier)
    workdir.sauvegarder_reglages(dossier, "les abeilles du jardin", 30, "fr", "fr-FR-Standard-A")
    (dossier / "voix_plan_1.mp3").write_bytes(b"voix")
    # image_plan_1.png absente (supprimée manuellement) : doit être régénérée, pas forcée.

    with (
        patch("fabrique.workdir.OUTPUT_ROOT", tmp_path),
        patch("fabrique.cli.generer_script") as script_mock,
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: dossier / "voix_plan_1.mp3"}),
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: dossier / "image_plan_1.png"}) as images_mock,
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    script_mock.assert_not_called()
    assert images_mock.call_args.kwargs.get("forcer", False) is False


def test_p5_c3_production_deja_terminee_arrete_immediatement(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    dossier = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    workdir.sauvegarder_reglages(dossier, "les abeilles du jardin", 30, "fr", "fr-FR-Standard-A")
    (dossier / "video.mp4").write_bytes(b"video-finale")

    with (
        patch("fabrique.cli.generer_script") as script_mock,
        patch("fabrique.cli.generer_voix_pour_plans") as voix_mock,
        patch("fabrique.cli.generer_images_pour_plans") as images_mock,
        patch("fabrique.cli.verifier_licences_musique"),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    assert str(dossier / "video.mp4") in capsys.readouterr().out
    script_mock.assert_not_called()
    voix_mock.assert_not_called()
    images_mock.assert_not_called()
    assert (dossier / "video.mp4").read_bytes() == b"video-finale"  # jamais touchée


def test_p5_c4_voix_differente_annonce_et_regenere_seulement_la_voix(tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    dossier = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, dossier)
    workdir.sauvegarder_reglages(dossier, "les abeilles du jardin", 30, "fr", "fr-FR-Standard-A")
    (dossier / "voix_plan_1.mp3").write_bytes(b"voix")
    (dossier / "image_plan_1.png").write_bytes(b"image")

    with (
        patch("fabrique.cli.generer_script") as script_mock,
        patch("builtins.input", return_value="o") as input_mock,
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: dossier / "voix_plan_1.mp3"}) as voix_mock,
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: dossier / "image_plan_1.png"}) as images_mock,
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin", "--voix", "fr-FR-Standard-B"])

    assert code == 0
    script_mock.assert_not_called()  # script réutilisé : seule la voix change
    input_mock.assert_called_once()
    assert voix_mock.call_args.kwargs.get("forcer") is True
    assert images_mock.call_args.kwargs.get("forcer", False) is False  # images non affectées


def test_p5_c5_confirmation_refusee_narrete_sans_rien_modifier(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    dossier = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, dossier)
    workdir.sauvegarder_reglages(dossier, "les abeilles du jardin", 30, "fr", "fr-FR-Standard-A")
    (dossier / "voix_plan_1.mp3").write_bytes(b"voix-intacte")

    with (
        patch("fabrique.cli.generer_script") as script_mock,
        patch("builtins.input", return_value="n"),
        patch("fabrique.cli.generer_voix_pour_plans") as voix_mock,
        patch("fabrique.cli.generer_images_pour_plans") as images_mock,
        patch("fabrique.cli.verifier_licences_musique"),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin", "--voix", "fr-FR-Standard-B"])

    assert code == 0
    assert "abandonnée" in capsys.readouterr().out
    script_mock.assert_not_called()
    voix_mock.assert_not_called()
    images_mock.assert_not_called()
    assert (dossier / "voix_plan_1.mp3").read_bytes() == b"voix-intacte"
    assert workdir.charger_reglages(dossier)["voix"] == "fr-FR-Standard-A"  # pas mis à jour


def test_p5_c4_langue_differente_regenere_script_voix_et_images(tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    dossier = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, dossier)
    workdir.sauvegarder_reglages(dossier, "les abeilles du jardin", 30, "fr", "fr-FR-Standard-A")
    (dossier / "voix_plan_1.mp3").write_bytes(b"voix")
    (dossier / "image_plan_1.png").write_bytes(b"image")

    plans_es = [Plan(numero=1, texte="Un plan " + " ".join(["palabra"] * 88) + ".", visuel="Un bloc bleu.")]
    with (
        patch("fabrique.cli.generer_script", return_value=plans_es) as script_mock,
        patch("fabrique.cli.corriger_script_mots") as correction_mock,
        patch("builtins.input", return_value="o"),
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: dossier / "voix_plan_1.mp3"}) as voix_mock,
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: dossier / "image_plan_1.png"}) as images_mock,
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin", "--langue", "es"])

    assert code == 0
    script_mock.assert_called_once()  # script régénéré (langue différente)
    correction_mock.assert_not_called()
    assert voix_mock.call_args.kwargs.get("forcer") is True
    assert images_mock.call_args.kwargs.get("forcer") is True


def test_nouveau_force_une_nouvelle_production_meme_dossier_inacheve(tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    ancien = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, ancien)
    workdir.sauvegarder_reglages(ancien, "les abeilles du jardin", 30, "fr", "fr-FR-Standard-A")

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE) as script_mock,
        patch("fabrique.cli.corriger_script_mots") as correction_mock,
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v.mp3"}),
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin", "--nouveau"])

    assert code == 0
    script_mock.assert_called_once()
    correction_mock.assert_not_called()
    assert len(list(tmp_path.iterdir())) == 2  # l'ancien + le nouveau, tous deux présents


def test_nouveau_force_une_nouvelle_production_meme_sujet_termine(tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    ancien = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, ancien)
    workdir.sauvegarder_reglages(ancien, "les abeilles du jardin", 30, "fr", "fr-FR-Standard-A")
    (ancien / "video.mp4").write_bytes(b"video-finale")

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE) as script_mock,
        patch("fabrique.cli.corriger_script_mots") as correction_mock,
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v.mp3"}),
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin", "--nouveau"])

    assert code == 0
    script_mock.assert_called_once()
    assert (ancien / "video.mp4").read_bytes() == b"video-finale"  # jamais touchée
    assert len(list(tmp_path.iterdir())) == 2


def test_production_terminee_avec_reglages_differents_annonce_et_demande_confirmation(tmp_path, capsys, monkeypatch):
    # /investigue : une vidéo déjà terminée n'est jamais écrasée (une nouvelle production
    # est créée à côté), mais c'est quand même un nouvel appel payant déclenché par un
    # changement de réglage — l'annonce + confirmation s'applique ici aussi, comme pour
    # une reprise, sauf --nouveau explicite (déjà sans confirmation, voir le test dédié).
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    ancien = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, ancien)
    workdir.sauvegarder_reglages(ancien, "les abeilles du jardin", 30, "fr", "fr-FR-Standard-A")
    (ancien / "video.mp4").write_bytes(b"video-finale")

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE) as script_mock,
        patch("fabrique.cli.corriger_script_mots") as correction_mock,
        patch("builtins.input", return_value="o") as input_mock,
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: tmp_path / "v.mp3"}),
        patch("fabrique.cli.duree_audio", return_value=15.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: tmp_path / "i.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin", "--duree", "15"])

    assert code == 0
    sortie = capsys.readouterr().out
    assert "terminée" in sortie
    assert str(ancien / "video.mp4") in sortie
    assert "intacte" in sortie
    input_mock.assert_called_once()
    script_mock.assert_called_once()  # appelé seulement après confirmation
    assert (ancien / "video.mp4").read_bytes() == b"video-finale"
    assert len(list(tmp_path.iterdir())) == 2


def test_production_terminee_avec_reglages_differents_refus_narrete_sans_rien_appeler(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    ancien = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, ancien)
    workdir.sauvegarder_reglages(ancien, "les abeilles du jardin", 30, "fr", "fr-FR-Standard-A")
    (ancien / "video.mp4").write_bytes(b"video-finale")

    with (
        patch("fabrique.cli.generer_script") as script_mock,
        patch("builtins.input", return_value="n") as input_mock,
        patch("fabrique.cli.generer_voix_pour_plans") as voix_mock,
        patch("fabrique.cli.generer_images_pour_plans") as images_mock,
        patch("fabrique.cli.verifier_licences_musique"),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin", "--duree", "15"])

    assert code == 0
    assert "abandonnée" in capsys.readouterr().out
    input_mock.assert_called_once()
    script_mock.assert_not_called()
    voix_mock.assert_not_called()
    images_mock.assert_not_called()
    assert (ancien / "video.mp4").read_bytes() == b"video-finale"
    assert len(list(tmp_path.iterdir())) == 1  # aucun nouveau dossier créé


def test_production_terminee_avec_reglages_differents_reponse_vide_vaut_refus(tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    ancien = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, ancien)
    workdir.sauvegarder_reglages(ancien, "les abeilles du jardin", 30, "fr", "fr-FR-Standard-A")
    (ancien / "video.mp4").write_bytes(b"video-finale")

    with (
        patch("fabrique.cli.generer_script") as script_mock,
        patch("builtins.input", return_value=""),
        patch("fabrique.cli.verifier_licences_musique"),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin", "--duree", "15"])

    assert code == 0
    script_mock.assert_not_called()
    assert len(list(tmp_path.iterdir())) == 1


def test_plusieurs_dossiers_inacheves_annonce_lequel_est_repris(tmp_path, capsys, monkeypatch):
    import time

    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    dossier_1 = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, dossier_1)
    workdir.sauvegarder_reglages(dossier_1, "les abeilles du jardin", 30, "fr", "fr-FR-Standard-A")
    time.sleep(1.1)
    dossier_2 = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, dossier_2)
    workdir.sauvegarder_reglages(dossier_2, "les abeilles du jardin", 30, "fr", "fr-FR-Standard-A")

    with (
        patch("fabrique.cli.generer_script") as script_mock,
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: dossier_2 / "voix_plan_1.mp3"}),
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: dossier_2 / "image_plan_1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    sortie = capsys.readouterr().out
    assert str(dossier_2) in sortie
    assert "2" in sortie
    script_mock.assert_not_called()


def test_dossier_verrouille_refuse_la_reprise(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    monkeypatch.setattr("fabrique.workdir._pid_actif", lambda pid: True)
    dossier = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, dossier)
    workdir.sauvegarder_reglages(dossier, "les abeilles du jardin", 30, "fr", "fr-FR-Standard-A")
    (dossier / ".lock").write_text("424242")

    with (
        patch("fabrique.cli.generer_script") as script_mock,
        patch("fabrique.cli.generer_voix_pour_plans") as voix_mock,
        patch("fabrique.cli.verifier_licences_musique"),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 1
    assert "utilisé" in capsys.readouterr().err
    script_mock.assert_not_called()
    voix_mock.assert_not_called()


def test_dossier_sans_reglages_reste_reprenable_sans_erreur_ni_confirmation(tmp_path, monkeypatch):
    # "les anciens dossiers sans reglages.json restent reprenables, sans erreur."
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    dossier = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, dossier)
    # Pas de reglages.json (ancien format, avant la Phase 5).

    with (
        patch("fabrique.cli.generer_script") as script_mock,
        patch("builtins.input") as input_mock,  # ne doit jamais être appelé (pas de confirmation)
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: dossier / "voix_plan_1.mp3"}) as voix_mock,
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: dossier / "image_plan_1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    script_mock.assert_not_called()
    input_mock.assert_not_called()
    assert voix_mock.call_args.kwargs.get("forcer", False) is False
