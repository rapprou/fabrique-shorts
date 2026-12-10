import pytest

from fabrique.music import PisteIntrouvableError, choisir_musique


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
