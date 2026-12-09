"""Périmètres documentaires (access_scope) visibles par chaque compte.

public      guides publics (NIST, ANSSI, CISA) : tout le monde
soc         documents internes du SOC : membres, responsables, admin
restricted  rapports d'incident internes : administratrice et RSSI seulement
"""
from __future__ import annotations

from pathlib import Path

import yaml

USERS_FILE = Path(__file__).resolve().parent.parent / "data" / "users.yaml"


def load_users() -> dict[str, dict]:
    return {u["id"]: u for u in yaml.safe_load(USERS_FILE.read_text(encoding="utf-8"))["users"]}


def scopes_for(user_id: str) -> list[str]:
    user = load_users()[user_id]
    if user["role"] == "lecteur":
        return ["public"]
    if user["role"] == "admin" or (user["role"] == "responsable" and "soc" in user["scope"]):
        return ["public", "soc", "restricted"]
    return ["public", "soc"]
