"""Datos del dominio (principios, riesgos, preguntas sugeridas y directorio) leídos de YAML."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .config import DIRECTORIO_PATH, DOMINIO_PATH, PREGUNTAS_PATH


@dataclass(frozen=True)
class Domain:
    principios: dict[str, str] = field(default_factory=dict)
    tensiones: dict[str, str] = field(default_factory=dict)
    tipos_medio: dict[str, str] = field(default_factory=dict)
    palabras_vagas: str = ""
    palabras_ambiguas: str = ""
    reglas: dict[str, list[str]] = field(default_factory=dict)
    riesgos: list[dict] = field(default_factory=list)
    preguntas: list[dict] = field(default_factory=list)
    directorio: list[dict] = field(default_factory=list)
    paises: dict[str, list[str]] = field(default_factory=dict)  # país → nombres y gentilicios
    glosario_pt: dict[str, str] = field(default_factory=dict)  # español → portugués

    def riesgo(self, risk_id: str) -> dict | None:
        return next((r for r in self.riesgos if r["id"] == risk_id), None)


def _read(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def load_domain(
    dominio: Path = DOMINIO_PATH,
    preguntas: Path = PREGUNTAS_PATH,
    directorio: Path = DIRECTORIO_PATH,
) -> Domain:
    data = _read(dominio)
    return Domain(
        principios=data["principios"],
        tensiones=data.get("tensiones", {}),
        tipos_medio=data.get("tipos_medio", {}),
        palabras_vagas=data.get("palabras_vagas", ""),
        palabras_ambiguas=data.get("palabras_ambiguas", ""),
        reglas=data.get("reglas", {}),
        riesgos=data.get("riesgos", []),
        preguntas=_read(preguntas)["preguntas"],
        directorio=_read(directorio)["directorio"],
        paises=data.get("paises", {}),
        glosario_pt=data.get("glosario_pt", {}),
    )
