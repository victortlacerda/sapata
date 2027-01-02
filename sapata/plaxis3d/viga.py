# -*- coding: utf-8 -*-
"""Viga de equilíbrio (alavanca) da sapata de divisa: redistribuição de carga por estática e armadura pela NBR 6118:2023.

Estática (pilar de divisa P1, sapata 1 com reação uniforme R1, pilar interno P2; s medido do eixo de P1 para P2):
    R1 = P1 · l / (l - e)      ΔP = R1 - P1 = P1 · e / (l - e)      R2 = P2 - ΔP
com l = distância entre os pilares e e = distância do pilar de divisa ao centro da sapata 1, na direção da viga.
O momento traciona a face de cima. Unidades: m, kN, kPa; armaduras em cm² (longitudinal) e cm²/m (estribos).
"""
from __future__ import annotations

import math

GF, GC, GS, FYK = 1.4, 1.4, 1.15, 500.0      # NBR 6118:2023: combinação normal, aço CA-50
BITOLAS = (10.0, 12.5, 16.0, 20.0, 25.0)     # mm
ESTRIBOS = (6.3, 8.0, 10.0, 12.5)


def redistribuicao(p1, p2, centro, L, W, rot_graus):
    """p1, p2 = {"x", "y", "a", "b", "carga_kN"} em coordenadas do modelo; centro, L, W e rot da sapata de divisa.
    Devolve o equilíbrio e os esforços em serviço; ValueError se a geometria não tem equilíbrio."""
    dx, dy = p2["x"] - p1["x"], p2["y"] - p1["y"]
    vao = math.hypot(dx, dy)
    if vao < 0.5:
        raise ValueError("os dois pilares estão a menos de 0,5 m")
    ux, uy = dx / vao, dy / vao
    cx, cy = centro[0] - p1["x"], centro[1] - p1["y"]
    e, t = cx * ux + cy * uy, -cx * uy + cy * ux
    if e < -1e-6:
        raise ValueError("a viga sai para fora da sapata: o pilar interno está do lado da divisa")
    if vao - e < 0.5:
        raise ValueError("o centro da sapata de divisa está em cima do pilar interno")
    a = math.atan2(uy, ux) - math.radians(rot_graus)
    c, s = abs(math.cos(a)), abs(math.sin(a))
    ext, bp = L * c + W * s, p1["a"] * c + p1["b"] * s        # sapata e pilar medidos na direção da viga
    P1 = p1["carga_kN"]
    R1 = P1 * vao / (vao - e)
    dP = R1 - P1

    def esforcos(x):
        """(V, M) na seção a x do eixo do pilar de divisa; M > 0 traciona em cima."""
        n = min(max(x + bp / 2, 0.0), bp)
        r = min(max(x - (e - ext / 2), 0.0), ext)
        V = P1 * n / bp - R1 * r / ext
        M = P1 * n / bp * (x - (-bp / 2 + n / 2)) - R1 * r / ext * (x - (e - ext / 2 + r / 2))
        return V, M
    xs = [bp / 2 + (vao - bp / 2) * k / 400 for k in range(401)]
    VM = [esforcos(x) for x in xs]
    return {"vao": vao, "e": e, "transversal": abs(t), "P1": P1, "P2": p2["carga_kN"], "R1": R1, "dP": dP,
            "R2": p2["carga_kN"] - dP, "M": max(m for _, m in VM), "V": max(abs(v) for v, _ in VM),
            "diagrama": [[round(x, 4), round(v, 3), round(m, 3)] for x, (v, m) in list(zip(xs, VM))[::10]]}


def eta_c(fck):
    """Redutor ηc do concreto acima de 40 MPa (NBR 6118:2023, 8.2.10.1)."""
    return 1.0 if fck <= 40 else (40 / fck) ** (1 / 3)


def _as(Md, b, d, fcd, fyd):
    """fcd já com o redutor ηc. (As em m², x/d) da seção retangular com armadura simples; (None, None) se não couber. fck até 50 MPa."""
    r = 1 - 2 * Md / (b * d * d * 0.85 * fcd)
    if r < 0:
        return None, None
    x = d * (1 - math.sqrt(r)) / 0.8
    return 0.68 * fcd * b * x / fyd, x / d


def barras(As_cm2, b, cob, estribo):
    """Menor bitola que cabe em uma camada (duas se não houver) para a área pedida."""
    util = b - 2 * (cob + estribo / 1000)
    for camadas in (1, 2):
        for fi in BITOLAS:
            n = max(2, math.ceil(As_cm2 / (math.pi * fi * fi / 400) - 1e-9))
            por = math.ceil(n / camadas)
            ah = max(0.02, fi / 1000, 1.2 * 0.019)              # 18.3.2.2, brita 1
            if por * fi / 1000 + (por - 1) * ah <= util:
                return {"n": n, "fi": fi, "camadas": camadas, "As": n * math.pi * fi * fi / 400}
    return None


def dimensionar(M, V, b, h, cob, fck, M_inf=0.0, _camadas=1):
    """Armadura da viga b × h para os esforços em serviço M (tração em cima), M_inf (embaixo) e V.
    Modelo de cálculo I, estribos verticais. Não verifica fissuração, ancoragem nem flecha."""
    fcd, fyd = fck / GC * 1000, FYK / GS * 1000
    fctm = 0.3 * fck ** (2 / 3)
    fcf = eta_c(fck) * fcd                          # só no bloco da flexão; a biela já tem o seu redutor, αv2
    d = h - cob - 0.02 - 0.02 * (_camadas - 1)      # estribo de até 10 mm e meia barra de 20 mm; 2ª camada: mais 2 cm
    out = {"M": M, "M_inf": M_inf, "V": V, "Md": GF * M, "Vd": GF * V, "b": b, "h": h, "d": d, "cob": cob, "fck": fck, "eta_c": eta_c(fck),
           "problemas": []}
    if d <= 0.1:
        out["problemas"].append("altura pequena demais")
        return dict(out, ok=False)
    # estribos (17.4.2.2)
    VRd2 = 0.27 * (1 - fck / 250) * fcd * b * d
    Vc = 0.6 * (0.7 * fctm / GC * 1000) * b * d
    asw = max((out["Vd"] - Vc) / (0.9 * d * min(fyd, 435000.0)), 0.0) * 1e4
    asw_min = 0.2 * fctm / FYK * b * 1e4
    out.update(VRd2=VRd2, Vc=Vc, Asw=max(asw, asw_min), Asw_min=asw_min)
    if out["Vd"] > VRd2:
        out["problemas"].append("a biela comprimida não resiste ao cortante (Vd > VRd2): aumente a seção")
    ramos = 2 if b <= 0.40 else 4
    s_max = min(0.6 * d, 0.30) if out["Vd"] <= 0.67 * VRd2 else min(0.3 * d, 0.20)
    est = None
    for fi in ESTRIBOS:
        s = min(ramos * math.pi * fi * fi / 400 / out["Asw"], s_max)
        s = math.floor(s * 100 + 1e-9)
        if s >= 10 or fi == ESTRIBOS[-1] and s >= 7:
            est = {"fi": fi, "s_cm": s, "ramos": ramos}
            break
    out["estribo"] = est
    if est is None:
        out["problemas"].append("os estribos ficam a menos de 7 cm: aumente a seção")
    # flexão (17.2.2, 14.6.4.3 e 17.3.5.2.1)
    Mdmin = 0.8 * (b * h * h / 6) * 1.3 * fctm * 1000
    Asmin = max(_as(Mdmin, b, d, fcf, fyd)[0] or 0.0, 0.0015 * b * h)
    for lado, m in (("sup", M), ("inf", M_inf)):
        As, xd = _as(GF * max(m, 0.0), b, d, fcf, fyd)
        if As is None or xd > 0.45:
            out["problemas"].append("a seção não resiste ao momento com armadura simples (x/d > 0,45): aumente a altura")
            out[lado] = None
            continue
        nec = max(As, Asmin) * 1e4
        out[lado] = {"As_calc": As * 1e4, "As_min": Asmin * 1e4, "As": nec, "xd": xd,
                     "barras": barras(nec, b, cob, est["fi"] if est else 10.0)}
        if out[lado]["barras"] is None:
            out["problemas"].append("as barras não cabem em duas camadas: aumente a largura")
        elif out[lado]["barras"]["camadas"] > _camadas:
            return dimensionar(M, V, b, h, cob, fck, M_inf, 2)
    # armadura de pele: 0,10 % da alma por face, até 5 cm²/m (17.3.5.2.3)
    out["pele_cm2"] = min(0.001 * b * h * 1e4, 5.0 * h) if h > 0.60 else 0.0
    out["problemas"] = list(dict.fromkeys(out["problemas"]))
    out["ok"] = not out["problemas"]
    return out


def txt_armadura(a):
    """Uma linha com a armadura sugerida."""
    if not a["ok"]:
        return "; ".join(a["problemas"])

    def n(v, c=1):
        return f"{v:.{c}f}".replace(".", ",").rstrip("0").rstrip(",") if c else f"{v:.0f}"

    def bar(x):
        return f"{x['barras']['n']} φ {n(x['barras']['fi'])} mm{' em 2 camadas' if x['barras']['camadas'] == 2 else ''} ({n(x['As'], 2)} cm² necessários)"
    t = (f"em cima {bar(a['sup'])}; embaixo {bar(a['inf'])}; estribos φ {n(a['estribo']['fi'])} mm a cada "
         f"{a['estribo']['s_cm']} cm, {a['estribo']['ramos']} ramos")
    if a["pele_cm2"]:
        t += f"; pele {n(a['pele_cm2'], 2)} cm² por face"
    return t
