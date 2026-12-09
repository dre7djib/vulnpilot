"""Recherche dense seule (baseline) : la question est embeddée, puis on prend les k chunks
les plus proches en distance cosinus dans l'index HNSW de Neon.

Le filtre access_scope est appliqué dans la requête SQL, jamais après coup : un chunk
que l'utilisateur n'a pas le droit de voir ne sort jamais de la base.
La baseline ne filtre PAS les documents remplacés (status) : c'est volontaire, pour mesurer
le piège d'obsolescence avant de le corriger.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from pipeline.embeddings import embed
from pipeline.vector_store import connect


@dataclass
class Hit:
    chunk_id: str
    doc_id: str
    page: int
    text: str
    status: str
    score: float  # similarité cosinus, 1 = identique


def search(query: str, scopes: list[str], k: int = 5, ef_search: int = 40) -> list[Hit]:
    vector = np.array(embed([query])[0], dtype=np.float32)
    with connect() as conn:
        conn.execute(f"SET hnsw.ef_search = {int(ef_search)}")
        rows = conn.execute(
            """SELECT chunk_id, doc_id, page, text, status, 1 - (embedding <=> %s) AS score
               FROM chunks
               WHERE access_scope = ANY(%s)
               ORDER BY embedding <=> %s
               LIMIT %s""",
            (vector, scopes, vector, k),
        ).fetchall()
    return [Hit(*row) for row in rows]
