"""Vários casos numa sessão do Spread Footing, para acertar as convenções do cálculo. Saída em saida3."""
import json, sys, time
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from sapata import caso
from sapata.geo5 import driver as G, spread as P, trava
from sapata.geo5.foto import foto
from sapata.geo5.tela import Tela
S = R / "testes_geo5" / "saida3"; S.mkdir(parents=True, exist_ok=True)
b = caso.ler(R / "exemplos/sapata_centrada.json")
b["armadura"] = dict(nx=20, ny=22, phi_x=16.0, phi_y=16.0, cob_x=40.0, cob_y=60.0)
def cg(*v): return [dict(nome=n, tipo=tp, N=v[0], Mx=v[1], My=v[2], Hx=v[3], Hy=v[4]) for n, tp in (("P1", "design"), ("S1", "service"))]
ge = lambda f, **k: {"forma": f, "pilar": "ret", **k}
CASOS = {
 "A_centrada": dict(geometria=ge("centric", x=2.4, y=2.0, cx=.5, cy=.3, t=.6), cargas=cg(900, 30, -60, 40, 15)),
 "B_so_My": dict(geometria=ge("centric", x=2.4, y=2.0, cx=.5, cy=.3, t=.6), cargas=cg(700, 0, 90, 0, 0)),
 "C_so_Mx_Hy": dict(geometria=ge("centric", x=2.4, y=2.0, cx=.5, cy=.3, t=.6), cargas=cg(700, 90, 0, 0, 30), hz=2.0, d=1.5, na=1.2),
 "D_exc_degrau": dict(geometria=ge("step_eccentric", ax=1.0, ay=.9, bx=1.4, by=1.2, avx=.3, avy=.2, bvx=.5, bvy=.4, cx=.4, cy=.3, t=.4, tv=.5), cargas=cg(1100, -50, 80, -30, 20)),
 "E_exc_chanfro": dict(geometria=ge("batter_eccentric", ax=.7, ay=.6, bx=1.1, by=.9, avx=.1, avy=.15, bvx=.2, bvy=.25, cx=.4, cy=.3, t=.3, tv=.4), cargas=cg(800, 40, 50, 20, -30)),
 "F_corrida": dict(geometria=ge("strip", ax=.6, bx=.8, L=10, cx=.25, t=.45), cargas=cg(280, 0, -15, 12, 0)),
 "G_circular": dict(geometria=dict(forma="circular", pilar="circ", dp=2.4, c=.5, t=.6), cargas=cg(800, 40, -30, 25, 10)),
 "H_rigida": dict(geometria=ge("centric", x=2.4, y=2.0, cx=.5, cy=.3, t=.6), cargas=cg(900, 0, 0, 0, 0), nip=4.0),
 "I_deg_circ": dict(geometria=ge("circ_step", x=2.4, y=2.0, dvp=1.2, cx=.4, cy=.3, t=.35, tv=.45), cargas=cg(800, 0, 0, 0, 0)),
}
def f(g, n):
    try: foto(g.main.handle, S / f"{n}.png")
    except Exception as e: print("foto", e)
def lista(w, n):
    with open(S / f"{n}.txt", "w", encoding="utf-8") as h:
        for c in w.descendants():
            try:
                r = c.rectangle(); h.write(f"{c.class_name()}|{c.window_text()!r}|{r.left},{r.top},{r.right},{r.bottom}|{c.is_enabled()}|{c.is_visible()}\n")
            except Exception: pass
quais = sys.argv[1:] or list(CASOS)
if __name__ == "__main__":
    xml = P.perfil(b, S / "perfil.xml")
    with trava.usar(print, espera=20000):
        t0 = time.time(); sc = G.Geo5("sheeting_check")
        try: sc.abrir(); sc.importar_xml(xml); sc.copiar_dados()
        finally: sc.fechar()
        g = G.Geo5("spread_footing"); t = Tela(g, S)
        try:
            g.abrir()
            for i, n in enumerate(quais):
                c = {**b, **CASOS[n]}; (S / f"{n}.json").write_text(json.dumps(c, default=str), encoding="utf-8")
                try:
                    m = g._visivel("TMsgBox")
                    if m is not None: g._responder(m, ("No", "OK"))
                    if i: g._menu(["%e", "{DOWN}", "{DOWN}", "{DOWN}", "{DOWN}", "{ENTER}"], lambda: g._visivel("TGeoDlgClipboardPaste") or g._visivel("TMsgBox"))
                    m = g._visivel("TMsgBox")
                    if m is not None: g._responder(m, ("No",)); time.sleep(1.5)
                    w = g._visivel("TGeoDlgClipboardPaste")
                    if w is not None: t.botao("OK", w).click(); time.sleep(2)
                    elif not i: g.colar_dados_novo()
                    P.preencher(t, c); P.abre(t, "Geometry"); f(g, n + "_geo")
                    P.abre(t, "Bearing cap.")
                    if n[0] == "A":
                        for k in range(5):
                            t.lista(t.ctrl("TEnvDropDown")[2], k); f(g, f"frente{k}")
                        t.lista(t.ctrl("TEnvDropDown")[1], 1); f(g, "contato1"); t.lista(t.ctrl("TEnvDropDown")[1], 0)
                    t.lista(t.ctrl("TEnvDropDown")[2], 1 if n[0] != "C" else 2); f(g, n + "_cap")
                    P.abre(t, "Settlement"); f(g, n + "_rec"); lista(g.main, n + "_rec")
                    P.dimensionamento(t, c); f(g, n + "_dim")
                    g.exportar_relatorio(S / f"{n}_rel.txt"); print("ok", n, round(time.time() - t0), flush=True)
                except Exception as e:
                    print("ERRO", n, repr(e)[:400], flush=True); f(g, n + "_erro")
                    for _ in range(3):
                        w = t.janela(1)
                        if w: w.type_keys("{ESC}"); time.sleep(.6)
            # por último, porque a janela Edit pode travar a sessão
            P.abre(t, "Footing bottom"); t.lista(t.ctrl("TEnvDropDown")[0], 1); f(g, "contato_solo"); lista(g.main, "contato_solo"); t.lista(t.ctrl("TEnvDropDown")[0], 0)
            import win32gui, win32process
            P.abre(t, "Settings"); pid = win32process.GetWindowThreadProcessId(g.main.handle)[1]; t.botao("Edit").click(); time.sleep(5)
            js = []; win32gui.EnumWindows(lambda h, _: js.append(h) if win32process.GetWindowThreadProcessId(h)[1] == pid and win32gui.IsWindowVisible(h) else None, None)
            for h in js: print("janela", h, win32gui.GetClassName(h), repr(win32gui.GetWindowText(h)), win32gui.GetWindowRect(h), win32gui.IsWindowEnabled(h), flush=True)
            for k, h in enumerate(h for h in js if h != g.main.handle and win32gui.GetClassName(h) != "TApplication"):
                w = g.app.window(handle=h).wrapper_object(); foto(h, S / f"ajustes{k}.png"); lista(w, f"ajustes{k}"); w.type_keys("{ESC}"); time.sleep(1)
        finally: g.fechar()
