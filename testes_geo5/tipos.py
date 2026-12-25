"""Os quatro tipos que faltavam no GEO5: excêntrica, centrada com degrau, circular com degrau e centrada chanfrada.
Sem argumentos roda no GEO5; com --so-calculo só confere que os casos calculam (não abre nada)."""
import copy, json, sys, traceback
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from sapata import calculo, caso, fluxo
B = json.loads((R / "exemplos/sapata_excentrica_degrau.json").read_text(encoding="utf-8"))
B["fundacao"].update(hz=1.5, d=1.5)
P = {"pilar": "ret", "cx": .4, "cy": .3}
CASOS = {
    "S_excentrica": ({"forma": "eccentric", **P, "ax": .8, "bx": 1.4, "ay": .7, "by": 1.1, "t": .6}, (900, -40, 60, -25, 15)),
    "T_degrau_centrada": ({"forma": "step_centric", **P, "x": 2.6, "y": 2.2, "avx": .4, "avy": .3, "t": .4, "tv": .35}, (1000, 45, -70, 35, 20)),
    "U_degrau_circular": ({"forma": "step_circular", **P, "dp": 2.6, "dvp": 1.3, "t": .4, "tv": .35}, (900, 30, -50, 25, 10)),
    "V_chanfrada": ({"forma": "batter_centric", **P, "x": 2.4, "y": 2.0, "avx": .1, "avy": .1, "t": .35, "tv": .3}, (850, 40, -55, 30, 15)),
}
def montar(n):
    g, q = CASOS[n]; e = copy.deepcopy(B); e["nome"], e["geometria"] = n, g
    for k in e["cargas"]: k.update(zip(("N", "Mx", "My", "Hx", "Hy"), q))
    return e
if __name__ == "__main__":
    so = "--so-calculo" in sys.argv; quais = [a for a in sys.argv[1:] if a in CASOS] or list(CASOS)
    for n in quais:
        try:
            if so:
                r = calculo.calcular(caso.normalizar(montar(n)))
                print(n, "fora:", r["fora"], {k: round(float(r[k]), 2) for k in ("FS_v", "FS_h", "e_rel", "s", "rot")}, r["verificacoes"])
            else:
                r = fluxo.executar(montar(n)); print("RESULTADO", n, r["comparacao"]["confere"], r["comparacao"]["fora"], r["pasta"], flush=True)
        except Exception: print("FALHA", n, traceback.format_exc()[-900:], flush=True)
