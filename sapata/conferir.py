"""Compara o cálculo próprio com o relatório do GEO5 Spread Footing."""
from __future__ import annotations

import math

TOL = 2.0            # %


def comparar(c, r, geo):
    linhas, fora = [], []
    if r["fora"]:
        return {"linhas": [], "fora": ["a resultante cai fora da base no cálculo próprio"], "confere": False, "nota": ""}

    def par(nome, a, b, casas=2, abs_=0.011, conta=True):
        """abs_: metade a uma unidade da última casa do relatório do GEO5."""
        if a is None or b is None or math.isinf(a):
            return
        dif = 0.0 if abs(a - b) < 1e-12 else 100 * (a - b) / b if b else 0.0
        ok = abs(a - b) <= abs_ or abs(dif) <= TOL
        linhas.append({"nome": nome, "app": a, "geo5": b, "dif": dif, "casas": casas, "ok": ok})
        if conta and not ok:
            fora.append(nome)
    fixo = {x.split(" (")[0].split(" informados")[0] for x in geo.get("nao_levados", ())}
    cap, hor = r["critica_v"]["cap"], r["critica_h"]["cap"]
    padrao, gc, contato = c["metodo"] == "Standard approach", not any(x.startswith("γc") for x in fixo), c["contato"]["tipo"] == "profile"
    zona = not any(x.startswith("restrição") for x in fixo)
    par("Peso da sapata G (kN)", r["perm"]["G"], geo["G"])
    par("Peso da terra sobre a sapata Z (kN)", r["perm"]["Z"], geo["Z"])
    par("Tensão de contato σ (kPa)", cap["sigma"], geo["sigma"])
    if padrao:
        par("Capacidade de carga Rd (kPa)", cap["R"], geo["R"])
        par("FS à capacidade de carga", r["FS_v"], geo["FS_v"])
    par("Excentricidade total et", r["e_rel"], geo["e_rel"], 3, 0.0011)
    if geo.get("Rh") and geo.get("H"):
        semfrente = c["frente"] == "not considered"
        Rg = geo["Rh"] - ((geo["Spd"] or 0.0) if semfrente else 0.0)
        if contato:
            par("Resistência ao deslizamento Rdh (kN)", hor["Rh"], Rg)
            par("FS ao deslizamento", r["FS_h"], Rg / geo["H"], abs_=0.02)
    if zona:
        rec = r["critica_s"]["rec"]
        par("Recalque (mm)", rec["s"], geo["s"], 1, 0.11)
        par("Recalque no centro (mm)", rec["s_centro"], geo["s_centro"], 1, 0.11)
        par("Profundidade da zona de influência (m)", rec["zona"], geo["zona"])
        for e in "xy":
            if geo[f"rot_{e}"] is not None:
                par(f"Rotação em {e} (mm/m)", abs(rec[f"rot_{e}"]), abs(geo[f"rot_{e}"]), 3, 0.03)
    con = r["critica_c"]["conc"]
    gf = c["material"]["gama_f"]
    if gc:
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
                par("Punção: resistência no contorno crítico (MPa)", s["trd1"] / 1e3, g["trd1"])
    nota = (f"Tolerância de {TOL:.0f} % ou do arredondamento do relatório do GEO5. O GEO5 usa as cargas de cálculo como foram digitadas; por isso os esforços no "
            "concreto são comparados sem o γf = " + f"{gf:.2f}".replace(".", ",") + " que esta memória aplica no dimensionamento.")
    if geo.get("nao_levados"):
        nota += " Itens do caso que não foram ao GEO5 e por isso não entram na comparação: " + "; ".join(geo["nao_levados"]) + "."
    return {"linhas": linhas, "fora": fora, "confere": not fora, "nota": nota}
