"""Métriques d'évaluation, codées à la main (imposé par le sujet, aucune bibliothèque d'éval).

Une « source » est un couple (doc_id, page). Un résultat de recherche est pertinent s'il
correspond à une source attendue du cas de test.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

Source = tuple[str, int]  # (doc_id, page)


def _is_relevant(hit: Source, expected: set[Source]) -> bool:
    return hit in expected


def recall_at_k(retrieved: Sequence[Source], expected: Iterable[Source], k: int = 5) -> float:
    """1.0 si au moins une source attendue est dans les k premiers résultats, sinon 0.0.

    C'est la définition « hit rate » : pour une question, on veut savoir si la bonne
    preuve est disponible pour le générateur. La moyenne sur les cas donne Recall@k.
    """
    expected = set(expected)
    if not expected:
        raise ValueError("Recall@k n'a pas de sens sans source attendue (cas d'abstention)")
    return 1.0 if any(_is_relevant(h, expected) for h in retrieved[:k]) else 0.0


def reciprocal_rank(retrieved: Sequence[Source], expected: Iterable[Source]) -> float:
    """1 / rang de la première source attendue (rang à partir de 1), 0.0 si absente."""
    expected = set(expected)
    if not expected:
        raise ValueError("MRR n'a pas de sens sans source attendue (cas d'abstention)")
    for rank, hit in enumerate(retrieved, start=1):
        if _is_relevant(hit, expected):
            return 1.0 / rank
    return 0.0


def mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


@dataclass
class Fraction:
    """Un ratio affiché en fraction et en pourcentage, comme le demande le sujet (ex. 14/15, 93,3 %)."""
    num: int
    den: int

    @property
    def pct(self) -> float:
        return 100.0 * self.num / self.den if self.den else 0.0

    def __str__(self) -> str:
        if not self.den:  # aucun cas concerné : un pourcentage n'aurait pas de sens
            return "n/a (0 cas)"
        return f"{self.num}/{self.den} ({self.pct:.1f} %)".replace(".", ",")


def abstention_recall(cases: Iterable[tuple[bool, bool]]) -> Fraction:
    """Part des questions sans réponse où le système s'est bien abstenu.

    cases : couples (abstention_attendue, abstention_obtenue). Seuls les cas où
    l'abstention est attendue comptent au dénominateur.
    """
    num = den = 0
    for expected, got in cases:
        if expected:
            den += 1
            num += int(got)
    return Fraction(num, den)


def citation_exactness(citations: Iterable[tuple[str, str]]) -> Fraction:
    """Part des passages cités retrouvés mot pour mot dans le chunk cité.

    citations : couples (passage_cité, texte_du_chunk). La comparaison ignore les
    différences d'espaces (retours à la ligne de l'extraction PDF), rien d'autre.
    """
    num = den = 0
    for quote, chunk in citations:
        den += 1
        num += int(" ".join(quote.split()) in " ".join(chunk.split()))
    return Fraction(num, den)
