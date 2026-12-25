"""Janela Settings > Edit com a configuração Brasil colada: resto da lista de métodos, aba de materiais e recalque."""
import json, sys, time
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); sys.path.insert(0, str(R / "testes_geo5"))
from sapata import caso
from sapata.geo5 import driver as G, spread as P, trava
from sapata.geo5.foto import foto
from sapata.geo5.tela import Tela
import calibrar
S = R / "testes_geo5/saida4"; S.mkdir(exist_ok=True); calibrar.S = S
c = caso.ler(R / "exemplos/sapata_centrada.json")
with trava.usar(print, espera=80000):
    xml = P.perfil(c, S / "sonda2.xml")
    sc = G.Geo5("sheeting_check")
    try: sc.abrir(); sc.importar_xml(xml); sc.copiar_dados()
    finally: sc.fechar()
    g = G.Geo5("spread_footing"); t = Tela(g, S)
    try:
        g.abrir(); g.colar_dados_novo(); P.abre(t, "Settings"); foto(g.main.handle, S / "br_quadro.png")
        t.botao("Edit").click(); w = t.janela(60, "Edit current settings"); time.sleep(3)
        for k in range(9, 15): t.lista(t.ctrl("TEnvDropDown", w)[1], k); foto(w.handle, S / f"br_dren{k}.png")
        aba = next(x for x in w.descendants() if x.class_name() == "TEnvTabControlInPageControl")
        for nome, x in (("settlement", 170), ("materiais", 60)):
            aba.click(coords=(x, 11)); time.sleep(2); foto(w.handle, S / f"br_{nome}.png"); calibrar.lista(w, f"br_{nome}")
        t.botao("Cancel", w).click(); time.sleep(1)
    finally: g.fechar()
print("FIM")
