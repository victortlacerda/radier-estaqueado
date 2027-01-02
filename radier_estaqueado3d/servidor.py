# -*- coding: utf-8 -*-
"""App local do radier estaqueado: o servidor de radier3d com as contas, o modelo e a leitura deste pacote.
Porta própria, para os três apps (estacas, radier e radier estaqueado) poderem ficar abertos ao mesmo tempo."""
from __future__ import annotations

import sys

from estaca.plaxis3d import api
from radier3d import servidor as R
from radier3d.servidor import S, gravar_resultado  # noqa: F401  (usados pelo programa e pelos testes)

from . import RAIZ, contas
from .extrair import ExtratorRadierEstaqueado
from .modelo import RM, rodar

PORTA = 8791
APP = "radier-estaqueado-plaxis3d"


def achar_pagina():
    """A página da locação que mostra só radier e estacas: a cópia desta pasta ou a do plaxis3d-automacao ao lado."""
    for p in (RAIZ, RAIZ.parent / "plaxis3d-automacao"):
        p = p / "locacao-fundacoes" / "index.html"
        if p.is_file() and '"radier-estaqueado": [' in p.read_text(encoding="utf-8"):
            return p
    raise SystemExit("Falta a página do app: locacao-fundacoes/index.html, nesta pasta ou no plaxis3d-automacao ao lado.")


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
        falta = ex[0].aviso_incompleto()
        if not ex[0].terminou:
            falta = falta or "o PLAXIS calculou, mas a leitura dos resultados parou no meio"
        if falta and not res.get("incompleto"):      # radier3d pode já ter marcado
            res["ok"], res["incompleto"] = False, True
            res["erro"] = "; ".join(x for x in (res.get("erro"), falta + ". Rode de novo; detalhes em extracao_log.json") if x)
    der = a[3]
    geral = getattr(R, "AVISO_CONTATO", None)           # a conferência já dá este aviso, com o nome do radier
    if geral and any(geral in x for x in der["avisos"]):
        res["avisos"] = [x for x in res["avisos"] if x.lower() != geral.lower()]
    for r in res["radiers"]:                            # para a tela desenhar as estacas em planta
        r["estacas"] = [{c: e[c] for c in ("nome", "x", "y", "D")} for e in der["estacas"] if e["radier"] == r["nome"]]
    return res


# radier3d.servidor e estaca.plaxis3d.servidor leem estes nomes dos próprios módulos; neste processo passam a ser os daqui.
_executar_radier = R.executar
R.APP, R.MODELADOR = APP, "radier-estaqueado"
R.contas, R.rodar, R.executar = contas, rodar, executar
S.RAIZ, S.RESULTADOS = RAIZ, RAIZ / "resultados"
S.PAGINA = achar_pagina()


def pasta_antiga():
    """O que falta nas pastas vizinhas para rodar com segurança, ou None."""
    if not hasattr(api, "exigir_plaxis3d"):
        return ("a pasta estaca está desatualizada: falta a conferência de que é o PLAXIS 3D que atende na porta. "
                "Sem ela, um projeto aberto no PLAXIS 2D poderia ser fechado. Atualize a pasta estaca.")
    if not hasattr(api, "ConexaoPerdida"):
        return ("a pasta estaca está desatualizada: ela não percebe quando o Output do PLAXIS fecha durante a leitura. "
                "Atualize a pasta estaca.")
    if not hasattr(RM.RadierPlaxis3D, "conferir_cargas"):
        return ("a pasta radier está desatualizada: falta a conferência das cargas antes de calcular. "
                "Sem ela, a carga dos pilares poderia se perder sem aviso. Atualize a pasta radier.")
    return None


def _nao_conectar(*a, **k):
    raise api.ErroPlaxis(pasta_antiga())


# O app e o programa conectam por estaca.plaxis3d.api.conectar(). Faltando uma das travas, não conecta.
if pasta_antiga():
    api.conectar = _nao_conectar


def saida_utf8():
    """Com a saída redirecionada, o Windows usa cp1252, que não tem γ nem α."""
    for saida in (sys.stdout, sys.stderr):
        if saida is not None and hasattr(saida, "reconfigure") and not saida.isatty():
            saida.reconfigure(encoding="utf-8")


def servir(porta=PORTA, abrir=True, plaxis_python=None):
    R.servir(porta, abrir, plaxis_python)
