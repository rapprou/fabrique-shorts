# Fabrique de shorts

Pipeline Python en ligne de commande qui produit une vidéo verticale (format
Shorts/Reels) à partir d'un simple sujet donné en une phrase : écriture du
script, voix off, images, sous-titres et musique, assemblés automatiquement.
Un seul point d'arrêt, placé là où ça compte — le script est relu et validé
(ou réécrit, ou abandonné) avant qu'une seule image ou seconde de voix ne
soit générée.

## Installation et utilisation

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # renseigner au moins ANTHROPIC_API_KEY, GOOGLE_TTS_API_KEY, FAL_KEY

python -m fabrique.cli --sujet "Pourquoi le café coûte plus cher cet hiver"
```

Autres commandes utiles :

```bash
python -m fabrique.cli --lister-voix
python -m fabrique.cli --lister-styles-sous-titre
python -m fabrique.cli --sujet "..." --duree 45 --langue es --sans-musique
```

## Ce que ça fait

- **Script** : généré puis affiché pour validation humaine (valider / réécrire
  / abandonner) avant tout appel voix ou image.
- **Voix off** et **images** générées par plan, avec reprise automatique
  d'une production interrompue (aucun appel déjà payé n'est refait).
- **Sous-titres** incrustés (position et style réglables, ou désactivables),
  **musique de fond** optionnelle, léger effet de zoom (Ken Burns) sur les
  images.
- **Bilingue** fr / es.
- **Fournisseur alternatif** : Anthropic/Google TTS/fal.ai par défaut,
  bascule possible vers OpenAI pour les trois rôles (script, voix, images),
  par configuration.
- **Coût estimé** affiché à la fin de chaque production (budget indicatif :
  0,20 €/vidéo).

## Hors périmètre (volontairement)

Pas de publication automatique sur une plateforme vidéo, pas de connexion de
comptes ni de planification : l'outil s'arrête à la vidéo prête. Dans ma
pratique, cette étape se fait ensuite à la main via
[Postiz](https://github.com/gitroomhq/postiz-app) (open source, auto-hébergé).

## Tests

```bash
pytest tests/ -q
```

404 tests automatisés, tous les fournisseurs (Anthropic, Google TTS, fal.ai,
OpenAI) mockés : aucun coût ni clé d'API requise pour les faire tourner.

## Note

La succession des étapes (script → voix → images → assemblage) s'inspire de
[ce projet de référence](https://recursos.skilio.com/fabrica-youtube/) ;
ni son code, ni sa pile technique, ni son installation ne sont repris.
