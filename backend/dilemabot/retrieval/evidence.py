"""Reglas de evidencia y de citas, compartidas por el chat y el revisor."""

from __future__ import annotations

import re
import unicodedata

from ..core.config import Settings
from .index import Hit, SearchResult
from .text import normalize

CITATION_RE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
NO_SE_RE = re.compile(r"no lo s[eé]", re.I)

# Excepciones que escribe el modelo y formas en que las recogen las normas (texto normalizado).
EXCEPTION_RE = re.compile(
    r"[,;]?\s*\b(a menos que|a no ser que|salvo|excepto|sin (una |la )?(debida )?(justificacion|justa causa|razon)"
    r"|a menos de|solo en casos? (excepcional|extremo)\w*)\b[^.\[\n]*"
)
EXCEPTION_IN_LAW_RE = re.compile(
    r"\b(salvo|excepto|excepcion\w*|exceptua\w*|a menos|a no ser|sin perjuicio|no obstante|sin embargo|es libre"
    r"|no sera\w* (necesari|exigible|aplicable)\w*|no se aplica\w*|unicamente|solo (puede|podra)n?|justificad\w*)\b"
)


def has_evidence(result: SearchResult, settings: Settings) -> bool:
    """¿Alcanzan los fragmentos recuperados para responder?

    Con vectores, el significado manda: una coincidencia de palabras (p. ej. «grado» en
    «ecuación de segundo grado») no basta si el coseno es bajo. Sin vectores no hay evidencia,
    salvo que RESPONDER_SIN_EMBEDDINGS lo permita: con el corpus de seis países, BM25 solo ya no
    separa las preguntas del tema de las ajenas (ver docs/avance_implementacion.md).
    """
    if not result.hits:
        return False
    bm25_ok = result.max_bm25 >= settings.evidence_min_bm25
    if result.max_coseno is None:
        return bm25_ok and settings.responder_sin_embeddings
    return result.max_coseno >= settings.evidence_min_cosine or (
        bm25_ok and result.max_coseno >= settings.evidence_min_cosine_bm25
    )


def verify_citations(text: str, available: int) -> dict:
    """Separa las citas [n] válidas de las que apuntan a fragmentos que no se enviaron."""
    cited: set[int] = set()
    for group in CITATION_RE.findall(text):
        cited.update(int(x) for x in re.split(r"\s*,\s*", group))
    valid = sorted(n for n in cited if 1 <= n <= available)
    invalid = sorted(n for n in cited if not 1 <= n <= available)
    return {
        "citadas": valid,
        "citas_invalidas": invalid,
        "sin_citas": not valid and not NO_SE_RE.search(text),
    }


def unsupported_exceptions(answer: str, cited_texts: list[str]) -> list[str]:
    """Cláusulas de la respuesta con una excepción que ningún fragmento citado recoge.

    Es el error más dañino de un modelo pequeño: «se protege el secreto de las fuentes, a menos que…»
    cuando la norma no pone condiciones. La interfaz las retira y lo avisa, como con las citas
    inválidas. Compara expresiones, no significado: no detecta otras invenciones.
    """
    answer = unicodedata.normalize("NFC", answer)
    plain = normalize(answer)
    if not cited_texts or NO_SE_RE.search(answer) or len(plain) != len(answer):
        return []
    if any(EXCEPTION_IN_LAW_RE.search(normalize(text)) for text in cited_texts):
        return []
    return [answer[m.start() : m.end()] for m in EXCEPTION_RE.finditer(plain)]


def strip_citations(text: str) -> str:
    return CITATION_RE.sub("", text)


LIST_ITEM_RE = re.compile(r"(?m)^\s*(?:[-*•]|\d{1,2}[.)º°]|[a-zñ]\)|[ivx]+[.)])\s", re.I)


def focus(text: str, passage: str | None) -> str:
    """Párrafo de `passage`, sin el resto del artículo, cuando es seguro recortar.

    El art. 43 de la Constitución mezcla el amparo con el secreto de las fuentes, y el modelo aplicaba a
    este las condiciones de aquel. No se recorta si el texto tiene excepciones o es una lista: ahí el
    resto cambia el sentido de la frase.
    """
    paragraphs = re.split(r"\n\s*\n", text)
    if not passage or len(paragraphs) < 2 or LIST_ITEM_RE.search(text):
        return text
    if EXCEPTION_IN_LAW_RE.search(normalize(text)):
        return text
    kept = next((p for p in paragraphs if passage in p), None)
    return kept if kept and not kept.rstrip().endswith(":") else text


def _extract(text: str, passage: str | None, size: int = 320) -> str:
    """Extracto que empieza en la frase que importa, no siempre en el principio del artículo."""
    start = text.find(passage) if passage else 0
    excerpt = text[:size] if start <= 0 else f"… {text[start : start + size]}"
    return re.sub(r"\*\*|^\s*>\s*", "", excerpt, flags=re.M).rstrip(" .")


def source_payload(n: int, chunk: dict, fuente: dict, passage: str | None = None) -> dict:
    """Fuente tal como la recibe la interfaz, con el enlace a la página exacta si se conoce."""
    pdf = fuente.get("pdf")
    pagina = chunk.get("pagina")
    return {
        "n": n,
        "cita": chunk["cita"],
        "fuente_id": chunk["fuente_id"],
        "titulo": fuente.get("titulo", ""),
        "pais": fuente.get("pais", ""),
        "idioma": fuente.get("idioma", "es"),
        "organismo": fuente.get("organismo", ""),
        "tipo": fuente.get("tipo", ""),
        "seccion": chunk["seccion"],
        "vigencia": fuente.get("vigencia", "por_verificar"),
        "nota_vigencia": " ".join(str(fuente.get("nota_vigencia", "")).split()),
        "url": fuente.get("url") or None,
        "pdf_url": (f"/corpus/pdf/{pdf}" + (f"#page={pagina}" if pagina else "")) if pdf else None,
        "pagina": pagina,
        "extracto": _extract(chunk["texto"], passage),
    }


def hit_payload(n: int, hit: Hit, passage: str | None = None) -> dict:
    return source_payload(n, hit.chunk, hit.fuente, passage)
