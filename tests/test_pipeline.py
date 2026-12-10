import json
from contextlib import ExitStack
from unittest.mock import patch

from fabrique.script import Plan

# ~90 mots au total (MOTS_PAR_SECONDE=3.0 -> ~30s estimées, dans la tolérance par défaut) :
# passe le contrôle de durée estimée avant affichage sans déclencher de régénération —
# ces tests ne portent pas sur ce mécanisme, inutile de le solliciter (et ça éviterait
# un vrai appel réseau si le mock de secours venait à manquer).
PLANS_EXEMPLE = [
    Plan(numero=1, texte="Un plan " + " ".join(["mot"] * 44) + "."),
    Plan(numero=2, texte="Un autre plan " + " ".join(["mot"] * 43) + "."),
]


def _patches_bout_en_bout():
    def fausse_assembler_video(plans, chemins_images, chemins_voix, chemin_musique, chemin_sortie, **kwargs):
        chemin_sortie.write_bytes(b"faux-mp4")
        return chemin_sortie

    return [
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE),
        patch("fabrique.cli.corriger_script_mots"),  # filet de sécurité : jamais appelé ici
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: "voix1", 2: "voix2"}),
        # 2 plans × 15s = 30s, égal à la durée par défaut : reste dans la tolérance, pas de correction déclenchée.
        patch("fabrique.cli.duree_audio", return_value=15.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: "img1", 2: "img2"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=fausse_assembler_video),
    ]


def test_valider_le_script_produit_une_video_et_affiche_le_chemin(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with ExitStack() as pile:
        for p in _patches_bout_en_bout():
            pile.enter_context(p)

        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    sortie = capsys.readouterr().out
    assert "Vidéo produite :" in sortie
    fichiers_produits = list(tmp_path.glob("*/video.mp4"))
    assert len(fichiers_produits) == 1
    assert fichiers_produits[0].exists()

    dossier = fichiers_produits[0].parent
    script_sauvegarde = json.loads((dossier / "script.json").read_text(encoding="utf-8"))
    assert [p["numero"] for p in script_sauvegarde] == [1, 2]
    assert script_sauvegarde[0]["texte"].startswith("Un plan ")
    assert script_sauvegarde[1]["texte"].startswith("Un autre plan ")


def test_relancer_le_meme_sujet_deja_termine_ne_produit_pas_une_deuxieme_video(tmp_path, capsys, monkeypatch):
    # PLAN Phase 5 (P5-C3) : remplace l'ancien comportement (toujours une nouvelle vidéo)
    # — une production déjà terminée pour ce sujet n'est jamais régénérée ni écrasée par
    # une simple relance ; --nouveau reste disponible pour forcer une vraie 2e production
    # (voir test_p5_reprise.py::test_nouveau_force_une_nouvelle_production_meme_sujet_termine).
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with ExitStack() as pile:
        for p in _patches_bout_en_bout():
            pile.enter_context(p)
        from fabrique.cli import main

        main(["--sujet", "même sujet repris"])
        code = main(["--sujet", "même sujet repris"])

    assert code == 0
    assert "déjà terminée" in capsys.readouterr().out
    fichiers_produits = list(tmp_path.glob("*/video.mp4"))
    assert len(fichiers_produits) == 1


def test_abandonner_le_script_ne_produit_aucune_video(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    with (
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE),
        patch("fabrique.cli.corriger_script_mots"),  # filet de sécurité : jamais appelé ici
        patch("fabrique.cli.demander_validation", return_value="a"),
        patch("fabrique.cli.generer_voix_pour_plans") as voix_mock,
        patch("fabrique.cli.generer_images_pour_plans") as images_mock,
        patch("fabrique.cli.verifier_licences_musique"),
    ):
        from fabrique.cli import main

        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    assert "abandonnée" in capsys.readouterr().out
    voix_mock.assert_not_called()
    images_mock.assert_not_called()
    assert list(tmp_path.glob("**/video.mp4")) == []
