"""Embeddings bge-m3 via Ollama (1 024 dimensions, ADR 0002)."""
from __future__ import annotations

import os

import httpx

DIM = 1024


TIMEOUT_S = float(os.getenv("EMBEDDING_TIMEOUT", "30"))


def embed(texts: list[str], batch_size: int = 16) -> list[list[float]]:
    base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    model = os.getenv("EMBEDDING_MODEL", "bge-m3")
    vectors: list[list[float]] = []
    try:
        with httpx.Client(timeout=TIMEOUT_S) as client:
            for i in range(0, len(texts), batch_size):
                resp = client.post(f"{base}/api/embed", json={"model": model, "input": texts[i:i + batch_size]})
                resp.raise_for_status()
                vectors.extend(resp.json()["embeddings"])
    except httpx.TimeoutException as exc:
        raise RuntimeError(
            f"Ollama ne répond pas en {TIMEOUT_S:.0f} s ({base}, modèle {model}). "
            "Vérifier `ollama serve` et précharger le modèle : ollama run bge-m3 \"\"") from exc
    except httpx.ConnectError as exc:
        raise RuntimeError(f"Ollama injoignable à {base}. Lancer `ollama serve` sur le Mac.") from exc
    if vectors and len(vectors[0]) != DIM:
        raise ValueError(f"dimension inattendue : {len(vectors[0])} au lieu de {DIM}")
    return vectors
