// Modo Chat. La conversación vive en el navegador: al servidor solo se envían los últimos turnos
// para que el bot entienda las preguntas de seguimiento.
import { $, button, download, el, escapeHtml, getJSON, notice, postJSON, readEvents, renderMarkdown, sourceHtml, store, today } from "./comun.js";

const HISTORY_ITEMS = 12;
const MAX_CHARS = 2000;
const MAX_CONVERSATIONS = 30;

let conversation = newConversation();
let filter = null; // {filtro: {...}, nombre}
let busy = false;
let msgCount = 0;

function newConversation() {
  return { id: Date.now().toString(36), fecha: new Date().toISOString(), turnos: [] };
}

// ---------- Mensajes ----------

function renderSources(container, sources, cited, msgId) {
  container.innerHTML = "";
  container.hidden = !sources.length;
  const list = (items) => {
    const ul = el("ul", "src-list");
    for (const src of items) {
      const li = el("li", "src", sourceHtml(src));
      li.id = `src-${msgId}-${src.n}`;
      ul.append(li);
    }
    return ul;
  };
  const used = sources.filter((s) => cited.includes(s.n));
  const others = sources.filter((s) => !cited.includes(s.n));
  if (used.length) container.append(el("h3", "", "Fuentes citadas"), list(used));
  if (others.length) {
    const details = el("details");
    details.append(el("summary", "", `Otros fragmentos consultados (${others.length})`), list(others));
    container.append(details);
  }
}

function renderSuggestions(container, ideas, title) {
  if (!ideas?.length) return;
  container.append(el("h3", "", escapeHtml(title)));
  const row = el("div", "followups");
  for (const idea of ideas) {
    const b = button(idea.texto, "followup", () => send(idea.texto));
    b.title = idea.motivo || "";
    row.append(b);
  }
  container.append(row);
}

function renderDirectory(container, items) {
  if (!items?.length) return;
  container.append(el("h3", "", "Dónde consultarlo"));
  container.append(el("ul", "directory", items.map((d) =>
    `<li><a href="${escapeHtml(d.url)}" target="_blank" rel="noopener">${escapeHtml(d.nombre)} ↗</a> ${escapeHtml(d.descripcion)}</li>`).join("")));
}

// Lo que viene de internet va en su propio bloque, con su aviso y su numeración: no se mezcla con el corpus.
const WEB_WARNING = "Ojo: información no confirmada, tomada de la web. No proviene de los datos internos de EvidencIA.";

function renderWeb(box, web, msgId) {
  box.innerHTML = "";
  box.hidden = !web;
  if (!web) return;
  box.append(el("p", "web-warning", `<strong>Ojo: información no confirmada, tomada de la web.</strong> No proviene de los datos internos de EvidencIA.`));
  if (web.texto) box.append(el("div", "answer", renderMarkdown(web.texto, `${msgId}w`)));
  if (web.estado) box.append(el("p", "thinking", escapeHtml(web.estado)));
  if (web.mensaje) box.append(el("p", "", escapeHtml(web.mensaje)));
  if (web.sin_citas) notice(box, "Este resumen no indica de qué página sale cada dato: ábrelas antes de usarlo.");
  if (!web.fuentes.length) return;
  box.append(el("h3", "", "Páginas consultadas"));
  const ul = el("ul", "src-list");
  for (const src of web.fuentes) {
    const li = el("li", "src", `
      <div class="src-head"><span class="src-n">[web ${src.n}]</span><span class="src-cita">${escapeHtml(src.sitio)}</span></div>
      <div class="src-links"><a href="${escapeHtml(src.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(src.titulo)} ↗</a></div>`);
    li.id = `src-${msgId}w-${src.n}`;
    ul.append(li);
  }
  box.append(ul);
}

function onWebEvent(event, turn) {
  turn.web ??= { texto: "", fuentes: [] };
  const web = turn.web;
  if (event.estado === "buscando") web.estado = "Buscando en sitios confiables de internet…";
  else if (event.estado === "fuentes") {
    web.fuentes = event.fuentes.filter((s) => s.url.startsWith("https://"));
    web.estado = `Leyendo ${web.fuentes.length} páginas…`;
  } else if (event.estado === "token") {
    web.texto += event.text;
    delete web.estado;
  } else {
    delete web.estado;
    if (event.mensaje) web.mensaje = event.mensaje;
    if (event.sin_citas) web.sin_citas = true;
    if (event.citas_invalidas?.length) web.texto = dropCitations(web.texto, event.citas_invalidas);
  }
}

function dropCitations(text, numbers) {
  const invalid = new Set(numbers);
  return text.replace(/\[(\d+(?:\s*,\s*\d+)*)\]/g, (_, group) => {
    const valid = group.split(/\s*,\s*/).filter((n) => !invalid.has(Number(n)));
    return valid.length ? `[${valid.join(", ")}]` : "";
  });
}

const SUGGESTION_TITLE = { respuesta: "Para seguir", aclaracion: "Elige una opción", saludo: "Puedes empezar por" };

function plainAnswer(turn) {
  const sources = turn.fuentes.filter((s) => turn.citadas.includes(s.n));
  const list = sources.map((s) => `[${s.n}] ${s.cita}${s.pagina ? `, pág. ${s.pagina}` : ""}${s.url ? ` — ${s.url}` : ""}`);
  const web = turn.web?.fuentes.length
    ? `\n\n${WEB_WARNING}\n\n${turn.web.texto.replace(/\[(\d)/g, "[web $1")}\n\nPáginas consultadas:\n${turn.web.fuentes.map((s) => `[web ${s.n}] ${s.sitio}: ${s.titulo} — ${s.url}`).join("\n")}` : "";
  return turn.texto + (list.length ? `\n\nFuentes:\n${list.join("\n")}` : "") + web;
}

function ratingControls(turn) {
  const box = el("span", "rating");
  const thanks = (text) => { box.innerHTML = `<span role="status">${text}</span>`; };
  const rate = async (valoracion, motivo) => {
    try {
      await postJSON("/api/valorar", { valoracion, motivo, fuentes: turn.fuentes.filter((s) => turn.citadas.includes(s.n)).map((s) => s.fuente_id) });
      thanks("Gracias por tu valoración.");
    } catch {
      thanks("No se pudo guardar la valoración.");
    }
  };
  const up = button("Útil", "btn-link", () => rate("util", null));
  const down = button("No útil", "btn-link", () => {
    box.innerHTML = "<span>¿Qué falló?</span>";
    const reasons = { incorrecta: "Incorrecta", incompleta: "Incompleta", cita_equivocada: "Cita equivocada", confusa: "Confusa" };
    for (const [key, label] of Object.entries(reasons)) box.append(button(label, "btn-link", () => rate("no_util", key)));
    box.querySelector("button").focus();
  });
  box.append(up, down);
  return box;
}

function renderActions(container, turn) {
  const copy = button("Copiar", "btn-link", async () => {
    try {
      await navigator.clipboard.writeText(plainAnswer(turn));
      copy.textContent = "Copiado";
    } catch {
      copy.textContent = "No se pudo copiar";
    }
    setTimeout(() => { copy.textContent = "Copiar"; }, 2000);
  });
  container.append(copy);
  if (turn.motivo === "respuesta") container.append(ratingControls(turn));
}

function addUserMessage(text) {
  const node = el("div", "msg msg-user");
  node.textContent = text;
  $("hilo").append(node);
}

function addBotMessage() {
  const msgId = ++msgCount;
  const node = el("article", "msg msg-bot");
  node.setAttribute("aria-label", "Respuesta de EvidencIA");
  const ui = { msgId, node };
  node.append(el("div", "who", "EvidencIA"));
  for (const [key, cls] of [["body", "answer"], ["notices", ""], ["sources", "sources"], ["web", "web-answer"], ["actions", "actions"], ["next", "next"]]) {
    ui[key] = el("div", cls);
    node.append(ui[key]);
  }
  ui.sources.hidden = true;
  ui.web.hidden = true;
  $("hilo").append(node);
  return ui;
}

function finishMessage(ui, turn) {
  ui.body.innerHTML = renderMarkdown(turn.texto, ui.msgId);
  renderSources(ui.sources, turn.fuentes, turn.citadas, ui.msgId);
  renderWeb(ui.web, turn.web, ui.msgId);
  renderActions(ui.actions, turn);
  renderSuggestions(ui.next, turn.sugerencias, SUGGESTION_TITLE[turn.motivo] || "Sí puedo responder");
  renderDirectory(ui.next, turn.directorio);
}

// ---------- Envío ----------

const nearBottom = () => window.innerHeight + window.scrollY > document.body.scrollHeight - 160;
const scrollToEnd = () => window.scrollTo({ top: document.body.scrollHeight });

export async function send(question, extra = {}) {
  question = question.trim();
  if (busy || !question) return;
  busy = true;
  $("enviar").disabled = true;
  $("intro").hidden = true;
  $("mejoras").hidden = true;
  location.hash = "#chat";
  closePanels();
  addUserMessage(question);
  const ui = addBotMessage();
  ui.body.classList.add("pending");
  ui.body.innerHTML = '<p class="thinking">Buscando en el corpus…</p>';
  $("anuncio").textContent = "Buscando en el corpus";
  scrollToEnd();

  const started = Date.now();
  let phase = "Buscando en el corpus";
  let text = "";
  const timer = setInterval(() => {
    if (!text) ui.body.innerHTML = `<p class="thinking">${phase}… ${Math.round((Date.now() - started) / 1000)} s</p>`;
  }, 1000);
  const turn = { pregunta: question, texto: "", fuentes: [], citadas: [], motivo: "", sugerencias: [], directorio: [] };
  try {
    const historial = conversation.turnos.flatMap((t) => [
      { rol: "usuario", contenido: t.pregunta },
      { rol: "bot", contenido: t.texto.slice(0, 8000) },
    ]).slice(-HISTORY_ITEMS);
    const response = await postJSON("/api/chat", { mensaje: question, historial, nivel: $("nivel").value, filtros: filter?.filtro || {}, web: $("usar-web").checked, ...extra });
    for await (const event of readEvents(response)) {
      const follow = nearBottom();
      if (event.type === "fuentes") {
        turn.fuentes = event.fuentes || [];
        (event.avisos || []).forEach((a) => notice(ui.notices, a));
        if (turn.fuentes.length) {
          phase = `Leyendo ${turn.fuentes.length} fragmentos del corpus`;
          renderSources(ui.sources, turn.fuentes, [], ui.msgId); // se ven antes de que el modelo termine
        }
      } else if (event.type === "token") {
        text += event.text;
        ui.body.innerHTML = renderMarkdown(text, ui.msgId);
      } else if (event.type === "web") {
        ui.body.classList.remove("pending");
        onWebEvent(event, turn);
        if (event.estado === "buscando") $("anuncio").textContent = "El corpus no alcanza. Buscando en sitios confiables de internet";
        renderWeb(ui.web, turn.web, ui.msgId);
      } else if (event.type === "error") {
        throw new Error(event.mensaje);
      } else if (event.type === "fin") {
        if (event.citas_invalidas?.length) {
          text = dropCitations(text, event.citas_invalidas);
          notice(ui.notices, "Se eliminaron citas que no correspondían a ninguna fuente recuperada.");
        }
        if (event.excepciones_dudosas?.length) {
          text = text.normalize("NFC");
          for (const clause of event.excepciones_dudosas) text = text.replace(clause, "");
          notice(ui.notices, "Se retiró una excepción que el modelo añadió y el texto citado no recoge.");
        }
        if (event.sin_citas) notice(ui.notices, "Esta respuesta no incluye citas verificables: tómala con cautela.");
        if (event.cortada) notice(ui.notices, "El modelo se salió del español y corté la respuesta ahí. Lo anterior sigue citado; si te falta algo, vuelve a preguntar.");
        Object.assign(turn, { texto: text, citadas: event.citadas || [], motivo: event.motivo, sugerencias: event.sugerencias || [], directorio: event.directorio || [] });
        finishMessage(ui, turn);
        conversation.turnos.push(turn);
        saveConversation();
        $("anuncio").textContent = "Respuesta lista";
      }
      if (follow) scrollToEnd();
    }
  } catch (err) {
    if (text) ui.body.innerHTML = renderMarkdown(text, ui.msgId);
    else ui.body.innerHTML = "";
    const box = notice(ui.notices, err.message + (text ? " El texto de arriba está incompleto." : ""), "error");
    box.setAttribute("role", "alert");
    box.append(button("Reintentar", "btn-link", () => {
      ui.node.previousElementSibling?.remove();
      ui.node.remove();
      send(question, extra);
    }));
  } finally {
    clearInterval(timer);
    ui.body.classList.remove("pending");
    busy = false;
    $("enviar").disabled = false;
  }
}

// ---------- Historial local ----------

function saveConversation() {
  const all = store.get("conversaciones", []).filter((c) => c.id !== conversation.id);
  const saved = store.set("conversaciones", [conversation, ...all].slice(0, MAX_CONVERSATIONS));
  $("exportar").disabled = false;
  if (!saved) $("aviso-campo").textContent = "Este navegador no permite guardar el historial.";
}

function clearThread() {
  $("hilo").querySelectorAll(".msg").forEach((n) => n.remove());
}

function openConversation(saved) {
  conversation = saved;
  clearThread();
  $("intro").hidden = saved.turnos.length > 0;
  $("exportar").disabled = !saved.turnos.length;
  for (const turn of saved.turnos) {
    addUserMessage(turn.pregunta);
    finishMessage(addBotMessage(), turn);
  }
  closePanels();
}

function renderHistory() {
  const list = $("lista-historial");
  const all = store.get("conversaciones", []);
  list.innerHTML = all.length ? "" : "<li class='hint'>Todavía no hay conversaciones guardadas.</li>";
  for (const item of all) {
    const li = el("li", "history-item");
    const date = new Date(item.fecha).toLocaleDateString("es", { day: "numeric", month: "short" });
    const open = button(item.turnos[0]?.pregunta || "Conversación", "btn-link", () => !busy && openConversation(item));
    const remove = button("Borrar", "btn-link quiet", () => {
      store.set("conversaciones", store.get("conversaciones", []).filter((c) => c.id !== item.id));
      renderHistory();
    });
    remove.setAttribute("aria-label", `Borrar: ${open.textContent}`);
    li.append(open, el("span", "hint", date), remove);
    list.append(li);
  }
}

function exportConversation() {
  const body = conversation.turnos.map((t) => `## ${t.pregunta}\n\n${plainAnswer(t)}`).join("\n\n---\n\n");
  const note = "Generado por EvidencIA, un sistema automático. No sustituye la asesoría jurídica ni profesional.";
  download("evidencia-conversacion.md", `# Conversación con EvidencIA\n\n${today()}\n\n${body}\n\n---\n\n${note}\n`, "text/markdown");
}

// ---------- Paneles ----------

const PANELS = ["historial", "explorar", "comparar"];

function closePanels() {
  for (const name of PANELS) {
    $(`panel-${name}`).hidden = true;
    $(`ver-${name}`).setAttribute("aria-expanded", "false");
  }
}

function togglePanel(name) {
  const open = $(`panel-${name}`).hidden;
  closePanels();
  $(`panel-${name}`).hidden = !open;
  $(`ver-${name}`).setAttribute("aria-expanded", String(open));
  if (open) window.scrollTo({ top: 0 });
}

function questionCards(container, questions) {
  container.innerHTML = "";
  const label = { concepto: "Concepto", norma: "Norma", caso: "Caso" };
  for (const q of questions) {
    const b = button(q.texto, "chip-btn", () => send(q.texto));
    b.prepend(el("span", "", label[q.tipo] || ""));
    container.append(b);
  }
}

function setFilter(next) {
  filter = next;
  const box = $("filtro-activo");
  box.hidden = !filter;
  box.innerHTML = "";
  if (!filter) return;
  box.append(el("span", "", `Buscando solo en: <strong>${escapeHtml(filter.nombre)}</strong>`));
  box.append(button("Quitar filtro", "btn-link", () => {
    setFilter(null);
    $("categorias").querySelectorAll("[aria-pressed=true]").forEach((b) => b.setAttribute("aria-pressed", "false"));
    $("categoria-preguntas").innerHTML = "";
  }));
}

async function loadCategories() {
  const box = $("categorias");
  try {
    const data = await getJSON("/api/categorias");
    box.innerHTML = "";
    const groups = [["Principios", data.principios], ["Países", data.paises], ["Tipos de medio", data.tipos_medio]];
    const press = (b, questions, next) => {
      box.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
      setFilter(next);
      questionCards($("categoria-preguntas"), questions);
    };
    for (const [title, items] of groups) {
      const row = el("div", "cat-row", `<h3>${title}</h3>`);
      for (const item of items) {
        const b = button(item.nombre, "cat", () => press(b, item.preguntas, item));
        b.setAttribute("aria-pressed", "false");
        row.append(b);
      }
      box.append(row);
    }
    const row = el("div", "cat-row", "<h3>Casos</h3>");
    const cases = button(`Dilemas para analizar (${data.casos.length})`, "cat", () => press(cases, data.casos, null));
    cases.setAttribute("aria-pressed", "false");
    row.append(cases);
    box.append(row);
  } catch (err) {
    box.innerHTML = "";
    notice(box, err.message, "error");
  }
}

async function loadSources() {
  try {
    const sources = (await getJSON("/api/fuentes")).filter((s) => s.tipo !== "tabla");
    const options = sources.map((s) => `<option value="${escapeHtml(s.id)}">${escapeHtml(s.titulo_corto)}</option>`).join("");
    $("comparar-a").innerHTML = options;
    $("comparar-b").innerHTML = options;
    $("comparar-a").value = "ar-ley-11723";
    $("comparar-b").value = "adepa-guia-ia";
  } catch { /* se reintenta al recargar */ }
}

// ---------- Mejorar mi pregunta ----------

async function improveQuestion() {
  const box = $("mejoras");
  const text = $("mensaje").value.trim();
  box.hidden = false;
  box.innerHTML = "";
  if (!text) {
    notice(box, "Escribe primero una idea, aunque sea general, y te propongo cómo concretarla.");
    $("mensaje").focus();
    return;
  }
  try {
    const historial = conversation.turnos.slice(-2).map((t) => ({ rol: "usuario", contenido: t.pregunta }));
    const data = await (await postJSON("/api/sugerir", { mensaje: text.slice(0, MAX_CHARS), historial })).json();
    if (!data.sugerencias.length) {
      box.append(el("p", "", "No encontré nada cercano en el corpus. Prueba con otro tema o consulta una fuente oficial:"));
      renderDirectory(box, data.directorio);
    } else {
      box.append(el("h3", "", "Preguntas que sí puedo responder"));
      for (const idea of data.sugerencias) {
        const b = button(idea.texto, "improve-option", () => {
          $("mensaje").value = idea.texto; // el usuario la edita o la envía: nunca se envía sola
          box.hidden = true;
          onInput();
          $("mensaje").focus();
        });
        b.append(el("small", "", escapeHtml(idea.motivo)));
        box.append(b);
      }
    }
    box.append(button("Cerrar", "btn-link", () => { box.hidden = true; $("mensaje").focus(); }));
  } catch (err) {
    notice(box, err.message, "error");
  }
}

function onInput() {
  const input = $("mensaje");
  input.style.height = "auto";
  input.style.height = `${Math.min(input.scrollHeight, 160)}px`;
  const length = input.value.length;
  const over = length > MAX_CHARS;
  $("aviso-campo").classList.toggle("over", over);
  $("aviso-campo").textContent = over
    ? `Tu pregunta tiene ${length} caracteres y el máximo es 2.000. Acórtala o usa el Revisor.`
    : length > MAX_CHARS * 0.8 ? `${length} de 2.000 caracteres` : "";
}

function submit() {
  const text = $("mensaje").value;
  if (!text.trim()) {
    $("aviso-campo").textContent = "Escribe una pregunta para enviarla.";
    return;
  }
  if (busy || text.length > MAX_CHARS) return;
  $("mensaje").value = "";
  onInput();
  send(text);
}

export function initChat() {
  $("formulario").addEventListener("submit", (ev) => { ev.preventDefault(); submit(); });
  $("mensaje").addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) { ev.preventDefault(); submit(); }
  });
  $("mensaje").addEventListener("input", onInput);
  $("mejorar").addEventListener("click", improveQuestion);
  $("nivel").value = store.get("nivel", "didactico");
  $("nivel").addEventListener("change", () => store.set("nivel", $("nivel").value));
  $("usar-web").checked = store.get("web", true);
  $("usar-web").addEventListener("change", () => store.set("web", $("usar-web").checked));

  $("intro").addEventListener("click", (ev) => {
    const b = ev.target.closest("button[data-q]");
    if (b) send(b.dataset.q);
  });
  $("nueva").addEventListener("click", () => {
    if (busy) return;
    openConversation(newConversation());
    setFilter(null);
    $("mensaje").focus();
  });
  $("ver-historial").addEventListener("click", () => { renderHistory(); togglePanel("historial"); });
  $("ver-explorar").addEventListener("click", () => {
    if (!$("categorias").querySelector("button")) loadCategories();
    togglePanel("explorar");
  });
  $("ver-comparar").addEventListener("click", () => togglePanel("comparar"));
  $("borrar-historial").addEventListener("click", () => {
    if (!window.confirm("¿Borrar todas las conversaciones guardadas en este navegador?")) return;
    store.remove("conversaciones");
    renderHistory();
  });
  $("exportar").addEventListener("click", exportConversation);
  $("panel-comparar").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const [a, b] = [$("comparar-a"), $("comparar-b")];
    if (a.value === b.value) return $("comparar-b").setCustomValidity("Elige dos fuentes distintas"), b.reportValidity();
    const name = (s) => s.selectedOptions[0].textContent;
    send(`Compara ${name(a)} y ${name(b)} sobre: ${$("comparar-tema").value.trim()}`, { comparar: [a.value, b.value], filtros: {} });
  });
  for (const id of ["comparar-a", "comparar-b"]) $(id).addEventListener("change", () => $("comparar-b").setCustomValidity(""));

  // Al pulsar una cita [n], abrir el bloque que la contiene y resaltar la fuente.
  $("hilo").addEventListener("click", (ev) => {
    const link = ev.target.closest("a.cite");
    if (!link) return;
    ev.preventDefault();
    const target = document.querySelector(link.getAttribute("href"));
    if (!target) return;
    const details = target.closest("details");
    if (details) details.open = true;
    target.scrollIntoView({ block: "center" });
    target.classList.add("flash");
    target.querySelector("a")?.focus({ preventScroll: true });
    setTimeout(() => target.classList.remove("flash"), 1800);
  });
  loadSources();
}
