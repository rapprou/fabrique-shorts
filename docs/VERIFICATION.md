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

| P3-C1 | Production en espagnol → script affiché rédigé en espagnol | `tests/test_p3_c1_c4_langue.py::test_p3_c1_production_en_espagnol_transmet_la_langue_au_script` + confirmé en réel (voir ci-dessous) |
| P3-C2 | Production en espagnol → voix off en espagnol | `tests/test_p3_c1_c4_langue.py::test_p3_c2_production_en_espagnol_utilise_la_voix_espagnole_par_defaut` + confirmé en réel |
| P3-C3 | Sans langue précisée → script et voix restent en français | `tests/test_p3_c1_c4_langue.py::test_p3_c3_sans_langue_precisee_le_francais_reste_inchange` |
| P3-C4 | Voix incohérente avec la langue demandée → refus avant tout appel payant | `tests/test_p3_c1_c4_langue.py::test_p3_c4_voix_incoherente_avec_la_langue_est_refusee_avant_tout_appel` |

| P4-C1 | Sujet du visuel en bas de l'image → sous-titre ne le recouvre jamais | `tests/test_mise_en_page.py::test_plan_en_clip_zones_image_et_sous_titre_ne_se_chevauchent_pas` + confirmé en réel (voir ci-dessous) |
| P4-C2 | Texte > 2 lignes → plusieurs sous-titres successifs ≤ 2 lignes | `tests/test_mise_en_page.py::test_decouper_en_segments_aucun_segment_ne_depasse_2_lignes` + `test_plan_en_clip_texte_long_affiche_plusieurs_segments_successifs` + confirmé en réel |
| P4-C3 | Texte ≤ 2 lignes → un seul sous-titre sur toute la durée du plan | `tests/test_mise_en_page.py::test_decouper_en_segments_texte_court_tient_en_un_seul_segment` + `test_repartir_duree_un_seul_segment_recoit_toute_la_duree` |
| P4-C4 | Texte intégralement lisible dans le temps, sans saut ni répétition | `tests/test_mise_en_page.py::test_decouper_en_segments_couvre_tout_le_texte_sans_saut_ni_repetition` |
| P4-C5 | Sujet du visuel jamais rogné, quelle que soit sa position | `tests/test_mise_en_page.py::test_plan_en_clip_ne_rogne_jamais_le_sujet_de_image` + `test_dimensions_contenues_*` + confirmé en réel |

| P5-C1 | Reprise après interruption → script et voix réutilisés, non régénérés | `tests/test_p5_reprise.py::test_p5_c1_reprend_script_et_voix_sans_les_regenerer` + confirmé en réel (voir ci-dessous) |
| P5-C2 | Image supprimée → seule cette image régénérée | `tests/test_p5_reprise.py::test_p5_c2_image_supprimee_est_seule_regeneree` + `tests/test_images.py::test_generer_images_pour_plans_saute_un_fichier_deja_present` |
| P5-C3 | Production déjà terminée, réglages inchangés → arrêt immédiat, vidéo intacte | `tests/test_p5_reprise.py::test_p5_c3_production_deja_terminee_arrete_immediatement` + `tests/test_pipeline.py::test_relancer_le_meme_sujet_deja_termine_ne_produit_pas_une_deuxieme_video` + confirmé en réel |
| P5-C4 | Réglage différent → annonce de ce qui sera régénéré avant confirmation | `tests/test_p5_reprise.py::test_p5_c4_voix_differente_annonce_et_regenere_seulement_la_voix` + `test_p5_c4_langue_differente_regenere_script_voix_et_images` + `test_production_terminee_avec_reglages_differents_annonce_et_demande_confirmation` + confirmé en réel |
| P5-C5 | Confirmation refusée → rien modifié, aucun fournisseur appelé | `tests/test_p5_reprise.py::test_p5_c5_confirmation_refusee_narrete_sans_rien_modifier` + `test_production_terminee_avec_reglages_differents_refus_narrete_sans_rien_appeler` + confirmé en réel |
| P5-C6 | « Tout accepter » valide l'image courante et les suivantes sans redemander | `tests/test_images.py::test_tout_accepter_valide_limage_courante_et_les_suivantes_sans_redemander` + confirmé en réel |
| P5-C7 | Dossier verrouillé par un autre lancement → refus avec message clair | `tests/test_p5_reprise.py::test_dossier_verrouille_refuse_la_reprise` |

| P6-C1 | Production aboutie → coût total estimé affiché à la fin | `tests/test_p6_cout_erreurs.py::test_cout_final_affiche_et_libelle_comme_une_estimation` + `test_avertissement_final_si_le_cout_depasse_le_budget` + confirmé en réel (voir ci-dessous) |
| P6-C2 | Clé d'accès manquante → message nommant le réglage, arrêt avant tout appel | `tests/test_p6_cout_erreurs.py::test_cle_anthropic_manquante_nomme_le_reglage_et_narrete_avant_tout_appel` + `test_cle_google_tts_manquante_nomme_le_reglage` + `test_cle_fal_manquante_nomme_le_reglage` + `test_plusieurs_cles_manquantes_sont_toutes_nommees` + confirmé en réel |
| P6-C3 | Sujet vide → refus, aucune production ne démarre | `tests/test_cli.py::test_sujet_vide_retourne_erreur` |
| P6-C4 | Sujet trop vague → refus explicite, pas de script produit quand même | `tests/test_p6_cout_erreurs.py::test_sujet_de_deux_mots_est_refuse_comme_trop_vague` + `test_sujet_uniquement_ponctuation_est_refuse` + `test_sujet_de_trois_mots_significatifs_est_accepte` + confirmé en réel |
| P6-C5 | Panne / quota épuisé en cours de production → message distinct selon le cas, arrêt propre, dossier reprenable | `tests/test_p6_cout_erreurs.py::test_appeler_avec_tentatives_epuise_les_3_essais_puis_leve` + `test_appeler_avec_tentatives_ne_relance_jamais_une_erreur_de_cle_invalide` + `test_appeler_avec_tentatives_ne_relance_jamais_un_quota_epuise` + `test_log_erreur_distingue_les_categories` |

| P7-C1 | Fournisseur d'images changé en configuration → images du nouveau fournisseur, parcours inchangé | `tests/test_p7_fournisseurs.py::test_generer_image_utilise_openai_quand_configure` + `test_generer_images_pour_plans_reste_sur_fal_sans_configuration` |
| P7-C2 | Réglage restauré → nouvelle production utilise de nouveau le fournisseur d'origine | `tests/test_p7_fournisseurs.py::test_generer_images_pour_plans_reste_sur_fal_sans_configuration` (comportement par défaut, symétrique du changement) |
| P7-C3 | Fournisseur de script changé en configuration → script du nouveau fournisseur, parcours inchangé | `tests/test_p7_fournisseurs.py::test_generer_script_utilise_openai_quand_configure` + `test_generer_script_reste_sur_anthropic_sans_configuration` |
| P7-C4 | Fournisseur de voix changé en configuration → voix du nouveau fournisseur, parcours inchangé | `tests/test_p7_fournisseurs.py::test_generer_voix_utilise_openai_quand_configure` + `test_generer_voix_reste_sur_google_sans_configuration` |

| P8-C1 | Chaque ligne VISUEL décrit un seul objet concret et simple lié au sujet, jamais un pictogramme abstrait | `tests/test_script.py::test_prompt_systeme_visuel_decrit_un_seul_objet_concret` + `test_prompt_systeme_visuel_donne_des_exemples_varies_de_domaines_differents` |
| P8-C2 | Le gabarit d'image (fal.ai et OpenAI) reste cohérent avec la consigne VISUEL, sans formes/pictogrammes abstraits | `tests/test_images.py::test_gabarit_decrit_un_objet_concret_et_simple` + `test_gabarit_garde_le_style_illustration_plate_pas_une_photo` |
| P8-C3 | Aucun objet porteur de texte cité même en exemple (écran, panneau, calculatrice, document, livre) | `tests/test_script.py::test_prompt_systeme_ne_contient_aucun_objet_porteur_de_texte` + `tests/test_images.py::test_gabarit_interdit_explicitement_texte_etiquette_marque_logo` |
| P8-C4 | Dossiers inachevés de plus de 7 jours (configurable) non comptés dans le message, choix du plus récent inchangé | `tests/test_workdir.py::test_candidats_recents_*` (4 cas) + `tests/test_p8_visuels_et_ux.py::test_dossier_ancien_nest_plus_compte_dans_le_message_mais_reste_repris_si_seul` + `test_deux_dossiers_recents_annoncent_toujours_le_nombre` |
| P8-C5 | « tout accepter » demande une confirmation explicite (« oui ») avant d'être activé | `tests/test_p8_visuels_et_ux.py::test_tout_accepter_affiche_un_message_et_demande_oui` + `test_tout_accepter_refuse_revient_a_la_validation_image_par_image` + `test_tout_accepter_refuse_ne_regenere_pas_limage_a_tort` + `test_tout_accepter_confirme_valide_les_images_suivantes_sans_redemander` |

| P9-C1 | Sous-titres désactivés → image en plein cadre, sans bandeau ni texte | `tests/test_mise_en_page.py::test_plan_en_clip_sans_sous_titres_occupe_tout_le_cadre` + `tests/test_p9_sous_titres_et_visuels.py::test_sans_sous_titres_propage_a_assembler_video` |
| P9-C2 | Rien précisé → comportement inchangé (sous-titres actifs, marge basse par défaut) | `tests/test_mise_en_page.py::test_plan_en_clip_sous_titres_actifs_par_defaut` + `test_plan_en_clip_position_bas_est_le_defaut` + `test_plan_en_clip_style_par_defaut_inchange` + `tests/test_p9_sous_titres_et_visuels.py::test_sous_titres_actifs_par_defaut_sans_loption` |
| P9-C3 | Position différente demandée → bandeau à la position demandée | `tests/test_mise_en_page.py::test_plan_en_clip_position_haut_inverse_lordre_des_zones` + `test_plan_en_clip_position_haut_et_bas_ne_se_chevauchent_jamais` + `tests/test_p9_sous_titres_et_visuels.py::test_position_sous_titre_haut_propage_a_assembler_video` |
| P9-C4 | Liste des styles disponibles, courte et lisible | `tests/test_mise_en_page.py::test_styles_sous_titre_expose_deux_styles_nommes` + `tests/test_p9_sous_titres_et_visuels.py::test_lister_styles_sous_titre_affiche_les_styles_et_quitte` |
| P9-C5 | Style différent choisi → police/taille/couleur/bandeau visiblement différents | `tests/test_mise_en_page.py::test_style_contraste_a_un_texte_plus_grand_et_un_bandeau_different` + `test_plan_en_clip_style_contraste_change_la_hauteur_de_la_zone_sous_titre` + `tests/test_p9_sous_titres_et_visuels.py::test_style_sous_titre_contraste_propage_a_assembler_video` |
| P9-C6 | VISUEL décrit un objet concret lié au texte du plan, catégories variées (pas des phrases recopiables) | `tests/test_script.py::test_prompt_systeme_visuel_naffiche_plus_les_phrases_dexemple_recopiables` + `test_prompt_systeme_visuel_donne_des_categories_pas_des_phrases_completes` + `test_prompt_systeme_visuel_exige_un_lien_avec_le_texte_du_plan` |
| P9-C7 | Bande grise OpenAI qualifiée et corrigée si c'est un défaut de mise en page | `tests/test_mise_en_page.py::test_couleur_fond_image_repli_utilise_la_moyenne_du_bord_si_aucune_couleur_dominante` + `test_couleur_moyenne_bord_sur_bord_uniforme_retourne_cette_couleur` + `test_couleur_fond_image_couleur_dominante_simple_reste_inchangee_malgre_le_correctif` |
| P9-C8 | Rappel YouTube Studio affiché à la fin si IMAGE_PROVIDER=openai | `tests/test_p9_sous_titres_et_visuels.py::test_rappel_youtube_studio_affiche_si_image_provider_openai` + `test_rappel_youtube_studio_absent_si_image_provider_fal_par_defaut` |

| P10-C1 | Rien précisé → zoom lent (~8 %) sur chaque image, sens alterné d'un plan à l'autre | `tests/test_video.py::test_direction_zoom_alterne_avant_arriere` + `test_appliquer_mouvement_zoom_avant_evolue_au_fil_du_temps` + `test_appliquer_mouvement_zoom_arriere_evolue_au_fil_du_temps` + `test_assembler_video_mouvement_actif_alterne_le_zoom_par_plan` + `tests/test_p10_mouvement_et_musique.py::test_mouvement_actif_par_defaut_sans_loption` |
| P10-C2 | `--sans-mouvement` → images fixes | `tests/test_video.py::test_assembler_video_mouvement_desactive_par_defaut` + `tests/test_p10_mouvement_et_musique.py::test_sans_mouvement_propage_a_assembler_video` |
| P10-C3 | Mouvement actif → zone image jamais rognée/débordante, zone sous-titre jamais affectée (sous-titres haut/bas, 2 styles, et sans sous-titres) | `tests/test_mise_en_page.py::test_plan_en_clip_zoom_ne_change_jamais_la_zone_sous_titre` + `test_plan_en_clip_zoom_reste_dans_les_dimensions_du_cadre` + `test_plan_en_clip_zoom_fonctionne_aussi_sans_sous_titres` + `test_plan_en_clip_zoom_fonctionne_avec_position_haut_et_les_deux_styles` |
| P10-C4 | Pistes référencées déposées, rien précisé → une piste en fond, volume bas, fondus audibles | `tests/test_music.py::test_avec_morceaux_retourne_un_fichier_audio` + `tests/test_video.py::test_assembler_video_musique_a_un_fondu_dentree_et_de_sortie` |
| P10-C5 | `--musique NOM` → cette piste précise utilisée | `tests/test_music.py::test_choisir_musique_par_nom_de_fichier` + `test_choisir_musique_par_nom_sans_extension` + `tests/test_p10_mouvement_et_musique.py::test_musique_nom_propage_a_choisir_musique` |
| P10-C6 | `--sans-musique` → aucune musique même si des pistes existent | `tests/test_p10_mouvement_et_musique.py::test_sans_musique_najamais_appelle_choisir_musique` |
| P10-C7 | Piste plus courte que la vidéo → bouclée, fondu de sortie à la toute fin de la vidéo | `tests/test_video.py::test_assembler_video_musique_plus_courte_est_bouclee_et_le_fondu_de_sortie_reste_a_la_fin` |
| P10-C8 | Piste sans ligne dans `LICENCES.md` → arrêt avant l'assemblage, message clair, aucune vidéo | `tests/test_music.py::test_pistes_sans_licence_detecte_une_piste_orpheline` + `test_pistes_sans_licence_sans_fichier_licences_signale_tout` + `test_verifier_licences_musique_leve_si_une_piste_est_orpheline` + `tests/test_p10_mouvement_et_musique.py::test_piste_sans_licence_arrete_avant_tout_appel_payant` |
| P10-C9 | Aucun morceau déposé (et pas de `--musique`) → vidéo produite normalement, sans musique, sans erreur (non-régression) | `tests/test_music.py::test_sans_morceau_retourne_none` + `test_verifier_licences_musique_dossier_vide_ne_leve_rien` + `test_verifier_licences_musique_dossier_absent_ne_leve_rien` |
| P10-C10 | Musique utilisée → rappel d'une ligne invitant à vérifier la licence avant publication | `tests/test_p10_mouvement_et_musique.py::test_rappel_licence_affiche_si_musique_utilisee` + `test_rappel_licence_absent_sans_musique` + `test_rappel_licence_absent_avec_sans_musique` |

Couverture : 68/68 parcours (Phase 1 + Phase 2 + Phase 3 + Phase 4 + Phase 5 + Phase 6 + Phase 7 + Phase 8 + Phase 9 + Phase 10).

### Invariants de sécurité des images (Phase 1, vérifiés avec la Phase 2)

| Invariant | Test |
|---|---|
| Filtre de sécurité fal.ai forcé explicitement (`enable_safety_checker: True`) | `tests/test_images.py::test_enable_safety_checker_envoye_explicitement` |
| Image signalée (`has_nsfw_concepts`) → jamais écrite sur disque, échec explicite | `tests/test_images.py::test_image_signalee_nsfw_leve_fournisseur_error_et_rien_nest_ecrit` |
| Prompt image : uniquement le champ visuel dédié, jamais la narration | `tests/test_images.py::test_generer_images_pour_plans_envoie_le_visuel_pas_la_narration` |
| Gabarit et consignes visuelles uniquement positifs, aucune interdiction nommée | `tests/test_images.py::test_gabarit_ne_contient_aucun_mot_d_interdiction_ni_de_negation` + `test_gabarit_decrit_des_formes_et_pictogrammes_abstraits` |
| Ni le gabarit d'image ni le prompt système du script ne nomment d'objet porteur de texte (écran, document, facture, tableau, graphique, logo) | `tests/test_images.py::test_gabarit_ne_contient_aucun_objet_porteur_de_texte` + `tests/test_script.py::test_prompt_systeme_ne_contient_aucun_objet_porteur_de_texte` + confirmé en réel (voir ci-dessous) |
| Validation humaine explicite obligatoire (« accepter » exact), sinon refus | `tests/test_images.py::test_reponse_vide_vaut_refus_et_arrete_apres_les_regenerations` |
| Image refusée → régénération ciblée, au plus 2 fois par plan | `tests/test_images.py::test_image_refusee_puis_acceptee_apres_une_regeneration` + `test_image_acceptee_a_la_deuxieme_regeneration` |
| Une image refusée (après régénérations) arrête la production sans assembler | `tests/test_validation_images_cli.py::test_image_refusee_arrete_sans_assembler_ni_video` |

### Invariants de langue (Phase 3)

| Invariant | Test |
|---|---|
| Script rédigé en vouvoiement (fr) ou usted (es), de façon cohérente | `tests/test_script.py::test_generer_script_sans_langue_precisee_consigne_le_francais_et_le_vouvoiement` + `test_generer_script_en_espagnol_consigne_l_espagnol_et_le_usted` + confirmé en réel (voir ci-dessous) |
| Lignes VISUEL toujours en français, quelle que soit la langue du script | `tests/test_script.py::test_generer_script_en_espagnol_impose_quand_meme_le_francais_pour_les_lignes_visuel` + confirmé en réel |
| Cohérence langue/voix vérifiée avant tout appel fournisseur payant | `tests/test_voice.py::test_valider_coherence_langue_voix_refuse_une_voix_incoherente` + `tests/test_p3_c1_c4_langue.py::test_p3_c4_voix_incoherente_avec_la_langue_est_refusee_avant_tout_appel` |
| Règles de sécurité des images identiques, indépendantes de la langue | inchangées (Phase 1/2, voir ci-dessus) — aucune consigne ni filtre spécifique à la langue dans `fabrique/images.py` |

### Invariants de mise en page (Phase 4)

| Invariant | Test |
|---|---|
| Aucun sous-titre n'excède 2 lignes | `tests/test_mise_en_page.py::test_decouper_en_segments_aucun_segment_ne_depasse_2_lignes` |
| Un segment ne coupe jamais un mot | `tests/test_mise_en_page.py::test_decouper_en_segments_ne_coupe_jamais_un_mot` |
| Zone image et zone sous-titre ne se chevauchent jamais | `tests/test_mise_en_page.py::test_zones_video_couvrent_exactement_la_hauteur_totale` + `test_plan_en_clip_zones_image_et_sous_titre_ne_se_chevauchent_pas` |
| Sujet du visuel jamais rogné ni déformé | `tests/test_mise_en_page.py::test_dimensions_contenues_ne_depassent_jamais_la_zone` + `test_plan_en_clip_ne_rogne_jamais_le_sujet_de_image` |
| Fond autour de l'image jamais un noir brut | `tests/test_mise_en_page.py::test_couleur_fond_image_repli_nest_jamais_noir_brut` + `tests/test_config.py::test_image_fond_couleur_secours_nest_jamais_noir_brut` |
| Sécurité des images inchangée par la mise en page | inchangée (Phase 1/2, voir ci-dessus) — `fabrique/images.py` non modifié par la Phase 4 |

### Invariants de coût et d'erreurs (Phase 6)

| Invariant | Test |
|---|---|
| Aucune clé API n'apparaît jamais dans un message d'erreur, y compris quand elle voyage dans une URL avec paramètres (Google TTS) | `tests/test_p6_cout_erreurs.py::test_rediger_cle_retire_une_cle_integree_a_une_url_avec_parametres` + `test_fournisseurerror_redige_automatiquement_son_detail` + `test_log_erreur_naffiche_jamais_le_detail_brut` |
| Relance bornée à 3 essais au total, attente 1 s puis 3 s, uniquement pour les erreurs transitoires (réseau, 429, 5xx) — jamais pour une clé invalide ni un quota épuisé | `tests/test_p6_cout_erreurs.py::test_appeler_avec_tentatives_respecte_le_delai_1s_puis_3s` + `test_appeler_avec_tentatives_epuise_les_3_essais_puis_leve` + `test_appeler_avec_tentatives_ne_relance_jamais_une_erreur_de_cle_invalide` + `test_appeler_avec_tentatives_ne_relance_jamais_un_quota_epuise` |
| Aucun vrai `sleep` pendant les tests (relance mockée) | `tests/conftest.py::pas_de_vrai_sleep` (fixture autouse) — confirmé par la durée totale de la suite (< 15 s pour 270 tests, dont plusieurs relances à 3 tentatives) |
| `cout.json` n'est jamais écrasé : chaque appel s'ajoute, le total cumule à travers plusieurs lancements du même dossier (survit à la reprise, Phase 5) | `tests/test_p6_cout_erreurs.py::test_enregistrer_saccumule_sans_ecraser_les_entrees_precedentes` + `test_cout_json_dun_lancement_precedent_nest_jamais_ecrase_par_une_reprise` + confirmé en réel |
| Le coût affiché est toujours libellé comme une estimation, jamais présenté comme une facture réelle | `tests/test_p6_cout_erreurs.py::test_cout_final_affiche_et_libelle_comme_une_estimation` |
| Annonce informative (non bloquante) avant les images ; confirmation bloquante seulement au-delà d'un multiple configurable du budget | `tests/test_p6_cout_erreurs.py::test_annonce_informative_avant_images_toujours_affichee` + `test_avertissement_simple_sous_le_seuil_de_blocage_ne_bloque_pas` + `test_confirmation_bloquante_au_dela_de_2x_le_budget_refus_narrete_les_images` + `test_confirmation_bloquante_au_dela_de_2x_le_budget_acceptee_continue` + `test_seuil_de_blocage_suit_le_multiplicateur_configure` + confirmé en réel |

### Invariants de mouvement et musique (Phase 10)

| Invariant | Test |
|---|---|
| Le mouvement d'image ne déborde jamais de la zone image, quelle que soit la combinaison sous-titres actifs/inactifs, position, style | `tests/test_mise_en_page.py::test_plan_en_clip_zoom_ne_change_jamais_la_zone_sous_titre` + `test_plan_en_clip_zoom_fonctionne_avec_position_haut_et_les_deux_styles` |
| Aucune musique n'est générée automatiquement par l'outil ; seules des pistes déposées par l'utilisateur et référencées dans `LICENCES.md` sont utilisées | `tests/test_music.py::test_pistes_sans_licence_sans_fichier_licences_signale_tout` + `test_verifier_licences_musique_leve_si_une_piste_est_orpheline` |

### Invariants de sous-titres et visuels (Phase 9)

| Invariant | Test |
|---|---|
| Les zones image et sous-titre ne se chevauchent jamais, quelle que soit la position choisie (bas ou haut) | `tests/test_mise_en_page.py::test_plan_en_clip_position_haut_et_bas_ne_se_chevauchent_jamais` |
| Comportement strictement inchangé si aucun des nouveaux réglages (sous-titres, position, style) n'est précisé | `tests/test_mise_en_page.py::test_plan_en_clip_sous_titres_actifs_par_defaut` + `test_plan_en_clip_position_bas_est_le_defaut` + `test_plan_en_clip_style_par_defaut_inchange` |
| Le chemin « couleur dominante » (fal.ai) n'est jamais affecté par le nouveau repli « couleur moyenne du bord » | `tests/test_mise_en_page.py::test_couleur_fond_image_couleur_dominante_simple_reste_inchangee_malgre_le_correctif` |
| Au plus 2 styles de sous-titres nommés, une seule police pour les deux | `tests/test_mise_en_page.py::test_styles_sous_titre_expose_deux_styles_nommes` |

### Invariants de visuels et UX (Phase 8)

| Invariant | Test |
|---|---|
| Le gabarit d'image reste une illustration plate à fond uni (identité visuelle de la Fabrique), jamais une photographie | `tests/test_images.py::test_gabarit_garde_le_style_illustration_plate_pas_une_photo` |
| La fenêtre de reprise ne change jamais le choix du dossier le plus récent, même quand elle allège le message affiché | `tests/test_p8_visuels_et_ux.py::test_dossier_ancien_nest_plus_compte_dans_le_message_mais_reste_repris_si_seul` |
| Une confirmation refusée pour « tout accepter » ne compte ni comme une acceptation ni comme un essai de régénération consommé à tort | `tests/test_p8_visuels_et_ux.py::test_tout_accepter_refuse_ne_regenere_pas_limage_a_tort` |

### Invariants de fournisseur configurable (Phase 7)

| Invariant | Test |
|---|---|
| Rien ne change si aucun fournisseur n'est configuré (défauts : anthropic / google_tts / fal) | `tests/test_p7_fournisseurs.py::test_generer_script_reste_sur_anthropic_sans_configuration` + `test_generer_voix_reste_sur_google_sans_configuration` + `test_generer_images_pour_plans_reste_sur_fal_sans_configuration` + `test_main_comportement_par_defaut_inchange_sans_configuration` |
| Fournisseur inconnu dans un réglage (SCRIPT_PROVIDER / VOICE_PROVIDER / IMAGE_PROVIDER) → message clair nommant le réglage, arrêt avant tout appel, y compris avant `--lister-voix` | `tests/test_p7_fournisseurs.py::test_main_refuse_fournisseur_script_inconnu` + `test_main_refuse_fournisseur_voix_inconnu` + `test_main_refuse_fournisseur_images_inconnu` + `test_main_fournisseur_invalide_bloque_aussi_lister_voix` |
| Seule la clé du fournisseur effectivement configuré est exigée pour chaque rôle | `tests/test_p7_fournisseurs.py::test_main_cle_manquante_nomme_openai_quand_fournisseur_script_openai` + `test_main_ne_demande_pas_fal_key_quand_image_provider_openai` |
| Un fournisseur d'images sans mécanisme de sécurité équivalent déclaré est refusé explicitement, jamais utilisé sans filtre | `tests/test_p7_fournisseurs.py::test_fournisseur_images_sans_filtre_securite_est_refuse` |
| Un refus de modération du fournisseur d'images est traité comme une image refusée (régénération automatique bornée), jamais un plantage ni une acceptation silencieuse ; le filtre fal.ai existant reste un arrêt immédiat, inchangé | `tests/test_p7_fournisseurs.py::test_appeler_openai_image_bloque_par_moderation_leve_image_refusee_par_securite` + `test_generer_image_resiliente_regenere_apres_un_refus_securite_puis_reussit` + `test_generer_image_resiliente_abandonne_apres_max_regenerations_securite` + `test_fal_nsfw_flag_nest_jamais_retente_par_le_wrapper_resilient` |
| Le coût estimé applique le tarif du couple (rôle, fournisseur), pas seulement du rôle — les anciennes entrées sans fournisseur restent rattachées au défaut historique du rôle | `tests/test_p7_fournisseurs.py::test_cout_total_eur_images_openai_facture_au_token_pas_au_megapixel` + `test_cout_total_eur_ancienne_entree_sans_nom_fournisseur_utilise_le_defaut_du_role` |
| La clé OpenAI est rédigée des messages d'erreur comme les 3 clés existantes | `tests/test_p7_fournisseurs.py::test_rediger_cle_retire_aussi_la_cle_openai` |

### Invariants de reprise (Phase 5)

| Invariant | Test |
|---|---|
| Un fichier déjà présent n'est jamais régénéré sans changement de réglage ou suppression explicite (y compris une image remplacée par l'utilisateur) | `tests/test_voice.py::test_generer_voix_pour_plans_saute_un_fichier_deja_present` + `tests/test_images.py::test_generer_images_pour_plans_saute_un_fichier_deja_present` + confirmé en réel (voir ci-dessous) |
| Dossier sans reglages.json (ancien format) repris sans erreur ni confirmation | `tests/test_p5_reprise.py::test_dossier_sans_reglages_reste_reprenable_sans_erreur_ni_confirmation` |
| Toute image d'un dossier repris passe par la validation humaine avant l'assemblage | `tests/test_p5_reprise.py::test_p5_c1_reprend_script_et_voix_sans_les_regenerer` (images toujours soumises à `valider_et_regenerer_images`) + confirmé en réel |
| Vidéo déjà terminée jamais écrasée, quels que soient les réglages demandés | `tests/test_p5_reprise.py::test_production_terminee_avec_reglages_differents_annonce_et_demande_confirmation` + `test_nouveau_force_une_nouvelle_production_meme_sujet_termine` |
| Un seul processus à la fois travaille sur un dossier donné | `tests/test_workdir.py::test_verrouiller_leve_si_deja_verrouille` + `tests/test_p5_reprise.py::test_dossier_verrouille_refuse_la_reprise` |
| Aucun appel payant sans annonce quand un dossier existant aux réglages différents est en cause (reprise ou dossier terminé) | `tests/test_p5_reprise.py::test_production_terminee_avec_reglages_differents_refus_narrete_sans_rien_appeler` + audit des points d'entrée vers `_obtenir_script_valide` (voir commit `f8efce0`) |

### Test réel du 2026-12-05 (Phase 2)

Production réelle : sujet « 3 tâches à automatiser dans une petite entreprise », 60 s demandées, voix `fr-FR-Standard-B`, 8 plans. Dossier : `output/20261205-115429-3-taches-a-automatiser-dans-une-petite-entreprise/`.

- Durée du `video.mp4` mesurée (`ffprobe`) : **54,48 s**, dans la plage attendue 54-66 s (P2-C3) ✓. Format confirmé 1080×1920 (9:16).
- 8 images validées une par une (point d'arrêt humain respecté, P1 invariant) ✓. Aucune image signalée par le filtre de sécurité fal.ai sur cette production.
- Sous-titres présents sur l'ensemble des plans.
- Défaut constaté, sans impact sur les critères P2 : certaines images contiennent des chiffres parasites ou des éléments hors sujet malgré le gabarit positif — noté dans `docs/PLAN.md` (« Observations non planifiées »), à qualifier via `/investigue`.
- Défaut constaté, rattaché à la Phase 4 déjà planifiée (mise en page image/sous-titre) : sous-titres dépassant 2 lignes sur les plans au texte long — confirme P4-C2/C3/C4, noté dans `docs/PLAN.md`.

Ce test réel n'a pas été rejoué par cette vérification (aucun appel API payant effectué) ; il sert de preuve d'exécution en conditions réelles en complément de la suite mockée.

### Test réel du 2026-12-05 (Phase 3, espagnol)

Production réelle : sujet « 3 tareas para automatizar en una pequeña empresa », espagnol (`--langue es`), 30 s demandées, voix par défaut (`es-ES-Standard-E`), 4 plans. Dossier : `output/20261205-180117-3-tareas-para-automatizar-en-una-pequena-empresa/`.

- Durée du `video.mp4` mesurée (`ffprobe`) : **33,22 s**, dans la plage attendue 25-35 s ✓ (P3-C1/C2, durée fidèle malgré le changement de langue). Format confirmé 1080×1920 (9:16).
- `script.json` lu directement : les 4 lignes PLAN sont rédigées en espagnol, au registre `usted` de façon cohérente sur tout le script (« ¿Sabe…? », « su equipo », « Sus ventas », « Empiece ») — aucune forme `tú` constatée ✓ (P3-C1, invariant vouvoiement/usted).
- Les 4 lignes VISUEL sont rédigées en français (« Deux rectangles gris reliés… », « Une pile de rectangles blancs… », etc.), alors que le script est en espagnol ✓ — confirme le correctif du défaut constaté lors du précédent essai réel (lignes VISUEL qui sortaient en espagnol).
- Mots par plan : 28, 19, 21, 28 (total 96 mots) — débit implicite mesuré ≈ 2,89 mots/s, proche du débit provisoire espagnol (2,8 mots/s) ; pas de recalibration jugée nécessaire pour l'instant au vu de ce seul test.
- 4 images inspectées visuellement : formes et pictogrammes abstraits conformes au gabarit positif, aucun mot ni visage, aucune image signalée par le filtre de sécurité fal.ai ✓ (invariants de sécurité des images inchangés par la langue, P3 invariant).
- P3-C3 (défaut français inchangé) et P3-C4 (voix incohérente refusée) ne sont pas concernés par ce test (production en espagnol avec voix cohérente) ; couverts par la suite automatisée ci-dessus.
- Qualité de la voix espagnole : jugée par l'utilisateur, confirmée **naturelle et facile à comprendre**.

Ce test réel n'a pas été rejoué par cette vérification (aucun appel API payant effectué) ; il sert de preuve d'exécution en conditions réelles en complément de la suite mockée.

### Test réel du 2026-12-06 (Phase 4)

Production réelle : 35 s demandées, 4 plans. Dossier : `output/20261206-121821-3-taches-a-automatiser-dans-une-petite-entreprise/`. Rendu validé visuellement par l'utilisateur.

- Durée du `video.mp4` mesurée (`ffprobe`) : **34,90 s**, cohérente avec la cible de 35 s. Format confirmé 1080×1920 (9:16).
- 3 frames extraites à différents instants (`ffmpeg -ss`) et inspectées : zone image et zone sous-titre toujours nettement séparées, sous-titres sur 1 ou 2 lignes qui changent au fil de la phrase (P4-C1/C2/C3) ✓.
- Un visuel contient un graphique en barres montant jusqu'à proximité du bord bas de sa zone, entièrement visible, non rogné par la zone sous-titre (P4-C5) ✓.
- Défaut reconfirmé, sans impact sur les critères P4 (défaut de pertinence visuelle du fournisseur d'images, pas de mise en page) : deux images contiennent un chiffre parasite (« 50 ») et une image contient un texte déformé/mal orthographié sur un pictogramme de document (« Fasture ») — reconfirme et étend l'observation déjà notée dans `docs/PLAN.md` (« Observations non planifiées »), qui ajoute désormais la variante « texte garbled » en plus des chiffres isolés. Aucune image signalée par le filtre de sécurité fal.ai sur ce test.

Ce test réel n'a pas été rejoué par cette vérification (aucun appel API payant effectué) ; il sert de preuve d'exécution en conditions réelles en complément de la suite mockée.

### Test réel du 2026-12-06 (images-propres)

Production réelle, branche `feat/images-propres` : 33 s demandées, 4 plans. Dossier : `output/20261206-171257-3-taches-a-automatiser-dans-une-petite-entreprise/`.

- Durée du `video.mp4` mesurée (`ffprobe`) : **33,12 s**. Format confirmé 1080×1920 (9:16).
- `script.json` et gabarit/prompt système inspectés directement (script Python, aucun appel réseau) : aucun des mots « écran », « document », « facture », « tableau », « graphique », « logo » ne figure dans `GABARIT_PROMPT_IMAGE` ni `PROMPT_SYSTEME`, ni dans les 4 champs VISUEL de ce script réel ✓.
- 4 images inspectées visuellement : **plus aucun texte, chiffre ni logo** sur les 4 images — correctif confirmé en conditions réelles.
- Défaut restant constaté, distinct et non corrigé par ce correctif : deux objets inventés par le modèle sans rapport avec leur VISUEL — « pictogramme de coche verte » rendu comme une voiture (`image_plan_2.png`), « loupe » rendu comme un tube/cylindre (`image_plan_4.png`). Aucun des deux VISUEL ne mentionne ces objets ; limite connue de Flux schnell (adhérence au prompt), pas un défaut de consigne. Décision utilisateur : pas d'OCR, la validation humaine (refus + régénération) suffit — noté dans `docs/PLAN.md`.
- Aucune image signalée par le filtre de sécurité fal.ai sur ce test.

Ce test réel n'a pas été rejoué par cette vérification (aucun appel API payant effectué) ; il sert de preuve d'exécution en conditions réelles en complément de la suite mockée.

### Test réel du 2026-12-06 (Phase 5, reprise)

Trois essais réels, branche `feat/phase-5` :

- **Reprise après interruption (Ctrl+C)** : dossier `output/20261206-181024-3-taches-a-automatiser-dans-une-petite-entreprise/` (15 s demandées, voix `fr-FR-Standard-B`, 2 plans). `script.json`, `voix_plan_1.mp3`, `voix_plan_2.mp3`, `image_plan_1.png` et `image_plan_2.png` portent tous l'horodatage **18:10:24-18:10:31** (premier essai, interrompu) ; seuls `reglages.json` (18:12:38, resauvegardé normalement à chaque lancement) et `video.mp4` (18:18:09) datent de la reprise — preuve directe qu'aucun fichier déjà présent n'a été régénéré (P5-C1, invariant). Les 2 images ont été revalidées avec « tout accepter » (P5-C6). Durée du `video.mp4` mesurée (`ffprobe`) : **18,62 s**, dans la plage attendue 10-20 s pour une cible de 15 s. Format confirmé 1080×1920.
- **Production déjà terminée** : relance sans rien changer sur un dossier déjà terminé → arrêt immédiat annoncé, aucun nouveau dossier créé (confirmé : aucun dossier `output/` daté de ce test en dehors de celui ci-dessus) (P5-C3).
- **Changement de voix sur dossier terminé** : annonce de ce qui serait régénéré + confirmation `o/n` ; réponse refusée → aucun appel, aucun nouveau dossier créé (P5-C4/C5, correctif du 2026-12-06 — voir `/investigue` précédent).

Constat UX (sans impact sur les critères, noté dans `docs/PLAN.md`) : le message « N dossiers inachevés trouvés » devient bruyant une fois `output/` chargé de nombreux essais de développement — amélioration à prévoir plus tard.

Ce test réel n'a pas été rejoué par cette vérification (aucun appel API payant effectué) ; il sert de preuve d'exécution en conditions réelles en complément de la suite mockée.

### Test réel du 2026-12-07 (Phase 6, coût et erreurs)

Trois essais réels, branche `feat/phase-6` :

- **Clé manquante** : `FAL_KEY` vidée dans `.env` → arrêt avant tout appel fournisseur, message nommant le réglage manquant (P6-C2).
- **Sujet trop vague** : sujet « ça » → message de refus explicite, aucun script produit (P6-C4).
- **Production réelle de 15 s** : sujet « 3 tâches à automatiser dans une petite entreprise », voix `fr-FR-Standard-B`, 2 plans. Dossier : `output/20261207-095422-3-taches-a-automatiser-dans-une-petite-entreprise/`.
  - Durée du `video.mp4` mesurée (`ffprobe`) : **13,75 s**, dans la plage attendue 10-20 s pour une cible de 15 s ✓. Format confirmé 1080×1920 (9:16).
  - `cout.json` inspecté directement : 6 entrées (2 `script` — une génération initiale et une correction de durée, 2 `voix`, 2 `images`), jamais écrasées (chaque entrée s'ajoute) ✓.
  - Coût recalculé à partir de ces 6 entrées et des tarifs de `fabrique/config.py` : **≈ 0,0069 €**, cohérent avec les 0,007 € annoncés par l'utilisateur avant la génération des images (P6-C1, invariant de calcul confirmé en conditions réelles).
  - Annonce avant les images vue par l'utilisateur, coût final affiché à la fin — comportement non bloquant conforme (coût bien sous le budget de 0,20 €, aucune confirmation demandée).

Constat UX (sans impact sur les critères, noté dans `docs/PLAN.md`) : « tout accepter » a été tapé par erreur à la place de « accepter » pendant cet essai — à surveiller, une confirmation supplémentaire avant d'activer « tout accepter » est envisagée pour plus tard.

Ce test réel n'a pas été rejoué par cette vérification (aucun appel API payant effectué) ; il sert de preuve d'exécution en conditions réelles en complément de la suite mockée.

### Phase 7 (fournisseur configurable, OpenAI) — pas d'essai réel disponible

Aucune clé OpenAI n'est disponible chez l'utilisateur à ce jour : la branche `feat/phase-7` n'a donc été vérifiée que par la suite mockée (`tests/test_p7_fournisseurs.py`, 46 tests), jamais par un vrai appel au fournisseur OpenAI. Les critères P7-C1 à P7-C4 et les invariants de sécurité/coût associés restent à confirmer en conditions réelles dès qu'une clé sera disponible — à rejouer avant toute clôture de phase qui en ferait dépendre une décision de production.

### Phase 8 (visuels concrets, UX) — pas d'essai réel disponible

Vérifiée uniquement par la suite mockée (`tests/test_script.py`, `tests/test_images.py`, `tests/test_workdir.py`, `tests/test_p8_visuels_et_ux.py`) ; aucun appel payant effectué. Les critères P8-C1 à C3 (contenu du prompt) sont vérifiables sans appel réel et le sont. En revanche, l'hypothèse motivant le changement de style (un objet concret serait plus facile à rendre fidèlement par Flux schnell qu'un pictogramme abstrait, et réduirait l'« objets inventés hors sujet » noté en Phase 2/4) **n'est pas vérifiable sans un vrai appel au fournisseur d'images** — à confirmer par un essai réel dès que possible, et à noter dans `docs/PLAN.md` (Observations non planifiées) que l'hypothèse est confirmée, infirmée, ou à préciser.

### Phase 9 (sous-titres, visuels, mise en page) — pas d'essai réel disponible

Vérifiée uniquement par la suite mockée (`tests/test_script.py`, `tests/test_mise_en_page.py`, `tests/test_video.py`, `tests/test_p9_sous_titres_et_visuels.py`) ; aucun appel payant effectué. P9-C6 (consigne VISUEL par catégories) ne peut pas être confirmé sans un vrai appel au fournisseur de script (le défaut de recopiage qu'il corrige n'a été observé qu'en conditions réelles) ; P9-C7 (repli couleur) ne peut pas être confirmé visuellement sans une vraie image OpenAI, seule la logique de calcul (couleur moyenne du bord) est vérifiée par construction avec des images synthétiques aux couleurs connues. Les deux restent à confirmer par un essai réel dès que possible.

### Test réel du 2026-12-10 (Phase 10)

Essai réel, branche `feat/phase-10` :

- **Zoom Ken Burns vu en conditions réelles** : le zoom lent est visible à l'écran sur les images produites, confiné à la zone image (P10-C1/C3). L'alternance zoom avant / zoom arrière d'un plan à l'autre a été confirmée visuellement sur plusieurs plans consécutifs (P10-C1).
- **`--sans-mouvement` validé** : images fixes confirmées sur une production lancée avec cette option (P10-C2).
- **Musique et fondus entendus** : la musique de fond est audible, à un volume qui ne couvre pas la voix off — `VOLUME_MUSIQUE = 0.2` jugé adapté en l'état (P10-C4) — avec un fondu d'entrée et un fondu de sortie perceptibles (P10-C7). Le rappel de vérification de licence a été vu à l'écran (P10-C10).
- **`--sans-musique` validé** : vidéo produite sans aucune musique de fond malgré la présence d'une piste dans `assets/music` (P10-C6).
- **Voix off** : restée audible et claire par-dessus la musique de fond.

Mesure de performance locale (hors vérification, rappel du commit `edef34b`) : sur un rendu de test (3 plans de 3 s, 9 s de vidéo), le zoom Ken Burns multiplie le temps de rendu local par ≈ 1,9 (31 s sans zoom → 60 s avec zoom) — coût CPU local, aucun appel payant ; confirmé par l'utilisateur en conditions réelles.

Constats UX (sans impact sur les critères, notés dans `docs/PLAN.md`, Observations non planifiées) :
- Flux ajoute parfois une fausse signature d'illustrateur sur les images (2 cas constatés en une session) — variante distincte des défauts de texte/logo parasite déjà connus, piste d'amélioration du gabarit d'image à traiter séparément, pas en cours.
- Marge latérale des sous-titres parfois serrée sur la 2e ligne — à surveiller.

Ce test réel n'a pas nécessité de nouvel appel API payant pour cette vérification (résultats rapportés par l'utilisateur) ; il sert de preuve d'exécution en conditions réelles en complément de la suite mockée. `Where_the_Light_Settles.mp3` (piste de test, générée par IA — voir `assets/music/LICENCES.md`) a servi à cet essai ; rappel : usage de test uniquement, pas de publication sans vérification des conditions d'usage et déclaration IA dans YouTube Studio.

## Parcours

Voir `docs/PLAN.md`.

## Checklist déclenchée par le diff

Aucun item pour l'instant.

## Tests retirés

Aucun.
