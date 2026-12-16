"""Simulador «encuentra los problemas»: corrige contra la anotación del borrador, no contra el modelo."""

from __future__ import annotations

from pathlib import Path

import yaml

from ..core.domain import Domain
from ..retrieval import Index
from ..retrieval.evidence import source_payload
from .draft import split_draft


def load_drafts(directory: Path) -> dict[str, dict]:
    drafts = {}
    for path in sorted(directory.glob("*.md")):
        _, header, body = path.read_text(encoding="utf-8").split("---", 2)
        draft = yaml.safe_load(header)
        draft["parrafos"] = split_draft(body)
        drafts[draft["id"]] = draft
    return drafts


def grade(draft: dict, marks: list[tuple[int, str]], index: Index, domain: Domain) -> dict:
    """Compara las marcas (párrafo, riesgo) del estudiante con los fallos anotados."""
    expected = {(f["parrafo"], f["riesgo"]): f for f in draft["fallos"]}
    marks = list(dict.fromkeys(marks))

    def name(risk_id: str) -> str:
        return (domain.riesgo(risk_id) or {}).get("nombre", risk_id)

    def outcome(paragraph: int, risk_id: str) -> str:
        if (paragraph, risk_id) in marks:
            return "acierto"
        return "otro_tipo" if any(p == paragraph for p, _ in marks) else "omitido"

    results = []
    for (paragraph, risk_id), fault in expected.items():
        chunk = next(iter(index.find(fault)), None)
        results.append(
            {
                "parrafo": paragraph,
                "riesgo": risk_id,
                "nombre": name(risk_id),
                "explicacion": fault["explicacion"],
                "resultado": outcome(paragraph, risk_id),
                "fuente": source_payload(1, chunk, index.fuentes[fault["fuente"]]) if chunk else None,
            }
        )
    planted = {p for p, _ in expected}
    return {
        "resultados": results,
        "falsas_alarmas": [{"parrafo": p, "riesgo": r, "nombre": name(r)} for p, r in marks if p not in planted],
        "aciertos": sum(r["resultado"] == "acierto" for r in results),
        "total": len(results),
        "estado": draft["estado"],
    }
