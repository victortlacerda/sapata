"""Compara o cálculo próprio com os relatórios guardados em saida3 (não abre o GEO5)."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from sapata import calculo, conferir
from sapata.geo5 import driver as G, spread as P
S = R / "testes_geo5/saida3"
for a in sorted(S.glob("*_rel.txt")):
    n = a.name[:-8]
    if sys.argv[1:] and n[0] not in sys.argv[1]: continue
    c = json.loads((S / f"{n}.json").read_text(encoding="utf-8")); g = P.ler_relatorio(G.ler_relatorio(a)); g["nao_levados"] = P.nao_levados(c)
    try: P.conferir_entrada(c, g)
    except Exception as e: print(n, "ENTRADA", e)
    r = calculo.calcular(c); k = conferir.comparar(c, r, g)
    print("=====", n, len([x for x in k["linhas"] if x["ok"]]), "de", len(k["linhas"]))
    for l in k["linhas"]:
        if not l["ok"] or "-v" in sys.argv: print("   ", l["nome"], round(l["app"], 3), l["geo5"], f"{l['dif']:.1f} %")
