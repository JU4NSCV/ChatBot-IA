import pytest
from dilemabot.core.config import DOCS_DIR
from dilemabot.ingestion.segment import segment


def _chunks(fuentes, fid):
    f = fuentes[fid]
    return segment((DOCS_DIR / f["archivo"]).read_text(encoding="utf-8"), fid, f["titulo_corto"])


def _articles(chunks):
    return {c.articulo for c in chunks if c.articulo}


def test_constitucion_por_articulo(fuentes):
    chunks = _chunks(fuentes, "ar-constitucion")
    arts = _articles(chunks)
    assert {"14", "14 bis", "17", "32", "43", "75"} <= arts
    art43 = next(c for c in chunks if c.articulo == "43")
    assert art43.cita == "Constitución Nacional (Argentina), art. 43"
    assert "fuentes de información periodística" in art43.texto


def test_formatos_de_articulo_de_cada_ley(fuentes):
    assert {"10", "28", "29"} <= _articles(_chunks(fuentes, "ar-ley-11723"))  # «### Artículo 10»
    assert {"1", "20"} <= _articles(_chunks(fuentes, "ar-ley-25326"))  # «### ARTICULO 1° —»
    assert {"5", "49"} <= _articles(_chunks(fuentes, "ar-ley-12908"))  # «Art. 5º)–»
    assert {"45", "89"} <= _articles(_chunks(fuentes, "ar-ley-26522"))  # «**ARTICULO 45**»


def test_articulos_de_decretos_llevan_el_decreto_en_la_cita(fuentes):
    chunks = _chunks(fuentes, "ar-ley-26522")
    reglamentarios = [c for c in chunks if c.articulo and "Decreto 1225/2010" in c.cita]
    assert reglamentarios
    assert all(", art. " in c.cita for c in reglamentarios)


def test_descarta_articulos_sin_reglamentar(fuentes):
    chunks = _chunks(fuentes, "ar-ley-26522")
    assert not any(c.texto.rstrip(".").endswith("Sin reglamentar") and len(c.texto) < 40 for c in chunks)


def test_secciones_numeradas_de_la_guia(fuentes):
    citas = {c.cita for c in _chunks(fuentes, "adepa-guia-ia")}
    assert "Guía ADEPA para el uso de la IA, punto 02" in citas


def test_fragmentos_acotados_e_ids_unicos(index):
    assert all(len(c["texto"]) <= 1800 for c in index.chunks)
    ids = [c["id"] for c in index.chunks]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize(
    "line, numero",
    [
        ("### Art. 42.1.- Protección a los trabajadores de la comunicación.", "42.1"),
        ("### Art. 55-A. Fica criada a ANPD.", "55-A"),
        ("### Art. 9º-B A utilização na propaganda eleitoral de conteúdo sintético", "9-B"),
        ("### Artículo 6o. La manifestación de las ideas", "6"),
        ("### Artigo 3º", "3"),
        ("### Artículo 5°.- De la radiodifusión digital", "5"),
        ("### Art. 1.- El Ecuador es un Estado constitucional", "1"),
        ("ARTICULO 14 bis.- El trabajo", "14 bis"),
    ],
)
def test_numeros_de_articulo_de_otros_paises(line, numero):
    chunks = segment(f"# Ley\n\n{line} Texto suficiente para no ser ruido en el corpus.\n", "x", "Ley X")
    assert chunks[0].articulo == numero and chunks[0].cita.endswith(f"art. {numero}")


def test_embeddings_reutiliza_los_fragmentos_sin_cambios():
    import asyncio

    import numpy as np

    from dilemabot.ingestion.cli import _embed_all

    class Counter:
        asked: list[str] = []

        async def embed(self, texts):
            self.asked += texts
            return [[1.0, 0.0] for _ in texts]

    provider = Counter()
    known = {"viejo": np.asarray([0.0, 2.0], dtype=np.float32)}
    arr = asyncio.run(_embed_all(provider, ["viejo", "nuevo", "nuevo"], known))
    assert provider.asked == ["nuevo"]  # ni el conocido ni el repetido se recalculan
    assert arr.tolist() == [[0.0, 1.0], [1.0, 0.0], [1.0, 0.0]]


def test_si_ollama_falla_no_se_toca_el_indice(tmp_path, monkeypatch, capsys):
    from dilemabot.core.config import Settings
    from dilemabot.ingestion import cli
    from dilemabot.llm import LLMError

    (tmp_path / "chunks.jsonl").write_text("viejo\n", encoding="utf-8")
    (tmp_path / "embeddings.npy").write_bytes(b"viejo")

    class Down:
        async def embed(self, texts):
            raise LLMError("Ollama apagado")

    monkeypatch.setattr(cli, "load_settings", lambda: Settings(index_dir=tmp_path))
    monkeypatch.setattr(cli, "get_provider", lambda settings: Down())
    monkeypatch.setattr(cli, "assign_pages", lambda found, pdf: 0)
    assert cli.main([]) == 1
    assert (tmp_path / "chunks.jsonl").read_text(encoding="utf-8") == "viejo\n"
    assert (tmp_path / "embeddings.npy").read_bytes() == b"viejo"
    assert "No se tocó el índice anterior" in capsys.readouterr().err
