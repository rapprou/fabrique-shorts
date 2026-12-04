from fabrique.config import budget_mots, nb_plans_max, tolerance_duree_secondes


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
