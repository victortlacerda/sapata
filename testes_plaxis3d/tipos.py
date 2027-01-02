# -*- coding: utf-8 -*-
"""Sapata de divisa com viga de equilíbrio, associada e corrida, com o plxscripting FALSO: contas, comandos enviados,
leitura e tela. Os números do Output são inventados: não testa o PLAXIS."""
import copy
import json
import math
import os
import sys
import tempfile
import threading
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "testes_plaxis3d" / "fakes")]
import plxscripting.easy as F  # noqa: E402
from sapata.plaxis3d import entrada as E, extrair as EX, servidor as SV, viga as V  # noqa: E402
import programa_plaxis3d as P  # noqa: E402
from sapata.plaxis3d.base import api as API  # noqa: E402
from sapata.plaxis3d.base.extrair import achar_fase  # noqa: E402

# donos da porta falsos: o Input na 10000, o Output nas outras (a trava em si é testada em conexao.py)
API.donos_da_porta = lambda p: ["C:\\Plaxis3DInput.exe" if p == 10000 else "C:\\Plaxis3DOutput.exe"]

falhas = []


def checar(cond, msg):
    print(("ok    " if cond else "FALHA ") + msg)
    if not cond:
        falhas.append(msg)


def perto(a, b, tol=1e-6):
    return abs(a - b) <= tol * max(1.0, abs(b))


def ler(n):
    return json.load(open(RAIZ / "exemplos" / "plaxis3d" / f"{n}.json", encoding="utf-8"))


def der(c):
    return E.derivados(E.de_locacao(c)[0])


def muda(c, f):
    c = copy.deepcopy(c)
    f(c["sapatas"])
    return c


def recusa(c, trecho, msg):
    try:
        der(c)
        checar(False, msg)
    except ValueError as e:
        checar(trecho in str(e), f"{msg} ({e})")


DIV, ASS, COR = ler("divisa_viga"), ler("associada"), ler("corrida_trecho")

# ---------------------------------------------------------------------- redistribuição
d = der(DIV)
v = d["vigas"][0]
l, e = 5.15 - .15, .6
checar(perto(v["R1"], 600 * l / (l - e)) and perto(v["dP"], 600 * e / (l - e)) and perto(v["R1"] + v["R2"], 1600), "R1 = P1 l/(l−e), alívio e soma das cargas")
x0 = 600 / (v["R1"] / 1.5)                              # cortante nulo, a partir da borda
checar(perto(v["M"], 600 * (x0 - .15) - v["R1"] / 1.5 * x0 ** 2 / 2, 1e-3), f"momento máximo da estática ({v['M']:.1f} kNm)")
checar(perto(v["V"], 600 - v["R1"] / 1.5 * .3, 1e-3), "cortante na face do pilar de divisa")
checar(abs(v["diagrama"][-1][2]) < 1e-2 and perto(v["diagrama"][-1][1], -v["dP"], 1e-4), "no pilar interno: momento zero e cortante igual ao alívio")
g = der(muda(DIV, lambda s: [x.update(x=-x["y"], y=x["x"], rot_graus=90) for x in s]))["vigas"][0]
checar(all(perto(g[k], v[k], 1e-6) for k in ("R1", "M", "V", "vao", "e")), "girar o conjunto 90° não muda os esforços")
checar(v["gamma"] < 25 and perto(v["I"], .4 * .9 ** 3 / 12), "peso da viga descontado do solo; inércia vertical")
recusa(muda(DIV, lambda s: s[0]["pilares"][0].update(dx=.6)), "lado da divisa", "pilar interno do lado errado: recusa")
recusa(muda(DIV, lambda s: s[0]["viga"].update(ate="S9")), "não é outra sapata", "viga para sapata que não existe: recusa")
recusa(muda(DIV, lambda s: s[1].update(cz=-1.5)), "mesma cota", "bases em cotas diferentes: recusa")
recusa(muda(DIV, lambda s: s[0]["pilares"][0].update(dx=-.7)), "sai da base", "pilar fora da base: recusa")
recusa(muda(DIV, lambda s: s[0].update(pilares=[])), "precisa de um pilar", "divisa sem pilar: recusa")
checar(any("maior que a carga do pilar interno" in a for a in der(muda(DIV, lambda s: s[1].update(carga_kN=50)))["avisos"]), "alívio maior que P2: avisa")
sv = der(muda(DIV, lambda s: s[0].update(viga=None)))
checar(not sv["vigas"] and any("sem viga de equilíbrio" in a and "perde o contato" in a for a in sv["avisos"]), "divisa sem viga: aceita e avisa")
checar(any("do centro da sapata de divisa" in a for a in der(muda(DIV, lambda s: s[1].update(y=2.6)))["avisos"]), "viga inclinada em planta: avisa a excentricidade que sobra")

# ---------------------------------------------------------------------- armadura, contra o módulo do GEO5 e contas à mão
a = V.dimensionar(200, 300, .4, .9, .04, 25)
try:
    from sapata.concreto import flexao
except ImportError:
    print("(numpy não instalado: flexão não comparada com sapata/concreto.py)")
else:
    r = flexao(280, .4, a["d"], .9, 25, 500, 1.4, 1.15)
    checar(perto(a["sup"]["As_calc"], r["As"] * 1e4) and perto(a["sup"]["As_min"], r["As_min"] * 1e4), "flexão igual à de sapata/concreto.py")
    for fck in (40, 45, 50):                                     # acima de 40 MPa entra o redutor ηc
        a5 = V.dimensionar(900, 300, .4, .9, .04, fck)
        r = flexao(1260, .4, a5["d"], .9, fck, 500, 1.4, 1.15)
        checar(perto(a5["sup"]["As_calc"], r["As"] * 1e4) and perto(a5["eta_c"], r["eta"]), f"C{fck}: flexão com ηc = {a5['eta_c']:.3f} igual à de sapata/concreto.py")
fctm = .3 * 25 ** (2 / 3)
Vc = .6 * .7 * fctm / 1.4 * 1000 * .4 * a["d"]
checar(perto(a["Asw"], max((420 - Vc) / (.9 * a["d"] * 500000 / 1.15) * 1e4, .2 * fctm / 500 * .4 * 1e4), 1e-4), "estribos: modelo I com Vc, ou o mínimo")
est = a["estribo"]
checar(a["ok"] and est["ramos"] * math.pi * est["fi"] ** 2 / 400 / (est["s_cm"] / 100) >= a["Asw"] - 1e-9 and a["sup"]["barras"]["As"] >= a["sup"]["As"], "aço sugerido cobre o necessário")
checar(perto(a["pele_cm2"], 3.6) and V.dimensionar(50, 50, .3, .5, .04, 25)["pele_cm2"] == 0, "armadura de pele só com h > 60 cm")
checar("Rd2" in str(V.dimensionar(100, 3000, .3, .6, .04, 25)["problemas"]) and not V.dimensionar(900, 100, .2, .5, .04, 25)["ok"], "seção insuficiente: diz o motivo")
b2 = V.dimensionar(330, 200, .2, .9, .04, 25)
checar(b2["sup"] and b2["sup"]["barras"]["camadas"] == 2 and perto(b2["d"], .9 - .04 - .04) and "2 camadas" in V.txt_armadura(b2), "duas camadas: reduz a altura útil")

# ---------------------------------------------------------------------- associada e corrida
d = der(ASS)
s = d["sapatas"][0]
checar(s["carga_kN"] == 1300 and perto(s["pilares"][1]["q"], 3 * 700 / .15) and not any("resultante" in x for x in d["avisos"]), "associada: carga total, tensão em cada pilar, centrada")
checar(any("ajuste a posição" in x for x in der(muda(ASS, lambda s: s[0]["pilares"][0].update(carga_kN=300)))["avisos"]), "associada descentrada: avisa")
recusa(muda(ASS, lambda s: s[0]["pilares"].pop()), "dois ou mais", "associada com um pilar: recusa")
recusa(muda(ASS, lambda s: s[0]["pilares"][1].update(dx=-1.4)), "pilares sobrepostos", "pilares sobrepostos: recusa")
d = der(COR)
s, dm = d["sapatas"][0], d["dominio"]
checar((dm["xmin"], dm["xmax"]) == (0, 2) and perto(dm["ymin"], -.6 - 5.4) and perto(dm["profundidade"], math.ceil(1 + 4 * 1.8)), "corrida contínua: o modelo termina nas pontas do trecho")
checar(s["carga_kN"] == 360 and s["B"] == 1.2 and perto(s["pilares"][0]["q"], 3 * 180 / .2), "corrida: carga em kN/m vira tensão sob a parede")
checar(not any("borda do modelo" in x for x in d["avisos"]), "corrida contínua: não reclama das bordas de simetria")
recusa(muda(COR, lambda s: s.append(dict(DIV["sapatas"][1], x=9))), "não pode ficar no mesmo modelo", "trecho contínuo junto com outros tipos: recusa")
recusa(muda(COR, lambda s: s[0].update(rot_graus=30)), "0 ou 90", "trecho contínuo girado: recusa")
dg = der(muda(COR, lambda s: s[0].update(rot_graus=90)))["dominio"]
checar(perto(dg["ymin"], -1) and perto(dg["ymax"], 1), "trecho contínuo a 90°: simetria em y")
real = der(muda(COR, lambda s: s[0]["corrida"].update(continua=False)))["dominio"]
checar(perto(real["xmin"], -5.4), "corrida com comprimento real: pontas livres")
recusa(muda(COR, lambda s: s[0].update(tipo="xis")), "desconhecido", "tipo desconhecido: recusa")

# ---------------------------------------------------------------------- isolada com pilar
ISO = json.loads((RAIZ / "exemplos" / "plaxis3d" / "isolada_pilar.json").read_text(encoding="utf-8"))
si = der(ISO)["sapatas"][0]
checar(si["tipo"] == "isolada" and si["carga_kN"] == 400 and perto(si["pilares"][0]["q"], 2 * 400 / .09) and perto(si["q_servico"], 100), "isolada com pilar: carga na área dele")
checar(not any("sem a seção do pilar" in a for a in der(ISO)["avisos"]) and any("sem a seção do pilar" in a and "S2" in a and "S1" not in a.split("armadura de")[1] for a in der(DIV)["avisos"]), "avisa só as isoladas sem a seção do pilar")
recusa(muda(ISO, lambda s: s[0].update(pilares=2 * s[0]["pilares"])), "um pilar só", "isolada com dois pilares: recusa")
recusa(muda(ISO, lambda s: s[0]["pilares"][0].update(dx=.9)), "sai da base", "pilar da isolada fora da base: recusa")
DIVP = muda(DIV, lambda s: s[1].update(pilares=[dict(nome="P1", dx=-.2, dy=0, a=.4, b=.4, carga_kN=1000)]))
checar(perto(der(DIVP)["vigas"][0]["vao"], 4.8), "viga de equilíbrio vai até o pilar da isolada")

# ---------------------------------------------------------------------- PLAXIS falso
MOD = {"d": None, "malha": 2, "pico": False}          # malha = elementos por lado de pilar no Output falso


def placa_real(nome):
    with open(Path(__file__).parent / "dados" / f"divisa_real_placa_{nome}.csv", encoding="utf-8-sig") as fh:
        return [tuple(float(v.replace(",", ".")) for v in ln.split(";")) for ln in fh.read().split("\n")[1:] if ln.strip()]


REAL = {n: placa_real(n) for n in ("S1", "S2")}


def linhas(self, passo, tipo, loc):
    """Placas: recalque 12·ΣMstage + 1 mm/m em x. Vigas: M3 parabólico negativo no meio e Q12, com M2 e Q13 pequenos."""
    m, out, k = float(passo.Reached.SumMstage), [], tipo.split(".")[-1]
    if tipo.startswith("Beam"):
        for b in self.e.Beams:
            p, q = b.ext
            for i in range(21):
                t = i / 20
                out.append({"X": p[0] + t * (q[0] - p[0]), "Y": p[1] + t * (q[1] - p[1]), "Z": p[2], "M2": .1 * m, "Q13": .2 * m,
                            "M3": -600 * m * 4 * t * (1 - t) + 30 * m * (i == 20), "Q12": 450 * m * (1 - 2 * t)}[k])
        return out
    for s in MOD["d"]["sapatas"]:
        if MOD["pico"]:                                     # placas lidas no PLAXIS real em 26/12/2026 (divisa_viga, solo fictício), em serviço
            for x, y, a, b in REAL[s["nome"]]:
                out.append({"X": x, "Y": y, "Z": s["cz"], "Uz": -(12 * m + m * (x - s["x"])) / 1000, "M11": 3 * a * m, "M22": 3 * b * m}[k])
            continue
        for u in (-.5, -.25, 0, .25, .5):
            for w in (-.5, 0, .5):
                x, y = s["x"] + u * s["L"], s["y"] + w * s["W"]
                out.append({"X": x, "Y": y, "Z": s["cz"], "Uz": -(12 * m + m * (x - s["x"])) / 1000, "M11": 9 * m, "M22": 5 * m}[k])
        for p in s["pilares"]:                              # nós das áreas de carga, repetidos como no getresults por elemento
            nx, ny = (max(2, round(2 * MOD["malha"] * q / min(p["a"], p["b"]))) for q in (p["a"], p["b"]))
            for i in 2 * list(range((nx + 1) * (ny + 1))):
                x, y = p["x"] + p["a"] * (i % (nx + 1) / nx - .5), p["y"] + p["b"] * (i // (nx + 1) / ny - .5)
                out.append({"X": x, "Y": y, "Z": s["cz"], "Uz": -(12 * m + m * (x - s["x"])) / 1000, "M11": 9 * m, "M22": 5 * m}[k])
    return out


ini = F.Output.__init__


def saida(self, ent):
    ini(self, ent)
    self.ResultTypes._p["Plate"] = F.Tipos("Plate", ["X", "Y", "Z", "Uz", "M11", "M22"])
    self.ResultTypes._p["Beam"] = F.Tipos("Beam", ["X", "Y", "Z", "N", "M2", "M3", "Q12", "Q13"])


def malha(self):
    """A área de cada pilar ou parede divide o pedaço com a superfície da sapata, na ordem em que o programa as cria."""
    self._cmd("gotomesh")
    divide, k = {}, 0
    for s in MOD["d"]["sapatas"]:
        k += 1
        base = k
        for p in s["pilares"]:
            if p["F"] > 0:
                k += 1
                divide[f"Polygon_{k}"] = f"Polygon_{base}"
    F.modo_mesh(self, divide)


F.Obj.echo = lambda self: self._p["echo"]() if "echo" in self._p else ", ".join(sorted(self._p))
F.Output.__init__, F.Output.getresults, F.Input.gotomesh = saida, linhas, malha
F.Output.getcurveresults = lambda self, no, passo, tipo: -12 * float(passo.Reached.SumMstage) / 1000
tmp = tempfile.TemporaryDirectory()
T = Path(tmp.name)


def roda(c):
    F.LOG.clear()
    F.SAIDA, MOD["d"] = None, der(c)
    json.dump(c, open(T / "c.json", "w", encoding="utf-8"))
    cod = P.main(["--caso", str(T / "c.json"), "--senha", "x", "--pasta", str(T / "r")])
    pasta = max((T / "r").iterdir(), key=lambda p: p.stat().st_mtime_ns)
    sets = {}
    for q in F.LOG:
        if q[0] == "set":
            sets.setdefault(q[1], {})[q[2]] = q[3]
    return cod, json.load(open(pasta / "resultado.json", encoding="utf-8")), pasta, sets


def ativos():
    return [(str(c[1]), str(c[2])) for c in F.LOG if c[0] == "activate"]


cod, rd, pasta, sets = roda(DIV)
mat = next(c for c in F.LOG if c[0] == "beammat")
mat = dict(zip(mat[1::2], mat[2::2]))
beam = next(c for c in F.LOG if c[0] == "beam")
checar(cod == 0 and mat["CrossSectionType"] == "User-defined" and mat["I2"] == mat["I3"] and perto(mat["A"], .36), f"viga: material com seção definida ({rd['erro']})")
checar(all(perto(x, y) for x, y in zip(beam[1] + beam[2], (.15, 0, -1, 5.15, 0, -1))), "viga do pilar de divisa ao centro da interna, na cota da base")
sup = [c[1:] for c in F.LOG if c[0] == "surface"]
checar(len(sup) == 3 and {tuple(round(x, 6) for x in p[:2]) for p in sup[1]} == {(0, -.15), (.3, -.15), (.3, .15), (0, .15)}, "área do pilar de divisa encostada na divisa")
checar(perto(sets["SurfaceLoad_1"]["sigz"], -3 * 600 / .09) and perto(sets["SurfaceLoad_2"]["sigz"], -3 * 1000 / 5.76), "cargas originais dos pilares, sem somar a redistribuição")
checar(("Beam_1", "Phase_1") in ativos() and {k for k in sets if k.startswith("Polygon")} == {"Polygon_1_1", "Polygon_1_Polygon_2_1", "Polygon_3_1"}, "viga entra na fase Sapatas; refino nos pedaços que existem no modo Mesh")
lg = json.load(open(pasta / "modelo_info.json", encoding="utf-8"))["log_api"]
checar("refino S1 P1: Polygon_2 = Polygon_1_Polygon_2_1, fator 0.0693" in lg and sets["Polygon_1_1"]["CoarsenessFactor"] == .25 and not any("[ignorado]" in x for x in lg), "refino da área do pilar aceito e registrado com o nome do pedaço")
lx = json.load(open(pasta / "extracao_log.json", encoding="utf-8"))
checar(not any("[ignorado]" in x for x in lx), "fase Carga achada no Output com o nome interno")
esf = (pasta / "sapatas_vigas_esforcos.csv").read_text(encoding="utf-8-sig").splitlines()
checar(len(esf) == 22 and perto(rd["vigas"][0]["s_M_modelo_m"], 2.5) and perto(rd["vigas"][0]["s_V_modelo_m"], 0), "diagrama da viga em CSV, com a posição do maior M e do maior V")
w = rd["vigas"][0]
checar(perto(w["M_modelo"], 200) and perto(w["V_modelo"], 150) and perto(w["armadura"]["M_inf"], 10), "M e V da viga na carga de serviço, com tração em cima no maior momento")
checar(perto(w["armadura"]["M"], max(200, v["M"])) and perto(w["armadura"]["V"], max(150, v["V"])), "armadura para o maior entre estática e PLAXIS")
pr = rd["resumo"][0]["pilares"]
checar(len(pr) == 1 and rd["resumo"][1]["pilares"] == [] and (pasta / "sapatas_vigas.csv").is_file() and (pasta / "sapatas_pilares.csv").is_file(), "recalque no pilar de divisa; CSV das vigas e dos pilares")
F.RECUSAR.add("beammat*")
checar(roda(DIV)[1]["ok"], "beammat em um comando recusado: monta propriedade por propriedade")
F.RECUSAR.clear()
fs = [F.Phase(n) for n in ("Initial phase [InitialPhase]", "Carga [Phase_2]", "Recarga [Phase_3]")]
lg = []
checar(achar_fase(lg, fs, "Carga") is fs[1] and not lg and achar_fase(lg, fs[::2], "Carga") is fs[2] and lg[0].startswith("[ignorado]"),
       "fase Carga achada mesmo sem ser a última; se faltar, usa a última e registra")
cod, ra, _, sets = roda(ASS)
checar(cod == 0 and [c[0] for c in F.LOG].count("surfload") == 2 and perto(sets["SurfaceLoad_2"]["sigz"], -3 * 700 / .15), "associada: uma carga por pilar")
pr = ra["resumo"][0]["pilares"]
checar(perto(pr[1]["recalque_mm"] - pr[0]["recalque_mm"], (ASS["sapatas"][0]["pilares"][1]["dx"] - ASS["sapatas"][0]["pilares"][0]["dx"]) / 3, 1e-3) and ra["distorcao"]["a"] == "S1 P1", "associada: recalque em cada pilar e distorção entre eles")
cod, rc, _, sets = roda(COR)
cont = next(c for c in F.LOG if c[0] == "contorno")[1]
checar(cod == 0 and (cont[0], cont[2]) == (0, 2) and rc["resumo"][0]["tipo"] == "corrida", "corrida: contorno do modelo nas pontas do trecho")

# ---------------------------------------------------------------------- malha nas áreas de carga
eg = {n: E.elemento_global({"modelo": {"malha": "medium"}}, der(c)["dominio"]) for n, c in (("a", ASS), ("d", DIV))}
checar(perto(eg["a"], 2.29395, 1e-5) and perto(eg["d"], 1.44378, 1e-5), "tamanho de elemento igual ao do log do PLAXIS real (associada e divisa)")
fs = [p["refino"] for p in der(ASS)["sapatas"][0]["pilares"]] + [der(COR)["sapatas"][0]["pilares"][0]["refino"]]
checar(perto(fs[0] * eg["a"], .1, 2e-3) and fs[0] == fs[1] and fs[2] < .25, f"refino automático: 1/3 do menor lado do pilar ou da parede {fs}")
fixo = dict(copy.deepcopy(ASS), modelo_sapatas=dict(ASS.get("modelo_sapatas") or {}, refino_pilares=.25))
checar(any("malha grossa na área de carga" in a for a in der(fixo)["avisos"]) and not any("malha grossa" in a for a in der(ASS)["avisos"]), "refino informado insuficiente: avisa antes de rodar; automático não")
recusa(dict(fixo, modelo_sapatas={"refino_pilares": 1.5}), "0,03125", "refino nos pilares fora da faixa: recusa")
checar(perto(E.elemento_lido(25, .3, .3), .15) and perto(E.elemento_lido(9, .3, .3), .3), "tamanho de elemento pela contagem de nós")
ml = ra["resumo"][0]["malha"]
checar([a["nos"] for a in ml] == [25, 40] and all(a["ok"] for a in ml) and not any("malha grossa" in a for a in ra["avisos"]), f"conta os nós distintos em cada pilar {ml}")
cod, ri, _, sets = roda(ISO)
x = ri["resumo"][0]
checar(cod == 0 and len(x["pilares"]) == 1 and x["pilares"][0]["recalque_mm"] is not None and x["malha"][0]["nome"] == "P1", "isolada com pilar: calcula, lê o recalque no pilar e a malha dele")
MOD["malha"] = 1
rg = roda(ASS)[1]
checar([a["nos"] for a in rg["resumo"][0]["malha"]][0] == 9 and any("malha grossa" in a and "S1 P1 (9 nós" in a for a in rg["avisos"]), "9 nós no pilar, como na rodada real: avisa")
MOD["malha"] = 2

recusa(dict(fixo, modelo_sapatas={"refino": .02}), "0,03125", "refino abaixo do limite do PLAXIS: recusa")

# ---------------------------------------------------------------------- Output que cai no meio da leitura (rodada real de 26/12/2026)
class RedeCaiu(OSError):
    """Como requests.exceptions.ConnectionError: não é a ConnectionError do Python, só tem o mesmo nome."""


RedeCaiu.__name__ = "ConnectionError"
curva0, placa0, ver0 = F.Output.getcurveresults, F.Output.getresults, F.Input.view
CAI = {"em": None, "n": 0, "volta": True, "chamadas": 0, "aberturas": 0}


def talvez_caia(f, tipo):
    def g(self, *a):
        CAI["chamadas"] += 1
        if CAI["em"] == tipo:
            CAI["n"] -= 1
            if CAI["n"] < 0:
                raise RedeCaiu("Max retries exceeded: WinError 10061")
        return f(self, *a)
    return g


def ver(self, fase):
    CAI["aberturas"] += 1
    if CAI["aberturas"] > 1 and CAI["volta"]:
        CAI["em"] = None
    porta = ver0(self, fase)
    return 0 if CAI["aberturas"] > 1 and CAI["volta"] is None else porta


F.Output.getcurveresults, F.Output.getresults, F.Input.view = talvez_caia(curva0, "curva"), talvez_caia(placa0, "placa"), ver


def cai(em, n, volta):
    CAI.update(em=em, n=n, volta=volta, chamadas=0, aberturas=0)
    return roda(DIV)


cod, q, *_ = cai("curva", 5, True)
checar(cod == 0 and q["ok"] and not q["incompleto"] and CAI["aberturas"] == 2 and q["resumo"] == rd["resumo"], f"Output cai uma vez: abre de novo e lê tudo ({q['erro']})")
cod, q, pasta, _ = cai("curva", 5, False)
checar(cod == 1 and not q["ok"] and q["incompleto"] and "curva" in q["erro"] and "parou de responder" in q["erro"] and CAI["chamadas"] < 10, f"Output cai de vez: incompleto, saída 1, e para logo ({CAI['chamadas']} leituras)")
checar(q["fator_atingido"] == 3 and not q["parou"] and (pasta / "resultado.json").is_file(), "a fase terminou: não inventa um fator menor")
cod, q, pasta, _ = cai("curva", 5, None)
checar(cod == 1 and q["incompleto"] and "devolveu a porta 0" in (pasta / "extracao_log.json").read_text(encoding="utf-8"), "Output que não reabre (porta 0): incompleto, com a causa no log")
cod, q, *_ = cai("placa", 3, False)
checar(cod == 1 and q["incompleto"] and "placas" in q["erro"] and "curva" not in q["erro"] and q["resumo"][0]["recalque_mm"] is not None, "Output cai depois das curvas: mantém o recalque lido e acusa as placas")
qi = q
F.Output.getcurveresults, F.Output.getresults, F.Input.view = curva0, placa0, ver0
MOD["pico"] = True
rp = roda(DIV)[1]
s1, s2 = rp["resumo"]
checar(rp["ok"] and abs(s1["M11_kNm_m"] + 67.6) < .1 and abs(s1["M22_kNm_m"] - 142.6) < .1 and s1["faixa_m"] == 1.0, "placa real: média em 1 m, viga (0,4) + espessura (0,6)")
checar(abs(s1["M11_pico_kNm_m"] + 315.7) < .1 and perto(s1["M11_pico_x_m"], .15) and abs(s2["M11_pico_kNm_m"] + 82.4) < .1, "o maior valor num ponto continua no resultado")
checar(any("315,7 em (0,15; 0)" in a for a in rp["avisos"]), "avisa o valor num ponto e o lugar")


def malha_tri(n, f):
    """Quadrado de lado 2 em 2·n² triângulos, 6 nós cada, com M11 = f(x, y) e M22 = 7 − 2x."""
    h, out = 2 / n, []
    for i in range(n):
        for j in range(n):
            q = [(i * h, j * h), (i * h + h, j * h), (i * h + h, j * h + h), (i * h, j * h + h)]
            for c in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                for a, b in ((c[0], c[1]), (c[1], c[2]), (c[2], c[0])):
                    for x, y in (a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)):
                        out.append((x, y, 0.0, f(x, y), 7 - 2 * x))
    return out


tri = EX.triangulos(malha_tri(8, lambda x, y: 10 * y))
checar(abs(EX.maior_media(tri, 3, .5) - 17.5) < 1e-9 and abs(EX.maior_media(tri, 4, .5) - 6.5) < 1e-9, "média em faixa de campo linear: igual à conta")
checar(abs(EX.maior_media(tri, 3, 9) - 10) < 1e-9, "faixa maior que a placa: média na largura toda")
um = [EX.maior_media(EX.triangulos(malha_tri(n, lambda x, y: n * (abs(x - 1) + abs(y - 1) < 1e-9))), 3, 1.0) for n in (8, 32)]
checar(max(um) < 2.1 and um[1] <= um[0] * 1.05, f"pico num nó só, 4 vezes maior: a média não cresce ({um[0]:.2f} e {um[1]:.2f})")
checar(EX.triangulos(malha_tri(2, lambda x, y: 0)[1:]) is None and rd["resumo"][0]["faixa_m"] is None and any("não consegui calcular a média" in a for a in rd["avisos"]),
       "nós fora da forma esperada: não inventa média, e avisa")
MOD["pico"] = False

# ---------------------------------------------------------------------- tela
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("(Playwright não instalado: tela não testada)")
else:
    srv, porta, _ = SV.criar(18890, raiz=T)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    foto = os.environ.get("PRINT")
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1500, "height": 1000})
        pg.set_default_timeout(8000)
        erros = []
        pg.on("pageerror", lambda x: erros.append(str(x)))
        pg.goto(f"http://127.0.0.1:{porta}")

        def campos(c):
            return [[{k: x.get(k) for k in ("nome", "tipo", "L", "W", "carga_kN", "pilares", "viga", "corrida")} for x in s["sapatas"]] for s in (c,)][0]
        for nome, c in (("divisa", DIV), ("associada", ASS), ("corrida", COR)):
            pg.evaluate("c => __app.carregarContrato(c)", c)
            volta = pg.evaluate("contrato()")
            checar(campos(volta) == campos(c), f"{nome}: abrir e salvar o arquivo não muda os dados")
            dj, dp = volta["dominio_sugerido"], der(volta)["dominio"]
            sem = der({k: x for k, x in volta.items() if k != "dominio_sugerido"})["dominio"]
            checar(all(abs(dj[k] - dp[k]) < 2e-3 and abs(dj[k] - sem[k]) < 2e-3 for k in dp), f"{nome}: mesmo domínio na tela e no programa")
        pg.evaluate("c => __app.carregarContrato(c)", DIV)
        rj = pg.evaluate("__app.redistribuicao(__app.S.elementos[0])")
        checar(perto(rj["R1"], v["R1"]) and perto(rj["dP"], v["dP"]), "redistribuição igual na tela e no programa")
        pg.click("#tbody tr:nth-child(1) td:first-child")
        tx = pg.inner_text("#secSel")
        checar("682 kN" in tx and "82 kN" in tx and "918 kN" in tx, "painel mostra carga redistribuída e alívio")
        if foto:
            pg.wait_for_timeout(300)
            pg.screenshot(path=foto + "_divisa.png")
        pg.select_option("[data-c='div.lado']", "x+")
        pg.wait_for_timeout(50)
        checar("lado da divisa" in pg.inner_text("#secSel .ruim"), "divisa do lado do pilar interno: explica")
        pg.select_option("[data-c='div.lado']", "x-")
        pg.wait_for_timeout(50)
        pg.fill("#tbody tr:nth-child(1) input[data-f=L]", "1,8")
        pg.press("#tbody tr:nth-child(1) input[data-f=L]", "Tab")
        checar(perto(pg.evaluate("contrato().sapatas[0].pilares[0].dx"), -.75), "mudar L mantém o pilar encostado na divisa")
        pg.fill("#tbody tr:nth-child(2) td.nm input", "S20")
        pg.press("#tbody tr:nth-child(2) td.nm input", "Tab")
        checar(pg.evaluate("contrato().sapatas[0].viga.ate") == "S20", "renomear a sapata interna mantém a viga")
        pg.evaluate("r => mostrarResultado(r)", rd)
        tx = pg.inner_text("#res")
        checar("600 → 682" in tx and "φ" in tx and "Armadura de S1–S2" in tx, "resultado mostra redistribuição, esforços e armadura")
        if foto:
            pg.screenshot(path=foto + "_res_divisa.png", full_page=True)
        checar("S1 P1, 25 nós" in pg.inner_text("#notaMalha") and "grossa" not in pg.inner_text("#notaMalha"), "tela mostra a malha no pilar")
        pg.evaluate("r => mostrarResultado(r)", dict(rg, id="grossa"))
        checar("(grossa)" in pg.inner_text("#notaMalha"), "tela marca a malha grossa no pilar")
        pg.evaluate("r => mostrarResultado(r)", dict(qi, id="incompleta"))
        checar("Resultado incompleto" in pg.inner_text("#incompleto") and pg.locator("#res .numeros").count() == 0 and "não lida" in pg.inner_text("#res tbody"), "tela mostra o resultado incompleto")
        if foto:
            pg.screenshot(path=foto + "_incompleto.png")
        pg.evaluate("r => mostrarResultado(r)", {**rd, "id": "cortada", "fator_atingido": 2.149, "incompleto": None})
        checar(pg.locator("#incompleto").count() == 1, "rodada antiga com a curva cortada também aparece como incompleta")
        pg.evaluate("r => mostrarResultado(r)", dict(rp, id="pico"))
        checar(all(x in pg.inner_text("#res tbody") for x in ("67,6", "ponto: 315,7", "média em 1,00 m", "142,6")) and "maior média" in pg.inner_text("#notaMalha"), "tela mostra a média e o valor num ponto")
        if foto:
            pg.screenshot(path=foto + "_pico.png", full_page=True)
        velho = copy.deepcopy(rd)
        for x in velho["resumo"]:
            del x["faixa_m"]
        pg.evaluate("r => mostrarResultado(r)", {**velho, "id": "semPico"})
        checar("não são médias em faixa" in pg.inner_text("#notaMalha"), "resultado antigo da divisa: diz que não é média e não serve")
        velho = copy.deepcopy(rd)
        for q in velho["resumo"]:
            q.pop("malha")
        pg.evaluate("r => mostrarResultado(r)", dict(velho, id="antiga"))
        checar("não conferida nesta rodada" in pg.inner_text("#notaMalha"), "resultado antigo: diz que a malha não foi conferida")
        pg.click("[data-fechar]")
        pg.evaluate("c => __app.carregarContrato(c)", fixo)
        a1 = pg.evaluate("contrato().modelo_sapatas.refino_pilares")
        pg.evaluate("c => __app.carregarContrato(c)", DIV)
        checar(a1 == .25 and pg.evaluate("contrato().modelo_sapatas.refino_pilares") is None and pg.input_value("#sap_refino_pilares") == "", "refino nos pilares vai e volta no JSON; em branco é automático")
        # pilar da isolada: abre, salva, edita, vale para várias e sai
        for nome, c in (("isolada com pilar", ISO), ("divisa com pilar na interna", DIVP)):
            pg.evaluate("c => __app.carregarContrato(c)", c)
            checar(campos(pg.evaluate("contrato()")) == campos(c), f"{nome}: abrir e salvar o arquivo não muda os dados")
        checar(perto(pg.evaluate("__app.redistribuicao(__app.S.elementos[0]).l"), 4.8), "na tela, a viga também vai até o pilar da isolada")
        pg.evaluate("c => __app.carregarContrato(c)", dict(ISO, sapatas=[dict(ISO["sapatas"][0], nome=n, x=x, pilares=[]) for n, x in (("A", 0), ("B", 6))]))
        pg.keyboard.press("Escape")
        pg.keyboard.press("Control+a")
        pg.fill("[data-c='iso.a']", "0,4")
        pg.press("[data-c='iso.a']", "Tab")
        pg.wait_for_timeout(80)
        pg.fill("[data-c='iso.b']", "0,2")
        pg.press("[data-c='iso.b']", "Tab")
        pg.wait_for_timeout(80)
        q = [s["pilares"][0] for s in pg.evaluate("contrato().sapatas")]
        checar([(x["a"], x["b"], x["carga_kN"]) for x in q] == [(.4, .2, 400)] * 2, "seção do pilar vale para todas as isoladas selecionadas")
        pg.fill("#tbody tr:nth-child(1) input[data-f=carga]", "500")
        pg.press("#tbody tr:nth-child(1) input[data-f=carga]", "Tab")
        pg.wait_for_timeout(80)
        checar(pg.evaluate("contrato().sapatas[0].pilares[0].carga_kN") == 500, "carga mudada na tabela vai para o pilar")
        pg.click("#tbody tr:nth-child(1) td:first-child")
        if foto:
            pg.wait_for_timeout(300)
            pg.screenshot(path=foto + "_isolada.png")
        pg.click("[data-a=semPilar]")
        checar("pilares" not in pg.evaluate("contrato().sapatas[0]") and "não servem para a armadura" in pg.inner_text("#secSel"), "tirar o pilar: volta à carga na base toda")
        # coordenadas UTM inteiras na tabela, também em janela estreita
        pg.evaluate("c => __app.carregarContrato(c)", dict(DIV, sapatas=[dict(s, x_global=s["x"] + 623456.789, y_global=s["y"] + 7654321.987) for s in DIV["sapatas"]]))
        cortadas = []
        for larg in (1000, 1366, 1500):
            pg.set_viewport_size({"width": larg, "height": 1000})
            cortadas += pg.evaluate("l => [...document.querySelectorAll('#tbody input[data-f=x], #tbody input[data-f=y]')].filter(i => i.scrollWidth > i.clientWidth).map(i => l + ': ' + i.value)", larg)
        pg.set_viewport_size({"width": 1500, "height": 1000})
        checar(not cortadas, f"coordenadas UTM sem corte na tabela {cortadas}")
        # nova de cada tipo pelo clique
        pg.evaluate("__app.S.elementos.length = 0; refreshAll()")
        for i, t in enumerate(("isolada", "divisa", "associada", "corrida")):
            pg.select_option("#novoTipo", t)
            pg.mouse.click(600 + 230 * i, 300)
        checar(pg.evaluate("contrato().sapatas.map(s => s.tipo || 'isolada').join()") == "isolada,divisa,associada,corrida", "clique cria os quatro tipos")
        pg.fill("[data-c='par.q']", "150")
        pg.press("[data-c='par.q']", "Tab")
        pg.wait_for_timeout(80)
        checar(perto(pg.evaluate("contrato().sapatas[3].carga_kN"), 750) and pg.evaluate("document.activeElement.dataset.c") == "par.esp", "carga em kN/m; Tab passa ao próximo campo")
        if foto:
            pg.screenshot(path=foto + "_corrida.png")
        # juntar duas isoladas
        pg.evaluate("c => __app.carregarContrato(c)", dict(DIV, sapatas=[dict(DIV["sapatas"][1], nome=n, x=x, y=y, carga_kN=q) for n, x, y, q in (("A", 0, 0, 600), ("B", 3, 0, 300))]))
        pg.keyboard.press("Escape")
        pg.keyboard.press("Control+a")
        pg.click("[data-a=junta]")
        j = pg.evaluate("contrato().sapatas")
        checar(len(j) == 1 and j[0]["tipo"] == "associada" and perto(j[0]["x_global"], 1) and [q["dx"] for q in j[0]["pilares"]] == [-1, 2] and j[0]["carga_kN"] == 900, "juntar: centro na resultante, pilares no lugar")
        if foto:
            pg.wait_for_timeout(300)
            pg.screenshot(path=foto + "_associada.png")
        pg.evaluate("t => __app.importarColado(t)", "nome\ttipo\tx\ty\tL\tW\tcarga\nC1\tcorrida\t30\t0\t5\t1\t500\nD1\tdivisa\t40\t0\t2\t2\t400\nE1\testaca\t50\t0\t\t\t9\n")
        ult = pg.evaluate("contrato().sapatas.slice(-2)")
        checar(ult[0]["corrida"]["carga_kN_m"] == 100 and ult[1]["pilares"][0]["carga_kN"] == 400 and len(pg.evaluate("contrato().sapatas")) == 3, "colar com a coluna tipo")
        checar(not erros, f"sem erros de JavaScript {erros}")
        b.close()
    srv.shutdown()
tmp.cleanup()
print(f"\n{len(falhas)} falha(s)")
sys.exit(1 if falhas else 0)
