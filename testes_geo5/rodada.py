"""Roda o caminho completo nos exemplos."""
import copy, json, sys, time, traceback
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); sys.path.insert(0, str(R / "testes_geo5"))
from sapata import caso, fluxo
from sapata.geo5 import driver as G, spread as P, trava
from sapata.geo5.foto import foto
from sapata.geo5.tela import Tela
S = R / "testes_geo5/saida4"; S.mkdir(exist_ok=True)
def exemplo(n, muda=None):
    e = json.loads((R / f"exemplos/{n}.json").read_text(encoding="utf-8"))
    if muda: muda(e)
    r = fluxo.executar(e)
    print("RESULTADO", e["nome"], r["comparacao"]["confere"], r["comparacao"]["fora"], r["pasta"], flush=True)
def config(e):
    e["nome"] = "Vesic com configuração própria"; e["criterios"].update(metodo="Vesic", pct=20, e_adm=.25, FS_v=2.5, FS_h=2); e["material"]["gama_c"] = 1.5
for a in (("sapata_centrada", config), ("sapata_circular",), ("sapata_excentrica_degrau",), ("sapata_corrida",), ("sapata_centrada",)):
    try: exemplo(*a)
    except Exception: print("FALHA", a, traceback.format_exc()[-900:], flush=True)
