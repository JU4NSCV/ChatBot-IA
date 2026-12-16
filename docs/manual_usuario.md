# Manual de uso — DilemaBot v2

DilemaBot ayuda a analizar dilemas éticos de la comunicación y la IA con normas y guías citadas. **Señala y cita; la decisión es tuya.** Es un sistema automático: puede equivocarse y no sustituye la asesoría jurídica ni profesional.

Se abre en <http://localhost:8000>. Arriba están sus cuatro secciones.

## Chat

1. Escribe tu pregunta y pulsa **Enviar**. `Mayús + Intro` añade una línea.
2. Cada afirmación lleva un número, como [1]. Púlsalo para ver el fragmento citado y abrir el PDF en su página.
3. Debajo encontrarás preguntas para seguir y los botones **Copiar**, **Útil** y **No útil**.

| Quiero… | Uso |
|---|---|
| Concretar una idea general | **Mejorar mi pregunta**: propone preguntas que el corpus sí responde. Puedes editarlas antes de enviar |
| Respuestas más cortas o más técnicas | **Detalle**: Breve, Didáctico o Profesional. Breve es también el más rápido |
| Buscar por principio, país o tipo de medio | **Explorar temas**. Mientras haya un filtro activo, se ve sobre el cuadro de texto, con **Quitar filtro** |
| Ver qué dicen dos normas de lo mismo | **Comparar fuentes** |
| Preguntar por un país | Nómbralo en la pregunta («¿… en Perú?», «la ley ecuatoriana…»). Se responde solo con normas de ese país. Con dos países («Compara Perú y Ecuador…») sale una comparación. En un seguimiento («¿y eso por qué?») se mantiene el país anterior; «¿y en Ecuador?» lo cambia |
| Recuperar o guardar una conversación | **Historial** y **Exportar** (archivo Markdown) |

Si responde «No lo sé», el corpus no tiene evidencia suficiente. Te mostrará temas cercanos y sitios oficiales donde consultar. Si preguntaste por un país, te dirá si hay información en otros países, pero no te responderá con sus normas.

Las fuentes de Brasil están en portugués y llevan la etiqueta **PT**. El bot las explica en español; cuando traduce una cita, la traducción no es oficial.

Si la pregunta es de comunicación, periodismo o IA, también buscará en una lista de sitios confiables de internet. Esa parte sale en un **recuadro naranja** con el aviso «Ojo: información no confirmada, tomada de la web»: abre las páginas antes de usarla, porque pueden estar desactualizadas o mal resumidas.

Para buscar, tu pregunta se envía a Yahoo. Si contiene nombres u otros datos personales, desmarca **Buscar en la web si no lo sé**.

## Revisor

1. Pega tu borrador o sube un `.txt`, `.docx` o `.pdf` (máximo 15 párrafos o 2.500 palabras). Separa los párrafos con una línea en blanco.
2. Los párrafos señalados aparecen al instante. Las explicaciones llegan después.
3. Responde a cada observación con **Corregido** o **Justificar**.
4. **Descargar bitácora (PDF)** abre la impresión del navegador: elige «Guardar como PDF». El texto de tu nota solo se incluye si marcas la casilla.

| Estado | Significa |
|---|---|
| Riesgo alto | Hay una señal clara y una norma que la respalda |
| Revisar | Conviene comprobarlo antes de publicar |
| Sin respaldo en el corpus | El tema es delicado, pero ninguna fuente del corpus lo trata |
| Sin observaciones | No se activó ninguna señal. **No garantiza que el texto esté libre de problemas** |

## Simulador

Elige un caso, marca los párrafos con un problema, di cuál es y por qué, y pulsa **Corregir**. Algunos casos no tienen ninguno. Puedes descargar tu bitácora. Los casos son provisionales.

## Tus datos

- Las conversaciones y bitácoras se guardan **solo en el navegador**. Si compartes el equipo, usa **Historial → Borrar mi historial**.
- El servidor registra medidas (longitud, tiempos), nunca el texto de preguntas ni borradores.
- Con Ollama nada sale del equipo. Si se configura Claude, el chat envía la pregunta y los fragmentos a Anthropic; los borradores del Revisor se quedan siempre en el equipo.

## Problemas frecuentes

| Veo… | Hago… |
|---|---|
| «Modelo no disponible» | Comprobar que Docker está abierto y ejecutar `docker compose up -d` |
| «Índice no generado» | Ejecutar `dilemabot-ingest` y reiniciar el servidor |
| La primera respuesta tarda mucho | El modelo se está cargando. Las siguientes empiezan antes |
| «La conexión se cortó» | Pulsar **Reintentar** |
