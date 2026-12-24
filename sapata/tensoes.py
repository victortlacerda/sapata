"""Tensões no solo sob a base: contato linear (com exclusão da tração) e acréscimo por Boussinesq."""
from __future__ import annotations

import math

import numpy as np


def malha(planta, n=48):
    """Divide a planta da base em retângulos pequenos: centros, meias larguras e máscara do círculo."""
    from .solidos import caixa
    x0, x1, y0, y1 = caixa(planta)
    nx = ny = n
    dx, dy = (x1 - x0) / nx, (y1 - y0) / ny
    X, Y = np.meshgrid(x0 + (np.arange(nx) + 0.5) * dx, y0 + (np.arange(ny) + 0.5) * dy, indexing="ij")
    if planta[0] == "circ":
        k = (X - planta[1]) ** 2 + (Y - planta[2]) ** 2 <= planta[3] ** 2
    else:
        k = np.ones_like(X, bool)
    return {"x": X[k], "y": Y[k], "dx": dx, "dy": dy}


def contato(m, V, Mx_, My_, tol=1e-9):
    """Tensão linear σ = a + b·x + c·y com ∫σ = V, ∫σx = V·ex, ∫σy = V·ey, sem tração (iterativo).
    Mx_ e My_ são os momentos da carga em relação ao centro: V·ex e V·ey."""
    x, y, dA = m["x"], m["y"], m["dx"] * m["dy"]
    ativo = np.ones_like(x, bool)
    for _ in range(200):
        A = np.stack([np.ones(ativo.sum()), x[ativo], y[ativo]])
        K = A @ A.T * dA
        try:
            a, b, c = np.linalg.solve(K, [V, Mx_, My_])
        except np.linalg.LinAlgError:
            return None
        s = a + b * x + c * y
        novo = s > 0
        if (novo == ativo).all():
            break
        ativo = novo
        if ativo.sum() < 6:
            return None
    s = np.where(ativo, s, 0.0)
    return {"sig": s, "coef": (float(a), float(b), float(c)), "comprimida": float(ativo.mean()), "max": float(s.max())}


def _canto(l, b, z):
    """Boussinesq sob o canto de um retângulo l × b com carga unitária (fórmula da ajuda do GEO5), com sinal."""
    s = np.sign(l) * np.sign(b)
    l, b = np.abs(l), np.abs(b)
    R = np.sqrt(l * l + b * b + z * z)
    return s / (2 * math.pi) * (np.arctan2(l * b, z * R) + l * b * z / R * (1 / (l * l + z * z) + 1 / (b * b + z * z)))


def sob(m, sig, px, py, z):
    """Acréscimo vertical em (px, py) nas profundidades z (vetor) sob a base, somando os retângulos da malha."""
    z = np.atleast_1d(np.asarray(z, float))[:, None]
    x0, x1 = m["x"] - m["dx"] / 2 - px, m["x"] + m["dx"] / 2 - px
    y0, y1 = m["y"] - m["dy"] / 2 - py, m["y"] + m["dy"] / 2 - py
    k = _canto(x1, y1, z) - _canto(x0, y1, z) - _canto(x1, y0, z) + _canto(x0, y0, z)
    return k @ sig
