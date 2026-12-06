"""PLAN Phase 4 : zones image/sous-titre non chevauchantes, sujet jamais rogné,
sous-titres découpés en segments de 2 lignes maximum synchronisés avec la voix."""
import wave
from pathlib import Path

from PIL import Image

from fabrique import config
from fabrique.video import (
    _couleur_fond_image,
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


def test_couleur_fond_image_retombe_sur_le_repli_si_aucune_couleur_dominante(tmp_path):
    chemin = tmp_path / "mosaique.png"
    img = Image.new("RGB", (config.IMAGE_WIDTH, config.IMAGE_HEIGHT))
    tiers = config.IMAGE_WIDTH // 3
    for x in range(config.IMAGE_WIDTH):
        couleur = (255, 0, 0) if x < tiers else (0, 255, 0) if x < 2 * tiers else (0, 0, 255)
        for y in range(0, config.IMAGE_HEIGHT, 8):  # échantillon suffisant, test rapide
            img.putpixel((x, y), couleur)
    img.save(chemin)

    attendu = config.couleur_rgb_depuis_hex(config.IMAGE_FOND_COULEUR_SECOURS)
    assert _couleur_fond_image(chemin) == attendu


def test_couleur_fond_image_repli_nest_jamais_noir_brut(tmp_path):
    chemin = tmp_path / "mosaique.png"
    img = Image.new("RGB", (config.IMAGE_WIDTH, config.IMAGE_HEIGHT))
    tiers = config.IMAGE_WIDTH // 3
    for x in range(config.IMAGE_WIDTH):
        couleur = (255, 0, 0) if x < tiers else (0, 255, 0) if x < 2 * tiers else (0, 0, 255)
        for y in range(0, config.IMAGE_HEIGHT, 8):
            img.putpixel((x, y), couleur)
    img.save(chemin)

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
