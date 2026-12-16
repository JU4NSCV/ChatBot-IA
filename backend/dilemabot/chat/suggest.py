"""Sugerencias sin llamar al modelo: mejorar la pregunta, aclararla y seguir la conversación.

Todas salen de `knowledge/preguntas.yaml`, donde cada pregunta apunta al artículo que la responde,
así que el bot nunca sugiere algo que el corpus no pueda contestar.
"""

from __future__ import annotations

import math
from collections import Counter

from ..core.domain import Domain
from ..retrieval import Hit, Index, normalize, tokenize


def _words(text: str) -> set[str]:
    """Como `tokenize`, pero iguala singular y plural («foto» y «fotos»)."""
    return {w.removesuffix("s") if len(w) > 3 else w for w in tokenize(text)}


def _matches_hit(question: dict, chunk: dict) -> bool:
    if question["fuente"] != chunk["fuente_id"]:
        return False
    if "articulo" in question:
        return question["articulo"] == chunk.get("articulo")
    return (question.get("punto") and f"punto {question['punto']}" in chunk["cita"]) or (
        question.get("seccion") is not None and question["seccion"] in chunk["cita"]
    )


def _payload(question: dict, index: Index) -> dict:
    chunks = index.find(question)
    cita = chunks[0]["cita"].split(" (parte ")[0] if chunks else question["fuente"]
    return {
        "texto": question["texto"],
        "motivo": f"Está en {cita}",
        "fuente_id": question["fuente"],
        "articulo": question.get("articulo"),
        "tipo": question.get("tipo", "concepto"),
    }


def _rank(
    query: str, questions: list[dict], hits: list[Hit], domain: Domain
) -> list[tuple[float, bool, dict]]:
    """Ordena por palabras en común (pesadas por rareza) y por apuntar a un fragmento recuperado."""
    docs = [
        _words(q["texto"] + " " + " ".join(domain.principios.get(p, p) for p in q["principios"]))
        for q in questions
    ]
    df = Counter(t for d in docs for t in d)
    words = _words(query)
    # Las palabras generales («usar», «nota») solo cuentan si no hay otras más precisas.
    words = (words - _words(domain.palabras_vagas)) or words
    ranked = []
    for question, doc in zip(questions, docs):
        overlap = sum(math.log(1 + len(docs) / df[t]) for t in words & doc)
        position = next((i for i, h in enumerate(hits) if _matches_hit(question, h.chunk)), None)
        bonus = 0.0 if position is None else 2.5 - 0.5 * min(position, 4)
        ranked.append((overlap + bonus, overlap > 0, question))
    return sorted(ranked, key=lambda r: -r[0])


def _same(a: str, b: str) -> bool:
    return _words(a) == _words(b) or normalize(a) == normalize(b)


def improve(query: str, hits: list[Hit], index: Index, domain: Domain, limit: int = 3) -> list[dict]:
    """Preguntas concretas parecidas a la del usuario. Lista vacía si no hay nada cercano."""
    ranked = _rank(query, domain.preguntas, hits, domain)
    close = [q for _, has_overlap, q in ranked if has_overlap and not _same(q["texto"], query)]
    chosen: list[dict] = []
    seen: set[tuple] = set()
    for question in close:  # una sola pregunta por artículo: opciones realmente distintas
        ref = (question["fuente"], question.get("articulo") or question.get("punto") or question.get("seccion"))
        if ref in seen:
            continue
        seen.add(ref)
        chosen.append(question)
        if len(chosen) >= limit:
            break
    return [_payload(q, index) for q in chosen]


def examples(index: Index, domain: Domain, limit: int = 3) -> list[dict]:
    """Ejemplos variados (un principio distinto cada uno) para reorientar una pregunta ajena."""
    chosen, used = [], set()
    for question in domain.preguntas:
        principle = question["principios"][0]
        if principle not in used:
            used.add(principle)
            chosen.append(question)
        if len(chosen) >= limit:
            break
    return [_payload(q, index) for q in chosen]


def followups(
    query: str, hits: list[Hit], asked: list[str], index: Index, domain: Domain, limit: int = 3
) -> list[dict]:
    """Preguntas para seguir: otra norma del mismo principio, la misma fuente y un caso práctico."""
    previous = [query, *asked]
    pool = [q for q in domain.preguntas if not any(_same(q["texto"], a) for a in previous)]
    related = [q for q in domain.preguntas if any(_matches_hit(q, h.chunk) for h in hits[:2])]
    principles = {p for q in related for p in q["principios"]}
    if not principles and hits:
        principles = set(hits[0].fuente.get("principios") or [])
    sources = {h.chunk["fuente_id"] for h in hits[:2]}

    def closeness(item: tuple[float, bool, dict]) -> float:
        score, _, question = item
        return score + 2 * bool(principles & set(question["principios"])) + (question["fuente"] in sources)

    ranked = sorted(_rank(query, pool, hits, domain), key=closeness, reverse=True)
    ordered = [q for item in ranked if closeness(item) > 0 for q in [item[2]]]
    chosen = [q for q in ordered if q["tipo"] != "caso"][: limit - 1]
    chosen += [q for q in ordered if q["tipo"] == "caso"][: limit - len(chosen)]
    return [_payload(q, index) for q in chosen]


def directory(query: str, domain: Domain, limit: int = 3) -> list[dict]:
    """Fuentes oficiales relacionadas con la pregunta; si ninguna coincide, las generales."""
    words = _words(query)
    scored = [(len(words & _words(" ".join(d["temas"]))), d) for d in domain.directorio]
    found = [d for score, d in sorted(scored, key=lambda s: -s[0]) if score > 0][:limit]
    found = found or [d for d in domain.directorio if d.get("general")][:limit]
    return [{k: d[k] for k in ("nombre", "descripcion", "pais", "url")} for d in found]
