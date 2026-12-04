# Vérification : Fabrique à shorts

> Type : CLI / script d'automatisation · Source des parcours : `docs/PLAN.md`

## Lancer l'app

- Commande : `.venv/bin/python -m fabrique.cli --sujet "<sujet>"`
- Pas de port ni d'URL (outil en ligne de commande).
- Nécessite un `.env` rempli (`ANTHROPIC_API_KEY`, `GOOGLE_TTS_API_KEY`, `FAL_KEY`) pour un run réel avec appels fournisseurs ; les tests persistants mockent systématiquement ces trois fournisseurs (aucun coût, aucune clé requise pour les tests).
- Pour vérifier l'assemblage vidéo sans appel fournisseur : réutiliser un dossier existant dans `output/` (images, voix, `script.json` déjà présents) et rappeler `fabrique.video.assembler_video` directement.

## Contrôles rapides

- Commande : `.venv/bin/pytest tests/ -q`
- Pas de lint ni de vérification de types configurés pour l'instant (à ajouter si le projet grossit — non bloquant pour la Phase 1).

## Couverture des parcours

| Critère | Scénario (résumé) | Test |
|---|---|---|
| P1-C1 | Script affiché, découpé en plans, avant tout appel voix/image | `tests/test_p1_c1_c2_validation_script.py::test_p1_c1_script_affiche_avant_toute_generation_voix_ou_image` |
| P1-C2 | « réécrire » → nouveau script, aucun appel voix/image avant validation finale | `tests/test_p1_c1_c2_validation_script.py::test_p1_c2_reecrire_ne_genere_ni_voix_ni_image_avant_validation_finale` |
| P1-C3 | « abandonner » → aucune vidéo, aucun appel voix/image | `tests/test_pipeline.py::test_abandonner_le_script_ne_produit_aucune_video` |
| P1-C4 | Validation → vidéo produite | `tests/test_pipeline.py::test_valider_le_script_produit_une_video_et_affiche_le_chemin` |
| P1-C5 | Vidéo 9:16 avec sous-titres incrustés sur toute la durée | `tests/test_video.py::test_assembler_video_produit_un_mp4_vertical_avec_sous_titres` + `tests/test_sous_titres.py` (6 cas 1-6 lignes) |
| P1-C6 | Voix off audible correspondant au texte | `tests/test_voice.py` (génération + durée) + inspection de `output/.../voix_plan_*.mp3` |
| P1-C7 | Morceau déposé → musique en fond | `tests/test_video.py::test_assembler_video_avec_musique_garde_une_piste_audio` |
| P1-C8 | Aucun morceau → vidéo produite sans musique | `tests/test_music.py::test_sans_morceau_retourne_none` + réassemblage réel (`video_v3.mp4`, `assets/music/` vide) |
| P1-C9 | Chemin du fichier affiché à la fin | `tests/test_pipeline.py::test_valider_le_script_produit_une_video_et_affiche_le_chemin` |
| P1-C10 | Deux sujets différents → deux dossiers distincts | `tests/test_pipeline.py::test_deux_productions_du_meme_sujet_ne_s_ecrasent_pas` (cas même sujet, plus strict) + `tests/test_workdir.py` |
| P1-C11 | Document fournisseurs : prix, droits, URL, date | `tests/test_providers_doc.py` |

Couverture : 11/11 parcours (Phase 1).

## Parcours

Voir `docs/PLAN.md`.

## Checklist déclenchée par le diff

Aucun item pour l'instant.

## Tests retirés

Aucun.
