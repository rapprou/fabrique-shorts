import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from fabrique import config, couts, images, script, video, voice, workdir
from fabrique.images import generer_images_pour_plans, images_manquantes, valider_et_regenerer_images
from fabrique.logs import FournisseurError, log_erreur, log_etape
from fabrique.music import PisteIntrouvableError, PisteSansLicenceError, choisir_musique, verifier_licences_musique
from fabrique.script import (
    ScriptTronqueError,
    afficher_script,
    charger_script,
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
    parser.add_argument(
        "--nouveau",
        action="store_true",
        help="Force un nouveau dossier même si une production inachevée correspond au sujet.",
    )
    parser.add_argument(
        "--sans-sous-titres",
        action="store_true",
        help="Désactive les sous-titres : l'image occupe tout le cadre (PLAN Phase 9).",
    )
    parser.add_argument(
        "--position-sous-titre",
        choices=video.POSITIONS_SOUS_TITRE,
        default=video.POSITION_PAR_DEFAUT,
        help=f"Position du bandeau de sous-titres (défaut : {video.POSITION_PAR_DEFAUT}).",
    )
    parser.add_argument(
        "--style-sous-titre",
        choices=tuple(video.STYLES_SOUS_TITRE),
        default=video.STYLE_PAR_DEFAUT,
        help=f"Style du bandeau de sous-titres (défaut : {video.STYLE_PAR_DEFAUT} ; "
        "voir --lister-styles-sous-titre).",
    )
    parser.add_argument(
        "--lister-styles-sous-titre",
        action="store_true",
        help="Affiche les styles de sous-titres disponibles et quitte.",
    )
    parser.add_argument(
        "--sans-mouvement",
        action="store_true",
        help="Désactive le zoom lent (Ken Burns) sur les images : elles restent fixes (PLAN Phase 10).",
    )
    groupe_musique = parser.add_mutually_exclusive_group()
    groupe_musique.add_argument(
        "--musique", default=None, help="Nom (avec ou sans extension) d'une piste précise dans assets/music/."
    )
    groupe_musique.add_argument(
        "--sans-musique",
        action="store_true",
        help="Coupe la musique de fond, même si des pistes existent dans assets/music/.",
    )
    args = parser.parse_args(argv)
    if not args.lister_voix and not args.lister_styles_sous_titre and not args.sujet:
        parser.error("--sujet est requis (sauf avec --lister-voix ou --lister-styles-sous-titre).")
    if args.voix is None:
        args.voix = voix_par_defaut(args.langue)
    return args


def _cles_manquantes() -> list[str]:
    """Noms des réglages requis mais manquants, jamais leur valeur (PLAN Phase 6,
    P6-C2) — vérifié avant tout appel fournisseur. Dépend du fournisseur configuré pour
    chaque rôle (PLAN Phase 7) : seule la clé du fournisseur effectivement choisi est
    exigée, jamais celle d'un fournisseur non utilisé."""
    return [
        cle
        for cle in (
            script.cle_manquante_pour_fournisseur(),
            voice.cle_manquante_pour_fournisseur(),
            images.cle_manquante_pour_fournisseur(),
        )
        if cle
    ]


def _erreurs_fournisseurs() -> list[str]:
    """Message(s) clair(s) en français pour chaque rôle dont le fournisseur configuré
    (SCRIPT_PROVIDER / VOICE_PROVIDER / IMAGE_PROVIDER) n'est pas reconnu, ou — pour les
    images — n'a pas de mécanisme de sécurité équivalent reconnu (PLAN Phase 7). Vérifié
    avant tout appel, y compris avant --lister-voix."""
    return [
        erreur
        for erreur in (
            script.erreur_fournisseur_configure(),
            voice.erreur_fournisseur_configure(),
            images.erreur_fournisseur_configure(),
        )
        if erreur
    ]


def _erreur_musique(nom: str | None) -> str | None:
    """Vérifie qu'une piste demandée explicitement (--musique, PLAN Phase 10) existe
    avant tout appel payant — même esprit que _cles_manquantes/_erreurs_fournisseurs.
    nom=None (choix aléatoire ou --sans-musique) : rien à vérifier ici."""
    if nom is None:
        return None
    try:
        choisir_musique(nom=nom)
    except PisteIntrouvableError as exc:
        return str(exc)
    return None


_MOTIF_MOT = re.compile(r"[^\W\d_]+", re.UNICODE)


def _sujet_trop_vague(sujet: str) -> bool:
    """Heuristique locale simple (PLAN Phase 6, P6-C4), sans appel fournisseur : un sujet
    est jugé trop vague s'il contient moins de SUJET_MOTS_SIGNIFICATIFS_MIN mots (suites
    de lettres — chiffres et ponctuation seuls ne comptent pas comme des mots)."""
    return len(_MOTIF_MOT.findall(sujet)) < config.SUJET_MOTS_SIGNIFICATIFS_MIN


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
    accumulateur: list[tuple[int, int]] | None = None,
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
                sujet, plans_precedents, duree, mots_par_seconde, langue, accumulateur=accumulateur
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
    accumulateur: list[tuple[int, int]] | None = None,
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
        plans = reecrire_script(sujet, plans, duree, langue, accumulateur=accumulateur)


def _obtenir_script_valide(
    sujet: str, duree: float, langue: str = config.LANGUE_PAR_DEFAUT, accumulateur: list[tuple[int, int]] | None = None
):
    # Débit de la langue demandée (pas le débit générique français) dès le premier essai
    # et pour les régénérations silencieuses avant toute mesure de voix réelle.
    debit = config.mots_par_seconde(langue)
    plans, avertissement = _script_fiable(
        lambda: generer_script(sujet, duree, langue, accumulateur=accumulateur),
        sujet,
        duree,
        mots_par_seconde=debit,
        langue=langue,
        accumulateur=accumulateur,
    )
    return _valider_script(
        plans, sujet, duree, avertissement, mots_par_seconde=debit, langue=langue, accumulateur=accumulateur
    )


@dataclass
class DecisionDossier:
    """Résultat de la recherche d'une production existante pour ce sujet (PLAN Phase 5).
    action : "nouveau" (aucune production utilisable trouvée, ou terminée avec des
    réglages différents — jamais écrasée, une nouvelle est créée) ; "termine" (production
    déjà terminée avec les mêmes réglages, rien à faire) ; "reprise" (dossier inachevé à
    compléter, éventuellement après confirmation si des réglages diffèrent)."""

    action: str
    dossier: Path | None = None
    regenerer_script: bool = False
    regenerer_voix: bool = False
    champs_modifies: list[str] = field(default_factory=list)
    nb_candidats: int = 0


def _comparer_reglages(
    reglages: dict | None, duree_visee: float, langue: str, voix: str
) -> tuple[list[str], bool, bool]:
    """Compare les réglages mémorisés à ceux demandés. Retourne (champs_modifies,
    regenerer_script, regenerer_voix). Un dossier ancien sans reglages.json n'a rien à
    comparer : traité comme identique, sans jamais déclencher d'annonce ni de
    confirmation ("les anciens dossiers sans reglages.json restent reprenables, sans erreur")."""
    if reglages is None:
        return [], False, False

    champs_modifies: list[str] = []
    regenerer_script = False
    if reglages.get("duree_visee") != duree_visee:
        champs_modifies.append(f"durée ({reglages.get('duree_visee')}s → {duree_visee:.0f}s)")
        regenerer_script = True
    if reglages.get("langue") != langue:
        champs_modifies.append(f"langue ({reglages.get('langue')} → {langue})")
        regenerer_script = True
    if reglages.get("voix") != voix:
        champs_modifies.append(f"voix ({reglages.get('voix')} → {voix})")
    regenerer_voix = regenerer_script or reglages.get("voix") != voix

    return champs_modifies, regenerer_script, regenerer_voix


def _decider_dossier(sujet: str, duree_visee: float, langue: str, voix: str, nouveau: bool) -> DecisionDossier:
    if nouveau:
        return DecisionDossier(action="nouveau")

    candidats = workdir.trouver_dossiers_pour_sujet(sujet)
    if not candidats:
        return DecisionDossier(action="nouveau")

    plus_recent = candidats[0]
    reglages = workdir.charger_reglages(plus_recent)
    champs_modifies, regenerer_script, regenerer_voix = _comparer_reglages(reglages, duree_visee, langue, voix)
    identiques = not champs_modifies
    # Seuls les dossiers récents sont comptés dans le message (PLAN Phase 8, P8-C4) — le
    # choix du dossier repris reste toujours le plus récent, quel que soit son âge.
    nb_candidats_recents = len(workdir.candidats_recents(candidats, config.FENETRE_DOSSIERS_INACHEVES_JOURS))

    if (plus_recent / workdir.VIDEO_FILENAME).exists():
        if identiques:
            return DecisionDossier(action="termine", dossier=plus_recent)
        # Une vidéo déjà terminée n'est jamais écrasée, même avec des réglages différents :
        # une nouvelle production complète est créée à côté, jamais à la place. C'est
        # quand même un nouvel appel payant déclenché par un changement de réglage :
        # annonce + confirmation s'appliquent ici aussi (main() les déclenche quand
        # action="nouveau" ET champs_modifies est non vide).
        return DecisionDossier(
            action="nouveau", dossier=plus_recent, champs_modifies=champs_modifies, nb_candidats=nb_candidats_recents
        )

    return DecisionDossier(
        action="reprise",
        dossier=plus_recent,
        regenerer_script=regenerer_script,
        regenerer_voix=regenerer_voix,
        champs_modifies=champs_modifies,
        nb_candidats=nb_candidats_recents,
    )


def _poursuivre_production(
    sujet: str,
    plans,
    dossier: Path,
    duree_visee: float,
    langue: str,
    voix: str,
    forcer_voix: bool,
    forcer_images: bool,
    sous_titres_actifs: bool = True,
    position_sous_titre: str = video.POSITION_PAR_DEFAUT,
    style_sous_titre: str = video.STYLE_PAR_DEFAUT,
    mouvement_actif: bool = True,
    musique_nom: str | None = None,
    sans_musique: bool = False,
) -> int:
    log_etape("Génération de la voix off...")
    chemins_voix = generer_voix_pour_plans(plans, dossier, voix, forcer=forcer_voix)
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
        couts_script: list[tuple[int, int]] = []
        plans_corriges, avertissement = _script_fiable(
            lambda: corriger_script_pour_duree(
                sujet, plans, duree_visee, duree_mesuree, langue, accumulateur=couts_script
            ),
            sujet,
            duree_visee,
            mots_par_seconde=debit_mesure,
            langue=langue,
            accumulateur=couts_script,
        )
        plans = _valider_script(
            plans_corriges,
            sujet,
            duree_visee,
            avertissement,
            mots_par_seconde=debit_mesure,
            langue=langue,
            accumulateur=couts_script,
        )
        couts.deverser_script(dossier, couts_script)  # le dossier existe déjà : coût persisté quelle que soit l'issue
        if plans is None:
            print("Production abandonnée, aucun fichier n'a été produit.")
            return 0
        sauvegarder_script(plans, dossier)
        forcer_images = True  # le script a changé (correction de durée) : les anciennes images sont invalides

        log_etape("Génération de la voix off (après correction)...")
        chemins_voix = generer_voix_pour_plans(plans, dossier, voix, forcer=True)
        duree_mesuree = sum(duree_audio(chemin) for chemin in chemins_voix.values())

        if abs(duree_mesuree - duree_visee) > tolerance:
            print(
                f"Erreur — la durée reste hors tolérance après correction "
                f"({duree_mesuree:.1f}s pour une cible de {duree_visee:.0f}s ± {tolerance:.1f}s). "
                "Aucune vidéo n'a été produite.",
                file=sys.stderr,
            )
            return 1

    # Annonce du coût estimé avant les images (PLAN Phase 6) : informative, jamais
    # bloquante, sauf si le total estimé dépasse largement le budget (seuil configurable).
    a_generer = images_manquantes(plans, dossier, forcer=forcer_images)
    cout_jusquici = couts.cout_total_eur(dossier)
    cout_images_estime = (
        len(a_generer) * config.megapixels_image() * config.PRIX_IMAGE_USD_PAR_MEGAPIXEL * config.TAUX_USD_VERS_EUR
    )
    cout_total_estime = cout_jusquici + cout_images_estime
    seuil_blocage = config.BUDGET_EUR_PAR_VIDEO * config.MULTIPLICATEUR_ALERTE_BUDGET
    print(
        f"\nCoût estimé jusqu'ici : {cout_jusquici:.3f} €. {len(a_generer)} image(s) à générer, "
        f"coût estimé : {cout_images_estime:.3f} €. Total estimé après les images : "
        f"{cout_total_estime:.3f} € (estimation).\n"
    )
    if cout_total_estime > seuil_blocage:
        reponse = input(
            f"Avertissement : ce total estimé dépasse largement le budget de "
            f"{config.BUDGET_EUR_PAR_VIDEO:.2f} €/vidéo (seuil de blocage : {seuil_blocage:.2f} €). "
            "Continuer quand même ? (o/n) "
        ).strip().lower()
        if reponse != "o":
            print("Production arrêtée avant la génération des images, aucun appel supplémentaire n'a été effectué.")
            return 0
    elif cout_total_estime > config.BUDGET_EUR_PAR_VIDEO:
        print(f"Avertissement : le coût estimé dépasse le budget de {config.BUDGET_EUR_PAR_VIDEO:.2f} €/vidéo.\n")

    log_etape("Génération des images...")
    chemins_images = generer_images_pour_plans(plans, dossier, forcer=forcer_images)

    log_etape("Validation des images...")
    if not valider_et_regenerer_images(plans, chemins_images):
        print("Production arrêtée : au moins une image a été refusée. Aucune vidéo n'a été produite.")
        return 0

    log_etape("Sélection de la musique...")
    if sans_musique:
        chemin_musique = None
    else:
        chemin_musique = choisir_musique(nom=musique_nom)
        if chemin_musique is None:
            log_etape("Aucun morceau trouvé dans assets/music/ — la vidéo sera produite sans musique.")

    log_etape("Assemblage de la vidéo...")
    chemin_sortie = dossier / workdir.VIDEO_FILENAME
    assembler_video(
        plans,
        chemins_images,
        chemins_voix,
        chemin_musique,
        chemin_sortie,
        sous_titres_actifs=sous_titres_actifs,
        position_sous_titre=position_sous_titre,
        style=style_sous_titre,
        mouvement_actif=mouvement_actif,
    )

    cout_final = couts.cout_total_eur(dossier)
    print(f"\nVidéo produite : {chemin_sortie}")
    print(f"Coût estimé de cette production : {cout_final:.3f} € (estimation, tarifs vérifiés dans docs/fournisseurs.md).")
    if config.IMAGE_PROVIDER == "openai":
        # PLAN Phase 9 (P9-C8) : rappel ciblé, seulement quand les images peuvent être
        # réalistes (OpenAI) — pas pour fal.ai (illustration plate, jamais réaliste).
        print(
            "Pense à cocher « contenu généré par IA » dans YouTube Studio avant de "
            "publier (images réalistes, fournisseur OpenAI)."
        )
    if chemin_musique is not None:
        # PLAN Phase 10 : rappel à chaque vidéo utilisant une musique de fond, même si
        # sa licence est déjà référencée dans assets/music/LICENCES.md (ce rappel porte
        # sur la vérification avant publication, pas sur la présence de la ligne).
        print("Pense à vérifier la licence de la musique utilisée avant publication.")
    if cout_final > config.BUDGET_EUR_PAR_VIDEO:
        print(f"Avertissement : ce coût estimé dépasse le budget de {config.BUDGET_EUR_PAR_VIDEO:.2f} €/vidéo.")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    erreurs_fournisseurs = _erreurs_fournisseurs()
    if erreurs_fournisseurs:
        print(f"Erreur — réglage(s) de fournisseur invalide(s) : {' ; '.join(erreurs_fournisseurs)}.", file=sys.stderr)
        return 1

    if args.lister_voix:
        for voix in lister_voix(args.langue):
            print(f"{voix.nom} ({voix.genre})")
        return 0

    if args.lister_styles_sous_titre:
        for nom, style in video.STYLES_SOUS_TITRE.items():
            print(f"{nom} (taille {style.taille_police}px, bandeau {style.couleur_bandeau})")
        return 0

    cles_manquantes = _cles_manquantes()
    if cles_manquantes:
        print(
            f"Erreur — réglage(s) manquant(s) : {', '.join(cles_manquantes)}. "
            "Renseigne-les dans .env avant de lancer une production.",
            file=sys.stderr,
        )
        return 1

    sujet = args.sujet.strip()
    if not sujet:
        print("Erreur — le sujet ne peut pas être vide.", file=sys.stderr)
        return 1

    if _sujet_trop_vague(sujet):
        print(
            "Erreur — le sujet est trop vague pour générer un script pertinent "
            f"(moins de {config.SUJET_MOTS_SIGNIFICATIFS_MIN} mots significatifs). "
            "Précise-le avec quelques mots clés supplémentaires (thème, angle ou public visé).",
            file=sys.stderr,
        )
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

    if not args.sans_musique:
        erreur_musique = _erreur_musique(args.musique)
        if erreur_musique:
            print(f"Erreur — {erreur_musique}", file=sys.stderr)
            return 1
        try:
            verifier_licences_musique()
        except PisteSansLicenceError as exc:
            print(f"Erreur — {exc}", file=sys.stderr)
            return 1

    try:
        decision = _decider_dossier(sujet, duree_visee, args.langue, args.voix, args.nouveau)

        if decision.action == "termine":
            print(f"Production déjà terminée pour ce sujet : {decision.dossier / workdir.VIDEO_FILENAME}")
            return 0

        if decision.action == "reprise":
            if workdir.est_verrouille(decision.dossier):
                print(
                    f"Erreur — le dossier {decision.dossier} est déjà utilisé par un autre lancement en cours. "
                    "Réessaie plus tard, ou utilise --nouveau pour démarrer une nouvelle production.",
                    file=sys.stderr,
                )
                return 1

            if decision.nb_candidats > 1:
                log_etape(
                    f"{decision.nb_candidats} dossiers inachevés trouvés pour ce sujet — "
                    f"reprise du plus récent : {decision.dossier}"
                )
            else:
                log_etape(f"Reprise du dossier inachevé : {decision.dossier}")

            if decision.champs_modifies:
                quoi = "le script, la voix et les images" if decision.regenerer_script else "la voix"
                print(
                    f"\nRéglages différents du dossier existant ({', '.join(decision.champs_modifies)}) : "
                    f"{quoi} seront régénérés, avant tout nouvel appel payant.\n"
                )
                reponse = input("Continuer et régénérer ? (o/n) ").strip().lower()
                if reponse != "o":
                    print("Production abandonnée, aucun fichier n'a été modifié.")
                    return 0

            with workdir.verrouiller(decision.dossier):
                dossier = decision.dossier
                if decision.regenerer_script:
                    couts_script: list[tuple[int, int]] = []
                    plans = _obtenir_script_valide(sujet, duree_visee, args.langue, accumulateur=couts_script)
                    couts.deverser_script(dossier, couts_script)  # dossier déjà existant : coût persisté quelle que soit l'issue
                    if plans is None:
                        print("Production abandonnée, aucun fichier n'a été modifié.")
                        return 0
                    sauvegarder_script(plans, dossier)
                else:
                    plans = charger_script(dossier)
                workdir.sauvegarder_reglages(dossier, sujet, duree_visee, args.langue, args.voix)
                return _poursuivre_production(
                    sujet,
                    plans,
                    dossier,
                    duree_visee,
                    args.langue,
                    args.voix,
                    forcer_voix=decision.regenerer_voix,
                    forcer_images=decision.regenerer_script,
                    sous_titres_actifs=not args.sans_sous_titres,
                    position_sous_titre=args.position_sous_titre,
                    style_sous_titre=args.style_sous_titre,
                    mouvement_actif=not args.sans_mouvement,
                    musique_nom=args.musique,
                    sans_musique=args.sans_musique,
                )

        # decision.action == "nouveau" : soit rien ne correspond à ce sujet, soit
        # --nouveau a été demandé explicitement (déjà sans confirmation, filtré en tête
        # de _decider_dossier), soit une vidéo déjà terminée existe avec des réglages
        # différents (champs_modifies non vide) — ce dernier cas reste un nouvel appel
        # payant déclenché par un changement de réglage : même annonce + confirmation
        # que pour une reprise, avant tout appel fournisseur.
        if decision.champs_modifies:
            print(
                f"\nUne production terminée existe déjà avec d'autres réglages "
                f"({', '.join(decision.champs_modifies)}) : {decision.dossier / workdir.VIDEO_FILENAME}\n"
                "Une NOUVELLE production complète sera créée à côté (script, voix, images : "
                "appels payants). La vidéo existante reste intacte.\n"
            )
            reponse = input("Continuer ? (o/n) ").strip().lower()
            if reponse != "o":
                print("Production abandonnée, aucun fichier n'a été créé.")
                return 0

        couts_script: list[tuple[int, int]] = []
        plans = _obtenir_script_valide(sujet, duree_visee, args.langue, accumulateur=couts_script)
        if plans is None:
            # Aucun dossier n'a jamais existé pour cet essai (PLAN Phase 1, P1-C3) : les
            # appels éventuellement déjà faits ne peuvent pas être persistés quelque part.
            print("Production abandonnée, aucun fichier n'a été produit.")
            return 0

        dossier = workdir.create_workdir(sujet)
        with workdir.verrouiller(dossier):
            couts.deverser_script(dossier, couts_script)
            sauvegarder_script(plans, dossier)
            workdir.sauvegarder_reglages(dossier, sujet, duree_visee, args.langue, args.voix)
            return _poursuivre_production(
                sujet,
                plans,
                dossier,
                duree_visee,
                args.langue,
                args.voix,
                forcer_voix=False,
                forcer_images=False,
                sous_titres_actifs=not args.sans_sous_titres,
                position_sous_titre=args.position_sous_titre,
                style_sous_titre=args.style_sous_titre,
                mouvement_actif=not args.sans_mouvement,
                musique_nom=args.musique,
                sans_musique=args.sans_musique,
            )

    except FournisseurError as exc:
        log_erreur(exc)
        return 1
    except workdir.DossierVerrouilleError as exc:
        print(f"Erreur — {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
