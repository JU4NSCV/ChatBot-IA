"""Flujo de una respuesta: controles → buscar evidencia → ¿es suficiente? → generar → verificar citas.

`answer()` produce eventos (diccionarios) que la API envía al navegador como SSE:
    {"type": "fuentes", "fuentes": [...]}   fragmentos recuperados, numerados como en las citas
    {"type": "token", "text": "..."}         texto de la respuesta a medida que se genera
    {"type": "fin", ...}                     verificación de citas, `motivo` y `sugerencias`
    {"type": "web", "estado": ...}           solo si el corpus no alcanza: buscando → fuentes → token… → fin,
                                             o bien «vacio». Va siempre antes de «fin» y con su propia
                                             numeración: nunca se mezcla con las citas del corpus
    {"type": "error", "mensaje": "..."}      fallo del proveedor LLM

`motivo`: respuesta | saludo | sin_evidencia | aclaracion | premisa | manipulacion. Solo con
«respuesta» y con la búsqueda web se llama al modelo.
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from itertools import zip_longest

from ..core.config import Settings
from ..core.domain import Domain, load_domain
from ..llm import LLMError, LLMProvider, Message
from ..retrieval import ARTICLE_QUERY_RE, Hit, Index, SearchResult, normalize
from ..retrieval.index import alias_re, has_alias
from ..retrieval.evidence import has_evidence, hit_payload, strip_citations, unsupported_exceptions, verify_citations
from ..web import on_topic, search_web
from . import countries, suggest
from .guardrails import is_ambiguous, is_manipulation, missing_reference
from .prompts import (
    CLARIFY,
    GREETING,
    COUNTRY_CONFLICT,
    MANIPULATION,
    NO_EVIDENCE,
    NO_EVIDENCE_COUNTRY,
    OTHER_COUNTRIES,
    SYSTEM_PROMPT,
    THANKS,
    WEB_EMPTY,
    WEB_SYSTEM_PROMPT,
    user_prompt,
    web_prompt,
)

log = logging.getLogger(__name__)

GREETING_RE = re.compile(
    r"^\W*(hola|buen(os|as)\s+(d[ií]as|tardes|noches)|hey|saludos|qu[eé]\s+tal)\W*$", re.I
)
THANKS_RE = re.compile(r"^\W*(muchas\s+)?gracias(\s+\w+)?\W*$|^\W*(chao|adi[oó]s)\W*$", re.I)
# Señales de que la pregunta depende de la anterior: «¿y eso?», «¿por qué?», «esa ley…».
FOLLOWUP_RE = re.compile(
    r"^\W*(y|pero|entonces|tambi[eé]n)\b"
    r"|\b(eso|esto|ese|esa|esos|esas|ello|aquello|anterior|lo mismo|dicho|dicha)\b"
    r"|^\W*(por\s*qu[eé]|c[oó]mo\s+as[ií]|en\s+qu[eé]\s+sentido)\W*$",
    re.I,
)
COMPARE_RE = re.compile(r"\b(compar\w+|diferenci\w+|versus|vs|frente a|en cambio|coinciden?)\b")
MAX_COMPARED = 2
UNANSWERED_RE = re.compile(
    r"no lo s[eé]|no (se )?(menciona|especifica|contiene|proporciona|incluye|encuentra|trata|aborda)n?\b.{0,120}\bfragmentos?\b"
    r"|\bfragmentos?\b.{0,60}\bno (se )?(menciona|especifica|contiene|proporciona|incluye|trata|aborda)n?\b",
    re.I | re.S,
)
# qwen2.5 a veces se pasa al chino a mitad de frase y sigue con texto inventado (visto con una
# fuente en portugués). Lo que viene después ya no sale de los fragmentos: se corta ahí.
FOREIGN_SCRIPT_RE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\uf900-\ufaff]")
UNANSWERED_CHARS = 200  # un «No lo sé» más adelante suele ser un matiz, no la respuesta


@dataclass
class Turn:
    rol: str  # "usuario" | "bot"
    contenido: str


@dataclass
class Options:
    """Opciones de la petición. Los valores por defecto conservan el comportamiento de v1."""

    nivel: str | None = None  # breve | didactico | profesional
    filtros: dict[str, str] = field(default_factory=dict)  # principio | pais | tipo_medio → valor
    comparar: list[str] = field(default_factory=list)  # ids de las dos fuentes a comparar
    web: bool = True  # el usuario puede apagar la búsqueda en internet


def _history_messages(history: list[Turn], turns: int, max_chars: int) -> list[Message]:
    messages: list[Message] = []
    for turn in history[-turns * 2 :] if turns > 0 else []:
        role = "user" if turn.rol == "usuario" else "assistant"
        content = turn.contenido[:max_chars]
        if role == "assistant":
            content = strip_citations(content)  # los números de cita antiguos ya no aplican
        messages.append({"role": role, "content": content})
    return messages


def _followup_query(question: str, history: list[Turn]) -> str | None:
    """Si la pregunta parece de seguimiento, la combina con las anteriores del usuario.

    Retrocede hasta la última pregunta que se entiende sola: en «¿y en ese caso?» → «¿y por qué?»
    la pregunta anterior tampoco basta.
    """
    if not FOLLOWUP_RE.search(question):
        return None
    previous: list[str] = []
    for turn in reversed(history):
        if turn.rol != "usuario":
            continue
        previous.insert(0, turn.contenido)
        if not FOLLOWUP_RE.search(turn.contenido) or len(previous) >= 3:
            break
    return " ".join([*previous, question]) if previous else None


def allowed_sources(index: Index, filters: dict[str, str]) -> set[str] | None:
    """Fuentes que cumplen todos los filtros de categoría, o None si no hay filtros."""
    active = {k: v for k, v in filters.items() if v}
    if not active:
        return None

    def fits(fuente: dict) -> bool:
        return (
            active.get("principio") in (None, *(fuente.get("principios") or []))
            and active.get("pais") in (None, fuente.get("pais"))
            and active.get("tipo_medio") in (None, *(fuente.get("tipo_medio") or []))
        )

    return {fid for fid, fuente in index.fuentes.items() if fits(fuente)}


def _sources_to_compare(question: str, options: Options, index: Index) -> list[str]:
    chosen = [fid for fid in options.comparar if fid in index.fuentes]
    if len(chosen) < 2 and COMPARE_RE.search(normalize(question)):
        # Con el nombre más largo primero, «Guía de ADEPA» gana al «Informe», que solo coincide en «ADEPA».
        q = normalize(question)
        length = {f: max(len(a) for a in index.aliases[f] if has_alias(a, q)) for f in index.mentioned_sources(question)}
        chosen = sorted(length, key=lambda f: (-length[f], f))
    return chosen[:MAX_COMPARED] if len(chosen) >= 2 else []


def _comparison_topic(question: str, compared: list[str], index: Index, extra: list[str] = ()) -> str:
    """El tema de una comparación, sin los nombres de las fuentes ni «compara».

    «Compara la Constitución argentina y la del Ecuador sobre el secreto de las fuentes»
    → «secreto de las fuentes»: si no, cada lado trae lo que más se parece a «Constitución».
    Solo se quitan los alias escritos como nombre (con mayúscula o número): «datos
    personales» en minúsculas es el tema, no el nombre de la Ley 25.326.
    """
    q = normalize(question)
    if len(q) != len(question):  # sin correspondencia de posiciones, mejor no tocar nada
        return question
    aliases = sorted({a for fid in compared for a in index.aliases[fid] if a}, key=len, reverse=True)
    keep = list(question)
    for alias in aliases:
        for m in alias_re(alias).finditer(q):
            name = question[m.start() : m.end()]
            if name[:1].isupper() or any(ch.isdigit() for ch in name):
                keep[m.start() : m.end()] = " " * len(name)
                q = q[: m.start()] + " " * len(name) + q[m.end() :]
    for term in extra:  # nombres de país y gentilicios («Perú», «peruana»)
        for m in re.finditer(rf"\b{re.escape(term)}\b", q):
            keep[m.start() : m.end()] = " " * (m.end() - m.start())
    topic = COMPARE_RE.sub(" ", normalize("".join(keep)))
    words = topic.translate(str.maketrans("", "", "¿?¡!.,;:")).split()
    glue = {"la", "el", "los", "las", "del", "de", "y", "e", "entre", "que", "dicen", "dice", "en",
            "se", "al", "sobre", "acerca", "respecto", "a"}
    while words and words[0] in glue:  # «… y la … sobre el secreto» → «secreto de las fuentes»
        words.pop(0)
    while words and words[-1] in glue:
        words.pop()
    return " ".join(words) if any(len(w) >= 5 for w in words) else question


def _merge(results: list[SearchResult]) -> SearchResult:
    cosines = [r.max_coseno for r in results if r.max_coseno is not None]
    return SearchResult(
        hits=[h for r in results for h in r.hits],
        max_bm25=max(r.max_bm25 for r in results),
        max_coseno=max(cosines) if cosines else None,
        uso_vectores=bool(cosines),
    )


def _interleave(first: list[Hit], second: list[Hit], limit: int) -> list[Hit]:
    merged: list[Hit] = []
    for hit in (h for pair in zip_longest(first, second) for h in pair if h):
        if all(hit.chunk is not m.chunk for m in merged):
            merged.append(hit)
    return merged[:limit]


async def _web_answer(question: str, provider: LLMProvider) -> AsyncIterator[dict]:
    """Respuesta sin confirmar con sitios confiables. Un fallo aquí no estropea lo ya respondido."""
    yield {"type": "web", "estado": "buscando"}
    started = time.perf_counter()
    empty = {"type": "web", "estado": "vacio", "mensaje": WEB_EMPTY}
    try:
        pages = await search_web(question)
    except Exception as exc:  # sin conexión, buscadores caídos…; el mensaje puede traer la pregunta
        log.warning("búsqueda web fallida: %s", type(exc).__name__)
        pages = []
    if not pages:
        yield empty
        return
    sources = [
        {"n": i, "titulo": p.titulo, "url": p.url, "sitio": p.sitio, "extracto": p.extracto[:280]}
        for i, p in enumerate(pages, 1)
    ]
    yield {"type": "web", "estado": "fuentes", "fuentes": sources}
    messages: list[Message] = [
        {"role": "system", "content": WEB_SYSTEM_PROMPT},
        {"role": "user", "content": web_prompt(question, pages)},
    ]
    text = ""
    try:
        async for token in provider.stream_chat(messages):
            text += token
            yield {"type": "web", "estado": "token", "text": token}
    except LLMError as exc:
        log.error("Error del proveedor LLM en la búsqueda web: %s", exc)
        yield {**empty, "mensaje": "No pude resumir estas páginas, pero puedes abrirlas."}
        return
    check = verify_citations(text, len(pages))
    log.info("respuesta web en %.1f s, citas=%s", time.perf_counter() - started, check["citadas"])
    yield {"type": "web", "estado": "fin", **check}


async def answer(
    question: str,
    history: list[Turn],
    index: Index,
    provider: LLMProvider,
    settings: Settings,
    options: Options | None = None,
    domain: Domain | None = None,
) -> AsyncIterator[dict]:
    question = question.strip()
    options = options or Options()
    domain = domain or load_domain()

    def fixed(text: str, motivo: str, **extra) -> list[dict]:
        """Respuesta que no pasa por el modelo."""
        fin = {"type": "fin", "citadas": [], "citas_invalidas": [], "sin_citas": False, "motivo": motivo}
        return [
            {"type": "fuentes", "fuentes": [], "avisos": extra.pop("avisos", [])},
            {"type": "token", "text": text},
            {**fin, "sugerencias": extra.pop("sugerencias", []), **extra},
        ]

    if GREETING_RE.match(question) or THANKS_RE.match(question):
        greeting = bool(GREETING_RE.match(question))
        ideas = suggest.examples(index, domain) if greeting else []
        for event in fixed(GREETING if greeting else THANKS, "saludo", sugerencias=ideas):
            yield event
        return

    if is_manipulation(question):
        log.info("consulta chars=%d control=manipulacion", len(question))
        for event in fixed(MANIPULATION, "manipulacion", sugerencias=suggest.examples(index, domain)):
            yield event
        return

    followup = _followup_query(question, history)
    if not followup and not options.comparar and is_ambiguous(question, index, domain):
        hits = index.search(question, top_k=6).hits
        ideas = suggest.improve(question, hits, index, domain) or suggest.examples(index, domain)
        log.info("consulta chars=%d control=aclaracion", len(question))
        for event in fixed(CLARIFY, "aclaracion", sugerencias=ideas):
            yield event
        return

    if problem := missing_reference(question, index):
        hits = index.search(question, top_k=6).hits
        log.info("consulta chars=%d control=premisa", len(question))
        for event in fixed(
            problem,
            "premisa",
            sugerencias=suggest.improve(question, hits, index, domain),
            directorio=suggest.directory(question, domain),
        ):
            yield event
        return

    started = time.perf_counter()
    web = settings.busqueda_web and options.web and not options.comparar and not options.filtros
    avisos: list[str] = []
    embed_model = getattr(provider, "embed_model", None)
    use_vectors = index.embeddings is not None and index.embed_model == embed_model

    def warn_no_vectors() -> None:
        if avisos:
            return
        if settings.responder_sin_embeddings:
            avisos.append("Búsqueda solo por palabras clave (embeddings no disponibles).")
        else:
            avisos.append(
                "El buscador semántico no está disponible (¿Ollama apagado?). Sin él no respondo "
                "con el corpus, porque no puedo distinguir bien las preguntas ajenas al tema."
            )

    if not use_vectors:
        warn_no_vectors()

    # País de la pregunta (o del turno anterior, en un seguimiento que no nombra ninguno).
    paises = countries.detect(question, index, domain)
    heredado = False
    if not paises and followup:
        paises = countries.inherited(history, index, domain)
        heredado = bool(paises)
    chosen = options.filtros.get("pais")
    if chosen and paises and chosen not in paises:
        log.info("consulta chars=%d control=filtro_pais", len(question))
        text = COUNTRY_CONFLICT.format(pregunta=" y ".join(paises), filtro=chosen)
        for event in fixed(text, "aclaracion"):
            yield event
        return

    allowed = allowed_sources(index, options.filtros)
    compared = _sources_to_compare(question, options, index)
    # Cada lado de una comparación: su nombre y sus fuentes.
    sides: list[tuple[str, set[str]]] = [(index.fuentes[f]["titulo_corto"], {f}) for f in compared]
    country_terms: list[str] = []
    prompt_countries = paises  # países que el modelo debe respetar al responder
    if not sides and len(paises) >= 2:
        pool = set(index.fuentes) if allowed is None else allowed
        named = paises[: countries.MAX_COUNTRIES]
        sides = [(c, countries.sources_of(c, index) & pool) for c in named]
        country_terms = countries.terms_of(paises, domain)
        if len(paises) > countries.MAX_COUNTRIES:
            avisos.append(f"Comparo solo {' y '.join(paises[:2])}: una tabla con más países no se lee bien.")
        # Un filtro puede dejar a un país sin fuentes: sin ellas no hay comparación posible.
        sides = [(c, scope) for c, scope in sides if scope]
        if len(sides) < 2:
            left_out = [c for c in named if c not in {name for name, _ in sides}]
            allowed = sides[0][1] if sides else set()
            prompt_countries = [sides[0][0]] if sides else paises
            if sides:
                avisos.append(
                    f"Los filtros elegidos dejan fuera {' y '.join(left_out)}: respondo solo sobre {sides[0][0]}."
                )
            sides = []
    elif not sides and paises:
        own = countries.sources_of(paises[0], index)
        allowed = own if allowed is None else allowed & own
        country_terms = countries.terms_of(paises, domain)

    def bm25_text(query: str, scope: set[str] | None) -> str:
        """Con fuentes en portugués al alcance, la consulta de palabras lleva también su glosario."""
        ids = index.fuentes if scope is None else scope
        if any(index.fuentes[f].get("idioma") == "pt" for f in ids):
            return countries.expand_pt(query, domain)
        return query

    async def embed(text: str) -> list[float] | None:
        if not use_vectors:
            return None
        try:
            return (await provider.embed([text]))[0]
        except LLMError as exc:
            log.warning("Sin vectores para esta consulta: %s", exc)
            warn_no_vectors()
            return None

    async def search(query: str) -> tuple[SearchResult, bool]:
        per_source = settings.retrieval_max_per_source
        if not sides:
            # Ya se busca solo en ese país: «peruana» no informa nada a BM25. El embedding que ordena
            # sí la conserva, porque las preguntas curadas del puente nombran el país; la evidencia se
            # mide sin ella, o «la ley de Colombia» acercaría a la ley colombiana cualquier pregunta.
            topic = countries.without(query, country_terms)
            vector = await embed(query)
            result = index.search(
                bm25_text(topic, allowed), vector, top_k=settings.retrieval_top_k, allowed=allowed, max_per_source=per_source
            )
            if topic == query or vector is None:
                return result, has_evidence(result, settings)
            bare_vector = await embed(topic)
            if bare_vector is None:  # falló solo este embedding: vale el de la búsqueda que sí funcionó
                return result, has_evidence(result, settings)
            bare = index.search(bm25_text(topic, allowed), bare_vector, top_k=1, allowed=allowed)
            gate = SearchResult(hits=result.hits, max_bm25=result.max_bm25, max_coseno=bare.max_coseno, uso_vectores=True)
            return result, has_evidence(gate, settings)
        # Comparación: cada lado se ordena por el tema («secreto de las fuentes»), que no arrastra
        # los nombres de las fuentes; la evidencia se mide también con la pregunta entera, porque
        # un tema corto da cosenos bajos frente a artículos largos.
        share = max(1, settings.retrieval_top_k // len(sides))
        topic = _comparison_topic(query, compared, index, country_terms)
        whole = (query, await embed(query))
        shared = [(topic, await embed(topic))] if topic != query else []
        found = []
        for name, scope in sides:
            searches = shared
            if country_terms and topic != query:
                # «libertad de expresión en Perú»: con el país, el vector de cada lado encuentra la
                # pregunta curada de ese país; BM25 sigue usando solo el tema.
                searches = [(topic, await embed(f"{topic} en {name}"))]
            found.append(
                [
                    index.search(bm25_text(q, scope), v, top_k=share, allowed=scope, max_per_source=per_source)
                    for q, v in [*searches, whole]
                ]
            )
        result = _merge([side[0] for side in found])
        scores = [r for side in found for r in side]
        cosines = [r.max_coseno for r in scores if r.max_coseno is not None]
        gate = SearchResult(
            hits=result.hits,
            max_bm25=max(r.max_bm25 for r in scores),
            max_coseno=max(cosines) if cosines else None,
            uso_vectores=bool(cosines),
        )
        # Cada lado necesita sus propios fragmentos: con uno vacío, el modelo inventaría la otra mitad.
        every_side = all(any(r.hits for r in side) for side in found)
        return result, every_side and has_evidence(gate, settings)

    # Primero la pregunta sola: así una pregunta nueva fuera de dominio no hereda la evidencia
    # de la anterior. Solo si no hay evidencia y suena a seguimiento se busca con el contexto.
    result, enough = await search(question)
    if followup:
        with_context, context_enough = await search(followup)
        if not enough:
            result, enough = with_context, context_enough
        elif context_enough:
            # «¿y si es de interés público?» ya tiene evidencia, pero sin el tema: se completa con el
            # contexto, detrás de los fragmentos de la propia pregunta, que es la que se responde.
            result.hits = _interleave(result.hits, with_context.hits, settings.retrieval_top_k)

    # Solo métricas, nunca el texto del usuario (privacidad).
    log.info(
        "consulta chars=%d bm25=%.2f coseno=%s evidencia=%s",
        len(question),
        result.max_bm25,
        f"{result.max_coseno:.3f}" if result.max_coseno is not None else "-",
        enough,
    )

    if not enough:
        ideas = suggest.improve(question, result.hits, index, domain) or suggest.examples(index, domain)
        text = NO_EVIDENCE
        if paises:
            # Nunca se responde con otro país sin decirlo: a lo sumo se ofrece.
            text = NO_EVIDENCE_COUNTRY.format(paises=" ni ".join(paises[:2]) if len(paises) > 1 else paises[0])
            anywhere = index.search(bm25_text(followup or question, None), await embed(followup or question))
            if has_evidence(anywhere, settings):
                others = sorted({h.fuente.get("pais") for h in anywhere.hits} & set(domain.paises) - set(paises))
                if others:
                    text += OTHER_COUNTRIES.format(paises=", ".join(others))
        elif allowed is not None:
            avisos.append("La búsqueda está limitada por la categoría elegida: prueba a quitar el filtro.")
        *opening, fin = fixed(
            text,
            "sin_evidencia",
            avisos=avisos,
            sugerencias=ideas,
            directorio=suggest.directory(question, domain),
        )
        for event in opening:
            yield event
        if web and on_topic(question):
            # Al buscador externo solo va la pregunta actual, nunca los turnos anteriores.
            web_query = question + (f" ({', '.join(paises)})" if heredado else "")
            async for event in _web_answer(web_query, provider):
                yield event
        yield fin
        return

    hits = result.hits
    topic = followup or question
    passages = [index.passage(topic, h.chunk["texto"]) for h in hits]
    yield {
        "type": "fuentes",
        "fuentes": [hit_payload(i + 1, h, passages[i]) for i, h in enumerate(hits)],
        "avisos": avisos,
    }

    messages: list[Message] = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += _history_messages(history, settings.history_turns, settings.max_message_chars)
    names = [name for name, _ in sides]
    # Quien pide un artículo por su número quiere el artículo entero.
    whole = bool(ARTICLE_QUERY_RE.search(normalize(question)))
    prompt = user_prompt(question, hits, options.nivel, names, None if whole else passages, prompt_countries if not sides else None)
    messages.append({"role": "user", "content": prompt})

    full = []
    cut = False
    stream = provider.stream_chat(messages)
    try:
        async for token in stream:
            if bad := FOREIGN_SCRIPT_RE.search(token):
                token, cut = token[: bad.start()] + "…", True
            full.append(token)
            yield {"type": "token", "text": token}
            if cut:
                log.warning("Respuesta cortada: el modelo cambió de escritura")
                break
    except LLMError as exc:
        log.error("Error del proveedor LLM: %s", exc)
        yield {"type": "error", "mensaje": str(exc)}
        return
    finally:
        if cut and hasattr(stream, "aclose"):
            await stream.aclose()

    check = verify_citations("".join(full), len(hits))
    log.info(
        "respuesta en %.1f s, citas=%s inválidas=%s",
        time.perf_counter() - started,
        check["citadas"],
        check["citas_invalidas"],
    )
    if web and UNANSWERED_RE.search("".join(full)[:UNANSWERED_CHARS]) and on_topic(question):
        async for event in _web_answer(question, provider):
            yield event
    asked = [t.contenido for t in history if t.rol == "usuario"]
    cited = [h for i, h in enumerate(hits, 1) if i in check["citadas"]] or hits
    yield {
        "type": "fin",
        **check,
        "motivo": "respuesta",
        "cortada": cut,
        "excepciones_dudosas": unsupported_exceptions("".join(full), [h.chunk["texto"] for h in cited]),
        "sugerencias": suggest.followups(question, cited, asked, index, domain),
    }
