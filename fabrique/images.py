from pathlib import Path

import requests

from fabrique import config
from fabrique.logs import FournisseurError
from fabrique.script import Plan

API_URL = "https://fal.run/fal-ai/flux/schnell"


def _appeler_fal(prompt: str) -> bytes:
    if not config.FAL_KEY:
        raise FournisseurError("fal.ai (images)", "génération d'image", "FAL_KEY manquante")

    payload = {
        "prompt": prompt,
        "image_size": {"width": config.IMAGE_WIDTH, "height": config.IMAGE_HEIGHT},
        "num_images": 1,
    }
    headers = {"Authorization": f"Key {config.FAL_KEY}"}
    try:
        reponse = requests.post(API_URL, json=payload, headers=headers, timeout=60)
        reponse.raise_for_status()
        url_image = reponse.json()["images"][0]["url"]
        image_reponse = requests.get(url_image, timeout=60)
        image_reponse.raise_for_status()
    except Exception as exc:
        raise FournisseurError("fal.ai (images)", "génération d'image", str(exc)) from exc

    return image_reponse.content


def generer_image(plan_texte: str, chemin_sortie: Path) -> Path:
    prompt = f"Image verticale, style cohérent, illustrant : {plan_texte}"
    chemin_sortie.write_bytes(_appeler_fal(prompt))
    return chemin_sortie


def generer_images_pour_plans(plans: list[Plan], dossier: Path) -> dict[int, Path]:
    chemins: dict[int, Path] = {}
    for plan in plans:
        chemin = dossier / f"image_plan_{plan.numero}.png"
        generer_image(plan.texte, chemin)
        chemins[plan.numero] = chemin
    return chemins
