"""Servidor local da interface (http://127.0.0.1:porta). Só atende o próprio computador."""
from __future__ import annotations

import json
import math
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import calculo, caso as C, conjunto as K, dimensionar, fluxo, formas

RAIZ = Path(__file__).resolve().parent.parent
INTERFACE = RAIZ / "interface"
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".png": "image/png",
         ".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
         ".json": "application/json; charset=utf-8", ".txt": "text/plain; charset=utf-8"}
ESTADO = {"rodando": False, "log": [], "resultado": None, "erro": None}
TRAVA = threading.Lock()


def limpo(o):
    """JSON não tem infinito: vira null."""
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {str(k): limpo(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [limpo(v) for v in o]
    return o.item() if hasattr(o, "item") else o


def modelo(g):
    m = formas.montar(g)
    return {**{k: m[k] for k in ("base", "blocos", "pilar", "topo", "px", "py", "X", "Y", "t", "tb", "strip", "circular")}, "tv": g.get("tv"),
            "chanfro": g["forma"].startswith("batter"), "exc": "ax" in formas.FORMAS[g["forma"]]["campos"], "tem_b": "bvx" in formas.FORMAS[g["forma"]]["campos"]}


def catalogo():
    padrao = {"x": 2.0, "y": 1.6, "ax": 0.4, "ay": 0.35, "bx": 1.2, "by": 0.95, "avx": 0.25, "avy": 0.2, "bvx": 0.45, "bvy": 0.4, "cx": 0.4, "cy": 0.3, "c": 0.4, "dp": 2.0, "dvp": 1.1, "L": 10.0, "t": 0.4, "tv": 0.3}
    fs = []
    for k, f in formas.FORMAS.items():
        g = {"forma": k, "pilar": "ret", **padrao}
        if "tv" not in f["alt"]:
            g.pop("tv")
        fs.append({"id": k, "nome": f["nome"], "geo5": f["geo5"], "campos": f["campos"], "alt": f["alt"], "strip": k == "strip", "padrao": padrao, "modelo": modelo(g)})
    for k, f in K.FORMAS.items():
        g, a = K.padroes(k)
        m = K.montar({"forma": k, **g})
        fs.append({"id": k, "nome": f["nome"], "geo5": "o Spread Footing confere só o solo", "conj": True, "strip": False, "campos": f["campos"] + ("cx1", "cy1", "cx2", "cy2"), "alt": f["alt"],
                   "padrao": g, "arm_padrao": a, "armadura": K.por_extenso(k, K.ARMADURA[k]), "rotulos": K.por_extenso(k, K.ROTULOS), "viga": f["viga"], "modelo": K.desenho(m)})
    return {"formas": fs, "rotulos": formas.ROTULOS}


def croqui(caso):
    conj = K.eh(caso)
    c = K.normalizar(caso) if conj else C.normalizar(caso)
    return {**(K.desenho(K.montar(c["geometria"])) if conj else modelo(c["geometria"])), **{k: c[k] for k in ("hz", "d", "s1", "s2", "na", "nip")},
            "camadas": [{k: cm[k] for k in ("nome", "z_topo", "z_base")} for cm in c["camadas"]]}


def resumo_conjunto(caso):
    c = K.normalizar(caso)
    r = K.calcular(c)
    if r["fora"]:
        return {"ok": False, "fora": True, "avisos": r["avisos"]}
    m = r["modelo"]
    dia = []
    for e in r["esforcos"]:
        i = sorted({int(round(k * (len(e["x"]) - 1) / 240)) for k in range(241)} | {int(e["V"].argmin()), int(e["V"].argmax()), int(e["M"].argmin()), int(e["M"].argmax())})
        dia.append({"nome": e["nome"], **{k: [round(float(v), 4) for v in e[k][i]] for k in ("x", "V", "M")}})
    return {"ok": r["ok"], "fora": False, "avisos": r["avisos"], "linhas": r["linhas"], "volume": r["volume"], "tabela": K.tabela_armadura(m, r), "diagramas": dia,
            "peca": K.FORMAS[m["forma"]]["viga"] or "sapata, na direção x",
            "sapatas": [{"nome": e["nome"], "sigma": e["r"]["critica_v"]["cap"]["sigma"], "R": e["r"]["critica_v"]["cap"]["R"], "zona": e["r"]["critica_s"]["rec"]["zona"]} for e in r["eq"]]}


def resumo(caso):
    if K.eh(caso):
        return resumo_conjunto(caso)
    c = C.normalizar(caso)
    r = calculo.calcular(c)
    if r["fora"]:
        return {"ok": False, "fora": True, "avisos": r["avisos"]}
    v, cap, con = r["verificacoes"], r["critica_v"]["cap"], r["critica_c"]["conc"]
    p = r["critica_p"]["conc"]["puncao"]
    lin = [("Capacidade de carga vertical (FS)", r["FS_v"], "≥", c["FS_v"], v["capacidade"], 2), ("Deslizamento (FS)", r["FS_h"], "≥", c["FS_h"], v["deslizamento"], 2),
           ("Excentricidade e/B", r["e_rel"], "≤", c["e_adm"], v["excentricidade"], 3), ("Recalque (mm)", r["s"], "≤", c["s_max"], v.get("recalque"), 1),
           ("Rotação (mm/m)", r["rot"], "≤", c["rot_max"], v.get("rotacao"), 2)]
    lin += [(f"Flexão em {k}: Md/MRd", f["razao"], "≤", 1.0, f["ok"], 2) for k, f in con["flexao"].items()]
    lin.append(("Cisalhamento: maior τSd/τRd" if c["geometria"]["forma"] == "strip" else "Punção: maior τSd/τRd", p["razao"], "≤", 1.0, p["ok"], 2))
    return {"ok": r["ok"], "fora": False, "avisos": r["avisos"], "linhas": [dict(zip(("nome", "valor", "sinal", "limite", "ok", "casas"), x)) for x in lin],
            "sigma": cap["sigma"], "R": cap["R"], "zona": r["critica_s"]["rec"]["zona"], "volume": r["perm"]["V_conc"],
            "armadura": [{"eixo": k, "nec": f["As_nec"] * 1e4 if f["As_nec"] else None, "adot": f["As_adot"] * 1e4, "esp": f["esp"] * 100 if f["esp"] else None, "ok": f["ok"]} for k, f in con["flexao"].items()]}


def _rodar(d):
    try:
        r = fluxo.executar(d["caso"], geo5=bool(d.get("geo5")), formatos=d.get("formatos") or ("pdf", "docx"),
                           log=lambda s: ESTADO["log"].append(str(s)))
        base = Path(r["pasta"])
        ESTADO["resultado"] = {"ok": r["ok"], "pasta": r["pasta"], "comparacao": r["comparacao"],
                               "arquivos": {k: f"/resultados/{base.name}/{Path(v).name}" for k, v in r["arquivos"].items()}}
    except Exception as e:  # noqa: BLE001
        ESTADO["erro"] = str(e)
        if not isinstance(e, C.ErroCaso):
            ESTADO["log"].append(traceback.format_exc())
    finally:
        ESTADO["rodando"] = False


class Tratador(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _enviar(self, b, tipo, cod=200):
        self.send_response(cod)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _json(self, obj, cod=200):
        self._enviar(json.dumps(limpo(obj), ensure_ascii=False, default=str).encode("utf-8"), TIPOS[".json"], cod)

    def _local(self):
        """Só pedidos feitos ao próprio endereço local (impede outra página de usar o servidor)."""
        h = (self.headers.get("Host") or "").split(":")[0]
        o = self.headers.get("Origin")
        return h in ("127.0.0.1", "localhost") and (not o or urlparse(o).hostname in ("127.0.0.1", "localhost"))

    def do_GET(self):
        if not self._local():
            return self.send_error(403)
        u = unquote(urlparse(self.path).path)
        if u == "/api/catalogo":
            return self._json(catalogo())
        if u == "/api/exemplos":
            return self._json([{"nome": p.stem, "caso": json.loads(p.read_text(encoding="utf-8"))} for p in sorted((RAIZ / "exemplos").glob("*.json"))])
        if u == "/api/estado":
            return self._json(ESTADO)
        raiz, rel = (fluxo.RESULTADOS, u[len("/resultados/"):]) if u.startswith("/resultados/") else (INTERFACE, u.strip("/") or "index.html")
        arq = (raiz / rel).resolve()
        if arq.is_relative_to(raiz.resolve()) and arq.is_file() and arq.suffix in TIPOS:
            return self._enviar(arq.read_bytes(), TIPOS[arq.suffix])
        self.send_error(404)

    def do_POST(self):
        if not self._local():
            return self.send_error(403)
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            u = urlparse(self.path).path
            if u == "/api/croqui":
                return self._json(croqui(d["caso"]))
            if u == "/api/calcular":
                return self._json(resumo(d["caso"]))
            if u == "/api/otimizar":
                return self._json(K.buscar(K.normalizar(d["caso"])) if K.eh(d["caso"]) else dimensionar.buscar(C.normalizar(d["caso"])))
            if u == "/api/armar":
                n = K.armar(K.normalizar(d["caso"]))
                if n is None:
                    raise C.ErroCaso("A seção de concreto não resiste com nenhuma armadura: aumente a altura ou a largura.")
                return self._json({"armadura": n["armadura"]})
            if u == "/api/executar":
                (K if K.eh(d["caso"]) else C).normalizar(d["caso"])
                with TRAVA:
                    if ESTADO["rodando"]:
                        return self._json({"erro": "Já há um cálculo rodando"}, 409)
                    ESTADO.update(rodando=True, log=[], resultado=None, erro=None)
                threading.Thread(target=_rodar, args=(d,), daemon=True).start()
                return self._json({"ok": True})
        except (C.ErroCaso, KeyError, ValueError, TypeError, ArithmeticError) as e:
            return self._json({"erro": str(e)}, 400)
        self.send_error(404)


class Servidor(ThreadingHTTPServer):
    allow_reuse_address = False            # no Windows, True deixaria dois programas na mesma porta


def servir(porta=8801, abrir=True):
    for p in range(porta, porta + 20):         # outro programa pode estar usando a porta: tenta a seguinte
        try:
            srv = Servidor(("127.0.0.1", p), Tratador)
            break
        except OSError:
            continue
    else:
        raise SystemExit(f"As portas {porta} a {porta + 19} estão em uso. Rode com --porta outro número.")
    url = f"http://127.0.0.1:{p}/"
    print(f"Sapata: {url} (feche esta janela para encerrar)", flush=True)
    if abrir:
        webbrowser.open(url)
    srv.serve_forever()
