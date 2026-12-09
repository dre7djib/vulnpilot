# ADR 0003 - LLM via l'API Anthropic : Claude Haiku 5.5 et Sonnet 5.5

- Date : 2026-12-09
- Statut : accepté (remplace un premier choix GPT-5.6 Luna/Terra fait le même jour)

## Contexte
Le Mac de développement a 8 Go de RAM : un LLM local assez bon pour l'appel d'outils et les citations n'y tient pas. Budget LLM : plafond volontaire de 50 €.

## Options comparées (prix par million de tokens, vérifiés le 9 décembre 2026)

| Rôle | OpenAI | Anthropic |
| --- | --- | --- |
| Modèle rapide (superviseur, récupérateur, vérificateur) | gpt-5.6-luna : 0,20 $ / 1,20 $ | claude-haiku-5-5 : 0,10 $ / 0,50 $ |
| Modèle fort (agent métier) | gpt-5.6-terra : 2,00 $ / 12,00 $ | claude-sonnet-5-5 : 2,00 $ / 10,00 $ |
| Question multi-étapes (budgets de l'annexe B) | ~0,047 $ | ~0,040 $ |
| Benchmark réaliste (80 cas × 3 versions) | ~4,40 $ | ~3,40 $ |

## Décision
- `claude-haiku-5-5` : superviseur, récupérateur, vérificateur et baseline.
- `claude-sonnet-5-5` : agent métier seulement, là où la synthèse multi-étapes demande plus de raisonnement.
- Identifiants de modèle exacts, sans suffixe de date.
- Le juge LLM de l'évaluation sera d'une autre famille (par exemple GPT-5.6 Luna), pour éviter qu'un modèle note ses propres réponses.

## Conséquences
- Environ 20 % moins cher que GPT-5.6 sur ce profil ; l'écart absolu reste faible (~1 $ sur le benchmark).
- Sonnet 5.5 a des classifieurs de sécurité (catégorie `cyber` notamment) qui peuvent refuser une demande jugée offensive (`stop_reason: "refusal"`). Le code doit vérifier `stop_reason`, activer le repli côté serveur (`fallbacks`) et la suite adverse mesure aussi les faux refus.
- Haiku 5.5 garde ce prix jusqu'à 100 000 tokens d'entrée par appel ; nos appels restent sous 11 000 (annexe B).
- L'appel LLM passe par une seule fonction, pour pouvoir comparer d'autres modèles au benchmark.

Sources : prix Anthropic (documentation de l'API Claude) ; prix OpenAI https://developers.openai.com/api/docs/models/gpt-5.6-luna.md et https://www.cloudzero.com/blog/gpt-5-6-pricing
