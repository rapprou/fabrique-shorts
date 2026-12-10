import json
from dataclasses import dataclass
from pathlib import Path

import requests
from anthropic import Anthropic

from fabrique import config, erreurs
from fabrique.logs import FournisseurError, log_etape

MODELE = "claude-haiku-5-5"
MODELE_OPENAI = "gpt-4o-mini"
API_URL_OPENAI = "https://api.openai.com/v1/chat/completions"

# Fournisseurs de script reconnus (PLAN Phase 7) — "anthropic" reste le défaut, choisi
# par SCRIPT_PROVIDER ; rien ne change si ce réglage n'est pas configuré.
FOURNISSEURS_CONNUS = ("anthropic", "openai")

PROMPT_SYSTEME = """Tu écris des scripts pour des vidéos verticales courtes (shorts).
Découpe toujours ta réponse en plans numérotés. Pour chaque plan, donne exactement deux lignes :
PLAN <n>: le texte à dire à voix haute, une phrase ou un groupe de phrases courtes.
VISUEL <n>: une description visuelle courte (une phrase) d'un seul objet concret et simple,
mentionné ou clairement suggéré par le texte de CE plan précis — jamais recopié d'un autre
plan. Choisis la catégorie la plus pertinente pour ce plan, pas toujours la même : un
ustensile, un vêtement, un accessoire, un outil, un aliment, un instrument de musique, une
plante, ou un moyen de transport, selon ce qui correspond le mieux au texte de ce plan.

Structure précise à respecter : exactement {nb_plans} plans, chacun avec un texte PLAN
d'entre {mots_min_par_plan} et {mots_max_par_plan} mots. Cela donne un total d'environ
{budget_mots} mots pour une durée de voix off visée d'environ {duree:.0f} secondes (à raison
d'environ {mots_par_seconde:.1f} mots par seconde). Ce nombre de plans et cette fourchette de
mots par plan sont à respecter aussi précisément que possible, pas seulement comme un plafond.

Rédige le texte des lignes PLAN uniquement en {langue_nom}, {consigne_registre}. Rédige en
revanche les lignes VISUEL exclusivement en français, quelle que soit la langue choisie pour
les lignes PLAN : elles décrivent toujours un seul objet concret, et ne servent qu'à guider
la génération d'image, jamais montrées au spectateur.

N'écris rien d'autre que les lignes PLAN et VISUEL."""


@dataclass
class Plan:
    numero: int
    texte: str
    visuel: str = ""


class ScriptTronqueError(Exception):
    """La réponse du modèle est tronquée (stop_reason="max_tokens", un plan sans visuel,
    ou une dernière phrase inachevée) — ce script n'est jamais affiché pour validation."""

    def __init__(self, plans_partiels: list[Plan]):
        self.plans_partiels = plans_partiels
        super().__init__("script tronqué, non affiché")


_PONCTUATION_FINALE = ".!?…"
_PONCTUATION_FERMANTE = "\"')»”"


def _est_tronque(plans: list[Plan], stop_reason: str) -> bool:
    if stop_reason == "max_tokens":
        return True
    if not plans:
        return True
    if any(not plan.visuel.strip() for plan in plans):
        return True
    dernier_texte = plans[-1].texte.strip().rstrip(_PONCTUATION_FERMANTE)
    if not dernier_texte or dernier_texte[-1] not in _PONCTUATION_FINALE:
        return True
    return False


def _appeler_anthropic(
    sujet: str,
    duree: float,
    consigne_supplementaire: str = "",
    langue: str = config.LANGUE_PAR_DEFAUT,
    accumulateur: list[tuple[int, int]] | None = None,
) -> tuple[str, str]:
    """accumulateur (PLAN Phase 6) : si fourni, l'usage mesuré (tokens entrée/sortie) de
    cet appel y est ajouté, pour être persisté dans cout.json par l'appelant une fois le
    dossier de travail connu — voir fabrique.couts.deverser_script."""
    if not config.ANTHROPIC_API_KEY:
        raise FournisseurError(
            "Anthropic (script)", "génération du script", "ANTHROPIC_API_KEY manquante", categorie="cle_invalide"
        )

    infos_langue = config.LANGUES[langue]
    client = Anthropic(api_key=config.ANTHROPIC_API_KEY)
    reponse = erreurs.appeler_avec_tentatives(
        lambda: client.messages.create(
            model=MODELE,
            max_tokens=config.max_tokens_script(duree, langue),
            system=PROMPT_SYSTEME.format(
                duree=duree,
                budget_mots=config.budget_mots(duree, langue),
                nb_plans=config.nb_plans_cible(duree, langue),
                mots_min_par_plan=config.MOTS_MIN_PAR_PLAN,
                mots_max_par_plan=config.MOTS_MAX_PAR_PLAN,
                mots_par_seconde=config.mots_par_seconde(langue),
                langue_nom=infos_langue["nom"],
                consigne_registre=infos_langue["consigne_registre"],
            ),
            messages=[{"role": "user", "content": f"Sujet : {sujet}\n{consigne_supplementaire}"}],
            # claude-haiku-5-5 réfléchit par défaut (bloc "thinking" avant le texte) ; inutile
            # pour un script court, et les tokens de réflexion grignoteraient max_tokens.
            thinking={"type": "disabled"},
        ),
        "Anthropic (script)",
        "génération du script",
    )

    blocs_texte = [bloc.text for bloc in reponse.content if bloc.type == "text"]
    if not blocs_texte:
        raise FournisseurError(
            "Anthropic (script)",
            "génération du script",
            f"aucun bloc texte dans la réponse (stop_reason={reponse.stop_reason})",
        )
    if accumulateur is not None:
        accumulateur.append(("anthropic", reponse.usage.input_tokens, reponse.usage.output_tokens))
    return "".join(blocs_texte), reponse.stop_reason


def _appeler_openai_script(
    sujet: str,
    duree: float,
    consigne_supplementaire: str = "",
    langue: str = config.LANGUE_PAR_DEFAUT,
    accumulateur: list[tuple[str, int, int]] | None = None,
) -> tuple[str, str]:
    """Même gabarit PROMPT_SYSTEME, même format PLAN/VISUEL attendu en sortie — seul
    l'appel réseau change (PLAN Phase 7 : fournisseur de script configurable)."""
    if not config.OPENAI_API_KEY:
        raise FournisseurError(
            "OpenAI (script)", "génération du script", "OPENAI_API_KEY manquante", categorie="cle_invalide"
        )

    infos_langue = config.LANGUES[langue]
    payload = {
        "model": MODELE_OPENAI,
        "max_completion_tokens": config.max_tokens_script(duree, langue),
        "messages": [
            {
                "role": "system",
                "content": PROMPT_SYSTEME.format(
                    duree=duree,
                    budget_mots=config.budget_mots(duree, langue),
                    nb_plans=config.nb_plans_cible(duree, langue),
                    mots_min_par_plan=config.MOTS_MIN_PAR_PLAN,
                    mots_max_par_plan=config.MOTS_MAX_PAR_PLAN,
                    mots_par_seconde=config.mots_par_seconde(langue),
                    langue_nom=infos_langue["nom"],
                    consigne_registre=infos_langue["consigne_registre"],
                ),
            },
            {"role": "user", "content": f"Sujet : {sujet}\n{consigne_supplementaire}"},
        ],
    }
    headers = {"Authorization": f"Bearer {config.OPENAI_API_KEY}"}

    def appel():
        reponse = requests.post(API_URL_OPENAI, json=payload, headers=headers, timeout=60)
        reponse.raise_for_status()
        return reponse

    reponse = erreurs.appeler_avec_tentatives(appel, "OpenAI (script)", "génération du script")
    donnees = reponse.json()
    choix = donnees["choices"][0]
    texte = choix["message"]["content"]
    # "length" (tronqué par max_completion_tokens) ou "content_filter" (contenu filtré en
    # cours de génération) sont traités comme une troncature, au même titre que
    # stop_reason="max_tokens" côté Anthropic — jamais affichés à valider tels quels.
    finish_reason = choix["finish_reason"]
    stop_reason = "max_tokens" if finish_reason in ("length", "content_filter") else finish_reason

    if not texte:
        raise FournisseurError(
            "OpenAI (script)", "génération du script", f"réponse vide (finish_reason={finish_reason})"
        )
    if accumulateur is not None:
        usage = donnees.get("usage", {})
        accumulateur.append(("openai", usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)))
    return texte, stop_reason


_FOURNISSEURS_SCRIPT = {"anthropic": _appeler_anthropic, "openai": _appeler_openai_script}


def erreur_fournisseur_configure() -> str | None:
    """None si SCRIPT_PROVIDER est reconnu, sinon un message clair en français nommant le
    réglage et ses valeurs possibles (PLAN Phase 7) — vérifié avant tout appel."""
    if config.SCRIPT_PROVIDER not in FOURNISSEURS_CONNUS:
        return (
            f"SCRIPT_PROVIDER « {config.SCRIPT_PROVIDER} » inconnu "
            f"(valeurs possibles : {', '.join(FOURNISSEURS_CONNUS)})"
        )
    return None


def cle_manquante_pour_fournisseur() -> str | None:
    """Nom de la variable de clé manquante pour le fournisseur de script configuré, ou
    None si tout est en ordre — jamais la valeur de la clé (PLAN Phase 7)."""
    if config.SCRIPT_PROVIDER == "anthropic":
        return None if config.ANTHROPIC_API_KEY else "ANTHROPIC_API_KEY"
    if config.SCRIPT_PROVIDER == "openai":
        return None if config.OPENAI_API_KEY else "OPENAI_API_KEY"
    return None  # fournisseur inconnu : signalé par erreur_fournisseur_configure()


_NOM_AFFICHE_FOURNISSEUR = {"anthropic": "Anthropic (script)", "openai": "OpenAI (script)"}


def _nom_fournisseur_courant() -> str:
    """Étiquette affichée dans les messages d'erreur du fournisseur de script
    actuellement configuré (PLAN Phase 7) — toujours à jour, jamais codée en dur sur
    "Anthropic" comme avant que le fournisseur ne soit configurable."""
    return _NOM_AFFICHE_FOURNISSEUR.get(config.SCRIPT_PROVIDER, config.SCRIPT_PROVIDER)


def _appeler_fournisseur(
    sujet: str,
    duree: float,
    consigne_supplementaire: str = "",
    langue: str = config.LANGUE_PAR_DEFAUT,
    accumulateur: list[tuple[str, int, int]] | None = None,
) -> tuple[str, str]:
    fonction = _FOURNISSEURS_SCRIPT.get(config.SCRIPT_PROVIDER)
    if fonction is None:
        raise FournisseurError("Configuration", "choix du fournisseur de script", erreur_fournisseur_configure())
    return fonction(sujet, duree, consigne_supplementaire, langue, accumulateur=accumulateur)


def _parser_plans(texte_brut: str) -> list[Plan]:
    plans: list[Plan] = []
    numero = 0
    lignes_texte: list[str] = []
    lignes_visuel: list[str] = []
    mode: str | None = None

    def cloturer_plan():
        if lignes_texte or lignes_visuel:
            plans.append(
                Plan(numero=numero, texte=" ".join(lignes_texte).strip(), visuel=" ".join(lignes_visuel).strip())
            )
            lignes_texte.clear()
            lignes_visuel.clear()

    for ligne in texte_brut.splitlines():
        ligne = ligne.strip()
        if not ligne:
            continue
        majuscule = ligne.upper()
        if majuscule.startswith("PLAN"):
            cloturer_plan()
            numero += 1
            mode = "texte"
            reste = ligne.split(":", 1)
            if len(reste) == 2 and reste[1].strip():
                lignes_texte.append(reste[1].strip())
        elif majuscule.startswith("VISUEL"):
            mode = "visuel"
            reste = ligne.split(":", 1)
            if len(reste) == 2 and reste[1].strip():
                lignes_visuel.append(reste[1].strip())
        elif mode == "texte":
            lignes_texte.append(ligne)
        elif mode == "visuel":
            lignes_visuel.append(ligne)
    cloturer_plan()
    return plans


def generer_script(
    sujet: str,
    duree: float = config.DUREE_VISEE_SECONDES,
    langue: str = config.LANGUE_PAR_DEFAUT,
    accumulateur: list[tuple[int, int]] | None = None,
) -> list[Plan]:
    if not sujet or not sujet.strip():
        raise ValueError("Le sujet ne peut pas être vide.")
    texte_brut, stop_reason = _appeler_fournisseur(sujet, duree, langue=langue, accumulateur=accumulateur)
    plans = _parser_plans(texte_brut)
    if not plans:
        raise FournisseurError(_nom_fournisseur_courant(), "génération du script", "réponse vide ou sans plan reconnaissable")
    if _est_tronque(plans, stop_reason):
        raise ScriptTronqueError(plans)
    return plans


def reecrire_script(
    sujet: str,
    plans_precedents: list[Plan],
    duree: float = config.DUREE_VISEE_SECONDES,
    langue: str = config.LANGUE_PAR_DEFAUT,
    accumulateur: list[tuple[int, int]] | None = None,
) -> list[Plan]:
    ancien = "\n".join(f"PLAN {p.numero}: {p.texte}" for p in plans_precedents)
    consigne = f"Le script précédent ne convenait pas, réécris-le entièrement :\n{ancien}"
    texte_brut, stop_reason = _appeler_fournisseur(sujet, duree, consigne, langue=langue, accumulateur=accumulateur)
    plans = _parser_plans(texte_brut)
    if not plans:
        raise FournisseurError(_nom_fournisseur_courant(), "réécriture du script", "réponse vide ou sans plan reconnaissable")
    if _est_tronque(plans, stop_reason):
        raise ScriptTronqueError(plans)
    return plans


def _maxima_mots_par_plan(plans_precedents: list[Plan], nb_mots_vise: int) -> list[int]:
    """Répartit la cible de mots proportionnellement à la taille actuelle de chaque plan,
    pour raccourcir plan par plan au lieu de repartir de zéro (voir
    _consigne_raccourcissement_cible)."""
    nb_mots_actuel = nb_mots_total(plans_precedents)
    return [
        max(1, round(len(p.texte.split()) * nb_mots_vise / nb_mots_actuel)) for p in plans_precedents
    ]


def _consigne_raccourcissement_cible(plans_precedents: list[Plan], nb_mots_vise: int) -> str:
    """Défaut réel constaté : demander une réécriture complète ("Réécris-le entièrement")
    pour raccourcir un script ne réduisait pas vraiment sa longueur — le modèle régénérait
    un texte tout aussi long. Cette consigne demande explicitement de raccourcir CHAQUE
    plan existant, avec un maximum de mots chiffré par plan, sans changer le nombre de
    plans ni repartir de zéro."""
    nb_mots_actuel = nb_mots_total(plans_precedents)
    maxima = _maxima_mots_par_plan(plans_precedents, nb_mots_vise)
    lignes = [
        f"PLAN {p.numero} (actuellement {len(p.texte.split())} mots, à ramener à {m} mots maximum) : {p.texte}"
        for p, m in zip(plans_precedents, maxima)
    ]
    return (
        f"Le script précédent faisait {nb_mots_actuel} mots, pour une cible de {nb_mots_vise} mots. "
        "Raccourcis chaque plan ci-dessous à son maximum indiqué, sans réécrire l'ensemble à partir "
        "de zéro ni changer le nombre de plans :\n" + "\n".join(lignes)
    )


def _journaliser_tentative(plans: list[Plan], nb_mots_vise: int, maxima: list[int] | None = None) -> None:
    """Journalise le total de mots obtenu, le détail par plan et la cible, à chaque
    tentative de correction — pour pouvoir distinguer, sur un prochain essai réel, un
    modèle qui ignore la consigne de longueur d'un défaut de calcul ou de transmission."""
    detail = ", ".join(f"plan {p.numero}: {len(p.texte.split())} mots" for p in plans)
    log_etape(f"Tentative de script — {nb_mots_total(plans)} mots au total (cible {nb_mots_vise}) ; {detail}")
    if maxima is not None:
        depassements = [
            f"plan {p.numero} ({len(p.texte.split())} > {m})"
            for p, m in zip(plans, maxima)
            if len(p.texte.split()) > m
        ]
        if depassements:
            log_etape(f"Plans dépassant leur maximum demandé : {', '.join(depassements)}")


def corriger_script_pour_duree(
    sujet: str,
    plans_precedents: list[Plan],
    duree_visee: float,
    duree_mesuree: float,
    langue: str = config.LANGUE_PAR_DEFAUT,
    accumulateur: list[tuple[int, int]] | None = None,
) -> list[Plan]:
    """Réécrit le script en indiquant le nombre de mots actuel et le nombre de mots visé
    (pas seulement "raccourcis"), pour que le nouveau texte vise plus précisément la durée
    demandée (PLAN Phase 2, P2-C7). Le nombre de mots visé est déduit du débit réel de CE
    script avec CETTE voix (mots / secondes mesurées), pas du débit générique
    MOTS_PAR_SECONDE : une voix peut parler nettement plus ou moins vite que la moyenne
    calibrée, et utiliser le débit générique laissait le script "corrigé" quasi identique
    à l'original (écart de mots bien trop faible)."""
    nb_mots_actuel = nb_mots_total(plans_precedents)
    debit_reel = nb_mots_actuel / duree_mesuree
    nb_mots_vise = round(duree_visee * debit_reel)
    ecart = nb_mots_vise - nb_mots_actuel

    if ecart < 0:
        consigne = _consigne_raccourcissement_cible(plans_precedents, nb_mots_vise)
    else:
        consigne_ecart = f"ajoute environ {ecart} mots au total"
        nb_plans_ici = config.nb_plans_pour_mots(nb_mots_vise)
        ancien = "\n".join(f"PLAN {p.numero}: {p.texte}" for p in plans_precedents)
        consigne = (
            f"Le script précédent faisait {nb_mots_actuel} mots pour une voix off mesurée à "
            f"{duree_mesuree:.1f} secondes, alors que la cible est {duree_visee:.0f} secondes "
            f"(environ {nb_mots_vise} mots) : {consigne_ecart}. Réécris-le entièrement en visant "
            f"environ {nb_mots_vise} mots au total pour le texte des lignes PLAN, répartis sur "
            f"exactement {nb_plans_ici} plans de {config.MOTS_MIN_PAR_PLAN} à "
            f"{config.MOTS_MAX_PAR_PLAN} mots chacun :\n{ancien}"
        )

    texte_brut, stop_reason = _appeler_fournisseur(
        sujet, duree_visee, consigne, langue=langue, accumulateur=accumulateur
    )
    plans = _parser_plans(texte_brut)
    if not plans:
        raise FournisseurError(
            _nom_fournisseur_courant(), "correction du script pour la durée", "réponse vide ou sans plan reconnaissable"
        )
    if _est_tronque(plans, stop_reason):
        raise ScriptTronqueError(plans)

    maxima = _maxima_mots_par_plan(plans_precedents, nb_mots_vise) if ecart < 0 else None
    _journaliser_tentative(plans, nb_mots_vise, maxima)
    return plans


def corriger_script_mots(
    sujet: str,
    plans_precedents: list[Plan],
    duree_visee: float,
    mots_par_seconde: float = config.MOTS_PAR_SECONDE,
    langue: str = config.LANGUE_PAR_DEFAUT,
    accumulateur: list[tuple[int, int]] | None = None,
) -> list[Plan]:
    """Ajuste le script à partir du nombre de mots de la tentative précédente et de
    l'écart à combler (mots à ajouter ou à retirer), au lieu de repartir de zéro à
    chaque régénération silencieuse avant affichage (PLAN Phase 2, P2-C4). mots_par_seconde
    permet d'utiliser le débit réel mesuré pour cette production, plutôt que le débit
    générique, une fois qu'une mesure de voix réelle est disponible."""
    nb_mots_actuel = nb_mots_total(plans_precedents)
    nb_mots_vise = round(duree_visee * mots_par_seconde)
    ecart = nb_mots_vise - nb_mots_actuel

    if ecart < 0:
        consigne = _consigne_raccourcissement_cible(plans_precedents, nb_mots_vise)
    else:
        consigne_ecart = f"ajoute environ {ecart} mots au total"
        nb_plans_ici = config.nb_plans_pour_mots(nb_mots_vise)
        ancien = "\n".join(f"PLAN {p.numero}: {p.texte}" for p in plans_precedents)
        consigne = (
            f"Le script précédent faisait {nb_mots_actuel} mots, pour une cible de {nb_mots_vise} mots : "
            f"{consigne_ecart}. Réécris-le entièrement en répartissant le total sur exactement "
            f"{nb_plans_ici} plans de {config.MOTS_MIN_PAR_PLAN} à "
            f"{config.MOTS_MAX_PAR_PLAN} mots chacun :\n{ancien}"
        )

    texte_brut, stop_reason = _appeler_fournisseur(
        sujet, duree_visee, consigne, langue=langue, accumulateur=accumulateur
    )
    plans = _parser_plans(texte_brut)
    if not plans:
        raise FournisseurError(
            _nom_fournisseur_courant(), "ajustement du nombre de mots", "réponse vide ou sans plan reconnaissable"
        )
    if _est_tronque(plans, stop_reason):
        raise ScriptTronqueError(plans)

    maxima = _maxima_mots_par_plan(plans_precedents, nb_mots_vise) if ecart < 0 else None
    _journaliser_tentative(plans, nb_mots_vise, maxima)
    return plans


def nb_mots_total(plans: list[Plan]) -> int:
    return sum(len(plan.texte.split()) for plan in plans)


def estimer_duree_secondes(plans: list[Plan], mots_par_seconde: float = config.MOTS_PAR_SECONDE) -> float:
    """Estimation à partir du nombre de mots, avant toute génération de voix
    (PLAN Phase 2, P2-C6) — sert à limiter le nombre de voix à régénérer inutilement.
    mots_par_seconde permet d'utiliser le débit réel mesuré pour cette production, une
    fois qu'une mesure de voix réelle est disponible, au lieu du débit générique."""
    return nb_mots_total(plans) / mots_par_seconde


def sauvegarder_script(plans: list[Plan], dossier: Path) -> Path:
    chemin = dossier / "script.json"
    chemin.write_text(
        json.dumps(
            [{"numero": p.numero, "texte": p.texte, "visuel": p.visuel} for p in plans], ensure_ascii=False, indent=2
        ),
        encoding="utf-8",
    )
    return chemin


def charger_script(dossier: Path) -> list[Plan]:
    chemin = dossier / "script.json"
    donnees = json.loads(chemin.read_text(encoding="utf-8"))
    # .get("visuel", "") : compatibilité avec les script.json de la Phase 1, écrits avant
    # l'ajout du champ visuel.
    return [Plan(numero=d["numero"], texte=d["texte"], visuel=d.get("visuel", "")) for d in donnees]


def afficher_script(plans: list[Plan], mots_par_seconde: float = config.MOTS_PAR_SECONDE) -> None:
    duree_estimee = estimer_duree_secondes(plans, mots_par_seconde)
    print("\n--- Script proposé ---")
    for plan in plans:
        print(f"PLAN {plan.numero} : {plan.texte}")
        print(f"  Visuel : {plan.visuel}")
    print(f"----------------------\nDurée estimée : ~{duree_estimee:.0f} secondes\n")


def demander_validation() -> str:
    while True:
        reponse = input("Valider (v) / Réécrire (r) / Abandonner (a) ? ").strip().lower()
        if reponse in ("v", "r", "a"):
            return reponse
        print("Réponse non reconnue, tape v, r ou a.")
