from fabrique import config
from fabrique.config import (
    budget_mots,
    couleur_rgb_depuis_hex,
    max_tokens_script,
    mots_par_seconde,
    nb_plans_cible,
    nb_plans_max,
    nb_plans_pour_mots,
    tolerance_duree_secondes,
)


def test_couleur_rgb_depuis_hex_decode_correctement():
    assert couleur_rgb_depuis_hex("#1A2B3C") == (26, 43, 60)


def test_couleur_rgb_depuis_hex_accepte_sans_diese():
    assert couleur_rgb_depuis_hex("000000") == (0, 0, 0)


def test_sous_titre_couleur_bandeau_valeur_par_defaut_sombre_mais_pas_noir_pur():
    r, g, b = couleur_rgb_depuis_hex(config.SOUS_TITRE_COULEUR_BANDEAU)
    assert (r, g, b) != (0, 0, 0)
    assert max(r, g, b) <= 60  # sombre


def test_image_fond_couleur_secours_nest_jamais_noir_brut():
    # Contrainte explicite : le fond de repli ne doit jamais être un noir brut.
    assert couleur_rgb_depuis_hex(config.IMAGE_FOND_COULEUR_SECOURS) != (0, 0, 0)


def test_image_num_inference_steps_valeur_par_defaut():
    assert config.IMAGE_NUM_INFERENCE_STEPS == 6


def test_tolerance_plancher_5_secondes_pour_les_durees_courtes():
    assert tolerance_duree_secondes(15) == 5.0


def test_tolerance_10_pourcent_pour_les_durees_longues():
    assert tolerance_duree_secondes(60) == 6.0


def test_tolerance_30_secondes_donne_5_secondes():
    assert tolerance_duree_secondes(30) == 5.0


def test_budget_mots_15_secondes():
    # 15 x 3.0 mots/s (débit réel calibré) = 45 mots.
    assert budget_mots(15) == 45


def test_budget_mots_30_secondes():
    assert budget_mots(30) == 90


def test_budget_mots_60_secondes():
    assert budget_mots(60) == 180


def test_mots_par_seconde_francais_inchange():
    assert mots_par_seconde("fr") == 3.0
    assert mots_par_seconde() == 3.0  # langue par défaut = fr


def test_mots_par_seconde_espagnol_provisoire():
    assert mots_par_seconde("es") == 2.8


def test_budget_mots_espagnol_utilise_le_debit_espagnol():
    # 30 x 2.8 mots/s (débit provisoire espagnol) = 84 mots, pas 90 (débit français).
    assert budget_mots(30, langue="es") == 84


def test_budget_mots_francais_inchange_avec_langue_explicite():
    assert budget_mots(30, langue="fr") == 90


def test_nb_plans_max_15_secondes():
    # 15 // 4 = 3 plans, conforme au repère donné (~3 plans à 15s).
    assert nb_plans_max(15) == 3


def test_nb_plans_max_30_secondes():
    assert nb_plans_max(30) == 7


def test_nb_plans_max_60_secondes():
    assert nb_plans_max(60) == 15


def test_nb_plans_max_jamais_zero():
    assert nb_plans_max(1) == 1


def test_max_tokens_script_plancher_600_pour_les_durees_courtes():
    # 15s et 30s restaient sous le plancher historique de 600 (déjà éprouvé en réel).
    assert max_tokens_script(15) == 600
    assert max_tokens_script(30) == 600


def test_max_tokens_script_augmente_nettement_pour_60_secondes():
    # Avant ce correctif, max_tokens=600 tronquait les scripts de 60s (jusqu'à 15 plans,
    # texte + visuels). Le nouveau calcul doit dépasser largement ce plancher.
    assert max_tokens_script(60) > 900


def test_max_tokens_script_croit_avec_la_duree():
    assert max_tokens_script(60) > max_tokens_script(45) > max_tokens_script(30)


def test_nb_plans_cible_60_secondes_donne_8_plans():
    # Repère vérifié : 60s ~= 180 mots, soit 8 plans de 20-25 mots.
    assert nb_plans_cible(60) == 8


def test_nb_plans_cible_30_secondes():
    assert nb_plans_cible(30) == 4


def test_nb_plans_cible_15_secondes():
    assert nb_plans_cible(15) == 2


def test_nb_plans_cible_jamais_zero():
    assert nb_plans_cible(1) == 1


def test_nb_plans_cible_espagnol_utilise_le_budget_espagnol():
    # budget_mots(30, "es") = 84 -> 84 / 22.5 ~= 4 plans (identique à 30s en français ici,
    # mais déduit du budget espagnol, pas du budget français).
    assert nb_plans_cible(30, langue="es") == nb_plans_pour_mots(84)


def test_max_tokens_couvre_largement_nb_plans_cible_a_60_secondes():
    # Fix 4 : max_tokens reste dimensionné sur le plafond large (nb_plans_max), lui-même
    # toujours >= nb_plans_cible — marge de sécurité par construction.
    assert nb_plans_max(60) >= nb_plans_cible(60)
    mots_reels = budget_mots(60) + nb_plans_cible(60) * 15  # texte + visuels (~15 mots/plan)
    tokens_reels_estimes = mots_reels * 1.5
    assert max_tokens_script(60) > tokens_reels_estimes * 1.2  # marge confortable
