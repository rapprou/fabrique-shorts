from pathlib import Path

DOC = Path(__file__).resolve().parent.parent / "docs" / "fournisseurs.md"


def test_document_fournisseurs_existe():
    assert DOC.exists()


def test_document_contient_prix_url_et_date_pour_chaque_fournisseur():
    contenu = DOC.read_text(encoding="utf-8")
    for fournisseur, url in [
        ("Anthropic", "platform.claude.com"),
        ("Google Cloud Text-to-Speech", "cloud.google.com"),
        ("fal.ai", "fal.ai/models"),
    ]:
        assert fournisseur in contenu
        assert url in contenu
    assert contenu.count("Date de vérification") == 3
    assert contenu.count("Prix") >= 3
