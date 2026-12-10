# VulnPilot

Copilote IA multi-agents de gestion des vulnérabilités pour le SOC de Nébula Hébergement, hébergeur fictif.
Projet de fin de parcours Ydays « Copilote IA multi-agents ».

> Données et entreprise fictives. Les documents publics (NIST, ANSSI, CISA) sont utilisés selon leurs licences, listées dans `corpus/sources.yaml`.

## État : jalon 1 (démo sur 20 PDF) terminé, bilan dans `docs/jalon-1.md`

| Étape du jalon | État |
| --- | --- |
| 1. Squelette et `docker compose up` | fait |
| 2. Corpus (20 PDF + manifeste) | fait (URL ANSSI corrigées) |
| 3. Pipeline Dagster raw → curated → index | `raw_documents`, `curated_chunks`, `vector_index` |
| 4. Jeu de test (25 cas vérifiés à la main) | fait |
| 5. Baseline (dense seul, un agent) | fait : `docs/predictions.md` |
| 6. Démo (citation vérifiée, SQLite, approbation, abstention) | fait : outils MCP, graphe, interface, `docs/demo.md` |
| 7. Rendu du jalon | bilan `docs/jalon-1.md`, vidéo à enregistrer |

## Lancer

1. Sur le Mac (hors Docker, voir `docs/adr/0001-ollama-hors-docker.md`) :
   ```
   ollama serve
   ollama pull bge-m3
   ```
2. `cp .env.example .env`, puis remplir la clé Anthropic, Neon, R2 et Langfuse.
3. `docker compose up` : crée (ou remet à zéro) la base simulée, ouvre Dagster sur http://localhost:3000 et l'interface sur http://localhost:8501.

Dans Dagster, matérialiser les 3 assets (*Materialize all*) : téléchargement, découpage, puis index dans Neon. Le bilan (documents obtenus, chunks, taille de la base) s'affiche dans les métadonnées de chaque asset.

Sans Docker : `pip install -e ".[dev]"`, `python data/seed_sqlite.py`, `python scripts/download_corpus.py`.

## Démo

Scénario pas à pas (5 minutes) : `docs/demo.md`. En ligne de commande :
`docker compose exec app python -m agents.cli --user tfaure "La CVE-2024-3094 touche-t-elle nos serveurs ?"`

## Tests

```
pytest
```

Le test d'intégration de l'index tourne si `TEST_DATABASE_URL` pointe vers un Postgres avec pgvector (sinon il est ignoré).

## Organisation

| Dossier | Rôle |
| --- | --- |
| `pipeline/` | Dagster : raw → curated → index |
| `corpus/` | liste des sources (`sources.yaml`) et documents internes fictifs |
| `retrieval/` | recherche (dense, puis lexicale, RRF et reranker codés à la main) |
| `mcp_servers/` | 3 serveurs FastMCP : connaissance, données live, actions |
| `agents/` | graphe LangGraph : superviseur, récupérateur, agent métier, vérificateur |
| `app/` | interface Streamlit |
| `data/` | base SQLite simulée et comptes fictifs |
| `evals/` | jeu de test, métriques codées main, rapports |
| `docs/` | ADR, prédictions et analyse d'échecs, script de démo, bilan du jalon |
