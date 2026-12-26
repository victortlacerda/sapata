"""Compara o cálculo próprio com o relatório do GEO5 Spread Footing."""
from __future__ import annotations

import math

from . import calculo

TOL = 2.0            # %


def _br(v, n=2):
    return f"{v:.{n}f}".replace(".", ",")


def comparar(c, r, geo):
    linhas, fora, rigidez = [], [], ""
    if r["fora"]:
        return {"linhas": [], "fora": ["a resultante cai fora da base no cálculo próprio"], "confere": False, "nota": ""}

    def par(nome, a, b, casas=2, abs_=0.011, conta=True, tol=TOL):
        """abs_: metade a uma unidade da última casa do relatório do GEO5."""
        if a is None or b is None or math.isinf(a):
            return
        dif = 0.0 if abs(a - b) < 1e-12 else 100 * (a - b) / b if b else 0.0
        ok = abs(a - b) <= abs_ or abs(dif) <= tol
        linhas.append({"nome": nome, "app": a, "geo5": b, "dif": dif, "casas": casas, "ok": ok})
        if conta and not ok:
            fora.append(nome)
    fixo = {x.split(" (")[0].split(" informados")[0] for x in geo.get("nao_levados", ())}
    cap, hor = r["critica_v"]["cap"], r["critica_h"]["cap"]
    zona = not any(x.startswith("zona") for x in fixo)
    par("Peso da sapata G (kN)", r["perm"]["G"], geo["G"])
    par("Peso da terra sobre a sapata Z (kN)", r["perm"]["Z"], geo["Z"])
    par("Tensão de contato σ (kPa)", cap["sigma"], geo["sigma"])
    par("Capacidade de carga Rd (kPa)", cap["R"], geo["R"], tol=3.0)
    par("FS à capacidade de carga", r["FS_v"], geo["FS_v"], tol=3.0)
    par("Excentricidade total et", r["e_rel"], geo["e_rel"], 3, 0.0011)
    if geo.get("Rh") and geo.get("H"):
        semfrente = c["frente"] == "not considered"
        Rg = geo["Rh"] - ((geo["Spd"] or 0.0) if semfrente else 0.0)
        par("Resistência ao deslizamento Rdh (kN)", hor["Rh"], Rg)
        par("FS ao deslizamento", r["FS_h"], Rg / geo["H"], abs_=0.02)
    if zona:
        rec, g5 = r["critica_s"]["rec"], calculo.recalque(c, r["modelo"], r["critica_s"], True)
        if (rec["px"], rec["py"]) != (g5["px"], g5["py"]):           # classificação diferente: compara com a regra do GEO5
            rigidez = (f" Rigidez: com o Edef médio na zona de influência a sapata tem kx = {_br(rec['kx'])} e ky = {_br(rec['ky'])}, e o recalque é de {_br(rec['s'], 1)} mm. O GEO5 usa o Edef da primeira camada do perfil "
                       f"({_br(g5['Edef_med'], 1)} MPa), embora a ajuda dele diga média até a zona de influência, e chega a kx = {_br(g5['kx'])} e ky = {_br(g5['ky'])}. A linha do recalque compara os dois pela regra do GEO5; vale o valor desta memória.")
            rec = g5
        par("Recalque (mm)", rec["s"], geo["s"], 1, 0.11)
        par("Recalque no centro (mm)", rec["s_centro"], geo["s_centro"], 1, 0.11)
        par("Profundidade da zona de influência (m)", rec["zona"], geo["zona"], tol=4.0)
        for e in "xy":
            if geo[f"rot_{e}"] is not None:
                par(f"Rotação em {e} (mm/m)", abs(rec[f"rot_{e}"]), abs(geo[f"rot_{e}"]), 3, 0.03, tol=3.0)
        if geo.get("rot_max") is not None:
            par("Rotação máxima (mm/m)", math.hypot(rec["rot_x"], rec["rot_y"]), geo["rot_max"], 3, 0.03, tol=3.0)
    con = r["critica_c"]["conc"]
    gf = c["material"]["gama_f"]
    for e, f in geo["flexao"].items():
        if e in con["flexao"]:
            par(f"Momento na sapata em {e}, sem γf (kN·m)", con["flexao"][e]["M"], f["MSd"], abs_=0.1)
            par(f"Momento resistente em {e} (kN·m)", con["flexao"][e]["MRd"], f["MRd"], abs_=0.1)
    p, g = (r["critica_p"]["conc"]["puncao"] or {}), geo.get("puncao")
    if p and g:
        par("Punção: tensão no contorno do pilar, sem γf (MPa)", p["tsd0"] / gf / 1e3, g["tsd0"])
        par("Punção: resistência no contorno do pilar (MPa)", p["trd2"] / 1e3, g["trd2"])
        if g["a"] and p["critica"]:
            s = min(p["secoes"], key=lambda x: abs(x["a"] - g["a"]))
            par("Punção: tensão no contorno crítico, sem γf (MPa)", s["tsd"] / gf / 1e3, g["tsd"])
            f, m = con["flexao"], r["modelo"]
            rg = p["rho"] if m["strip"] else f["x"]["As_adot"] / (m["tb"] * (m["X"] + m["Y"]) / 2)   # o GEO5 usa só as barras em x, na largura média
            par("Punção: resistência no contorno crítico, com a taxa do GEO5 (MPa)", min(s["trd1"] * (rg / p["rho"]) ** (1 / 3), p["trd2"]) / 1e3, g["trd1"])
    nota = (f"Tolerância de {TOL:.0f} % (3 % na capacidade de carga e na rotação e 4 % na zona de influência, que dependem da divisão numérica do solo) ou do arredondamento do relatório do GEO5. O GEO5 usa as cargas de cálculo como foram digitadas; por isso os esforços no "
            "concreto são comparados sem o γf = " + f"{gf:.2f}".replace(".", ",") + " que esta memória aplica no dimensionamento."
            + ("" if r["modelo"]["strip"] else " Na punção o GEO5 usa a taxa das barras em x na largura média da base; o dimensionamento usa a menor taxa das duas direções, e a comparação refaz a resistência com a taxa do GEO5."))
    nota += rigidez
    if geo.get("nao_levados"):
        nota += " Itens do caso que não foram ao GEO5 e por isso não entram na comparação: " + "; ".join(geo["nao_levados"]) + "."
    return {"linhas": linhas, "fora": fora, "confere": not fora, "nota": nota}
