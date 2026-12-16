"""Manejo por país: la pregunta sobre un país se responde solo con fuentes de ese país."""

import asyncio

import pytest

from dilemabot.chat import Options, Turn, answer
from dilemabot.chat.countries import detect, expand_pt
from dilemabot.core.domain import load_domain

from .conftest import FakeProvider


@pytest.fixture(scope="module")
def domain():
    return load_domain()


def _run(question, index, settings, history=None, **options):
    provider = FakeProvider("Respuesta [1].")

    async def collect():
        return [e async for e in answer(question, history or [], index, provider, settings, Options(**options))]

    return asyncio.run(collect()), provider


def _countries(events, index):
    return {index.fuentes[f["fuente_id"]]["pais"] for f in events[0]["fuentes"]}


@pytest.mark.parametrize(
    "question, expected",
    [
        ("¿Pueden obligar a un periodista a revelar su fuente en Perú?", ["Perú"]),
        ("¿Qué dice la ley peruana sobre la radio?", ["Perú"]),
        ("¿que dice la ley de peru?", ["Perú"]),  # sin tildes
        ("¿Tiene el periodista brasileño derecho al secreto?", ["Brasil"]),
        ("Compara Perú y Ecuador sobre la libertad de expresión", ["Perú", "Ecuador"]),
        ("¿Qué dice la LOC sobre la rectificación?", ["Ecuador"]),  # la fuente implica el país
        ("¿Qué dice la Constitución sobre el secreto de las fuentes?", ["Argentina"]),
        ("¿Qué son los datos personales?", []),  # tema en minúsculas, no nombre de ley
        ("¿Qué es la transparencia en el periodismo?", []),
    ],
)
def test_detecta_el_pais_de_la_pregunta(index, domain, question, expected):
    assert detect(question, index, domain) == expected


def test_pregunta_sobre_un_pais_solo_usa_sus_fuentes(index, settings):
    events, _ = _run("¿Qué dice la ley peruana sobre los códigos de ética de la radio y la televisión?", index, settings)
    assert events[0]["fuentes"] and _countries(events, index) == {"Perú"}


def test_comparacion_por_pais_trae_ambos(index, settings):
    events, provider = _run("Compara Perú y Ecuador sobre la libertad de expresión", index, settings)
    assert _countries(events, index) == {"Perú", "Ecuador"}
    assert "Perú y Ecuador" in provider.calls[0][-1]["content"]


def test_filtro_en_conflicto_con_la_pregunta_avisa(index, settings):
    events, provider = _run("¿Qué dice la ley peruana sobre la radio?", index, settings, filtros={"pais": "Ecuador"})
    assert provider.calls == [] and events[-1]["motivo"] == "aclaracion"
    assert "Perú" in events[1]["text"] and "Ecuador" in events[1]["text"]


def test_seguimiento_hereda_el_pais_y_uno_nuevo_lo_reemplaza(index, settings):
    history = [
        Turn("usuario", "¿Qué dice la ley ecuatoriana sobre la censura previa?"),
        Turn("bot", "La prohíbe [1]."),
    ]
    events, _ = _run("¿Y eso por qué?", index, settings, history)
    assert _countries(events, index) == {"Ecuador"}
    events, _ = _run("¿Y en Perú?", index, settings, history)
    assert _countries(events, index) == {"Perú"}


def test_sin_evidencia_en_el_pais_no_responde_con_otro(index, settings):
    events, provider = _run("¿Qué dice la ley colombiana sobre la publicidad oficial de los entes públicos?", index, settings)
    assert provider.calls == [] and events[-1]["motivo"] == "sin_evidencia"
    assert "fuentes de Colombia" in events[1]["text"]


def test_el_prompt_pide_no_mezclar_paises(index, settings):
    _, provider = _run("¿Qué dice la ley peruana sobre los códigos de ética de la radio y la televisión?", index, settings)
    assert "La pregunta es sobre Perú" in provider.calls[0][-1]["content"]


def test_glosario_pt_solo_amplia_la_busqueda(domain):
    assert expand_pt("secreto de la fuente", domain) == "secreto de la fuente fonte sigilo"
    assert expand_pt("receta de pizza", domain) == "receta de pizza"


def test_la_fuente_en_portugues_llega_marcada(index, settings):
    events, provider = _run("¿Tiene el periodista brasileño derecho a guardar el secreto de la fuente?", index, settings)
    assert _countries(events, index) == {"Brasil"}
    assert any(f["idioma"] == "pt" for f in events[0]["fuentes"])
    assert "Idioma: portugués" in provider.calls[0][-1]["content"]


def test_filtro_que_deja_un_solo_pais_no_compara(index, settings):
    q = "Compara Perú y Ecuador sobre la libertad de expresión"
    events, provider = _run(q, index, settings, filtros={"pais": "Perú"})
    assert _countries(events, index) <= {"Perú"}
    assert any("dejan fuera Ecuador" in a for a in events[0]["avisos"])
    if provider.calls:
        assert "tabla Markdown" not in provider.calls[0][-1]["content"]


def test_alias_corto_no_coincide_dentro_de_otra_palabra(index):
    assert "br-abi-codigo" not in index.mentioned_sources("¿Qué había antes de la ley?")
    assert "ec-loc" not in index.mentioned_sources("los medios locales")
    assert "ec-loc" in index.mentioned_sources("¿Qué dice la LOC?")
