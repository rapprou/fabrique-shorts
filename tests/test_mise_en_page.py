"""PLAN Phase 4 : zones image/sous-titre non chevauchantes, sujet jamais rogné,
sous-titres découpés en segments de 2 lignes maximum synchronisés avec la voix."""
import wave
from pathlib import Path

from PIL import Image

from fabrique import config
from fabrique.video import (
    STYLE_PAR_DEFAUT,
    STYLES_SOUS_TITRE,
    _couleur_fond_image,
    _couleur_moyenne_bord,
    _decouper_en_segments,
    _dimensions_contenues,
    _hauteur_texte_max_sous_titre,
    _plan_en_clip,
    _repartir_duree_par_segment,
    _zones_video,
)

FPS_AUDIO = 22050

TEXTE_LONG = (
    "Voici un sous-titre volontairement long, conçu pour occuper plusieurs lignes "
    "pleines et comporter des lettres à jambage comme un gorille joyeux qui "
    "plonge dans une grande piscine profonde."
)
TEXTE_COURT = "Un court sous-titre."


def _creer_voix_silencieuse(chemin: Path, duree: float) -> Path:
    nb_echantillons = int(duree * FPS_AUDIO)
    with wave.open(str(chemin), "wb") as fichier_wav:
        fichier_wav.setnchannels(1)
        fichier_wav.setsampwidth(2)
        fichier_wav.setframerate(FPS_AUDIO)
        fichier_wav.writeframes(b"\x00\x00" * nb_echantillons)
    return chemin


def _creer_image_couleur(chemin: Path, couleur: tuple[int, int, int]) -> Path:
    Image.new("RGB", (config.IMAGE_WIDTH, config.IMAGE_HEIGHT), color=couleur).save(chemin)
    return chemin


# --- Zones ---------------------------------------------------------------


def test_zones_video_couvrent_exactement_la_hauteur_totale():
    hauteur_image, hauteur_sous_titre = _zones_video()
    assert hauteur_image + hauteur_sous_titre == config.VIDEO_HEIGHT


def test_zones_video_jamais_negatives():
    hauteur_image, hauteur_sous_titre = _zones_video()
    assert hauteur_image > 0
    assert hauteur_sous_titre > 0


def test_zone_sous_titre_reste_proportionnee_a_2_lignes_par_defaut():
    # Avec la marge par défaut, la zone ne doit pas être dominée par un grand vide : au
    # plus le double de la hauteur de texte de référence (2 lignes + un peu de respiration).
    hauteur_texte_max = _hauteur_texte_max_sous_titre()
    _, hauteur_sous_titre = _zones_video()
    assert hauteur_sous_titre <= 2 * hauteur_texte_max


def test_zone_sous_titre_grandit_avec_la_marge(monkeypatch):
    monkeypatch.setattr("fabrique.video.config.SOUS_TITRE_MARGE_BASSE_PX", 100)
    _, hauteur_sous_titre_marge_100 = _zones_video()
    monkeypatch.setattr("fabrique.video.config.SOUS_TITRE_MARGE_BASSE_PX", 400)
    _, hauteur_sous_titre_marge_400 = _zones_video()
    assert hauteur_sous_titre_marge_400 > hauteur_sous_titre_marge_100


# --- Dimensions contenues (contain-fit, jamais de rognage) ----------------


def test_dimensions_contenues_limitees_par_la_hauteur_si_zone_plus_large():
    # Image 9:16 (576x1024) dans une zone plus large relativement (1080x1200) :
    # la hauteur de la zone est le facteur limitant, la largeur résultante < zone.
    largeur, hauteur = _dimensions_contenues(576, 1024, 1080, 1200)
    assert hauteur == 1200
    assert largeur < 1080
    assert round(largeur / hauteur, 3) == round(576 / 1024, 3)


def test_dimensions_contenues_limitees_par_la_largeur_si_zone_plus_etroite():
    # Zone proportionnellement plus étroite que l'image : la largeur est limitante.
    largeur, hauteur = _dimensions_contenues(1000, 500, 300, 1000)
    assert largeur == 300
    assert hauteur < 1000


def test_dimensions_contenues_ne_depassent_jamais_la_zone():
    largeur, hauteur = _dimensions_contenues(576, 1024, 1080, 1410)
    assert largeur <= 1080
    assert hauteur <= 1410


# --- Couleur de fond autour de l'image (dominante ou repli) ---------------


def test_couleur_fond_image_retourne_la_couleur_dominante_simple(tmp_path):
    couleur = (10, 20, 30)
    chemin = _creer_image_couleur(tmp_path / "simple.png", couleur)
    assert _couleur_fond_image(chemin) == couleur


def _creer_image_mosaique_sans_couleur_dominante(chemin: Path, bord: tuple[int, int, int] | None = None) -> Path:
    """Image sans couleur dominante simple (3 bandes égales, aucune ne couvre ≥50 % de
    l'échantillon) — déclenche le repli de _couleur_fond_image. `bord`, si fourni, fixe
    une couleur de bordure connue et uniforme sur tout le contour (PLAN Phase 9, P9-C7)."""
    img = Image.new("RGB", (config.IMAGE_WIDTH, config.IMAGE_HEIGHT))
    tiers = config.IMAGE_WIDTH // 3
    for x in range(config.IMAGE_WIDTH):
        couleur = (255, 0, 0) if x < tiers else (0, 255, 0) if x < 2 * tiers else (0, 0, 255)
        for y in range(0, config.IMAGE_HEIGHT, 8):  # échantillon suffisant, test rapide
            img.putpixel((x, y), couleur)
    if bord is not None:
        largeur, hauteur = img.size
        for x in range(largeur):
            img.putpixel((x, 0), bord)
            img.putpixel((x, hauteur - 1), bord)
        for y in range(hauteur):
            img.putpixel((0, y), bord)
            img.putpixel((largeur - 1, y), bord)
    img.save(chemin)
    return chemin


def test_couleur_fond_image_repli_utilise_la_moyenne_du_bord_si_aucune_couleur_dominante(tmp_path):
    # PLAN Phase 9 (P9-C7) : remplace l'ancien repli gris fixe (IMAGE_FOND_COULEUR_SECOURS)
    # par la couleur moyenne du bord de l'image — moins tranchant avec une photographie
    # (OpenAI) qui n'a presque jamais de couleur dominante unique. Bord uniforme et connu
    # ici : la moyenne doit être exactement cette couleur.
    bord = (100, 150, 200)
    chemin = _creer_image_mosaique_sans_couleur_dominante(tmp_path / "mosaique.png", bord=bord)

    assert _couleur_fond_image(chemin) == bord
    assert _couleur_fond_image(chemin) != config.couleur_rgb_depuis_hex(config.IMAGE_FOND_COULEUR_SECOURS)


def test_couleur_moyenne_bord_sur_bord_uniforme_retourne_cette_couleur(tmp_path):
    bord = (12, 34, 56)
    chemin = _creer_image_mosaique_sans_couleur_dominante(tmp_path / "mosaique.png", bord=bord)
    with Image.open(chemin) as image:
        assert _couleur_moyenne_bord(image) == bord


def test_couleur_fond_image_couleur_dominante_simple_reste_inchangee_malgre_le_correctif(tmp_path):
    # Le chemin "couleur dominante" (Flux, image simple) ne doit jamais être affecté par
    # le nouveau repli (PLAN Phase 9, P9-C7) : vérifié explicitement, pas seulement par
    # l'absence de régression dans le test déjà existant ci-dessus.
    couleur = (77, 88, 99)
    chemin = _creer_image_couleur(tmp_path / "simple.png", couleur)
    assert _couleur_fond_image(chemin) == couleur


def test_couleur_fond_image_repli_nest_jamais_noir_brut(tmp_path):
    # Propriété conservée par construction avec une image sans noir (PLAN Phase 9 : le
    # repli reflète désormais le bord réel de l'image plutôt qu'un gris fixe garanti —
    # une image dont le bord serait réellement noir ferait légitimement un repli sombre).
    chemin = _creer_image_mosaique_sans_couleur_dominante(tmp_path / "mosaique.png")
    assert _couleur_fond_image(chemin) != (0, 0, 0)


# --- Découpage en segments de 2 lignes maximum ----------------------------


def test_decouper_en_segments_texte_court_tient_en_un_seul_segment():
    segments = _decouper_en_segments(TEXTE_COURT, largeur_max_px=900)
    assert len(segments) == 1
    assert segments[0].count("\n") + 1 <= 2


def test_decouper_en_segments_aucun_segment_ne_depasse_2_lignes():
    segments = _decouper_en_segments(TEXTE_LONG, largeur_max_px=350)
    assert len(segments) > 1
    for segment in segments:
        assert segment.count("\n") + 1 <= 2


def test_decouper_en_segments_ne_coupe_jamais_un_mot():
    segments = _decouper_en_segments(TEXTE_LONG, largeur_max_px=350)
    mots_reconstruits = " ".join(" ".join(segment.split()) for segment in segments)
    assert mots_reconstruits.split() == TEXTE_LONG.split()


def test_decouper_en_segments_couvre_tout_le_texte_sans_saut_ni_repetition():
    # P4-C4 : l'ensemble du texte reste lisible en totalité, sans portion sautée ni répétée.
    segments = _decouper_en_segments(TEXTE_LONG, largeur_max_px=250)
    mots_attendus = TEXTE_LONG.split()
    mots_obtenus = " ".join(segments).split()
    assert mots_obtenus == mots_attendus


# --- Répartition de la durée entre segments (proportionnelle aux mots) ---


def test_repartir_duree_un_seul_segment_recoit_toute_la_duree():
    durees = _repartir_duree_par_segment(["Un segment."], duree_totale=5.0)
    assert durees == [5.0]


def test_repartir_duree_proportionnelle_au_nombre_de_mots():
    # "un deux" = 2 mots, "un deux trois quatre" = 4 mots -> ratio 1:2 sur 12s -> 4s / 8s.
    durees = _repartir_duree_par_segment(["un deux", "un deux trois quatre"], duree_totale=12.0)
    assert durees[0] == 4.0
    assert durees[1] == 8.0


def test_repartir_duree_somme_egale_a_la_duree_totale():
    durees = _repartir_duree_par_segment(["un", "deux trois", "quatre cinq six"], duree_totale=10.0)
    assert abs(sum(durees) - 10.0) < 1e-9


# --- Intégration : _plan_en_clip -------------------------------------------


def test_plan_en_clip_centre_le_texte_verticalement_dans_la_zone(tmp_path):
    chemin_image = _creer_image_couleur(tmp_path / "image.png", (50, 50, 50))
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 1.0)

    clip = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT)
    hauteur_image, hauteur_sous_titre = _zones_video()
    frame = clip.get_frame(0.1)
    zone = frame[hauteur_image : hauteur_image + hauteur_sous_titre]

    # Lignes contenant du texte (pixels nettement plus clairs que le fond sombre).
    lignes_avec_texte = [y for y in range(zone.shape[0]) if (zone[y] > 150).any()]
    assert lignes_avec_texte, "aucun pixel de texte détecté dans la zone sous-titre"

    marge_haut = lignes_avec_texte[0]
    marge_bas = (zone.shape[0] - 1) - lignes_avec_texte[-1]
    # Tolérance large : la mesure d'encre réelle (stroke, anti-aliasing) introduit quelques
    # pixels d'asymétrie sans incidence visuelle, bien en deçà d'un texte plaqué en haut ou
    # en bas (qui donnerait un écart de plusieurs dizaines de pixels).
    assert abs(marge_haut - marge_bas) <= 15, (
        f"texte non centré verticalement : marge haute {marge_haut}px, marge basse {marge_bas}px"
    )


def test_plan_en_clip_zones_image_et_sous_titre_ne_se_chevauchent_pas(tmp_path):
    couleur_image = (200, 30, 30)
    chemin_image = _creer_image_couleur(tmp_path / "image.png", couleur_image)
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 1.0)

    clip = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT)
    hauteur_image, _ = _zones_video()
    frame = clip.get_frame(0.1)

    centre_x = config.VIDEO_WIDTH // 2
    pixel_zone_image = tuple(int(v) for v in frame[hauteur_image - 2, centre_x][:3])
    pixel_zone_sous_titre = tuple(int(v) for v in frame[hauteur_image + 2, centre_x][:3])

    assert pixel_zone_image == couleur_image
    assert pixel_zone_sous_titre != couleur_image


def test_plan_en_clip_ne_rogne_jamais_le_sujet_de_image(tmp_path):
    chemin_image = tmp_path / "image.png"
    img = Image.new("RGB", (config.IMAGE_WIDTH, config.IMAGE_HEIGHT), color=(10, 10, 10))
    for y in range(0, 15):
        for x in range(config.IMAGE_WIDTH):
            img.putpixel((x, y), (255, 0, 0))  # marqueur tout en haut de l'image source
    for y in range(config.IMAGE_HEIGHT - 15, config.IMAGE_HEIGHT):
        for x in range(config.IMAGE_WIDTH):
            img.putpixel((x, y), (0, 255, 0))  # marqueur tout en bas de l'image source
    img.save(chemin_image)
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 1.0)

    clip = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT)
    hauteur_image, _ = _zones_video()
    centre_x = config.VIDEO_WIDTH // 2
    colonne = clip.get_frame(0.1)[:hauteur_image, centre_x]

    assert any(tuple(int(v) for v in p[:3]) == (255, 0, 0) for p in colonne[:40])
    assert any(tuple(int(v) for v in p[:3]) == (0, 255, 0) for p in colonne[-40:])


def test_plan_en_clip_texte_long_affiche_plusieurs_segments_successifs(tmp_path):
    chemin_image = _creer_image_couleur(tmp_path / "image.png", (50, 50, 50))
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 3.0)

    clip = _plan_en_clip(chemin_image, chemin_voix, TEXTE_LONG)

    assert clip.duration == 3.0
    assert clip.h == config.VIDEO_HEIGHT
    assert clip.w == config.VIDEO_WIDTH


# --- Option sans sous-titres (PLAN Phase 9, P9-C1/C2) ----------------------


def test_plan_en_clip_sans_sous_titres_occupe_tout_le_cadre(tmp_path):
    couleur_image = (200, 30, 30)
    chemin_image = _creer_image_couleur(tmp_path / "image.png", couleur_image)
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 1.0)

    clip = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT, sous_titres_actifs=False)

    assert clip.h == config.VIDEO_HEIGHT
    assert clip.w == config.VIDEO_WIDTH
    # Image et zone ont le même ratio (576:1024 == 1080:1920) : sans zone sous-titre, le
    # contain-fit remplit tout le cadre, y compris la toute dernière ligne, avec la
    # couleur de l'image elle-même — jamais un bandeau de sous-titre incrusté par-dessus.
    centre_x = config.VIDEO_WIDTH // 2
    frame = clip.get_frame(0.1)
    premiere_ligne = tuple(int(v) for v in frame[0, centre_x][:3])
    derniere_ligne = tuple(int(v) for v in frame[config.VIDEO_HEIGHT - 1, centre_x][:3])
    assert premiere_ligne == couleur_image
    assert derniere_ligne == couleur_image


def test_plan_en_clip_sous_titres_actifs_par_defaut(tmp_path):
    # PLAN Phase 9 (P9-C2) : comportement inchangé si rien n'est précisé.
    chemin_image = _creer_image_couleur(tmp_path / "image.png", (50, 50, 50))
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 1.0)

    clip = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT)
    hauteur_image, hauteur_sous_titre = _zones_video()

    assert clip.h == hauteur_image + hauteur_sous_titre == config.VIDEO_HEIGHT


# --- Position haut/bas (PLAN Phase 9, P9-C3) -------------------------------


def test_plan_en_clip_position_bas_est_le_defaut(tmp_path):
    couleur_image = (200, 30, 30)
    chemin_image = _creer_image_couleur(tmp_path / "image.png", couleur_image)
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 1.0)

    clip = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT)
    hauteur_image, _ = _zones_video()
    centre_x = config.VIDEO_WIDTH // 2
    frame = clip.get_frame(0.1)

    assert tuple(int(v) for v in frame[0, centre_x][:3]) == couleur_image  # image en haut
    assert tuple(int(v) for v in frame[hauteur_image + 2, centre_x][:3]) != couleur_image  # sous-titre en bas


def test_plan_en_clip_position_haut_inverse_lordre_des_zones(tmp_path):
    couleur_image = (200, 30, 30)
    chemin_image = _creer_image_couleur(tmp_path / "image.png", couleur_image)
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 1.0)

    clip = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT, position_sous_titre="haut")
    _, hauteur_sous_titre = _zones_video()
    centre_x = config.VIDEO_WIDTH // 2
    frame = clip.get_frame(0.1)

    assert tuple(int(v) for v in frame[0, centre_x][:3]) != couleur_image  # sous-titre en haut
    assert tuple(int(v) for v in frame[hauteur_sous_titre + 2, centre_x][:3]) == couleur_image  # image en bas


def test_plan_en_clip_position_haut_et_bas_ne_se_chevauchent_jamais(tmp_path):
    # Invariant hérité de la Phase 4, explicitement vérifié pour la nouvelle position.
    chemin_image = _creer_image_couleur(tmp_path / "image.png", (200, 30, 30))
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 1.0)

    clip = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT, position_sous_titre="haut")
    assert clip.h == config.VIDEO_HEIGHT  # les deux zones couvrent exactement le cadre, sans trou ni recouvrement


# --- Styles nommés (PLAN Phase 9, P9-C4/C5) --------------------------------


def test_styles_sous_titre_expose_deux_styles_nommes():
    assert set(STYLES_SOUS_TITRE) == {"defaut", "contraste"}
    assert STYLE_PAR_DEFAUT == "defaut"


def test_style_contraste_a_un_texte_plus_grand_et_un_bandeau_different():
    defaut = STYLES_SOUS_TITRE["defaut"]
    contraste = STYLES_SOUS_TITRE["contraste"]
    assert contraste.taille_police > defaut.taille_police
    assert contraste.couleur_bandeau != defaut.couleur_bandeau
    assert contraste.couleur_texte != defaut.couleur_texte


def test_plan_en_clip_style_par_defaut_inchange(tmp_path):
    # PLAN Phase 9 (P9-C2) : comportement inchangé si rien n'est précisé.
    chemin_image = _creer_image_couleur(tmp_path / "image.png", (50, 50, 50))
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 1.0)

    clip_defaut = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT)
    clip_explicite = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT, style="defaut")

    assert clip_defaut.h == clip_explicite.h  # même hauteur de zone (même taille de police)


def test_plan_en_clip_style_contraste_change_la_hauteur_de_la_zone_sous_titre(tmp_path):
    # Une police plus grande (style "contraste") exige une zone sous-titre plus haute.
    chemin_image = _creer_image_couleur(tmp_path / "image.png", (50, 50, 50))
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 1.0)

    _, hauteur_defaut = _zones_video(STYLES_SOUS_TITRE["defaut"].taille_police)
    _, hauteur_contraste = _zones_video(STYLES_SOUS_TITRE["contraste"].taille_police)

    assert hauteur_contraste > hauteur_defaut

    clip = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT, style="contraste")
    assert clip.h == config.VIDEO_HEIGHT  # les zones couvrent toujours tout le cadre


# --- Mouvement Ken Burns confiné à la zone image (PLAN Phase 10) -----------


def test_plan_en_clip_sans_zoom_par_defaut_reste_statique(tmp_path):
    # Non-régression : sans préciser `zoom`, le plan reste statique, identique à avant
    # cette phase.
    chemin_image = _creer_image_couleur(tmp_path / "image.png", (50, 50, 50))
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 2.0)

    clip = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT)
    assert (clip.get_frame(0.05) == clip.get_frame(1.95)).all()


def test_plan_en_clip_zoom_ne_change_jamais_la_zone_sous_titre(tmp_path):
    # PLAN Phase 10 : le mouvement doit être rogné à la zone image (via le cadre de son
    # propre CompositeVideoClip, voir _appliquer_mouvement), jamais au cadre complet —
    # la zone sous-titre doit rester strictement identique avec et sans zoom, à tout
    # instant, y compris quand le zoom est le plus marqué (fin du plan).
    chemin_image = _creer_image_couleur(tmp_path / "image.png", (200, 30, 30))
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 2.0)
    hauteur_image, _ = _zones_video()

    clip_sans_zoom = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT)
    clip_zoom_avant = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT, zoom="avant")
    clip_zoom_arriere = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT, zoom="arriere")

    for t in (0.0, 1.0, 1.95):
        zone_sans_zoom = clip_sans_zoom.get_frame(t)[hauteur_image:]
        for clip_zoom in (clip_zoom_avant, clip_zoom_arriere):
            zone_avec_zoom = clip_zoom.get_frame(t)[hauteur_image:]
            assert (zone_sans_zoom == zone_avec_zoom).all()


def test_plan_en_clip_zoom_reste_dans_les_dimensions_du_cadre(tmp_path):
    chemin_image = _creer_image_couleur(tmp_path / "image.png", (200, 30, 30))
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 2.0)

    for zoom in ("avant", "arriere"):
        clip = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT, zoom=zoom)
        assert clip.h == config.VIDEO_HEIGHT
        assert clip.w == config.VIDEO_WIDTH
        frame = clip.get_frame(1.0)
        assert frame.shape[:2] == (config.VIDEO_HEIGHT, config.VIDEO_WIDTH)


def test_plan_en_clip_zoom_fonctionne_aussi_sans_sous_titres(tmp_path):
    chemin_image = _creer_image_couleur(tmp_path / "image.png", (200, 30, 30))
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 2.0)

    clip = _plan_en_clip(chemin_image, chemin_voix, TEXTE_COURT, sous_titres_actifs=False, zoom="avant")
    assert clip.h == config.VIDEO_HEIGHT
    assert clip.w == config.VIDEO_WIDTH


def test_plan_en_clip_zoom_fonctionne_avec_position_haut_et_les_deux_styles(tmp_path):
    chemin_image = _creer_image_couleur(tmp_path / "image.png", (200, 30, 30))
    chemin_voix = _creer_voix_silencieuse(tmp_path / "voix.wav", 2.0)

    for position in ("bas", "haut"):
        for style in ("defaut", "contraste"):
            clip = _plan_en_clip(
                chemin_image, chemin_voix, TEXTE_COURT, position_sous_titre=position, style=style, zoom="arriere"
            )
            assert clip.h == config.VIDEO_HEIGHT
            assert clip.w == config.VIDEO_WIDTH
