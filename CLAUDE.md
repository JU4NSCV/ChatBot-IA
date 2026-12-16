# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

DilemaBot: a RAG chatbot (UTPL "Reto 2026") that answers questions about AI ethics in communication/journalism, grounded in a validated corpus of laws and media guides from Argentina, Brasil (in Portuguese), Colombia, Ecuador, México and Perú. Core product rule: **every answer must cite the corpus, and when there is no evidence the bot says «No lo sé» without asking the LLM to answer from the corpus.** The only exception is an optional web fallback: an on-topic question with no evidence may get a separate answer from trusted websites, always labelled «Ojo: información no confirmada, tomada de la web» (`web/`, `BUSQUEDA_WEB`).

The codebase, docs, comments, log messages, API field names (`mensaje`, `historial`, `fuentes`, `citadas`…) and user-facing strings are in **Spanish**. Keep new code consistent with that.

## Commands

Python ≥ 3.12. On this Windows machine the venv binaries are under `.venv/Scripts/` (the README shows the POSIX `.venv/bin/`).

```bash
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"
cp .env.example .env

docker compose up -d                                 # Ollama on localhost:11434
docker compose exec ollama ollama pull qwen2.5:7b    # chat model (OLLAMA_MODEL)
docker compose exec ollama ollama pull bge-m3        # embeddings (OLLAMA_EMBED_MODEL)

.venv/Scripts/dilemabot-ingest                 # build knowledge/indice/ (chunks + embeddings)
.venv/Scripts/dilemabot-ingest --sin-vectores  # BM25-only index, no Ollama needed
.venv/Scripts/uvicorn dilemabot.main:app --port 8000   # serves API + frontend at http://localhost:8000
.venv/Scripts/dilemabot-calibrar               # measure retrieval scores / validate «no lo sé» thresholds

.venv/Scripts/python -m pytest                                        # all tests
.venv/Scripts/python -m pytest backend/tests/test_chat.py::test_saludo_sin_busqueda   # single test
```

Tests need neither Ollama nor a built index: `conftest.py` segments `knowledge/documentos/` in memory and uses a `FakeProvider` (no embeddings → BM25 only). No linter is configured.

## Architecture

Layers in `backend/dilemabot/` import only "downwards": `api → chat → retrieval / llm`, with `core/config.py` at the bottom. The API never talks to Ollama directly and retrieval doesn't know which LLM is used. See [docs/arquitectura.md](docs/arquitectura.md) for diagrams.

**Answer flow** (`chat/pipeline.py::answer`, an async generator of event dicts that `api/routes.py` emits as SSE on `POST /api/chat`):
1. Greetings/thanks → canned text, no search.
2. Embed the question (if the index has vectors *and* `index.embed_model` matches the provider's `embed_model`; otherwise BM25 only, with an `avisos` warning), then hybrid search in `retrieval/index.py`: BM25 over words + word pairs, cosine over normalized NumPy embeddings, RRF fusion, boosts for a named source (`alias` in `fuentes.yaml`) and article number («art. 43»), max 2 hits per source, top 4.
3. `retrieval/evidence.py::has_evidence` applies the calibrated thresholds (`EVIDENCE_MIN_*`; without embeddings it is «No lo sé» unless `RESPONDER_SIN_EMBEDDINGS=1`). The question is searched **alone first**; if it matches `FOLLOWUP_RE` it is also searched concatenated with up to 3 previous user turns. The context search replaces the result only when the question alone lacks evidence (so off-domain questions don't inherit evidence); otherwise its hits are interleaved *after* the question's own. The web fallback only ever receives the current question (plus an inherited country), never earlier turns.
   - **Country** (`chat/countries.py`, `paises` in `dominio.yaml`): one country named in the question (or a source alias like «LOC», or inherited by a follow-up) restricts `allowed` to its sources; two countries switch to a per-country comparison; a manual country filter that contradicts the question stops with a clarification. With Portuguese sources in scope, the BM25 query is expanded with `glosario_pt`.
4. No evidence → `NO_EVIDENCE` text (or `NO_EVIDENCE_COUNTRY`), and the LLM never answers from the corpus; only the labelled web fallback may follow (`web` event). Otherwise emit `fuentes` (numbered 1..n, matching `[n]` citations), stream `token`s from the provider with `SYSTEM_PROMPT` + history (old citation numbers stripped) + `user_prompt(question, hits)`, then `fin` with `verify_citations` results (valid/invalid/missing citations). Provider failures become an `error` event.

Event types (`fuentes`, `token`, `fin`, `error`, `web`) are the contract with `frontend/js/chat.js` (plain HTML/CSS/JS ES modules, no build step; shared helpers in `comun.js`); change both sides together.

**LLM providers** (`llm/`): `LLMProvider` protocol in `base.py` (`stream_chat`, `embed`, `health`); `get_provider` picks by `LLM_PROVIDER`. `ClaudeProvider` (official `anthropic` SDK, `client.beta.messages.stream`, `output_config.effort`, server-side fallbacks beta for models in `FALLBACK_MODELS`) **delegates `embed` to an Ollama provider** — Claude has no embeddings, so the index and calibrated thresholds stay valid for both providers. Providers must translate their failures into `LLMError` with a Spanish user-facing message.

**Knowledge base** (`knowledge/`): `fuentes.yaml` is the source registry (id, alias, titulo_corto, país, archivo, pdf, url, vigencia, nota_vigencia…). Adding a source = add `documentos/<id>.md` + `pdf/<id>.pdf`, register it in `fuentes.yaml`, rerun `dilemabot-ingest`; no code changes. `ingestion/segment.py` splits Markdown into one chunk per article (regex covers the corpus' varied «ARTÍCULO 14 bis.-» / «Art. 1º)–» formats) or per section, dropping «Sin reglamentar»-style noise. `knowledge/indice/` is generated and gitignored. PDFs are served at `/corpus/pdf/`, the frontend at `/`.

**Config**: `core/config.py` loads the repo-root `.env` itself (no python-dotenv; existing env vars win, empty values are treated as unset) into a frozen `Settings` dataclass. New settings go in both `Settings`, `load_settings()` and `.env.example`.

## Constraints

- If you change the corpus, segmentation or embedding model, rerun `dilemabot-calibrar` and revisit the `EVIDENCE_MIN_*` thresholds; the cosine margin between in-domain and off-domain questions is narrow (see [docs/avance_implementacion.md](docs/avance_implementacion.md)).
- Privacy: the server logs only metrics (lengths, scores, timings), **never the text of user questions**. The conversation history lives in the browser and is sent with each request.
- Retrieval tests (`test_retrieval.py`) assert specific chunks are found and that off-domain queries stay below the BM25 threshold — corpus edits can break them.
- Project status and pending work: [docs/avance_implementacion.md](docs/avance_implementacion.md); plan: [docs/planificacion/Plan_Desarrollo_DilemaBot.md](docs/planificacion/Plan_Desarrollo_DilemaBot.md); UI design system: [docs/diseno/DESIGN.md](docs/diseno/DESIGN.md).
