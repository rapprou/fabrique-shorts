# Plan : Fabrique à shorts

> PRD source : `docs/PRD.md`

## Décisions architecturales

Décisions durables qui s'appliquent à toutes les phases :

- **Fournisseurs externes** : chaque fournisseur (script, voix, images) est retenu après vérification de son prix et de ses droits d'usage commercial dans sa documentation officielle. Cette vérification est consignée dans un document de référence du projet avant toute intégration.
- **Fournisseurs configurables** : dès son intégration, chaque fournisseur est sélectionné par un réglage de configuration — même quand une seule option existe au départ — afin de pouvoir en changer sans toucher au reste du parcours.
- **Dossier de travail** : un dossier par vidéo, nommé d'après la date et le sujet, contenant script, voix, images, musique retenue et vidéo finale. Structure fixe dès la phase 1, réutilisée par la logique de reprise en phase 4.
- **Format vidéo** : vertical 9:16, sous-titres incrustés obligatoires sur toute la durée — invariant dès la première vidéo produite, jamais une option.
- **Point d'arrêt unique** : le script est le seul moment d'interruption (valider / réécrire / abandonner) ; aucune génération de voix ou d'image n'a lieu avant validation.
- **Séquencement** : les phases s'enchaînent strictement, chacune bloquée par la précédente — aucun travail en parallèle entre phases.

---

## Phase 1 : Première vidéo bout en bout

**User stories** : 1, 2, 3, 4, 9, 10, 11, 12, 13, 15, 17, 23, 24

### Ce qu'on livre

Depuis un sujet donné en argument, l'outil génère un script découpé en plans, l'affiche pour validation (valider / réécrire / abandonner), puis — une fois validé — produit pour chaque plan une image et une voix off avec la voix par défaut, incruste les sous-titres, ajoute une musique de fond si un morceau est disponible dans le dossier prévu, assemble le tout en vidéo verticale 9:16, et affiche le chemin du fichier produit. Aucun réglage n'est proposé à ce stade : durée fixée à 30 secondes, voix unique, langue française.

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

## Bloquée par

- Aucune — démarrable immédiatement.

---

## Phase 2 : Réglages de voix et de durée

**User stories** : 5, 6, 7

### Ce qu'on livre

Au lancement, l'utilisateur peut consulter la liste des voix disponibles, en choisir une différente de la voix par défaut, et régler la durée visée de la vidéo (entre 15 et 60 secondes). Sans ces réglages, le comportement reste celui de la phase 1.

### Critères d'acceptation

- [ ] **P2-C1** : l'utilisateur demande la liste des voix disponibles, il voit une liste courte et lisible de voix.
- [ ] **P2-C2** : l'utilisateur lance une production avec une voix différente de la voix par défaut, la vidéo produite porte audiblement cette voix.
- [ ] **P2-C3** : l'utilisateur lance une production avec une durée demandée de 60 secondes, la vidéo produite dure entre 48 et 72 secondes.
- [ ] **P2-C4** : l'utilisateur lance une production sans préciser de durée ni de voix, le résultat reste celui de la phase 1 (30 secondes, voix par défaut).

## Bloquée par

- Phase 1.

---

## Phase 3 : Langue configurable

**User stories** : 8

### Ce qu'on livre

Un réglage de langue (français par défaut, espagnol en option) détermine la langue du script généré et celle de la voix synthétisée.

### Critères d'acceptation

- [ ] **P3-C1** : l'utilisateur lance une production en espagnol, le script affiché pour validation est rédigé en espagnol.
- [ ] **P3-C2** : l'utilisateur lance une production en espagnol, la voix off de la vidéo produite est en espagnol.
- [ ] **P3-C3** : l'utilisateur lance une production sans préciser de langue, le script et la voix restent en français.

## Bloquée par

- Phase 2.

---

## Phase 4 : Dossier de travail, reprise et remplacement manuel

**User stories** : 14, 15 (extension), 16, 25, 26

### Ce qu'on livre

Relancer la production sur un sujet déjà commencé reprend le parcours inachevé en réutilisant les fichiers déjà présents dans le dossier de travail, et ne régénère que ce qui manque ou a été supprimé manuellement. Si la voix, la durée ou la langue demandée diffère du dossier existant, l'outil annonce ce qui va être régénéré avant de poursuivre et attend confirmation. Une vidéo déjà terminée n'est jamais écrasée par une relance.

### Critères d'acceptation

- [ ] **P4-C1** : l'utilisateur relance la même commande après une interruption en cours de production (script et voix déjà produits, images manquantes), il voit la production reprendre sans régénérer le script ni la voix déjà produits.
- [ ] **P4-C2** : l'utilisateur supprime un fichier image du dossier de travail et relance, seule cette image est régénérée.
- [ ] **P4-C3** : l'utilisateur relance une production déjà terminée sans rien changer, aucun fichier n'est régénéré et la vidéo existante n'est pas modifiée.
- [ ] **P4-C4** : l'utilisateur relance une production inachevée en demandant une voix, une durée ou une langue différente de celle du dossier existant, il voit un message listant ce qui va être régénéré avant de pouvoir confirmer.
- [ ] **P4-C5** : l'utilisateur refuse la confirmation de régénération, aucun fichier n'est modifié ni aucun fournisseur appelé.

### Invariants

- Un fichier déjà présent dans le dossier de travail n'est jamais régénéré sans changement de réglage ou suppression explicite.

## Bloquée par

- Phase 3.

---

## Phase 5 : Coût affiché et erreurs explicites

**User stories** : 18, 19, 20, 21

### Ce qu'on livre

À la fin d'une production aboutie, le coût facturé par les fournisseurs est affiché. Une clé d'accès manquante, un sujet vide ou trop vague, ou une panne / un quota épuisé d'un fournisseur produisent chacun un message explicite et un arrêt propre, sans dépense superflue, et laissent le dossier de travail exploitable par la reprise de la phase 4.

### Critères d'acceptation

- [ ] **P5-C1** : une production aboutie affiche à la fin le coût total facturé par les fournisseurs pour cette vidéo.
- [ ] **P5-C2** : l'utilisateur lance l'outil avec une clé d'accès manquante, il voit un message nommant le réglage manquant et la production s'arrête avant tout appel de fournisseur.
- [ ] **P5-C3** : l'utilisateur lance l'outil avec un sujet vide, il voit un message de refus et aucune production ne démarre.
- [ ] **P5-C4** : l'utilisateur lance l'outil avec un sujet jugé trop vague, il voit un message de refus expliquant le problème plutôt qu'un script produit quand même.
- [ ] **P5-C5** : un fournisseur retourne une panne ou un quota épuisé en cours de production, l'utilisateur voit un message distinguant explicitement les deux cas, la production s'arrête proprement et le dossier de travail reste en l'état pour une reprise.

## Bloquée par

- Phase 4.

---

## Phase 6 : Remplacement de fournisseur par configuration

**User stories** : 22

### Ce qu'on livre

Le fournisseur de script, de voix ou d'images peut être changé par un réglage de configuration, sans modifier le reste du parcours de production.

### Critères d'acceptation

- [ ] **P6-C1** : l'utilisateur change le réglage du fournisseur d'images en configuration puis lance une production, les images produites proviennent du nouveau fournisseur sans aucune autre modification du parcours.
- [ ] **P6-C2** : l'utilisateur restaure le réglage initial, une nouvelle production utilise de nouveau le fournisseur d'origine.

## Bloquée par

- Phase 5.

---

## Phase 7 : Sous-titres — position réglable et découpage en segments

**User stories** : aucune dans `docs/PRD.md` actuel — retenu suite au retour de recette sur la lisibilité des sous-titres (Phase 1).

### Ce qu'on livre

La position verticale du bandeau de sous-titres devient un réglage par vidéo (et non plus seulement une valeur par défaut globale), modifiable au lancement. Les phrases longues d'un plan sont découpées en plusieurs sous-titres successifs d'au plus 2 lignes chacun, qui s'enchaînent dans le temps pendant la durée du plan, au lieu d'un seul bloc de texte affiché en continu du début à la fin du plan.

### Critères d'acceptation

- [ ] **P7-C1** : l'utilisateur lance une production en précisant une position de sous-titres différente de la valeur par défaut, le bandeau apparaît à la position demandée dans la vidéo produite.
- [ ] **P7-C2** : l'utilisateur lance une production sans préciser de position, le comportement reste celui des phases précédentes (marge basse par défaut).
- [ ] **P7-C3** : pour un plan dont le texte dépasse 2 lignes, la vidéo produite affiche plusieurs sous-titres successifs d'au plus 2 lignes chacun, au lieu d'un seul bloc.
- [ ] **P7-C4** : pour un plan dont le texte tient en 2 lignes ou moins, un seul sous-titre s'affiche sur toute la durée du plan, comme avant.
- [ ] **P7-C5** : sur la durée d'un plan découpé en plusieurs sous-titres, l'ensemble du texte du plan reste lisible en totalité au fil du temps (aucune portion n'est sautée ni répétée).

### Invariants

- Aucun sous-titre n'excède 2 lignes.

## Bloquée par

- Phase 6.
