"""Définitions Dagster du pipeline VulnPilot.

Jalon, étape 2 : l'asset raw_documents télécharge et génère les 20 PDF et écrit le manifeste.
Étape 3 (à venir) : curated_chunks (extraction page par page + découpage) puis
vector_index (embeddings bge-m3 dans Neon, index HNSW).
"""
from pathlib import Path

from dagster import Definitions, MaterializeResult, MetadataValue, asset

from scripts.download_corpus import fetch_all

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = Path("/data/raw") if Path("/data").exists() else ROOT / "data" / "raw"


@asset(group_name="raw", description="Les 20 PDF du jalon + manifest.json (hash, licence, statut)")
def raw_documents() -> MaterializeResult:
    manifest = fetch_all(ROOT / "corpus" / "sources.yaml", RAW_DIR)
    return MaterializeResult(metadata={
        "détectés": manifest["detected"],
        "obtenus": manifest["obtained"],
        "échecs": MetadataValue.json(manifest["failed"]),
    })


defs = Definitions(assets=[raw_documents])
