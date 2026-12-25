"""Caso de cálculo da sapata: leitura e conferência dos valores. Valor que falta vira erro, nunca um número adotado em silêncio."""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import formas

GAMMA_W = 10.0
SEM_AGUA = 1e3
METODOS = ("Standard approach", "Vesic")
# Earth resistance (quadro Bearing cap. do GEO5): parcela do empuxo passivo; o resto é repouso
FRENTE = {"passive": 1.0, "at rest": 0.0, "1/3 pass., 2/3 at rest": 0.3, "1/2 pass., 1/2 at rest": 0.5, "2/3 pass., 1/3 at rest": 0.7, "not considered": None}   # pesos medidos no GEO5
CONTATO = ("profile", "angle", "mu")
GEOST = ("from original ground", "from finished grade", "not considered")
CONCRETOS, ACOS = tuple(range(10, 95, 5)), (250, 500, 600)      # catálogo do GEO5 na NBR 6118
ZONA = ("percentage", "structural strength")


class ErroCaso(ValueError):
    pass


def _num(d, k, onde, padrao=None, minimo=None, positivo=False, casas=None):
    v = d.get(k)
    if v in (None, ""):
        if padrao is None:
            raise ErroCaso(f"{onde}: falta o valor de {k}")
        v = padrao
    try:
        v = float(str(v).replace(",", "."))
    except ValueError:
        raise ErroCaso(f"{onde}: {k} não é um número ({v!r})") from None
    if not math.isfinite(v):
        raise ErroCaso(f"{onde}: {k} não é um número finito")
    if positivo and v <= 0:
        raise ErroCaso(f"{onde}: {k} tem de ser maior que zero")
    if minimo is not None and v < minimo:
        raise ErroCaso(f"{onde}: {k} tem de ser pelo menos {minimo:g}")
    return round(v, casas) if casas is not None else v


def _opcao(d, k, onde, ops, padrao):
    v = d.get(k) or padrao
    if v not in ops:
        raise ErroCaso(f"{onde}: {k} tem de ser um destes: {', '.join(ops)}")
    return v


def _geometria(g0):
    f = _opcao(g0, "forma", "geometria", tuple(formas.FORMAS), "centric")
    F = formas.FORMAS[f]
    g = {"forma": f, "pilar": "ret" if f == "strip" else _opcao(g0, "pilar", "geometria", ("ret", "circ"), "ret")}
    pil = ("cx",) if f == "strip" else ("c",) if g["pilar"] == "circ" else ("cx", "cy")
    for k in F["campos"] + pil + F["alt"]:                          # os vãos a e b podem ser zero (pilar na borda, degrau rente ao pilar)
        g[k] = _num(g0, k, "geometria", casas=2, **({"minimo": 0.0} if k[0] in "ab" else {"positivo": True}))
    m = formas.montar(g)
    e = formas.erros(m)
    if e:
        raise ErroCaso("geometria: " + "; ".join(e))
    return g


def normalizar(c):
    g = _geometria(c.get("geometria") or {})
    if not c.get("camadas"):
        raise ErroCaso("O caso não tem camadas de solo.")
    cams, z = [], 0.0
    for i, cm in enumerate(c["camadas"], 1):
        onde, ult = f"camada {i}", i == len(c["camadas"])
        d = {"nome": str(cm.get("nome") or f"Camada {i}").strip()}
        d["gamma"], d["gamma_sat"] = (_num(cm, k, onde, positivo=True, casas=2) for k in ("gamma", "gamma_sat"))
        d["espessura"] = _num(cm, "espessura", onde, padrao=0.0 if ult else None, positivo=not ult, casas=2)
        d["phi"], d["c"] = _num(cm, "phi", onde, minimo=0.0, casas=2), _num(cm, "c", onde, minimo=0.0, casas=2)
        d["Edef"], d["nu"] = _num(cm, "Edef", onde, positivo=True), _num(cm, "nu", onde, minimo=0.0, casas=2)
        if d["phi"] >= 50:
            raise ErroCaso(f"{onde}: φ' tem de ser menor que 50°")
        if d["phi"] == 0 and d["c"] == 0:
            raise ErroCaso(f"{onde}: solo sem atrito e sem coesão não tem resistência")
        if d["gamma_sat"] <= GAMMA_W:
            raise ErroCaso(f"{onde}: γsat tem de ser maior que γw = {GAMMA_W:g} kN/m³")
        if d["nu"] >= 0.5:
            raise ErroCaso(f"{onde}: ν tem de ser menor que 0,5")
        d["beta"] = 1 - 2 * d["nu"] ** 2 / (1 - d["nu"])
        d["Eoed"] = d["Edef"] / d["beta"]                      # MPa
        d["z_topo"], z = z, (1e9 if ult else round(z + d["espessura"], 2))
        d["z_base"] = z
        cams.append(d)
    nomes = [cm["nome"] for cm in cams]
    if len(set(nomes)) != len(nomes):
        raise ErroCaso("Duas camadas têm o mesmo nome; use nomes diferentes.")
    fu = c.get("fundacao") or {}
    out = {"nome": str(c.get("nome") or "Sapata"), "obra": str(c.get("obra") or ""), "autor": str(c.get("autor") or ""), "geometria": g, "camadas": cams,
           "hz": _num(fu, "hz", "fundação", positivo=True, casas=2), "d": _num(fu, "d", "fundação", positivo=True, casas=2),
           "s1": _num(fu, "s1", "fundação", padrao=0.0, minimo=0.0, casas=2), "s2": _num(fu, "s2", "fundação", padrao=0.0, minimo=0.0, casas=2),
           "gama_reaterro": _num(fu, "gama_reaterro", "fundação", minimo=0.0, casas=2)}
    if out["d"] < g["t"] + g.get("tv", 0.0) - 1e-9:
        raise ErroCaso("fundação: a profundidade d do fundo tem de ser pelo menos a altura total da sapata")
    if out["d"] > out["hz"] + 1e-9:
        raise ErroCaso("fundação: o terreno acabado não pode ficar acima do original (d ≤ hz); para aterro, inclua a camada no perfil")
    cb = camada(cams, out["hz"])
    if out["s1"] >= 45 or out["s2"] >= 45 or cb["phi"] and out["s1"] >= cb["phi"]:
        raise ErroCaso("fundação: as inclinações têm de ser menores que 45°, e a do terreno menor que φ'")
    a = c.get("agua") or {}
    out["na"] = _num(a, "na", "água", padrao=SEM_AGUA, minimo=0.0, casas=2)
    out["nip"] = _num(a, "nip", "água", padrao=SEM_AGUA, positivo=True, casas=2)      # base rígida (incompressible subsoil)
    if out["nip"] <= out["hz"]:
        raise ErroCaso("água: a camada incompressível tem de ficar abaixo do fundo da sapata")
    ct = c.get("contato") or {}
    out["contato"] = {"tipo": _opcao(ct, "tipo", "contato", CONTATO, "profile")}
    if out["contato"]["tipo"] != "profile":
        k = "psi" if out["contato"]["tipo"] == "angle" else "mu"
        out["contato"].update({k: _num(ct, k, "contato", positivo=True, casas=2), "a": _num(ct, "a", "contato", minimo=0.0, casas=2)})
    if not c.get("cargas"):
        raise ErroCaso("O caso não tem cargas.")
    cg = []
    for i, q in enumerate(c["cargas"], 1):
        onde = f"carga {i}"
        cg.append({"nome": str(q.get("nome") or f"Carga {i}").strip(), "tipo": _opcao(q, "tipo", onde, ("design", "service"), "design"),
                   "N": _num(q, "N", onde, positivo=True, casas=2), **{k: _num(q, k, onde, padrao=0.0, casas=2) for k in ("Mx", "My", "Hx", "Hy")}})
    for t, n in (("design", "de cálculo (design), para a capacidade de carga e o concreto"), ("service", "de serviço (service), para o recalque")):
        if not any(q["tipo"] == t for q in cg):
            raise ErroCaso(f"Falta uma carga {n}.")
    if g["forma"] == "strip" and any(q["Mx"] or q["Hy"] for q in cg):
        raise ErroCaso("Na sapata corrida só existem N, My e Hx (por metro de comprimento).")
    out["cargas"] = cg
    cr = c.get("criterios") or {}
    out.update(metodo=_opcao(cr, "metodo", "critérios", METODOS, "Standard approach"), FS_v=_num(cr, "FS_v", "critérios", positivo=True),
               FS_h=_num(cr, "FS_h", "critérios", positivo=True), e_adm=_num(cr, "e_adm", "critérios", positivo=True),
               frente=_opcao(cr, "frente", "critérios", tuple(FRENTE), "not considered"), geost=_opcao(cr, "geost", "critérios", GEOST, "from finished grade"),
               zona=_opcao(cr, "zona", "critérios", ZONA, "percentage"), kappa1=bool(cr.get("kappa1", True)), kappa2=bool(cr.get("kappa2", True)))
    if out["zona"] == "percentage":
        out["pct"] = _num(cr, "pct", "critérios", positivo=True)
    else:
        for i, (cm, d) in enumerate(zip(cams, c["camadas"]), 1):
            cm["m"] = _num(d, "m", f"camada {i}", positivo=True)
    for k in ("s_max", "rot_max"):                                # limites do projeto; sem valor, só informa o resultado
        out[k] = _num(cr, k, "critérios", positivo=True) if cr.get(k) not in (None, "") else None
    m = c.get("material") or {}
    out["material"] = {k: _num(m, k, "material", positivo=True) for k in ("gama_conc", "fck", "fyk", "gama_c", "gama_s", "gama_f")}
    if out["material"]["fck"] not in CONCRETOS or out["material"]["fyk"] not in ACOS:
        raise ErroCaso("material: use um concreto da lista C10 a C90 e um aço CA-25, CA-50 ou CA-60")
    out["material"]["Ecs"] = _num(m, "Ecs", "material", padrao=0.0) or None
    b = c.get("armadura") or {}
    out["armadura"] = {k: _num(b, k, "armadura", positivo=True) for k in ("cob_x", "cob_y", "phi_x", "phi_y", "nx", "ny")}
    out["armadura"].update(nx=int(out["armadura"]["nx"]), ny=int(out["armadura"]["ny"]))
    if c.get("otimizador"):
        out["otimizador"] = c["otimizador"]
    return out


def ler(caminho):
    return normalizar(json.loads(Path(caminho).read_text(encoding="utf-8")))


def camada(cams, z):
    for cm in cams:
        if z < cm["z_base"] - 1e-9:
            return cm
    return cams[-1]
