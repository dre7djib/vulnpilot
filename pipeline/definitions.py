"""Définitions Dagster du pipeline VulnPilot : raw -> curated -> index.

raw_documents   télécharge / génère les 20 PDF, écrit manifest.json, copie dans R2 sous raw/
curated_chunks  extrait le texte page par page et découpe en chunks, écrit curated/chunks.jsonl
vector_index    embeddings bge-m3 (Ollama) et synchronisation incrémentale dans Neon (HNSW)

Chaque asset publie ses compteurs dans l'interface Dagster : c'est le bilan d'ingestion
(documents détectés, obtenus, découpés, indexés) demandé par le sujet.
"""
from __future__ import annotations

import json
from pathlib import Path

from dagster import Definitions, MaterializeResult, MetadataValue, asset

from pipeline.chunking import chunk_pages, extract_pages
from pipeline.embeddings import embed
from pipeline.storage import upload_tree
from scripts.download_corpus import fetch_all

ROOT = Path(__file__).resolve().parent.parent
DATA = Path("/data") if Path("/data").exists() else ROOT / "data"
RAW_DIR, CURATED_DIR = DATA / "raw", DATA / "curated"


def _manifest() -> dict:
    return json.loads((RAW_DIR / "manifest.json").read_text(encoding="utf-8"))


@asset(group_name="raw", description="Les 20 PDF du jalon + manifest.json (hash, licence, statut), copiés dans R2")
def raw_documents() -> MaterializeResult:
    manifest = fetch_all(ROOT / "corpus" / "sources.yaml", RAW_DIR)
    sent = upload_tree(RAW_DIR, "raw")
    return MaterializeResult(metadata={
        "détectés": manifest["detected"],
        "obtenus": manifest["obtained"],
        "échecs": MetadataValue.json(manifest["failed"]),
        "fichiers envoyés vers R2": sent,
    })


@asset(group_name="curated", deps=[raw_documents],
       description="Texte extrait page par page et découpé en chunks (~500 tokens, page conservée)")
def curated_chunks() -> MaterializeResult:
    CURATED_DIR.mkdir(parents=True, exist_ok=True)
    per_doc, empty_docs, total = {}, [], 0
    with (CURATED_DIR / "chunks.jsonl").open("w", encoding="utf-8") as out:
        for doc in _manifest()["documents"]:
            chunks = chunk_pages(doc["id"], extract_pages(RAW_DIR / doc["path"]))
            if not chunks:
                empty_docs.append(doc["id"])  # PDF scanné ou vide : à signaler, pas d'OCR prévu
            for c in chunks:
                out.write(json.dumps(c.to_dict(), ensure_ascii=False) + "\n")
            per_doc[doc["id"]] = len(chunks)
            total += len(chunks)
    sent = upload_tree(CURATED_DIR, "curated")
    return MaterializeResult(metadata={
        "chunks": total,
        "chunks par document": MetadataValue.json(per_doc),
        "documents sans texte": MetadataValue.json(empty_docs),
        "fichiers envoyés vers R2": sent,
    })


@asset(group_name="index", deps=[curated_chunks],
       description="Embeddings bge-m3 et index HNSW dans Neon, mise à jour incrémentale")
def vector_index() -> MaterializeResult:
    from pipeline.chunking import Chunk
    from pipeline.vector_store import connect, ensure_schema, storage_report, sync_chunks, upsert_document

    by_doc: dict[str, list[Chunk]] = {}
    for line in (CURATED_DIR / "chunks.jsonl").read_text(encoding="utf-8").splitlines():
        c = Chunk(**json.loads(line))
        by_doc.setdefault(c.doc_id, []).append(c)

    totals = {"added": 0, "deleted": 0, "unchanged": 0}
    with connect() as conn:
        ensure_schema(conn)
        for doc in _manifest()["documents"]:
            upsert_document(conn, doc)
            counts = sync_chunks(conn, doc, by_doc.get(doc["id"], []), embed)
            for key in totals:
                totals[key] += counts[key]
            conn.commit()  # un commit par document : une panne ne fait perdre que le document en cours
        indexed = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
        sizes = storage_report(conn)
    return MaterializeResult(metadata={
        "chunks indexés": indexed,
        "ajoutés": totals["added"],
        "supprimés": totals["deleted"],
        "inchangés (pas ré-embeddés)": totals["unchanged"],
        "taille par table et index (octets)": MetadataValue.json(sizes),
        "taille totale (Mo)": round(sum(sizes.values()) / 1e6, 2),
    })


defs = Definitions(assets=[raw_documents, curated_chunks, vector_index])
