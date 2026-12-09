"""Extraction page par page et découpage en chunks.

Choix expliqué simplement :
- On découpe *à l'intérieur d'une page* : chaque chunk garde un numéro de page unique,
  ce qui rend la citation vérifiable (« doc X, page 12 »).
- Taille cible ~500 tokens, mesurée en mots (1 mot ≈ 1,3 token en anglais et en français) :
  380 mots. Assez long pour garder une recommandation entière, assez court pour que
  le top 5 tienne dans le budget de preuves du récupérateur (2 500 tokens, annexe B).
- Chevauchement de 40 mots : une phrase coupée en fin de chunk se retrouve en entier
  au début du suivant.
Le benchmark des stratégies de découpage (étape 1) comparera d'autres tailles.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, asdict
from pathlib import Path

CHUNK_WORDS = 380
OVERLAP_WORDS = 40
MIN_WORDS = 20  # en dessous, la page est vide ou n'a qu'un en-tête : on l'ignore


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    page: int          # numéro de page, à partir de 1, comme dans un lecteur PDF
    position: int      # rang du chunk dans la page
    text: str
    n_words: int

    def to_dict(self) -> dict:
        return asdict(self)


def normalize(text: str) -> str:
    """Recolle les mots coupés en fin de ligne et réduit les espaces."""
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    return re.sub(r"\s+", " ", text).strip()


def split_words(words: list[str], size: int = CHUNK_WORDS, overlap: int = OVERLAP_WORDS) -> list[list[str]]:
    if size <= overlap:
        raise ValueError("la taille doit dépasser le chevauchement")
    if len(words) <= size:
        return [words]
    parts, start = [], 0
    while start < len(words):
        parts.append(words[start:start + size])
        if start + size >= len(words):
            break
        start += size - overlap
    return parts


def chunk_id(doc_id: str, page: int, position: int, text: str) -> str:
    """Identifiant stable : il change si le texte change, ce qui servira au versioning."""
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    return f"{doc_id}:p{page}:c{position}:{digest}"


def chunk_pages(doc_id: str, pages: list[str]) -> list[Chunk]:
    chunks: list[Chunk] = []
    for page_number, raw in enumerate(pages, start=1):
        words = normalize(raw).split(" ")
        if len(words) < MIN_WORDS:
            continue
        for position, part in enumerate(split_words(words)):
            text = " ".join(part)
            chunks.append(Chunk(chunk_id(doc_id, page_number, position, text), doc_id,
                                page_number, position, text, len(part)))
    return chunks


def extract_pages(pdf_path: Path) -> list[str]:
    import pymupdf

    with pymupdf.open(pdf_path) as doc:
        return [page.get_text("text") for page in doc]
