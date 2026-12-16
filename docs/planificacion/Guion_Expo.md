# Guion — Exposición de avance de EvidencIA

> 17-nov-2026 · Acompaña a [Prompt_Canva_Expo.md](Prompt_Canva_Expo.md) (14 diapositivas)
> Duración estimada: **6 min** (~880 palabras a ritmo pausado). Repartido en 3 bloques para 3 expositores; si son más o menos, mover los cortes.

| Bloque | Diapositivas | Tema | Tiempo |
|---|---|---|---|
| Expositor 1 | 1–4 | Problema, reto y solución | ~1:45 |
| Expositor 2 | 5–9 | Cómo funciona por dentro | ~2:30 |
| Expositor 3 | 10–14 | Avance, resultados y cierre | ~1:45 |

---

## Expositor 1 — El problema y la solución

### 1 · Portada (0:20)

Buenos días. Somos [Integrantes] y les presentamos **EvidencIA**, nuestra respuesta al reto DilemaBot: un chatbot que ayuda a analizar dilemas éticos sobre inteligencia artificial en la comunicación y el periodismo. Es nuestro proyecto del Reto Ascendere 2026 y hoy mostramos el avance a la semana 6 de 16.

### 2 · El problema (0:30)

Hoy la IA generativa ya escribe notas, edita imágenes y sugiere titulares en los medios. Cada una de esas decisiones técnicas toca un principio profesional: veracidad, transparencia, autoría, privacidad, independencia, pluralismo y responsabilidad.

Por ejemplo, un periodista se pregunta: *«¿Debo avisar a la audiencia si una nota se redactó con IA?»*. Es una pregunta real y no tiene una respuesta obvia.

### 3 · El reto (0:25)

El reto que nos plantearon fue este: **¿cómo diseñar un chatbot que ayude a analizar estos dilemas con información especializada y verificable?**

El bot tiene que hacer tres cosas: explicar conceptos y principios, encontrar casos relacionados y analizar una situación concreta con respuestas fundamentadas.

### 4 · Nuestra solución: RAG (0:30)

El problema de un chatbot común es que responde «de memoria» y a veces inventa. Por eso usamos una técnica llamada **RAG**, generación aumentada por recuperación.

Funciona así: cuando el usuario pregunta, el bot **primero busca** en un corpus de documentos validados. Si encuentra evidencia, el modelo de lenguaje redacta la respuesta **solo con esos fragmentos** y cita cada uno con un número. Si no encuentra evidencia, responde «No lo sé» en lugar de inventar.

Mi compañero les explica cómo funciona por dentro.

---

## Expositor 2 — Cómo funciona

### 5 · Cómo lo alimentamos (0:35)

Todo empieza con la base de conocimiento. Hoy tenemos **8 documentos** del marco normativo y ético del periodismo argentino: la Constitución, cuatro leyes (servicios audiovisuales, propiedad intelectual, estatuto del periodista y protección de datos personales) y dos documentos de ADEPA sobre inteligencia artificial.

Cada documento pasa por cuatro pasos: lo guardamos en PDF y en texto, lo registramos con su país, su enlace y si sigue vigente, lo dividimos **artículo por artículo** y cada fragmento se convierte en un vector numérico que representa su significado. Así obtuvimos **1.172 fragmentos**.

Lo importante es que agregar una fuente nueva no requiere tocar código: se agrega el documento, se registra y se vuelve a generar el índice.

### 6 · Cómo busca (0:40)

La búsqueda es **híbrida**, es decir, combina dos métodos.

El primero busca por **palabras clave**. Es bueno para encontrar cosas exactas, como «artículo 43» o «Ley 11.723».

El segundo busca por **significado**. Si alguien pregunta por «proteger a un informante», encuentra el artículo sobre el secreto de las fuentes aunque no use las mismas palabras.

Los dos resultados se fusionan en una sola lista. Si el usuario nombra una ley o un artículo, ese documento se prioriza. Al final elegimos los **4 mejores fragmentos**, con un máximo de 2 por documento, para que una sola ley no acapare la respuesta.

### 7 · Cómo evita inventar (0:35)

Tenemos cuatro controles de calidad.

Primero, un **umbral de evidencia**: si la coincidencia no es suficiente, el bot dice «No lo sé» y ni siquiera consulta al modelo.

Segundo, **citas obligatorias**: cada afirmación lleva un número que apunta a un artículo concreto, y el usuario puede abrir el PDF original.

Tercero, **verificación de citas**: si el modelo cita un fragmento que no existe, la cita se elimina y se avisa.

Y cuarto, **aviso de vigencia**: si una ley fue modificada, el bot lo advierte.

Como dice nuestro lema: primero la fuente, después la respuesta. Y si no hay fuente, EvidencIA sabe decir «no lo sé».

### 8 · Tecnología (0:25)

El backend está hecho en **Python con FastAPI** y la respuesta llega en *streaming*, palabra por palabra. El modelo de lenguaje corre de forma local con **Ollama y Qwen 2.5**, y para la búsqueda por significado usamos **bge-m3**, que funciona bien en español. Como opción en la nube podemos usar **Claude**, de Anthropic. La interfaz está hecha en HTML, CSS y JavaScript, sin frameworks.

### 9 · Arquitectura (0:15)

El sistema está organizado en capas: interfaz, API, conversación, búsqueda, modelos y conocimiento. Cada capa solo conoce a la de abajo, así que cambiar de modelo es cambiar una línea de configuración.

---

## Expositor 3 — Avance y cierre

### 10 · Decisiones clave (0:20)

Destaco dos decisiones. Dividimos los documentos **por artículo** para que cada cita sea precisa. Además, cuidamos la **privacidad**: el servidor nunca guarda el texto de las preguntas y la conversación vive solo en el navegador del usuario.

### 11 · Avance (0:25)

Estamos en la semana 6 y el núcleo del sistema ya funciona: la búsqueda híbrida, las respuestas con citas, el «No lo sé», la verificación de citas, los avisos de vigencia y el chat web. Incluso adelantamos tareas que el plan tenía para las semanas 9 y 10. La memoria de la conversación está en curso.

### 12 · Resultados (0:25)

Algunas cifras. Calibramos el «No lo sé» con 15 preguntas del tema y 10 ajenas, y obtuvimos **cero errores**: no rechazó ninguna pregunta válida ni aceptó ninguna fuera de tema. Además, el sistema tiene **36 pruebas automáticas**.

Un dato que no escondemos: con el modelo local en un computador sin tarjeta gráfica, la primera palabra tarda unos **40 segundos**. Es nuestro principal desafío.

### 13 · Próximos pasos (0:20)

Lo que viene: reducir esa latencia, clasificar automáticamente si la pregunta es sobre un concepto, un caso o un dilema, sumar un banco de casos y fichas de principios, y evaluar el bot con un banco de 80 a 100 preguntas antes de la demo final.

### 14 · Demo y cierre (0:15 + demo)

*(Si hay demo en vivo, hacer aquí la pregunta de la diapositiva 2 y señalar las citas y el enlace al PDF.)*

Queremos que EvidencIA sea un recurso para estudiantes, periodistas y docentes de América Latina, con ética de la comunicación explicada **con fuentes verificables, no con respuestas inventadas**.

Muchas gracias. ¿Preguntas?

---

## Preguntas probables del jurado

| Pregunta | Respuesta corta |
|---|---|
| ¿Por qué solo leyes argentinas? | Es el corpus inicial que entregó el equipo docente. El registro de fuentes ya tiene un campo de país, así que se pueden sumar otros países sin cambiar el código. |
| ¿Qué pasa si el modelo inventa igual? | Solo recibe 4 fragmentos y debe citarlos. Las citas inexistentes se eliminan y, si una respuesta no tiene citas, se muestra una advertencia. |
| ¿Por qué no usan ChatGPT o Claude directamente? | Porque responderían de memoria, sin fuentes trazables. Claude está integrado como opción, pero siempre redacta a partir de nuestro corpus. |
| ¿Cómo eligieron el umbral del «No lo sé»? | Con una herramienta de calibración propia que mide los puntajes de preguntas del tema y ajenas. Falta ampliar el conjunto de preguntas en la semana 12. |
| ¿Por qué no usan una base de datos vectorial? | Con ~1.200 fragmentos, NumPy busca en menos de 1 ms. Si el corpus crece, se puede migrar sin cambiar el resto del sistema. |
