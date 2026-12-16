import pytest

from dilemabot.core.config import Settings
from dilemabot.retrieval import tokenize
from dilemabot.retrieval.evidence import has_evidence

EVIDENCE_MIN_BM25 = 7.0


def _top_citas(index, query, n=3):
    return [h.chunk["cita"] for h in index.search(query).hits[:n]]


def test_tokenize_quita_tildes_stopwords_y_trunca():
    assert tokenize("¿Qué es la Transparencia?") == ["transp"]
    assert tokenize("art. 43") == ["articu", "43"]


def test_articulo_pedido_por_numero_y_fuente(index):
    assert _top_citas(index, "¿Qué dice el art. 43 de la Constitución?")[0] == (
        "Constitución Nacional (Argentina), art. 43"
    )
    assert _top_citas(index, "¿Qué dice el artículo 20 de la ley 25.326?")[0] == (
        "Ley 25.326 (Argentina), art. 20"
    )


@pytest.mark.parametrize(
    "query, expected",
    [
        ("¿Cuántas palabras puedo citar de una obra con fines didácticos?", "Ley 11.723 (Argentina), art. 10"),
        ("¿Quién es dueño de una nota firmada por un colaborador?", "Ley 11.723 (Argentina), art. 29"),
        ("secreto de las fuentes periodísticas en la Constitución", "Constitución Nacional (Argentina), art. 43"),
        ("¿Debo avisar a la audiencia si una nota se redactó con IA?", "Guía ADEPA para el uso de la IA, punto 05"),
    ],
)
def test_recupera_el_fragmento_esperado(index, query, expected):
    assert expected in [h.chunk["cita"] for h in index.search(query).hits]


def test_limite_de_fragmentos_por_fuente(index):
    hits = index.search("licencias de radio y televisión", top_k=6, max_per_source=2).hits
    per_source = {}
    for h in hits:
        per_source[h.chunk["fuente_id"]] = per_source.get(h.chunk["fuente_id"], 0) + 1
    assert max(per_source.values()) <= 2


@pytest.mark.parametrize(
    "query",
    [
        "receta de pizza napolitana",
        "¿Quién ganó el mundial de fútbol 2022?",
        "¿Cómo configuro mi router wifi?",
        "dame consejos para bajar de peso",
    ],
)
def test_fuera_de_dominio_sin_vectores_no_hay_evidencia(index, query):
    # Con el corpus de seis países BM25 ya no separa (pizza 8,8; transparencia 6,9): sin
    # embeddings la regla es «No lo sé». Con embeddings lo mide dilemabot-calibrar.
    assert not has_evidence(index.search(query), Settings())


@pytest.mark.parametrize(
    "query",
    [
        "¿Puede un algoritmo decidir sobre una persona con un perfil automatizado?",
        "límite de licencias de radio y concentración de medios",
    ],
)
def test_dentro_del_dominio_sobre_el_umbral(index, query):
    assert index.search(query).max_bm25 >= EVIDENCE_MIN_BM25


@pytest.mark.parametrize(
    "query, fuente",
    [
        ("¿Qué dice la Constitución sobre la libertad de prensa?", "ar-constitucion"),
        ("¿Qué dice la Constitución del Perú sobre la libertad de prensa?", "pe-constitucion"),
        ("¿Qué dice la constitución ecuatoriana sobre la reserva de la fuente?", "ec-constitucion"),
    ],
)
def test_constitucion_sin_pais_es_la_argentina(index, query, fuente):
    assert index.mentioned_sources(query) == {fuente}


def test_articulo_con_letra_pedido_por_numero(index):
    citas = _top_citas(index, "¿Qué dice el artículo 9º-B de la Resolución 23.610 del TSE?")
    assert citas[0].startswith("Resolução TSE 23.610 (Brasil), art. 9-B")


def test_peso_baja_la_fuente_en_el_orden(index):
    """El libro de la CDHDF (peso < 1) no debe colarse en una pregunta argentina general (con peso 1 ocupaba 2 de 4 puestos)."""
    hits = index.search("¿Cuántas palabras de una obra se pueden incluir con fines didácticos o científicos?").hits
    assert all(h.chunk["fuente_id"] != "mx-cdhcm-etica" for h in hits)


def test_articulo_pedido_en_pregunta_larga_va_primero(index):
    """El +6 de BM25 se perdía: el art. 9-I sumaba 60 puntos con las palabras de la pregunta."""
    q = (
        "¿Qué dice el artículo 9º-B de la Resolución 23.610 del TSE sobre el contenido sintético "
        "generado con inteligencia artificial?"
    )
    assert index.search(q).hits[0].chunk["cita"].startswith("Resolução TSE 23.610 (Brasil), art. 9-B")


def test_texto_repetido_queda_el_de_la_fuente_vigente(index):
    """El art. 5 del código FENAJ vigente y el de 2007 dicen lo mismo: se cita el vigente."""
    brasil = {f for f, d in index.fuentes.items() if d.get("pais") == "Brasil"}
    hits = index.search("É direito do jornalista resguardar o sigilo da fonte", allowed=brasil).hits
    citas = [h.chunk["cita"] for h in hits]
    assert "Código de Ética dos Jornalistas Brasileiros, FENAJ (Brasil), art. 5" in citas
    assert not any("2007" in c and c.endswith("art. 5") for c in citas)
