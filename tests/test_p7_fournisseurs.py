"""PLAN Phase 7 : fournisseur de script, de voix et d'images configurable par variable
d'environnement (SCRIPT_PROVIDER / VOICE_PROVIDER / IMAGE_PROVIDER), OpenAI en
alternative aux fournisseurs par défaut — sans aucun appel réel, tout est mocké."""

import base64
import json
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
import requests as requests_lib

from fabrique import config, couts, images, script, voice
from fabrique.cli import main
from fabrique.images import (
    ImageRefuseeParSecuriteError,
    _generer_image_resiliente,
    generer_image,
    generer_images_pour_plans,
)
from fabrique.logs import FournisseurError
from fabrique.script import Plan, generer_script
from fabrique.voice import generer_voix

PLANS_EXEMPLE = [Plan(numero=1, texte="Un plan " + " ".join(["mot"] * 88) + ".", visuel="Un bloc bleu.")]


def _patches_bout_en_bout():
    def fausse_assembler_video(plans, chemins_images, chemins_voix, chemin_musique, chemin_sortie, **kwargs):
        chemin_sortie.write_bytes(b"faux-mp4")
        return chemin_sortie

    return [
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE),
        patch("fabrique.cli.corriger_script_mots"),
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: "voix1"}),
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: "img1"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=fausse_assembler_video),
    ]


# --- fabrique.config : tarifs OpenAI ------------------------------------------------


def test_prix_openai_script_sources_dans_fournisseurs_md():
    assert config.PRIX_SCRIPT_OPENAI_ENTREE_USD_PAR_TOKEN == pytest.approx(0.15 / 1_000_000)
    assert config.PRIX_SCRIPT_OPENAI_SORTIE_USD_PAR_TOKEN == pytest.approx(0.60 / 1_000_000)


def test_prix_openai_voix_source_dans_fournisseurs_md():
    assert config.PRIX_VOIX_OPENAI_USD_PAR_CARACTERE == pytest.approx(15 / 1_000_000)


def test_prix_openai_images_sources_dans_fournisseurs_md():
    assert config.PRIX_IMAGE_OPENAI_ENTREE_USD_PAR_TOKEN == pytest.approx(8 / 1_000_000)
    assert config.PRIX_IMAGE_OPENAI_SORTIE_USD_PAR_TOKEN == pytest.approx(30 / 1_000_000)


# --- fabrique.script : fournisseur configurable -------------------------------------


@patch("fabrique.script.config.SCRIPT_PROVIDER", "openai")
@patch("fabrique.script.config.OPENAI_API_KEY", "fausse-cle-openai")
@patch("fabrique.script.requests.post")
def test_generer_script_utilise_openai_quand_configure(requests_post):
    texte = "PLAN 1: Phrase complète.\nVISUEL 1: Un bloc bleu."
    reponse = MagicMock()
    reponse.raise_for_status = MagicMock()
    reponse.json.return_value = {
        "choices": [{"message": {"content": texte}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 42, "completion_tokens": 17},
    }
    requests_post.return_value = reponse

    accumulateur: list[tuple[str, int, int]] = []
    plans = generer_script("les abeilles du jardin", accumulateur=accumulateur)

    assert plans[0].texte == "Phrase complète."
    assert accumulateur == [("openai", 42, 17)]
    _, kwargs = requests_post.call_args
    assert kwargs["json"]["model"] == script.MODELE_OPENAI
    assert kwargs["json"]["messages"][0]["role"] == "system"
    assert kwargs["json"]["messages"][1] == {"role": "user", "content": "Sujet : les abeilles du jardin\n"}
    assert "max_completion_tokens" in kwargs["json"]
    assert kwargs["headers"]["Authorization"] == "Bearer fausse-cle-openai"


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
@patch("fabrique.script.requests.post")
def test_generer_script_reste_sur_anthropic_sans_configuration(requests_post, anthropic_cls):
    texte = "PLAN 1: Phrase complète.\nVISUEL 1: Un bloc bleu."
    anthropic_cls.return_value.messages.create.return_value = SimpleNamespace(
        content=[SimpleNamespace(type="text", text=texte)], stop_reason="end_turn"
    )

    generer_script("les abeilles du jardin")

    anthropic_cls.return_value.messages.create.assert_called_once()
    requests_post.assert_not_called()  # comportement par défaut inchangé (PLAN Phase 7)


@patch("fabrique.script.config.SCRIPT_PROVIDER", "openai")
@patch("fabrique.script.config.OPENAI_API_KEY", None)
def test_appeler_openai_script_sans_cle_leve_fournisseur_error():
    with pytest.raises(FournisseurError) as exc_info:
        generer_script("les abeilles du jardin")
    assert exc_info.value.categorie == "cle_invalide"


@patch("fabrique.script.config.SCRIPT_PROVIDER", "openai")
@patch("fabrique.script.config.OPENAI_API_KEY", "fausse-cle")
@patch("fabrique.script.requests.post")
def test_appeler_openai_script_finish_reason_length_est_traite_comme_tronque(requests_post):
    from fabrique.script import ScriptTronqueError

    reponse = MagicMock()
    reponse.raise_for_status = MagicMock()
    reponse.json.return_value = {
        "choices": [{"message": {"content": "PLAN 1: Phrase coupée"}, "finish_reason": "length"}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1},
    }
    requests_post.return_value = reponse

    with pytest.raises(ScriptTronqueError):
        generer_script("les abeilles du jardin")


@patch("fabrique.script.config.SCRIPT_PROVIDER", "openai")
@patch("fabrique.script.config.OPENAI_API_KEY", "fausse-cle")
@patch("fabrique.script.requests.post")
def test_appeler_openai_script_reponse_vide_leve_fournisseur_error(requests_post):
    reponse = MagicMock()
    reponse.raise_for_status = MagicMock()
    reponse.json.return_value = {"choices": [{"message": {"content": ""}, "finish_reason": "stop"}], "usage": {}}
    requests_post.return_value = reponse

    with pytest.raises(FournisseurError):
        generer_script("les abeilles du jardin")


def test_erreur_fournisseur_configure_script_nomme_le_reglage_et_les_valeurs_possibles(monkeypatch):
    monkeypatch.setattr("fabrique.script.config.SCRIPT_PROVIDER", "bidule")
    message = script.erreur_fournisseur_configure()
    assert "SCRIPT_PROVIDER" in message
    assert "bidule" in message
    assert "anthropic" in message and "openai" in message


def test_erreur_fournisseur_configure_script_none_si_reconnu():
    assert script.erreur_fournisseur_configure() is None


def test_cle_manquante_pour_fournisseur_script_openai(monkeypatch):
    monkeypatch.setattr("fabrique.script.config.SCRIPT_PROVIDER", "openai")
    monkeypatch.setattr("fabrique.script.config.OPENAI_API_KEY", None)
    assert script.cle_manquante_pour_fournisseur() == "OPENAI_API_KEY"
    monkeypatch.setattr("fabrique.script.config.OPENAI_API_KEY", "une-cle")
    assert script.cle_manquante_pour_fournisseur() is None


# --- fabrique.voice : fournisseur configurable --------------------------------------


def test_lister_voix_openai_retourne_le_catalogue_openai(monkeypatch):
    monkeypatch.setattr("fabrique.voice.config.VOICE_PROVIDER", "openai")
    noms = [v.nom for v in voice.lister_voix("fr")]
    assert noms == [v.nom for v in voice.VOIX_OPENAI]
    assert "fr-FR-Standard-A" not in noms


def test_voix_par_defaut_openai_identique_pour_fr_et_es(monkeypatch):
    monkeypatch.setattr("fabrique.voice.config.VOICE_PROVIDER", "openai")
    assert voice.voix_par_defaut("fr") == voice.VOIX_OPENAI_PAR_DEFAUT
    assert voice.voix_par_defaut("es") == voice.VOIX_OPENAI_PAR_DEFAUT


def test_coherence_langue_voix_openai_accepte_une_voix_du_catalogue(monkeypatch):
    monkeypatch.setattr("fabrique.voice.config.VOICE_PROVIDER", "openai")
    voice.valider_coherence_langue_voix("fr", "alloy")
    voice.valider_coherence_langue_voix("es", "alloy")  # même catalogue, les 2 langues


def test_coherence_langue_voix_openai_refuse_une_voix_inconnue(monkeypatch):
    monkeypatch.setattr("fabrique.voice.config.VOICE_PROVIDER", "openai")
    with pytest.raises(voice.LangueVoixIncoherenteError):
        voice.valider_coherence_langue_voix("fr", "fr-FR-Standard-A")


@patch("fabrique.voice.config.VOICE_PROVIDER", "openai")
@patch("fabrique.voice.config.OPENAI_API_KEY", "fausse-cle-openai")
@patch("fabrique.voice.requests.post")
def test_generer_voix_utilise_openai_quand_configure(requests_post, tmp_path):
    reponse = MagicMock()
    reponse.raise_for_status = MagicMock()
    reponse.content = b"audio-openai"
    requests_post.return_value = reponse

    chemin = generer_voix("Bonjour le monde", tmp_path / "v.mp3", voix="alloy")

    assert chemin.read_bytes() == b"audio-openai"
    _, kwargs = requests_post.call_args
    assert kwargs["json"] == {
        "model": voice.MODELE_OPENAI,
        "input": "Bonjour le monde",
        "voice": "alloy",
        "response_format": "mp3",
    }
    assert kwargs["headers"]["Authorization"] == "Bearer fausse-cle-openai"

    entrees = json.loads((tmp_path / couts.FICHIER_COUT).read_text(encoding="utf-8"))
    assert entrees == [{"fournisseur": "voix", "nom_fournisseur": "openai", "caracteres": len("Bonjour le monde")}]


@patch("fabrique.voice.config.VOICE_PROVIDER", "openai")
@patch("fabrique.voice.config.OPENAI_API_KEY", None)
def test_appeler_openai_tts_sans_cle_leve_fournisseur_error():
    with pytest.raises(FournisseurError) as exc_info:
        generer_voix("Bonjour", MagicMock(), voix="alloy")
    assert exc_info.value.categorie == "cle_invalide"


@patch("fabrique.voice.config.GOOGLE_TTS_API_KEY", "fausse-cle")
@patch("fabrique.voice.requests.post")
def test_generer_voix_reste_sur_google_sans_configuration(requests_post, tmp_path):
    reponse = MagicMock()
    reponse.raise_for_status = MagicMock()
    reponse.json.return_value = {"audioContent": base64.b64encode(b"audio-google").decode()}
    requests_post.return_value = reponse

    chemin = generer_voix("Bonjour", tmp_path / "v.mp3")

    assert chemin.read_bytes() == b"audio-google"
    assert requests_post.call_args.args[0] == voice.API_URL_GOOGLE  # pas l'URL OpenAI


def test_erreur_fournisseur_configure_voix_nomme_le_reglage(monkeypatch):
    monkeypatch.setattr("fabrique.voice.config.VOICE_PROVIDER", "bidule")
    message = voice.erreur_fournisseur_configure()
    assert "VOICE_PROVIDER" in message and "bidule" in message


def test_cle_manquante_pour_fournisseur_voix_openai(monkeypatch):
    monkeypatch.setattr("fabrique.voice.config.VOICE_PROVIDER", "openai")
    monkeypatch.setattr("fabrique.voice.config.OPENAI_API_KEY", None)
    assert voice.cle_manquante_pour_fournisseur() == "OPENAI_API_KEY"


# --- fabrique.images : fournisseur configurable et sécurité -------------------------


@patch("fabrique.images.config.IMAGE_PROVIDER", "openai")
@patch("fabrique.images.config.OPENAI_API_KEY", "fausse-cle-openai")
@patch("fabrique.images.requests.post")
def test_generer_image_utilise_openai_quand_configure(requests_post, tmp_path):
    reponse = MagicMock()
    reponse.ok = True
    reponse.raise_for_status = MagicMock()
    reponse.json.return_value = {
        "data": [{"b64_json": base64.b64encode(b"contenu-png").decode()}],
        "usage": {"input_tokens": 12, "output_tokens": 34},
    }
    requests_post.return_value = reponse

    chemin = generer_image("un objet", tmp_path / "image_plan_1.png")

    assert chemin.read_bytes() == b"contenu-png"
    _, kwargs = requests_post.call_args
    assert kwargs["json"]["model"] == images.MODELE_OPENAI
    assert kwargs["json"]["moderation"] == "auto"
    assert kwargs["json"]["size"] == images.TAILLE_OPENAI
    assert kwargs["headers"]["Authorization"] == "Bearer fausse-cle-openai"

    entrees = json.loads((tmp_path / couts.FICHIER_COUT).read_text(encoding="utf-8"))
    assert entrees == [
        {"fournisseur": "images", "nom_fournisseur": "openai", "tokens_entree": 12, "tokens_sortie": 34}
    ]


@patch("fabrique.images.config.IMAGE_PROVIDER", "openai")
@patch("fabrique.images.config.OPENAI_API_KEY", None)
def test_appeler_openai_image_sans_cle_leve_fournisseur_error():
    with pytest.raises(FournisseurError) as exc_info:
        generer_image("un objet", MagicMock())
    assert exc_info.value.categorie == "cle_invalide"


@patch("fabrique.images.config.IMAGE_PROVIDER", "openai")
@patch("fabrique.images.config.OPENAI_API_KEY", "fausse-cle")
@patch("fabrique.images.requests.post")
def test_appeler_openai_image_bloque_par_moderation_leve_image_refusee_par_securite(requests_post, tmp_path):
    reponse = MagicMock()
    reponse.ok = False
    reponse.json.return_value = {"error": {"code": "moderation_blocked", "message": "contenu refusé"}}
    requests_post.return_value = reponse

    with pytest.raises(ImageRefuseeParSecuriteError) as exc_info:
        generer_image("un objet", tmp_path / "image_plan_1.png")

    # Traitée comme une erreur fournisseur "ordinaire" par tout code qui l'attrape
    # ainsi (ex. erreurs.appeler_avec_tentatives) : c'est une sous-classe.
    assert isinstance(exc_info.value, FournisseurError)
    assert not (tmp_path / "image_plan_1.png").exists()  # jamais écrite
    requests_post.assert_called_once()  # jamais relancée comme une erreur transitoire


@patch("fabrique.images.config.IMAGE_PROVIDER", "openai")
@patch("fabrique.images.config.OPENAI_API_KEY", "fausse-cle")
@patch("fabrique.images.requests.post")
def test_appeler_openai_image_erreur_non_moderation_leve_fournisseur_error_ordinaire(requests_post):
    reponse = MagicMock()
    reponse.ok = False
    reponse.json.return_value = {"error": {"code": "server_error", "message": "panne"}}
    reponse.raise_for_status = MagicMock(side_effect=requests_lib.exceptions.HTTPError(response=reponse))
    reponse.status_code = 500
    requests_post.return_value = reponse

    with pytest.raises(FournisseurError) as exc_info:
        generer_image("un objet", MagicMock())
    assert not isinstance(exc_info.value, ImageRefuseeParSecuriteError)


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.post")
def test_fal_nsfw_flag_nest_jamais_retente_par_le_wrapper_resilient(requests_post, tmp_path):
    reponse = MagicMock()
    reponse.raise_for_status = MagicMock()
    reponse.json.return_value = {"images": [{"url": "https://exemple.test/i.png"}], "has_nsfw_concepts": [True]}
    requests_post.return_value = reponse

    with pytest.raises(FournisseurError) as exc_info:
        generer_images_pour_plans(PLANS_EXEMPLE, tmp_path)

    assert not isinstance(exc_info.value, ImageRefuseeParSecuriteError)
    requests_post.assert_called_once()  # arrêt immédiat, jamais régénéré automatiquement


def test_generer_image_resiliente_regenere_apres_un_refus_securite_puis_reussit(tmp_path):
    chemin = tmp_path / "image_plan_1.png"
    with patch("fabrique.images._appeler_fournisseur") as appel_mock:
        appel_mock.side_effect = [
            ImageRefuseeParSecuriteError("OpenAI (images)", "bloqué"),
            (b"contenu-ok", "openai", {"tokens_entree": 1, "tokens_sortie": 1}),
        ]
        _generer_image_resiliente("un objet", chemin)

    assert chemin.read_bytes() == b"contenu-ok"
    assert appel_mock.call_count == 2


def test_generer_image_resiliente_abandonne_apres_max_regenerations_securite(tmp_path):
    chemin = tmp_path / "image_plan_1.png"
    with patch("fabrique.images._appeler_fournisseur") as appel_mock:
        appel_mock.side_effect = ImageRefuseeParSecuriteError("OpenAI (images)", "toujours bloqué")
        with pytest.raises(FournisseurError) as exc_info:
            _generer_image_resiliente("un objet", chemin)

    assert not isinstance(exc_info.value, ImageRefuseeParSecuriteError)  # message final "ordinaire"
    assert appel_mock.call_count == images.MAX_REGENERATIONS_IMAGE + 1
    assert not chemin.exists()


def test_fournisseur_images_sans_filtre_securite_est_refuse(monkeypatch):
    # Garde-fou (PLAN Phase 7) : un fournisseur connu mais sans mécanisme de sécurité
    # équivalent déclaré n'est jamais utilisé — échec explicite, jamais un passage sans
    # filtre.
    monkeypatch.setattr("fabrique.images.FOURNISSEURS_CONNUS", ("fal", "openai", "sans_filtre"))
    monkeypatch.setattr("fabrique.images.config.IMAGE_PROVIDER", "sans_filtre")
    message = images.erreur_fournisseur_configure()
    assert message is not None
    assert "sans_filtre" in message
    assert "sécurité" in message


def test_erreur_fournisseur_configure_images_nomme_le_reglage(monkeypatch):
    monkeypatch.setattr("fabrique.images.config.IMAGE_PROVIDER", "bidule")
    message = images.erreur_fournisseur_configure()
    assert "IMAGE_PROVIDER" in message and "bidule" in message


def test_cle_manquante_pour_fournisseur_images_openai(monkeypatch):
    monkeypatch.setattr("fabrique.images.config.IMAGE_PROVIDER", "openai")
    monkeypatch.setattr("fabrique.images.config.OPENAI_API_KEY", None)
    assert images.cle_manquante_pour_fournisseur() == "OPENAI_API_KEY"


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.get")
@patch("fabrique.images.requests.post")
def test_generer_images_pour_plans_reste_sur_fal_sans_configuration(requests_post, requests_get, tmp_path):
    reponse = MagicMock()
    reponse.raise_for_status = MagicMock()
    reponse.json.return_value = {"images": [{"url": "https://exemple.test/i.png"}], "has_nsfw_concepts": [False]}
    requests_post.return_value = reponse
    requests_get.return_value = MagicMock(content=b"png", raise_for_status=MagicMock())

    generer_images_pour_plans(PLANS_EXEMPLE, tmp_path)

    assert requests_post.call_args.args[0] == images.API_URL_FAL


# --- fabrique.couts : tarif selon (rôle, fournisseur) -------------------------------


def test_cout_total_eur_script_openai(tmp_path):
    couts.enregistrer_script(tmp_path, "openai", tokens_entree=1_000_000, tokens_sortie=1_000_000)
    attendu = (
        config.PRIX_SCRIPT_OPENAI_ENTREE_USD_PAR_TOKEN * 1_000_000
        + config.PRIX_SCRIPT_OPENAI_SORTIE_USD_PAR_TOKEN * 1_000_000
    ) * config.TAUX_USD_VERS_EUR
    assert couts.cout_total_eur(tmp_path) == pytest.approx(attendu)


def test_cout_total_eur_voix_openai(tmp_path):
    couts.enregistrer_voix(tmp_path, "openai", nb_caracteres=1_000_000)
    attendu = config.PRIX_VOIX_OPENAI_USD_PAR_CARACTERE * 1_000_000 * config.TAUX_USD_VERS_EUR
    assert couts.cout_total_eur(tmp_path) == pytest.approx(attendu)


def test_cout_total_eur_images_openai_facture_au_token_pas_au_megapixel(tmp_path):
    couts.enregistrer_images(tmp_path, "openai", tokens_entree=1_000_000, tokens_sortie=1_000_000)
    attendu = (
        config.PRIX_IMAGE_OPENAI_ENTREE_USD_PAR_TOKEN * 1_000_000
        + config.PRIX_IMAGE_OPENAI_SORTIE_USD_PAR_TOKEN * 1_000_000
    ) * config.TAUX_USD_VERS_EUR
    assert couts.cout_total_eur(tmp_path) == pytest.approx(attendu)


def test_cout_total_eur_ancienne_entree_sans_nom_fournisseur_utilise_le_defaut_du_role(tmp_path):
    # cout.json écrit avant la Phase 7 (pas de champ nom_fournisseur) : rattaché au seul
    # fournisseur qui existait alors pour ce rôle (accord explicite, PLAN Phase 7).
    chemin = tmp_path / couts.FICHIER_COUT
    chemin.write_text(json.dumps([{"fournisseur": "images", "megapixels": 1}]), encoding="utf-8")
    attendu = config.PRIX_IMAGE_USD_PAR_MEGAPIXEL * config.TAUX_USD_VERS_EUR
    assert couts.cout_total_eur(tmp_path) == pytest.approx(attendu)


def test_cout_total_eur_combinaison_inconnue_leve_value_error(tmp_path):
    chemin = tmp_path / couts.FICHIER_COUT
    chemin.write_text(json.dumps([{"fournisseur": "images", "nom_fournisseur": "bidule"}]), encoding="utf-8")
    with pytest.raises(ValueError):
        couts.cout_total_eur(tmp_path)


# --- fabrique.logs : la clé OpenAI est aussi rédigée --------------------------------


def test_rediger_cle_retire_aussi_la_cle_openai(monkeypatch):
    monkeypatch.setattr("fabrique.config.OPENAI_API_KEY", "MACLEFOPENAI999")
    from fabrique.logs import rediger_cle

    texte = "Authorization: Bearer MACLEFOPENAI999 refusée"
    assert "MACLEFOPENAI999" not in rediger_cle(texte)


# --- cli.py : vérification du fournisseur avant tout appel -------------------------


def test_main_refuse_fournisseur_script_inconnu(monkeypatch, capsys):
    monkeypatch.setattr("fabrique.cli.config.SCRIPT_PROVIDER", "bidule")
    with patch("fabrique.cli.generer_script") as script_mock:
        code = main(["--sujet", "les abeilles du jardin"])
    assert code == 1
    erreur = capsys.readouterr().err
    assert "SCRIPT_PROVIDER" in erreur and "bidule" in erreur
    script_mock.assert_not_called()


def test_main_refuse_fournisseur_voix_inconnu(monkeypatch, capsys):
    monkeypatch.setattr("fabrique.cli.config.VOICE_PROVIDER", "bidule")
    code = main(["--sujet", "les abeilles du jardin"])
    assert code == 1
    assert "VOICE_PROVIDER" in capsys.readouterr().err


def test_main_refuse_fournisseur_images_inconnu(monkeypatch, capsys):
    monkeypatch.setattr("fabrique.cli.config.IMAGE_PROVIDER", "bidule")
    code = main(["--sujet", "les abeilles du jardin"])
    assert code == 1
    assert "IMAGE_PROVIDER" in capsys.readouterr().err


def test_main_fournisseur_invalide_bloque_aussi_lister_voix(monkeypatch, capsys):
    monkeypatch.setattr("fabrique.cli.config.VOICE_PROVIDER", "bidule")
    code = main(["--lister-voix"])
    assert code == 1
    assert "VOICE_PROVIDER" in capsys.readouterr().err


def test_main_cle_manquante_nomme_openai_quand_fournisseur_script_openai(monkeypatch, capsys):
    monkeypatch.setattr("fabrique.cli.config.SCRIPT_PROVIDER", "openai")
    monkeypatch.setattr("fabrique.cli.config.OPENAI_API_KEY", None)
    with patch("fabrique.cli.generer_script") as script_mock:
        code = main(["--sujet", "les abeilles du jardin"])
    assert code == 1
    erreur = capsys.readouterr().err
    assert "OPENAI_API_KEY" in erreur
    assert "ANTHROPIC_API_KEY" not in erreur  # pas le fournisseur par défaut, non utilisé ici
    script_mock.assert_not_called()


def test_main_ne_demande_pas_fal_key_quand_image_provider_openai(tmp_path, monkeypatch):
    # FAL_KEY absente mais jamais exigée : IMAGE_PROVIDER=openai n'a besoin que
    # d'OPENAI_API_KEY (PLAN Phase 7). La production mockée de bout en bout doit réussir.
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    monkeypatch.setattr("fabrique.cli.config.IMAGE_PROVIDER", "openai")
    monkeypatch.setattr("fabrique.cli.config.OPENAI_API_KEY", "une-cle")
    monkeypatch.setattr("fabrique.cli.config.FAL_KEY", None)
    with ExitStack() as pile:
        for p in _patches_bout_en_bout():
            pile.enter_context(p)
        code = main(["--sujet", "les abeilles du jardin"])
    assert code == 0


def test_main_comportement_par_defaut_inchange_sans_configuration(tmp_path, monkeypatch, capsys):
    # PLAN Phase 7 : si rien n'est configuré, la production se comporte exactement comme
    # avant (Phase 6) — vérifié de bout en bout, fournisseurs mockés au niveau cli.py.
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    with ExitStack() as pile:
        for p in _patches_bout_en_bout():
            pile.enter_context(p)
        code = main(["--sujet", "les abeilles du jardin"])
    assert code == 0
    assert "Vidéo produite :" in capsys.readouterr().out


def test_fichier_fournisseurs_md_documente_openai():
    doc = (Path(__file__).resolve().parent.parent / "docs" / "fournisseurs.md").read_text(encoding="utf-8")
    assert "OpenAI" in doc
    assert "developers.openai.com" in doc


def test_env_example_documente_openai_sans_vraie_cle():
    chemin = Path(__file__).resolve().parent.parent / ".env.example"
    contenu = chemin.read_text(encoding="utf-8")
    assert "OPENAI_API_KEY=" in contenu
    # Jamais de valeur après le signe égal sur cette ligne (pas de vraie clé).
    ligne = next(l for l in contenu.splitlines() if l.startswith("OPENAI_API_KEY="))
    assert ligne.strip() == "OPENAI_API_KEY="
    assert "SCRIPT_PROVIDER=" in contenu
    assert "VOICE_PROVIDER=" in contenu
    assert "IMAGE_PROVIDER=" in contenu
