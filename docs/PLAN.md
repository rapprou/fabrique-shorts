# Plan : Fabrique à shorts

> PRD source : `docs/PRD.md`

## Décisions architecturales

Décisions durables qui s'appliquent à toutes les phases :

- **Fournisseurs externes** : chaque fournisseur (script, voix, images) est retenu après vérification de son prix et de ses droits d'usage commercial dans sa documentation officielle. Cette vérification est consignée dans un document de référence du projet avant toute intégration.
- **Fournisseurs configurables** : dès son intégration, chaque fournisseur est sélectionné par un réglage de configuration — même quand une seule option existe au départ — afin de pouvoir en changer sans toucher au reste du parcours.
- **Dossier de travail** : un dossier par vidéo, nommé d'après la date et le sujet, contenant script, voix, images, musique retenue et vidéo finale. Structure fixe dès la phase 1, réutilisée par la logique de reprise en phase 5.
- **Format vidéo** : vertical 9:16, sous-titres incrustés obligatoires sur toute la durée — invariant dès la première vidéo produite, jamais une option.
- **Point d'arrêt unique pour le script** : le script est le seul moment d'interruption sur le texte (valider / réécrire / abandonner) ; aucune génération de voix ou d'image n'a lieu avant validation.
- **Sécurité des images** : le modèle d'images ne reçoit jamais la narration d'un plan, seulement une description visuelle dédiée — formes géométriques simples, pictogrammes abstraits et blocs de couleur, jamais un mot, un visage ou un avatar à faire figurer — produite par le modèle de script et validée en même temps que le texte. Les consignes (script comme image) sont toujours formulées en positif : ce qui est indésirable n'est jamais nommé, même pour l'exclure. Le filtre de sécurité du fournisseur est toujours forcé, jamais laissé à une valeur par défaut implicite, et une image signalée n'est jamais utilisée. Chaque image est ensuite montrée et doit être explicitement acceptée avant l'assemblage — second point d'arrêt, distinct de celui du script. Une image refusée est régénérée (même filtre, même validation), au plus 2 fois pour ce plan, avant d'abandonner toute la production.
- **Séquencement** : les phases s'enchaînent strictement, chacune bloquée par la précédente — aucun travail en parallèle entre phases.

---

## Phase 1 : Première vidéo bout en bout

**User stories** : 1, 2, 3, 4, 9, 10, 11, 12, 13, 15, 17, 23, 24

### Ce qu'on livre

Depuis un sujet donné en argument, l'outil génère un script découpé en plans — pour chacun, un texte à dire et une description visuelle dédiée, composée de formes et pictogrammes abstraits — l'affiche pour validation (valider / réécrire / abandonner), puis — une fois validé — produit pour chaque plan une image (à partir de la description visuelle, jamais de la narration) et une voix off avec la voix par défaut. Chaque image est montrée et doit être explicitement acceptée avant de poursuivre ; une image refusée est régénérée (au plus 2 fois pour ce plan) avant que la production ne s'arrête. L'outil incruste ensuite les sous-titres, ajoute une musique de fond si un morceau est disponible dans le dossier prévu, assemble le tout en vidéo verticale 9:16, et affiche le chemin du fichier produit. Aucun réglage n'est proposé à ce stade : durée fixée à 30 secondes, voix unique, langue française.

### Critères d'acceptation

- [ ] **P1-C1** : l'utilisateur lance l'outil avec un sujet, il voit le script proposé découpé en plans numérotés avant toute génération de voix ou d'image.
- [ ] **P1-C2** : l'utilisateur répond « réécrire », il voit un nouveau script proposé sans qu'aucune voix ni image n'ait été générée.
- [ ] **P1-C3** : l'utilisateur répond « abandonner », le programme s'arrête sans produire de fichier vidéo ni appeler les fournisseurs de voix ou d'images.
- [ ] **P1-C4** : l'utilisateur valide le script, il voit la production avancer plan par plan jusqu'à l'obtention d'un fichier vidéo.
- [ ] **P1-C5** : le fichier vidéo produit est au format vertical 9:16 et porte des sous-titres incrustés visibles sur toute sa durée.
- [ ] **P1-C6** : le fichier vidéo produit contient une voix off audible correspondant au texte du script.
- [ ] **P1-C7** : l'utilisateur dépose un morceau dans le dossier de musique avant de lancer l'outil, il entend ce morceau en fond sonore dans la vidéo produite.
- [ ] **P1-C8** : l'utilisateur lance l'outil sans aucun morceau déposé, la vidéo est produite normalement, sans musique.
- [ ] **P1-C9** : à la fin de la production, l'utilisateur voit affiché le chemin du fichier vidéo produit.
- [ ] **P1-C10** : l'utilisateur lance deux productions sur deux sujets différents le même jour, il obtient deux dossiers de travail et deux fichiers vidéo distincts.
- [ ] **P1-C11** : pour chaque fournisseur retenu (script, voix, images), un document du projet indique le prix constaté et confirme les droits d'usage commercial, avec référence à la documentation officielle.

### Invariants

- Aucune génération de voix ni d'image n'a lieu avant validation explicite du script.
- Le prompt envoyé au fournisseur d'images ne contient jamais la narration d'un plan telle quelle : il utilise uniquement la description visuelle dédiée (formes géométriques simples, barres et blocs de couleur, flèches et pictogrammes abstraits).
- Les consignes de description visuelle et le gabarit d'image sont formulées uniquement en positif : aucune ne demande un mot, un libellé, un texte lisible, un visage ou un avatar — même pour les exclure.
- Ni la consigne de description visuelle (prompt système du script) ni le gabarit d'image ne nomment d'objet dont l'essence porte du texte (écran, document, facture, tableau, graphique, logo) — constaté en réel (texte déformé « Fasture », icône façon logo) sur un objet nommé de cette façon ; vérifié automatiquement par `tests/test_script.py::test_prompt_systeme_ne_contient_aucun_objet_porteur_de_texte` et `tests/test_images.py::test_gabarit_ne_contient_aucun_objet_porteur_de_texte`.
- Une image signalée par le filtre de sécurité du fournisseur n'est jamais utilisée ni écrite sur disque ; le filtre est toujours forcé explicitement, jamais laissé à une valeur par défaut implicite.
- Aucune vidéo n'est assemblée sans qu'une réponse explicite d'acceptation ait été donnée pour chacune des images ; toute réponse autre qu'une acceptation explicite vaut refus.
- Une image refusée est régénérée (même filtre de sécurité, même validation) au plus 2 fois pour ce plan avant que la production entière ne s'arrête.

## Bloquée par

- Aucune — démarrable immédiatement.

---

## Phase 2 : Réglages de voix et durée fidèle

**User stories** : 5, 6, 7

> Révision : la Phase 1 en production a donné une vidéo de 37,7 s pour une cible de 30 s (+25,6 %), au-delà de la tolérance ±20 % initialement prévue au PRD (tolérance désormais alignée, voir `docs/PRD.md`). Cette phase remplace cette tolérance en pourcentage par une tolérance absolue resserrée, et ajoute un mécanisme de correction automatique plutôt que de se contenter d'exposer la durée comme un simple réglage.

### Ce qu'on livre

Au lancement, l'utilisateur peut consulter la liste des voix disponibles, en choisir une différente de la voix par défaut, et régler la durée visée de la vidéo (entre 15 et 60 secondes). Une estimation de la durée est calculée à partir du texte du script et affichée à côté de celui-ci, avant toute validation — pour limiter le nombre de voix à régénérer inutilement. Le script passe systématiquement par le point d'arrêt de validation (valider / réécrire / abandonner), y compris lorsqu'il a été régénéré automatiquement pour corriger la durée : cet invariant ne connaît aucune exception.

Une fois le script validé, la voix est générée et sa durée réelle mesurée. Tant que cette durée n'est pas dans la tolérance (± la plus grande valeur entre 5 secondes et 10 % de la durée visée), aucune image n'est générée. Si la durée mesurée après ce premier essai validé est hors tolérance, le script est régénéré une seule fois avec une consigne corrective, puis repasse par le même point d'arrêt de validation avant que sa voix ne soit à son tour générée et mesurée — soit, au total, un essai initial et une correction. Si la durée reste hors tolérance après cette correction, la production s'arrête avec un message clair : aucune image, aucune vidéo trompeuse n'est produite.

### Critères d'acceptation

- [ ] **P2-C1** : l'utilisateur demande la liste des voix disponibles, il voit une liste courte et lisible de voix.
- [ ] **P2-C2** : l'utilisateur lance une production avec une voix différente de la voix par défaut, la vidéo produite porte audiblement cette voix.
- [ ] **P2-C3** : l'utilisateur lance une production avec une durée demandée de 60 secondes, la vidéo produite dure entre 54 et 66 secondes.
- [ ] **P2-C4** : l'utilisateur lance une production avec une durée demandée de 15 secondes, la vidéo produite dure entre 10 et 20 secondes.
- [ ] **P2-C5** : l'utilisateur lance une production sans préciser de durée ni de voix, la vidéo produite dure entre 25 et 35 secondes (30 secondes par défaut, même tolérance resserrée).
- [ ] **P2-C6** : l'utilisateur voit, affichée à côté du script proposé et avant toute validation, une estimation de la durée de la voix off déduite du texte.
- [ ] **P2-C7** : si la durée mesurée après l'essai initial est hors tolérance, l'utilisateur voit le script corrigé être de nouveau soumis à validation (valider / réécrire / abandonner) avant toute nouvelle génération de voix — aucune image n'a été générée entre-temps.
- [ ] **P2-C8** : si la durée reste hors tolérance après l'essai de correction, l'utilisateur voit un message d'erreur clair, aucune image ni vidéo n'est produite.
- [ ] **P2-C9** : pour une vidéo de 60 secondes (le cas le plus long), le coût total estimé des fournisseurs reste inférieur ou égal à 0,20 €, affiché par les tests de vérification de cette phase.

### Invariants

- Le script — initial ou corrigé pour la durée — passe toujours par le point d'arrêt de validation avant toute génération de voix.
- Aucune image n'est générée tant que la durée de la voix n'est pas dans la tolérance.
- La vidéo produite n'est jamais livrée avec une durée hors tolérance sans que l'utilisateur en soit informé.

## Bloquée par

- Phase 1.

---

## Phase 3 : Langue configurable

**User stories** : 8

### Ce qu'on livre

Un réglage `--langue` (français par défaut, espagnol d'Espagne — `es-ES` — en option) détermine la langue du script généré et celle de la voix synthétisée. La voix par défaut en espagnol est la première voix homme `es-ES-Standard` renvoyée par Google Cloud TTS ; le comportement et la voix par défaut en français restent inchangés. `--lister-voix` est filtrée par `--langue` (français si non précisée), au lieu de mélanger les voix des deux langues. Le script est rédigé en vouvoiement (français) ou en forme `usted` (espagnol) de façon cohérente sur toute sa durée, chaque fois qu'il s'adresse au spectateur — un réglage de registre, pas encore une option exposée à l'utilisateur. Les règles de sécurité des images (gabarit positif, filtre forcé, validation humaine) restent strictement identiques, indépendantes de la langue du script.

Le débit de parole utilisé pour l'estimation de durée avant validation (P2-C6) reste `MOTS_PAR_SECONDE = 3,0 mots/s` pour les deux langues : cette valeur est calibrée sur des mesures réelles en français (voir `config.py`) mais seulement reprise provisoirement pour l'espagnol, faute de mesure réelle équivalente — à recalibrer après un premier test réel en espagnol, selon le même principe que la Phase 2 (débit réel mesuré, voir invariants Phase 2).

### Critères d'acceptation

- [ ] **P3-C1** : l'utilisateur lance une production en espagnol, le script affiché pour validation est rédigé en espagnol.
- [ ] **P3-C2** : l'utilisateur lance une production en espagnol, la voix off de la vidéo produite est en espagnol.
- [ ] **P3-C3** : l'utilisateur lance une production sans préciser de langue, le script et la voix restent en français.
- [ ] **P3-C4** : l'utilisateur demande une voix qui ne correspond pas à la langue demandée (ex. une voix `fr-FR` avec `--langue es`), la production est refusée avec un message clair, avant tout appel payant à un fournisseur.

### Invariants

- Le script est rédigé en vouvoiement (français) ou en forme `usted` (espagnol) de façon cohérente sur toute sa durée.
- Les règles de sécurité des images (gabarit positif, filtre de sécurité forcé, validation humaine obligatoire) s'appliquent à l'identique, quelle que soit la langue du script.
- La cohérence entre la langue demandée et la voix demandée est vérifiée avant tout appel fournisseur payant (script, voix ou images) ; une incohérence arrête la production immédiatement.
- Le débit de parole utilisé pour l'espagnol est une valeur provisoire explicitement documentée comme telle, jusqu'à sa recalibration sur une mesure réelle.

## Bloquée par

- Phase 2.

---

## Phase 4 : Mise en page image/sous-titre sans chevauchement

**User stories** : aucune dans `docs/PRD.md` actuel — retenu suite au retour de recette sur la lisibilité des sous-titres.

> Constat (recette réelle) : le bandeau de sous-titre, positionné en bas de l'image, recouvre le dessin quand le sujet du visuel occupe lui aussi le bas du cadre — le sujet devient illisible. Avancée avant les phases suivantes du fait de l'impact direct sur la lisibilité de toute vidéo produite. Absorbe et remplace le découpage en segments de 2 lignes initialement prévu dans l'ancienne « Phase 7 » (devenue Phase 8, recentrée sur la position réglable et les styles réutilisables, voir plus bas).

### Ce qu'on livre

L'image occupe une zone haute réservée de la vidéo et le sous-titre une zone basse réservée ; les deux zones ne se chevauchent jamais, quel que soit le sujet du visuel. L'image est réduite en conservant son ratio (jamais rognée ni déformée) pour tenir entièrement dans sa zone ; l'espace autour d'elle est comblé par une couleur pleine — la couleur dominante de l'image si elle est suffisamment unie, sinon une couleur de repli configurée, jamais un noir brut. Aucun sous-titre n'excède 2 lignes : les phrases longues d'un plan sont découpées en plusieurs sous-titres successifs d'au plus 2 lignes chacun (jamais au milieu d'un mot), qui s'enchaînent dans le temps pendant la durée du plan — la durée de chaque segment est proportionnelle à son nombre de mots, en l'absence de synchronisation mot à mot avec la voix. Le texte est centré verticalement dans sa zone, dimensionnée pour rester proportionnée à 2 lignes (pas de grand vide en dessous). La marge de la zone sous-titre et sa couleur de fond (couleur pleine, sans opacité) sont configurables par variables d'environnement.

Le zoom lent (« Ken Burns ») de l'image, présent depuis la Phase 1, est retiré pour cette phase afin de garder le recadrage de l'image dans sa zone simple et fiable ; sa réintroduction (confinée à la zone image, sans déborder dans la zone sous-titre) reste une amélioration possible pour une phase ultérieure. Une option « sans sous-titres » (image en plein cadre, sans zone réservée ni bandeau) est aussi une amélioration possible pour une phase ultérieure, non retenue ici.

### Critères d'acceptation

- [ ] **P4-C1** : l'utilisateur produit une vidéo dont le sujet du visuel occupe le bas de l'image, le sous-titre affiché ne recouvre à aucun moment ce sujet.
- [ ] **P4-C2** : pour un plan dont le texte dépasse 2 lignes, la vidéo produite affiche plusieurs sous-titres successifs d'au plus 2 lignes chacun, au lieu d'un seul bloc.
- [ ] **P4-C3** : pour un plan dont le texte tient en 2 lignes ou moins, un seul sous-titre s'affiche sur toute la durée du plan, dans sa zone réservée.
- [ ] **P4-C4** : sur la durée d'un plan découpé en plusieurs sous-titres, l'ensemble du texte du plan reste lisible en totalité au fil du temps (aucune portion n'est sautée ni répétée).
- [ ] **P4-C5** : pour n'importe quel sujet de visuel, le fichier vidéo produit ne rogne jamais ce sujet pour faire de la place au bandeau de sous-titre.

### Invariants

- Aucun sous-titre n'excède 2 lignes.
- Un segment de sous-titre ne coupe jamais un mot, même lorsqu'il doit être redécoupé pour respecter la limite de 2 lignes.
- La zone réservée à l'image et la zone réservée au sous-titre ne se chevauchent jamais.
- Le sujet du visuel n'est jamais rogné ni déformé pour la mise en page du sous-titre.
- Le fond comblant l'espace autour de l'image réduite n'est jamais un noir brut.

## Bloquée par

- Phase 3.

---

## Phase 5 : Dossier de travail, reprise et remplacement manuel

**User stories** : 14, 15 (extension), 16, 25, 26

### Ce qu'on livre

Relancer la commande sur un sujet déjà commencé retrouve automatiquement le dossier inachevé le plus récent pour ce sujet (comparé au sujet exact mémorisé, pas seulement au nom de dossier) et reprend le parcours en réutilisant les fichiers déjà présents — script, voix, images acceptées ou remplacées à la main — en ne régénérant que ce qui manque ou a été supprimé manuellement. `--nouveau` force la création d'un nouveau dossier même si un dossier inachevé correspond. Si plusieurs dossiers inachevés correspondent au sujet, l'outil annonce lequel est repris.

Les réglages de la production (durée, langue, voix) sont mémorisés dans un petit fichier `reglages.json` à côté de `script.json`. Si la voix, la durée ou la langue demandée diffère de ces réglages, l'outil annonce ce qui va être régénéré avant tout nouvel appel payant et attend confirmation : un changement de voix seule ne régénère que la voix (script et images réutilisés) ; un changement de durée ou de langue régénère le script, puis la voix et les images qui en dépendent. Les dossiers créés avant cette phase, sans `reglages.json`, restent repris sans erreur ni confirmation (rien à comparer). Une vidéo déjà terminée n'est jamais écrasée par une relance, même avec des réglages différents : une nouvelle production est alors créée à côté.

Chaque image présente dans le dossier repris est revalidée par l'utilisateur comme à la première production — y compris si elle a été remplacée à la main — plutôt que supposée acceptée du seul fait d'exister ; une option « tout accepter » permet de valider l'image courante et toutes les suivantes sans redemander à chaque fois. Un seul processus à la fois travaille sur un dossier donné (verrou posé pendant toute la production) : une reprise ne touche jamais un dossier déjà en cours d'écriture par un autre lancement.

### Critères d'acceptation

- [ ] **P5-C1** : l'utilisateur relance la même commande après une interruption en cours de production (script et voix déjà produits, images manquantes), il voit la production reprendre sans régénérer le script ni la voix déjà produits.
- [ ] **P5-C2** : l'utilisateur supprime un fichier image du dossier de travail et relance, seule cette image est régénérée.
- [ ] **P5-C3** : l'utilisateur relance une production déjà terminée sans rien changer, aucun fichier n'est régénéré et la vidéo existante n'est pas modifiée.
- [ ] **P5-C4** : l'utilisateur relance une production inachevée en demandant une voix, une durée ou une langue différente de celle du dossier existant, il voit un message listant ce qui va être régénéré avant de pouvoir confirmer.
- [ ] **P5-C5** : l'utilisateur refuse la confirmation de régénération, aucun fichier n'est modifié ni aucun fournisseur appelé.
- [ ] **P5-C6** : lors de la validation des images d'une reprise, l'utilisateur répond « tout accepter », l'image courante et toutes les suivantes sont validées sans qu'on les lui redemande une par une.
- [ ] **P5-C7** : l'utilisateur lance une commande alors qu'un autre lancement travaille déjà sur le dossier inachevé correspondant à ce sujet, il voit un message clair et aucun fichier n'est touché.

### Invariants

- Un fichier déjà présent dans le dossier de travail n'est jamais régénéré sans changement de réglage ou suppression explicite — y compris une image remplacée par l'utilisateur lui-même.
- Un dossier sans `reglages.json` (créé avant cette phase) reste repris sans erreur ; faute de réglages à comparer, aucune confirmation n'est demandée.
- Toute image présente dans un dossier repris passe par la validation humaine avant l'assemblage, au même titre qu'une image nouvellement générée.
- Une vidéo déjà terminée n'est jamais écrasée, quels que soient les réglages demandés à la relance.
- Un seul processus à la fois travaille sur un dossier donné.

## Bloquée par

- Phase 4.

---

## Phase 6 : Coût affiché et erreurs explicites

**User stories** : 18, 19, 20, 21

### Ce qu'on livre

À la fin d'une production aboutie, le coût facturé par les fournisseurs est affiché. Une clé d'accès manquante, un sujet vide ou trop vague, ou une panne / un quota épuisé d'un fournisseur produisent chacun un message explicite et un arrêt propre, sans dépense superflue, et laissent le dossier de travail exploitable par la reprise de la phase 5.

### Critères d'acceptation

- [ ] **P6-C1** : une production aboutie affiche à la fin le coût total facturé par les fournisseurs pour cette vidéo.
- [ ] **P6-C2** : l'utilisateur lance l'outil avec une clé d'accès manquante, il voit un message nommant le réglage manquant et la production s'arrête avant tout appel de fournisseur.
- [ ] **P6-C3** : l'utilisateur lance l'outil avec un sujet vide, il voit un message de refus et aucune production ne démarre.
- [ ] **P6-C4** : l'utilisateur lance l'outil avec un sujet jugé trop vague, il voit un message de refus expliquant le problème plutôt qu'un script produit quand même.
- [ ] **P6-C5** : un fournisseur retourne une panne ou un quota épuisé en cours de production, l'utilisateur voit un message distinguant explicitement les deux cas, la production s'arrête proprement et le dossier de travail reste en l'état pour une reprise.

## Bloquée par

- Phase 5.

---

## Phase 7 : Remplacement de fournisseur par configuration

**User stories** : 22

### Ce qu'on livre

Le fournisseur de script, de voix ou d'images peut être changé par un réglage de configuration, sans modifier le reste du parcours de production.

### Critères d'acceptation

- [ ] **P7-C1** : l'utilisateur change le réglage du fournisseur d'images en configuration puis lance une production, les images produites proviennent du nouveau fournisseur sans aucune autre modification du parcours.
- [ ] **P7-C2** : l'utilisateur restaure le réglage initial, une nouvelle production utilise de nouveau le fournisseur d'origine.
- [ ] **P7-C3** : l'utilisateur change le réglage du fournisseur de script en configuration puis lance une production, le script produit provient du nouveau fournisseur sans aucune autre modification du parcours.
- [ ] **P7-C4** : l'utilisateur change le réglage du fournisseur de voix en configuration puis lance une production, la voix produite provient du nouveau fournisseur sans aucune autre modification du parcours.

## Bloquée par

- Phase 6.

---

## Phase 8 : Visuels concrets et ajustements UX

**User stories** : aucune nouvelle dans `docs/PRD.md` — retenu suite au retour de recette (Phase 6/7) et à l'observation « objets inventés hors sujet » (voir Observations non planifiées).

### Ce qu'on livre

La consigne donnée au fournisseur de script décrit, pour chaque plan, un seul objet concret et simple lié au sujet — plus un pictogramme abstrait ni une forme géométrique — avec des exemples volontairement variés (cuisine, voyage, sport…) pour éviter que le modèle ne recopie le même objet sur tous les plans, et toujours parmi des objets qui ne portent jamais de texte. Le gabarit d'image reste cohérent avec cette consigne, pour fal.ai comme pour OpenAI (Phase 7). Par ailleurs, le message de reprise reste lisible même avec de nombreux anciens essais dans le dossier de travail, et une confirmation explicite est demandée avant d'activer « tout accepter » pendant la validation des images.

### Critères d'acceptation

- [ ] **P8-C1** : chaque ligne VISUEL du script décrit un seul objet concret et simple lié au sujet du plan, jamais un pictogramme abstrait, un bloc, une flèche, une loupe ou un connecteur.
- [ ] **P8-C2** : le gabarit d'image (fal.ai et OpenAI) ne redemande plus de formes géométriques ni de pictogrammes abstraits, et reste cohérent avec la consigne VISUEL.
- [ ] **P8-C3** : la consigne VISUEL ne cite, même en exemple, aucun objet qui porte du texte (écran, panneau, calculatrice, document, livre...), conformément à l'invariant de la Phase 1.
- [ ] **P8-C4** : avec plusieurs dossiers inachevés pour un même sujet, seuls ceux de moins de 7 jours (configurable) sont comptés et annoncés, sans changer le choix du dossier le plus récent.
- [ ] **P8-C5** : taper « tout accepter » pendant la validation des images affiche un message expliquant la conséquence et demande de taper « oui » pour confirmer ; toute autre réponse revient à la validation image par image.

## Bloquée par

- Phase 7.

---

## Phase 9 : Sous-titres — option sans sous-titres, position réglable et styles réutilisables

**User stories** : aucune dans `docs/PRD.md` actuel — retenu suite au retour de recette sur la lisibilité des sous-titres (Phase 1).

> Le découpage en segments de 2 lignes et la séparation image/sous-titre (test réel du 2026-12-05, 60 s) sont désormais couverts par la Phase 4. Cette phase ajoute l'option sans sous-titres, la position réglable et les styles réutilisables, par-dessus la séparation de zones déjà livrée en Phase 4.

### Ce qu'on livre

L'utilisateur peut désactiver complètement les sous-titres pour une production (l'image occupe alors tout le cadre). Quand les sous-titres sont actifs, leur position verticale devient un réglage par vidéo (et non plus seulement une valeur par défaut globale), modifiable au lancement. Le style du sous-titre (police, taille de texte, couleur, apparence du bandeau) est regroupé en styles réutilisables, choisis par l'utilisateur à chaque vidéo plutôt que fixés en dur.

### Critères d'acceptation

- [ ] **P9-C1** : l'utilisateur désactive les sous-titres pour une production, la vidéo produite affiche l'image en plein cadre, sans bandeau ni texte incrusté.
- [ ] **P9-C2** : l'utilisateur ne précise rien, le comportement reste celui des phases précédentes (sous-titres actifs, marge basse par défaut).
- [ ] **P9-C3** : l'utilisateur lance une production en précisant une position de sous-titres différente de la valeur par défaut, le bandeau apparaît à la position demandée dans la vidéo produite.
- [ ] **P9-C4** : l'utilisateur consulte la liste des styles de sous-titres disponibles, il voit une liste courte et lisible de styles nommés.
- [ ] **P9-C5** : l'utilisateur choisit un style différent du style par défaut, la vidéo produite porte visiblement la police, la taille, la couleur et l'apparence de bandeau de ce style.
- [ ] **P9-C6** : chaque ligne VISUEL décrit un objet mentionné ou clairement suggéré par le texte du plan correspondant, choisi parmi des catégories (ustensile, vêtement, accessoire, outil, aliment, instrument de musique, plante, moyen de transport…) plutôt que recopié depuis une phrase d'exemple complète.
- [ ] **P9-C7** : la bande grise entre l'image et la zone sous-titre avec les images OpenAI est qualifiée ; si c'est un défaut de mise en page corrigeable simplement sans changer le rendu des images à couleur dominante (Flux), elle est corrigée.
- [ ] **P9-C8** : à la fin d'une production utilisant OpenAI pour les images, un rappel d'une ligne invite à cocher « contenu généré par IA » dans YouTube Studio.

### Invariants

- Aucun sous-titre n'excède 2 lignes (hérité de la Phase 4).
- L'image n'est jamais rognée ni déformée, avec ou sans sous-titres (hérité de la Phase 4).
- Position réglable limitée à haut/bas : les zones image et sous-titre ne se chevauchent jamais, quelle que soit la position choisie (hérité de la Phase 4).

## Bloquée par

- Phase 8.

---

## Phase 10 : mouvement des images + musique de fond

**User stories** : 10, 11, 12

### Ce qu'on livre

A. **Mouvement des images (effet Ken Burns)** : chaque image est animée d'un zoom lent (~8 % sur la durée du plan), avec moviepy — aucun appel fournisseur, donc aucun coût supplémentaire. Le sens du zoom alterne d'un plan à l'autre (avant / arrière), pas de panoramique. Le mouvement est désactivable par l'option CLI `--sans-mouvement` ; sans précision, il reste actif par défaut. Il reste confiné à la zone image telle que définie par la Phase 4 : il ne déborde jamais dans la zone sous-titre, avec ou sans sous-titres (`--sans-sous-titres`), quelle que soit la position (`--position-sous-titre`) ou le style (`--style-sous-titre`) choisis.

B. **Musique de fond** : une piste est choisie au hasard dans `assets/music` par défaut (actuellement vide), jouée à un volume bas sous la voix (`VOLUME_MUSIQUE = 0.2`, conservé), avec un fondu d'entrée de 1 s et un fondu de sortie de 2 s, en dur. L'option `--musique NOM` impose une piste précise ; l'option `--sans-musique` coupe la musique même si des pistes sont disponibles. Si la piste choisie est plus courte que la vidéo, elle est bouclée (comportement actuel, `AudioLoop`) et le fondu de sortie s'applique à la fin de la vidéo, après la boucle. Seule de la musique choisie et déposée par l'utilisateur est utilisée — musique IA acceptée pour les tests uniquement ; toute publication reste soumise à la vérification des conditions d'usage du fournisseur et à la déclaration IA dans YouTube Studio. `assets/music/LICENCES.md` tient un tableau à colonnes fixes (fichier, titre, auteur, URL, licence, date) avec une ligne par piste présente dans le dossier ; une piste sans ligne correspondante arrête la production avec un message clair, avant l'assemblage de la vidéo. Sans piste dans le dossier (et sans `--musique`), le comportement actuel est inchangé (vidéo produite sans musique, sans erreur — non-régression). Quand une musique est utilisée, un rappel d'une ligne invite à vérifier sa licence avant publication, affiché à chaque vidéo concernée.

> Le zoom lent présent depuis la Phase 1 avait été retiré en Phase 4 pour garder le recadrage de l'image simple et fiable pendant la mise en place de la séparation des zones (voir note de la Phase 4). Cette phase le réintroduit, confiné à la zone image. Le choix d'une piste au hasard et le volume bas sont déjà en place dans le code actuel (`fabrique/music.py`, `VOLUME_MUSIQUE`) ; cette phase ajoute les fondus, le choix explicite (`--musique`/`--sans-musique`) et la traçabilité des licences.

### Décisions de cadrage (2026-12-10)

1. Zoom seul (~8 % sur la durée du plan), alternance zoom avant / zoom arrière d'un plan à l'autre. Pas de panoramique.
2. Piste aléatoire par défaut ; `--musique NOM` pour en choisir une précisément ; `--sans-musique` pour couper.
3. Fondus en dur : 1 s à l'entrée, 2 s à la sortie.
4. `VOLUME_MUSIQUE = 0.2` conservé pour l'instant.
5. Boucle conservée en secours si la piste est plus courte que la vidéo ; fondu de sortie appliqué à la fin de la vidéo (après la boucle).
6. `LICENCES.md` au format tableau imposé (fichier, titre, auteur, URL, licence, date). Un test vérifie que chaque piste a sa ligne. Piste absente de `LICENCES.md` : arrêt avec un message clair en français, aucune vidéo produite.
7. Rappel de vérification de licence : une ligne à chaque vidéo produite avec musique.

### Critères d'acceptation

- [ ] **P10-C1** : une vidéo produite sans précision affiche un zoom lent (~8 %) sur chaque image, sur toute sa durée à l'écran, dont le sens alterne d'un plan à l'autre.
- [ ] **P10-C2** : l'utilisateur lance une production avec `--sans-mouvement`, les images restent fixes dans la vidéo produite.
- [ ] **P10-C3** : avec le mouvement actif, la zone image reste dans sa zone (jamais rognée, jamais débordante) et la zone sous-titre n'est jamais affectée — vérifié avec sous-titres actifs (position haut et bas, les deux styles) et avec `--sans-sous-titres`.
- [ ] **P10-C4** : l'utilisateur dépose des morceaux libres de droits référencés dans `LICENCES.md` dans `assets/music`, sans autre précision, la vidéo produite contient une de ces pistes en fond, à un volume nettement sous la voix, avec un fondu d'entrée (1 s) et un fondu de sortie (2 s) audibles.
- [ ] **P10-C5** : l'utilisateur précise `--musique NOM`, la vidéo produite contient cette piste précise, pas une autre.
- [ ] **P10-C6** : l'utilisateur précise `--sans-musique` alors que des pistes existent dans `assets/music`, la vidéo produite ne contient aucune musique.
- [ ] **P10-C7** : une piste plus courte que la vidéo est bouclée pour couvrir toute sa durée, et le fondu de sortie reste audible à la toute fin, sans à-coup.
- [ ] **P10-C8** : `assets/music/LICENCES.md` liste, pour chaque piste présente dans le dossier, une ligne avec fichier, titre, auteur, URL, licence et date ; une piste présente sans ligne correspondante arrête la production avant l'assemblage, avec un message clair en français, sans produire de vidéo.
- [ ] **P10-C9** : aucun morceau déposé (et pas de `--musique`), la vidéo se produit normalement, sans musique, sans erreur — comportement identique à avant cette phase.
- [ ] **P10-C10** : quand une musique est utilisée dans la vidéo produite, un rappel d'une ligne invite à vérifier sa licence avant publication.

### Invariants

- Le mouvement d'image ne déborde jamais de la zone image, quelle que soit la combinaison sous-titres actifs/inactifs, position, style (hérité de la Phase 4).
- Aucune musique n'est générée automatiquement par l'outil ; seules des pistes déposées par l'utilisateur et référencées dans `LICENCES.md` sont utilisées — musique IA acceptée pour les tests uniquement, jamais garantie publiable sans vérification (hérité du PRD).

## Bloquée par

- Phase 9.

---

## Observations non planifiées

> Constatées en recette réelle, pas encore rattachées à une phase ni un critère — à qualifier via `/investigue` avant d'être planifiées.

- **Images avec texte/chiffres/logo parasites** (test réel du 2026-12-05, Phase 2, 60 s ; reconfirmé le 2026-12-06, Phase 4, 35 s) — **corrigé et reconfirmé par un nouvel essai réel du 2026-12-06 (branche `feat/images-propres`, 33 s)** : plus aucun texte, chiffre ni logo sur les 4 images produites. Cause racine confirmée : la consigne VISUEL et le gabarit d'image nommaient des objets dont l'essence porte du texte (« écran », « document », « facture »…) ; retirés (voir invariants Phase 1).
- **Objets inventés hors sujet** (reconfirmé le 2026-12-06 sur le même essai réel, après le correctif ci-dessus) : le modèle remplace parfois un pictogramme demandé par un objet non lié au sujet — ex. VISUEL « pictogramme de coche verte » rendu comme une voiture, VISUEL « loupe » rendu comme un tube/cylindre. Aucun VISUEL ne mentionne ces objets : ce n'est pas un défaut de consigne, c'est une **limite connue de Flux schnell** (modèle distillé pour la vitesse, adhérence au prompt limitée, pas de `negative_prompt` disponible pour les exclure explicitement). **Décision (2026-12-06) : pas d'OCR, pas de correctif de prompt supplémentaire pour ce défaut — la validation humaine (refus + régénération, déjà en place) suffit à l'arrêter avant l'assemblage.** Un modèle plus fidèle (Flux dev, ~8,3× plus cher — voir investigation du 2026-12-06) reste une option à revoir seulement si le budget de 0,20 €/vidéo évolue ; non retenue pour l'instant. **Phase 8 (P8-C1/C2) change d'approche** : objets concrets plutôt qu'abstraits, sur l'hypothèse qu'un nom commun est plus facile à rendre fidèlement pour Flux schnell qu'un pictogramme — à confirmer par un essai réel, pas garanti par construction. **Essai réel du 2026-12-09 (Flux schnell, Phase 8)** : hypothèse non confirmée — un faux texte est quand même apparu une fois dans une image malgré la consigne « sans texte » (refusée à la validation humaine), et Flux n'a jamais rendu une coupelle de sel reconnaissable en 3 essais sur ce même VISUEL. L'objet concret ne garantit donc pas une meilleure fidélité pour tous les objets ; pas encore qualifié via `/investigue`. **Essai réel du 2026-12-10 (Flux schnell, Phase 9)** : toujours irrégulier sur les objets précis après le passage aux catégories de la Phase 9 — ex. VISUEL « une salière » rendu comme une casserole. Confirme que cette limite touche aussi les objets concrets, pas seulement les anciens pictogrammes abstraits ; pas encore qualifié via `/investigue`.
- **Flux écrit du faux texte sur les objets à panneau de commandes** (essai réel du 2026-12-10, Phase 9) : des objets concrets comme une plaque de cuisson ou un four, qui portent un panneau de commandes (boutons, afficheur), ont produit du texte déformé dans l'image — même défaut que les anciens objets porteurs de texte (écran, document, facture...), mais pour des objets concrets non explicitement bannis par la consigne VISUEL ou le gabarit d'image. À éviter dans les futurs choix d'objet/catégorie pour le VISUEL ; pas encore qualifié via `/investigue` ni ajouté à la liste d'exclusion existante.
- **Rendu OpenAI (gpt-image-2) fidèle mais hors style maison** (essai réel du 2026-12-09, Phase 8) : les visuels concrets testés sont rendus fidèlement (2/2), mais dans un style photoréaliste, sans respecter la consigne « illustration plate » du gabarit. À décider : adopter OpenAI malgré cet écart de style, ou garder fal.ai par défaut pour le style maison malgré sa moindre fidélité constatée ci-dessus. Pas encore qualifié via `/investigue`, aucune décision prise.
- **Fine bande grise entre l'image et la zone sous-titre avec les images OpenAI** (essai réel du 2026-12-09, Phase 8) : le format d'image OpenAI (`TAILLE_OPENAI`, ratio différent de fal.ai) laisse apparaître une fine bande gris foncé entre l'image contenue dans sa zone (Phase 4, contain-fit) et la zone sous-titre. **Traité par P9-C7** (couleur moyenne du bord de l'image plutôt qu'un gris fixe) **et confirmé corrigé par un essai réel du 2026-12-10** : plus de bande grise visible. Le même essai a aussi validé en conditions réelles `--sans-sous-titres` et le style « contraste » en position haute (P9-C1/C3/C5).
- **Visuels recopiés depuis les exemples de la consigne** (essais réels, Phase 9) : Haiku recopie une des phrases d'exemple complètes de la consigne VISUEL de la Phase 8 (ex. « une tasse de café fumante posée sur un plan de travail ») même quand le texte du plan parle d'autre chose, au lieu de s'en inspirer. **Traité par P9-C6** (catégories au lieu de phrases complètes recopiables, objet exigé lié au texte du plan).
- **Signaler la raison d'un refus d'image** (amélioration possible) : aujourd'hui, refuser une image lors de la validation humaine n'enregistre pas pourquoi (objet inventé hors sujet, texte/logo parasite, autre). Consigner cette raison aiderait à quantifier la fréquence du défaut ci-dessus dans la durée.
- **Message « N dossiers inachevés trouvés » bruyant avec d'anciens essais** (constaté le 2026-12-06, Phase 5, essais réels de reprise) : `trouver_dossiers_pour_sujet` retrouve tous les dossiers inachevés pour un sujet, y compris de vieux essais de développement jamais nettoyés — le message annonçant combien de dossiers correspondent devient bruyant/peu lisible une fois `output/` chargé d'historique. Amélioration possible à prévoir plus tard : ignorer les dossiers inachevés au-delà d'une certaine ancienneté, ou ne compter que ceux du jour, sans changer le choix du plus récent (déjà correct). **Traité par P8-C4** (fenêtre de 7 jours configurable).
- **Rendu plus lent avec le mouvement Ken Burns** (essai réel du 2026-12-10, Phase 10) : le rendu local avec zoom est environ 1,9 fois plus lent que sans zoom (31 s contre 60 s pour 9 s de vidéo, mesure locale, aucun coût API). Coût CPU connu et accepté pour l'instant ; à surveiller si les productions s'allongent nettement (durées visées plus longues, plus de plans).
- **Flux ajoute parfois une fausse signature d'illustrateur sur les images** (essai réel du 2026-12-10, Phase 10, 2 cas en une session) : un élément visuel ressemblant à une signature d'artiste apparaît sur certaines images, sans rapport avec le VISUEL demandé — même famille de défaut que le texte/logo parasite déjà connu (voir ci-dessus), mais une variante distincte (signature, pas un mot ou un chiffre lisible). Piste d'amélioration possible : étendre le gabarit d'image pour l'exclure explicitement. Pas encore qualifié via `/investigue`, traitement volontairement reporté à une phase ultérieure, pas en cours.
- **Marge latérale des sous-titres parfois serrée sur la 2e ligne** (essai réel du 2026-12-10, Phase 10) : sur certains sous-titres de 2 lignes, la marge latérale restante paraît serrée sur la seconde ligne. Sans impact constaté sur la lisibilité à ce stade ; à surveiller lors des prochains essais réels.
- **« tout accepter » tapé par erreur à la place de « accepter »** (constaté le 2026-12-07, Phase 6, test réel) : pendant la validation d'une image, taper « tout accepter » au lieu de « accepter » valide d'un coup l'image courante et toutes les suivantes sans possibilité de revenir en arrière — un risque de faute de frappe qui saute la validation humaine sur des images jamais vues. Amélioration possible à prévoir plus tard : redemander une confirmation explicite avant d'activer « tout accepter » (ex. retaper « tout accepter » une seconde fois, ou un message intermédiaire « sûr ? »), sans toucher à la validation image par image existante. **Traité par P8-C5** (message explicite + confirmation par « oui »).
