import argparse
import sys

from fabrique import config, workdir
from fabrique.images import generer_images_pour_plans, valider_et_regenerer_images
from fabrique.logs import FournisseurError, log_erreur, log_etape
from fabrique.music import choisir_musique
from fabrique.script import (
    afficher_script,
    corriger_script_pour_duree,
    demander_validation,
    generer_script,
    nb_mots_total,
    reecrire_script,
    sauvegarder_script,
)
from fabrique.video import assembler_video
from fabrique.voice import VOIX_PAR_DEFAUT, duree_audio, generer_voix_pour_plans, lister_voix


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fabrique à shorts — produit une vidéo depuis un sujet.")
    parser.add_argument("--sujet", help="Sujet de la vidéo, en une phrase.")
    parser.add_argument(
        "--duree",
        type=float,
        default=config.DUREE_VISEE_SECONDES,
        help=f"Durée visée en secondes (entre {config.DUREE_MIN_SECONDES} et {config.DUREE_MAX_SECONDES}).",
    )
    parser.add_argument("--voix", default=VOIX_PAR_DEFAUT, help="Nom de la voix à utiliser.")
    parser.add_argument(
        "--lister-voix", action="store_true", help="Affiche la liste des voix disponibles et quitte."
    )
    args = parser.parse_args(argv)
    if not args.lister_voix and not args.sujet:
        parser.error("--sujet est requis (sauf avec --lister-voix).")
    return args


# Au-delà de ce multiple du budget de mots, le script est considéré "nettement" trop
# long et redemandé silencieusement, sans être montré ni générer de voix.
SEUIL_DEPASSEMENT_MOTS = 1.5
MAX_REGENERATIONS_SILENCIEUSES = 2


def _regenerer_si_trop_long(plans, sujet: str, duree: float):
    budget = config.budget_mots(duree)
    essais = 0
    while nb_mots_total(plans) > budget * SEUIL_DEPASSEMENT_MOTS and essais < MAX_REGENERATIONS_SILENCIEUSES:
        log_etape(
            f"Script trop long ({nb_mots_total(plans)} mots pour un budget de {budget}) "
            "— nouvelle génération avant affichage..."
        )
        plans = generer_script(sujet, duree)
        essais += 1
    return plans


def _valider_script(plans, sujet: str, duree: float):
    while True:
        plans = _regenerer_si_trop_long(plans, sujet, duree)
        afficher_script(plans)
        reponse = demander_validation()
        if reponse == "v":
            return plans
        if reponse == "a":
            return None
        plans = reecrire_script(sujet, plans, duree)


def _obtenir_script_valide(sujet: str, duree: float):
    plans = generer_script(sujet, duree)
    return _valider_script(plans, sujet, duree)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if args.lister_voix:
        for voix in lister_voix():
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
        plans = _obtenir_script_valide(sujet, duree_visee)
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
            log_etape(
                f"Durée mesurée {duree_mesuree:.1f}s hors tolérance "
                f"(visée {duree_visee:.0f}s ± {tolerance:.1f}s) — correction du script..."
            )
            plans_corriges = corriger_script_pour_duree(sujet, plans, duree_visee, duree_mesuree)
            plans = _valider_script(plans_corriges, sujet, duree_visee)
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
