"""Memória de cálculo da sapata (ABNT): dados, critérios, passo a passo e conferência no GEO5."""
from __future__ import annotations

import math
import time
from pathlib import Path

from . import formas
from .caso import GAMMA_W, SEM_AGUA
from .croquis import br
from .documento import Documento, para_docx, para_html, para_latex, para_pdf

FRENTE = {"passive": "empuxo passivo", "at rest": "empuxo em repouso", "1/3 pass., 2/3 at rest": "1/3 do passivo e 2/3 do repouso (0,3 e 0,7 na conta, como no GEO5)",
          "1/2 pass., 1/2 at rest": "metade do passivo e metade do repouso", "2/3 pass., 1/3 at rest": "2/3 do passivo e 1/3 do repouso (0,7 e 0,3 na conta, como no GEO5)",
          "not considered": "não considerada"}
GEOST = {"from original ground": "a partir do terreno original", "from finished grade": "a partir do terreno acabado", "not considered": "não descontada"}
VERIF = {"capacidade": "Capacidade de carga vertical", "deslizamento": "Capacidade horizontal (deslizamento)", "excentricidade": "Excentricidade relativa",
         "recalque": "Recalque", "rotacao": "Rotação", "flexao": "Armadura longitudinal", "puncao": "Punção"}
NBR6118 = "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 6118**: projeto de estruturas de concreto. Rio de Janeiro: ABNT, 2023."
REFS = [NBR6118,
        "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 6122**: projeto e execução de fundações. Rio de Janeiro: ABNT, 2022.",
        "FINE SPOL. S R. O. **GEO5 2024**: online help. Praha: Fine, 2024. Disponível em: https://www.finesoftware.eu/help/geo5/en/."]
VESIC = ("VESIĆ, A. S. Bearing capacity of shallow foundations. In: WINTERKORN, H. F.; FANG, H. Y. (ed.). **Foundation engineering handbook**. "
         "New York: Van Nostrand Reinhold, 1975. p. 121-147.")


def tx(v, casas=2):
    if math.isinf(v):
        return r"\infty"
    return f"{v:.{casas}f}".replace(".", "{,}")


def p_(v, casas=2):
    """Número com parênteses quando negativo, para dentro de equação."""
    return f"({tx(v, casas)})" if v < 0 else tx(v, casas)


def ok(b):
    return "atende" if b else "não atende"


def fs(v):
    return "sem força" if math.isinf(v) else br(v)


def _linhas(c, r):
    v = r["verificacoes"]
    fx = r["critica_c"]["conc"]["flexao"]
    pu = r["critica_p"]["conc"]["puncao"]
    val = {"capacidade": ("FS = " + br(r["FS_v"]), "≥ " + br(c["FS_v"])), "deslizamento": ("FS = " + fs(r["FS_h"]), "≥ " + br(c["FS_h"])),
           "excentricidade": (br(r["e_rel"], 3), "≤ " + br(c["e_adm"], 3)), "recalque": (br(r["s"], 1) + " mm", "≤ " + br(c["s_max"] or 0, 1) + " mm"),
           "rotacao": (br(r["rot"]) + " mm/m", "≤ " + br(c["rot_max"] or 0) + " mm/m"),
           "flexao": ("Md/MRd = " + br(max(f["razao"] for f in fx.values())), "≤ 1,00 e armadura mínima"),
           "puncao": ("τSd/τRd = " + br(pu["razao"]), "≤ 1,00")}
    return [[VERIF[k], *val[k], ok(v[k])] for k in VERIF if k in v and val[k]]


def _dados(d, c, r, figs):
    g, m, F = c["geometria"], r["modelo"], formas.FORMAS[c["geometria"]["forma"]]
    d.h(1, "Dados")
    d.h(2, "Sapata")
    d.p(f"Tipo: {F['nome'].lower()} (quadro Foundation do GEO5: {F['geo5']}). A origem dos eixos é o centro da base; em planta, +y aponta para baixo, como no GEO5.")
    nomes = [k for k in formas.ROTULOS if k in g]
    d.tab(["Dimensão", "Valor (m)"], [[formas.ROTULOS[k].replace(" (m)", ""), br(g[k])] for k in nomes]
          + [["hz: profundidade do fundo a partir do terreno original", br(c["hz"])], ["d: profundidade do fundo a partir do terreno acabado", br(c["d"])]],
          (f"Terreno acabado com inclinação s1 = {br(c['s1'])}°; fundo com inclinação s2 = {br(c['s2'])}°." if c["s1"] or c["s2"] else "Terreno e fundo horizontais."),
          "Dimensões da sapata")
    d.img(figs.get("corte"), "Corte da sapata e do solo (cotas em metros)")
    d.img(figs.get("planta"), "Planta da sapata e sentido dos eixos (cotas em metros)")
    d.img(figs.get("3d"), "Vista 3D, com o solo cortado no plano do pilar")
    d.h(2, "Solo e água")
    d.tab(["Camada", "z (m)", "γ (kN/m³)", "γsat (kN/m³)", "φ′ (°)", "c′ (kPa)", "Edef (MPa)", "ν", "Eoed (MPa)"],
          [[cm["nome"], br(cm["z_topo"]) + (" a " + br(cm["z_base"]) if cm["z_base"] < 1e8 else " em diante"), br(cm["gamma"]), br(cm["gamma_sat"]), br(cm["phi"], 1),
            br(cm["c"], 1), br(cm["Edef"], 1), br(cm["nu"]), br(cm["Eoed"], 1)] for cm in c["camadas"]],
          "z: profundidade a partir do terreno original; Edef: módulo de deformação; ν: coeficiente de Poisson; Eoed = Edef/β, com β = 1 − 2ν²/(1 − ν).", "Camadas de solo")
    d.lista([f"Nível d'água (GWT) a {br(c['na'])} m do terreno original." if c["na"] < SEM_AGUA else "Sem nível d'água.",
             f"Camada incompressível (Incompressible subsoil) a {br(c['nip'])} m do terreno original." if c["nip"] < SEM_AGUA else "Sem camada incompressível.",
             f"Terra sobre a sapata (Overburden): γ = {br(c['gama_reaterro'])} kN/m³."])
    d.h(2, "Cargas")
    un = "/m" if m["strip"] else ""
    d.tab(["Carga", "Tipo", f"N (kN{un})", f"Mx (kN·m{un})", f"My (kN·m{un})", f"Hx (kN{un})", f"Hy (kN{un})"],
          [[q["nome"], "cálculo (Design)" if q["tipo"] == "design" else "serviço (Service)"] + [br(q[k]) for k in ("N", "Mx", "My", "Hx", "Hy")] for q in c["cargas"]],
          "Cargas no topo da sapata, no eixo do pilar. Cargas Design entram na capacidade e no concreto; cargas Service, no recalque.", "Cargas")
    mt = c["material"]
    d.h(2, "Concreto e aço")
    d.p(f"Concreto com fck = {br(mt['fck'], 0)} MPa e peso específico de {br(mt['gama_conc'])} kN/m³; aço com fyk = {br(mt['fyk'], 0)} MPa. "
        f"Coeficientes: γc = {br(mt['gama_c'])}, γs = {br(mt['gama_s'])} e γf = {br(mt['gama_f'])} sobre os esforços da sapata.")


def _criterios(d, c):
    d.h(1, "Critérios")
    d.lista([f"Capacidade de carga: {'Vesić (1975)' if c['metodo'] == 'Vesic' else 'solução usual do GEO5 (Standard approach), com fatores de Brinch Hansen'}, com área efetiva retangular.",
             "Perfil com mais de uma camada: solo equivalente pela superfície de ruptura de Prandtl (φ e c ponderados pelo comprimento; γ, pela área).",
             f"Resistência da terra na lateral da sapata (Earth resistance): {FRENTE[c['frente']]}.",
             f"Tensão geostática no fundo (Initial in-situ stress): {GEOST[c['geost']]}.",
             "Recalque com módulo oedométrico e tensões de Boussinesq."
             + (f" A zona de influência termina onde o acréscimo cai a {br(c['pct'], 1)} % da tensão geostática." if c["zona"] == "percentage"
                else " A zona de influência é dada pela resistência estrutural do solo (coeficiente m)."),
             "Armadura e punção pela NBR 6118."])
    d.tab(["Critério", "Limite"], [["FS da capacidade de carga vertical (SFv)", "≥ " + br(c["FS_v"])], ["FS da capacidade horizontal (SFh)", "≥ " + br(c["FS_h"])],
                                   ["Excentricidade relativa", "≤ " + br(c["e_adm"], 3)], ["Recalque", f"≤ {br(c['s_max'], 1)} mm" if c["s_max"] else "sem limite informado"],
                                   ["Rotação", f"≤ {br(c['rot_max'])} mm/m" if c["rot_max"] else "sem limite informado"]], "Valores dos dados de entrada.", "Limites exigidos")


def _base(d, c, r, figs):
    m, pm, b, t = r["modelo"], r["perm"], r["critica_v"], r["modelo"]["t"]
    q = b["carga"]
    d.h(1, "Cargas no fundo da sapata")
    d.p(f"Peso da sapata: volume de {br(pm['V_conc'], 3)} m³. Terra sobre ela: volume de {br(pm['V_terra'], 3)} m³."
        + (f" O fundo fica {br(pm['hw'])} m abaixo do nível d'água; o empuxo da água nessa altura está descontado." if pm["hw"] else ""))
    d.eq(rf"G={tx(pm['G'])}\ kN\qquad Z={tx(pm['Z'])}\ kN")
    d.p(f"Caso de carga “{q['nome']}”, a de menor fator de segurança na capacidade vertical:")
    d.eq(rf"V=N+G+Z={tx(q['N'])}+{tx(pm['G'])}+{tx(pm['Z'])}={tx(b['V'])}\ kN")
    ex = (rf"+{tx(q['N'])}\cdot{p_(m['px'], 3)}" if m["px"] else "") + (rf"+{p_(pm['Mx'])}" if abs(pm["Mx"]) > 5e-3 else "")
    ey = (rf"+{tx(q['N'])}\cdot{p_(m['py'], 3)}" if m["py"] else "") + (rf"+{p_(pm['My'])}" if abs(pm["My"]) > 5e-3 else "")
    d.eq(rf"e_x=\frac{{-M_y+H_x\,t}}{{V}}=\frac{{-{p_(q['My'])}+{p_(q['Hx'])}\cdot{tx(t)}{ex}}}{{{tx(b['V'])}}}={tx(b['ex'], 3)}\ m")
    if not m["strip"]:
        d.eq(rf"e_y=\frac{{M_x+H_y\,t}}{{V}}=\frac{{{p_(q['Mx'])}+{p_(q['Hy'])}\cdot{tx(t)}{ey}}}{{{tx(b['V'])}}}={tx(b['ey'], 3)}\ m")
    if ex or ey:
        d.p("As parcelas a mais são o momento de N pela distância do pilar ao centro da base e o do peso da sapata e da terra, quando o centro deles não coincide com o da base.")
    d.tab(["Carga", "V (kN)", "H (kN)", "ex (m)", "ey (m)", "ex/x", "ey/y", "et"],
          [[k["nome"], br(k["V"]), br(k["H"]), br(k["ex"], 3), br(k["ey"], 3), br(k["rx"], 3), br(k["ry"], 3), br(k["rt"], 3)] for k in r["bases"]],
          "et = √((ex/x)² + (ey/y)²).", "Resultantes no fundo da sapata")
    d.p(f"Excentricidade relativa máxima {br(r['e_rel'], 3)}; limite {br(c['e_adm'], 3)}: **{ok(r['verificacoes']['excentricidade'])}**.")


def _capacidade(d, c, r, figs):
    m, b = r["modelo"], r["critica_v"]
    k = b["cap"]
    h = k["hom"]
    d.h(1, "Capacidade de carga")
    d.h(2, "Área efetiva e tensão de contato")
    if m["circular"]:
        lado = math.sqrt(m["area"])
        d.p(f"Base circular: usa-se o quadrado de mesma área, de lado {br(lado, 3)} m, como no GEO5.")
        d.eq(rf"b_{{ef}}={tx(lado, 3)}-2\cdot{tx(math.hypot(b['ex'], b['ey']), 3)}={tx(k['bx'], 3)}\ m\qquad l_{{ef}}={tx(k['by'], 3)}\ m")
    else:
        d.eq(rf"x_{{ef}}=x-2\,|e_x|={tx(m['X'])}-2\cdot{tx(abs(b['ex']), 3)}={tx(k['bx'], 3)}\ m")
        if not m["strip"]:
            d.eq(rf"y_{{ef}}=y-2\,|e_y|={tx(m['Y'])}-2\cdot{tx(abs(b['ey']), 3)}={tx(k['by'], 3)}\ m")
    d.eq(rf"\sigma=\frac{{V}}{{A_{{ef}}}}=\frac{{{tx(b['V'])}}}{{{tx(k['Aef'], 3)}}}={tx(k['sigma'])}\ kPa")
    d.img(figs.get("base"), "Área efetiva (hachura) e ponto de aplicação da resultante V")
    d.h(2, "Solo equivalente")
    if h["partes"]:
        d.p(f"A superfície de ruptura desce {br(h['ds'])} m abaixo do fundo e corta mais de uma camada ou o nível d'água. Ela é traçada com a largura total da base, como no GEO5.")
        d.tab(["Trecho", "z abaixo do fundo (m)", "Comprimento (m)", "Área (m²)"],
              [[p["nome"], br(p["z0"]) + (" a " + br(p["z1"]) if p["z1"] < 1e8 else " em diante"), br(p["L"], 3), br(p["A"], 3)] for p in h["partes"]], titulo="Trechos da superfície de Prandtl")
    else:
        d.p(f"O solo sob a base é único até {br(h['ds'])} m abaixo do fundo, a profundidade da superfície de ruptura.")
    d.eq(rf"\varphi={tx(h['phi'])}^\circ\qquad c={tx(h['c'])}\ kPa\qquad \gamma={tx(h['gama'])}\ kN/m^3")
    d.h(2, "Tensão de ruptura")
    d.eq(r"R=c\,N_c\,s_c\,d_c\,i_c\,b_c\,g_c+q_0\,N_q\,s_q\,d_q\,i_q\,b_q\,g_q+\gamma\,\frac{b}{2}\,N_\gamma\,s_\gamma\,d_\gamma\,i_\gamma\,b_\gamma\,g_\gamma")
    d.eq(rf"N_q=\tan^2\left(45^\circ+\frac{{\varphi}}{{2}}\right)e^{{\pi\tan\varphi}}={tx(k['Nq'])}\qquad N_c=\frac{{N_q-1}}{{\tan\varphi}}={tx(k['Nc'])}" if h["phi"] else r"N_q=1\qquad N_c=2+\pi")
    d.eq((r"N_\gamma=2\,(N_q+1)\tan\varphi" if c["metodo"] == "Vesic" else r"N_\gamma=1{,}5\,(N_q-1)\tan\varphi") + f"={tx(k['Ng'])}")
    d.p(f"Largura efetiva b = {br(k['bef'], 3)} m, comprimento " + ("da sapata corrida" if m["strip"] else "efetivo") + f" l = {br(k['lef'], 3)} m e sobrecarga no nível do fundo q0 = {br(k['q0'])} kPa.")
    rot = (("s", "Forma (s)"), ("d", "Profundidade (d)"), ("i", "Carga inclinada (i)"), ("b", "Fundo inclinado (b)"), ("g", "Terreno inclinado (g)"))
    d.tab(["Fator", "Coesão (c)", "Sobrecarga (q)", "Peso (γ)"], [["Capacidade (N)", br(k["Nc"]), br(k["Nq"]), br(k["Ng"])]]
          + [[n, *(br(v, 3) for v in k[z])] for z, n in rot] + [["Parcela de R (kPa)", *(br(v) for v in k["termos"])]], titulo="Fatores da capacidade de carga")
    d.eq(rf"R={tx(k['termos'][0])}+{tx(k['termos'][1])}+{tx(k['termos'][2])}={tx(k['R'])}\ kPa")
    d.eq(rf"FS=\frac{{R}}{{\sigma}}=\frac{{{tx(k['R'])}}}{{{tx(k['sigma'])}}}={tx(k['FS'])}")
    d.p(f"Exigido {br(c['FS_v'])}: **{ok(r['verificacoes']['capacidade'])}**.")
    proj = [x for x in r["bases"] if x["tipo"] == "design"]
    if len(proj) > 1:
        d.tab(["Carga", "σ (kPa)", "R (kPa)", "FS vertical", "FS horizontal"], [[x["nome"], br(x["cap"]["sigma"]), br(x["cap"]["R"]), br(x["cap"]["FS"]), fs(x["cap"]["FS_h"])] for x in proj],
              titulo="Capacidade de carga em todas as cargas Design")
    d.h(2, "Deslizamento")
    b = r["critica_h"]
    k = b["cap"]
    if math.isinf(k["FS_h"]):
        d.p("Não há força horizontal; o deslizamento não precisa ser verificado.")
        return
    orig = {"profile": f"do solo sob a base ({k['solo']})", "angle": "informado pelo ângulo ψ", "mu": "informado pelo coeficiente μ"}[c["contato"]["tipo"]]
    d.p(f"Caso de carga “{b['nome']}”. Contato {orig}: tangente do ângulo de atrito {br(k['tg'], 4)} e adesão a = {br(k['a'])} kPa.")
    d.eq(rf"R_h=V\tan\psi+a\,A_{{ef}}+S_{{pd}}={tx(b['V'])}\cdot{tx(k['tg'], 4)}+{tx(k['a'])}\cdot{tx(k['Aef'], 3)}+{tx(k['Spd'])}={tx(k['Rh'])}\ kN")
    d.eq(rf"H=\sqrt{{H_x^2+H_y^2}}={tx(b['H'])}\ kN\qquad FS=\frac{{R_h}}{{H}}={tx(k['FS_h'])}")
    d.p(f"Exigido {br(c['FS_h'])}: **{ok(r['verificacoes']['deslizamento'])}**.")


def _recalque(d, c, r, figs):
    b, m = r["critica_s"], r["modelo"]
    x = b["rec"]
    p, n = x["perfil"], x["perfil"]["n"]
    d.h(1, "Recalque e rotação")
    d.p(f"Caso de carga “{b['nome']}” (serviço). A tensão de contato é linear, sem tração, com máximo de {br(x['sig_max'])} kPa"
        + (f" e base {br(100 * x['comprimida'], 0)} % comprimida." if x["comprimida"] < 0.999 else ", e a base fica toda comprimida."))
    d.p(f"Da tensão de contato desconta-se a geostática no fundo, σ0 = {br(x['s0'])} kPa. O restante se distribui no solo pela solução de Boussinesq."
        + (f" A corrida entra com o comprimento de {br(m['L'])} m." if m["strip"] else " A base circular entra como o quadrado de mesma área." if m["circular"] else ""))
    d.eq(rf"k=\frac{{E_{{cs}}}}{{E_{{def,m}}}}\left(\frac{{t}}{{l}}\right)^3:\qquad k_x={tx(x['kx'])}" + rf"\qquad k_y={tx(x['ky'])}")
    d.p(f"Ecs = {br(x['Ecs'], 0)} MPa e Edef médio de {br(x['Edef_med'], 1)} MPa na zona de influência. "
        + (f"Na direção x a sapata trabalha com a viga de rigidez, e t é a espessura de mesma inércia da seção em T: {br(c['t_rig'], 3)} m. " if c.get("t_rig") else "")
        + ("Com k > 1 a sapata é rígida, e o recalque é o do ponto característico, a 0,37 da dimensão a partir do centro: "
           f"({br(x['px'], 3)}; {br(x['py'], 3)}) m." if x["px"] or x["py"] else "Com k ≤ 1 a sapata é flexível, e o recalque é o do centro."))
    d.eq(r"s=\sum\frac{\sigma_{z,i}\,h_i}{E_{oed,i}}" if c["zona"] == "percentage" else r"s=\sum\frac{(\sigma_{z,i}-m_i\,\sigma_{or,i})\,h_i}{E_{oed,i}}")
    if c["kappa1"]:
        d.p("A profundidade usada em Boussinesq é corrigida pelo embutimento da sapata (coeficiente κ1):")
        d.eq(r"\kappa_1=1+0{,}61\arctan\frac{d}{z}" if m["strip"] else r"\kappa_1=1+0{,}35\arctan\frac{1{,}55\,d}{z}")
    # até 14 linhas: junta subcamadas vizinhas do mesmo solo
    passo, linhas, i = max(1, math.ceil(n / 14)), [], 0
    while i < n:
        j = i + 1
        while j < min(i + passo, n) and p["nome"][j] == p["nome"][i]:
            j += 1
        H = sum(p["h"][i:j])
        med = lambda v: sum(a * h for a, h in zip(v[i:j], p["h"][i:j])) / H  # noqa: B023, E731
        linhas.append([p["nome"][i], f"{br(p['z'][i] - p['h'][i] / 2)} a {br(p['z'][j - 1] + p['h'][j - 1] / 2)}", br(med(p["sz"]), 1), br(med(p["sor"]), 1), br(p["Eoed"][i], 1),
                       br(sum(p["ds"][i:j]), 2)])
        i = j
    d.tab(["Solo", "z abaixo do fundo (m)", "σz (kPa)", "σor (kPa)", "Eoed (MPa)", "Δs (mm)"], linhas,
          f"σz: acréscimo médio de tensão no trecho; σor: tensão geostática. O cálculo usa {n} subcamadas; a tabela junta as vizinhas.", "Recalque por trecho")
    d.img(figs.get("recalque"), "Tensões sob a sapata e zona de influência")
    d.eq(rf"s={tx(x['s'])}\ mm\qquad z_{{influ\hat{{e}}ncia}}={tx(x['zona'])}\ m")
    if "recalque" in r["verificacoes"]:
        d.p(f"Limite de {br(c['s_max'], 1)} mm: **{ok(r['verificacoes']['recalque'])}**.")
    d.p("Rotação, pela diferença dos recalques nos meios das bordas opostas:")
    d.eq(rf"\theta_x=\frac{{{p_(x['bordas_x'][0])}-{p_(x['bordas_x'][1])}}}{{{tx(x['lx'])}}}={tx(x['rot_x'], 3)}\ mm/m"
         + ("" if m["strip"] else rf"\qquad \theta_y=\frac{{{p_(x['bordas_y'][0])}-{p_(x['bordas_y'][1])}}}{{{tx(x['ly'])}}}={tx(x['rot_y'], 3)}\ mm/m"))
    if "rotacao" in r["verificacoes"]:
        d.p(f"Limite de {br(c['rot_max'])} mm/m: **{ok(r['verificacoes']['rotacao'])}**.")


def _contornos(d, p, m, onde, borda="da base"):
    txt = f"{onde[0].upper()}{onde[1:]}: u0 = {br(p['u0'])} m e d = {br(p['d'], 3)} m."
    if p["M"] > 1e-9:
        txt += (f" O momento resultante no pilar é MSd = {br(p['M'])} kN·m; " + ("para as duas linhas" if m["strip"] else "com o contorno projetado na direção da excentricidade") + f", K = {br(p['K'])} "
                f"(NBR 6118, tabela 19.2) e Wp0 = {br(p['W0'], 3)} m².")
    d.p(txt)
    mom = (lambda w: rf"+\frac{{K\,M_{{Sd}}}}{{{w}\,d}}") if p["M"] > 1e-9 else (lambda w: "")
    d.eq(rf"\tau_{{Sd}}=\frac{{F_{{Sd}}}}{{u_0\,d}}{mom('W_{p0}')}={tx(p['tsd0'])}\ kPa\qquad \tau_{{Rd2}}=0{{,}}27\left(1-\frac{{f_{{ck}}}}{{250}}\right)f_{{cd}}={tx(p['trd2'])}\ kPa")
    s = p["critica"]
    if s:
        d.p(f"Entre os contornos de 0,5d a 2d, o crítico fica a a = {br(s['a'], 3)} m, com u = {br(s['u'], 3)} m. A reação do solo dentro do contorno está descontada. " +
            ("O contorno passa da borda " + borda + ": desse lado ele se interrompe, e as linhas vizinhas seguem retas até a borda. " if not m["strip"] and s.get("cortado") else "") +
            ("Taxa de armadura: " if m["strip"] else "Taxa de armadura: a menor das duas direções, ") + f"ρ = {br(100 * p['rho'], 3)} %" + (", o limite da norma nesta fórmula." if p["rho"] >= 0.02 else "."))
        d.eq(rf"\tau_{{Sd}}=\frac{{F_{{Sd}}}}{{u\,d}}{mom('W_p')}={tx(s['tsd'])}\ kPa")
        d.eq(rf"\tau_{{Rd1}}=0{{,}}13\left(1+\sqrt{{\frac{{20}}{{d}}}}\right)(100\,\rho\,f_{{ck}})^{{1/3}}\,\frac{{2d}}{{a}}={tx(s['trd1'])}\ kPa")
    else:
        d.p("O contorno a 0,5d já sai da área disponível, e não há contorno externo a verificar.")


def _concreto(d, c, r, figs):
    b, m, mt, ar = r["critica_c"], r["modelo"], c["material"], c["armadura"]
    k = b["conc"]
    dois = m["t"] > m["tb"] + 1e-9
    peca = ("no degrau" if len(set(map(str, (m["blocos"][-1]["a"], m["blocos"][-1]["b"])))) == 1 else "no chanfro") if dois else ""
    onde = f"na borda {peca.replace('no ', 'do ')}, com a altura t da base, e também na face do pilar, com a altura total," if dois else "na face da parede" if m["strip"] else "na face do pilar"
    d.h(1, "Armadura longitudinal")
    d.p(f"Caso de carga “{b['nome']}”. O momento é calculado {onde} e vem da tensão de contato sem o peso próprio da sapata, que se equilibra direto no solo (critério do GEO5): fator (V − G)/V = {br(k['fator'], 3)}. Tensão máxima: {br(k['sig_liq'])} kPa. Vale o maior momento dos dois lados; como no GEO5, a tensão maior de cada trecho é posta na ponta do balanço, a favor da segurança.")
    for e, f in k["flexao"].items():
        d.h(2, f"Barras paralelas a {e}")
        d.p(f"Seção de {br(f['b'])} m de largura, {br(f['h'])} m de altura e {br(f['d'], 3)} m de altura útil (cobrimento de {br(ar['cob_' + e], 0)} mm).")
        d.eq(rf"M_d=\gamma_f\,M={tx(mt['gama_f'])}\cdot{tx(f['M'])}={tx(f['Md'])}\ kN\cdot m")
        if f["As"] is None:
            d.p("**A altura útil não basta para este momento: aumente a espessura da sapata.**")
            continue
        d.eq(rf"x=\frac{{d-\sqrt{{d^2-\frac{{M_d}}{{0{{,}}5\,b\,\alpha_c\,\eta_c\,f_{{cd}}}}}}}}{{\lambda}}={tx(f['x'], 4)}\ m\qquad \frac{{x}}{{d}}={tx(f['xd'], 3)}\leq{tx(f['xd_lim'])}")
        d.eq(rf"A_s=\frac{{\lambda\,\alpha_c\,\eta_c\,f_{{cd}}\,b\,x}}{{f_{{yd}}}}={tx(f['As'] * 1e4)}\ cm^2\qquad A_{{s,min}}={tx(f['As_min'] * 1e4)}\ cm^2")
        d.p(f"Adotado: {f['n']} barras de {br(f['phi'], 1)} mm, As = {br(f['As_adot'] * 1e4)} cm²" + (f", a cada {br(100 * f['esp'], 1)} cm" if f["esp"] else "")
            + f". Momento resistente MRd = {br(f['MRd'])} kN·m, com x/d = {br(f['xd_adot'], 3)}.")
        if f["pilar"]:
            q = f["pilar"]
            d.p(f"Na face do pilar, com altura {br(q['h'])} m e d = {br(q['d'], 3)} m, a zona comprimida fica {peca}: Md = {br(q['Md'])} kN·m, As necessária = "
                + (f"{br(q['As'] * 1e4)} cm²" if q["As"] is not None else "acima do possível") + f" e MRd = {br(q['MRd'])} kN·m, com x/d = {br(q['xd'], 3)}.")
        d.p(f"Barras paralelas a {e}: **{ok(f['ok'])}**.")
    d.img(figs.get("armadura"), "Armadura inferior em planta")
    d.h(1, "Cisalhamento junto à parede" if m["strip"] else "Punção")
    b = r["critica_p"]
    p = b["conc"]["puncao"]
    d.p(f"Caso de carga “{b['nome']}”." + (" São duas linhas paralelas à parede, por metro de comprimento." if m["strip"] else ""))
    _contornos(d, p, m, "na borda " + peca.replace("no ", "do ") + ", com a altura da base" if dois else "no contorno da parede" if m["strip"] else "no contorno do pilar")
    d.img(figs.get("puncao"), "Contornos verificados (o crítico em vermelho)")
    if p["pilar"]:
        _contornos(d, p["pilar"], m, "no contorno do pilar, com a altura total", peca.replace("no ", "do "))
    d.p(f"Resultado: **{ok(r['verificacoes']['puncao'])}**" + ((", sem armadura transversal." if m["strip"] else ", sem armadura de punção.") if r["verificacoes"]["puncao"] else ". Aumente a espessura da sapata."))


def documento(c, r, figs, geo=None, comp=None):
    d = Documento("Memória de cálculo de sapata", c["nome"], {"autor": c["autor"], "obra": c["obra"], "data": time.strftime("%d/%m/%Y"), "natureza": c["nome"]})
    d.h(1, "Objetivo e resultado")
    d.p("Esta memória verifica uma sapata quanto à capacidade de carga, ao deslizamento, ao recalque, à rotação, à armadura e à punção."
        + (" Os valores são por metro de comprimento." if r["modelo"]["strip"] else ""))
    if r["fora"]:
        for a in r["avisos"]:
            d.p("**Aviso:** " + a)
        _dados(d, c, r, figs)
        _criterios(d, c)
        d.referencias(REFS)
        return d
    d.tab(["Verificação", "Calculado", "Exigido", "Resultado"], _linhas(c, r), titulo="Resumo das verificações")
    d.p("**A sapata atende a todas as verificações.**" if r["ok"] else "**A sapata não atende a todas as verificações; ver os itens marcados na tabela.**")
    d.p(f"Recalque calculado: {br(r['s'], 1)} mm. Rotação máxima: {br(r['rot'])} mm/m.")
    for a in r["avisos"]:
        d.p("**Aviso:** " + a)
    _dados(d, c, r, figs)
    _criterios(d, c)
    _base(d, c, r, figs)
    _capacidade(d, c, r, figs)
    _recalque(d, c, r, figs)
    _concreto(d, c, r, figs)
    if geo:
        d.h(1, "Conferência no GEO5")
        d.p("O mesmo caso foi calculado no GEO5 2024, módulo Spread Footing. O programa preenche os quadros do GEO5, roda as análises e lê o relatório.")
        for k, leg in geo["legendas"].items():
            d.img(geo["fotos"].get(k), f"GEO5 Spread Footing: {leg}", "GEO5 2024, Fine")
        d.tab(["Grandeza", "Este cálculo", "GEO5", "Diferença"], [[x["nome"], br(x["app"], x["casas"]), br(x["geo5"], x["casas"]), br(x["dif"], 1) + " %"] for x in comp["linhas"]],
              comp["nota"], "Este cálculo × GEO5")
        d.p("**Os dois cálculos conferem dentro da tolerância.**" if comp["confere"] else "**Há diferença acima da tolerância: " + "; ".join(comp["fora"]) + ".**")
    d.referencias(REFS + ([VESIC] if c["metodo"] == "Vesic" else []))
    return d


def gerar(c, r, figs, pasta, geo=None, comp=None, formatos=("pdf", "docx"), log=print):
    return salvar(documento(c, r, figs, geo, comp), Path(pasta), formatos, log)


def salvar(d, pasta, formatos=("pdf", "docx"), log=print):
    out = {"html": str(para_html(d, pasta / "memoria.html"))}
    if "pdf" in formatos:
        pdf, _ = para_pdf(para_latex(d, pasta / "latex", "memoria"), pasta / "memoria.html", log)
        if pdf:
            alvo = pasta / "memoria.pdf"
            alvo.write_bytes(Path(pdf).read_bytes())
            out["pdf"] = str(alvo)
    if "docx" in formatos:
        w = para_docx(d, pasta / "memoria.docx", log)
        if w:
            out["docx"] = str(w)
    return out
