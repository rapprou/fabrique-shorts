import pytest

from fabrique.music import (
    PisteIntrouvableError,
    PisteSansLicenceError,
    choisir_musique,
    pistes_sans_licence,
    verifier_licences_musique,
)


def test_sans_morceau_retourne_none(tmp_path):
    assert choisir_musique(tmp_path) is None


def test_dossier_absent_retourne_none(tmp_path):
    assert choisir_musique(tmp_path / "inexistant") is None


def test_avec_morceaux_retourne_un_fichier_audio(tmp_path):
    (tmp_path / "morceau.mp3").write_bytes(b"faux-mp3")
    (tmp_path / "notes.txt").write_text("pas un morceau")

    choisi = choisir_musique(tmp_path)

    assert choisi is not None
    assert choisi.suffix == ".mp3"


# --- Choix explicite par nom (PLAN Phase 10, --musique) --------------------


def test_choisir_musique_par_nom_de_fichier(tmp_path):
    (tmp_path / "ambiance.mp3").write_bytes(b"faux-mp3")
    (tmp_path / "autre.mp3").write_bytes(b"faux-mp3")

    choisi = choisir_musique(tmp_path, nom="ambiance.mp3")

    assert choisi == tmp_path / "ambiance.mp3"


def test_choisir_musique_par_nom_sans_extension(tmp_path):
    (tmp_path / "ambiance.mp3").write_bytes(b"faux-mp3")

    choisi = choisir_musique(tmp_path, nom="ambiance")

    assert choisi == tmp_path / "ambiance.mp3"


def test_choisir_musique_nom_introuvable_leve_une_erreur(tmp_path):
    (tmp_path / "ambiance.mp3").write_bytes(b"faux-mp3")

    with pytest.raises(PisteIntrouvableError):
        choisir_musique(tmp_path, nom="inexistante")


def test_choisir_musique_nom_dans_un_dossier_absent_leve_une_erreur(tmp_path):
    with pytest.raises(PisteIntrouvableError):
        choisir_musique(tmp_path / "inexistant", nom="ambiance")


# --- LICENCES.md (PLAN Phase 10) -------------------------------------------

TABLEAU_LICENCES_ENTETE = (
    "# Licences des musiques de fond\n\n"
    "| Fichier | Titre | Auteur | URL | Licence | Date |\n"
    "|---|---|---|---|---|---|\n"
)


def _ecrire_licences(dossier, fichiers):
    contenu = TABLEAU_LICENCES_ENTETE
    for fichier in fichiers:
        contenu += f"| {fichier} | Titre | Auteur | https://example.test | CC0 | 2026-12-10 |\n"
    (dossier / "LICENCES.md").write_text(contenu, encoding="utf-8")


def test_pistes_sans_licence_dossier_vide_retourne_liste_vide(tmp_path):
    assert pistes_sans_licence(tmp_path) == []


def test_pistes_sans_licence_dossier_absent_retourne_liste_vide(tmp_path):
    assert pistes_sans_licence(tmp_path / "inexistant") == []


def test_pistes_sans_licence_toutes_referencees_retourne_liste_vide(tmp_path):
    (tmp_path / "ambiance.mp3").write_bytes(b"faux-mp3")
    _ecrire_licences(tmp_path, ["ambiance.mp3"])

    assert pistes_sans_licence(tmp_path) == []


def test_pistes_sans_licence_detecte_une_piste_orpheline(tmp_path):
    (tmp_path / "ambiance.mp3").write_bytes(b"faux-mp3")
    (tmp_path / "orpheline.mp3").write_bytes(b"faux-mp3")
    _ecrire_licences(tmp_path, ["ambiance.mp3"])

    assert pistes_sans_licence(tmp_path) == ["orpheline.mp3"]


def test_pistes_sans_licence_sans_fichier_licences_signale_tout(tmp_path):
    (tmp_path / "ambiance.mp3").write_bytes(b"faux-mp3")

    assert pistes_sans_licence(tmp_path) == ["ambiance.mp3"]


def test_pistes_sans_licence_ignore_les_fichiers_non_audio(tmp_path):
    (tmp_path / "ambiance.mp3").write_bytes(b"faux-mp3")
    (tmp_path / ".gitkeep").write_text("")
    _ecrire_licences(tmp_path, ["ambiance.mp3"])

    assert pistes_sans_licence(tmp_path) == []


def test_verifier_licences_musique_ne_leve_rien_si_tout_est_reference(tmp_path):
    (tmp_path / "ambiance.mp3").write_bytes(b"faux-mp3")
    _ecrire_licences(tmp_path, ["ambiance.mp3"])

    verifier_licences_musique(tmp_path)  # ne doit pas lever


def test_verifier_licences_musique_leve_si_une_piste_est_orpheline(tmp_path):
    (tmp_path / "orpheline.mp3").write_bytes(b"faux-mp3")

    with pytest.raises(PisteSansLicenceError):
        verifier_licences_musique(tmp_path)


def test_verifier_licences_musique_dossier_vide_ne_leve_rien(tmp_path):
    verifier_licences_musique(tmp_path)


def test_verifier_licences_musique_dossier_absent_ne_leve_rien(tmp_path):
    verifier_licences_musique(tmp_path / "inexistant")
