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
  return { corte, planta };
})();
