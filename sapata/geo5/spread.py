"""GEO5 Spread Footing: leva o caso, calcula e lê o relatório.

1. Sheeting Check: File > Import > GEO5 XML (solos, camadas e configuração Brasil) e Edit > Copy data;
2. Spread Footing: Edit > Paste data into new project;
3. na tela: Settings, Foundation, Geometry, Material, GWT + subsoil, Footing bottom, Load - LC;
4. Bearing cap., Settlement e Dimensioning;
5. File > Print document em texto; o programa confere que o relatório tem os dados do caso."""
from __future__ import annotations

import time
from pathlib import Path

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
FRENTE = ("not considered", "at rest", "passive", "reduced")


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


def fundacao(t, c):
    g = c["geometria"]
    abre(t, "Foundation")
    d = min(t.ctrl("TEnvDropDown"), key=lambda x: x.rectangle().left)
    t.lista(d, TIPOS.index(g["forma"]))
    esq, dr = t.colunas()[:2]
    nomes = [k for k in ("hz", "d", "t", "tv", "s1", "s2") if k != "tv" or "tv" in g]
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
    cols = t.colunas(ativos=True)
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


def cargas(t, c):
    abre(t, "Load - LC")
    t.botao("Add").click()
    for q in c["cargas"]:
        w = t.janela(titulo="New load")
        if w is None:
            raise G.ErroGeo5("A janela New load não abriu")
        cs = t.campos(w)
        t.texto(cs[0], q["nome"])
        for cp, k in zip(cs[1:6], ("N", "Mx", "My", "Hx", "Hy")):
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
    for nome, f in (("Foundation", fundacao), ("Geometry", geometria), ("Material", material), ("GWT + subsoil", agua), ("Load", cargas)):
        log(f"  quadro {nome}")
        f(t, c)


def dimensionamento(t, c):
    a = c["armadura"]
    abre(t, "Dimensioning")
    cols = t.colunas(ativos=True)
    for cp, v, casas in [(cp, a[k], n) for col, e in zip(cols, "xy") for cp, k, n in zip(col, (f"n{e}", f"cob_{e}", f"phi_{e}"), (0, 1, 1))]:
        t.digitar(cp, v, casas)
