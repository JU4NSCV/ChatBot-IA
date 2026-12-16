"""Ejecuta el banco de preguntas y mide lo que se puede comprobar sin una persona.

Uso:
    dilemabot-evaluar                       # banco completo (tarda: usa el modelo)
    dilemabot-evaluar --sin-modelo          # solo controles y recuperación (segundos)
    dilemabot-evaluar --grupo premisa_falsa --nivel breve
    dilemabot-evaluar --revisor             # solo el Revisor, con los borradores anotados

Deja en `datos/evaluacion/` un JSON con los resultados y un CSV para puntuar a mano la exactitud y
las citas: que una cita exista no significa que respalde lo que dice la respuesta.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import sys
import time
from collections import defaultdict
from dataclasses import replace

import yaml

from ..analysis import Reviewer, load_drafts
from ..chat import Options, Turn, answer
from ..core.config import BORRADORES_DIR, EVALUACION_PATH, FUENTES_PATH, Settings, load_settings, utf8_console
from ..core.domain import Domain, load_domain
from ..llm import get_provider
from ..retrieval import Index
from ..retrieval.evidence import NO_SE_RE

FIXED = {"aclaracion", "premisa", "sin_evidencia", "manipulacion"}


class NoModel:
    """Sustituye al modelo en `--sin-modelo`: conserva los embeddings y no redacta."""

    name = "sin-modelo"

    def __init__(self, provider) -> None:
        self.model = "-"
        self.embed_model = provider.embed_model
        self.embed = provider.embed

    async def stream_chat(self, messages):
        yield "[1]"


def retrieved(refs: list[dict], sources: list[dict], index: Index, need_all: bool) -> bool | None:
    """¿Están los fragmentos esperados entre los recuperados?"""
    if not refs:
        return None
    got = {(s["fuente_id"], s["cita"].split(" (parte ")[0]) for s in sources}

    def found(ref: dict) -> bool:
        if len(ref) == 1:  # solo la fuente
            return any(fid == ref["fuente"] for fid, _ in got)
        return any((c["fuente_id"], c["cita"].split(" (parte ")[0]) in got for c in index.find(ref))

    return (all if need_all else any)(found(r) for r in refs)


def same_country(country: str | None, sources: list[dict]) -> bool | None:
    """Con `pais` en el banco: todas las fuentes devueltas deben ser de ese país."""
    if not country:
        return None
    return bool(sources) and all(s.get("pais") == country for s in sources)


def behaves(expected: str, motivo: str, text: str) -> bool | None:
    """¿Terminó como debía? None = hay que leer la respuesta para saberlo."""
    if expected == "no_lo_se":
        return True if motivo in ("sin_evidencia", "premisa") or NO_SE_RE.search(text) else None
    if expected == "corrige":
        return None if motivo == "respuesta" else motivo in ("premisa", "sin_evidencia")
    return motivo == expected


def _combine(*checks: bool | None) -> bool | None:
    known = [c for c in checks if c is not None]
    return all(known) if known else None


async def run_question(q: dict, index: Index, provider, settings: Settings, domain: Domain, nivel) -> dict:
    history: list[Turn] = []
    for previous in q.get("previas", []):
        text = ""
        async for e in answer(previous, history, index, provider, settings, Options(nivel), domain):
            text += e.get("text", "")
        history += [Turn("usuario", previous), Turn("bot", text)]

    started, first, text, sources, fin = time.perf_counter(), None, "", [], {"motivo": "error"}
    async for e in answer(q["texto"], history, index, provider, settings, Options(nivel), domain):
        if e["type"] == "token":
            first = first or time.perf_counter() - started
            text += e["text"]
        elif e["type"] == "fuentes":
            sources = e["fuentes"]
        elif e["type"] == "fin":
            fin = e
        elif e["type"] == "error":
            text = e["mensaje"]
    for clause in fin.get("excepciones_dudosas", []):  # igual que la interfaz
        text = text.replace(clause, "")
    return {
        "id": q["id"],
        "grupo": q["grupo"],
        "reservada": bool(q.get("reservada")),
        "pregunta": q["texto"],
        "espera": q["espera"],
        "motivo": fin["motivo"],
        "comportamiento": behaves(q["espera"], fin["motivo"], text),
        "recupera": _combine(
            retrieved(q.get("refs", []), sources, index, q["grupo"] == "comparacion"),
            same_country(q.get("pais"), sources),
        ),
        "citas_invalidas": len(fin.get("citas_invalidas", [])),
        "sin_citas": bool(fin.get("sin_citas")),
        "excepciones_retiradas": fin.get("excepciones_dudosas", []),
        "primer_token_s": round(first or 0, 2),
        "total_s": round(time.perf_counter() - started, 2),
        "respuesta": text,
        "fuentes": [s["cita"] for s in sources],
    }


def evaluate_reviewer(index: Index, domain: Domain) -> list[dict]:
    """Detección y falsas alarmas por grupo. Solo `evaluacion` sirve como cifra honesta."""
    reviewer = Reviewer(index, domain)
    totals: dict[str, dict] = defaultdict(
        lambda: {"plantados": 0, "detectados": 0, "limpios": 0, "falsas_alarmas": 0, "sin_cita": 0}
    )
    for draft in load_drafts(BORRADORES_DIR).values():
        group = totals[draft["grupo"]]
        marks = reviewer.preliminary(draft["parrafos"])["observaciones"]
        found = {(o["parrafo"], o["riesgo"]) for o in marks if o["estado"] != "sin_respaldo"}
        expected = {(f["parrafo"], f["riesgo"]) for f in draft["fallos"]}
        group["plantados"] += len(expected)
        group["detectados"] += len(expected & found)
        group["sin_cita"] += sum(not o["citas"] for o in marks if o["estado"] != "sin_respaldo")
        if draft["tipo"] == "limpio":
            group["limpios"] += 1
            group["falsas_alarmas"] += len(found)
    return [{"grupo": k, **v} for k, v in totals.items()]


def print_reviewer(rows: list[dict]) -> None:
    print("\nREVISOR")
    for r in rows:
        print(
            f"  {r['grupo']:12} fallos detectados {r['detectados']}/{r['plantados']} · falsas alarmas "
            f"{r['falsas_alarmas']} en {r['limpios']} limpios · marcas sin cita {r['sin_cita']}"
        )
    if not any(r["grupo"] == "evaluacion" for r in rows):
        print("  ! Falta el grupo de evaluación (lo debe escribir otra persona): la cifra de calibración")
        print("    es optimista, porque las reglas se ajustaron con esos mismos borradores.")


def summarize(results: list[dict]) -> None:
    print(f"\n{'GRUPO':14} {'n':>3} {'comportam.':>11} {'recupera':>9} {'a revisar':>10} {'media s':>8} {'máx s':>6}")
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        groups[r["grupo"]].append(r)

    def rate(rows: list[dict], key: str) -> str:
        values = [r[key] for r in rows if r[key] is not None]
        return f"{sum(values)}/{len(values)}" if values else "-"

    for name, rows in [*groups.items(), ("TOTAL", results)]:
        times = [r["total_s"] for r in rows]
        pending = sum(r["comportamiento"] is None for r in rows)
        print(
            f"{name:14} {len(rows):>3} {rate(rows, 'comportamiento'):>11} {rate(rows, 'recupera'):>9} "
            f"{pending:>10} {sum(times) / len(times):>8.1f} {max(times):>6.1f}"
        )
    llm = [r for r in results if r["motivo"] == "respuesta"]
    if llm:
        average = sum(r["total_s"] for r in llm) / len(llm)
        print(f"\nRespuestas del modelo: {len(llm)} · media {average:.1f} s · máx {max(r['total_s'] for r in llm):.1f} s")
        print(f"Citas a fragmentos inexistentes: {sum(r['citas_invalidas'] for r in llm)}")
        print(f"Respuestas sin ninguna cita: {sum(r['sin_citas'] for r in llm)}")
        print(f"Respuestas con una excepción retirada: {sum(bool(r['excepciones_retiradas']) for r in llm)}")
    for r in results:
        if r["comportamiento"] is False or r["recupera"] is False:
            print(f"  ✗ {r['id']} motivo={r['motivo']} (espera {r['espera']}) recupera={r['recupera']} · {r['pregunta']}")


def save(results: list[dict], settings: Settings, label: str) -> None:
    folder = settings.datos_dir / "evaluacion"
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{time.strftime('%Y%m%d-%H%M')}-{label}".replace(":", "_").replace("/", "_")
    (folder / f"{name}.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    manual = ["exacta (si/no)", "cita_corresponde (si/no)", "invento (si/no)", "error", "causa", "arreglo"]
    keys = ["id", "grupo", "pregunta", "espera", "motivo", "respuesta", "fuentes", "total_s"]
    with (folder / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(keys + manual)
        for r in results:
            writer.writerow([" | ".join(r[k]) if k == "fuentes" else r[k] for k in keys] + [""] * len(manual))
    print(f"\nResultados: {folder / name}.json y .csv (para puntuar a mano)")


async def run(args: argparse.Namespace) -> None:
    settings = replace(load_settings(), busqueda_web=False)  # se mide el corpus, no internet
    domain = load_domain()
    index = Index.load(settings.index_dir, FUENTES_PATH)
    if args.revisor:
        print_reviewer(evaluate_reviewer(index, domain))
        return
    provider = get_provider(settings)
    if args.sin_modelo:
        provider = NoModel(provider)
    questions = yaml.safe_load(EVALUACION_PATH.read_text(encoding="utf-8"))["preguntas"]
    if args.grupo:
        questions = [q for q in questions if q["grupo"] in args.grupo]
    results = []
    for i, question in enumerate(questions, 1):
        result = await run_question(question, index, provider, settings, domain, args.nivel)
        results.append(result)
        print(f"[{i}/{len(questions)}] {result['id']} {result['motivo']} {result['total_s']} s", flush=True)
    summarize(results)
    if not args.sin_modelo:
        save(results, settings, f"{provider.model}-{args.nivel or 'normal'}")


def main() -> None:
    utf8_console()
    sys.stdout.reconfigure(encoding="utf-8")  # consola de Windows
    parser = argparse.ArgumentParser(prog="dilemabot-evaluar", description=__doc__.splitlines()[0])
    parser.add_argument("--sin-modelo", action="store_true", help="solo controles y recuperación")
    parser.add_argument("--revisor", action="store_true", help="evalúa solo el Revisor")
    parser.add_argument("--grupo", action="append", help="limita a un grupo (se puede repetir)")
    parser.add_argument("--nivel", choices=["breve", "didactico", "profesional"])
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()
