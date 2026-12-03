from pathlib import Path

from moviepy import (
    AudioFileClip,
    CompositeAudioClip,
    CompositeVideoClip,
    ImageClip,
    TextClip,
    afx,
    concatenate_videoclips,
)

from fabrique import config
from fabrique.logs import FournisseurError
from fabrique.script import Plan

POLICE = "/System/Library/Fonts/Supplemental/Arial.ttf"
ZOOM_PAR_SECONDE = 0.015
VOLUME_MUSIQUE = 0.2


def _plan_en_clip(chemin_image: Path, chemin_voix: Path, texte: str):
    try:
        audio = AudioFileClip(str(chemin_voix))
    except Exception as exc:
        raise FournisseurError("Assemblage vidéo", "lecture de la voix off", str(exc)) from exc

    duree = audio.duration

    image = ImageClip(str(chemin_image)).resized((config.VIDEO_WIDTH, config.VIDEO_HEIGHT)).with_duration(duree)
    image_animee = image.resized(lambda t: 1 + ZOOM_PAR_SECONDE * t).with_position("center")

    sous_titre = (
        TextClip(
            font=POLICE,
            text=texte,
            font_size=56,
            color="white",
            stroke_color="black",
            stroke_width=2,
            size=(int(config.VIDEO_WIDTH * 0.9), None),
            method="caption",
            text_align="center",
        )
        .with_duration(duree)
        .with_position(("center", 0.82), relative=True)
    )

    plan = CompositeVideoClip(
        [image_animee, sous_titre],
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
