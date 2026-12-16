"""Contratos de entrada de la API (validación con Pydantic)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

MAX_HISTORY_ITEMS = 40


class HistoryItem(BaseModel):
    rol: Literal["usuario", "bot"]
    contenido: str = Field(max_length=8000)


class Filters(BaseModel):
    principio: str | None = Field(default=None, max_length=60)
    pais: str | None = Field(default=None, max_length=60)
    tipo_medio: str | None = Field(default=None, max_length=60)


class SuggestRequest(BaseModel):
    mensaje: str = Field(min_length=1, max_length=2000)
    historial: list[HistoryItem] = Field(default_factory=list, max_length=MAX_HISTORY_ITEMS)


class ChatRequest(SuggestRequest):
    # Ampliaciones de v2: todas opcionales.
    nivel: Literal["breve", "didactico", "profesional"] | None = None
    filtros: Filters = Field(default_factory=Filters)
    comparar: list[str] = Field(default_factory=list, max_length=2)
    web: bool = True


class RatingRequest(BaseModel):
    """Valoración de una respuesta. No admite el texto de la pregunta ni el de la respuesta."""

    valoracion: Literal["util", "no_util"]
    motivo: Literal["incorrecta", "incompleta", "cita_equivocada", "confusa"] | None = None
    fuentes: list[str] = Field(default_factory=list, max_length=10)


class ReviewRequest(BaseModel):
    borrador: str = Field(min_length=1, max_length=40_000)
    solo_semaforo: bool = False
    pais: str | None = Field(default=None, max_length=60)  # país cuyas normas se citan


class Mark(BaseModel):
    parrafo: int = Field(ge=1, le=50)
    riesgo: str = Field(max_length=60)


class GradeRequest(BaseModel):
    marcas: list[Mark] = Field(default_factory=list, max_length=50)
