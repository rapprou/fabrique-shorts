import argparse
import sys

from fabrique import config, workdir
from fabrique.images import generer_images_pour_plans, valider_et_regenerer_images
from fabrique.logs import FournisseurError, log_erreur, log_etape
from fabrique.music import choisir_musique
from fabrique.script import (
    ScriptTronqueError,
    afficher_script,
    corriger_script_mots,
    corriger_script_pour_duree,
    demander_validation,
    estimer_duree_secondes,
    generer_script,
    nb_mots_total,
    reecrire_script,
    sauvegarder_script,
)
from fabrique.video import assembler_video
from fabrique.voice import (
    LangueVoixIncoherenteError,
    duree_audio,
    generer_voix_pour_plans,
    lister_voix,
    valider_coherence_langue_voix,
    voix_par_defaut,
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fabrique à shorts — produit une vidéo depuis un sujet.")
    parser.add_argument("--sujet", help="Sujet de la vidéo, en une phrase.")
    parser.add_argument(
        "--duree",
        type=float,
        default=config.DUREE_VISEE_SECONDES,
        help=f"Durée visée en secondes (entre {config.DUREE_MIN_SECONDES} et {config.DUREE_MAX_SECONDES}).",
    )
    parser.add_argument(
        "--langue",
        choices=config.LANGUES_DISPONIBLES,
        default=config.LANGUE_PAR_DEFAUT,
        help="Langue du script et de la voix (fr par défaut, es pour l'espagnol d'Espagne).",
    )
    parser.add_argument(
        "--voix", default=None, help="Nom de la voix à utiliser (par défaut : la voix par défaut de la langue choisie)."
    )
    parser.add_argument(
        "--lister-voix", action="store_true", help="Affiche la liste des voix disponibles et quitte."
    )
    args = parser.parse_args(argv)
    if not args.lister_voix and not args.sujet:
        parser.error("--sujet est requis (sauf avec --lister-voix).")
    if args.voix is None:
        args.voix = voix_par_defaut(args.langue)
    return args


# Nombre de régénérations silencieuses (en plus de l'essai initial) tentées avant de
# montrer le script tel quel — qu'il soit tronqué (jamais affiché, voir plus bas) ou
# seulement hors tolérance de durée (affiché avec un avertissement en dernier recours).
MAX_REGENERATIONS_SCRIPT = 2


def _script_fiable(
    generer_initial,
    sujet: str,
    duree: float,
    mots_par_seconde: float = config.MOTS_PAR_SECONDE,
    langue: str = config.LANGUE_PAR_DEFAUT,
):
    """Génère un script en filtrant les réponses tronquées (jamais affichées à
    valider), et redemande si la durée estimée est hors tolérance, avant de montrer
    quoi que ce soit à l'utilisateur — au plus MAX_REGENERATIONS_SCRIPT régénérations.
    À partir de la 2e tentative, l'ajustement reçoit le script précédent et l'écart de
    mots à combler, au lieu de repartir de zéro (PLAN Phase 2, P2-C4). Parmi toutes les
    tentatives non tronquées, le résultat retourné est celui dont la durée estimée est
    la plus proche de la cible — pas forcément la dernière tentative. mots_par_seconde
    permet d'utiliser le débit réel mesuré pour cette production (après une première
    mesure de voix hors tolérance), au lieu du débit générique, pour l'estimation et
    pour les régénérations incrémentales.
    Retourne (plans, avertissement) ; avertissement est None sauf si la durée reste
    hors tolérance après toutes les tentatives."""
    tolerance = config.tolerance_duree_secondes(duree)
    plans_precedents = None
    meilleur_plans = None
    meilleur_ecart = None

    for tentative in range(MAX_REGENERATIONS_SCRIPT + 1):
        try:
            plans = generer_initial() if plans_precedents is None else corriger_script_mots(
                sujet, plans_precedents, duree, mots_par_seconde, langue
            )
        except ScriptTronqueError:
            plans_precedents = None
            if tentative == MAX_REGENERATIONS_SCRIPT:
                if meilleur_plans is not None:
                    return meilleur_plans, (
                        f"durée estimée ~{estimer_duree_secondes(meilleur_plans, mots_par_seconde):.0f}s "
                        f"hors tolérance (visée {duree:.0f}s ± {tolerance:.1f}s) — la dernière tentative "
                        "était tronquée, le script le plus proche de la cible est affiché à la place."
                    )
                raise FournisseurError(
                    "Anthropic (script)",
                    "génération du script",
                    "réponse tronquée après plusieurs tentatives, jamais affichée pour validation",
                )
            log_etape(
                f"Script tronqué par le modèle — nouvelle génération "
                f"({tentative + 1}/{MAX_REGENERATIONS_SCRIPT})..."
            )
            continue

        plans_precedents = plans
        duree_estimee = estimer_duree_secondes(plans, mots_par_seconde)
        ecart = abs(duree_estimee - duree)
        if meilleur_ecart is None or ecart < meilleur_ecart:
            meilleur_plans, meilleur_ecart = plans, ecart

        if ecart <= tolerance:
            return plans, None

        if tentative == MAX_REGENERATIONS_SCRIPT:
            avertissement = (
                f"durée estimée ~{estimer_duree_secondes(meilleur_plans, mots_par_seconde):.0f}s hors tolérance "
                f"(visée {duree:.0f}s ± {tolerance:.1f}s) malgré les tentatives de correction."
            )
            return meilleur_plans, avertissement

        log_etape(
            f"Durée estimée ~{duree_estimee:.0f}s hors tolérance "
            f"(visée {duree:.0f}s ± {tolerance:.1f}s) — nouvelle génération "
            f"({tentative + 1}/{MAX_REGENERATIONS_SCRIPT})..."
        )

    raise AssertionError("boucle de génération du script terminée sans résultat")  # jamais atteint


def _valider_script(
    plans,
    sujet: str,
    duree: float,
    avertissement: str | None = None,
    mots_par_seconde: float = config.MOTS_PAR_SECONDE,
    langue: str = config.LANGUE_PAR_DEFAUT,
):
    premier_tour = True
    while True:
        if premier_tour and avertissement:
            print(f"\n⚠ Avertissement : {avertissement}\n")
        premier_tour = False
        afficher_script(plans, mots_par_seconde)
        reponse = demander_validation()
        if reponse == "v":
            return plans
        if reponse == "a":
            return None
        plans = reecrire_script(sujet, plans, duree, langue)


def _obtenir_script_valide(sujet: str, duree: float, langue: str = config.LANGUE_PAR_DEFAUT):
    # Débit de la langue demandée (pas le débit générique français) dès le premier essai
    # et pour les régénérations silencieuses avant toute mesure de voix réelle.
    debit = config.mots_par_seconde(langue)
    plans, avertissement = _script_fiable(
        lambda: generer_script(sujet, duree, langue), sujet, duree, mots_par_seconde=debit, langue=langue
    )
    return _valider_script(plans, sujet, duree, avertissement, mots_par_seconde=debit, langue=langue)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if args.lister_voix:
        for voix in lister_voix(args.langue):
            print(f"{voix.nom} ({voix.genre})")
        return 0

    sujet = args.sujet.strip()
    if not sujet:
        print("Erreur — le sujet ne peut pas être vide.", file=sys.stderr)
        return 1

    duree_visee = args.duree
    if not (config.DUREE_MIN_SECONDES <= duree_visee <= config.DUREE_MAX_SECONDES):
        print(
            f"Erreur — la durée doit être comprise entre {config.DUREE_MIN_SECONDES} "
            f"et {config.DUREE_MAX_SECONDES} secondes.",
            file=sys.stderr,
        )
        return 1

    try:
        valider_coherence_langue_voix(args.langue, args.voix)
    except LangueVoixIncoherenteError as exc:
        print(f"Erreur — {exc}", file=sys.stderr)
        return 1

    try:
        plans = _obtenir_script_valide(sujet, duree_visee, args.langue)
        if plans is None:
            print("Production abandonnée, aucun fichier n'a été produit.")
            return 0

        dossier = workdir.create_workdir(sujet)
        sauvegarder_script(plans, dossier)

        log_etape("Génération de la voix off...")
        chemins_voix = generer_voix_pour_plans(plans, dossier, args.voix)
        duree_mesuree = sum(duree_audio(chemin) for chemin in chemins_voix.values())
        tolerance = config.tolerance_duree_secondes(duree_visee)

        if abs(duree_mesuree - duree_visee) > tolerance:
            # Débit réel de CE script avec CETTE voix (mots / secondes mesurées), utilisé
            # pour la correction, l'estimation affichée et le contrôle avant affichage
            # pendant le reste de cette production — plutôt que le débit générique
            # MOTS_PAR_SECONDE, qui peut sous- ou sur-estimer nettement une voix donnée.
            debit_mesure = nb_mots_total(plans) / duree_mesuree
            log_etape(
                f"Durée mesurée {duree_mesuree:.1f}s hors tolérance "
                f"(visée {duree_visee:.0f}s ± {tolerance:.1f}s) — correction du script..."
            )
            plans_corriges, avertissement = _script_fiable(
                lambda: corriger_script_pour_duree(sujet, plans, duree_visee, duree_mesuree, args.langue),
                sujet,
                duree_visee,
                mots_par_seconde=debit_mesure,
                langue=args.langue,
            )
            plans = _valider_script(
                plans_corriges, sujet, duree_visee, avertissement, mots_par_seconde=debit_mesure, langue=args.langue
            )
            if plans is None:
                print("Production abandonnée, aucun fichier n'a été produit.")
                return 0
            sauvegarder_script(plans, dossier)

            log_etape("Génération de la voix off (après correction)...")
            chemins_voix = generer_voix_pour_plans(plans, dossier, args.voix)
            duree_mesuree = sum(duree_audio(chemin) for chemin in chemins_voix.values())

            if abs(duree_mesuree - duree_visee) > tolerance:
                print(
                    f"Erreur — la durée reste hors tolérance après correction "
                    f"({duree_mesuree:.1f}s pour une cible de {duree_visee:.0f}s ± {tolerance:.1f}s). "
                    "Aucune vidéo n'a été produite.",
                    file=sys.stderr,
                )
                return 1

        log_etape("Génération des images...")
        chemins_images = generer_images_pour_plans(plans, dossier)

        log_etape("Validation des images...")
        if not valider_et_regenerer_images(plans, chemins_images):
            print(
                "Production arrêtée : au moins une image a été refusée. Aucune vidéo n'a été produite."
            )
            return 0

        log_etape("Sélection de la musique...")
        chemin_musique = choisir_musique()
        if chemin_musique is None:
            log_etape("Aucun morceau trouvé dans assets/music/ — la vidéo sera produite sans musique.")

        log_etape("Assemblage de la vidéo...")
        chemin_sortie = dossier / "video.mp4"
        assembler_video(plans, chemins_images, chemins_voix, chemin_musique, chemin_sortie)

        print(f"\nVidéo produite : {chemin_sortie}")
        return 0

    except FournisseurError as exc:
        log_erreur(exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
