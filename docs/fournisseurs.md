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
