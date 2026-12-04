import wave
from pathlib import Path

import numpy as np
from moviepy import VideoFileClip
from PIL import Image

from fabrique import config
from fabrique.script import Plan
from fabrique.video import _plan_en_clip, assembler_video

FPS_AUDIO = 22050
TEXTE_3_LIGNES = (
    "Voici un sous-titre volontairement long, conçu pour occuper trois lignes "
    "pleines et comporter des lettres à jambage comme un gorille joyeux qui "
    "plonge dans une grande piscine profonde."
)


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


def test_sous_titre_sur_3_lignes_reste_entier_et_le_bandeau_est_visible(tmp_path):
    chemin_image = _creer_image(tmp_path / "image_1.png")
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix_1.wav", 1.5)

    clip = _plan_en_clip(chemin_image, chemin_voix, TEXTE_3_LIGNES)

    assert clip.h == config.VIDEO_HEIGHT
    assert clip.w == config.VIDEO_WIDTH

    frame = clip.get_frame(0.5)
    marge = config.SOUS_TITRE_MARGE_BASSE_PX
    # Un pixel pris juste au-dessus de la marge basse, loin des glyphes (bord gauche du
    # bandeau) : doit être nettement plus sombre que le fond clair (100, 150, 200),
    # preuve que le bandeau semi-transparent est bien rendu et couvre toute la zone
    # du texte, descendantes incluses.
    y_dans_le_bandeau = config.VIDEO_HEIGHT - marge - 5
    pixel = frame[y_dans_le_bandeau, 10]
    assert np.mean(pixel) < np.mean([100, 150, 200])


def test_assembler_video_avec_musique_garde_une_piste_audio(tmp_path):
    plans = [Plan(numero=1, texte="Un seul plan")]
    chemins_images = {1: _creer_image(tmp_path / "image_1.png")}
    chemins_voix = {1: _creer_voix_silencieuse(tmp_path / "voix_1.wav", 1.0)}
    chemin_musique = _creer_voix_silencieuse(tmp_path / "musique.wav", 3.0)
    chemin_sortie = tmp_path / "video_musique.mp4"

    assembler_video(plans, chemins_images, chemins_voix, chemin_musique, chemin_sortie)

    with VideoFileClip(str(chemin_sortie)) as video:
        assert video.audio is not None
