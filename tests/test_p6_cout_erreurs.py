"""PLAN Phase 6 : coût estimé affiché, erreurs fournisseur catégorisées et relancées,
clés vérifiées au démarrage, sujet trop vague refusé localement, aucune clé API ne fuit
jamais dans un message d'erreur."""

import base64
import json
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from fabrique import config, couts, erreurs
from fabrique.cli import main
from fabrique.images import generer_image
from fabrique.logs import FournisseurError, log_erreur, rediger_cle
from fabrique.script import Plan, generer_script
from fabrique.voice import generer_voix

# ~90 mots (MOTS_PAR_SECONDE=3.0 -> ~30s estimées, dans la tolérance par défaut) : évite
# toute régénération silencieuse de script dans les tests cli.py de ce fichier.
PLANS_EXEMPLE = [Plan(numero=1, texte="Un plan " + " ".join(["mot"] * 88) + ".", visuel="Un bloc bleu.")]


def _patches_bout_en_bout():
    def fausse_assembler_video(plans, chemins_images, chemins_voix, chemin_musique, chemin_sortie, **kwargs):
        chemin_sortie.write_bytes(b"faux-mp4")
        return chemin_sortie

    return [
        patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE),
        patch("fabrique.cli.corriger_script_mots"),
        patch("fabrique.cli.demander_validation", return_value="v"),
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: "voix1"}),
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: "img1"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=fausse_assembler_video),
    ]


# --- fabrique.logs : rédaction de clé et message catégorisé ------------------------


def test_rediger_cle_retire_une_cle_presente_dans_un_texte_simple(monkeypatch):
    monkeypatch.setattr("fabrique.config.GOOGLE_TTS_API_KEY", "ABCDEF123456")
    texte = "Erreur lors de l'appel avec la clé ABCDEF123456 rejetée."
    assert "ABCDEF123456" not in rediger_cle(texte)


def test_rediger_cle_retire_une_cle_integree_a_une_url_avec_parametres(monkeypatch):
    # Défaut réel identifié (PLAN Phase 6) : la clé Google TTS voyage en paramètre de
    # requête (params={"key": ...}), donc toute exception réseau peut embarquer l'URL
    # complète, clé comprise — pas seulement un en-tête.
    monkeypatch.setattr("fabrique.config.GOOGLE_TTS_API_KEY", "MACLEFSECRETE")
    texte_brut_exception = (
        "404 Client Error: Not Found for url: "
        "https://texttospeech.googleapis.com/v1/text:synthesize?key=MACLEFSECRETE"
    )
    resultat = rediger_cle(texte_brut_exception)
    assert "MACLEFSECRETE" not in resultat
    assert "***" in resultat


def test_fournisseurerror_redige_automatiquement_son_detail(monkeypatch):
    monkeypatch.setattr("fabrique.config.FAL_KEY", "CLEFAL999")
    exc = FournisseurError("fal.ai (images)", "génération d'image", "Authorization: Key CLEFAL999 refusée")
    assert "CLEFAL999" not in exc.detail


def test_log_erreur_naffiche_jamais_le_detail_brut(capsys, monkeypatch):
    monkeypatch.setattr("fabrique.config.GOOGLE_TTS_API_KEY", "UNECLEFTOPSECRETE")
    exc = FournisseurError(
        "Google Cloud TTS (voix)",
        "synthèse vocale",
        "url: https://texttospeech.googleapis.com/v1/text:synthesize?key=UNECLEFTOPSECRETE",
        categorie="transitoire",
    )
    log_erreur(exc)
    erreur = capsys.readouterr().err
    assert "UNECLEFTOPSECRETE" not in erreur
    assert "Google Cloud TTS (voix)" in erreur


def test_log_erreur_distingue_les_categories(capsys):
    log_erreur(FournisseurError("X", "étape", categorie="cle_invalide"))
    assert "invalide" in capsys.readouterr().err

    log_erreur(FournisseurError("X", "étape", categorie="quota_epuise"))
    assert "quota" in capsys.readouterr().err.lower() or "solde" in capsys.readouterr().err.lower()

    log_erreur(FournisseurError("X", "étape", categorie="transitoire"))
    assert "panne" in capsys.readouterr().err.lower() or "indisponib" in capsys.readouterr().err.lower()


# --- fabrique.erreurs : catégorisation ----------------------------------------------


def test_categoriser_sans_code_statut_est_transitoire():
    assert erreurs.categoriser_erreur(RuntimeError("panne réseau")) == "transitoire"


@pytest.mark.parametrize("code", [429, 500, 502, 503, 529])
def test_categoriser_429_et_5xx_sont_transitoires(code):
    exc = SimpleNamespace(status_code=code)
    assert erreurs.categoriser_erreur(exc) == "transitoire"


@pytest.mark.parametrize("code", [401, 403])
def test_categoriser_401_403_sont_cle_invalide(code):
    exc = SimpleNamespace(status_code=code)
    assert erreurs.categoriser_erreur(exc) == "cle_invalide"


def test_categoriser_402_est_quota_epuise():
    exc = SimpleNamespace(status_code=402)
    assert erreurs.categoriser_erreur(exc) == "quota_epuise"


def test_categoriser_autre_code_est_autre():
    exc = SimpleNamespace(status_code=400)
    assert erreurs.categoriser_erreur(exc) == "autre"


def test_categoriser_lit_le_code_depuis_response_requests():
    # Forme requests.exceptions.HTTPError : le code est sur exc.response.status_code.
    exc = SimpleNamespace(response=SimpleNamespace(status_code=503))
    assert erreurs.categoriser_erreur(exc) == "transitoire"


# --- fabrique.erreurs : relance bornée -----------------------------------------------


def test_appeler_avec_tentatives_reussit_du_premier_coup():
    appel = MagicMock(return_value="ok")
    assert erreurs.appeler_avec_tentatives(appel, "X", "étape") == "ok"
    appel.assert_called_once()


@patch("fabrique.erreurs.time.sleep")
def test_appeler_avec_tentatives_relance_apres_une_erreur_transitoire_sans_vrai_sleep(sleep_mock):
    appel = MagicMock(side_effect=[RuntimeError("panne"), "ok"])
    resultat = erreurs.appeler_avec_tentatives(appel, "X", "étape")
    assert resultat == "ok"
    assert appel.call_count == 2
    sleep_mock.assert_called_once_with(1.0)


@patch("fabrique.erreurs.time.sleep")
def test_appeler_avec_tentatives_respecte_le_delai_1s_puis_3s(sleep_mock):
    appel = MagicMock(side_effect=[RuntimeError("1"), RuntimeError("2"), "ok"])
    erreurs.appeler_avec_tentatives(appel, "X", "étape")
    assert sleep_mock.call_args_list == [((1.0,),), ((3.0,),)]


@patch("fabrique.erreurs.time.sleep")
def test_appeler_avec_tentatives_epuise_les_3_essais_puis_leve(sleep_mock):
    appel = MagicMock(side_effect=RuntimeError("toujours en panne"))
    with pytest.raises(FournisseurError) as exc_info:
        erreurs.appeler_avec_tentatives(appel, "X (test)", "étape")
    assert appel.call_count == erreurs.NB_TENTATIVES_MAX == 3
    assert exc_info.value.categorie == "transitoire"


@patch("fabrique.erreurs.time.sleep")
def test_appeler_avec_tentatives_ne_relance_jamais_une_erreur_de_cle_invalide(sleep_mock):
    class FausseErreurAuth(Exception):
        status_code = 401

    appel = MagicMock(side_effect=FausseErreurAuth("non autorisé"))
    with pytest.raises(FournisseurError) as exc_info:
        erreurs.appeler_avec_tentatives(appel, "X", "étape")
    appel.assert_called_once()  # aucune relance pour une erreur permanente
    sleep_mock.assert_not_called()
    assert exc_info.value.categorie == "cle_invalide"


@patch("fabrique.erreurs.time.sleep")
def test_appeler_avec_tentatives_ne_relance_jamais_un_quota_epuise(sleep_mock):
    class FausseErreurQuota(Exception):
        status_code = 402

    appel = MagicMock(side_effect=FausseErreurQuota("solde épuisé"))
    with pytest.raises(FournisseurError) as exc_info:
        erreurs.appeler_avec_tentatives(appel, "X", "étape")
    appel.assert_called_once()
    sleep_mock.assert_not_called()
    assert exc_info.value.categorie == "quota_epuise"


def test_appeler_avec_tentatives_propage_une_fournisseurerror_sans_relance_ni_recategorisation():
    # Ex. filtre de sécurité fal.ai : une erreur déjà finale, jamais relancée ni
    # requalifiée "transitoire" par erreur.
    erreur_originale = FournisseurError("fal.ai (images)", "génération d'image", "image signalée", categorie="autre")
    appel = MagicMock(side_effect=erreur_originale)
    with pytest.raises(FournisseurError) as exc_info:
        erreurs.appeler_avec_tentatives(appel, "fal.ai (images)", "génération d'image")
    appel.assert_called_once()
    assert exc_info.value is erreur_originale


# --- fabrique.couts -------------------------------------------------------------------


def test_cout_total_eur_calcule_script_voix_et_images(tmp_path):
    couts.enregistrer_script(tmp_path, "anthropic", tokens_entree=1_000_000, tokens_sortie=1_000_000)
    couts.enregistrer_voix(tmp_path, "google_tts", nb_caracteres=1_000_000)
    couts.enregistrer_images(tmp_path, "fal", megapixels=1)

    attendu_usd = (
        1 * config.PRIX_SCRIPT_ENTREE_USD_PAR_TOKEN * 1_000_000
        + 1 * config.PRIX_SCRIPT_SORTIE_USD_PAR_TOKEN * 1_000_000
        + 1 * config.PRIX_VOIX_USD_PAR_CARACTERE * 1_000_000
        + 1 * config.PRIX_IMAGE_USD_PAR_MEGAPIXEL
    )
    attendu_eur = attendu_usd * config.TAUX_USD_VERS_EUR
    assert couts.cout_total_eur(tmp_path) == pytest.approx(attendu_eur)


def test_cout_total_eur_est_nul_sans_fichier(tmp_path):
    assert couts.cout_total_eur(tmp_path) == 0.0


def test_enregistrer_saccumule_sans_ecraser_les_entrees_precedentes(tmp_path):
    # Le fichier cout.json ne doit jamais être écrasé — chaque appel s'ajoute, pour
    # survivre à travers plusieurs lancements du même dossier (PLAN Phase 5, reprise).
    couts.enregistrer_voix(tmp_path, "google_tts", nb_caracteres=100)
    couts.enregistrer_voix(tmp_path, "google_tts", nb_caracteres=200)
    entrees = json.loads((tmp_path / couts.FICHIER_COUT).read_text(encoding="utf-8"))
    assert len(entrees) == 2
    assert sum(e["caracteres"] for e in entrees) == 300


def test_deverser_script_persiste_puis_vide_laccumulateur(tmp_path):
    accumulateur = [("anthropic", 100, 200), ("openai", 50, 60)]
    couts.deverser_script(tmp_path, accumulateur)
    assert accumulateur == []
    entrees = json.loads((tmp_path / couts.FICHIER_COUT).read_text(encoding="utf-8"))
    assert len(entrees) == 2
    assert {e["tokens_entree"] for e in entrees} == {100, 50}
    assert {e["nom_fournisseur"] for e in entrees} == {"anthropic", "openai"}


def test_deverser_script_vide_ne_cree_aucune_entree(tmp_path):
    couts.deverser_script(tmp_path, [])
    assert couts.cout_total_eur(tmp_path) == 0.0


# --- intégration coût : generer_image / generer_voix / generer_script --------------


@patch("fabrique.images.config.FAL_KEY", "fausse-cle")
@patch("fabrique.images.requests.get")
@patch("fabrique.images.requests.post")
def test_generer_image_enregistre_le_cout_dans_le_dossier(requests_post, requests_get, tmp_path):
    reponse_creation = MagicMock()
    reponse_creation.raise_for_status = MagicMock()
    reponse_creation.json.return_value = {"images": [{"url": "https://exemple.test/i.png"}], "has_nsfw_concepts": [False]}
    requests_post.return_value = reponse_creation
    requests_get.return_value = MagicMock(content=b"png", raise_for_status=MagicMock())

    generer_image("un objet", tmp_path / "image_plan_1.png")

    entrees = json.loads((tmp_path / couts.FICHIER_COUT).read_text(encoding="utf-8"))
    assert entrees == [
        {"fournisseur": "images", "nom_fournisseur": "fal", "megapixels": config.megapixels_image()}
    ]


@patch("fabrique.voice.config.GOOGLE_TTS_API_KEY", "fausse-cle")
@patch("fabrique.voice.requests.post")
def test_generer_voix_enregistre_le_cout_dans_le_dossier(requests_post, tmp_path):
    reponse = MagicMock()
    reponse.raise_for_status = MagicMock()
    reponse.json.return_value = {"audioContent": base64.b64encode(b"audio").decode()}
    requests_post.return_value = reponse

    generer_voix("Bonjour le monde", tmp_path / "voix_plan_1.mp3")

    entrees = json.loads((tmp_path / couts.FICHIER_COUT).read_text(encoding="utf-8"))
    assert entrees == [
        {"fournisseur": "voix", "nom_fournisseur": "google_tts", "caracteres": len("Bonjour le monde")}
    ]


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_generer_script_ajoute_lusage_a_laccumulateur_si_fourni(anthropic_cls):
    texte = "PLAN 1: Phrase complète.\nVISUEL 1: Un bloc bleu."
    reponse = SimpleNamespace(
        content=[SimpleNamespace(type="text", text=texte)],
        stop_reason="end_turn",
        usage=SimpleNamespace(input_tokens=321, output_tokens=654),
    )
    anthropic_cls.return_value.messages.create.return_value = reponse

    accumulateur: list[tuple[str, int, int]] = []
    generer_script("les abeilles du jardin", accumulateur=accumulateur)

    assert accumulateur == [("anthropic", 321, 654)]


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_generer_script_sans_accumulateur_ne_plante_pas(anthropic_cls):
    texte = "PLAN 1: Phrase complète.\nVISUEL 1: Un bloc bleu."
    reponse = SimpleNamespace(
        content=[SimpleNamespace(type="text", text=texte)],
        stop_reason="end_turn",
        usage=SimpleNamespace(input_tokens=1, output_tokens=1),
    )
    anthropic_cls.return_value.messages.create.return_value = reponse
    generer_script("les abeilles du jardin")  # ne doit lever aucune exception


# --- cli.py : vérification des clés au démarrage (P6-C2) ---------------------------


def test_cle_anthropic_manquante_nomme_le_reglage_et_narrete_avant_tout_appel(monkeypatch, capsys):
    monkeypatch.setattr("fabrique.cli.config.ANTHROPIC_API_KEY", "")
    with patch("fabrique.cli.generer_script") as script_mock:
        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 1
    erreur = capsys.readouterr().err
    assert "ANTHROPIC_API_KEY" in erreur
    assert "fausse-cle" not in erreur  # jamais de valeur affichée, même celle d'une autre clé
    script_mock.assert_not_called()


def test_cle_google_tts_manquante_nomme_le_reglage(monkeypatch, capsys):
    monkeypatch.setattr("fabrique.cli.config.GOOGLE_TTS_API_KEY", None)
    code = main(["--sujet", "les abeilles du jardin"])
    assert code == 1
    assert "GOOGLE_TTS_API_KEY" in capsys.readouterr().err


def test_cle_fal_manquante_nomme_le_reglage(monkeypatch, capsys):
    monkeypatch.setattr("fabrique.cli.config.FAL_KEY", None)
    code = main(["--sujet", "les abeilles du jardin"])
    assert code == 1
    assert "FAL_KEY" in capsys.readouterr().err


def test_plusieurs_cles_manquantes_sont_toutes_nommees(monkeypatch, capsys):
    monkeypatch.setattr("fabrique.cli.config.ANTHROPIC_API_KEY", None)
    monkeypatch.setattr("fabrique.cli.config.FAL_KEY", None)
    code = main(["--sujet", "les abeilles du jardin"])
    assert code == 1
    erreur = capsys.readouterr().err
    assert "ANTHROPIC_API_KEY" in erreur
    assert "FAL_KEY" in erreur


def test_cle_manquante_narrete_pas_lister_voix(capsys, monkeypatch):
    # --lister-voix ne fait aucun appel fournisseur : ne doit jamais être bloqué par la
    # vérification des clés.
    monkeypatch.setattr("fabrique.cli.config.ANTHROPIC_API_KEY", None)
    monkeypatch.setattr("fabrique.cli.config.GOOGLE_TTS_API_KEY", None)
    monkeypatch.setattr("fabrique.cli.config.FAL_KEY", None)
    code = main(["--lister-voix"])
    assert code == 0
    assert "fr-FR-Standard-A" in capsys.readouterr().out


# --- cli.py : sujet trop vague (P6-C4) ----------------------------------------------


def test_sujet_de_deux_mots_est_refuse_comme_trop_vague(capsys):
    with patch("fabrique.cli.generer_script") as script_mock:
        code = main(["--sujet", "les abeilles"])
    assert code == 1
    erreur = capsys.readouterr().err
    assert "vague" in erreur
    script_mock.assert_not_called()


def test_sujet_de_trois_mots_significatifs_est_accepte(tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    with ExitStack() as pile:
        for p in _patches_bout_en_bout():
            pile.enter_context(p)
        code = main(["--sujet", "les abeilles du jardin"])
    assert code == 0


def test_sujet_uniquement_ponctuation_est_refuse(capsys):
    with patch("fabrique.cli.generer_script") as script_mock:
        code = main(["--sujet", "..."])
    assert code == 1
    assert "vague" in capsys.readouterr().err
    script_mock.assert_not_called()


# --- cli.py : annonce et seuil de blocage avant les images (P6, ajout) -------------


def test_annonce_informative_avant_images_toujours_affichee(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    with ExitStack() as pile:
        for p in _patches_bout_en_bout():
            pile.enter_context(p)
        main(["--sujet", "les abeilles du jardin"])

    sortie = capsys.readouterr().out
    assert "Coût estimé jusqu'ici" in sortie
    assert "1 image(s) à générer" in sortie


@patch("builtins.input", return_value="o")
def test_avertissement_simple_sous_le_seuil_de_blocage_ne_bloque_pas(input_mock, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    with (
        patch("fabrique.cli.couts.cout_total_eur", return_value=0.25),  # > 0.20, < 0.40 (2x)
        ExitStack() as pile,
    ):
        for p in _patches_bout_en_bout():
            pile.enter_context(p)
        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    assert "Avertissement" in capsys.readouterr().out
    input_mock.assert_not_called()  # avertissement non bloquant, aucune confirmation demandée


@patch("builtins.input", return_value="n")
def test_confirmation_bloquante_au_dela_de_2x_le_budget_refus_narrete_les_images(input_mock, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    with patch("fabrique.cli.couts.cout_total_eur", return_value=0.50) as cout_mock:  # > 0.40 (2x budget)
        with patch("fabrique.cli.generer_script", return_value=PLANS_EXEMPLE):
            with patch("fabrique.cli.corriger_script_mots"):
                with patch("fabrique.cli.demander_validation", return_value="v"):
                    with patch("fabrique.cli.generer_voix_pour_plans", return_value={1: "voix1"}):
                        with patch("fabrique.cli.duree_audio", return_value=30.0):
                            with patch("fabrique.cli.generer_images_pour_plans") as images_mock:
                                with patch("fabrique.cli.verifier_licences_musique"):
                                    code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    input_mock.assert_called_once()
    images_mock.assert_not_called()
    assert "Production arrêtée avant la génération des images" in capsys.readouterr().out


@patch("builtins.input", return_value="o")
def test_confirmation_bloquante_au_dela_de_2x_le_budget_acceptee_continue(input_mock, tmp_path, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    with patch("fabrique.cli.couts.cout_total_eur", return_value=0.50):
        with ExitStack() as pile:
            for p in _patches_bout_en_bout():
                pile.enter_context(p)
            code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    input_mock.assert_called_once()


def test_seuil_de_blocage_suit_le_multiplicateur_configure(tmp_path, monkeypatch):
    # Avec un multiplicateur abaissé à 1.0, un coût estimé juste au-dessus du budget
    # simple (0,20€) doit déjà déclencher la confirmation bloquante.
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    monkeypatch.setattr("fabrique.cli.config.MULTIPLICATEUR_ALERTE_BUDGET", 1.0)
    with patch("builtins.input", return_value="o") as input_mock:
        with patch("fabrique.cli.couts.cout_total_eur", return_value=0.21):
            with ExitStack() as pile:
                for p in _patches_bout_en_bout():
                    pile.enter_context(p)
                code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    input_mock.assert_called_once()


# --- cli.py : coût final affiché (P6-C1) --------------------------------------------


def test_cout_final_affiche_et_libelle_comme_une_estimation(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    with patch("fabrique.cli.couts.cout_total_eur", return_value=0.123):
        with ExitStack() as pile:
            for p in _patches_bout_en_bout():
                pile.enter_context(p)
            main(["--sujet", "les abeilles du jardin"])

    sortie = capsys.readouterr().out
    assert "0.123" in sortie or "0,123" in sortie
    assert "estimé" in sortie.lower() or "estimation" in sortie.lower()


def test_avertissement_final_si_le_cout_depasse_le_budget(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)
    with patch("fabrique.cli.couts.cout_total_eur", return_value=0.30):
        with ExitStack() as pile:
            for p in _patches_bout_en_bout():
                pile.enter_context(p)
            main(["--sujet", "les abeilles du jardin"])

    sortie = capsys.readouterr().out
    assert "dépasse le budget" in sortie


# --- cout.json survit à la reprise (PLAN Phase 5) -----------------------------------


def test_cout_json_dun_lancement_precedent_nest_jamais_ecrase_par_une_reprise(tmp_path, monkeypatch):
    from fabrique import workdir
    from fabrique.script import sauvegarder_script

    monkeypatch.setattr("fabrique.workdir.OUTPUT_ROOT", tmp_path)

    dossier = workdir.create_workdir("les abeilles du jardin", racine=tmp_path)
    sauvegarder_script(PLANS_EXEMPLE, dossier)
    workdir.sauvegarder_reglages(
        dossier, sujet="les abeilles du jardin", duree_visee=30, langue="fr", voix="fr-FR-Standard-A"
    )
    couts.enregistrer_voix(dossier, "google_tts", nb_caracteres=999)  # coût d'un lancement précédent, interrompu

    with (
        patch("fabrique.cli.generer_voix_pour_plans", return_value={1: dossier / "voix_plan_1.mp3"}),
        patch("fabrique.cli.duree_audio", return_value=30.0),
        patch("fabrique.cli.generer_images_pour_plans", return_value={1: dossier / "image_plan_1.png"}),
        patch("fabrique.cli.valider_et_regenerer_images", return_value=True),
        patch("fabrique.cli.choisir_musique", return_value=None),
        patch("fabrique.cli.verifier_licences_musique"),
        patch("fabrique.cli.assembler_video", side_effect=lambda *a, **k: a[-1].write_bytes(b"x") or a[-1]),
    ):
        code = main(["--sujet", "les abeilles du jardin"])

    assert code == 0
    entrees = json.loads((dossier / couts.FICHIER_COUT).read_text(encoding="utf-8"))
    assert any(e.get("caracteres") == 999 for e in entrees)  # l'entrée du lancement précédent est toujours là
