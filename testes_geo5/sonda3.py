"""Y maior que X: resistência da terra em cada opção (Spd) e taxa de armadura usada na punção."""
import json, re, sys, traceback
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from sapata import caso
from sapata.geo5 import driver as G, spread as P, trava
from sapata.geo5.tela import Tela
S = R / "testes_geo5/saida4"
b = json.loads((R / "exemplos/sapata_centrada.json").read_text(encoding="utf-8"))
b["geometria"].update(x=1.8, y=2.6)
for q in b["cargas"]: q.update(Hx=40, Hy=10)
b["armadura"].update(phi_x=16, nx=22, phi_y=16, ny=12)
with trava.usar(print, espera=80000):
    for nome, coesao in (("com_c", 8), ("sem_c", 0)):
        e = json.loads(json.dumps(b)); e["camadas"][0]["c"] = coesao; c = caso.normalizar(e)
        (S / f"s3_{nome}.json").write_text(json.dumps(c, default=str), encoding="utf-8")
        xml = P.perfil(c, S / "s3.xml"); sc = G.Geo5("sheeting_check")
        try: sc.abrir(); sc.importar_xml(xml); sc.copiar_dados()
        finally: sc.fechar()
        g = G.Geo5("spread_footing"); t = Tela(g, S)
        try:
            g.abrir(); g.colar_dados_novo(); P.preencher(t, c, lambda s: None); P.dimensionamento(t, c)
            for op in ("at rest", "passive", "1/3 pass., 2/3 at rest", "1/2 pass., 1/2 at rest", "2/3 pass., 1/3 at rest")[: 5 if coesao else 3]:
                P.capacidade(t, {**c, "frente": op}); arq = S / f"s3_{nome}_{P.FRENTE.index(op)}_rel.txt"; g.exportar_relatorio(arq)
                x = G.ler_relatorio(arq); print(nome, op, re.findall(r"(?:Earth resistance: .*|Spd\s*=\s*\S+)", x), flush=True)
        except Exception: print("FALHA", traceback.format_exc()[-700:], flush=True)
        finally: g.fechar()
print("FIM")
