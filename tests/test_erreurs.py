from unittest.mock import patch

from fabrique.cli import main
from fabrique.logs import FournisseurError
from fabrique.script import Plan

# ~90 mots (MOTS_PAR_SECONDE=3.0 -> ~30s estimées, dans la tolérance par défaut) : évite
# de solliciter le mécanisme de régénération de script (donc un vrai appel réseau si un
# mock venait à manquer), hors sujet pour ces tests d'erreurs fournisseur.
PLANS_EXEMPLE = [Plan(numero=1, texte="Un plan " + " ".join(["mot"] * 88) + ".")]


def test_panne_voix_arrete_proprement_sans_video(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE),
        # Filet de sécurité : ne doit jamais être appelé ici (PLANS_EXEMPLE est dans la
        # tolérance dès le premier essai) — sinon ce serait un vrai appel réseau.
        patch("fabrique.cli.corriger_script_mots") as correction_mots_mock,
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch(
            "fabrique.cli.generer_voix_pour_plans",
            side_effect=FournisseurError("Google Cloud TTS (voix)", "synthèse vocale", "panne réseau"),
        ),
        patch("fabrique.cli.generer_images_pour_plans") as images_mock,
        patch("fabrique.cli.assembler_video") as video_mock,
    ):
        code = main(["--sujet", "les abeilles"])

    erreur = capsys.readouterr().err
    assert code == 1
    assert "Google Cloud TTS (voix)" in erreur
    assert "Traceback" not in erreur
    images_mock.assert_not_called()
    video_mock.assert_not_called()
    correction_mots_mock.assert_not_called()
    assert list(tmp_path.glob("**/video.mp4")) == []


def test_sujet_trop_vague_pour_le_script_arrete_sans_dependance(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with patch(
        "fabrique.cli.generer_script",
        side_effect=FournisseurError("Anthropic (script)", "génération du script", "réponse vide"),
    ):
        code = main(["--sujet", "..."])

    erreur = capsys.readouterr().err
    assert code == 1
    assert "Anthropic (script)" in erreur
    assert list(tmp_path.glob("**/*")) == []
