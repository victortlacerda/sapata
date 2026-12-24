"""Sólidos da sapata: blocos empilhados, cada um entre duas seções horizontais (retângulo ou círculo).

Eixos: origem no centro da base, x e y no plano da base, h para cima a partir do fundo.
A área varia no máximo com h² e o centro com h, então a regra de Simpson dá volume e momentos exatos."""
from __future__ import annotations

import math


def ret(x0, x1, y0, y1):
    return ("ret", x0, x1, y0, y1)


def circ(xc, yc, r):
    return ("circ", xc, yc, r)


def area(f):
    return (f[2] - f[1]) * (f[4] - f[3]) if f[0] == "ret" else math.pi * f[3] ** 2


def centro(f):
    return ((f[1] + f[2]) / 2, (f[3] + f[4]) / 2) if f[0] == "ret" else (f[1], f[2])


def caixa(f):
    return f[1:] if f[0] == "ret" else (f[1] - f[3], f[1] + f[3], f[2] - f[3], f[2] + f[3])


def entre(a, b, t):
    """Seção intermediária de um bloco (t = 0 embaixo, 1 em cima)."""
    return (a[0],) + tuple(p + (q - p) * t for p, q in zip(a[1:], b[1:]))


def bloco(h0, h1, baixo, cima=None):
    return {"h0": h0, "h1": h1, "a": baixo, "b": cima or baixo}


def cortar(bl, h):
    """Parte do bloco abaixo da altura h."""
    if h <= bl["h0"]:
        return None
    if h >= bl["h1"]:
        return bl
    return bloco(bl["h0"], h, bl["a"], entre(bl["a"], bl["b"], (h - bl["h0"]) / (bl["h1"] - bl["h0"])))


def volume(blocos):
    """Volume e centro (x, y) de uma pilha de blocos."""
    V = Sx = Sy = 0.0
    for b in blocos:
        if b is None:
            continue
        for f, p in ((b["a"], 1), (entre(b["a"], b["b"], 0.5), 4), (b["b"], 1)):
            dv = p * area(f) * (b["h1"] - b["h0"]) / 6
            x, y = centro(f)
            V, Sx, Sy = V + dv, Sx + dv * x, Sy + dv * y
    return (V, Sx / V, Sy / V) if V > 0 else (0.0, 0.0, 0.0)


def abaixo(blocos, h):
    return [c for c in (cortar(b, h) for b in blocos) if c]
