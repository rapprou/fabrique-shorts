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

| P2-C1 | Liste des voix disponibles, courte et lisible | `tests/test_cli.py::test_lister_voix_affiche_la_liste_et_ne_requiert_pas_de_sujet` + `tests/test_voice.py::test_lister_voix_retourne_une_liste_courte_et_non_vide` |
| P2-C2 | Voix demandée transmise à la génération, audible dans la vidéo | `tests/test_p2_c2_choix_voix_cli.py::test_voix_demandee_est_transmise_a_la_generation_de_voix` |
| P2-C3 | 60 s demandées → vidéo entre 54 et 66 s | `tests/test_p2_c4_budget_mots.py::test_duree_estimee_hors_tolerance_est_ajustee_a_partir_du_script_precedent[60]` + confirmé en réel (voir ci-dessous) |
| P2-C4 | 15 s demandées → vidéo entre 10 et 20 s | `tests/test_p2_c4_budget_mots.py::test_duree_estimee_hors_tolerance_est_ajustee_a_partir_du_script_precedent[15]` |
| P2-C5 | Durée par défaut (30 s) → vidéo entre 25 et 35 s | `tests/test_p2_c4_budget_mots.py::test_duree_estimee_hors_tolerance_est_ajustee_a_partir_du_script_precedent[30]` |
| P2-C6 | Estimation de durée affichée avec le script, avant validation | `tests/test_script.py::test_afficher_script_montre_la_duree_estimee` (`afficher_script` est toujours appelé avant `demander_validation` dans `_valider_script`) |
| P2-C7 | Durée initiale hors tolérance → script corrigé revalidé avant toute nouvelle voix, aucune image entre-temps | `tests/test_p2_c7_c8_correction_duree.py::test_duree_hors_tolerance_regenere_le_script_et_revalide_avant_la_voix` |
| P2-C8 | Durée toujours hors tolérance après correction → erreur claire, aucune image ni vidéo | `tests/test_p2_c7_c8_correction_duree.py::test_duree_toujours_hors_tolerance_apres_correction_arrete_sans_image_ni_video` |
| P2-C9 | Coût estimé d'une vidéo de 60 s (pire cas, 1 correction) ≤ 0,20 € | `tests/test_p2_c9_cout.py::test_cout_estime_dune_video_de_60_secondes_reste_sous_0_20_euros` |

Couverture : 20/20 parcours (Phase 1 + Phase 2).

### Invariants de sécurité des images (Phase 1, vérifiés avec la Phase 2)

| Invariant | Test |
|---|---|
| Filtre de sécurité fal.ai forcé explicitement (`enable_safety_checker: True`) | `tests/test_images.py::test_enable_safety_checker_envoye_explicitement` |
| Image signalée (`has_nsfw_concepts`) → jamais écrite sur disque, échec explicite | `tests/test_images.py::test_image_signalee_nsfw_leve_fournisseur_error_et_rien_nest_ecrit` |
| Prompt image : uniquement le champ visuel dédié, jamais la narration | `tests/test_images.py::test_generer_images_pour_plans_envoie_le_visuel_pas_la_narration` |
| Gabarit et consignes visuelles uniquement positifs, aucune interdiction nommée | `tests/test_images.py::test_gabarit_ne_contient_aucun_mot_d_interdiction_ni_de_negation` + `test_gabarit_decrit_des_formes_et_pictogrammes_abstraits` |
| Validation humaine explicite obligatoire (« accepter » exact), sinon refus | `tests/test_images.py::test_reponse_vide_vaut_refus_et_arrete_apres_les_regenerations` |
| Image refusée → régénération ciblée, au plus 2 fois par plan | `tests/test_images.py::test_image_refusee_puis_acceptee_apres_une_regeneration` + `test_image_acceptee_a_la_deuxieme_regeneration` |
| Une image refusée (après régénérations) arrête la production sans assembler | `tests/test_validation_images_cli.py::test_image_refusee_arrete_sans_assembler_ni_video` |

### Test réel du 2026-12-05 (Phase 2)

Production réelle : sujet « 3 tâches à automatiser dans une petite entreprise », 60 s demandées, voix `fr-FR-Standard-B`, 8 plans. Dossier : `output/20261205-115429-3-taches-a-automatiser-dans-une-petite-entreprise/`.

- Durée du `video.mp4` mesurée (`ffprobe`) : **54,48 s**, dans la plage attendue 54-66 s (P2-C3) ✓. Format confirmé 1080×1920 (9:16).
- 8 images validées une par une (point d'arrêt humain respecté, P1 invariant) ✓. Aucune image signalée par le filtre de sécurité fal.ai sur cette production.
- Sous-titres présents sur l'ensemble des plans.
- Défaut constaté, sans impact sur les critères P2 : certaines images contiennent des chiffres parasites ou des éléments hors sujet malgré le gabarit positif — noté dans `docs/PLAN.md` (« Observations non planifiées »), à qualifier via `/investigue`.
- Défaut constaté, rattaché à la Phase 4 déjà planifiée (mise en page image/sous-titre) : sous-titres dépassant 2 lignes sur les plans au texte long — confirme P4-C2/C3/C4, noté dans `docs/PLAN.md`.

Ce test réel n'a pas été rejoué par cette vérification (aucun appel API payant effectué) ; il sert de preuve d'exécution en conditions réelles en complément de la suite mockée.

## Parcours

Voir `docs/PLAN.md`.

## Checklist déclenchée par le diff

Aucun item pour l'instant.

## Tests retirés

Aucun.
