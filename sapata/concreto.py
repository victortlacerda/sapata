"""Armadura longitudinal e punção da sapata (NBR 6118:2023, com as expressões da ajuda do GEO5)."""
from __future__ import annotations

import math

import numpy as np

from .solidos import area, caixa


def flexao(Md, b, d, h, fck, fyk, gc, gs):
    """Armadura de tração (m²) da seção b × h para Md (kN·m)."""
    fcd, fyd = fck / gc * 1e3, fyk / gs * 1e3
    lam = 0.8 if fck <= 50 else 0.8 - (fck - 50) / 400
    ac = 0.85 if fck <= 50 else 0.85 * (1 - (fck - 50) / 200)
    eta = 1.0 if fck <= 40 else (40 / fck) ** (1 / 3)
    fctm = 0.3 * fck ** (2 / 3) if fck <= 50 else 2.12 * math.log(1 + 0.11 * fck)
    sc = ac * eta * fcd

    def as_(M):
        r = d * d - M / (0.5 * b * sc)
        if r < 0:
            return None, None
        x = (d - math.sqrt(r)) / lam
        return lam * sc * b * x / fyd, x
    As, x = as_(max(Md, 0.0))
    Mmin = 0.8 * b * h * h / 6 * 1.3 * fctm * 1e3                 # 0,8·W0·fctk,sup (17.3.5.2.1)
    Amin = max(as_(Mmin)[0] or 0.0, 0.0015 * b * h)
    lim = 0.45 if fck <= 50 else 0.35
    ok = As is not None and x / d <= lim
    return {"As": As, "x": x, "xd": x / d if x is not None else None, "xd_lim": lim, "Md_min": Mmin, "As_min": Amin, "As_nec": max(As, Amin) if As is not None else None,
            "ok": ok, "Md": Md, "b": b, "d": d, "h": h, "fcd": fcd / 1e3, "fyd": fyd / 1e3, "lam": lam, "ac": ac, "eta": eta}


def resistente(As, b, d, fck, fyk, gc, gs):
    """Momento resistente da armadura adotada (kN·m)."""
    fcd, fyd = fck / gc * 1e3, fyk / gs * 1e3
    lam = 0.8 if fck <= 50 else 0.8 - (fck - 50) / 400
    ac = 0.85 if fck <= 50 else 0.85 * (1 - (fck - 50) / 200)
    sc = ac * (1.0 if fck <= 40 else (40 / fck) ** (1 / 3)) * fcd
    x = As * fyd / (lam * sc * b)
    return As * fyd * (d - lam * x / 2)


def contorno(pil, a, n=16):
    """Contorno a distância a do pilar (cantos arredondados): lista fechada de pontos."""
    if pil[0] == "circ":
        return [(pil[1] + (pil[3] + a) * math.cos(t), pil[2] + (pil[3] + a) * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 8 * n, endpoint=False)]
    x0, x1, y0, y1 = caixa(pil)
    P = []
    for cx, cy, t0 in ((x1, y1, 0), (x0, y1, 1), (x0, y0, 2), (x1, y0, 3)):
        P += [(cx + a * math.cos(t), cy + a * math.sin(t)) for t in np.linspace(t0 * math.pi / 2, (t0 + 1) * math.pi / 2, n if a > 0 else 1)]
    return P


def _dentro(base, x, y):
    if base[0] == "circ":
        return (x - base[1]) ** 2 + (y - base[2]) ** 2 <= base[3] ** 2 + 1e-9
    return base[1] - 1e-9 <= x <= base[2] + 1e-9 and base[3] - 1e-9 <= y <= base[4] + 1e-9


def _K(c1, c2):
    """Tabela 19.2 da NBR 6118: C1 paralelo à excentricidade."""
    r = c1 / c2
    return float(np.interp(r, [0.5, 1.0, 2.0, 3.0], [0.45, 0.60, 0.70, 0.80]))


def _area_pol(P):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(P, P[1:] + P[:1]))) / 2


def _W(P, cx, cy, ux, uy):
    """Wp = ∫|e| dl ao longo do contorno P, com e medido na direção (ux, uy) da excentricidade."""
    w = 0.0
    for (xa, ya), (xb, yb) in zip(P, P[1:] + P[:1]):
        a, b, dl = (xa - cx) * ux + (ya - cy) * uy, (xb - cx) * ux + (yb - cy) * uy, math.hypot(xb - xa, yb - ya)
        w += dl * (abs(a + b) / 2 if a * b >= 0 else (a * a + b * b) / (2 * abs(a - b)))
    return w


def puncao(m, V, Msx, Msy, d, rho, fck, gc):
    """V: força do pilar (kN); Msx, Msy: momentos em torno de x e de y no pilar (kN·m); d: altura útil média (m)."""
    fcd = fck / gc * 1e3
    A, pil = m["area"], m["pilar"]
    x0, x1, y0, y1 = caixa(pil)
    c1x, c1y = x1 - x0, y1 - y0
    u0 = 2 * (c1x + c1y) if pil[0] == "ret" else math.pi * 2 * pil[3]
    trd2 = 0.27 * (1 - fck / 250) * fcd
    # momento resultante no pilar: a excentricidade fica na direção (ux, uy); C1 e C2 são o pilar projetado nela
    M = math.hypot(Msx, Msy)
    ux, uy = (abs(Msy) / M, abs(Msx) / M) if M > 1e-9 else (1.0, 0.0)
    K = _K(c1x * ux + c1y * uy, c1x * uy + c1y * ux) if pil[0] == "ret" else 0.6
    P0 = contorno(pil, 0.0)
    W0 = max(_W(P0, m["px"], m["py"], ux, s * uy) for s in (1, -1))
    tsd0 = V * (1 - area(pil) / A) / (u0 * d) + K * M / (W0 * d)
    k = min(1 + math.sqrt(0.20 / d), 2.0)
    secs = []
    for a in np.arange(0.5, 2.0001, 0.25) * d:
        P = contorno(pil, a)
        if not all(_dentro(m["base"], x, y) for x, y in P):
            break
        u = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(P, P[1:] + P[:1]))
        W = _W(P, m["px"], m["py"], ux, uy)
        F = V * (1 - _area_pol(P) / A)
        ts = F / (u * d) + K * M / (W * d)
        tr = min(0.13 * k * (100 * rho * fck) ** (1 / 3) * 2 * d / a * 1e3, trd2)
        secs.append({"a": float(a), "u": u, "F": F, "tsd": ts, "trd1": tr, "razao": ts / tr, "pts": P, "Wp": W})
    cr = max(secs, key=lambda s: s["razao"], default=None)
    return {"u0": u0, "tsd0": tsd0, "trd2": trd2, "ok0": tsd0 <= trd2, "K": K, "M": M, "W0": W0, "k": k, "rho": rho, "secoes": secs, "critica": cr,
            "ok": tsd0 <= trd2 and (cr is None or cr["razao"] <= 1), "d": d}
