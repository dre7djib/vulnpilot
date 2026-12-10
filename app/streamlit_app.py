"""Interface de démo VulnPilot (Streamlit).

Lancement : streamlit run app/streamlit_app.py  (ou le service « app » du docker compose, port 8501)
Connexion : choix d'un compte fictif. DÉMO UNIQUEMENT : il n'y a pas de mot de passe au jalon ;
les droits sont quand même vérifiés côté serveurs MCP pour le compte choisi.
"""
from __future__ import annotations

import asyncio
import json
import sqlite3
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # « streamlit run » ne met que app/ dans le chemin

from agents import tools
from agents.runner import Runtime, summarize_cost
from mcp_servers.common import db_path
from retrieval.scopes import load_users

st.set_page_config(page_title="VulnPilot", page_icon="🛡️", layout="wide")


@st.cache_resource
def runtime() -> Runtime:
    """Un seul moteur pour toutes les sessions : un ticket en pause est visible par les autres comptes."""
    return Runtime()


USERS = load_users()
rt = runtime()

# --- compte -----------------------------------------------------------------------
with st.sidebar:
    st.title("🛡️ VulnPilot")
    st.caption("Copilote SOC de Nébula Hébergement (entreprise fictive)")
    user_id = st.selectbox("Compte (démo)", list(USERS),
                           format_func=lambda u: f"{USERS[u]['name']} ({USERS[u]['role']}, {', '.join(USERS[u]['scope'])})")
    user = USERS[user_id]
    if user.get("approves"):
        st.info("Peut valider : " + ", ".join(user["approves"]))
    st.caption("Démo : pas de mot de passe. Les droits sont vérifiés par les serveurs d'outils.")
    if rt.pending:
        st.warning(f"{len(rt.pending)} ticket(s) en attente de validation")

tab_chat, tab_valid, tab_audit = st.tabs(["Copilote", "Validations", "Tickets et audit"])

# --- copilote -------------------------------------------------------------------------
history = st.session_state.setdefault("history", {}).setdefault(user_id, [])

with tab_chat:
    for item in history:
        with st.chat_message("user"):
            st.write(item["question"])
        with st.chat_message("assistant"):
            ans = item["state"]["answer"]
            if item["state"].get("retrieval_errors"):
                st.error("Recherche documentaire en échec : " + item["state"]["retrieval_errors"][0][:200])
            if ans["abstained"]:
                st.warning("Abstention")
            st.write(ans["answer"])
            if item["thread_id"] in rt.pending:
                st.info(f"Ticket {rt.pending[item['thread_id']]['ticket']['id']} en attente de validation par un autre compte.")
            if ans["citations"]:
                with st.expander(f"Citations vérifiées ({len(ans['citations'])})"):
                    for c in ans["citations"]:
                        st.markdown(f"**[{c['source_id']}]** « {c['quote']} »")
            with st.expander("Étapes du graphe"):
                for step in item["state"]["trace"]:
                    st.json(step, expanded=False)
                st.caption("Coût : " + json.dumps(summarize_cost(item["state"]["trace"])))

    question = st.chat_input("Pose une question (ex. La CVE-2024-3094 touche-t-elle nos serveurs ?)")
    if question:
        with st.spinner("Superviseur, récupérateur, agent métier, vérificateur…"):
            thread_id, state = asyncio.run(rt.ask(user_id, question))
        history.append({"question": question, "thread_id": thread_id, "state": state})
        st.rerun()

# --- validations -----------------------------------------------------------------------
with tab_valid:
    st.subheader("Tickets en attente de validation humaine")
    st.caption("Règle des quatre yeux : l'auteur ne peut pas valider. Le validateur doit avoir le bon rôle.")
    if not rt.pending:
        st.write("Aucun ticket en attente.")
    for thread_id, info in list(rt.pending.items()):
        t = info["ticket"]
        with st.container(border=True):
            st.markdown(f"**{t['id']}** · {t['type']} · auteur : {USERS[t['author']]['name']} · empreinte `{t['content_hash']}`")
            st.json(t["payload"])
            comment = st.text_input("Commentaire", key=f"c-{thread_id}")
            col1, col2 = st.columns(2)
            for col, decision, label in ((col1, "approve", "Approuver"), (col2, "reject", "Refuser")):
                if col.button(f"{label} en tant que {user['name']}", key=f"{decision}-{thread_id}"):
                    state = asyncio.run(rt.decide(thread_id, user_id, decision, t["content_hash"], comment))
                    result = state.get("approval") or {}
                    st.session_state["last_decision"] = (("error" not in result),
                                                         result.get("error") or f"{t['id']} : {result.get('status')}")
                    st.rerun()
    if last := st.session_state.pop("last_decision", None):
        ok, msg = last
        (st.success if ok else st.error)(msg if ok else f"Refusé : {msg}")

# --- tickets et audit ---------------------------------------------------------------------
with tab_audit:
    out = asyncio.run(tools.call("actions", "list_tickets", user_id, {}))
    if "error" in out:
        st.error(out["error"])
    else:
        st.subheader("Tickets")
        st.dataframe([{k: v for k, v in t.items() if k != "payload"} for t in out["tickets"]], width="stretch")
        if user["role"] in ("admin", "responsable"):
            st.subheader("Journal d'audit (90 jours)")
            con = sqlite3.connect(db_path())
            con.execute("CREATE TABLE IF NOT EXISTS audit_log (id INTEGER PRIMARY KEY, ts TEXT, user_id TEXT, "
                        "action TEXT, ticket_id TEXT, detail TEXT)")
            rows = con.execute("SELECT ts, user_id, action, ticket_id, detail FROM audit_log ORDER BY id DESC").fetchall()
            st.dataframe([dict(zip(("ts", "user_id", "action", "ticket_id", "detail"), r)) for r in rows],
                         width="stretch")
