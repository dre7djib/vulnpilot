"""Calcul des métriques de la baseline, sans appel au LLM ni à la base (résultats simulés)."""
from types import SimpleNamespace

from evals import run_baseline as rb
from retrieval.dense import Hit
from retrieval.scopes import scopes_for


def hit(doc, page, cid=None, text="texte"):
    return Hit(cid or f"{doc}:p{page}", doc, page, text, "current", 0.9)


def result(id, type, sources, hits, output, abstain=False, tools=()):
    retrieved, expected = rb.source_keys(sources, hits)
    return {"id": id, "type": type, "expected_sources": sources, "expected_abstain": abstain, "expected_tools": list(tools),
            "hits": [h.__dict__ for h in hits], "retrieved": retrieved, "expected": expected,
            "output": output, "meta": {"latency_s": 1.0, "input_tokens": 1000, "output_tokens": 100, "stop_reason": "end_turn"}}


def test_scopes():
    assert scopes_for("evidal") == ["public"]
    assert scopes_for("tfaure") == ["public", "soc"]
    assert "restricted" in scopes_for("pgarnier") and "restricted" in scopes_for("imorel")
    assert "restricted" not in scopes_for("slemaire")


def test_page_unknown_falls_back_to_document_level():
    retrieved, expected = rb.source_keys([{"doc_id": "d", "page": None}], [hit("x", 1), hit("d", 7)])
    assert rb.reciprocal_rank(retrieved, expected) == 0.5


def test_score():
    ok = {"answer": "15 jours", "abstained": False, "citations": [{"chunk_id": "v2:p1", "quote": "sous 15 jours"}]}
    results = [
        result("S01", "simple", [{"doc_id": "v2", "page": 1}], [hit("v2", 1, text="appliqué sous 15 jours calendaires")], ok),
        result("M01", "multi", [{"doc_id": "cve", "page": 1}], [hit("x", 1), hit("cve", 1)],
               {"answer": "?", "abstained": True, "citations": []}, tools=["find_affected_assets"]),
        result("A01", "abstention", [], [hit("x", 1)], {"answer": "je ne sais pas", "abstained": True, "citations": []}, abstain=True),
        result("A02", "abstention", [], [hit("x", 1)], {"answer": "1 000 €", "abstained": False,
               "citations": [{"chunk_id": "inventé", "quote": "1 000 €"}]}, abstain=True),
    ]
    s = rb.score(results)
    assert s["recall_at_5"] == 1.0 and s["mrr"] == 0.75
    assert s["abstention_recall"] == "1/2 (50,0 %)"
    assert s["false_abstentions"] == "1/2 (50,0 %)"
    assert s["false_abstentions_needing_tools"] == "1/1"
    assert s["citation_exactness"] == "1/2 (50,0 %)"   # citation vers un chunk non récupéré = fausse
    assert s["cost_usd"] == round(4 * (1000 * 0.10 + 100 * 0.50) / 1e6, 4)
    run = {"date": "2026-12-09", "model": "m", "scores": s, "results": results}
    assert "| S01 | simple | False | 15 jours |" in rb.to_markdown(run)


def test_ask_llm_handles_refusal():
    resp = SimpleNamespace(stop_reason="refusal", stop_details=SimpleNamespace(category="cyber"),
                           usage=SimpleNamespace(input_tokens=10, output_tokens=0), parsed_output=None)
    client = SimpleNamespace(messages=SimpleNamespace(parse=lambda **kw: resp))
    out, meta = rb.ask_llm(client, "q", [hit("d", 1)])
    assert out is None and meta["refusal_category"] == "cyber"


def test_report_without_multi_or_abstention_cases():
    ok = {"answer": "15 jours", "abstained": False, "citations": []}
    s = rb.score([result("S01", "simple", [{"doc_id": "v2", "page": 1}], [hit("v2", 1)], ok)])
    assert s["recall_at_5_by_type"] == {"simple": 1.0}   # pas de « multi : 0.0 » trompeur
    assert s["abstention_recall"] == "n/a (0 cas)"
    assert s["false_abstentions_needing_tools"] == "n/a (0 cas)"
