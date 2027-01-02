"""Conferências do cálculo com valores de livro e do próprio programa. Rodar: python testes/testar.py"""
import copy, json, math, sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from sapata import calculo, caso, concreto, dimensionar, formas, ruptura, solidos as S, tensoes  # noqa: E402

ruim = 0


def perto(nome, a, b, tol):
    global ruim
    ok = abs(a - b) <= tol
    ruim += not ok
    print(("ok   " if ok else "ERRO ") + f"{nome}: {a:.4f} (esperado {b:.4f})")


N = ruptura.fatores_N(30, "Standard approach")
perto("Nc(30°)", N["Nc"], 30.14, 0.01); perto("Nq(30°)", N["Nq"], 18.40, 0.01)
perto("Nγ(30°) Vesić", ruptura.fatores_N(30, "Vesic")["Ng"], 22.40, 0.01)
mal = tensoes.malha(S.ret(-1, 1, -1, 1), 40)
sz = tensoes.sob(mal, tensoes.contato(mal, 400.0, 0, 0)["sig"], 0, 0, __import__("numpy").array([1.0, 2.0]))
perto("Boussinesq, centro, z = B/2", sz[0], 70.1, 0.3); perto("Boussinesq, centro, z = B", sz[1], 33.6, 0.3)
perto("Tronco de pirâmide", S.volume([S.bloco(0, 1, S.ret(-1, 1, -1, 1), S.ret(-.5, .5, -.5, .5))])[0], 7 / 3, 1e-6)
f = concreto.flexao(200, 1, .5, .55, 25, 500, 1.4, 1.15)
perto("Momento resistente devolve Md", concreto.resistente(f["As"], 1, .5, 25, 500, 1.4, 1.15), 200, 1e-6)
hom = ruptura.homogeneo([dict(z0=0, z1=1, phi=25, c=5, gama=18), dict(z0=1, z1=1e9, phi=25.0001, c=5, gama=18)], 2)
perto("Camadas iguais: φ equivalente", hom["phi"], 25, 1e-3); perto("Camadas iguais: γ equivalente", hom["gama"], 18, 1e-6)

base = json.loads((RAIZ / "exemplos/sapata_centrada.json").read_text(encoding="utf-8"))


def com(**k):
    c = copy.deepcopy(base)
    for a, v in k.items():
        c[a] = {**c[a], **v} if isinstance(c.get(a), dict) else v
    return calculo.calcular(caso.normalizar(c))


r0 = com()
# simetria: trocar x por y (com as cargas correspondentes) não muda o resultado
q = [{**x, "Mx": -x["My"], "My": -x["Mx"], "Hx": x["Hy"], "Hy": x["Hx"]} for x in base["cargas"]]
r1 = com(geometria=dict(x=2.0, y=2.4, cx=.3, cy=.5), cargas=q)
for k in ("FS_v", "FS_h", "e_rel", "s", "rot"):
    perto(f"Simetria x/y: {k}", r1[k], r0[k], 2e-3 * abs(r0[k]))
# degrau e chanfro sem ressalto valem o bloco cheio
g = dict(forma="step_centric", avx=.95, avy=.85, t=.3, tv=.3)
perto("Degrau do tamanho da base = bloco cheio (FS)", com(geometria=g)["FS_v"], r0["FS_v"], 1e-6)
perto("Excêntrica com pilar no centro = centrada", com(geometria=dict(forma="eccentric", ax=.95, bx=.95, ay=.85, by=.85))["s"], r0["s"], 1e-6)
# mais água, menos resistência
rs = com(agua=dict(na=0.5))
perto("NA raso reduz o FS", float(rs["FS_v"] < r0["FS_v"]), 1, 0)
# valores que faltam viram erro
for chave in ("fundacao", "material", "criterios"):
    c = copy.deepcopy(base); c[chave] = {}
    try:
        caso.normalizar(c); perto(f"{chave} vazio dá erro", 0, 1, 0)
    except caso.ErroCaso:
        perto(f"{chave} vazio dá erro", 1, 1, 0)
for f in formas.FORMAS:
    F = formas.FORMAS[f]
    g = {"forma": f, "pilar": "ret", **{k: v for k, v in dict(x=2.4, y=2.0, ax=.7, ay=.6, bx=1.3, by=1.1, avx=.3, avy=.2, bvx=.5, bvy=.4, L=10, dp=2.4, dvp=1.2, t=.35, tv=.35, cx=.4, cy=.3).items() if k in F["campos"] + F["alt"] + ("cx", "cy")}}
    c = copy.deepcopy(base); c["geometria"] = g
    if f == "strip":
        c["cargas"] = [{**x, "Mx": 0, "Hy": 0, "N": 300} for x in c["cargas"]]
    r = calculo.calcular(caso.normalizar(c))
    perto(f"{f}: calcula", float(not r["fora"] and 0 < r["s"] < 100), 1, 0)
# relatórios reais do GEO5 guardados em testes/geo5: o cálculo próprio tem de conferir em todas as linhas
from sapata import conferir, memoria  # noqa: E402
from sapata.geo5 import driver, spread  # noqa: E402
for rel in sorted((Path(__file__).resolve().parent / "geo5").glob("*_rel.txt")):
    c = json.loads(rel.with_name(rel.name.replace("_rel.txt", ".json")).read_text(encoding="utf-8"))
    g = spread.ler_relatorio(driver.ler_relatorio(rel))
    g["nao_levados"] = spread.nao_levados(c)
    spread.conferir_entrada(c, g)
    k = conferir.comparar(c, calculo.calcular(c), g)
    memoria.documento(c, calculo.calcular(c), {}, None, k)              # o texto da memória tem de montar em todos os tipos
    perto(f"GEO5 {rel.stem[:-4]}: {len(k['linhas'])} valores {k['fora'] or ''}", len(k["fora"]), 0, 0)
# rígida para o GEO5 e flexível pelo Edef médio: a comparação usa a regra do GEO5 e avisa na nota
c.pop("t_rig")
k = conferir.comparar(c, calculo.calcular(c), g)
perto(f"Rigidez pela regra do GEO5 {k['fora'] or ''}", float(k["confere"] and "primeira camada" in k["nota"]), 1, 0)
# sapata de divisa com viga de equilíbrio e sapata associada: exemplos 8 e 9 de Bastos (UNESP, 2023)
from sapata import conjunto as K, memoria_conjunto  # noqa: E402
import numpy as np  # noqa: E402


def dupla(g, cg, ar=None, **k):
    c = copy.deepcopy(base)
    c.pop("otimizador", None)
    c.update(geometria=g, cargas=[{"nome": t, "tipo": t, **cg} for t in ("design", "service")], armadura={**K.padroes(g["forma"])[1], **(ar or {})})
    c["criterios"]["alivio"] = 50
    for a, v in k.items():
        c[a] = {**c[a], **v}
    return K.normalizar(c)


# exemplo 8: ele toma e = 0,50 m com o pilar rente à borda; ax = 0 e x1 = 1,30 m dão a mesma excentricidade. Viga e terra sem peso
leve = dict(material=dict(fck=20, gama_conc=1e-9), fundacao=dict(gama_reaterro=0))
g8 = dict(forma="divisa", ax=0, x1=1.3, y1=2.6, l=4, x2=2.2, y2=2.2, cx1=.3, cy1=.2, cx2=.3, cy2=.3, t1=.75, t2=.6, bv=.35, hv=.75)
c8 = dupla(g8, dict(N1=550, N2=850), dict(nvs=6, phi_vs=16, phi_e=8, ramos=4, s_e=13, cob_v=34), **leve)
r8 = K.calcular(c8)
q = r8["comb"][0]
perto("Bastos 8: R1 (kN)", q["R1"], 628.6, 0.1); perto("Bastos 8: alívio inteiro (kN)", q["dN"], 78.6, 0.1); perto("Bastos 8: N2 com meio alívio (kN)", q["N2_dim"], 850 - 78.57 / 2, 0.01)
e = K.esforcos(r8["modelo"], q)
p1 = 628.5714 / 1.3; xm = 550 / p1                                    # fórmulas do texto, com x1 = 1,30 m
perto("Bastos 8: momento máximo (kN·m)", e["M"].min(), p1 * xm ** 2 / 2 - 550 * (xm - .15), 0.01)
perto("Bastos 8: cortante na face do pilar (kN)", e["V"].min(), .3 * p1 - 550, 0.01); perto("Bastos 8: cortante no vão (kN)", e["V"][-1], 78.571, 0.01)
perto("Divisa: o diagrama fecha no pilar 2", e["M"][-1], 0, 1e-6)
s = K.secao(1.4 * 242.34, .35, .75, .70, 12e-4, c8["material"])
perto("Bastos 8: As superior (cm²)", s["As"] * 1e4, 12.12, 0.35)       # ele usa tabela arredondada
s = K.cortante(574.4, .35, .70, 8, 4, .13, 40, c8["material"])
perto("Bastos 8: estribos (cm²/m)", s["calc"] * 1e4, 14.97, 0.1); perto("Bastos 8: estribos mínimos (cm²/m)", s["min"] * 1e4, 3.09, 0.01)
perto("VRd2 pela NBR 6118 (kN); Bastos arredonda para 0,35 b d = 857,5", s["VRd2"], .27 * (1 - 20 / 250) * 2e4 / 1.4 * .35 * .7, 0.01)
perto("Bastos 8: armadura de pele (cm²)", r8["viga"]["pele"]["nec"] * 1e4, 2.63, 0.01)
g9 = dict(forma="associada", ax=.025, l=6.1, bx=1.625, y=2.1, cx1=.3, cy1=.45, cx2=.4, cy2=.4, t=.85)
c9 = dupla(g9, dict(N1=900, N2=1560), dict(ni=22, phi_i=12.5, ns=17, phi_s=20, phi_t=12.5, s_f=9.5, s_t=9.5, phi_e=8, ramos=8, s_e=20, cob=40), material=dict(fck=20))
r9 = K.calcular(c9)
q = r9["comb"][0]
e = K.esforcos(r9["modelo"], q)
perto("Bastos 9: comprimento da sapata (m)", r9["modelo"]["X"], 8.10, 1e-6)
perto("Bastos 9: resultante a partir do pilar 1 (m)", q["x_cg"] - .175, 3.87, 0.005)
perto("Bastos 9: momento negativo (kN·m)", e["M"].min(), -1176.05, 0.01 * 1176)
perto("Bastos 9: As superior (cm²)", r9["laje"]["sup"]["As"] * 1e4, 49.39, 0.03 * 49.39)
for f, m1 in zip(r9["laje"]["faixas"], (146.0, 268.41)):
    perto(f"Bastos 9: momento transversal, pilar {f['pilar']} (kN·m)", f["M"], m1, 0.003 * m1)
for p, k in zip(r9["laje"]["puncao"], (.428 / .612, .32 / .53)):
    perto(f"Bastos 9: punção, pilar {p['pilar']} (τSd/τRd1)", p["razao"], k, 0.02)
perto("Associada: o diagrama fecha na borda", e["M"][-1], 0, 1e-6)
# equilíbrio com todas as forças e excentricidade nas duas direções, inclusive com base parcialmente comprimida
cheia = dict(N1=600, Mx1=30, My1=-80, Hx1=25, Hy1=12, N2=500, Mx2=-20, My2=90, Hx2=-15, Hy2=20)
for f, g in (("associada", dict(ax=.3, l=2.6, bx=.3, y=2.0, t=.8)), ("associada_viga", dict(ax=.3, l=2.6, bx=.3, y=2.0, t=.5, hv=.9, bv=.5)), ("associada_viga", dict(ax=.2, l=2.0, bx=2.6, y=2.0, t=.5, hv=.9, bv=.5)),
             ("divisa", dict(ax=0, x1=1.4, y1=2.4, l=4, x2=2.2, y2=2.2, t1=.5, t2=.5, bv=.45, hv=.9))):
    c = dupla(dict(forma=f, cx1=.3, cy1=.4, cx2=.4, cy2=.4, **g), cheia)
    r = K.calcular(c)
    e = K.esforcos(r["modelo"], r["comb"][0])
    perto(f"{f}: M e V fecham na ponta", abs(e["M"][-1] + r["comb"][0]["m2"]) if f == "divisa" else abs(e["M"][-1]) + abs(e["V"][-1]), 0, 0.02)
    perto(f"{f}: V é a derivada de M", float(np.trapezoid(e["V"], e["x"])) + r["comb"][0]["m1"] + (0 if f == "divisa" else r["comb"][0]["m2"]), e["M"][-1], 0.05)
    a = K.armar(c)
    r = K.calcular(a)
    perto(f"{f}: armaduras calculadas pelo programa atendem", float(all(x["ok"] is not False for x in r["linhas"] if x["limite"] == 1.0)), 1, 0)
    memoria_conjunto.documento(a, r, {})
# espelhar a sapata associada não muda nada
g = dict(forma="associada", ax=.3, l=2.6, bx=.9, y=2.0, t=.8, cx1=.3, cy1=.4, cx2=.4, cy2=.5)
ge = dict(forma="associada", ax=.9, l=2.6, bx=.3, y=2.0, t=.8, cx1=.4, cy1=.5, cx2=.3, cy2=.4)
inv = {**{f"{k}{i}": cheia[f"{k}{3 - i}"] for i in (1, 2) for k in ("N", "Mx", "Hy")}, **{f"{k}{i}": -cheia[f"{k}{3 - i}"] for i in (1, 2) for k in ("My", "Hx")}}
a, b = K.calcular(dupla(g, cheia)), K.calcular(dupla(ge, inv))
la, lb = ({x["id"]: x["valor"] or 0 for x in r["linhas"]} for r in (a, b))
troca = {"faixa1": "faixa2", "faixa2": "faixa1", "puncao1": "puncao2", "puncao2": "puncao1"}
perto("Associada espelhada: maior diferença", max(abs(la[k] - lb[troca.get(k, k)]) for k in la), 0, 2e-3)
# o pilar interno não pode ser levantado pela viga
r = K.calcular(dupla({**g8, "x1": 2.6}, dict(N1=900, N2=300)))
perto("Tração na sapata interna é recusada", float(r["fora"] and "NBR 6122" in r["avisos"][0]), 1, 0)
for p in sorted((RAIZ / "exemplos").glob("*.json")):
    d = json.loads(p.read_text(encoding="utf-8"))
    if K.eh(d):
        perto(f"Exemplo {p.stem} atende", float(K.calcular(K.normalizar(d))["ok"]), 1, 0)
# punção: a taxa de armadura entra na fórmula limitada a 2 % (NBR 6118, 19.5.3.2)
cap = [concreto.puncao({"area": 4.0, "strip": False, "X": 2.0, "Y": 2.0}, 800, 0, 0, .4, t, 25, 1.4, S.ret(-.2, .2, -.2, .2), S.ret(-1, 1, -1, 1))["secoes"][0]["trd1"] for t in (.01, .02, .03)]
perto("Punção com taxa de 3 % = taxa de 2 %", cap[2], cap[1], 1e-9)
perto("Punção com taxa de 1 % é menor", float(cap[0] < cap[1]), 1, 0)
print("Tudo certo." if not ruim else f"{ruim} ERRO(S)")
sys.exit(bool(ruim))
