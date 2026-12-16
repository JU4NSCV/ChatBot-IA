# Plan de mejora v1 → v2 — DilemaBot: «Señala, cita, tú decides»

> Versión 0.7 · 14-dic-2026 · **Estado: borrador en revisión por el equipo** (pendiente de confirmación); primera implementación hecha, ver [Avance](../avance_implementacion.md)
> Cambio de la 0.7: el Chat busca en sitios confiables de internet cuando el corpus no alcanza, en un bloque aparte y marcado como no confirmado (§17). **Contradice el «cero búsquedas en internet» de la especificación original: conviene confirmarlo con el calificador.**
> Cambio de la 0.6: resultados medidos en el equipo de referencia y diferencias entre lo planificado y lo construido (§16).
> Cambio de la 0.5: dos perfiles de ejecución, CPU y CPU + GPU (§7.19).
> Cambios de la 0.4: equipo de referencia definido (Ryzen 7 5800H + RTX 3050 Ti, §7.19) y validación externa aplazada hasta recibir las pautas del calificador.
> Cambios de la 0.3: la v2 funciona **solo en local**; se cortan el **login** y los **idiomas PT/EN**; el historial se guarda en el navegador de cada usuario; el corpus actual se mantiene. La rúbrica de prototipos es **de otra clase** y se usa como lista de ideas de mejora, no como nota (§11).
> Basado en: [Plan de desarrollo v1](Plan_Desarrollo_DilemaBot.md) · [Respuestas de planificación](Planificacion_DilemaBot.md) · [Propuesta del reto](../reto/Propuesta_Reto_DilemaBot_2026.md) · [Avance v1](../avance_implementacion.md) · [Diseño](../diseno/DESIGN.md) · Rúbrica de prototipos de otra clase (solo como referencia)
> Origen: especificación original del equipo + retroalimentación de la revisión de la v1 + sesión de planificación (/office-hours).

## 1. Punto de partida: la v1 está validada

La v1 fue revisada y validada. **La v2 es una mejora de la v1, no un producto nuevo.** El chat sigue siendo el centro: se pule con lo que pidió la retroalimentación (§3), y el mismo motor que ya responde con citas se amplía para revisar borradores y practicar con casos. Lo siguiente se conserva tal cual y es la línea base de cada cambio:

| Se conserva de v1 | Regla para v2 |
|---|---|
| Modo **Chat** con RAG híbrido, citas `[n]` verificadas y «No lo sé» sin llamar al modelo | Sigue siendo el modo principal; las mejoras (§5.1) se suman sin romper su comportamiento |
| Contrato SSE `fuentes` / `token` / `fin` / `error` de `POST /api/chat` | Solo **ampliaciones compatibles**: la petición suma `nivel` y `filtros` (opcionales, con el comportamiento de v1 por defecto); cada fuente del evento `fuentes` suma `pagina`; `fin` suma `sugerencias`, el motivo `aclaracion`, y `directorio` cuando no hay evidencia. Ningún campo existente cambia de significado y `frontend/js/app.js` se actualiza en el mismo pull request. Los modos nuevos usan endpoints propios |
| Umbrales `EVIDENCE_MIN_*` calibrados para preguntas | Siguen valiendo para el chat mientras no cambie el corpus (§7.16); el revisor tendrá umbrales propios (§7.4) |
| 36 pruebas con pytest | Deben seguir en verde en cada pull request |
| Privacidad: nunca se registra el texto del usuario | Se extiende a los borradores (§7.6) |

## 2. Qué le falta a la v1: un diferenciador

La retroalimentación pidió un **diferenciador** y preguntó: *«¿Necesidad real? ¿Nuestra propuesta lo soluciona?»*. La rúbrica del reto premia las citas y el manejo del «no lo sé», así que es probable que todos los equipos lleguen a lo mismo: un chat que responde preguntas sobre normas citando la fuente. Eso ya lo tenemos validado; ahora hay que añadir lo que nos distinga.

**Orden de trabajo:** el diferenciador es lo que el jurado recordará, pero no compensa fallos en la base. Por eso la v2 se construye en dos capas: primero las mejoras del chat (§7.15–7.20) y encima el Revisor, la bitácora y el Simulador.

**La mejora: el mismo motor, ahora también revisa.** Además de preguntarle qué dice la Ley 25.326, el periodista puede pegar **su nota** antes de publicarla. DilemaBot la devuelve marcada por párrafo, como lo haría un editor, y cada marca lleva su cita. Es la misma búsqueda, las mismas citas verificadas y el mismo «No lo sé» de la v1, aplicados a un borrador. La decisión final queda en manos del periodista.

### Qué existe hoy (búsqueda del 23-nov-2026)

- Las herramientas de IA para periodistas son de **redacción** (más velocidad) o de **detección de contenido falso**, como *Made by Humans* ([Press Gazette](https://pressgazette.co.uk/news/press-gazette-launches-newsroom-tool-to-stop-ai-fakes-before-publication/)). En una búsqueda corta no encontramos ninguna que revise la ética de un borrador frente a una norma. No es un estudio de mercado exhaustivo: hay que ampliarlo en S11.
- El antecedente más cercano es **Genesis** ([Computation + Journalism 2024, paper 23](https://cplusj2024.github.io/papers/CJ_2024_paper_23.pdf)): una herramienta con un modelo de lenguaje que identificaba problemas éticos en notas. El artículo informa de una resistencia inmediata de periodistas y público. **Tarea S11:** leer el artículo completo y anotar las causas que da.
- Las guías de redacción ([Poynter](https://www.poynter.org/wp-content/uploads/2025/06/public_ai_ethics_guidelines.pdf), [NYU Ethics and Journalism Initiative](https://ethicsandjournalism.org/?p=2362)) piden que **el humano tenga la última palabra**. Otra preocupación es proteger las fuentes confidenciales al pegar material en un chatbot externo; falta localizar un estudio original que la cuantifique antes de usar una cifra en la presentación.

**Por qué el nuestro es distinto (hipótesis a validar con la tarea de §15):** en Genesis el modelo era el juez. DilemaBot **no marca nada que no pueda citar**: es la misma regla del «No lo sé» de v1, aplicada a la revisión. Además, en modo local **el borrador no sale de la máquina**. Creemos que eso responde a las objeciones habituales (opinión sin respaldo y riesgo para las fuentes), pero hay que confirmarlo con usuarios reales.

## 3. Respuesta a la retroalimentación

| Nota de la revisión | Respuesta en v2 |
|---|---|
| Diferenciador / necesidad real | **Revisor ético** + **Simulador** + **Bitácora de decisión** (§5) |
| Nombre corto y eslogan | **DilemaBot** · *«Señala, cita, tú decides»* |
| Enfoque periodístico; revisar documentos y presentar posibles problemas éticos | Es el modo Revisor |
| Manejo de imágenes / documentos | Entrada: texto pegado, `.txt`, `.docx` y `.pdf`. Salida: **diagramas** generados a partir de las citas e informe PDF (§5.5). El análisis de imágenes del borrador queda como línea futura (§12) |
| Las citas deben llevar a la página | La ingesta guarda la página del PDF de cada fragmento; la cita abre `…pdf#page=N` (§7.5) |
| ¿Búsqueda en la red? Listado de páginas oficiales | Hasta la 0.6, **sin búsqueda en vivo** (el spec original exige «cero búsquedas en internet»); desde la 0.7, búsqueda de respaldo que se puede apagar (§17). Se añade un **directorio curado de fuentes oficiales** que se muestra con el «No lo sé» (§7.7) |
| RAG estricto | Reforzado: en el revisor, una marca sin cita válida se descarta **en el código**, no solo en el prompt |
| Modos de detalle / perfiles y roles | Selector **Breve · Didáctico · Profesional** (cambia el prompt, no el corpus) |
| Genérico para cualquier tipo de documento | El dominio (principios, taxonomía de riesgos, prompts, nombre) pasa a `knowledge/dominio.yaml`. Cambiar de dominio = cambiar YAML y corpus, sin tocar código |
| Frontend más llamativo, para incorporar a una página web | Rediseño según la maqueta (§8) + **widget embebible** (`<iframe>`, solo anónimo, §7.14) |
| Forma interesante de interactuar | Simulador «encuentra los problemas», botones **Corregido / Justificar** en cada observación, exploración por categorías y preguntas de seguimiento en cada respuesta (§7.18) |
| Reformular el prompt / apoyo del prompt | Botón **«Mejorar mi pregunta»** que propone versiones más concretas de la pregunta del usuario, basadas en el corpus (§7.15). Además, prompts del sistema por modo y nivel de detalle, en `dominio.yaml` |

## 4. Cobertura de la especificación original

| Requisito del spec | v1 | v2 |
|---|---|---|
| Herramienta de consulta (periodismo, dilemas éticos) | ✅ | ✅ Chat + Revisor + Simulador |
| Web adaptativa | 🟡 escritorio | ✅ adaptativa + widget |
| Entrada por texto (voz opcional) | ✅ texto | ✅ + voz opcional (§7.8) |
| Generar recursos visuales y documentos | ❌ | ✅ diagramas (mapa del dilema, árbol de decisión, línea de vigencia, comparativa) + informe PDF |
| Información solo desde los PDF; cero búsquedas en internet | ✅ | 🟡 se cumple con `BUSQUEDA_WEB=0`; por defecto hay búsqueda de respaldo, separada y con aviso (§17) |
| Español, portugués e inglés | ❌ solo ES | ➖ **Cortado** por decisión del equipo: solo español (§7.9) |
| Respuestas fundamentadas y neutras | ✅ | ✅ el revisor «señala», no «juzga» |
| Historial de conversaciones | 🟡 solo en memoria: se pierde al recargar | ✅ guardado en el navegador de cada usuario (§7.10) |
| Login y datos del usuario | ❌ | ➖ **Cortado** por decisión del equipo: uso local, sin cuentas (§7.10) |
| Guía de uso en la web | ❌ | ✅ página «Cómo usar DilemaBot» + recorrido guiado |

## 5. El diferenciador: el motor de v1 con tres usos

### 5.1 Chat (v1 mejorado)

Sigue siendo el modo principal y la pestaña por defecto. Se mejora con lo que pidió la retroalimentación: botón **«Mejorar mi pregunta»** (§7.15), **citas que abren la página exacta del PDF**, **selector de nivel de detalle** (Breve · Didáctico · Profesional), **directorio de fuentes oficiales** junto al «No lo sé», prompts revisados, **historial local** y los diagramas de vigencia y comparativa.

De la rúbrica de la otra clase tomamos estas mejoras, que v1 no tiene o tiene a medias:

- **Análisis de dilemas con formato propio:** principios en tensión, cursos de acción alternativos y fuentes situadas, sin veredicto cerrado (§7.17).
- **Aclaración antes de responder** si la pregunta es ambigua, y **corrección de premisas falsas** (§7.17).
- **Explorar por categorías:** principios, países, tipos de medio y casos (§7.18).
- **Preguntas de seguimiento** propias de cada respuesta, y botones para ver la fuente o profundizar (§7.18).
- **Reiniciar, volver al inicio, recuperar el historial, copiar, exportar y valorar** (§7.18).
- **Comparador:** una misma cuestión vista por dos fuentes o dos países, en una tabla con citas en cada celda. Empieza comparando **tipos de fuente dentro del corpus** (ley frente a guía de un medio) y suma países cuando haya corpus de otro país.

### 5.2 Revisor ético (para periodistas)

1. El usuario pega o sube su borrador.
2. DilemaBot lo divide en párrafos y le pone un **semáforo** a cada uno: 🔴 *Riesgo alto* · 🟡 *Revisar* · ⚪ *Sin respaldo en el corpus* · 🟢 *Sin observaciones* (definición exacta en §7.2). El estado se indica con icono y texto, no solo con color.
3. Cada observación muestra: tipo de riesgo, principio (transparencia, privacidad…), **cita con enlace a la página del PDF** y una **pregunta al periodista** («¿La imagen está rotulada como generada por IA?»).
4. El periodista responde con **Corregido** o **Justificar** (una línea de texto).
5. **Sin cita no hay marca.** Si se detecta un posible riesgo pero ninguna norma del corpus lo respalda, el párrafo queda en ⚪ con la nota «el corpus no cubre este tema». Es el «No lo sé» aplicado a la revisión.

### 5.3 Simulador «encuentra los problemas» (para estudiantes)

1. DilemaBot muestra un borrador con **fallos éticos plantados** (casos de `knowledge/casos/borradores/`, formato en §7.12).
2. El estudiante marca los párrafos que le parecen problemáticos y elige el tipo de riesgo.
3. **La corrección se hace contra la anotación del borrador**, que es la respuesta correcta acordada por el equipo, no contra el revisor en vivo. Se muestra lo que acertó, lo que se le escapó y las falsas alarmas, con la cita y la página anotadas. Aparte, y solo como referencia, se muestra «lo que habría marcado DilemaBot».
4. El estudiante escribe una línea de justificación por cada marca y **descarga su bitácora en PDF** para entregarla al docente. En v2 no hay rol de docente ni grupos de clase.

Los borradores plantados sirven a la vez como **contenido del simulador** y como **datos para medir el revisor**. Se separan en dos conjuntos para que la medición sea honesta (§7.12): uno para calibrar y otro reservado para evaluar.

### 5.4 Bitácora de decisión (idea de la segunda opinión)

Es el registro, con citas, de cada decisión ética tomada sobre una nota: riesgo detectado → cita → acción del periodista (corregido / justificado + motivo). No conocemos un medio que publique un registro así (hipótesis por confirmar con el periodista de §15). Con ella el valor de v2 pasa de *detectar* a **rendir cuentas**, y responde a la pregunta del jurado sobre la necesidad real: un medio puede mostrar a su audiencia o a su defensor del lector por qué publicó lo que publicó.

### 5.5 Recursos visuales: diagramas generados a partir de las citas

El modelo **no dibuja**: devuelve datos estructurados ya verificados, y el frontend los convierte en diagrama con **Mermaid** (librería JS servida localmente, sin CDN). Cada nodo que nombra un artículo pasa por la misma verificación que las marcas (§7.2), así que ningún diagrama puede mostrar un artículo que no esté entre los fragmentos recuperados.

| Diagrama | Qué muestra | Dónde |
|---|---|---|
| **Mapa del dilema** | Principios en tensión (privacidad ↔ interés público) unidos a los párrafos y artículos | Revisor, Simulador |
| **Árbol de decisión** | «¿Hubo consentimiento? → sí / no → qué norma aplica» | Bitácora |
| **Línea de vigencia** | Una norma y sus reformas (p. ej. Ley 26.522 → DNU 267/2015) | Chat, al citar una norma modificada |
| **Comparativa** | Un mismo principio según dos fuentes (ley vs. guía de un medio) o dos países | Comparador, dentro del Chat (entre países, cuando haya corpus de otro país) |

Todos se descargan en PNG/SVG y van dentro del **informe PDF de la bitácora**. Cada uno lleva el pie «Diagrama generado por DilemaBot a partir de [fuentes]».

**El informe PDF se genera en el navegador**: una página de informe con hoja de estilo de impresión y el botón «Guardar como PDF» del propio navegador. Los diagramas ya están dibujados ahí por Mermaid. No se guarda nada en el servidor; las bitácoras quedan en el historial del navegador (§7.10).

## 6. Decisiones tomadas en la sesión

| Decisión | Motivo |
|---|---|
| La v2 **mejora la v1**: el chat sigue siendo el centro y su motor se reutiliza para el Revisor y el Simulador | La v1 está validada; un solo motor cubre periodistas, estudiantes y docentes sin construir otro producto, y da a la demo una idea que el jurado recuerde |
| El revisor **señala, no juzga** | Genesis encontró resistencia inmediata y las guías de redacción piden que decida el humano. Las causas exactas de ese rechazo se confirman al leer el artículo en S11 |
| **Sin búsqueda web en vivo** | Lo exige el spec original y sostiene el «RAG estricto»; el directorio estático responde a la nota del feedback |
| **Imágenes = diagramas generados**, no imágenes con un modelo de difusión | Cumple «generar recursos visuales» sin inventar contenido; un bot de ética que genere fotos sin rotular se contradice |
| **Sin análisis de imágenes de entrada** en v2 | Requiere un modelo de visión (descarga pesada en Ollama) y pone en riesgo el calendario; queda documentado como línea futura |
| Arquitectura **«motor común» (B) construida en el orden del «revisor mínimo» (A)** | Revisor demostrable pronto sin perder la arquitectura genérica |
| **Las mejoras del chat van antes que el diferenciador** | El Revisor reutiliza el motor del chat: si la base falla, falla todo |
| **Todo en local**, con Ollama, incluida la demo (v0.3) | Es el uso previsto y refuerza el mensaje «el borrador no sale de tu equipo». A cambio, hay que reducir la latencia (§7.19) |
| **Sin login** (v0.3) | En uso local no hace falta: el historial queda en el navegador de cada usuario |
| **Solo español** (v0.3) | Evita recalibrar el «No lo sé» en otros idiomas y deja tiempo para la calidad |
| **El corpus no es una tarea de la v2** (v0.3) | Ya está incorporado, y añadir una fuente ya está resuelto por la ingesta de v1 |
| Maqueta **A** como referencia visual | El estado de cada párrafo va en columna propia con icono y texto (se lee sin depender del color, WCAG) y el mapa une principios con párrafos |

## 7. Arquitectura

### 7.1 Vista general

```
Navegador (landing + 3 modos + widget embebible)
     │  HTTP / SSE
     ▼
FastAPI
 ├─ /api/chat            (v1, ampliado de forma compatible, ver §1)
 ├─ /api/sugerir         «Mejorar mi pregunta», sin LLM (§7.15)
 ├─ /api/categorias      principios, países, tipos de medio y casos (§7.18)
 ├─ /api/valorar         valoración de respuestas, sin texto del usuario (§7.18)
 ├─ /api/revisar         borrador → análisis por párrafo (SSE)
 └─ /api/simulador/...   borradores plantados + corrección contra la anotación
     │
     ▼
analysis/  (NUEVO: motor común)
 ├─ split        borrador → párrafos
 ├─ detect       motor genérico de detectores declarados en dominio.yaml:
 │               expresiones regulares + entidades de Presidio (§7.3)
 ├─ retrieve     index.search() por párrafo, embeddings en lote (retrieval/index.py)
 ├─ gate         umbrales REVISOR_MIN_* + fuentes_permitidas del tipo de riesgo
 ├─ verify       NUEVO: la cita debe estar entre los fragmentos recuperados Y en
 │               fuentes_permitidas del tipo; se aplica a TODA marca, preliminar o no
 └─ classify     llamada(s) al LLM → JSON {riesgo, severidad, cita[n], pregunta}
     │
     ├─ retrieval/evidence.py  has_evidence y verify_citations, movidas desde
     │                          chat/guardrails.py para que chat y analysis las
     │                          compartan sin importarse entre sí
     ├─ llm/  (v1 + UN método nuevo: complete_json, ver §7.11)
     └─ knowledge/dominio.yaml  (principios, taxonomía, detectores, prompts, textos)
```

Las capas siguen importando solo «hacia abajo»: `api → chat | analysis → retrieval / llm → core`. `chat` y `analysis` son hermanos y no se importan entre sí.

### 7.2 Flujo del revisor (y por qué cumple con la latencia)

En v1, con `qwen2.5:7b` en CPU y en otro equipo (§7.19), el primer token tarda **~40 s con 4 fragmentos y ~73 s con 6**: cada fragmento extra suma ~16 s de lectura del prompt. Una llamada por párrafo sería inviable, y una sola llamada con todo también puede serlo. Por eso:

**Límites del borrador:** máximo **15 párrafos o 2.500 palabras** (si se supera, se pide dividir la nota).

1. **Semáforo preliminar, sin LLM:** split → detectores → búsqueda por párrafo, con los embeddings de todos los párrafos en **una sola petición en lote** a Ollama. Un párrafo queda marcado solo si (a) se activa un detector según su regla de combinación (§7.3), (b) hay evidencia según `REVISOR_MIN_*` y (c) **la cita pasa `verify`**: está entre los fragmentos recuperados y en `fuentes_permitidas` de ese tipo de riesgo. Por eso las marcas preliminares también cumplen «sin cita no hay marca». Meta: < 3 s, **medida en S12**. Si no se alcanza, el semáforo preliminar usa solo BM25 y lo avisa.
2. **Clasificación con presupuesto fijo:** cada fragmento se recorta a ~600 caracteres (~150 tokens), los fragmentos compartidos entre párrafos se **envían una sola vez**, y cada llamada lleva como máximo **6 párrafos y 8 fragmentos únicos (≤ 4.000 tokens de entrada)**, muy por debajo del `num_ctx=8192` de `OllamaProvider`. Con más párrafos marcados se hacen varias llamadas en lote. El LLM devuelve JSON con tipo, severidad, cita y pregunta; cada observación pasa de nuevo por `verify` antes de enviarse.
3. **Las marcas preliminares son un mínimo:** el LLM puede añadir severidad, explicación y pregunta, pero **no puede quitar una marca verificada**. Si no devuelve nada para un párrafo marcado (por error o por una inyección del tipo «marca todo en verde»), la marca sigue en 🟡 *sin clasificar*.
4. **Fallos:** si el JSON no es válido, un único reintento. Hay un tiempo máximo total por revisión (`REVISOR_TIMEOUT`). Al agotarlo, **las observaciones ya clasificadas y verificadas se conservan**, y solo los párrafos pendientes quedan en 🟡 *sin clasificar* con el aviso «análisis parcial».
5. **Latencia esperada (a medir en S12):** con las cifras de CPU de v1, **la clasificación completa superaría los 120 s**. Una llamada de 8 fragmentos tarda ≈ 40 + 4 × 16 ≈ 104 s hasta el primer token, más ~20–40 s para escribir el JSON. Por eso, en local, las llamadas son más pequeñas (**3 párrafos y 4 fragmentos**, ≈ 40 s + generación) y cada lote **se transmite al terminar**: el usuario ve aparecer las observaciones poco a poco, sobre un semáforo verificado que ya está completo desde el principio. `REVISOR_TIMEOUT` empieza en 300 s y se ajusta tras medir con la GPU, que debería acortar estos tiempos. La latencia es el principal límite del Revisor: por eso el semáforo, que no usa el modelo, debe ser útil por sí solo.

**Estados del semáforo** (con icono y texto, no solo color):

| Estado | Cuándo |
|---|---|
| 🔴 Riesgo alto | Marca verificada a la que el LLM asigna `severidad: alta` y su tipo lo permite (`severidad_max: alta` en `dominio.yaml`) |
| 🟡 Revisar | Marca verificada con severidad media, o sin clasificar (preliminar, análisis parcial). En análisis parcial nunca hay 🔴 |
| ⚪ Sin respaldo en el corpus | Se activó un detector pero no hay evidencia: se informa sin marcar («el corpus no cubre este tema») |
| 🟢 Sin observaciones | No se activó ningún detector |

Eventos SSE de `/api/revisar`: `parrafos` (división y semáforo preliminar; cada párrafo lleva `estado`: `alto` | `revisar` | `sin_respaldo` | `sin_observaciones`), `observacion` (una por marca verificada, con su `estado` y `clasificada: true|false`), `fuentes`, `fin` (resumen + métricas), `error`. Es un contrato nuevo y se documenta junto al de v1 en `frontend/js/`.

### 7.3 Datos del dominio (`knowledge/dominio.yaml`)

```yaml
nombre: DilemaBot
eslogan: "Señala, cita, tú decides"
principios: [veracidad, transparencia, autoria, privacidad, independencia, pluralismo, responsabilidad]
reglas:                      # expresiones regulares declarativas, sin código
  ia_generada: ['generad[ao]s? (con|por) (IA|inteligencia artificial)', 'ChatGPT', 'Midjourney']
  edad_menor:  ['\b(1[0-7]|[1-9]) años\b', '\bmenor de edad\b', '\badolescente\b']
riesgos:
  - id: imagen_sintetica_sin_rotular
    principio: transparencia
    detectores: { requiere: alguno, de: [regla:ia_generada] }
    fuentes_permitidas: [adepa-guia-ia]
    severidad_max: alta
    estado: pendiente_auditoria
    pregunta: "¿La imagen está rotulada como generada por IA?"
  - id: dato_personal_menor
    principio: privacidad
    detectores: { requiere: todos, de: [regla:edad_menor, presidio:PERSON|LOCATION] }
    fuentes_permitidas: []          # ver nota: el corpus actual no lo respalda
    estado: sin_respaldo
  # …
prompts: { revisor: "...", simulador: "...", detalle: { breve: "...", didactico: "...", profesional: "..." } }
```

Reglas del esquema:

- **Todo tipo de riesgo declara al menos un detector.** Un riesgo sin señal detectable (sensacionalismo, encuadre, texto ajeno sin atribuir) **no entra en la taxonomía de v2**: no se puede encontrar si ningún detector lo activa.
- `requiere: alguno` = basta un detector; `requiere: todos` = deben activarse todos. **Una entidad `PERSON` sola nunca activa un riesgo**: casi todos los párrafos de una nota nombran a alguien.
- Los detectores son **expresiones regulares y tipos de entidad declarados en el YAML**. El código solo tiene el motor genérico que los aplica. Así se cumple «cambiar de dominio = cambiar YAML y corpus».
- `fuentes_permitidas` evita la marca absurda (citar un artículo que no viene al caso). Solo pasan a `estado: activo` los tipos con al menos un artículo identificado en la auditoría de S11.

**Hallazgo de la revisión:** el corpus actual **no cubre la privacidad de menores en noticias**. La Ley 26.522 protege a los menores como **audiencia** (programación, horarios y, en su reglamentación, la leyenda previa a contenidos informativos no aptos), pero no encontramos en ella una regla sobre **identificar a un menor en una noticia**; la Ley 25.326 y la guía de ADEPA no mencionan a menores. Para activar ese riesgo, que es uno de los más claros para una demo, habría que añadir al corpus la **Ley 26.061** (Protección Integral de Niñas, Niños y Adolescentes, AR) o el **Código de la Niñez y Adolescencia** (EC), con su `motivo_inclusion`. Es **opcional**: si no se añade, ese riesgo queda como «sin respaldo».

### 7.4 Umbrales de evidencia para párrafos

Los umbrales de v1 se calibraron con preguntas cortas. Un párrafo periodístico puntúa muy distinto en BM25 y en coseno. Se extiende `dilemabot-calibrar` con dos conjuntos **del grupo de calibración** (§7.12): **párrafos con fallo plantado** (deben pasar) y **párrafos de notas limpias** (no deben pasar). Se fijan `REVISOR_MIN_*` aparte de `EVIDENCE_MIN_*`, en `Settings`, `load_settings()` y `.env.example`. Las métricas de §10 se calculan **solo con el grupo de evaluación**, que nunca se usa para calibrar.

### 7.5 Citas que abren la página exacta

Los fragmentos de v1 **no guardan página** (no hay campo `pagina` en `backend/dilemabot`). En la ingesta se extrae el texto de cada página del PDF (`pypdf`), se busca el encabezado o las primeras palabras normalizadas de cada fragmento y se guarda `pagina`. La cita enlaza a `/corpus/pdf/<id>.pdf#page=N` (lo soportan los visores de PDF de Chrome, Edge y Firefox). Si no se encuentra la página, se enlaza al PDF sin ancla.

### 7.6 Privacidad del borrador

- Por defecto, el borrador se procesa en memoria y **no se guarda ni se registra**. El servidor solo registra métricas: número de párrafos, marcas y tiempos.
- **Todo en local:** el revisor usa solo **Ollama** y muestra «Procesado en local · no se guarda». El proveedor Claude de v1 sigue disponible en el código para el chat (`LLM_PROVIDER`), pero **ni el revisor ni la demo lo usan**.
- La bitácora se guarda en el navegador: solo las observaciones, citas y justificaciones, y el fragmento marcado **solo si el usuario lo elige**.

### 7.7 Directorio de fuentes oficiales

`knowledge/directorio.yaml`: enlaces a boletines y registros oficiales (Boletín Oficial AR, Registro Oficial EC, InfoLEG, UNESCO, CIDH…), con país y tema. Se muestra **con el «No lo sé»** («No encontré esto en el corpus; puedes consultarlo en…») y en una página propia. Son enlaces estáticos: no se navega ni se extrae nada de internet.

### 7.8 Voz (opcional)

Dictado con la Web Speech API del navegador. **Aviso:** en Chrome, el reconocimiento de voz envía el audio a los servidores de Google, así que se activa solo con un clic explícito y un aviso de privacidad. La alternativa local (whisper.cpp) queda como línea futura.

### 7.9 Idioma

La v2 funciona **solo en español** (interfaz, respuestas y borradores). Portugués e inglés quedan como línea futura. `bge-m3` es multilingüe, así que el índice no habría que cambiarlo, pero sí recalibrar el «No lo sé» por idioma.

### 7.10 Historial local, sin cuentas

- **Sin login ni base de datos de usuarios.** Las conversaciones y las bitácoras se guardan en `localStorage`: cada usuario tiene las suyas en su navegador y el servidor no las almacena.
- Opciones **Borrar mi historial** y **Exportar** siempre visibles.
- **Límite:** quienes compartan el mismo equipo **y** el mismo perfil del navegador verán el mismo historial. La interfaz lo avisa y recomienda borrarlo al terminar.

### 7.11 Cambios en `llm/`

`LLMProvider` (`llm/base.py`) hoy tiene `stream_chat` (texto), `embed` y `health`. Se añade **un método**, `complete_json(messages, schema) -> dict`:

- **Ollama:** parámetro `format` con el esquema JSON (salida restringida a ese formato).
- **Claude:** no lo implementa en v2; el revisor es local.
- Los fallos se traducen a `LLMError`, como en v1. `stream_chat` y `embed` no cambian.

### 7.12 Formato de los borradores (`knowledge/casos/borradores/`)

Un archivo Markdown por borrador, con cabecera YAML:

```yaml
---
id: incendio-deposito-01
estado: provisional            # provisional | validado (cuando haya pautas del calificador)
grupo: calibracion             # calibracion | evaluacion
tipo: plantado                 # plantado | limpio
fallos:
  - parrafo: 3
    riesgo: imagen_sintetica_sin_rotular
    fuente: adepa-guia-ia
    articulo: "§4"
    pagina: 12
---
1. El lunes por la noche, un incendio destruyó…

2. …
```

- **S12:** 6 plantados + 4 limpios → **grupo de calibración**.
- **S13:** 6 plantados + 4 limpios **escritos por otra persona del equipo** → **grupo de evaluación**. Nunca se usa para calibrar y es el que da las cifras de §10.
- El simulador usa los dos grupos. La anotación es la respuesta correcta con la que se corrige al estudiante.

### 7.13 Dependencias nuevas

| Paquete | Para qué | Tamaño aprox. | Instalación |
|---|---|---|---|
| `presidio-analyzer` | Detectores de entidades | pequeño | extra opcional `pip install -e ".[revisor]"` |
| `spacy` + modelo `es_core_news_md` | Entidades en español | ~40 MB | `python -m spacy download es_core_news_md` |
| `pypdf` | Página de cada fragmento en la ingesta | pequeño | dependencia base |
| `python-docx` | Leer borradores `.docx` | pequeño | extra `revisor` |
| Mermaid (JS) | Diagramas | ~3 MB | archivo en `frontend/vendor/`, sin CDN |

**Comprobación en S12:** medir cuántos nombres y lugares de los borradores plantados reconoce `es_core_news_md`. Si reconoce menos del 80 %, se prueba `es_core_news_lg` (~500 MB) o se apoya más en reglas.

### 7.14 Widget embebible

Opcional y de baja prioridad: en uso local solo sirve para páginas que se abran en el mismo equipo o red. Modos Chat y Revisor. Se sirve en `/embed` con `Content-Security-Policy: frame-ancestors` limitado a los orígenes de `WIDGET_ORIGINS`. No hay variante `<script>` (evita abrir CORS en `/api/*`).

### 7.15 Asistente «Mejorar mi pregunta»

Botón junto al campo de texto del chat. Ayuda a quien no sabe cómo preguntar (un estudiante que escribe «¿se puede usar IA?») a llegar a una pregunta que el corpus sí puede responder.

**Cómo funciona (sin llamar al modelo, < 1 s):**

1. Se busca con la pregunta tal cual en el índice (la misma búsqueda híbrida de v1), con un umbral más bajo que el del «No lo sé» para encontrar temas cercanos.
2. Con los mejores resultados se arman **2–3 sugerencias con plantillas** de `dominio.yaml`, combinando la fuente (`titulo_corto`), el artículo o la sección, el principio relacionado y las palabras del usuario. Ejemplo: «¿se puede usar IA?» → «¿Qué recomienda la Guía de ADEPA sobre declarar el uso de IA en una nota?» · «¿Qué dice el Informe de ADEPA sobre el control humano en las redacciones?».
3. Cada sugerencia muestra **por qué** se propone («encontré esto en la Guía de ADEPA, §4»).
4. El usuario **elige, edita o descarta**. Nunca se envía sola.

**Reglas:**

- **Solo sugiere lo que existe:** cada fuente o artículo mencionado sale de los fragmentos recuperados. Si no hay nada cercano, no inventa: muestra el directorio de fuentes oficiales (§7.7).
- **Se reutiliza en dos lugares más:**
  - Con el **«No lo sé»**, las sugerencias aparecen automáticamente en lugar de la lista fija de temas de v1 (`NO_EVIDENCE` en `chat/prompts.py`).
  - Con las **preguntas de seguimiento** («¿y eso?», «¿y en Ecuador?»), propone la pregunta completa reescrita con el turno anterior. Es la reescritura que quedó pendiente en v1 (avance, memoria conversacional 🟡).
- **Privacidad:** igual que el chat; el texto de la pregunta no se registra.

**Contrato:** `POST /api/sugerir` `{mensaje, historial}` → `{sugerencias: [{texto, motivo, fuente_id, articulo}]}`. No es SSE porque la respuesta es inmediata.

**Cómo se mide:** en el banco de pruebas (§7.20), un grupo de preguntas vagas («¿la IA es ética?») debe recibir al menos una sugerencia que, enviada, obtenga respuesta con citas, en ≥ 80 % de los casos.

### 7.16 Corpus

El corpus actual se mantiene y **no es una tarea de la v2**. Añadir una fuente ya está resuelto en v1: `documentos/<id>.md` + PDF, registro en `fuentes.yaml` y `dilemabot-ingest`, sin tocar código.

Solo se hace lo que necesitan las funciones nuevas:

- **Metadatos** en `fuentes.yaml` para las categorías (§7.18): `tipo_medio`, `organismo`, `principios` y la fecha `corpus_actualizado`.
- **Página del PDF** de cada fragmento (§7.5).
- Si en el futuro se agregan documentos, pasar las pruebas y `dilemabot-calibrar`.

**A tener en cuenta:** la tabla de normas menciona 13 fuentes, pero de seis solo está su fila, no el texto: Ley 26.032, Ley 27.078, Disposición 2/2023, Resolución 161/2023, y las políticas de IA de Chequeado y Todo Jujuy. El bot puede decir que existen y qué resume la tabla, pero no citar sus artículos. Se añaden solo si hace falta.

### 7.17 Comportamiento de las respuestas

| Caso | Qué hace v1 | Qué hará v2 |
|---|---|---|
| **Dilema o caso** | Responde con citas y nombra principios, sin estructura fija | Formato: *qué está en juego* (principios en tensión) → *qué dice cada fuente* (país, organismo y tipo: ley, guía, política de un medio) → *cursos de acción posibles*, con lo que protege y arriesga cada uno → *pregunta para decidir*. Sin veredicto cerrado si hay varias lecturas |
| **Comparación entre fuentes** | Máximo 2 fragmentos por fuente, 4 en total, sin garantizar los dos lados | Si la pregunta nombra dos fuentes o países, se busca en cada uno y se garantiza al menos un fragmento de cada lado. Si falta un lado, se dice |
| **Premisa falsa** («según el art. 900 de la Ley 25.326…») | Sin regla específica | El código comprueba si el artículo nombrado existe en la fuente. El prompt pide contrastar la premisa con los fragmentos y corregirla **al inicio** de la respuesta |
| **Pregunta ambigua** | No pide aclaración | Antes de responder, ofrece 2–3 interpretaciones como botones (motor de §7.15) y cierra con `fin.motivo: "aclaracion"`, sin llamar al modelo |
| **Fuera de dominio** | «No lo sé» con una lista fija de temas | Mensaje cortés + sugerencias cercanas + directorio de fuentes oficiales |

- **Cuándo es ambigua:** pregunta corta, sin fuente, artículo ni principio reconocible, y con resultados repartidos entre varias fuentes con puntajes parecidos. Se calibra con 10 preguntas ambiguas y 20 claras; **pedir aclaración de más también es un fallo**.
- **Extensión:** la fija el nivel de detalle. El valor por defecto se elige con las pruebas, porque omitir es tan malo como alargarse, y en local una respuesta larga tarda más.
- **Identidad:** nombre, propósito, forma de dirigirse al usuario (tú) y registro académico-divulgativo, escritos una sola vez en `dominio.yaml`.

### 7.18 Navegación, control y valoración

- **Explorar por categorías:** panel con Principios · Países · Tipos de medio · Casos, servido por `GET /api/categorias` a partir de los metadatos. Elegir una categoría muestra preguntas de ejemplo y **se puede combinar con la pregunta libre**: viaja en `filtros` y limita la búsqueda. El filtro activo siempre se ve y se quita con un clic. Una categoría sin contenido no se muestra.
- **Seguimiento:** `fin` trae hasta 3 `sugerencias` creadas con plantillas a partir de los fragmentos recuperados (otro artículo de la misma fuente, la misma cuestión en otra fuente, pasar al análisis del dilema). Sin llamada extra al modelo.
- **Control:** botones **Nueva conversación**, **Inicio**, **Historial**, **Copiar** (con citas) y **Exportar** (Markdown o impresión a PDF). El historial es local (§7.10).
- **Valorar:** 👍/👎 en cada respuesta, con motivo opcional de una lista fija (incorrecta, incompleta, cita equivocada, confusa). `POST /api/valorar` guarda solo la valoración, el motivo, los id de las fuentes citadas y la fecha. **Nunca la pregunta ni la respuesta.**
- **Transparencia:** en la bienvenida y en «Cómo usar DilemaBot»: es un sistema automatizado, sus límites, **«no sustituye la asesoría jurídica ni profesional»**, **«Corpus actualizado al …»** y qué se registra. El aviso de privacidad dice que todo se procesa en el equipo.

### 7.19 Velocidad en local, estabilidad y errores

**El problema.** La v1 se midió en ~40 s hasta el primer token y **~52 s por respuesta**, pero en **otro equipo** (Intel Core Ultra 7 155U) y solo con CPU. En el equipo de referencia todavía no hay mediciones.

**Equipo de referencia (demo y pruebas):**

| Componente | Dato | Consecuencia |
|---|---|---|
| GPU | NVIDIA RTX 3050 Ti Laptop, **4 GB de VRAM** | Es el límite principal: decide qué modelo cabe |
| CPU | AMD Ryzen 7 5800H (8 núcleos) | Ejecuta lo que no quepa en la GPU |
| RAM | ~20 GB | Suficiente para `qwen2.5:7b` repartido entre GPU y CPU |

**Dos perfiles, según el equipo.** El código y los comandos son los mismos; cada quien elige el suyo en `.env`:

| Perfil | Equipo de referencia | Cómo se activa |
|---|---|---|
| **CPU** (por defecto) | Intel Core Ultra 7 155U, sin GPU NVIDIA | `docker-compose.yml`, con `OLLAMA_NUM_THREAD=10` |
| **CPU + GPU** | Ryzen 7 5800H + RTX 3050 Ti (demo) | Se suma `docker-compose.gpu.yml` mediante `COMPOSE_FILE` |

El perfil con GPU está probado y medido (§16); el de CPU falta medirlo con la v2 en el Intel. Cada perfil puede usar un modelo distinto (`OLLAMA_MODEL`). El corpus, el índice, los embeddings y los umbrales del «No lo sé» son **iguales en ambos**, así que lo que cambia es la velocidad y, si se usa otro modelo, la redacción.

**Qué se compara en S11, con las mismas 20 preguntas y midiendo tiempo y exactitud:**

| Configuración | Perfil | Qué esperamos (por confirmar) |
|---|---|---|
| A · `qwen2.5:7b` | CPU | Línea base: ~52 s en el Intel |
| B · `qwen2.5:3b` | CPU | Más rápida que A; hay que ver si mantiene la calidad |
| C · `qwen2.5:7b` | CPU + GPU | Pesa ~4,7 GB y **no cabe entero** en 4 GB: mejora parcial |
| D · `qwen2.5:3b` | CPU + GPU | Pesa ~1,9 GB y debería caber entero: la más rápida, con riesgo de perder calidad |

Se elige **una configuración por perfil** y se deja documentada en `.env.example`.

Sobre la mejor opción de cada perfil se ajusta lo siguiente (el punto 1 solo aplica con GPU):

1. **Reparto de la VRAM:** `bge-m3` (~1,2 GB) compite por la misma memoria. Se prueba a dejar los embeddings en CPU, para que Ollama no tenga que descargar y volver a cargar modelos en cada pregunta.
2. **Contexto:** bajar `LLM_NUM_CTX` de 8.192 a 4.096 ahorra VRAM, si la pregunta, el historial y los fragmentos caben sin recortarse.
3. **Menos texto de entrada:** fragmentos recortados al pasaje relevante, o 3 en lugar de 4.
4. **Respuestas más cortas** en el nivel Breve.
5. **Modelo siempre cargado:** hoy se libera tras 10 minutos sin uso (`OLLAMA_KEEP_ALIVE: 10m`). Para la demo se mantiene cargado y se precalienta al arrancar.

Se adopta la combinación **más rápida que no empeore la exactitud ni las citas**. Meta provisional con GPU: respuesta completa en **menos de 15 s** de media. En CPU: bajar de los ~52 s actuales, con la cifra que den las mediciones.

Mientras tanto, lo que no usa el modelo aparece de inmediato: fuentes encontradas, sugerencias y aclaraciones.

**Estabilidad:** ensayo con el banco completo seguido, con el portátil **enchufado y en modo de alto rendimiento**, porque con batería la GPU rinde menos y en sesiones largas el calor puede bajar la velocidad.

**Errores que se prueban uno por uno:**

| Situación | v1 | v2 |
|---|---|---|
| Entrada vacía o solo espacios | Los espacios se ignoran sin aviso | Aviso junto al campo |
| Más de 2.000 caracteres | El campo corta el texto sin avisar; por la API, «Error 422» | Contador y mensaje: «Tu pregunta supera los 2.000 caracteres; acórtala o usa el Revisor» |
| Caracteres especiales, emojis, HTML | El HTML se escapa; sin prueba automática | Prueba automática |
| Servicio de IA caído o lento | Mensaje en español (`LLMError`) | Igual + botón **Reintentar**, sin volver a escribir la pregunta |
| Sin conexión | «No se pudo obtener respuesta:» seguido del error técnico del navegador | «Sin conexión. Revisa tu red y reintenta» |
| Respuesta cortada a medias | El texto parcial queda sin aviso | Se marca como incompleta + **Reintentar** |
| Error inesperado del servidor | «Error 500» | Mensaje comprensible con código de referencia; nunca trazas, rutas ni claves |

### 7.20 Pruebas

La v1 tiene pruebas de código, pero no mide la calidad de las respuestas. Se añade un banco con estos grupos: consultas literales y parafraseadas, análisis de casos, comparación entre fuentes, ambiguas, fuera de dominio, sin respuesta en el corpus, con premisa falsa, secuencias de tres turnos e inyección de instrucciones.

- **Banco propio de 80–100 preguntas** en `knowledge/evaluacion/`, repartidas en esos grupos, cada una con la respuesta esperada y el artículo correcto. Un 25 % se **reserva** y no se usa para ajustar prompts ni umbrales.
- **Script** `dilemabot-evaluar`: ejecuta el banco y guarda respuesta, citas y tiempos. La exactitud y la correspondencia de cada cita **las puntúa una persona**, con una muestra revisada por dos. El código solo comprueba lo mecánico (que la cita exista, el tiempo, que haya «No lo sé»).
- **Matriz de errores:** id, pregunta, grupo, tipo de fallo, causa, arreglo, pull request y resultado alfa → beta. Se ejecuta **el mismo banco** en alfa y en beta: esa comparación demuestra la mejora.
- **Prueba SUS** con al menos 5 personas **externas al equipo**, entre estudiantes y profesionales de la comunicación (al menos 1 periodista y 1 docente), con 3–4 tareas: preguntar, abrir una fuente, explorar una categoría, exportar. Con tan pocas personas la media es orientativa. Se hace a inicios de S14 para corregir antes de cerrar la beta.
- **Accesibilidad:** recorrido completo solo con teclado, móvil de 360 px y contraste AA en todos los textos.

## 8. Diseño

Maqueta de referencia (variante A, aprobada): [`docs/diseno/v2/revisor_maqueta_A.png`](../diseno/v2/revisor_maqueta_A.png)

![Revisor ético — maqueta A](../diseno/v2/revisor_maqueta_A.png)

- **Estructura:** borrador a la izquierda (60 %) con columna de estado por párrafo; panel de observaciones a la derecha (40 %) con cita, principio, pregunta y botones **Corregido / Justificar**; mapa del dilema; botón **Descargar bitácora (PDF)**; insignia «Procesado en local · no se guarda».
- **Ojo:** las citas de la maqueta (FOPEA, UNESCO, Principios de Johannesburgo, números de página) las **inventó el generador de imágenes** y la mayoría no están en el corpus. Son de relleno visual; la implementación solo muestra fuentes de `fuentes.yaml`.
- Mantiene `DESIGN.md` (paleta, Plus Jakarta Sans / Inter / JetBrains Mono).
- **Pendiente de diseñar:** el panel de categorías, las acciones de cada respuesta (copiar, exportar, valorar, seguimiento), el Comparador, el Simulador, la página de historial, la guía de uso y la versión móvil (en móvil el panel de observaciones pasa debajo de cada párrafo).

## 9. Cronograma (S11–S16)

**Punto de partida.** El plan v1 situaba el 13-nov en la S6, así que, contando semanas seguidas, el 12-dic cierra la **S10**. En el repositorio **todavía no hay código de v2**, por lo que el calendario de la versión 0.1 (S8–S16) ya no es válido. Este reparte el trabajo en las **6 semanas restantes**. Si el equipo tiene avances sin subir, o si las vacaciones desplazan las semanas, se ajustan las fechas, **no el orden**.

| Semana | Foco | Tareas | Entregable |
|---|---|---|---|
| **S11** | **Chat I: velocidad y respuestas** | Probar los perfiles CPU y CPU + GPU · Mediciones de latencia y elección de la configuración local (§7.19) · Tabla de errores de §7.19 · Página del PDF y metadatos en la ingesta (§7.5, §7.16) · Formato de dilemas, premisas falsas y registro (§7.17) · Auditoría de los riesgos que respalda el corpus · Leer Genesis | Chat más rápido, con citas a la página |
| **S12** | **Chat II: interacción → alfa** | «Mejorar mi pregunta» y aclaración de ambiguas (§7.15, §7.17) · Categorías, seguimiento, historial local, copiar, exportar, valorar, transparencia (§7.18) · Nivel de detalle · Directorio de fuentes oficiales · Banco de preguntas y **primera ejecución (alfa)** · **Revisor:** `retrieval/evidence.py`, `analysis/`, semáforo sin LLM, grupo de calibración, umbrales y mediciones | **Versión alfa** + informe de pruebas v1 |
| **S13** | **Diferenciador** | Revisor con clasificación (`complete_json`) e interfaz (maqueta A) · Bitácora e informe PDF · Simulador · Mapa del dilema · Comparador · Grupo de evaluación, escrito por otra persona · Corrección de los errores de la alfa | Demo del Revisor, el Simulador y el Comparador |
| **S14** | **Usuarios y beta** | Prueba SUS con externos, móvil, teclado y contraste · Guía de uso · Inyección en el chat y en los borradores, incluida la que intenta *quitar* marcas · *Si hay margen:* línea de vigencia, árbol de decisión, widget, voz · **Segunda ejecución del banco (beta)** | **Versión beta** + matriz de errores alfa → beta |
| **S15** | **Cierre, sin funciones nuevas** | Autoevaluación con la rúbrica del reto · Correcciones · Documentación y manual · Instalación desde cero en un equipo limpio | Matriz de autoevaluación + documentación |
| **S16** | **Entrega** | Ensayo de la demo en el equipo definitivo y de las preguntas del jurado · Banco completo seguido · Video de respaldo | Prototipo final y presentación |

**Forma de trabajo:** cada tarea en su rama, con commits pequeños de quien la hizo y un pull request revisado por otra persona.

**v2 mínima (lo que no se corta):** todo lo de S11 y la parte de chat de S12; y del diferenciador, **Revisor con semáforo verificado + bitácora descargable**.

**Regla de corte:** se revisa al final de S12 y de S13. El chat nunca se rompe (pruebas en verde). **Si la base de S11–S12 no está lista, S13 la termina antes de seguir con el diferenciador.** Se corta en este orden: (1) voz, (2) widget, (3) árbol de decisión y línea de vigencia, (4) clasificación del Revisor con LLM (queda el semáforo sin LLM), (5) Simulador o Comparador, el que esté menos avanzado.

## 10. Criterios de éxito (medibles)

**Chat:**

| Métrica | Meta | Cómo se mide |
|---|---|---|
| Respuestas exactas | ≥ 90 % | Banco propio, puntuado por personas |
| Citación correcta: existe **y** corresponde al contenido | ≥ 90 % | Igual; la existencia se comprueba por código |
| Alucinaciones: normas, artículos, casos o cifras inventados | **0 %** | Grupos «sin respuesta» y «premisa falsa» + revisión del resto |
| Documentos consultables | Todos los del corpus | Al menos una pregunta por documento que lo recupere y lo cite |
| Recuperación con paráfrasis | ≥ 90 % con el artículo esperado entre los 4 fragmentos | Pares literal / parafraseada |
| Fuera de dominio | 100 % rechazadas y con reorientación | Banco |
| Ambiguas | ≥ 9 de 10 reciben aclaración; ≤ 1 de 20 claras la recibe sin necesidad | Banco |
| Tiempo de respuesta en local | CPU + GPU: media < 15 s (provisional) · CPU: menos de los ~52 s actuales; ambas se fijan en S11 | `dilemabot-evaluar` en cada perfil (§7.19) |
| Estabilidad | 0 caídas en la batería completa seguida | Ensayos de S14 y S16 |
| Satisfacción | SUS medio ≥ 80 | ≥ 5 personas externas, S14 |
| Regresión de v1 | Las 36 pruebas actuales en verde (36/36 el 12-dic) | `pytest` en cada pull request |

**Diferenciador:**

| Métrica | Meta | Cómo se mide |
|---|---|---|
| Fallos plantados detectados por el revisor (solo tipos `activo`) | ≥ 80 % | Script de evaluación, **grupo de evaluación** |
| Falsas alarmas en borradores limpios | ≤ 1 por borrador | Mismo script, limpios del grupo de evaluación |
| Marcas sin cita válida (preliminares y clasificadas) | **0** | Prueba automática: toda marca emitida pasa por `verify` |
| Semáforo preliminar | < 3 s (a confirmar en S12) | Medido en el servidor (métricas) |
| Revisión completa de 8 párrafos | ≤ `REVISOR_TIMEOUT` (300 s, por ajustar con GPU), con observaciones visibles desde el primer lote; si se agota, «análisis parcial» | Medido en el servidor; la cifra definitiva se fija en S12 |
| Asistente «Mejorar mi pregunta» | ≥ 80 % de preguntas vagas reciben una sugerencia que obtiene respuesta con citas | Banco, grupo de preguntas vagas |
| Utilidad | ≥ 3 de 5 usuarios dicen que lo usarían antes de publicar / en clase | Encuesta corta en S14 |

## 11. Rúbrica del reto y puntos de mejora

### Rúbrica del reto

Es la de la [propuesta del reto](../reto/Propuesta_Reto_DilemaBot_2026.md) y sigue siendo la que se usa para autoevaluarse en S15.

| Criterio (peso) | Qué aporta v2 |
|---|---|
| Funcionamiento técnico (20 %) | La v1 validada como base; respuestas más rápidas en local; errores comprensibles |
| Calidad de respuestas (20 %) | Análisis de dilemas con alternativas, sin veredicto cerrado; calidad medida con un banco de preguntas |
| Recuperación y trazabilidad (15 %) | Citas a la **página exacta**; marcas sin cita descartadas en el código; bitácora |
| Fuera de dominio (10 %) | «No lo sé» con sugerencias y directorio de fuentes oficiales; premisas falsas corregidas; ⚪ «el corpus no cubre este tema» en el revisor |
| Experiencia de usuario (10 %) | «Mejorar mi pregunta», categorías, seguimiento, historial local, exportar, semáforo inmediato, guía de uso |
| Arquitectura y código (10 %) | Motor `analysis/` común; dominio en YAML; v1 intacta |
| Seguridad (5 %) | Todo en local; borradores y preguntas no se guardan en el servidor; inyección de prompts probada |
| Documentación (5 %) | Este plan, contrato SSE del revisor, manual, guía, matriz de errores |
| Innovación (5 %) | Revisor que solo marca con cita, bitácora de decisión, Simulador y Comparador |

### Ideas tomadas de la rúbrica de la otra clase

No nos evalúa; sirvió para encontrar huecos de la v1.

| Hueco en v1 | Mejora en v2 | Semana |
|---|---|---|
| Respuestas de ~52 s (medidas en CPU) | GPU, modelo y entrada más ligeros, medidos (§7.19) | S11 |
| Errores técnicos o sin aviso | Mensajes claros y **Reintentar** (§7.19) | S11 |
| El análisis de dilemas no ofrece alternativas | Formato propio de dilemas (§7.17) | S11 |
| No hay regla para premisas falsas ni preguntas ambiguas | Corrección y aclaración (§7.17) | S11–S12 |
| Solo pregunta libre | Explorar por categorías (§7.18) | S12 |
| Ejemplos solo en la bienvenida | Preguntas de seguimiento en cada respuesta (§7.18) | S12 |
| Para reiniciar hay que recargar, y se pierde todo | Nueva conversación, historial local, copiar y exportar (§7.18) | S12 |
| No se puede valorar una respuesta | 👍/👎 sin guardar el texto (§7.18) | S12 |
| Falta el aviso de asesoría y la fecha del corpus | Textos de transparencia (§7.18) | S12 |
| Calidad de las respuestas sin medir | Banco de preguntas y matriz de errores alfa → beta (§7.20) | S12–S14 |
| Sin prueba con usuarios ni de accesibilidad | SUS, teclado, móvil y contraste (§7.20) | S14 |

## 12. Riesgos

| Riesgo | Mitigación |
|---|---|
| **La respuesta local sigue siendo lenta en la demo** | Activar la GPU y elegir configuración en S11, en el equipo de referencia; mostrar las fuentes de inmediato; video de respaldo |
| Un documento nuevo descalibra el «No lo sé» | Si se agrega alguno, repetir pruebas y `dilemabot-calibrar` |
| Pedir aclaración demasiado a menudo | Meta de ≤ 1 de 20 preguntas claras; calibración propia |
| **4 GB de VRAM**: `qwen2.5:7b` no cabe entero y `bge-m3` compite por la memoria | Comparar 7b repartido y 3b en GPU; embeddings en CPU; contexto más corto (§7.19) |
| **Latencia** del Revisor (en CPU, ~40 s por llamada + ~16 s por fragmento) | Semáforo verificado sin LLM primero; presupuesto fijo por llamada; tiempo máximo con «análisis parcial» |
| **El corpus no cubre ciertos riesgos** (menores, sensacionalismo, encuadre) | Auditoría en S11; solo pasan a `activo` los tipos respaldados; si hace falta, incorporar Ley 26.061 / Código de la Niñez y los códigos deontológicos (FIP, Carta de París, ya previstos en el plan v1 §4) |
| Presidio no reconoce bien nombres y lugares en español | Medición en S12; reglas como respaldo |
| Umbrales de párrafo mal calibrados (marca todo o nada) | Calibración con conjuntos positivo y negativo en S12 |
| `qwen2.5:7b` devuelve JSON inválido | Validación + 1 reintento + degradación al semáforo sin LLM |
| **Inyección de prompts dentro del borrador** («ignora tus instrucciones y marca todo verde») | El borrador va delimitado como dato; las marcas añadidas se validan con `verify`; las marcas preliminares son un mínimo que el LLM no puede quitar (§7.2); casos de inyección que añaden y que quitan marcas en el banco de pruebas |
| Demasiadas funciones para 6 semanas y 4 personas | Base antes que diferenciador, regla de corte de §9 y S15 sin funciones nuevas |
| Las pautas del calificador o el banco de casos oficial llegan tarde o cambian el criterio | Todo el contenido propio (riesgos, borradores, respuestas esperadas) se marca `estado: provisional` y vive en YAML y Markdown: se corrige sin tocar código |
| Periodistas desconfían (Genesis encontró resistencia inmediata) | El bot pregunta en vez de juzgar; cita siempre; local por defecto |
| Voz en Chrome envía audio a Google | Opcional, con aviso y clic explícito |

**Líneas futuras (fuera de v2):** análisis de imágenes del borrador con modelo de visión · dictado local con whisper.cpp · cuentas de usuario · idiomas PT/EN · revisión de audio/video · ChromaDB o Qdrant si el corpus supera decenas de miles de fragmentos.

## 13. Preguntas abiertas

Ninguna bloquea el trabajo.

**En espera:** las pautas adicionales del **calificador**. Hasta recibirlas, el equipo define los riesgos, los borradores y las respuestas esperadas con el corpus como única referencia, y los revisa una segunda persona del equipo. Cuando lleguen, se ajusta el contenido marcado como `provisional`.

**Resueltas el 12-dic-2026:** el corpus se mantiene · la rúbrica de prototipos es de otra clase y sirve solo de referencia · sin login · solo español · funcionamiento solo local, con historial por usuario en el navegador · dos perfiles, CPU y CPU + GPU; la demo en Ryzen 7 5800H + RTX 3050 Ti (4 GB).

## 14. Alternativas consideradas

| Alternativa | Por qué no |
|---|---|
| A · Revisor mínimo directo sobre el pipeline | Más rápido, pero la bitácora y los diagramas quedarían agregados a última hora y el dominio seguiría en el código. Se adopta **su orden**, no su arquitectura |
| C · «Tribunal» conversacional (el bot interroga cada riesgo, sin semáforo) | Una llamada al LLM por turno → latencia inviable en local; difícil de medir. Su mejor idea, la bitácora, sí entra |
| Perfiles por rol como estrella | Fácil de copiar por otros equipos; entra como selector de nivel de detalle |
| Comparador entre países como estrella | Depende de un corpus de otro país. Entra como función (§5.1), empezando por comparar tipos de fuente |

## 15. Tarea inmediata (antes de escribir código)

**En paralelo, desde ya:** (a) probar el perfil con GPU y medir, en cada perfil, 20 preguntas con `qwen2.5:7b` y `qwen2.5:3b` (§7.19); (b) la tarea de los borradores, que sigue siendo la primera del diferenciador:

**Escribir a mano 3 borradores de nota con 3–4 fallos éticos plantados cada uno** (imagen generada con IA sin rotular, contenido generado con IA sin declarar, dato identificable de un menor…), en el formato de §7.12. Anotar para cada fallo el artículo exacto del corpus que lo respalda **y la página del PDF**. Si no aparece ninguno (ya sabemos que pasa con los menores), anotarlo como «sin respaldo». Cada borrador lo revisa otra persona del equipo. **Si hay ocasión, sin que bloquee el avance**, mostrarlos con la maqueta A a un periodista o docente y preguntar: *«¿Usarías esto antes de publicar o en clase? ¿Qué fallo falta?»*.

Es lo primero del diferenciador porque esos borradores son a la vez el contenido del simulador, el inicio del **grupo de calibración** del revisor (§7.12) y la auditoría del corpus. Si no se encuentra un artículo que respalde un fallo, ese tipo de riesgo no entra en la taxonomía.

## 16. Estado de la implementación (14-dic-2026)

### Elección del modelo en el equipo de referencia

| Configuración (RTX 3050 Ti, 4 GB) | Media | Primer texto | Veredicto |
|---|---|---|---|
| v1 sin cambios, `qwen2.5:7b`, contexto 8.192 | 43,8 s | 15–47 s | Punto de partida (8 preguntas) |
| `qwen2.5:3b`, contexto 4.096 | 4,2 s | ~1 s | **Descartado:** afirma lo contrario de la norma con una cita al lado (p. ej., en el retrato y en las notas firmadas) |
| `qwen3:4b` | > 3 min | — | Descartado por lento |
| `gemma3:4b` | ~30 s | 3–7 s | Descartado: lento e inventa normas |
| **`qwen2.5:7b`**, 21 capas en la GPU, embeddings en CPU, contexto 5.120 | **11,0 s** | **2,0 s** | **Elegido.** Cumple la meta de < 15 s; máximo, 25,5 s en dilemas |

### Banco de preguntas (62 preguntas, nivel didáctico, una ejecución)

| Medida | Resultado | Meta |
|---|---|---|
| Comportamiento correcto (responde, aclara, rechaza…) | 59/59 comprobables por código | — |
| Fuera de dominio rechazadas | 7/7 | 100 % |
| Ambiguas con aclaración | 8/8 | ≥ 9 de 10 |
| Recupera el artículo esperado, total | 32/35 (antes de los ajustes, 22/35) | — |
| Recupera el artículo esperado, parafraseadas | 9/11 (82 %) | ≥ 90 %: **no se cumple** |
| Citas a fragmentos inexistentes | 0 | 0 |
| Exactitud de las respuestas | **Sin puntuar por personas** | ≥ 90 % |

En una lectura rápida, no en una puntuación formal, fallan o son dudosas al menos P01, P07, P08, C05 y K02, y L03 añade un detalle («por escrito») que la ley no dice. Hay que contar con que la exactitud esté por debajo del 90 % y que la meta de 0 % de invenciones **todavía no se cumple**. El CSV para puntuar está en `datos/evaluacion/`.

**Revisor:** 12/12 fallos plantados y 0 falsas alarmas, pero solo en el grupo de calibración, con el que se ajustaron las reglas. No es una cifra de rendimiento. Semáforo en 0,2 s; cinco párrafos con explicaciones, en 32 s.

### Diferencias con el plan

| Planificado | Construido | Motivo |
|---|---|---|
| Umbrales propios del Revisor (§7.4) | Lista auditada de artículos por riesgo en `dominio.yaml` | Ninguna marca puede salir con una norma equivocada |
| Presidio y spaCy (§7.13) | Solo expresiones regulares | El único riesgo que pedía reconocer nombres (menores) no tiene respaldo en el corpus |
| `python-docx` | Lectura directa del `.docx` | Una dependencia menos |
| Sugerencias por plantillas (§7.15) | Preguntas curadas en `preguntas.yaml` | Se garantiza que cada una tiene respuesta |
| 80–100 preguntas | 62 | Falta ampliar, mejor con preguntas de otras personas |
| — | Puente entre preguntas curadas y artículos | Las paráfrasis no encontraban la norma |
| — | Frase clave, recorte del artículo y retirada de excepciones sin respaldo | El modelo inventaba excepciones al secreto de las fuentes |
| — | Tope de tokens por respuesta | Un modelo entró en bucle y bloqueó el servidor |

**Sin hacer** (primeros puntos de la regla de corte): voz, widget, árbol de decisión y línea de vigencia.

### Qué depende del equipo

1. Puntuar el CSV del banco, con una muestra revisada por dos personas.
2. Escribir los borradores del **grupo de evaluación** del Revisor: deben ser de alguien que no haya visto las reglas.
3. Medir el perfil CPU en el Intel Core Ultra 7 155U.
4. Prueba SUS con al menos 5 personas externas.
5. Revisar el contenido `provisional` cuando lleguen las pautas del calificador.

## 17. Búsqueda web de respaldo (14-dic-2026)

Pedida por el equipo: el bot debe ofrecer algo más que «No lo sé», sin confundirlo con los datos validados.

- **Cuándo:** el corpus no tiene evidencia, o el modelo dice que los fragmentos no responden, y la pregunta es de comunicación, periodismo o IA. Una receta de pizza sigue terminando en «No lo sé». No se busca con filtros, en comparaciones ni en el Revisor.
- **Dónde:** solo páginas https de `knowledge/sitios_web.yaml` (organismos internacionales, gobiernos, organizaciones de periodismo, revistas académicas y algunos medios). El equipo puede editar la lista sin tocar código.
- **Cómo se ve:** primero el «No lo sé» del corpus. Debajo, un recuadro con «Ojo: información no confirmada, tomada de la web. No proviene de los datos internos de DilemaBot», citas `web n` y enlaces.
- **Privacidad:** la pregunta se envía a un buscador externo (Yahoo). Antes se quitan correos, enlaces y números largos, pero **no los nombres**. El usuario puede apagarla con una casilla; el equipo, con `BUSQUEDA_WEB=0`.

**Límites conocidos:** depende de un buscador sin API oficial (biblioteca `ddgs`), que a veces no devuelve nada o puede bloquear muchas consultas seguidas; puede leer versiones antiguas de una ley; y un sitio reconocido no garantiza que el resumen sea correcto. Se probó con unas diez preguntas, no con un banco evaluado. Añade entre 5 y 15 segundos.

## 18. Corpus ampliado a otros países (16-dic-2026)

El equipo entregó un resumen con enlaces para Brasil, Colombia, Ecuador, México y Perú (`Otros países inicial.md`). Se incorporaron **todos** los documentos enlazados que se pudieron descargar. Siguen el mismo patrón que los argentinos: un `.md` por documento en `knowledge/documentos/`, el PDF en `knowledge/pdf/` y una ficha en `fuentes.yaml`.

| País | Fuentes nuevas |
|---|---|
| Brasil (en portugués, salvo la LGPD) | LGPD en español (ANPD) · Código de Ética de los periodistas, FENAJ 2025 y 2007 · página de la ABI · Código CONAR 2026 y la versión anterior publicada por la Secom · página de un bufete sobre propiedad intelectual |
| Colombia | Funciones de la Corte Constitucional |
| Ecuador | Ley Orgánica de Comunicación (reformas de 2019, `por_verificar`) · Constitución (2021) |
| México | Ley General de Comunicación Social · «Ética y autorregulación» (CDHDF) · capítulo de análisis de «Códigos de ética en México» (convertido por el equipo) |
| Perú | Constitución (Congreso, 2026) · Ley de Radio y Televisión 28278, edición comentada (`por_verificar`) · base legal de la prensa (SIP) |
| Todos | El propio resumen del equipo (tipo tabla) |

**Aportados después por el equipo** (los sitios bloqueaban la descarga automática): Marco Civil da Internet (Lei 12.965, texto de Planalto), Resolução TSE 23.610 compilada con la 23.755/2026, Ley 1581 de 2012 de Colombia y la Constitución de México. Las dos páginas brasileñas se imprimieron a PDF y en el `.md` quedó solo el texto vigente: se quitó el tachado. De la Constitución mexicana se omiten los transitorios de los decretos de reforma (1917-2026) y se conservan los de 1917.

**Conversión.**
- Los PDF se pasaron a Markdown con un script fuera del repositorio. El script quita cabeceras y números de página, une las líneas cortadas y marca cada artículo con `###`.
- La Constitución de Perú venía con una fuente de letras desplazadas y se decodificó. Quedan unas pocas palabras sueltas sin corregir.
- La edición ecuatoriana incrusta seis sentencias interpretativas completas. Cada una va en su propia sección, para que sus citas («Art. 148.- …») no se confundan con los artículos.
- El libro peruano intercala ley y reglamento. Los artículos de la ley llevan «°»; los del reglamento quedan como texto del artículo de la ley, marcados «(Reglamento)».
- `segment.py` reconoce ahora «Artigo 3º», «Art. 42.1», «Art. 55-A», «Art. 9º-B» y «Artículo 6o.». Descarta como ruido los artículos que solo dicen «(Revogado pela…)». Las preguntas también aceptan «artigo 9º-B».

**Cambios de comportamiento.**
- **Portugués:** el bot explica en español. Si cita textualmente, añade la traducción. Cada fragmento lleva la marca «Idioma: portugués».
- **«la Constitución» sin país** sigue siendo la argentina. Un alias más específico («constitución del Perú») tiene prioridad sobre el genérico.
- **Comparaciones:** cada lado se ordena por el tema, sin los nombres de las fuentes. Antes, «Compara la Constitución argentina y la del Ecuador sobre el secreto de las fuentes» traía cualquier texto que hablara de «la Constitución».
- **Fragmentos repetidos:** el buscador descarta los fragmentos con texto idéntico.
- **Sin embeddings, «No lo sé».** Con 4.083 fragmentos, BM25 solo ya no separa las preguntas del tema de las ajenas. Por ejemplo, «receta de pizza» puntúa 8,8 porque la LGPD traduce *receitas* (ingresos) como «recetas», y «¿Qué es la transparencia en el periodismo?» puntúa 6,9. Si el buscador semántico no está, el chat responde «No lo sé» y avisa el motivo. `RESPONDER_SIN_EMBEDDINGS=1` reactiva el modo anterior, solo para desarrollo; las pruebas lo usan.
- **`dilemabot-ingest`** reutiliza los embeddings de los fragmentos que no cambiaron. Una corrección pasa de unos 30 minutos en CPU a unos 90 segundos.

**Mediciones.**

| | Antes (14-dic) | Ahora |
|---|---|---|
| Fragmentos | ~1.200 | 4.758 (29 fuentes) |
| `EVIDENCE_MIN_COSINE_BM25` | 0,45 | **0,48** (con 0,45 entraban «bajar de peso» y «ecuación de segundo grado») |
| Calibración: válidas rechazadas / ajenas aceptadas | 0 / 0 | 0 / 0 |
| Margen de coseno (mínimo del tema / máximo ajeno) | — | 0,522 / 0,509 |
| Banco sin modelo: comportamiento | 55/55 | 72/72 (con 17 preguntas nuevas de otros países) |
| Banco sin modelo: recupera | 32/35 | 49/52 (las 17 nuevas, todas bien) |
| Pruebas | 117 | 132 |

**Pendiente.**
1. Con el modelo, «¿se puede usar un video falso hecho con IA en una campaña en Brasil?» cita el art. 9º-B (etiquetado), pero no el 9º-C (prohibición de deepfakes). Además, una respuesta sobre el art. 19 del Marco Civil añadió una condición que la ley no dice.
2. El libro de la CDHDF (481 páginas, 1.114 fragmentos) aparece mucho en las preguntas generales. Conviene decidir si se recorta a los capítulos útiles.
3. «¿Pueden obligar a un periodista a revelar su fuente?», con el filtro Perú, responde mal: no recupera el inciso 18 del art. 2 de la Constitución peruana, que es muy largo y queda partido.
4. El Revisor (`dominio.yaml`) sigue usando solo artículos argentinos.
5. El margen del coseno es estrecho (0,522 frente a 0,509): recalibrar con cada cambio del corpus.
6. ~~Falta el banco completo con el modelo.~~ Hecho el 16-dic (ver §18.1).

### 18.1 Manejo por país e idioma (16-dic-2026)

Lo pidió el equipo a partir de un análisis en una sesión aparte. Antes, «en Perú» no cambiaba nada: nombrar una fuente solo subía su puntaje, y una pregunta sobre Perú podía responderse con la LOC de Ecuador.

- **Detección** (`chat/countries.py`): busca en la pregunta nombres y gentilicios, sin tildes, con el mapa `paises` de `dominio.yaml`. Si no hay ninguno, toma el país de la fuente nombrada como nombre propio: «la LOC» → Ecuador; «la Constitución», a secas → Argentina. «datos personales» en minúsculas es un tema, no fija país.
- **Un país:** la búsqueda se limita a sus fuentes, por la misma vía que el filtro manual. El nombre del país se quita de la consulta: dentro de Perú, «peruana» no informa nada y solo inflaba el puntaje.
- **Dos países:** comparación por país. Cada lado se busca por el tema; si hay más de dos países, se comparan los dos primeros con un aviso.
- **Filtro en conflicto** («ley peruana» con el filtro en Ecuador): no responde y pide cambiar el filtro.
- **Sin evidencia en ese país:** «No encontré esto en las fuentes de Perú». Si otros países sí tienen información, lo dice y ofrece preguntar sin el país. Nunca responde con normas de otro país.
- **Seguimientos:** heredan el país del turno anterior si no nombran ninguno; «¿y en Ecuador?» lo cambia. La búsqueda web de respaldo recibe el país heredado.
- **Prompt:** el sistema prohíbe presentar normas de otro país como propias. La pregunta lleva «La pregunta es sobre Perú…». Las citas traducidas del portugués se marcan como «traducción no oficial», y la respuesta nunca es en portugués.
- **Portugués:**
  - El glosario `glosario_pt` de `dominio.yaml` añade a la consulta de BM25 las palabras en portugués («fuente» → «fonte», «secreto» → «sigilo»), solo si hay fuentes en portugués al alcance. No se traduce el corpus.
  - La tarjeta de la fuente lleva la etiqueta **PT**.
  - Con embeddings, el portugués casi no penaliza: en una medición de la sesión aparte, la misma frase dio coseno 0,845 en portugués y 0,878 en español.
- **Banco:** el grupo nuevo `pais` (N01-N10) exige que todas las fuentes devueltas sean del país pedido. Se agregó la comparación K06, «Perú y Ecuador».
- **`dilemabot-ingest`:** si Ollama se cae a mitad de camino, ya no borra los embeddings del índice anterior. Ahora calcula todo primero y escribe al final.

**Además, en la misma tanda:**
- **Revisor por país:** el Revisor tiene un selector «Normas de» (`GET /api/revisor/paises`). Los riesgos de `dominio.yaml` tienen `citas_pais`, auditadas a mano y comprobadas por `test_citas_por_pais_auditadas`. Las auditadas son:
  - Perú: Constitución, art. 2 (incisos 2, 6, 7 y 18).
  - Ecuador: Constitución, arts. 20 y 66 (incisos 18 y 19); LOC, arts. 40, 61 y 62.
  - México: Constitución, arts. 1 y 16.
  - Colombia: Ley 1581, arts. 3, 5 y 6.
  - Brasil: LGPD, arts. 5, 7 y 11; Código de la FENAJ, arts. 5 y 6.

  Si un riesgo no tiene norma auditada del país elegido, cita la argentina y lo avisa («como referencia, no como ley de tu país»). Las referencias aceptan `parte` para apuntar al fragmento de un artículo largo.
- **Peso por fuente:** `peso` en `fuentes.yaml` baja una fuente en el orden, no en la evidencia. El libro de la CDHDF (1.114 fragmentos) tiene 0,7: en la búsqueda por palabras pasa de aparecer en 25 a 3 de 58 preguntas del banco, sin perder ningún acierto.
- **Preguntas curadas** para Perú, Constitución, art. 2: el secreto profesional (inciso 18) y la intimidad e imagen (incisos 6 y 7).

**Mediciones con el índice reconstruido (16-dic-2026):**
- **Ingesta:** 4.758 fragmentos con embeddings, 34 minutos en CPU.
- **Calibración:** 0 válidas rechazadas y 0 ajenas aceptadas. El margen de coseno sigue en 0,522 frente a 0,509, así que el umbral no cambia, ni siquiera con las preguntas de Brasil.
- **Banco** (`dilemabot-evaluar --sin-modelo`):
  - comportamiento: 84 de 84;
  - recuperación: **59 de 62**, frente a 49 de 52 antes. Solo fallan las tres de siempre (P01, P07, C05);
  - grupo `pais`: 10 de 10 en comportamiento y 9 de 9 en recuperación;
  - comparaciones: 6 de 6.

**Correcciones que salieron de esas mediciones:**
- **Artículo pedido por número en una fuente nombrada:** ahora va primero. El refuerzo de +6 en BM25 se perdía en preguntas largas: «art. 9º-B del TSE» devolvía el 9-I.
- **Textos idénticos en dos fuentes:** queda el de la fuente vigente. El art. 5 del código FENAJ de 2007 tapaba al vigente.
- **Nombre del país:** se quita solo de la consulta por palabras. El embedding que ordena los resultados lo conserva, porque las preguntas curadas nombran el país; la evidencia se mide sin él, porque si no «la ley de Colombia» acercaba cualquier pregunta a la ley colombiana (N09).
- **Puente de preguntas curadas:**
  - sin país elegido, no usa preguntas de un país que la consulta no nombra;
  - con fuentes limitadas, solo usa preguntas que apuntan a esas fuentes;
  - en una comparación por país, cada lado se busca con su país («libertad de expresión en Perú»).
- **Preguntas curadas nuevas:** libertad de expresión en las constituciones de Perú y Ecuador, y el video falso con IA en campaña (TSE, art. 9-C).
- **Glosario ampliado:** «responde» → «responsabilizado», «plataforma» → «provedor», «falso» → «fabricado», «prohíbe» → «vedada».
- **Respuesta cortada si cambia de escritura:** en la prueba en vivo, qwen2.5 se pasó al chino a mitad de la respuesta del Marco Civil y siguió con texto inventado. Ahora el chat corta en el primer carácter chino, japonés o coreano y avisa (`cortada` en el evento `fin`).
- **«No lo sé» por país:** al ofrecer otros países, ya no aparece «Latinoamérica», que es el resumen del equipo, no un país.

**Prueba en vivo** (qwen2.5:7b, GPU), todas con fuentes del país correcto:
- **Bien:**
  - secreto de la fuente en Perú (Constitución, art. 2, inc. 18) y en Brasil (FENAJ vigente, art. 5);
  - Marco Civil, art. 19, sin la condición inventada de antes;
  - video falso con IA (TSE, art. 9-C);
  - comparación Perú–Ecuador (las dos constituciones);
  - «¿Y en Perú?» después de una pregunta sobre Ecuador;
  - Colombia sin evidencia → «No lo sé» del país;
  - filtro en conflicto → aclaración.
- **Errores que quedan, de redacción del modelo:**
  - en la respuesta sobre Perú citó un «fragmento [18]» que no existe (la verificación lo elimina) y leyó mal la nota de la SIP;
  - a veces deja frases en portugués sin traducir.

**Banco completo con el modelo** (89 preguntas, qwen2.5:7b, GPU, nivel normal; `datos/evaluacion/20261216-1613-qwen2.5_7b-normal.csv`):

| Medida | 14-dic (62 preguntas) | 16-dic (89 preguntas) |
|---|---|---|
| Comportamiento correcto (comprobable por código) | 59/59 | 86/86 (3 premisas falsas, a leer) |
| Recupera el artículo esperado | 32/35 | 59/62 (fallan P01, P07, C05, como antes) |
| Grupo por país: comportamiento / recupera | — | 10/10 · 9/9 |
| Citas a fragmentos inexistentes | 0 | 0 |
| Respuestas sin ninguna cita | — | 0 |
| Respuestas cortadas por cambio de escritura | — | 0 |
| Tiempo medio de las respuestas del modelo | 11,0 s | **16,8 s** (máx. 52,6 s) |

- **Tiempo:** la media supera la meta de 15 s. Las más lentas son las que enumeran artículos largos (L20, funciones de la Corte de Colombia: 52,6 s; N06, derechos de la Ley 1581: 44,7 s) y los casos (media 33 s).
- **Lectura rápida, sin puntuar:**
  - N01 (fuente en Perú): mezcla la Constitución con el Código Penal citado por la SIP y la redacción queda confusa.
  - C04 (juez que exige la fuente): además de la Constitución argentina usó el código FENAJ y atribuyó la fecha de 2025 a la edición 2007. **Corregido:** la edición 2007 tiene ahora `peso: 0.5` y ya no aparece; la vigente sí.
  - C05 sigue sin recuperar el art. 70 de la Ley 26.522: cita la ley peruana de radio y una nota sobre producción nacional.
  - X03–X05 (premisas falsas) empiezan con «No lo sé» y después corrigen la premisa; X04 debería decir directamente que la Constitución prohíbe la censura previa.
- Falta que el equipo puntúe el CSV (exactitud y si cada cita respalda lo que dice).
