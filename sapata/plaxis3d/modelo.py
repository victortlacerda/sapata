# -*- coding: utf-8 -*-
"""Monta, calcula e salva o modelo com todas as sapatas no PLAXIS 3D. Cada sapata é uma placa elástica na cota da base.

  [validado]    = receita que já rodou no PLAXIS 3D 2024.2 com UMA sapata na superfície e uma camada (sapata/ do
                  plaxis3d-automacao): projeto, borehole, soilmat MC, surface, platemat, plate, surfload, CoarsenessFactor do
                  polígono, mesh, ponto de curva, fases, passo máximo, cálculo;
  [tutorial]    = log de comandos oficial da Bentley, Tutorial 2 do PLAXIS 3D ("Excavation in sand"): beammat com seção
                  "User-defined" (Gamma, A, I2, I3, E), beam e setmaterial de Line_N.Beam;
  [rodou]       = no PLAXIS 3D 24.02 real, em 26/12/2026: várias sapatas, girada, enterrada, camadas, vários pontos de
                  curva, carga e refino na área do pilar ou da parede e viga de equilíbrio.
O solo (modelos constitutivos), o log dos comandos e a leitura das fases vêm de base/modelo.py.
"""
from __future__ import annotations

import json
import os
import re
import time

from .base.api import ConexaoPerdida, achar, ativar, conectar, definir, lista, nome_de, opcional, tentar
from .base.modelo import EstacasPlaxis3D

MAX_CURVAS = 20


class SapatasPlaxis3D(EstacasPlaxis3D):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.nomes = {"sapatas": {}, "materiais": {}, "curva": []}
        self.calculo_recusado = False

    def _mat_sapata(self, m):
        g, log = self.g_i, self.log
        pm = g.platemat()
        definir(log, pm, "Identification", m["nome"], ("MaterialName",))
        definir(log, pm, "MaterialType", "Elastic", ("PlateType",))
        definir(log, pm, "Isotropic", True, ("isotropic",))
        definir(log, pm, "gamma", m["gamma"], ("Gamma",))
        definir(log, pm, "d", m["d"], ("D", "Thickness"))
        definir(log, pm, "E1", m["E"], ("E", "Eref"))
        definir(log, pm, "StructNu12", m["nu"], ("nu12", "nu", "Nu12"))
        return pm

    def _refinar(self, poly, nome, valor):
        """Refina os pedaços da superfície no modo Mesh. Ali Polygon_N vira um grupo com os pedaços em que ela foi cortada:
        a sapata tem Polygon_1_1, mas a área do pilar não tem Polygon_2_1: o pedaço, que ela divide com a sapata, se chama
        Polygon_1_Polygon_2_1 (visto no PLAXIS real). Por isso os nomes vêm do grupo. Só vale se o echo do servidor devolver o valor pedido."""
        g, n = self.g_i, nome_de(poly)

        def folhas(obj, nivel=0):
            try:
                itens = list(obj) if nivel < 3 else []
            except TypeError:                       # objeto simples: não é grupo
                itens = []
            return [f for it in itens for f in folhas(it, nivel + 1)] or [obj]

        def aplicar(alvos):
            nomes = []
            for obj in alvos():
                obj.CoarsenessFactor = valor
                alvo = nome_de(obj)
                lidos = re.findall(r"CoarsenessFactor[^0-9\n]*([0-9.]+(?:[eE][-+]?\d+)?)", str(obj.echo()))
                if not lidos or any(abs(float(x) - valor) > 1e-9 for x in lidos):
                    raise RuntimeError(f"{alvo}: refino não confirmado (lido {lidos})")
                nomes.append(alvo)
            self.log.append(f"refino {nome}: {n} = {', '.join(nomes)}, fator {valor:g}")
            return nomes
        return opcional(self.log, f"refino {nome}", lambda: aplicar(lambda: folhas(getattr(g, n))),
                        lambda: aplicar(lambda: [getattr(g, n + "_1")]))

    def _carga(self, nome, poly, q):
        c = lista(tentar(self.log, f"surfload {nome}", lambda: self.g_i.surfload(poly)))[0]
        definir(self.log, c, "sigz", -q)
        self.cargas.append((nome, c))
        return nome_de(c)

    def _viga(self, v, E):
        """Beam no plano das bases, do pilar de divisa ao interno, ligado às placas pelos nós. I2 = I3 = inércia vertical:
        assim a orientação dos eixos locais não importa (a flexão horizontal da viga não é solicitada)."""
        g, log = self.g_i, self.log
        pares = ("Identification", "Viga_" + v["de"], "MaterialType", "Elastic", "Gamma", v["gamma"],
                 "CrossSectionType", "User-defined", "A", v["A"], "I2", v["I"], "I3", v["I"], "E", E)

        def um_a_um():
            bm = lista(g.beammat())[0]
            for k, x in zip(pares[::2], pares[1::2]):
                definir(log, bm, k, x, {"Gamma": ("gamma",)}.get(k, ()))
            return bm
        mat = lista(tentar(log, f"beammat {v['nome']}", lambda: g.beammat(*pares), um_a_um))[0]
        a, b = (*v["p1"], v["z"]), (*v["p2"], v["z"])
        res = tentar(log, f"beam {v['nome']}", lambda: g.beam(a, b))
        linha = opcional(log, "linha da viga", lambda: achar(res, "Line"))
        viga = opcional(log, "Line.Beam", lambda: linha.Beam) if linha is not None else None
        if viga is None:
            viga = achar(res, "Beam")
        tentar(log, f"material da viga {v['nome']}", lambda: g.setmaterial(viga, mat), lambda: setattr(viga, "Material", mat))
        self.nomes.setdefault("vigas", {})[v["nome"]] = nome_de(viga)
        return viga

    def construir(self, caso, der):
        g, log, d, m = self.g_i, self.log, der["dominio"], caso["modelo"]
        self.etapa("Novo projeto")
        self.s_i.new()
        g.setproperties("Title", caso["titulo"], "UnitForce", "kN", "UnitLength", "m", "UnitTime", "day",
                        "WaterWeight", 10.0)
        g.SoilContour.initializerectangular(d["xmin"], d["ymin"], d["xmax"], d["ymax"])

        self.etapa(f"Solo: {len(der['camadas'])} camada(s), NA em z = {caso['nivel_agua']}")
        bh = g.borehole(d["xmin"], d["ymin"])
        bh.Head = caso["nivel_agua"]
        for c in der["camadas"]:
            g.soillayer(c.get("espessura_modelo", c["espessura"]))
        for i, mat in enumerate([self._solo(c) for c in der["camadas"]]):
            tentar(log, f"material da camada {i + 1}",
                   lambda i=i, mat=mat: setattr(g.Soillayers[i].Soil, "Material", mat),
                   lambda i=i, mat=mat: g.setmaterial(g.Soillayers[i], mat))

        self.etapa(f"{len(der['sapatas'])} sapata(s) como placa")
        g.gotostructures()
        mats = {x["nome"]: self._mat_sapata(x) for x in der["materiais"]}
        self.nomes["materiais"] = {k: nome_de(v) for k, v in mats.items()}
        polis, placas, internas = [], [], []
        self.cargas = []
        for s in der["sapatas"]:
            # mesma ordem de vértices da sapata validada
            poly = lista(g.surface(*[(x, y, s["cz"]) for x, y in reversed(s["cantos"])]))[0]
            placa = lista(g.plate(poly))[0]
            placa.Material = mats[s["material"]]
            polis.append(poly)
            placas.append(placa)
            nomes = {"superficie": nome_de(poly), "placa": nome_de(placa)}
            if s["pilares"]:
                nomes["pilares"] = {}
                for p in s["pilares"]:
                    if p["F"] > 0:
                        area = lista(g.surface(*[(x, y, s["cz"]) for x, y in reversed(p["cantos"])]))[0]
                        internas.append((f"{s['nome']} {p['nome']}", area, p["refino"]))
                        nomes["pilares"][p["nome"]] = {"superficie": nome_de(area),
                                                       "carga": self._carga(f"{s['nome']} {p['nome']}", area, p["q"])}
            elif s["F"] > 0:
                nomes["carga"] = self._carga(s["nome"], poly, s["q"])
            self.nomes["sapatas"][s["nome"]] = nomes
        if der["vigas"]:
            self.etapa(f"{len(der['vigas'])} viga(s) de equilíbrio")
        vigas = [(v["nome"], self._viga(v, der["E"])) for v in der["vigas"]]

        self.etapa(f"Malha {m['malha']} (fator {der['fator_malha']}), refino {m['refino']} nas sapatas")
        g.gotomesh()
        if m["refino"] < 1:
            sem = [s["nome"] for s, p in zip(der["sapatas"], polis) if not self._refinar(p, s["nome"], m["refino"])]
            if sem:
                self.avisos.append(f"o refino da malha não foi confirmado em {', '.join(sem[:8])}{'…' if len(sem) > 8 else ''}: "
                                   "a capacidade de carga pode sair superestimada. Confira o CoarsenessFactor no modo Mesh.")
        # depois da base, porque o grupo dela inclui os pedaços das áreas de pilar e parede
        sem = [nome for nome, p, f in internas if f < 1 and not self._refinar(p, nome, f)]
        if sem:
            self.avisos.append(f"o refino da malha não foi confirmado na área de carga de {', '.join(sem[:8])}"
                               f"{'…' if len(sem) > 8 else ''}: os momentos perto do pilar ou da parede podem sair imprecisos.")
        tentar(log, "mesh", lambda: g.mesh(der["fator_malha"]), lambda: g.mesh("Coarseness", der["fator_malha"]))

        pontos = [{"alvo": s["nome"], "x": s["x"], "y": s["y"], "z": s["cz"]} for s in der["sapatas"][:MAX_CURVAS]]
        self.etapa(f"{len(pontos)} ponto(s) de curva no centro das sapatas")

        def _curva():
            s_o, g_o = conectar(g.selectmeshpoints(), self.senha, self.host, "Output")
            for p in pontos:
                g_o.addcurvepoint("node", p["x"], p["y"], p["z"])
            g_o.update()
            return True
        try:
            if opcional(log, "pontos de curva", _curva):
                self.nomes["curva"] = pontos
        except ConexaoPerdida:                  # quem caiu foi a janela de pontos; se for o Input, a próxima etapa acusa
            self.avisos.append("a janela de pontos de curva do PLAXIS fechou: a curva carga × recalque não vai sair.")

        self.etapa("Fases: Initial (K0) -> Sapatas -> Carga")
        g.gotostages()
        tentar(log, "Initial = K0 procedure",
               lambda: setattr(g.InitialPhase, "DeformCalcType", "K0 procedure"),
               lambda: g.InitialPhase.setproperties("DeformCalcType", "K0 procedure"))
        f1 = g.phase(g.InitialPhase)
        f1.Identification = "Sapatas"
        f1.Deform.ResetDisplacementsToZero = True
        for s, p in zip(der["sapatas"], placas):
            ativar(log, g, p, f1, f"placa {s['nome']}")
        for nome, v in vigas:
            ativar(log, g, v, f1, f"viga {nome}")
        f2 = g.phase(f1)
        f2.Identification = "Carga"
        f2.Deform.ResetDisplacementsToZero = True          # recalque só da carga, sem o peso próprio
        for nome, c in self.cargas:
            ativar(log, g, c, f2, f"carga {nome}")
        n = int(m["passos"])
        opcional(log, "UseDefaultIterationParams", lambda: f2.Deform.setproperties("UseDefaultIterationParams", False))
        opcional(log, f"MaxLoadFractionPerStep = 1/{n}",
                 lambda: f2.Deform.setproperties("MaxLoadFractionPerStep", 1.0 / n))
        opcional(log, "MaxStepsStored", lambda: f2.setproperties("MaxStepsStored", max(3 * n, 100)))
        self.fases = [("Sapatas", f1), ("Carga", f2)]
        return self.fases

    def calcular(self):
        """Como em base/modelo.py, mas uma fase que não chega ao fim (o solo rompe antes do fator pedido) é resultado
        esperado aqui: se calculate() levantar erro por isso, segue para o LogInfo das fases."""
        t0 = time.time()
        self.etapa("Calculando")
        self.calculo_recusado = opcional(self.log, "calculate", lambda: (self.g_i.calculate(), True)[1]) is None
        res = []
        for ident, f in self.fases:
            info = opcional(self.log, f"LogInfo {ident}", lambda f=f: str(getattr(f.LogInfo, "value", f.LogInfo)).strip())
            if info is None:
                self.avisos.append(f"não consegui ler se a fase {ident} terminou bem; confira no PLAXIS.")
            res.append({"fase": ident, "LogInfo": info, "ok": info in (None, "0")})
        return res, round(time.time() - t0, 1)


def rodar(s_i, g_i, caso, der, pasta, senha=None, calcular=True, eco=print):
    """Monta (e calcula) o caso; grava modelo_info.json. info["ok"] = as fases até a Carga terminaram;
    info["parou"] = a fase Carga começou e não chegou ao fator pedido."""
    os.makedirs(pasta, exist_ok=True)
    proj = os.path.abspath(os.path.join(pasta, caso["id"] + ".p3d"))
    m = SapatasPlaxis3D(s_i, g_i, senha=senha, eco=eco)
    info = {"id": caso["id"], "projeto": proj, "inicio": time.strftime("%Y-%m-%d %H:%M:%S"), "ok": False, "parou": False,
            "calculado": False}

    def salvar():
        tentar(m.log, "salvar", lambda: g_i.save(proj), lambda: s_i.save(proj))
    try:
        m.construir(caso, der)
        salvar()
        if calcular:
            info["fases_calc"], info["t_calc_s"] = m.calcular()
            f1, f2 = info["fases_calc"]
            if not f1["ok"]:
                info["erro"] = f"a fase Sapatas (só peso próprio) não terminou (LogInfo {f1['LogInfo']}); confira o solo e a malha"
            elif m.calculo_recusado and f2["ok"]:
                info["erro"] = "o PLAXIS recusou o cálculo: " + next(x for x in m.log if x.startswith("[ignorado] calculate"))[:400]
            else:
                info["ok"] = info["calculado"] = True
                info["parou"] = not f2["ok"]
            salvar()
        else:
            info["ok"] = True
    except Exception as e:  # noqa: BLE001
        info["erro"] = f"{type(e).__name__}: {e}"[:3000]
    info["nomes"], info["avisos"], info["sapatas"] = m.nomes, m.avisos, der["sapatas"]
    info["vigas"], info["fck_MPa"] = der["vigas"], caso["modelo"]["fck_MPa"]
    info["fator"] = caso["modelo"]["fator_carga"]
    info["cargas"] = [{"alvo": s["nome"], "F": s["F"]} for s in der["sapatas"]]
    info["log_api"] = m.log
    with open(os.path.join(pasta, "modelo_info.json"), "w", encoding="utf-8") as fh:
        json.dump(info, fh, ensure_ascii=False, indent=1, default=str)
    return info
