"""Cola o perfil do exemplo, percorre os tipos de sapata, abre a janela de carga, o material e as análises. Fotos em saida2."""
import sys, time
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from sapata import caso
from sapata.geo5 import driver as G, trava
from sapata.geo5.foto import foto
from sapata.geo5.perfil_xml import gerar_xml
S = R / "testes_geo5" / "saida2"; S.mkdir(parents=True, exist_ok=True)
def dump(w, nome):
    try: foto(w.handle, S / f"{nome}.png")
    except Exception as e: print("foto", nome, e)
    with open(S / f"{nome}.txt", "w", encoding="utf-8") as f:
        for c in w.descendants():
            try:
                if c.is_visible():
                    r = c.rectangle(); f.write(f"{c.class_name()}|{c.window_text()!r}|{r.left},{r.top},{r.right},{r.bottom}|{c.is_enabled()}\n")
            except Exception: pass
def modal(g):
    for _ in range(8):
        try:
            for w in g.app.windows():
                if w.is_visible() and w.handle != g.main.handle and w.class_name() != "TApplication": return w
            return None
        except Exception: time.sleep(.4)
def ctrls(w, cl):
    for _ in range(8):
        try: return ctrls_(w, cl)
        except Exception: time.sleep(.4)
    return ctrls_(w, cl)
def ctrls_(w, cl):
    cs = [c for c in w.descendants() if c.class_name() == cl and c.is_visible()]
    return sorted(cs, key=lambda c: (c.rectangle().top, c.rectangle().left))
def sub(g):
    for _ in range(8):
        try: return next(c for c in g.main.descendants() if c.class_name().startswith("TSubForm") and c.is_visible())
        except Exception: time.sleep(.4)
def quadro(g, menu, k):
    g._menu(["%" + menu], g._popup_aberto); g.main.type_keys("{DOWN}" * k + "{ENTER}", set_foreground=True); time.sleep(1.2)
def passo(nome, f):
    try: f(); print("ok", nome, flush=True)
    except Exception as e: print("ERRO", nome, repr(e)[:300], flush=True)
c = caso.ler(R / "exemplos/sapata_centrada.json")
p = {"camadas": [{**x, "Eoed": x["Eoed"] * 1000, "delta": 0.0} for x in c["camadas"]], "q": 0, "h1": c["na"], "h2": 1e6}
xml = gerar_xml(p, c["na"] + 1, S / "perfil.xml")
with trava.usar(print, espera=7200):
    t0 = time.time(); sc = G.Geo5("sheeting_check")
    try: sc.abrir(); sc.importar_xml(xml); sc.copiar_dados()
    finally: sc.fechar()
    g = G.Geo5("spread_footing")
    try:
        g.abrir(); g.colar_dados_novo(); dump(g.main, "00_colado")
        def carga():
            quadro(g, "i", 7)
            next(b for b in ctrls(sub(g), "TEnvButton") if b.window_text() == "Add").click(); time.sleep(1.2)
            for k, v in enumerate((900, 30, -60, 40, 15)):
                w = modal(g)
                if k == 0: dump(w, "carga_a")
                cs = ctrls(w, "TEnvTextInputControl"); q = cs[-5 + k]
                q.click(); q.type_keys("^a{BACKSPACE}" + str(v) + "{TAB}", set_foreground=True); time.sleep(.3)
            dump(modal(g), "carga_b")
            next(b for b in ctrls(modal(g), "TEnvButton") if b.window_text().strip("& ") == "Add").click(); time.sleep(1)
            dump(modal(g), "carga_c")
            for d, _ in enumerate(ctrls(modal(g), "TEnvDropDown")):
                x = ctrls(modal(g), "TEnvDropDown")[d]; x.set_focus(); x.type_keys("{DOWN}", set_foreground=False); time.sleep(.4)
            dump(modal(g), "carga_d")
        passo("carga", carga)
        for _ in range(3):
            w = modal(g)
            if w is not None: w.type_keys("{ESC}"); time.sleep(.7)
        def material():
            quadro(g, "i", 10); t = ctrls(sub(g), "TEnvButton"); nomes = [b.window_text() for b in t]
            for n, b in enumerate(t):
                quadro(g, "i", 10); ctrls(sub(g), "TEnvButton")[n].click(); time.sleep(1.2)
                w = modal(g)
                if w is not None: dump(w, f"mat{n}_{nomes[n].replace('&','').replace(' ','')}"); w.type_keys("{ESC}"); time.sleep(.6)
        def agua():
            quadro(g, "i", 12)
            next(b for b in ctrls(sub(g), "TEnvCheckBox") if b.window_text() == "Ground water").click(); time.sleep(.6); dump(g.main, "12b")
        def ajustes():
            quadro(g, "i", 2); b = [b for b in ctrls(sub(g), "TEnvButton") if b.window_text().strip("& ") == "Edit"]
            b[0].click(); time.sleep(1.5); dump(modal(g), "ajustes"); modal(g).type_keys("{ESC}"); time.sleep(.8)
        passo("material", material); passo("agua", agua); passo("ajustes", ajustes)
        passo("lista de cargas", lambda: dump(g.main, "07"))
        def analises():
            for k in (1, 2, 3, 4):
                quadro(g, "a", k); time.sleep(1.5); dump(g.main, f"a{k}")
                w = modal(g)
                if w is not None: dump(w, f"a{k}_modal"); w.type_keys("{ESC}"); time.sleep(.6)
        passo("analises", analises)
        passo("relatorio", lambda: g.exportar_relatorio(S / "relatorio.txt"))
        for k in range(11):
            if modal(g) is not None: break
            def tipo(k=k):
                quadro(g, "i", 6); d = ctrls(sub(g), "TEnvDropDown")
                d = min(d, key=lambda c: c.rectangle().left); d.set_focus(); d.type_keys("{HOME}", set_foreground=False); time.sleep(.2)
                for _ in range(k): d.type_keys("{DOWN}", set_foreground=False); time.sleep(.2)
                time.sleep(.5); dump(g.main, f"t{k:02d}_f"); quadro(g, "i", 8); dump(g.main, f"t{k:02d}_g")
            passo(f"tipo {k}", tipo)
        print(round(time.time() - t0), "s")
    finally: g.fechar()
