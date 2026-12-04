from unittest.mock import MagicMock, patch

import pytest

from fabrique.images import (
    GABARIT_PROMPT_IMAGE,
    demander_validation_images,
    generer_image,
    generer_images_pour_plans,
)
from fabrique.logs import FournisseurError
from fabrique.script import Plan


def _fausse_reponse_fal(has_nsfw: bool = False) -> MagicMock:
    reponse_creation = MagicMock()
    reponse_creation.raise_for_status = MagicMock()
    reponse_creation.json.return_value = {
        "images": [{"url": "https://exemple.test/image.png"}],
        "has_nsfw_concepts": [has_nsfw],
    }
    return reponse_creation


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.get")
@patch("fabrique.images.requests.post")
def test_generer_image_ecrit_un_fichier_non_vide(requests_post, requests_get, tmp_path):
    requests_post.return_value = _fausse_reponse_fal()
    reponse_image = MagicMock()
    reponse_image.raise_for_status = MagicMock()
    reponse_image.content = b"faux-contenu-png"
    requests_get.return_value = reponse_image

    chemin = generer_image("un bureau et un écran", tmp_path / "image_plan_1.png")

    assert chemin.exists()
    assert chemin.read_bytes() == b"faux-contenu-png"


@patch("fabrique.images.config.FAL_KEY", None)
def test_generer_image_sans_cle_leve_fournisseur_error():
    with pytest.raises(FournisseurError):
        generer_image("un objet", MagicMock())


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.post")
def test_appel_qui_echoue_leve_fournisseur_error(requests_post):
    requests_post.side_effect = RuntimeError("panne réseau")
    with pytest.raises(FournisseurError):
        generer_image("un objet", MagicMock())


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.get")
@patch("fabrique.images.requests.post")
def test_generer_images_pour_plans_cree_un_fichier_par_plan(requests_post, requests_get, tmp_path):
    requests_post.return_value = _fausse_reponse_fal()
    reponse_image = MagicMock()
    reponse_image.raise_for_status = MagicMock()
    reponse_image.content = b"png"
    requests_get.return_value = reponse_image

    plans = [Plan(numero=1, texte="Un", visuel="Un bureau."), Plan(numero=2, texte="Deux", visuel="Un écran.")]
    chemins = generer_images_pour_plans(plans, tmp_path)

    assert len(chemins) == 2
    assert all(chemin.exists() for chemin in chemins.values())


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.post")
def test_enable_safety_checker_envoye_explicitement(requests_post):
    requests_post.return_value = _fausse_reponse_fal()
    with patch("fabrique.images.requests.get", return_value=MagicMock(content=b"x", raise_for_status=MagicMock())):
        generer_image("un objet", MagicMock())

    _, kwargs = requests_post.call_args
    assert kwargs["json"]["enable_safety_checker"] is True


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.get")
@patch("fabrique.images.requests.post")
def test_image_signalee_nsfw_leve_fournisseur_error_et_rien_nest_ecrit(requests_post, requests_get, tmp_path):
    requests_post.return_value = _fausse_reponse_fal(has_nsfw=True)
    chemin_sortie = tmp_path / "image_plan_1.png"

    with pytest.raises(FournisseurError):
        generer_image("un objet", chemin_sortie)

    assert not chemin_sortie.exists()
    requests_get.assert_not_called()  # jamais téléchargée


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.get")
@patch("fabrique.images.requests.post")
def test_image_non_signalee_ecrit_le_fichier(requests_post, requests_get, tmp_path):
    requests_post.return_value = _fausse_reponse_fal(has_nsfw=False)
    reponse_image = MagicMock()
    reponse_image.raise_for_status = MagicMock()
    reponse_image.content = b"png-ok"
    requests_get.return_value = reponse_image
    chemin_sortie = tmp_path / "image_plan_1.png"

    generer_image("un objet", chemin_sortie)

    assert chemin_sortie.exists()
    assert chemin_sortie.read_bytes() == b"png-ok"


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.post")
def test_prompt_utilise_le_gabarit_positif_et_le_sujet_visuel(requests_post):
    requests_post.return_value = _fausse_reponse_fal()
    with patch("fabrique.images.requests.get", return_value=MagicMock(content=b"x", raise_for_status=MagicMock())):
        generer_image("une ruche stylisée sur un bureau", MagicMock())

    _, kwargs = requests_post.call_args
    prompt_envoye = kwargs["json"]["prompt"]
    assert prompt_envoye == GABARIT_PROMPT_IMAGE.format(sujet="une ruche stylisée sur un bureau")


def test_gabarit_ne_contient_aucun_mot_d_interdiction():
    # Formulation uniquement positive : on ne nomme jamais ce qui est interdit.
    gabarit_minuscule = GABARIT_PROMPT_IMAGE.lower()
    for mot_interdit in ("interdit", "jamais", "nudité", "mineur", "sans vêtement", "nu "):
        assert mot_interdit not in gabarit_minuscule


def test_gabarit_precise_aucun_personnage_par_defaut():
    assert "sans aucun personnage" in GABARIT_PROMPT_IMAGE.lower()


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.get")
@patch("fabrique.images.requests.post")
def test_generer_images_pour_plans_envoie_le_visuel_pas_la_narration(requests_post, requests_get, tmp_path):
    requests_post.return_value = _fausse_reponse_fal()
    requests_get.return_value = MagicMock(content=b"x", raise_for_status=MagicMock())

    plans = [Plan(numero=1, texte="Texte parlé qui ne doit jamais apparaître", visuel="Un bureau et un écran")]
    generer_images_pour_plans(plans, tmp_path)

    _, kwargs = requests_post.call_args
    prompt_envoye = kwargs["json"]["prompt"]
    assert "Un bureau et un écran" in prompt_envoye
    assert "Texte parlé qui ne doit jamais apparaître" not in prompt_envoye


# --- demander_validation_images ---------------------------------------------------


def _chemins_images(tmp_path, n=2):
    chemins = {}
    for i in range(1, n + 1):
        chemin = tmp_path / f"image_plan_{i}.png"
        chemin.write_bytes(b"x")
        chemins[i] = chemin
    return chemins


@patch("fabrique.images.shutil.which", return_value="/usr/bin/open")
@patch("fabrique.images.subprocess.run")
@patch("builtins.input", return_value="accepter")
def test_toutes_acceptees_retourne_vrai(input_mock, run_mock, which_mock, tmp_path):
    chemins = _chemins_images(tmp_path)
    assert demander_validation_images(chemins) is True
    assert run_mock.call_count == 2  # une ouverture par image


@patch("fabrique.images.shutil.which", return_value="/usr/bin/open")
@patch("fabrique.images.subprocess.run")
@patch("builtins.input", side_effect=["accepter", "oui"])
def test_une_reponse_differente_d_accepter_vaut_refus(input_mock, run_mock, which_mock, tmp_path):
    chemins = _chemins_images(tmp_path)
    assert demander_validation_images(chemins) is False


@patch("fabrique.images.shutil.which", return_value="/usr/bin/open")
@patch("fabrique.images.subprocess.run")
@patch("builtins.input", return_value="")
def test_reponse_vide_vaut_refus(input_mock, run_mock, which_mock, tmp_path):
    chemins = _chemins_images(tmp_path, n=1)
    assert demander_validation_images(chemins) is False


@patch("fabrique.images.shutil.which", return_value=None)
@patch("fabrique.images.subprocess.run")
@patch("builtins.input", return_value="accepter")
def test_sans_ouverture_automatique_affiche_les_chemins_sans_planter(input_mock, run_mock, which_mock, tmp_path, capsys):
    chemins = _chemins_images(tmp_path, n=1)
    resultat = demander_validation_images(chemins)
    assert resultat is True
    run_mock.assert_not_called()
    assert str(chemins[1]) in capsys.readouterr().out
