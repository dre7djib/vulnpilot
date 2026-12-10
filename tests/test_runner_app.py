"""Moteur partagé (pauses de validation) et démarrage de l'interface Streamlit, sans appel au LLM."""
import asyncio
import json

import pytest

from agents import llm
from agents.runner import Runtime, summarize_cost
from tests.test_graph import FakeLLM, OK, PLAN_LIVE, env, text, tool_use  # noqa: F401  (fixture env)


def ticket_scenario():
    draft = {"type": "remediation", "hostname": "web-prod-03", "action": "Revenir à xz-utils 5.4.x",
             "justification": "KEV", "citations": ["fiche:p1:c0:x"], "cve_id": "CVE-2024-3094", "cvss": 10.0}
    return FakeLLM(supervisor=[text({**PLAN_LIVE, "needs_action": True})],
                   business=[tool_use(("draft_ticket", draft)), tool_use(("submit_ticket", {"ticket_id": "TCK-0001"})),
                             text({"answer": "Ticket soumis.", "abstained": False,
                                   "citations": [{"source_id": "T2", "quote": '"status": "pending"'}]})],
                   judge=[text(OK)])


def test_pending_registry_and_second_account(monkeypatch):
    monkeypatch.setattr(llm, "create", ticket_scenario())
    rt = Runtime()
    thread_id, _ = asyncio.run(rt.ask("tfaure", "Prépare le ticket xz"))
    assert rt.pending[thread_id]["ticket"]["id"] == "TCK-0001"
    h = rt.pending[thread_id]["ticket"]["content_hash"]
    state = asyncio.run(rt.decide(thread_id, "tfaure", "approve", h))
    assert "quatre yeux" in state["approval"]["error"] and thread_id in rt.pending
    state = asyncio.run(rt.decide(thread_id, "slemaire", "approve", h))
    assert state["approval"]["status"] == "approved" and thread_id not in rt.pending


def test_summarize_cost():
    trace = [{"step": "superviseur", "input_tokens": 1_000_000, "output_tokens": 0},
             {"step": "agent métier", "input_tokens": 1_000_000, "output_tokens": 100_000}]
    assert summarize_cost(trace)["cost_usd"] == round(0.10 + 2.00 + 1.00, 4)


def test_observability_is_noop_without_keys(monkeypatch):
    from agents import observability as o
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    assert not o.enabled()
    with o.observation("x", "tool") as obs:
        obs.update(output=1)


def test_streamlit_app_starts():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file("../app/streamlit_app.py", default_timeout=30).run()
    assert not at.exception
    assert "VulnPilot" in at.sidebar.title[0].value
