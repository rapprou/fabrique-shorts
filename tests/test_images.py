from unittest.mock import MagicMock, patch

import pytest

from fabrique.images import (
    GABARIT_PROMPT_IMAGE,
    generer_image,
    generer_images_pour_plans,
    valider_et_regenerer_images,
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
def test_enable_safety_checker_envoye_explicitement(requests_post, tmp_path):
    requests_post.return_value = _fausse_reponse_fal()
    with patch("fabrique.images.requests.get", return_value=MagicMock(content=b"x", raise_for_status=MagicMock())):
        generer_image("un objet", tmp_path / "image.png")

    _, kwargs = requests_post.call_args
    assert kwargs["json"]["enable_safety_checker"] is True


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.post")
def test_num_inference_steps_envoye_avec_la_valeur_par_defaut(requests_post, tmp_path):
    requests_post.return_value = _fausse_reponse_fal()
    with patch("fabrique.images.requests.get", return_value=MagicMock(content=b"x", raise_for_status=MagicMock())):
        generer_image("un objet", tmp_path / "image.png")

    _, kwargs = requests_post.call_args
    assert kwargs["json"]["num_inference_steps"] == 6


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.config.IMAGE_NUM_INFERENCE_STEPS", 10)
@patch("fabrique.images.requests.post")
def test_num_inference_steps_configurable(requests_post, tmp_path):
    requests_post.return_value = _fausse_reponse_fal()
    with patch("fabrique.images.requests.get", return_value=MagicMock(content=b"x", raise_for_status=MagicMock())):
        generer_image("un objet", tmp_path / "image.png")

    _, kwargs = requests_post.call_args
    assert kwargs["json"]["num_inference_steps"] == 10
    # Le reste du payload (sécurité, taille) reste inchangé par ce réglage.
    assert kwargs["json"]["enable_safety_checker"] is True
    assert kwargs["json"]["image_size"] == {"width": 576, "height": 1024}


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
def test_prompt_utilise_le_gabarit_positif_et_le_sujet_visuel(requests_post, tmp_path):
    requests_post.return_value = _fausse_reponse_fal()
    with patch("fabrique.images.requests.get", return_value=MagicMock(content=b"x", raise_for_status=MagicMock())):
        generer_image("une ruche stylisée sur un bureau", tmp_path / "image.png")

    _, kwargs = requests_post.call_args
    prompt_envoye = kwargs["json"]["prompt"]
    assert prompt_envoye == GABARIT_PROMPT_IMAGE.format(sujet="une ruche stylisée sur un bureau")


def test_gabarit_ne_contient_aucun_mot_d_interdiction_ni_de_negation():
    # Formulation uniquement positive pour les sujets sensibles : on ne nomme jamais ce
    # qui est indésirable, même pour l'exclure ("sans personnage" reste une négation qui
    # nomme "personnage"). Exception délibérée (PLAN Phase 8, P8-C2, demandée
    # explicitement) : "texte" est interdit explicitement dans le gabarit, voir
    # test_gabarit_interdit_explicitement_texte_etiquette_marque_logo ci-dessous.
    gabarit_minuscule = GABARIT_PROMPT_IMAGE.lower()
    mots_a_exclure = (
        "interdit",
        "jamais",
        "sans ",
        "nudité",
        "mineur",
        "nu ",
        "personnage",
        "mot ",
        "visage",
        "avatar",
        "libellé",
    )
    for mot in mots_a_exclure:
        assert mot not in gabarit_minuscule, f"'{mot}' ne devrait pas apparaître dans le gabarit"


def test_gabarit_interdit_explicitement_texte_etiquette_marque_logo():
    # PLAN Phase 8 (P8-C2) : contrairement au reste du gabarit (formulation positive),
    # texte/étiquette/marque/logo sont ici interdits explicitement, demandé ainsi par
    # l'utilisateur plutôt qu'évités en silence.
    gabarit_minuscule = GABARIT_PROMPT_IMAGE.lower()
    for mot in ("texte", "étiquette", "marque", "logo"):
        assert mot in gabarit_minuscule, f"'{mot}' devrait être interdit explicitement dans le gabarit"


def test_gabarit_ne_contient_aucun_objet_porteur_de_texte():
    # Défaut réel constaté : "écran"/"document" invitaient le modèle à dessiner des
    # objets dont l'essence même porte du texte (facture, document, écran d'interface),
    # produisant du texte déformé ou des logos ("Fasture", icône façon Chrome).
    # "logo" n'est plus dans cette liste (PLAN Phase 8) : il est désormais interdit
    # explicitement par le gabarit, voir test_gabarit_interdit_explicitement_texte_etiquette_marque_logo.
    gabarit_minuscule = GABARIT_PROMPT_IMAGE.lower()
    objets_a_exclure = ("écran", "document", "facture", "tableau", "graphique")
    for mot in objets_a_exclure:
        assert mot not in gabarit_minuscule, f"'{mot}' ne devrait pas apparaître dans le gabarit (objet porteur de texte)"


def test_gabarit_decrit_un_objet_concret_et_simple():
    # PLAN Phase 8 (P8-C2) : remplace l'ancien style d'infographie abstraite (formes
    # géométriques, pictogrammes, blocs de couleur) par un objet concret et simple,
    # cohérent avec la nouvelle consigne VISUEL du script (fabrique/script.py).
    gabarit_minuscule = GABARIT_PROMPT_IMAGE.lower()
    assert "objet" in gabarit_minuscule
    assert "pictogramme" not in gabarit_minuscule
    assert "forme géométrique" not in gabarit_minuscule
    assert "bloc" not in gabarit_minuscule


def test_gabarit_garde_le_style_illustration_plate_pas_une_photo():
    # Identité visuelle de la Fabrique (corrigé après une dérive vers un style photo
    # packshot, non demandé) : illustration plate, pas une photographie.
    gabarit_minuscule = GABARIT_PROMPT_IMAGE.lower()
    assert "illustration" in gabarit_minuscule
    assert "plate" in gabarit_minuscule
    assert "photo" not in gabarit_minuscule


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


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.post")
def test_generer_images_pour_plans_saute_un_fichier_deja_present(requests_post, tmp_path):
    # PLAN Phase 5 (P5-C1/P5-C2) : un fichier déjà présent n'est jamais régénéré sans
    # changement de réglage ou suppression explicite — y compris remplacé à la main.
    chemin_existant = tmp_path / "image_plan_1.png"
    chemin_existant.write_bytes(b"mon-image-a-moi")
    requests_post.return_value = _fausse_reponse_fal()
    with patch("fabrique.images.requests.get", return_value=MagicMock(content=b"nouvelle", raise_for_status=MagicMock())):
        plans = [Plan(numero=1, texte="Un", visuel="V1"), Plan(numero=2, texte="Deux", visuel="V2")]
        chemins = generer_images_pour_plans(plans, tmp_path)

    assert chemins[1].read_bytes() == b"mon-image-a-moi"  # pas régénéré
    assert chemins[2].read_bytes() == b"nouvelle"  # manquant -> généré
    requests_post.assert_called_once()


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.post")
def test_generer_images_pour_plans_forcer_regenere_meme_si_present(requests_post, tmp_path):
    chemin_existant = tmp_path / "image_plan_1.png"
    chemin_existant.write_bytes(b"ancienne")
    requests_post.return_value = _fausse_reponse_fal()
    with patch("fabrique.images.requests.get", return_value=MagicMock(content=b"nouvelle", raise_for_status=MagicMock())):
        plans = [Plan(numero=1, texte="Un", visuel="V1")]
        chemins = generer_images_pour_plans(plans, tmp_path, forcer=True)

    assert chemins[1].read_bytes() == b"nouvelle"
    requests_post.assert_called_once()


# --- valider_et_regenerer_images ---------------------------------------------------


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
@patch("builtins.input", return_value="accepter")
def test_toutes_acceptees_retourne_vrai(input_mock, run_mock, which_mock, tmp_path):
    chemins = _chemins_images(tmp_path)
    assert valider_et_regenerer_images(_plans(2), chemins) is True
    assert run_mock.call_count == 2  # une ouverture par image


@patch("fabrique.images.shutil.which", return_value="/usr/bin/open")
@patch("fabrique.images.subprocess.run")
@patch("builtins.input", return_value="")
def test_reponse_vide_vaut_refus_et_arrete_apres_les_regenerations(input_mock, run_mock, which_mock, tmp_path):
    chemins = _chemins_images(tmp_path, n=1)
    with patch("fabrique.images.generer_image") as generer_mock:
        resultat = valider_et_regenerer_images(_plans(1), chemins)

    assert resultat is False
    # 1 affichage initial + 2 régénérations (chacune suivie d'un nouvel affichage) = 3 appels à input.
    assert input_mock.call_count == 3
    assert generer_mock.call_count == 2  # au plus MAX_REGENERATIONS_IMAGE régénérations


@patch("fabrique.images.shutil.which", return_value="/usr/bin/open")
@patch("fabrique.images.subprocess.run")
@patch("builtins.input", side_effect=["refuser", "accepter"])
def test_image_refusee_puis_acceptee_apres_une_regeneration(input_mock, run_mock, which_mock, tmp_path):
    chemins = _chemins_images(tmp_path, n=1)
    with patch("fabrique.images.generer_image") as generer_mock:
        resultat = valider_et_regenerer_images(_plans(1), chemins)

    assert resultat is True
    generer_mock.assert_called_once()
    # La régénération utilise bien le visuel du plan, pas autre chose.
    assert generer_mock.call_args.args[0] == "Visuel 1"


@patch("fabrique.images.shutil.which", return_value="/usr/bin/open")
@patch("fabrique.images.subprocess.run")
@patch("builtins.input", side_effect=["refuser", "refuser", "accepter"])
def test_image_acceptee_a_la_deuxieme_regeneration(input_mock, run_mock, which_mock, tmp_path):
    chemins = _chemins_images(tmp_path, n=1)
    with patch("fabrique.images.generer_image") as generer_mock:
        resultat = valider_et_regenerer_images(_plans(1), chemins)

    assert resultat is True
    assert generer_mock.call_count == 2  # les 2 régénérations autorisées, la 2e acceptée


@patch("fabrique.images.shutil.which", return_value="/usr/bin/open")
@patch("fabrique.images.subprocess.run")
@patch("builtins.input", side_effect=["tout accepter", "oui"])
def test_tout_accepter_valide_limage_courante_et_les_suivantes_sans_redemander(input_mock, run_mock, which_mock, tmp_path):
    # PLAN Phase 8 (P8-C5) : "tout accepter" demande désormais une confirmation ("oui")
    # avant d'être activé.
    chemins = _chemins_images(tmp_path, n=3)
    resultat = valider_et_regenerer_images(_plans(3), chemins)

    assert resultat is True
    assert input_mock.call_count == 2  # "tout accepter" + confirmation, pour les 3 images


@patch("fabrique.images.shutil.which", return_value="/usr/bin/open")
@patch("fabrique.images.subprocess.run")
@patch("builtins.input", side_effect=["refuser", "tout accepter", "oui"])
def test_tout_accepter_apres_une_regeneration_fonctionne(input_mock, run_mock, which_mock, tmp_path):
    chemins = _chemins_images(tmp_path, n=2)
    with patch("fabrique.images.generer_image") as generer_mock:
        resultat = valider_et_regenerer_images(_plans(2), chemins)

    assert resultat is True
    generer_mock.assert_called_once()  # régénération du plan 1 refusé, puis "tout accepter"
    assert input_mock.call_count == 3


@patch("fabrique.images.shutil.which", return_value="/usr/bin/open")
@patch("fabrique.images.subprocess.run")
@patch("builtins.input", return_value="accepter")
def test_une_image_acceptee_ne_bloque_pas_les_autres(input_mock, run_mock, which_mock, tmp_path):
    chemins = _chemins_images(tmp_path, n=2)
    with patch("fabrique.images.generer_image") as generer_mock:
        resultat = valider_et_regenerer_images(_plans(2), chemins)

    assert resultat is True
    generer_mock.assert_not_called()


@patch("fabrique.images.shutil.which", return_value=None)
@patch("fabrique.images.subprocess.run")
@patch("builtins.input", return_value="accepter")
def test_sans_ouverture_automatique_affiche_les_chemins_sans_planter(input_mock, run_mock, which_mock, tmp_path, capsys):
    chemins = _chemins_images(tmp_path, n=1)
    resultat = valider_et_regenerer_images(_plans(1), chemins)
    assert resultat is True
    run_mock.assert_not_called()
    assert str(chemins[1]) in capsys.readouterr().out
