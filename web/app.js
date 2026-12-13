// Página del agente ReAct: consulta /api/estado y dibuja el diagrama, el pensamiento y los resultados.
'use strict';

const ETAPAS = [
  { id: 'pdf', t: 'Entrevista', d: 'PDF simulado' },
  { id: 'leer', t: 'Leer y buscar', d: 'pdfplumber' },
  { id: 'nec', t: 'Necesidades', d: 'con cita verificada' },
  { id: 'pg', t: 'Product Goal', d: 'primero el objetivo' },
  { id: 'tot', t: 'Tree of Thoughts', d: '3 ramas, poda, elección' },
  { id: 'sg', t: 'Sprint Goal', d: 'primer Sprint' },
  { id: 'ref', t: 'Refinar', d: 'Self-Refine' },
  { id: 'inv', t: 'INVEST', d: 'reglas en código' },
  { id: 'pb', t: 'Product Backlog', d: 'backlog.md · .json' },
];
const TOOL_ETAPA = {
  leer_pagina: 'leer', buscar_en_entrevista: 'leer', registrar_necesidad: 'nec', definir_product_goal: 'pg',
  generar_backlog_tot: 'tot', definir_sprint_goal: 'sg', refinar_historia: 'ref', validar_invest: 'inv',
  dividir_historia: 'inv',
};

let total = 0;
let eventos = [];
let datos = null;
let grabando = false;

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const json = (o) => esc(JSON.stringify(o, null, 2));

function etapaActual() {
  if (!datos) return null;
  if (!datos.corriendo) return null;
  for (let i = eventos.length - 1; i >= 0; i--) {
    const e = eventos[i];
    if (e.tool && TOOL_ETAPA[e.tool]) return TOOL_ETAPA[e.tool];
  }
  return 'pdf';
}

function etapasHechas() {
  const hechas = new Set();
  const est = datos && datos.estado;
  if (eventos.length) hechas.add('pdf');
  eventos.forEach((e) => { if (e.tipo === 'observacion' && TOOL_ETAPA[e.tool] === 'leer') hechas.add('leer'); });
  if (est && est.necesidades && est.necesidades.length) hechas.add('nec');
  if (est && est.product_goal) hechas.add('pg');
  if (est && est.arbol_tot) hechas.add('tot');
  if (est && est.sprint_goal) hechas.add('sg');
  const hist = est ? Object.values(est.historias_refinadas || {}) : [];
  if (hist.length) hechas.add('ref');
  if (hist.some((h) => h.invest)) hechas.add('inv');
  if (eventos.some((e) => e.tipo === 'final') && est && est.backlog && est.backlog.length) hechas.add('pb');
  return hechas;
}

function cuenta(id) {
  const est = datos && datos.estado;
  if (!est) return '';
  if (id === 'nec') return `${(est.necesidades || []).length} registradas`;
  if (id === 'tot' && est.arbol_tot) return `elegida: ${est.arbol_tot.elegida}`;
  if (id === 'pb') return `${(est.backlog || []).length} PBIs`;
  if (id === 'ref') return `${Object.keys(est.historias_refinadas || {}).length} historias`;
  if (id === 'leer') return `${eventos.filter((e) => e.tipo === 'accion' && TOOL_ETAPA[e.tool] === 'leer').length} lecturas`;
  return '';
}

function dibujarDiagrama() {
  const activa = etapaActual();
  const hechas = etapasHechas();
  $('diagrama').innerHTML = ETAPAS.map((e, i) => {
    const cls = e.id === activa ? 'activo' : (hechas.has(e.id) ? 'hecho' : '');
    const sep = i < ETAPAS.length - 1 ? '<div class="sep">→</div>' : '';
    return `<div class="nodo ${cls}"><b>${esc(e.t)}</b><small>${esc(e.d)}</small>`
      + `<div class="cuenta">${esc(cuenta(e.id))}</div></div>${sep}`;
  }).join('');
}

function dibujarCiclo() {
  const ultimo = eventos[eventos.length - 1];
  ['pensar', 'actuar', 'observar'].forEach((f) => $('f-' + f).classList.remove('on'));
  if (!ultimo) return;
  const fase = { pensamiento: 'pensar', accion: 'actuar', submodelo: 'actuar', submodelo_respuesta: 'actuar', observacion: 'observar' }[ultimo.tipo];
  if (fase && datos.corriendo) $('f-' + fase).classList.add('on');
  const pens = [...eventos].reverse().find((e) => e.tipo === 'pensamiento');
  const acc = [...eventos].reverse().find((e) => e.tipo === 'accion');
  const sub = ultimo.tipo === 'submodelo' ? `\nAhora el modelo trabaja en: ${ultimo.etapa}` : '';
  $('ahora').textContent = (pens ? `Paso ${pens.paso} · ${pens.texto}` : '')
    + (acc ? `\nTool: ${acc.tool}(${JSON.stringify(acc.argumentos)})` : '') + sub;
}

function resumenObs(e) {
  const o = e.observacion || {};
  if (o.error) return `<span class="rechazo">error: ${esc(o.error)}</span>`;
  if (o.registrada === false) return `<span class="rechazo">rechazada: ${esc(o.motivo)}</span>`;
  if (o.registrada) return `registrada como ${esc(o.id)}`;
  if (e.tool === 'leer_pagina') return `página ${esc(o.pagina)} leída (${(o.texto || '').length} caracteres)`;
  if (e.tool === 'buscar_en_entrevista') return `${(o.hallazgos || []).length} fragmentos encontrados`;
  if (e.tool === 'validar_invest') return o.cumple ? 'cumple INVEST' : `no cumple: ${esc((o.fallas || []).join('; '))}`;
  return 'resultado recibido';
}

function htmlEvento(e) {
  if (e.tipo === 'pensamiento') return `<div class="pens">${esc(e.texto)}</div>`;
  if (e.tipo === 'accion') return `<div class="acc">${esc(e.tool)}(${esc(JSON.stringify(e.argumentos))})</div>`;
  if (e.tipo === 'observacion') {
    return `<details><summary>Observación: ${resumenObs(e)}</summary><pre>${json(e.observacion)}</pre></details>`;
  }
  if (e.tipo === 'submodelo') return `<div class="sub-ev">↳ ${esc(e.etapa)}…</div>`;
  if (e.tipo === 'submodelo_respuesta') {
    return `<details class="sub-ev"><summary>↳ ${esc(e.etapa)}: respuesta del modelo</summary><pre>${json(e.respuesta)}</pre></details>`;
  }
  if (e.tipo === 'final') return `<div class="final"><b>Respuesta final</b>\n${esc(e.texto)}</div>`;
  if (e.tipo === 'error') return `<div class="err">${esc(e.texto)}</div>`;
  if (e.tipo === 'azure') {
    const li = (x) => `<li>${esc(x.hecho)}: <a href="${esc(x.url)}" target="_blank">#${x.id}</a> ${esc(x.titulo)}</li>`;
    return `<details class="sub-ev"><summary>↳ Azure DevOps: ${e.cambios.length} work items grabados</summary><ul>${e.cambios.map(li).join('')}</ul></details>`;
  }
  if (e.tipo === 'azure_error') return `<div class="err">Azure DevOps no grabó: ${esc(e.texto)}</div>`;
  return '';
}

function dibujarLinea() {
  const pasos = [];
  let actual = null;
  eventos.forEach((e) => {
    const n = e.paso ?? (actual ? actual.n : 0);
    if (!actual || actual.n !== n) { actual = { n, html: [] }; pasos.push(actual); }
    actual.html.push(htmlEvento(e));
  });
  const linea = $('linea');
  const abajo = linea.scrollTop + linea.clientHeight >= linea.scrollHeight - 40;
  linea.innerHTML = pasos.length
    ? pasos.map((p) => `<div class="paso"><div class="num">Paso ${p.n}</div>${p.html.join('')}</div>`).join('')
    : '<p class="vacio">Todavía no hay pasos.</p>';
  if (abajo) linea.scrollTop = linea.scrollHeight;
}

function htmlTot(arbol) {
  if (!arbol) return '<p class="vacio">Pendiente.</p>';
  const filas1 = arbol.nivel1.map((r) => {
    const ev = r.evaluacion || {};
    const podada = (arbol.podadas_nivel1 || []).includes(r.nombre);
    return `<tr class="${podada ? 'podada' : ''}"><td>${esc(r.nombre)}<br><small>${esc(r.criterio)}</small></td>`
      + `<td>${ev.cobertura}</td><td title="${esc(ev.razon_aporte)}">${ev.aporte}</td>`
      + `<td title="${esc(ev.razon_independencia)}">${ev.independencia}</td><td>${ev.puntaje}</td>`
      + `<td>${podada ? 'podada' : 'pasa al nivel 2'}</td></tr>`;
  }).join('');
  const filas2 = arbol.nivel2.map((r) => {
    const gana = r.rama === arbol.elegida;
    return `<tr class="${gana ? 'elegida' : 'descartada'}"><td>${esc(r.rama)}</td><td>${r.pbis.length}</td>`
      + `<td>${r.evaluacion.cobertura}</td><td>${r.evaluacion.puntaje}</td>`
      + `<td>${gana ? 'elegida' : esc(r.motivo_descarte || 'descartada')}</td></tr>`;
  }).join('');
  return '<p><b>Nivel 1:</b> ramas propuestas. La cobertura la cuenta el código; aporte e independencia, el modelo (pasa el mouse para ver la razón).</p>'
    + `<table><tr><th>Rama</th><th>Cobertura</th><th>Aporte</th><th>Indep.</th><th>Puntaje</th><th>Estado</th></tr>${filas1}</table>`
    + '<p><b>Nivel 2:</b> las 2 mejores expandidas a PBIs.</p>'
    + `<table><tr><th>Rama</th><th>PBIs</th><th>Cobertura</th><th>Puntaje</th><th>Resultado</th></tr>${filas2}</table>`;
}

function htmlHistoria(id, h) {
  const crit = (h.criterios || []).map((c) => `<li>Dado ${esc(c.dado)}, cuando ${esc(c.cuando)}, entonces ${esc(c.entonces)}</li>`).join('');
  const rondas = (h.self_refine || []).map((r) => `<li>Ronda ${r.ronda}: ${r.aprobada_por_critica ? 'la crítica aprueba' : 'la crítica pide cambios'}`
    + (r.observaciones.length ? `<ul>${r.observaciones.map((o) => `<li>${esc(o)}</li>`).join('')}</ul>` : '') + '</li>').join('');
  const inv = h.invest ? (h.invest.cumple ? '<span class="ok-inv">cumple INVEST</span>'
    : `<span class="mal-inv">no cumple INVEST: ${esc(h.invest.fallas.join('; '))}</span>`) : '<span class="vacio">INVEST pendiente</span>';
  return `<div class="historia"><b>${esc(id)} · ${esc(h.titulo)}</b>`
    + `<p>Como <b>${esc(h.como)}</b> quiero <b>${esc(h.quiero)}</b> para <b>${esc(h.para)}</b>.</p>`
    + `<ul>${crit}</ul><p class="cita">Origen, pág. ${esc(h.pagina)}: «${esc(h.cita)}»</p>`
    + (rondas ? `<details><summary>Self-Refine (${h.self_refine.length} rondas)</summary><ul>${rondas}</ul></details>` : '')
    + `<p>${inv}</p></div>`;
}

function dibujarResultados() {
  const est = datos && datos.estado;
  if (!est) { $('resultados').innerHTML = '<p class="vacio">Sin resultados todavía.</p>'; return; }
  const pg = est.product_goal;
  const sg = est.sprint_goal;
  const nec = (est.necesidades || []).map((n) => `<li><b>${esc(n.id)}</b> ${esc(n.texto)}<div class="cita">pág. ${n.pagina}: «${esc(n.cita)}»</div></li>`).join('');
  const pb = (est.backlog || []).map((p) => `<li><b>${esc(p.id)}</b> [${esc(p.epica)}] ${esc(p.titulo)} <small>(${esc((p.necesidades || []).join(', '))})</small></li>`).join('');
  const hist = Object.entries(est.historias_refinadas || {}).map(([id, h]) => htmlHistoria(id, h)).join('');
  $('resultados').innerHTML =
    `<h3>Product Goal</h3>${pg ? `<div class="caja"><b>${esc(pg.texto)}</b><br><small>Sostenido por ${esc((pg.sostenido_por || []).join(', '))}. ${esc(pg.razon || '')}</small></div>` : '<p class="vacio">Pendiente.</p>'}`
    + `<h3>Tree of Thoughts</h3>${htmlTot(est.arbol_tot)}`
    + `<h3>Product Backlog ordenado</h3>${pb ? `<ol>${pb}</ol>` : '<p class="vacio">Pendiente.</p>'}`
    + `<h3>Sprint Goal</h3>${sg ? `<div class="caja"><b>${esc(sg.texto)}</b><br><small>PBIs: ${esc(sg.pbis.join(', '))}. ${esc(sg.aporte_al_product_goal || '')}</small></div>` : '<p class="vacio">Pendiente.</p>'}`
    + `<h3>Historias refinadas</h3>${hist || '<p class="vacio">Pendiente.</p>'}`
    + `<h3>Necesidades con cita (${(est.necesidades || []).length})</h3>${nec ? `<ul>${nec}</ul>` : '<p class="vacio">Pendiente.</p>'}`;
}

function dibujarCabecera() {
  const chip = $('chip');
  chip.className = 'chip';
  if (datos.corriendo) { chip.textContent = 'corriendo'; chip.classList.add('corriendo'); }
  else if (datos.error) { chip.textContent = 'error'; chip.classList.add('error'); }
  else if (eventos.some((e) => e.tipo === 'final')) { chip.textContent = datos.guardada ? 'última corrida guardada' : 'terminado'; chip.classList.add('ok'); }
  else chip.textContent = 'sin corrida';
  $('modelo').textContent = datos.modelo ? `Modelo: ${datos.modelo}` : '';
  $('gasto').textContent = datos.gasto ? `Gasto: ${datos.gasto}` : '';
  $('correr').disabled = datos.corriendo;
  $('modo-azure').disabled = datos.corriendo;
  if (datos.corriendo && datos.modo) $('modo-azure').value = datos.modo;
  const hayBacklog = !!(datos.estado && datos.estado.backlog && datos.estado.backlog.length);
  const enVivo = datos.corriendo && datos.modo === 'inicio';
  $('azure').disabled = datos.corriendo || !hayBacklog || grabando;
  $('azure').textContent = grabando ? 'Grabando en Azure DevOps…'
    : enVivo ? 'Azure DevOps: se graba mientras genera'
      : datos.corriendo ? 'Azure DevOps: se graba al terminar la corrida'
        : !hayBacklog ? 'Azure DevOps: no hay backlog todavía' : 'Grabar en Azure DevOps';
  if (datos.azure && !grabando) $('azure-res').innerHTML = htmlVivo(datos.azure);
}

function htmlVivo(a) {
  const ultimo = {};
  a.cambios.forEach((x) => { ultimo[x.id] = x; });
  const items = Object.values(ultimo);
  const li = (x) => `<li>${esc(x.tipo)} <a href="${esc(x.url)}" target="_blank">#${x.id}</a> ${esc(x.titulo)} (${esc(x.hecho)})</li>`;
  return `<div class="caja"><b>Grabando en ${esc(a.proyecto)} mientras el agente genera</b>: `
    + `${items.length} work items, ${a.cambios.length} grabaciones. `
    + `<a href="${esc(a.backlog_url)}" target="_blank">Abrir el backlog en Azure DevOps</a>`
    + (items.length ? `<details><summary>Work items</summary><ul>${items.map(li).join('')}</ul></details>` : '')
    + '</div>';
}

async function consultar() {
  try {
    const r = await fetch(`/api/estado?desde=${total}`);
    const d = await r.json();
    if (d.guardada || d.desde === 0) { eventos = []; }
    eventos = eventos.concat(d.eventos);
    total = d.guardada ? 0 : d.total_eventos;
    datos = d;
    dibujarCabecera(); dibujarDiagrama(); dibujarCiclo(); dibujarLinea(); dibujarResultados();
  } catch (err) {
    $('chip').textContent = 'sin conexión con el servidor';
  }
  setTimeout(consultar, datos && datos.corriendo ? 1500 : 5000);
}

$('correr').addEventListener('click', async () => {
  $('correr').disabled = true;
  const r = await fetch('/api/correr', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ azure: $('modo-azure').value }),
  });
  const d = await r.json();
  if (!d.iniciada) { alert(d.motivo); $('correr').disabled = false; return; }
  total = 0; eventos = [];
});

function htmlAzure(d) {
  if (!d.ok) return `<div class="err">No se grabó en Azure DevOps: ${esc(d.motivo)}</div>`;
  const li = (x) => `<li>${esc(x.tipo || '')} <a href="${esc(x.url)}" target="_blank">#${x.id}</a> ${esc(x.titulo)}</li>`;
  return `<div class="caja"><b>Grabado en ${esc(d.proyecto)}</b> (hijos como «${esc(d.tipo_hijo)}»): `
    + `${d.creados.length} creados, ${d.saltados.length} ya existían y se saltaron. `
    + `<a href="${esc(d.backlog_url)}" target="_blank">Abrir el backlog en Azure DevOps</a>`
    + (d.creados.length ? `<details><summary>Creados</summary><ul>${d.creados.map(li).join('')}</ul></details>` : '')
    + (d.saltados.length ? `<details><summary>Ya existían</summary><ul>${d.saltados.map(li).join('')}</ul></details>` : '')
    + '</div>';
}

$('azure').addEventListener('click', async () => {
  const est = datos && datos.estado;
  const epicas = new Set((est.backlog || []).map((p) => p.epica)).size;
  if (!confirm(`Se grabarán ${epicas} épicas y ${est.backlog.length} PBIs en Azure DevOps. ¿Seguir?`)) return;
  grabando = true;
  $('azure').disabled = true;
  $('azure-res').innerHTML = '<p class="vacio">Grabando en Azure DevOps…</p>';
  try {
    const r = await fetch('/api/azure', { method: 'POST' });
    $('azure-res').innerHTML = htmlAzure(await r.json());
  } catch (err) {
    $('azure-res').innerHTML = `<div class="err">${esc(err)}</div>`;
  }
  grabando = false;
});

dibujarDiagrama();
consultar();
