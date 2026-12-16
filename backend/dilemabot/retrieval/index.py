"""Índice del corpus y búsqueda híbrida: BM25 (palabras exactas, números de artículo) + vectores.

Los vectores son opcionales: si el índice se generó sin embeddings o Ollama no responde,
la búsqueda sigue funcionando solo con BM25.
"""

from __future__ import annotations

import json
import logging
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import yaml

from .text import normalize, terms

log = logging.getLogger(__name__)

CHUNKS_FILE = "chunks.jsonl"


@lru_cache(maxsize=512)
def alias_re(alias: str) -> re.Pattern:
    """El alias como palabra completa: «abi» no debe aparecer dentro de «había» ni «loc» en «local»."""
    return re.compile(rf"(?<!\w){re.escape(alias)}(?!\w)")


def has_alias(alias: str, normalized: str) -> bool:
    return bool(alias) and alias_re(alias).search(normalized) is not None

EMBEDDINGS_FILE = "embeddings.npy"
META_FILE = "meta.json"
BRIDGE_FILE = "preguntas.json"
BRIDGE_EMBEDDINGS_FILE = "preguntas.npy"

# «art. 43», «artículo 14 bis», «artigo 9º-B» (sobre la pregunta ya normalizada)
ARTICLE_QUERY_RE = re.compile(
    r"\bart(?:iculo|igo|s)?\.?\s*(\d+)\s*(?:[°º]|o\b)?(?:\s*-\s*([a-z])\b)?(?:\s*(bis|ter))?", re.IGNORECASE
)


def article_number(match: re.Match) -> str:
    """Número de artículo como lo guarda segment.py: «14 bis», «9-B»."""
    number = match.group(1) + (f"-{match.group(2).upper()}" if match.group(2) else "")
    return number + (f" {match.group(3).lower()}" if match.group(3) else "")
SOURCE_BOOST = 3.0
ARTICLE_BOOST = 6.0
RRF_K = 60
SENTENCE_RE = re.compile(r"(?<=[.;])\s+(?=[A-ZÁÉÍÓÚÑ¿«“0-9])|\n+")
PASSAGE_MIN_CHARS = 40  # descarta encabezados como «ARTÍCULO 43.-»
# Parecido mínimo con una pregunta curada para traer el artículo que la responde. Medido con el banco de
# evaluación: las paráfrasis rondan 0,69–0,95 y lo ajeno al dominio no pasa de 0,49.
BRIDGE_MIN_COSINE = 0.68


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.4, b: float = 0.75) -> None:
        self.k1, self.b = k1, b
        self.tf = [Counter(d) for d in docs]
        self.len = np.array([len(d) for d in docs], dtype=np.float32)
        self.avgdl = float(self.len.mean()) if len(docs) else 0.0
        df: Counter[str] = Counter()
        for d in self.tf:
            df.update(d.keys())
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query: list[str]) -> np.ndarray:
        out = np.zeros(len(self.tf), dtype=np.float32)
        norm = self.k1 * (1 - self.b + self.b * self.len / (self.avgdl or 1.0))
        for term in set(query):
            idf = self.idf.get(term)
            if idf is None:
                continue
            tf = np.array([d.get(term, 0) for d in self.tf], dtype=np.float32)
            out += idf * tf * (self.k1 + 1) / (tf + norm)
        return out


@dataclass
class Hit:
    chunk: dict
    fuente: dict
    bm25: float
    coseno: float | None
    puntaje: float  # fusión RRF


@dataclass
class SearchResult:
    hits: list[Hit]
    max_bm25: float
    max_coseno: float | None
    uso_vectores: bool


class Index:
    def __init__(
        self,
        chunks: list[dict],
        fuentes: dict[str, dict],
        embeddings: np.ndarray | None = None,
        embed_model: str | None = None,
    ) -> None:
        self.chunks = chunks
        self.fuentes = fuentes
        self.embeddings = embeddings
        self.embed_model = embed_model
        self.bm25 = BM25([terms(self.index_text(c)) for c in chunks])
        self._law_numbers: set[str] | None = None
        self._bridge: tuple[np.ndarray, list[list[int]]] | None = None
        self.aliases = {
            fid: [normalize(a) for a in f.get("alias", [])] for fid, f in fuentes.items()
        }
        # `peso` en fuentes.yaml: un libro de 1.100 páginas sobre ética en general aparece en casi
        # cualquier búsqueda; con peso < 1 queda detrás de la norma que responde.
        self.weights = np.array(
            [float(fuentes.get(c["fuente_id"], {}).get("peso", 1.0)) for c in chunks], dtype=np.float32
        )

    def index_text(self, chunk: dict) -> str:
        fuente = self.fuentes.get(chunk["fuente_id"], {})
        return f"{fuente.get('titulo', '')} {chunk['cita']} {chunk['seccion']} {chunk['texto']}"

    @classmethod
    def load(cls, index_dir: Path, fuentes_path: Path) -> Index:
        chunks_path = index_dir / CHUNKS_FILE
        if not chunks_path.is_file():
            raise FileNotFoundError(
                f"No existe {chunks_path}. Genere el índice con: dilemabot-ingest"
            )
        chunks = [json.loads(line) for line in chunks_path.read_text(encoding="utf-8").splitlines()]
        meta_path = index_dir / META_FILE
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
        emb_path = index_dir / EMBEDDINGS_FILE
        embeddings = np.load(emb_path) if emb_path.is_file() else None
        if embeddings is not None and len(embeddings) != len(chunks):
            log.warning("embeddings.npy no coincide con chunks.jsonl; se ignoran los vectores")
            embeddings = None
        index = cls(chunks, load_fuentes(fuentes_path), embeddings, meta.get("embed_model"))
        bridge, vectors = index_dir / BRIDGE_FILE, index_dir / BRIDGE_EMBEDDINGS_FILE
        if embeddings is not None and bridge.is_file() and vectors.is_file():
            index.set_bridge(json.loads(bridge.read_text(encoding="utf-8")), np.load(vectors))
        return index

    def set_bridge(self, questions: list[dict], vectors: np.ndarray) -> None:
        """Preguntas curadas con su artículo: salvan la distancia entre cómo pregunta la gente y
        cómo escribe la ley («¿puedo poner la cara de un vecino?» → «retrato fotográfico»)."""
        if len(questions) != len(vectors):
            log.warning("Las preguntas curadas no coinciden con sus vectores; ejecute dilemabot-ingest")
            return
        position = {id(c): i for i, c in enumerate(self.chunks)}
        self._bridge = (vectors, [[position[id(c)] for c in self.find(q)] for q in questions])
        # «¿Protege la Constitución del Perú…?» no debe responder una pregunta que no nombra a Perú.
        self._bridge_country = []
        for q in questions:
            country = self.fuentes.get(q["fuente"], {}).get("pais", "")
            self._bridge_country.append(normalize(country) if country and normalize(country) in normalize(q["texto"]) else None)

    def _bridged(self, q: np.ndarray, cos: np.ndarray, allowed: set[str] | None, query: str = "") -> int | None:
        """Fragmento que responde a la pregunta curada más parecida, si se parece lo suficiente."""
        if self._bridge is None:
            return None
        vectors, targets = self._bridge
        similar = vectors @ q
        if allowed is None:  # sin país elegido, las preguntas curadas de un país solo si se lo nombra
            asked = normalize(query)
            for n, country in enumerate(self._bridge_country):
                if country and country not in asked:
                    similar[n] = -1.0
        else:  # con fuentes limitadas (país, comparación), solo las preguntas que apuntan a ellas
            for n, target in enumerate(targets):
                if not any(self.chunks[i]["fuente_id"] in allowed for i in target):
                    similar[n] = -1.0
        best = int(similar.argmax())
        options = [i for i in targets[best] if allowed is None or self.chunks[i]["fuente_id"] in allowed]
        if similar[best] < BRIDGE_MIN_COSINE or not options:
            return None
        return max(options, key=lambda i: cos[i])

    def search(
        self,
        query: str,
        query_vector: list[float] | None = None,
        top_k: int = 4,
        max_per_source: int = 2,
        pool: int = 50,
        allowed: set[str] | None = None,
    ) -> SearchResult:
        """`allowed` limita la búsqueda a esas fuentes (filtros por categoría y comparaciones)."""
        bm = self.bm25.scores(terms(query)) + self._boosts(query)
        outside = None
        if allowed is not None:
            outside = np.array([c["fuente_id"] not in allowed for c in self.chunks], dtype=bool)
            bm[outside] = 0.0
        ranks: dict[int, float] = {}
        for rank, i in enumerate(np.argsort(-bm)[:pool]):
            if bm[i] > 0:
                ranks[int(i)] = ranks.get(int(i), 0.0) + self.weights[i] / (RRF_K + rank)

        cos = None
        if query_vector is not None and self.embeddings is not None:
            q = np.asarray(query_vector, dtype=np.float32)
            q /= np.linalg.norm(q) or 1.0
            cos = self.embeddings @ q
            if outside is not None:
                cos[outside] = -1.0
            for rank, i in enumerate(np.argsort(-cos)[:pool]):
                ranks[int(i)] = ranks.get(int(i), 0.0) + self.weights[i] / (RRF_K + rank)
            # Un artículo pedido por su número manda sobre el parecido entre preguntas.
            if not ARTICLE_QUERY_RE.search(normalize(query)):
                bridged = self._bridged(q, cos, allowed, query)
                if bridged is not None:
                    ranks[bridged] = 1.0  # primero; la fusión RRF nunca llega a 1

        # «art. 9-B de la Resolución 23.610»: con fuente y número, ese artículo va primero. El
        # refuerzo de BM25 (+6) se pierde en una pregunta larga, donde otro artículo suma 60.
        for i in self._requested(query):
            if outside is None or not outside[i]:
                ranks[i] = 2.0 + ranks.get(i, 0.0)  # por encima del puente (1,0)

        # Textos idénticos en dos fuentes (el art. 5 del código FENAJ vigente y el de 2007): queda
        # uno solo, el de la fuente vigente, con el mejor puesto de los dos.
        best: dict[str, int] = {}
        for i in sorted(ranks, key=ranks.get, reverse=True):
            text = self.chunks[i]["texto"]
            if text not in best:
                best[text] = i
            elif self._current(i) and not self._current(best[text]):
                ranks[i] = ranks[best[text]]
                best[text] = i

        hits: list[Hit] = []
        per_source: Counter[str] = Counter()
        texts: set[str] = set()
        for i in sorted(ranks, key=ranks.get, reverse=True):
            chunk = self.chunks[i]
            if best.get(chunk["texto"]) != i:
                continue
            if allowed is not None and chunk["fuente_id"] not in allowed:
                continue
            if chunk["texto"] in texts:
                continue  # la edición ecuatoriana repite una sentencia entera
            texts.add(chunk["texto"])
            if per_source[chunk["fuente_id"]] >= max_per_source:
                continue  # evita que la Ley 26.522 (más de la mitad del corpus) acapare la respuesta
            per_source[chunk["fuente_id"]] += 1
            hits.append(
                Hit(
                    chunk=chunk,
                    fuente=self.fuentes.get(chunk["fuente_id"], {}),
                    bm25=float(bm[i]),
                    coseno=float(cos[i]) if cos is not None else None,
                    puntaje=ranks[i],
                )
            )
            if len(hits) >= top_k:
                break

        return SearchResult(
            hits=hits,
            max_bm25=float(bm.max()) if len(bm) else 0.0,
            max_coseno=float(cos.max()) if cos is not None and len(cos) else None,
            uso_vectores=cos is not None,
        )

    def passage(self, question: str, text: str) -> str | None:
        """Frase del fragmento que mejor responde a la pregunta.

        En artículos largos (el 43 de la Constitución trata el amparo y, en una frase, el secreto de las
        fuentes) un modelo pequeño se pierde e inventa; con la frase delante, la cita.
        """
        wanted = set(terms(question))
        best, best_score = None, 0.0
        for sentence in SENTENCE_RE.split(text):
            sentence = sentence.strip()
            if len(sentence) < PASSAGE_MIN_CHARS or sentence.startswith(">"):  # nota al pie
                continue
            shared = wanted & set(terms(sentence))
            if len(shared) < 2:
                continue
            score = sum(self.bm25.idf.get(t, 0.0) for t in shared) / len(sentence) ** 0.25
            if score > best_score:
                best, best_score = sentence, score
        return best

    def mentioned_sources(self, query: str) -> set[str]:
        q = normalize(query)
        found = {(fid, a) for fid, aliases in self.aliases.items() for a in aliases if has_alias(a, q)}
        # «constitución» (Argentina) cede ante «constitución del perú»: gana el alias más específico
        return {
            fid for fid, a in found
            if not any(a != b and a in b and fid != other for other, b in found)
        }

    def articles(self, fuente_id: str) -> set[str]:
        """Artículos con texto propio de una fuente."""
        return {c["articulo"] for c in self.chunks if c["fuente_id"] == fuente_id and c["articulo"]}

    def mentions_law(self, digits: str) -> bool:
        """¿Aparece ese número de ley (p. ej. «25326») en algún punto del corpus?"""
        if self._law_numbers is None:
            text = " ".join(self.index_text(c) for c in self.chunks)
            self._law_numbers = {m.replace(".", "") for m in re.findall(r"\b\d{1,2}\.?\d{3}\b", text)}
        return digits in self._law_numbers

    def find(self, ref: dict) -> list[dict]:
        """Fragmentos de una referencia {fuente, articulo | punto | seccion [, parte]} de los YAML."""
        title = self.fuentes.get(ref["fuente"], {}).get("titulo_corto", "")
        found = []
        for chunk in self.chunks:
            if chunk["fuente_id"] != ref["fuente"]:
                continue
            base = chunk["cita"].split(" (parte ")[0]
            if "articulo" in ref:
                ok = base == f"{title}, art. {ref['articulo']}"  # no los de decretos anexos
            elif "punto" in ref:
                ok = base == f"{title}, punto {ref['punto']}"
            else:
                ok = ref["seccion"] in base
            if ok and "parte" in ref:  # artículos largos: el fragmento que contiene el inciso
                ok = f"(parte {ref['parte']}/" in chunk["cita"]
            if ok:
                found.append(chunk)
        return found

    def _current(self, i: int) -> bool:
        return self.fuentes.get(self.chunks[i]["fuente_id"], {}).get("vigencia", "vigente") == "vigente"

    def _requested(self, query: str) -> list[int]:
        """Fragmentos del artículo pedido por número en una fuente nombrada."""
        articles = {article_number(m) for m in ARTICLE_QUERY_RE.finditer(normalize(query))}
        sources = self.mentioned_sources(query) if articles else set()
        return [
            i for i, c in enumerate(self.chunks) if c["fuente_id"] in sources and c.get("articulo") in articles
        ]

    def _boosts(self, query: str) -> np.ndarray:
        """Refuerza las fuentes nombradas en la pregunta y los artículos pedidos por número."""
        boost = np.zeros(len(self.chunks), dtype=np.float32)
        sources = self.mentioned_sources(query)
        articles = {article_number(m) for m in ARTICLE_QUERY_RE.finditer(normalize(query))}
        if not sources and not articles:
            return boost
        for i, chunk in enumerate(self.chunks):
            in_source = chunk["fuente_id"] in sources
            if in_source:
                boost[i] += SOURCE_BOOST
            if chunk.get("articulo") in articles and (in_source or not sources):
                boost[i] += ARTICLE_BOOST
        return boost


def load_fuentes(path: Path) -> dict[str, dict]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {f["id"]: f for f in data["fuentes"]}


def corpus_date(path: Path) -> str | None:
    """Fecha de la última actualización del corpus, declarada en fuentes.yaml."""
    value = yaml.safe_load(path.read_text(encoding="utf-8")).get("corpus_actualizado")
    return str(value) if value else None
