# Prompt para Canva — Exposición de avance de EvidencIA

> 17-nov-2026 · Semana 6 de 16 · Pegar en Canva (Magic Design / «Crear presentación con IA»).
> Reemplazar `[Integrantes]` antes de generar. Si Canva recorta el texto, usar la versión corta del final.

---

## Versión completa

```
Crea una presentación profesional de 14 diapositivas, en español, para exponer el avance de un proyecto universitario: "EvidencIA" (solución al reto DilemaBot; en el nombre, las letras «IA» siempre en naranja #FF7A1A), un chatbot de inteligencia artificial que ayuda a analizar dilemas éticos sobre IA en comunicación y periodismo. Contexto: UTPL, Retos Semestre Ascendere 2026 (Computación × Comunicación), estamos en la semana 6 de 16.

ESTILO VISUAL: tema oscuro, académico y tecnológico. Fondo gris carbón (#111415), acento principal naranja (#FF7A1A) y acento secundario azul lavanda (#BBC3FF), texto claro (#E1E2E4). Tipografía sans serif moderna. Poco texto por diapositiva, frases cortas, íconos lineales, diagramas de flujo con flechas y tarjetas. Nada de párrafos largos.

DIAPOSITIVAS:

1. PORTADA — "EvidencIA: un chatbot que razona dilemas éticos con fuentes verificables". Subtítulo: "Avance del prototipo · Semana 6 de 16". UTPL · Retos Ascendere 2026. Equipo: [Integrantes]. Docentes: Luis Rodrigo Barba Guamán (director), Juan Pablo Arrobo Agila, Jorge Marcos Cordero Zambrano.

2. EL PROBLEMA — La IA generativa ya escribe, edita y decide en los medios, y cada decisión toca un principio profesional. Mostrar 7 principios como etiquetas: Veracidad, Transparencia, Autoría, Privacidad, Independencia, Pluralismo, Responsabilidad. Ejemplo de pregunta real: "¿Debo avisar a la audiencia si una nota se redactó con IA?"

3. EL RETO — "¿Cómo diseñar un chatbot que ayude a analizar dilemas éticos con información especializada y verificable?" Tres capacidades en tres tarjetas: A) Consultar conceptos y principios, B) Explorar casos relacionados, C) Analizar una situación dilemática con respuestas fundamentadas.

4. NUESTRA SOLUCIÓN: RAG — Explicar en simple: EvidencIA no responde "de memoria". Primero BUSCA en un corpus validado los fragmentos que respaldan la respuesta, y el modelo de lenguaje SOLO redacta a partir de ellos, citándolos [1], [2]. Si no encuentra evidencia, responde "No lo sé" sin inventar. Diagrama horizontal: Pregunta → Búsqueda en el corpus → ¿Hay evidencia? → Sí: respuesta con citas / No: "No lo sé".

5. CÓMO LO ALIMENTAMOS (base de conocimiento) — Corpus de 8 documentos del marco normativo y ético del periodismo argentino: Constitución Nacional, Ley 26.522 de Servicios de Comunicación Audiovisual, Ley 11.723 de Propiedad Intelectual, Ley 12.908 (Estatuto del Periodista), Ley 25.326 de Protección de Datos Personales, Guía de IA e Informe de IA 2026 de ADEPA, y una tabla que relaciona las normas. Proceso en 4 pasos con íconos: 1) Documento en PDF + versión en texto, 2) Registro de la fuente (país, enlace, vigencia, motivo de inclusión), 3) Segmentación por artículo → 1.172 fragmentos, 4) Cada fragmento se convierte en un vector numérico (embedding) que representa su significado. Mensaje clave: "Agregar una fuente nueva no requiere tocar código".

6. CÓMO REALIZA LA BÚSQUEDA — Búsqueda híbrida que combina dos métodos: (a) Búsqueda por palabras clave (BM25): encuentra coincidencias exactas como "artículo 43" o "Ley 11.723"; (b) Búsqueda por significado (vectores bge-m3): encuentra fragmentos relacionados aunque usen otras palabras. Ambos rankings se fusionan (RRF). Refuerzos: si el usuario nombra una ley o artículo, se prioriza. Se eligen los 4 mejores fragmentos, máximo 2 por documento, para mantener la variedad de fuentes. Diagrama: dos columnas que se unen en una sola lista.

7. CÓMO RESPONDE SIN INVENTAR (controles de calidad) — 4 controles en tarjetas: 1) Umbral de evidencia: si la coincidencia no es suficiente, responde "No lo sé" y sugiere temas, sin llamar al modelo; 2) Citas obligatorias: cada afirmación lleva [n] apuntando a un artículo concreto; 3) Verificación de citas: se eliminan las citas a fragmentos inexistentes y se avisa al usuario; 4) Advertencia de vigencia: si una ley fue modificada, el bot lo indica. Frase destacada: "Primero la fuente, después la respuesta. Sin fuente, EvidencIA dice «no lo sé»".

8. TECNOLOGÍA QUE USAMOS — Mostrar como grilla de logos/íconos por categoría: Backend: Python 3.12 + FastAPI; Respuesta en tiempo real: streaming (Server-Sent Events); Modelo de lenguaje local: Ollama en Docker con Qwen 2.5 (7B); Embeddings: bge-m3 (multilingüe); Modelo en la nube (opcional): Claude de Anthropic; Búsqueda vectorial: NumPy; Frontend: HTML, CSS y JavaScript sin frameworks; Pruebas: pytest.

9. ARQUITECTURA POR CAPAS — Diagrama de capas de arriba hacia abajo: Interfaz web (chat) → API (FastAPI) → Conversación (orquesta, controla evidencia y citas) → Recuperación (búsqueda híbrida) y Modelos (Ollama o Claude, intercambiables) → Base de conocimiento (corpus + índice). Mensaje: "Cambiar de modelo es cambiar una línea de configuración".

10. DECISIONES CLAVE — Tabla breve de 4 filas (decisión → por qué): Segmentar por artículo → cada cita apunta a un artículo concreto; Modelo local con Ollama → sin costo y nada sale del equipo; NumPy en lugar de una base vectorial → con ~1.200 fragmentos la búsqueda tarda menos de 1 ms; Privacidad → el servidor nunca guarda el texto de las preguntas, la conversación vive en el navegador.

11. AVANCE A LA SEMANA 6 — Checklist con ✅: API con respuestas en streaming; ingesta y segmentación del corpus; búsqueda híbrida; respuestas con citas; "No lo sé" con umbral calibrado; verificación de citas; advertencias de vigencia; chat web con fuentes y enlace al PDF original; proveedor de modelo intercambiable (Ollama / Claude); 36 pruebas automáticas. Con 🟡 en curso: memoria conversacional (últimos 6 turnos). Incluir una línea de tiempo de 16 semanas con 3 etapas (Analizar S1–4, Construir S5–11, Evaluar S12–16) y un marcador "Estamos aquí" en la semana 6; varias tareas de S9 y S10 ya se adelantaron.

12. RESULTADOS MEDIDOS — 3 o 4 cifras grandes: "8 documentos → 1.172 fragmentos"; "0 rechazos indebidos y 0 respuestas fuera de tema aceptadas" en la calibración (15 preguntas del dominio y 10 ajenas); "36 pruebas automáticas"; "~40 s al primer token con el modelo local en CPU" (desafío a resolver).

13. DESAFÍOS Y PRÓXIMOS PASOS — Desafíos: reducir la latencia del modelo local; ampliar la evaluación. Próximos pasos: clasificador de intención (concepto / caso / dilema); banco de casos y fichas de principios éticos; banco de 80–100 preguntas de prueba; panel lateral de evidencia; landing "Cómo funciona"; evaluación comparativa y demo final.

14. CIERRE / DEMO — Mostrar un ejemplo de conversación en formato chat: Usuario: "¿Debo avisar a la audiencia si una nota se redactó con IA?" — EvidencIA: "Es un dilema de transparencia y autoría. Según la Guía de IA de ADEPA [1]… y la Ley 11.723 [2]…" con las fuentes citadas debajo. Frase final: "Ética de la comunicación explicada con fuentes verificables, no con respuestas inventadas." ¡Gracias! ¿Preguntas?
```

---

## Versión corta (si Canva limita el largo del prompt)

```
Presentación de 14 diapositivas en español, tema oscuro (fondo #111415, acento naranja #FF7A1A, secundario azul #BBC3FF), estilo académico-tecnológico, poco texto e íconos. Proyecto: "EvidencIA" (con «IA» en naranja; solución al reto DilemaBot), chatbot RAG que analiza dilemas éticos de IA en periodismo (UTPL, Retos Ascendere 2026, avance semana 6 de 16). Diapositivas: 1) Portada; 2) Problema: la IA generativa ya decide en los medios; principios Veracidad, Transparencia, Autoría, Privacidad, Independencia, Pluralismo, Responsabilidad; 3) Reto y 3 capacidades: consultar conceptos, explorar casos, analizar dilemas; 4) Solución RAG: busca en un corpus validado y el modelo solo redacta con esos fragmentos citándolos; si no hay evidencia dice "No lo sé"; 5) Base de conocimiento: 8 documentos (Constitución argentina, leyes 26.522, 11.723, 12.908, 25.326, guía e informe de IA de ADEPA) segmentados por artículo en 1.172 fragmentos con embeddings; 6) Búsqueda híbrida: palabras clave (BM25) + significado (vectores bge-m3) fusionados, 4 mejores fragmentos, máx. 2 por fuente; 7) Controles: umbral de evidencia, citas obligatorias, verificación de citas, aviso de vigencia; 8) Tecnología: Python, FastAPI, streaming SSE, Ollama + Qwen 2.5 7B, bge-m3, Claude opcional, NumPy, HTML/CSS/JS, pytest; 9) Arquitectura por capas; 10) Decisiones y privacidad; 11) Avance con checklist y línea de tiempo de 16 semanas; 12) Resultados: 0 errores en la calibración del "No lo sé", 36 pruebas, latencia ~40 s en CPU; 13) Próximos pasos; 14) Demo y cierre: "fuentes verificables, no respuestas inventadas".
```
