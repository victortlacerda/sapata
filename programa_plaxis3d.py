"""Sapata: locação, modelo, cálculo e resultados no PLAXIS 3D 2024.2.

    python programa_plaxis3d.py                                interface no navegador (recomendado)
    python programa_plaxis3d.py --caso x.json                  roda sem a interface: monta, calcula e lê os resultados
    python programa_plaxis3d.py --caso x.json --sem-plaxis3d   só confere os dados e mostra o resumo
    python programa_plaxis3d.py --caso x.json --so-montar      monta e salva o modelo, sem calcular
"""
import argparse
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))


def rodar_caso(a):
    from sapata.plaxis3d import entrada as E
    from sapata.plaxis3d.base import api
    from sapata.plaxis3d.servidor import RESULTADOS, executar
    try:
        caso, av = E.ler(a.caso)
        der = E.derivados(caso)
    except (OSError, ValueError, KeyError) as e:      # inclui JSON e contrato inválidos
        print(f"ERRO nos dados: {e}")
        return 2
    print(E.resumo(caso, der))
    for x in av:
        print("  - " + x)
    if a.sem_plaxis3d:
        return 0
    resultados = Path(a.pasta or AQUI / RESULTADOS)
    base, n = caso["id"], 2
    while (resultados / caso["id"]).exists():      # não apaga rodada anterior
        caso["id"], n = f"{base}_{n}", n + 1
    try:
        api.garantir_plxscripting(a.plaxis_python)
        senha = api.ler_senha(a.senha)
        s_i, g_i = api.conectar(a.porta_plaxis, senha)
    except api.ErroPlaxis as e:
        print(f"\nNão conectei ao PLAXIS 3D: {e}")
        return 3
    except Exception as e:  # noqa: BLE001
        print(f"\nNão conectei ao PLAXIS 3D: {e}\nConfira: Input aberto, servidor de scripts ativo e a senha do 3D.")
        return 3
    pasta = resultados / caso["id"]
    r = executar(s_i, g_i, caso, der, av + der["avisos"], pasta, senha, not a.so_montar)
    print("\n" + (("INCOMPLETO: " if r.get("incompleto") else "FALHOU: ") + str(r["erro"]) if r["erro"] else "OK"))
    if r["parou"]:
        print(f"A fase Carga parou antes de {E.br(caso['modelo']['fator_carga'])} × a carga de serviço"
              + (f": chegou a {E.br(r['fator_atingido'])} ×." if r.get("fator_atingido") else "."))
    for s in r.get("resumo") or []:
        print(f"  {s['sapata']:<10} {E.br(s['carga_kN'], 0):>8} kN   recalque {E.br(s['recalque_mm'], 1)} mm")
    for x in r["avisos"][len(av) + len(der["avisos"]):]:
        print("(aviso) " + x)
    print(f"Pasta: {pasta}")
    return 0 if r["ok"] else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--caso", help="JSON salvo pelo app ou caso.json de uma rodada")
    ap.add_argument("--sem-plaxis3d", action="store_true")
    ap.add_argument("--so-montar", action="store_true")
    ap.add_argument("--porta", type=int, default=8790, help="porta da interface")
    ap.add_argument("--sem-navegador", action="store_true")
    ap.add_argument("--porta-plaxis", type=int, default=10000, help="porta do servidor de scripts do PLAXIS 3D")
    ap.add_argument("--senha", help="senha do servidor de scripts ou arquivo .txt; sem ela, o programa pergunta")
    ap.add_argument("--plaxis-python", help="site-packages do Python do PLAXIS")
    ap.add_argument("--pasta", help="pasta dos resultados (padrão: resultados\\plaxis3d)")
    a = ap.parse_args(argv)
    for saida in (sys.stdout, sys.stderr):      # com a saída em arquivo, o Windows usa cp1252, que não tem γ nem φ
        if saida is not None and hasattr(saida, "reconfigure") and not saida.isatty():
            saida.reconfigure(encoding="utf-8")
    if a.caso:
        return rodar_caso(a)
    from sapata.plaxis3d.servidor import servir
    servir(a.porta, not a.sem_navegador, a.plaxis_python)
    return 0


if __name__ == "__main__":
    sys.exit(main())
