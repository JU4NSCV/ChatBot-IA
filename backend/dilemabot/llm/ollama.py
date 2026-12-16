"""Proveedor Ollama (modelos locales). API: https://github.com/ollama/ollama/blob/main/docs/api.md"""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator

import httpx

from .base import LLMError, Message


log = logging.getLogger(__name__)


class OllamaProvider:
    name = "ollama"

    def __init__(
        self,
        host: str,
        model: str,
        embed_model: str,
        temperature: float = 0.2,
        num_ctx: int = 8192,
        timeout_s: float = 180.0,
        num_thread: int = 0,
        embed_cpu: bool = False,
        max_tokens: int = 900,
        keep_alive: str = "30m",
        num_gpu: int = -1,
    ) -> None:
        self.host = host.rstrip("/")
        self.model = model
        self.embed_model = embed_model
        self.temperature = temperature
        self.num_ctx = num_ctx
        self.num_thread = num_thread
        self.embed_cpu = embed_cpu
        self.max_tokens = max_tokens
        self.keep_alive = keep_alive
        self.num_gpu = num_gpu
        # Conexión rápida para detectar que Ollama no está corriendo; lectura larga porque
        # en CPU el primer token puede tardar.
        self.timeout = httpx.Timeout(timeout_s, connect=5.0)

    def _options(self, **extra) -> dict:
        if self.num_thread > 0:
            extra["num_thread"] = self.num_thread
        return extra

    def _chat_options(self, **extra) -> dict:
        if self.num_gpu >= 0:
            extra["num_gpu"] = self.num_gpu
        return self._options(num_ctx=self.num_ctx, **extra)

    async def stream_chat(self, messages: list[Message]) -> AsyncIterator[str]:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "keep_alive": self.keep_alive,
            "think": False,  # los modelos que razonan tardarían demasiado; los demás lo ignoran
            "options": self._chat_options(temperature=self.temperature, num_predict=self.max_tokens),
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                async with client.stream("POST", f"{self.host}/api/chat", json=payload) as resp:
                    if resp.status_code != 200:
                        body = (await resp.aread()).decode("utf-8", "replace")
                        raise LLMError(_explain(resp.status_code, body, self.model))
                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        data = json.loads(line)
                        if "error" in data:
                            log.error("Ollama: %s", data["error"])
                            raise LLMError("El modelo local falló al responder. Vuelve a intentarlo.")
                        chunk = data.get("message", {}).get("content", "")
                        if chunk:
                            yield chunk
                        if data.get("done"):
                            if data.get("done_reason") == "length":
                                yield "\n\n*(La respuesta se cortó por su longitud.)*"
                            break
        except httpx.ConnectError as exc:
            raise LLMError(
                f"No se pudo conectar con Ollama en {self.host}. ¿Está en ejecución (`ollama serve`)?"
            ) from exc
        except httpx.TimeoutException as exc:
            raise LLMError("Ollama tardó demasiado en responder.") from exc
        except httpx.HTTPError as exc:
            raise LLMError("Se cortó la conexión con Ollama. Vuelve a intentarlo.") from exc

    async def warm_up(self, system_prompt: str) -> None:
        """Carga ambos modelos y deja leído el prompt de sistema: la primera pregunta no paga ese costo."""
        await self.embed(["hola"])
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": "hola"}],
            "stream": False,
            "think": False,
            "keep_alive": self.keep_alive,
            "options": self._chat_options(temperature=0, num_predict=1),
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(f"{self.host}/api/chat", json=payload)
        except httpx.HTTPError as exc:
            raise LLMError("No se pudo cargar el modelo local.") from exc
        if resp.status_code != 200:
            raise LLMError(_explain(resp.status_code, resp.text, self.model))

    async def complete_json(self, messages: list[Message], schema: dict) -> dict:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "keep_alive": self.keep_alive,
            "think": False,
            "format": schema,  # Ollama restringe la salida a este esquema
            "options": self._chat_options(temperature=0, num_predict=self.max_tokens),
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(f"{self.host}/api/chat", json=payload)
        except httpx.ConnectError as exc:
            raise LLMError(f"No se pudo conectar con Ollama en {self.host}.") from exc
        except httpx.TimeoutException as exc:
            raise LLMError("Ollama tardó demasiado en responder.") from exc
        except httpx.HTTPError as exc:
            raise LLMError("Se cortó la conexión con Ollama.") from exc
        if resp.status_code != 200:
            raise LLMError(_explain(resp.status_code, resp.text, self.model))
        try:
            data = json.loads(resp.json()["message"]["content"])
        except (KeyError, ValueError) as exc:
            raise LLMError("El modelo devolvió un análisis con formato inválido.") from exc
        if not isinstance(data, dict):
            raise LLMError("El modelo devolvió un análisis con formato inválido.")
        return data

    async def embed(self, texts: list[str]) -> list[list[float]]:
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.host}/api/embed",
                    json={
                        "model": self.embed_model,
                        "input": texts,
                        "keep_alive": self.keep_alive,
                        "options": self._options(**({"num_gpu": 0} if self.embed_cpu else {})),
                    },
                )
        except httpx.ConnectError as exc:
            raise LLMError(f"No se pudo conectar con Ollama en {self.host}.") from exc
        except httpx.TimeoutException as exc:
            raise LLMError("Ollama tardó demasiado en calcular embeddings.") from exc
        except httpx.HTTPError as exc:
            raise LLMError("Se cortó la conexión con Ollama.") from exc
        if resp.status_code != 200:
            raise LLMError(_explain(resp.status_code, resp.text, self.embed_model))
        embeddings = resp.json().get("embeddings")
        if not embeddings or len(embeddings) != len(texts):
            raise LLMError("Ollama devolvió embeddings vacíos o incompletos.")
        return embeddings

    async def health(self) -> dict:
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(5.0)) as client:
                resp = await client.get(f"{self.host}/api/tags")
            resp.raise_for_status()
        except httpx.HTTPError:
            return {
                "ok": False,
                "proveedor": self.name,
                "modelo": self.model,
                "detalle": f"Ollama no responde en {self.host}",
            }
        installed = {m.get("name", "") for m in resp.json().get("models", [])}
        missing = [m for m in (self.model, self.embed_model) if not _has_model(installed, m)]
        return {
            "ok": self.model not in missing,
            "proveedor": self.name,
            "modelo": self.model,
            "modelo_embeddings": self.embed_model,
            "faltan": missing,
            "detalle": "listo" if not missing else f"Faltan modelos: {', '.join(missing)} (ollama pull …)",
        }


def _has_model(installed: set[str], name: str) -> bool:
    # «bge-m3» equivale a «bge-m3:latest».
    return name in installed or f"{name}:latest" in installed


def _explain(status: int, body: str, model: str) -> str:
    if status == 404 or "not found" in body.lower():
        return f"El modelo «{model}» no está descargado en Ollama. Ejecute: ollama pull {model}"
    # El cuerpo puede traer rutas internas: se deja en el registro, no en el mensaje al usuario.
    log.error("Ollama respondió %s: %s", status, body[:300])
    return "El modelo local no pudo responder. Vuelve a intentarlo."
