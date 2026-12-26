"""GEO5 Spread Footing: leva o caso, calcula e lê o relatório.

1. Sheeting Check: File > Import > GEO5 XML (solos, camadas e configuração Brasil) e Edit > Copy data;
2. Spread Footing: Edit > Paste data into new project;
3. na tela: Settings, Foundation, Geometry, Material, GWT + subsoil, Footing bottom, Load - LC;
4. Bearing cap., Settlement e Dimensioning;
5. File > Print document em texto; o programa confere que o relatório tem os dados do caso."""
from __future__ import annotations

import re
import time
from pathlib import Path

from .. import caso
from . import driver as G
from . import trava
from .perfil_xml import gerar_xml
from .tela import Tela

INPUT = {"Settings": 2, "Foundation": 6, "Load - LC": 7, "Geometry": 8, "Material": 10, "GWT + subsoil": 12, "Footing bottom": 13}
ANALYSIS = {"Bearing cap.": 1, "Settlement": 2, "Dimensioning": 3}
TIPOS = ("centric", "eccentric", "strip", "step_centric", "step_eccentric", "circular", "step_circular", "batter_centric", "batter_eccentric", "circ_step")
# campos do quadro Geometry que se digitam: coluna Basic dimensions (sem os do pilar) e coluna Dimensions
CAMPOS = {"centric": (("x", "y"), ()), "eccentric": ((), ("ax", "ay", "bx", "by")), "strip": ((), ("ax", "bx", "L")),
          "step_centric": (("x", "y"), ("avx", "avy")), "step_eccentric": ((), ("ax", "ay", "bx", "by", "avx", "avy", "bvx", "bvy")),
          "circular": ((), ("dp",)), "step_circular": ((), ("dp", "dvp")), "batter_centric": (("x", "y"), ("avx", "avy")),
          "batter_eccentric": ((), ("ax", "ay", "bx", "by", "avx", "avy", "bvx", "bvy")), "circ_step": (("x", "y"), ("dvp",))}
CONCRETOS = tuple(range(10, 95, 5))
ACOS = (250, 500, 600)
FRENTE = tuple(caso.FRENTE)   # ordem da lista Earth resistance
METODOS = {"Standard approach": 0, "Vesic": 10}                # posição na lista Analysis for drained conditions
BRASIL = {"metodo": "Standard approach", "pct": 10.0, "gama_c": 1.4, "e_adm": 0.333, "FS_v": 3.0, "FS_h": 1.5}
GEOST = ("from original ground", "from finished grade", "not considered")
LEGENDAS = {"geometria": "geometria (Geometry)", "cargas": "cargas (Load)", "capacidade": "capacidade de carga (Bearing cap.)", "recalque": "recalque (Settlement)",
            "armadura": "armadura e punção (Dimensioning)"}


def perfil(c, destino):
    p = {"camadas": [{**x, "Eoed": x["Eoed"] * 1000, "delta": 0.0} for x in c["camadas"]], "q": 0, "h1": 1e3, "h2": 1e6}
    return gerar_xml(p, 1.0, destino)


def abre(t, nome):
    m, k = ("%i", INPUT[nome]) if nome in INPUT else ("%a", ANALYSIS[nome])
    t.quadro(m, k, nome)


def digitar_varios(t, pares):
    """Campo recusado com as outras medidas ainda antigas: tenta de novo no fim."""
    falta = []
    for campo, v, casas in pares:
        try:
            t.digitar(campo, v, casas)
        except G.ErroGeo5:
            t.g.main.type_keys("{ESC}", set_foreground=True)
            falta.append((campo, v, casas))
    for campo, v, casas in falta:
        t.digitar(campo, v, casas)


def configurados(c):
    """Valores da janela Settings > Edit que o caso pede, na ordem do relatório."""
    return {"metodo": c["metodo"], "pct": c["pct"] if c["zona"] == "percentage" else BRASIL["pct"], "gama_c": c["material"]["gama_c"],
            "e_adm": c["e_adm"], "FS_v": c["FS_v"], "FS_h": c["FS_h"]}


def ajustes(t, c):
    """Settings > Edit: só abre quando o caso difere da configuração Brasil."""
    q = configurados(c)
    if all(q[k] == v if isinstance(v, str) else abs(q[k] - v) < 1e-9 for k, v in BRASIL.items()):
        return
    abre(t, "Settings")
    t.botao("Edit").click()
    w = t.janela(60, "Edit current settings")
    if w is None:
        raise G.ErroGeo5("A janela Edit current settings não abriu")
    time.sleep(3)
    aba = next(x for x in w.descendants() if x.class_name() == "TEnvTabControlInPageControl")

    def campos(x, n):
        aba.click(coords=(x, 11))
        time.sleep(2)
        cs = t.campos(w)
        if len(cs) != n:
            raise G.ErroGeo5(f"A janela Settings mostrou {len(cs)} campos e o programa esperava {n}")
        return cs
    cs = campos(255, 4)                                       # Spread Footing: e, SFv, SFh, SFt
    t.lista(t.ctrl("TEnvDropDown", w)[1], METODOS[q["metodo"]])
    for cp, k, casas in zip(cs, ("e_adm", "FS_v", "FS_h"), (3, 2, 2)):
        t.digitar(cp, q[k], casas)
    t.digitar(campos(170, 1)[0], q["pct"], 1)                 # Settlement
    t.digitar(campos(60, 2)[0], q["gama_c"], 2)               # Materials and standards
    t.botao("OK", w).click()
    time.sleep(2)
    t.erro()


def fundacao(t, c):
    g = c["geometria"]
    abre(t, "Foundation")
    d = min(t.ctrl("TEnvDropDown"), key=lambda x: x.rectangle().left)
    nomes = [k for k in ("hz", "d", "t", "tv", "s1", "s2") if k != "tv" or "tv" in g]
    for _ in range(4):                                        # com o PC ocupado uma tecla se perde e sai outro tipo
        t.lista(d, TIPOS.index(g["forma"]))
        esq, dr = t.colunas()[:2]
        if len(esq) == len(nomes):
            break
    if len(esq) != len(nomes):
        raise G.ErroGeo5(f"O quadro Foundation mostrou {len(esq)} campos e o programa esperava {len(nomes)}")
    digitar_varios(t, [(cp, {**c, **g}[k], 2) for cp, k in zip(esq, nomes)])
    t.digitar(dr[0], c["gama_reaterro"])


def geometria(t, c):
    g = c["geometria"]
    abre(t, "Geometry")
    if g["forma"] != "strip":
        t.lista(max(t.ctrl("TEnvDropDown"), key=lambda x: x.rectangle().left), 0 if g["pilar"] == "ret" else 1)
    bas, ext = CAMPOS[g["forma"]]
    bas = bas + (("cx",) if g["forma"] == "strip" else ("cx", "cy") if g["pilar"] == "ret" else ("c",))
    cols = t.colunas(ativos=False)
    for _ in range(3):                                        # com o PC ocupado uma tecla se perde e sai outro tipo de sapata
        fixas = 2 if g["forma"] in ("strip", "eccentric", "step_eccentric", "batter_eccentric") else 0
        if len(cols[0]) >= len(bas) + fixas and (not ext or len(cols) > 1 and len(cols[1]) == len(ext)):
            break
        fundacao(t, c)
        abre(t, "Geometry")
        if g["forma"] != "strip":
            t.lista(max(t.ctrl("TEnvDropDown"), key=lambda x: x.rectangle().left), 0 if g["pilar"] == "ret" else 1)
        cols = t.colunas(ativos=False)
    if g["forma"] in ("strip", "eccentric", "step_eccentric", "batter_eccentric"):
        cols[0] = cols[0][2:]                                 # x e y totais: calculados pelo GEO5, não se digitam
    if len(cols[0]) < len(bas) or (ext and len(cols[1]) != len(ext)):
        raise G.ErroGeo5(f"O quadro Geometry mostrou {[len(x) for x in cols]} campos e o programa esperava {len(bas)} e {len(ext)}")
    digitar_varios(t, [(cp, g[k], 3) for cp, k in zip(cols[0], bas)] + [(cp, g[k], 3) for cp, k in zip(cols[1] if ext else [], ext)])


def material(t, c):
    m = c["material"]
    abre(t, "Material")
    t.digitar(t.campos()[0], m["gama_conc"])
    for k, (item, padrao) in enumerate(((CONCRETOS.index(int(m["fck"])), 2), (ACOS.index(int(m["fyk"])), 1))):
        if item == padrao:
            continue
        bs = sorted([b for b in t.ctrl("TEnvButton") if b.window_text().replace("&", "") == "Catalog"], key=lambda b: b.rectangle().left)
        bs[k].click()
        w = t.janela()
        if w is None:
            raise G.ErroGeo5("A janela Catalog of materials não abriu")
        for tecla in ["{HOME}"] + ["{DOWN}"] * item:
            w.type_keys(tecla, set_foreground=True)
            time.sleep(0.2)
        t.botao("OK", w).click()
        time.sleep(0.8)


def agua(t, c):
    for texto, k, chave in (("Ground water", 0, "na"), ("Incompressible subsoil", 1, "nip")):
        if c[chave] < 1e3:
            abre(t, "GWT + subsoil")
            t.marcar(texto, True)
            t.digitar(t.campos(ativos=False)[k], c[chave])


def contato(t, c):
    """Footing bottom: atrito e adesão da base informados (input parameters of contact base-soil)."""
    ct = c["contato"]
    if ct["tipo"] == "profile":
        return
    abre(t, "Footing bottom")
    t.lista(t.ctrl("TEnvDropDown")[0], 1)
    t.lista(t.ctrl("TEnvDropDown")[1], 0 if ct["tipo"] == "angle" else 1)
    cs = t.campos()
    if len(cs) != 2:
        raise G.ErroGeo5(f"O quadro Footing bottom mostrou {len(cs)} campos e o programa esperava 2")
    t.digitar(cs[0], ct["psi"] if ct["tipo"] == "angle" else ct["mu"])
    t.digitar(cs[1], ct["a"])


def cargas(t, c):
    abre(t, "Load - LC")
    t.botao("Add").click()
    for q in c["cargas"]:
        w = t.janela(titulo="New load")
        if w is None:
            raise G.ErroGeo5("A janela New load não abriu")
        cs = t.campos(w)
        t.texto(cs[0], q["nome"])
        ks = ("N", "My", "Hx") if c["geometria"]["forma"] == "strip" else ("N", "Mx", "My", "Hx", "Hy")
        if len(cs) != len(ks) + 1:
            raise G.ErroGeo5(f"A janela New load mostrou {len(cs)} campos e o programa esperava {len(ks) + 1}")
        for cp, k in zip(cs[1:], ks):
            t.digitar(cp, q[k])
        next(b for b in t.ctrl("TEnvRadioButton", w) if b.window_text() == q["tipo"]).click()
        time.sleep(0.3)
        t.botao("Add", w).click()
        time.sleep(0.8)
        t.erro()
    for _ in range(4):
        w = t.janela(1, "New load")
        if w is None:
            return
        t.botao("Cancel", w).click()
        time.sleep(0.8)


def preencher(t, c, log=print):
    for nome, f in (("Settings", ajustes), ("Foundation", fundacao), ("Geometry", geometria), ("Material", material), ("GWT + subsoil", agua), ("Footing bottom", contato), ("Load", cargas)):
        log(f"  quadro {nome}")
        f(t, c)


def tem_dimensionamento(c):
    """O GEO5 não tem o quadro Dimensioning para as sapatas circulares."""
    return c["geometria"]["forma"] not in ("circular", "step_circular") and not c.get("so_solo")


def dimensionamento(t, c):
    a = c["armadura"]
    abre(t, "Dimensioning")
    cols = t.colunas(ativos=True)
    for cp, v, casas in [(cp, a[k], n) for col, e in zip(cols, "xy") for cp, k, n in zip(col, (f"n{e}", f"cob_{e}", f"phi_{e}"), (0, 1, 1))]:
        t.digitar(cp, v, casas)


def capacidade(t, c):
    abre(t, "Bearing cap.")
    t.lista(t.ctrl("TEnvDropDown")[1], 0)                     # Shape of contact stress: rectangle
    t.lista(t.ctrl("TEnvDropDown")[2], FRENTE.index(c["frente"]))


def recalque(t, c):
    abre(t, "Settlement")
    t.lista(t.ctrl("TEnvDropDown")[1], GEOST.index(c["geost"]))
    for ck in sorted((x for x in t.ctrl("TEnvCheckBox")), key=lambda x: x.rectangle().top):
        from .tela import marcada
        if marcada(ck) != c["kappa1"]:
            ck.set_focus()
            ck.type_keys("{SPACE}", set_foreground=False)
            time.sleep(0.8)
        break


def nao_levados(c):
    """O que o caso pede e o programa não leva ao GEO5."""
    out = []
    if c["zona"] != "percentage":
        out.append("zona de influência pela resistência estrutural (o GEO5 calcula com 10 % de σor)")
    if c.get("so_solo"):
        out.append("concreto (a sapata equivalente só confere o solo)")
    elif not tem_dimensionamento(c):
        out.append("armadura e punção (o GEO5 não dimensiona sapata circular)")
    return out


def rodar(c, destino, pasta_exe=None, log=print):
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    xml = perfil(c, destino / "perfil_entrada.xml")
    pasta = {"pasta": pasta_exe} if pasta_exe else {}
    fotos = {}
    with trava.usar(log):
        sc = G.Geo5("sheeting_check", log=log, **pasta)
        try:
            sc.abrir()
            sc.importar_xml(xml)
            sc.copiar_dados()
        finally:
            sc.fechar()
        g = G.Geo5("spread_footing", log=log, **pasta)

        def foto(nome):
            try:
                from .foto import foto as tirar
                arq = destino / f"geo5_{nome}.png"
                im = tirar(g.main.handle)
                im.crop((8, 8, im.width - 8, im.height - 8)).save(arq)
                fotos[nome] = str(arq)
            except Exception as e:  # noqa: BLE001
                log(f"  (print {nome} não saiu: {e})")
        try:
            g.abrir()
            g.colar_dados_novo()
            log("Preenchendo o Spread Footing")
            t = Tela(g, destino)
            preencher(t, c, log)
            foto("cargas")
            abre(t, "Geometry")
            foto("geometria")
            log("Analisando: Bearing cap., Settlement e Dimensioning")
            capacidade(t, c)
            foto("capacidade")
            recalque(t, c)
            foto("recalque")
            if tem_dimensionamento(c):
                dimensionamento(t, c)
                foto("armadura")
            arq = g.exportar_relatorio(destino / "spread_footing_relatorio.txt")
            try:
                g.salvar_como(destino / "spread_footing.gpa")
            except Exception as e:  # noqa: BLE001
                log(f"  (projeto do Spread Footing não salvo: {e})")
        except Exception:
            foto("erro")
            raise
        finally:
            g.fechar()
    r = ler_relatorio(G.ler_relatorio(arq))
    conferir_entrada(c, r)
    r.update(fotos=fotos, legendas=LEGENDAS, relatorio=str(arq), nao_levados=nao_levados(c))
    return r


# ------------------------------------------------------------------ relatório
def _f(x):
    return float(x.strip().replace("\u2212", "-").replace(",", "."))


NUM = r"(-?\d+(?:,\d+)?(?:E[+-]?\d+)?)"


def ler_relatorio(txt):
    """Valores do relatório em texto (colunas separadas por tabulação)."""
    t = re.sub(r"[ \xa0]*\t[ \xa0\t]*", "\t", txt.replace("\r", ""))

    def um(rotulo, trecho=t, obrig=False):
        m = re.search(re.escape(rotulo) + r"[^\n=]*=\s*" + NUM, trecho)
        if not m and obrig:
            raise G.ErroGeo5(f"O relatório do GEO5 não trouxe: {rotulo}")
        return _f(m[1]) if m else None

    def parte(ini, fim):
        i = t.find(ini)
        j = t.find(fim, i + 1) if i >= 0 else -1
        return "" if i < 0 else t[i:j if j > 0 else None]
    corrida = "strip footing" in t
    peso = "Computed self weight of strip foundation" if corrida else "Computed weight of spread footing"
    vert, hor = parte("Vertical bearing capacity check", "Verification of load eccentricity"), parte("Horizontal bearing capacity check", "Bearing capacity of foundation")
    rec, dim = parte("Settlement and rotation of foundation - input", "Dimensioning No"), parte("Dimensioning No", "\x00")
    out = {"tipo": (re.search(r"Foundation type: ([^\n\t]+)", t) or [None, ""])[1].strip(), "volume": um("Spread footing volume"),
           "hz": um("Depth from original ground surface"), "d": um("Depth of footing bottom"), "t": um("Foundation thickness"),
           "G": um(peso, obrig=True), "Z": um("Computed weight of overburden", obrig=True),
           "sigma": um("Extreme contact stress", vert, True), "R": um("Design bearing capacity of found. soil", vert, True), "FS_v": um("Factor of safety", vert, True),
           "e_rel": um("Max. overall eccentricity") or um("Maximum eccentricity et") or 0.0, "Spd": um("Design magnitude of earth resistance", hor), "Rh": um("Horizontal bearing capacity\t", hor),
           "H": um("Extreme horizontal force", hor), "FS_h": um("Factor of safety", hor), "s": um("Foundation settlement", rec), "s_centro": um("Settlement of foundation center point", rec),
           "zona": um("Depth of influence zone", rec), "rot_x": um("Rotation in direction of width", rec) if corrida else um("Rotation in direction of x", rec), "rot_y": um("Rotation in direction of y", rec), "rot_max": um("Max. rotation of foundation", rec)}
    m = re.search(r"Analysis for drained conditions :\s*([^\n\t]+)", t)
    out["config"] = {"metodo": m[1].strip() if m else "", **{k: (lambda x: _f(x[1]) if x else None)(re.search(re.escape(rot) + r"[^\d\n]*" + NUM, t)) for k, rot in (
        ("pct", "Coeff. of restriction of influence zone"), ("gama_c", "Partial factor on concrete"), ("e_adm", "Allowable eccentricity"),
        ("FS_v", "Safety factor for vertical bearing capacity"), ("FS_h", "Safety factor for sliding resistance"))}}
    out["cargas"] = [{"nome": m[1].strip(), "tipo": m[2].lower(), **dict(zip(("N", "My", "Hx") if corrida else ("N", "Mx", "My", "Hx", "Hy"), map(_f, m[3].split("\t"))))}
                     for m in re.finditer(r"\n\d+\tYes\t+([^\t\n]+)\t(Design|Service)\t((?:-?[\d,]+\t){2,4}-?[\d,]+)", t)]
    out["flexao"] = {}
    for e in "xy":
        i = dim.find(f"in the direction of {e}")
        if i >= 0:
            s = dim[i:i + 700]
            s = s[:min(k for k in (s.find("in the direction of", 5), s.find("punching"), len(s)) if k > 0)]   # sem MRd quando a taxa é menor que a mínima
            m = re.search(r"MRd\t=\t" + NUM + r"\tkNm\t[<>]\t" + NUM, s)
            b = re.search(r"\n(\d+) prof\. " + NUM + r" mm, cover " + NUM, s)
            if m:
                out["flexao"][e] = {"MRd": _f(m[1]), "MSd": _f(m[2]), "n": int(b[1]) if b else None, "phi": _f(b[2]) if b else None, "cob": _f(b[3]) if b else None}
    p = dim[dim.find("punching"):] if "punching" in dim else ""
    if p:
        c0, c1 = (p[:p.find("Critical section")], p[p.find("Critical section"):]) if "Critical section" in p else (p, "")
        out["puncao"] = {"u0": um("Considered column perimeter", c0), "tsd0": um("Shear stress at the column perimeter", c0), "trd2": um("Resistance at the column perimeter", c0),
                         "F": um("Force transferred by shear strength of foundation", c1), "a": um("Distance of section from the column", c1), "u": um("Section perimeter", c1),
                         "tsd": um("Shear stress at section", c1), "trd1": um("Shear resistance of section", c1)}
    return out


def conferir_entrada(c, r):
    """O GEO5 calculou mesmo o caso pedido?"""
    erros = [f"{k}: GEO5 {r[k]}, caso {c[k]}" for k in ("hz", "d") if r[k] is None or abs(r[k] - c[k]) > 0.0051]
    if len(r["cargas"]) != len(c["cargas"]):
        erros.append(f"o relatório tem {len(r['cargas'])} cargas e o caso tem {len(c['cargas'])}")
    for a, b in zip(r["cargas"], c["cargas"]):
        ks = ("N", "Mx", "My", "Hx", "Hy")
        if a["tipo"] != b["tipo"] or any(abs(a.get(k, 0) - b[k]) > 0.0051 for k in ks):
            erros.append(f"carga {b['nome']}")
    for k, v in configurados(c).items():
        x = r["config"][k]
        if x is None or (x != v if isinstance(v, str) else abs(x - v) > 0.0051):
            erros.append(f"Settings {k}: GEO5 {x}, caso {v}")
    for e, f in r["flexao"].items():
        ar = c["armadura"]
        if f["n"] != ar[f"n{e}"] or abs(f["phi"] - ar[f"phi_{e}"]) > 0.051 or abs(f["cob"] - ar[f"cob_{e}"]) > 0.051:
            erros.append(f"armadura em {e}")
    if erros:
        raise G.ErroGeo5("O GEO5 não ficou com os dados do caso: " + "; ".join(erros))
