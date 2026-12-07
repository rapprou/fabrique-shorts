# Fournisseurs retenus — prix et droits vérifiés

Document de référence pour le critère P1-C11 de `docs/PLAN.md`. Chaque ligne a été vérifiée sur la page officielle du fournisseur à la date indiquée ; les prix peuvent changer, revérifier avant une dépendance importante à ce document.

## Script — API Anthropic (modèle `claude-haiku-5-5`)

- **Prix** : $0,10 / million de tokens en entrée, $0,50 / million de tokens en sortie (tarif standard, hors cache et hors batch).
- **Source officielle** : https://platform.claude.com/docs/en/about-claude/pricing
- **Date de vérification** : 2026-12-03
- **Droits d'usage commercial** : Anthropic assigne au client la propriété de ses sorties (« Outputs ») et autorise leur usage commercial sur tous les tiers, y compris l'API. L'API est un accès facturé à l'usage, distinct de l'abonnement Claude Pro (qui ne couvre pas l'API).

## Voix — Google Cloud Text-to-Speech (voix Standard)

- **Prix** : $4 / million de caractères, avec 4 millions de caractères gratuits par mois (voix Standard). Les voix WaveNet/Neural2, plus coûteuses ($16 / million, 1 million gratuit par mois), restent une option de configuration possible mais ne sont pas le choix par défaut de la Phase 1.
- **Source officielle** : https://cloud.google.com/text-to-speech/pricing
- **Date de vérification** : 2026-12-03
- **Droits d'usage commercial** : usage commercial explicitement autorisé par les conditions Google Cloud, à l'exception du clonage de la voix d'une personne réelle identifiable.

## Images — fal.ai (modèle Flux schnell)

- **Prix** : $0,003 par mégapixel, facturation arrondie au mégapixel supérieur. Pas d'abonnement ni d'engagement minimum.
- **Source officielle** : https://fal.ai/models/fal-ai/flux/schnell
- **Date de vérification** : 2026-12-03
- **Droits d'usage commercial** : droits d'usage commercial inclus par fal.ai sur les images produites (« commercial usage rights », sorties prêtes à l'usage commercial sans restriction supplémentaire mentionnée).

## Coût total estimé par vidéo (30 s, ~8 plans)

Script (~0,0002 €) + voix (~0 €, sous le quota gratuit mensuel) + images (~0,02-0,03 €) ≈ **0,02-0,03 €**, sous le plafond de 0,20 € par vidéo.

## Fournisseur alternatif — OpenAI (script, voix et images, PLAN Phase 7)

Une seule clé (`OPENAI_API_KEY`) pour les 3 rôles, choisie par configuration (`SCRIPT_PROVIDER` / `VOICE_PROVIDER` / `IMAGE_PROVIDER`), jamais le choix par défaut.

### Script — modèle `gpt-4o-mini`

- **Prix** : $0,15 / million de tokens en entrée, $0,60 / million de tokens en sortie.
- **Source officielle** : https://developers.openai.com/api/docs/pricing
- **Date de vérification** : 2026-12-07

### Voix — modèle `tts-1`

- **Prix** : $15 / million de caractères — même unité de facturation que Google Cloud TTS ($4 / million), ce qui permet de réutiliser directement le même modèle de calcul dans `fabrique/couts.py`.
- **Source officielle** : https://developers.openai.com/api/docs/pricing
- **Date de vérification** : 2026-12-07

### Images — modèle `gpt-image-2`

- **Prix** : $8 / million de tokens en entrée, $30 / million de tokens en sortie — facturation au token, pas au mégapixel comme fal.ai : unité de facturation différente, voir `fabrique/couts.py`.
- **Source officielle** : https://developers.openai.com/api/docs/pricing
- **Date de vérification** : 2026-12-07

### Droits d'usage commercial et sécurité

- OpenAI autorise l'usage commercial des sorties de l'API (conditions de service, API Platform).
- Images : modération intégrée à l'appel (`moderation: "auto"`), équivalente en rôle au filtre `enable_safety_checker`/`has_nsfw_concepts` de fal.ai — un contenu refusé est traité comme une image refusée (régénération automatique bornée), jamais un plantage ni une acceptation silencieuse (voir `fabrique/images.py`, `ImageRefuseeParSecuriteError`).
