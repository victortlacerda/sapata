# -*- coding: utf-8 -*-
"""Lê o Output depois do cálculo e grava CSV e gráfico.

  - curva carga × recalque no centro de cada sapata (leitura já validada em sapata/ com um ponto só);
  - recalque, giro e momentos das placas na carga de serviço: getresults de Plate (X, Y, Z, Uz, M11, M22)
    nos dois passos em volta de ΣMstage = 1/fator, com interpolação;
  - momento e cortante das vigas de equilíbrio na carga de serviço: getresults de Beam (X, Y, Z, M2, M3,
    Q12, Q13), comparados com a estática; a armadura sai para o maior dos dois;
  - cargas em que o recalque chega a 25 mm e a 10 % de B, e distorção entre sapatas.
O recalque do centro lido nas placas confere o ponto de curva de cada sapata: se não baterem, sai um aviso.
"""
from __future__ import annotations

import csv
import json
import math
import os

from .base.api import ConexaoPerdida, opcional, tentar
from .base.extrair import Extrator, _n, _vals, mstage

from .entrada import br, dentro, elemento_lido
from .viga import dimensionar, txt_armadura


def interpolar(pares, alvo):
    """y em x = alvo numa lista [(x, y)]; None se o alvo não foi atingido. Vale o primeiro cruzamento."""
    for (x0, y0), (x1, y1) in zip(pares, pares[1:]):
        if min(x0, x1) - 1e-9 <= alvo <= max(x0, x1) + 1e-9 and x1 != x0:
            return y0 + (y1 - y0) * (alvo - x0) / (x1 - x0)
    return None


class ExtratorSapatas(Extrator):
    avisos = ()

    def _placas(self, passo):
        """{sapata: [(x, y, recalque_mm, M11, M22)]} num passo."""
        g_o, rt = self.g_o, self.g_o.ResultTypes.Plate

        def ler(*nomes):
            return _vals(tentar(self.log, f"Plate {nomes[0]}",
                                *[lambda n=n: g_o.getresults(passo, getattr(rt, n), "node") for n in nomes]))
        X, Y, Z, U = ler("X"), ler("Y"), ler("Z"), ler("Uz")
        M = [opcional(self.log, f"momento {k}", lambda k=k: ler(k, k + "_3D")) or [None] * len(X) for k in ("M11", "M22")]
        if len({len(v) for v in (X, Y, Z, U, *M)}) != 1:
            raise RuntimeError("as listas de resultados das placas vieram com tamanhos diferentes")
        por = {s["nome"]: [] for s in self.info["sapatas"]}
        for x, y, z, u, m1, m2 in zip(X, Y, Z, U, *M):
            for s in self.info["sapatas"]:
                if abs(z - s["cz"]) < 0.02 and dentro(s, x, y):
                    por[s["nome"]].append((x, y, -u * 1000.0, m1, m2))
                    break
        return por

    def _medidas(self, s, nos):
        """Centro, giro e momentos de uma sapata num passo. O giro vem do plano ajustado aos recalques dos nós."""
        if not nos:
            return {}
        cx, cy = s["x"], s["y"]
        centro = min(nos, key=lambda n: math.hypot(n[0] - cx, n[1] - cy))
        k = len(nos)
        mx, my, mu = (sum(n[i] for n in nos) / k for i in range(3))
        sxx = sum((n[0] - mx) ** 2 for n in nos)
        syy = sum((n[1] - my) ** 2 for n in nos)
        sxy = sum((n[0] - mx) * (n[1] - my) for n in nos)
        sxu = sum((n[0] - mx) * (n[2] - mu) for n in nos)
        syu = sum((n[1] - my) * (n[2] - mu) for n in nos)
        det = sxx * syy - sxy ** 2
        out = {"centro_mm": centro[2]}
        for i, p in enumerate(s.get("pilares") or []):
            out[f"pilar{i}"] = min(nos, key=lambda n: math.hypot(n[0] - p["x"], n[1] - p["y"]))[2]
        if det > 1e-9:
            # mm por m = 1/1000: o giro sai em mm/m
            out["gx"], out["gy"] = (sxu * syy - syu * sxy) / det, (syu * sxx - sxu * sxy) / det
        w = max((v["b"] + s["d"] for v in self.info.get("vigas") or [] if s["nome"] in (v["de"], v["ate"])), default=None)
        tris = triangulos(nos) if w else None
        for i, nome in ((3, "M11"), (4, "M22")):
            vs = [n for n in nos if n[i] is not None]
            if vs:
                pico = max(vs, key=lambda n: abs(n[i]))
                media = maior_media(tris, i, w) if tris else None
                out[nome] = pico[i] if media is None else media
                out[nome + "_pico"], out[nome + "_x"], out[nome + "_y"] = pico[i], pico[0], pico[1]
                if w:
                    out["faixa"] = None if media is None else w
        return out

    def servico(self):
        """Medidas das placas em ΣMstage = 1/fator, e o recalque do centro no último passo (conferência da curva)."""
        passos = [(mstage(p), p) for p in list(self.fase.Steps.value)]
        ult = self._placas(passos[-1][1])
        self.vigas = {}
        self.malha = {s["nome"]: malha_areas(s, ult[s["nome"]]) for s in self.info["sapatas"]}
        fim = {s["nome"]: self._medidas(s, ult[s["nome"]]).get("centro_mm") for s in self.info["sapatas"]}
        alvo, depois = 1.0 / self.info["fator"], None
        antes = (0.0, None)
        for ms, p in passos:
            if ms >= alvo - 1e-6:
                depois = (ms, p)
                break
            antes = (ms, p)
        if depois is None:
            return {}, fim
        b = self._placas(depois[1])
        a = self._placas(antes[1]) if antes[1] is not None and depois[0] - alvo > 1e-6 else None
        out = {}
        for s in self.info["sapatas"]:
            nos = b[s["nome"]]
            if depois[0] - alvo > 1e-6:                     # interpola nó a nó: a malha é a mesma nos dois passos
                t = (alvo - antes[0]) / (depois[0] - antes[0])
                ant = a[s["nome"]] if a else [(x, y, 0.0, 0.0, 0.0) for x, y, *_ in nos]
                if [n[:2] for n in ant] != [n[:2] for n in nos]:
                    raise RuntimeError("os nós das placas mudaram de um passo para o outro")
                nos = [(*n[:2], *(None if u is None or v is None else u + t * (v - u) for u, v in zip(m[2:], n[2:]))) for m, n in zip(ant, nos)]
            out[s["nome"]] = self._medidas(s, nos)
        if self.info.get("vigas"):
            t = (alvo - antes[0]) / (depois[0] - antes[0]) if depois[0] - alvo > 1e-6 else 1.0
            self.vigas = opcional(self.log, "vigas", lambda: self._vigas(antes[1], depois[1], t)) or {}
        return out, fim

    def _vigas(self, p0, p1, t):
        """{viga: {"M", "M_inf", "V", "pontos": [[s, V, M]]}} entre os passos p0 (None = início da fase) e p1.
        M > 0 traciona em cima: o sinal vem do maior momento, que na viga de equilíbrio é sempre o de cima."""
        g_o, rt = self.g_o, self.g_o.ResultTypes.Beam

        def ler(p, n):
            return _vals(tentar(self.log, f"Beam {n}", lambda: g_o.getresults(p, getattr(rt, n), "node")))
        X, Y, Z = (ler(p1, n) for n in "XYZ")
        R = {}
        for n in ("M2", "M3", "Q12", "Q13"):
            b, a = ler(p1, n), ler(p0, n) if p0 is not None and t < 1 else None
            R[n] = b if t >= 1 else [t * y for y in b] if a is None else [x + t * (y - x) for x, y in zip(a, b)]
        if len({len(v) for v in (X, Y, Z, *R.values())}) != 1:
            raise RuntimeError("as listas de resultados das vigas vieram com tamanhos diferentes")
        out = {}
        for v in self.info["vigas"]:
            (ax, ay), (bx, by) = v["p1"], v["p2"]
            ux, uy = (bx - ax) / v["vao"], (by - ay) / v["vao"]
            ks = []
            for i in range(len(X)):
                s, d = (X[i] - ax) * ux + (Y[i] - ay) * uy, abs((Y[i] - ay) * ux - (X[i] - ax) * uy)
                if abs(Z[i] - v["z"]) < 0.02 and d < 0.02 and -0.02 < s < v["vao"] + 0.02:
                    ks.append((s, i))
            if not ks:
                continue
            ks.sort()
            m, q = (max(par, key=lambda n: max(abs(R[n][i]) for _, i in ks)) for par in (("M2", "M3"), ("Q12", "Q13")))
            sinal = 1 if max((R[m][i] for _, i in ks), key=abs) >= 0 else -1
            Ms = [sinal * R[m][i] for _, i in ks]
            pts = [[s, R[q][i], M] for (s, i), M in zip(ks, Ms)]
            pm, pv = max(pts, key=lambda p: p[2]), max(pts, key=lambda p: abs(p[1]))
            out[v["nome"]] = {"M": pm[2], "M_inf": max(-min(Ms), 0.0), "V": abs(pv[1]), "s_M": pm[0], "s_V": pv[0], "pontos": pts}
        return out

    def _ler_etapa(self, nome, ler):
        """Uma etapa da leitura. Se o Output cair, abre de novo uma vez só; se cair outra vez, desiste das que faltam."""
        while self.output_ok:
            try:
                self.eco(f"    lendo {nome}")
                return ler()
            except ConexaoPerdida:
                if self.religou:
                    self.output_ok = False
                    break
                self.religou = True
                self.eco("    o Output parou de responder; abrindo de novo")
                try:
                    self.abrir_output()
                except Exception as e:  # noqa: BLE001
                    self.log.append(f"[conexão] não consegui reabrir o Output: {type(e).__name__}: {e}"[:600])
                    self.output_ok = False
        return None

    def _faltas(self, curva, serv, fim, vigas):
        """O que devia ter vindo do Output e não veio: qualquer item torna o resultado incompleto."""
        out, fator = [], self.info["fator"]
        alvos = [p["alvo"] for p in self.info["nomes"].get("curva") or []]
        ult = {n: max([r["SumMstage"] for r in curva if r["ponto"] == n], default=None) for n in alvos}
        if not alvos or not any(ult.values()):
            out.append("a curva carga × recalque")
        else:
            topo = 1.0 if not self.info.get("parou") else max(v for v in ult.values() if v is not None)
            curtas = [n if v is None else f"{n} (até {br(v * fator)} ×)" for n, v in ult.items() if v is None or v < topo - 1e-3]
            if curtas:
                out.append(f"a curva inteira de {', '.join(curtas[:6])}")
        if any(fim.get(s["nome"]) is None for s in self.info["sapatas"]):
            out.append("os resultados das placas")
        elif serv and not all("M11" in v and "M22" in v for v in serv.values()):
            out.append("os momentos das placas")
        if serv and any(v["M_modelo"] is None for v in vigas):
            out.append("os esforços da viga")
        return out

    def extrair(self, pasta):
        self.avisos, self.vigas, self.malha = [], {}, {}
        self.output_ok, self.religou = True, False
        try:
            self.abrir_output()
        except ConexaoPerdida:
            self.religou = True
            self.abrir_output()
        curva = self._ler_etapa("as curvas", lambda: opcional(self.log, "curva", self.curva)) or []
        serv, fim = self._ler_etapa("as placas", lambda: opcional(self.log, "placas", self.servico)) or ({}, {})
        if not curva:
            self.avisos.append("a curva carga × recalque não veio do Output; veja extracao_log.json.")
        if not any(fim.values()):
            self.avisos.append("os resultados das placas não vieram do Output (giro, momentos e conferência das curvas); veja extracao_log.json.")
        elif serv and not any("M11" in v for v in serv.values()):
            self.avisos.append("os momentos nas placas não vieram do Output; veja extracao_log.json.")
        faltam = [k for k, v in fim.items() if v is None]
        if faltam and any(fim.values()):
            self.avisos.append(f"sem resultado de placa em {', '.join(faltam[:8])}: giro e momentos ficam em branco.")
        ultimo = {r["ponto"]: r["recalque_mm"] for r in curva}
        ruins = [k for k, u in ultimo.items() if fim.get(k) is not None and abs(u - fim[k]) > max(0.5, 0.05 * abs(fim[k]))]
        if ruins:
            self.avisos.append(f"o recalque da curva não bate com o da placa em {', '.join(ruins[:8])}: a curva pode estar "
                               "ligada à sapata errada. Confira no Output antes de usar.")
        ms = max([r["SumMstage"] for r in curva], default=None)
        res = resumo(self.info, curva, serv)
        grossas = []
        for r in res:
            r["malha"] = self.malha.get(r["sapata"]) or []
            grossas += [f"{r['sapata']} {a['nome']} ({a['nos']} nós, elemento de {br(a['elemento_m'])} m)" for a in r["malha"] if not a["ok"]]
        if grossas:
            self.avisos.append(f"malha grossa na área de carga de {', '.join(grossas[:6])}{'…' if len(grossas) > 6 else ''}: não use o maior "
                               "|M11| e |M22| dessas sapatas, nem o cortante da viga no pilar, sem comparar com uma malha mais fina.")
        com_viga = {n for v in self.info.get("vigas") or [] for n in (v["de"], v["ate"])}
        for r in res:
            if r["sapata"] not in com_viga or r["M11_kNm_m"] is None or r["M22_kNm_m"] is None:
                continue
            if r["faixa_m"]:
                bruto = " e ".join(f"{k} {br(round(abs(r[k + '_pico_kNm_m']), 1))} em ({br(r[k + '_pico_x_m'])}; {br(r[k + '_pico_y_m'])})" for k in ("M11", "M22"))
                self.avisos.append(f"{r['sapata']}: |M11| e |M22| são a maior média numa faixa de {br(r['faixa_m'])} m (viga + espessura da placa). Maiores valores num ponto só, em kNm/m: "
                                   f"{bruto}. Na ligação com a viga, o valor num ponto cresce com a malha e não serve para dimensionar.")
            else:
                self.avisos.append(f"{r['sapata']}: não consegui calcular a média de |M11| e |M22| em faixa. O valor é o de um ponto só, que cresce com a malha na ligação "
                                   "com a viga: não use para dimensionar.")
        par = distorcao(self.info["sapatas"], {r["sapata"]: r for r in res})
        vigas = resumo_vigas(self.info, self.vigas)
        sem = [v["viga"] for v in vigas if v["M_modelo"] is None]
        if sem and serv:
            self.avisos.append(f"os esforços da viga {', '.join(sem)} não vieram do Output: a armadura usa só a estática; veja extracao_log.json.")
        for v in vigas:
            if not v["armadura"]["ok"]:
                self.avisos.append(f"viga {v['viga']}: " + "; ".join(v["armadura"]["problemas"]) + ".")
        faltas = self._faltas(curva, serv, fim, vigas)
        completa = not any("curva" in f for f in faltas)
        atingido = self.info["fator"] if not self.info.get("parou") else None if ms is None or not completa else ms * self.info["fator"]
        self.dados = {"incompleto": bool(faltas), "faltas": faltas, "curva": curva, "resumo": res, "distorcao": par, "vigas": vigas, "fator": self.info["fator"],
                      "fator_atingido": atingido}
        os.makedirs(pasta, exist_ok=True)
        arqs = gravar(pasta, curva, res, vigas, {k: v["pontos"] for k, v in self.vigas.items()})
        with open(os.path.join(pasta, "extracao_log.json"), "w", encoding="utf-8") as fh:
            json.dump(self.log, fh, ensure_ascii=False, indent=1)
        return arqs


def triangulos(nos):
    """Cantos dos elementos da placa. O getresults devolve 6 nós por elemento: canto, meio, canto, meio, canto, meio.
    None se a lista não tiver essa forma ou faltar algum momento."""
    out = []
    for k in range(0, len(nos), 6):
        g = nos[k:k + 6]
        if len(g) < 6 or any(n[3] is None or n[4] is None for n in g):
            return None
        for i in (0, 2, 4):
            p, m, q = g[i], g[i + 1], g[(i + 2) % 6]
            if math.hypot((p[0] + q[0]) / 2 - m[0], (p[1] + q[1]) / 2 - m[1]) > 2e-3:
                return None
        out.append((g[0], g[2], g[4]))
    return out or None


def maior_media(tris, i, w):
    """Maior |média| do momento de coluna i (3 = M11, 4 = M22) numa faixa de largura w, em todas as seções da placa.

    A viga passa momento para a placa em pontos (a ponta, no pilar, e o cruzamento com a borda). Ali o valor no nó cresce
    sem limite quando a malha afina, mas a média numa largura fixa converge. A seção de M11 é a de x constante, e a de M22, a
    de y constante (numa placa horizontal o eixo local 1 segue o x global). None se a faixa não couber na placa."""
    c, o = i - 3, 4 - i                                     # coordenada que fixa a seção e coordenada ao longo dela
    lo, hi = min(p[c] for t in tris for p in t), max(p[c] for t in tris for p in t)
    a, b = min(p[o] for t in tris for p in t), max(p[o] for t in tris for p in t)
    w, melhor = min(w, b - a), None
    for k in range(120):
        y = lo + (hi - lo) * (k + 0.5) / 120
        segs = []
        for t in tris:
            q = []
            for p0, p1 in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                if (p0[c] - y) * (p1[c] - y) < 0:
                    f = (y - p0[c]) / (p1[c] - p0[c])
                    q.append((p0[o] + f * (p1[o] - p0[o]), p0[i] + f * (p1[i] - p0[i])))
            if len(q) == 2:
                segs.append(sorted(q))
        for j in range(25):
            t0 = a + (b - a - w) * j / 24
            soma = larg = 0.0
            for (s0, m0), (s1, m1) in segs:
                x0, x1 = max(s0, t0), min(s1, t0 + w)
                if x1 > x0:                                 # o momento é linear no elemento: o trapézio é exato
                    soma += (m0 + (m1 - m0) * ((x0 + x1) / 2 - s0) / (s1 - s0)) * (x1 - x0)
                    larg += x1 - x0
            if larg > 0.99 * w and (melhor is None or abs(soma / larg) > abs(melhor)):
                melhor = soma / larg
            if b - a - w < 1e-6:
                break
    return melhor


def malha_areas(s, nos):
    """Nós distintos da placa em cada área de pilar ou parede. Com menos de dois elementos no menor lado, a malha não resolve
    os picos sob a carga: em 26/12/2026 as rodadas reais da associada tinham 9 nós por pilar (dois triângulos)."""
    out, pts = [], {(round(n[0], 4), round(n[1], 4)) for n in nos}
    for p in (s.get("pilares") or []) if pts else []:
        if p["F"] > 0:
            area = {"x": p["x"], "y": p["y"], "L": p["a"], "W": p["b"], "rot_graus": s["rot_graus"]}
            n = sum(dentro(area, x, y, 2e-3) for x, y in pts)
            h = elemento_lido(n, p["a"], p["b"])
            out.append({"nome": p["nome"], "nos": n, "elemento_m": h, "ok": h <= 0.55 * min(p["a"], p["b"])})
    return out


def resumo_vigas(info, lidas):
    """Redistribuição, esforços em serviço (estática e PLAXIS) e armadura para o maior dos dois."""
    out = []
    for v in info.get("vigas") or []:
        r = lidas.get(v["nome"]) or {}
        M, V = max(v["M"], r.get("M") or 0.0), max(v["V"], r.get("V") or 0.0)
        a = dimensionar(M, V, v["b"], v["h"], v["cob"], info["fck_MPa"], r.get("M_inf") or 0.0)
        out.append({"viga": v["nome"], "de": v["de"], "ate": v["ate"], "b": v["b"], "h": v["h"], "vao_m": v["vao"], "e_m": v["e"],
                    "P1_kN": v["P1"], "R1_kN": v["R1"], "alivio_kN": v["dP"], "P2_kN": v["P2"], "R2_kN": v["R2"],
                    "tensao1_kPa": v["R1"] / v["area1"], "M_estatica": v["M"], "V_estatica": v["V"], "M_modelo": r.get("M"), "V_modelo": r.get("V"),
                    "s_M_modelo_m": r.get("s_M"), "s_V_modelo_m": r.get("s_V"),
                    "armadura": a, "armadura_txt": txt_armadura(a)})
    return out


def resumo(info, curva, serv):
    out = []
    for s in info["sapatas"]:
        pts = [(0.0, 0.0)] + [(r["carga_kN"], r["recalque_mm"]) for r in curva if r["ponto"] == s["nome"]]
        inv, v = [(u, f) for f, u in pts], serv.get(s["nome"]) or {}
        carregada = s["F"] > 0
        rec = interpolar(pts, s["carga_kN"]) if carregada and len(pts) > 1 else None
        if rec is None:
            rec = v.get("centro_mm")
        out.append({"sapata": s["nome"], "tipo": s.get("tipo", "isolada"), "carga_kN": s["carga_kN"], "tensao_kPa": s["q_servico"], "recalque_mm": rec,
                    "pilares": [{"nome": p["nome"], "recalque_mm": v.get(f"pilar{i}")} for i, p in enumerate(s.get("pilares") or [])]
                    if s.get("tipo") in ("divisa", "associada") else [],
                    "giro_mm_m": math.hypot(v["gx"], v["gy"]) if "gx" in v else None,
                    "M11_kNm_m": v.get("M11"), "M22_kNm_m": v.get("M22"),
                    "M11_pico_kNm_m": v.get("M11_pico"), "M11_pico_x_m": v.get("M11_x"), "M11_pico_y_m": v.get("M11_y"),
                    "M22_pico_kNm_m": v.get("M22_pico"), "M22_pico_x_m": v.get("M22_x"), "M22_pico_y_m": v.get("M22_y"),
                    "faixa_m": v.get("faixa"),
                    "F_25mm_kN": interpolar(inv, 25.0) if carregada else None,
                    "F_10pctB_kN": interpolar(inv, 100.0 * s["B"]) if carregada else None})
    return out


def distorcao(sapatas, res):
    """Par de apoios com a maior distorção: diferença de recalque / distância. Apoio = pilar (divisa e associada) ou centro."""
    pts = []
    for s in sapatas:
        r = res.get(s["nome"]) or {}
        if r.get("pilares"):
            pts += [(f"{s['nome']} {p['nome']}", p["x"], p["y"], q["recalque_mm"]) for p, q in zip(s["pilares"], r["pilares"])]
        else:
            pts.append((s["nome"], s["x"], s["y"], r.get("recalque_mm")))
    pts, pior = [p for p in pts if p[3] is not None], None
    for i, a in enumerate(pts):
        for b in pts[i + 1:]:
            dist = math.hypot(a[1] - b[1], a[2] - b[2])
            if dist < 1e-6:
                continue
            dif = abs(a[3] - b[3])
            if pior is None or dif / dist > pior["mm_por_m"]:
                pior = {"a": a[0], "b": b[0], "diferenca_mm": dif, "distancia_m": dist, "mm_por_m": dif / dist,
                        "um_para": dist * 1000 / dif if dif > 1e-6 else None}
    return pior


def gravar(pasta, curva, res, vigas=(), esforcos=None):
    arqs = {}

    def tabela(nome, cab, linhas):
        arqs[nome] = os.path.join(pasta, nome)
        with open(arqs[nome], "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(cab)
            w.writerows(linhas)
    if curva:
        tabela("sapatas_curva.csv", ["sapata", "passo", "SumMstage", "carga_kN", "recalque_mm"],
               [[r["ponto"], r["passo"], _n(r["SumMstage"]), _n(r["carga_kN"], 1), _n(r["recalque_mm"], 3)] for r in curva])
        arqs.update(grafico(pasta, curva))
    cols = [k for k in res[0] if k not in ("sapata", "tipo", "pilares", "malha")]
    tabela("sapatas_resumo.csv", ["sapata", "tipo"] + cols, [[r["sapata"], r["tipo"]] + [_n(r[c], 2) for c in cols] for r in res])
    pil = [[r["sapata"], p["nome"], _n(p["recalque_mm"], 2)] for r in res for p in r["pilares"]]
    if pil:
        tabela("sapatas_pilares.csv", ["sapata", "pilar", "recalque_mm"], pil)
    if vigas:
        cols = [k for k in vigas[0] if k not in ("viga", "de", "ate", "armadura", "armadura_txt")]
        tabela("sapatas_vigas.csv", ["viga"] + cols + ["armadura"], [[v["viga"]] + [_n(v[c], 2) for c in cols] + [v["armadura_txt"]] for v in vigas])
    if esforcos:
        tabela("sapatas_vigas_esforcos.csv", ["viga", "s_m", "V_kN", "M_kNm"],
               [[n, _n(s, 3), _n(V, 2), _n(M, 2)] for n, pts in esforcos.items() for s, V, M in pts])
    return arqs


def grafico(pasta, curva):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return {}
    fig, ax = plt.subplots(figsize=(7, 5))
    nomes = list(dict.fromkeys(r["ponto"] for r in curva))
    for n in nomes[:8]:
        rs = [r for r in curva if r["ponto"] == n]
        ax.plot([0.0] + [r["carga_kN"] for r in rs], [0.0] + [r["recalque_mm"] for r in rs], marker="o", ms=3, label=n)
    ax.invert_yaxis()
    ax.set_xlabel("Carga na sapata (kN)")
    ax.set_ylabel("Recalque do centro (mm)")
    ax.set_title("Carga × recalque (PLAXIS 3D)" + (f": 8 de {br(len(nomes))} sapatas" if len(nomes) > 8 else ""))
    ax.grid(alpha=.3)
    ax.legend(fontsize=8)
    p = os.path.join(pasta, "sapatas_curva.png")
    fig.tight_layout()
    fig.savefig(p, dpi=150)
    plt.close(fig)
    return {"sapatas_curva.png": p}
