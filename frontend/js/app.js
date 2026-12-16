// Arranque: cambio de vista, estado del modelo y página de ayuda.
import { $, escapeHtml, getJSON } from "./comun.js";
import { initChat } from "./chat.js";
import { initRevisor } from "./revisor.js";
import { initSimulador } from "./simulador.js";

const VIEWS = ["chat", "revisor", "simulador", "ayuda"];

function showView(moveFocus) {
  const hash = location.hash.slice(1);
  if (hash && !VIEWS.includes(hash)) return; // p. ej. #src-1-2, el ancla de una cita
  const current = hash || "chat";
  for (const view of VIEWS) $(`vista-${view}`).hidden = view !== current;
  document.querySelectorAll(".tabs a").forEach((a) => {
    if (a.dataset.vista === current) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  window.scrollTo(0, 0);
  if (moveFocus) $("contenido").focus({ preventScroll: true });
}

function setStatus(text, kind, title = "") {
  $("estado").textContent = text;
  $("estado").className = `status ${kind}`;
  $("estado").title = title;
}

async function checkHealth() {
  if (!navigator.onLine && !["localhost", "127.0.0.1"].includes(location.hostname)) return setStatus("Sin conexión", "bad");
  try {
    const data = await getJSON("/api/salud");
    const llm = data.llm || {};
    if (!data.indice.cargado) setStatus("Índice no generado", "bad");
    else if (llm.ok) setStatus(`${llm.proveedor} · ${llm.modelo}`, "ok", data.indice.vectores ? "Búsqueda híbrida" : "Búsqueda por palabras clave");
    else setStatus("Modelo no disponible", "bad", llm.detalle || "");
    if (data.corpus_actualizado) {
      const date = new Date(`${data.corpus_actualizado}T12:00:00`).toLocaleDateString("es", { day: "numeric", month: "long", year: "numeric" });
      document.querySelectorAll("[data-corpus]").forEach((n) => { n.textContent = `Corpus actualizado al ${date}.`; });
    }
    $("opcion-web").hidden = $("privacidad-web").hidden = !data.busqueda_web;
    $("privacidad-modelo").textContent = llm.proveedor === "ollama"
      ? "El modelo funciona en este equipo: ni las preguntas ni los borradores se envían a un proveedor de IA."
      : "El chat envía tu pregunta y los fragmentos citados a un proveedor externo. Los borradores del Revisor se procesan siempre en este equipo.";
  } catch {
    setStatus("Servidor no disponible", "bad");
  }
}

async function loadHelp() {
  try {
    const [sources, directory] = await Promise.all([getJSON("/api/fuentes"), getJSON("/api/directorio")]);
    const link = (url, text) => (url ? `<a href="${escapeHtml(url)}" target="_blank" rel="noopener">${escapeHtml(text)}</a>` : escapeHtml(text));
    $("lista-fuentes").innerHTML = sources.map((s) => `<li>${link(s.url, s.titulo)} (${escapeHtml(s.pais)})</li>`).join("");
    $("lista-directorio").innerHTML = directory.map((d) => `<li>${link(d.url, d.nombre)}: ${escapeHtml(d.descripcion)}</li>`).join("");
  } catch { /* el estado de la barra ya avisa de que no hay servidor */ }
}

window.addEventListener("hashchange", () => showView(true));
window.addEventListener("online", checkHealth);
window.addEventListener("offline", checkHealth);
showView(false);
initChat();
initRevisor();
initSimulador();
checkHealth();
setInterval(checkHealth, 60000);
loadHelp();
