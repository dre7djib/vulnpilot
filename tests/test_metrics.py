import pytest

from evals.metrics import Fraction, abstention_recall, citation_exactness, recall_at_k, reciprocal_rank

A, B, C, D = ("a", 1), ("b", 2), ("c", 3), ("d", 4)


def test_recall_at_k_hit_and_miss():
    assert recall_at_k([A, B, C], {C}, k=5) == 1.0
    assert recall_at_k([A, B, C], {C}, k=2) == 0.0
    assert recall_at_k([], {A}) == 0.0


def test_reciprocal_rank():
    assert reciprocal_rank([A, B, C], {A}) == 1.0
    assert reciprocal_rank([A, B, C], {B, C}) == 0.5  # premier pertinent au rang 2
    assert reciprocal_rank([A, B], {D}) == 0.0


def test_same_doc_wrong_page_is_not_relevant():
    assert reciprocal_rank([("a", 2)], {("a", 1)}) == 0.0


def test_no_expected_source_raises():
    with pytest.raises(ValueError):
        recall_at_k([A], set())


def test_abstention_recall_counts_only_expected():
    f = abstention_recall([(True, True), (True, False), (False, True), (True, True)])
    assert (f.num, f.den) == (2, 3)
    assert str(f) == "2/3 (66,7 %)"


def test_citation_exactness_ignores_whitespace_only():
    f = citation_exactness([
        ("sous 15 jours", "appliqué sous\n15 jours calendaires"),
        ("sous quinze jours", "appliqué sous 15 jours"),
    ])
    assert (f.num, f.den) == (1, 2)


def test_fraction_without_cases_is_not_a_percentage():
    assert str(Fraction(0, 0)) == "n/a (0 cas)"
