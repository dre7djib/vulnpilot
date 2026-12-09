# ADR 0001 - Ollama tourne sur le Mac, hors de Docker Compose

- Date : 2026-12-09
- Statut : accepté

## Contexte
Le jalon tourne sans clé API, avec des modèles locaux via Ollama. La machine de développement est un Mac Apple Silicon. Sur Mac, Docker s'exécute dans une machine virtuelle Linux qui n'a pas accès au GPU Apple (Metal).

## Décision
Ollama est lancé directement sur le Mac (`ollama serve`). Les conteneurs du compose l'appellent via `http://host.docker.internal:11434` (variable `OLLAMA_BASE_URL`).

## Conséquences
- Inférence accélérée par le GPU : plusieurs fois plus rapide qu'un Ollama en conteneur sur CPU.
- `docker compose up` ne suffit pas seul : il faut aussi `ollama serve` et les modèles téléchargés (`ollama pull bge-m3`, `ollama pull qwen3:8b`). Le README le dit en première étape.
- Sur une machine Linux avec GPU NVIDIA, on pourrait ajouter un service `ollama` au compose sans toucher au code, puisque seule l'URL change.
