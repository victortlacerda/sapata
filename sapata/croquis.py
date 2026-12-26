"""Figuras da memória (PNG): corte, planta, tensões no solo, recalque, armadura, punção e vista 3D."""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402

from . import solidos as S  # noqa: E402

plt.rcParams.update({"font.family": "Times New Roman", "mathtext.fontset": "stix", "font.size": 10})
SOLOS = ("#f6dd8a", "#dcb98a", "#c9d3a0", "#d9c3d6", "#b9cfd9", "#e6c4b0")
CONC, TERRA, AGUA, COTA = "#b8bcc2", "#c62828", "#1565c0", "#1b7a3d"


def br(v, casas=2):
    if v is None:
        return "–"
    t = f"{v:.{casas}f}"
    if t.startswith("-") and not t.strip("-0."):
        t = t[1:]
    return t.replace(".", ",").replace("-", "−")


def _cota(ax, a, b, texto, rot=0, dx=0.0, dy=0.0):
    ax.annotate("", a, b, annotation_clip=False, arrowprops=dict(arrowstyle="<->", color=COTA, lw=0.9, shrinkA=0, shrinkB=0))
    ax.text((a[0] + b[0]) / 2 + dx, (a[1] + b[1]) / 2 + dy, texto, color=COTA, fontsize=9, rotation=rot, ha="center", va="center",
            bbox=dict(facecolor="white", edgecolor="none", pad=0.8, alpha=0.85), zorder=9)


def _salvar(fig, arq):
    fig.savefig(arq, dpi=190, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return str(arq)


def _solo(ax, c, x0, x1, zb):
    """Camadas até zb e terrenos original e acabado; z para baixo a partir do terreno original."""
    zc, tg = c["hz"] - c["d"], math.tan(math.radians(c["s1"]))
    for i, cm in enumerate(c["camadas"]):
        a, b = cm["z_topo"], min(cm["z_base"], zb)
        if a >= zb:
            break
        ax.fill_between([x0, x1], a, b, color=SOLOS[i % 6], lw=0, zorder=1)
        ax.plot([x0, x1], [b, b], color="#8a6d3b", lw=0.6, zorder=2)
        ax.text(x1 + 0.02 * (x1 - x0), (a + b) / 2, f"{cm['nome']}\nγ = {br(cm['gamma'], 1)} kN/m³\nφ′ = {br(cm['phi'], 1)}°; c′ = {br(cm['c'], 1)} kPa", fontsize=8, va="center")
    if zc > 0 or tg:
        ax.fill([x0, x1, x1, x0], [-9, -9, zc - tg * x1, zc - tg * x0], color="white", zorder=2.5)
        ax.plot([x0, x1], [0, 0], color="#2e7d32", ls="--", lw=1, zorder=3)
        ax.text(x0, 0, " terreno original", color="#2e7d32", fontsize=8, va="bottom", zorder=4)
    ax.plot([x0, x1], [zc - tg * x0, zc - tg * x1], color="#5d4037", lw=1.6, zorder=3)
    if c["na"] < zb:
        ax.plot([x0, x1], [c["na"]] * 2, color=AGUA, ls=(0, (6, 3)), lw=1.1, zorder=5)
        ax.text(x1, c["na"], f"NA {br(c['na'])} m ", color=AGUA, fontsize=8, ha="right", va="bottom", zorder=6)


def corte(c, m, arq):
    L, t, hz = m["X"], m["t"], c["hz"]
    x0, x1, zb, zc = -L * 0.95, L * 0.95, hz + max(0.55 * L, 0.8), hz - c["d"]
    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    _solo(ax, c, x0, x1, zb)
    p = S.caixa(m["pilar"])
    topo = zc - 0.45
    ax.fill([p[0], p[1], p[1], p[0]], [hz - t, hz - t, topo, topo], facecolor="#dfe2e6", edgecolor="black", lw=1, zorder=4)
    for b in m["blocos"]:
        u, v = S.caixa(b["a"]), S.caixa(b["b"])
        ax.fill([u[0], u[1], v[1], v[0]], [hz - b["h0"], hz - b["h0"], hz - b["h1"], hz - b["h1"]], facecolor=CONC, edgecolor="black", lw=1.2, zorder=4)
    d = 0.07 * L
    _cota(ax, (-L / 2, hz + 1.6 * d), (L / 2, hz + 1.6 * d), br(L))
    _cota(ax, (L / 2 + d, hz - m["tb"]), (L / 2 + d, hz), f"t = {br(m['tb'])}", dx=2.2 * d)
    if len(m["blocos"]) > 1:
        _cota(ax, (L / 2 + d, hz - t), (L / 2 + d, hz - m["tb"]), f"tv = {br(t - m['tb'])}", dx=2.4 * d)
    _cota(ax, (-L / 2 - d, zc), (-L / 2 - d, hz), f"d = {br(c['d'])}", rot=90)
    if zc > 0:
        _cota(ax, (-L / 2 - 3.2 * d, 0), (-L / 2 - 3.2 * d, hz), f"hz = {br(hz)}", rot=90)
    ax.annotate("", (m["px"], topo), (m["px"], topo - 0.35), arrowprops=dict(arrowstyle="-|>", color=TERRA, lw=1.6))
    ax.text(m["px"] + 0.03 * L, topo - 0.25, "N", color=TERRA)
    ax.set(xlim=(x0, x1), ylim=(zb, topo - 0.45))
    ax.set_aspect("equal")
    ax.axis("off")
    return _salvar(fig, arq)


def _forma(ax, f, **k):
    q = plt.Circle(f[1:3], f[3], **k) if f[0] == "circ" else plt.Rectangle((f[1], f[3]), f[2] - f[1], f[4] - f[3], **k)
    ax.add_patch(q)
    return q


def _planta(ax, m, cotas=True):
    X, Y = m["X"], m["Y"]
    _forma(ax, m["base"], facecolor="#eceef1", edgecolor="black", lw=1.3)
    if len(m["blocos"]) > 1:
        _forma(ax, m["topo"], facecolor="#d5d8dd", edgecolor="black", lw=0.9)
    _forma(ax, m["pilar"], facecolor="#8f959e", edgecolor="black", lw=1)
    if cotas:
        e = 0.09 * max(X, Y)
        p = S.caixa(m["pilar"])
        _cota(ax, (-X / 2, Y / 2 + e), (X / 2, Y / 2 + e), br(X))
        _cota(ax, (X / 2 + e, -Y / 2), (X / 2 + e, Y / 2), "1,00 (faixa)" if m["strip"] else br(Y), rot=90)
        _cota(ax, (p[0], -Y / 2 - e), (p[1], -Y / 2 - e), br(p[1] - p[0]), dy=-0.8 * e)
        if not m["strip"]:
            _cota(ax, (-X / 2 - e, p[2]), (-X / 2 - e, p[3]), br(p[3] - p[2]), rot=90, dx=-0.8 * e)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.autoscale_view()
    if not ax.yaxis_inverted():
        ax.invert_yaxis()                                       # como no GEO5: +y para baixo na planta


def _eixos(ax, m):
    r = 0.22 * max(m["X"], m["Y"])
    for dx, dy, n in ((r, 0, "x"), (0, r, "y")):
        ax.annotate("", (m["px"] + dx, m["py"] + dy), (m["px"], m["py"]), arrowprops=dict(arrowstyle="-|>", color="black", lw=1))
        ax.text(m["px"] + 1.12 * dx, m["py"] + 1.12 * dy, n)


def planta(m, arq):
    fig, ax = plt.subplots(figsize=(5, 4.2))
    _planta(ax, m)
    _eixos(ax, m)
    return _salvar(fig, arq)


def base(c, r, arq):
    """Área efetiva e resultante da carga crítica."""
    b, m = r["critica_v"], r["modelo"]
    k = b["cap"]
    fig, ax = plt.subplots(figsize=(5, 4.2))
    _planta(ax, m, cotas=False)
    if not m["circular"]:
        X, Y = m["X"], m["Y"]
        x0 = b["ex"] - k["bx"] / 2
        y0 = (b["ey"] if not m["strip"] else 0) - k["by"] / 2
        ax.add_patch(plt.Rectangle((x0, y0), k["bx"], k["by"], facecolor="#2e7d3233", edgecolor=COTA, hatch="//", lw=1))
        _cota(ax, (x0, Y / 2 + 0.08 * X), (x0 + k["bx"], Y / 2 + 0.08 * X), br(k["bx"]))
        _cota(ax, (X / 2 + 0.08 * X, y0), (X / 2 + 0.08 * X, y0 + k["by"]), br(k["by"]), rot=90)
    ax.plot(b["ex"], 0 if m["strip"] else b["ey"], "o", color=TERRA, ms=6, zorder=9)
    ax.text(b["ex"] + 0.03 * m["X"], (0 if m["strip"] else b["ey"]) + 0.03 * m["Y"], "V", color=TERRA, zorder=9)
    ax.autoscale_view()
    ax.margins(0.02)
    return _salvar(fig, arq)


def recalque(c, r, arq):
    x = r["critica_s"]["rec"]
    p, n = x["perfil"], x["perfil"]["n"]
    z = np.array(p["z"])
    k = min(len(z), int(n * 1.15) + 2)
    fig, ax = plt.subplots(figsize=(5.6, 4.6))
    sz, so, li = (np.array(p[q])[:k] for q in ("sz", "sor", "lim"))
    ax.fill_betweenx(z[:n], 0, sz[:n], color="#9ccc65", alpha=0.6, lw=0, label="zona considerada no recalque")
    ax.plot(sz, z[:k], color="#2e7d32", lw=1.4, label="acréscimo σz")
    ax.plot(so, z[:k], color="#5d4037", lw=1.1, label="geostática σor")
    ax.plot(li, z[:k], color=TERRA, lw=1, ls="--", label="limite da zona de influência")
    ax.axhline(x["zona"], color="black", lw=0.8, ls=":")
    ax.text(ax.get_xlim()[1], x["zona"], f"z = {br(x['zona'])} m ", ha="right", va="bottom", fontsize=9)
    ax.set(xlabel="Tensão vertical (kPa)", ylabel="Profundidade abaixo do fundo da sapata (m)")
    ax.set_ylim(z[k - 1], 0)
    ax.set_xlim(left=0)
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(alpha=0.25)
    return _salvar(fig, arq)


def armadura(c, r, arq):
    m, ar, f = r["modelo"], c["armadura"], r["critica_c"]["conc"]["flexao"]
    fig, ax = plt.subplots(figsize=(5.4, 4.2))
    _planta(ax, m, cotas=False)
    cb = ar["cob_x"] / 1000

    def meia(u, larg):                                          # meia corda da barra (círculo) ou meio lado
        return math.sqrt(max((m["X"] / 2) ** 2 - u * u, 0)) if m["circular"] else larg / 2
    Y, X = m["Y"], m["X"]
    for u in np.linspace(-Y / 2 + cb, Y / 2 - cb, ar["nx"]):
        a = meia(u, X) - cb
        if a > 0:
            ax.plot([-a, a], [u, u], color="#b71c1c", lw=1)
    if "y" in f:
        for u in np.linspace(-X / 2 + cb, X / 2 - cb, ar["ny"]):
            a = meia(u, Y) - cb
            if a > 0:
                ax.plot([u, u], [-a, a], color="#0d47a1", lw=1)
        ax.text(0, -Y / 2 - 0.05 * X, f"y: {ar['ny']} φ {br(ar['phi_y'], 1)} mm", color="#0d47a1", ha="center")
    ax.text(0, Y / 2 + 0.09 * X, f"x: {ar['nx']} φ {br(ar['phi_x'], 1)} mm", color="#b71c1c", ha="center")
    ax.autoscale_view()
    ax.margins(0.02)
    return _salvar(fig, arq)


def puncao(r, arq):
    p, m = r["critica_p"]["conc"]["puncao"], r["modelo"]
    if not p or not p["critica"]:
        return None
    fig, ax = plt.subplots(figsize=(5, 4.2))
    _planta(ax, m, cotas=False)
    for s in p["secoes"]:
        P = s["pts"] + s["pts"][:1]
        cr = s is p["critica"]
        ax.plot(*zip(*P), color=TERRA if cr else "#777777", lw=1.6 if cr else 0.7, ls="-" if cr else "--")
    ax.text(0, m["Y"] / 2 + 0.09 * m["X"], f"contorno crítico a = {br(p['critica']['a'])} m, u = {br(p['critica']['u'])} m", color=TERRA, ha="center")
    ax.autoscale_view()
    ax.margins(0.02)
    return _salvar(fig, arq)


def vista3d(c, m, arq):
    """Solo cortado no plano do pilar, com a metade da frente da sapata à mostra."""
    def pol(f, yc, n=24):
        if f[0] == "ret":
            y1 = min(f[4], yc)
            return [(f[1], f[3]), (f[2], f[3]), (f[2], y1), (f[1], y1)]
        a = math.asin(max(-1.0, min(1.0, (yc - f[2]) / f[3])))
        return [(f[1] + f[3] * math.cos(t), f[2] + f[3] * math.sin(t)) for t in np.linspace(math.pi - a, 2 * math.pi + a, n)]
    vira = lambda f: ("ret", f[1], f[2], -f[4], -f[3]) if f[0] == "ret" else ("circ", f[1], -f[2], f[3])  # noqa: E731   (+y para o observador)
    m = {**m, "py": -m["py"], "pilar": vira(m["pilar"]), "blocos": [{**b, "a": vira(b["a"]), "b": vira(b["b"])} for b in (m.get("pecas") or m["blocos"])]}
    L, yc, d = m.get("L3") or max(m["X"], m["Y"]), m["py"], c["d"]
    x0, x1, yb, pr = -m["X"] / 2 - 0.5 * L, m["X"] / 2 + 0.5 * L, m["Y"] / 2 + 0.5 * L, 0.8 * L
    tg = math.tan(math.radians(c["s1"]))
    h = lambda x: d + tg * x  # noqa: E731
    fig = plt.figure(figsize=(6.4, 4.8))
    ax = fig.add_subplot(projection="3d", computed_zorder=False)
    z = [0]

    def face(p, cor, borda="#8a6d3b", lw=0.6):
        z[0] += 1
        ax.add_collection3d(Poly3DCollection([p], facecolor=cor, edgecolor=borda, linewidth=lw, zorder=z[0]))
    face([(x0, yc, h(x0)), (x1, yc, h(x1)), (x1, yb, h(x1)), (x0, yb, h(x0))], "#efe0a8")
    face([(x0, yc, -pr), (x0, yb, -pr), (x0, yb, h(x0)), (x0, yc, h(x0))], "#d8c48c")
    for i, cm in enumerate(c["camadas"]):
        a, b = (c["hz"] - cm["z_topo"] if i else 1e6), max(c["hz"] - cm["z_base"], -pr)
        if a > -pr and b < max(h(x0), h(x1)):
            face([(x0, yc, min(a, h(x0))), (x1, yc, min(a, h(x1))), (x1, yc, min(b, h(x1))), (x0, yc, min(b, h(x0)))], SOLOS[i % 6])
    topo = d + 0.35 * L
    if m.get("pecas"):
        blocos = [{**b, "h1": topo} if b.get("pil") else b for b in m["blocos"]]
    else:
        blocos = m["blocos"] + [S.bloco(m["t"], topo, m["pilar"])]
    for bl in blocos:
        A, B = pol(bl["a"], yc), pol(bl["b"], yc)
        cor, n = "#e4e6ea" if bl["h1"] == topo else CONC, len(A)
        bd = "#8a9099" if bl["a"][0] == "circ" else "black"
        for i in range(n - 1):
            j = i + 1
            nx, ny = A[j][1] - A[i][1], -(A[j][0] - A[i][0])
            if -0.5 * nx - 0.85 * ny > 1e-9:                     # voltada para o observador (esquerda e frente)
                face([(*A[i], bl["h0"]), (*A[j], bl["h0"]), (*B[j], bl["h1"]), (*B[i], bl["h1"])], cor, bd, 0.3 if bd != "black" else 0.9)
        if bl["a"][0] == "ret":
            face([(*A[3], bl["h0"]), (*A[0], bl["h0"]), (*B[0], bl["h1"]), (*B[3], bl["h1"])], "#9da2aa", "black", 0.9)
        face([(*p, bl["h1"]) for p in B], cor, "black", 0.7)
    z[0] += 1
    for u in ([p["x"] for p in m["pilares"]] if m.get("pecas") else [m["px"]]):
        ax.quiver(u, m["py"], topo + 0.45 * L, 0, 0, -0.42 * L, color=TERRA, zorder=z[0] + 1)
    ax.set(xlim=(x0, x1), ylim=(-m["Y"] / 2, yb), zlim=(-pr, topo + 0.45 * L))
    ax.set_box_aspect((x1 - x0, yb + m["Y"] / 2, pr + topo + 0.45 * L), zoom=1.25)
    ax.view_init(elev=24, azim=-120)
    ax.axis("off")
    return _salvar(fig, arq)


def tudo(c, r, pasta):
    pasta, m = Path(pasta), r["modelo"]
    f = {"corte": corte(c, m, pasta / "fig_corte.png"), "planta": planta(m, pasta / "fig_planta.png"), "3d": vista3d(c, m, pasta / "fig_3d.png")}
    if not r["fora"]:
        f.update(base=base(c, r, pasta / "fig_base.png"), recalque=recalque(c, r, pasta / "fig_recalque.png"), armadura=armadura(c, r, pasta / "fig_armadura.png"),
                 puncao=puncao(r, pasta / "fig_puncao.png"))
    return f
