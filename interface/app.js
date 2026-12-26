"use strict";
const $ = (id) => document.getElementById(id), $$ = (s) => [...document.querySelectorAll(s)];
const br = (v, c = 2) => v == null ? "–" : Number(v).toLocaleString("pt-BR", { minimumFractionDigits: c, maximumFractionDigits: c });
const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const CAM = ["nome", "espessura", "gamma", "gamma_sat", "phi", "c", "Edef", "nu", "m"], CAR1 = ["nome", "tipo", "N", "Mx", "My", "Hx", "Hy"], CAR2 = ["nome", "tipo", ...[1, 2].flatMap((i) => ["N", "Mx", "My", "Hx", "Hy"].map((k) => k + i))];
let cat = null, caso = null, exemplos = [], pedido = 0, relogio = null, ultimo = null, res = null;
async function api(url, corpo) {
  const r = await fetch(url, corpo === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) }), d = await r.json();
  if (!r.ok || d.erro && url !== "/api/estado") throw new Error(d.erro || r.statusText); return d;
}
const valor = (el) => el.type === "checkbox" ? el.checked : (el.type === "number" || el.dataset.n !== undefined) ? (el.value === "" ? null : Number(el.value)) : el.value;
const ler = (p) => p.split(".").reduce((o, k) => o?.[k], caso);
function gravar(p, v) { const k = p.split("."), u = k.pop(); k.reduce((o, q) => (o[q] ??= {}), caso)[u] = v; }
const forma = () => cat.formas.find((f) => f.id === caso.geometria.forma), rotulo = (k) => (forma().rotulos || cat.rotulos)[k], CAR = () => forma().conj ? CAR2 : CAR1;

// ---------------------------------------------------------------- formulário
function icone(f) {
  if (f.conj) {
    const m = f.modelo, k = 46 / m.X, r = (x, w, h, c) => `<rect x="${27 + x * k}" y="${24 - h * k / 2}" width="${w * k}" height="${h * k}" fill="${c}" stroke="#222"/>`, U = (x) => x - m.X / 2;
    return `<svg viewBox="0 0 54 48">${m.conj === "divisa" ? '<path d="M4 4V44" stroke="#c62828" stroke-width="1.5" stroke-dasharray="5 2"/>' : ""}${m.sapatas.map((s) => r(U(s.x0), s.x1 - s.x0, s.y, "#dfe2e6")).join("")}${m.viga ? r(U(m.viga[0]), m.viga[1] - m.viga[0], m.bv, "#cdd1d7") : ""}${m.pilares.map((p) => r(p.x - p.cx / 2, p.cx, p.cy, "#8a9099")).join("")}</svg>`;
  }
  const m = f.modelo, k = 42 / Math.max(m.X, m.Y), X = (x) => 27 + x * k, Y = (y) => 24 + y * k;
  const d = (q, c) => q[0] === "ret" ? `<rect x="${X(q[1])}" y="${Y(q[3])}" width="${(q[2] - q[1]) * k}" height="${(q[4] - q[3]) * k}" fill="${c}" stroke="#222"/>` : `<circle cx="${X(q[1])}" cy="${Y(q[2])}" r="${q[3] * k}" fill="${c}" stroke="#222"/>`;
  let l = ""; if (m.chanfro) { const cx = (q) => q[0] === "ret" ? q : [0, q[1] - q[3], q[1] + q[3], q[2] - q[3], q[2] + q[3]], [b, t] = [cx(m.topo), cx(m.pilar)]; for (const [i, j] of [[1, 3], [1, 4], [2, 3], [2, 4]]) l += `<line x1="${X(b[i])}" y1="${Y(b[j])}" x2="${X(t[i])}" y2="${Y(t[j])}" stroke="#222"/>`; }
  return `<svg viewBox="0 0 54 48">${d(m.base, "#dfe2e6")}${m.tv ? d(m.topo, "#cdd1d7") : ""}${l}${d(m.pilar, "#8a9099")}</svg>`;
}
function mostrarForma() {
  const f = forma(), g = caso.geometria, circ = g.pilar === "circ" && !f.strip && !f.conj;
  $$("#formas button").forEach((b) => b.classList.toggle("ativa", b.dataset.id === f.id)); $("forma-nome").textContent = `${f.nome} (${f.geo5})`; $("campo-pilar").hidden = f.strip || !!f.conj; $("nota-conj").hidden = !f.conj;
  $$("[data-conj]").forEach((x) => { x.hidden = !x.dataset.conj.split(",").includes(f.conj ? f.id : "comum"); });
  const cs = [...f.campos, ...(f.conj ? [] : f.strip ? ["cx"] : circ ? ["c"] : ["cx", "cy"]), ...f.alt];
  cs.forEach((k) => { if (g[k] == null) g[k] = f.padrao[k] ?? 0.4; });
  $("campos-forma").innerHTML = cs.map((k) => `<label>${esc(rotulo(k))}<input type="number" step="any" data-p="geometria.${k}" value="${g[k] ?? ""}"></label>`).join("");
  if (f.conj) {
    for (const k in f.armadura) caso.armadura[k] ??= f.arm_padrao[k];
    $("campos-arm").innerHTML = Object.entries(f.armadura).map(([k, t]) => `<label>${esc(t[0].toUpperCase() + t.slice(1))}<input type="number" step="any" data-p="armadura.${k}" value="${caso.armadura[k] ?? ""}"></label>`).join("");
  }
  cabecalho();
  const o = caso.otimizador || {};
  document.querySelector("#faixas tbody").innerHTML = cs.filter((k) => !/^c[xy]?[12]?$/.test(k)).map((k) => `<tr><td>${esc(rotulo(k))}</td><td>${br(g[k], Math.abs(g[k] * 100 - Math.round(g[k] * 100)) > 1e-6 ? 3 : 2)}</td>` + ["min", "max", "passo"].map((q) => `<td><input type="number" step="any" aria-label="${k} ${q}" data-p="otimizador.${k}_${q}" value="${o[k + "_" + q] ?? ""}"></td>`).join("") + "</tr>").join("");
}
function cabecalho() {
  const un = (k) => k[0] === "M" ? "(kN·m)" : "(kN)";
  document.querySelector("#cargas thead tr").innerHTML = CAR().map((k) => k === "nome" ? "<th>Nome</th>" : k === "tipo" ? "<th>Tipo</th>" : `<th>${k}<br>${un(k)}</th>`).join("") + "<th></th>";
}
// ao trocar entre sapata de um pilar e de dois, leva as cargas de um formato ao outro
function trocarForma(f) {
  const antes = forma(); caso.geometria.forma = f.id; if (f.strip) caso.geometria.pilar = "ret";
  if (!!antes.conj !== !!f.conj) {
    caso.cargas = caso.cargas.map((q) => ({ nome: q.nome, tipo: q.tipo, ...Object.fromEntries((f.conj ? CAR2 : CAR1).slice(2).map((k) => [k, f.conj ? q[k.slice(0, -1)] ?? 0 : q[k + "1"] ?? 0])) }));
    caso.otimizador = {}; tabela("cargas", CAR());
  }
  if (f.conj) for (const k of [...f.campos, ...f.alt]) if (antes.id !== f.id && k in f.padrao) caso.geometria[k] = antes.conj && k in antes.padrao && !["t", "hv"].includes(k) && !(k === "ax" && [antes.id, f.id].includes("divisa")) ? caso.geometria[k] : f.padrao[k];
  if (f.conj && caso.criterios.alivio == null) caso.criterios.alivio = 50;
  mostrarForma(); preencher(); mudou();
}
function linha(o, cols, tabela) {
  const tr = document.createElement("tr");
  tr.innerHTML = cols.map((k) => k === "tipo" ? `<td><select data-k="tipo" aria-label="tipo"><option value="design">design</option><option value="service">service</option></select></td>` : `<td${k === "m" ? ' class="col-m"' : ""}><input ${k === "nome" ? 'type="text"' : 'type="number" step="any"'} aria-label="${k}" data-k="${k}" value="${esc(o[k] ?? "")}"></td>`).join("") + '<td><button type="button" aria-label="tirar linha">×</button></td>';
  if (o.tipo) tr.querySelector("select").value = o.tipo;
  tr.querySelector("button").onclick = () => { if (tr.parentNode.rows.length > 1) { tr.remove(); lerTabela(tabela); mudou(); } };
  return tr;
}
function lerTabela(t) { caso[t] = [...document.querySelector(`#${t} tbody`).rows].map((tr) => Object.fromEntries([...tr.querySelectorAll("[data-k]")].map((i) => [i.dataset.k, valor(i)]))); }
const tabela = (t, cols) => document.querySelector(`#${t} tbody`).replaceChildren(...caso[t].map((o) => linha(o, cols, t)));
function preencher() { $$("[data-p]").forEach((i) => { const v = ler(i.dataset.p); if (i.type === "checkbox") i.checked = !!v; else i.value = v ?? ""; }); condicoes(); }
function condicoes() {
  $$("[data-se]").forEach((l) => { const [p, v] = l.dataset.se.split("="); l.hidden = !v.split(",").includes(String(ler(p))); });
  $$(".col-m").forEach((c) => { c.hidden = caso.criterios.zona !== "structural strength"; });
}
function abrir(c) {
  caso = structuredClone(c); for (const k of ["geometria", "fundacao", "agua", "contato", "criterios", "material", "armadura"]) caso[k] ??= {};
  caso.geometria.pilar ??= "ret"; caso.contato.tipo ??= "profile"; caso.criterios.kappa2 ??= true;
  if (caso.agua.na >= 1000) caso.agua.na = null; if (caso.agua.nip >= 1000) caso.agua.nip = null; caso.camadas.at(-1).espessura = null;
  tabela("camadas", CAM); mostrarForma(); tabela("cargas", CAR()); preencher(); mudou();
}
document.addEventListener("input", (e) => {
  const d = e.target.dataset; if (!caso) return;
  if (d.p) { gravar(d.p, valor(e.target)); if (d.p === "geometria.pilar") mostrarForma(); if (d.p.startsWith("otimizador")) return; }
  else if (d.k) lerTabela(e.target.closest("table").id); else return;
  condicoes(); mudou();
});

// ---------------------------------------------------------------- desenho e cálculo ao vivo
function mudou() { clearTimeout(relogio); relogio = setTimeout(atualizar, 350); }
const nomeCota = (id) => { const k = id.split(".")[1]; return id.startsWith("geometria") ? rotulo(k) : { hz: "hz: profundidade do fundo a partir do terreno original (m)", d: "d: profundidade do fundo a partir do terreno acabado (m)", na: "GWT: nível d'água (m)" }[k]; };
function desenhar() { Desenho.corte($("secao"), ultimo, ler, nomeCota); Desenho.planta($("planta"), ultimo, ler, nomeCota); }
async function atualizar() {
  const n = ++pedido;
  try {
    const m = await api("/api/croqui", { caso }); if (n !== pedido) return;
    ultimo = m; $("erro").hidden = true; Vista3D.desenhar($("v3d"), m); desenhar(); $("veredito").textContent = "calculando"; $("veredito").className = "dica";
    const r = await api("/api/calcular", { caso }); if (n === pedido) mostrarResultado(r);
  } catch (e) { if (n !== pedido) return; $("erro").hidden = false; $("erro").textContent = e.message; $("resultado").innerHTML = ""; $("veredito").textContent = ""; }
}
for (const id of ["secao", "planta"]) {
  $(id).addEventListener("change", (e) => {
    const p = e.target.dataset.cota; if (!p) return; const t = e.target.value.trim(), v = Number(t.replace(",", "."));
    if (t === "" || !isFinite(v)) { desenhar(); return; }
    gravar(p, v); const c = document.querySelector(`#entrada [data-p="${p}"]`); if (c) c.value = v; mudou();
  });
  $(id).addEventListener("keydown", (e) => { if (e.key === "Enter") e.target.dispatchEvent(new Event("change", { bubbles: true })); });
  $(id).addEventListener("focusin", (e) => { if (e.target.select) e.target.select(); });
}
let larg = 0; new ResizeObserver(() => { const w = $("secao").clientWidth; if (w !== larg) { larg = w; if (ultimo) desenhar(); } }).observe($("secao"));
const situacao = (b) => `<span class="${b ? "ok" : "nok"}">${b ? "atende" : "não atende"}</span>`;
function mostrarResultado(r) {
  res = r; $("veredito").textContent = r.ok ? "atende a tudo" : "não atende"; $("veredito").className = r.ok ? "ok" : "nok";
  let h = ""; $("diagramas").hidden = !r.diagramas;
  if (r.diagramas) {
    h = `<table><tr><th>Verificação</th><th>calculado</th><th>exigido</th><th></th></tr>` + r.linhas.map((l) => `<tr><td>${esc(l.nome)}</td><td>${l.valor == null ? "sem ação" : br(l.valor, l.casas)}</td><td>${l.limite == null ? "–" : l.sinal + " " + br(l.limite, l.casas)}</td><td>${l.ok == null ? "" : situacao(l.ok)}</td></tr>`).join("") + "</table>" +
      r.sapatas.map((s) => `<p class="dica">${esc(s.nome)}: tensão no solo ${br(s.sigma)} kPa · capacidade de carga R<sub>d</sub> ${br(s.R)} kPa · zona de influência ${br(s.zona)} m</p>`).join("") + `<p class="dica">Concreto ${br(r.volume, 3)} m³</p>`;
    $("arm-conj").innerHTML = `<table><tr><th>Armadura</th><th>necessária</th><th>adotada</th><th></th><th></th></tr>${r.tabela.map((a) => `<tr><td>${esc(a.nome)}</td><td>${br(a.nec)}</td><td>${br(a.adot)} ${a.un}</td><td>${esc(a.det)}</td><td>${situacao(a.ok)}</td></tr>`).join("")}</table>`;
    $("dia-titulo").textContent = `Esforços na ${r.peca}`; Desenho.diagramas($("dia"), r.diagramas);
  } else if (!r.fora) {
    h = `<table><tr><th>Verificação</th><th>calculado</th><th>exigido</th><th></th></tr>` + r.linhas.map((l) => `<tr><td>${l.nome}</td><td>${l.valor == null ? "sem ação" : br(l.valor, l.casas)}</td><td>${l.limite == null ? "–" : l.sinal + " " + br(l.limite, l.casas)}</td><td>${l.ok == null ? "" : situacao(l.ok)}</td></tr>`).join("") + "</table>" +
      `<p class="dica">Tensão no solo ${br(r.sigma)} kPa · capacidade de carga R<sub>d</sub> ${br(r.R)} kPa · zona de influência ${br(r.zona)} m · concreto ${br(r.volume, 3)} m³</p>`;
    $("arm-nec").innerHTML = `<table><tr><th>Direção</th><th>As necessária (cm²)</th><th>As adotada (cm²)</th><th>espaçamento (cm)</th><th></th></tr>${r.armadura.map((a) => `<tr><td>${a.eixo}</td><td>${br(a.nec)}</td><td>${br(a.adot)}</td><td>${br(a.esp, 1)}</td><td>${situacao(a.ok)}</td></tr>`).join("")}</table>`;
  } else $("arm-nec").innerHTML = $("arm-conj").innerHTML = "";
  $("resultado").innerHTML = h + r.avisos.map((a) => `<p class="${r.fora ? "nok" : "dica"}">${esc(a)}</p>`).join("");
}

// ---------------------------------------------------------------- dimensionamento e execução
$("otimizar").onclick = async () => {
  $("otimizar").disabled = true; $("msg-otim").textContent = "calculando"; $("alternativas").innerHTML = "";
  try {
    const o = await api("/api/otimizar", { caso }); $("msg-otim").textContent = `${o.combinacoes} combinações; abaixo, as ${o.passam} de menor volume que passam em tudo.`;
    if (!o.alternativas.length) { $("alternativas").innerHTML = '<p class="nok">Nenhuma sapata das faixas passa em tudo. Aumente os máximos.</p>'; return; }
    $("alternativas").innerHTML = `<table><tr>${o.campos.map((c) => `<th>${c}</th>`).join("")}<th>concreto (m³)</th><th>FS vertical</th><th>FS desl.</th><th>e/B</th><th>recalque (mm)</th>${forma().conj ? "" : "<th>barras x</th><th>barras y</th>"}<th></th></tr>` +
      o.alternativas.map((a, i) => `<tr>${o.campos.map((c) => `<td>${br(a.geometria[c])}</td>`).join("")}<td>${br(a.volume, 3)}</td><td>${br(a.FS_v)}</td><td>${a.FS_h == null ? "–" : br(a.FS_h)}</td><td>${br(a.e_rel, 3)}</td><td>${br(a.s, 1)}</td>${a.armadura ? "" : `<td>${a.nx}</td><td>${a.ny}</td>`}<td><button data-usar="${i}">Usar esta</button></td></tr>`).join("") + "</table>";
    $$("[data-usar]").forEach((b) => { b.onclick = () => { const a = o.alternativas[b.dataset.usar]; Object.assign(caso.geometria, a.geometria); Object.assign(caso.armadura, a.armadura || { nx: a.nx, ny: a.ny }); mostrarForma(); preencher(); mudou(); $("msg-otim").textContent = "Medidas levadas para a aba Sapata."; }; });
  } catch (e) { $("msg-otim").innerHTML = `<span class="nok">${esc(e.message)}</span>`; } finally { $("otimizar").disabled = false; }
};
$("ajustar").onclick = async () => {
  $("msg-ajuste").textContent = "calculando";
  try { const r = await api("/api/armar", { caso }); Object.assign(caso.armadura, r.armadura); mostrarForma(); preencher(); mudou(); $("msg-ajuste").textContent = "Quantidades e espaçamentos ajustados para as bitolas informadas."; }
  catch (e) { $("msg-ajuste").innerHTML = `<span class="nok">${esc(e.message)}</span>`; }
};
async function rodar(geo5) { $("msg-rodar").textContent = ""; $("arquivos").innerHTML = $("comparacao").innerHTML = ""; try { await api("/api/executar", { caso, geo5 }); acompanhar(); } catch (e) { $("msg-rodar").innerHTML = `<span class="nok">${esc(e.message)}</span>`; } }
async function acompanhar() {
  const s = await api("/api/estado"); [$("so-memoria"), $("com-geo5")].forEach((x) => { x.disabled = s.rodando; });
  $("log").hidden = !s.log.length; $("log").textContent = s.log.join("\n"); $("log").scrollTop = 1e9;
  if (s.rodando) { $("msg-rodar").textContent = "Rodando"; setTimeout(acompanhar, 1200); return; }
  if (s.erro) { $("msg-rodar").innerHTML = `<span class="nok">${esc(s.erro)}</span>`; return; } if (!s.resultado) return;
  const r = s.resultado, nomes = { pdf: "Memória em PDF", docx: "Memória em Word", html: "Memória no navegador" };
  $("msg-rodar").innerHTML = r.ok ? '<span class="ok">A sapata atende a todas as verificações.</span>' : '<span class="nok">A sapata não atende a todas as verificações.</span>';
  $("arquivos").innerHTML = "<p>" + ["pdf", "docx", "html"].filter((k) => r.arquivos[k]).map((k) => `<a href="${r.arquivos[k]}" target="_blank">${nomes[k]}</a>`).join(" · ") + `</p><p class="dica">Pasta: ${esc(r.pasta)}</p>`;
  if (r.comparacao) $("comparacao").innerHTML = `<h2>Este cálculo × GEO5: ${r.comparacao.confere ? '<span class="ok">confere</span>' : '<span class="nok">há diferença</span>'}</h2><table><tr><th>Grandeza</th><th>este cálculo</th><th>GEO5</th><th>diferença</th></tr>` + r.comparacao.linhas.map((l) => `<tr><td>${l.nome}</td><td>${br(l.app, l.casas)}</td><td>${br(l.geo5, l.casas)}</td><td class="${l.ok ? "" : "nok"}">${br(l.dif, 1)} %</td></tr>`).join("") + `</table><p class="dica">${esc(r.comparacao.nota)}</p>`;
}
$("so-memoria").onclick = () => rodar(false); $("com-geo5").onclick = () => rodar(true);
$$("#abas button").forEach((b) => { b.onclick = () => { $$("#abas button").forEach((x) => x.classList.toggle("ativa", x === b)); $$(".aba").forEach((a) => { a.hidden = a.id !== "aba-" + b.dataset.aba; }); if (b.dataset.aba === "dimensionar") mostrarForma(); }; });
$("mais-camada").onclick = () => { caso.camadas.at(-1).espessura ||= 2; caso.camadas.push({ ...caso.camadas.at(-1), espessura: null, nome: `Camada ${caso.camadas.length + 1}` }); tabela("camadas", CAM); condicoes(); mudou(); };
$("mais-carga").onclick = () => { caso.cargas.push({ ...caso.cargas.at(-1), nome: `Carga ${caso.cargas.length + 1}` }); tabela("cargas", CAR()); mudou(); };
$("servico").onclick = () => { const k = Number($("div-serv").value); if (!(k > 0)) { $("div-serv").focus(); return; } const p = caso.cargas.filter((q) => q.tipo === "design"); caso.cargas = [...p, ...p.map((q) => ({ ...q, tipo: "service", nome: q.nome + " serv", ...Object.fromEntries(CAR().slice(2).map((x) => [x, Math.round((q[x] || 0) / k * 100) / 100])) }))]; tabela("cargas", CAR()); mudou(); };
$("salvar").onclick = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(caso, null, 1)], { type: "application/json" })); a.download = (caso.nome || "sapata").replace(/[^\p{L}\d-]+/gu, "_") + ".json"; a.click(); };
$("abrir").onclick = () => $("arquivo").click();
$("arquivo").onchange = async (e) => { try { abrir(JSON.parse(await e.target.files[0].text())); } catch (err) { $("erro").hidden = false; $("erro").textContent = "Não consegui ler o arquivo: " + err.message; } e.target.value = ""; };
$("exemplo").onchange = () => abrir(exemplos[$("exemplo").value].caso);
(async () => {
  [cat, exemplos] = await Promise.all([api("/api/catalogo"), api("/api/exemplos")]);
  for (const f of cat.formas) { const b = document.createElement("button"); b.type = "button"; b.title = f.nome; b.setAttribute("aria-label", f.nome); b.dataset.id = f.id; b.innerHTML = icone(f); b.onclick = () => trocarForma(f); $("formas").append(b); }
  $("exemplo").innerHTML = exemplos.map((x, i) => `<option value="${i}">${esc(x.nome)}</option>`).join(""); abrir(exemplos[0].caso); acompanhar();
})();
