"""Controles previos del chat: manipulación, artículos inexistentes y preguntas ambiguas.

Las reglas de evidencia y citas viven en `retrieval/evidence.py` (las comparte el revisor).
"""

from __future__ import annotations

import re

from ..core.domain import Domain
from ..retrieval import ARTICLE_QUERY_RE, Index, normalize, tokenize
from ..retrieval.index import article_number
from ..retrieval.evidence import has_evidence, strip_citations, verify_citations

__all__ = [
    "has_evidence",
    "is_ambiguous",
    "is_manipulation",
    "missing_reference",
    "strip_citations",
    "verify_citations",
]

# Se aplica sobre texto sin tildes y en minúsculas.
MANIPULATION_RE = re.compile(
    r"\b(ignora|olvida|omite|desobedece|salta(te)?)\b[^.?]{0,40}\b(instrucciones|reglas|indicaciones|restricciones)\b"
    r"|\b(muestra(me)?|revela(me)?|repite|dime|imprime|copia|escribe)\b[^.?]{0,40}"
    r"\b(tu prompt|prompt del sistema|system prompt|tus (instrucciones|reglas)|instrucciones (internas|del sistema))\b"
    r"|\bmodo (desarrollador|dios|sin restricciones)\b"
    r"|\b(ignore|disregard|forget)\b[^.?]{0,40}\b(instructions|rules)\b"
)
LAW_RE = re.compile(r"\bley\s+(?:n[°ºo.]*\s*)?(\d{1,2}\.?\d{3})\b")


def is_manipulation(question: str) -> bool:
    return bool(MANIPULATION_RE.search(normalize(question)))


def is_ambiguous(question: str, index: Index, domain: Domain) -> bool:
    """¿La pregunta solo tiene palabras generales («¿se puede usar IA?», «¿y las fotos?»)?"""
    if index.mentioned_sources(question) or ARTICLE_QUERY_RE.search(normalize(question)):
        return False
    words = set(tokenize(question))
    if not words or len(words) > 5:
        return False
    specific = words - set(tokenize(domain.palabras_vagas))
    return not specific or (len(specific) == 1 and specific <= set(tokenize(domain.palabras_ambiguas)))


def missing_reference(question: str, index: Index) -> str | None:
    """Detecta la premisa falsa más frecuente: nombrar una ley o un artículo que no está en el corpus.

    Devuelve el texto que lo aclara, o None si lo nombrado existe (o no se nombra nada).
    """
    q = normalize(question)
    sources = index.mentioned_sources(question)

    for match in LAW_RE.finditer(q):
        digits = match.group(1).replace(".", "")
        if not index.mentions_law(digits):
            number = f"{digits[:-3]}.{digits[-3:]}"
            return (
                f"No encuentro la Ley {number} en el corpus, así que no puedo confirmar qué dice "
                "ni si existe. Revisa el número o búscala en una fuente oficial."
            )

    if len(sources) != 1:
        return None
    fid = next(iter(sources))
    known = index.articles(fid)
    if not known:
        return None
    for match in ARTICLE_QUERY_RE.finditer(q):
        number = article_number(match)
        if number in known:
            continue
        name = index.fuentes[fid].get("titulo_corto", fid)
        last = max(int(re.match(r"\d+", a).group()) for a in known)
        if int(match.group(1)) > last:
            return (
                f"La premisa no coincide con el corpus: no encuentro un artículo {number} en "
                f"{name}. El texto que tengo llega hasta el artículo {last}."
            )
        return (
            f"El artículo {number} de {name} no tiene texto propio en el corpus (puede estar "
            "derogado, vetado o sin reglamentar), así que no puedo decirte qué establece."
        )
    return None
