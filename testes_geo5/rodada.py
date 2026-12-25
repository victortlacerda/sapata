"""Sonda a janela Settings > Edit e roda o caminho completo nos exemplos."""
import copy, json, sys, time, traceback
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); sys.path.insert(0, str(R / "testes_geo5"))
from sapata import caso, fluxo
from sapata.geo5 import driver as G, spread as P, trava
from sapata.geo5.foto import foto
from sapata.geo5.tela import Tela
from calibrar import lista
S = R / "testes_geo5/saida4"; S.mkdir(exist_ok=True)
import calibrar; calibrar.S = S
def sonda():
    with trava.usar(print, espera=80000):
        g = G.Geo5("spread_footing"); t = Tela(g, S)
        try:
            g.abrir(); P.abre(t, "Settings"); t.botao("Edit").click(); w = t.janela(60, "Edit current settings"); time.sleep(3)
            foto(w.handle, S / "aba0.png")
            for k in range(9): t.lista(t.ctrl("TEnvDropDown", w)[1], k); foto(w.handle, S / f"dren{k}.png")
            aba = next(c for c in w.descendants() if c.class_name() == "TEnvTabControlInPageControl")
            for nome, x in (("settlement", 170), ("materiais", 60)):
                aba.click(coords=(x, 11)); time.sleep(2); foto(w.handle, S / f"aba_{nome}.png"); lista(w, f"aba_{nome}")
                if nome == "settlement":
                    for d in range(len(t.ctrl("TEnvDropDown", w))):
                        for k in range(4): t.lista(t.ctrl("TEnvDropDown", w)[d], k); foto(w.handle, S / f"rec{d}_{k}.png")
            t.botao("Cancel", w).click(); time.sleep(1)
        finally: g.fechar()
def exemplo(n, muda=None):
    e = json.loads((R / f"exemplos/{n}.json").read_text(encoding="utf-8"))
    if muda: muda(e)
    r = fluxo.executar(e)
    print("RESULTADO", e["nome"], r["comparacao"]["confere"], r["comparacao"]["fora"], r["pasta"], flush=True)
def larga(e):
    e["nome"] = "Y maior que X"; e["geometria"].update(x=1.8, y=2.6); e["contato"] = {"tipo": "mu", "mu": .4, "a": 3}; e["criterios"]["frente"] = "1/3 pass., 2/3 at rest"
    for q in e["cargas"]: q.update(Hx=40, Hy=10)
for f, a in ((sonda, ()), (exemplo, ("sapata_centrada",)), (exemplo, ("sapata_corrida",)), (exemplo, ("sapata_circular",)), (exemplo, ("sapata_excentrica_degrau",)), (exemplo, ("sapata_centrada", larga))):
    try: f(*a)
    except Exception: print("FALHA", f.__name__, a, traceback.format_exc()[-900:], flush=True)
