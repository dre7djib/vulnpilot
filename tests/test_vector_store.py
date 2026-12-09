"""Test d'intégration de l'index : nécessite un Postgres avec pgvector (TEST_DATABASE_URL).
Ignoré sinon. Les embeddings sont simulés (vecteurs déterministes), sans Ollama."""
import hashlib
import os

import numpy as np
import pytest

from pipeline.chunking import chunk_pages
from pipeline.embeddings import DIM

pytestmark = pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL absent")


def fake_embed(texts):
    out = []
    for t in texts:
        seed = int(hashlib.sha256(t.encode()).hexdigest()[:8], 16)
        v = np.random.default_rng(seed).normal(size=DIM)
        out.append((v / np.linalg.norm(v)).tolist())
    return out


@pytest.fixture
def conn(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    from pipeline.vector_store import connect, ensure_schema
    c = connect()
    c.execute("DROP TABLE IF EXISTS chunks, documents CASCADE")
    c.commit()
    ensure_schema(c)
    yield c
    c.close()


DOC = {"id": "d1", "title": "T", "source": "internal", "access_scope": "soc", "status": "current", "sha256": "x"}


def test_incremental_sync_and_scope_filter(conn, monkeypatch):
    from pipeline.vector_store import storage_report, sync_chunks, upsert_document
    upsert_document(conn, DOC)
    pages = ["alpha " * 50, "beta " * 50]
    first = sync_chunks(conn, DOC, chunk_pages("d1", pages), fake_embed)
    assert first == {"added": 2, "deleted": 0, "unchanged": 0}
    # page 2 modifiée : 1 chunk remplacé, l'autre n'est pas ré-embeddé
    second = sync_chunks(conn, DOC, chunk_pages("d1", ["alpha " * 50, "gamma " * 50]), fake_embed)
    assert second == {"added": 1, "deleted": 1, "unchanged": 1}
    conn.commit()
    assert storage_report(conn)["chunks_embedding_hnsw"] > 0

    # recherche : le chunk identique à la requête sort premier ; un lecteur « public » ne voit rien
    import retrieval.dense as dense
    monkeypatch.setattr(dense, "embed", fake_embed)
    hits = dense.search("gamma " * 49 + "gamma", scopes=["soc"], k=2)
    assert hits[0].page == 2 and hits[0].score == pytest.approx(1.0, abs=1e-4)
    assert dense.search("gamma", scopes=["public"], k=2) == []
