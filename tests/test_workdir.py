from fabrique.workdir import create_workdir, slugify


def test_slugify_supprime_accents_et_ponctuation():
    assert slugify("Le café, c'est la vie !") == "le-cafe-c-est-la-vie"


def test_create_workdir_cree_un_dossier_unique(tmp_path):
    dossier = create_workdir("Un sujet de test", racine=tmp_path)
    assert dossier.exists()
    assert dossier.is_dir()


def test_create_workdir_ne_jamais_ecraser(tmp_path):
    dossier_1 = create_workdir("Même sujet", racine=tmp_path)
    dossier_2 = create_workdir("Même sujet", racine=tmp_path)
    assert dossier_1 != dossier_2
    assert dossier_1.exists()
    assert dossier_2.exists()
