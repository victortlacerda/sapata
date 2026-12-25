"""Dimensions design: varia as medidas nas faixas dadas e lista as sapatas de menor volume que passam em tudo."""
from __future__ import annotations

import copy
import itertools
import math

from . import calculo, caso as C, formas, solidos

MAX = 6000


def _faixa(o, k):
    v = [o.get(f"{k}_{q}") for q in ("min", "max", "passo")]
    if all(x in (None, "") for x in v):
        return None
    if any(x in (None, "") for x in v):
        raise C.ErroCaso(f"dimensionar: preencha mínimo, máximo e passo de {k}")
    a, b, p = (float(str(x).replace(",", ".")) for x in v)
    if p <= 0 or b < a:
        raise C.ErroCaso(f"dimensionar: faixa de {k} inválida")
    return [round(a + i * p, 2) for i in range(int((b - a) / p + 1e-9) + 1)]


def _barras(c):
    """Menor quantidade de barras que atende à flexão, com espaçamento até 20 cm e 2h (NBR 6118, 20.1)."""
    c = copy.deepcopy(c)
    m = formas.montar(c["geometria"])
    pm = calculo.permanentes(c, m)
    bs = [calculo.na_base(c, m, q, pm) for q in c["cargas"] if q["tipo"] == "design"]
    for _ in range(3):
        for eixo in ("x", "y"):
            if eixo == "y" and m["strip"]:
                continue
            f = max((calculo.armar(c, m, b)["flexao"][eixo] for b in bs), key=lambda q: q["As_nec"] or math.inf)
            if f["As_nec"] is None:
                return None
            ar, phi = c["armadura"], f["phi"] / 1000
            util = f["b"] - 2 * ar[f"cob_{eixo}"] / 1000 - phi
            ar["n" + eixo] = max(math.ceil(f["As_nec"] / (math.pi * phi * phi / 4) - 1e-9), math.ceil(util / min(0.20, 2 * f["h"]) - 1e-9) + 1, 2)
    return c


def buscar(c, quantas=8, log=None):
    o = c.get("otimizador") or {}
    f = formas.FORMAS[c["geometria"]["forma"]]
    fx = {k: v for k in f["campos"] + f["alt"] if (v := _faixa(o, k))}
    if not fx:
        raise C.ErroCaso("dimensionar: informe a faixa de pelo menos uma medida")
    n = math.prod(len(v) for v in fx.values())
    if n > MAX:
        raise C.ErroCaso(f"dimensionar: {n} combinações; aumente o passo para ficar em até {MAX}")
    cand = []
    for vs in itertools.product(*fx.values()):
        g = {**c["geometria"], **dict(zip(fx, vs))}
        if g["t"] + g.get("tv", 0) > c["d"]:
            continue
        m = formas.montar(g)
        if not formas.erros(m):
            cand.append((solidos.volume(m["blocos"])[0], g))
    cand.sort(key=lambda q: q[0])
    out = []
    for vol, g in cand:                                        # do menor volume para o maior: as verificações baratas primeiro
        d = {**c, "geometria": g}
        m = formas.montar(g)
        pm = calculo.permanentes(d, m)
        B = [calculo.na_base(d, m, q, pm) for q in d["cargas"]]
        if any(b["rt"] > d["e_adm"] for b in B):
            continue
        cap = [calculo.capacidade(d, m, b) for b in B if b["tipo"] == "design"]
        if any(k.get("fora") or k["FS"] < d["FS_v"] or k["FS_h"] < d["FS_h"] for k in cap):
            continue
        d = _barras(d)
        if not d or not all(calculo.armar(d, m, b)["ok"] for b in B if b["tipo"] == "design"):
            continue                                           # o recalque é a conta mais demorada: fica por último
        r = calculo.calcular(d)
        if r["ok"]:
            out.append({"geometria": g, "volume": vol, "FS_v": r["FS_v"], "FS_h": r["FS_h"], "e_rel": r["e_rel"], "s": r["s"], "nx": d["armadura"]["nx"], "ny": d["armadura"]["ny"]})
            if len(out) >= quantas:
                break
    return {"campos": list(fx), "combinacoes": n, "passam": len(out), "alternativas": out}
