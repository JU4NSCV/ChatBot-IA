"""Búsqueda en la web: solo sitios de la lista, separada del corpus y solo si este no alcanza."""

from __future__ import annotations

import asyncio
from dataclasses import replace

import pytest

from .conftest import FakeProvider
from dilemabot.chat import Options, answer
from dilemabot.chat import pipeline
from dilemabot.web import WebPage, on_topic, search
from dilemabot.web.search import _html_blocks, _select, clean_query, relevant_text, trusted_site

PAGE = WebPage("Guía", "https://www.unesco.org/es/ia", "UNESCO", "La UNESCO recomienda rotular.")
OFF_CORPUS = "¿Qué opinan los comunicadores de Tanzania?"


def run(question, index, settings, provider, options=None):
    async def collect():
        return [e async for e in answer(question, [], index, provider, settings, options)]

    return asyncio.run(collect())


@pytest.fixture()
def web_on(settings, monkeypatch):
    calls = []

    async def fake(question):
        calls.append(question)
        return [PAGE]

    monkeypatch.setattr(pipeline, "search_web", fake)
    return replace(settings, busqueda_web=True), calls


@pytest.mark.parametrize(
    "url, ok",
    [
        ("https://www.unesco.org/es/x", True),
        ("https://www.arcotel.gob.ec/ley.pdf", True),
        ("http://www.unesco.org/x", False),
        ("https://unesco.org.malo.com/x", False),
        ("https://falsounesco.org/x", False),
        ("https://unesco.org@malo.com/x", False),
        ("https://unesco.org:8443/x", False),
        ("https://127.0.0.1/x", False),
        ("/go/v1/abc", False),
        ("javascript:alert(1)", False),
    ],
)
def test_solo_sitios_de_la_lista(url, ok):
    assert bool(trusted_site(url)) is ok


def test_descarta_el_resto_y_no_repite():
    found = _select([{"href": u, "title": "t", "body": "b"} for u in (
        "https://blog.example.com/a", "https://www.bbc.com/a", "https://www.bbc.com/a#x", "https://www.bbc.com/b", "https://bbc.com/c")])
    assert [p.url for p in found] == ["https://www.bbc.com/a", "https://www.bbc.com/b"]


def test_quita_datos_personales_evidentes():
    assert clean_query("Soy ana@x.com, tel. +593 99 123 4567, ¿qué dice la ley 25.326?") == "Soy tel. , qué dice la ley 25.326"


def test_texto_relevante_de_la_pagina():
    html = ("<script>robots periodismo</script><nav><p>" + "periodismo menú " * 8 + "</p></nav><p>" + "Otra cosa sin relación. " * 5
            + "</p><p>El periodismo con robots debe indicar siempre al público qué parte hizo la máquina.</p>").encode()
    assert relevant_text(_html_blocks(html), "periodismo con robots").startswith("El periodismo con robots")


def test_sin_evidencia_busca_en_la_web_y_la_separa(index, web_on):
    settings, calls = web_on
    events = run(OFF_CORPUS, index, settings, FakeProvider("Según la UNESCO, hay que rotular [1][7]."))
    assert calls == [OFF_CORPUS]
    assert "No lo sé" in "".join(e["text"] for e in events if e["type"] == "token")
    assert "UNESCO" not in "".join(e["text"] for e in events if e["type"] == "token")
    web = [e for e in events if e["type"] == "web"]
    assert [web[0]["estado"], web[1]["estado"], web[-1]["estado"]] == ["buscando", "fuentes", "fin"]
    assert web[-1]["citadas"] == [1] and web[-1]["citas_invalidas"] == [7]
    assert events[-1]["motivo"] == "sin_evidencia" and events[-1]["citadas"] == []


def test_modelo_sin_respuesta_tambien_busca(index, web_on):
    settings, calls = web_on
    question = "¿Qué dice el artículo 43 de la Constitución sobre el secreto de las fuentes periodísticas?"
    for reply in ("No lo sé con la evidencia disponible [1].", "No se menciona explícitamente en los fragmentos [1]."):
        calls.clear()
        run(question, index, settings, FakeProvider(reply))
        assert calls == [question]
    calls.clear()
    run(question, index, settings, FakeProvider("Protege el secreto de las fuentes. No incluye condiciones [1]."))
    assert calls == []


@pytest.mark.parametrize("question", ["Dame una receta de pizza napolitana", "¿Cuál es la capital de Francia?"])
def test_fuera_de_tema_no_sale_a_internet(question, index, web_on):
    settings, calls = web_on
    run(question, index, settings, FakeProvider())
    assert not on_topic(question) and calls == []


def test_se_puede_desactivar(index, web_on):
    settings, calls = web_on
    run(OFF_CORPUS, index, settings, FakeProvider(), Options(web=False))
    run(OFF_CORPUS, index, replace(settings, busqueda_web=False), FakeProvider())
    assert calls == []


@pytest.mark.parametrize("failure", ["vacio", "error", "modelo"])
def test_fallos_de_la_web_no_rompen_la_respuesta(failure, index, web_on, monkeypatch):
    settings, _ = web_on

    async def broken(question):
        if failure == "error":
            raise OSError("sin red")
        return []

    if failure != "modelo":
        monkeypatch.setattr(pipeline, "search_web", broken)
    events = run(OFF_CORPUS, index, settings, FakeProvider(fail=True))
    assert events[-2]["estado"] == "vacio" and events[-2]["mensaje"]
    assert events[-1]["type"] == "fin"


def test_el_epigrafe_del_articulo_manda():
    blocks = [
        "Art. 21.- Responsabilidad solidaria. El medio responde si incumple su obligación de rectificación de la información. " + "Detalle. " * 50,
        "Art. 23.- Derecho a la rectificación. Las personas pueden pedir que se corrija la información difundida sobre ellas. " + "Detalle. " * 50,
        "Art. 40.- Otra materia distinta que ocupa el resto del documento y no tiene relación con lo preguntado aquí. " * 8,
    ]
    assert relevant_text(blocks, "derecho a la rectificación").startswith("Art. 23")


def test_ultimo_intento_descarta_otros_temas(monkeypatch):
    def engine(query):
        if "site:" not in query:
            raise RuntimeError("sin resultados")
        return [
            {"href": "https://ec.europa.eu/a", "title": "Multa a una tienda en línea", "body": "Servicios digitales"},
            {"href": "https://ec.europa.eu/b", "title": "Deepfakes y elecciones", "body": "Recomendaciones de la UNESCO"},
        ]

    monkeypatch.setattr(search, "_ask_engine", engine)
    found = asyncio.run(search._find("recomendaciones UNESCO deepfakes elecciones"))
    assert [p.url for p in found] == ["https://ec.europa.eu/b"]
