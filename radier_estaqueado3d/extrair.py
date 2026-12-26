# -*- coding: utf-8 -*-
"""Lê o Output do radier estaqueado e grava CSV e gráficos.

  - curva carga × recalque, mapas da placa e pressão na interface: leitura de radier3d.extrair;
  - força normal ao longo de cada estaca no fim da fase Carga;
  - divisão da carga entre estacas e contato, no fim da fase Radier (só peso próprio) e ao longo da fase Carga.
Se o Output cair, abre de novo uma vez; o que não vier vai para self.faltas, e o resultado sai como incompleto.
Força normal e divisão da carga já lidas no PLAXIS real (24.02.00.1144). Compressão positiva.
"""
from __future__ import annotations

import json
import os
import re

from estaca.plaxis3d.api import ErroPlaxis, opcional, tentar, valor
from estaca.plaxis3d.entrada import br
from estaca.plaxis3d.extrair import _n, _vals, mstage, resumo_estacas
from radier3d.extrair import ExtratorRadier, _csv

from .contas import conferir_divisao, divisao

PASSOS_DIVISAO = 8


def nome_da_fase(fase):
    """No Output a Identification vem com o código da fase ("Radier [Phase_2]"); no Input, só o nome [visto na 24.02]."""
    return re.sub(r"\s*\[[^\[\]]*\]\s*$", "", str(valor(fase.Identification))).strip()


class ExtratorRadierEstaqueado(ExtratorRadier):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.avisos, self.terminou = [], False

    def _fase(self, nome):
        for f in self.g_o.Phases:
            if nome_da_fase(f) == nome:
                return f
        lidas = ", ".join(str(valor(f.Identification)) for f in self.g_o.Phases)
        raise ErroPlaxis(f"fase {nome} não encontrada no Output (fases lidas: {lidas})")

    def _no_passo(self, tipo, passo):
        """Só no passo pedido: sem cair no resultado da fase inteira, que daria o valor final num passo intermediário."""
        return _vals(tentar(self.log, f"getresults EmbeddedBeam no passo {passo}",
                            lambda: self.g_o.getresults(passo, tipo, "node")))

    def _nos_topo(self, passo):
        """Índice do nó mais alto de cada estaca na lista de resultados. Recusa se faltar estaca ou o nó não for o topo."""
        X, Y, Z = (self._no_passo(self._tipo(k), passo) for k in "XYZ")
        out = {}
        for e in self.info["estacas"]:
            tol = max(0.05, e["D"] / 4)
            perto = [i for i in range(len(X)) if abs(X[i] - e["x"]) < tol and abs(Y[i] - e["y"]) < tol]
            if not perto:
                raise ErroPlaxis(f"{e['nome']}: sem resultados na posição da estaca")
            i = max(perto, key=lambda i: Z[i])
            if abs(Z[i] - e["z_topo"]) > 0.05:
                raise ErroPlaxis(f"{e['nome']}: o nó mais alto lido está em z = {Z[i]:.2f}, e o topo em {e['z_topo']:.2f}")
            out[e["nome"]] = i
        return out, len(X)

    def divisoes(self):
        """[{radier, etapa, SumMstage, carga_kN, peso_radier_kN, total_kN, estacas_kN, contato_kN, alfa}]"""
        tipo_N = self._tipo("N", "N_3D", "Nx")
        instantes = [("Radier", list(self._fase("Radier").Steps.value)[-1], 0.0)]
        passos = list(self._fase("Carga").Steps.value)
        n = len(passos)
        escolhidos = sorted({round((k + 1) * n / PASSOS_DIVISAO) - 1 for k in range(PASSOS_DIVISAO)} - {-1})
        instantes += [("Carga", passos[i], None) for i in escolhidos]
        linhas = []
        for etapa, passo, ms in instantes:
            def ler(passo=passo, ms=ms):
                nos, total = self._nos_topo(passo)
                N = self._no_passo(tipo_N, passo)
                if len(N) != total:
                    raise ErroPlaxis("N e coordenadas com tamanhos diferentes")
                return {e: -N[i] for e, i in nos.items()}, mstage(passo) if ms is None else ms
            lido = opcional(self.log, f"divisão da carga, {etapa}, passo {passo}", ler)
            if lido is None:
                continue
            topos, m = lido
            for r in self.info["radiers"]:
                if r["estacas"]:
                    d = divisao(m * r["carga_kN"], r["peso_aplicado_kN"], {k: topos[k] for k in r["estacas"]})
                    linhas.append(dict(d, radier=r["nome"], etapa=etapa, SumMstage=m, final=passo is passos[-1]))
        for x in linhas:
            if x["final"]:
                self.avisos += [f"radier {x['radier']}: {a}" for a in conferir_divisao(x)]
        return linhas

    def extrair(self, pasta):
        arqs = super().extrair(pasta)           # abre o Output e grava os arquivos do radier
        por = self._ler_etapa("a força normal", lambda: opcional(self.log, "forças nas estacas", self.forcas)) or {}
        div = self._ler_etapa("a divisão da carga", lambda: opcional(self.log, "divisão da carga", self.divisoes)) or []
        self.faltas += _faltas(self.info, por, div)
        self.avisos += _fuste_ligacao_livre(self.info, por)
        self.dados.update(N=por, estacas=_resumo(self.info, por) if any(por.values()) else [], divisao=div)
        arqs.update(_gravar(pasta, self.dados))
        with open(os.path.join(pasta, "extracao_log.json"), "w", encoding="utf-8") as fh:
            json.dump(self.log, fh, ensure_ascii=False, indent=1)
        self.terminou = True
        return arqs


def _resumo(info, por):
    """resumo_estacas sem o que parte da força no topo, nas estacas de ligação livre: ali daria 0 % mobilizado."""
    livres = {e for r in info["radiers"] if r["ligacao_estacas"] == "livre" for e in r["estacas"]}
    return [dict(x, atrito_kN=None, ponta_pct=None, mobilizado_pct=None) if x["estaca"] in livres else x for x in resumo_estacas(info, por)]


def _fuste_ligacao_livre(info, por):
    """Na ligação livre o topo dá zero; mostra a maior força lida no fuste, que é a que interessa à estaca."""
    out = []
    for r in info["radiers"]:
        lidos = [(p["N"], p["z"], k) for k in r["estacas"] for p in por.get(k) or []] if r["ligacao_estacas"] == "livre" else []
        if lidos:
            N, z, nome = max(lidos)
            out.append(f"radier {r['nome']}: ligação livre; a maior força normal lida no fuste foi {br(N, 0)} kN, em {nome}, z = {br(z)} m.")
    return out


def _faltas(info, por, div):
    """O que é desta parte e não veio do Output: qualquer item torna o resultado incompleto."""
    out, sem = [], [e["nome"] for e in info["estacas"] if not por.get(e["nome"])]
    if sem:
        out.append("a força normal " + ("nas estacas" if len(sem) == len(info["estacas"]) else "em " + ", ".join(sem[:6])))
    lidos = {x["radier"] for x in div if x["final"]}
    sem = [r["nome"] for r in info["radiers"] if r["estacas"] and r["nome"] not in lidos]
    if sem:
        out.append("a divisão final da carga entre estacas e solo em " + ", ".join(sem[:6]))
    return out


def _gravar(pasta, d):
    arqs = {}
    if d["estacas"]:
        arqs["N"] = _csv(pasta, "estacas_N.csv", ["estaca", "z_m", "N_kN_compressao_positiva"],
                         [[k, _n(r["z"], 3), _n(r["N"], 1)] for k, rs in d["N"].items() for r in rs])
        ch = ["N_topo_kN", "N_ponta_kN", "atrito_kN", "R_lateral_kN", "R_ponta_kN", "R_total_kN", "mobilizado_pct"]
        arqs["estacas"] = _csv(pasta, "estacas_resumo.csv", ["estaca"] + ch,
                               [[r["estaca"]] + [_n(r.get(k), 1) for k in ch] for r in d["estacas"]])
    if d["divisao"]:
        ch = ["carga_kN", "peso_radier_kN", "total_kN", "estacas_kN", "contato_kN"]
        arqs["divisao"] = _csv(pasta, "divisao_carga.csv", ["radier", "fase", "SumMstage"] + ch + ["alfa"],
                               [[r["radier"], r["etapa"], _n(r["SumMstage"])] + [_n(r[k], 1) for k in ch] + [_n(r["alfa"], 3)]
                                for r in d["divisao"]])
    return arqs
