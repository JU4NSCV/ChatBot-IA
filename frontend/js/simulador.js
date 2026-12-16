// Modo Simulador: el estudiante marca los problemas y se corrige contra la anotación del caso.
import { $, button, el, escapeHtml, getJSON, notice, pdfLink, postJSON, printReport, today } from "./comun.js";

const RESULT = { acierto: "Acertaste", otro_tipo: "Viste el párrafo, pero el problema es otro", omitido: "Se te escapó" };
let risks = [];
let draft = null;
let lastReport = "";

async function openCase(id) {
  try {
    draft = await getJSON(`/api/simulador/${encodeURIComponent(id)}`);
  } catch (err) {
    return notice($("sim-casos"), err.message, "error");
  }
  $("sim-lista").hidden = true;
  $("sim-caso").hidden = false;
  $("sim-titulo").textContent = draft.titulo;
  $("sim-resultado").innerHTML = "";
  $("sim-pdf").hidden = true;
  $("sim-corregir").disabled = false;
  const options = risks.map((r) => `<option value="${escapeHtml(r.id)}">${escapeHtml(r.nombre)}</option>`).join("");
  $("sim-parrafos").innerHTML = draft.parrafos.map((text, i) => {
    const n = i + 1;
    return `<li class="para" data-n="${n}"><span class="para-n">${n}</span><p>${escapeHtml(text)}</p>
      <div class="sim-mark">
        <label for="sim-r-${n}">¿Hay un problema?</label>
        <select id="sim-r-${n}"><option value="">No veo ninguno</option>${options}</select>
        <span class="sim-why" hidden><label for="sim-j-${n}">¿Por qué?</label><input id="sim-j-${n}" maxlength="300"></span>
      </div></li>`;
  }).join("");
  $("sim-titulo").focus();
  window.scrollTo(0, 0);
}

function readMarks() {
  return [...$("sim-parrafos").children].map((li) => ({
    parrafo: Number(li.dataset.n),
    riesgo: li.querySelector("select").value,
    nombre: li.querySelector("select").selectedOptions[0].textContent,
    motivo: li.querySelector("input").value.trim(),
  })).filter((m) => m.riesgo);
}

async function gradeCase() {
  const marks = readMarks();
  const box = $("sim-resultado");
  box.innerHTML = "";
  $("sim-corregir").disabled = true;
  let data;
  try {
    data = await (await postJSON(`/api/simulador/${encodeURIComponent(draft.id)}`, { marcas: marks.map(({ parrafo, riesgo }) => ({ parrafo, riesgo })) })).json();
  } catch (err) {
    $("sim-corregir").disabled = false;
    return notice(box, err.message, "error");
  }
  $("sim-corregir").disabled = false;
  const headline = data.total
    ? `Encontraste ${data.aciertos} de ${data.total} problemas`
    : marks.length ? "Este borrador no tenía problemas plantados" : "Correcto: este borrador no tenía problemas plantados";
  const results = data.resultados.map((r) => `
    <li class="sim-item sim-${r.resultado}">
      <strong>${RESULT[r.resultado]}</strong> · Párrafo ${r.parrafo}: ${escapeHtml(r.nombre)}
      <p>${escapeHtml(r.explicacion)}</p>
      ${r.fuente ? `<p>${pdfLink(r.fuente, `${r.fuente.cita}${r.fuente.pagina ? ` · pág. ${r.fuente.pagina}` : ""} ↗`)}</p>` : ""}
    </li>`).join("");
  const alarms = data.falsas_alarmas.map((f) => `<li class="sim-item"><strong>Falsa alarma</strong> · Párrafo ${f.parrafo}: ${escapeHtml(f.nombre)}</li>`).join("");
  const bot = data.revisor.length ? data.revisor.map((r) => `párrafo ${r.parrafo} (${escapeHtml(r.nombre)})`).join(", ") : "ningún párrafo";
  box.innerHTML = `<h2>${headline}</h2><ul class="plain-list">${results}${alarms}</ul><p class="hint">Solo como referencia, EvidencIA habría marcado: ${bot}.</p>`;
  $("sim-pdf").hidden = false;
  box.scrollIntoView({ block: "start" });

  const mine = marks.map((m) => `<tr><td>${m.parrafo}</td><td>${escapeHtml(m.nombre)}</td><td>${escapeHtml(m.motivo) || "Sin justificar"}</td></tr>`).join("");
  lastReport = `<h1>Bitácora del simulador</h1><p>${today()} · Caso: ${escapeHtml(draft.titulo)}</p>
    <h2>Mis marcas</h2>${mine ? `<table><thead><tr><th>Párrafo</th><th>Problema</th><th>Por qué</th></tr></thead><tbody>${mine}</tbody></table>` : "<p>No marqué ningún problema.</p>"}
    <h2>${headline}</h2><ul>${results}${alarms}</ul>
    <footer>Generado por EvidencIA. Caso provisional, pendiente de las pautas del calificador.</footer>`;
}

export async function initSimulador() {
  $("sim-corregir").addEventListener("click", gradeCase);
  $("sim-pdf").addEventListener("click", () => printReport(lastReport));
  $("sim-volver").addEventListener("click", () => {
    $("sim-caso").hidden = true;
    $("sim-lista").hidden = false;
    $("sim-casos").querySelector("button")?.focus();
  });
  $("sim-parrafos").addEventListener("change", (ev) => {
    if (ev.target.matches("select")) ev.target.closest("li").querySelector(".sim-why").hidden = !ev.target.value;
  });
  try {
    const data = await getJSON("/api/simulador");
    risks = data.riesgos;
    data.casos.forEach((c, i) => {
      const b = button(c.titulo, "chip-btn", () => openCase(c.id));
      b.prepend(el("span", "", `Caso ${i + 1}`));
      $("sim-casos").append(b);
    });
  } catch (err) {
    notice($("sim-casos"), err.message, "error");
  }
}
