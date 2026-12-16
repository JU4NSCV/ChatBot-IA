# Arquitectura — DilemaBot

> Versión 0.2 · 14-dic-2026 · Complementa el [Plan de desarrollo](planificacion/Plan_Desarrollo_DilemaBot.md) (sección 5) y el [Plan v2](planificacion/Plan_V2_DilemaBot.md) (sección 7)

DilemaBot es una aplicación **RAG** (*retrieval-augmented generation*): antes de responder busca en un corpus validado los fragmentos que respaldan la respuesta, y el modelo de lenguaje solo redacta a partir de ellos, citándolos. Si no hay evidencia, responde «no lo sé» sin consultar al modelo.

## Capas

```mermaid
flowchart TB
    subgraph FE["frontend/"]
        UI["Landing index.html · chat.html<br/>Chat · Revisor · Simulador<br/>js/app · chat · revisor · simulador"]
    end
    subgraph BE["backend/dilemabot/"]
        API["api/<br/>routes.py · schemas.py"]
        CHAT["chat/<br/>pipeline · guardrails · prompts · suggest"]
        ANA["analysis/<br/>detect · review · simulator · documents"]
        RET["retrieval/<br/>index · evidence · text"]
        LLM["llm/<br/>base.py · ollama.py · claude.py"]
        ING["ingestion/<br/>segment · pages · cli"]
        CORE["core/<br/>config · domain"]
    end
    subgraph KB["knowledge/"]
        SRC["fuentes.yaml<br/>documentos/ · pdf/"]
        DOM["dominio · preguntas · directorio .yaml<br/>casos/borradores/"]
        IDX["indice/<br/>chunks.jsonl · embeddings.npy"]
    end
    OLL[("Ollama<br/>qwen2.5:7b · bge-m3")]
    CLA[("API de Claude<br/>claude-opus-5-5")]

    UI -- "POST /api/chat (SSE)" --> API
    API --> CHAT
    API --> ANA
    ANA --> RET
    ANA --> LLM
    CORE --> DOM
    CHAT --> RET
    CHAT --> LLM
    RET --> IDX
    LLM --> OLL
    LLM -. LLM_PROVIDER=claude .-> CLA
    ING --> SRC
    ING --> LLM
    ING --> IDX
```

| Capa | Carpeta | Responsabilidad | Depende de |
|---|---|---|---|
| Interfaz | `frontend/` | Tres modos, historial y bitácoras locales, mapa del dilema (Mermaid), informe en PDF | API |
| API | `backend/dilemabot/api/` | Endpoints HTTP, validación de entradas, Server-Sent Events | chat, retrieval |
| Conversación | `backend/dilemabot/chat/` | Orquesta el flujo de una respuesta; control de evidencia y citas | retrieval, llm |
| Análisis | `backend/dilemabot/analysis/` | Revisor de borradores y simulador; hermano de `chat/`: ninguno importa al otro | retrieval, llm |
| Recuperación | `backend/dilemabot/retrieval/` | Búsqueda híbrida BM25 + vectores, refuerzos, límite por fuente, umbral de evidencia y verificación de citas | índice |
| Web | `backend/dilemabot/web/` | Respaldo cuando el corpus no alcanza: busca, descarta lo que no esté en `knowledge/sitios_web.yaml` y extrae el texto relevante de páginas y PDF | internet |
| Modelos | `backend/dilemabot/llm/` | Interfaz `LLMProvider`; implementaciones Ollama y Claude | servicio externo |
| Ingesta | `backend/dilemabot/ingestion/` | Segmenta el corpus por artículo y genera el índice | llm (embeddings) |
| Evaluación | `backend/dilemabot/evaluation/` | Calibración de umbrales y banco de preguntas (`dilemabot-evaluar`) | chat, retrieval, llm |
| Configuración | `backend/dilemabot/core/` | Rutas y parámetros desde `.env` | — |
| Conocimiento | `knowledge/` | Corpus, registro de fuentes e índice generado | — |

Reglas de dependencia: las capas solo importan hacia abajo en la tabla (la API nunca llama directamente a Ollama, la recuperación no sabe qué modelo se usa). Por eso cambiar Ollama por Claude solo requiere un archivo nuevo en `llm/`.

## Flujo de una respuesta

```mermaid
sequenceDiagram
    participant U as Navegador
    participant A as api/routes
    participant C as chat/pipeline
    participant R as retrieval
    participant G as guardrails / evidence
    participant L as llm (Ollama)

    U->>A: POST /api/chat {mensaje, historial}
    A->>C: answer()
    C->>L: embed(pregunta)
    C->>R: search(pregunta, vector)
    R-->>C: fragmentos + puntajes
    C->>G: has_evidence()
    alt sin evidencia
        C-->>U: «No lo sé…» (sin llamar al modelo; si el tema encaja, sigue la búsqueda web)
    else con evidencia
        C-->>U: evento «fuentes» (4 fragmentos numerados)
        C->>L: stream_chat(sistema + historial + fragmentos)
        L-->>U: tokens en streaming
        C->>G: verify_citations()
        C-->>U: evento «fin» (citas válidas / inválidas)
    end
```

1. **Controles previos, sin modelo:** los saludos, las preguntas ambiguas (pide aclaración), los artículos o leyes que no existen y los intentos de cambiar las instrucciones reciben un texto fijo.
2. **Búsqueda híbrida:** BM25 sobre palabras y pares de palabras + coseno sobre embeddings `bge-m3`, fusionados con RRF. Se refuerzan la fuente y el artículo nombrados («art. 43 de la Constitución»). Máximo 2 fragmentos por fuente y 4 en total. Si la pregunta se parece mucho (coseno ≥ 0,68) a una de las preguntas curadas de `preguntas.yaml`, el artículo que la responde entra primero: acerca «la cara de un vecino» al «retrato fotográfico» de la ley.
3. **Preguntas de seguimiento** («¿y eso?») se buscan también junto a la anterior. Si la pregunta sola ya tenía evidencia, se intercalan los fragmentos de ambas búsquedas.
4. **Umbral de evidencia:** coseno ≥ 0,55, o BM25 ≥ 7,0 y coseno ≥ 0,45. Calibrado con `dilemabot-calibrar`.
5. **Generación:** el prompt de sistema obliga a usar solo los fragmentos, citar `[n]`, indicar el país y avisar la vigencia.
6. **Verificación:** las citas a fragmentos inexistentes se eliminan en la interfaz y se avisa, igual que las excepciones («a menos que…») que ningún fragmento citado recoge. Una respuesta sin citas muestra una advertencia.

Para reducir invenciones, el modelo recibe destacada la frase de la norma que mejor responde. Si el artículo no tiene excepciones ni es una lista, recibe solo ese párrafo.

## Flujo del Revisor

```mermaid
sequenceDiagram
    participant U as Navegador
    participant A as api/routes
    participant R as analysis/review
    participant L as modelo local
    U->>A: POST /api/revisar {borrador}
    A->>R: separar párrafos y aplicar detectores
    R-->>U: «parrafos»: semáforo con citas, en milisegundos y sin modelo
    loop por lotes de párrafos
        R->>L: complete_json (severidad y explicación)
        L-->>R: JSON con un esquema fijo
        R-->>U: «observacion»
    end
    R-->>U: «fin» (completo o parcial)
```

- Los detectores y **la lista de artículos que respalda cada riesgo** están en `knowledge/dominio.yaml`. El modelo no elige citas ni puede añadir o quitar marcas: solo redacta y gradúa. Una instrucción escondida en el borrador no puede borrar una observación.
- El Revisor usa siempre el modelo local, aunque el chat use Claude.
- El borrador no se guarda ni se registra.

## Base de conocimiento

```
knowledge/
├── fuentes.yaml        id, título, país, tipo, archivo, pdf, url, vigencia, nota_vigencia, motivo_inclusion, alias
├── documentos/<id>.md  corpus que se ingiere
├── pdf/<id>.pdf        original enlazado en cada cita
├── dominio.yaml        principios, tensiones, riesgos, detectores y sus artículos
├── preguntas.yaml      preguntas curadas: sugerencias y puente hacia el artículo
├── directorio.yaml     sitios oficiales para lo que el corpus no cubre
├── casos/borradores/   casos del simulador y calibración del Revisor
├── evaluacion/         banco de preguntas
└── indice/             chunks.jsonl (1.172 fragmentos, con página del PDF) · embeddings.npy · preguntas.* · meta.json
```

Agregar una fuente = poner `documentos/<id>.md` (y su PDF), registrar la entrada en `fuentes.yaml` y ejecutar `dilemabot-ingest`. No se toca código. También hay que ejecutarlo si se edita `preguntas.yaml`.

## Proveedores de modelos

`LLM_PROVIDER` en `.env` elige quién redacta las respuestas. Los embeddings de la búsqueda siempre los calcula Ollama (`bge-m3`), porque la API de Claude no ofrece embeddings; así el índice y los umbrales calibrados sirven para ambos.

| | `ollama` (por defecto) | `claude` |
|---|---|---|
| Dónde corre | Local (Docker), sin costo | API de Anthropic, pago por uso |
| Modelo | `OLLAMA_MODEL` (`qwen2.5:7b`) | `CLAUDE_MODEL` (`claude-opus-5-5`) |
| Velocidad medida | 2 s al primer texto y 11 s de media (Ryzen 7 + RTX 3050 Ti); ~40 s al primer texto en CPU, medido con la v1 | Segundos (depende de la red) |
| Privacidad | Nada sale del equipo | La pregunta y los fragmentos se envían a Anthropic |
| Configuración | `OLLAMA_NUM_THREAD`, `OLLAMA_EMBED_CPU`, `LLM_NUM_CTX`, `LLM_MAX_TOKENS` | `ANTHROPIC_API_KEY`, `CLAUDE_EFFORT` (`low`/`medium`/`high`) |

Con Claude, si un filtro de seguridad declina una consulta, la API la reintenta automáticamente en otro modelo (*server-side fallbacks*); si todos declinan, el chat muestra «Claude declinó responder esta consulta».

## Decisiones

| Decisión | Motivo |
|---|---|
| FastAPI + SSE | Streaming simple; el usuario ve la respuesta mientras se genera |
| Proveedor LLM tras una interfaz | Ollama local hoy; Claude u otra API sin cambiar la lógica |
| Embeddings en NumPy (no ChromaDB) | ~1.200 fragmentos: producto matricial < 1 ms, una dependencia menos |
| Segmentación por artículo | Cada cita apunta a un artículo concreto |
| Frontend sin framework | Reutiliza el diseño de `docs/diseno/`; nada que compilar. Mermaid y las tipografías se sirven en local (`frontend/vendor/`) |
| Tope de tokens por respuesta | Un modelo pequeño puede repetirse sin fin y bloquear el servidor |
| Citas del Revisor por lista auditada | Con reglas y artículos fijos, ninguna marca sale sin norma que la respalde |
| Ollama en Docker | Instalación igual en todos los equipos del grupo |
| Privacidad | El servidor registra solo métricas, nunca el texto de las preguntas; la conversación vive en el navegador. La búsqueda web envía la pregunta a un buscador externo y se puede apagar |
| Búsqueda web separada del corpus | Va en eventos `web`, con su propia numeración y aviso; no entra en el historial que recibe el modelo, para que un dato sin confirmar no se vuelva «evidencia» |
