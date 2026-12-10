"""PLAN Phase 8 : message de reprise moins bruyant (P8-C4) et confirmation avant « tout
accepter » (P8-C5). Les critères P8-C1 à C3 (consigne VISUEL, gabarit image) sont couverts
dans tests/test_script.py et tests/test_images.py, à côté des modules qu'ils vérifient."""

import time
from contextlib import ExitStack
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from fabrique import config, workdir
from fabrique.cli import main
from fabrique.images import valider_et_regenerer_images
from fabrique.script import Plan, sauvegarder_script

PLANS_EXEMPLE = [Plan(numero=1, texte="Un plan " + " ".join(["mot"] * 88) + ".", visuel="Une tasse de café.")]


def _patches_bout_en_bout(dossier):
    return [
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: dossier / "voix_plan_1.mp3"}),
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: dossier / "image_plan_1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ]


# --- P8-C4 : message de reprise moins bruyant ---------------------------------------


def test_dossier_ancien_nest_plus_compte_dans_le_message_mais_reste_repris_si_seul(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    sujet = "les abeilles du jardin"
    slug = workdir.slugify(sujet)

    ancien = tmp_path / f"{(datetime.now() - timedelta(days=30)).strftime('%Y%m%d-%H%M%S')}-{slug}"
    ancien.mkdir()
    sauvegarder_script(PLANS_EXEMPLE, ancien)
    workdir.sauvegarder_reglages(ancien, sujet, 30, "fr", "fr-FR-Standard-A")

    time.sleep(1.1)
    recent = workdir.create_workdir(sujet, racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, recent)
    workdir.sauvegarder_reglages(recent, sujet, 30, "fr", "fr-FR-Standard-A")

    with ExitStack() as pile:
        script_mock = pile.enter_context(patch("fabrique.cli.generer_script"))
        pile.enter_context(patch("fabrique.cli.corriger_script_mots"))
        for p in _patches_bout_en_bout(recent):
            pile.enter_context(p)
        code = main(["--sujet", sujet])

    assert code == 0
    sortie = capsys.readouterr().out
    assert "dossiers inachevés trouvés" not in sortie  # un seul dossier RÉCENT : message singulier
    assert "Reprise du dossier inachevé" in sortie
    script_mock.assert_not_called()  # script déjà présent, pas régénéré
    assert (recent / "video.mp4").exists()  # le plus récent est bien celui repris et complété
    assert not (ancien / "video.mp4").exists()  # l'ancien n'est pas touché


def test_deux_dossiers_recents_annoncent_toujours_le_nombre(tmp_path, capsys, monkeypatch):
    # Régression : avec plusieurs dossiers inachevés tous récents, le message pluriel
    # reste affiché comme avant la Phase 8.
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    sujet = "les abeilles du jardin"

    dossier_1 = workdir.create_workdir(sujet, racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, dossier_1)
    workdir.sauvegarder_reglages(dossier_1, sujet, 30, "fr", "fr-FR-Standard-A")
    time.sleep(1.1)
    dossier_2 = workdir.create_workdir(sujet, racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, dossier_2)
    workdir.sauvegarder_reglages(dossier_2, sujet, 30, "fr", "fr-FR-Standard-A")

    with ExitStack() as pile:
        script_mock = pile.enter_context(patch("fabrique.cli.generer_script"))
        pile.enter_context(patch("fabrique.cli.corriger_script_mots"))
        for p in _patches_bout_en_bout(dossier_2):
            pile.enter_context(p)
        code = main(["--sujet", sujet])

    assert code == 0
    sortie = capsys.readouterr().out
    assert "2 dossiers inachevés trouvés" in sortie
    script_mock.assert_not_called()


def test_fenetre_dossiers_inacheves_configurable(monkeypatch):
    monkeypatch.setattr("fabrique.cli.config.FENETRE_DOSSIERS_INACHEVES_JOURS", 1.0)
    slug = workdir.slugify("les abeilles du jardin")
    # 2 jours d'ancienneté : exclu avec une fenêtre resserrée à 1 jour (défaut : 7).
    candidat = Path(f"{(datetime.now() - timedelta(days=2)).strftime('%Y%m%d-%H%M%S')}-{slug}")
    assert workdir.candidats_recents([candidat], config.FENETRE_DOSSIERS_INACHEVES_JOURS) == []


# --- P8-C5 : confirmation avant « tout accepter » -----------------------------------


def _chemins_images(tmp_path, n=2):
    chemins = {}
    for i in range(1, n + 1):
        chemin = tmp_path / f"image_plan_{i}.png"
        chemin.write_bytes(b"x")
        chemins[i] = chemin
    return chemins


def _plans(n=2):
    return [Plan(numero=i, texte=f"Plan {i}", visuel=f"Visuel {i}") for i in range(1, n + 1)]


@patch("fabrique.images.shutil.which", return_value="/usr/bin/open")
@patch("fabrique.images.subprocess.run")
@patch("builtins.input", side_effect=["tout accepter", "oui"])
def test_tout_accepter_affiche_un_message_et_demande_oui(input_mock, run_mock, which_mock, tmp_path):
    chemins = _chemins_images(tmp_path, n=2)
    resultat = valider_et_regenerer_images(_plans(2), chemins)

    assert resultat is True
    # 1 affichage de l'image + 1 demande de confirmation = 2 appels, quel que soit le
    # nombre d'images restantes (tout_accepter devient vrai dès la confirmation).
    assert input_mock.call_count == 2
    message_confirmation = input_mock.call_args_list[1].args[0]
    assert "sans les revoir" in message_confirmation.lower()
    assert "oui" in message_confirmation.lower()


@patch("fabrique.images.shutil.which", return_value="/usr/bin/open")
@patch("fabrique.images.subprocess.run")
@patch("builtins.input", side_effect=["tout accepter", "non", "accepter"])
def test_tout_accepter_refuse_revient_a_la_validation_image_par_image(input_mock, run_mock, which_mock, tmp_path):
    chemins = _chemins_images(tmp_path, n=1)
    resultat = valider_et_regenerer_images(_plans(1), chemins)

    assert resultat is True
    # "tout accepter" -> confirmation refusée ("non") -> redemande normalement -> "accepter"
    assert input_mock.call_count == 3


@patch("fabrique.images.shutil.which", return_value="/usr/bin/open")
@patch("fabrique.images.subprocess.run")
@patch("builtins.input", side_effect=["tout accepter", "non", "refuser", "accepter"])
def test_tout_accepter_refuse_ne_regenere_pas_limage_a_tort(input_mock, run_mock, which_mock, tmp_path):
    # La confirmation refusée ne compte ni comme une acceptation ni comme un essai de
    # régénération consommé à tort : seul le "refuser" explicite qui suit déclenche, lui,
    # une vraie régénération.
    chemins = _chemins_images(tmp_path, n=1)
    with patch("fabrique.images.generer_image") as generer_mock:
        resultat = valider_et_regenerer_images(_plans(1), chemins)

    assert resultat is True
    generer_mock.assert_called_once()


@patch("fabrique.images.shutil.which", return_value="/usr/bin/open")
@patch("fabrique.images.subprocess.run")
@patch("builtins.input", side_effect=["tout accepter", "oui"])
def test_tout_accepter_confirme_valide_les_images_suivantes_sans_redemander(input_mock, run_mock, which_mock, tmp_path):
    chemins = _chemins_images(tmp_path, n=3)
    resultat = valider_et_regenerer_images(_plans(3), chemins)

    assert resultat is True
    assert input_mock.call_count == 2  # image 1 + confirmation, rien pour les images 2 et 3
