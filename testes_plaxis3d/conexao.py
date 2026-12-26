# -*- coding: utf-8 -*-
"""A trava da conexão: só fala com o PLAXIS 3D. Donos da porta e plxscripting são FALSOS; não testa o PLAXIS."""
import io
import os
import subprocess
import sys
import threading
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "testes_plaxis3d" / "fakes")]
import plxscripting.easy as F  # noqa: E402
import programa_plaxis3d as P  # noqa: E402
from sapata.plaxis3d.base import api  # noqa: E402
from sapata.plaxis3d import servidor as SV  # noqa: E402

BIN = "C:\\Program Files\\Bentley\\"
IN3, OUT3 = BIN + "Plaxis3D\\Plaxis3DInput.exe", BIN + "Plaxis3D\\Plaxis3DOutput.exe"
IN2, OUT2 = BIN + "Plaxis2D\\Plaxis2DXInput.exe", BIN + "Plaxis2D\\Plaxis2DOutput.exe"
falhas = []


def checar(cond, msg):
    print(("ok    " if cond else "FALHA ") + msg)
    if not cond:
        falhas.append(msg)


def recusa(donos, trecho, msg, **kw):
    api.donos_da_porta = lambda p: donos
    F.LOG.clear()
    try:
        api.conectar(10000, "segredo", **kw)
        checar(False, msg)
    except api.ErroPlaxis as e:
        checar(trecho in str(e) and "segredo" not in str(e) and not F.LOG, f"{msg}, sem new_server nem new() ({e})")


original, api.ESPERA_OUTPUT = api.donos_da_porta, 0.0
if os.name != "nt":
    checar(original(10000) is None, "fora do Windows: não dá para consultar")
recusa([IN2], "Plaxis2DXInput.exe", "PLAXIS 2D na porta: recusa")
recusa([IN3, IN2], "Plaxis2DXInput.exe", "3D e 2D na mesma porta (IPv4 e IPv6): recusa")
recusa(["?"], "não consegui identificar", "processo sem nome: recusa")
recusa(None, "não consegui conferir", "consulta impossível: recusa")
recusa([], "nenhum programa", "ninguém na porta: recusa")
recusa([OUT3], "Plaxis3DOutput.exe", "Output do 3D no lugar do Input: recusa")
recusa([OUT2], "Plaxis2DOutput.exe", "Output do 2D: recusa", papel="Output")
recusa([BIN + "Plaxis3D\\python.exe"], "python.exe", "outro programa da pasta do 3D: recusa")
recusa([IN3], "neste computador", "outro computador: recusa", host="192.168.0.9")

api.donos_da_porta = lambda p: [IN3] if p == 10000 else [OUT3]
api.conectar(10000, "x")
api.conectar(10001, "x", papel="Output")
checar([c for c in F.LOG if c[0] == "new_server"] == [("new_server", 10000), ("new_server", 10001)], "PLAXIS 3D, Input e Output: conecta")

F.Server.server_full_name = "PLAXIS 2D 24.02.00.1144"
F.LOG.clear()
try:
    api.conectar(10000, "x")
    checar(False, "servidor que se diz 2D: recusa")
except api.ErroPlaxis as e:
    checar("PLAXIS 2D" in str(e) and ("new",) not in F.LOG, "servidor que se diz 2D: recusa antes do new()")
del F.Server.server_full_name

# a tabela do Windows, montada aqui no formato de MIB_TCPROW_OWNER_PID e MIB_TCP6ROW_OWNER_PID
d = lambda n: n.to_bytes(4, "little")  # noqa: E731
pt = lambda p: p.to_bytes(2, "big") + b"\0\0"  # noqa: E731
v4 = d(2) + d(2) + b"\x7f\0\0\1" + pt(10000) + d(0) + d(0) + d(4321) + d(2) + b"\0" * 4 + pt(135) + d(0) + d(0) + d(9)
v6 = d(1) + b"\0" * 16 + d(0) + pt(10000) + b"\0" * 16 + d(0) + d(0) + d(2) + d(8765)
checar(api._pids_da_tabela(v4, 2, 10000) == {4321} and api._pids_da_tabela(v6, 23, 10000) == {8765}
       and not api._pids_da_tabela(v4, 2, 10001), "lê a porta e o processo na tabela, IPv4 e IPv6")

# pela linha de comando e pelo app
caso = str(RAIZ / "exemplos" / "plaxis3d" / "sapata_isolada.json")
api.donos_da_porta = lambda p: [IN2]
F.LOG.clear()
velho, sys.stdout = sys.stdout, io.StringIO()
rc = P.main(["--caso", caso, "--senha", "x"])
txt, sys.stdout = sys.stdout.getvalue(), velho
checar(rc == 3 and "Plaxis2DXInput.exe" in txt and not F.LOG, "linha de comando com o 2D na porta: para antes de conectar")
t = object.__new__(SV.Trabalho)
t.plaxis_python, t.dizer, t.lock = None, lambda x: None, threading.Lock()
t._rodar({"id": "x"}, {}, [], 10000, "x", False)
checar("Plaxis2DXInput.exe" in t.erro and not F.LOG, "app com o 2D na porta: mostra o programa encontrado")

r = subprocess.run([sys.executable, str(RAIZ / "programa_plaxis3d.py"), "--caso", str(RAIZ / "exemplos/plaxis3d/divisa_viga.json"),
                    "--sem-plaxis3d"], capture_output=True, env=dict(os.environ, PYTHONIOENCODING="cp1252"))
checar(r.returncode == 0 and "γ" in r.stdout.decode("utf-8"), "resumo com a saída em arquivo no Windows (cp1252)")

print(f"\n{len(falhas)} falha(s)")
sys.exit(1 if falhas else 0)
