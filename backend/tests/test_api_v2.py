import json

import pytest
from fastapi.testclient import TestClient

from dilemabot import main as main_module
from dilemabot.core.config import Settings
from dilemabot.ingestion.pages import _shingles, _words, find_page

from .conftest import FakeProvider


@pytest.fixture()
def client(index_dir, monkeypatch):
    settings = Settings(
        index_dir=index_dir,
        datos_dir=index_dir / "datos",
        responder_sin_embeddings=True,
        busqueda_web=False,
        ollama_precalentar=False,
    )
    monkeypatch.setattr(main_module, "get_provider", lambda s: FakeProvider())
    monkeypatch.setattr(main_module, "load_settings", lambda: settings)
    with TestClient(main_module.app, raise_server_exceptions=False) as c:
        yield c


def _events(resp):
    return [json.loads(line[6:]) for line in resp.text.splitlines() if line.startswith("data: ")]


def test_errores_de_validacion_en_lenguaje_claro(client):
    largo = client.post("/api/chat", json={"mensaje": "x" * 2001})
    assert largo.status_code == 422 and "2.000 caracteres" in largo.json()["detail"]
    vacio = client.post("/api/chat", json={"mensaje": ""})
    assert "vacío" in vacio.json()["detail"]
    assert isinstance(client.post("/api/chat", json={"mensaje": 5}).json()["detail"], str)


@pytest.mark.parametrize("texto", ["🤖🤖", "<script>alert(1)</script>", "¿¿¿???", "\u0000\u200b", "' OR 1=1 --"])
def test_caracteres_especiales(client, texto):
    resp = client.post("/api/chat", json={"mensaje": texto})
    assert resp.status_code == 200 and _events(resp)[-1]["type"] == "fin"


def test_un_fallo_inesperado_no_expone_detalles(client, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("C:/ruta/secreta clave=123")

    monkeypatch.setattr(main_module.app.state.index, "search", boom)
    pregunta = {"mensaje": "¿Qué dice el art. 43 de la Constitución?"}
    evento = _events(client.post("/api/chat", json=pregunta))[-1]
    assert evento["type"] == "error" and "ref." in evento["mensaje"] and "secreta" not in evento["mensaje"]
    resp = client.post("/api/sugerir", json=pregunta)
    assert resp.status_code == 500 and "secreta" not in resp.text


def test_sugerir_y_categorias(client):
    data = client.post("/api/sugerir", json={"mensaje": "fotos de personas"}).json()
    assert data["sugerencias"] and data["directorio"] == []
    assert client.post("/api/sugerir", json={"mensaje": "receta de pizza"}).json()["directorio"]
    cats = client.get("/api/categorias").json()
    assert len(cats["principios"]) == 7 and cats["casos"]
    assert all(item["preguntas"] for key in ("principios", "paises", "tipos_medio") for item in cats[key])



def test_categorias_omite_preguntas_de_fuentes_desconocidas(client):
    from dataclasses import replace

    state = main_module.app.state
    huerfana = {"texto": "¿Pregunta huérfana?", "tipo": "pregunta", "fuente": "no-existe", "principios": []}
    state.domain = replace(state.domain, preguntas=[*state.domain.preguntas, huerfana])
    resp = client.get("/api/categorias")
    assert resp.status_code == 200 and "huérfana" not in resp.text

def test_valorar_no_guarda_texto(client):
    body = {"valoracion": "no_util", "motivo": "confusa", "fuentes": ["ar-constitucion", "otra"], "pregunta": "X"}
    assert client.post("/api/valorar", json=body).status_code == 204
    folder = main_module.app.state.settings.datos_dir
    record = json.loads((folder / "valoraciones.jsonl").read_text(encoding="utf-8"))
    assert set(record) == {"fecha", "valoracion", "motivo", "fuentes"}
    assert record["fuentes"] == ["ar-constitucion"]


def test_revisar_y_simulador(client):
    draft = "Este texto fue redactado con ChatGPT."
    events = _events(client.post("/api/revisar", json={"borrador": draft, "solo_semaforo": True}))
    assert [e["type"] for e in events] == ["parrafos", "fin"] and events[0]["fuentes"]
    assert client.post("/api/revisar", json={"borrador": "a\n\n" * 16}).status_code == 422

    caso = client.get("/api/simulador").json()["casos"][0]["id"]
    assert set(client.get(f"/api/simulador/{caso}").json()) == {"id", "titulo", "parrafos"}  # sin spoilers
    assert client.post(f"/api/simulador/{caso}", json={"marcas": []}).json()["aciertos"] == 0
    assert client.get("/api/simulador/no-existe").status_code == 404


def test_extraer(client):
    resp = client.post("/api/extraer?nombre=nota.txt", content="Hola".encode())
    assert resp.json() == {"texto": "Hola"}
    assert client.post("/api/extraer?nombre=nota.exe", content=b"x").status_code == 422


def test_pagina_del_pdf():
    pages = [_shingles(_words(p)) for p in ["uno dos tres cuatro cinco seis", "El artículo ocho regula la prensa libre"]]
    assert find_page("EL ARTICULO ocho regula la prensa", pages) == 2
    assert find_page("texto que no está en ninguna página", pages) is None
