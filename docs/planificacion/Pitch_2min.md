# Pitch de 2 minutos — EvidencIA

> 23-nov-2026 · Versión breve para jurado. La versión larga de la exposición está en [Guion_Expo.md](Guion_Expo.md) y [Prompt_Canva_Expo.md](Prompt_Canva_Expo.md).
> 6 diapositivas · ~280 palabras · ritmo formal y pausado (~140 palabras por minuto).
> Reemplazar `[Equipo]` antes de generar y de exponer.
> Nombre del producto: **EvidencIA** (solución al reto DilemaBot). En pantalla, resaltar siempre «IA» en naranja.

---

## 1. Prompt para Canva

Pegar en Canva (Magic Design / «Crear presentación con IA»).

```
Crea una presentación de pitch de 6 diapositivas, en español, para exponer en máximo 2 minutos ante un jurado. Proyecto: "EvidencIA" (solución al reto DilemaBot), un chatbot de inteligencia artificial que analiza dilemas éticos sobre IA en comunicación y periodismo, y que responde siempre con fuentes verificables. Contexto: UTPL, Retos Semestre Ascendere 2026 (Computación × Comunicación).

ESTILO: pitch profesional, tema oscuro y tecnológico. Fondo gris carbón (#111415), acento naranja (#FF7A1A), acento secundario azul lavanda (#BBC3FF), texto claro (#E1E2E4). Tipografía sans serif moderna y grande. UNA sola idea por diapositiva, máximo 15 palabras visibles por diapositiva (sin contar cifras). Cifras grandes y protagonistas, íconos lineales, mucho espacio vacío. Nada de párrafos ni viñetas largas.

DIAPOSITIVAS:

1. PORTADA — Título grande: "EvidencIA", con las letras «IA» en naranja (#FF7A1A) y el resto en texto claro. Frase: "Ética de la comunicación con fuentes verificables, no con respuestas inventadas." Pie: UTPL · Retos Ascendere 2026 · Equipo: [Equipo]. Ícono de un robot o burbuja de chat con un sello de verificación.

2. EL PROBLEMA — Titular: "La IA ya decide en los medios. ¿Con qué respaldo?" Siete etiquetas pequeñas: Veracidad, Transparencia, Autoría, Privacidad, Independencia, Pluralismo, Responsabilidad. Una burbuja de chat con la pregunta: "¿Debo avisar a la audiencia si una nota se redactó con IA?"

3. NUESTRA SOLUCIÓN — Titular: "Primero busca, después responde". Diagrama horizontal de 3 pasos con íconos: 1) Busca en un corpus jurídico y ético validado → 2) Redacta solo con esa evidencia → 3) Cita el artículo exacto. Debajo, una rama alternativa en naranja: "Sin evidencia → «No lo sé»".

4. QUÉ NOS DESTACA — Titular: "Cuatro garantías". Cuatro tarjetas con ícono y una línea cada una: Trazabilidad (cada afirmación remite a un artículo y su PDF original); Control (se eliminan citas inexistentes y se avisa si una ley cambió); Privacidad (no guardamos las preguntas); Independencia (modelo local sin costo o en la nube, intercambiable).

5. PROTOTIPO FUNCIONAL — Titular: "Ya funciona". Cuatro cifras grandes: "8 normas" · "1.172 fragmentos indexados" · "0 errores en la calibración del «No lo sé»" · "36 pruebas automáticas". A un lado, un espacio para una captura de pantalla del chat mostrando una respuesta con citas [1] [2].

6. QUÉ OFRECEMOS — Titular: "Del aula a América Latina". Tres íconos con etiqueta: Estudiantes · Periodistas · Docentes. Línea: "Escalable a la normativa de otros países sin modificar el código." Cierre grande: "EvidencIA. Primero la fuente, después la respuesta." y "Gracias".
```

### Versión corta (si Canva limita el largo)

```
Pitch de 6 diapositivas en español para 2 minutos ante jurado. Tema oscuro (fondo #111415, acento naranja #FF7A1A, secundario azul #BBC3FF), una idea por diapositiva, cifras grandes, íconos lineales, máximo 15 palabras por diapositiva. Proyecto "EvidencIA" (con «IA» resaltado en naranja; solución al reto DilemaBot): chatbot de IA que analiza dilemas éticos en periodismo con fuentes verificables (UTPL, Retos Ascendere 2026). 1) Portada: "Ética de la comunicación con fuentes verificables, no con respuestas inventadas"; 2) Problema: "La IA ya decide en los medios. ¿Con qué respaldo?" + 7 principios (Veracidad, Transparencia, Autoría, Privacidad, Independencia, Pluralismo, Responsabilidad); 3) Solución en 3 pasos: busca en corpus validado → redacta solo con evidencia → cita el artículo exacto; sin evidencia dice "No lo sé"; 4) Cuatro garantías: trazabilidad, control de citas y vigencia, privacidad, independencia del modelo; 5) "Ya funciona": 8 normas, 1.172 fragmentos, 0 errores en calibración, 36 pruebas + captura del chat; 6) Qué ofrecemos: estudiantes, periodistas y docentes de América Latina, escalable a otros países sin tocar código. "Gracias".
```

**Consejo:** en la diapositiva 5 usar una captura real del chat con una respuesta citada (por ejemplo [docs/diseno/screen.png](../diseno/screen.png) o una nueva). En 2 minutos no conviene una demo en vivo: la latencia del modelo local en CPU (~40 s) consumiría un tercio del tiempo.

---

## 2. Guion (2:00)

Pensado para **un solo expositor**. Si exponen dos, cortar después de la diapositiva 3 (~1:00 cada uno).

| # | Diapositiva | Tiempo | Acumulado |
|---|---|---|---|
| 1 | Portada | 0:15 | 0:15 |
| 2 | El problema | 0:20 | 0:35 |
| 3 | Nuestra solución | 0:25 | 1:00 |
| 4 | Qué nos destaca | 0:25 | 1:25 |
| 5 | Prototipo funcional | 0:20 | 1:45 |
| 6 | Qué ofrecemos y cierre | 0:15 | 2:00 |

### 1 · Portada (0:15)

Buenos días, distinguidos miembros del jurado. Somos [Equipo] y, como respuesta al reto DilemaBot, les presentamos **EvidencIA**: un asistente de inteligencia artificial que analiza dilemas éticos en la comunicación y el periodismo, y que responde siempre con fuentes verificables.

### 2 · El problema (0:20)

Hoy la inteligencia artificial ya redacta notas, edita imágenes y sugiere titulares. Cada una de esas decisiones pone en juego principios como la veracidad, la transparencia o la autoría. Sin embargo, cuando un periodista consulta a un chatbot convencional, recibe respuestas sin respaldo y, en ocasiones, inventadas.

### 3 · Nuestra solución (0:25)

EvidencIA resuelve este problema con una arquitectura de recuperación aumentada. Ante cada pregunta, **primero busca** en un corpus jurídico y ético validado; después, el modelo redacta la respuesta **únicamente con esa evidencia** y cita el artículo exacto, con enlace al documento original. Si no encuentra respaldo, responde con honestidad: «No lo sé».

### 4 · Qué nos destaca (0:25)

Nos diferencian cuatro garantías. **Trazabilidad**: cada afirmación remite a un artículo concreto. **Control**: el sistema elimina cualquier cita inexistente y advierte cuando una ley ha sido modificada. **Privacidad**: no almacenamos las preguntas de los usuarios. E **independencia**: el modelo puede ejecutarse de forma local, sin costo, o en la nube, con un solo cambio de configuración.

### 5 · Prototipo funcional (0:20)

El prototipo ya está en funcionamiento: **ocho normas** indexadas en **más de mil cien fragmentos**, búsqueda híbrida por palabras clave y por significado, y **treinta y seis pruebas automáticas**. En la calibración, el sistema no rechazó ninguna pregunta válida ni aceptó ninguna ajena al tema.

### 6 · Qué ofrecemos y cierre (0:15)

Ofrecemos una herramienta de consulta para estudiantes, docentes y periodistas, preparada para incorporar la normativa de otros países de América Latina sin modificar el código.

EvidencIA: primero la fuente, después la respuesta. Ética de la comunicación con fuentes verificables, no con respuestas inventadas. Muchas gracias.

---

## 3. Recomendaciones para exponer

- **Ensayar con cronómetro** al menos tres veces. Si se pasa de 2:00, recortar primero la lista de principios (diapositiva 2) y la mención a la búsqueda híbrida (diapositiva 5).
- **Pausa breve** antes de «No lo sé» y antes de la frase final: son las dos ideas que el jurado debe recordar.
- **No leer las diapositivas**: tienen solo palabras clave; el guion aporta el contenido.
- Si el jurado pregunta, usar las respuestas preparadas en [Guion_Expo.md](Guion_Expo.md#preguntas-probables-del-jurado).
