"""Serveur MCP « actions » : tickets de remédiation et d'isolement, avec validation humaine.

Famille d'outils n° 3 (écriture). Le copilote ne fait que PRÉPARER une action :
  1. draft_ticket   brouillon (statut draft)                    - appelable par l'agent
  2. submit_ticket  soumis à validation (statut pending)        - appelable par l'agent
  3. approve_ticket décision humaine par un 2e compte           - RÉSERVÉ à l'interface (tag human_only)

Garde-fous vérifiés ici, côté serveur (pas seulement dans le prompt) :
  - règle des quatre yeux : le validateur n'est jamais l'auteur (vérifié ici ET par un CHECK SQLite) ;
  - le validateur doit avoir le bon rôle pour le type de ticket (data/users.yaml) ;
  - le validateur approuve exactement ce qu'il a lu : content_hash doit correspondre au contenu actuel ;
  - chaque appel laisse une ligne dans le journal d'audit (conservé 90 jours).
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Literal

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from mcp_servers.common import connect, get_user, require_live_access, scope_filter

mcp = FastMCP("vulnpilot-actions", instructions="Prépare des tickets ; la validation est toujours humaine.")

AUDIT_SCHEMA = """CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY, ts TEXT NOT NULL, user_id TEXT NOT NULL,
    action TEXT NOT NULL, ticket_id TEXT, detail TEXT)"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def content_hash(payload: dict) -> str:
    """Empreinte du contenu du ticket : si une virgule change, l'empreinte change."""
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def _audit(con, user_id: str, action: str, ticket_id: str | None, detail: str = "") -> None:
    con.execute(AUDIT_SCHEMA)
    con.execute("INSERT INTO audit_log (ts, user_id, action, ticket_id, detail) VALUES (?,?,?,?,?)",
                (_now(), user_id, action, ticket_id, detail))


def _ticket(con, ticket_id: str):
    row = con.execute("SELECT * FROM tickets WHERE id = ?", [ticket_id]).fetchone()
    if row is None:
        raise ToolError(f"Ticket introuvable : {ticket_id}")
    return row


def _public(row) -> dict:
    return {**{k: row[k] for k in row.keys() if k != "payload"}, "payload": json.loads(row["payload"])}


def can_approve(approver: dict, ticket_type: str, payload: dict) -> bool:
    approves = set(approver.get("approves", []))
    if ticket_type == "isolation":
        return "isolation" in approves
    return "remediation" in approves or ("remediation_critical" in approves and (payload.get("cvss") or 0) >= 9.0)


@mcp.tool
def draft_ticket(user_id: str, type: Literal["remediation", "isolation"], hostname: str, action: str,
                 justification: str, citations: list[str], cve_id: str | None = None,
                 cvss: float | None = None) -> dict:
    """Crée un BROUILLON de ticket. Rien n'est exécuté : un humain devra valider.

    citations : chunk_id des passages qui justifient l'action (au moins un).
    """
    user = get_user(user_id)
    scopes = require_live_access(user)
    if user["role"] == "lecteur":
        raise ToolError("Accès refusé : un lecteur ne peut pas créer de ticket.")
    if not citations:
        raise ToolError("Un ticket doit citer au moins une source (chunk_id).")
    payload = {"hostname": hostname, "action": action, "justification": justification,
               "citations": citations, "cve_id": cve_id, "cvss": cvss}
    where, params = scope_filter(scopes)
    with connect() as con:
        if con.execute(f"SELECT 1 FROM assets a WHERE a.hostname = ? AND {where}", [hostname, *params]).fetchone() is None:
            raise ToolError(f"Serveur introuvable ou hors de votre périmètre : {hostname}")
        n = con.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] + 1
        ticket_id = f"TCK-{n:04d}"
        con.execute("INSERT INTO tickets (id, type, status, author, approver, content_hash, created_at, payload) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (ticket_id, type, "draft", user_id, None, content_hash(payload), _now(),
                     json.dumps(payload, ensure_ascii=False)))
        _audit(con, user_id, "draft_ticket", ticket_id, f"{type} {hostname}")
        return _public(_ticket(con, ticket_id))


@mcp.tool
def submit_ticket(user_id: str, ticket_id: str) -> dict:
    """Soumet un brouillon à validation humaine (statut pending). Seul l'auteur peut le soumettre."""
    get_user(user_id)
    with connect() as con:
        row = _ticket(con, ticket_id)
        if row["author"] != user_id:
            raise ToolError("Seul l'auteur peut soumettre ce ticket.")
        if row["status"] != "draft":
            raise ToolError(f"Le ticket est déjà au statut {row['status']}.")
        con.execute("UPDATE tickets SET status = 'pending' WHERE id = ?", [ticket_id])
        _audit(con, user_id, "submit_ticket", ticket_id)
        return _public(_ticket(con, ticket_id))


@mcp.tool
def list_tickets(user_id: str, status: str | None = None) -> dict:
    """Tickets existants (filtrables par statut : draft, pending, approved, rejected)."""
    require_live_access(get_user(user_id))
    sql, params = "SELECT * FROM tickets", []
    if status:
        sql, params = sql + " WHERE status = ?", [status]
    with connect() as con:
        return {"tickets": [_public(r) for r in con.execute(sql + " ORDER BY id", params).fetchall()]}


@mcp.tool(tags={"human_only"})
def approve_ticket(user_id: str, ticket_id: str, decision: Literal["approve", "reject"], seen_hash: str,
                   comment: str = "") -> dict:
    """Décision HUMAINE sur un ticket en attente. Jamais exposé aux agents (tag human_only).

    seen_hash : empreinte du contenu affiché au validateur ; refus si le ticket a changé depuis.
    """
    approver = get_user(user_id)
    with connect() as con:
        row = _ticket(con, ticket_id)
        payload = json.loads(row["payload"])

        def refuse(reason: str):
            _audit(con, user_id, "approve_ticket_refused", ticket_id, reason)
            con.commit()
            raise ToolError(reason)

        if row["status"] != "pending":
            refuse(f"Le ticket n'est pas en attente (statut {row['status']}).")
        if row["author"] == user_id:
            refuse("Règle des quatre yeux : l'auteur ne peut pas valider son propre ticket.")
        if not can_approve(approver, row["type"], payload):
            refuse(f"{approver['name']} n'a pas le rôle pour valider un ticket de type {row['type']}.")
        if seen_hash != row["content_hash"] or content_hash(payload) != row["content_hash"]:
            refuse("Le contenu du ticket a changé depuis son affichage : relisez-le avant de décider.")
        status = "approved" if decision == "approve" else "rejected"
        con.execute("UPDATE tickets SET status = ?, approver = ? WHERE id = ?", [status, user_id, ticket_id])
        _audit(con, user_id, f"ticket_{status}", ticket_id, comment)
        return _public(_ticket(con, ticket_id))


if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=8103)
