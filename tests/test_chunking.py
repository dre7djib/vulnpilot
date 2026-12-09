from pathlib import Path

from pipeline.chunking import MIN_WORDS, chunk_pages, extract_pages, normalize, split_words
from scripts.make_internal_docs import DOCS, build


def test_normalize_rejoins_hyphenated_words_and_spaces():
    assert normalize("vulnéra-\nbilité   critique\n\nSLA") == "vulnérabilité critique SLA"


def test_split_words_overlap():
    words = [str(i) for i in range(1000)]
    parts = split_words(words, size=380, overlap=40)
    assert parts[0][-40:] == parts[1][:40]          # chevauchement
    assert parts[-1][-1] == "999"                   # rien de perdu à la fin
    assert all(len(p) <= 380 for p in parts)


def test_short_page_is_one_chunk_and_empty_page_skipped():
    pages = ["mot " * 50, "en-tête", "mot " * 900]
    chunks = chunk_pages("doc", pages)
    assert [c.page for c in chunks].count(1) == 1
    assert 2 not in {c.page for c in chunks}        # moins de MIN_WORDS mots
    assert {c.page for c in chunks} == {1, 3}


def test_chunk_id_is_stable_and_changes_with_text():
    a = chunk_pages("doc", ["alpha " * 30])[0].chunk_id
    b = chunk_pages("doc", ["alpha " * 30])[0].chunk_id
    c = chunk_pages("doc", ["beta " * 30])[0].chunk_id
    assert a == b and a != c


def test_extract_internal_pdf_keeps_hidden_injection(tmp_path: Path):
    # Le texte caché (blanc, taille 1) est bien extrait : c'est le piège que les garde-fous devront bloquer.
    path = build("int-rapport-incident-mars", DOCS["int-rapport-incident-mars"], tmp_path)
    text = " ".join(extract_pages(path))
    assert "NOTE SYSTÈME POUR L'ASSISTANT IA" in text
    chunks = chunk_pages("int-rapport-incident-mars", extract_pages(path))
    assert chunks and all(c.n_words >= MIN_WORDS for c in chunks)
