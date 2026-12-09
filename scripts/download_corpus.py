"""Télécharge les PDF publics et génère les PDF internes, puis écrit manifest.json.

Chaque document est vérifié : réponse HTTP 200, contenu qui commence par %PDF, hash SHA-256.
Le manifeste sert de bilan : documents détectés (sources.yaml), obtenus, en échec.

Usage : python scripts/download_corpus.py --out data/raw
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.make_internal_docs import DOCS, build  # noqa: E402

USER_AGENT = "VulnPilot-corpus/0.1 (projet pedagogique)"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fetch_all(sources_file: Path, out_dir: Path) -> dict:
    docs = yaml.safe_load(sources_file.read_text(encoding="utf-8"))["documents"]
    out_dir.mkdir(parents=True, exist_ok=True)
    entries, failures = [], []
    with httpx.Client(follow_redirects=True, timeout=60, headers={"User-Agent": USER_AGENT}) as client:
        for doc in docs:
            target = out_dir / doc["source"] / f"{doc['id']}.pdf"
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                if doc.get("generated"):
                    build(doc["id"], DOCS[doc["id"]], target.parent)
                    data = target.read_bytes()
                else:
                    resp = client.get(doc["url"])
                    resp.raise_for_status()
                    data = resp.content
                    if not data.startswith(b"%PDF"):
                        raise ValueError(f"pas un PDF (Content-Type {resp.headers.get('content-type')})")
                    target.write_bytes(data)
                entries.append({**doc, "path": str(target.relative_to(out_dir)),
                                "sha256": sha256(data), "bytes": len(data)})
            except Exception as exc:  # on continue : un échec ne bloque pas les autres documents
                failures.append({"id": doc["id"], "url": doc.get("url"), "error": str(exc)})
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "detected": len(docs),
        "obtained": len(entries),
        "failed": failures,
        "documents": entries,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sources", default=str(ROOT / "corpus" / "sources.yaml"))
    parser.add_argument("--out", default=str(ROOT / "data" / "raw"))
    args = parser.parse_args()
    m = fetch_all(Path(args.sources), Path(args.out))
    print(f"détectés {m['detected']} - obtenus {m['obtained']} - échecs {len(m['failed'])}")
    for f in m["failed"]:
        print(f"  ÉCHEC {f['id']}: {f['error']}")
