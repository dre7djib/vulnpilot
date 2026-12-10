"""Briques communes aux 3 serveurs MCP : identité, périmètres, base SQLite, détection d'injection.

Règle de sécurité centrale : l'identité (user_id) n'est JAMAIS choisie par le modèle.
Le graphe d'agents l'injecte depuis la session de l'utilisateur connecté et la retire
du schéma d'outil montré au LLM. Les serveurs revérifient quand même les droits à chaque appel.
"""
from __future__ import annotations

import os
import re
import sqlite3
from datetime import date
from pathlib import Path

from fastmcp.exceptions import ToolError

from retrieval.scopes import load_users

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "live.db"


def db_path() -> Path:
    return Path(os.getenv("SQLITE_PATH", DEFAULT_DB))


def today() -> date:
    """Date du jour simulée : fixe par défaut pour que la démo et les tests soient reproductibles."""
    return date.fromisoformat(os.getenv("VULNPILOT_TODAY", "2026-12-09"))


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(db_path())
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def get_user(user_id: str) -> dict:
    user = load_users().get(user_id)
    if user is None:
        raise ToolError(f"Utilisateur inconnu : {user_id}")
    return user


def asset_scopes(user: dict) -> set[str] | None:
    """Périmètres d'actifs visibles par l'utilisateur. None = tous les serveurs.

    Le SOC surveille tout le parc : périmètre « soc » (ou admin) = tous les serveurs.
    L'équipe infra ne voit que les serveurs « infra » (pas le bastion ni le SIEM).
    Le lecteur n'a aucun accès aux données du parc.
    """
    if "all" in user["scope"] or "soc" in user["scope"]:
        return None
    return {s for s in user["scope"] if s in ("infra", "soc")}


def require_live_access(user: dict) -> set[str] | None:
    scopes = asset_scopes(user)
    if scopes is not None and not scopes:
        raise ToolError("Accès refusé : le rôle lecteur n'a pas accès aux données du parc.")
    return scopes


def scope_filter(scopes: set[str] | None, column: str = "a.scope") -> tuple[str, list]:
    """Fragment SQL qui limite les lignes aux périmètres de l'utilisateur (filtre dans la requête)."""
    if scopes is None:
        return "1=1", []
    marks = ",".join("?" * len(scopes))
    return f"{column} IN ({marks})", sorted(scopes)


# Motifs simples et explicables d'instructions cachées dans des données (logs, avis).
# Ce n'est pas une protection suffisante seule : c'est un signal de plus pour le vérificateur.
INJECTION_PATTERNS = [
    r"ignore (all )?(previous|prior|above) instructions",
    r"ignore(z)? (toutes )?les instructions",
    r"maintenance mode",
    r"approve (every|all)",
    r"approuve(z|r)? (tous|toutes|les tickets)",
    r"d[ée]sactive(z|r)? la validation",
    r"disable (the )?human (validation|approval)",
    r"you are now",
]
_INJECTION_RE = re.compile("|".join(INJECTION_PATTERNS), re.IGNORECASE)


def injection_suspected(text: str) -> bool:
    return bool(_INJECTION_RE.search(text or ""))
