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
VISUEL <n>: une description visuelle courte (une phrase), uniquement des objets concrets,
des écrans, un bureau ou des icônes — jamais de personnage, jamais de scène narrative.
Vise une durée totale d'environ {duree} secondes de voix off (environ {duree} × 2,5 mots,
en comptant uniquement le texte des lignes PLAN). N'écris rien d'autre que les lignes PLAN et VISUEL."""


@dataclass
class Plan:
    numero: int
    texte: str
    visuel: str = ""


def _appeler_anthropic(sujet: str, duree: float, consigne_supplementaire: str = "") -> str:
    if not config.ANTHROPIC_API_KEY:
        raise FournisseurError("Anthropic (script)", "génération du script", "ANTHROPIC_API_KEY manquante")

    client = Anthropic(api_key=config.ANTHROPIC_API_KEY)
    try:
        reponse = client.messages.create(
            model=MODELE,
            max_tokens=600,
            system=PROMPT_SYSTEME.format(duree=duree),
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
    return "".join(blocs_texte)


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
    texte_brut = _appeler_anthropic(sujet, duree)
    plans = _parser_plans(texte_brut)
    if not plans:
        raise FournisseurError("Anthropic (script)", "génération du script", "réponse vide ou sans plan reconnaissable")
    return plans


def reecrire_script(sujet: str, plans_precedents: list[Plan], duree: float = config.DUREE_VISEE_SECONDES) -> list[Plan]:
    ancien = "\n".join(f"PLAN {p.numero}: {p.texte}" for p in plans_precedents)
    consigne = f"Le script précédent ne convenait pas, réécris-le entièrement :\n{ancien}"
    texte_brut = _appeler_anthropic(sujet, duree, consigne)
    plans = _parser_plans(texte_brut)
    if not plans:
        raise FournisseurError("Anthropic (script)", "réécriture du script", "réponse vide ou sans plan reconnaissable")
    return plans


def corriger_script_pour_duree(
    sujet: str, plans_precedents: list[Plan], duree_visee: float, duree_mesuree: float
) -> list[Plan]:
    """Réécrit le script en indiquant l'écart de durée mesuré, pour que le nouveau texte
    vise plus précisément la durée demandée (PLAN Phase 2, P2-C7)."""
    ancien = "\n".join(f"PLAN {p.numero}: {p.texte}" for p in plans_precedents)
    consigne = (
        f"Le script précédent correspondait à une voix off de {duree_mesuree:.1f} secondes "
        f"pour une durée visée de {duree_visee:.0f} secondes. Réécris-le entièrement en ajustant "
        f"la longueur du texte pour viser {duree_visee:.0f} secondes :\n{ancien}"
    )
    texte_brut = _appeler_anthropic(sujet, duree_visee, consigne)
    plans = _parser_plans(texte_brut)
    if not plans:
        raise FournisseurError(
            "Anthropic (script)", "correction du script pour la durée", "réponse vide ou sans plan reconnaissable"
        )
    return plans


def estimer_duree_secondes(plans: list[Plan]) -> float:
    """Estimation grossière à partir du nombre de mots, avant toute génération de voix
    (PLAN Phase 2, P2-C6) — sert à limiter le nombre de voix à régénérer inutilement."""
    nb_mots = sum(len(plan.texte.split()) for plan in plans)
    return nb_mots / config.MOTS_PAR_SECONDE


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
