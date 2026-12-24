"""Capacidade de carga vertical: N, s, d, i, b, g das páginas Standard Analysis e Vesic da ajuda do GEO5,
e homogeneização do perfil pela superfície de Prandtl (Homogenization of Layered Subsoil)."""
from __future__ import annotations

import math

import numpy as np


def fatores_N(phi, metodo):
    f = math.radians(phi)
    if phi <= 1e-9:
        return {"Nc": 2 + math.pi, "Nq": 1.0, "Ng": 0.0}
    Nq = math.tan(math.pi / 4 + f / 2) ** 2 * math.exp(math.pi * math.tan(f))
    Ng = 2 * (Nq + 1) * math.tan(f) if metodo == "Vesic" else 1.5 * (Nq - 1) * math.tan(f)
    return {"Nc": (Nq - 1) / math.tan(f), "Nq": Nq, "Ng": Ng}


def capacidade(phi, c, gama, q0, d, b, l, V, H, alfa=0.0, beta=0.0, metodo="Standard approach", strip=False):
    """phi em graus; b ≤ l: dimensões efetivas; alfa: fundo; beta: terreno (graus). Devolve R e cada fator."""
    f, N = math.radians(phi), fatores_N(phi, metodo)
    r, tg, al, be = 0.0 if strip else b / l, math.tan(f), math.radians(alfa), math.radians(beta)
    if metodo == "Vesic":
        k = d / b if d <= b else math.atan(d / b)
        s = (1 + r * N["Nq"] / N["Nc"], 1 + r * tg, 1 - 0.4 * r)
        pr = (1 + 0.4 * k, 1 + 2 * tg * (1 - math.sin(f)) ** 2 * k, 1.0)
        m = (2 + r) / (1 + r)
        if phi > 1e-9:
            t = H / (V + b * l * c / tg)
            iq = max(1 - t, 0.0) ** m
            i = ((iq * N["Nq"] - 1) / (N["Nq"] - 1), iq, max(1 - t, 0.0) ** (m + 1))
        else:
            i = (1 - m * H / (b * l * c * N["Nc"]) if c > 0 else 0.0, 1.0, 1.0)
    else:
        s = (1 + 0.2 * r, 1 + r * math.sin(f), 1 - 0.3 * r)
        pr = (1 + 0.1 * math.sqrt(d / b), 1 + 0.1 * math.sqrt(d / b * math.sin(2 * f)), 1.0)
        i = (max(1 - H / V, 0.0) ** 2,) * 3
    bq = (1 - al * tg) ** 2
    bc = bq - (1 - bq) / (N["Nc"] * tg) if phi > 1e-9 else 1 - 2 * al / (math.pi + 2)
    g = (1 - 2 * be / (math.pi + 2),) + (max(1 - 0.5 * math.tan(be), 0.0) ** 5,) * 2
    b_ = (bc, bq, bq)
    base = (c * N["Nc"], q0 * N["Nq"], gama * b / 2 * N["Ng"])
    termos = [base[k] * s[k] * pr[k] * i[k] * b_[k] * g[k] for k in range(3)]
    return {**N, "s": s, "d": pr, "i": i, "b": b_, "g": g, "termos": termos, "R": sum(termos), "phi": phi, "c": c, "gama": gama, "q0": q0,
            "prof": d, "bef": b, "lef": l, "V": V, "H": H, "metodo": metodo}


def prandtl(phi, b, n=60):
    """Superfície de ruptura de um lado: polo no canto da base em (0; 0), a base vai de −b a 0, z para baixo."""
    f = math.radians(phi)
    a = math.pi / 4 + f / 2
    r0 = b / 2 / math.cos(a)                          # do canto da base ao vértice da cunha ativa
    w = np.linspace(0, math.pi / 2, n + 1)            # espiral, girando para baixo e para fora
    r = r0 * np.exp(w * math.tan(f))
    x = np.concatenate([[-b], -r * np.cos(a + w), [2 * r[-1] * math.cos(math.pi / 4 - f / 2)]])
    z = np.concatenate([[0.0], r * np.sin(a + w), [0.0]])
    return x, z


def _recorte(x, z, z0, z1, m=24):
    """Comprimento da linha e área da figura entre as profundidades z0 e z1."""
    L = np.hypot(np.diff(x), np.diff(z))
    lo, hi = np.minimum(z[:-1], z[1:]), np.maximum(z[:-1], z[1:])
    dz = hi - lo
    parte = np.clip(np.minimum(hi, z1) - np.maximum(lo, z0), 0.0, None)
    compr = np.where(dz > 1e-12, L * parte / np.where(dz > 1e-12, dz, 1.0), np.where((lo >= z0) & (lo < z1), L, 0.0)).sum()
    t = (np.arange(m) + 0.5) / m
    zz = z[:-1, None] + np.diff(z)[:, None] * t
    return float(compr), float((np.clip(zz - z0, 0.0, z1 - z0).mean(axis=1) * np.diff(x)).sum())


def homogeneo(faixas, b, itens=60):
    """faixas sob a base: [{z0, z1, phi, c, gama}] (z a partir do fundo; a última vai ao infinito)."""
    if len({(f["phi"], f["c"], f["gama"]) for f in faixas}) == 1:
        f = faixas[0]
        return {"phi": f["phi"], "c": f["c"], "gama": f["gama"], "ds": float(prandtl(f["phi"], b)[1].max()), "partes": []}
    phi = faixas[0]["phi"]
    for _ in range(itens):
        x, z = prandtl(phi, b)
        pt = [(f, *_recorte(x, z, f["z0"], f["z1"])) for f in faixas]
        SL, SA = sum(p[1] for p in pt), sum(p[2] for p in pt)
        novo = sum(p[0]["phi"] * p[1] for p in pt) / SL
        if abs(novo - phi) < 1e-6:
            break
        phi = novo
    return {"phi": phi, "c": sum(p[0]["c"] * p[1] for p in pt) / SL, "gama": sum(p[0]["gama"] * p[2] for p in pt) / SA, "ds": float(z.max()),
            "partes": [{"nome": p[0].get("nome", ""), "z0": p[0]["z0"], "z1": p[0]["z1"], "L": p[1], "A": p[2]} for p in pt if p[1] > 1e-9]}
