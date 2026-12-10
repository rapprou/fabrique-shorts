from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from fabrique import config
from fabrique.logs import FournisseurError
from fabrique.script import (
    PROMPT_SYSTEME,
    Plan,
    ScriptTronqueError,
    _est_tronque,
    _parser_plans,
    afficher_script,
    charger_script,
    corriger_script_mots,
    corriger_script_pour_duree,
    estimer_duree_secondes,
    generer_script,
    reecrire_script,
    sauvegarder_script,
)


def test_prompt_systeme_ne_contient_aucun_objet_porteur_de_texte():
    # Défaut réel constaté : la consigne VISUEL invitait le modèle de script à décrire
    # "un écran ou un document", des objets dont l'essence même porte du texte — produisant
    # ensuite des images avec du texte déformé ("Fasture") ou des logos (icône Chrome).
    # Liste étendue (PLAN Phase 8, P8-C3) : la consigne décrit désormais un objet concret
    # plutôt qu'un pictogramme abstrait — "panneau", "calculatrice" et "livre" sont des
    # objets concrets eux aussi porteurs de texte/chiffres, à exclure même en exemple.
    prompt_minuscule = PROMPT_SYSTEME.lower()
    objets_a_exclure = (
        "écran",
        "document",
        "facture",
        "tableau",
        "graphique",
        "logo",
        "panneau",
        "calculatrice",
        "livre",
    )
    for mot in objets_a_exclure:
        assert mot not in prompt_minuscule, f"'{mot}' ne devrait pas apparaître dans le prompt système (objet porteur de texte)"


def test_prompt_systeme_visuel_naffiche_plus_les_phrases_dexemple_recopiables():
    # PLAN Phase 9 (P9-C6) : défaut réel constaté — Haiku recopiait une phrase d'exemple
    # complète de la Phase 8 (ex. "une tasse de café fumante posée sur un plan de
    # travail") même quand le texte du plan parlait d'autre chose. Les phrases complètes
    # sont remplacées par des catégories (voir test suivant) pour qu'il n'y ait plus rien
    # à recopier mot pour mot.
    prompt_minuscule = PROMPT_SYSTEME.lower()
    anciennes_phrases = (
        "poêle vide sur une plaque",
        "valise ouverte sur un lit",
        "chaussures de sport côte à côte",
        "vélo appuyé contre un mur",
        "arrosoir posé près de plantes",
        "tasse de café fumante",
        "parapluie fermé",
        "guitare posée contre un mur",
    )
    for phrase in anciennes_phrases:
        assert phrase not in prompt_minuscule, f"'{phrase}' ne devrait plus apparaître (phrase recopiable de la Phase 8)"


def test_prompt_systeme_visuel_donne_des_categories_pas_des_phrases_completes():
    # PLAN Phase 9 (P9-C6) : des catégories variées plutôt que des objets déjà choisis,
    # pour que le modèle doive encore décider lui-même de l'objet précis.
    prompt_minuscule = PROMPT_SYSTEME.lower()
    categories_attendues = (
        "ustensile",
        "vêtement",
        "accessoire",
        "outil",
        "aliment",
        "instrument",
        "plante",
        "transport",
    )
    presents = [mot for mot in categories_attendues if mot in prompt_minuscule]
    assert len(presents) >= 5, f"pas assez de catégories variées dans la consigne VISUEL : {presents}"


def test_prompt_systeme_visuel_exige_un_lien_avec_le_texte_du_plan():
    # PLAN Phase 9 (P9-C6) : l'objet doit être mentionné ou clairement suggéré par le
    # texte du plan correspondant, pas choisi indépendamment de son contenu.
    prompt_minuscule = PROMPT_SYSTEME.lower()
    assert "suggéré par le texte" in prompt_minuscule or "mentionné" in prompt_minuscule


def test_prompt_systeme_visuel_decrit_un_seul_objet_concret():
    # PLAN Phase 8 (P8-C1) : remplace l'ancienne consigne de pictogrammes/formes
    # abstraites par un seul objet concret et simple.
    prompt_minuscule = PROMPT_SYSTEME.lower()
    assert "objet concret" in prompt_minuscule
    assert "pictogramme" not in prompt_minuscule
    assert "forme géométrique" not in prompt_minuscule

TEXTE_EXEMPLE = """PLAN 1: Les abeilles parlent un langage secret.
PLAN 2: Elles dansent pour indiquer où trouver des fleurs.
PLAN 3: Ce langage a été décrypté par les scientifiques."""

# Réponse complète (visuels + ponctuation finale) : ne doit jamais être considérée tronquée.
TEXTE_COMPLET = """PLAN 1: Les abeilles parlent un langage secret.
VISUEL 1: Une ruche stylisée et des icônes de communication sur un bureau.
PLAN 2: Elles dansent pour indiquer où trouver des fleurs.
VISUEL 2: Un écran affichant une carte avec des points de repère.
PLAN 3: Ce langage a été décrypté par les scientifiques.
VISUEL 3: Un graphique en barres et une loupe stylisée."""


def _bloc_thinking(texte: str = "réflexion interne non destinée à l'utilisateur") -> SimpleNamespace:
    # Un vrai ThinkingBlock de l'API n'a pas d'attribut .text — SimpleNamespace reproduit
    # fidèlement cette absence (contrairement à un MagicMock qui en inventerait un).
    return SimpleNamespace(type="thinking", thinking=texte)


def _bloc_text(texte: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=texte)


def _fausse_reponse(*blocs: SimpleNamespace, stop_reason: str = "end_turn") -> SimpleNamespace:
    return SimpleNamespace(content=list(blocs), stop_reason=stop_reason)


TEXTE_AVEC_VISUEL = """PLAN 1: Les abeilles parlent un langage secret.
VISUEL 1: Une ruche stylisée et des icônes de communication sur un bureau.
PLAN 2: Elles dansent pour indiquer où trouver des fleurs.
VISUEL 2: Un écran affichant une carte avec des points de repère."""


def test_parser_plans_decoupe_correctement():
    plans = _parser_plans(TEXTE_EXEMPLE)
    assert len(plans) == 3
    assert plans[0] == Plan(numero=1, texte="Les abeilles parlent un langage secret.")


def test_parser_plans_associe_le_visuel_a_chaque_plan():
    plans = _parser_plans(TEXTE_AVEC_VISUEL)
    assert len(plans) == 2
    assert plans[0].texte == "Les abeilles parlent un langage secret."
    assert plans[0].visuel == "Une ruche stylisée et des icônes de communication sur un bureau."
    assert plans[1].visuel == "Un écran affichant une carte avec des points de repère."


def test_parser_plans_sans_visuel_reste_compatible():
    # Un ancien format de réponse (sans ligne VISUEL) ne doit pas faire planter le parsing.
    plans = _parser_plans(TEXTE_EXEMPLE)
    assert all(plan.visuel == "" for plan in plans)


def test_generer_script_sujet_vide_leve_erreur():
    with pytest.raises(ValueError):
        generer_script("   ")


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_generer_script_appelle_anthropic_et_retourne_des_plans(anthropic_cls):
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(TEXTE_COMPLET))

    plans = generer_script("les abeilles")

    assert len(plans) == 3
    anthropic_cls.return_value.messages.create.assert_called_once()


@patch("fabrique.script.config.ANTHROPIC_API_KEY", None)
def test_generer_script_sans_cle_leve_fournisseur_error():
    with pytest.raises(FournisseurError):
        generer_script("les abeilles")


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_appel_qui_echoue_leve_fournisseur_error_sans_stack_trace_brute(anthropic_cls):
    anthropic_cls.return_value.messages.create.side_effect = RuntimeError("panne réseau")

    with pytest.raises(FournisseurError):
        generer_script("les abeilles")


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_reecrire_script_redemande_un_script(anthropic_cls):
    autre_texte = (
        "PLAN 1: Nouvelle version.\nVISUEL 1: Un rectangle bleu.\n"
        "PLAN 2: Encore meilleure.\nVISUEL 2: Un pictogramme vert."
    )
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(autre_texte))

    plans_precedents = [Plan(numero=1, texte="ancien texte")]
    nouveaux_plans = reecrire_script("les abeilles", plans_precedents)

    assert len(nouveaux_plans) == 2
    assert nouveaux_plans[0].texte == "Nouvelle version."


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_reecrire_script_propage_la_langue_espagnole(anthropic_cls):
    autre_texte = "PLAN 1: Versión nueva.\nVISUEL 1: Un rectángulo azul."
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(autre_texte))

    plans_precedents = [Plan(numero=1, texte="texto anterior")]
    reecrire_script("las abejas", plans_precedents, langue="es")

    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    assert "usted" in kwargs["system"]


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_reponse_avec_bloc_thinking_puis_texte_extrait_le_texte(anthropic_cls):
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(
        _bloc_thinking(), _bloc_text(TEXTE_COMPLET)
    )

    plans = generer_script("les abeilles")

    assert len(plans) == 3
    assert plans[0].texte == "Les abeilles parlent un langage secret."


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_reponse_sans_bloc_texte_leve_fournisseur_error_avec_stop_reason(anthropic_cls):
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(
        _bloc_thinking(), stop_reason="max_tokens"
    )

    with pytest.raises(FournisseurError) as exc_info:
        generer_script("les abeilles")

    assert "max_tokens" in str(exc_info.value.detail)


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_appel_anthropic_desactive_la_reflexion(anthropic_cls):
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(TEXTE_COMPLET))

    generer_script("les abeilles")

    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    assert kwargs.get("thinking") == {"type": "disabled"}


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_generer_script_transmet_la_duree_visee_au_prompt(anthropic_cls):
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(TEXTE_COMPLET))

    generer_script("les abeilles", duree=45)

    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    assert "45" in kwargs["system"]


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_generer_script_transmet_un_budget_de_mots_et_un_nombre_de_plans_precis(anthropic_cls):
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(TEXTE_COMPLET))

    generer_script("les abeilles", duree=60)

    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    systeme = kwargs["system"]
    # 60s x 3.0 mots/s = 180 mots ; 180 / 22.5 = 8 plans précis (pas un plafond), de 20 à 25 mots.
    assert "180" in systeme
    assert "exactement 8 plans" in systeme
    assert "20" in systeme
    assert "25" in systeme


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_generer_script_sans_langue_precisee_consigne_le_francais_et_le_vouvoiement(anthropic_cls):
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(TEXTE_COMPLET))

    generer_script("les abeilles", duree=30)

    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    systeme = kwargs["system"]
    assert "français" in systeme
    assert "vouvoiement" in systeme


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_generer_script_en_espagnol_consigne_l_espagnol_et_le_usted(anthropic_cls):
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(TEXTE_COMPLET))

    generer_script("las abejas", duree=30, langue="es")

    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    systeme = kwargs["system"]
    assert "espagnol d'Espagne" in systeme
    assert "usted" in systeme


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_generer_script_en_espagnol_impose_quand_meme_le_francais_pour_les_lignes_visuel(anthropic_cls):
    # Défaut réel constaté : sans consigne explicite, le modèle rédigeait aussi les
    # lignes VISUEL en espagnol. La consigne doit nommer le français sans ambiguïté.
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(TEXTE_COMPLET))

    generer_script("las abejas", duree=30, langue="es")

    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    systeme = kwargs["system"]
    assert "lignes VISUEL exclusivement en français" in systeme


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_generer_script_en_espagnol_transmet_le_budget_de_mots_espagnol(anthropic_cls):
    # Défaut réel constaté : le budget envoyé au modèle restait celui du français (débit
    # générique 3.0 mots/s), alors que l'espagnol a son propre débit provisoire (2.8).
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(TEXTE_COMPLET))

    generer_script("las abejas", duree=30, langue="es")

    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    systeme = kwargs["system"]
    # 30 x 2.8 mots/s = 84 mots (pas 90, le budget français).
    assert "84" in systeme
    assert "90" not in systeme


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_generer_script_utilise_max_tokens_calcule_selon_la_duree(anthropic_cls):
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(TEXTE_COMPLET))

    generer_script("les abeilles", duree=60)

    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    assert kwargs["max_tokens"] == config.max_tokens_script(60)
    assert kwargs["max_tokens"] > 600  # le plafond fixe qui tronquait les scripts de 60s


# --- détection de script tronqué (jamais affiché pour validation) -----------------


def test_est_tronque_si_stop_reason_max_tokens():
    plans = [Plan(numero=1, texte="Phrase complète.", visuel="Un bloc bleu.")]
    assert _est_tronque(plans, stop_reason="max_tokens") is True


def test_est_tronque_si_un_plan_na_pas_de_visuel():
    plans = [
        Plan(numero=1, texte="Phrase complète.", visuel="Un bloc bleu."),
        Plan(numero=2, texte="Autre phrase.", visuel=""),
    ]
    assert _est_tronque(plans, stop_reason="end_turn") is True


def test_est_tronque_si_la_derniere_phrase_est_inachevee():
    plans = [Plan(numero=1, texte="Une phrase qui s'arrête en pleine", visuel="Un bloc bleu.")]
    assert _est_tronque(plans, stop_reason="end_turn") is True


def test_nest_pas_tronque_si_complet_et_ponctue():
    plans = [Plan(numero=1, texte="Une phrase complète.", visuel="Un bloc bleu.")]
    assert _est_tronque(plans, stop_reason="end_turn") is False


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_generer_script_leve_script_tronque_error_sur_max_tokens(anthropic_cls):
    texte_tronque = "PLAN 1: Un bloc de couleur verte qui\nVISUEL 1:"
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(
        _bloc_text(texte_tronque), stop_reason="max_tokens"
    )

    with pytest.raises(ScriptTronqueError):
        generer_script("les abeilles")


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_generer_script_leve_script_tronque_error_sur_visuel_manquant(anthropic_cls):
    texte_sans_visuel_sur_le_dernier_plan = (
        "PLAN 1: Première tâche.\nVISUEL 1: Un bloc bleu.\nPLAN 2: Deuxième tâche sans visuel."
    )
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(
        _bloc_text(texte_sans_visuel_sur_le_dernier_plan), stop_reason="end_turn"
    )

    with pytest.raises(ScriptTronqueError):
        generer_script("les abeilles")


def test_estimer_duree_secondes_a_partir_du_nombre_de_mots():
    plans = [Plan(numero=1, texte="un deux trois quatre cinq six")]  # 6 mots
    # MOTS_PAR_SECONDE = 3.0 (calibré sur des mesures réelles) -> 6 / 3.0 = 2.0 secondes
    assert estimer_duree_secondes(plans) == 2.0


def test_afficher_script_montre_la_duree_estimee(capsys):
    plans = [Plan(numero=1, texte="un deux trois quatre cinq")]
    afficher_script(plans)
    sortie = capsys.readouterr().out
    assert "estimée" in sortie
    assert "2" in sortie


def test_afficher_script_montre_le_visuel_de_chaque_plan(capsys):
    plans = [Plan(numero=1, texte="un deux", visuel="Une ruche stylisée sur un bureau.")]
    afficher_script(plans)
    sortie = capsys.readouterr().out
    assert "Une ruche stylisée sur un bureau." in sortie


def test_estimer_duree_secondes_ignore_le_texte_du_visuel():
    plans = [
        Plan(
            numero=1,
            texte="un deux trois quatre cinq six",
            visuel="dix mots dans le visuel ne comptent pas du tout pour la duree",
        )
    ]
    assert estimer_duree_secondes(plans) == 2.0


def test_estimer_duree_secondes_accepte_un_debit_mesure_different_du_debit_generique():
    plans = [Plan(numero=1, texte="un deux trois quatre")]  # 4 mots
    # Débit réel mesuré pour cette production : 2 mots/s (au lieu du débit générique 3.0).
    assert estimer_duree_secondes(plans, mots_par_seconde=2.0) == 2.0


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_corriger_script_pour_duree_vise_un_nombre_de_mots_deduit_du_debit_reel_mesure(anthropic_cls):
    autre_texte = "PLAN 1: Version plus courte.\nVISUEL 1: Un bloc orange."
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(autre_texte))

    # 50 mots mesurés en 25s -> débit réel 2 mots/s pour CETTE voix (plus lent que le
    # débit générique MOTS_PAR_SECONDE=3.0). Pour une cible de 30s, le nombre de mots visé
    # doit suivre ce débit réel (30 * 2 = 60 mots), pas le débit générique (qui donnerait
    # budget_mots(30) = 90 mots, bien trop pour cette voix).
    texte_50_mots = " ".join(["mot"] * 50)
    plans_precedents = [Plan(numero=1, texte=texte_50_mots, visuel="Un bloc bleu.")]
    nouveaux_plans = corriger_script_pour_duree("les abeilles", plans_precedents, duree_visee=30, duree_mesuree=25.0)

    assert nouveaux_plans[0].texte == "Version plus courte."
    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    consigne = kwargs["messages"][0]["content"]
    assert "50 mots" in consigne
    assert "25.0" in consigne
    assert "60 mots" in consigne
    assert "90 mots" not in consigne


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_corriger_script_pour_duree_reproduit_le_cas_reel_51_7s_mesurees_pour_60s_visees(anthropic_cls):
    autre_texte = "PLAN 1: Version plus longue.\nVISUEL 1: Un bloc orange."
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(autre_texte))

    # Cas réel rapporté : 174 mots mesurés à 51,7s pour une cible de 60s. Débit réel =
    # 174/51.7 ≈ 3,366 mots/s (plus rapide que MOTS_PAR_SECONDE=3.0). Au débit réel, viser
    # 60s demande ~202 mots, soit ~16 % de plus que les 174 mots actuels — pas les ~6 mots
    # que donnerait l'ancien calcul au débit générique (budget_mots(60) = 180).
    texte_174_mots = " ".join(["mot"] * 174)
    plans_precedents = [Plan(numero=1, texte=texte_174_mots, visuel="Un bloc bleu.")]
    corriger_script_pour_duree("les abeilles", plans_precedents, duree_visee=60, duree_mesuree=51.7)

    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    consigne = kwargs["messages"][0]["content"]
    assert "174 mots" in consigne
    assert "202 mots" in consigne
    assert "ajoute environ 28 mots" in consigne  # 202-174=28, soit ~16 % de 174


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_corriger_script_pour_duree_propage_la_langue_espagnole(anthropic_cls):
    autre_texte = "PLAN 1: Versión corregida.\nVISUEL 1: Un bloque naranja."
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(autre_texte))

    plans_precedents = [Plan(numero=1, texte="texto anterior demasiado largo", visuel="Un bloque azul.")]
    corriger_script_pour_duree("las abejas", plans_precedents, duree_visee=30, duree_mesuree=42.3, langue="es")

    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    assert "usted" in kwargs["system"]


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_corriger_script_mots_indique_le_compte_et_l_ecart_a_combler(anthropic_cls, capsys):
    autre_texte = "PLAN 1: Version plus longue.\nVISUEL 1: Un bloc orange."
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(autre_texte))

    # "un deux trois quatre" = 4 mots ; budget_mots(30) = 90 ; écart = +86.
    plans_precedents = [Plan(numero=1, texte="un deux trois quatre", visuel="Un bloc bleu.")]
    nouveaux_plans = corriger_script_mots("les abeilles", plans_precedents, duree_visee=30)

    assert nouveaux_plans[0].texte == "Version plus longue."
    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    consigne = kwargs["messages"][0]["content"]
    assert "4 mots" in consigne
    assert "90 mots" in consigne
    assert "ajoute environ 86 mots" in consigne
    # Le script précédent est bien transmis (pas de repartir de zéro).
    assert "un deux trois quatre" in consigne
    # Répartition précise, pas un plafond.
    assert "exactement" in consigne

    # Journalisation de la tentative (point 2 de l'investigation) : total obtenu et cible.
    sortie = capsys.readouterr().out
    assert "cible 90" in sortie


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_corriger_script_mots_raccourcit_plan_par_plan_avec_un_maximum_chiffre(anthropic_cls):
    # Défaut réel constaté : la correction redemandait une réécriture complète, qui ne
    # raccourcissait pas vraiment le texte. Elle doit maintenant raccourcir chaque plan
    # existant avec un maximum de mots chiffré, pas repartir de zéro.
    autre_texte = "PLAN 1: Version plus courte.\nVISUEL 1: Un bloc orange."
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(autre_texte))

    texte_200_mots = " ".join(["mot"] * 200)
    plans_precedents = [Plan(numero=1, texte=texte_200_mots, visuel="Un bloc bleu.")]
    corriger_script_mots("les abeilles", plans_precedents, duree_visee=30)

    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    consigne = kwargs["messages"][0]["content"]
    assert "200 mots" in consigne
    # budget_mots(30) = 90 -> plan unique ramené à 90 mots maximum.
    assert "90 mots maximum" in consigne
    assert "Raccourcis" in consigne
    assert "Réécris-le entièrement" not in consigne
    assert "exactement" not in consigne  # pas de contrainte de nombre de plans ici


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_corriger_script_mots_repartit_le_maximum_proportionnellement_par_plan(anthropic_cls):
    autre_texte = "PLAN 1: Un.\nVISUEL 1: Un bloc.\nPLAN 2: Deux.\nVISUEL 2: Un bloc."
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(autre_texte))

    # Plan 1 : 40 mots, Plan 2 : 160 mots -> total 200 mots, cible 90 mots (30s x 3.0).
    plans_precedents = [
        Plan(numero=1, texte=" ".join(["mot"] * 40), visuel="Un bloc bleu."),
        Plan(numero=2, texte=" ".join(["mot"] * 160), visuel="Un bloc vert."),
    ]
    corriger_script_mots("les abeilles", plans_precedents, duree_visee=30)

    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    consigne = kwargs["messages"][0]["content"]
    # Plan 1 : 40 * 90/200 = 18 mots max. Plan 2 : 160 * 90/200 = 72 mots max.
    assert "PLAN 1 (actuellement 40 mots, à ramener à 18 mots maximum)" in consigne
    assert "PLAN 2 (actuellement 160 mots, à ramener à 72 mots maximum)" in consigne


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_corriger_script_mots_journalise_un_depassement_du_maximum_sans_tronquer(anthropic_cls, capsys):
    # Le plan renvoyé dépasse son maximum (90 mots demandés, 150 rendus) : aucune
    # troncature automatique du texte, mais le dépassement est journalisé pour permettre
    # de distinguer, sur le prochain essai réel, un modèle qui ignore la consigne (H1)
    # d'un défaut de plomberie (H3, déjà écarté par ailleurs).
    texte_150_mots = " ".join(["mot"] * 150) + "."
    autre_texte = f"PLAN 1: {texte_150_mots}\nVISUEL 1: Un bloc orange."
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(autre_texte))

    texte_200_mots = " ".join(["mot"] * 200)
    plans_precedents = [Plan(numero=1, texte=texte_200_mots, visuel="Un bloc bleu.")]
    nouveaux_plans = corriger_script_mots("les abeilles", plans_precedents, duree_visee=30)

    assert len(nouveaux_plans[0].texte.split()) == 150  # texte renvoyé non modifié, pas tronqué
    sortie = capsys.readouterr().out
    assert "dépass" in sortie.lower()


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_corriger_script_mots_propage_la_langue_espagnole(anthropic_cls):
    autre_texte = "PLAN 1: Versión más larga.\nVISUEL 1: Un bloque naranja."
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(autre_texte))

    plans_precedents = [Plan(numero=1, texte="uno dos tres cuatro", visuel="Un bloque azul.")]
    corriger_script_mots("las abejas", plans_precedents, duree_visee=30, langue="es")

    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    assert "usted" in kwargs["system"]


@patch("fabrique.script.config.ANTHROPIC_API_KEY", "fausse-cle")
@patch("fabrique.script.Anthropic")
def test_corriger_script_pour_duree_raccourcit_plan_par_plan_quand_trop_long(anthropic_cls, capsys):
    autre_texte = "PLAN 1: Version plus courte.\nVISUEL 1: Un bloc orange."
    anthropic_cls.return_value.messages.create.return_value = _fausse_reponse(_bloc_text(autre_texte))

    # 200 mots mesurés à 50s -> débit réel 4.0 mots/s ; cible 30s -> 120 mots (raccourcir).
    texte_200_mots = " ".join(["mot"] * 200)
    plans_precedents = [Plan(numero=1, texte=texte_200_mots, visuel="Un bloc bleu.")]
    corriger_script_pour_duree("les abeilles", plans_precedents, duree_visee=30, duree_mesuree=50.0)

    _, kwargs = anthropic_cls.return_value.messages.create.call_args
    consigne = kwargs["messages"][0]["content"]
    assert "200 mots" in consigne
    assert "120 mots maximum" in consigne
    assert "Raccourcis" in consigne
    assert "Réécris-le entièrement" not in consigne

    sortie = capsys.readouterr().out
    assert "cible 120" in sortie


def test_sauvegarder_puis_charger_script_redonne_les_memes_plans(tmp_path):
    plans = [
        Plan(numero=1, texte="Premier plan", visuel="Un bureau et un écran."),
        Plan(numero=2, texte="Second plan", visuel="Des icônes de dossiers."),
    ]

    chemin = sauvegarder_script(plans, tmp_path)

    assert chemin == tmp_path / "script.json"
    assert chemin.exists()
    assert charger_script(tmp_path) == plans


def test_charger_script_compatible_avec_un_ancien_fichier_sans_champ_visuel(tmp_path):
    # Les script.json de la Phase 1 n'ont pas de champ "visuel".
    chemin = tmp_path / "script.json"
    chemin.write_text('[{"numero": 1, "texte": "Ancien plan"}]', encoding="utf-8")

    plans = charger_script(tmp_path)

    assert plans == [Plan(numero=1, texte="Ancien plan", visuel="")]

