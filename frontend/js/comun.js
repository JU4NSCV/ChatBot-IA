// Utilidades compartidas por los tres modos. No hay dependencias externas.

export const $ = (id) => document.getElementById(id);

export function escapeHtml(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

export function el(tag, className, html) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (html !== undefined) node.innerHTML = html;
  return node;
}

export function button(text, className, onClick) {
  const node = el("button", className);
  node.type = "button";
  node.textContent = text;
  node.addEventListener("click", onClick);
  return node;
}

export function notice(container, text, kind = "") {
  const node = el("div", `notice ${kind}`, escapeHtml(text));
  container.append(node);
  return node;
}

// ---------- Red ----------

const OFFLINE = "No hay conexión con EvidencIA. Comprueba que el servidor esté encendido y vuelve a intentarlo.";

export async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error(OFFLINE);
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : "El servidor no pudo completar la solicitud. Vuelve a intentarlo.");
  }
  return response;
}

export const getJSON = async (path) => (await request(path)).json();

export const postJSON = (path, body) =>
  request(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

// Lee los eventos SSE. Lanza un error si la conexión se corta antes de «fin» o «error».
export async function* readEvents(response) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let closed = false;
  while (true) {
    let part;
    try {
      part = await reader.read();
    } catch {
      break;
    }
    if (part.done) break;
    buffer += decoder.decode(part.value, { stream: true });
    let idx;
    while ((idx = buffer.indexOf("\n\n")) >= 0) {
      const data = buffer.slice(0, idx).split("\n").filter((l) => l.startsWith("data:")).map((l) => l.slice(5).trim()).join("");
      buffer = buffer.slice(idx + 2);
      if (!data) continue;
      const event = JSON.parse(data);
      if (event.type === "fin" || event.type === "error") closed = true;
      yield event;
    }
  }
  if (!closed) throw new Error("La conexión se cortó y la respuesta quedó incompleta.");
}

// ---------- Almacenamiento del navegador ----------

export const store = {
  get(key, fallback) {
    try {
      return JSON.parse(localStorage.getItem(`dilemabot.${key}`)) ?? fallback;
    } catch {
      return fallback;
    }
  },
  set(key, value) {
    try {
      localStorage.setItem(`dilemabot.${key}`, JSON.stringify(value));
      return true;
    } catch {
      return false; // modo privado o almacenamiento lleno
    }
  },
  remove(key) {
    try {
      localStorage.removeItem(`dilemabot.${key}`);
    } catch { /* sin almacenamiento no hay nada que borrar */ }
  },
};

// ---------- Texto ----------

function inline(text, msgId) {
  return escapeHtml(text)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*])\*([^*\s][^*]*?)\*/g, "$1<em>$2</em>")
    .replace(/\[(\d+(?:\s*,\s*\d+)*)\]/g, (_, group) =>
      group.split(/\s*,\s*/).map((n) => `<a class="cite" href="#src-${msgId}-${n}" aria-label="Ver fuente ${n}">${n}</a>`).join("")
    );
}

const cells = (line) => line.replace(/^\||\|$/g, "").split("|").map((c) => c.trim());

// Markdown mínimo y seguro: párrafos, listas, tablas, negrita, cursiva y citas [n].
export function renderMarkdown(text, msgId) {
  const lines = text.replace(/\r/g, "").split("\n");
  let html = "";
  let list = null;
  let para = [];
  const flush = () => {
    if (para.length) html += `<p>${inline(para.join(" "), msgId)}</p>`;
    para = [];
    if (list) html += `</${list}>`;
    list = null;
  };
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    const ul = line.match(/^[-*•]\s+(.*)$/);
    const ol = line.match(/^\d+[.)]\s+(.*)$/);
    const heading = line.match(/^#{1,6}\s+(.*)$/);
    if (line.startsWith("|") && /^\|[\s:|-]+\|?$/.test((lines[i + 1] || "").trim())) {
      flush();
      const head = cells(line).map((c) => `<th scope="col">${inline(c, msgId)}</th>`).join("");
      let rows = "";
      for (i += 2; i < lines.length && lines[i].trim().startsWith("|"); i++) {
        rows += `<tr>${cells(lines[i].trim()).map((c) => `<td>${inline(c, msgId)}</td>`).join("")}</tr>`;
      }
      i--;
      html += `<div class="table-wrap" tabindex="0" role="region" aria-label="Tabla comparativa"><table><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table></div>`;
    } else if (ul || ol) {
      const kind = ul ? "ul" : "ol";
      if (para.length || list !== kind) {
        flush();
        html += `<${kind}>`;
        list = kind;
      }
      html += `<li>${inline((ul || ol)[1], msgId)}</li>`;
    } else if (!line) {
      flush();
    } else if (heading) {
      flush();
      html += `<p><strong>${inline(heading[1], msgId)}</strong></p>`;
    } else {
      if (list) flush();
      para.push(line);
    }
  }
  flush();
  return html;
}

// ---------- Fuentes ----------

const VIGENCIA = { modificada: "Modificada", derogada: "Derogada", por_verificar: "Vigencia por verificar" };

export function pdfLink(src, text) {
  if (!src.pdf_url) return "";
  const label = text || (src.pagina ? `PDF, página ${src.pagina} ↗` : "PDF del corpus ↗");
  return `<a href="${escapeHtml(encodeURI(src.pdf_url))}" target="_blank" rel="noopener">${escapeHtml(label)}</a>`;
}

const IDIOMAS = { pt: "portugués", en: "inglés", fr: "francés" };

export function sourceHtml(src) {
  const badge = VIGENCIA[src.vigencia]
    ? `<span class="badge" title="${escapeHtml(src.nota_vigencia)}">${VIGENCIA[src.vigencia]}</span>` : "";
  const language = IDIOMAS[src.idioma] || src.idioma;
  const lang = src.idioma && src.idioma !== "es"
    ? `<span class="badge badge-lang" title="Texto en ${escapeHtml(language)}: el bot lo explica en español y sus traducciones no son oficiales">${escapeHtml(src.idioma.toUpperCase())}</span>` : "";
  const meta = [src.pais, src.organismo, src.seccion].filter(Boolean).map(escapeHtml).join(" · ");
  const original = src.url ? `<a href="${escapeHtml(src.url)}" target="_blank" rel="noopener">Fuente original ↗</a>` : "";
  return `
    <div class="src-head"><span class="src-n">[${src.n}]</span><span class="src-cita">${escapeHtml(src.cita)}</span>${lang}${badge}</div>
    <div class="src-meta">${meta}</div>
    <p class="src-extract">${escapeHtml(src.extracto)}…</p>
    <div class="src-links">${pdfLink(src)}${original}</div>`;
}

// ---------- Archivos e informe ----------

export function download(name, content, type) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([content], { type }));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

// El PDF lo genera el navegador: se imprime solo #informe (ver @media print).
export function printReport(html) {
  $("informe").innerHTML = html;
  window.print();
}

export const today = () => new Date().toLocaleDateString("es", { day: "numeric", month: "long", year: "numeric" });
