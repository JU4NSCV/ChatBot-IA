// Modo Revisor: semáforo por párrafo, observaciones con cita, mapa del dilema y bitácora.
// El servidor envía primero el semáforo (sin modelo) y después la explicación de cada marca.
import { $, button, download, el, escapeHtml, notice, pdfLink, postJSON, printReport, readEvents, request, store, today } from "./comun.js";

export const STATE = {
  alto: { icon: "!", text: "Riesgo alto" },
  revisar: { icon: "▲", text: "Revisar" },
  sin_respaldo: { icon: "?", text: "Sin respaldo en el corpus" },
  sin_observaciones: { icon: "✓", text: "Sin observaciones" },
};
const ORDER = ["alto", "revisar", "sin_respaldo", "sin_observaciones"];
const EXAMPLE = `El lunes por la noche, un incendio destruyó un depósito en la zona sur de la ciudad. No hubo víctimas.

La fotografía que abre esta nota fue creada con un generador de imágenes a partir de los testimonios.

Según un documento al que accedió este medio, el dueño fue diagnosticado con una enfermedad crónica.

Uno de los testigos pidió no ser nombrado; es el sereno del turno noche del depósito vecino.

El municipio informó que revisará las habilitaciones de la zona.`;

let state = null; // { parrafos, observaciones: Map, fuentes, decisiones: Map }
let running = 0; // identifica la revisión en curso: una anterior no debe pintar sobre la nueva

// ---------- Párrafos ----------

export function stateBadge(name) {
  return `<span class="state state-${name}"><span class="state-icon" aria-hidden="true">${STATE[name].icon}</span>${STATE[name].text}</span>`;
}

function highlighted(text, spans) {
  let html = "";
  let last = 0;
  for (const [start, end] of spans) {
    if (start < last) continue;
    html += `${escapeHtml(text.slice(last, start))}<mark>${escapeHtml(text.slice(start, end))}</mark>`;
    last = end;
  }
  return html + escapeHtml(text.slice(last));
}

function paragraphState(n) {
  const own = [...state.observaciones.values()].filter((o) => o.parrafo === n).map((o) => o.estado);
  return ORDER.find((s) => own.includes(s)) || "sin_observaciones";
}

function renderParagraphs() {
  $("parrafos").innerHTML = state.parrafos.map((p) => {
    const spans = [...state.observaciones.values()].filter((o) => o.parrafo === p.n).flatMap((o) => o.tramos).sort((a, b) => a[0] - b[0]);
    const name = paragraphState(p.n);
    return `<li id="parrafo-${p.n}" class="para para-${name}"><span class="para-n">${p.n}</span>${stateBadge(name)}<p>${highlighted(p.texto, spans)}</p></li>`;
  }).join("");
}

// ---------- Observaciones ----------

function citationLinks(obs) {
  return obs.citas.map((n) => state.fuentes.find((s) => s.n === n)).filter(Boolean)
    .map((s) => `<li>${pdfLink(s, `${s.cita}${s.pagina ? ` · pág. ${s.pagina}` : ""} ↗`)}</li>`).join("");
}

function renderObservation(obs) {
  const li = el("li", `obs obs-${obs.estado}`);
  li.id = `obs-${obs.id}`;
  const decision = state.decisiones.get(obs.id);
  li.innerHTML = `
    <div class="obs-head"><strong>${escapeHtml(obs.nombre)}</strong><span class="tag">${escapeHtml(obs.principio)}</span></div>
    <div class="obs-meta">${stateBadge(obs.estado)} <a href="#parrafo-${obs.parrafo}" data-parrafo="${obs.parrafo}">Párrafo ${obs.parrafo}</a></div>
    ${obs.citas.length ? `<ul class="obs-cites">${citationLinks(obs)}</ul>` : "<p class='hint'>El corpus no cubre este tema, así que no lo marco como un problema.</p>"}
    ${obs.explicacion ? `<p>${escapeHtml(obs.explicacion)}</p>` : ""}
    <p class="obs-q">${escapeHtml(obs.pregunta)}</p>`;
  const actions = el("div", "row");
  if (decision) {
    const text = decision.accion === "corregido" ? "Corregido" : `Justificado: ${decision.motivo}`;
    actions.append(el("span", "decision", escapeHtml(text)), button("Cambiar", "btn-link", () => decide(obs.id, null)));
  } else {
    actions.append(button("Corregido", "btn-ghost", () => decide(obs.id, { accion: "corregido" })));
    actions.append(button("Justificar", "btn-ghost", () => askReason(obs.id, actions)));
  }
  li.append(actions);
  return li;
}

function askReason(id, actions) {
  const form = el("form", "reason", `<label for="motivo-${id}">¿Por qué lo mantienes?</label><input id="motivo-${id}" maxlength="300" required><button class="btn-ghost">Guardar</button>`);
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const motivo = form.querySelector("input").value.trim();
    if (motivo) decide(id, { accion: "justificado", motivo });
  });
  actions.replaceWith(form);
  form.querySelector("input").focus();
}

function decide(id, decision) {
  if (decision) state.decisiones.set(id, decision);
  else state.decisiones.delete(id);
  const node = renderObservation(state.observaciones.get(id));
  $(`obs-${id}`).replaceWith(node);
  node.querySelector("button").focus();
}

function renderObservations() {
  // Un motivo a medio escribir no se pierde cuando llega una explicación nueva.
  const list = $("observaciones");
  const items = [...state.observaciones.values()].sort((a, b) => ORDER.indexOf(a.estado) - ORDER.indexOf(b.estado) || a.parrafo - b.parrafo);
  const editing = new Map([...list.querySelectorAll(".obs")].filter((n) => n.querySelector("form")).map((n) => [n.id, n]));
  const focused = document.activeElement;
  list.replaceChildren(...items.map((o) => editing.get(`obs-${o.id}`) || renderObservation(o)));
  if (list.contains(focused)) focused.focus();
  if (!items.length) list.innerHTML = "<li class='hint'>No se activó ninguna señal. Eso no garantiza que el texto esté libre de problemas: revísalo con criterio editorial.</li>";
  const marks = items.filter((o) => o.citas.length).length;
  $("cuenta-obs").textContent = marks ? `${marks}` : "";
}

function summary() {
  const count = (name) => state.parrafos.filter((p) => paragraphState(p.n) === name).length;
  return ORDER.filter((s) => count(s)).map((s) => `${count(s)} ${s === "revisar" ? "por revisar" : STATE[s].text.toLowerCase()}`).join(" · ");
}

// ---------- Mapa del dilema (Mermaid, con datos ya verificados) ----------

function mapSource() {
  const marks = [...state.observaciones.values()].filter((o) => o.citas.length);
  if (!marks.length) return null;
  const ids = new Map();
  const lines = ["flowchart LR"];
  const label = (text) => `"${String(text).replace(/["<>#&]/g, "")}"`;
  const node = (kind, text, open, close) => {
    const key = `${kind}:${text}`;
    if (!ids.has(key)) {
      ids.set(key, `${kind}${ids.size}`);
      lines.push(`  ${ids.get(key)}${open}${label(text)}${close}:::${kind}`);
    }
    return ids.get(key);
  };
  const edges = new Set();
  for (const obs of marks) {
    const principle = node("principio", obs.principio, "([", "])");
    if (obs.tension) edges.add(`  ${node("tension", obs.tension, "([", "])")} <-. en tensión .-> ${principle}`);
    const paragraph = node("parrafo", `Párrafo ${obs.parrafo}`, "[", "]");
    edges.add(`  ${principle} --> ${paragraph}`);
    const source = state.fuentes.find((s) => s.n === obs.citas[0]);
    edges.add(`  ${paragraph} --> ${node("norma", source.cita.split(" (parte ")[0], "[", "]")}`);
  }
  return [...lines, ...edges].join("\n");
}

let mapCount = 0;

async function mapSvg(light) {
  const source = mapSource();
  if (!source || !window.mermaid) return null;
  const dark = { principio: "fill:#26325f,stroke:#a9b6ff,color:#f3f4f6", tension: "fill:#141a2e,stroke:#b7bccb,color:#f3f4f6", parrafo: "fill:#4a2b17,stroke:#ff7a1a,color:#f3f4f6", norma: "fill:#1d243b,stroke:#6b7390,color:#f3f4f6" };
  const paper = { principio: "fill:#e6eaff,stroke:#3d5afe,color:#111", tension: "fill:#fff,stroke:#666,color:#111", parrafo: "fill:#ffe9d9,stroke:#c4500a,color:#111", norma: "fill:#f5f5f5,stroke:#888,color:#111" };
  const classes = Object.entries(light ? paper : dark).map(([k, v]) => `  classDef ${k} ${v}`).join("\n");
  window.mermaid.initialize({
    startOnLoad: false, securityLevel: "strict", theme: "base", htmlLabels: false,
    flowchart: { htmlLabels: false, nodeSpacing: 24, rankSpacing: 46 },
    themeVariables: { fontFamily: "Inter, system-ui, sans-serif", primaryTextColor: light ? "#111" : "#f3f4f6", lineColor: light ? "#555" : "#b7bccb", edgeLabelBackground: light ? "#fff" : "#141a2e", tertiaryTextColor: light ? "#111" : "#f3f4f6", textColor: light ? "#111" : "#f3f4f6" },
  });
  const { svg } = await window.mermaid.render(`mapa-svg-${++mapCount}`, `${source}\n${classes}`);
  return svg;
}

async function renderMap() {
  const current = running;
  try {
    const svg = await mapSvg(false);
    if (current !== running) return;
    $("caja-mapa").hidden = !svg;
    if (svg) $("mapa").innerHTML = svg;
  } catch {
    $("caja-mapa").hidden = true; // el mapa es un complemento: las observaciones ya están en la lista
  }
}

async function downloadMap(format) {
  const svg = await mapSvg(true);
  if (!svg) return;
  if (format === "svg") return download("mapa-del-dilema.svg", svg, "image/svg+xml");
  const image = new Image();
  const box = new DOMParser().parseFromString(svg, "image/svg+xml").documentElement.viewBox.baseVal;
  image.onload = () => {
    const canvas = Object.assign(document.createElement("canvas"), { width: box.width * 2, height: box.height * 2 });
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => blob && download("mapa-del-dilema.png", blob, "image/png"));
  };
  image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

// ---------- Bitácora ----------

function logEntry() {
  const withText = $("incluir-texto").checked;
  return {
    id: Date.now().toString(36),
    fecha: new Date().toISOString(),
    resumen: summary(),
    observaciones: [...state.observaciones.values()].map((o) => ({
      parrafo: o.parrafo, nombre: o.nombre, principio: o.principio, estado: o.estado, explicacion: o.explicacion, pregunta: o.pregunta,
      citas: o.citas.map((n) => state.fuentes.find((s) => s.n === n)).map((s) => ({ cita: s.cita, pagina: s.pagina, url: s.url })),
      decision: state.decisiones.get(o.id) || null,
      texto: withText ? state.parrafos[o.parrafo - 1].texto : null,
    })),
  };
}

function reportHtml(entry, svg) {
  const decision = (d) => (!d ? "Pendiente" : d.accion === "corregido" ? "Corregido" : `Justificado: ${escapeHtml(d.motivo)}`);
  const rows = entry.observaciones.map((o) => `
    <section class="rep-obs">
      <h3>Párrafo ${o.parrafo}: ${escapeHtml(o.nombre)}</h3>
      ${o.texto ? `<blockquote>${escapeHtml(o.texto)}</blockquote>` : ""}
      <dl>
        <dt>Estado</dt><dd>${STATE[o.estado].text} · ${escapeHtml(o.principio)}</dd>
        <dt>Respaldo</dt><dd>${o.citas.map((c) => `${escapeHtml(c.cita)}${c.pagina ? `, pág. ${c.pagina}` : ""}`).join("<br>") || "El corpus no cubre este tema"}</dd>
        ${o.explicacion ? `<dt>Observación</dt><dd>${escapeHtml(o.explicacion)}</dd>` : ""}
        <dt>Pregunta</dt><dd>${escapeHtml(o.pregunta)}</dd>
        <dt>Decisión</dt><dd><strong>${decision(o.decision)}</strong></dd>
      </dl>
    </section>`).join("");
  return `<h1>Bitácora de decisión</h1><p>${today()} · ${escapeHtml(entry.resumen)}</p>
    ${rows || "<p>No se activó ninguna señal en este borrador.</p>"}
    ${svg ? `<section class="rep-map"><h2>Mapa del dilema</h2>${svg}<p>Diagrama generado por EvidencIA a partir de las normas citadas.</p></section>` : ""}
    <footer>Generado por EvidencIA, un sistema automático que señala y cita; la decisión es de quien firma la nota. No sustituye la asesoría jurídica ni profesional.</footer>`;
}

function renderSavedLogs() {
  const box = $("bitacoras-guardadas");
  const saved = store.get("bitacoras", []);
  box.innerHTML = saved.length ? "<h2>Bitácoras guardadas en este navegador</h2>" : "";
  const list = el("ul", "plain-list");
  for (const entry of saved) {
    const li = el("li", "history-item");
    const date = new Date(entry.fecha).toLocaleString("es", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
    li.append(button(`${date} · ${entry.resumen}`, "btn-link", () => printReport(reportHtml(entry))));
    li.append(button("Borrar", "btn-link quiet", () => {
      store.set("bitacoras", store.get("bitacoras", []).filter((b) => b.id !== entry.id));
      renderSavedLogs();
    }));
    list.append(li);
  }
  if (saved.length) box.append(list);
}

// ---------- Flujo ----------

async function runReview(text) {
  const current = ++running;
  $("error-revisor").innerHTML = "";
  $("aviso-revision").innerHTML = "";
  $("revisar").disabled = true;
  try {
    const response = await postJSON("/api/revisar", { borrador: text, pais: $("pais-revisor").value });
    for await (const event of readEvents(response)) {
      if (current !== running) return;
      if (event.type === "parrafos") {
        state = { parrafos: event.parrafos, fuentes: event.fuentes, observaciones: new Map(event.observaciones.map((o) => [o.id, o])), decisiones: new Map() };
        $("revisor-entrada").hidden = true;
        $("revisor-resultado").hidden = false;
        $("observaciones").innerHTML = "";
        renderParagraphs();
        renderObservations();
        renderMap();
        const pending = event.observaciones.some((o) => o.citas.length);
        $("resumen-revision").textContent = summary() + (pending ? " · Redactando las explicaciones…" : "");
        if (event.aviso) notice($("aviso-revision"), event.aviso);
        $("titulo-resultado").focus();
        window.scrollTo(0, 0);
      } else if (event.type === "observacion") {
        state.observaciones.set(event.observacion.id, event.observacion);
        renderParagraphs();
        renderObservations();
      } else if (event.type === "fin") {
        $("resumen-revision").textContent = summary();
        if (event.aviso) notice($("aviso-revision"), event.aviso);
      } else if (event.type === "error") {
        throw new Error(event.mensaje);
      }
    }
  } catch (err) {
    if (current !== running) return;
    const visible = $("revisor-resultado").hidden ? $("error-revisor") : $("aviso-revision");
    notice(visible, err.message, "error");
    if (state) $("resumen-revision").textContent = summary();
  } finally {
    if (current === running) $("revisar").disabled = false;
  }
}

async function loadCountries() {
  try {
    const { paises } = await (await fetch("/api/revisor/paises")).json();
    $("pais-revisor").innerHTML = paises.map((p) => `<option value="${escapeHtml(p)}">${escapeHtml(p)}</option>`).join("");
  } catch { /* se queda Argentina */ }
}

function countDraft() {
  const text = $("borrador").value.trim();
  const words = text ? text.split(/\s+/).length : 0;
  const paragraphs = text ? text.split(/\n\s*\n/).length : 0;
  const over = words > 2500 || paragraphs > 15;
  $("contador").classList.toggle("over", over);
  $("contador").textContent = text ? `${paragraphs} de 15 párrafos · ${words} de 2.500 palabras` : "Máximo 15 párrafos o 2.500 palabras";
}

export function initRevisor() {
  $("form-revisor").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const text = $("borrador").value;
    if (!text.trim()) {
      $("error-revisor").innerHTML = "";
      notice($("error-revisor"), "Pega el texto de tu nota para revisarlo.");
      return $("borrador").focus();
    }
    runReview(text);
  });
  $("borrador").addEventListener("input", countDraft);
  loadCountries();
  $("ejemplo").addEventListener("click", () => { $("borrador").value = EXAMPLE; countDraft(); $("borrador").focus(); });
  $("archivo").addEventListener("change", async (ev) => {
    const file = ev.target.files[0];
    ev.target.value = "";
    if (!file) return;
    $("error-revisor").innerHTML = "";
    try {
      const response = await request(`/api/extraer?nombre=${encodeURIComponent(file.name)}`, { method: "POST", body: file });
      $("borrador").value = (await response.json()).texto;
      countDraft();
    } catch (err) {
      notice($("error-revisor"), err.message, "error");
    }
  });
  $("otro-borrador").addEventListener("click", () => {
    running++; // descarta los eventos de la revisión en curso
    state = null;
    $("revisar").disabled = false;
    $("revisor-resultado").hidden = true;
    $("revisor-entrada").hidden = false;
    renderSavedLogs();
    $("borrador").focus();
  });
  $("observaciones").addEventListener("click", (ev) => {
    const link = ev.target.closest("a[data-parrafo]");
    if (!link) return;
    ev.preventDefault();
    const target = $(`parrafo-${link.dataset.parrafo}`);
    target.scrollIntoView({ block: "center" });
    target.classList.add("flash");
    setTimeout(() => target.classList.remove("flash"), 1800);
  });
  $("mapa-svg").addEventListener("click", () => downloadMap("svg"));
  $("mapa-png").addEventListener("click", () => downloadMap("png"));
  $("descargar-bitacora").addEventListener("click", async () => {
    const svg = await mapSvg(true).catch(() => null);
    printReport(reportHtml(logEntry(), svg));
  });
  $("guardar-bitacora").addEventListener("click", () => {
    const ok = store.set("bitacoras", [logEntry(), ...store.get("bitacoras", [])].slice(0, 20));
    $("guardar-bitacora").textContent = ok ? "Guardada en este navegador" : "Este navegador no permite guardar";
    setTimeout(() => { $("guardar-bitacora").textContent = "Guardar en este navegador"; }, 2500);
    renderSavedLogs();
  });
  renderSavedLogs();
}
