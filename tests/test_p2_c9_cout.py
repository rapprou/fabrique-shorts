"""P2-C9 : pour une vidéo de 60 secondes (le cas le plus long), le coût total estimé
des fournisseurs reste inférieur ou égal à 0,20 €, worst case incluant une correction
de durée (script + voix régénérés une fois, images générées une seule fois : PLAN Phase 2).

Prix sourcés dans docs/fournisseurs.md (vérifiés dans la documentation officielle) :
- Script (Claude Haiku 5.5) : $0,10 / M tokens entrée, $0,50 / M tokens sortie.
- Voix (Google Cloud TTS Standard) : $4 / M caractères.
- Images (fal.ai Flux schnell) : $0,003 / mégapixel (une image ≤ 1 mégapixel ici).
"""

PRIX_SCRIPT_ENTREE_PAR_TOKEN = 0.10 / 1_000_000
PRIX_SCRIPT_SORTIE_PAR_TOKEN = 0.50 / 1_000_000
PRIX_VOIX_PAR_CARACTERE = 4 / 1_000_000
PRIX_IMAGE = 0.003

USD_VERS_EUR = 0.92

DUREE_SECONDES = 60
MOTS_PAR_SECONDE = 2.5
CARACTERES_PAR_MOT = 6  # estimation large pour du français
SECONDES_PAR_PLAN = 4
TOKENS_ENTREE_SCRIPT = 300  # prompt système + sujet, estimation large
TOKENS_SORTIE_SCRIPT = 400  # script découpé en plans, estimation large

NB_GENERATIONS_SCRIPT_ET_VOIX_PIRE_CAS = 2  # essai initial + correction (PLAN Phase 2)
NB_GENERATIONS_IMAGES = 1  # les images ne sont générées qu'une fois la durée dans la tolérance


def _cout_script_usd() -> float:
    par_generation = TOKENS_ENTREE_SCRIPT * PRIX_SCRIPT_ENTREE_PAR_TOKEN + TOKENS_SORTIE_SCRIPT * PRIX_SCRIPT_SORTIE_PAR_TOKEN
    return par_generation * NB_GENERATIONS_SCRIPT_ET_VOIX_PIRE_CAS


def _cout_voix_usd() -> float:
    nb_mots = DUREE_SECONDES * MOTS_PAR_SECONDE
    nb_caracteres = nb_mots * CARACTERES_PAR_MOT
    par_generation = nb_caracteres * PRIX_VOIX_PAR_CARACTERE
    return par_generation * NB_GENERATIONS_SCRIPT_ET_VOIX_PIRE_CAS


def _cout_images_usd() -> float:
    nb_plans = DUREE_SECONDES // SECONDES_PAR_PLAN
    return nb_plans * PRIX_IMAGE * NB_GENERATIONS_IMAGES


def test_cout_estime_dune_video_de_60_secondes_reste_sous_0_20_euros(capsys):
    cout_usd = _cout_script_usd() + _cout_voix_usd() + _cout_images_usd()
    cout_eur = cout_usd * USD_VERS_EUR

    print(
        f"\nCoût estimé (pire cas, 1 correction de durée) pour une vidéo de {DUREE_SECONDES}s : "
        f"{cout_eur:.4f} € (script+voix régénérés une fois, images une seule fois)"
    )

    assert cout_eur <= 0.20, f"coût estimé {cout_eur:.4f}€ dépasse le plafond de 0,20€"
