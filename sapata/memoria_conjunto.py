"""Memória de cálculo (ABNT) da sapata de divisa com viga de equilíbrio e da sapata associada."""
from __future__ import annotations

import time
from pathlib import Path

from . import conjunto as K, memoria as M
from .caso import SEM_AGUA
from .croquis import br
from .documento import Documento
from .memoria import ok, p_, tx

NOTA_GEO5 = {
    "divisa": "O Spread Footing não tem sapata de divisa com viga de equilíbrio. O GEO5 conferiu o solo da sapata de divisa e a sapata interna inteira, com as reações da viga; a viga e a armadura da sapata de divisa são só deste cálculo.",
    "associada": "O Spread Footing não tem sapata de dois pilares. O GEO5 conferiu o solo, por uma sapata centrada com a mesma base e a mesma resultante; o concreto é só deste cálculo.",
    "associada_viga": "O Spread Footing não tem sapata de dois pilares nem viga de rigidez. O GEO5 conferiu o solo, por uma sapata centrada com a mesma base e a mesma resultante; o concreto é só deste cálculo."}
BASTOS = ("BASTOS, P. S. **Sapatas de fundação**: notas de aula. Bauru: UNESP, 2023. Disponível em: https://wwwp.feb.unesp.br/pbastos/concreto3/Sapatas.pdf.")
class _Doc(Documento):
    """Documento em que a viga aparece sempre com o nome completo."""
    forma = "associada"

    def _x(self, v):
        return K.por_extenso(self.forma, v)

    def h(self, nivel, t):
        super().h(nivel, self._x(t))

    def p(self, t):
        super().p(self._x(t))

    def lista(self, itens):
        super().lista(self._x(list(itens)))

    def tab(self, cab, linhas, legenda=None, titulo=None, fonte=None):
        super().tab(cab, self._x(linhas), self._x(legenda), self._x(titulo), fonte)

    def img(self, caminho, legenda="", fonte=None):
        super().img(caminho, self._x(legenda), fonte)


cm2 = lambda v: tx(v * 1e4)  # noqa: E731


class _Dentro:
    """Escreve no documento com os títulos um nível abaixo."""
    def __init__(self, d):
        self.d = d

    def h(self, nivel, t):
        self.d.h(min(nivel + 1, 3), t)

    def __getattr__(self, k):
        return getattr(self.d, k)


def _val(x):
    v = "sem ação" if x["valor"] is None else br(x["valor"], x["casas"])
    return [x["nome"], v, "–" if x["limite"] is None else f"{x['sinal']} {br(x['limite'], x['casas'])}", "informado" if x["ok"] is None else ok(x["ok"])]


def _dados(d, c, r, figs):
    g, m = c["geometria"], r["modelo"]
    F = K.FORMAS[m["forma"]]
    d.h(1, "Dados")
    d.h(2, "Geometria")
    d.p(f"Tipo: {F['nome'].lower()}. O eixo x liga os dois pilares, da esquerda para a direita; os pilares" + (" e a viga" if m["hv"] else "") + " ficam no meio da largura."
        + (" O fundo da viga fica no nível do fundo das sapatas." if m["hv"] else ""))
    d.tab(["Dimensão", "Valor (m)"], [[K.ROTULOS[k].replace(" (m)", ""), br(g[k], 3 if round(g[k] * 100) != round(g[k] * 100, 6) else 2)] for k in K.ROTULOS if k in g]
          + ([["x: comprimento total da sapata", br(m["X"])]] if m["forma"] != "divisa" else [])
          + [["hz: profundidade do fundo a partir do terreno original", br(c["hz"])], ["d: profundidade do fundo a partir do terreno acabado", br(c["d"])]], titulo="Dimensões")
    d.img(figs.get("corte"), "Corte na linha dos pilares (cotas em metros)")
    d.img(figs.get("planta"), "Planta (cotas em metros)")
    d.img(figs.get("3d"), "Vista 3D, com o solo cortado na linha dos pilares")
    d.h(2, "Solo e água")
    d.tab(["Camada", "z (m)", "γ (kN/m³)", "γsat (kN/m³)", "φ′ (°)", "c′ (kPa)", "Edef (MPa)", "ν", "Eoed (MPa)"],
          [[x["nome"], br(x["z_topo"]) + (" a " + br(x["z_base"]) if x["z_base"] < 1e8 else " em diante"), br(x["gamma"]), br(x["gamma_sat"]), br(x["phi"], 1), br(x["c"], 1), br(x["Edef"], 1), br(x["nu"]), br(x["Eoed"], 1)]
           for x in c["camadas"]], "z: profundidade a partir do terreno original; Edef: módulo de deformação; ν: coeficiente de Poisson; Eoed = Edef/β, com β = 1 − 2ν²/(1 − ν).", "Camadas de solo")
    d.lista([f"Nível d'água a {br(c['na'])} m do terreno original." if c["na"] < SEM_AGUA else "Sem nível d'água.",
             f"Camada incompressível a {br(c['nip'])} m do terreno original." if c["nip"] < SEM_AGUA else "Sem camada incompressível.", f"Terra sobre a sapata: γ = {br(c['gama_reaterro'])} kN/m³."])
    d.h(2, "Cargas")
    for i in (1, 2):
        d.tab(["Carga", "Tipo", "N (kN)", "Mx (kN·m)", "My (kN·m)", "Hx (kN)", "Hy (kN)"],
              [[q["nome"], "cálculo" if q["tipo"] == "design" else "serviço"] + [br(q[f"{k}{i}"]) for k in ("N", "Mx", "My", "Hx", "Hy")] for q in c["cargas"]],
              f"Cargas no pé do pilar, sobre a {'viga' if m['hv'] else 'sapata'}.", f"Cargas do pilar {i}")
    mt = c["material"]
    d.h(2, "Concreto e aço")
    d.p(f"Concreto com fck = {br(mt['fck'], 0)} MPa e peso específico de {br(mt['gama_conc'])} kN/m³; aço com fyk = {br(mt['fyk'], 0)} MPa. Coeficientes: γc = {br(mt['gama_c'])}, γs = {br(mt['gama_s'])} e "
        f"γf = {br(mt['gama_f'])} sobre os esforços.")


def _divisa(d, c, r, figs):
    m = r["modelo"]
    i = r["eq"][0]["r"]["bases"].index(r["eq"][0]["r"]["critica_v"])
    q, g = r["comb"][i], c["geometria"]
    k = q["carga"]
    d.h(1, "Equilíbrio da viga de equilíbrio")
    d.p("O pilar de divisa fica fora do centro da sua sapata. A viga de equilíbrio, ligada ao pilar interno, absorve o momento dessa excentricidade e leva a carga ao centro da sapata de divisa. Ela é tratada como barra apoiada no centro das duas sapatas; "
        "por isso também recebe os momentos dos pilares na direção x, e as sapatas ficam sem excentricidade nessa direção. As forças horizontais vão direto à sapata de cada pilar.")
    d.img(figs.get("estatica"), f"Forças na viga de equilíbrio, carga “{q['nome']}” (sem pesos próprios)")
    d.eq(rf"e=\frac{{x_1}}{{2}}-a_x-\frac{{c_{{x1}}}}{{2}}=\frac{{{tx(g['x1'])}}}{{2}}-{tx(g['ax'], 3)}-\frac{{{tx(g['cx1'])}}}{{2}}={tx(q['e'], 3)}\ m")
    d.p("Momentos dos pilares no nível do fundo, positivos quando empurram a resultante para +x (sinais das cargas como no GEO5):")
    for j in (1, 2):
        d.eq(rf"m_{j}=-M_{{y{j}}}+H_{{x{j}}}\,h_v=-{p_(k[f'My{j}'])}+{p_(k[f'Hx{j}'])}\cdot{tx(m['hc'])}={tx(q[f'm{j}'])}\ kN\cdot m")
    d.p("Equilíbrio de momentos em torno do pilar 2:")
    d.eq(rf"R_1=\frac{{N_1\,l-m_1-m_2}}{{l-e}}=\frac{{{tx(k['N1'])}\cdot{tx(q['l'])}-{p_(q['m1'])}-{p_(q['m2'])}}}{{{tx(q['l'])}-{p_(q['e'], 3)}}}={tx(q['R1'])}\ kN")
    d.eq(rf"\Delta N=R_1-N_1={tx(q['R1'])}-{tx(k['N1'])}={tx(q['dN'])}\ kN")
    if q["dN"] > 0:
        d.p(f"ΔN alivia o pilar interno. A NBR 6122 (item 5.7 da edição de 2010) manda dimensionar a fundação aliviada com só 50 % dessa redução; a parcela adotada é de {br(c['alivio'], 0)} %.")
        d.eq(rf"N_{{2,dim}}=N_2-{tx(c['alivio'] / 100)}\,\Delta N={tx(k['N2'])}-{tx(c['alivio'] / 100)}\cdot{tx(q['dN'])}={tx(q['N2_dim'])}\ kN")
    else:
        d.p("Neste caso a viga acrescenta carga ao pilar interno, e o acréscimo entra inteiro.")
        d.eq(rf"N_{{2,dim}}=N_2-\Delta N={tx(k['N2'])}-{p_(q['dN'])}={tx(q['N2_dim'])}\ kN")
    d.p(f"Com todo o alívio o pilar interno ainda comprime a sapata com {br(q['N2_cheio'])} kN; não há tração na fundação interna.")
    if m["livre"] > 0:
        d.p(f"O trecho livre da viga, de {br(m['livre'])} m entre as sapatas, pesa com a terra sobre ele {br(q['qv'])} kN/m, no total W = {br(q['W'])} kN. Sem contar com o apoio do solo, "
            f"vão {br(q['W1'])} kN para a sapata de divisa e {br(q['W2'])} kN para a interna.")
    d.tab(["Carga", "R1 (kN)", "ΔN (kN)", "N2 − ΔN (kN)", "N2,dim (kN)", "Divisa: N (kN)", "Interna: N (kN)"],
          [[x["nome"], br(x["R1"]), br(x["dN"]), br(x["N2_cheio"]), br(x["N2_dim"]), br(x["eq"][0]["N"]), br(x["eq"][1]["N"])] for x in r["comb"]],
          "As duas últimas colunas são as cargas das sapatas nos itens seguintes: a reação, o peso do trecho livre e a diferença de peso entre a viga e a terra que ela substitui sobre a sapata.", "Reações em todas as cargas")


def _associada(d, c, r, figs):
    m, e0 = r["modelo"], r["eq"][0]
    q = r["comb"][e0["r"]["bases"].index(e0["r"]["critica_v"])]
    k, P = q["carga"], m["pilares"]
    d.h(1, "Resultante das cargas")
    d.p(f"Carga “{q['nome']}”, a de menor fator de segurança na capacidade vertical. Momentos dos pilares no nível do fundo, positivos quando empurram a resultante para +x (sinais das cargas como no GEO5):")
    for j in (1, 2):
        d.eq(rf"m_{j}=-M_{{y{j}}}+H_{{x{j}}}\,h=-{p_(k[f'My{j}'])}+{p_(k[f'Hx{j}'])}\cdot{tx(m['hc'])}={tx(q[f'm{j}'])}\ kN\cdot m")
    d.eq(rf"N=N_1+N_2={tx(k['N1'])}+{tx(k['N2'])}={tx(q['N'])}\ kN")
    d.p("Posição da resultante, a partir da borda esquerda, com os eixos dos pilares em " + f"{br(P[0]['x'], 3)} m e {br(P[1]['x'], 3)} m:")
    d.eq(rf"x_R=\frac{{N_1\,x_1+N_2\,x_2+m_1+m_2}}{{N}}={tx(q['x_cg'], 3)}\ m\qquad \frac{{x}}{{2}}={tx(m['X'] / 2, 3)}\ m")
    d.eq(rf"M_c=N\left(x_R-\frac{{x}}{{2}}\right)={tx(q['Mc'])}\ kN\cdot m")
    d.p("Nos itens seguintes o conjunto é calculado como uma sapata centrada de mesma base, com carga N"
        + (f" (já com {br(q['E'])} kN da diferença de peso entre a viga e a terra que ela substitui e da terra que os pilares deslocam)" if m["hv"] else f" (já descontados {br(-q['E'])} kN da terra no lugar do segundo pilar)")
        + ", a soma das forças horizontais e o momento My que reproduz Mc no fundo:")
    d.eq(rf"M_y=H_x\,t-M_c-M_w={tx(q['eq'][0]['Hx'])}\cdot{tx(m['sapatas'][0]['t'])}-{p_(q['Mc'])}-{p_(q['Mw'])}={tx(q['eq'][0]['My'])}\ kN\cdot m")
    d.p("Mw é o momento, em relação ao centro, " + ("da diferença de peso da viga e " if m["hv"] else "") + "da terra que falta no lugar dos pilares.")
    d.tab(["Carga", "N (kN)", "Mc (kN·m)", "xR (m)", "N equivalente (kN)", "My equivalente (kN·m)"],
          [[x["nome"], br(x["N"]), br(x["Mc"]), br(x["x_cg"], 3), br(x["eq"][0]["N"]), br(x["eq"][0]["My"])] for x in r["comb"]], titulo="Resultante em todas as cargas")


def _flexao(d, r, nome, mt, minimo=True):
    d.p(f"**{nome}.** Seção de {br(r['b'])} m de largura, {br(r['h'])} m de altura e {br(r['d'], 3)} m de altura útil.")
    if r["Md"] <= 1e-6:
        d.p("Não há momento que tracione este lado; as barras são construtivas.")
        return
    d.eq(rf"M_d={tx(r['Md'])}\ kN\cdot m" + (rf"\qquad x={tx(r['x_sec'])}\ m" if r.get("x_sec") is not None else ""))
    if r["As"] is None:
        d.p("**A altura útil não basta para este momento: aumente a seção.**")
        return
    d.eq(rf"x_{{LN}}=\frac{{d-\sqrt{{d^2-\frac{{M_d}}{{0{{,}}5\,b\,\alpha_c\,\eta_c\,f_{{cd}}}}}}}}{{\lambda}}={tx(r['x'], 4)}\ m\qquad \frac{{x_{{LN}}}}{{d}}={tx(r['xd'], 3)}\leq{tx(r['xd_lim'])}")
    d.eq(rf"A_s=\frac{{\lambda\,\alpha_c\,\eta_c\,f_{{cd}}\,b\,x_{{LN}}}}{{f_{{yd}}}}={cm2(r['As'])}\ cm^2\qquad A_{{s,min}}={cm2(r['As_min'])}\ cm^2")


def _barras(r, det):
    return f"Adotado: {det}, As = {br(r['As_adot'] * 1e4)} cm², com MRd = {br(r['MRd'])} kN·m e x/d = {br(r['xd_adot'], 3)}: **{ok(r['ok'])}**."


def _cortante(d, q, mt):
    d.eq(rf"V_{{Sd}}={tx(q['VSd'])}\ kN\qquad V_{{Rd2}}=0{{,}}27\,\alpha_{{v2}}\,f_{{cd}}\,b\,d={tx(q['VRd2'])}\ kN")
    d.eq(rf"V_c=0{{,}}6\,f_{{ctd}}\,b\,d=0{{,}}6\cdot{tx(q['fctd'] * 1000, 1)}\cdot{tx(q['b'])}\cdot{tx(q['d'], 3)}={tx(q['Vc'])}\ kN")
    d.eq(rf"\frac{{A_{{sw}}}}{{s}}=\frac{{V_{{Sd}}-V_c}}{{0{{,}}9\,d\,f_{{ywd}}}}={cm2(q['calc'])}\ cm^2/m\qquad \left(\frac{{A_{{sw}}}}{{s}}\right)_{{min}}=0{{,}}2\,\frac{{f_{{ct,m}}}}{{f_{{ywk}}}}\,b={cm2(q['min'])}\ cm^2/m")
    d.p(f"Adotado: estribos de {br(q['phi'], 1)} mm a cada {br(100 * q['s'], 0)} cm, com {q['ramos']} ramos, {br(q['adot'] * 1e4)} cm²/m. Espaçamento máximo de {br(100 * q['smax'], 1)} cm; distância entre ramos de {br(100 * q['st'], 1)} cm, "
        f"até {br(100 * q['stmax'], 1)} cm: **{ok(q['ok'])}**.")


def _ancora(d, peca, al):
    linhas = [[("superior" if a["barra"] == "sup" else "inferior"), a["fim"], "boa" if a["boa"] else "má", br(100 * a["lb"], 0), br(a["razao"]) if a["razao"] else "sem tração",
               "–" if not a["razao"] else "gancho basta" if a["ok"] else "fechar em laço"] for a in peca["anc"]]
    d.p(f"Ancoragem nas pontas, com gancho e o diagrama de momentos deslocado de al = {br(100 * al, 0)} cm. A demanda é a força pedida na barra dividida pela que ela já ancorou em cada seção.")
    d.tab(["Barra", "Ponta", "Aderência", "lb (cm)", "Demanda", "Resultado"], linhas, "lb: comprimento de ancoragem básico (NBR 6118, 9.4.2.4). Onde o gancho não basta, as barras são fechadas em laço no plano horizontal.", "Ancoragem das barras nas pontas")


def _viga(d, c, r, figs):
    m, v, a, mt = r["modelo"], r["viga"], c["armadura"], c["material"]
    n = K.FORMAS[m["forma"]]["viga"]
    d.h(1, f"Dimensionamento da {n}")
    d.h(2, "Esforços")
    s = m["sapatas"][0]
    if m["forma"] == "divisa":
        d.p(f"A carga N1 entra distribuída na largura do pilar, e a reação R1 (com a parte do peso do trecho livre), ao longo dos {br(s['x1'] - s['x0'])} m da sapata de divisa. Os momentos dos pilares entram nos eixos. A viga usa todo o alívio ΔN, que é o seu equilíbrio real.")
        q = r["comb"][[x["nome"] for x in r["comb"]].index(v["cort"]["caso"])]
        d.eq(rf"q_1=\frac{{N_1}}{{c_{{x1}}}}={tx(q['carga']['N1'] / m['pilares'][0]['cx'])}\ kN/m\qquad p_1=\frac{{R_1+W_1}}{{x_1}}={tx((q['R1'] + q['W1']) / (s['x1'] - s['x0']))}\ kN/m")
    else:
        d.p("As cargas dos pilares entram distribuídas na largura deles, e os momentos, nos eixos. A reação do solo é linear e desconta o peso próprio da sapata e da terra, que se equilibra direto no solo.")
    d.p(f"Os diagramas são de cálculo, com γf = {br(mt['gama_f'])}. As seções dentro dos pilares não entram na escolha dos máximos.")
    d.img(figs.get("esforcos"), f"Força cortante e momento na {n}, de cálculo (pilares em cinza; momento do lado tracionado)")
    d.h(2, "Armadura longitudinal")
    for k, t in (("sup", "superiores"), ("inf", "inferiores")):
        x = v[k]
        _flexao(d, x, f"Barras {t}", mt)
        cam = x["camadas"]["linhas"]
        d.p(_barras(x, f"{x['n']} barras de {br(x['phi'], 1)} mm" + (f" em {len(cam)} camadas" if len(cam) > 1 else " em uma camada")))
    d.h(2, "Estribos")
    d.p(f"Modelo de cálculo I da NBR 6118 (17.4.2.2), estribos verticais, com a maior força cortante fora dos pilares, em x = {br(v['cort']['x_sec'])} m (carga “{v['cort']['caso']}”). A armadura vale para toda a viga.")
    _cortante(d, v["cort"], mt)
    if "pele" in v:
        p = v["pele"]
        d.h(2, "Armadura de pele")
        d.p(f"Viga com mais de 60 cm de altura: 0,10 % da área da alma em cada face, limitada a 5 cm²/m, com espaçamento de até {br(100 * p['smax'], 1)} cm.")
        d.eq(rf"A_{{s,pele}}={cm2(p['nec'])}\ cm^2\ por\ face")
        d.p(f"Adotado: {a['np']} barras de {br(a['phi_p'], 1)} mm por face ({br(p['adot'] * 1e4)} cm²), a cada {br(100 * p['s'], 1)} cm: **{ok(p['ok'])}**.")
    if v.get("costura"):
        d.p(f"No comprimento da sapata de divisa recomenda-se ainda armadura de costura de 0,4 As = {br(v['costura'] * 1e4)} cm², distribuída na altura da viga abaixo das barras superiores (BASTOS, 2023). A armadura de pele conta para ela.")
    d.h(2, "Ancoragem e detalhamento")
    _ancora(d, v, v["cort"]["al"])
    d.img(figs.get("viga"), f"Armadura da {n}")


def _aba(d, c, r, figs):
    m, a, x, mt = r["modelo"], c["armadura"], r["aba"], c["material"]
    s = m["sapatas"][0]
    d.h(1, "Armadura da sapata de divisa" if m["forma"] == "divisa" else "Armadura da sapata")
    d.p(f"A sapata trabalha em balanço dos dois lados da viga, na direção y. O cálculo é por metro ao longo da viga, na seção da face dela (carga “{x['caso']}”), com a tensão do solo sem o peso próprio da sapata, que se equilibra direto no solo.")
    d.eq(rf"l_b=\frac{{y-b_v}}{{2}}=\frac{{{tx(s['y'])}-{tx(m['bv'])}}}{{2}}={tx(x['bal'], 3)}\ m\qquad p_{{max}}={tx(x['p_max'])}\ kPa")
    if abs(x["ey"]) < 1e-9:
        d.eq(rf"M=\frac{{p\,l_b^2}}{{2}}={tx(x['M'])}\ kN\cdot m/m")
    else:
        d.p("A tensão varia ao longo do balanço por causa da excentricidade em y; vale o lado mais carregado:")
        d.eq(rf"M=\int_0^{{l_b}}p(y)\,y\,dy={tx(x['M'])}\ kN\cdot m/m")
    _flexao(d, x, "Barras paralelas a y, por metro", mt)
    d.p(_barras(x, f"barras de {br(x['phi'], 1)} mm a cada {br(100 * x['s'], 1)} cm") + f" Espaçamento máximo de {br(100 * x['smax'], 0)} cm.")
    q = x["dist"]
    d.p(f"Distribuição paralela a x (NBR 6118, tabela 19.1): o maior valor entre 20 % da principal, 0,9 cm²/m e metade da taxa mínima, {br(q['nec'] * 1e4)} cm²/m. Adotado: barras de {br(q['phi'], 1)} mm a cada {br(100 * q['s'], 1)} cm, {br(q['adot'] * 1e4)} cm²/m: **{ok(q['ok'])}**.")
    y = r["aba_cort"]
    d.h(2, "Força cortante na sapata")
    _laje(d, y["biela"], y["laje"], "por metro", "da viga")
    d.img(figs.get("armadura"), "Armadura inferior das sapatas em planta" if m["forma"] == "divisa" else "Armadura inferior da sapata em planta")


def _laje(d, b, l, un, face):
    d.p(f"Compressão diagonal na face {face}, {un}:")
    d.eq(rf"V_{{Sd}}={tx(b['VSd'])}\ kN\leq V_{{Rd2}}={tx(b['VRd2'])}\ kN")
    d.p(f"Sem armadura transversal, na seção a uma altura útil da face (NBR 6118, 19.4.1), com k = {br(l['k'], 3)} e ρ1 = {br(100 * l['rho'], 3)} %:")
    d.eq(rf"V_{{Rd1}}=\tau_{{Rd}}\,k\,(1{{,}}2+40\,\rho_1)\,b\,d={tx(l['VRd1'])}\ kN\qquad V_{{Sd}}={tx(l['VSd'])}\ kN")
    d.p(f"Resultado: **{ok(b['ok'] and l['ok'])}**.")


def _laje_associada(d, c, r, figs):
    m, v, a, mt = r["modelo"], r["laje"], c["armadura"], c["material"]
    d.h(1, "Esforços na direção x")
    d.p("Na direção x a sapata inteira trabalha como viga, com a largura y. As cargas dos pilares entram distribuídas na largura deles, e a reação do solo é linear e desconta o peso próprio da sapata e da terra, que se equilibra direto no solo. "
        f"Os diagramas são de cálculo, com γf = {br(mt['gama_f'])}.")
    d.img(figs.get("esforcos"), "Força cortante e momento na sapata, de cálculo (pilares em cinza; momento do lado tracionado)")
    d.h(1, "Armadura paralela a x")
    for k, t in (("sup", "superiores"), ("inf", "inferiores")):
        _flexao(d, v[k], f"Barras {t}", mt)
        d.p(_barras(v[k], f"{v[k]['n']} barras de {br(v[k]['phi'], 1)} mm a cada {br(100 * v[k]['esp'], 1)} cm"))
    _ancora(d, v, v["al"])
    d.h(1, "Armadura paralela a y")
    d.p(f"Sob cada pilar há uma faixa que passa {br(a['faixa'], 2)} d de cada face, cortada na borda da sapata. A carga do pilar se espalha nela por toda a largura y, e o momento é o do balanço na face do pilar.")
    d.eq(r"M_i=\frac{N_i}{y}\,\frac{l_b^2}{2}\qquad l_b=\frac{y-c_{y}}{2}")
    d.tab(["Pilar", "Faixa (m)", "lb (m)", "M (kN·m)", "Md (kN·m)", "As (cm²)", "As,mín (cm²)", "Adotada (cm²)", "Resultado"],
          [[str(f["pilar"]), br(f["x1"] - f["x0"], 3), br(f["bal"], 3), br(f["M"]), br(f["Md"]), "–" if f["As"] is None else br(f["As"] * 1e4), br(f["As_min"] * 1e4), br(f["As_adot"] * 1e4), ok(f["ok"])] for f in v["faixas"]],
          "Com excentricidade em y, a carga por metro cresce no lado mais carregado e M já inclui esse acréscimo.", "Faixas transversais")
    q = v["fora"]
    d.p(f"Adotado nas faixas: barras de {br(a['phi_t'], 1)} mm a cada {br(a['s_f'], 1)} cm. Fora delas, armadura mínima de {br(q['nec'] * 1e4)} cm²/m: barras de {br(q['phi'], 1)} mm a cada {br(100 * q['s'], 1)} cm, {br(q['adot'] * 1e4)} cm²/m: **{ok(q['ok'])}**.")
    d.img(figs.get("armadura"), "Armadura da sapata em planta")
    d.h(1, "Força cortante")
    if v["como_viga"]:
        d.p(f"A largura y = {br(m['Y'])} m é menor que 5d = {br(5 * v['cort']['d'])} m, e por isso a sapata é verificada como viga, com estribos (NBR 6118, 19.4). Vale a maior força cortante nas faces dos pilares (carga “{v['cort']['caso']}”).")
        _cortante(d, v["cort"], mt)
    else:
        d.p(f"A largura y = {br(m['Y'])} m não é menor que 5d = {br(5 * v['cort']['d'])} m: a sapata é verificada como laje (NBR 6118, 19.4).")
        _laje(d, v["biela"], v["cort"], "em toda a largura", "do pilar")
    d.h(1, "Punção")
    d.p("Cada pilar é verificado no seu contorno e nos contornos afastados de 0,5d a 2d, ou até a borda lateral da sapata quando ela está mais perto. Além dela a ruptura possível é a de força cortante, já verificada. O contorno também não passa do meio do vão entre os pilares. "
        "A taxa de armadura é a menor das duas direções.")
    for p in v["puncao"]:
        d.h(2, f"Pilar {p['pilar']}")
        d.p(f"Carga “{p['caso']}”.")
        M._contornos(d, p, {"strip": False}, "no contorno do pilar")
        d.p(f"Resultado: **{ok(p['ok'])}**.")
    d.img(figs.get("puncao"), "Contornos de punção verificados (os críticos em vermelho)")


def documento(c, r, figs, comp=None):
    m = r["modelo"]
    F = K.FORMAS[m["forma"]]
    d = _Doc("Memória de cálculo de sapata", c["nome"], {"autor": c["autor"], "obra": c["obra"], "data": time.strftime("%d/%m/%Y"), "natureza": c["nome"]})
    d.forma = m["forma"]
    d.h(1, "Objetivo e resultado")
    d.p({"divisa": "Esta memória verifica uma sapata de divisa ligada por viga de equilíbrio à sapata de um pilar interno: solo, sapatas e viga.",
         "associada": "Esta memória verifica uma sapata associada, comum a dois pilares e sem viga de rigidez: solo, armadura, força cortante e punção.",
         "associada_viga": "Esta memória verifica uma sapata associada, comum a dois pilares e com viga de rigidez: solo, sapata e viga."}[m["forma"]])
    if not r["fora"]:
        d.tab(["Verificação", "Calculado", "Exigido", "Resultado"], [_val(x) for x in r["linhas"]], titulo="Resumo das verificações")
        d.p("**O conjunto atende a todas as verificações.**" if r["ok"] else "**O conjunto não atende a todas as verificações; ver os itens marcados na tabela.**")
    for a in r["avisos"]:
        d.p("**Aviso:** " + a)
    refs = [*M.REFS, BASTOS]
    _dados(d, c, r, figs)
    M._criterios(d, c)
    d.p(("A viga e as lajes são dimensionadas pela NBR 6118" if m["hv"] else "O concreto é dimensionado pela NBR 6118") + f", com γf = {br(c['material']['gama_f'])} sobre as cargas de cálculo.")
    if m["hv"]:
        d.p("O módulo Beam do GEO5 também não foi usado como conferência: ele calcula uma viga sobre base elástica. " + ("A viga de equilíbrio não se apoia no solo entre as sapatas, neste modelo."
            if m["forma"] == "divisa" else "Aqui a reação do solo é linear, de sapata rígida, e os momentos seriam diferentes por hipótese, não por erro."))
    d.p(NOTA_GEO5[m["forma"]] if comp else "O módulo Spread Footing do GEO5 não tem este tipo de sapata; " + ("a viga e as armaduras desta memória não têm conferência nele." if m["hv"] else "as armaduras desta memória não têm conferência nele."))
    if r["fora"]:
        d.referencias(refs)
        return d
    (_divisa if m["forma"] == "divisa" else _associada)(d, c, r, figs)
    for i, e in enumerate(r["eq"]):
        fe = (figs.get("eq") or [{}, {}])[i]
        if len(r["eq"]) > 1:
            d.h(1, e["nome"])
            s = _Dentro(d)
        else:
            s = d
        M._base(s, e["c"], e["r"], fe)
        M._capacidade(s, e["c"], e["r"], fe)
        M._recalque(s, e["c"], e["r"], fe)
        if not e["so_solo"]:
            s.p("No concreto a sapata interna é tratada como sapata isolada, sem contar com a viga, a favor da segurança.")
            M._concreto(s, e["c"], e["r"], fe)
    if m["forma"] == "divisa":
        x = r["diferencial"]
        d.h(1, "Recalque diferencial")
        d.eq(rf"\frac{{s_1-s_2}}{{l}}=\frac{{{tx(x['s1'])}-{tx(x['s2'])}}}{{{tx(c['geometria']['l'])}}}={tx(x['delta'], 3)}\ mm/m")
        d.p(f"Carga “{x['nome']}”. " + (f"Limite de {br(c['rot_max'])} mm/m: **{ok(abs(x['delta']) <= c['rot_max'])}**." if c["rot_max"] else "Sem limite informado."))
    if m["hv"]:
        _viga(d, c, r, figs)
        _aba(d, c, r, figs)
    else:
        _laje_associada(d, c, r, figs)
    d.h(1, "Quadro de armaduras")
    d.tab(["Armadura", "Necessária", "Adotada", "Detalhe", "Resultado"], [[t["nome"], "–" if t["nec"] is None else f"{br(t['nec'])} {t['un']}", f"{br(t['adot'])} {t['un']}", t["det"], ok(t["ok"])] for t in K.tabela_armadura(m, r)],
          titulo="Armaduras necessárias e adotadas")
    if comp:
        d.h(1, "Conferência no GEO5")
        d.p("As sapatas equivalentes foram calculadas no GEO5 2024, módulo Spread Footing. O programa preenche os quadros do GEO5, roda as análises e lê o relatório.")
        for e in r["eq"]:
            if len(r["eq"]) > 1:
                d.h(2, e["nome"])
            for k, leg in e["geo"]["legendas"].items():
                if e["geo"]["fotos"].get(k):
                    d.img(e["geo"]["fotos"][k], f"GEO5 Spread Footing: {leg}" + (f" ({e['nome'].lower()})" if len(r["eq"]) > 1 else ""), "GEO5 2024, Fine")
            d.tab(["Grandeza", "Este cálculo", "GEO5", "Diferença"], [[x["nome"], br(x["app"], x["casas"]), br(x["geo5"], x["casas"]), br(x["dif"], 1) + " %"] for x in e["comp"]["linhas"]], e["comp"]["nota"], "Este cálculo × GEO5" + (f": {e['nome'].lower()}" if len(r["eq"]) > 1 else ""))
        d.p("**No que foi comparado, os dois cálculos conferem dentro da tolerância.**" if comp["confere"] else "**Há diferença acima da tolerância: " + "; ".join(comp["fora"]) + ".**")
        d.p(NOTA_GEO5[m["forma"]])
    d.referencias(refs + ([M.VESIC] if c["metodo"] == "Vesic" else []))
    return d


def gerar(c, r, figs, pasta, comp=None, formatos=("pdf", "docx"), log=print):
    return M.salvar(documento(c, r, figs, comp), Path(pasta), formatos, log)
