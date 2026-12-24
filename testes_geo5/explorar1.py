"""Mapeia os quadros do Spread Footing: fotos, controles e menus. Não grava nada fora de testes_geo5/saida1."""
import sys, time
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from sapata.geo5 import driver as G, trava
from sapata.geo5.foto import foto
S = R / "testes_geo5" / "saida1"; S.mkdir(parents=True, exist_ok=True)
def dump(g, nome):
    with open(S / f"{nome}.txt", "w", encoding="utf-8") as f:
        for c in g.main.descendants():
            try:
                if c.is_visible():
                    r = c.rectangle(); f.write(f"{c.class_name()}|{c.window_text()!r}|{r.left},{r.top},{r.right},{r.bottom}|{c.is_enabled()}\n")
            except Exception: pass
def nome_quadro(g):
    for c in g.main.descendants():
        try:
            if c.class_name().startswith("TSubForm") and c.is_visible(): return c.class_name(), c.window_text()
        except Exception: pass
    return "?", "?"
def main():
    with trava.usar(print, espera=7200):
        g = G.Geo5("spread_footing")
        try:
            g.abrir(); foto(g.main.handle, S / "00_inicio.png"); dump(g, "00_inicio")
            for menu, n in (("i", 19), ("a", 4)):
                for k in range(2 if menu == "i" else 1, n + 1):
                    try:
                        if not g._menu(["%" + menu], g._popup_aberto, tentativas=2, espera=5): print("menu não abriu", menu, k); continue
                        g.main.type_keys("{DOWN}" * k + "{ENTER}", set_foreground=True); time.sleep(1.0)
                        print(menu, k, nome_quadro(g), g._modais(), flush=True)
                        foto(g.main.handle, S / f"{menu}{k:02d}.png"); dump(g, f"{menu}{k:02d}")
                        for w in g.app.windows():
                            if w.is_visible() and w.handle != g.main.handle and w.class_name() != "TApplication":
                                foto(w.handle, S / f"{menu}{k:02d}_modal.png"); w.type_keys("{ESC}"); time.sleep(.6)
                    except Exception as e: print(menu, k, "erro", e, flush=True)
        finally: g.fechar()
main()
