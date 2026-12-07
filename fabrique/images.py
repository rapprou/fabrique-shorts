import shutil
import subprocess
from pathlib import Path

import requests

from fabrique import config, couts, erreurs
from fabrique.logs import FournisseurError
from fabrique.script import Plan

API_URL = "https://fal.run/fal-ai/flux/schnell"

# Gabarit imposé par le code, formulation uniquement positive (ne jamais nommer ce qui
# est indésirable — un gabarit négatif attire paradoxalement le modèle vers ce qu'il évoque,
# et le fait même d'évoquer "texte" ou "visage" augmente le risque d'en obtenir).
# Le thème du plan vient du champ "visuel" du script, déjà composé de formes et pictogrammes
# abstraits — jamais le texte parlé (narration), jamais un mot ou un visage à faire figurer.
# N'évoque plus "écran"/"document" (défaut réel constaté : ces objets, dont l'essence même
# porte du texte, produisaient du texte déformé ou des logos) — uniquement des primitives
# géométriques sans référent concret porteur de texte.
GABARIT_PROMPT_IMAGE = (
    "Illustration professionnelle de type infographie d'entreprise. "
    "Composition de formes géométriques simples, de barres et blocs de couleur unis, de "
    "flèches et de pictogrammes abstraits. "
    "Style sobre, moderne et épuré. Sujet : {sujet}"
)
MAX_REGENERATIONS_IMAGE = 2


def _appeler_fal(prompt: str) -> bytes:
    if not config.FAL_KEY:
        raise FournisseurError("fal.ai (images)", "génération d'image", "FAL_KEY manquante", categorie="cle_invalide")

    payload = {
        "prompt": prompt,
        "image_size": {"width": config.IMAGE_WIDTH, "height": config.IMAGE_HEIGHT},
        "num_images": 1,
        # Forcé explicitement, jamais laissé à une valeur par défaut implicite.
        "enable_safety_checker": True,
        "num_inference_steps": config.IMAGE_NUM_INFERENCE_STEPS,
    }
    headers = {"Authorization": f"Key {config.FAL_KEY}"}

    def appel():
        reponse = requests.post(API_URL, json=payload, headers=headers, timeout=60)
        reponse.raise_for_status()
        donnees = reponse.json()

        if any(donnees.get("has_nsfw_concepts", [])):
            raise FournisseurError(
                "fal.ai (images)",
                "génération d'image",
                "image signalée par le filtre de sécurité fal.ai, jamais utilisée",
            )

        url_image = donnees["images"][0]["url"]
        image_reponse = requests.get(url_image, timeout=60)
        image_reponse.raise_for_status()
        return image_reponse

    image_reponse = erreurs.appeler_avec_tentatives(appel, "fal.ai (images)", "génération d'image")
    return image_reponse.content


def generer_image(sujet_visuel: str, chemin_sortie: Path) -> Path:
    prompt = GABARIT_PROMPT_IMAGE.format(sujet=sujet_visuel)
    chemin_sortie.write_bytes(_appeler_fal(prompt))
    couts.enregistrer_images(chemin_sortie.parent, config.megapixels_image())
    return chemin_sortie


def chemin_image(dossier: Path, numero: int) -> Path:
    return dossier / f"image_plan_{numero}.png"


def images_manquantes(plans: list[Plan], dossier: Path, forcer: bool = False) -> list[Plan]:
    """Plans dont l'image sera réellement générée (donc facturée) si on lance la
    production maintenant — utilisé pour annoncer le coût estimé avant l'appel (PLAN
    Phase 6) sans dupliquer la logique de saut des fichiers déjà présents."""
    return [plan for plan in plans if forcer or not chemin_image(dossier, plan.numero).exists()]


def generer_images_pour_plans(plans: list[Plan], dossier: Path, forcer: bool = False) -> dict[int, Path]:
    """forcer=False (par défaut) : un fichier image déjà présent n'est jamais régénéré —
    y compris remplacé à la main par l'utilisateur (PLAN Phase 5, reprise d'une
    production inachevée). forcer=True régénère tout, utilisé quand un réglage affectant
    le script (donc les visuels) a changé."""
    chemins: dict[int, Path] = {}
    for plan in plans:
        chemin = chemin_image(dossier, plan.numero)
        if forcer or not chemin.exists():
            generer_image(plan.visuel, chemin)
        chemins[plan.numero] = chemin
    return chemins


def _montrer_et_demander(numero: int, chemin: Path, ouverture_disponible: bool) -> str:
    print(f"\nImage du plan {numero} : {chemin}")
    if ouverture_disponible:
        subprocess.run(["open", str(chemin)], check=False)
    else:
        print("(ouverture automatique indisponible — ouvre le fichier manuellement)")
    reponse = input(
        f'Taper "accepter" pour valider l\'image du plan {numero}, '
        '"tout accepter" pour valider celle-ci et toutes les suivantes sans redemander, '
        "autre chose pour refuser : "
    )
    return reponse.strip().lower()


def valider_et_regenerer_images(plans: list[Plan], chemins_images: dict[int, Path]) -> bool:
    """Montre chaque image et exige une réponse "accepter" explicite (toute autre réponse,
    y compris vide, vaut refus) — "tout accepter" valide l'image courante et toutes les
    suivantes sans redemander (PLAN Phase 5). Une image refusée est régénérée — même
    filtre de sécurité, même validation — au plus MAX_REGENERATIONS_IMAGE fois pour ce
    plan avant d'abandonner toute la production."""
    plans_par_numero = {plan.numero: plan for plan in plans}
    ouverture_disponible = shutil.which("open") is not None
    tout_accepter = False

    for numero in sorted(chemins_images):
        essais = 0
        while True:
            if tout_accepter:
                accepte = True
            else:
                reponse = _montrer_et_demander(numero, chemins_images[numero], ouverture_disponible)
                if reponse == "tout accepter":
                    tout_accepter = True
                accepte = reponse in ("accepter", "tout accepter")
            if accepte:
                break
            if essais >= MAX_REGENERATIONS_IMAGE:
                print(
                    f"\nImage du plan {numero} refusée après {essais} régénération(s). "
                    "Production arrêtée."
                )
                return False
            essais += 1
            print(f"Image du plan {numero} refusée — nouvelle génération ({essais}/{MAX_REGENERATIONS_IMAGE})...")
            generer_image(plans_par_numero[numero].visuel, chemins_images[numero])

    return True
