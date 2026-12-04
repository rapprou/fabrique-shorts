import shutil
import subprocess
from pathlib import Path

import requests

from fabrique import config
from fabrique.logs import FournisseurError
from fabrique.script import Plan

API_URL = "https://fal.run/fal-ai/flux/schnell"

# Gabarit imposé par le code, formulation uniquement positive (ne jamais nommer ce qui
# est interdit — un gabarit négatif attire paradoxalement le modèle vers ce qu'il évoque).
# Par défaut : aucun personnage. Le thème du plan vient du champ "visuel" du script, une
# description d'objets concrets déjà sans narration ni personnage — jamais le texte parlé.
GABARIT_PROMPT_IMAGE = (
    "Illustration professionnelle de type infographie d'entreprise. "
    "Composition d'objets concrets, d'écrans, de bureau ou d'icônes, sans aucun personnage. "
    "Style sobre, moderne et épuré. Sujet : {sujet}"
)


def _appeler_fal(prompt: str) -> bytes:
    if not config.FAL_KEY:
        raise FournisseurError("fal.ai (images)", "génération d'image", "FAL_KEY manquante")

    payload = {
        "prompt": prompt,
        "image_size": {"width": config.IMAGE_WIDTH, "height": config.IMAGE_HEIGHT},
        "num_images": 1,
        # Forcé explicitement, jamais laissé à une valeur par défaut implicite.
        "enable_safety_checker": True,
    }
    headers = {"Authorization": f"Key {config.FAL_KEY}"}
    try:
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
    except FournisseurError:
        raise
    except Exception as exc:
        raise FournisseurError("fal.ai (images)", "génération d'image", str(exc)) from exc

    return image_reponse.content


def generer_image(sujet_visuel: str, chemin_sortie: Path) -> Path:
    prompt = GABARIT_PROMPT_IMAGE.format(sujet=sujet_visuel)
    chemin_sortie.write_bytes(_appeler_fal(prompt))
    return chemin_sortie


def generer_images_pour_plans(plans: list[Plan], dossier: Path) -> dict[int, Path]:
    chemins: dict[int, Path] = {}
    for plan in plans:
        chemin = dossier / f"image_plan_{plan.numero}.png"
        generer_image(plan.visuel, chemin)
        chemins[plan.numero] = chemin
    return chemins


def demander_validation_images(chemins_images: dict[int, Path]) -> bool:
    """Montre chaque image à l'utilisateur et exige une réponse "accepter" explicite.
    Toute autre réponse (y compris vide) vaut refus — défaut sûr, jamais d'assemblage
    sans acceptation explicite de chaque image."""
    ouverture_disponible = shutil.which("open") is not None
    refusees: list[int] = []

    for numero in sorted(chemins_images):
        chemin = chemins_images[numero]
        print(f"\nImage du plan {numero} : {chemin}")
        if ouverture_disponible:
            subprocess.run(["open", str(chemin)], check=False)
        else:
            print("(ouverture automatique indisponible — ouvre le fichier manuellement)")
        reponse = input(f'Taper "accepter" pour valider l\'image du plan {numero}, autre chose pour refuser : ')
        if reponse.strip().lower() != "accepter":
            refusees.append(numero)

    if refusees:
        print(f"\nImage(s) refusée(s) : plan(s) {', '.join(str(n) for n in refusees)}.")
        return False
    return True
