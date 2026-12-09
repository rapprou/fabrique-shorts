import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from fabrique import workdir
from fabrique.workdir import (
    DossierVerrouilleError,
    candidats_recents,
    charger_reglages,
    create_workdir,
    est_verrouille,
    sauvegarder_reglages,
    slugify,
    trouver_dossiers_pour_sujet,
    verrouiller,
)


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


# --- reglages.json (PLAN Phase 5) -----------------------------------------


def test_sauvegarder_puis_charger_reglages_redonne_les_memes_valeurs(tmp_path):
    sauvegarder_reglages(tmp_path, sujet="les abeilles", duree_visee=30, langue="fr", voix="fr-FR-Standard-A")
    reglages = charger_reglages(tmp_path)
    assert reglages == {
        "sujet": "les abeilles",
        "duree_visee": 30,
        "langue": "fr",
        "voix": "fr-FR-Standard-A",
    }


def test_charger_reglages_retourne_none_si_absent(tmp_path):
    assert charger_reglages(tmp_path) is None


# --- trouver_dossiers_pour_sujet (PLAN Phase 5, P5-C1) ---------------------


def test_trouver_dossiers_pour_sujet_vide_si_aucun_dossier(tmp_path):
    assert trouver_dossiers_pour_sujet("les abeilles", racine=tmp_path) == []


def test_trouver_dossiers_pour_sujet_retrouve_un_dossier_existant(tmp_path):
    dossier = create_workdir("les abeilles", racine=tmp_path)
    resultat = trouver_dossiers_pour_sujet("les abeilles", racine=tmp_path)
    assert resultat == [dossier]


def test_trouver_dossiers_pour_sujet_ignore_un_sujet_different(tmp_path):
    create_workdir("les abeilles", racine=tmp_path)
    assert trouver_dossiers_pour_sujet("les fourmis", racine=tmp_path) == []


def test_trouver_dossiers_pour_sujet_trie_du_plus_recent_au_plus_ancien(tmp_path):
    dossier_1 = create_workdir("les abeilles", racine=tmp_path)
    time.sleep(1.1)  # le nom du dossier est horodaté à la seconde près
    dossier_2 = create_workdir("les abeilles", racine=tmp_path)
    assert trouver_dossiers_pour_sujet("les abeilles", racine=tmp_path) == [dossier_2, dossier_1]


def test_trouver_dossiers_pour_sujet_distingue_deux_sujets_a_slug_ambigu(tmp_path):
    # "phase 2" et "phase" produisent des noms de dossier qui se ressemblent
    # ("...-phase-2" vs "...-phase" + suffixe de désambiguïsation) : reglages.json
    # (qui mémorise le sujet exact) lève l'ambiguïté.
    dossier_phase_2 = create_workdir("phase 2", racine=tmp_path)
    sauvegarder_reglages(dossier_phase_2, sujet="phase 2", duree_visee=30, langue="fr", voix="fr-FR-Standard-A")

    assert trouver_dossiers_pour_sujet("phase", racine=tmp_path) == []
    assert trouver_dossiers_pour_sujet("phase 2", racine=tmp_path) == [dossier_phase_2]


def test_trouver_dossiers_pour_sujet_dossier_ancien_sans_reglages_reste_trouvable(tmp_path):
    # "les anciens dossiers sans reglages.json restent reprenables, sans erreur".
    dossier = create_workdir("les abeilles", racine=tmp_path)
    assert trouver_dossiers_pour_sujet("les abeilles", racine=tmp_path) == [dossier]


# --- Verrou (PLAN Phase 5 : un seul processus à la fois) -------------------


def test_est_verrouille_faux_si_aucun_verrou(tmp_path):
    assert est_verrouille(tmp_path) is False


def test_verrouiller_pose_puis_retire_le_verrou(tmp_path):
    with verrouiller(tmp_path):
        assert (tmp_path / ".lock").exists()
    assert not (tmp_path / ".lock").exists()


def test_est_verrouille_vrai_si_processus_vivant(tmp_path, monkeypatch):
    monkeypatch.setattr(workdir, "_pid_actif", lambda pid: True)
    (tmp_path / ".lock").write_text("99999")
    assert est_verrouille(tmp_path) is True


def test_est_verrouille_faux_si_processus_mort(tmp_path, monkeypatch):
    monkeypatch.setattr(workdir, "_pid_actif", lambda pid: False)
    (tmp_path / ".lock").write_text("99999")
    assert est_verrouille(tmp_path) is False


def test_verrouiller_leve_si_deja_verrouille(tmp_path, monkeypatch):
    monkeypatch.setattr(workdir, "_pid_actif", lambda pid: True)
    (tmp_path / ".lock").write_text("99999")
    with pytest.raises(DossierVerrouilleError):
        with verrouiller(tmp_path):
            pass


def test_verrouiller_retire_le_verrou_meme_si_une_erreur_survient(tmp_path):
    with pytest.raises(ValueError):
        with verrouiller(tmp_path):
            raise ValueError("boom")
    assert not (tmp_path / ".lock").exists()


# --- candidats_recents (PLAN Phase 8, P8-C4) --------------------------------------


def _dossier_horodate(racine: Path, age_jours: float, slug: str = "les-abeilles-du-jardin") -> Path:
    horodatage = datetime.now() - timedelta(days=age_jours)
    return racine / f"{horodatage.strftime('%Y%m%d-%H%M%S')}-{slug}"


def test_candidats_recents_garde_les_dossiers_dans_la_fenetre(tmp_path):
    recent = _dossier_horodate(tmp_path, age_jours=1)
    assert candidats_recents([recent], fenetre_jours=7) == [recent]


def test_candidats_recents_exclut_les_dossiers_plus_vieux_que_la_fenetre(tmp_path):
    vieux = _dossier_horodate(tmp_path, age_jours=10)
    assert candidats_recents([vieux], fenetre_jours=7) == []


def test_candidats_recents_filtre_un_melange_sans_changer_lordre(tmp_path):
    recent = _dossier_horodate(tmp_path, age_jours=1)
    vieux = _dossier_horodate(tmp_path, age_jours=30)
    assert candidats_recents([recent, vieux], fenetre_jours=7) == [recent]


def test_candidats_recents_fenetre_configurable(tmp_path):
    age_8_jours = _dossier_horodate(tmp_path, age_jours=8)
    assert candidats_recents([age_8_jours], fenetre_jours=7) == []
    assert candidats_recents([age_8_jours], fenetre_jours=30) == [age_8_jours]
