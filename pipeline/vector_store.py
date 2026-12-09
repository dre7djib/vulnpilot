"""Écriture de l'index dans Neon (Postgres + pgvector).

- Table documents : une ligne par document, avec les métadonnées du manifeste.
- Table chunks : texte, page, métadonnées de filtrage (access_scope, status) et vecteur.
- Index HNSW en distance cosinus (m = 16, ef_construction = 64, les valeurs par défaut
  de pgvector) : recherche approximative rapide ; type `vector` limité à 2 000 dimensions,
  bge-m3 en a 1 024.
Mise à jour incrémentale : un chunk déjà présent (même chunk_id, donc même texte) n'est pas
ré-embeddé ; les chunks disparus d'un document sont supprimés.
"""
from __future__ import annotations

import os
from typing import Callable

import numpy as np
import psycopg
from pgvector.psycopg import register_vector

from pipeline.chunking import Chunk
from pipeline.embeddings import DIM

SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS documents (
    doc_id        TEXT PRIMARY KEY,
    title         TEXT NOT NULL,
    source        TEXT NOT NULL,
    url           TEXT,
    license       TEXT,
    lang          TEXT,
    doc_type      TEXT,
    access_scope  TEXT NOT NULL,
    status        TEXT NOT NULL,
    superseded_by TEXT,
    sha256        TEXT NOT NULL,
    ingested_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS chunks (
    chunk_id     TEXT PRIMARY KEY,
    doc_id       TEXT NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
    page         INTEGER NOT NULL,
    position     INTEGER NOT NULL,
    text         TEXT NOT NULL,
    n_words      INTEGER NOT NULL,
    access_scope TEXT NOT NULL,
    status       TEXT NOT NULL,
    embedding    vector({DIM}) NOT NULL
);
CREATE INDEX IF NOT EXISTS chunks_doc_idx ON chunks (doc_id);
CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw ON chunks
    USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);
"""


def connect() -> psycopg.Connection:
    url = os.environ["DATABASE_URL"]
    conn = psycopg.connect(url, autocommit=False)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conn.commit()
    register_vector(conn)
    return conn


def ensure_schema(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA)
    conn.commit()


def upsert_document(conn: psycopg.Connection, doc: dict) -> None:
    conn.execute(
        """INSERT INTO documents (doc_id, title, source, url, license, lang, doc_type, access_scope,
                                  status, superseded_by, sha256)
           VALUES (%(id)s, %(title)s, %(source)s, %(url)s, %(license)s, %(lang)s, %(doc_type)s,
                   %(access_scope)s, %(status)s, %(superseded_by)s, %(sha256)s)
           ON CONFLICT (doc_id) DO UPDATE SET title = EXCLUDED.title, url = EXCLUDED.url,
                   status = EXCLUDED.status, superseded_by = EXCLUDED.superseded_by,
                   access_scope = EXCLUDED.access_scope, sha256 = EXCLUDED.sha256, ingested_at = now()""",
        {"url": None, "license": None, "lang": None, "doc_type": None, "superseded_by": None, **doc},
    )


def sync_chunks(conn: psycopg.Connection, doc: dict, chunks: list[Chunk],
                embed: Callable[[list[str]], list[list[float]]]) -> dict[str, int]:
    """Aligne les chunks d'un document sur `chunks`. Renvoie les compteurs ajoutés / supprimés / inchangés."""
    wanted = {c.chunk_id: c for c in chunks}
    existing = {row[0] for row in conn.execute("SELECT chunk_id FROM chunks WHERE doc_id = %s", (doc["id"],))}
    to_delete = existing - wanted.keys()
    to_add = [c for cid, c in wanted.items() if cid not in existing]
    if to_delete:
        conn.execute("DELETE FROM chunks WHERE chunk_id = ANY(%s)", (list(to_delete),))
    if to_add:
        vectors = embed([c.text for c in to_add])
        with conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO chunks (chunk_id, doc_id, page, position, text, n_words, access_scope, status, embedding)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                [(c.chunk_id, c.doc_id, c.page, c.position, c.text, c.n_words,
                  doc["access_scope"], doc["status"], np.asarray(v, dtype=np.float32))
                 for c, v in zip(to_add, vectors)],
            )
    conn.execute("UPDATE chunks SET status = %s, access_scope = %s WHERE doc_id = %s",
                 (doc["status"], doc["access_scope"], doc["id"]))
    return {"added": len(to_add), "deleted": len(to_delete), "unchanged": len(existing & wanted.keys())}


def storage_report(conn: psycopg.Connection) -> dict[str, int]:
    """Taille en octets de chaque table et index (mesure demandée à l'annexe C de la fiche)."""
    rows = conn.execute(
        """SELECT c.relname, pg_total_relation_size(c.oid)
           FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
           WHERE n.nspname = 'public' AND c.relkind IN ('r', 'i')
           ORDER BY 2 DESC"""
    ).fetchall()
    return {name: size for name, size in rows}
