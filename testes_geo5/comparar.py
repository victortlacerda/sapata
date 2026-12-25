"""Mostra o cálculo próprio de um caso já normalizado (saida3/<caso>.json) ao lado do que interessa no relatório do GEO5."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from sapata import calculo
def p(o, k="", n=0):
    if isinstance(o, dict):
        for a, b in o.items(): p(b, k + "." + str(a), n + 1)
    elif isinstance(o, (list, tuple)):
        if len(o) < 7: [p(b, k + f"[{i}]", n + 1) for i, b in enumerate(o)]
    else: print(k, round(o, 4) if isinstance(o, float) else o)
for n in sys.argv[1:]:
    c = json.loads((R / f"testes_geo5/saida3/{n}.json").read_text(encoding="utf-8"))
    c.setdefault("geometria", {}); c["frente"] = c.get("frente_teste", "at rest")
    print("=====", n); p({k: v for k, v in calculo.calcular(c).items() if k not in ("c", "m")})
