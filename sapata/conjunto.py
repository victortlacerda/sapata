"""Sapata de divisa com viga de equilíbrio e sapata associada (com ou sem viga de rigidez).

O Spread Footing do GEO5 só tem sapata de um pilar. Aqui cada conjunto vira uma ou duas sapatas centradas equivalentes, com a
mesma resultante no fundo: a parte do solo (capacidade, deslizamento, excentricidade, recalque) é a do módulo calculo e pode ser
conferida no GEO5. A viga e as lajes da sapata são dimensionadas pela NBR 6118.

Eixo x na linha dos dois pilares, da borda esquerda para a direita; y na outra direção, com os pilares e a viga no meio.
Cargas com os sinais do GEO5: o momento que empurra a resultante para +x vale −My + Hx·h."""
from __future__ import annotations

import copy
import math
import re

import numpy as np

from . import calculo, caso as C, concreto, dimensionar, solidos as S
from .caso import ErroCaso, _num

_P = ("cx1", "cy1", "cx2", "cy2")
FORMAS = {
    "divisa": {"nome": "Sapata de divisa com viga de equilíbrio", "campos": ("ax", "x1", "y1", "l", "x2", "y2"), "viga": "viga de equilíbrio", "alt": ("t1", "t2", "bv", "hv")},
    "associada": {"nome": "Sapata associada", "campos": ("ax", "l", "bx", "y"), "viga": None, "alt": ("t",)},
    "associada_viga": {"nome": "Sapata associada com viga de rigidez", "campos": ("ax", "l", "bx", "y"), "viga": "viga de rigidez", "alt": ("t", "bv", "hv")}}
ROTULOS = {"ax": "ax: da borda esquerda da sapata (a divisa, quando houver) à face do pilar 1 (m)", "l": "l: distância entre os eixos dos pilares (m)",
           "bx": "bx: da face do pilar 2 à borda direita da sapata (m)", "y": "y: largura da sapata (m)",
           "x1": "x1: comprimento da sapata de divisa, na direção da viga (m)", "y1": "y1: comprimento da sapata de divisa, ao longo da divisa (m)",
           "x2": "x2: comprimento da sapata interna, na direção da viga (m)", "y2": "y2: largura da sapata interna (m)",
           "t": "t: altura da sapata (m)", "t1": "t1: altura da sapata de divisa (m)", "t2": "t2: altura da sapata interna (m)",
           "bv": "bv: largura da viga (m)", "hv": "hv: altura da viga, a partir do fundo da sapata (m)",
           "cx1": "cx1: lado do pilar 1 em x (m)", "cy1": "cy1: lado do pilar 1 em y (m)", "cx2": "cx2: lado do pilar 2 em x (m)", "cy2": "cy2: lado do pilar 2 em y (m)"}
CARGAS = tuple(f"{k}{i}" for i in (1, 2) for k in ("N", "Mx", "My", "Hx", "Hy"))
_VIGA = {"nvs": "barras superiores da viga: quantidade", "phi_vs": "barras superiores da viga: bitola (mm)", "nvi": "barras inferiores da viga: quantidade",
         "phi_vi": "barras inferiores da viga: bitola (mm)", "phi_e": "estribos: bitola (mm)", "ramos": "estribos: ramos", "s_e": "estribos: espaçamento (cm)",
         "np": "armadura de pele: barras por face", "phi_p": "armadura de pele: bitola (mm)", "cob_v": "cobrimento dos estribos da viga (mm)"}
_GERAL = {"cob": "cobrimento da sapata (mm)", "dmax": "dimensão máxima do agregado (mm)"}
def por_extenso(forma, x):
    """Troca "viga" sozinha por "viga de equilíbrio" ou "viga de rigidez" num texto, lista ou dicionário (nos valores)."""
    v = FORMAS[forma]["viga"]
    if not v:
        return x
    if isinstance(x, str):
        return re.sub(r"\b([Vv])iga\b(?! de | sobre | com mais)", lambda k: k[1] + v[1:], x)
    if isinstance(x, dict):
        return {k: por_extenso(forma, y) for k, y in x.items()}
    return type(x)(por_extenso(forma, y) for y in x) if isinstance(x, (list, tuple)) else x


ARMADURA = {
    "divisa": {**_VIGA, "phi_t": "sapata de divisa, barras paralelas a y: bitola (mm)", "s_t": "sapata de divisa, barras paralelas a y: espaçamento (cm)",
               "phi_d": "sapata de divisa, distribuição paralela a x: bitola (mm)", "s_d": "sapata de divisa, distribuição paralela a x: espaçamento (cm)",
               "nx": "sapata interna, barras paralelas a x: quantidade", "phi_x": "sapata interna, barras paralelas a x: bitola (mm)",
               "ny": "sapata interna, barras paralelas a y: quantidade", "phi_y": "sapata interna, barras paralelas a y: bitola (mm)", **_GERAL},
    "associada": {"ni": "barras inferiores paralelas a x: quantidade", "phi_i": "barras inferiores paralelas a x: bitola (mm)", "ns": "barras superiores paralelas a x: quantidade",
                  "phi_s": "barras superiores paralelas a x: bitola (mm)", "faixa": "faixa transversal: quanto passa de cada face do pilar, em múltiplos de d",
                  "phi_t": "barras inferiores paralelas a y: bitola (mm)", "s_f": "barras paralelas a y nas faixas dos pilares: espaçamento (cm)",
                  "s_t": "barras paralelas a y fora das faixas: espaçamento (cm)", "phi_e": "estribos: bitola (mm)", "ramos": "estribos: ramos",
                  "s_e": "estribos: espaçamento (cm)", **_GERAL},
    "associada_viga": {**_VIGA, "phi_t": "sapata, barras paralelas a y: bitola (mm)", "s_t": "sapata, barras paralelas a y: espaçamento (cm)",
                       "phi_d": "sapata, distribuição paralela a x: bitola (mm)", "s_d": "sapata, distribuição paralela a x: espaçamento (cm)", **_GERAL}}
INTEIROS = ("nvs", "nvi", "ramos", "np", "ni", "ns", "nx", "ny")


def eh(c):
    return (c.get("geometria") or {}).get("forma") in FORMAS


# ------------------------------------------------------------------ dados
def normalizar(c):
    g0, f = c.get("geometria") or {}, c["geometria"]["forma"]
    F = FORMAS[f]
    g = {"forma": f}
    for k in F["campos"] + _P + F["alt"]:
        g[k] = _num(g0, k, "geometria", casas=3, **({"minimo": 0.0} if k in ("ax", "bx") else {"positivo": True}))
    m = montar(g)
    hc = m["hc"]
    # os quadros comuns (solo, água, contato, critérios, materiais) são lidos como numa sapata centrada
    falsa = {**c, "geometria": {"forma": "centric", "pilar": "ret", "x": 1, "y": 1, "cx": 0.1, "cy": 0.1, "t": hc}, "otimizador": None,
             "cargas": [{"tipo": t, "N": 1} for t in ("design", "service")], "armadura": dict.fromkeys(("cob_x", "cob_y", "phi_x", "phi_y", "nx", "ny"), 1)}
    out = C.normalizar(falsa)
    out.update(geometria=g, nome=str(c.get("nome") or F["nome"]))
    if out["s2"]:
        raise ErroCaso("fundação: neste tipo o fundo da sapata tem de ser horizontal (s2 = 0)")
    cg = []
    for i, q in enumerate(c.get("cargas") or [], 1):
        onde = f"carga {i}"
        cg.append({"nome": str(q.get("nome") or f"Carga {i}").strip(), "tipo": C._opcao(q, "tipo", onde, ("design", "service"), "design"),
                   **{k: _num(q, k, onde, casas=2, **({"positivo": True} if k[0] == "N" else {"padrao": 0.0})) for k in CARGAS}})
    for t, n in (("design", "de cálculo (design), para a capacidade de carga e o concreto"), ("service", "de serviço (service), para o recalque")):
        if not any(q["tipo"] == t for q in cg):
            raise ErroCaso(f"Falta uma carga {n}.")
    out["cargas"] = cg
    if f == "divisa":
        out["alivio"] = _num(c.get("criterios") or {}, "alivio", "critérios", minimo=0.0)
        if out["alivio"] > 100:
            raise ErroCaso("critérios: a parcela do alívio vai de 0 a 100 %")
    a0 = c.get("armadura") or {}
    ar = {k: _num(a0, k, "armadura", **({"minimo": 0.0} if k in ("np", "faixa") else {"positivo": True})) for k in ARMADURA[f]}
    for k in INTEIROS:
        if k in ar:
            ar[k] = int(ar[k])
    out["armadura"] = ar
    if c.get("otimizador"):
        out["otimizador"] = c["otimizador"]
    else:
        out.pop("otimizador", None)
    return out


def montar(g):
    """Medidas derivadas. Posições em x contadas da borda esquerda."""
    f, hv = g["forma"], g.get("hv", 0.0)
    e = []
    p1 = g["ax"] + g["cx1"] / 2
    p2 = p1 + g["l"]
    if f == "divisa":
        X, Y = p2 + g["x2"] / 2, max(g["y1"], g["y2"])
        hc = hv
        sap = [{"x0": 0.0, "x1": g["x1"], "y": g["y1"], "t": g["t1"]}, {"x0": p2 - g["x2"] / 2, "x1": X, "y": g["y2"], "t": g["t2"]}]
        if g["ax"] + g["cx1"] > g["x1"] + 1e-9:
            e.append("o pilar 1 passa da sapata de divisa")
        if g["x1"] / 2 >= p2:
            e.append("o centro da sapata de divisa passa do pilar interno")
        if sap[1]["x0"] < sap[0]["x1"] - 1e-9:
            e.append("as duas sapatas se sobrepõem: use a sapata associada")
        if g["cx2"] > g["x2"] or g["cy2"] > g["y2"]:
            e.append("o pilar 2 passa da sapata interna")
        viga = (0.0, p2 + g["cx2"] / 2)
    else:
        X, Y, hc = p2 + g["cx2"] / 2 + g["bx"], g["y"], hv or g["t"]
        sap = [{"x0": 0.0, "x1": X, "y": Y, "t": g["t"]}]
        viga = (0.0, X)
        if max(g["cy1"], g["cy2"]) > Y + 1e-9:
            e.append("o pilar passa da largura da sapata")
    if g["l"] <= (g["cx1"] + g["cx2"]) / 2:
        e.append("os dois pilares se sobrepõem")
    if hv:
        if hv < max(s["t"] for s in sap) - 1e-9:
            e.append("a altura hv da viga tem de ser pelo menos a da sapata")
        apoia = [g["cy1"]] if f == "divisa" else [g["cy1"], g["cy2"]]
        if g["bv"] < max(apoia) - 1e-9:
            e.append("a viga tem de ser pelo menos tão larga quanto o pilar que se apoia nela" + (" (pilar 1)" if f == "divisa" else ""))
        if g["bv"] > min(s["y"] for s in sap) + 1e-9:
            e.append("a viga é mais larga que a sapata")
    if e:
        raise ErroCaso("geometria: " + "; ".join(e))
    vol = sum((s["x1"] - s["x0"]) * s["y"] * s["t"] for s in sap)
    livre = max(sap[1]["x0"] - sap[0]["x1"], 0.0) if f == "divisa" else 0.0
    if hv:
        vol += g["bv"] * hv * livre + sum(g["bv"] * (hv - s["t"]) * (min(viga[1], s["x1"]) - s["x0"]) for s in sap)
    return {"forma": f, "p1": p1, "p2": p2, "X": X, "Y": Y, "hc": hc, "hv": hv, "bv": g.get("bv"), "sapatas": sap, "viga": viga if hv else None, "livre": livre, "volume": vol,
            "pilares": [{"x": p1, "cx": g["cx1"], "cy": g["cy1"]}, {"x": p2, "cx": g["cx2"], "cy": g["cy2"]}]}


# ------------------------------------------------------------------ equilíbrio e sapatas equivalentes
def _mom(q, i, h):
    """Momento no eixo do pilar i, no nível do fundo, que empurra a resultante para +x."""
    return -q[f"My{i}"] + q[f"Hx{i}"] * h


def _excesso(c, m, s, pilares):
    """Peso a mais, em relação à sapata lisa com um pilar, da viga sobre a sapata s e dos demais pilares (que não têm terra)."""
    g1, gc, d = c["gama_reaterro"], c["material"]["gama_conc"], c["d"]
    out = []
    if m["hv"]:
        a, b, h = s["x0"], min(m["viga"][1], s["x1"]), m["hv"] - s["t"]
        out.append(((b - a) * m["bv"] * h * (gc - g1), (a + b) / 2))
        out += [(p["cx"] * min(p["cy"], m["bv"]) * h * g1, p["x"]) for p in pilares]      # onde há pilar a sapata lisa já não tem terra
    out += [(-p["cx"] * p["cy"] * (d - s["t"]) * g1, p["x"]) for p in pilares]
    p = pilares[0]
    out.append((p["cx"] * p["cy"] * (d - s["t"]) * g1, (s["x0"] + s["x1"]) / 2))           # a sapata lisa desconta a terra de um pilar no centro
    return sum(w for w, _ in out), sum(w * x for w, x in out)


def equilibrio(c, m, q):
    """Reações de um caso de carga e as cargas das sapatas centradas equivalentes."""
    h, P = m["hc"], m["pilares"]
    m1, m2 = _mom(q, 1, h), _mom(q, 2, h)
    r = {"nome": q["nome"], "tipo": q["tipo"], "carga": q, "m1": m1, "m2": m2}
    if m["forma"] == "divisa":
        s1, s2 = m["sapatas"]
        l, e = P[1]["x"] - P[0]["x"], (s1["x0"] + s1["x1"]) / 2 - P[0]["x"]
        qv = m["bv"] * (m["hv"] * c["material"]["gama_conc"] + max(c["d"] - m["hv"], 0.0) * c["gama_reaterro"])
        W, xw = qv * m["livre"], (s1["x1"] + s2["x0"]) / 2 - P[0]["x"]
        R1 = (q["N1"] * l - m1 - m2) / (l - e)
        W1 = W * (l - xw) / (l - e)
        dN = R1 - q["N1"]
        N2c = q["N2"] - dN                                         # com todo o alívio
        N2 = q["N2"] - (c["alivio"] / 100 * dN if dN > 0 else dN)
        E1, E2 = _excesso(c, m, s1, P[:1])[0], _excesso(c, m, s2, P[1:])[0]
        r.update(l=l, e=e, R1=R1, dN=dN, N2_cheio=N2c, N2_dim=N2, qv=qv, W=W, xw=xw, W1=W1, W2=W - W1, E1=E1, E2=E2)
        r["eq"] = [{"N": R1 + W1 + E1, "Mx": q["Mx1"] + q["Hy1"] * (h - s1["t"]), "My": q["Hx1"] * s1["t"], "Hx": q["Hx1"], "Hy": q["Hy1"]},
                   {"N": N2 + W - W1 + E2, "Mx": q["Mx2"] + q["Hy2"] * (h - s2["t"]), "My": q["Hx2"] * s2["t"], "Hx": q["Hx2"], "Hy": q["Hy2"]}]
    else:
        s, xc = m["sapatas"][0], m["X"] / 2
        E, ME = _excesso(c, m, s, P)
        Mw = ME - E * xc
        Hx, Hy, N = q["Hx1"] + q["Hx2"], q["Hy1"] + q["Hy2"], q["N1"] + q["N2"]
        Mc = q["N1"] * (P[0]["x"] - xc) + q["N2"] * (P[1]["x"] - xc) + m1 + m2
        r.update(N=N, Mc=Mc, Mw=Mw, E=E, x_cg=xc + Mc / N)
        r["eq"] = [{"N": N + E, "Mx": q["Mx1"] + q["Mx2"] + Hy * (h - s["t"]), "My": Hx * s["t"] - Mc - Mw, "Hx": Hx, "Hy": Hy}]
    return r


def equivalentes(c, m, comb):
    """Casos completos, no formato das sapatas de um pilar, para o módulo calculo e para o GEO5."""
    ar, out = c["armadura"], []
    nomes = ("Sapata 1 (divisa)", "Sapata 2 (interna)") if m["forma"] == "divisa" else ("Sapata associada",)
    for i, (s, nome) in enumerate(zip(m["sapatas"], nomes)):
        p = m["pilares"][i]
        d = {k: v for k, v in c.items() if k not in ("alivio", "otimizador")}
        d["nome"] = f"{c['nome']} - {nome}"
        d["geometria"] = {"forma": "centric", "pilar": "ret", "x": round(s["x1"] - s["x0"], 3), "y": s["y"], "cx": p["cx"], "cy": p["cy"], "t": s["t"]}
        d["cargas"] = [{"nome": q["nome"], "tipo": q["tipo"], **q["eq"][i]} for q in comb]
        inteira = m["forma"] == "divisa" and i == 1                # só a sapata interna é uma sapata comum de um pilar também no concreto
        if inteira:
            d["armadura"] = {"nx": ar["nx"], "ny": ar["ny"], "phi_x": ar["phi_x"], "phi_y": ar["phi_y"], "cob_x": ar["cob"], "cob_y": ar["cob"] + ar["phi_x"]}
        else:                                                      # o concreto destas é calculado aqui; as barras só completam o caso
            d["armadura"] = {"nx": 10, "ny": 10, "phi_x": 10.0, "phi_y": 10.0, "cob_x": ar["cob"], "cob_y": ar["cob"] + 10}
        d["so_solo"] = not inteira
        if m["forma"] == "associada_viga":                         # inércia da seção em T (sapata e viga) na direção x
            a1, a2, h2 = s["y"] * s["t"], m["bv"] * (m["hv"] - s["t"]), m["hv"] - s["t"]
            y1, y2 = s["t"] / 2, s["t"] + h2 / 2
            yg = (a1 * y1 + a2 * y2) / (a1 + a2)
            In = a1 * (s["t"] ** 2 / 12 + (y1 - yg) ** 2) + a2 * (h2 ** 2 / 12 + (y2 - yg) ** 2)
            d["t_rig"] = (12 * In / s["y"]) ** (1 / 3)
        out.append({"nome": nome, "c": d, "so_solo": not inteira})
    return out


# ------------------------------------------------------------------ esforços
def reacao(V, e, L):
    """Reação do solo por metro na direção s (origem no centro), linear e sem tração. None se a resultante sai da base."""
    if abs(e) >= L / 2 - 1e-9:
        return None
    if abs(e) <= L / 6 + 1e-12:
        return lambda s: V / L * (1 + 12 * e * np.asarray(s, float) / L ** 2)
    comp, sg = 3 * (L / 2 - abs(e)), math.copysign(1.0, e)
    return lambda s: np.maximum(2 * V / comp * (1 - (L / 2 - sg * np.asarray(s, float)) / comp), 0.0)


def esforcos(m, r, gf=1.0, n=1601):
    """V (kN) e M (kN·m) ao longo de x para a viga (ou a sapata associada como viga). M > 0 traciona embaixo."""
    P, q = m["pilares"], r["carga"]
    div = m["forma"] == "divisa"
    fim = m["pilares"][1]["x"] if div else m["X"]
    faces = [v for p in P for v in (p["x"] - p["cx"] / 2, p["x"] + p["cx"] / 2)]
    chave = [v for v in faces + [m["sapatas"][0]["x1"], m["sapatas"][-1]["x0"]] + [p["x"] + s * 1e-7 for p in P for s in (-1, 1)] if 0 <= v <= fim]
    x = np.unique(np.concatenate([np.linspace(0, fim, n), chave]))
    w = np.zeros((len(x), 2))

    def carga(a, b, p):
        """Carga uniforme p (kN/m, para cima) entre a e b."""
        u, v = np.clip(x - a, 0, None), np.clip(x - b, 0, None)
        w[:, 0] += p * (u - v)
        w[:, 1] += p * (u * u - v * v) / 2
    for i, p in enumerate(P, 1):
        if div and i == 2:
            continue
        carga(p["x"] - p["cx"] / 2, p["x"] + p["cx"] / 2, -q[f"N{i}"] / p["cx"])
    if div:
        s1, s2 = m["sapatas"]
        carga(s1["x0"], s1["x1"], (r["R1"] + r["W1"]) / (s1["x1"] - s1["x0"]))
        carga(s1["x1"], s2["x0"], -r["qv"])
        w[x >= P[0]["x"], 1] += r["m1"]
    else:
        b, L = r["base"], m["X"]
        f = reacao(b["V"], b["ex"], L)
        Wp, Mp = b["V"] - r["N"], b["V"] * b["ex"] - r["Mc"]        # pesos próprios: equilibram-se direto no solo
        s = x - L / 2
        p = f(s) - Wp / L * (1 + 12 * (Mp / Wp if Wp else 0) * s / L ** 2)
        dx = np.diff(x)
        # integração exata para trechos lineares: V por trapézios e M pela fórmula do trapézio de cargas
        V = np.concatenate([[0], np.cumsum(dx * (p[1:] + p[:-1]) / 2)])
        M = np.concatenate([[0], np.cumsum(V[:-1] * dx + dx * dx * (2 * p[:-1] + p[1:]) / 6)])
        w[:, 0] += V
        w[:, 1] += M
        for pl, mm in zip(P, (r["m1"], r["m2"])):
            w[x >= pl["x"], 1] += mm
    livre = np.ones(len(x), bool)
    for p in P:
        livre &= (x <= p["x"] - p["cx"] / 2 + 1e-9) | (x >= p["x"] + p["cx"] / 2 - 1e-9)
    return {"x": x, "V": gf * w[:, 0], "M": gf * w[:, 1], "livre": livre}


# ------------------------------------------------------------------ concreto
def _con(mt):
    return mt["fck"], mt["fyk"], mt["gama_c"], mt["gama_s"]


def _fctm(fck):
    return 0.3 * fck ** (2 / 3) if fck <= 50 else 2.12 * math.log(1 + 0.11 * fck)


def _as(n, phi):
    return n * math.pi * (phi / 1000) ** 2 / 4


def secao(Md, b, h, d, As, mt, minima=True):
    """Flexão simples: armadura necessária, adotada e momento resistente. Sem momento, a armadura é só construtiva."""
    r = concreto.flexao(Md, b, d, h, *_con(mt))
    if Md <= 1e-6:
        r.update(As=0.0, As_nec=0.0)
    elif not minima:
        r["As_nec"] = r["As"]
    MRd = concreto.resistente(As, b, d, *_con(mt))
    xd = concreto.linha_neutra(As, b, *_con(mt)) / d
    r.update(As_adot=As, MRd=MRd, xd_adot=xd, razao=Md / MRd if MRd > 0 else math.inf)
    r["ok"] = bool(r["ok"] and r["As_nec"] is not None and As >= r["As_nec"] - 1e-9 and xd <= r["xd_lim"])
    return r


def camadas(n, phi, b, cob, phe, dmax):
    """Distribui n barras em camadas dentro do estribo (NBR 6118, 18.3.2.2). Devolve barras por camada e distância do centro à face."""
    ah, av = max(20.0, phi, 1.2 * dmax), max(20.0, phi, 0.5 * dmax)
    util = b * 1000 - 2 * (cob + phe)
    por = int((util + ah) / (phi + ah) + 1e-9)
    if por < 2:
        raise ErroCaso(f"armadura: não cabem duas barras de {phi:g} mm na largura da viga")
    lin, resto = [], n
    while resto > 0:
        lin.append(min(por, resto))
        resto -= por
    y = [cob + phe + phi / 2 + i * (phi + av) for i in range(len(lin))]
    return {"linhas": lin, "por": por, "y": y, "rec": sum(a * b_ for a, b_ in zip(lin, y)) / n / 1000}


def cortante(VSd, b, d, phi, ramos, s, cob, mt):
    """Estribos verticais, modelo de cálculo I (NBR 6118, 17.4.2.2 e 18.3.3.2)."""
    fck, fcd = mt["fck"], mt["fck"] / mt["gama_c"] * 1e3
    fctd = 0.7 * _fctm(fck) / mt["gama_c"] * 1e3
    fywd = min(mt["fyk"] / mt["gama_s"], 435.0) * 1e3
    VRd2 = 0.27 * (1 - fck / 250) * fcd * b * d
    Vc = 0.6 * fctd * b * d
    calc = max(VSd - Vc, 0.0) / (0.9 * d * fywd)
    mini = 0.2 * _fctm(fck) / min(mt["fyk"], 500.0) * b
    baixo = VSd <= 0.67 * VRd2
    smax = min(0.6 * d, 0.30) if baixo else min(0.3 * d, 0.20)
    stmax = min(d, 0.80) if VSd <= 0.2 * VRd2 else min(0.6 * d, 0.35)
    st = (b - 2 * cob / 1000 - phi / 1000) / max(ramos - 1, 1)
    asw = _as(ramos, phi) / s
    VRd3 = Vc + asw * 0.9 * d * fywd
    r = {"VSd": VSd, "VRd2": VRd2, "Vc": Vc, "calc": calc, "min": mini, "nec": max(calc, mini), "adot": asw, "smax": smax, "stmax": stmax, "st": st, "s": s, "phi": phi,
         "ramos": ramos, "VRd3": VRd3, "fywd": fywd / 1e3, "fctd": fctd / 1e3, "b": b, "d": d}
    r["razao"] = max(VSd / VRd2, r["nec"] / asw)
    r["ok"] = bool(r["razao"] <= 1 + 1e-9 and s <= smax + 1e-9 and st <= stmax + 1e-9)
    # decalagem do diagrama de momentos (17.4.2.2-c)
    r["al"] = min(max(d * VSd / (2 * (VSd - Vc)), 0.5 * d), d) if VSd > Vc else d
    return r


def cortante_laje(VSd, b, d, As, mt):
    """Laje sem armadura para força cortante (NBR 6118, 19.4.1)."""
    fctd = 0.7 * _fctm(mt["fck"]) / mt["gama_c"] * 1e3
    k, rho = max(1.6 - d, 1.0), min(As / (b * d), 0.02)
    v = 0.25 * fctd * k * (1.2 + 40 * rho) * b * d
    return {"VSd": VSd, "VRd1": v, "k": k, "rho": rho, "tRd": 0.25 * fctd, "razao": VSd / v, "ok": bool(VSd <= v), "b": b, "d": d}


def biela(VSd, b, d, mt):
    """Compressão diagonal na face do apoio."""
    v = 0.27 * (1 - mt["fck"] / 250) * mt["fck"] / mt["gama_c"] * 1e3 * b * d
    return {"VSd": VSd, "VRd2": v, "razao": VSd / v, "ok": bool(VSd <= v)}


def ancoragem(e, fim, sinal, phi, h, cota, al, MRd, cob, mt, vao=None):
    """Aproveitamento da barra na ponta esquerda (fim = 'e') ou direita ('d'), com gancho e o diagrama deslocado de al (9.4.2 e 18.3.2.3.1)."""
    x, M = e["x"], np.where(e["livre"], np.maximum(sinal * e["M"], 0.0), 0.0)
    if fim == "d":
        x, M = (vao or x[-1]) - x[::-1], M[::-1]
    fctd = 0.7 * _fctm(mt["fck"]) / mt["gama_c"]
    boa = cota <= 0.30 if h < 0.60 else cota <= h - 0.30          # situação de aderência (9.3.2.1)
    eta1 = {250: 1.0, 500: 2.25, 600: 1.4}[int(mt["fyk"])]
    fbd = eta1 * (1.0 if boa else 0.7) * (1.0 if phi < 32 else (132 - phi) / 100) * fctd
    lb = max(phi / 4 * mt["fyk"] / mt["gama_s"] / fbd, 25 * phi) / 1000
    i = int(np.argmax(M))
    M_ac = np.maximum.accumulate(M[:i + 1])
    pede = np.interp(np.minimum(x[:i + 1] + al, x[i]), x[:i + 1], M_ac) / MRd
    util = x[:i + 1] - cob / 1000
    cap = np.clip((util + 0.3 * lb) / lb, 1e-9, 1.0)
    k = util >= 0
    rz = float(np.max(pede[k] / cap[k])) if k.any() and M[i] > 1e-6 else 0.0
    return {"lb": lb, "fbd": fbd, "boa": boa, "razao": rz, "ok": rz <= 1 + 1e-9}


def _pior(lista):
    return max(lista, key=lambda q: q["razao"])


def _env(es, sinal):
    """Maior momento do sinal dado fora dos pilares, com a posição e o caso."""
    melhor = (0.0, None, None)
    for e in es:
        M = np.where(e["livre"], sinal * e["M"], 0.0)
        i = int(np.argmax(M))
        if M[i] > melhor[0] + 1e-9:
            melhor = (float(M[i]), float(e["x"][i]), e["nome"])
    return melhor


def viga(c, m, es):
    """Dimensiona a viga de equilíbrio ou de rigidez para a envoltória das cargas design."""
    a, mt, b, h = c["armadura"], c["material"], m["bv"], m["hv"]
    sup, inf = (camadas(a[f"nv{k}"], a[f"phi_v{k}"], b, a["cob_v"], a["phi_e"], a["dmax"]) for k in "si")
    out = {"b": b, "h": h}
    for k, lay, sg in (("sup", sup, -1), ("inf", inf, 1)):
        Md, x, nome = _env(es, sg)
        n, phi, d = a["nv" + k[0]], a["phi_v" + k[0]], h - lay["rec"]
        if d <= 0:
            raise ErroCaso("armadura: as barras não cabem na altura da viga")
        r = secao(Md, b, h, d, _as(n, phi), mt)
        r.update(x_sec=x, caso=nome, n=n, phi=phi, camadas=lay)
        out[k] = r
    V = [(float(np.max(np.where(e["livre"], abs(e["V"]), 0))), e) for e in es]
    VSd, e = max(V, key=lambda q: q[0])
    d = min(out["sup"]["d"], out["inf"]["d"])
    out["cort"] = cortante(VSd, b, d, a["phi_e"], a["ramos"], a["s_e"] / 100, a["cob_v"], mt)
    out["cort"].update(caso=e["nome"], x_sec=float(e["x"][int(np.argmax(np.where(e["livre"], abs(e["V"]), 0)))]))
    out["bitola_estribo"] = 5 <= a["phi_e"] <= 1000 * b / 10
    # armadura de pele (17.3.5.2.3 e 18.3.5): 0,10 % da alma por face, até 5 cm²/m, em vigas com mais de 60 cm
    if h > 0.60:
        nec = min(0.001 * b * h, 5e-4 * h)
        vao = h - 2 * (a["cob_v"] + a["phi_e"]) / 1000
        s = vao / (a["np"] + 1)
        out["pele"] = {"nec": nec, "adot": _as(a["np"], a["phi_p"]), "s": s, "smax": min(0.20, d / 3)}
        out["pele"]["ok"] = bool(out["pele"]["adot"] >= nec - 1e-9 and s <= out["pele"]["smax"] + 1e-9)
        out["pele"]["razao"] = nec / out["pele"]["adot"] if out["pele"]["adot"] else math.inf
    if m["forma"] == "divisa":
        out["costura"] = 0.4 * (out["sup"]["As"] or 0.0)
    out["anc"] = _ancorar(es, h, {"sup": (a["phi_vs"], out["sup"]), "inf": (a["phi_vi"], out["inf"])}, out["cort"]["al"], a["cob_v"] + a["phi_e"], mt, m["viga"][1])
    out["ok"] = all(out[k]["ok"] for k in ("sup", "inf", "cort")) and out["bitola_estribo"] and out.get("pele", {"ok": True})["ok"]
    return out


def _ancorar(es, h, barras, al, cob, mt, vao):
    out = []
    for k, (phi, r) in barras.items():
        for fim, nome in (("e", "esquerda"), ("d", "direita")):
            a = _pior([ancoragem(e, fim, -1 if k == "sup" else 1, phi, h, r["d"] if k == "sup" else h - r["d"], al, r["MRd"], cob, mt, vao) for e in es])
            out.append({**a, "barra": k, "fim": nome, "phi": phi})
    return out


def _dist(As_m, h):
    """Armadura de distribuição por metro (NBR 6118, tabela 19.1)."""
    return max(0.2 * As_m, 0.9e-4, 0.5 * 0.0015 * h)


def aba(c, B, bf, h, V, G, ey, conc, cob_extra=0.0):
    """Laje em balanço ao lado da viga, por metro na direção x. conc: maior reação por metro em x dividida por V (1/m)."""
    a, mt, gf = c["armadura"], c["material"], c["material"]["gama_f"]
    f = reacao(V, ey, B)
    if f is None:
        return None
    k = conc * (V - G) / V
    bal = (B - bf) / 2
    d = h - (a["cob"] + cob_extra + a["phi_t"] / 2) / 1000
    y = bf / 2 + (np.arange(400) + 0.5) / 400 * bal
    p = np.maximum(f(y), f(-y)) * k                                # kPa, no lado mais carregado
    dy = bal / 400
    M = float((p * (y - bf / 2)).sum() * dy)
    Vf = float(p.sum() * dy)
    Vd = float(p[y > bf / 2 + d].sum() * dy)
    As = _as(1, a["phi_t"]) / (a["s_t"] / 100)
    r = secao(gf * M, 1.0, h, d, As, mt)
    s = a["s_t"] / 100
    smax = min(0.20, 2 * h)
    r.update(M=M, V=Vf, bal=bal, p_max=float(p.max()), s=s, smax=smax, phi=a["phi_t"], biela=biela(gf * Vf, 1.0, d, mt), laje=cortante_laje(gf * Vd, 1.0, d, As, mt), ey=ey)
    r["ok"] = bool(r["ok"] and s <= smax + 1e-9)
    nec = _dist(r["As_nec"] or 0.0, h)
    sd = a["s_d"] / 100
    r["dist"] = {"nec": nec, "adot": _as(1, a["phi_d"]) / sd, "s": sd, "smax": 0.33, "phi": a["phi_d"]}
    r["dist"]["ok"] = bool(r["dist"]["adot"] >= nec - 1e-9 and sd <= 0.33 + 1e-9)
    r["cort"] = _pior([r["biela"], r["laje"]])
    r["ok_cort"] = r["biela"]["ok"] and r["laje"]["ok"]
    r["razao_tot"] = max(r["razao"], r["As_nec"] / As if r["As_nec"] else math.inf)
    return r


def _concentracao(m, b, L):
    """Maior reação por metro em x dividida por V."""
    f = reacao(b["V"], b["ex"], L)
    return None if f is None else float(max(f(-L / 2), f(L / 2))) / b["V"]


def laje_associada(c, m, comb, es):
    """Sapata associada sem viga: a sapata inteira trabalha como viga em x e em faixas sob os pilares em y."""
    a, mt, gf, B, h = c["armadura"], c["material"], c["material"]["gama_f"], m["Y"], m["sapatas"][0]["t"]
    out = {"b": B, "h": h}
    estribo = 0.0
    di0 = h - (a["cob"] + a["phi_i"] / 2) / 1000
    viga_ = B < 5 * di0                                            # NBR 6118, 19.4: laje só com largura de pelo menos 5d
    if viga_:
        estribo = a["phi_e"]
    for k, sg in (("sup", -1), ("inf", 1)):
        Md, x, nome = _env(es, sg)
        n, phi = a["n" + k[0]], a["phi_" + k[0]]
        d = h - (a["cob"] + estribo + phi / 2) / 1000
        r = secao(Md, B, h, d, _as(n, phi), mt)
        esp = (B - 2 * (a["cob"] + estribo) / 1000 - phi / 1000) / (n - 1) if n > 1 else math.inf
        smax = min(0.20, 2 * h)
        r.update(x_sec=x, caso=nome, n=n, phi=phi, esp=esp, smax=smax)
        r["ok"] = bool(r["ok"] and (Md <= 1e-6 or esp <= smax + 1e-9))
        out[k] = r
    d = min(out["sup"]["d"], out["inf"]["d"])
    face = max(((float(np.max(np.where(e["livre"], abs(e["V"]), 0))), e["nome"]) for e in es), key=lambda q: q[0])
    out["biela"] = biela(face[0], B, d, mt)
    if viga_:
        out["cort"] = cortante(face[0], B, d, a["phi_e"], a["ramos"], a["s_e"] / 100, a["cob"], mt)
        out["cort"]["caso"] = face[1]
        out["al"] = out["cort"]["al"]
    else:
        Vd = 0.0
        for e in es:
            fora = e["livre"].copy()
            for p in m["pilares"]:
                fora &= (e["x"] <= p["x"] - p["cx"] / 2 - d) | (e["x"] >= p["x"] + p["cx"] / 2 + d)
            if fora.any():
                Vd = max(Vd, float(np.max(np.where(fora, abs(e["V"]), 0))))
        out["cort"] = cortante_laje(Vd, B, d, min(out["sup"]["As_adot"], out["inf"]["As_adot"]), mt)
        out["cort"]["caso"] = face[1]
        out["al"] = 1.5 * d
    out["como_viga"] = viga_
    # faixas transversais: a carga do pilar se espalha na largura B
    dt = h - (a["cob"] + estribo + a["phi_i"] + a["phi_t"] / 2) / 1000
    out["faixas"] = []
    lim = [0.0, m["X"]]
    for i, p in enumerate(m["pilares"], 1):
        x0, x1 = max(p["x"] - p["cx"] / 2 - a["faixa"] * dt, lim[0]), min(p["x"] + p["cx"] / 2 + a["faixa"] * dt, lim[1])
        As = _as(1, a["phi_t"]) / (a["s_f"] / 100) * (x1 - x0)
        rs = []
        for q in comb:
            if q["tipo"] != "design":
                continue
            f, bal = reacao(q["base"]["V"], q["base"]["ey"], B), (B - p["cy"]) / 2
            y = p["cy"] / 2 + (np.arange(400) + 0.5) / 400 * bal
            w = np.maximum(f(y), f(-y)) / q["base"]["V"] * q["carga"][f"N{i}"]
            M = float((w * (y - p["cy"] / 2)).sum() * bal / 400)
            r = secao(gf * M, x1 - x0, h, dt, As, mt)
            r.update(M=M, caso=q["nome"], N=q["carga"][f"N{i}"], bal=bal, x0=x0, x1=x1, s=a["s_f"] / 100, phi=a["phi_t"], pilar=i, smax=min(0.20, 2 * h))
            r["ok"] = bool(r["ok"] and r["s"] <= r["smax"] + 1e-9)
            rs.append(r)
        out["faixas"].append(_pior(rs))
    nec = 0.0015 * h
    s = a["s_t"] / 100
    out["fora"] = {"nec": nec, "adot": _as(1, a["phi_t"]) / s, "s": s, "smax": min(0.20, 2 * h), "phi": a["phi_t"]}
    out["fora"]["ok"] = bool(out["fora"]["adot"] >= nec - 1e-9 and s <= out["fora"]["smax"] + 1e-9)
    # punção em cada pilar, com o contorno limitado à metade do vão entre eles
    L, meio = m["X"], (m["p1"] + m["pilares"][0]["cx"] / 2 + m["p2"] - m["pilares"][1]["cx"] / 2) / 2 - m["X"] / 2
    rho = min(out["inf"]["As_adot"] / (B * h), out["fora"]["adot"] / h)
    dm = (min(out["inf"]["d"], out["sup"]["d"]) + dt) / 2
    base = S.ret(-L / 2, L / 2, -B / 2, B / 2)
    mm = {"area": L * B, "strip": False, "X": L, "Y": B, "base": base}
    out["puncao"] = []
    for i, p in enumerate(m["pilares"], 1):
        px = p["x"] - L / 2
        pil = S.ret(px - p["cx"] / 2, px + p["cx"] / 2, -p["cy"] / 2, p["cy"] / 2)
        lim = S.ret(-L / 2, meio, -B / 2, B / 2) if i == 1 else S.ret(meio, L / 2, -B / 2, B / 2)
        r = _pior([{**concreto.puncao(mm, gf * q["carga"][f"N{i}"], gf * q["carga"][f"Mx{i}"], gf * q["carga"][f"My{i}"], dm, rho, mt["fck"], mt["gama_c"], pil, lim, a_max=(B - p["cy"]) / 2),
                    "caso": q["nome"], "pilar": i} for q in comb if q["tipo"] == "design"])
        out["puncao"].append(r)
    out["anc"] = _ancorar(es, h, {"sup": (a["phi_s"], out["sup"]), "inf": (a["phi_i"], out["inf"])}, out["al"], a["cob"], mt, m["X"])
    out["ok"] = all(out[k]["ok"] for k in ("sup", "inf", "cort", "biela", "fora")) and all(f["ok"] for f in out["faixas"]) and all(p["ok"] for p in out["puncao"])
    return out


# ------------------------------------------------------------------ cálculo completo
def bases(c, m):
    """Equilíbrio e resultantes no fundo de cada sapata, sem as verificações (rápido)."""
    comb = [equilibrio(c, m, q) for q in c["cargas"]]
    eqs = equivalentes(c, m, comb)
    from . import formas
    for i, e in enumerate(eqs):
        e["m"] = formas.montar(e["c"]["geometria"])
        e["pm"] = calculo.permanentes(e["c"], e["m"])
        e["bases"] = [calculo.na_base(e["c"], e["m"], q, e["pm"]) for q in e["c"]["cargas"]]
        for q, b in zip(comb, e["bases"]):
            q.setdefault("bs", []).append(b)
    for q in comb:
        q["base"] = q["bs"][0]
    return comb, eqs


def impossivel(m, comb, eqs):
    """Motivos que impedem o cálculo: resultante fora da base ou sapata interna levantada."""
    out = []
    for q in comb:
        if m["forma"] == "divisa":
            if q["R1"] <= 0:
                out.append(f"“{q['nome']}”: os momentos levantam a sapata de divisa. Aumente a distância entre os pilares ou reveja as cargas.")
            if q["N2_cheio"] + q["W2"] <= 0:
                out.append(f"“{q['nome']}”: o alívio ({q['dN']:.0f} kN) é maior que a carga do pilar interno ({q['carga']['N2']:.0f} kN) e a sapata interna seria tracionada. "
                           "A NBR 6122 manda reestudar o projeto nesse caso.")
        for e, b in zip(eqs, q["bs"]):
            if b["V"] <= 0 or b["carga"]["N"] <= 0 or b["rx"] >= 0.5 - 1e-9 or b["ry"] >= 0.5 - 1e-9:
                out.append(f"“{q['nome']}”: na {e['nome'].lower()} a resultante cai fora da base.")
    return out


def concreto_conjunto(c, m, comb, eqs):
    """Esforços e dimensionamento da viga e das lajes; não inclui a sapata interna da divisa (sapata comum)."""
    gf = c["material"]["gama_f"]
    es = []
    for q in comb:
        if q["tipo"] == "design":
            e = esforcos(m, q, gf)
            e["nome"] = q["nome"]
            es.append(e)
    r = {"esforcos": es}
    if m["hv"]:
        r["viga"] = viga(c, m, es)
        s, i = m["sapatas"][0], 0
        abas = []
        for q in comb:
            if q["tipo"] == "design":
                b = q["bs"][i]
                a = aba(c, s["y"], m["bv"], s["t"], b["V"], b["G"], b["ey"], _concentracao(m, b, s["x1"] - s["x0"]))
                a["caso"] = q["nome"]
                abas.append(a)
        r["aba"] = max(abas, key=lambda a: a["razao"])
        r["aba_cort"] = max(abas, key=lambda a: a["cort"]["razao"])
    else:
        r["laje"] = laje_associada(c, m, comb, es)
    return r


def _linha(id_, nome, valor, sinal, limite, ok, casas=2):
    return {"id": id_, "nome": nome, "valor": None if valor is None or math.isinf(valor) else float(valor), "sinal": sinal, "limite": limite, "ok": None if ok is None else bool(ok), "casas": casas}


def _linhas_concreto(m, r):
    out = []
    if m["hv"]:
        v, n = r["viga"], FORMAS[m["forma"]]["viga"]
        N = n[0].upper() + n[1:]
        for k, t in (("sup", "superiores"), ("inf", "inferiores")):
            out.append(_linha("viga_" + k, f"{N}, barras {t}: Md/MRd", v[k]["razao"], "≤", 1.0, v[k]["ok"]))
        out.append(_linha("viga_biela", f"{N}, biela: VSd/VRd2", v["cort"]["VSd"] / v["cort"]["VRd2"], "≤", 1.0, v["cort"]["VSd"] <= v["cort"]["VRd2"]))
        out.append(_linha("viga_estribo", f"{N}, estribos: Asw necessária/adotada", v["cort"]["nec"] / v["cort"]["adot"], "≤", 1.0, v["cort"]["ok"]))
        if "pele" in v:
            out.append(_linha("viga_pele", f"{N}, armadura de pele: necessária/adotada", v["pele"]["razao"], "≤", 1.0, v["pele"]["ok"]))
        s = "Sapata de divisa" if m["forma"] == "divisa" else "Sapata"
        a, b = r["aba"], r["aba_cort"]
        out += [_linha("aba", f"{s}, barras paralelas a y: Md/MRd", a["razao"], "≤", 1.0, a["ok"]), _linha("aba_cort", f"{s}, cortante: maior VSd/VRd", b["cort"]["razao"], "≤", 1.0, b["ok_cort"]),
                _linha("aba_dist", f"{s}, armadura de distribuição: necessária/adotada", a["dist"]["nec"] / a["dist"]["adot"], "≤", 1.0, a["dist"]["ok"])]
        return out
    v = r["laje"]
    for k, t in (("sup", "superiores"), ("inf", "inferiores")):
        out.append(_linha("laje_" + k, f"Barras {t} paralelas a x: Md/MRd", v[k]["razao"], "≤", 1.0, v[k]["ok"]))
    for f in v["faixas"]:
        out.append(_linha(f"faixa{f['pilar']}", f"Barras paralelas a y na faixa do pilar {f['pilar']}: Md/MRd", f["razao"], "≤", 1.0, f["ok"]))
    out.append(_linha("fora", "Barras paralelas a y fora das faixas: mínima/adotada", v["fora"]["nec"] / v["fora"]["adot"], "≤", 1.0, v["fora"]["ok"]))
    out.append(_linha("laje_cort", "Estribos da sapata: Asw necessária/adotada" if v["como_viga"] else "Força cortante sem estribos: VSd/VRd1", v["cort"]["nec"] / v["cort"]["adot"] if v["como_viga"] else v["cort"]["razao"], "≤", 1.0, v["cort"]["ok"]))
    out.append(_linha("laje_biela", "Compressão diagonal na face do pilar: VSd/VRd2", v["biela"]["razao"], "≤", 1.0, v["biela"]["ok"]))
    out += [_linha(f"puncao{p['pilar']}", f"Punção no pilar {p['pilar']}: maior τSd/τRd", p["razao"], "≤", 1.0, p["ok"]) for p in v["puncao"]]
    return out


def sugestao(c, m, comb):
    """Medida que põe a resultante no centro da sapata associada, pela média das cargas de serviço."""
    if m["forma"] == "divisa":
        return None
    serv = [q["x_cg"] for q in comb if q["tipo"] == "service"]
    x = sum(serv) / len(serv)
    g = c["geometria"]
    bx = 2 * x - (m["p2"] + g["cx2"] / 2)
    if bx >= 0:
        return {"x_cg": x, "campo": "bx", "valor": bx}
    return {"x_cg": x, "campo": "ax", "valor": g["ax"] + (m["X"] - 2 * x)}


def calcular(c):
    m = montar(c["geometria"])
    comb, eqs = bases(c, m)
    r = {"forma": m["forma"], "modelo": m, "comb": comb, "eq": eqs, "avisos": [], "linhas": [], "fora": False, "volume": m["volume"], "sugestao": sugestao(c, m, comb)}
    motivos = impossivel(m, comb, eqs)
    if not motivos:
        for e in eqs:
            e["r"] = calculo.calcular(e["c"])
            if e["r"]["fora"]:
                motivos.append(f"Na {e['nome'].lower()} a resultante cai fora da base ou perto demais da borda.")
    if motivos:
        r.update(ok=False, fora=True, avisos=motivos)
        return r
    L = r["linhas"]
    for i, e in enumerate(eqs):
        x, v, pre = e["r"], e["r"]["verificacoes"], (e["nome"] + ": ") if len(eqs) > 1 else ""
        nome = lambda t: pre + t if pre else t[0].upper() + t[1:]  # noqa: B023, E731
        L += [_linha(f"cap{i}", nome("capacidade de carga (FS)"), x["FS_v"], "≥", c["FS_v"], v["capacidade"]), _linha(f"desl{i}", nome("deslizamento (FS)"), x["FS_h"], "≥", c["FS_h"], v["deslizamento"]),
              _linha(f"exc{i}", nome("excentricidade e/B"), x["e_rel"], "≤", c["e_adm"], v["excentricidade"], 3), _linha(f"rec{i}", nome("recalque (mm)"), x["s"], "≤", c["s_max"], v.get("recalque"), 1),
              _linha(f"rot{i}", nome("rotação (mm/m)"), x["rot"], "≤", c["rot_max"], v.get("rotacao"))]
        if not e["so_solo"]:
            con, p = x["critica_c"]["conc"], x["critica_p"]["conc"]["puncao"]
            L += [_linha(f"flex_{k}", nome(f"barras paralelas a {k}: Md/MRd"), f["razao"], "≤", 1.0, f["ok"]) for k, f in con["flexao"].items()]
            L.append(_linha("punc", nome("punção: maior τSd/τRd"), p["razao"], "≤", 1.0, p["ok"]))
    if m["forma"] == "divisa":
        dif = []
        for q, b1, b2 in zip(comb, eqs[0]["r"]["bases"], eqs[1]["r"]["bases"]):
            if q["tipo"] == "service":
                dif.append({"nome": q["nome"], "s1": b1["rec"]["s"], "s2": b2["rec"]["s"], "delta": (b1["rec"]["s"] - b2["rec"]["s"]) / q["l"]})
        r["diferencial"] = max(dif, key=lambda q: abs(q["delta"]))
        L.append(_linha("dist", "Recalque diferencial entre as sapatas (mm/m)", abs(r["diferencial"]["delta"]), "≤", c["rot_max"], abs(r["diferencial"]["delta"]) <= c["rot_max"] if c["rot_max"] else None))
    r.update(concreto_conjunto(c, m, comb, eqs))
    L += _linhas_concreto(m, r)
    r["ok"] = all(x["ok"] is not False for x in L)
    _avisos(c, m, r)
    r["avisos"] = por_extenso(m["forma"], r["avisos"])
    return r


def _br(v, casas=2):
    return f"{v:.{casas}f}".replace(".", ",")


def _avisos(c, m, r):
    av, a = r["avisos"], c["armadura"]
    for t in tabela_armadura(m, r):
        if not t["ok"] and t["nec"] is not None and t["adot"] < t["nec"]:
            av.append(f"{t['nome']}: a armadura adotada, {_br(t['adot'])} {t['un']}, é menor que a necessária (ou mínima), {_br(t['nec'])} {t['un']}.")
    peca = r.get("viga") or r["laje"]
    ruins = [x for x in peca["anc"] if not x["ok"]]
    if ruins:
        nomes = " e ".join(sorted({("superiores" if x["barra"] == "sup" else "inferiores") + " na ponta " + x["fim"] for x in ruins}))
        av.append(f"Ancoragem: o gancho na ponta não basta para as barras {nomes}. Feche essas barras em laço no plano horizontal, use bitola menor ou aumente a quantidade.")
    if m["hv"] and a["cob_v"] < a["cob"] + a["phi_t"] - 1e-9:
        av.append(f"As barras paralelas a y passam por baixo da viga: para caberem, o cobrimento dos estribos da viga teria de ser de pelo menos {_br(a['cob'] + a['phi_t'], 1)} mm.")
    s = r["sugestao"]
    if s and abs(s["x_cg"] - m["X"] / 2) > 0.005:
        fim = (f"Com {s['campo']} = {_br(s['valor'])} m ela coincide com o centro da sapata." if s["valor"] >= 0 else "Para centrar, a sapata teria de ser trapezoidal.")
        av.append(f"A resultante das cargas de serviço fica a {_br(s['x_cg'])} m da borda esquerda, e o centro da sapata, a {_br(m['X'] / 2)} m. " + fim)
    if not c["s_max"]:
        av.append("Recalque calculado sem limite informado: compare com o admissível da estrutura.")


# ------------------------------------------------------------------ ajuste das armaduras e busca de dimensões
def _teto(v):
    return math.ceil(v - 1e-9)


def _esp(nec_m, phi, smax):
    """Espaçamento em cm inteiros para a área nec_m (m²/m)."""
    s = min(_as(1, phi) / nec_m if nec_m else smax, smax)
    return max(math.floor(s * 100 + 1e-6), 1)


def armar(c, m=None, comb=None, eqs=None):
    """Menores quantidades e maiores espaçamentos que atendem, com as bitolas informadas. None se a seção não resiste."""
    c = copy.deepcopy(c)
    m = m or montar(c["geometria"])
    if comb is None:
        comb, eqs = bases(c, m)
        if impossivel(m, comb, eqs):
            return None
    a = c["armadura"]
    if m["forma"] == "divisa":
        a.update(nx=2, ny=2)
        d = dimensionar._barras(equivalentes(c, m, comb)[1]["c"])
        if d is None:
            return None
        a.update(nx=d["armadura"]["nx"], ny=d["armadura"]["ny"])
    for k in ("nvs", "nvi", "ns", "ni"):
        if k in a:
            a[k] = 2
    for _ in range(6):
        antes = dict(a)
        r = concreto_conjunto(c, m, comb, eqs)
        peca = r.get("viga") or r["laje"]
        for k in ("sup", "inf"):
            x, chave = peca[k], ("nv" if m["hv"] else "n") + k[0]
            if x["As_nec"] is None:
                return None
            n = max(_teto(x["As_nec"] / _as(1, x["phi"])), 2)
            if not m["hv"] and x["Md"] > 1e-6:
                n = max(n, _teto((m["Y"] - 2 * a["cob"] / 1000) / x["smax"]) + 1)
            a[chave] = max(n, a[chave])
        if m["hv"]:
            v, b = r["viga"], r["aba"]
            q = v["cort"]
            if q["VSd"] > q["VRd2"] or b["As_nec"] is None:
                return None
            a["ramos"] = 2
            while (m["bv"] - 2 * a["cob_v"] / 1000) / (a["ramos"] - 1) > q["stmax"] or _as(a["ramos"], a["phi_e"]) / q["nec"] < 0.08:
                a["ramos"] += 2
                if a["ramos"] > 12:
                    return None
            a["s_e"] = max(math.floor(min(_as(a["ramos"], a["phi_e"]) / q["nec"], q["smax"]) * 100 + 1e-6), 1)
            if "pele" in v:
                p = v["pele"]
                vao = m["hv"] - 2 * (a["cob_v"] + a["phi_e"]) / 1000
                a["np"] = max(_teto(p["nec"] / _as(1, a["phi_p"])), _teto(vao / p["smax"]) - 1)
            else:
                a["np"] = 0
            a["s_t"] = _esp(b["As_nec"], a["phi_t"], b["smax"])
            a["s_d"] = _esp(_dist(b["As_nec"], b["h"]), a["phi_d"], 0.33)
        else:
            v = r["laje"]
            if any(f["As_nec"] is None for f in v["faixas"]):
                return None
            a["s_f"] = min(_esp(f["As_nec"] / (f["x1"] - f["x0"]), a["phi_t"], f["smax"]) for f in v["faixas"])
            a["s_t"] = _esp(v["fora"]["nec"], a["phi_t"], v["fora"]["smax"])
            if v["como_viga"]:
                q = v["cort"]
                if q["VSd"] > q["VRd2"]:
                    return None
                a["ramos"] = max(2, _teto((m["Y"] - 2 * a["cob"] / 1000) / q["stmax"]) + 1)
                a["ramos"] += a["ramos"] % 2
                a["s_e"] = max(math.floor(min(_as(a["ramos"], a["phi_e"]) / q["nec"], q["smax"]) * 100 + 1e-6), 1)
        if a == antes:
            break
    return c


def buscar(c, quantas=8):
    import itertools
    o, F = c.get("otimizador") or {}, FORMAS[c["geometria"]["forma"]]
    fx = {k: v for k in F["campos"] + F["alt"] if (v := dimensionar._faixa(o, k))}
    if not fx:
        raise ErroCaso("dimensionar: informe a faixa de pelo menos uma medida")
    n = math.prod(len(v) for v in fx.values())
    if n > dimensionar.MAX:
        raise ErroCaso(f"dimensionar: {n} combinações; aumente o passo para ficar em até {dimensionar.MAX}")
    cand = []
    for vs in itertools.product(*fx.values()):
        g = {**c["geometria"], **dict(zip(fx, vs))}
        try:
            m = montar(g)
        except ErroCaso:
            continue
        if m["hc"] <= c["d"] + 1e-9:
            cand.append((m["volume"], g, m))
    cand.sort(key=lambda q: q[0])
    out = []
    for vol, g, m in cand:
        d = {**c, "geometria": g}
        comb, eqs = bases(d, m)
        if any(b["rt"] > d["e_adm"] for e in eqs for b in e["bases"]) or impossivel(m, comb, eqs):
            continue
        caps = [calculo.capacidade(e["c"], e["m"], b) for e in eqs for b in e["bases"] if b["tipo"] == "design"]
        if any(k.get("fora") or k["FS"] < d["FS_v"] or k["FS_h"] < d["FS_h"] for k in caps):
            continue
        try:
            d = armar(d, m, comb, eqs)
        except ErroCaso:
            continue
        if not d or not all(x["ok"] for x in _linhas_concreto(m, concreto_conjunto(d, m, comb, eqs))):
            continue
        r = calcular(d)
        if r["ok"]:
            out.append({"geometria": g, "armadura": d["armadura"], "volume": vol, "FS_v": min(e["r"]["FS_v"] for e in eqs_(r)), "FS_h": min(e["r"]["FS_h"] for e in eqs_(r)),
                        "e_rel": max(e["r"]["e_rel"] for e in eqs_(r)), "s": max(e["r"]["s"] for e in eqs_(r))})
            if len(out) >= quantas:
                break
    return {"campos": list(fx), "combinacoes": n, "passam": len(out), "alternativas": out}


def eqs_(r):
    return r["eq"]


# ------------------------------------------------------------------ desenho e resumo
def desenho(m):
    """Peças para a vista 3D, o corte e a planta; x com origem no meio do conjunto."""
    x0, hc = -m["X"] / 2, m["hc"]
    q = lambda a, b, y: S.ret(round(x0 + a, 6), round(x0 + b, 6), -y / 2, y / 2)  # noqa: E731
    bl = lambda h0, h1, f, **k: {**S.bloco(h0, h1, f), **k}  # noqa: E731
    P, sap, v = m["pilares"], m["sapatas"], m["viga"]
    pil = [bl(hc, None, q(p["x"] - p["cx"] / 2, p["x"] + p["cx"] / 2, p["cy"]), pil=True) for p in P]
    fixos, porx = [], []
    if m["forma"] == "divisa":
        for i, s in enumerate(sap):
            g = [bl(0.0, s["t"], q(s["x0"], s["x1"], s["y"]))]
            if hc > s["t"] + 1e-9:
                g.append(bl(s["t"], hc, q(s["x0"], min(s["x1"], v[1]), m["bv"])))
            porx.append(g + [pil[i]])
        if m["livre"] > 1e-9:
            porx.insert(1, [bl(0.0, hc, q(sap[0]["x1"], sap[1]["x0"], m["bv"]))])
    else:
        fixos = [bl(0.0, sap[0]["t"], q(0, m["X"], m["Y"]))]
        if v and hc > sap[0]["t"] + 1e-9:
            fixos.append(bl(sap[0]["t"], hc, q(0, m["X"], m["bv"])))
        porx = [[p] for p in pil]
    return {"conj": m["forma"], "X": m["X"], "Y": m["Y"], "px": 0.0, "py": 0.0, "t": hc, "hc": hc, "hv": m["hv"], "bv": m["bv"], "fixos": fixos, "porx": porx, "viga": v,
            "sapatas": sap, "pilares": [{**p, "x": round(x0 + p["x"], 6)} for p in P], "L3": max(m["Y"], 0.5 * m["X"])}


def padroes(f):
    """Valores para começar um caso novo ao trocar o tipo na interface; são dados do usuário e ficam à vista nos campos."""
    g = {"ax": 0.0, "l": 4.0, "cx1": 0.3, "cy1": 0.3, "cx2": 0.4, "cy2": 0.4, "bv": 0.4}
    if f == "divisa":
        g.update(x1=1.4, y1=2.6, x2=2.2, y2=2.2, t1=0.5, t2=0.6, hv=0.8)
    else:
        g.update(bx=0.8, y=2.2, t=0.7 if f == "associada" else 0.45, ax=0.4)
        if f == "associada_viga":
            g["hv"] = 0.9
        else:
            g.pop("bv")
    a = {"nvs": 8, "phi_vs": 20, "nvi": 4, "phi_vi": 16, "phi_e": 10, "ramos": 4, "s_e": 12, "np": 5, "phi_p": 10, "cob_v": 60, "phi_t": 12.5, "s_t": 12, "phi_d": 10, "s_d": 15,
         "nx": 14, "phi_x": 12.5, "ny": 14, "phi_y": 12.5, "ni": 14, "phi_i": 16, "ns": 14, "phi_s": 16, "faixa": 0.5, "s_f": 12, "cob": 45, "dmax": 19}
    return g, {k: a[k] for k in ARMADURA[f]}


def tabela_armadura(m, r):
    """Armaduras necessárias e adotadas, para a tela e para a memória."""
    out = []

    def add(nome, nec, adot, un, det, ok):
        out.append({"nome": nome, "nec": None if nec is None else nec * 1e4, "adot": adot * 1e4, "un": un, "det": det, "ok": bool(ok)})
    bar = lambda n, phi: f"{n} φ {_br(phi, 1)} mm"  # noqa: E731
    ca = lambda phi, s: f"φ {_br(phi, 1)} mm a cada {_br(100 * s, 1 if abs(100 * s - round(100 * s)) > 1e-6 else 0)} cm"  # noqa: E731
    if m["hv"]:
        v, a, n = r["viga"], r["aba"], FORMAS[m["forma"]]["viga"]
        for k, t in (("sup", "superiores"), ("inf", "inferiores")):
            add(f"{n[0].upper()}{n[1:]}, barras {t}", v[k]["As_nec"], v[k]["As_adot"], "cm²", bar(v[k]["n"], v[k]["phi"]), v[k]["ok"])
        q = v["cort"]
        add(f"{n[0].upper()}{n[1:]}, estribos", q["nec"], q["adot"], "cm²/m", ca(q["phi"], q["s"]) + f", {q['ramos']} ramos", q["ok"])
        if "pele" in v:
            add(f"{n[0].upper()}{n[1:]}, armadura de pele por face", v["pele"]["nec"], v["pele"]["adot"], "cm²", f"a cada {_br(100 * v['pele']['s'], 1)} cm", v["pele"]["ok"])
        s = "Sapata de divisa" if m["forma"] == "divisa" else "Sapata"
        add(f"{s}, barras paralelas a y", a["As_nec"], a["As_adot"], "cm²/m", ca(a["phi"], a["s"]), a["ok"])
        add(f"{s}, distribuição paralela a x", a["dist"]["nec"], a["dist"]["adot"], "cm²/m", ca(a["dist"]["phi"], a["dist"]["s"]), a["dist"]["ok"])
    else:
        v = r["laje"]
        for k, t in (("sup", "superiores"), ("inf", "inferiores")):
            add(f"Barras {t} paralelas a x", v[k]["As_nec"], v[k]["As_adot"], "cm²", bar(v[k]["n"], v[k]["phi"]), v[k]["ok"])
        for f in v["faixas"]:
            add(f"Barras paralelas a y, faixa do pilar {f['pilar']} ({_br(f['x1'] - f['x0'])} m)", f["As_nec"], f["As_adot"], "cm²", ca(f["phi"], f["s"]), f["ok"])
        add("Barras paralelas a y, fora das faixas", v["fora"]["nec"], v["fora"]["adot"], "cm²/m", ca(v["fora"]["phi"], v["fora"]["s"]), v["fora"]["ok"])
        if v["como_viga"]:
            q = v["cort"]
            add("Estribos", q["nec"], q["adot"], "cm²/m", ca(q["phi"], q["s"]) + f", {q['ramos']} ramos", q["ok"])
    for e in r["eq"]:
        if not e["so_solo"]:
            for k, f in e["r"]["critica_c"]["conc"]["flexao"].items():
                add(f"Sapata interna, barras paralelas a {k}", f["As_nec"], f["As_adot"], "cm²", bar(f["n"], f["phi"]), f["ok"])
    return out
