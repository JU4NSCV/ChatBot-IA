"""Capa conversacional: orquesta búsqueda, control de evidencia, generación y verificación."""

from ..retrieval.evidence import has_evidence, verify_citations
from .pipeline import Options, Turn, answer

__all__ = ["Options", "Turn", "answer", "has_evidence", "verify_citations"]
