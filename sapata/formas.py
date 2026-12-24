"""Tipos de sapata do quadro Foundation / Geometry do GEO5, com os campos do programa.

Eixos: origem no centro da base, x e y em planta, h para cima a partir do fundo. Cada forma devolve os blocos de concreto
e o pilar (a planta dele e a posição do centro)."""
from __future__ import annotations

from .solidos import area, bloco, caixa, circ, ret

ROTULOS = {"x": "Overall dimension x: comprimento da base em x (m)", "y": "Overall dimension y: comprimento da base em y (m)",
           "cx": "Column dimension cx: lado do pilar em x (m)", "cy": "Column dimension cy: lado do pilar em y (m)",
           "c": "Column diameter c: diâmetro do pilar (m)", "ax": "ax: da borda esquerda da base ao centro do pilar, em x (m)",
           "ay": "ay: da borda de baixo da base ao centro do pilar, em y (m)", "bx": "Lado do degrau (ou do topo) em x (m)",
           "by": "Lado do degrau (ou do topo) em y (m)", "dp": "Diameter dp: diâmetro da base (m)", "dvp": "Diameter dvp: diâmetro do degrau (m)",
           "t": "Foundation thickness t: altura total da sapata (m)", "tv": "Foundation thickness tv: altura na borda (m)"}
FORMAS = {
    "centric": {"nome": "Sapata centrada", "geo5": "centric spread footing", "campos": ("x", "y"), "alt": ("t",)},
    "eccentric": {"nome": "Sapata excêntrica", "geo5": "eccentric spread footing", "campos": ("x", "y", "ax", "ay"), "alt": ("t",)},
    "strip": {"nome": "Sapata corrida", "geo5": "strip footing", "campos": ("x",), "alt": ("t",)},
    "step_centric": {"nome": "Sapata centrada com degrau", "geo5": "stepped centric spread footing", "campos": ("x", "y", "bx", "by"), "alt": ("t", "tv")},
    "step_eccentric": {"nome": "Sapata excêntrica com degrau", "geo5": "stepped eccentric spread footing",
                       "campos": ("x", "y", "ax", "ay", "bx", "by"), "alt": ("t", "tv")},
    "circular": {"nome": "Sapata circular", "geo5": "circular spread footing", "campos": ("dp",), "alt": ("t",)},
    "step_circular": {"nome": "Sapata circular com degrau", "geo5": "circular stepped spread footing", "campos": ("dp", "dvp"), "alt": ("t", "tv")},
    "batter_centric": {"nome": "Sapata centrada chanfrada", "geo5": "centric spread footing with batter", "campos": ("x", "y", "bx", "by"), "alt": ("t", "tv")},
    "batter_eccentric": {"nome": "Sapata excêntrica chanfrada", "geo5": "eccentric spread footing with batter",
                         "campos": ("x", "y", "ax", "ay", "bx", "by"), "alt": ("t", "tv")}}


def montar(g):
    """g: forma, pilar ('ret' ou 'circ'), campos e alturas. Devolve planta, blocos, pilar e medidas."""
    f, t = g["forma"], g["t"]
    circular = f in ("circular", "step_circular")
    strip = f == "strip"
    X = g["dp"] if circular else g["x"]
    Y = g["dp"] if circular else 1.0 if strip else g["y"]
    base = circ(0.0, 0.0, X / 2) if circular else ret(-X / 2, X / 2, -Y / 2, Y / 2)
    px = g["ax"] - X / 2 if "ax" in g else 0.0
    py = g["ay"] - Y / 2 if "ay" in g else 0.0
    if strip:
        pil = ret(px - g["cx"] / 2, px + g["cx"] / 2, -0.5, 0.5)
    elif g["pilar"] == "circ":
        pil = circ(px, py, g["c"] / 2)
    else:
        pil = ret(px - g["cx"] / 2, px + g["cx"] / 2, py - g["cy"] / 2, py + g["cy"] / 2)
    if f in ("centric", "eccentric", "strip", "circular"):
        bl = [bloco(0.0, t, base)]
    else:
        topo = circ(0.0, 0.0, g["dvp"] / 2) if circular else ret(px - g["bx"] / 2, px + g["bx"] / 2, py - g["by"] / 2, py + g["by"] / 2)
        tv = g["tv"]
        bl = [bloco(0.0, tv, base), bloco(tv, t, base, topo) if f.startswith("batter") else bloco(tv, t, topo)]
    return {"base": base, "blocos": bl, "pilar": pil, "px": px, "py": py, "X": X, "Y": Y, "t": t, "area": area(base), "strip": strip,
            "circular": circular, "topo": bl[-1]["b"]}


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
