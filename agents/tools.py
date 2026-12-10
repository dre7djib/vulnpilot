"""Pont entre le graphe et les serveurs MCP.

Le graphe parle aux 3 serveurs avec un vrai client MCP (transport en mémoire au jalon).
Deux règles de sécurité sont appliquées ici :
  1. user_id est retiré du schéma montré au modèle, puis réinjecté depuis la session ;
  2. les outils tagués human_only (approve_ticket) ne sont jamais donnés aux agents.
"""
from __future__ import annotations

import copy
import json

from fastmcp import Client

from mcp_servers.actions.server import mcp as actions_server
from mcp_servers.knowledge.server import mcp as knowledge_server
from mcp_servers.live_data.server import mcp as live_server

SERVERS = {"knowledge": knowledge_server, "live_data": live_server, "actions": actions_server}
AGENT_ACTIONS = {"draft_ticket", "submit_ticket", "list_tickets"}


async def call(server: str, tool: str, user_id: str, args: dict) -> dict:
    """Appelle un outil MCP au nom de l'utilisateur connecté. Une erreur d'outil devient {"error": ...}."""
    from agents.observability import observation
    with observation(tool, "tool", input=args, metadata={"server": server, "user_id": user_id}) as obs:
        async with Client(SERVERS[server]) as c:
            result = await c.call_tool(tool, {**args, "user_id": user_id}, raise_on_error=False)
        if result.is_error:
            out = {"error": result.content[0].text if result.content else "erreur"}
        else:
            out = result.data if isinstance(result.data, dict) else {"result": result.data}
        obs.update(output=out, level="WARNING" if "error" in out else "DEFAULT")
    return out


async def anthropic_tools(servers: list[str]) -> tuple[list[dict], dict[str, str]]:
    """Schémas d'outils au format Claude, sans user_id ni outils human_only. Renvoie aussi nom -> serveur."""
    tools, owner = [], {}
    for name in servers:
        server = SERVERS[name]
        for tool in await server.list_tools():
            if "human_only" in (tool.tags or set()):
                continue
            if name == "actions" and tool.name not in AGENT_ACTIONS:
                continue
            schema = copy.deepcopy(tool.parameters)
            schema.get("properties", {}).pop("user_id", None)
            if "required" in schema:
                schema["required"] = [r for r in schema["required"] if r != "user_id"]
            tools.append({"name": tool.name, "description": tool.description or "", "input_schema": schema})
            owner[tool.name] = name
    return tools, owner


def dumps(data) -> str:
    """Sérialisation stable : le vérificateur compare les citations à ce même texte."""
    return json.dumps(data, ensure_ascii=False)
