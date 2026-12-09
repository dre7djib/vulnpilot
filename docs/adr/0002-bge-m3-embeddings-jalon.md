# ADR 0002 - bge-m3 comme modèle d'embeddings du jalon

- Date : 2026-12-09
- Statut : accepté pour le jalon ; à rejouer au benchmark des embeddings (étape 1)

## Contexte
Le corpus mélange français (ANSSI, documents internes) et anglais (NIST, CISA). Les questions sont posées en français. L'index HNSW de pgvector sur le type `vector` est limité à 2 000 dimensions. Pas de clé API.

## Décision
bge-m3 via Ollama : multilingue, 1 024 dimensions, contexte de 8 192 tokens, gratuit et local.

## Conséquences
- Compatible HNSW (1 024 < 2 000).
- Les deux autres candidats de la fiche (text-embedding-3-small, multilingual-e5-large) seront comparés à l'étape 1 sur le même jeu de test.
