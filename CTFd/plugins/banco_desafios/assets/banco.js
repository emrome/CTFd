// En la lista de desafios del panel, muestra que existe el Banco de desafios.
// Sin desafios cargados: explica las tres formas de cargarlos. Con desafios:
// avisa si quedan desafios del banco sin importar.
(function () {
  if (!/\/admin\/challenges\/?$/.test(window.location.pathname)) return;
  if (new URLSearchParams(window.location.search).get("q")) return;
  const raiz = (window.init && window.init.urlRoot) || "";
  fetch(raiz + "/admin/banco/resumen", { credentials: "same-origin" })
    .then(r => (r.ok ? r.json() : null))
    .then(d => {
      if (!d) return;
      const destino = document.querySelector(".container form.form-inline");
      if (!destino) return;
      const vacio = d.en_instancia === 0;
      const caja = document.createElement("div");
      caja.id = "aviso-banco";
      if (vacio) {
        caja.className = "card mb-4";
        caja.innerHTML =
          '<div class="card-body">' +
          '<h4 class="card-title">Todavía no hay desafíos en esta competencia</h4>' +
          '<p class="text-muted">Podés cargarlos de tres formas. En las tres, cada desafío lleva etiquetas ' +
          '<code>clave: valor</code> (nivel, tema, dimensión CIA, habilidad, origen) que después agrupan las ' +
          '<a href="' + raiz + '/admin/metricas">Métricas</a>.</p>' +
          '<div class="row">' +
          '<div class="col-md-4 mb-3"><div class="border rounded p-3 h-100">' +
          '<h5>1. Banco de desafíos</h5>' +
          '<p class="small mb-2">' + (d.disponibles ? '<b>' + d.disponibles + ' desafíos</b> listos para usar, ya clasificados y con sus etiquetas. ' : 'El banco está vacío o no está configurado. ') +
          'Los filtrás por categoría, nivel o habilidad y los importás con un clic.</p>' +
          (d.disponibles ? '<a class="btn btn-primary btn-sm" href="' + raiz + '/admin/banco">Elegir desafíos del banco</a>' : '') +
          '</div></div>' +
          '<div class="col-md-4 mb-3"><div class="border rounded p-3 h-100">' +
          '<h5>2. Crear uno propio</h5>' +
          '<p class="small mb-2">Completás nombre, consigna y flag. Al ponerle etiquetas, la plataforma te sugiere las de la lista estándar.</p>' +
          '<a class="btn btn-outline-primary btn-sm" href="' + raiz + '/admin/challenges/new">Crear desafío</a>' +
          '</div></div>' +
          '<div class="col-md-4 mb-3"><div class="border rounded p-3 h-100">' +
          '<h5>3. Carga masiva con ctfcli</h5>' +
          '<p class="small mb-2">Para quien maneja la línea de comandos: cada <code>challenge.yml</code> trae sus etiquetas en <code>tags</code>. ' +
          'Después podés revisarlas en <a href="' + raiz + '/admin/etiquetas">Etiquetas</a>.</p>' +
          '</div></div>' +
          '</div></div>';
      } else if (d.sin_importar > 0) {
        caja.className = "alert alert-info d-flex justify-content-between align-items-center";
        caja.innerHTML = '<span>El <b>Banco de desafíos</b> tiene ' + d.sin_importar + ' desafío' + (d.sin_importar === 1 ? '' : 's') +
          ' que todavía no importaste, ya clasificados y con sus etiquetas.</span>' +
          '<a class="btn btn-sm btn-primary ml-3" href="' + raiz + '/admin/banco">Ver el banco</a>';
      } else return;
      destino.parentNode.insertBefore(caja, destino);
    })
    .catch(() => {});
})();
