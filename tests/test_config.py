from fabrique.config import budget_mots, max_tokens_script, nb_plans_max, tolerance_duree_secondes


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
