# -*- coding: utf-8 -*-
"""Lê o Output do radier estaqueado e grava CSV e gráficos. Reaproveita a leitura de estacas3d.extrair.

  - curva carga × recalque dos pontos do radier (carga = ΣMstage × carga do radier, sem o peso próprio);
  - força normal ao longo de cada estaca no fim da fase Carga;
  - divisão da carga entre estacas e contato, no fim da fase Radier (só peso próprio) e ao longo da fase Carga.
A leitura da força normal é [não testado] no PLAXIS real. Compressão positiva.
"""
from __future__ import annotations

import csv
import json
import os

from estacas3d.api import ErroPlaxis, opcional, tentar, valor
from estacas3d.extrair import Extrator, _n, _vals, graficos, mstage, resumo_estacas

from .contas import conferir_divisao, divisao

PASSOS_DIVISAO = 8


class ExtratorRadierEstaqueado(Extrator):
    def __init__(self, g_i, senha, info, **k):
        # a curva de cada ponto usa a carga do radier inteiro
        F = {r["nome"]: r["carga_kN"] for r in info["radiers"]}
        cargas = [{"alvo": p["alvo"], "F": F[p["radier"]]} for p in info["nomes"].get("curva") or []]
        super().__init__(g_i, senha, dict(info, cargas=cargas), **k)
        self.avisos = []

    def _fase(self, nome):
        for f in self.g_o.Phases:
            if str(valor(f.Identification)) == nome:
                return f
        raise ErroPlaxis(f"fase {nome} não encontrada no Output")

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
        self.abrir_output()
        curva = opcional(self.log, "curva", self.curva) or []
        por = opcional(self.log, "forças nas estacas", self.forcas) or {}
        div = opcional(self.log, "divisão da carga", self.divisoes) or []
        if not any(x["final"] for x in div):
            self.avisos.append("não consegui ler a divisão final da carga entre estacas e solo; veja extracao_log.json.")
        self.dados = {"curva": curva, "N": por, "resumo": resumo_estacas(self.info, por), "divisao": div}
        os.makedirs(pasta, exist_ok=True)
        arqs = _gravar(pasta, self.dados)
        with open(os.path.join(pasta, "extracao_log.json"), "w", encoding="utf-8") as fh:
            json.dump(self.log, fh, ensure_ascii=False, indent=1)
        return arqs


def _csv(pasta, nome, cab, linhas):
    p = os.path.join(pasta, nome)
    with open(p, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(cab)
        w.writerows(linhas)
    return p


def _gravar(pasta, d):
    arqs = {}
    if d["curva"]:
        arqs["curva"] = _csv(pasta, "radier_curva.csv", ["ponto", "passo", "SumMstage", "carga_kN", "recalque_mm"],
                             [[r["ponto"], r["passo"], _n(r["SumMstage"]), _n(r["carga_kN"], 1), _n(r["recalque_mm"], 3)]
                              for r in d["curva"]])
    if any(d["N"].values()):
        arqs["N"] = _csv(pasta, "estacas_N.csv", ["estaca", "z_m", "N_kN_compressao_positiva"],
                         [[k, _n(r["z"], 3), _n(r["N"], 1)] for k, rs in d["N"].items() for r in rs])
        ch = ["N_topo_kN", "N_ponta_kN", "atrito_kN", "R_lateral_kN", "R_ponta_kN", "R_total_kN", "mobilizado_pct"]
        arqs["resumo"] = _csv(pasta, "estacas_resumo.csv", ["estaca"] + ch,
                              [[r["estaca"]] + [_n(r.get(k), 1) for k in ch] for r in d["resumo"]])
    if d["divisao"]:
        ch = ["carga_kN", "peso_radier_kN", "total_kN", "estacas_kN", "contato_kN"]
        arqs["divisao"] = _csv(pasta, "divisao_carga.csv", ["radier", "fase", "SumMstage"] + ch + ["alfa"],
                               [[r["radier"], r["etapa"], _n(r["SumMstage"])] + [_n(r[k], 1) for k in ch] + [_n(r["alfa"], 3)]
                                for r in d["divisao"]])
    arqs.update(graficos(pasta, d["curva"], d["N"]))
    return arqs
