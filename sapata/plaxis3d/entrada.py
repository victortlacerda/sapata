# -*- coding: utf-8 -*-
"""Caso de sapatas: leitura do contrato v1 do app de locação, conferências e valores calculados.

Convenções do CONTRATO.md: m, kN; z = 0 no terreno, negativo para baixo; (x, y) = centro da sapata em coordenadas
locais; cz = z do plano da sapata (a base); L em x e W em y antes da rotação; cantos já rotacionados.

Tipos (campo opcional "tipo" de cada sapata do contrato; sem ele, isolada):
  isolada    um pilar, com a carga na área dele; sem a seção do pilar, carga distribuída por igual na base;
  divisa     um pilar excêntrico e, em geral, uma viga de equilíbrio até outra sapata;
  associada  dois ou mais pilares;
  corrida    parede ao longo de L com carga em kN/m; continua = true modela só um trecho, com simetria nas pontas.
Pilares: dx, dy = centro do pilar a partir do centro da sapata, nos eixos dela (antes da rotação); a em x, b em y.
"""
from __future__ import annotations

import copy
import json
import math

from .base import contrato_locacao as CL
from .base import entrada as EE
from . import viga as V

ErroEntrada, br, salvar = EE.ErroEntrada, EE.br, EE.salvar

# campo opcional "modelo_sapatas" do contrato
MODELO = {
    "fck_MPa": 25.0,          # Ecs da NBR 6118
    "gamma_concreto": 25.0,   # kN/m3
    "nu": 0.2,
    "fator_carga": 3.0,       # a fase Carga vai até fator x carga de serviço
    "passos": 30,             # mínimo de passos na fase Carga
    "malha": "medium",
    "refino": 0.25,           # CoarsenessFactor da superfície das sapatas (1 = sem refino)
    "refino_pilares": None,   # o mesmo nas áreas de pilar e parede; None = automático, conforme o lado de cada uma
}
REFINO_MIN = 0.035            # menor fator pedido no automático
REFINO_PLAXIS = 0.03125       # menor fator que o PLAXIS aceita (vai até 8; aqui, até 1)


TIPOS = ("isolada", "divisa", "associada", "corrida")


def _num(d, chave, onde, padrao=None):
    v = d.get(chave, padrao)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ErroEntrada(f"{onde}: falta ou está errado o campo {chave}")
    return float(v)


def _tipo(s, bruto):
    """Campos do tipo da sapata, lidos do contrato: tipo, pilares, viga e corrida."""
    n, tipo = s["nome"], bruto.get("tipo") or "isolada"
    if tipo not in TIPOS:
        raise ErroEntrada(f"{n}: tipo de sapata desconhecido: {tipo}")
    s.update(tipo=tipo, pilares=[], viga=None, corrida=None)
    if tipo == "corrida":
        c = bruto.get("corrida") or {}
        s["corrida"] = {"carga_kN_m": _num(c, "carga_kN_m", n), "parede": _num(c, "parede", n), "exc": _num(c, "exc", n, 0.0),
                        "continua": bool(c.get("continua"))}
        s["carga_kN"], s["B"] = s["corrida"]["carga_kN_m"] * s["L"], s["W"]
        s["pilares"] = [{"nome": "parede", "dx": 0.0, "dy": s["corrida"]["exc"], "a": s["L"], "b": s["corrida"]["parede"],
                         "carga_kN": s["carga_kN"]}]
    else:
        for i, p in enumerate(bruto.get("pilares") or []):
            onde = f"{n}, pilar {i + 1}"
            s["pilares"].append(dict({k: _num(p, k, onde) for k in ("dx", "dy", "a", "b", "carga_kN")},
                                     nome=str(p.get("nome") or f"P{i + 1}")))
        if s["pilares"] or tipo != "isolada":
            s["carga_kN"] = sum(p["carga_kN"] for p in s["pilares"])
        v = bruto.get("viga")
        if tipo == "divisa" and v and v.get("ate"):
            s["viga"] = {"ate": str(v["ate"]), "b": _num(v, "b", f"viga de {n}"), "h": _num(v, "h", f"viga de {n}"),
                         "cob": _num(v, "cob", f"viga de {n}", 0.04)}
    a = math.radians(s["rot_graus"])
    for p in s["pilares"]:
        p["x"] = s["x"] + p["dx"] * math.cos(a) - p["dy"] * math.sin(a)
        p["y"] = s["y"] + p["dx"] * math.sin(a) + p["dy"] * math.cos(a)
        p["cantos"] = [[p["x"] + u * math.cos(a) - v_ * math.sin(a), p["y"] + u * math.sin(a) + v_ * math.cos(a)]
                       for u, v_ in ((-p["a"] / 2, -p["b"] / 2), (p["a"] / 2, -p["b"] / 2), (p["a"] / 2, p["b"] / 2), (-p["a"] / 2, p["b"] / 2))]
    return s


def de_locacao(dados):
    """Contrato v1 (dicionário) -> (caso, avisos). Sem solo no contrato levanta ErroEntrada: não há solo de exemplo."""
    loc = CL.ler_dict(dados)
    if not loc.sapatas:
        raise ErroEntrada("não há sapatas na locação")
    if not loc.solo:
        raise ErroEntrada("falta o solo: preencha as camadas na aba Solo")
    avisos = list(loc.avisos)
    if loc.estacas:
        avisos.append(f"{len(loc.estacas)} estaca(s) da locação não entram: este programa só modela sapatas.")
    modelo = dict(MODELO)
    modelo.update({k: v for k, v in (dados.get("modelo_sapatas") or {}).items() if k in MODELO and v is not None})
    d = loc.dominio_sugerido
    return {
        "tipo": "sapatas", "id": EE._slug(loc.nome or "caso") + "_sapatas", "titulo": f"{loc.nome or 'Sapatas'}: sapatas",
        "nivel_agua": loc.solo["nivel_agua"], "camadas": copy.deepcopy(loc.solo["camadas"]),
        "sapatas": [_tipo({"nome": s.nome, "x": s.x, "y": s.y, "cz": s.cz, "L": s.L, "W": s.W, "d": s.d, "B": s.B,
                     "rot_graus": s.rot_graus, "cantos": [list(c) for c in s.cantos], "carga_kN": s.carga_kN,
                     "grupo": s.grupo, "x_global": s.x_global, "y_global": s.y_global}, bruto)
                    for s, bruto in zip(loc.sapatas, dados["sapatas"])],
        "modelo": modelo, "origem_global": list(loc.origem_global),
        "dominio": {k: getattr(d, k) for k in ("xmin", "xmax", "ymin", "ymax", "profundidade")} if d else None,
    }, avisos


def ler(caminho):
    """JSON do app de locação ou caso.json salvo por uma rodada. Devolve (caso, avisos)."""
    with open(caminho, encoding="utf-8-sig") as fh:
        dados = json.load(fh)
    if dados.get("tipo") == "sapatas" and "camadas" in dados:
        return dados, []
    return de_locacao(dados)


# ---------------------------------------------------------------------- geometria
def sobrepostas(a, b, tol=1e-3):
    """True se os dois quadriláteros convexos se sobrepõem em planta (eixos separadores); encostar não conta."""
    for P in (a, b):
        for i in range(4):
            (x1, y1), (x2, y2) = P[i], P[(i + 1) % 4]
            n = math.hypot(x2 - x1, y2 - y1)
            nx, ny = (y2 - y1) / n, (x1 - x2) / n
            pa, pb = [x * nx + y * ny for x, y in a], [x * nx + y * ny for x, y in b]
            if max(pa) <= min(pb) + tol or max(pb) <= min(pa) + tol:
                return False
    return True


def dentro(s, x, y, tol=0.01):
    """True se (x, y) está na sapata s."""
    a = math.radians(s["rot_graus"])
    dx, dy = x - s["x"], y - s["y"]
    return (abs(dx * math.cos(a) + dy * math.sin(a)) <= s["L"] / 2 + tol
            and abs(-dx * math.sin(a) + dy * math.cos(a)) <= s["W"] / 2 + tol)


def lado_ref(s):
    """Lado que comanda o tamanho do modelo. Na corrida, 1,5 × a largura: o bulbo de tensões vai mais fundo que o da
    quadrada, mas não cresce com o comprimento."""
    return min(1.5 * s["W"], max(s["L"], s["W"])) if s.get("tipo") == "corrida" else max(s["L"], s["W"])


def trecho(caso):
    """Sapatas corridas contínuas: (eixo, início, fim) do trecho modelado, ou None. As pontas do modelo coincidem com as da
    sapata: o contorno padrão do PLAXIS ali (só o deslocamento normal preso) é o de um plano de simetria."""
    ct = [s for s in caso["sapatas"] if s.get("corrida") and s["corrida"]["continua"]]
    if not ct:
        return None
    if len(ct) < len(caso["sapatas"]):
        raise ErroEntrada("um trecho de sapata corrida contínua não pode ficar no mesmo modelo que outros tipos; "
                          "modele a corrida com o comprimento real ou separe os arquivos")
    faixas = []
    for s in ct:
        q = s["rot_graus"] / 90
        if abs(q - round(q)) > 1e-4:
            raise ErroEntrada(f"{s['nome']}: para modelar só um trecho, a rotação precisa ser 0 ou 90°")
        i = round(q) % 2
        vs = [c[i] for c in s["cantos"]]
        faixas.append(("xy"[i], min(vs), max(vs)))
    e, a, b = faixas[0]
    if any(f[0] != e or abs(f[1] - a) > 0.01 or abs(f[2] - b) > 0.01 for f in faixas):
        raise ErroEntrada("os trechos de sapata corrida contínua precisam ser paralelos e começar e terminar juntos")
    return e, a, b


def dominio(caso):
    dom, t = _dominio(caso), trecho(caso)
    if t:
        dom[t[0] + "min"], dom[t[0] + "max"] = t[1], t[2]
    return dom


def _dominio(caso):
    """O do app (sugerido ou digitado lá); sem ele, folga = máx(3 x maior lado, 5 m) e fundo = 4 x maior lado abaixo
    da sapata mais funda, a mesma regra de interface_plaxis3d/index.html."""
    if caso.get("dominio"):
        return dict(caso["dominio"])
    lado = max(lado_ref(s) for s in caso["sapatas"])
    folga = max(3 * lado, 5.0)
    xs, ys = zip(*[c for s in caso["sapatas"] for c in s["cantos"]])
    return {"xmin": min(xs) - folga, "xmax": max(xs) + folga, "ymin": min(ys) - folga, "ymax": max(ys) + folga,
            "profundidade": math.ceil(max(max(-s["cz"] for s in caso["sapatas"]) + 4 * lado, 5.0))}


# ---------------------------------------------------------------------- malha
def elemento_global(caso, dom):
    """Tamanho de elemento que o PLAXIS pede com CoarsenessFactor 1 (m): fator da malha × diagonal do modelo. Confere com o
    data.mesher3d.log das rodadas reais (2,294 m na associada e 1,444 m na divisa)."""
    return EE.PRESETS_MALHA[caso["modelo"]["malha"]] * math.sqrt(
        (dom["xmax"] - dom["xmin"]) ** 2 + (dom["ymax"] - dom["ymin"]) ** 2 + dom["profundidade"] ** 2)


def refino_area(caso, dom, p):
    """CoarsenessFactor da área de um pilar ou parede: o informado ou, no automático, o que dá 1/3 do menor lado."""
    m = caso["modelo"]
    f = m["refino_pilares"] or max(REFINO_MIN, min(m["refino"], min(p["a"], p["b"]) / 3 / elemento_global(caso, dom)))
    return round(f, 4)


def elemento_lido(nos, a, b):
    """Tamanho médio de elemento (m) numa área a × b com `nos` nós: com triângulos de 6 nós, nós = (2a/h + 1)(2b/h + 1)."""
    if nos < 9:
        return max(a, b)
    k = 4 * a * b
    return k / (math.sqrt((a + b) ** 2 + k * (nos - 1)) - (a + b))


# ---------------------------------------------------------------------- conferências e derivados
def conferir(caso, dom):
    P, m, sap = [], caso["modelo"], caso["sapatas"]
    for c in caso["camadas"]:
        P += [f"camada {c['nome']}: {x}" for x in CL.problemas_camada(c, exige_estaca=False)]
    for k, v in m.items():
        if k == "refino_pilares" and v is None:
            continue
        if k != "malha" and (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)):
            P.append(f"{k} não é número")
    if P:
        raise ErroEntrada("; ".join(P))
    if m["malha"] not in EE.PRESETS_MALHA:
        P.append(f"malha desconhecida: {m['malha']}")
    if not 10 <= m["fck_MPa"] <= 50:
        P.append("fck precisa ficar entre 10 e 50 MPa")
    if m["fator_carga"] < 1:
        P.append("o fator nas cargas precisa ser >= 1")
    if m["passos"] < 1 or not 0 <= m["nu"] < 0.5 or m["gamma_concreto"] <= 0:
        P.append("passos >= 1, Poisson do concreto entre 0 e 0,5 e peso do concreto > 0")
    for k, nome in (("refino", "refino nas sapatas"), ("refino_pilares", "refino nos pilares")):
        if m[k] is not None and not REFINO_PLAXIS <= m[k] <= 1:
            P.append(f"{nome}: o PLAXIS aceita de 0,03125 (mais fino) a 1 (sem refino)")
    nomes = [s["nome"] for s in sap]
    for n in sorted({n for n in nomes if nomes.count(n) > 1}):
        P.append(f"nome de sapata repetido: {n}")
    for s in sap:
        if s["cz"] > 0:
            P.append(f"{s['nome']}: plano acima do terreno (z > 0)")
        if s["cz"] <= -dom["profundidade"]:
            P.append(f"{s['nome']}: abaixo do fundo do modelo")
        if s["carga_kN"] < 0:
            P.append(f"{s['nome']}: carga negativa (só compressão, positiva para baixo)")
        f = 1e-3 if trecho(caso) else -1e-9
        if any(not (dom["xmin"] - f <= x <= dom["xmax"] + f and dom["ymin"] - f <= y <= dom["ymax"] + f) for x, y in s["cantos"]):
            P.append(f"{s['nome']}: fora do domínio")
    if not any(s["carga_kN"] > 0 for s in sap):
        P.append("nenhuma sapata tem carga; preencha a coluna Carga na tabela")
    por = {s["nome"]: s for s in sap}
    for s in sap:
        n, pils = s["nome"], s.get("pilares") or []
        if s.get("tipo") == "divisa" and len(pils) != 1:
            P.append(f"{n}: a sapata de divisa precisa de um pilar")
        if s.get("tipo", "isolada") == "isolada" and len(pils) > 1:
            P.append(f"{n}: a sapata isolada tem um pilar só; com dois ou mais, use o tipo associada")
        if s.get("tipo") == "associada" and len(pils) < 2:
            P.append(f"{n}: a sapata associada precisa de dois ou mais pilares")
        for p in pils:
            q = "parede" if s["tipo"] == "corrida" else f"pilar {p['nome']}"
            if p["a"] <= 0 or p["b"] <= 0:
                P.append(f"{n}, {q}: as dimensões precisam ser maiores que zero")
            elif abs(p["dx"]) + p["a"] / 2 > s["L"] / 2 + 1e-3 or abs(p["dy"]) + p["b"] / 2 > s["W"] / 2 + 1e-3:
                P.append(f"{n}, {q}: sai da base da sapata")
            if p["carga_kN"] < 0:
                P.append(f"{n}, {q}: carga negativa (só compressão, positiva para baixo)")
        for i, p in enumerate(pils):
            if any(min(p["a"], p["b"], q["a"], q["b"]) > 0 and sobrepostas(p["cantos"], q["cantos"]) for q in pils[i + 1:]):
                P.append(f"{n}: há pilares sobrepostos")
        v = s.get("viga")
        if v:
            o = por.get(v["ate"])
            if o is None or o is s:
                P.append(f"{n}: a viga de equilíbrio vai até {v['ate']}, que não é outra sapata da planta")
            elif abs(o["cz"] - s["cz"]) >= 0.05:
                P.append(f"{n} e {o['nome']}: a viga de equilíbrio pede as duas bases na mesma cota")
            if not (0.1 <= v["b"] <= 2 and 0.2 <= v["h"] <= 3 and 0.02 <= v["cob"] <= 0.1):
                P.append(f"viga de {n}: b entre 0,1 e 2 m, h entre 0,2 e 3 m e cobrimento entre 2 e 10 cm")
    for i, a in enumerate(sap):
        for b in sap[i + 1:]:
            if abs(a["cz"] - b["cz"]) < 0.05 and sobrepostas(a["cantos"], b["cantos"]):
                P.append(f"{a['nome']} e {b['nome']} se sobrepõem")
    if P:
        raise ErroEntrada("; ".join(P))


def pilar_interno(o, p1):
    """Pilar da sapata o em que a viga termina: o mais próximo de p1. Sem pilares definidos, o centro da sapata."""
    if o.get("pilares") and o["tipo"] != "corrida":
        return min(o["pilares"], key=lambda p: math.hypot(p["x"] - p1["x"], p["y"] - p1["y"]))
    return {"nome": o["nome"], "x": o["x"], "y": o["y"], "a": 0.0, "b": 0.0, "carga_kN": o["carga_kN"]}


def vigas(caso, cams):
    """Vigas de equilíbrio: geometria e material para o modelo, redistribuição por estática e armadura preliminar."""
    m, por, out = caso["modelo"], {s["nome"]: s for s in caso["sapatas"]}, []
    for s in caso["sapatas"]:
        v = s.get("viga")
        if not v:
            continue
        p1, o = s["pilares"][0], por[v["ate"]]
        p2 = pilar_interno(o, p1)
        nome = f"{s['nome']}–{o['nome']}"
        try:
            r = V.redistribuicao(p1, p2, (s["x"], s["y"]), s["L"], s["W"], s["rot_graus"])
        except ValueError as e:
            raise ErroEntrada(f"viga {nome}: {e}") from None
        g = peso_liquido({"d": v["h"], "cz": s["cz"]}, cams, caso["nivel_agua"], m["gamma_concreto"])
        out.append(dict(r, nome=nome, de=s["nome"], ate=o["nome"], b=v["b"], h=v["h"], cob=v["cob"], z=s["cz"],
                        p1=[p1["x"], p1["y"]], p2=[p2["x"], p2["y"]], gamma=round(g, 3), A=v["b"] * v["h"],
                        I=v["b"] * v["h"] ** 3 / 12, area1=s["L"] * s["W"], encadeada=bool(o.get("viga")),
                        armadura=V.dimensionar(r["M"], r["V"], v["b"], v["h"], v["cob"], m["fck_MPa"])))
    return out


def centro_de_carga(s):
    """(ex, ey) da resultante dos pilares a partir do centro da sapata, nos eixos dela."""
    F = sum(p["carga_kN"] for p in s.get("pilares") or [])
    if not F:
        return 0.0, 0.0
    return tuple(sum(p["carga_kN"] * p[k] for p in s["pilares"]) / F for k in ("dx", "dy"))


def peso_liquido(s, cams, na, gamma_concreto):
    """γ da placa. O volume da sapata enterrada continua ocupado pelo solo no modelo, então o peso desse solo é
    descontado (Bentley, "Considerations for modelling a thick slab as a plate")."""
    t = min(s["d"], -s["cz"])
    if t <= 0:
        return gamma_concreto
    return max(gamma_concreto - EE.gamma_medio_solo(cams, s["cz"] + t, s["cz"], na) * t / s["d"], 0.0)


def avisos(caso, dom, vs=()):
    A = EE.avisos(dict(caso, estacas=[]), dom, [], [])
    chave = ("nome", "espessura", "E", "c", "phi")
    exemplo = [tuple(c[k] for k in chave) for c in EE.PADRAO["camadas"]]
    if any(tuple(c.get(k) for k in chave) in exemplo for c in caso["camadas"]):
        A.insert(0, "SOLO DE EXEMPLO: há camada com os valores de exemplo do app; o resultado não serve para projeto.")
    sap = caso["sapatas"]
    sem = [s["nome"] for s in sap if not s["carga_kN"]]
    if sem:
        A.append(f"sem carga, entram só com o peso próprio: {', '.join(sem[:10])}{'…' if len(sem) > 10 else ''}.")
    sem = [s["nome"] for s in sap if s["carga_kN"] and not s.get("pilares")]
    if sem:
        A.append(f"sem a seção do pilar, a carga entra em toda a base: |M11| e |M22| não servem para a armadura de {', '.join(sem[:10])}{'…' if len(sem) > 10 else ''}.")
    t = trecho(caso)
    if t:
        A.append(f"sapata corrida contínua: o modelo tem só um trecho de {br(t[2] - t[1])} m, com simetria nas pontas. As cargas "
                 "em kN são as desse trecho.")
    for v in vs:
        if v["transversal"] > 0.05:
            A.append(f"viga {v['nome']}: passa a {br(v['transversal'])} m do centro da sapata de divisa; ela não equilibra essa "
                     "excentricidade, que fica para a sapata.")
        if v["dP"] > v["P2"]:
            A.append(f"viga {v['nome']}: o alívio ({br(v['dP'], 0)} kN) é maior que a carga do pilar interno; a sapata dele tende a levantar.")
        if v["encadeada"]:
            A.append(f"viga {v['nome']}: {v['ate']} também tem viga de equilíbrio; a redistribuição por estática trata cada viga "
                     "sozinha, então vale o resultado do PLAXIS.")
        if not v["armadura"]["ok"]:
            A.append(f"viga {v['nome']}: " + "; ".join(v["armadura"]["problemas"]) + ".")
    for s in sap:
        ex, ey = centro_de_carga(s)
        k = 6 * (abs(ex) / s["L"] + abs(ey) / s["W"])
        if s.get("tipo") == "divisa" and not s["viga"]:
            A.append(f"{s['nome']}: sapata de divisa sem viga de equilíbrio; a excentricidade fica toda para o solo"
                     + (", e parte da base perde o contato." if k > 1 else "."))
        elif k > 0.3 and not s.get("viga"):
            A.append(f"{s['nome']}: a resultante das cargas passa a {br(math.hypot(ex, ey))} m do centro da base"
                     + (", fora do núcleo central: parte da base perde o contato." if k > 1 else "; ajuste a posição ou os lados para centrar."))
    for s in sap:
        lado = lado_ref(s)
        if dom["profundidade"] + s["cz"] < 2.99 * lado:
            A.append(f"{s['nome']}: menos de 3 × o maior lado até o fundo do modelo; o recalque sai menor que o real.")
        livres = [e for e in "xy" if not t or e != t[0]]
        borda = min(min(c["xy".index(e)] - dom[e + "min"], dom[e + "max"] - c["xy".index(e)]) for c in s["cantos"] for e in livres)
        if borda < 1.99 * lado:
            A.append(f"{s['nome']}: borda do modelo a {br(borda)} m, menos de 2 × o maior lado; ela pode influenciar o resultado.")
    if any(s["cz"] < 0 for s in sap):
        A.append("sapatas enterradas: o solo acima da base fica no lugar, como reaterro igual ao terreno; a escavação não é simulada.")
    perto = []
    for i, a in enumerate(sap):
        for b in sap[i + 1:]:
            if abs(a["cz"] - b["cz"]) >= 0.05 and sobrepostas(a["cantos"], b["cantos"]):
                A.append(f"{a['nome']} e {b['nome']} se sobrepõem em planta, em cotas diferentes; confira.")
            if math.hypot(a["x"] - b["x"], a["y"] - b["y"]) < 2 * (max(a["L"], a["W"]) + max(b["L"], b["W"])) / 2:
                perto.append(f"{a['nome']}–{b['nome']}")
    if perto:
        A.append(f"sapatas próximas, com efeito de grupo no recalque ({', '.join(perto[:5])}{'…' if len(perto) > 5 else ''}): "
                 "confira se a profundidade do modelo basta.")
    if caso["modelo"]["refino"] > 0.5:
        A.append("refino acima de 0,5: malha grossa sob as sapatas superestima a capacidade de carga.")
    grossas = [f"{s['nome']} {p['nome']}" for s in sap for p in s.get("pilares") or [] if p["carga_kN"] > 0
               and refino_area(caso, dom, p) * elemento_global(caso, dom) > 0.5 * min(p["a"], p["b"]) * 1.001]
    if grossas:
        A.append(f"malha grossa na área de carga de {', '.join(grossas[:8])}{'…' if len(grossas) > 8 else ''}: o elemento pedido passa "
                 "da metade do lado, e os momentos na placa e o cortante da viga junto ao pilar ficam sem conferência. "
                 + ("Diminua o refino nos pilares ou deixe em branco (automático)." if caso["modelo"]["refino_pilares"]
                    else "Escolha uma malha mais fina."))
    if len(sap) > 20:
        A.append("mais de 20 sapatas: a curva carga × recalque sai só para as 20 primeiras.")
    return A


def derivados(caso):
    """Tudo o que o modelo precisa e não é entrada direta. Levanta ErroEntrada nos erros graves."""
    dom = dominio(caso)
    conferir(caso, dom)
    m = caso["modelo"]
    cams = EE.camadas_com_cotas(caso, dom["profundidade"])
    E, mats, sap = EE.E_nbr6118(m["fck_MPa"]), {}, []
    vs = vigas(caso, cams)
    for s in caso["sapatas"]:
        g = round(peso_liquido(s, cams, caso["nivel_agua"], m["gamma_concreto"]), 3)
        nome = mats.setdefault((s["d"], g), f"Sapata_{len(mats) + 1}")
        area, F = s["L"] * s["W"], s["carga_kN"] * m["fator_carga"]
        # onde a carga entra: a área de cada pilar ou parede ou, sem eles, a base toda
        onde = [dict(p, refino=refino_area(caso, dom, p), F=p["carga_kN"] * m["fator_carga"], q=p["carga_kN"] * m["fator_carga"] / (p["a"] * p["b"]))
                for p in s.get("pilares") or []]
        sap.append(dict(s, area=area, F=F, q=F / area, q_servico=s["carga_kN"] / area, material=nome, pilares=onde))
    return {"dominio": dom, "camadas": cams, "E": E, "sapatas": sap, "vigas": vs, "fator_malha": EE.PRESETS_MALHA[m["malha"]],
            "materiais": [{"nome": n, "d": d, "gamma": g, "E": E, "nu": m["nu"]} for (d, g), n in mats.items()],
            "avisos": avisos(caso, dom, vs)}


def resumo(caso, der):
    d, m = der["dominio"], caso["modelo"]
    L = [f"Caso: {caso['id']}   ({len(der['sapatas'])} sapatas)",
         f"Domínio: x {br(d['xmin'])} a {br(d['xmax'])}, y {br(d['ymin'])} a {br(d['ymax'])}, profundidade "
         f"{br(d['profundidade'])} m;  NA em z = {br(caso['nivel_agua'])} m",
         f"Malha {m['malha']} ({br(der['fator_malha'], 3)}), refino nas sapatas {br(m['refino'], 3)}"
         + (f", nas áreas de pilar e parede {', '.join(br(f, 3) for f in fs)}" if (fs := sorted({p["refino"] for s in der["sapatas"] for p in s["pilares"]})) else ""),
         "Camadas:"]
    for c in der["camadas"]:
        L.append(f"  {c['nome'][:22]:<22} z {br(c['z_topo'])} a {br(c['z_base'])}  γ {br(c['gamma_unsat'], 1)}/"
                 f"{br(c['gamma_sat'], 1)}")
        L.append("      " + EE.txt_camada(c))
    L.append(f"Sapatas como placa elástica: E = Ecs (NBR 6118:2014, 8.2.8) com fck = {br(m['fck_MPa'], 0)} MPa e "
             f"αE = 1,0: {br(der['E'] / 1000, 0)} MPa")
    L += [f"  {x['nome']}: d {br(x['d'])} m, γ {br(x['gamma'])} kN/m³ (concreto menos o solo que a placa ocupa)" for x in der["materiais"]]
    L.append(f"  {'nome':<8}{'x':>9}{'y':>9}{'base z':>8}{'L':>7}{'W':>7}{'rot':>6}{'carga kN':>10}{'tensão kPa':>12}  material")
    for s in der["sapatas"]:
        L.append(f"  {s['nome'][:7]:<8}{br(s['x']):>9}{br(s['y']):>9}{br(s['cz']):>8}{br(s['L']):>7}{br(s['W']):>7}"
                 f"{br(s['rot_graus'], 1):>6}{br(s['carga_kN'], 1):>10}{br(s['q_servico'], 1):>12}  {s['material']}"
                 + ("" if s.get("tipo", "isolada") == "isolada" else f"  {s['tipo']}"))
        if s.get("tipo") == "corrida":
            c = s["corrida"]
            L.append(f"      parede de {br(c['parede'])} m, {br(c['carga_kN_m'], 1)} kN/m"
                     + (f", a {br(c['exc'])} m do eixo" if c["exc"] else "") + (", trecho de uma sapata contínua" if c["continua"] else ""))
        else:
            L += [f"      pilar {p['nome']}: {br(p['a'])} × {br(p['b'])} m em ({br(p['x'])}; {br(p['y'])}), {br(p['carga_kN'], 1)} kN"
                  for p in s["pilares"]]
    for v in der["vigas"]:
        a = v["armadura"]
        L += [f"Viga de equilíbrio {v['nome']}: {br(v['b'])} × {br(v['h'])} m, vão {br(v['vao'])} m, excentricidade {br(v['e'])} m",
              f"  Redistribuição por estática, em serviço: pilar de divisa {br(v['P1'], 0)} kN -> reação na sapata {br(v['R1'], 0)} kN "
              f"({br(v['R1'] / v['area1'], 0)} kPa); alívio no pilar interno {br(v['dP'], 0)} kN ({br(v['P2'], 0)} -> {br(v['R2'], 0)} kN)",
              f"  Esforços por estática, em serviço: M = {br(v['M'], 0)} kNm (tração em cima), V = {br(v['V'], 0)} kN",
              f"  Armadura preliminar (NBR 6118, CA-50, γf = 1,4): {V.txt_armadura(a)}"]
    L.append(f"Fase Carga: até {br(m['fator_carga'])} × a carga de serviço, em pelo menos {int(m['passos'])} passos; total de "
             f"serviço {br(sum(s['carga_kN'] for s in der['sapatas']), 0)} kN")
    if der["avisos"]:
        L += ["Avisos:"] + ["  - " + a for a in der["avisos"]]
    return "\n".join(L)
