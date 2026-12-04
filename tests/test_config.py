from fabrique.config import tolerance_duree_secondes


def test_tolerance_plancher_5_secondes_pour_les_durees_courtes():
    assert tolerance_duree_secondes(15) == 5.0


def test_tolerance_10_pourcent_pour_les_durees_longues():
    assert tolerance_duree_secondes(60) == 6.0


def test_tolerance_30_secondes_donne_5_secondes():
    assert tolerance_duree_secondes(30) == 5.0
