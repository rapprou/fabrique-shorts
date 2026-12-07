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
    # 3 fournisseurs par défaut (Phase 1) + 3 rôles couverts par le fournisseur
    # alternatif OpenAI (Phase 7, PLAN P7-C3/C4) : 6 entrées vérifiées au total.
    assert contenu.count("Date de vérification") == 6
    assert contenu.count("Prix") >= 6
