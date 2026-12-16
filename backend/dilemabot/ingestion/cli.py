"""Genera el índice del corpus.

Uso:
    dilemabot-ingest                 # fragmentos + embeddings (si Ollama está disponible)
    dilemabot-ingest --sin-vectores  # solo fragmentos (búsqueda BM25)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time

import numpy as np
import yaml

from ..core.config import DOCS_DIR, FUENTES_PATH, PDF_DIR, PREGUNTAS_PATH, load_settings, utf8_console
from ..llm import LLMError, get_provider
from ..retrieval import (
    BRIDGE_EMBEDDINGS_FILE,
    BRIDGE_FILE,
    CHUNKS_FILE,
    EMBEDDINGS_FILE,
    META_FILE,
    load_fuentes,
)
from .pages import assign_pages
from .segment import segment

BATCH = 16


def _embed_text(chunk: dict) -> str:
    return f"{chunk['cita']}\n{chunk['texto']}"


def _previous_vectors(out, embed_model: str) -> dict[str, np.ndarray]:
    """Vectores del índice anterior, por texto: un fragmento que no cambió no se recalcula."""
    meta_path, emb_path = out / META_FILE, out / EMBEDDINGS_FILE
    try:
        if json.loads(meta_path.read_text(encoding="utf-8")).get("embed_model") != embed_model:
            return {}
        with (out / CHUNKS_FILE).open(encoding="utf-8") as fh:
            old = [_embed_text(json.loads(line)) for line in fh if line.strip()]
        vectors = np.load(emb_path)
    except (OSError, ValueError):
        return {}
    return dict(zip(old, vectors)) if len(old) == len(vectors) else {}


async def _embed_all(provider, texts: list[str], known: dict[str, np.ndarray] | None = None) -> np.ndarray:
    known = known or {}
    missing = [t for t in dict.fromkeys(texts) if t not in known]
    if known:
        print(f"  {len(texts) - len(missing)} reutilizados del índice anterior · {len(missing)} nuevos")
    fresh: dict[str, list[float]] = {}
    for start in range(0, len(missing), BATCH):
        batch = missing[start : start + BATCH]
        fresh.update(zip(batch, await provider.embed(batch)))
        print(f"\r  embeddings {min(start + BATCH, len(missing))}/{len(missing)}", end="", flush=True)
    print()
    arr = np.asarray([fresh[t] if t in fresh else known[t] for t in texts], dtype=np.float32)
    arr /= np.linalg.norm(arr, axis=1, keepdims=True).clip(min=1e-12)
    return arr


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    parser = argparse.ArgumentParser(prog="dilemabot-ingest", description="Genera el índice de DilemaBot")
    parser.add_argument("--sin-vectores", action="store_true", help="no calcular embeddings")
    args = parser.parse_args(argv)

    settings = load_settings()
    fuentes = load_fuentes(FUENTES_PATH)
    chunks: list[dict] = []
    for fuente in fuentes.values():
        path = DOCS_DIR / fuente["archivo"]
        if not path.is_file():
            print(f"  ! falta {path}, se omite {fuente['id']}", file=sys.stderr)
            continue
        found = segment(path.read_text(encoding="utf-8"), fuente["id"], fuente["titulo_corto"])
        located = assign_pages(found, PDF_DIR / fuente["pdf"]) if fuente.get("pdf") else 0
        chunks.extend(c.to_dict() for c in found)
        print(f"  {fuente['id']:24} {len(found):4} fragmentos · {located} con página")

    out = settings.index_dir
    out.mkdir(parents=True, exist_ok=True)
    meta = {"generado": time.strftime("%Y-%m-%dT%H:%M:%S"), "fragmentos": len(chunks)}
    emb_path = out / EMBEDDINGS_FILE

    # Primero se calcula todo y al final se escribe: si Ollama se cae a mitad de camino, el
    # índice anterior queda intacto (antes se borraban sus embeddings y había que recalcular todo).
    vectors = bridge = questions = None
    if not args.sin_vectores:
        provider = get_provider(settings)
        known = _previous_vectors(out, settings.ollama_embed_model)
        print(f"Calculando embeddings con {settings.ollama_embed_model}…")
        t0 = time.time()
        try:
            vectors = asyncio.run(_embed_all(provider, [_embed_text(c) for c in chunks], known))
            questions = yaml.safe_load(PREGUNTAS_PATH.read_text(encoding="utf-8"))["preguntas"]
            bridge = asyncio.run(_embed_all(provider, [q["texto"] for q in questions]))
        except LLMError as exc:
            print(
                f"\n  ! No se calcularon embeddings: {exc}\n  No se tocó el índice anterior. Enciende Ollama"
                " y vuelve a intentarlo, o usa --sin-vectores para un índice solo de palabras clave.",
                file=sys.stderr,
            )
            return 1
        print(f"Embeddings listos en {time.time() - t0:.0f} s")

    with (out / CHUNKS_FILE).open("w", encoding="utf-8") as fh:
        for chunk in chunks:
            fh.write(json.dumps(chunk, ensure_ascii=False) + "\n")
    print(f"Total: {len(chunks)} fragmentos → {out / CHUNKS_FILE}")
    if vectors is None:
        emb_path.unlink(missing_ok=True)
        print("Sin vectores: la búsqueda usará solo BM25.")
    else:
        np.save(emb_path, vectors)
        np.save(out / BRIDGE_EMBEDDINGS_FILE, bridge)
        (out / BRIDGE_FILE).write_text(json.dumps(questions, ensure_ascii=False), encoding="utf-8")
        meta["embed_model"] = settings.ollama_embed_model
    (out / META_FILE).write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
