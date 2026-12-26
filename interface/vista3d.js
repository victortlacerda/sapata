// Vista 3D da sapata, no estilo da do GEO5: o solo aparece cortado no plano do pilar e a metade da frente da sapata fica
// à mostra. Canvas 2D com projeção própria, sem biblioteca. Vista3D.desenhar(canvas, modelo).
"use strict";
(function () {
  const SOLOS = ["#f6dd8a", "#dcb98a", "#c9d3a0", "#d9c3d6", "#b9cfd9", "#e6c4b0"];
  const st = { giro: 32, altura: 26, zoom: 1, m: null, cv: null }, rad = (g) => g * Math.PI / 180;
  function desenhar(cv, m) {
    if (!st.cv) {
      st.cv = cv; let ant = null;
      cv.addEventListener("pointerdown", (e) => { ant = [e.clientX, e.clientY]; cv.setPointerCapture(e.pointerId); });
      cv.addEventListener("pointermove", (e) => { if (!ant) return; st.giro = Math.max(-75, Math.min(75, st.giro + (e.clientX - ant[0]) * 0.4)); st.altura = Math.max(2, Math.min(80, st.altura + (e.clientY - ant[1]) * 0.4)); ant = [e.clientX, e.clientY]; render(); });
      cv.addEventListener("pointerup", () => { ant = null; });
      cv.addEventListener("wheel", (e) => { e.preventDefault(); st.zoom = Math.max(0.5, Math.min(5, st.zoom * (e.deltaY < 0 ? 1.1 : 0.9))); render(); }, { passive: false });
      cv.addEventListener("dblclick", () => { Object.assign(st, { giro: 32, altura: 26, zoom: 1 }); render(); });
      new ResizeObserver(render).observe(cv);
    }
    st.m = m; render();
  }
  // metade da frente (y ≤ yc) de uma seção, em sentido anti-horário vista de cima, com o mesmo número de pontos para a mesma forma
  function metade(f, yc) {
    if (f[0] === "ret") { const y1 = Math.min(f[4], yc); return [[f[1], f[3]], [f[2], f[3]], [f[2], y1], [f[1], y1]]; }
    const s = Math.max(-1, Math.min(1, (yc - f[2]) / f[3])), a = Math.asin(s), n = 28, P = [];
    for (let i = 0; i <= n; i++) { const t = Math.PI - a + (Math.PI + 2 * a) * i / n; P.push([f[1] + f[3] * Math.cos(t), f[2] + f[3] * Math.sin(t)]); }
    return P;
  }
  function render() {
    let m = st.m, cv = st.cv; if (!m || !cv.clientWidth) return;
    const W = cv.clientWidth, Hh = cv.clientHeight, dpr = window.devicePixelRatio || 1; cv.width = W * dpr; cv.height = Hh * dpr;
    const g = cv.getContext("2d"); g.scale(dpr, dpr); g.lineJoin = "round";
    const vira = (f) => f[0] === "ret" ? ["ret", f[1], f[2], -f[4], -f[3]] : ["circ", f[1], -f[2], f[3]];      // +y das cargas aponta para o observador
    const vb = (b) => ({ ...b, a: vira(b.a), b: vira(b.b) });
    m = m.conj ? { ...m, py: -m.py, fixos: m.fixos.map(vb), porx: m.porx.map((p) => p.map(vb)) } : { ...m, py: -m.py, pilar: vira(m.pilar), blocos: m.blocos.map(vb) };
    const L = m.L3 || Math.max(m.X, m.Y), x0 = -m.X / 2 - 0.55 * L, x1 = m.X / 2 + 0.55 * L, yb = m.Y / 2 + 0.55 * L, yc = m.py, prof = 0.8 * L;
    const c = Math.cos(rad(st.giro)), s = Math.sin(rad(st.giro)), ca = Math.cos(rad(st.altura)), sa = Math.sin(rad(st.altura));
    const P = ([x, y, h]) => [x * c - y * s, -h * ca - (y * c + x * s) * sa];        // câmera na frente (y negativo) e acima
    const cam = [-s * ca, -c * ca, sa];                                              // da cena para a câmera
    const F = [], put = (pts, cor, borda, lw = 1) => F.push({ p: pts.map(P), cor, borda, lw });
    const topo = m.d, tg = Math.tan(rad(m.s1 || 0)), alt = (x) => topo + tg * x;
    put([[x0, yc, alt(x0)], [x1, yc, alt(x1)], [x1, yb, alt(x1)], [x0, yb, alt(x0)]], "#efe0a8", "#8a6d3b");
    const lado = s > 0 ? x0 : x1; put([[lado, yc, -prof], [lado, yb, -prof], [lado, yb, alt(lado)], [lado, yc, alt(lado)]], "#d8c48c", "#8a6d3b");
    m.camadas.forEach((cm, i) => {
      const a = i ? m.hz - cm.z_topo : 1e6, b = Math.max(m.hz - cm.z_base, -prof); if (a <= -prof || b >= Math.max(alt(x0), alt(x1))) return;
      put([[x0, yc, Math.min(a, alt(x0))], [x1, yc, Math.min(a, alt(x1))], [x1, yc, Math.min(b, alt(x1))], [x0, yc, Math.min(b, alt(x0))]], SOLOS[i % 6], "#8a6d3b", 0.7);
    });
    const agua = m.hz - m.na; if (agua > -prof && agua < topo) put([[x0, yc, agua], [x1, yc, agua]], null, "#1565c0", 1.6);
    const topoPilar = topo + 0.35 * L;
    const blocos = m.conj ? [...m.fixos, ...(s > 0 ? [...m.porx].reverse() : m.porx).flat().map((b) => b.pil ? { ...b, h1: topoPilar } : b)]        // peças separadas em x: a mais distante primeiro
      : [...m.blocos, { h0: m.t, h1: topoPilar, a: m.pilar, b: m.pilar, pil: true }];
    for (const b of blocos) {                                                        // de baixo para cima: o de cima encobre o de baixo
      const A = metade(b.a, yc), B = metade(b.b, yc), n = A.length, cor = b.pil ? "#e9ebee" : "#c3c7cd";
      const faces = [B.map((p) => [...p, b.h1])];
      A.forEach((p, i) => { const q = (i + 1) % n; faces.push([[...p, b.h0], [...A[q], b.h0], [...B[q], b.h1], [...B[i], b.h1]]); });
      const borda = b.a[0] === "circ" ? "#9aa0a8" : "#3b1d52";
      faces.forEach((f, i) => {
        const u = f[1].map((v, k) => v - f[0][k]), w = f[f.length - 1].map((v, k) => v - f[0][k]);
        const nn = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]], lg = Math.hypot(...nn) || 1, v = (nn[0] * cam[0] + nn[1] * cam[1] + nn[2] * cam[2]) / lg;
        if (v > 1e-6) put(f, i ? tom(cor, 0.72 + 0.28 * Math.max(0, (-nn[1] * 0.8 + nn[0] * 0.35) / lg)) : cor, borda, b.a[0] === "circ" ? 0.4 : 1.2);
      });
    }
    const T = F.flatMap((f) => f.p), X = T.map((p) => p[0]), Y = T.map((p) => p[1]), ax = Math.min(...X), bx = Math.max(...X), ay = Math.min(...Y) - 0.12 * L, by = Math.max(...Y);
    const k = st.zoom * Math.min((W - 24) / (bx - ax), (Hh - 24) / (by - ay)), S = ([x, y]) => [W / 2 + (x - (ax + bx) / 2) * k, Hh / 2 + (y - (ay + by) / 2) * k];
    for (const f of F) { g.beginPath(); f.p.forEach((p, i) => { const [x, y] = S(p); i ? g.lineTo(x, y) : g.moveTo(x, y); }); if (f.cor) { g.closePath(); g.fillStyle = f.cor; g.fill(); } g.strokeStyle = f.borda; g.lineWidth = f.lw; g.stroke(); }
    g.font = "11px Segoe UI, Arial";
    const seta = (a, b, t, cor) => { const p = S(P(a)), q = S(P(b)), an = Math.atan2(q[1] - p[1], q[0] - p[0]); g.strokeStyle = g.fillStyle = cor; g.lineWidth = 1.6; g.beginPath(); g.moveTo(...p); g.lineTo(...q); g.stroke(); g.beginPath(); g.moveTo(...q); g.lineTo(q[0] - 9 * Math.cos(an - 0.4), q[1] - 9 * Math.sin(an - 0.4)); g.lineTo(q[0] - 9 * Math.cos(an + 0.4), q[1] - 9 * Math.sin(an + 0.4)); g.fill(); g.fillText(t, q[0] + 6, q[1] - 3); };
    const o = [m.conj ? m.pilares[0].x : m.px, m.py, topoPilar];
    if (m.conj) m.pilares.forEach((p, i) => seta([p.x, o[1], topoPilar + 0.3 * L], [p.x, o[1], topoPilar], "N" + (i + 1), "#c62828")); else seta([o[0], o[1], topoPilar + 0.3 * L], o, "N", "#c62828");
    seta(o, [o[0] + 0.32 * L, o[1], o[2]], "x", "#111"); seta(o, [o[0], o[1] - 0.32 * L, o[2]], "y", "#111");
  }
  const tom = (hex, f) => "#" + [1, 3, 5].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * f).toString(16).padStart(2, "0")).join("");
  window.Vista3D = { desenhar, SOLOS };
})();
