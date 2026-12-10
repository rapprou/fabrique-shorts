import struct
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from moviepy import ImageClip, VideoFileClip
from PIL import Image

from fabrique import config
from fabrique import video as fabrique_video
from fabrique.script import Plan
from fabrique.video import _appliquer_mouvement, _direction_zoom, assembler_video

FPS_AUDIO = 22050


def _creer_image(chemin: Path) -> Path:
    Image.new("RGB", (config.IMAGE_WIDTH, config.IMAGE_HEIGHT), color=(100, 150, 200)).save(chemin)
    return chemin


def _clip_degrade(largeur: int, hauteur: int, duree: float):
    """Image en dégradé (rouge croissant en x, vert croissant en y) : presque tous les
    pixels ont une valeur différente, ce qui rend un changement d'échelle (zoom)
    facilement détectable sans dépendre d'un pixel précis (PLAN Phase 10)."""
    degrade = np.zeros((hauteur, largeur, 3), dtype=np.uint8)
    degrade[:, :, 0] = np.linspace(0, 255, largeur, dtype=np.uint8)[np.newaxis, :]
    degrade[:, :, 1] = np.linspace(0, 255, hauteur, dtype=np.uint8)[:, np.newaxis]
    return ImageClip(degrade).with_duration(duree)


def _creer_voix_silencieuse(chemin: Path, duree: float) -> Path:
    nb_echantillons = int(duree * FPS_AUDIO)
    with wave.open(str(chemin), "wb") as fichier_wav:
        fichier_wav.setnchannels(1)
        fichier_wav.setsampwidth(2)
        fichier_wav.setframerate(FPS_AUDIO)
        fichier_wav.writeframes(b"\x00\x00" * nb_echantillons)
    return chemin


def _creer_musique_amplitude_constante(chemin: Path, duree: float, amplitude: int = 10000) -> Path:
    """Piste à amplitude constante (PLAN Phase 10) : sert à mesurer l'enveloppe des
    fondus d'entrée/sortie appliqués par assembler_video, sans dépendre d'un vrai
    fichier audio."""
    nb_echantillons = int(duree * FPS_AUDIO)
    with wave.open(str(chemin), "wb") as fichier_wav:
        fichier_wav.setnchannels(1)
        fichier_wav.setsampwidth(2)
        fichier_wav.setframerate(FPS_AUDIO)
        fichier_wav.writeframes(struct.pack("<h", amplitude) * nb_echantillons)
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


# --- Mouvement Ken Burns (PLAN Phase 10) -----------------------------------


def test_direction_zoom_alterne_avant_arriere():
    assert _direction_zoom(0) == "avant"
    assert _direction_zoom(1) == "arriere"
    assert _direction_zoom(2) == "avant"
    assert _direction_zoom(3) == "arriere"


def test_appliquer_mouvement_sans_zoom_ne_change_rien():
    clip = _clip_degrade(100, 100, 2.0)
    resultat = _appliquer_mouvement(clip, 100, 100, 2.0, None)
    assert (resultat.get_frame(0.0) == clip.get_frame(0.0)).all()
    assert (resultat.get_frame(1.9) == clip.get_frame(1.9)).all()


def test_appliquer_mouvement_garde_la_taille_dorigine():
    clip = _clip_degrade(100, 100, 2.0)
    for zoom in ("avant", "arriere"):
        resultat = _appliquer_mouvement(clip, 100, 100, 2.0, zoom)
        assert resultat.size == (100, 100)


def test_appliquer_mouvement_zoom_avant_commence_sans_zoom():
    clip = _clip_degrade(200, 200, 2.0)
    resultat = _appliquer_mouvement(clip, 200, 200, 2.0, "avant")
    assert (resultat.get_frame(0.0) == clip.get_frame(0.0)).all()


def test_appliquer_mouvement_zoom_arriere_termine_sans_zoom():
    clip = _clip_degrade(200, 200, 2.0)
    resultat = _appliquer_mouvement(clip, 200, 200, 2.0, "arriere")
    assert (resultat.get_frame(1.999) == clip.get_frame(1.999)).all()


def test_appliquer_mouvement_zoom_avant_evolue_au_fil_du_temps():
    clip = _clip_degrade(200, 200, 2.0)
    resultat = _appliquer_mouvement(clip, 200, 200, 2.0, "avant")
    assert not (resultat.get_frame(0.0) == resultat.get_frame(1.95)).all()


def test_appliquer_mouvement_zoom_arriere_evolue_au_fil_du_temps():
    clip = _clip_degrade(200, 200, 2.0)
    resultat = _appliquer_mouvement(clip, 200, 200, 2.0, "arriere")
    assert not (resultat.get_frame(0.0) == resultat.get_frame(1.95)).all()


def test_appliquer_mouvement_direction_inconnue_leve_une_erreur():
    clip = _clip_degrade(100, 100, 2.0)
    with pytest.raises(ValueError):
        _appliquer_mouvement(clip, 100, 100, 2.0, "diagonale")


def test_assembler_video_mouvement_desactive_par_defaut(tmp_path):
    # Non-régression (PLAN Phase 10) : sans préciser mouvement_actif, aucun zoom n'est
    # transmis aux plans — comportement identique à avant cette phase.
    plans = [Plan(numero=1, texte="Un seul plan")]
    chemins_images = {1: _creer_image(tmp_path / "image_1.png")}
    chemins_voix = {1: _creer_voix_silencieuse(tmp_path / "voix_1.wav", 1.0)}
    chemin_sortie = tmp_path / "video.mp4"

    espion = MagicMock(wraps=fabrique_video._plan_en_clip)
    with patch.object(fabrique_video, "_plan_en_clip", espion):
        assembler_video(plans, chemins_images, chemins_voix, None, chemin_sortie)

    zooms = [kwargs.get("zoom") for _, kwargs in espion.call_args_list]
    assert zooms == [None]


def test_assembler_video_mouvement_actif_alterne_le_zoom_par_plan(tmp_path):
    plans = [Plan(numero=i, texte=f"Plan {i}") for i in (1, 2, 3)]
    chemins_images = {i: _creer_image(tmp_path / f"image_{i}.png") for i in (1, 2, 3)}
    chemins_voix = {i: _creer_voix_silencieuse(tmp_path / f"voix_{i}.wav", 1.0) for i in (1, 2, 3)}
    chemin_sortie = tmp_path / "video.mp4"

    espion = MagicMock(wraps=fabrique_video._plan_en_clip)
    with patch.object(fabrique_video, "_plan_en_clip", espion):
        assembler_video(plans, chemins_images, chemins_voix, None, chemin_sortie, mouvement_actif=True)

    zooms = [kwargs.get("zoom") for _, kwargs in espion.call_args_list]
    assert zooms == ["avant", "arriere", "avant"]


# --- Fondus d'entrée/sortie de la musique (PLAN Phase 10) -------------------


def test_assembler_video_musique_a_un_fondu_dentree_et_de_sortie(tmp_path):
    duree_totale = 6.0
    plans = [Plan(numero=1, texte="Un plan")]
    chemins_images = {1: _creer_image(tmp_path / "image_1.png")}
    chemins_voix = {1: _creer_voix_silencieuse(tmp_path / "voix_1.wav", duree_totale)}
    chemin_musique = _creer_musique_amplitude_constante(tmp_path / "musique.wav", duree_totale)
    chemin_sortie = tmp_path / "video_fondu.mp4"

    assembler_video(plans, chemins_images, chemins_voix, chemin_musique, chemin_sortie)

    with VideoFileClip(str(chemin_sortie)) as video_produite:
        amplitude_debut = np.abs(video_produite.audio.subclipped(0.05, 0.15).to_soundarray(fps=FPS_AUDIO)).mean()
        amplitude_milieu = np.abs(video_produite.audio.subclipped(3.0, 3.1).to_soundarray(fps=FPS_AUDIO)).mean()
        amplitude_fin = np.abs(video_produite.audio.subclipped(5.8, 5.9).to_soundarray(fps=FPS_AUDIO)).mean()

    assert amplitude_debut < amplitude_milieu * 0.5, "pas de fondu d'entrée détecté"
    assert amplitude_fin < amplitude_milieu * 0.5, "pas de fondu de sortie détecté"


def test_assembler_video_musique_plus_courte_est_bouclee_et_le_fondu_de_sortie_reste_a_la_fin(tmp_path):
    # PLAN Phase 10 (P10-C7) : une piste plus courte que la vidéo est bouclée pour
    # couvrir toute sa durée, et le fondu de sortie s'applique à la fin de la VIDÉO
    # (après la boucle), pas à la fin de la piste d'origine.
    duree_totale = 6.0
    duree_musique = 2.0  # bouclée 3 fois pour couvrir les 6s
    plans = [Plan(numero=1, texte="Un plan")]
    chemins_images = {1: _creer_image(tmp_path / "image_1.png")}
    chemins_voix = {1: _creer_voix_silencieuse(tmp_path / "voix_1.wav", duree_totale)}
    chemin_musique = _creer_musique_amplitude_constante(tmp_path / "musique.wav", duree_musique)
    chemin_sortie = tmp_path / "video_bouclee.mp4"

    assembler_video(plans, chemins_images, chemins_voix, chemin_musique, chemin_sortie)

    with VideoFileClip(str(chemin_sortie)) as video_produite:
        assert abs(video_produite.duration - duree_totale) < 0.3
        # 3e répétition de la boucle (t=4.0s, bien après la fin de la piste d'origine à 2s).
        amplitude_boucle = np.abs(video_produite.audio.subclipped(4.0, 4.1).to_soundarray(fps=FPS_AUDIO)).mean()
        amplitude_fin = np.abs(video_produite.audio.subclipped(5.8, 5.9).to_soundarray(fps=FPS_AUDIO)).mean()

    assert amplitude_boucle > 0, "la musique ne joue plus après la fin de la piste d'origine (boucle manquante)"
    assert amplitude_fin < amplitude_boucle * 0.5, "pas de fondu de sortie à la toute fin de la vidéo"
