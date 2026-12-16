"""Busca en internet solo dentro de los sitios de `knowledge/sitios_web.yaml`.

Es el último recurso del chat: lo que sale de aquí nunca se mezcla con el corpus. La pregunta se
envía a un buscador externo, así que antes se le quitan correos, enlaces y números largos, y ni la
pregunta ni las direcciones que la contienen llegan al registro.
"""

from __future__ import annotations

import asyncio
import logging
import math
import re
import time
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urljoin, urlsplit

import httpx
import yaml

from ..core.config import SITIOS_WEB_PATH
from ..retrieval import normalize, tokenize

log = logging.getLogger(__name__)
for noisy in ("ddgs", "primp", "httpx"):  # en nivel INFO escriben la dirección completa, con la pregunta
    logging.getLogger(noisy).setLevel(logging.WARNING)

ENGINE = "yahoo"  # el más estable de los que admite ddgs; si cambia, actualizar el aviso de privacidad
SEARCH_TIMEOUT_S = 7.0
PAGE_TIMEOUT_S = 6.0  # descarga de una página
SITE_FILTER = " OR ".join(f"site:{s}" for s in ("europa.eu", "unesco.org", "oas.org", "gob.es", "rsf.org"))
MAX_PAGES = 4
MAX_PER_SITE = 2
MAX_PAGE_BYTES = 6_000_000
PDF_SECONDS = 6.0  # las leyes suelen estar en PDF; se lee lo que dé tiempo
EXTRACT_CHARS = 900
HEADING_CHARS = 80
MIN_SHARED = 0.6  # parte de la pregunta que debe aparecer en un resultado del último intento
PRIVATE_RE = re.compile(r"\S+@\S+|https?://\S+|\+?\d[\d\s().-]{6,}\d")


@dataclass
class WebPage:
    titulo: str
    url: str
    sitio: str
    extracto: str


@lru_cache(maxsize=1)
def _config() -> tuple[re.Pattern, dict[str, str]]:
    data = yaml.safe_load(SITIOS_WEB_PATH.read_text(encoding="utf-8"))
    topics = re.compile(data["temas"].replace(" |", "|"))
    return topics, {s["dominio"]: s["nombre"] for s in data["sitios"]}


def on_topic(question: str) -> bool:
    """¿La pregunta es de comunicación, periodismo o IA? Lo demás sigue siendo «no lo sé»."""
    return bool(_config()[0].search(normalize(question)))


def trusted_site(url: str) -> str | None:
    """Nombre del sitio si la dirección es https y pertenece a la lista; si no, None."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return None
    host = (parts.hostname or "").rstrip(".")
    if parts.scheme != "https" or port not in (None, 443) or parts.username is not None:
        return None
    sites = _config()[1]
    labels = host.split(".")
    for i in range(len(labels)):  # del más concreto al más general
        if name := sites.get(".".join(labels[i:])):
            return name
    return None


def clean_query(question: str) -> str:
    return " ".join(re.sub(r"[¿?¡!«»\"]", " ", PRIVATE_RE.sub(" ", question)).split())[:300]


def _ask_engine(query: str) -> list[dict]:
    from ddgs import DDGS

    return DDGS(timeout=int(PAGE_TIMEOUT_S)).text(query, region="es-es", max_results=10, backend=ENGINE)


def _attempts(query: str) -> list[str]:
    """La pregunta, solo sus palabras con significado y la pregunta dentro de sitios oficiales."""
    keywords = " ".join(w for w in query.split() if tokenize(w))
    return list(dict.fromkeys(filter(None, (query, keywords, f"{query} ({SITE_FILTER})"))))


def _shared(query: str, text: str) -> float:
    asked = set(tokenize(query))
    return len(asked & set(tokenize(text))) / len(asked) if asked else 0.0


async def _find(query: str) -> list[WebPage]:
    for attempt in _attempts(query):
        try:
            results = await asyncio.wait_for(asyncio.to_thread(_ask_engine, attempt), SEARCH_TIMEOUT_S)
        except Exception as exc:  # el mensaje puede traer la pregunta: solo se anota el tipo
            log.info("buscador sin resultados: %s", type(exc).__name__)
            continue
        if SITE_FILTER in attempt:  # esta búsqueda es más abierta: se exige que hable de lo mismo
            results = [r for r in results if _shared(query, f"{r.get('title')} {r.get('body')}") >= MIN_SHARED]
        if pages := _select(results):
            return pages
    return []


def _select(results: list[dict]) -> list[WebPage]:
    pages: list[WebPage] = []
    seen: set[str] = set()
    for item in results:
        url = item.get("href") or ""
        site = trusted_site(url)
        key = url.split("#")[0].rstrip("/")
        if not site or key in seen or sum(p.sitio == site for p in pages) >= MAX_PER_SITE:
            continue
        seen.add(key)
        title = " ".join((item.get("title") or site).split())[:160]
        pages.append(WebPage(title, url, site, " ".join((item.get("body") or "").split())[:EXTRACT_CHARS]))
        if len(pages) >= MAX_PAGES:
            break
    return pages


async def _download(client: httpx.AsyncClient, url: str) -> tuple[str, bytes] | None:
    """Tipo («html» o «pdf») y contenido de la página. Las redirecciones también deben quedarse en la lista."""
    for _ in range(4):
        async with client.stream("GET", url) as response:
            if response.is_redirect:
                url = urljoin(url, response.headers.get("location", ""))
                if not trusted_site(url):
                    return None
                continue
            kind = next((k for k in ("html", "pdf") if k in response.headers.get("content-type", "")), None)
            if response.status_code != 200 or kind is None:
                return None
            body = bytearray()
            async for part in response.aiter_bytes():
                body += part
                if len(body) > MAX_PAGE_BYTES:
                    return None
            return kind, bytes(body)
    return None


def _html_blocks(data: bytes) -> list[str]:
    from lxml import html as parser

    tree = parser.fromstring(data)
    for node in tree.xpath("//script|//style|//nav|//header|//footer|//aside|//form|//noscript"):
        node.drop_tree()
    return [node.text_content() for node in tree.xpath("//p|//li|//h2|//h3")]


def _pdf_blocks(data: bytes) -> list[str]:
    """Texto del PDF separado por artículos (o por páginas si no los tiene)."""
    import io

    from pypdf import PdfReader

    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    limit = time.monotonic() + PDF_SECONDS
    text = ""
    for page in PdfReader(io.BytesIO(data)).pages:
        text += "\n" + (page.extract_text() or "")
        if time.monotonic() > limit:
            break
    return [b[:EXTRACT_CHARS] for b in re.split(r"\n\s*(?=Art(?:[íi]culo|\.)\s*\d)", text, flags=re.I)]


def relevant_text(blocks: list[str], question: str) -> str:
    """Los bloques que más palabras comparten con la pregunta (las raras pesan más), en su orden."""
    texts = [t for t in (" ".join(b.split()) for b in blocks) if 60 <= len(t) <= 1500]
    words = [set(tokenize(t)) for t in texts]
    frequency = Counter(w for ws in words for w in ws)
    asked = set(tokenize(question))
    scored = [
        (sum(math.log(1 + len(texts) / frequency[w]) for w in asked & ws), i) for i, ws in enumerate(words) if asked & ws
    ]
    chosen: list[int] = []
    size = 0
    # El epígrafe manda: «Art. 23.- Derecho a la rectificación» gana a un artículo que solo la nombra.
    scored = [(score * (1 + 0.5 * len(asked & set(tokenize(texts[i][:HEADING_CHARS])))), i) for score, i in scored]
    for _, i in sorted(scored, key=lambda s: (-s[0], s[1])):
        if size and size + len(texts[i]) > EXTRACT_CHARS or any(texts[i] in texts[j] for j in chosen):
            continue
        chosen.append(i)
        size += len(texts[i])
    return " ".join(texts[i] for i in sorted(chosen))[: EXTRACT_CHARS + 300]


def _read(page: tuple[str, bytes], question: str) -> str:
    kind, data = page
    return relevant_text(_pdf_blocks(data) if kind == "pdf" else _html_blocks(data), question)


async def _enrich(client: httpx.AsyncClient, page: WebPage, question: str) -> None:
    """Cambia el resumen del buscador por texto de la propia página, si se puede leer."""
    try:
        content = await asyncio.wait_for(_download(client, page.url), PAGE_TIMEOUT_S)
        text = await asyncio.to_thread(_read, content, question) if content else ""
    except Exception as exc:  # una página ilegible no impide usar las demás
        log.info("página no leída: %s", type(exc).__name__)
        return
    if len(text) > 120:
        page.extracto = text if page.extracto[:80] in text else f"{page.extracto[:350]} {text}".strip()


async def search_web(question: str) -> list[WebPage]:
    """Páginas de sitios confiables sobre la pregunta. Lista vacía si no hay o no hay conexión."""
    query = clean_query(question)
    if not query:
        return []
    pages = await _find(query)
    headers = {"User-Agent": "Mozilla/5.0 (compatible; asistente-educativo)", "Accept-Language": "es,en;q=0.6"}
    async with httpx.AsyncClient(timeout=PAGE_TIMEOUT_S, headers=headers) as client:
        await asyncio.gather(*(_enrich(client, p, query) for p in pages))
    pages = [p for p in pages if p.extracto]
    log.info("búsqueda web: %d páginas de sitios confiables", len(pages))
    return pages
