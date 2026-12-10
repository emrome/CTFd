// Autocompletado de etiquetas en la edición de un desafío (panel de administración).
// Sugiere la lista estándar y las etiquetas que ya se usan, y si se escribe una
// variante de una existente (otra mayúscula, sin tilde, con guion) la reemplaza por
// la existente al apretar Enter, para que los desafíos compartan estadísticas.
(function () {
  if (!/\/admin\/challenges\/\d+/.test(window.location.pathname)) return;
  const raiz = (window.init && window.init.urlRoot) || "";
  const norm = s => String(s).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()
    .replace(/\s*:\s*/g, ":").replace(/[\s_\-]+/g, " ").trim();
  let datos = null;

  function preparar(input) {
    if (input.dataset.etiquetas) return;
    input.dataset.etiquetas = "1";
    const lista = document.createElement("datalist");
    lista.id = "etiquetas-sugeridas";
    input.setAttribute("list", lista.id);
    input.setAttribute("autocomplete", "off");
    input.setAttribute("placeholder", "clave: valor, por ejemplo tema: contraseñas");
    input.parentNode.appendChild(lista);
    const ayuda = document.createElement("small");
    ayuda.className = "form-text text-muted";
    ayuda.innerHTML = "Elegí una etiqueta de la lista o creá una nueva con el formato <code>clave: valor</code>. " +
      "Los desafíos con la misma etiqueta se agrupan juntos en <a href=\"" + raiz + "/admin/metricas\">Métricas</a> " +
      "(pestaña Por etiqueta), aunque vengan de otro repositorio. <a href=\"" + raiz + "/admin/etiquetas\">Ver todas las etiquetas</a>.";
    const aviso = document.createElement("small");
    aviso.className = "form-text text-warning";
    input.parentNode.appendChild(aviso);
    input.parentNode.appendChild(ayuda);

    const cargar = () => fetch(raiz + "/admin/etiquetas/sugerencias", { credentials: "same-origin" })
      .then(r => r.json()).then(d => {
        datos = d;
        lista.innerHTML = "";
        for (const e of d.estandar.concat(d.otras)) {
          const o = document.createElement("option");
          o.value = e.valor;
          o.label = (d.estandar.includes(e) ? "estándar" : "en uso") + (e.n ? ` · ${e.n} desafío${e.n === 1 ? "" : "s"}` : "");
          lista.appendChild(o);
        }
      });
    cargar();
    // Después de agregar una etiqueta, la lista se actualiza
    const chips = document.querySelector("#tags #challenge-tags");
    let espera = null;
    if (chips) new MutationObserver(() => { clearTimeout(espera); espera = setTimeout(cargar, 300); }).observe(chips, { childList: true, subtree: true });

    const existente = v => {
      if (!datos || !v.trim()) return null;
      const n = norm(v);
      const e = datos.estandar.concat(datos.otras).find(x => norm(x.valor) === n);
      return e && e.valor !== v.trim() ? e.valor : null;
    };
    input.addEventListener("input", () => {
      const v = input.value, e = existente(v);
      if (e) aviso.textContent = `Ya existe como «${e}»: al apretar Enter se usa esa, para que comparta estadísticas.`;
      else if (v.trim() && !v.includes(":")) aviso.textContent = "Sin clave, la etiqueta solo se agrupa en «Etiquetas sin clave». Mejor usar clave: valor.";
      else aviso.textContent = "";
    });
    input.addEventListener("keydown", ev => {
      if (ev.key !== "Enter") return;
      const e = existente(input.value);
      if (e) { input.value = e; input.dispatchEvent(new Event("change")); }
      const ya = [...document.querySelectorAll("#tags #challenge-tags .challenge-tag > span")]
        .some(s => norm(s.textContent) === norm(input.value));
      aviso.textContent = ya ? "El desafío ya tiene esa etiqueta." : "";
    });
  }

  // Temas y etiquetas usan el mismo id en CTFd: se toma el campo de la pestaña Etiquetas
  const buscar = () => { const i = document.querySelector("#tags input[maxlength='80']") || document.querySelector("#tags #tags-add-input"); if (i) preparar(i); };
  new MutationObserver(buscar).observe(document.documentElement, { childList: true, subtree: true });
  document.addEventListener("DOMContentLoaded", buscar);
  buscar();
})();
