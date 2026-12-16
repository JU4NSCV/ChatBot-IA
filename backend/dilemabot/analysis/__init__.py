"""Motor del Revisor ético y del Simulador: señala posibles problemas, siempre con una cita."""

from .documents import MAX_BYTES, DocumentError, extract_text
from .draft import DraftError, split_draft
from .review import Reviewer, review
from .simulator import grade, load_drafts

__all__ = [
    "MAX_BYTES",
    "DocumentError",
    "DraftError",
    "Reviewer",
    "extract_text",
    "grade",
    "load_drafts",
    "review",
    "split_draft",
]
