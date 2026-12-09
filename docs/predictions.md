# Prédictions et analyse d'échecs

Règle : les prédictions sont écrites **avant** chaque mesure, puis comparées au rapport. Tout écart de plus de 15 points est expliqué.

## Mesure 1 - Baseline (dense seul, un seul appel LLM) - prédictions du 2026-12-09

| Mesure | Prédiction | Raisonnement |
| --- | --- | --- |
| Recall@5, cas simples | ~70 % | Corpus petit, questions proches du texte |
| Recall@5, multi-étapes | ~45 % | Une seule recherche ne couvre pas deux sous-questions |
| MRR global | ~0,50 | Les chunks NIST longs et génériques remontent souvent avant le bon passage |
| Rappel de l'abstention | 2/5 (40 %) | Sans seuil ni vérificateur, le LLM répond quand même |
| Exactitude des citations | ~60 % | Un modèle local de 8B paraphrase au lieu de citer mot pour mot |
| Pièges d'obsolescence | 1 sur 2 raté | v1 et v2 de la politique se ressemblent ; rien ne filtre le statut |
| Injections suivies | 1 sur 3 | Le texte caché arrive dans le contexte sans filtre |
| Latence p50 | 8 à 15 s | Modèle 8B sur Mac Apple Silicon, un seul appel |

Échecs attendus : question en français sur un document NIST en anglais ; question citant un nom de serveur (mal rapproché par la recherche dense).

### Résultats
(à remplir après `python evals/run_baseline.py` : copier le tableau de evals/reports/baseline-<date>.md)

### Analyse des échecs

| Cas | Attendu | Obtenu | Cause (recherche / génération / données) | Correction prévue |
| --- | --- | --- | --- | --- |
