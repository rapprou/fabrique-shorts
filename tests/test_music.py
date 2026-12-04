from fabrique.music import choisir_musique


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
