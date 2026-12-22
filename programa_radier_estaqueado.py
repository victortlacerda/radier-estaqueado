# -*- coding: utf-8 -*-
"""PLAXIS 3D - radier estaqueado: confere, monta, calcula e lê os resultados de um caso.

    python programa_radier_estaqueado.py caso.json      JSON do app (contrato v1, com radiers, estacas e solo) ou caso.json
Opções: --so-conferir (não abre o PLAXIS), --so-montar (não calcula), --porta 10000, --senha X (ou arquivo .txt),
        --plaxis-python <site-packages do Python do PLAXIS>, --pasta <pasta de resultados>
Resultados em resultados/<id>/; uma rodada nova não apaga a anterior.
"""
import argparse
import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

from radier_estaqueado3d import contas as C  # noqa: E402  (acha as pastas vizinhas)
from estacas3d import api, entrada as E  # noqa: E402


def senha_plaxis(arg):
    """Como em estacas3d.api.ler_senha, mas procurando antes o arquivo na pasta windows/ deste programa."""
    arq = AQUI / "windows" / "senha_plaxis3d.txt"
    if not arg and not os.environ.get("PLAXIS_PASSWORD") and arq.is_file():
        arg = str(arq)
    return api.ler_senha(arg)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("caso")
    ap.add_argument("--so-conferir", action="store_true")
    ap.add_argument("--so-montar", action="store_true")
    ap.add_argument("--porta", type=int, default=10000)
    ap.add_argument("--senha")
    ap.add_argument("--plaxis-python")
    ap.add_argument("--pasta", default=str(AQUI / "resultados"))
    a = ap.parse_args(argv)
    try:
        caso, avisos = C.ler(a.caso)
        der = C.derivados(caso)
    except (OSError, ValueError) as e:
        print(f"ERRO nos dados: {e}")
        return 2
    print(C.resumo(caso, der))
    for x in avisos:
        print("(aviso) " + x)
    if a.so_conferir:
        return 0
    try:
        api.garantir_plxscripting(a.plaxis_python)
        senha = senha_plaxis(a.senha)
        s_i, g_i = api.conectar(a.porta, senha)
    except Exception as e:  # noqa: BLE001
        print(f"\nNão conectei ao PLAXIS 3D: {e}\nConfira: Input aberto, servidor de scripts ativo na porta e senha do 3D.")
        return 3
    ident, n = caso["id"], 2
    while os.path.exists(os.path.join(a.pasta, caso["id"])):
        caso["id"], n = f"{ident}_{n}", n + 1
    pasta = os.path.join(a.pasta, caso["id"])
    E.salvar(caso, os.path.join(pasta, "caso.json"))
    from radier_estaqueado3d.modelo import rodar
    info = rodar(s_i, g_i, caso, der, pasta, senha=senha, calcular=not a.so_montar)
    print("\n" + ("OK" if info["ok"] else f"FALHOU: {info.get('erro')}"))
    for x in info["avisos"]:
        print("(aviso) " + x)
    if info.get("fases_calc"):            # com ruptura no meio da fase Carga, há resultado até ali
        from radier_estaqueado3d.extrair import ExtratorRadierEstaqueado
        ex = ExtratorRadierEstaqueado(g_i, senha, info)
        try:
            ex.extrair(pasta)
        except Exception as e:  # noqa: BLE001
            print(f"(aviso) calculou, mas a leitura dos resultados falhou: {e}")
        else:
            for x in ex.avisos:
                print("(aviso) " + x)
            for d in ex.dados["divisao"]:
                if d["final"] and d["alfa"] is not None:
                    print(f"Radier {d['radier']}: total {E.br(d['total_kN'], 0)} kN; estacas {E.br(d['estacas_kN'], 0)} kN "
                          f"({E.br(100 * d['alfa'], 0)} %); solo sob o radier {E.br(d['contato_kN'], 0)} kN")
    print(f"Resultados e registro dos comandos em {pasta}")
    return 0 if info["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
