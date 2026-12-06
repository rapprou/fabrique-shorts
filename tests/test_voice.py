import base64
from unittest.mock import MagicMock, patch

import pytest

from fabrique.logs import FournisseurError
from fabrique.script import Plan
from fabrique.voice import (
    VOIX_PAR_DEFAUT,
    LangueVoixIncoherenteError,
    duree_audio,
    generer_voix,
    generer_voix_pour_plans,
    lister_voix,
    valider_coherence_langue_voix,
    voix_par_defaut,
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


@patch("fabrique.voice.config.GOOGLE_TTS_API_KEY", "fausse-cle")
@patch("fabrique.voice.requests.post")
def test_generer_voix_pour_plans_saute_un_fichier_deja_present(requests_post, tmp_path):
    # PLAN Phase 5 (P5-C1/P5-C2) : un fichier déjà présent n'est jamais régénéré sans
    # changement de réglage ou suppression explicite.
    chemin_existant = tmp_path / "voix_plan_1.mp3"
    chemin_existant.write_bytes(b"deja-la")
    requests_post.return_value = _fausse_reponse_http(base64.b64encode(b"nouveau-audio").decode())
    plans = [Plan(numero=1, texte="Un"), Plan(numero=2, texte="Deux")]

    chemins = generer_voix_pour_plans(plans, tmp_path)

    assert chemins[1].read_bytes() == b"deja-la"  # pas régénéré
    assert chemins[2].read_bytes() == b"nouveau-audio"  # manquant -> généré
    requests_post.assert_called_once()  # un seul appel, pour le plan 2 seulement


@patch("fabrique.voice.config.GOOGLE_TTS_API_KEY", "fausse-cle")
@patch("fabrique.voice.requests.post")
def test_generer_voix_pour_plans_forcer_regenere_meme_si_present(requests_post, tmp_path):
    chemin_existant = tmp_path / "voix_plan_1.mp3"
    chemin_existant.write_bytes(b"ancien-audio")
    requests_post.return_value = _fausse_reponse_http(base64.b64encode(b"nouveau-audio").decode())
    plans = [Plan(numero=1, texte="Un")]

    chemins = generer_voix_pour_plans(plans, tmp_path, forcer=True)

    assert chemins[1].read_bytes() == b"nouveau-audio"
    requests_post.assert_called_once()


def test_lister_voix_retourne_une_liste_courte_et_non_vide():
    voix = lister_voix()
    assert 1 <= len(voix) <= 10
    noms = [v.nom for v in voix]
    assert VOIX_PAR_DEFAUT in noms
    assert all(v.genre in ("femme", "homme") for v in voix)


def test_lister_voix_sans_argument_ne_retourne_que_le_francais():
    noms = [v.nom for v in lister_voix()]
    assert all(nom.startswith("fr-FR-") for nom in noms)


def test_lister_voix_fr_filtre_explicitement_sur_le_francais():
    noms = [v.nom for v in lister_voix("fr")]
    assert all(nom.startswith("fr-FR-") for nom in noms)
    assert len(noms) == 4


def test_lister_voix_es_ne_retourne_que_l_espagnol():
    voix = lister_voix("es")
    noms = [v.nom for v in voix]
    assert all(nom.startswith("es-ES-") for nom in noms)
    # 2 hommes et 2 femmes, confirmé par l'appel réel à voices:list (E, F, G, H).
    assert len(noms) == 4
    assert sum(1 for v in voix if v.genre == "homme") == 2
    assert sum(1 for v in voix if v.genre == "femme") == 2


def test_voix_par_defaut_fr_inchangee():
    assert voix_par_defaut("fr") == VOIX_PAR_DEFAUT


def test_voix_par_defaut_es_est_la_premiere_voix_homme():
    assert voix_par_defaut("es") == "es-ES-Standard-E"


def test_valider_coherence_langue_voix_accepte_une_voix_coherente():
    valider_coherence_langue_voix("fr", "fr-FR-Standard-B")
    valider_coherence_langue_voix("es", "es-ES-Standard-F")


def test_valider_coherence_langue_voix_refuse_une_voix_incoherente():
    with pytest.raises(LangueVoixIncoherenteError) as exc_info:
        valider_coherence_langue_voix("es", "fr-FR-Standard-A")
    assert "fr-FR-Standard-A" in str(exc_info.value)
    assert "es" in str(exc_info.value)


@patch("fabrique.voice.config.GOOGLE_TTS_API_KEY", "fausse-cle")
@patch("fabrique.voice.requests.post")
def test_appel_google_tts_derive_le_languagecode_depuis_la_voix_francaise(requests_post, tmp_path):
    requests_post.return_value = _fausse_reponse_http(base64.b64encode(b"audio").decode())

    generer_voix("Bonjour", tmp_path / "v.mp3", voix="fr-FR-Standard-B")

    _, kwargs = requests_post.call_args
    assert kwargs["json"]["voice"]["languageCode"] == "fr-FR"


@patch("fabrique.voice.config.GOOGLE_TTS_API_KEY", "fausse-cle")
@patch("fabrique.voice.requests.post")
def test_appel_google_tts_derive_le_languagecode_depuis_la_voix_espagnole(requests_post, tmp_path):
    requests_post.return_value = _fausse_reponse_http(base64.b64encode(b"audio").decode())

    generer_voix("Hola", tmp_path / "v.mp3", voix="es-ES-Standard-E")

    _, kwargs = requests_post.call_args
    assert kwargs["json"]["voice"]["languageCode"] == "es-ES"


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
