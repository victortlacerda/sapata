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


def _bloco(fck, fyk, gc, gs):
    """Tensão do bloco retangular (kPa), fyd (kPa), λ e limite de x/d (NBR 6118, 17.2.2 e 14.6.4.3)."""
    lam = 0.8 if fck <= 50 else 0.8 - (fck - 50) / 400
    ac = 0.85 if fck <= 50 else 0.85 * (1 - (fck - 50) / 200)
    return ac * (1.0 if fck <= 40 else (40 / fck) ** (1 / 3)) * fck / gc * 1e3, fyk / gs * 1e3, lam, 0.45 if fck <= 50 else 0.35


def linha_neutra(As, b, fck, fyk, gc, gs):
    sc, fyd, lam, _ = _bloco(fck, fyk, gc, gs)
    return As * fyd / (lam * sc * b)


def secao(Md, As, larg, s, d, fck, fyk, gc, gs):
    """Seção de largura variável (degrau ou chanfro): larg nas profundidades s, contadas do topo. As necessária, MRd e x/d."""
    sc, fyd, lam, lim = _bloco(fck, fyk, gc, gs)
    ds = s[1] - s[0]
    F = np.cumsum(np.asarray(larg) * ds) * sc                      # força do bloco com altura y = s + ds/2
    M = np.cumsum(np.asarray(larg) * (d - s) * ds) * sc
    n = int(np.searchsorted(s, d))
    F, M = F[:n], M[:n]
    i = int(np.searchsorted(M, Md))
    y = float(np.interp(As * fyd, F, s[:n] + ds / 2)) if As * fyd <= F[-1] else d
    MRd = float(np.interp(As * fyd, F, M))
    nec = float(np.interp(Md, M, F)) / fyd if i < n else None
    xd = y / lam / d
    return {"As": nec, "MRd": MRd, "xd": xd, "xd_lim": lim, "razao": Md / MRd, "ok": nec is not None and As >= nec - 1e-9 and xd <= lim}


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


def _recortado(pil, a, lim):
    """Contorno à distância a do pilar retangular dentro da base (lim), como no GEO5: o lado que passa da borda some, e os
    dois cantos dele ficam retos, com as linhas vizinhas indo até a borda. Devolve os pontos e quais trechos resistem."""
    x0, x1, y0, y1 = pil[1:]
    fora = (x0 - a < lim[1] - 1e-9, x1 + a > lim[2] + 1e-9, y0 - a < lim[3] - 1e-9, y1 + a > lim[4] + 1e-9)
    xs, ys = (max(x0 - a, lim[1]), min(x1 + a, lim[2])), (max(y0 - a, lim[3]), min(y1 + a, lim[4]))
    P = []
    for i, j, w0 in ((1, 1, 0), (0, 1, 1), (0, 0, 2), (1, 0, 3)):       # cantos em sentido anti-horário
        if fora[i] or fora[2 + j]:
            P.append((xs[i], ys[j]))
        else:
            P += [(pil[1 + i] + a * math.cos(w), pil[3 + j] + a * math.sin(w)) for w in np.linspace(w0, w0 + 1, 17) * math.pi / 2]
    borda = lambda p, q: any(fora[k] and abs(p[k // 2] - (xs + ys)[k]) < 1e-9 and abs(q[k // 2] - (xs + ys)[k]) < 1e-9 for k in range(4))  # noqa: E731
    return P, [not borda(p, q) for p, q in zip(P, P[1:] + P[:1])]


def _W(P, cx, cy, ux, uy, livre=None):
    """Wp = ∫|e| dl ao longo do contorno P, com e medido na direção (ux, uy) da excentricidade."""
    w, livre = 0.0, livre or [True] * len(P)
    for (xa, ya), (xb, yb), i in zip(P, P[1:] + P[:1], livre):
        if not i:
            continue
        a, b, dl = (xa - cx) * ux + (ya - cy) * uy, (xb - cx) * ux + (yb - cy) * uy, math.hypot(xb - xa, yb - ya)
        w += dl * (abs(a + b) / 2 if a * b >= 0 else (a * a + b * b) / (2 * abs(a - b)))
    return w


def puncao(m, V, Msx, Msy, d, rho, fck, gc, pil, limite, a_max=None):
    """V: força do pilar (kN); Msx, Msy: momentos em torno de x e de y no pilar (kN·m); d: altura útil média (m); pil: contorno
    carregado (o pilar, ou o degrau com a altura só da base); limite: planta que tem de conter os contornos.
    a_max: maior distância a verificar (sapata associada; além dela a ruptura é a de força cortante comum).
    Na sapata corrida os contornos são duas linhas paralelas à parede, por metro."""
    rho = min(rho, 0.02)                                       # NBR 6118, 19.5.3.2
    fcd = fck / gc * 1e3
    A, strip = m["area"], m["strip"]
    x0, x1, y0, y1 = caixa(pil)
    c1x, c1y = x1 - x0, y1 - y0
    trd2 = 0.27 * (1 - fck / 250) * fcd
    k = min(1 + math.sqrt(0.20 / d), 2.0)
    # momento resultante no pilar: a excentricidade fica na direção (ux, uy); C1 e C2 são o pilar projetado nela
    M = abs(Msy) if strip else math.hypot(Msx, Msy)
    ux, uy = (abs(Msy) / M, abs(Msx) / M) if M > 1e-9 and not strip else (1.0, 0.0)
    K = _K(c1x * ux + c1y * uy, c1x * uy + c1y * ux) if pil[0] == "ret" else 0.6
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

    def tensao(a):
        if strip:
            F, u, W = V * max(1 - (c1x + 2 * a) / A, 0.0), 2.0, c1x + 2 * a      # Wp das duas linhas de 1 m
            return {"a": float(a), "u": u, "F": F, "tsd": F / (u * d) + K * M / (W * d), "Wp": W,
                    "pts": [(x0 - a, y0), (x1 + a, y0), (x1 + a, y1), (x0 - a, y1)]}
        if pil[0] == "ret" and limite[0] == "ret":
            P, livre = _recortado(pil, a, limite)
        else:
            P0 = contorno(pil, a)
            P = P0 if limite[0] == "circ" else [(min(max(x, limite[1]), limite[2]), min(max(y, limite[3]), limite[4])) for x, y in P0]
            pts = [p == q for p, q in zip(P, P0)]                  # o trecho que cai na borda da base não resiste
            livre = [i and j for i, j in zip(pts, pts[1:] + pts[:1])]
        u = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q, i in zip(P, P[1:] + P[:1], livre) if i)
        if u < 1e-6:
            return None
        F, W = V * (1 - _area_pol(P) / A), max(_W(P, cx, cy, ux, s * uy, livre) for s in (1, -1))
        return {"a": float(a), "u": u, "F": F, "tsd": F / (u * d) + K * M / (W * d), "Wp": W, "pts": P, "cortado": not all(livre)}
    s0 = tensao(0.0)
    secs = []
    dist = np.arange(0.5, 2.0001, 0.25) * d
    if a_max is not None and a_max < 2 * d:
        dist = np.append(dist[dist < a_max - 1e-9], a_max) if a_max > 1e-6 else dist[:0]
    for a in dist:
        if x0 - a < -m["X"] / 2 - 1e-9 or x1 + a > m["X"] / 2 + 1e-9 if strip else limite[0] == "circ" and not all(_dentro(limite, x, y) for x, y in contorno(pil, a)):
            break
        s = tensao(a)
        if s is None:
            break
        s["trd1"] = min(0.13 * k * (100 * rho * fck) ** (1 / 3) * 2 * d / a * 1e3, trd2)
        s["razao"] = s["tsd"] / s["trd1"]
        secs.append(s)
    cr = max(secs, key=lambda s: s["razao"], default=None)
    rz = max(s0["tsd"] / trd2, cr["razao"] if cr else 0.0)
    return {"u0": s0["u"], "tsd0": s0["tsd"], "F0": s0["F"], "trd2": trd2, "ok0": s0["tsd"] <= trd2, "K": K, "M": M, "W0": s0["Wp"], "k": k, "rho": rho,
            "secoes": secs, "critica": cr, "razao": rz, "ok": rz <= 1, "d": d}
