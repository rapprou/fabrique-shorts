import base64
from unittest.mock import MagicMock, patch

import pytest

from fabrique.logs import FournisseurError
from fabrique.script import Plan
from fabrique.voice import (
    VOIX_PAR_DEFAUT,
    duree_audio,
    generer_voix,
    generer_voix_pour_plans,
    lister_voix,
)


def _fausse_reponse_http(audio_base64: str, status_ok: bool = True) -> MagicMock:
    reponse = MagicMock()
    reponse.raise_for_status = MagicMock() if status_ok else MagicMock(side_effect=RuntimeError("HTTP 500"))
    reponse.json.return_value = {"audioContent": audio_base64}
    return reponse


@patch("fabrique.voice.config.GOOGLE_TTS_API_KEY", "fausse-cle")
@patch("fabrique.voice.requests.post")
def test_generer_voix_ecrit_un_fichier_non_vide(requests_post, tmp_path):
    requests_post.return_value = _fausse_reponse_http(base64.b64encode(b"faux-audio-mp3").decode())

    chemin = generer_voix("Bonjour le monde", tmp_path / "voix_plan_1.mp3")

    assert chemin.exists()
    assert chemin.read_bytes() == b"faux-audio-mp3"


@patch("fabrique.voice.config.GOOGLE_TTS_API_KEY", None)
def test_generer_voix_sans_cle_leve_fournisseur_error():
    with pytest.raises(FournisseurError):
        generer_voix("Bonjour", MagicMock())


@patch("fabrique.voice.config.GOOGLE_TTS_API_KEY", "fausse-cle")
@patch("fabrique.voice.requests.post")
def test_appel_qui_echoue_leve_fournisseur_error(requests_post):
    requests_post.side_effect = RuntimeError("panne réseau")
    with pytest.raises(FournisseurError):
        generer_voix("Bonjour", MagicMock())


@patch("fabrique.voice.AudioFileClip")
def test_duree_audio_retourne_la_duree_du_clip(audio_clip_cls, tmp_path):
    clip = MagicMock()
    clip.duration = 4.2
    audio_clip_cls.return_value.__enter__.return_value = clip

    assert duree_audio(tmp_path / "x.mp3") == 4.2


@patch("fabrique.voice.config.GOOGLE_TTS_API_KEY", "fausse-cle")
@patch("fabrique.voice.requests.post")
def test_generer_voix_pour_plans_cree_un_fichier_par_plan(requests_post, tmp_path):
    requests_post.return_value = _fausse_reponse_http(base64.b64encode(b"audio").decode())
    plans = [Plan(numero=1, texte="Un"), Plan(numero=2, texte="Deux")]

    chemins = generer_voix_pour_plans(plans, tmp_path)

    assert len(chemins) == 2
    assert all(chemin.exists() for chemin in chemins.values())


def test_lister_voix_retourne_une_liste_courte_et_non_vide():
    voix = lister_voix()
    assert 1 <= len(voix) <= 10
    noms = [v.nom for v in voix]
    assert VOIX_PAR_DEFAUT in noms
    assert all(v.genre in ("femme", "homme") for v in voix)


@patch("fabrique.voice.config.GOOGLE_TTS_API_KEY", "fausse-cle")
@patch("fabrique.voice.requests.post")
def test_generer_voix_utilise_la_voix_demandee(requests_post, tmp_path):
    requests_post.return_value = _fausse_reponse_http(base64.b64encode(b"audio").decode())

    generer_voix("Bonjour", tmp_path / "v.mp3", voix="fr-FR-Standard-B")

    _, kwargs = requests_post.call_args
    assert kwargs["json"]["voice"]["name"] == "fr-FR-Standard-B"


@patch("fabrique.voice.config.GOOGLE_TTS_API_KEY", "fausse-cle")
@patch("fabrique.voice.requests.post")
def test_generer_voix_sans_argument_utilise_la_voix_par_defaut(requests_post, tmp_path):
    requests_post.return_value = _fausse_reponse_http(base64.b64encode(b"audio").decode())

    generer_voix("Bonjour", tmp_path / "v.mp3")

    _, kwargs = requests_post.call_args
    assert kwargs["json"]["voice"]["name"] == VOIX_PAR_DEFAUT


@patch("fabrique.voice.config.GOOGLE_TTS_API_KEY", "fausse-cle")
@patch("fabrique.voice.requests.post")
def test_generer_voix_pour_plans_propage_la_voix_demandee(requests_post, tmp_path):
    requests_post.return_value = _fausse_reponse_http(base64.b64encode(b"audio").decode())
    plans = [Plan(numero=1, texte="Un")]

    generer_voix_pour_plans(plans, tmp_path, voix="fr-FR-Standard-C")

    _, kwargs = requests_post.call_args
    assert kwargs["json"]["voice"]["name"] == "fr-FR-Standard-C"
