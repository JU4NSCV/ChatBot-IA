"""Capa de modelos de lenguaje: proveedores intercambiables detrás de `LLMProvider`."""

from ..core.config import Settings
from .base import LLMError, LLMProvider, Message
from .ollama import OllamaProvider

__all__ = ["LLMError", "LLMProvider", "Message", "OllamaProvider", "get_local_provider", "get_provider"]


def _ollama(settings: Settings) -> OllamaProvider:
    return OllamaProvider(
        host=settings.ollama_host,
        model=settings.ollama_model,
        embed_model=settings.ollama_embed_model,
        temperature=settings.llm_temperature,
        num_ctx=settings.llm_num_ctx,
        timeout_s=settings.llm_timeout_s,
        num_thread=settings.ollama_num_thread,
        embed_cpu=settings.ollama_embed_cpu,
        max_tokens=settings.llm_max_tokens,
        keep_alive=settings.ollama_keep_alive,
        num_gpu=settings.ollama_num_gpu,
    )


def get_local_provider(settings: Settings) -> LLMProvider:
    """Siempre Ollama: los borradores del Revisor no salen del equipo, aunque el chat use Claude."""
    return _ollama(settings)


def get_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "ollama":
        return _ollama(settings)
    if settings.llm_provider == "claude":
        from .claude import ClaudeProvider  # importa el SDK solo si se usa

        # Claude redacta; Ollama sigue calculando los embeddings de la búsqueda.
        return ClaudeProvider(
            model=settings.claude_model,
            embedder=_ollama(settings),
            effort=settings.claude_effort,
            max_tokens=settings.claude_max_tokens,
            timeout_s=settings.llm_timeout_s,
        )
    raise ValueError(f"Proveedor LLM no soportado: {settings.llm_provider!r} (use ollama o claude)")
