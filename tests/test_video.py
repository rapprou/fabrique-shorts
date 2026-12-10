import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

from moviepy import VideoFileClip
from PIL import Image

from fabrique import config
from fabrique.script import Plan
from fabrique.video import assembler_video

FPS_AUDIO = 22050


def _creer_image(chemin: Path) -> Path:
    Image.new("RGB", (config.IMAGE_WIDTH, config.IMAGE_HEIGHT), color=(100, 150, 200)).save(chemin)
    return chemin


def _creer_voix_silencieuse(chemin: Path, duree: float) -> Path:
    nb_echantillons = int(duree * FPS_AUDIO)
    with wave.open(str(chemin), "wb") as fichier_wav:
        fichier_wav.setnchannels(1)
        fichier_wav.setsampwidth(2)
        fichier_wav.setframerate(FPS_AUDIO)
        fichier_wav.writeframes(b"\x00\x00" * nb_echantillons)
    return chemin


def test_assembler_video_produit_un_mp4_vertical_avec_sous_titres(tmp_path):
    plans = [Plan(numero=1, texte="Premier plan de test"), Plan(numero=2, texte="Second plan de test")]
    chemins_images = {
        1: _creer_image(tmp_path / "image_1.png"),
        2: _creer_image(tmp_path / "image_2.png"),
    }
    chemins_voix = {
        1: _creer_voix_silencieuse(tmp_path / "voix_1.wav", 1.0),
        2: _creer_voix_silencieuse(tmp_path / "voix_2.wav", 1.2),
    }
    chemin_sortie = tmp_path / "video.mp4"

    resultat = assembler_video(plans, chemins_images, chemins_voix, None, chemin_sortie)

    assert resultat == chemin_sortie
    assert chemin_sortie.exists()

    with VideoFileClip(str(chemin_sortie)) as video:
        assert video.size == [config.VIDEO_WIDTH, config.VIDEO_HEIGHT]
        assert video.audio is not None
        assert abs(video.duration - 2.2) < 0.3


def test_assembler_video_avec_musique_garde_une_piste_audio(tmp_path):
    plans = [Plan(numero=1, texte="Un seul plan")]
    chemins_images = {1: _creer_image(tmp_path / "image_1.png")}
    chemins_voix = {1: _creer_voix_silencieuse(tmp_path / "voix_1.wav", 1.0)}
    chemin_musique = _creer_voix_silencieuse(tmp_path / "musique.wav", 3.0)
    chemin_sortie = tmp_path / "video_musique.mp4"

    assembler_video(plans, chemins_images, chemins_voix, chemin_musique, chemin_sortie)

    with VideoFileClip(str(chemin_sortie)) as video:
        assert video.audio is not None


def test_assembler_video_place_le_fichier_audio_temporaire_dans_le_dossier_de_sortie(tmp_path):
    # PLAN Phase 9 : le fichier audio temporaire de moviepy (TEMP_MPY_*) doit être écrit
    # dans le dossier de travail de la production (output/...), pas à la racine du
    # projet (défaut moviepy : le répertoire courant) — constaté en réel
    # (videoTEMP_MPY_wvf_snd.mp4 resté à la racine après une production).
    plans = [Plan(numero=1, texte="Un plan")]
    chemins_images = {1: _creer_image(tmp_path / "image_1.png")}
    chemins_voix = {1: _creer_voix_silencieuse(tmp_path / "voix_1.wav", 1.0)}
    dossier_sortie = tmp_path / "20261210-000000-sujet"
    dossier_sortie.mkdir()
    chemin_sortie = dossier_sortie / "video.mp4"

    video_factice = MagicMock()
    with patch("fabrique.video.concatenate_videoclips", return_value=video_factice):
        assembler_video(plans, chemins_images, chemins_voix, None, chemin_sortie)

    _, kwargs = video_factice.write_videofile.call_args
    assert kwargs["temp_audiofile_path"] == str(dossier_sortie)
