"""Localiza en qué página del PDF original empieza cada fragmento, para enlazar `#page=N`."""

from __future__ import annotations

import logging
import re
from collections import Counter
from pathlib import Path

from ..retrieval.text import normalize
from .segment import Chunk

log = logging.getLogger(__name__)

SHINGLE = 4  # palabras consecutivas que se comparan
HEAD_WORDS = 40  # solo el comienzo del fragmento: la cita debe abrir donde empieza
MIN_RATIO = 0.3  # proporción mínima de coincidencias para dar la página por buena


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", normalize(re.sub(r"<[^>]+>|https?://\S+", " ", text)))


def _shingles(words: list[str]) -> set[str]:
    return {" ".join(words[i : i + SHINGLE]) for i in range(max(len(words) - SHINGLE + 1, 0))}


def read_pages(pdf: Path) -> list[str]:
    from pypdf import PdfReader  # solo hace falta en la ingesta

    logging.getLogger("pypdf").setLevel(logging.CRITICAL)  # avisos de fuentes tipográficas
    return [page.extract_text() or "" for page in PdfReader(pdf).pages]


def find_page(text: str, pages: list[set[str]]) -> int | None:
    """Página (desde 1) que contiene el comienzo del texto, o None si no hay coincidencia clara."""
    head = _shingles(_words(text)[:HEAD_WORDS])
    if not head:
        return None
    scores = Counter({n: len(head & page) for n, page in enumerate(pages, 1)})
    if not scores:
        return None
    best = max(scores.values())
    if best < max(2, MIN_RATIO * len(head)):
        return None
    return min(n for n, score in scores.items() if score == best)


def assign_pages(chunks: list[Chunk], pdf: Path) -> int:
    """Rellena `pagina` en los fragmentos y devuelve cuántos se localizaron."""
    if not pdf.is_file():
        return 0
    try:
        pages = [_shingles(_words(p)) for p in read_pages(pdf)]
    except Exception as exc:  # un PDF dañado no debe impedir generar el índice
        log.warning("No se pudo leer %s: %s", pdf.name, exc)
        return 0
    for chunk in chunks:
        chunk.pagina = find_page(chunk.texto, pages)
    return sum(c.pagina is not None for c in chunks)
