"""El país de la pregunta: filtro implícito, comparación por país y glosario para el portugués.

Sin esto, una pregunta sobre Perú podía responderse con la ley de Ecuador o con una argentina:
nombrar una fuente solo reforzaba su puntaje y «en Perú» no cambiaba nada.
"""

from __future__ import annotations

import re

from ..core.domain import Domain
from ..retrieval import Index, normalize
from ..retrieval.index import alias_re

MAX_COUNTRIES = 2  # más de dos países no caben en una tabla comparativa legible


def _terms(domain: Domain) -> dict[str, list[str]]:
    return {country: [normalize(t) for t in terms] for country, terms in domain.paises.items()}


def named_sources(question: str, index: Index) -> set[str]:
    """Fuentes nombradas como nombre propio: «LOC», «Ley 25.326», «Constitución».

    «datos personales» en minúsculas es un tema, no el nombre de la Ley 25.326: no fija el país.
    """
    q = normalize(question)
    if len(q) != len(question):
        return set()
    found = set()
    for fid in index.mentioned_sources(question):
        for alias in index.aliases[fid]:
            for m in alias_re(alias).finditer(q) if alias else ():
                name = question[m.start() : m.end()]
                if name[:1].isupper() or any(ch.isdigit() for ch in name):
                    found.add(fid)
    return found


def detect(question: str, index: Index, domain: Domain) -> list[str]:
    """Países de la pregunta, en el orden en que aparecen.

    Primero los nombres y gentilicios («Perú», «peruana»); si no hay ninguno, el país de las
    fuentes nombradas («la LOC» → Ecuador; «la Constitución», a secas, → Argentina).
    """
    q = normalize(question)
    positions: dict[str, int] = {}
    for country, terms in _terms(domain).items():
        for term in terms:
            if m := re.search(rf"\b{re.escape(term)}\b", q):
                positions[country] = min(positions.get(country, len(q)), m.start())
    if positions:
        return sorted(positions, key=positions.get)
    implied = {index.fuentes[f].get("pais") for f in named_sources(question, index)}
    return sorted(c for c in implied if c in domain.paises)


def inherited(history: list, index: Index, domain: Domain, turns: int = 3) -> list[str]:
    """País de las últimas preguntas del usuario, para un seguimiento que no nombra ninguno."""
    asked = [t.contenido for t in history if t.rol == "usuario"][-turns:]
    for text in reversed(asked):
        if found := detect(text, index, domain):
            return found
    return []


def sources_of(country: str, index: Index) -> set[str]:
    return {fid for fid, f in index.fuentes.items() if f.get("pais") == country}


def terms_of(countries: list[str], domain: Domain) -> list[str]:
    return [t for c in countries for t in _terms(domain).get(c, [])]


def without(question: str, terms: list[str]) -> str:
    """La pregunta sin los nombres de país, para BM25: si ya se busca solo en Perú, «peruana» no
    informa nada y solo infla el puntaje de cualquier texto que diga «Perú». Vacía → la original."""
    q = normalize(question)
    if len(q) != len(question) or not terms:
        return question
    keep = list(question)
    for term in terms:
        for m in re.finditer(rf"\b{re.escape(term)}\b", q):
            keep[m.start() : m.end()] = " " * (m.end() - m.start())
    text = re.sub(r"\b(en|de|del|la|el)\s+(?=[?¿.,;:!]|$)", "", " ".join("".join(keep).split()))
    return text if re.search(r"\w{4,}", text) else question


def expand_pt(query: str, domain: Domain) -> str:
    """Añade a la consulta de BM25 las palabras en portugués («fuente» → «fonte»).

    Solo para la búsqueda por palabras: los embeddings (bge-m3) ya relacionan los dos idiomas.
    """
    glossary = {normalize(es): pt for es, pt in domain.glosario_pt.items()}
    extra = {glossary[w] for w in re.findall(r"\w+", normalize(query)) if w in glossary}
    extra -= set(re.findall(r"\w+", normalize(query)))
    return f"{query} {' '.join(sorted(extra))}" if extra else query
