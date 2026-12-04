from fabrique import config
from fabrique.video import PADDING_BANDEAU_PX, _decouper_lignes, _position_bandeau

TEXTE_LONG = (
    "Voici un sous-titre volontairement long, conçu pour occuper trois lignes "
    "pleines et comporter des lettres à jambage comme un gorille joyeux qui "
    "plonge dans une grande piscine profonde."
)


def test_decouper_lignes_ne_tronque_aucun_mot():
    resultat = _decouper_lignes(TEXTE_LONG, largeur_max_px=900)
    mots_reconstruits = " ".join(resultat.split())
    assert mots_reconstruits.split() == TEXTE_LONG.split()


def test_decouper_lignes_respecte_la_largeur_maximale():
    from PIL import ImageFont

    from fabrique.video import POLICE, TAILLE_POLICE_SOUS_TITRE

    largeur_max = 900
    police = ImageFont.truetype(POLICE, TAILLE_POLICE_SOUS_TITRE)
    resultat = _decouper_lignes(TEXTE_LONG, largeur_max)

    for ligne in resultat.split("\n"):
        assert police.getlength(ligne) <= largeur_max


def test_decouper_lignes_produit_plusieurs_lignes_pour_un_texte_long():
    resultat = _decouper_lignes(TEXTE_LONG, largeur_max_px=900)
    assert resultat.count("\n") >= 2


def test_bandeau_englobe_le_texte_plus_le_padding():
    y_bandeau, hauteur_bandeau = _position_bandeau(hauteur_texte=60, marge_basse=350)
    assert hauteur_bandeau == 60 + 2 * PADDING_BANDEAU_PX


def test_bandeau_respecte_la_marge_basse_demandee():
    y_bandeau, hauteur_bandeau = _position_bandeau(hauteur_texte=60, marge_basse=350)
    bas_du_bandeau = y_bandeau + hauteur_bandeau
    assert config.VIDEO_HEIGHT - bas_du_bandeau == 350


def test_bandeau_grandit_avec_un_sous_titre_sur_plusieurs_lignes():
    _, hauteur_1_ligne = _position_bandeau(hauteur_texte=60, marge_basse=350)
    _, hauteur_3_lignes = _position_bandeau(hauteur_texte=180, marge_basse=350)
    assert hauteur_3_lignes > hauteur_1_ligne


def test_bandeau_sur_3_lignes_reste_entierement_dans_le_cadre_avec_la_marge_par_defaut():
    # Hauteur réaliste d'un sous-titre de 3 lignes à font_size=56 (≈ 3 × (56 + interligne)).
    hauteur_texte_3_lignes = 3 * 60
    y_bandeau, hauteur_bandeau = _position_bandeau(
        hauteur_texte=hauteur_texte_3_lignes, marge_basse=config.SOUS_TITRE_MARGE_BASSE_PX
    )
    assert y_bandeau >= 0, "le bandeau déborderait en haut du cadre et serait rogné"
    assert y_bandeau + hauteur_bandeau <= config.VIDEO_HEIGHT
