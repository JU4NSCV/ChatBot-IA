"""Configuración leída de variables de entorno (y de un archivo .env opcional)."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

# backend/dilemabot/core/config.py → raíz del repositorio
ROOT = Path(__file__).resolve().parents[3]
KNOWLEDGE_DIR = ROOT / "knowledge"
DOCS_DIR = KNOWLEDGE_DIR / "documentos"  # corpus en Markdown (lo que se ingiere)
PDF_DIR = KNOWLEDGE_DIR / "pdf"  # originales, se sirven en /corpus/pdf/
FUENTES_PATH = KNOWLEDGE_DIR / "fuentes.yaml"
DOMINIO_PATH = KNOWLEDGE_DIR / "dominio.yaml"  # principios, riesgos y detectores
PREGUNTAS_PATH = KNOWLEDGE_DIR / "preguntas.yaml"  # preguntas sugeridas
DIRECTORIO_PATH = KNOWLEDGE_DIR / "directorio.yaml"  # enlaces a fuentes oficiales
SITIOS_WEB_PATH = KNOWLEDGE_DIR / "sitios_web.yaml"  # dónde puede buscar el chat si el corpus no alcanza
BORRADORES_DIR = KNOWLEDGE_DIR / "casos" / "borradores"  # simulador y calibración del revisor
EVALUACION_PATH = KNOWLEDGE_DIR / "evaluacion" / "preguntas.yaml"  # banco de pruebas
DATOS_DIR = ROOT / "datos"  # valoraciones y resultados de evaluación (no se versiona)
INDEX_DIR = KNOWLEDGE_DIR / "indice"  # generado por dilemabot-ingest
FRONTEND_DIR = ROOT / "frontend"


def _load_dotenv(path: Path) -> None:
    """Carga KEY=VALUE de .env sin pisar variables ya definidas en el entorno."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        if value:  # una variable vacía (p. ej. ANTHROPIC_API_KEY=) se trata como no definida
            os.environ.setdefault(key.strip(), value)


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


def _flag(name: str, default: str) -> bool:
    return _env(name, default).lower() in {"1", "true", "si", "sí"}


@dataclass(frozen=True)
class Settings:
    llm_provider: str = "ollama"
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    ollama_embed_model: str = "bge-m3"
    llm_temperature: float = 0.2
    llm_num_ctx: int = 8192
    llm_timeout_s: float = 180.0
    llm_max_tokens: int = 900  # tope por respuesta: un modelo pequeño puede repetirse sin fin
    ollama_keep_alive: str = "30m"  # tiempo que el modelo sigue cargado tras la última pregunta
    ollama_precalentar: bool = True  # cargar los modelos al arrancar el servidor
    ollama_num_gpu: int = -1  # capas del modelo de respuestas en la GPU; -1 = lo decide Ollama
    ollama_num_thread: int = 0  # 0 = lo decide Ollama
    ollama_embed_cpu: bool = False  # True = embeddings en CPU (deja la VRAM al modelo de respuestas)

    claude_model: str = "claude-opus-5-5"
    claude_effort: str = "medium"  # low | medium | high | xhigh | max
    claude_max_tokens: int = 64000

    retrieval_top_k: int = 4
    retrieval_max_per_source: int = 2
    evidence_min_bm25: float = 7.0
    evidence_min_cosine: float = 0.55  # basta por sí solo
    evidence_min_cosine_bm25: float = 0.48  # mínimo cuando BM25 ya supera su umbral

    history_turns: int = 6
    max_message_chars: int = 2000

    revisor_timeout_s: float = 300.0  # tiempo máximo de una revisión completa
    revisor_lote: int = 3  # párrafos por llamada al modelo

    busqueda_web: bool = True  # buscar en sitios confiables cuando el corpus no alcanza
    # Sin embeddings, BM25 no distingue las preguntas ajenas («receta» coincide con «recetas»,
    # ingresos, de la LGPD): por defecto se responde «No lo sé». Activar solo para desarrollo.
    responder_sin_embeddings: bool = False

    index_dir: Path = field(default=INDEX_DIR)
    datos_dir: Path = field(default=DATOS_DIR)


def load_settings() -> Settings:
    _load_dotenv(ROOT / ".env")
    return Settings(
        llm_provider=_env("LLM_PROVIDER", "ollama").lower(),
        ollama_host=_env("OLLAMA_HOST", "http://localhost:11434").rstrip("/"),
        ollama_model=_env("OLLAMA_MODEL", "qwen2.5:7b"),
        ollama_embed_model=_env("OLLAMA_EMBED_MODEL", "bge-m3"),
        llm_temperature=float(_env("LLM_TEMPERATURE", "0.2")),
        llm_num_ctx=int(_env("LLM_NUM_CTX", "8192")),
        llm_timeout_s=float(_env("LLM_TIMEOUT_S", "180")),
        llm_max_tokens=int(_env("LLM_MAX_TOKENS", "900")),
        ollama_keep_alive=_env("OLLAMA_KEEP_ALIVE", "30m"),
        ollama_precalentar=_flag("OLLAMA_PRECALENTAR", "1"),
        ollama_num_gpu=int(_env("OLLAMA_NUM_GPU", "-1")),
        ollama_num_thread=int(_env("OLLAMA_NUM_THREAD", "0")),
        ollama_embed_cpu=_flag("OLLAMA_EMBED_CPU", "0"),
        claude_model=_env("CLAUDE_MODEL", "claude-opus-5-5"),
        claude_effort=_env("CLAUDE_EFFORT", "medium"),
        claude_max_tokens=int(_env("CLAUDE_MAX_TOKENS", "64000")),
        retrieval_top_k=int(_env("RETRIEVAL_TOP_K", "4")),
        retrieval_max_per_source=int(_env("RETRIEVAL_MAX_PER_SOURCE", "2")),
        evidence_min_bm25=float(_env("EVIDENCE_MIN_BM25", "7.0")),
        evidence_min_cosine=float(_env("EVIDENCE_MIN_COSINE", "0.55")),
        evidence_min_cosine_bm25=float(_env("EVIDENCE_MIN_COSINE_BM25", "0.48")),
        history_turns=int(_env("HISTORY_TURNS", "6")),
        revisor_timeout_s=float(_env("REVISOR_TIMEOUT", "300")),
        revisor_lote=int(_env("REVISOR_LOTE", "3")),
        busqueda_web=_flag("BUSQUEDA_WEB", "1"),
        responder_sin_embeddings=_flag("RESPONDER_SIN_EMBEDDINGS", "0"),
    )


def utf8_console() -> None:
    """Evita que un «→» tumbe los comandos cuando Windows redirige la salida en cp1252."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
