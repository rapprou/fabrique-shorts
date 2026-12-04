from pathlib import Path

import numpy as np
from moviepy import (
    AudioFileClip,
    ColorClip,
    CompositeAudioClip,
    CompositeVideoClip,
    ImageClip,
    TextClip,
    afx,
    concatenate_videoclips,
)
from PIL import Image, ImageDraw, ImageFont

from fabrique import config
from fabrique.logs import FournisseurError
from fabrique.script import Plan

POLICE = "/System/Library/Fonts/Supplemental/Arial.ttf"
ZOOM_PAR_SECONDE = 0.015
VOLUME_MUSIQUE = 0.2
STROKE_WIDTH_SOUS_TITRE = 3
PADDING_BANDEAU_PX = 20
TAILLE_POLICE_SOUS_TITRE = 56
LARGEUR_SOUS_TITRE_PX = int(config.VIDEO_WIDTH * 0.9)
# Le découpage automatique en lignes de moviepy (method="caption") sous-estime la largeur
# réelle du texte à ce gabarit et tronque des mots en plein milieu ; on découpe donc
# nous-mêmes les lignes à partir de la largeur réelle mesurée par la police, avec une
# marge de sécurité pour le contour (stroke) qui épaissit légèrement chaque glyphe.
MARGE_SECURITE_STROKE_PX = 2 * STROKE_WIDTH_SOUS_TITRE


def _decouper_lignes(texte: str, largeur_max_px: int) -> str:
    police = ImageFont.truetype(POLICE, TAILLE_POLICE_SOUS_TITRE)
    lignes: list[str] = []
    ligne = ""
    for mot in texte.split():
        essai = f"{ligne} {mot}".strip()
        if police.getlength(essai) <= largeur_max_px:
            ligne = essai
        else:
            if ligne:
                lignes.append(ligne)
            ligne = mot
    if ligne:
        lignes.append(ligne)
    return "\n".join(lignes)


def _hauteur_reelle_texte(texte_decoupe: str) -> int:
    """Mesure par rendu pixel la hauteur réellement occupée par ce texte multi-lignes.

    moviepy calcule sa propre hauteur via une API privée de Pillow
    (ImageDraw._multiline_spacing) absente des versions récentes de Pillow ; il retombe
    alors sur un calcul que son propre code qualifie de non fiable, qui sous-estime la
    hauteur réelle de plus en plus à mesure que le nombre de lignes augmente, tronquant
    les dernières lignes des sous-titres longs. On mesure donc nous-mêmes, sur un canvas
    de secours volontairement surdimensionné pour ne jamais couper la mesure elle-même.
    """
    police = ImageFont.truetype(POLICE, TAILLE_POLICE_SOUS_TITRE)
    ascent, _ = police.getmetrics()
    nb_lignes = texte_decoupe.count("\n") + 1
    hauteur_scratch = ascent + nb_lignes * (TAILLE_POLICE_SOUS_TITRE * 2)

    image = Image.new("L", (LARGEUR_SOUS_TITRE_PX, hauteur_scratch), color=255)
    dessin = ImageDraw.Draw(image)
    dessin.multiline_text(
        (LARGEUR_SOUS_TITRE_PX // 2, ascent + STROKE_WIDTH_SOUS_TITRE),
        texte_decoupe,
        font=police,
        fill=0,
        stroke_width=STROKE_WIDTH_SOUS_TITRE,
        stroke_fill=0,
        spacing=4,
        align="center",
        anchor="ms",
    )
    pixels = np.array(image)
    lignes_encrees = np.where((pixels < 250).any(axis=1))[0]
    marge_securite_px = 2
    return int(lignes_encrees.max()) + 1 + marge_securite_px


def _position_bandeau(hauteur_texte: int, marge_basse: int, padding: int = PADDING_BANDEAU_PX) -> tuple[int, int]:
    """Calcule (y du bandeau, hauteur du bandeau) pour que le bandeau + son padding
    englobent tout le texte (y compris les descendantes des g, p, j) et respectent
    la marge basse demandée, quel que soit le nombre de lignes du sous-titre."""
    hauteur_bandeau = hauteur_texte + 2 * padding
    y_bandeau = config.VIDEO_HEIGHT - marge_basse - hauteur_bandeau
    return y_bandeau, hauteur_bandeau


def _plan_en_clip(chemin_image: Path, chemin_voix: Path, texte: str):
    try:
        audio = AudioFileClip(str(chemin_voix))
    except Exception as exc:
        raise FournisseurError("Assemblage vidéo", "lecture de la voix off", str(exc)) from exc

    duree = audio.duration

    image = ImageClip(str(chemin_image)).resized((config.VIDEO_WIDTH, config.VIDEO_HEIGHT)).with_duration(duree)
    image_animee = image.resized(lambda t: 1 + ZOOM_PAR_SECONDE * t).with_position("center")

    texte_decoupe = _decouper_lignes(texte, LARGEUR_SOUS_TITRE_PX - MARGE_SECURITE_STROKE_PX)
    hauteur_sous_titre = _hauteur_reelle_texte(texte_decoupe)

    sous_titre = TextClip(
        font=POLICE,
        text=texte_decoupe,
        font_size=TAILLE_POLICE_SOUS_TITRE,
        color="white",
        stroke_color="black",
        stroke_width=STROKE_WIDTH_SOUS_TITRE,
        size=(LARGEUR_SOUS_TITRE_PX, hauteur_sous_titre),
        method="caption",
        text_align="center",
        # moviepy centre verticalement par défaut en utilisant sa propre estimation
        # (non fiable) de la hauteur du texte, ce qui décale le dessin réel par
        # rapport à notre mesure. "top" ancre le dessin exactement là où on l'a mesuré.
        vertical_align="top",
    ).with_duration(duree)

    y_bandeau, hauteur_bandeau = _position_bandeau(sous_titre.h, config.SOUS_TITRE_MARGE_BASSE_PX)

    bandeau = (
        ColorClip(size=(config.VIDEO_WIDTH, hauteur_bandeau), color=(0, 0, 0))
        .with_opacity(config.SOUS_TITRE_OPACITE_BANDEAU)
        .with_duration(duree)
        .with_position((0, y_bandeau))
    )
    sous_titre = sous_titre.with_position(("center", y_bandeau + PADDING_BANDEAU_PX))

    plan = CompositeVideoClip(
        [image_animee, bandeau, sous_titre],
        size=(config.VIDEO_WIDTH, config.VIDEO_HEIGHT),
    ).with_duration(duree)
    return plan.with_audio(audio)


def assembler_video(
    plans: list[Plan],
    chemins_images: dict[int, Path],
    chemins_voix: dict[int, Path],
    chemin_musique: Path | None,
    chemin_sortie: Path,
) -> Path:
    clips = [
        _plan_en_clip(chemins_images[plan.numero], chemins_voix[plan.numero], plan.texte)
        for plan in plans
    ]
    video = concatenate_videoclips(clips, method="compose")

    if chemin_musique is not None:
        musique = AudioFileClip(str(chemin_musique)).with_effects(
            [afx.AudioLoop(duration=video.duration), afx.MultiplyVolume(VOLUME_MUSIQUE)]
        )
        video = video.with_audio(CompositeAudioClip([video.audio, musique]))

    video.write_videofile(str(chemin_sortie), fps=24, codec="libx264", audio_codec="aac", logger=None)
    return chemin_sortie
