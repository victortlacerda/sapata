// Corte e planta da sapata com as cotas editáveis: verde = medida que se digita no desenho, preto = calculada.
"use strict";
window.Desenho = (function () {
  const V = "#1b7a3d", N = "#222", br = (v) => Number(v).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const defs = '<defs><marker id="mv" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1L7 4L0 7" fill="none" stroke="context-stroke"/></marker></defs>';
  function papel(div, H) {
    const W = Math.max(260, div.clientWidth), C = []; let s = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" font-family="Segoe UI,Arial" font-size="11">${defs}`;
    const o = { W, add: (t) => { s += t; }, linha: (x, y, u, v, cor = V) => { s += `<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" stroke="${cor}" marker-start="url(#mv)" marker-end="url(#mv)"/>`; },
      guia: (x, y, u, v, cor = V) => { s += `<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" stroke="${cor}" stroke-width=".6"/>`; }, caixa: (id, x, y, rot = "") => C.push({ id, x, y, rot }),
      fim(valor, nome) {
        const ed = document.activeElement, foco = div.contains(ed) && ed.dataset.cota, txt = ed?.value, sel = foco && [ed.selectionStart, ed.selectionEnd], post = [];
        for (const c of C) {
          const w = 44 + 7 * c.rot.length; c.x = Math.max(w / 2 + 2, Math.min(W - w / 2 - 2, c.x));
          for (const [dx, dy] of [[0, 0], [0, -20], [0, 20], [w, 0], [-w, 0], [0, -40], [0, 40]]) if (!post.some((q) => Math.abs(q.x - c.x - dx) < (q.w + w) / 2 && Math.abs(q.y - c.y - dy) < 19)) { c.x += dx; c.y += dy; break; }
          c.w = w; post.push(c);
        }
        div.style.height = H + "px";
        div.innerHTML = s + "</svg>" + C.map((c) => `<label class="cota" style="left:${c.x}px;top:${c.y}px" title="${nome(c.id)}">${c.rot}<input inputmode="decimal" data-cota="${c.id}" aria-label="${nome(c.id)}" value="${valor(c.id) == null || valor(c.id) === "" ? "" : br(valor(c.id))}"></label>`).join("");
        if (foco) { const i = div.querySelector(`[data-cota="${foco}"]`); if (i) { i.focus(); i.value = txt; i.setSelectionRange(...sel); } }
      } };
    return o;
  }
  const cx = (f) => f[0] === "ret" ? [f[1], f[2], f[3], f[4]] : [f[1] - f[3], f[1] + f[3], f[2] - f[3], f[2] + f[3]];
  function corte(div, m, valor, nome) {
    const p = papel(div, 330), W = p.W, L = m.X, x0 = -L / 2 - 0.45 * L, x1 = L / 2 + 0.45 * L, zb = m.hz + Math.max(0.55 * L, 0.8), top = 40, k = Math.min((W - 130) / (x1 - x0), 238 / zb);
    const px = (x) => W / 2 + x * k, pz = (z) => top + z * k, zc = m.hz - m.d, S = (l) => l.map(([x, z]) => `${px(x).toFixed(1)},${pz(z).toFixed(1)}`).join(" "), tg = Math.tan((m.s1 || 0) * Math.PI / 180), g = (x) => zc - tg * x;
    m.camadas.forEach((c, i) => { const a = i ? c.z_topo : 0, b = Math.min(c.z_base, zb); if (a < zb) { p.add(`<polygon points="${S([[x0, a], [x1, a], [x1, b], [x0, b]])}" fill="${Vista3D.SOLOS[i % 6]}" stroke="#a58a55" stroke-width=".6"/><text x="${px(x1) - 4}" y="${pz(b) - 5}" text-anchor="end">${c.nome.replace(/[<&]/g, "")}</text>`); } });
    if (zc > 1e-9 || tg) p.add(`<polygon points="${S([[x0, Math.min(0, g(x0)) - 0.01], [x1, Math.min(0, g(x1)) - 0.01], [x1, g(x1)], [x0, g(x0)]])}" fill="#fff"/><line x1="${px(x0)}" y1="${pz(0)}" x2="${px(x1)}" y2="${pz(0)}" stroke="#2e7d32" stroke-dasharray="6 4"/><text x="${px(x0) + 4}" y="${pz(0) - 4}" fill="#2e7d32">OG</text>`);
    p.add(`<line x1="${px(x0)}" y1="${pz(g(x0))}" x2="${px(x1)}" y2="${pz(g(x1))}" stroke="#5d4037" stroke-width="1.8"/><text x="${px(x1) - 4}" y="${pz(g(x1)) - 4}" text-anchor="end" fill="#5d4037">FG</text>`);
    const pl = cx(m.pilar), conc = 'fill="#c9ccd1" stroke="#6a1b7a" stroke-width="1.8"';
    p.add(`<polygon points="${S([[pl[0], m.hz - m.t], [pl[1], m.hz - m.t], [pl[1], g(0) - 0.32], [pl[0], g(0) - 0.32]])}" fill="#e6e8eb" stroke="#6a1b7a"/>`);
    for (const b of m.blocos) { const a = cx(b.a), c = cx(b.b); p.add(`<polygon points="${S([[a[0], m.hz - b.h0], [a[1], m.hz - b.h0], [c[1], m.hz - b.h1], [c[0], m.hz - b.h1]])}" ${conc}/>`); }
    if (m.na < zb) { p.add(`<line x1="${px(x0)}" y1="${pz(m.na)}" x2="${px(x1)}" y2="${pz(m.na)}" stroke="#1565c0" stroke-width="1.4" stroke-dasharray="7 4"/>`); p.caixa("agua.na", px(x0) + 40, pz(m.na), "NA "); }
    const xe = px(-L / 2) - 14, zf = pz(m.hz);
    p.guia(px(-L / 2), zf, xe - 62, zf); p.linha(xe, pz(zc), xe, zf); p.caixa("fundacao.d", xe, (pz(zc) + zf) / 2, "d ");
    p.guia(px(x0), pz(0), xe - 62, pz(0)); p.linha(xe - 58, pz(0), xe - 58, zf); p.caixa("fundacao.hz", xe - 58, zf - 14, "hz ");
    const xd = px(L / 2) + 14; p.guia(px(L / 2), zf, xd + 58, zf); p.linha(xd, pz(m.hz - m.tb), xd, zf); p.caixa("geometria.t", xd + 4, (pz(m.hz - m.tb) + zf) / 2, "t ");
    if (m.tv) { p.linha(xd, pz(m.hz - m.t), xd, pz(m.hz - m.tb)); p.caixa("geometria.tv", xd + 4, pz(m.hz - m.t) - 4, "tv "); }
    p.guia(px(-L / 2), zf, px(-L / 2), zf + 24); p.guia(px(L / 2), zf, px(L / 2), zf + 24); p.linha(px(-L / 2), zf + 20, px(L / 2), zf + 20); m.exc ? p.add(`<text x="${W / 2}" y="${zf + 34}" text-anchor="middle">x = ${br(m.X)}</text>`) : p.caixa(m.circular ? "geometria.dp" : "geometria.x", W / 2, zf + 20, m.circular ? "dp " : "x ");
    p.fim(valor, nome);
  }
  function planta(div, m, valor, nome) {
    const p = papel(div, 300), W = p.W, k = Math.min((W - 190) / m.X, 205 / m.Y), X = (x) => W / 2 + x * k, Y = (y) => 135 + y * k, b = cx(m.base), q = cx(m.pilar), t = cx(m.topo);
    const forma = (f, est) => p.add(f[0] === "ret" ? `<rect x="${X(f[1])}" y="${Y(f[3])}" width="${(f[2] - f[1]) * k}" height="${(f[4] - f[3]) * k}" ${est}/>` : `<circle cx="${X(f[1])}" cy="${Y(f[2])}" r="${f[3] * k}" ${est}/>`);
    forma(m.base, 'fill="#eceef1" stroke="#6a1b7a" stroke-width="1.8"'); if (m.tv) forma(m.topo, 'fill="#d5d8dd" stroke="#6a1b7a"');
    if (m.chanfro && m.base[0] === "ret") for (const [i, j] of [[0, 2], [0, 3], [1, 2], [1, 3]]) p.guia(X(t[i]), Y(t[j]), X(q[i]), Y(q[j]), "#6a1b7a");
    forma(m.pilar, 'fill="#aeb3bb" stroke="#222"');
    p.add(`<path d="M${X(0)} ${Y(0)}m-6 0h12m-6 -6v12" stroke="#c62828"/>`);
    const u = (id, a, c, y, r) => { p.linha(X(a), y, X(c), y); p.caixa(id, X((a + c) / 2), y, r); }, v = (id, a, c, x, r) => { p.linha(x, Y(a), x, Y(c)); p.caixa(id, x, Y((a + c) / 2), r); };
    const yb = Y(b[3]) + 16, xd = X(b[1]) + 26, ya = Y(b[2]) - 12, xe = X(b[0]) - 28;
    const preto = (a, c, y, t) => { p.linha(X(a), y, X(c), y, N); p.add(`<text x="${X((a + c) / 2)}" y="${y - 3}" text-anchor="middle">${t} ${br(c - a)}</text>`); };
    if (m.circular) u("geometria.dp", b[0], b[1], yb, "dp ");
    else if (m.exc) {
      u("geometria.ax", b[0], q[0], yb, "ax "); u("geometria.bx", q[1], b[1], yb, "bx "); preto(b[0], b[1], yb + 30, "x =");
      if (!m.strip) { v("geometria.ay", q[3], b[3], xd, "ay "); v("geometria.by", b[2], q[2], xd, "by "); p.add(`<text x="${X(b[1]) - 5}" y="${Y(b[2]) + 14}" text-anchor="end">y = ${br(m.Y)}</text>`); }
    } else { u("geometria.x", b[0], b[1], yb, "x "); v("geometria.y", b[2], b[3], xd, "y "); }
    if (m.pilar[0] === "circ") u("geometria.c", q[0], q[1], ya, "c "); else { u("geometria.cx", q[0], q[1], ya, "cx "); if (!m.strip) v("geometria.cy", q[2], q[3], xe, "cy "); }
    if (m.tv && m.topo[0] === "circ") u("geometria.dvp", t[0], t[1], Y(t[3]) + 8, "dvp ");
    else if (m.tv) {
      u("geometria.avx", t[0], q[0], Y(t[2]) - 2, "avx "); v("geometria.avy", q[3], t[3], X(t[0]) - 4, "avy ");
      if (m.tem_b) { u("geometria.bvx", q[1], t[1], Y(t[2]) - 2, "bvx "); v("geometria.bvy", t[2], q[2], X(t[1]) + 4, "bvy "); }
    }
    if (m.strip) p.add(`<text x="${xd - 16}" y="${Y(0)}">1 m</text>`);
    p.fim(valor, nome);
  }
  // ------------------------------------------------ sapata de divisa com viga de equilíbrio e sapata associada
  function corteConj(div, m, valor, nome) {
    const p = papel(div, 330), W = p.W, f = 0.09 * m.X, x0 = -m.X / 2 - 1.6 * f, x1 = m.X / 2 + 1.2 * f, zb = m.hz + Math.max(0.12 * m.X, 0.8), top = 40, k = Math.min((W - 110) / (x1 - x0), 215 / zb), kz = k;
    const px = (x) => W / 2 + 22 + (x - (x0 + x1) / 2) * k, pz = (z) => top + z * kz, zc = m.hz - m.d, S = (l) => l.map(([x, z]) => `${px(x).toFixed(1)},${pz(z).toFixed(1)}`).join(" "), tg = Math.tan((m.s1 || 0) * Math.PI / 180), g = (x) => zc - tg * x, U = (x) => x - m.X / 2;
    m.camadas.forEach((c, i) => { const a = i ? c.z_topo : 0, b = Math.min(c.z_base, zb); if (a < zb) p.add(`<polygon points="${S([[x0, a], [x1, a], [x1, b], [x0, b]])}" fill="${Vista3D.SOLOS[i % 6]}" stroke="#a58a55" stroke-width=".6"/><text x="${px(x1) - 4}" y="${pz(b) - 5}" text-anchor="end">${c.nome.replace(/[<&]/g, "")}</text>`); });
    if (zc > 1e-9 || tg) p.add(`<polygon points="${S([[x0, Math.min(0, g(x0)) - 0.01], [x1, Math.min(0, g(x1)) - 0.01], [x1, g(x1)], [x0, g(x0)]])}" fill="#fff"/><line x1="${px(x0)}" y1="${pz(0)}" x2="${px(x1)}" y2="${pz(0)}" stroke="#2e7d32" stroke-dasharray="6 4"/>`);
    p.add(`<line x1="${px(x0)}" y1="${pz(g(x0))}" x2="${px(x1)}" y2="${pz(g(x1))}" stroke="#5d4037" stroke-width="1.8"/>`);
    const ret = (a, b, h0, h1, est) => p.add(`<polygon points="${S([[a, m.hz - h0], [b, m.hz - h0], [b, m.hz - h1], [a, m.hz - h1]])}" ${est}/>`), conc = 'fill="#c9ccd1" stroke="#6a1b7a" stroke-width="1.6"';
    m.pilares.forEach((q, i) => { ret(q.x - q.cx / 2, q.x + q.cx / 2, m.hc, m.d + 0.32, 'fill="#e6e8eb" stroke="#6a1b7a"'); p.add(`<text x="${px(q.x)}" y="${pz(zc - 0.32) - 5}" text-anchor="middle">P${i + 1}</text>`); });
    if (m.viga) ret(U(m.viga[0]), U(m.viga[1]), 0, m.hv, 'fill="#b7bcc4" stroke="#6a1b7a" stroke-width="1.6"');
    m.sapatas.forEach((q) => ret(U(q.x0), U(q.x1), 0, q.t, m.viga ? 'fill="#c9ccd1" fill-opacity=".75" stroke="#6a1b7a" stroke-width="1.6"' : conc));
    if (m.conj === "divisa") p.add(`<line x1="${px(-m.X / 2)}" y1="${pz(zc - 0.4)}" x2="${px(-m.X / 2)}" y2="${pz(zb)}" stroke="#c62828" stroke-width="1.4" stroke-dasharray="9 3 2 3"/><text x="${px(-m.X / 2) - 4}" y="${pz(zb) - 6}" text-anchor="end" fill="#c62828">divisa</text>`);
    if (m.na < zb) { p.add(`<line x1="${px(x0)}" y1="${pz(m.na)}" x2="${px(x1)}" y2="${pz(m.na)}" stroke="#1565c0" stroke-width="1.4" stroke-dasharray="7 4"/>`); p.caixa("agua.na", px(x1) - 34, pz(m.na), "NA "); }
    const zf = pz(m.hz), xe = px(-m.X / 2) - 18, um = m.sapatas.length === 1;
    p.guia(px(-m.X / 2), zf, xe - 62, zf); p.linha(xe, pz(zc), xe, zf); p.caixa("fundacao.d", xe, (pz(zc) + zf) / 2, "d ");
    p.guia(px(x0), pz(0), xe - 62, pz(0)); p.linha(xe - 58, pz(0), xe - 58, zf); p.caixa("fundacao.hz", xe - 58, zf - 14, "hz ");
    const xd = px(m.X / 2) + 12, v = (id, x, h, r) => { p.linha(x, pz(m.hz - h), x, zf); p.caixa(id, x + 4, (pz(m.hz - h) + zf) / 2, r); };
    if (um) v("geometria.t", xd, m.sapatas[0].t, "t "); else { v("geometria.t1", px(U(m.sapatas[0].x1)) + 10, m.sapatas[0].t, "t1 "); v("geometria.t2", xd, m.sapatas[1].t, "t2 "); }
    if (m.viga) { const x = px((m.pilares[0].x + m.pilares[1].x) / 2) + 14; v("geometria.hv", x, m.hv, "hv "); }
    const u = (id, a, b, y, r) => { p.guia(px(a), zf, px(a), y + 4); p.guia(px(b), zf, px(b), y + 4); p.linha(px(a), y, px(b), y); p.caixa(id, px((a + b) / 2), y, r); }, q1 = m.pilares[0], q2 = m.pilares[1];
    u("geometria.l", q1.x, q2.x, zf + 22, "l ");
    if (um) { u("geometria.ax", -m.X / 2, q1.x - q1.cx / 2, zf + 46, "ax "); u("geometria.bx", q2.x + q2.cx / 2, m.X / 2, zf + 46, "bx "); p.add(`<text x="${px(0)}" y="${zf + 50}" text-anchor="middle">x = ${br(m.X)}</text>`); }
    else { u("geometria.x1", U(m.sapatas[0].x0), U(m.sapatas[0].x1), zf + 46, "x1 "); u("geometria.x2", U(m.sapatas[1].x0), U(m.sapatas[1].x1), zf + 46, "x2 "); }
    p.fim(valor, nome);
  }
  function plantaConj(div, m, valor, nome) {
    const p = papel(div, 300), W = p.W, k = Math.min((W - 170) / m.X, 190 / m.Y), X = (x) => W / 2 + x * k, Y = (y) => 135 + y * k, U = (x) => x - m.X / 2;
    const ret = (a, b, h, est) => p.add(`<rect x="${X(a)}" y="${Y(-h / 2)}" width="${(b - a) * k}" height="${h * k}" ${est}/>`);
    m.sapatas.forEach((q) => ret(U(q.x0), U(q.x1), q.y, 'fill="#eceef1" stroke="#6a1b7a" stroke-width="1.8"'));
    if (m.viga) ret(U(m.viga[0]), U(m.viga[1]), m.bv, 'fill="#d5d8dd" stroke="#6a1b7a"');
    m.pilares.forEach((q) => ret(q.x - q.cx / 2, q.x + q.cx / 2, q.cy, 'fill="#aeb3bb" stroke="#222"'));
    const u = (id, a, c, y, r) => { p.linha(X(a), y, X(c), y); p.caixa(id, X((a + c) / 2), y, r); }, v = (id, h, x, r) => { p.linha(x, Y(-h / 2), x, Y(h / 2)); p.caixa(id, x, Y(0), r); };
    const [a, b] = m.pilares, t = Y(-m.Y / 2) - 14, f = Y(m.Y / 2) + 18, um = m.sapatas.length === 1;
    if (m.conj === "divisa") { p.add(`<line x1="${X(-m.X / 2)}" y1="${Y(-m.Y / 2) - 26}" x2="${X(-m.X / 2)}" y2="${Y(m.Y / 2) + 26}" stroke="#c62828" stroke-width="1.4" stroke-dasharray="9 3 2 3"/>`); u("geometria.ax", -m.X / 2, a.x - a.cx / 2, f, "ax "); }
    u("geometria.cx1", a.x - a.cx / 2, a.x + a.cx / 2, t, "cx1 "); u("geometria.cx2", b.x - b.cx / 2, b.x + b.cx / 2, t, "cx2 ");
    v("geometria.cy1", a.cy, X(a.x + a.cx / 2) + 34, "cy1 "); v("geometria.cy2", b.cy, X(b.x - b.cx / 2) - 34, "cy2 ");
    if (um) v("geometria.y", m.Y, X(m.X / 2) + 34, "y "); else { v("geometria.y1", m.sapatas[0].y, X(-m.X / 2) - 34, "y1 "); v("geometria.y2", m.sapatas[1].y, X(m.X / 2) + 34, "y2 "); }
    if (m.viga) v("geometria.bv", m.bv, X((a.x + b.x) / 2), "bv ");
    p.fim(valor, nome);
  }
  // diagramas de V e M da viga (ou da sapata na direção x), com os valores de cálculo
  function diagramas(div, ds) {
    const W = Math.max(260, div.clientWidth), H = 120, br1 = (v) => Number(v).toLocaleString("pt-BR", { maximumFractionDigits: 1, minimumFractionDigits: 1 }), cores = ["#155a8a", "#b3261e", "#1b7a3d", "#8a5a00", "#6a1b7a"]; let s = "";
    [["V", "Força cortante Vd (kN)", 1], ["M", "Momento Md (kN·m), do lado tracionado", 1]].forEach(([q, t], j) => {
      const y0 = j * (H + 24) + 22, todos = ds.flatMap((d) => d[q]), mx = Math.max(...todos, 0), mn = Math.min(...todos, 0), L = Math.max(...ds[0].x), amp = mx - mn || 1, sg = q === "M" ? 1 : -1;
      const X = (x) => 12 + x / L * (W - 24), lo = sg > 0 ? mn : -mx, Y = (v) => y0 + 12 + (sg * v - lo) / amp * (H - 24);
      s += `<text x="4" y="${y0 - 2}">${t}</text><line x1="12" y1="${Y(0)}" x2="${W - 12}" y2="${Y(0)}" stroke="#222"/>`;
      ds.forEach((d, i) => { s += `<path d="${d.x.map((x, n) => `${n ? "L" : "M"}${X(x).toFixed(1)} ${Y(d[q][n]).toFixed(1)}`).join("")}" fill="none" stroke="${cores[i % 5]}" stroke-width="1.5"/>`; });
      for (const alvo of [mx, mn]) if (Math.abs(alvo) > 1e-3 * amp) { const d = ds.find((e) => e[q].includes(alvo)), x = X(d.x[d[q].indexOf(alvo)]); s += `<text x="${Math.min(W - 30, Math.max(30, x))}" y="${Y(alvo) + (sg * alvo > 0 ? 11 : -3)}" text-anchor="middle" font-weight="600">${br1(alvo)}</text>`; }
    });
    div.innerHTML = `<svg viewBox="0 0 ${W} ${2 * H + 60}" width="${W}" height="${2 * H + 60}" font-family="Segoe UI,Arial" font-size="11" role="img" aria-label="Diagramas de força cortante e momento">${s}</svg>`;
  }
  return { corte: (d, m, v, n) => (m.conj ? corteConj : corte)(d, m, v, n), planta: (d, m, v, n) => (m.conj ? plantaConj : planta)(d, m, v, n), diagramas };
})();
