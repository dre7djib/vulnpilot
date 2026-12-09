"""Aide à la vérification manuelle : cherche une phrase dans les PDF du corpus et liste les pages.

Usage : python evals/find_pages.py "risk response" [--doc nist-sp800-40r4]
La recherche ignore la casse et les retours à la ligne. On ouvre ensuite le PDF à la page
indiquée pour vérifier la réponse attendue, puis on remplit page, verified_by et verified_at.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pymupdf

from pipeline.chunking import normalize

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("phrase")
    parser.add_argument("--doc", help="limiter à un doc_id")
    parser.add_argument("--raw", default=str(RAW))
    args = parser.parse_args()
    raw = Path(args.raw)
    needle = args.phrase.lower()
    for doc in json.loads((raw / "manifest.json").read_text(encoding="utf-8"))["documents"]:
        if args.doc and doc["id"] != args.doc:
            continue
        with pymupdf.open(raw / doc["path"]) as pdf:
            for number, page in enumerate(pdf, start=1):
                text = normalize(page.get_text("text"))
                pos = text.lower().find(needle)
                if pos >= 0:
                    print(f"{doc['id']} p.{number} : …{text[max(0, pos - 80):pos + 120]}…")


if __name__ == "__main__":
    main()
