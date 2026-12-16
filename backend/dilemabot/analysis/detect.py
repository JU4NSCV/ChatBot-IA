"""Motor genérico de detectores: aplica las reglas declaradas en dominio.yaml, sin reglas propias."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..core.domain import Domain
from ..retrieval import normalize


@dataclass
class Detection:
    parrafo: int  # desde 1
    riesgo: dict
    tramos: list[tuple[int, int]]  # posiciones [inicio, fin) que activaron la regla


class Detector:
    def __init__(self, domain: Domain) -> None:
        self.risks = domain.riesgos
        self.rules = {name: [re.compile(p) for p in patterns] for name, patterns in domain.reglas.items()}

    def _spans(self, rule: str, text: str) -> list[tuple[int, int]]:
        return [m.span() for pattern in self.rules[rule] for m in pattern.finditer(text)]

    def detect(self, paragraphs: list[str]) -> list[Detection]:
        found = []
        for number, paragraph in enumerate(paragraphs, 1):
            text = normalize(paragraph)
            aligned = len(text) == len(paragraph)  # si no, no se puede resaltar con precisión
            for risk in self.risks:
                config = risk["detectores"]
                matches = {rule: self._spans(rule, text) for rule in config["de"]}
                active = all if config["requiere"] == "todos" else any
                if not active(matches.values()):
                    continue
                if any(self._spans(rule, text) for rule in config.get("salvo", [])):
                    continue
                spans = _join(s for group in matches.values() for s in group) if aligned else []
                found.append(Detection(number, risk, spans))
        return found


def _join(spans) -> list[tuple[int, int]]:
    """Une los tramos que se solapan."""
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged
