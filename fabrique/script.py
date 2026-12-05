import json
from dataclasses import dataclass
from pathlib import Path

from anthropic import Anthropic

from fabrique import config
from fabrique.logs import FournisseurError

MODELE = "claude-haiku-5-5"

PROMPT_SYSTEME = """Tu écris des scripts pour des vidéos verticales courtes (shorts).
Découpe toujours ta réponse en plans numérotés. Pour chaque plan, donne exactement deux lignes :
PLAN <n>: le texte à dire à voix haute, une phrase ou un groupe de phrases courtes.
VISUEL <n>: une description visuelle courte (une phrase), composée uniquement de formes
géométriques simples, de pictogrammes abstraits et de blocs de couleur unis — représente
un écran ou un document par des rectangles et des barres colorées, dans un style de
maquette d'interface épurée.

Contrainte stricte : le texte de toutes les lignes PLAN réunies ne doit pas dépasser {budget_mots} mots
au total, répartis sur au maximum {nb_plans_max} plans, pour une durée de voix off visée d'environ
{duree:.0f} secondes (à raison d'environ {mots_par_seconde:.1f} mots par seconde). Ce budget de mots
est un plafond à respecter strictement : rester en dessous vaut mieux que le dépasser.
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


def _appeler_anthropic(sujet: str, duree: float, consigne_supplementaire: str = "") -> tuple[str, str]:
    if not config.ANTHROPIC_API_KEY:
        raise FournisseurError("Anthropic (script)", "génération du script", "ANTHROPIC_API_KEY manquante")

    client = Anthropic(api_key=config.ANTHROPIC_API_KEY)
    try:
        reponse = client.messages.create(
            model=MODELE,
            max_tokens=config.max_tokens_script(duree),
            system=PROMPT_SYSTEME.format(
                duree=duree,
                budget_mots=config.budget_mots(duree),
                nb_plans_max=config.nb_plans_max(duree),
                mots_par_seconde=config.MOTS_PAR_SECONDE,
            ),
            messages=[{"role": "user", "content": f"Sujet : {sujet}\n{consigne_supplementaire}"}],
            # claude-haiku-5-5 réfléchit par défaut (bloc "thinking" avant le texte) ; inutile
            # pour un script court, et les tokens de réflexion grignoteraient max_tokens.
            thinking={"type": "disabled"},
        )
    except Exception as exc:  # erreurs réseau, clé invalide, quota, etc.
        raise FournisseurError("Anthropic (script)", "génération du script", str(exc)) from exc

    blocs_texte = [bloc.text for bloc in reponse.content if bloc.type == "text"]
    if not blocs_texte:
        raise FournisseurError(
            "Anthropic (script)",
            "génération du script",
            f"aucun bloc texte dans la réponse (stop_reason={reponse.stop_reason})",
        )
    return "".join(blocs_texte), reponse.stop_reason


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


def generer_script(sujet: str, duree: float = config.DUREE_VISEE_SECONDES) -> list[Plan]:
    if not sujet or not sujet.strip():
        raise ValueError("Le sujet ne peut pas être vide.")
    texte_brut, stop_reason = _appeler_anthropic(sujet, duree)
    plans = _parser_plans(texte_brut)
    if not plans:
        raise FournisseurError("Anthropic (script)", "génération du script", "réponse vide ou sans plan reconnaissable")
    if _est_tronque(plans, stop_reason):
        raise ScriptTronqueError(plans)
    return plans


def reecrire_script(sujet: str, plans_precedents: list[Plan], duree: float = config.DUREE_VISEE_SECONDES) -> list[Plan]:
    ancien = "\n".join(f"PLAN {p.numero}: {p.texte}" for p in plans_precedents)
    consigne = f"Le script précédent ne convenait pas, réécris-le entièrement :\n{ancien}"
    texte_brut, stop_reason = _appeler_anthropic(sujet, duree, consigne)
    plans = _parser_plans(texte_brut)
    if not plans:
        raise FournisseurError("Anthropic (script)", "réécriture du script", "réponse vide ou sans plan reconnaissable")
    if _est_tronque(plans, stop_reason):
        raise ScriptTronqueError(plans)
    return plans


def corriger_script_pour_duree(
    sujet: str, plans_precedents: list[Plan], duree_visee: float, duree_mesuree: float
) -> list[Plan]:
    """Réécrit le script en indiquant le nombre de mots actuel et le nombre de mots visé
    (pas seulement "raccourcis"), pour que le nouveau texte vise plus précisément la durée
    demandée (PLAN Phase 2, P2-C7)."""
    nb_mots_actuel = nb_mots_total(plans_precedents)
    nb_mots_vise = config.budget_mots(duree_visee)
    ancien = "\n".join(f"PLAN {p.numero}: {p.texte}" for p in plans_precedents)
    consigne = (
        f"Le script précédent faisait {nb_mots_actuel} mots pour une voix off mesurée à "
        f"{duree_mesuree:.1f} secondes, alors que la cible est {duree_visee:.0f} secondes "
        f"(environ {nb_mots_vise} mots). Réécris-le entièrement en visant environ {nb_mots_vise} mots "
        f"au total pour le texte des lignes PLAN, répartis sur au maximum {config.nb_plans_max(duree_visee)} "
        f"plans :\n{ancien}"
    )
    texte_brut, stop_reason = _appeler_anthropic(sujet, duree_visee, consigne)
    plans = _parser_plans(texte_brut)
    if not plans:
        raise FournisseurError(
            "Anthropic (script)", "correction du script pour la durée", "réponse vide ou sans plan reconnaissable"
        )
    if _est_tronque(plans, stop_reason):
        raise ScriptTronqueError(plans)
    return plans


def nb_mots_total(plans: list[Plan]) -> int:
    return sum(len(plan.texte.split()) for plan in plans)


def estimer_duree_secondes(plans: list[Plan]) -> float:
    """Estimation à partir du nombre de mots, avant toute génération de voix
    (PLAN Phase 2, P2-C6) — sert à limiter le nombre de voix à régénérer inutilement."""
    return nb_mots_total(plans) / config.MOTS_PAR_SECONDE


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


def afficher_script(plans: list[Plan]) -> None:
    duree_estimee = estimer_duree_secondes(plans)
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
