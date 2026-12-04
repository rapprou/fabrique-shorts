import argparse
import sys

from fabrique import workdir
from fabrique.images import generer_images_pour_plans
from fabrique.logs import FournisseurError, log_erreur, log_etape
from fabrique.music import choisir_musique
from fabrique.script import afficher_script, demander_validation, generer_script, reecrire_script, sauvegarder_script
from fabrique.video import assembler_video
from fabrique.voice import generer_voix_pour_plans


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fabrique à shorts — produit une vidéo depuis un sujet.")
    parser.add_argument("--sujet", required=True, help="Sujet de la vidéo, en une phrase.")
    return parser.parse_args(argv)


def _obtenir_script_valide(sujet: str):
    plans = generer_script(sujet)
    while True:
        afficher_script(plans)
        reponse = demander_validation()
        if reponse == "v":
            return plans
        if reponse == "a":
            return None
        plans = reecrire_script(sujet, plans)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    sujet = args.sujet.strip()
    if not sujet:
        print("Erreur — le sujet ne peut pas être vide.", file=sys.stderr)
        return 1

    try:
        plans = _obtenir_script_valide(sujet)
        if plans is None:
            print("Production abandonnée, aucun fichier n'a été produit.")
            return 0

        dossier = workdir.create_workdir(sujet)
        sauvegarder_script(plans, dossier)

        log_etape("Génération de la voix off...")
        chemins_voix = generer_voix_pour_plans(plans, dossier)

        log_etape("Génération des images...")
        chemins_images = generer_images_pour_plans(plans, dossier)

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
