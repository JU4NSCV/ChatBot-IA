"""Punto de entrada de DilemaBot: arma la aplicación web.

Ejecutar:  uvicorn dilemabot.main:app --port 8000
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .api import router
from .chat.prompts import SYSTEM_PROMPT
from .core.config import FRONTEND_DIR, FUENTES_PATH, PDF_DIR, load_settings
from .core.domain import load_domain
from .llm import LLMError, get_local_provider, get_provider
from .retrieval import Index

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("dilemabot")


async def _warm_up(provider) -> None:
    started = time.perf_counter()
    try:
        await provider.warm_up(SYSTEM_PROMPT)
        log.info("Modelo listo en %.0f s", time.perf_counter() - started)
    except LLMError as exc:
        log.warning("Sin precalentar: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = load_settings()
    app.state.settings = settings
    app.state.domain = load_domain()
    app.state.provider = get_provider(settings)
    app.state.local_provider = (
        app.state.provider if settings.llm_provider == "ollama" else get_local_provider(settings)
    )
    app.state.reviewer = None  # se crea con el primer uso
    try:
        app.state.index = Index.load(settings.index_dir, FUENTES_PATH)
        log.info(
            "Índice cargado: %d fragmentos, vectores=%s",
            len(app.state.index.chunks),
            app.state.index.embeddings is not None,
        )
    except FileNotFoundError as exc:
        app.state.index = None
        log.warning("%s", exc)
    log.info("Proveedor LLM: %s · %s", app.state.provider.name, app.state.provider.model)
    warming = None
    if settings.ollama_precalentar and settings.llm_provider == "ollama":
        warming = asyncio.create_task(_warm_up(app.state.provider))  # sin retrasar el arranque
    yield
    if warming:
        warming.cancel()


app = FastAPI(title="DilemaBot", version="0.2.0", lifespan=lifespan)


FIELD_LABEL = {"mensaje": "Tu pregunta", "borrador": "El borrador"}


@app.exception_handler(RequestValidationError)
async def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
    """Traduce los errores de validación a una frase que el usuario entienda."""
    error = exc.errors()[0]
    label = FIELD_LABEL.get(str(error["loc"][-1]))
    if label and error["type"] == "string_too_long":
        limit = f"{error['ctx']['max_length']:,}".replace(",", ".")
        detail = f"{label} supera los {limit} caracteres. Acorta el texto e inténtalo de nuevo."
    elif label and error["type"] == "string_too_short":
        detail = f"{label} está vacío. Escribe algo para continuar."
    else:
        detail = "La solicitud no es válida. Recarga la página e inténtalo de nuevo."
    return JSONResponse({"detail": detail}, status_code=422)


@app.exception_handler(Exception)
async def unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    """Nunca expone trazas ni rutas: solo una referencia que se puede buscar en el registro."""
    ref = uuid.uuid4().hex[:8]
    log.error("Error inesperado ref=%s", ref, exc_info=exc)
    detail = f"Ocurrió un error inesperado (ref. {ref}). Vuelve a intentarlo."
    return JSONResponse({"detail": detail}, status_code=500)


app.include_router(router)
app.mount("/corpus/pdf", StaticFiles(directory=PDF_DIR), name="pdf")
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
