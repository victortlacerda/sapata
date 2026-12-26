"""Cálculo próprio da sapata: cargas na base, capacidade de carga, deslizamento, recalque, rotação, armadura e punção.

Sinais das cargas (os do quadro Load do GEO5), aplicadas no encontro do pilar com a sapata:
V·ex = −My + Hx·t + N·px   e   V·ey = Mx + Hy·t + N·py   (ajuda, Stress in the Footing Bottom)."""
from __future__ import annotations

import math

import numpy as np

from . import concreto, formas, ruptura, solidos as S, tensoes
from .caso import FRENTE, GAMMA_W, SEM_AGUA, camada


def faixas(c, z0, z1=1e9):
    """Trechos do perfil entre z0 e z1 (profundidade do terreno original), cortados nas camadas e no NA; γ efetivo."""
    cortes = sorted({z0, z1} | {cm["z_base"] for cm in c["camadas"] if z0 < cm["z_base"] < z1} | ({c["na"]} if z0 < c["na"] < min(z1, SEM_AGUA) else set()))
    out = []
    for a, b in zip(cortes, cortes[1:]):
        cm = camada(c["camadas"], a)
        sub = c["na"] <= a + 1e-9
        out.append({"z0": a, "z1": b, "camada": cm, "nome": cm["nome"], "gama": cm["gamma_sat"] - GAMMA_W if sub else cm["gamma"], "sub": sub})
    return out


def geostatica(c, z, topo=0.0):
    """Tensão vertical efetiva na profundidade z, contada a partir do nível topo."""
    return sum(f["gama"] * (min(f["z1"], z) - f["z0"]) for f in faixas(c, topo) if f["z0"] < z)


def permanentes(c, m):
    """Peso da sapata (G) e da terra sobre ela (Z), com o empuxo da água na parte submersa."""
    gc, hz, d = c["material"]["gama_conc"], c["hz"], c["d"]
    hw = max(min(hz - c["na"], d), 0.0)                            # altura submersa acima do fundo
    V, xg, yg = S.volume(m["blocos"])
    Vs, xs, ys = S.volume(S.abaixo(m["blocos"], hw))
    G = V * gc - Vs * GAMMA_W
    Mgx, Mgy = V * gc * xg - Vs * GAMMA_W * xs, V * gc * yg - Vs * GAMMA_W * ys
    cheio = S.bloco(0.0, d, m["base"])
    pil = S.bloco(m["t"], d, m["pilar"]) if d > m["t"] else None

    def terra(h):
        va, xa, ya = S.volume([S.cortar(cheio, h)] if h > 0 else [])
        vb, xb, yb = S.volume(S.abaixo(m["blocos"], h) + ([S.cortar(pil, h)] if pil and h > pil["h0"] else []))
        return va - vb, va * xa - vb * xb, va * ya - vb * yb
    A, As = terra(d), terra(hw)
    g1 = c["gama_reaterro"]
    Z, Mzx, Mzy = (g1 * A[i] - GAMMA_W * As[i] for i in range(3))
    return {"G": G, "Z": Z, "Mx": Mgx + Mzx, "My": Mgy + Mzy, "V_conc": V, "V_terra": A[0], "hw": hw}


def na_base(c, m, q, pm):
    """Leva a carga q para o centro da base."""
    t, N = m["t"], q["N"]
    V = N + pm["G"] + pm["Z"]
    Mx = -q["My"] + q["Hx"] * t + N * m["px"] + pm["Mx"]
    My = q["Mx"] + q["Hy"] * t + N * m["py"] + pm["My"]
    ex, ey = Mx / V, My / V
    rx, ry = abs(ex) / m["X"], 0.0 if m["strip"] else abs(ey) / m["Y"]
    return {"nome": q["nome"], "tipo": q["tipo"], "carga": q, "V": V, "G": pm["G"], "Mex": Mx, "Mey": My, "ex": ex, "ey": ey, "rx": rx, "ry": ry,
            "rt": math.hypot(rx, ry), "H": math.hypot(q["Hx"], q["Hy"])}


def efetiva(m, b):
    """Área efetiva (Effective Area, forma retangular). O círculo vira o quadrado de mesma área, como no GEO5."""
    if m["circular"]:
        a, e = math.sqrt(m["area"]), math.hypot(b["ex"], b["ey"])
        return (a - 2 * e, a) if e < m["X"] / 2 else (0.0, 0.0)
    bx = m["X"] - 2 * abs(b["ex"])
    by = m["Y"] if m["strip"] else m["Y"] - 2 * abs(b["ey"])
    return bx, by


def _frente(c, m, q):
    """Resistência da terra na lateral da sapata (altura tv ou t), nas direções de Hx e Hy; 0 quando não considerada."""
    if c["frente"] == "not considered" or not (q["Hx"] or q["Hy"]):
        return 0.0
    alt = m["tb"]
    z0, z1 = c["hz"] - alt, c["hz"]
    topo = c["hz"] - c["d"]
    s = 0.0
    for f in faixas(c, z0, z1):
        cm, ph = f["camada"], math.radians(f["camada"]["phi"])
        kp, k0 = math.tan(math.pi / 4 + ph / 2) ** 2, 1 - math.sin(ph)
        sm = (geostatica(c, f["z0"], topo) + geostatica(c, f["z1"], topo)) / 2
        w = FRENTE[c["frente"]]
        v = w * (sm * kp + 2 * cm["c"] * math.sqrt(kp)) + (1 - w) * sm * k0
        s += v * (f["z1"] - f["z0"])
    H = math.hypot(q["Hx"], q["Hy"])
    larg = m["Y"] if m["strip"] or m["circular"] else min(m["X"], m["Y"])      # o GEO5 usa a menor dimensão da base
    return s * larg


def capacidade(c, m, b):
    bx, by = efetiva(m, b)
    if bx <= 0 or by <= 0:
        return {"fora": True}
    q = b["carga"]
    A = bx * by
    ly = m["L"] if m["strip"] else by                               # a corrida entra com o comprimento informado
    bef, lef = (bx, ly) if bx <= ly else (ly, bx)
    sob = [{"z0": f["z0"] - c["hz"], "z1": f["z1"] - c["hz"], "phi": f["camada"]["phi"], "c": f["camada"]["c"], "gama": f["gama"], "nome": f["nome"]}
           for f in faixas(c, c["hz"])]
    hom = ruptura.homogeneo(sob, m["X"] if m["strip"] else min(m["X"], m["Y"]))   # largura total: o GEO5 dá a mesma superfície para qualquer excentricidade
    topo = c["hz"] - c["d"]
    q0 = geostatica(c, c["hz"], topo)
    cap = ruptura.capacidade(hom["phi"], hom["c"], hom["gama"], q0, c["d"], bef, lef, b["V"], b["H"], c["s2"], c["s1"], c["metodo"])
    cap["hom"], cap["sigma"], cap["Aef"], cap["bx"], cap["by"] = hom, b["V"] / A, A, bx, by
    cap["FS"] = cap["R"] / cap["sigma"]
    solo, ct = camada(c["camadas"], c["hz"]), c["contato"]
    if ct["tipo"] == "profile":
        tg, a = math.tan(math.radians(solo["phi"])), solo["c"]
    else:
        tg, a = math.tan(math.radians(ct["psi"])) if ct["tipo"] == "angle" else ct["mu"], ct["a"]
    Spd = _frente(c, m, q)
    Rh = b["V"] * tg + a * A + Spd
    cap.update(tg=tg, a=a, Spd=Spd, Rh=Rh, FS_h=Rh / b["H"] if b["H"] > 1e-9 else math.inf, solo=solo["nome"], q0=q0)
    return cap


def _pontos_z(c, zmax, B):
    """Subcamadas sob a base (z a partir do fundo), finas junto à sapata e mais grossas embaixo, sem atravessar camada nem NA."""
    out = []
    for f in faixas(c, c["hz"], min(c["hz"] + zmax, c["nip"])):
        a, b = f["z0"] - c["hz"], f["z1"] - c["hz"]
        while a < b - 1e-9:
            e = min(a + max(B / 40, 0.04 * a), b)
            e = b if b - e < B / 200 else e
            out.append((a, e, f["camada"]))
            a = e
    return out


def recalque(c, m, b, como_geo5=False):
    """Recalque no ponto representativo e rotação, para uma carga de serviço.

    como_geo5: rigidez como o GEO5 a calcula de fato, com o Eci do concreto, o Edef da primeira camada do perfil e só a espessura t."""
    X, Y, D = m["X"], m["L"] if m["strip"] else m["Y"], m["X"]
    if m["circular"]:                                              # quadrado de mesma área (como no GEO5)
        X = Y = math.sqrt(m["area"])
    mal = tensoes.malha(S.ret(-X / 2, X / 2, -Y / 2, Y / 2), 41 if m["strip"] else 32)
    esc = m["L"] if m["strip"] else 1.0
    ct = tensoes.contato(mal, b["V"] * esc, b["Mex"] * esc, b["Mey"] * esc)
    if ct is None:
        return None
    topo = {"from original ground": 0.0, "from finished grade": c["hz"] - c["d"]}.get(c["geost"])
    s0 = geostatica(c, c["hz"], topo) if topo is not None else 0.0
    sig = np.maximum(ct["sig"] - s0, 0.0)
    lim = max(12 * (X if m["strip"] else max(X, Y)), 10.0)
    sub = _pontos_z(c, lim, X if m["strip"] else min(X, Y))
    z = np.array([(a + e) / 2 for a, e, _ in sub])
    h = np.array([e - a for a, e, _ in sub])
    Eo = np.array([cm["Eoed"] for *_, cm in sub]) * 1e3
    Ed = np.array([cm["Edef"] for *_, cm in sub]) * 1e3
    sor = np.array([geostatica(c, c["hz"] + zz) for zz in z])         # tensão geostática original
    k1 = (1 + 0.61 * np.arctan(c["d"] / z) if m["strip"] else 1 + 0.35 * np.arctan(1.55 * c["d"] / z)) if c["kappa1"] else np.ones_like(z)
    zic = c["nip"] - c["hz"]
    k2 = 1 - np.exp(zic / z * math.log(0.25) + math.log(0.8)) if c["kappa2"] and c["nip"] < SEM_AGUA else np.ones_like(z)
    zr = k1 * k2 * z
    frac = np.full_like(z, c["pct"] / 100) if c["zona"] == "percentage" else np.array([cm["m"] for *_, cm in sub])

    def em(px, py):
        """Tensões, zona ativa e recalque (mm) no ponto (px, py)."""
        sz = tensoes.sob(mal, sig, px, py, zr)
        fora = np.nonzero(sz <= frac * sor)[0]
        n = int(fora[0]) if len(fora) else len(z)
        ef = sz[:n] - (frac[:n] * sor[:n] if c["zona"] == "structural strength" else 0.0)
        ds = ef * h[:n] / Eo[:n] * 1e3
        return {"sz": sz, "n": n, "zona": float(z[n - 1] + h[n - 1] / 2) if n else 0.0, "s": float(ds.sum()), "ds": ds}
    cen = em(0.0, 0.0)
    n = max(cen["n"], 1)
    Em = float((Ed[:n] * h[:n]).sum() / h[:n].sum())
    Ecs = c["material"]["Ecs"] or ecs(c["material"]["fck"])
    t = m["t"]
    tx = c.get("t_rig") or t                                         # com viga de rigidez: espessura de mesma inércia na direção x
    if como_geo5:
        Ecs, Em, tx = eci(c["material"]["fck"]), c["camadas"][0]["Edef"] * 1e3, t
    kx, ky = (Ecs * 1e3 * h_ ** 3 / (Em * q ** 3) for h_, q in zip((tx, t), (D, D) if m["circular"] else (X, 1.0) if m["strip"] else (X, Y)))   # corrida: faixa de 1 m
    # ponto característico: 0,37 da dimensão a partir do eixo nas direções rígidas; centro nas flexíveis
    px, py = 0.37 * X if kx > 1 else 0.0, 0.37 * Y if ky > 1 else 0.0
    if px or py:
        ps = [em(sx, sy) for sx in ((px, -px) if px else (0.0,)) for sy in ((py, -py) if py else (0.0,))]
        s, zona = sum(p["s"] for p in ps) / len(ps), max(p["zona"] for p in ps)
        perfil = ps[0]
    else:
        s, zona, perfil = cen["s"], cen["zona"], cen
    bx = [em(sx * X / 2, 0.0)["s"] for sx in (1, -1)]
    by = [0.0, 0.0] if m["strip"] else [em(0.0, sy * Y / 2)["s"] for sy in (1, -1)]
    return {"s": s, "s_centro": cen["s"], "zona": zona, "s0": s0, "Edef_med": Em / 1e3, "kx": kx, "ky": ky, "px": px, "py": py, "Ecs": Ecs,
            "lx": D if m["circular"] else X, "ly": D if m["circular"] else Y, "rot_x": (bx[0] - bx[1]) / (D if m["circular"] else X), "rot_y": (by[0] - by[1]) / (D if m["circular"] else Y), "bordas_x": bx, "bordas_y": by, "sig_max": ct["max"], "comprimida": ct["comprimida"],
            "perfil": {"z": z[:len(z)].tolist(), "h": h.tolist(), "sz": perfil["sz"].tolist(), "sor": sor.tolist(), "lim": (frac * sor).tolist(),
                       "ds": perfil["ds"].tolist(), "n": perfil["n"], "nome": [cm["nome"] for *_, cm in sub], "Eoed": (Eo / 1e3).tolist()}}


def eci(fck):
    """Módulo tangente inicial, NBR 6118, 8.2.8, com αE = 1,0; MPa."""
    return 5600 * math.sqrt(fck) if fck <= 50 else 21500 * (fck / 10 + 1.25) ** (1 / 3)


def ecs(fck):
    """Módulo secante do concreto, NBR 6118, 8.2.8, com αE = 1,0 (granito); MPa."""
    return min(0.8 + 0.2 * fck / 80, 1.0) * eci(fck)


def largura(m, eixo, u, s):
    """Largura de concreto na altura s da seção vertical que corta a sapata em x = u (ou y = u)."""
    for bl in m["blocos"]:
        if bl["h0"] - 1e-9 <= s <= bl["h1"] + 1e-9:
            f = S.entre(bl["a"], bl["b"], (s - bl["h0"]) / (bl["h1"] - bl["h0"]))
            if f[0] == "ret":
                q = (f[1], f[2], f[3], f[4]) if eixo == "x" else (f[3], f[4], f[1], f[2])
                w = q[3] - q[2] if q[0] - 1e-9 <= u <= q[1] + 1e-9 else 0.0
            else:
                w = 2 * math.sqrt(max(f[3] ** 2 - (u - f[1 if eixo == "x" else 2]) ** 2, 0.0))
            if w > 0:
                return w
    return 0.0


def armar(c, m, b):
    """Flexão e punção pela tensão de contato sem o peso próprio da sapata, como no GEO5: σ·(V − G)/V.

    Seções: na face do pilar; com degrau ou chanfro, na borda dele com a altura t da base (a seção do GEO5) e também na face do
    pilar com a altura total."""
    mt, ar = c["material"], c["armadura"]
    mal = tensoes.malha(m["base"], 80)
    ct = tensoes.contato(mal, b["V"], b["Mex"], b["Mey"])
    if ct is None:
        return None
    k = (b["V"] - b["G"]) / b["V"]
    dA, sg, gf = mal["dx"] * mal["dy"], ct["sig"] * k, mt["gama_f"]
    dois = m["t"] > m["tb"] + 1e-9
    dx, dy = ar["cob_x"] / 1000 + ar["phi_x"] / 2000, ar["cob_y"] / 1000 + ar["phi_y"] / 2000
    con = (mt["fck"], mt["fyk"], mt["gama_c"], mt["gama_s"])

    def momento(eixo, faces):
        u = mal[eixo]
        esf = []
        for lado, xf in ((-1, faces[0]), (1, faces[1])):
            fora = np.clip(lado * (u - xf) + mal["d" + eixo] / 2, 0.0, mal["d" + eixo])      # parte da célula além da face
            parte = fora / mal["d" + eixo]
            braco = lado * (u - xf) + (mal["d" + eixo] - fora) / 2
            M, Vc = float((sg * parte * braco * dA).sum()), float((sg * parte * dA).sum())
            if m["base"][0] == "ret":                              # GEO5: a tensão maior do trecho fica na ponta do balanço
                M = max(M, Vc * abs(S.caixa(m["base"])[(0 if eixo == "x" else 2) + (lado > 0)] - xf) - M)
            esf.append((M, Vc, xf))
        return max(esf)
    f = {}
    for eixo, phi, n, rec in (("x", ar["phi_x"], ar["nx"], dx), ("y", ar["phi_y"], ar["ny"], dy)):
        if eixo == "y" and m["strip"]:
            continue
        i = 0 if eixo == "x" else 2
        As = n * math.pi * (phi / 1000) ** 2 / 4
        # degrau circular: o GEO5 mede o braço até a face do pilar, mesmo com a altura só da base (a favor da segurança)
        M, Vc, xf = momento(eixo, S.caixa(m["topo"] if dois and m["topo"][0] == "ret" else m["pilar"])[i:i + 2])
        larg, h = largura(m, eixo, xf, 0.0), m["tb"]
        d = h - rec
        r = concreto.flexao(gf * M, larg, d, h, *con)
        MRd = concreto.resistente(As, larg, d, *con)
        r.update(M=M, V=Vc, As_adot=As, MRd=MRd, n=n, phi=phi, face=xf, rho=As / (larg * h), razao=gf * M / MRd if MRd > 0 else math.inf,
                 xd_adot=concreto.linha_neutra(As, larg, *con) / d, esp=(larg - 2 * ar[f"cob_{eixo}"] / 1000 - phi / 1000) / (n - 1) if n > 1 else None, pilar=None)
        r["ok"] = bool(r["ok"] and As >= r["As_nec"] - 1e-9 and r["xd_adot"] <= r["xd_lim"])
        if dois:
            M2, _, x2 = momento(eixo, S.caixa(m["pilar"])[i:i + 2])
            ss = (np.arange(400) + 0.5) / 400 * m["t"]
            q = concreto.secao(gf * M2, As, [largura(m, eixo, x2, m["t"] - v) for v in ss], ss, m["t"] - rec, *con)
            q.update(M=M2, face=x2, h=m["t"], d=m["t"] - rec, Md=gf * M2)
            r["pilar"], r["ok"], r["razao"] = q, bool(r["ok"] and q["ok"]), max(r["razao"], q["razao"])
            r["As_nec"] = None if r["As_nec"] is None or q["As"] is None else max(r["As_nec"], q["As"])
        f[eixo] = r
    q, N = b["carga"], b["carga"]["N"]
    rho = min(v["rho"] for v in f.values())
    dm = (f["x"]["d"] + f["y"]["d"]) / 2 if "y" in f else f["x"]["d"]

    def pun(pil, d, dentro, taxa):
        return concreto.puncao(m, gf * N, gf * q["Mx"], gf * q["My"], d, taxa, mt["fck"], mt["gama_c"], pil, dentro)
    p = pun(m["topo"] if dois else m["pilar"], dm, m["base"], rho)
    p["pilar"] = pun(m["pilar"], dm + m["t"] - m["tb"], m["topo"], rho * m["tb"] / m["t"]) if dois else None
    if p["pilar"]:
        p["ok"], p["razao"] = p["ok"] and p["pilar"]["ok"], max(p["razao"], p["pilar"]["razao"])
    return {"flexao": f, "sig_liq": ct["max"] * k, "fator": k, "puncao": p, "ok": all(r["ok"] for r in f.values()) and p["ok"]}


def calcular(c):
    m = formas.montar(c["geometria"])
    pm = permanentes(c, m)
    B = [na_base(c, m, q, pm) for q in c["cargas"]]
    avisos = []
    for b in B:
        if b["tipo"] == "design":
            b["cap"], b["conc"] = capacidade(c, m, b), armar(c, m, b)
        else:
            b["rec"] = recalque(c, m, b)
    proj, serv = [b for b in B if b["tipo"] == "design"], [b for b in B if b["tipo"] == "service"]
    r = {"modelo": m, "perm": pm, "bases": B, "avisos": avisos, "fora": any(b["cap"].get("fora") or b["conc"] is None for b in proj) or any(b["rec"] is None for b in serv)}
    if r["fora"]:
        r.update(ok=False, verificacoes={})
        avisos.append("A resultante cai fora da base ou perto demais da borda: a sapata tomba. Aumente a base ou reduza a excentricidade.")
        return r
    r["critica_v"] = min(proj, key=lambda b: b["cap"]["FS"])
    r["critica_h"] = min(proj, key=lambda b: b["cap"]["FS_h"])
    r["critica_e"] = max(B, key=lambda b: b["rt"])
    r["critica_s"] = max(serv, key=lambda b: b["rec"]["s"])
    r["critica_c"] = max(proj, key=lambda b: max(f["razao"] for f in b["conc"]["flexao"].values()))
    r["critica_p"] = max(proj, key=lambda b: b["conc"]["puncao"]["razao"])
    rot = max(max(abs(b["rec"]["rot_x"]), abs(b["rec"]["rot_y"])) for b in serv)   # mm/m, o tan·1000 do GEO5
    r.update(FS_v=r["critica_v"]["cap"]["FS"], FS_h=r["critica_h"]["cap"]["FS_h"], e_rel=r["critica_e"]["rt"], s=r["critica_s"]["rec"]["s"], rot=rot)
    r["verificacoes"] = {"capacidade": r["FS_v"] >= c["FS_v"], "deslizamento": r["FS_h"] >= c["FS_h"], "excentricidade": r["e_rel"] <= c["e_adm"],
                         "flexao": all(f["ok"] for b in proj for f in b["conc"]["flexao"].values()),
                         "puncao": all(b["conc"]["puncao"]["ok"] for b in proj)}
    if c["s_max"]:
        r["verificacoes"]["recalque"] = r["s"] <= c["s_max"]
    if c["rot_max"]:
        r["verificacoes"]["rotacao"] = rot <= c["rot_max"]
    r["ok"] = all(r["verificacoes"].values())
    if not c["s_max"]:
        avisos.append("Recalque calculado sem limite informado: compare com o admissível da estrutura.")
    return r
