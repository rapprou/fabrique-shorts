# PRD — Fabrique à shorts

## Problème

Il a régulièrement besoin d'une vidéo verticale courte : pour illustrer une idée, pour montrer à un client ce qu'une chaîne de production automatisée sait faire. À chaque fois, le trajet entre l'idée et la vidéo est disproportionné — écrire un script, trouver des visuels, enregistrer une voix, caler une musique, monter le tout. Le besoin est occasionnel, donc rien ne justifie d'apprendre un logiciel de montage ni d'y consacrer une soirée, et c'est précisément pour ça que les vidéos ne se font pas.

Des fabriques de shorts automatisées existent, mais elles supposent un abonnement, une machine graphique louée à l'heure et une infrastructure à entretenir : hors de proportion pour quelques vidéos par mois, et impossible à montrer sereinement à un client.

## Solution

Il donne un sujet en une phrase. L'outil écrit le script, le lui soumet pour lecture, puis enchaîne seul la voix off, les images, les sous-titres et la musique, et dépose une vidéo verticale prête à être montrée ou publiée.

Un seul point d'arrêt, placé là où ça compte : le script. Il le valide, le fait réécrire ou renonce — avant que la moindre image ou seconde de voix ait été produite. Ensuite il n'a plus rien à faire qu'attendre moins de cinq minutes.

Tout ce que la fabrique produit reste visible dans un dossier dédié à cette vidéo. Une panne au milieu du parcours ne coûte rien : relancer reprend là où ça s'est arrêté. Une image ratée se remplace à la main avant de relancer le rendu.

## Utilisateur cible

Développeur indépendant, à l'aise en ligne de commande, qui travaille sur sa propre machine. Il produit quelques vidéos par mois, sans calendrier de publication : tantôt pour son propre compte, tantôt en direct ou juste avant un rendez-vous client pour démontrer ce qu'une chaîne automatisée permet. Il parle français, s'adressera plus tard à un public hispanophone. Il tient à comprendre et à garder la main sur chaque étape, à ne pas dépendre d'un fournisseur unique, et à ne rien montrer à un client dont les droits d'usage seraient douteux.

## User Stories

1. En tant qu'utilisateur, je veux lancer une production en donnant un sujet en une phrase, afin d'obtenir une vidéo sans avoir à préparer quoi que ce soit d'autre.
2. En tant qu'utilisateur, je veux lire le script proposé avant toute production, afin de ne pas dépenser de voix ni d'images sur un texte que je vais jeter.
3. En tant qu'utilisateur, je veux demander la réécriture du script autant de fois que nécessaire, afin d'arriver à un texte satisfaisant sans relancer toute la commande.
4. En tant qu'utilisateur, je veux pouvoir renoncer après lecture du script, afin de ne rien payer quand le sujet ne donne rien d'intéressant.
5. En tant qu'utilisateur, je veux régler la durée visée au lancement, afin d'adapter la vidéo à un sujet plus dense ou plus bref que la normale.
6. En tant qu'utilisateur, je veux choisir la voix off au lancement, afin de changer le ton d'une vidéo à l'autre et de varier mes démonstrations.
7. En tant qu'utilisateur, je veux consulter la liste des voix disponibles, afin de choisir sans avoir à deviner un identifiant.
8. En tant qu'utilisateur, je veux que la langue du script et de la voix soit configurable, afin de produire plus tard en espagnol sans changer d'outil.
9. En tant qu'utilisateur, je veux des sous-titres incrustés sur chaque vidéo sans avoir à les demander, afin qu'elle reste compréhensible son coupé.
10. En tant qu'utilisateur, je veux une image par phrase du script, animée d'un léger mouvement, afin que la vidéo ne soit pas un diaporama figé.
11. En tant qu'utilisateur, je veux une musique de fond prise dans mes propres morceaux, à un volume qui ne couvre pas la voix, afin de maîtriser le ton et les droits.
12. En tant qu'utilisateur, je veux que la vidéo se produise quand même si je n'ai déposé aucun morceau, afin de ne pas être bloqué au premier essai.
13. En tant qu'utilisateur, je veux suivre l'avancement des étapes pendant la production, afin de savoir si l'outil travaille ou s'il est coincé.
14. En tant qu'utilisateur, je veux relancer la production sur le même sujet après une panne, même un autre jour, et reprendre où ça s'est arrêté, afin de ne pas repayer ce qui est déjà produit.
15. En tant qu'utilisateur, je veux retrouver dans un dossier dédié le script, la voix, les images et la musique d'une vidéo, afin de pouvoir inspecter ou réutiliser chaque pièce.
16. En tant qu'utilisateur, je veux remplacer une image ratée par la mienne et relancer, afin de corriger un plan sans tout refaire.
17. En tant qu'utilisateur, je veux connaître à la fin l'emplacement de la vidéo produite, afin de la montrer ou de la publier immédiatement.
18. En tant qu'utilisateur, je veux connaître le coût de la vidéo que je viens de produire, afin de vérifier qu'il reste dans mon budget par vidéo.
19. En tant qu'utilisateur, je veux un message explicite quand une clé d'accès manque ou est invalide, afin de corriger ma configuration sans lire le code.
20. En tant qu'utilisateur, je veux un message explicite quand un fournisseur est indisponible ou que mon quota est épuisé, afin de savoir qu'il faut réessayer plus tard.
21. En tant qu'utilisateur, je veux être averti si mon sujet est vide ou trop vague pour écrire un script, afin de le reformuler au lieu d'obtenir une vidéo creuse.
22. En tant qu'utilisateur, je veux pouvoir changer de fournisseur de script, de voix ou d'images par configuration, afin de ne pas être prisonnier d'un prix ou d'une panne.
23. En tant qu'utilisateur, je veux lancer plusieurs sujets dans la journée sans que leurs fichiers se mélangent, afin de ne pas écraser une vidéo précédente.
24. En tant qu'utilisateur, je veux que les voix, images et musiques utilisées soient libres d'usage commercial, afin de montrer une vidéo à un client sans arrière-pensée.
25. En tant qu'utilisateur, je veux être averti de ce qui sera régénéré — et donc repayé — si je change la voix, la durée ou la langue en relançant une production déjà commencée, afin de ne pas dépenser sans le savoir.
26. En tant qu'utilisateur, je veux qu'une vidéo déjà terminée ne soit jamais écrasée par une relance involontaire, afin de ne pas perdre un résultat satisfaisant.

## Critères de succès

1. Depuis un sujet d'une phrase, une vidéo verticale lisible est produite sans aucune autre intervention que la validation du script.
2. Le script s'affiche et attend une réponse en moins de 30 secondes après le lancement.
3. Après validation du script, le fichier vidéo existe en moins de 5 minutes.
4. La vidéo produite est au format vertical 9:16 et porte des sous-titres incrustés sur toute sa durée.
5. La durée de la vidéo s'écarte de la durée demandée de moins de 5 secondes, ou de moins de 10 % si cet écart est plus grand que 5 secondes.
6. Le coût facturé par les fournisseurs externes pour une vidéo de durée nominale est inférieur ou égal à 0,20 €, et le montant est affiché à la fin de la production.
7. La voix off est intelligible et synchronisée avec les sous-titres, sans décalage perceptible en fin de vidéo.
8. Interrompre la production en cours puis relancer le même sujet, y compris un autre jour, aboutit à la vidéo finale sans régénérer le script, la voix ni les images déjà produits.
9. Supprimer une image du dossier de travail puis relancer régénère cette seule image.
10. Lancer la production sans aucun morceau de musique déposé aboutit tout de même à une vidéo, voix et sous-titres intacts.
11. Lancer la production avec une clé d'accès absente affiche le nom du réglage manquant et s'arrête sans rien facturer.
12. Deux productions lancées le même jour sur deux sujets différents donnent deux vidéos distinctes, aucun fichier de l'une n'étant écrasé par l'autre.
13. Changer la voix demandée produit une vidéo dont la voix est audiblement différente.
14. Le prix unitaire de chaque fournisseur retenu est traçable jusqu'à sa documentation officielle.
15. Relancer une production déjà terminée sans rien changer ne régénère rien et n'écrase pas la vidéo existante.
16. Relancer une production inachevée en changeant la voix, la durée ou la langue affiche d'abord ce qui va être régénéré, et attend confirmation avant de dépenser quoi que ce soit.

## Hors périmètre

- Publication automatique sur une plateforme vidéo, connexion de comptes, planification de publications.
- Génération de titres, descriptions, hashtags ou vignettes.
- Interface web, dans cette première version.
- Scènes animées en trois dimensions, personnages, avatars parlants.
- Location de machines graphiques à l'heure, ou tout serveur de rendu dédié à la production vidéo. Les appels à des API en ligne pour le script, la voix et les images restent autorisés et attendus.
- Bascule automatique vers un fournisseur de secours ou un mode de rendu de secours en cas de panne, dans cette première version.
- Plans issus de banques de vidéos ou d'images d'archive.
- Musique générée automatiquement.
- Montage manuel : découpage, timeline, réordonnancement des plans, transitions au choix.
- Plusieurs voix ou dialogues dans une même vidéo.
- Clonage de voix, voix personnalisée.
- Transformation de contenu existant (article, cours, note) en vidéo.
- Vidéos de plus d'une minute, format horizontal ou carré.
- Sous-titres livrés en fichier séparé, traduction des sous-titres.
- Plusieurs utilisateurs, comptes, authentification.
- Mesure d'audience ou de performance des vidéos publiées.
- Reprise du code, de l'installation ou de l'architecture du projet cité en référence.

## Décisions d'implémentation

- **Entrée** : un sujet en texte libre d'une phrase, passé au lancement. Un sujet vide est refusé avec un message ; un sujet jugé trop vague pour écrire un script donne lieu à un refus explicite plutôt qu'à une vidéo creuse.
- **Point d'arrêt unique** : le script s'affiche en entier, découpé en plans numérotés ; trois réponses possibles — valider, réécrire, abandonner. Aucune autre interruption ensuite.
- **Durée** : 30 secondes par défaut, réglable au lancement entre 15 et 60 secondes. Le nombre de plans en découle, environ un plan toutes les 4 secondes.
- **Format** : vertical 9:16, une seule définition, sous-titres toujours incrustés, jamais optionnels.
- **Images** : une image par plan, cadrée en vertical, animée d'un lent zoom ou panoramique. Le style visuel reste cohérent d'un plan à l'autre au sein d'une même vidéo.
- **Voix** : français par défaut, langue configurable. Une voix par défaut, remplaçable au lancement par l'une des voix d'une liste courte que l'outil sait afficher.
- **Musique** : prise au hasard parmi les morceaux que l'utilisateur a déposés, en fond, nettement sous la voix, avec une ouverture et une fermeture en fondu. Aucun morceau déposé : la vidéo se fait sans musique, avec un simple avertissement.
- **Dossier de travail** : un dossier par vidéo, nommé d'après la date et le sujet, contenant script, voix, images, musique retenue et vidéo finale. Rien n'est effacé après la production.
- **Reprise** : relancer la production sur le même sujet reprend le parcours inachevé — même un autre jour — en réutilisant tout ce qui est déjà présent dans le dossier de travail et ne produit que ce qui manque. Une vidéo déjà terminée n'est jamais écrasée par une relance.
- **Changement de réglage à la relance** : si la voix, la durée ou la langue demandée diffère de celle du dossier de travail existant, l'outil annonce ce qui va être régénéré — donc repayé — avant de poursuivre, et attend confirmation.
- **Avancement** : chaque étape annonce son début et sa fin, avec le numéro du plan en cours pendant la génération des images et de la voix.
- **Fin de production** : l'emplacement de la vidéo, sa durée réelle et le coût facturé sont affichés en clair.
- **Erreurs** : un réglage manquant est nommé et la production s'arrête avant toute dépense. Une panne d'un fournisseur (script, voix ou images) affiche un message clair, arrête proprement la production à l'étape en cours, et laisse le dossier de travail en l'état pour une reprise ultérieure. Aucune bascule automatique vers un autre fournisseur ni vers un rendu de secours en v1. Aucune trace technique brute n'est montrée par défaut.
- **Fournisseurs** : le fournisseur de script, celui de voix et celui d'images sont chacun désignés par configuration, remplaçables individuellement sans toucher au reste du parcours.

## Notes complémentaires

**Contraintes de coût.** Budget cible 0,20 € maximum par vidéo, idéalement nul. Chaque fournisseur retenu doit avoir un prix vérifié dans sa documentation officielle avant d'être adopté. Attention à ne pas confondre un abonnement conversationnel avec un accès applicatif facturé à l'usage : seul le second entre dans ce budget.

**Droits d'usage.** Voix, images et musique doivent être utilisables en démonstration client. C'est un critère de sélection des fournisseurs, pas une vérification faite au moment de produire.

**Reportable sans regret.** Un mode de rendu de secours « texte animé », sans images, pour produire quand le fournisseur d'images est indisponible ou pour un coût nul. Souhaité, écarté de la première version s'il alourdit la livraison.

**À préserver pour plus tard.** Une petite interface web est envisagée après coup : le moteur de production doit être pilotable autrement que par la ligne de commande sans être réécrit. De même, un déploiement ultérieur sur un serveur distant est prévu, ce qui suppose un environnement d'exécution reproductible dès le départ.

**Dépendances externes.** Un fournisseur d'écriture de script, un fournisseur de synthèse vocale, un fournisseur d'images — chacun un point de panne et une facture potentielle. Le parcours doit tolérer qu'un seul des trois tombe, par un arrêt propre et une reprise possible, sans bascule automatique en v1.

**Référence de principe uniquement.** https://recursos.skilio.com/fabrica-youtube/ — la succession des étapes inspire ce projet ; ni son code, ni sa pile technique, ni son installation ne sont repris.

**Hypothèse à vérifier tôt.** Que la cohérence visuelle entre plans soit atteignable à ce budget reste à prouver : c'est le risque le plus sérieux pour la qualité perçue en démonstration.
