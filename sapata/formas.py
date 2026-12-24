"""Tipos de sapata do quadro Foundation / Geometry do GEO5, com os campos do programa.

Eixos: origem no centro da base, x e y em planta (os das cargas; no desenho em planta do GEO5 o +y aponta para baixo), h para
cima a partir do fundo. ax, bx, ay e by vão da borda da base à face do pilar; ay fica do lado +y. avx, avy, bvx e bvy vão da
face do pilar à borda do degrau (step) ou da chanfradura (haunch). t é a altura do bloco de baixo e tv a do degrau acima dele."""
from __future__ import annotations

from .solidos import area, bloco, caixa, circ, ret

ROTULOS = {"x": "x (Overall dimension): comprimento da base em x (m)", "y": "y (Overall dimension): comprimento da base em y (m)",
           "cx": "cx (Column dimension): lado do pilar em x (m)", "cy": "cy (Column dimension): lado do pilar em y (m)", "c": "c (Column diameter): diâmetro do pilar (m)",
           "ax": "ax: da borda esquerda da base à face do pilar (m)", "bx": "bx: da face do pilar à borda direita da base (m)",
           "ay": "ay: da borda do lado +y da base à face do pilar (m)", "by": "by: da face do pilar à borda do lado −y da base (m)",
           "avx": "avx: da face do pilar à borda do degrau, em x (m)", "avy": "avy: da face do pilar à borda do degrau, em y (m)",
           "bvx": "bvx: da face do pilar à borda do degrau, à direita (m)", "bvy": "bvy: da face do pilar à borda do degrau, no lado −y (m)",
           "dp": "dp (Diameter): diâmetro da base (m)", "dvp": "dvp (Diameter): diâmetro do degrau (m)",
           "L": "Spread footing length: comprimento da sapata corrida (m)",
           "t": "t (Foundation thickness): altura do bloco da base (m)", "tv": "tv (Foundation thickness): altura do degrau sobre a base (m)"}
_E, _V = ("ax", "ay", "bx", "by"), ("avx", "avy", "bvx", "bvy")
FORMAS = {
    "centric": {"nome": "Sapata centrada", "geo5": "centric spread footing", "campos": ("x", "y"), "alt": ("t",)},
    "eccentric": {"nome": "Sapata excêntrica", "geo5": "eccentric spread footing", "campos": _E, "alt": ("t",)},
    "strip": {"nome": "Sapata corrida", "geo5": "strip footing", "campos": ("ax", "bx", "L"), "alt": ("t",)},
    "step_centric": {"nome": "Sapata centrada com degrau", "geo5": "centric spread footing with steps", "campos": ("x", "y", "avx", "avy"), "alt": ("t", "tv")},
    "step_eccentric": {"nome": "Sapata excêntrica com degrau", "geo5": "eccentric spread footing with steps", "campos": _E + _V, "alt": ("t", "tv")},
    "circular": {"nome": "Sapata circular", "geo5": "circular spread footing", "campos": ("dp",), "alt": ("t",)},
    "step_circular": {"nome": "Sapata circular com degrau", "geo5": "circular spread footing with steps", "campos": ("dp", "dvp"), "alt": ("t", "tv")},
    "batter_centric": {"nome": "Sapata centrada chanfrada", "geo5": "centric spread footing with haunch", "campos": ("x", "y", "avx", "avy"), "alt": ("t", "tv")},
    "batter_eccentric": {"nome": "Sapata excêntrica chanfrada", "geo5": "eccentric spread footing with haunch", "campos": _E + _V, "alt": ("t", "tv")},
    "circ_step": {"nome": "Sapata centrada com degrau circular", "geo5": "centric spread footing with circular step", "campos": ("x", "y", "dvp"), "alt": ("t", "tv")}}


def montar(g):
    """g: forma, pilar ('ret' ou 'circ'), campos e alturas. Devolve planta, blocos, pilar e medidas (t = altura total)."""
    f, tb, tv = g["forma"], g["t"], g.get("tv", 0.0)
    circular, strip, exc = f in ("circular", "step_circular"), f == "strip", "ax" in FORMAS[f]["campos"]
    cx, cy = (g["cx"], 1.0) if strip else (g["c"], g["c"]) if g["pilar"] == "circ" else (g["cx"], g["cy"])
    X = g["dp"] if circular else g["ax"] + cx + g["bx"] if exc else g["x"]
    Y = g["dp"] if circular else 1.0 if strip else g["ay"] + cy + g["by"] if exc else g["y"]
    base = circ(0.0, 0.0, X / 2) if circular else ret(-X / 2, X / 2, -Y / 2, Y / 2)
    px = g["ax"] + cx / 2 - X / 2 if exc else 0.0
    py = Y / 2 - g["ay"] - cy / 2 if exc and not strip else 0.0
    px, py = round(px, 6) + 0.0, round(py, 6) + 0.0
    caixa_pilar = ret(px - cx / 2, px + cx / 2, py - cy / 2, py + cy / 2)
    pil = circ(px, py, cx / 2) if g["pilar"] == "circ" and not strip else caixa_pilar
    bl, degrau = [bloco(0.0, tb, base)], base
    if tv:
        if "dvp" in FORMAS[f]["campos"]:
            degrau = circ(0.0, 0.0, g["dvp"] / 2)
        else:
            a, c = g["avx"], g["avy"]
            b, d = (g["bvx"], g["bvy"]) if exc else (a, c)
            degrau = ret(px - cx / 2 - a, px + cx / 2 + b, py - cy / 2 - d, py + cy / 2 + c)
        bl.append(bloco(tb, tb + tv, degrau, caixa_pilar) if f.startswith("batter") else bloco(tb, tb + tv, degrau))
    return {"base": base, "blocos": bl, "pilar": pil, "px": px, "py": py, "X": X, "Y": Y, "t": tb + tv, "tb": tb, "area": area(base), "strip": strip,
            "circular": circular, "topo": degrau, "L": g.get("L")}


def erros(m):
    """Mensagens de geometria impossível."""
    def dentro(a, b):
        p, q = caixa(a), caixa(b)
        return p[0] >= q[0] - 1e-9 and p[1] <= q[1] + 1e-9 and p[2] >= q[2] - 1e-9 and p[3] <= q[3] + 1e-9
    out = []
    if not dentro(m["pilar"], m["topo"]):
        out.append("o pilar passa da face de cima da sapata")
    if not dentro(m["topo"], m["base"]):
        out.append("o degrau passa da base")
    return out
