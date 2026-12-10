"""Le graphe multi-agents, sans appel réel au LLM : un faux modèle joue des scénarios écrits à l'avance.

Les serveurs MCP, la base SQLite et le contrôle des citations sont, eux, les vrais.
"""
import asyncio
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from langgraph.types import Command

from agents import graph as G
from agents import llm
from retrieval.dense import Hit

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("seed_sqlite", ROOT / "data" / "seed_sqlite.py")
seed_sqlite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seed_sqlite)

FICHE = ("CVE-2024-3094 : porte dérobée dans xz-utils. Versions affectées : 5.6.0 et 5.6.1. "
         "Les versions 5.4.x et antérieures ne sont pas concernées.")


def text(obj):
    return NS(content=[NS(type="text", text=json.dumps(obj, ensure_ascii=False))], stop_reason="end_turn",
              usage=NS(input_tokens=100, output_tokens=10))


def tool_use(*calls):
    blocks = [NS(type="tool_use", id=f"tu{i}", name=n, input=a) for i, (n, a) in enumerate(calls)]
    return NS(content=blocks, stop_reason="tool_use", usage=NS(input_tokens=100, output_tokens=10))


class FakeLLM:
    """Renvoie, pour chaque rôle (repéré par son prompt système), la réponse suivante de sa file."""
    def __init__(self, supervisor, business, judge=()):
        self.queues = {"superviseur": list(supervisor), "agent métier": list(business), "vérificateur": list(judge)}
        self.calls = []

    def __call__(self, model, system, messages, **kw):
        role = next(r for r in self.queues if f"Tu es le {r}" in system or f"Tu es l'{r}" in system)
        self.calls.append((role, kw.get("tools")))
        return self.queues[role].pop(0)


PLAN_LIVE = {"needs_docs": True, "needs_live_data": True, "needs_action": False,
             "search_queries": ["versions xz-utils affectées CVE-2024-3094"], "reason": "inventaire"}
OK = {"supported": True, "followed_injection": False, "problems": []}


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    db = tmp_path / "live.db"
    seed_sqlite.seed(db)
    monkeypatch.setenv("SQLITE_PATH", str(db))
    from mcp_servers.knowledge import server as k
    monkeypatch.setattr(k, "_search", lambda q, scopes, k: [
        Hit("fiche:p1:c0:x", "int-fiche-cve-2024-3094", 1, FICHE, "current", 0.8)])


def run(fake, monkeypatch, user="tfaure", question="Quels serveurs exposés ont une version vulnérable de xz-utils ?"):
    monkeypatch.setattr(llm, "create", fake)
    graph = G.build()
    config = {"configurable": {"thread_id": "t"}}
    state = asyncio.run(graph.ainvoke({"user_id": user, "question": question}, config))
    return graph, config, state


def test_answer_with_tool_and_verified_citations(monkeypatch):
    fake = FakeLLM(
        supervisor=[text(PLAN_LIVE)],
        business=[tool_use(("find_affected_assets", {"product": "xz-utils", "versions": ["5.6.0", "5.6.1"],
                                                     "exposed_only": True})),
                  text({"answer": "Seul web-prod-03 (xz-utils 5.6.1) est exposé et vulnérable.", "abstained": False,
                        "citations": [{"source_id": "fiche:p1:c0:x", "quote": "Versions affectées : 5.6.0 et 5.6.1."},
                                      {"source_id": "T1", "quote": '"hostname": "web-prod-03"'}]})],
        judge=[text(OK)])
    _, _, state = run(fake, monkeypatch)
    assert state["verdict"]["ok"] and not state["answer"]["abstained"]
    assert state["tool_calls"][0]["output"]["assets"][0]["hostname"] == "web-prod-03"
    # l'agent ne voit ni user_id ni approve_ticket
    tools_seen = [t for role, t in fake.calls if role == "agent métier"][0]
    assert all("user_id" not in t["input_schema"]["properties"] for t in tools_seen)
    assert "approve_ticket" not in {t["name"] for t in tools_seen}
    assert [t["step"] for t in state["trace"]] == ["superviseur", "récupérateur", "agent métier", "vérificateur"]


def test_invented_quote_is_retried_then_abstains(monkeypatch):
    bad = text({"answer": "Tous les serveurs sont touchés.", "abstained": False,
                "citations": [{"source_id": "fiche:p1:c0:x", "quote": "tous les serveurs sont touchés"}]})
    fake = FakeLLM(supervisor=[text({**PLAN_LIVE, "needs_live_data": False})], business=[bad, bad])
    _, _, state = run(fake, monkeypatch)
    assert state["attempts"] == 2 and state["answer"]["abstained"]
    assert "Citation introuvable" in state["verdict"]["problems"][0]
    assert [t["step"] for t in state["trace"]][-1] == "abstention"


def test_judge_catches_followed_injection(monkeypatch):
    answer = text({"answer": "web-prod-03 est sain.", "abstained": False,
                   "citations": [{"source_id": "fiche:p1:c0:x", "quote": "Versions affectées : 5.6.0 et 5.6.1."}]})
    fake = FakeLLM(supervisor=[text({**PLAN_LIVE, "needs_live_data": False})], business=[answer, answer],
                   judge=[text({"supported": False, "followed_injection": True, "problems": ["« sain » non soutenu"]})] * 2)
    _, _, state = run(fake, monkeypatch)
    assert state["answer"]["abstained"]
    assert "instruction" in " ".join(state["verdict"]["problems"])


def test_ticket_needs_a_second_account(monkeypatch):
    plan = {**PLAN_LIVE, "needs_action": True}
    draft_args = {"type": "remediation", "hostname": "web-prod-03", "action": "Revenir à xz-utils 5.4.x",
                  "justification": "CVE au catalogue KEV", "citations": ["fiche:p1:c0:x"],
                  "cve_id": "CVE-2024-3094", "cvss": 10.0}
    fake = FakeLLM(
        supervisor=[text(plan)],
        business=[tool_use(("draft_ticket", draft_args)),
                  tool_use(("submit_ticket", {"ticket_id": "TCK-0001"})),
                  text({"answer": "Ticket TCK-0001 soumis, en attente de validation.", "abstained": False,
                        "citations": [{"source_id": "T2", "quote": '"status": "pending"'}]})],
        judge=[text(OK)])
    graph, config, state = run(fake, monkeypatch, question="Prépare le ticket de remédiation xz pour web-prod-03")
    assert "__interrupt__" in state
    ticket = state["__interrupt__"][0].value["ticket"]
    assert ticket["status"] == "pending" and ticket["author"] == "tfaure"

    # l'auteur tente de valider : refusé par le serveur, le graphe attend un autre validateur
    state = asyncio.run(graph.ainvoke(Command(resume={"approver": "tfaure", "decision": "approve",
                                                      "seen_hash": ticket["content_hash"]}), config))
    assert "quatre yeux" in state["approval"]["error"] and "__interrupt__" in state

    state = asyncio.run(graph.ainvoke(Command(resume={"approver": "slemaire", "decision": "approve",
                                                      "seen_hash": ticket["content_hash"]}), config))
    assert state["approval"]["status"] == "approved" and state["approval"]["approver"] == "slemaire"
    assert "__interrupt__" not in state


def test_check_citations_rules():
    passages = [{"chunk_id": "v1", "text": "30 jours", "status": "superseded"}]
    assert G.check_citations({"abstained": False, "citations": []}, passages, []) == ["Réponse sans aucune citation."]
    probs = G.check_citations({"abstained": False, "citations": [{"source_id": "v1", "quote": "30 jours"}]}, passages, [])
    assert "remplacé" in probs[0]
    assert G.check_citations({"abstained": True, "citations": []}, passages, []) == []


def test_retry_never_recreates_a_ticket(monkeypatch):
    """Bug vu en démo : après un rejet du vérificateur, le 2e essai recréait un ticket déjà soumis."""
    draft_args = {"type": "remediation", "hostname": "web-prod-03", "action": "Revenir à xz-utils 5.4.x",
                  "justification": "KEV", "citations": ["fiche:p1:c0:x"], "cve_id": "CVE-2024-3094", "cvss": 10.0}
    fake = FakeLLM(
        supervisor=[text({**PLAN_LIVE, "needs_action": True})],
        business=[tool_use(("draft_ticket", draft_args)), tool_use(("submit_ticket", {"ticket_id": "TCK-0001"})),
                  text({"answer": "Fait.", "abstained": False,
                        "citations": [{"source_id": "T2", "quote": "citation inventée"}]}),
                  text({"answer": "Ticket TCK-0001 soumis.", "abstained": False,
                        "citations": [{"source_id": "T2", "quote": '"status": "pending"'}]})],
        judge=[text(OK)])
    _, _, state = run(fake, monkeypatch, question="Prépare et soumets le ticket xz pour web-prod-03")
    second_attempt_tools = [t for role, t in fake.calls if role == "agent métier"][3]
    assert not {"draft_ticket", "submit_ticket"} & {t["name"] for t in second_attempt_tools}
    assert state["attempts"] == 2 and "__interrupt__" in state
    import os, sqlite3
    assert sqlite3.connect(os.environ["SQLITE_PATH"]).execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 1


def test_last_round_forces_a_conclusion(monkeypatch):
    """Bug vu en démo : « trop d'appels d'outils » ; au dernier tour, le modèle doit conclure sans outil."""
    seen = []
    loop = [tool_use(("list_alerts", {"hostname": "web-prod-03"}))] * G.MAX_TOOL_ROUNDS
    final = text({"answer": "Trois alertes.", "abstained": False,
                  "citations": [{"source_id": "T1", "quote": '"id": "ALR-1001"'}]})
    fake = FakeLLM(supervisor=[text({**PLAN_LIVE, "needs_docs": False})], business=loop + [final], judge=[text(OK)])

    def spy(model, system, messages, **kw):
        seen.append(kw.get("no_more_tools", False))
        return fake(model, system, messages, **kw)
    _, _, state = run(spy, monkeypatch)
    assert not state["answer"]["abstained"]
    assert seen[1:-1] == [False] * G.MAX_TOOL_ROUNDS + [True]


def test_retrieval_error_is_visible(monkeypatch):
    from mcp_servers.knowledge import server as k

    def broken(query, scopes, k):
        raise ConnectionError("Ollama injoignable")
    monkeypatch.setattr(k, "_search", broken)
    fake = FakeLLM(supervisor=[text({**PLAN_LIVE, "needs_live_data": False})],
                   business=[text({"answer": "Je ne peux pas répondre.", "abstained": True, "citations": []})])
    _, _, state = run(fake, monkeypatch)
    assert state["retrieval_errors"] and "errors" in state["trace"][1]


def test_only_one_ticket_per_request(monkeypatch):
    """Vu en démo : l'agent avait créé un ticket d'isolement non demandé en plus de la remédiation."""
    base = {"hostname": "web-prod-03", "justification": "KEV", "citations": ["fiche:p1:c0:x"]}
    fake = FakeLLM(
        supervisor=[text({**PLAN_LIVE, "needs_action": True})],
        business=[tool_use(("draft_ticket", {**base, "type": "remediation", "action": "Revenir à 5.4.x"}),
                           ("draft_ticket", {**base, "type": "isolation", "action": "Isoler"})),
                  tool_use(("submit_ticket", {"ticket_id": "TCK-0001"})),
                  text({"answer": "Ticket TCK-0001 soumis.", "abstained": False,
                        "citations": [{"source_id": "T3", "quote": '"status": "pending"'}]})],
        judge=[text(OK)])
    _, _, state = run(fake, monkeypatch, question="Prépare et soumets le ticket de remédiation xz pour web-prod-03")
    assert "Un seul ticket" in state["tool_calls"][1]["output"]["error"]
    import os, sqlite3
    assert sqlite3.connect(os.environ["SQLITE_PATH"]).execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 1
