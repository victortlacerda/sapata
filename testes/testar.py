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
print("Tudo certo." if not ruim else f"{ruim} ERRO(S)")
sys.exit(bool(ruim))
