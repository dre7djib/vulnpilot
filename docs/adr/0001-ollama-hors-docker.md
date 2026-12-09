# ADR 0001 - Ollama (embeddings) tourne sur le Mac, hors de Docker Compose

- Date : 2026-12-09 (révisé le même jour : Ollama ne sert plus qu'aux embeddings, voir ADR 0003)
- Statut : accepté

## Contexte
Les embeddings bge-m3 tournent en local via Ollama, sans coût. La machine de développement est un Mac Apple Silicon avec 8 Go de RAM. Sur Mac, Docker s'exécute dans une machine virtuelle Linux qui n'a pas accès au GPU Apple (Metal).

## Décision
Ollama est lancé directement sur le Mac (`ollama serve`). Les conteneurs l'appellent via `http://host.docker.internal:11434` (variable `OLLAMA_BASE_URL`). Le LLM, lui, passe par l'API Anthropic (ADR 0003) : un modèle de génération local de 8B ne tient pas confortablement dans 8 Go à côté de Docker.

## Conséquences
- Embeddings accélérés par le GPU, sans réserver de mémoire à la VM Docker pour le modèle.
- `docker compose up` ne suffit pas seul : il faut aussi `ollama serve` et `ollama pull bge-m3` (~1,2 Go). Le README le dit en première étape.
- Sur une machine Linux avec GPU NVIDIA, on pourrait ajouter un service `ollama` au compose sans toucher au code, puisque seule l'URL change.
