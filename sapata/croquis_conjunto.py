"""Figuras da memória da sapata de divisa com viga de equilíbrio e da sapata associada."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from . import conjunto as K, croquis as Q, solidos as S
from .croquis import AGUA, CONC, COTA, TERRA, _cota, _salvar, _solo, br, plt  # noqa: F401

ACO, ACO2 = "#b71c1c", "#0d47a1"
CORES = ("#155a8a", "#b3261e", "#1b7a3d", "#8a5a00", "#6a1b7a")


def _ret(ax, a, b, y0, y1, **k):
    ax.fill([a, b, b, a], [y0, y0, y1, y1], **{"edgecolor": "black", "lw": 1.1, **k})


def corte(c, m, arq):
    X, hz, hc = m["X"], c["hz"], m["hc"]
    x0, x1, zb, zc = -0.62 * X, 0.60 * X, hz + max(0.16 * X, 0.9), hz - c["d"]
    u = lambda x: x - X / 2  # noqa: E731
    fig, ax = plt.subplots(figsize=(7.4, 4.6))
    _solo(ax, c, x0, x1, zb)
    topo = zc - 0.4
    for i, p in enumerate(m["pilares"], 1):
        _ret(ax, u(p["x"] - p["cx"] / 2), u(p["x"] + p["cx"] / 2), hz - hc, topo, facecolor="#dfe2e6", zorder=4)
        ax.annotate("", (u(p["x"]), topo), (u(p["x"]), topo - 0.4), arrowprops=dict(arrowstyle="-|>", color=TERRA, lw=1.6))
        ax.text(u(p["x"]) + 0.012 * X, topo - 0.28, f"N{i}", color=TERRA)
    if m["viga"]:
        _ret(ax, u(m["viga"][0]), u(m["viga"][1]), hz, hz - m["hv"], facecolor="#a9afb8", zorder=5)
    for s in m["sapatas"]:
        _ret(ax, u(s["x0"]), u(s["x1"]), hz, hz - s["t"], facecolor=CONC, zorder=6, alpha=0.85 if m["viga"] else 1)
    d = 0.045 * X
    p1, p2 = m["pilares"]
    _cota(ax, (u(p1["x"]), hz + 1.2 * d), (u(p2["x"]), hz + 1.2 * d), f"l = {br(p2['x'] - p1['x'])}")
    if m["forma"] == "divisa":
        for i, s in enumerate(m["sapatas"], 1):
            _cota(ax, (u(s["x0"]), hz + 3 * d), (u(s["x1"]), hz + 3 * d), f"x{i} = {br(s['x1'] - s['x0'])}")
        ax.plot([-X / 2] * 2, [topo - 0.3, zb], color=TERRA, lw=1.3, ls=(0, (9, 3, 2, 3)), zorder=7)
        ax.text(-X / 2 - 0.01 * X, zb, "divisa", color=TERRA, ha="right", va="bottom", fontsize=9, zorder=7)
        _cota(ax, (u(m["sapatas"][0]["x1"]) + 0.6 * d, hz), (u(m["sapatas"][0]["x1"]) + 0.6 * d, hz - m["sapatas"][0]["t"]), f"t1 = {br(m['sapatas'][0]['t'])}", rot=90)
        _cota(ax, (X / 2 + 0.8 * d, hz), (X / 2 + 0.8 * d, hz - m["sapatas"][1]["t"]), f"t2 = {br(m['sapatas'][1]['t'])}", rot=90)
    else:
        _cota(ax, (-X / 2, hz + 3 * d), (X / 2, hz + 3 * d), f"x = {br(X)}")
        _cota(ax, (X / 2 + 0.8 * d, hz), (X / 2 + 0.8 * d, hz - m["sapatas"][0]["t"]), f"t = {br(m['sapatas'][0]['t'])}", rot=90)
    if m["viga"]:
        xm = (u(p1["x"]) + u(p2["x"])) / 2 + d
        _cota(ax, (xm, hz), (xm, hz - m["hv"]), f"hv = {br(m['hv'])}", rot=90)
    _cota(ax, (-X / 2 - 0.9 * d, zc), (-X / 2 - 0.9 * d, hz), f"d = {br(c['d'])}", rot=90)
    if zc > 0:
        _cota(ax, (-X / 2 - 2 * d, 0), (-X / 2 - 2 * d, hz), f"hz = {br(hz)}", rot=90)
    ax.set(xlim=(x0, x1), ylim=(zb, topo - 0.5))
    ax.set_aspect("equal")
    ax.axis("off")
    return _salvar(fig, arq)


def _planta(ax, m):
    u = lambda x: x - m["X"] / 2  # noqa: E731
    for s in m["sapatas"]:
        _ret(ax, u(s["x0"]), u(s["x1"]), -s["y"] / 2, s["y"] / 2, facecolor="#eceef1", lw=1.3)
    if m["viga"]:
        _ret(ax, u(m["viga"][0]), u(m["viga"][1]), -m["bv"] / 2, m["bv"] / 2, facecolor="#d5d8dd", lw=0.9)
    for p in m["pilares"]:
        _ret(ax, u(p["x"] - p["cx"] / 2), u(p["x"] + p["cx"] / 2), -p["cy"] / 2, p["cy"] / 2, facecolor="#8f959e")


def _fim(ax, fig, arq):
    ax.set_aspect("equal")
    ax.axis("off")
    ax.margins(0.03)
    ax.autoscale_view()
    if not ax.yaxis_inverted():
        ax.invert_yaxis()                                           # +y para baixo, como na planta do GEO5
    return _salvar(fig, arq)


def planta(m, arq):
    X, Y = m["X"], m["Y"]
    u = lambda x: x - X / 2  # noqa: E731
    fig, ax = plt.subplots(figsize=(7, 3.8))
    _planta(ax, m)
    e = 0.05 * X
    a, b = m["pilares"]
    for i, p in enumerate((a, b), 1):
        _cota(ax, (u(p["x"] - p["cx"] / 2), -Y / 2 - 0.8 * e), (u(p["x"] + p["cx"] / 2), -Y / 2 - 0.8 * e), f"cx{i} = {br(p['cx'])}", dy=-0.8 * e)
        x = u(p["x"]) + (1 if i == 1 else -1) * (p["cx"] / 2 + e)
        _cota(ax, (x, -p["cy"] / 2), (x, p["cy"] / 2), f"cy{i} = {br(p['cy'])}", dx=(1 if i == 1 else -1) * 1.6 * e)
    y = Y / 2 + 0.9 * e
    if m["forma"] == "divisa":
        s1, s2 = m["sapatas"]
        _cota(ax, (-X / 2 - e, -s1["y"] / 2), (-X / 2 - e, s1["y"] / 2), f"y1 = {br(s1['y'])}", rot=90)
        _cota(ax, (X / 2 + e, -s2["y"] / 2), (X / 2 + e, s2["y"] / 2), f"y2 = {br(s2['y'])}", rot=90)
        for i, s in enumerate((s1, s2), 1):
            _cota(ax, (u(s["x0"]), y), (u(s["x1"]), y), f"x{i} = {br(s['x1'] - s['x0'])}")
        ax.plot([-X / 2] * 2, [-Y / 2 - 1.6 * e, Y / 2 + 1.6 * e], color=TERRA, lw=1.3, ls=(0, (9, 3, 2, 3)))
        ax.text(-X / 2, Y / 2 + 2 * e, "divisa", color=TERRA, ha="center", va="top", fontsize=9)
        ax.text(u(a["x"]), Y / 2 + 2 * e, f"  ax = {br(a['x'] - a['cx'] / 2, 3)}", color=COTA, ha="left", va="top", fontsize=9)
    else:
        _cota(ax, (X / 2 + e, -Y / 2), (X / 2 + e, Y / 2), f"y = {br(Y)}", rot=90)
        _cota(ax, (-X / 2, y), (u(a["x"] - a["cx"] / 2), y), f"ax = {br(a['x'] - a['cx'] / 2)}")
        _cota(ax, (u(a["x"]), y), (u(b["x"]), y), f"l = {br(b['x'] - a['x'])}")
        _cota(ax, (u(b["x"] + b["cx"] / 2), y), (X / 2, y), f"bx = {br(X - b['x'] - b['cx'] / 2)}")
    if m["viga"]:
        x = (u(a["x"]) + u(b["x"])) / 2
        _cota(ax, (x, -m["bv"] / 2), (x, m["bv"] / 2), f"bv = {br(m['bv'])}", dx=1.6 * e)
    return _fim(ax, fig, arq)


def vista3d(c, m, arq):
    D = K.desenho(m)
    pecas = D["fixos"] + [b for g in reversed(D["porx"]) for b in g]       # o observador está à esquerda: a peça mais distante primeiro
    return Q.vista3d(c, {**D, "blocos": pecas, "pecas": pecas, "pilar": S.ret(0, 0, 0, 0)}, arq)


def estatica(m, q, arq):
    """Esquema de forças da sapata de divisa com viga de equilíbrio, em valores característicos."""
    fig, ax = plt.subplots(figsize=(6.8, 2.9))
    l, e = q["l"], q["e"]
    h = 0.09 * l
    ax.add_patch(plt.Rectangle((-m["p1"], 0), l + m["p1"], h, facecolor="#d5d8dd", edgecolor="black", lw=1))
    F = 0.24 * l
    for x, y0, y1, t, cor, ha in ((0, h + F, h, f"N1 = {br(q['carga']['N1'], 1)} kN", TERRA, "left"), (l, h + F, h, f"N2 = {br(q['carga']['N2'], 1)} kN", TERRA, "right"),
                                  (e, -F, 0, f"R1 = {br(q['R1'], 1)} kN", COTA, "left"), (l, -F, 0, f"N2 − ΔN = {br(q['N2_cheio'], 1)} kN", COTA, "right")):
        ax.annotate("", (x, y1), (x, y0), arrowprops=dict(arrowstyle="-|>", color=cor, lw=1.7))
        ax.text(x + (0.015 if ha == "left" else -0.015) * l, (y0 + y1) / 2 + (0.06 * l if y0 > 0 else -0.06 * l), t, color=cor, ha=ha, va="center")
    for x, mm, n in ((0, q["m1"], "m1"), (l, q["m2"], "m2")):
        if abs(mm) > 5e-3:
            ax.text(x + (0.015 if x == 0 else -0.015) * l, h + 0.045 * l, f"{n} = {br(mm, 1)} kN·m", ha="left" if x == 0 else "right", color="#6a1b7a")
    _cota(ax, (0, -F - 0.05 * l), (e, -F - 0.05 * l), f"e = {br(e, 3)}", dy=-0.05 * l)
    _cota(ax, (0, -F - 0.17 * l), (l, -F - 0.17 * l), f"l = {br(l)}")
    ax.set(xlim=(-m["p1"] - 0.03 * l, l * 1.04), ylim=(-F - 0.24 * l, h + F * 1.05))
    ax.set_aspect("equal")
    ax.axis("off")
    return _salvar(fig, arq)


def esforcos(m, es, arq):
    fig, axs = plt.subplots(2, 1, figsize=(7, 5.2), sharex=True, gridspec_kw={"hspace": 0.12})
    for ax, k, un in ((axs[0], "V", "Vd (kN)"), (axs[1], "M", "Md (kN·m)")):
        for p in m["pilares"]:
            ax.axvspan(p["x"] - p["cx"] / 2, min(p["x"] + p["cx"] / 2, es[0]["x"][-1]), color="#cfd3d9", lw=0)
        for i, e in enumerate(es):
            ax.plot(e["x"], e[k], color=CORES[i % 5], lw=1.4, label=e["nome"])
        if len(es) == 1:
            ax.fill_between(es[0]["x"], 0, es[0][k], color=CORES[0], alpha=0.12, lw=0)
        for f in (np.argmin, np.argmax):
            e = es[int(f([e[k][f(e[k])] for e in es]))]
            i = int(f(e[k]))
            if abs(e[k][i]) > 1e-3 * max(abs(e[k]).max(), 1e-9):
                ax.annotate(br(e[k][i], 1), (e["x"][i], e[k][i]), textcoords="offset points", xytext=(0, 5 if (e[k][i] > 0) == (k == "V") else -5), ha="center",
                            va="bottom" if (e[k][i] > 0) == (k == "V") else "top", fontsize=9)
        ax.axhline(0, color="black", lw=0.8)
        ax.set_ylabel(un)
        ax.grid(alpha=0.25)
        ax.margins(y=0.16)
    axs[1].invert_yaxis()                                           # o diagrama de momentos fica do lado tracionado
    axs[1].set_xlabel("x a partir da borda esquerda (m)")
    if len(es) > 1:
        axs[0].legend(fontsize=8)
    return _salvar(fig, arq)


def detalhe_viga(c, m, r, arq):
    """Elevação e seção transversal da viga com as armaduras."""
    a, v = c["armadura"], r["viga"]
    b, h, cb = m["bv"], m["hv"], (a["cob_v"] + a["phi_e"]) / 1000
    fig, (ax, sx) = plt.subplots(1, 2, figsize=(7.6, 3.6), gridspec_kw={"width_ratios": [2.7, 1]})
    L = m["viga"][1]
    _ret(ax, 0, L, 0, h, facecolor="#eceef1")
    for s in m["sapatas"]:
        ax.plot([s["x0"], min(s["x1"], L)], [s["t"]] * 2, color="#8f959e", lw=0.8, ls="--")
    for p in m["pilares"]:
        _ret(ax, p["x"] - p["cx"] / 2, p["x"] + p["cx"] / 2, h, h + 0.25 * h, facecolor="#dfe2e6")
    x = cb
    while x < L - cb + 1e-9:
        ax.plot([x, x], [a["cob_v"] / 1000, h - a["cob_v"] / 1000], color=ACO2, lw=0.7)
        x += a["s_e"] / 100
    g = 0.22 * h
    ax.plot([cb, cb, L - cb, L - cb], [h - cb - g, h - cb, h - cb, h - cb - g], color=ACO, lw=2)
    ax.plot([cb, cb, L - cb, L - cb], [cb + g, cb, cb, cb + g], color=ACO, lw=2)
    ax.text(L / 2, h * 1.32, f"{a['nvs']} φ {br(a['phi_vs'], 1)} mm (superior)", ha="center", color=ACO)
    ax.text(L / 2, -0.14 * h, f"{a['nvi']} φ {br(a['phi_vi'], 1)} mm (inferior)", ha="center", va="top", color=ACO)
    ax.text(L / 2, -0.36 * h, f"estribos φ {br(a['phi_e'], 1)} mm a cada {br(a['s_e'], 0)} cm, {a['ramos']} ramos", ha="center", va="top", color=ACO2)
    ax.set(xlim=(-0.02 * L, 1.02 * L), ylim=(-0.65 * h, 1.55 * h))
    ax.axis("off")
    ax.set_title("Elevação (altura fora de escala)" if L > 4 * h else "Elevação", fontsize=9)
    _ret(sx, 0, b, 0, h, facecolor="#eceef1")
    ce = (a["cob_v"] + a["phi_e"] / 2) / 1000
    pares = max(a["ramos"] // 2, 1)
    for i in range(pares):                                          # estribos retangulares concêntricos
        q = ce + i * (b - 2 * ce) / max(a["ramos"] - 1, 1)
        sx.plot([q, b - q, b - q, q, q], [ce, ce, h - ce, h - ce, ce], color=ACO2, lw=1.1)
    for k, sg in (("s", 1), ("i", -1)):
        lay, phi = v["sup" if k == "s" else "inf"]["camadas"], a["phi_v" + k]
        for n, yc in zip(lay["linhas"], lay["y"]):
            y = h - yc / 1000 if sg > 0 else yc / 1000
            xs = np.linspace(cb + phi / 2000, b - cb - phi / 2000, n) if n > 1 else [b / 2]
            for x in xs:
                sx.add_patch(plt.Circle((x, y), phi / 2000, color=ACO))
    if a["np"] and "pele" in v:
        for y in np.linspace(cb, h - cb, a["np"] + 2)[1:-1]:
            for x in (cb + a["phi_p"] / 2000, b - cb - a["phi_p"] / 2000):
                sx.add_patch(plt.Circle((x, y), a["phi_p"] / 2000, color="#1b7a3d"))
        sx.text(b / 2, -0.17 * h, f"pele: {a['np']} φ {br(a['phi_p'], 1)} mm\npor face", ha="center", va="top", color="#1b7a3d", fontsize=9)
    _cota(sx, (0, h * 1.07), (b, h * 1.07), br(b))
    _cota(sx, (b * 1.15, 0), (b * 1.15, h), br(h), rot=90)
    sx.set(xlim=(-0.1 * b, 1.35 * b), ylim=(-0.45 * h, 1.18 * h))
    sx.set_aspect("equal")
    sx.axis("off")
    sx.set_title("Seção", fontsize=9)
    return _salvar(fig, arq)


def armadura(c, m, r, arq):
    """Armadura da sapata em planta."""
    a = c["armadura"]
    fig, ax = plt.subplots(figsize=(7, 3.8))
    _planta(ax, m)
    X, cb = m["X"], a["cob"] / 1000
    u = lambda x: x - X / 2  # noqa: E731
    s = m["sapatas"][0]

    def em_y(x0, x1, esp, ys):
        n = max(int((x1 - x0) / esp + 1e-9), 1)
        for x in np.linspace(x0, x1, n + 1):
            ax.plot([u(x)] * 2, [-ys / 2 + cb, ys / 2 - cb], color=ACO2, lw=0.8)

    def em_x(x0, x1, ys, n=None, esp=None):
        n = n or max(int((ys - 2 * cb) / esp + 1e-9), 1) + 1
        for y in np.linspace(-ys / 2 + cb, ys / 2 - cb, n):
            ax.plot([u(x0 + cb), u(x1 - cb)], [y, y], color=ACO, lw=0.8)
    e = 0.05 * X
    if m["hv"]:
        em_y(s["x0"] + cb, s["x1"] - cb, a["s_t"] / 100, s["y"])
        em_x(s["x0"], s["x1"], s["y"], esp=a["s_d"] / 100)
        t = f"y: φ {br(a['phi_t'], 1)} a cada {br(a['s_t'], 0)} cm\nx: φ {br(a['phi_d'], 1)} a cada {br(a['s_d'], 0)} cm"
        ax.text(u((s["x0"] + s["x1"]) / 2), s["y"] / 2 + e, t, ha="center", va="top", fontsize=9)
        if m["forma"] == "divisa":
            q = m["sapatas"][1]
            em_x(q["x0"], q["x1"], q["y"], n=a["nx"])
            em_y(q["x0"] + cb, q["x1"] - cb, (q["x1"] - q["x0"] - 2 * cb) / (a["ny"] - 1), q["y"])
            ax.text(u((q["x0"] + q["x1"]) / 2), s["y"] / 2 + e, f"y: {a['ny']} φ {br(a['phi_y'], 1)}\nx: {a['nx']} φ {br(a['phi_x'], 1)}", ha="center", va="top", fontsize=9)
    else:
        em_x(0, X, m["Y"], n=a["ni"])
        fx = [(f["x0"], f["x1"]) for f in r["laje"]["faixas"]]
        for x0, x1 in fx:
            ax.add_patch(plt.Rectangle((u(x0), -m["Y"] / 2), x1 - x0, m["Y"], facecolor="#ffd54f", alpha=0.45, lw=0, zorder=1.5))
            em_y(max(x0, cb), min(x1, X - cb), a["s_f"] / 100, m["Y"])
        for x0, x1 in ((cb, fx[0][0]), (fx[0][1], fx[1][0]), (fx[1][1], X - cb)):
            if x1 - x0 > 0.05:
                em_y(x0, x1, a["s_t"] / 100, m["Y"])
        ax.text(0, m["Y"] / 2 + e, f"x: {a['ni']} φ {br(a['phi_i'], 1)} embaixo e {a['ns']} φ {br(a['phi_s'], 1)} em cima\ny: φ {br(a['phi_t'], 1)} a cada {br(a['s_f'], 0)} cm nas faixas dos pilares (amarelo) e a cada {br(a['s_t'], 0)} cm fora delas",
                ha="center", va="top", fontsize=9)
    return _fim(ax, fig, arq)


def puncao(m, r, arq):
    fig, ax = plt.subplots(figsize=(7, 3.6))
    _planta(ax, m)
    for p in r["laje"]["puncao"]:
        for s in p["secoes"]:
            cr = s is p["critica"]
            ax.plot(*zip(*(s["pts"] + s["pts"][:1])), color=TERRA if cr else "#777777", lw=1.6 if cr else 0.7, ls="-" if cr else "--")
    return _fim(ax, fig, arq)


def tudo(c, r, pasta):
    pasta, m = Path(pasta), r["modelo"]
    f = {"corte": corte(c, m, pasta / "fig_corte.png"), "planta": planta(m, pasta / "fig_planta.png"), "3d": vista3d(c, m, pasta / "fig_3d.png")}
    if r["fora"]:
        return f
    f["esforcos"] = esforcos(m, r["esforcos"], pasta / "fig_esforcos.png")
    f["armadura"] = armadura(c, m, r, pasta / "fig_armadura.png")
    if m["hv"]:
        f["viga"] = detalhe_viga(c, m, r, pasta / "fig_viga.png")
    else:
        f["puncao"] = puncao(m, r, pasta / "fig_puncao.png")
    if m["forma"] == "divisa":
        q = r["comb"][r["eq"][0]["r"]["bases"].index(r["eq"][0]["r"]["critica_v"])]
        f["estatica"] = estatica(m, q, pasta / "fig_estatica.png")
    f["eq"] = []
    for i, e in enumerate(r["eq"], 1):
        x = {"base": Q.base(e["c"], e["r"], pasta / f"fig_base_{i}.png"), "recalque": Q.recalque(e["c"], e["r"], pasta / f"fig_recalque_{i}.png")}
        if not e["so_solo"]:
            x.update(armadura=Q.armadura(e["c"], e["r"], pasta / f"fig_armadura_{i}.png"), puncao=Q.puncao(e["r"], pasta / f"fig_puncao_{i}.png"))
        f["eq"].append(x)
    return f
