from unittest.mock import MagicMock, patch

import pytest

from fabrique.images import generer_image, generer_images_pour_plans
from fabrique.logs import FournisseurError
from fabrique.script import Plan


def _fausse_reponse_fal() -> MagicMock:
    reponse_creation = MagicMock()
    reponse_creation.raise_for_status = MagicMock()
    reponse_creation.json.return_value = {"images": [{"url": "https://exemple.test/image.png"}]}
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

    chemin = generer_image("un chat qui dort", tmp_path / "image_plan_1.png")

    assert chemin.exists()
    assert chemin.read_bytes() == b"faux-contenu-png"


@patch("fabrique.images.config.FAL_KEY", None)
def test_generer_image_sans_cle_leve_fournisseur_error():
    with pytest.raises(FournisseurError):
        generer_image("un chat", MagicMock())


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.post")
def test_appel_qui_echoue_leve_fournisseur_error(requests_post):
    requests_post.side_effect = RuntimeError("panne réseau")
    with pytest.raises(FournisseurError):
        generer_image("un chat", MagicMock())


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.get")
@patch("fabrique.images.requests.post")
def test_generer_images_pour_plans_cree_un_fichier_par_plan(requests_post, requests_get, tmp_path):
    requests_post.return_value = _fausse_reponse_fal()
    reponse_image = MagicMock()
    reponse_image.raise_for_status = MagicMock()
    reponse_image.content = b"png"
    requests_get.return_value = reponse_image

    plans = [Plan(numero=1, texte="Un"), Plan(numero=2, texte="Deux")]
    chemins = generer_images_pour_plans(plans, tmp_path)

    assert len(chemins) == 2
    assert all(chemin.exists() for chemin in chemins.values())
