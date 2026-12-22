# -*- coding: utf-8 -*-
"""App local do radier estaqueado: o servidor de radier3d com as contas, o modelo e a leitura deste pacote.
Porta própria, para os três apps (estacas, radier e radier estaqueado) poderem ficar abertos ao mesmo tempo."""
from __future__ import annotations

from radier3d import servidor as R
from radier3d.servidor import S, gravar_resultado  # noqa: F401  (usados pelo programa e pelos testes)

from . import RAIZ, contas
from .extrair import ExtratorRadierEstaqueado
from .modelo import rodar

PORTA = 8791
APP = "radier-estaqueado-plaxis3d"


def achar_paginas():
    """index.html da locação: primeiro o que mostra a divisão da carga; depois o que o app do radier usaria."""
    lugares = (RAIZ, RAIZ.parent, RAIZ.parent / "plaxis3d-automacao", RAIZ.parent / "radier")
    paginas = [p / "locacao-fundacoes" / "index.html" for p in lugares]
    return tuple(p for p in paginas if p.is_file() and 'id="gDiv"' in p.read_text(encoding="utf-8")) + tuple(S.PAGINAS)


def executar(*a):
    """Mesmos argumentos e resposta de radier3d.servidor.executar, com N, estacas e divisao a mais."""
    ex = []

    class Extrator(ExtratorRadierEstaqueado):          # radier3d cria o extrator; aqui se guardam os avisos dele
        def __init__(self, *b, **c):
            super().__init__(*b, **c)
            ex.append(self)

    R.ExtratorRadier = Extrator
    res = _executar_radier(*a)
    if ex:
        res["avisos"] += ex[0].avisos
    der = a[3]
    for r in res["radiers"]:                            # para a tela desenhar as estacas em planta
        r["estacas"] = [{c: e[c] for c in ("nome", "x", "y", "D")} for e in der["estacas"] if e["radier"] == r["nome"]]
    return res


def criar_handler(trabalho, chave, porta):
    class H(_handler_radier(trabalho, chave, porta)):
        def _enviar(self, dados, tipo, codigo=200):
            if tipo.startswith("text/html"):          # fica depois do script do radier na página, então vale este nome
                dados = dados.replace(b"<head>", b'<head>\n<script>window.__MODELADOR__ = "radier-estaqueado";</script>', 1)
            return super()._enviar(dados, tipo, codigo)
    return H


# radier3d.servidor e estacas3d.servidor leem estes nomes dos próprios módulos; neste processo passam a ser os daqui.
_executar_radier, _handler_radier = R.executar, S.criar_handler
R.APP, R.contas, R.rodar, R.executar = APP, contas, rodar, executar
S.RAIZ, S.RESULTADOS = RAIZ, RAIZ / "resultados"
S.PAGINAS = achar_paginas()
S.criar_handler = criar_handler


def servir(porta=PORTA, abrir=True, plaxis_python=None):
    if not S.PAGINAS:
        raise SystemExit("Falta a página do app: locacao-fundacoes\\index.html com a aba Radier, ao lado desta pasta.")
    R.servir(porta, abrir, plaxis_python)
