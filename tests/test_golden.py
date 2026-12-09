"""Cohérence du jeu de test avec le corpus, les comptes et les données simulées."""
import json
from pathlib import Path

import yaml

from evals.build_golden import CASES
from pipeline.chunking import extract_pages, normalize
from scripts.make_internal_docs import DOCS, build

ROOT = Path(__file__).resolve().parent.parent


def test_json_is_up_to_date():
    on_disk = json.loads((ROOT / "evals" / "golden_dataset.json").read_text(encoding="utf-8"))
    assert on_disk["cases"] == CASES, "relancer : python evals/build_golden.py > evals/golden_dataset.json"


def test_ids_unique_and_references_exist():
    doc_ids = {d["id"] for d in yaml.safe_load((ROOT / "corpus" / "sources.yaml").read_text())["documents"]}
    users = {u["id"] for u in yaml.safe_load((ROOT / "data" / "users.yaml").read_text())["users"]}
    assert len({c["id"] for c in CASES}) == len(CASES)
    for c in CASES:
        assert c["user"] in users, c["id"]
        assert all(s["doc_id"] in doc_ids for s in c["expected_sources"]), c["id"]
        assert c["expected_abstain"] == (c["type"] == "abstention"), c["id"]
        assert (c["expected_answer"] is None) == c["expected_abstain"], c["id"]


def test_internal_facts_are_in_the_documents(tmp_path):
    """Vérification automatique des faits tirés des documents internes (les publics restent à vérifier à la main)."""
    facts = {
        "int-politique-correctifs-v2": ["sous 15 jours calendaires", "sous 45 jours", "sous 7 jours", "Sarah Lemaire"],
        "int-politique-correctifs-v1": ["sous 30 jours calendaires", "sous 60 jours"],
        "int-fiche-cve-2024-3094": ["xz-utils 5.6.0 et 5.6.1"],
        "int-procedure-isolement": ["validé par le RSSI (Paul Garnier)"],
        "int-triage-bruteforce-ssh": ["20 échecs d'authentification SSH en 10 minutes", "pendant 24 heures"],
        "int-avis-hostpanel": ["version 4.2.3"],
    }
    for doc_id, needles in facts.items():
        text = normalize(" ".join(extract_pages(build(doc_id, DOCS[doc_id], tmp_path))))
        for n in needles:
            assert n in text, (doc_id, n)
