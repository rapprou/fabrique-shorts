import numpy as np
import pytest
from moviepy import TextClip

from fabrique import config
from fabrique.video import (
    LARGEUR_SOUS_TITRE_PX,
    PADDING_BANDEAU_PX,
    POLICE,
    STROKE_WIDTH_SOUS_TITRE,
    TAILLE_POLICE_SOUS_TITRE,
    _decouper_lignes,
    _hauteur_reelle_texte,
    _position_bandeau,
)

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


# Phrase finale avec descendantes (g, p, j) : c'est elle qui était rognée par le bug.
FIN_AVEC_DESCENDANTES = "avec des jambages : gorge, plage, joug, fjord typique."
COURT_1_LIGNE = "Jambages : gorge, plage, joug."
# Nombre de répétitions du filler qui, une fois ajouté à FIN_AVEC_DESCENDANTES et
# redécoupé par _decouper_lignes (le vrai pipeline de production), donne respectivement
# 2, 3, 4, 5 et 6 lignes — déterminé empiriquement avec cette police et cette largeur.
REPETITIONS_FILLER_PAR_NB_LIGNES = {2: 0, 3: 1, 4: 3, 5: 5, 6: 6}


def _texte_source_pour_n_lignes(nb_lignes: int) -> str:
    if nb_lignes == 1:
        return COURT_1_LIGNE
    repetitions = REPETITIONS_FILLER_PAR_NB_LIGNES[nb_lignes]
    return ("lorem ipsum dolor sit " * repetitions) + FIN_AVEC_DESCENDANTES


@pytest.mark.parametrize("nb_lignes", [1, 2, 3, 4, 5, 6])
def test_aucune_ligne_nest_rognee_quel_que_soit_le_nombre_de_lignes(nb_lignes):
    # Passe par le même pipeline que la production : découpage de lignes, puis mesure
    # de hauteur, puis TextClip — pas des lignes construites à la main, qui ne
    # refléteraient pas la façon dont moviepy les redécoupe réellement.
    texte_source = _texte_source_pour_n_lignes(nb_lignes)
    largeur_decoupage = LARGEUR_SOUS_TITRE_PX - 2 * STROKE_WIDTH_SOUS_TITRE
    texte_decoupe = _decouper_lignes(texte_source, largeur_decoupage)
    assert texte_decoupe.count("\n") + 1 == nb_lignes, "le texte de test ne produit pas le nombre de lignes attendu"

    hauteur = _hauteur_reelle_texte(texte_decoupe)

    clip = TextClip(
        font=POLICE,
        text=texte_decoupe,
        font_size=TAILLE_POLICE_SOUS_TITRE,
        color="white",
        stroke_color="black",
        stroke_width=STROKE_WIDTH_SOUS_TITRE,
        size=(LARGEUR_SOUS_TITRE_PX, hauteur),
        method="caption",
        text_align="center",
        vertical_align="top",
    )

    masque_derniere_ligne = clip.mask.get_frame(0)[-1]
    assert not np.any(masque_derniere_ligne > 0.1), (
        f"du contenu touche le bord bas du clip pour {nb_lignes} ligne(s) : "
        "la dernière ligne est probablement rognée"
    )


# PLAN Phase 3 : sous-titres en espagnol, avec accents, ñ et ponctuation inversée (¿ ¡).
TEXTE_ESPAGNOL_AVEC_PONCTUATION = (
    "¿Sabía usted que la pequeña empresa puede automatizar mañana estas tareas? "
    "¡Ahorre tiempo y dinero sin complicaciones añadidas!"
)


def test_decouper_lignes_preserve_les_caracteres_espagnols():
    resultat = _decouper_lignes(TEXTE_ESPAGNOL_AVEC_PONCTUATION, largeur_max_px=900)
    mots_reconstruits = " ".join(resultat.split())
    assert mots_reconstruits.split() == TEXTE_ESPAGNOL_AVEC_PONCTUATION.split()
    assert "¿" in resultat and "¡" in resultat and "ñ" in resultat


def test_sous_titre_espagnol_avec_accents_et_ponctuation_inversee_se_rend_sans_erreur():
    largeur_decoupage = LARGEUR_SOUS_TITRE_PX - 2 * STROKE_WIDTH_SOUS_TITRE
    texte_decoupe = _decouper_lignes(TEXTE_ESPAGNOL_AVEC_PONCTUATION, largeur_decoupage)
    hauteur = _hauteur_reelle_texte(texte_decoupe)

    clip = TextClip(
        font=POLICE,
        text=texte_decoupe,
        font_size=TAILLE_POLICE_SOUS_TITRE,
        color="white",
        stroke_color="black",
        stroke_width=STROKE_WIDTH_SOUS_TITRE,
        size=(LARGEUR_SOUS_TITRE_PX, hauteur),
        method="caption",
        text_align="center",
        vertical_align="top",
    )
    masque = clip.mask.get_frame(0)
    assert np.any(masque > 0.1), "le sous-titre espagnol ne produit aucun pixel visible (glyphes manquants ?)"
