from collections import Counter
from dataclasses import dataclass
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
    vfx,
)
from PIL import Image, ImageDraw, ImageFont

from fabrique import config
from fabrique.logs import FournisseurError
from fabrique.script import Plan

POLICE = "/System/Library/Fonts/Supplemental/Arial.ttf"
VOLUME_MUSIQUE = 0.2
# Fondus en dur (PLAN Phase 10, décision de cadrage du 2026-12-10) : 1 s à l'entrée,
# 2 s à la sortie, appliqués après la boucle éventuelle (afx.AudioLoop), donc sur la
# durée déjà bouclée de la musique.
DUREE_FONDU_ENTREE_MUSIQUE = 1.0
DUREE_FONDU_SORTIE_MUSIQUE = 2.0
STROKE_WIDTH_SOUS_TITRE = 3
PADDING_BANDEAU_PX = 20
TAILLE_POLICE_SOUS_TITRE = 56
LARGEUR_SOUS_TITRE_PX = int(config.VIDEO_WIDTH * 0.9)
# Le découpage automatique en lignes de moviepy (method="caption") sous-estime la largeur
# réelle du texte à ce gabarit et tronque des mots en plein milieu ; on découpe donc
# nous-mêmes les lignes à partir de la largeur réelle mesurée par la police, avec une
# marge de sécurité pour le contour (stroke) qui épaissit légèrement chaque glyphe.
MARGE_SECURITE_STROKE_PX = 2 * STROKE_WIDTH_SOUS_TITRE

# Nombre maximal de lignes par sous-titre affiché à l'écran (PLAN Phase 4, invariant) —
# un plan dont le texte dépasse cette limite est découpé en segments successifs.
LIGNES_MAX_SOUS_TITRE = 2
# Texte de référence (ascendantes et descendantes, 2 lignes pleines) utilisé pour fixer
# une hauteur de zone sous-titre stable, indépendante du contenu réellement affiché.
_TEXTE_REFERENCE_2_LIGNES = "Ag\nAg"
# Un seul échantillon de couleur couvrant au moins cette proportion des pixels (image
# réduite pour l'analyse) est considéré comme "la" couleur dominante simple de l'image ;
# sinon, on retombe sur la couleur moyenne du bord de l'image (PLAN Phase 9, P9-C7 — voir
# _couleur_moyenne_bord).
SEUIL_COULEUR_DOMINANTE = 0.5
TAILLE_ECHANTILLON_COULEUR = (50, 50)

# Position du bandeau de sous-titres (PLAN Phase 9, P9-C3) : haut/bas uniquement, pour
# garder l'invariant "les zones ne se chevauchent jamais" (Phase 4) sans redessiner la
# mise en page en 3 zones qu'exigerait une position médiane.
POSITIONS_SOUS_TITRE = ("bas", "haut")
POSITION_PAR_DEFAUT = "bas"

# Amplitude du zoom lent (PLAN Phase 10, décision de cadrage du 2026-12-10) : 8 % sur
# toute la durée du plan, zoom seul (pas de panoramique).
FACTEUR_ZOOM_KEN_BURNS = 1.08


@dataclass(frozen=True)
class StyleSousTitre:
    nom: str
    taille_police: int
    couleur_texte: str
    couleur_contour: str
    couleur_bandeau: str  # #RRGGBB


# 2 styles nommés au maximum (PLAN Phase 9, P9-C4/C5), une seule police (Arial) pour les
# deux — seuls la taille et les couleurs changent. "defaut" reprend exactement les
# valeurs déjà en place (aucun changement de rendu si rien n'est précisé, P9-C2).
STYLES_SOUS_TITRE: dict[str, "StyleSousTitre"] = {
    "defaut": StyleSousTitre(
        nom="defaut",
        taille_police=TAILLE_POLICE_SOUS_TITRE,
        couleur_texte="white",
        couleur_contour="black",
        couleur_bandeau=config.SOUS_TITRE_COULEUR_BANDEAU,
    ),
    "contraste": StyleSousTitre(
        nom="contraste",
        taille_police=72,
        couleur_texte="black",
        couleur_contour="white",
        couleur_bandeau="#FFD400",
    ),
}
STYLE_PAR_DEFAUT = "defaut"


def _decouper_lignes(texte: str, largeur_max_px: int, taille_police: int = TAILLE_POLICE_SOUS_TITRE) -> str:
    police = ImageFont.truetype(POLICE, taille_police)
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


def _hauteur_reelle_texte(texte_decoupe: str, taille_police: int = TAILLE_POLICE_SOUS_TITRE) -> int:
    """Mesure par rendu pixel la hauteur réellement occupée par ce texte multi-lignes.

    moviepy calcule sa propre hauteur via une API privée de Pillow
    (ImageDraw._multiline_spacing) absente des versions récentes de Pillow ; il retombe
    alors sur un calcul que son propre code qualifie de non fiable, qui sous-estime la
    hauteur réelle de plus en plus à mesure que le nombre de lignes augmente, tronquant
    les dernières lignes des sous-titres longs. On mesure donc nous-mêmes, sur un canvas
    de secours volontairement surdimensionné pour ne jamais couper la mesure elle-même.
    """
    police = ImageFont.truetype(POLICE, taille_police)
    ascent, _ = police.getmetrics()
    nb_lignes = texte_decoupe.count("\n") + 1
    hauteur_scratch = ascent + nb_lignes * (taille_police * 2)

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


def _hauteur_texte_max_sous_titre(taille_police: int = TAILLE_POLICE_SOUS_TITRE) -> int:
    """Hauteur de référence pour LIGNES_MAX_SOUS_TITRE lignes pleines — sert à fixer une
    fois pour toutes la hauteur de la zone sous-titre, indépendamment du contenu réel de
    chaque segment affiché (1 ou 2 lignes)."""
    return _hauteur_reelle_texte(_TEXTE_REFERENCE_2_LIGNES, taille_police)


def _zones_video(taille_police: int = TAILLE_POLICE_SOUS_TITRE) -> tuple[int, int]:
    """Retourne (hauteur de la zone image, hauteur de la zone sous-titre). Les deux zones
    sont fixes et couvrent exactement toute la hauteur de la vidéo, sans jamais se
    chevaucher (PLAN Phase 4, invariant) — contrairement à l'ancien bandeau, dont la
    hauteur dépendait du texte et pouvait grandir par-dessus l'image. taille_police
    (PLAN Phase 9) : une police plus grande (style "contraste") exige une zone plus
    haute pour les 2 lignes de référence."""
    hauteur_sous_titre = (
        _hauteur_texte_max_sous_titre(taille_police) + 2 * PADDING_BANDEAU_PX + config.SOUS_TITRE_MARGE_BASSE_PX
    )
    hauteur_image = config.VIDEO_HEIGHT - hauteur_sous_titre
    return hauteur_image, hauteur_sous_titre


def _dimensions_contenues(
    largeur_source: int, hauteur_source: int, largeur_zone: int, hauteur_zone: int
) -> tuple[int, int]:
    """Dimensions obtenues en réduisant (largeur_source, hauteur_source) pour qu'il tienne
    entièrement dans (largeur_zone, hauteur_zone) sans jamais dépasser ni être rogné —
    ratio d'aspect toujours préservé (PLAN Phase 4, P4-C5)."""
    echelle = min(largeur_zone / largeur_source, hauteur_zone / hauteur_source)
    return round(largeur_source * echelle), round(hauteur_source * echelle)


def _couleur_moyenne_bord(image: Image.Image) -> tuple[int, int, int]:
    """Couleur moyenne des pixels de bordure de l'image (PLAN Phase 9, P9-C7) — repli
    utilisé quand l'image n'a pas de couleur dominante simple (ex. photographie OpenAI,
    rarement dominée à ≥50 % par une seule couleur). Reflète le bord réel de l'image
    plutôt qu'un gris fixe, pour ne pas trancher visuellement avec son contenu."""
    pixels = np.array(image.convert("RGB"))
    bord = np.concatenate([pixels[0, :, :], pixels[-1, :, :], pixels[:, 0, :], pixels[:, -1, :]])
    moyenne = bord.mean(axis=0)
    return tuple(int(round(c)) for c in moyenne)


def _couleur_fond_image(chemin_image: Path, seuil: float = SEUIL_COULEUR_DOMINANTE) -> tuple[int, int, int]:
    """Couleur dominante de l'image si elle couvre au moins `seuil` des pixels d'un
    échantillon réduit (image jugée "simple" — typiquement fal.ai), sinon la couleur
    moyenne du bord de l'image (PLAN Phase 9, P9-C7 — typiquement une photographie
    OpenAI, qui n'a presque jamais de couleur dominante unique)."""
    with Image.open(chemin_image) as image:
        echantillon = image.convert("RGB").resize(TAILLE_ECHANTILLON_COULEUR)
        pixels = list(echantillon.getdata())

        couleur, nb = Counter(pixels).most_common(1)[0]
        if nb / len(pixels) >= seuil:
            return couleur
        return _couleur_moyenne_bord(image)


def _decouper_en_segments(
    texte: str,
    largeur_max_px: int,
    lignes_max: int = LIGNES_MAX_SOUS_TITRE,
    taille_police: int = TAILLE_POLICE_SOUS_TITRE,
) -> list[str]:
    """Découpe le texte en segments d'au plus `lignes_max` lignes chacun, qui s'enchaînent
    dans le temps (PLAN Phase 4, P4-C2/C3). Réutilise _decouper_lignes pour le découpage
    en lignes proprement dit : un segment ne coupe donc jamais un mot, y compris s'il
    doit être redécoupé pour respecter la limite de lignes."""
    lignes = _decouper_lignes(texte, largeur_max_px, taille_police).split("\n")
    return ["\n".join(lignes[i : i + lignes_max]) for i in range(0, len(lignes), lignes_max)]


def _repartir_duree_par_segment(segments: list[str], duree_totale: float) -> list[float]:
    """Répartit la durée totale entre les segments proportionnellement à leur nombre de
    mots — approximation du rythme de la voix off, sans timestamps mot à mot (PLAN
    Phase 4). Le dernier segment absorbe l'écart d'arrondi flottant pour que la somme
    corresponde exactement à duree_totale."""
    poids = [len(segment.split()) for segment in segments]
    total_mots = sum(poids)
    durees = [duree_totale * p / total_mots for p in poids]
    durees[-1] += duree_totale - sum(durees)
    return durees


def _zone_image(chemin_image: Path, largeur: int, hauteur: int, duree: float):
    """Image ajustée en « contain » dans sa zone : jamais rognée, jamais déformée,
    réduite si besoin avec un fond uni autour (couleur dominante de l'image, ou couleur
    de repli configurée — jamais un noir brut) (PLAN Phase 4, P4-C1/P4-C5)."""
    with Image.open(chemin_image) as image_source:
        largeur_source, hauteur_source = image_source.size
    largeur_image, hauteur_image = _dimensions_contenues(largeur_source, hauteur_source, largeur, hauteur)

    fond = ColorClip(size=(largeur, hauteur), color=_couleur_fond_image(chemin_image)).with_duration(duree)
    image = (
        ImageClip(str(chemin_image))
        .resized((largeur_image, hauteur_image))
        .with_duration(duree)
        .with_position("center")
    )
    return CompositeVideoClip([fond, image], size=(largeur, hauteur)).with_duration(duree)


def _direction_zoom(index: int) -> str:
    """Alternance zoom avant / zoom arrière d'un plan à l'autre (PLAN Phase 10,
    décision de cadrage du 2026-12-10) — index pair -> avant, impair -> arrière."""
    return "avant" if index % 2 == 0 else "arriere"


def _appliquer_mouvement(clip, largeur: int, hauteur: int, duree: float, zoom: str | None):
    """Applique un zoom lent (Ken Burns) à `clip` (déjà exactement de taille
    (largeur, hauteur)), sans jamais déborder de ce cadre : le résultat est ré-enveloppé
    dans un CompositeVideoClip de la MÊME taille, qui rogne automatiquement tout
    débordement dû à l'agrandissement (PLAN Phase 10) — le mouvement reste donc confiné à
    la zone image, jamais au cadre complet de la vidéo. zoom=None retourne `clip`
    inchangé (comportement par défaut, non-régression)."""
    if zoom is None:
        return clip

    if zoom == "avant":
        facteur = lambda t: 1 + (FACTEUR_ZOOM_KEN_BURNS - 1) * min(t / duree, 1)
    elif zoom == "arriere":
        facteur = lambda t: FACTEUR_ZOOM_KEN_BURNS - (FACTEUR_ZOOM_KEN_BURNS - 1) * min(t / duree, 1)
    else:
        raise ValueError(f"direction de zoom inconnue : {zoom!r} (attendu : 'avant' ou 'arriere')")

    # Centrage explicite par une position numérique fonction de t, plutôt que la chaîne
    # "center" : la taille du clip varie au fil du temps (vfx.Resize), et seule une
    # position calculée avec le même facteur à chaque instant reste garantie centrée.
    position = lambda t: ((largeur - largeur * facteur(t)) / 2, (hauteur - hauteur * facteur(t)) / 2)
    clip_zoome = clip.with_effects([vfx.Resize(facteur)]).with_position(position)
    return CompositeVideoClip([clip_zoome], size=(largeur, hauteur)).with_duration(duree)


def _zone_sous_titre(texte: str, largeur: int, hauteur: int, duree: float, style: StyleSousTitre):
    """Sous-titre découpé en segments successifs d'au plus 2 lignes, synchronisés avec la
    voix (durée proportionnelle au nombre de mots de chaque segment), sur un fond de
    couleur pleine occupant toute la zone réservée (PLAN Phase 4, P4-C2/C3/C4). `style`
    (PLAN Phase 9) fixe la taille de police et les couleurs — une seule police (Arial)
    pour tous les styles, voir STYLES_SOUS_TITRE."""
    segments = _decouper_en_segments(
        texte, LARGEUR_SOUS_TITRE_PX - MARGE_SECURITE_STROKE_PX, taille_police=style.taille_police
    )
    durees = _repartir_duree_par_segment(segments, duree)

    bandeau = ColorClip(
        size=(largeur, hauteur), color=config.couleur_rgb_depuis_hex(style.couleur_bandeau)
    ).with_duration(duree)

    clips = [bandeau]
    t_courant = 0.0
    for segment, duree_segment in zip(segments, durees):
        hauteur_texte = _hauteur_reelle_texte(segment, taille_police=style.taille_police)
        # Centré dans la zone entière (pas seulement dans la hauteur de texte de
        # référence) : un segment d'une seule ligne doit paraître centré, pas plaqué en
        # haut avec un vide en dessous.
        y_texte = (hauteur - hauteur_texte) / 2
        clips.append(
            TextClip(
                font=POLICE,
                text=segment,
                font_size=style.taille_police,
                color=style.couleur_texte,
                stroke_color=style.couleur_contour,
                stroke_width=STROKE_WIDTH_SOUS_TITRE,
                size=(LARGEUR_SOUS_TITRE_PX, hauteur_texte),
                method="caption",
                text_align="center",
                # moviepy centre verticalement par défaut en utilisant sa propre estimation
                # (non fiable) de la hauteur du texte. "top" ancre le dessin exactement là
                # où on l'a mesuré.
                vertical_align="top",
            )
            .with_start(t_courant)
            .with_duration(duree_segment)
            .with_position(("center", y_texte))
        )
        t_courant += duree_segment

    return CompositeVideoClip(clips, size=(largeur, hauteur)).with_duration(duree)


def _plan_en_clip(
    chemin_image: Path,
    chemin_voix: Path,
    texte: str,
    sous_titres_actifs: bool = True,
    position_sous_titre: str = POSITION_PAR_DEFAUT,
    style: str = STYLE_PAR_DEFAUT,
    zoom: str | None = None,
):
    """sous_titres_actifs=False (PLAN Phase 9, P9-C1) : l'image occupe tout le cadre,
    sans bandeau ni texte incrusté. position_sous_titre (P9-C3) : "bas" (défaut,
    comportement inchangé, P9-C2) ou "haut" — les deux zones couvrent toujours
    exactement le cadre entier, sans jamais se chevaucher (invariant Phase 4). style
    (P9-C4/C5) : nom d'une entrée de STYLES_SOUS_TITRE. zoom (PLAN Phase 10) : "avant",
    "arriere" ou None (défaut, statique — non-régression) ; voir _appliquer_mouvement,
    toujours confiné à la zone image, jamais à la zone sous-titre."""
    try:
        audio = AudioFileClip(str(chemin_voix))
    except Exception as exc:
        raise FournisseurError("Assemblage vidéo", "lecture de la voix off", str(exc)) from exc

    duree = audio.duration

    if not sous_titres_actifs:
        zone_image = _zone_image(chemin_image, config.VIDEO_WIDTH, config.VIDEO_HEIGHT, duree)
        zone_image = _appliquer_mouvement(zone_image, config.VIDEO_WIDTH, config.VIDEO_HEIGHT, duree, zoom)
        plan = CompositeVideoClip(
            [zone_image.with_position((0, 0))], size=(config.VIDEO_WIDTH, config.VIDEO_HEIGHT)
        ).with_duration(duree)
        return plan.with_audio(audio)

    style_obj = STYLES_SOUS_TITRE[style]
    hauteur_zone_image, hauteur_zone_sous_titre = _zones_video(style_obj.taille_police)

    zone_image = _zone_image(chemin_image, config.VIDEO_WIDTH, hauteur_zone_image, duree)
    zone_image = _appliquer_mouvement(zone_image, config.VIDEO_WIDTH, hauteur_zone_image, duree, zoom)
    zone_sous_titre = _zone_sous_titre(texte, config.VIDEO_WIDTH, hauteur_zone_sous_titre, duree, style_obj)

    if position_sous_titre == "haut":
        y_sous_titre, y_image = 0, hauteur_zone_sous_titre
    else:
        y_image, y_sous_titre = 0, hauteur_zone_image

    plan = CompositeVideoClip(
        [zone_image.with_position((0, y_image)), zone_sous_titre.with_position((0, y_sous_titre))],
        size=(config.VIDEO_WIDTH, config.VIDEO_HEIGHT),
    ).with_duration(duree)
    return plan.with_audio(audio)


def assembler_video(
    plans: list[Plan],
    chemins_images: dict[int, Path],
    chemins_voix: dict[int, Path],
    chemin_musique: Path | None,
    chemin_sortie: Path,
    sous_titres_actifs: bool = True,
    position_sous_titre: str = POSITION_PAR_DEFAUT,
    style: str = STYLE_PAR_DEFAUT,
    mouvement_actif: bool = False,
) -> Path:
    clips = [
        _plan_en_clip(
            chemins_images[plan.numero],
            chemins_voix[plan.numero],
            plan.texte,
            sous_titres_actifs=sous_titres_actifs,
            position_sous_titre=position_sous_titre,
            style=style,
            zoom=_direction_zoom(i) if mouvement_actif else None,
        )
        for i, plan in enumerate(plans)
    ]
    video = concatenate_videoclips(clips, method="compose")

    if chemin_musique is not None:
        musique = AudioFileClip(str(chemin_musique)).with_effects(
            [
                afx.AudioLoop(duration=video.duration),
                afx.MultiplyVolume(VOLUME_MUSIQUE),
                afx.AudioFadeIn(DUREE_FONDU_ENTREE_MUSIQUE),
                afx.AudioFadeOut(DUREE_FONDU_SORTIE_MUSIQUE),
            ]
        )
        video = video.with_audio(CompositeAudioClip([video.audio, musique]))

    # temp_audiofile_path : le fichier audio temporaire de moviepy est écrit dans le
    # dossier de travail de la production, pas à la racine du projet (défaut moviepy :
    # le répertoire courant) — évite qu'un fichier TEMP_MPY_* ne traîne hors de output/
    # si l'écriture est interrompue avant le nettoyage automatique (PLAN Phase 9).
    video.write_videofile(
        str(chemin_sortie),
        fps=24,
        codec="libx264",
        audio_codec="aac",
        logger=None,
        temp_audiofile_path=str(chemin_sortie.parent),
    )
    return chemin_sortie
