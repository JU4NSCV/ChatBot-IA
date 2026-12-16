"""Endpoints HTTP de DilemaBot."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator
from datetime import date

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from ..analysis import (
    MAX_BYTES,
    DocumentError,
    DraftError,
    Reviewer,
    extract_text,
    grade,
    load_drafts,
    review,
    split_draft,
)
from ..chat import Options, Turn, answer
from ..chat.suggest import directory, improve
from ..core.config import BORRADORES_DIR, FUENTES_PATH
from ..core.domain import Domain
from ..retrieval import Index, corpus_date, load_fuentes
from .schemas import ChatRequest, GradeRequest, RatingRequest, ReviewRequest, SuggestRequest

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


def _stream(events: AsyncIterator[dict]) -> StreamingResponse:
    async def safe() -> AsyncIterator[str]:
        try:
            async for event in events:
                yield _sse(event)
        except Exception:  # ya se envió el 200: el fallo llega como evento, sin detalles internos
            ref = uuid.uuid4().hex[:8]
            log.exception("Error inesperado en el streaming ref=%s", ref)
            mensaje = f"Ocurrió un error inesperado (ref. {ref}). Vuelve a intentarlo."
            yield _sse({"type": "error", "mensaje": mensaje})

    return StreamingResponse(
        safe(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _index(request: Request) -> Index:
    index: Index | None = request.app.state.index
    if index is None:
        raise HTTPException(503, "El índice no está generado. Ejecute: dilemabot-ingest")
    return index


def _reviewer(request: Request) -> Reviewer:
    state = request.app.state
    if state.reviewer is None:
        state.reviewer = Reviewer(_index(request), state.domain)
    return state.reviewer


@router.get("/salud")
async def salud(request: Request) -> dict:
    """Estado del modelo de lenguaje y del índice."""
    index: Index | None = request.app.state.index
    return {
        "llm": await request.app.state.provider.health(),
        "indice": {
            "cargado": index is not None,
            "fragmentos": len(index.chunks) if index else 0,
            "vectores": bool(index is not None and index.embeddings is not None),
        },
        "corpus_actualizado": corpus_date(FUENTES_PATH),
        "busqueda_web": request.app.state.settings.busqueda_web,
    }


@router.get("/fuentes")
async def fuentes() -> list[dict]:
    """Fuentes del corpus con su país, enlace y vigencia."""
    keys = ("id", "titulo", "titulo_corto", "pais", "tipo", "organismo", "url", "vigencia", "nota_vigencia")
    return [{k: f.get(k) for k in keys} for f in load_fuentes(FUENTES_PATH).values()]


@router.get("/categorias")
async def categorias(request: Request) -> dict:
    """Categorías para explorar el corpus, con preguntas que sí tienen respuesta."""
    domain: Domain = request.app.state.domain
    sources = load_fuentes(FUENTES_PATH)
    # Una pregunta que apunta a una fuente que ya no existe no tumba el panel: se omite y se avisa.
    known = [q for q in domain.preguntas if q.get("fuente") in sources and q.get("texto")]
    if len(known) < len(domain.preguntas):
        log.warning("preguntas.yaml: %d preguntas con una fuente desconocida", len(domain.preguntas) - len(known))

    def questions(keep) -> list[dict]:
        return [{"texto": q["texto"], "tipo": q.get("tipo", "")} for q in known if keep(q)]

    def group(filter_key: str, labels: dict[str, str], keep) -> list[dict]:
        items = [
            {
                "filtro": {filter_key: key},
                "nombre": label,
                "preguntas": questions(lambda q, key=key: keep(q, key)),
            }
            for key, label in labels.items()
        ]
        return [i for i in items if i["preguntas"]]  # una categoría sin contenido no se muestra

    countries = {f["pais"]: f["pais"] for f in sources.values()}
    return {
        "principios": group("principio", domain.principios, lambda q, k: k in q.get("principios", [])),
        "paises": group("pais", countries, lambda q, k: sources[q["fuente"]]["pais"] == k),
        "tipos_medio": group(
            "tipo_medio", domain.tipos_medio, lambda q, k: k in sources[q["fuente"]].get("tipo_medio", [])
        ),
        "casos": questions(lambda q: q["tipo"] == "caso"),
    }


@router.get("/directorio")
async def directorio(request: Request) -> list[dict]:
    """Enlaces estáticos a fuentes oficiales."""
    keys = ("nombre", "descripcion", "pais", "url")
    return [{k: d[k] for k in keys} for d in request.app.state.domain.directorio]


@router.post("/chat")
async def chat(body: ChatRequest, request: Request) -> StreamingResponse:
    """Responde en streaming (Server-Sent Events). Ver `chat.pipeline` para los tipos de evento."""
    if not body.mensaje.strip():
        raise HTTPException(422, "El mensaje está vacío.")
    index = _index(request)
    state = request.app.state
    history = [Turn(h.rol, h.contenido) for h in body.historial]
    options = Options(body.nivel, body.filtros.model_dump(exclude_none=True), body.comparar, body.web)
    return _stream(answer(body.mensaje, history, index, state.provider, state.settings, options, state.domain))


@router.post("/sugerir")
async def sugerir(body: SuggestRequest, request: Request) -> dict:
    """«Mejorar mi pregunta»: versiones concretas que el corpus puede responder. No usa el modelo."""
    index = _index(request)
    domain: Domain = request.app.state.domain
    previous = next((h.contenido for h in reversed(body.historial) if h.rol == "usuario"), "")
    ideas: list[dict] = []
    for query in filter(None, (body.mensaje, previous and f"{previous} {body.mensaje}")):
        ideas = improve(query, index.search(query, top_k=6).hits, index, domain)
        if ideas:
            break
    return {"sugerencias": ideas, "directorio": [] if ideas else directory(body.mensaje, domain)}


@router.post("/valorar", status_code=204)
async def valorar(body: RatingRequest, request: Request) -> None:
    """Guarda la valoración sin la pregunta ni la respuesta."""
    known = load_fuentes(FUENTES_PATH)
    record = {
        "fecha": date.today().isoformat(),
        "valoracion": body.valoracion,
        "motivo": body.motivo,
        "fuentes": [f for f in body.fuentes if f in known],
    }
    folder = request.app.state.settings.datos_dir
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "valoraciones.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


@router.post("/extraer")
async def extraer(request: Request, nombre: str) -> dict:
    """Texto de un borrador .txt, .docx o .pdf (cuerpo binario). No se guarda."""
    data = bytearray()
    async for part in request.stream():
        data += part
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "El archivo supera los 5 MB.")
    try:
        # pypdf y el XML del .docx ocupan la CPU: fuera del bucle, para no frenar los demás chats
        return {"texto": await asyncio.to_thread(extract_text, nombre, bytes(data))}
    except DocumentError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/revisar")
async def revisar(body: ReviewRequest, request: Request) -> StreamingResponse:
    """Revisa un borrador. Ver `analysis.review` para los tipos de evento."""
    try:
        split_draft(body.borrador)  # los límites se comprueban antes de empezar el streaming
    except DraftError as exc:
        raise HTTPException(422, str(exc)) from exc
    state = request.app.state
    provider = None if body.solo_semaforo else state.local_provider
    return _stream(review(body.borrador, _reviewer(request), provider, state.settings, body.pais or None))


@router.get("/simulador")
async def simulador(request: Request) -> dict:
    """Casos disponibles y tipos de problema que se pueden marcar."""
    domain: Domain = request.app.state.domain
    return {
        "casos": [{"id": d["id"], "titulo": d["titulo"]} for d in load_drafts(BORRADORES_DIR).values()],
        "riesgos": [{"id": r["id"], "nombre": r["nombre"]} for r in domain.riesgos if r["estado"] == "activo"],
    }


@router.get("/revisor/paises")
async def revisor_paises(request: Request) -> dict:
    """Países con normas auditadas para el revisor (Argentina siempre)."""
    return {"paises": ["Argentina", *[p for p in _reviewer(request).countries() if p != "Argentina"]]}


def _draft(draft_id: str) -> dict:
    draft = load_drafts(BORRADORES_DIR).get(draft_id)
    if draft is None:
        raise HTTPException(404, "Ese caso no existe.")
    return draft


@router.get("/simulador/{draft_id}")
async def caso(draft_id: str) -> dict:
    """Un caso, sin revelar si tiene fallos ni cuántos."""
    draft = _draft(draft_id)
    return {k: draft[k] for k in ("id", "titulo", "parrafos")}


@router.post("/simulador/{draft_id}")
async def corregir(draft_id: str, body: GradeRequest, request: Request) -> dict:
    """Corrige las marcas contra la anotación. `revisor` es lo que habría marcado DilemaBot."""
    draft = _draft(draft_id)
    marks = [(m.parrafo, m.riesgo) for m in body.marcas]
    result = grade(draft, marks, _index(request), request.app.state.domain)
    flagged = _reviewer(request).preliminary(draft["parrafos"])["observaciones"]
    return {**result, "revisor": [{"parrafo": o["parrafo"], "nombre": o["nombre"]} for o in flagged if o["citas"]]}
