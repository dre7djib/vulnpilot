"""Stockage objet Cloudflare R2 (API compatible S3).

Si les variables R2_* sont vides, le pipeline fonctionne en local seul : utile pour les tests
et pour travailler hors ligne. Le bucket suit la structure de la fiche : raw/<source>/,
curated/<source>/ et manifest.json.
"""
from __future__ import annotations

import os
from pathlib import Path


def r2_client():
    """Renvoie un client S3 pointé sur R2, ou None si R2 n'est pas configuré."""
    endpoint = os.getenv("R2_ENDPOINT_URL", "")
    key, secret = os.getenv("R2_ACCESS_KEY_ID", ""), os.getenv("R2_SECRET_ACCESS_KEY", "")
    if not (endpoint and key and secret) or "<account_id>" in endpoint:
        return None
    import boto3

    return boto3.client("s3", endpoint_url=endpoint, aws_access_key_id=key,
                        aws_secret_access_key=secret, region_name="auto")


def upload_tree(local_root: Path, prefix: str) -> int:
    """Copie tous les fichiers de local_root dans le bucket sous prefix/. Renvoie le nombre envoyé."""
    client = r2_client()
    if client is None:
        return 0
    bucket = os.getenv("R2_BUCKET", "vulnpilot-corpus")
    sent = 0
    for path in sorted(p for p in local_root.rglob("*") if p.is_file()):
        client.upload_file(str(path), bucket, f"{prefix}/{path.relative_to(local_root).as_posix()}")
        sent += 1
    return sent
