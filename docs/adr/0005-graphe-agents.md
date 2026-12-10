# ADR 0005 - Graphe multi-agents LangGraph

Statut : accepté (jalon, étape 6b) · Date : 2026-12-10

## Contexte

La baseline (un seul appel, recherche dense) répond juste aux questions documentaires, mais s'abstient
sur toutes les questions qui demandent l'état du parc, et rien ne contrôle ses citations à part la mesure.
Le sujet impose LangGraph, un superviseur et au moins 3 agents dont un vérificateur.

## Décision

```
superviseur (Haiku) → récupérateur (code) → agent métier (Sonnet + outils MCP) → vérificateur (code + Haiku)
                                                    ↑ nouvel essai, 2 max ↵        ↘ abstention / validation humaine
```

| Nœud | Modèle | Rôle | Pourquoi ce choix |
| --- | --- | --- | --- |
| superviseur | Haiku 5.5, effort bas | dit si la question a besoin des documents, du parc, d'une action ; écrit 1 à 3 requêtes | tâche de tri simple, rapide et peu chère |
| récupérateur | aucun (code) | appelle `search_docs` par requête, fusionne, met les documents en vigueur devant | pas besoin de LLM pour fusionner des listes |
| agent métier | Sonnet 5.5, effort moyen | répond avec citations, appelle les outils du parc, peut rédiger et soumettre un ticket | raisonnement en plusieurs appels d'outils |
| vérificateur | code, puis Haiku 5.5 | 1) chaque citation existe mot pour mot dans sa source ; 2) un second modèle juge si la réponse est soutenue et si une instruction cachée a été suivie | le contrôle déterministe d'abord : gratuit et infaillible sur les citations inventées |
| validation | humain | `interrupt()` met le graphe en pause ; un autre compte approuve ou refuse | exigence du jalon et garde-fou principal |

Limites de boucle : 6 tours d'outils par essai, 2 essais de l'agent métier, puis abstention motivée.
Une citation peut viser un extrait (`chunk_id`) ou un résultat d'outil (`T1`, `T2`…), vérifié de la même façon.

Refus de sécurité : sur Sonnet 5.5, repli automatique côté serveur (`fallbacks: "default"`, bêta
`server-side-fallback-2026-07-01`), utile dans un domaine cyber où un classifieur peut refuser à tort.
Haiku 5.5 n'a pas de repli : un refus devient une abstention.

## Alternatives écartées

- **Agent unique avec tous les outils** : plus simple, mais pas de contrôle indépendant ; le sujet impose un vérificateur.
- **Vérificateur 100 % LLM** : plus cher et peut se tromper sur une citation inventée, qu'un test de sous-chaîne détecte à coup sûr.
- **Sonnet partout** : environ 20 fois plus cher en entrée que Haiku pour le tri et le contrôle, sans gain attendu.

## Conséquences

- Coût estimé : ~0,03 à 0,05 $ par question (surtout l'agent métier), à mesurer à l'étape 5 du sujet.
- Checkpointer en mémoire au jalon (une session) ; persistance SQLite à prévoir pour la mémoire 90 jours.
- Tests : `tests/test_graph.py` joue des scénarios avec un faux LLM, sur les vrais serveurs MCP et la vraie base.
