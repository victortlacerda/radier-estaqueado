# -*- coding: utf-8 -*-
"""Monta e calcula o radier estaqueado no PLAXIS 3D: a classe do radier (radier3d.modelo) mais as estacas.

Fases: Initial (K0) -> [Escavação] -> Estacas -> Radier -> Carga.
Origem dos comandos: os da estaca são os do Tutorial 1, Caso C, da Bentley (radier estaqueado), como em estaca.plaxis3d; a troca
do tipo de ligação no topo é [não testado]. A ligação rígida é o padrão do PLAXIS com a placa ativa (ver contas.py).
"""
from __future__ import annotations

import json
import os

from estaca.plaxis3d.api import ErroPlaxis, achar, definir, nome_de, opcional, tentar, valor
from radier3d import modelo as RM

from .contas import LIGACOES, componentes, conferir_carga

GRAFIAS_LIGACAO = ("Connection", "ConnectionType")


class RadierEstaqueadoPlaxis3D(RM.RadierPlaxis3D):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.nomes.update({"estacas": {}, "materiais": {}})

    def estruturas_extra(self, caso, der):
        g, log = self.g_i, self.log
        self.etapa(f"{len(der['estacas'])} estaca(s) sob o radier, {len(der['materiais'])} material(is)")
        mats = {m["nome"]: self._mat_estaca(m) for m in der["materiais"]}
        self.nomes["materiais"] = {k: nome_de(v) for k, v in mats.items()}
        ligacao = {r["nome"]: r["ligacao_estacas"] for r in der["radiers"]}
        for e in der["estacas"]:
            res = tentar(log, f"embeddedbeam {e['nome']}",
                         lambda: g.embeddedbeam((e["x"], e["y"], e["z_topo"]), (e["x"], e["y"], e["z_ponta"])),
                         lambda: g.embeddedbeam(e["x"], e["y"], e["z_topo"], e["x"], e["y"], e["z_ponta"]))
            eb = tentar(log, f"objeto da estaca {e['nome']}",
                        lambda: achar(res, "Line").EmbeddedBeam, lambda: achar(res, "Embedded"))
            mat = mats[e["material"]]
            tentar(log, f"material {e['nome']} -> {e['material']}",
                   lambda: g.setmaterial(eb, mat), lambda: setattr(eb, "Material", mat))
            self._ligar(e["nome"], eb, LIGACOES[ligacao[e["radier"]]])
            self.nomes["estacas"][e["nome"]] = {"embedded_beam": nome_de(eb), "radier": e["radier"]}

    def _ligar(self, nome, eb, tipo):
        """Rígida é o padrão: só mexe se o PLAXIS mostrar outra coisa. As outras têm de ser aceitas, senão o caso para:
        calcular com uma ligação diferente da pedida mudaria o resultado sem ninguém ver."""
        def lida():
            for k in GRAFIAS_LIGACAO:
                try:
                    return str(valor(getattr(eb, k)))
                except Exception:  # noqa: BLE001
                    continue
            return None
        atual = lida()
        if tipo == "Rigid" and atual in (None, "Rigid"):
            self.log.append(f"ligação de {nome}: padrão do PLAXIS ({atual or 'não consegui ler'})")
            return
        definir(self.log, eb, GRAFIAS_LIGACAO[0], tipo, GRAFIAS_LIGACAO[1:])

    def fases_extra(self, anterior, caso, der):
        g = self.g_i
        f = self.nova_fase("Estacas", anterior)
        tentar(self.log, "activate EmbeddedBeams",
               lambda: g.activate(g.EmbeddedBeams, f), lambda: [g.activate(eb, f) for eb in g.EmbeddedBeams])
        return f


    def construir(self, caso, der):
        fases = super().construir(caso, der)
        self.conferir_cargas()
        return fases

    def conferir_cargas(self):
        """Relê as cargas ativas na fase Carga, no modo Staged construction, e para se a soma não for a do caso: o PLAXIS
        pode fundir cargas sobrepostas e perder uma delas sem erro. Leitura [não testada no real por este programa]."""
        fase, cargas = self.fases[-1][1], self.nomes["cargas"]

        def ler():
            out = []
            for colecao, campo in (("SurfaceLoads", "sigz"), ("PointLoads", "Fz")):
                if not any(c["objeto"].startswith(colecao[:-1]) for c in cargas):
                    continue
                for o in getattr(self.g_i, colecao):        # sem a coleção não há leitura: melhor falhar que somar zero
                    if componentes(nome_de(o)):
                        ativa = str(valor(o.Active[fase])).strip().lower() in ("true", "1")
                        out.append({"nome": nome_de(o), "ativa": ativa, "valor": float(valor(getattr(o, campo)[fase]))})
            return out
        lidas = self.nomes["cargas_lidas"] = opcional(self.log, "reler as cargas da fase Carga", ler)
        if lidas is None:
            if any(c.get("cantos") for c in cargas):
                raise ErroPlaxis("não consegui reler as cargas no PLAXIS, e com pilar de seção informada elas podem se perder. "
                                 "Parei antes de calcular; veja log_api em modelo_info.json.")
            self.avisos.append("não consegui reler as cargas no PLAXIS para conferir a soma; confira a fase Carga no projeto.")
            return
        aplicada, prevista = conferir_carga(cargas, lidas)
        self.nomes["carga_conferida"] = {"aplicada_kN": aplicada, "prevista_kN": prevista}


CHAVES_ESTACA = ("nome", "x", "y", "z_topo", "z_ponta", "D", "comprimento", "material", "radier", "Rl", "Rp", "R_total")


def rodar(s_i, g_i, caso, der, pasta, senha=None, calcular=True, eco=print):
    """radier3d.modelo.rodar com as estacas; completa o modelo_info.json."""
    info = RM.rodar(s_i, g_i, caso, der, pasta, senha=senha, calcular=calcular, eco=eco, classe=RadierEstaqueadoPlaxis3D)
    info["tipo"] = "radier_estaqueado"
    info["estacas"] = [{k: e[k] for k in CHAVES_ESTACA} for e in der["estacas"]]
    for r in info["radiers"]:
        r["estacas"] = der["por_radier"][r["nome"]]
    with open(os.path.join(pasta, "modelo_info.json"), "w", encoding="utf-8") as fh:
        json.dump(info, fh, ensure_ascii=False, indent=1, default=str)
    return info
