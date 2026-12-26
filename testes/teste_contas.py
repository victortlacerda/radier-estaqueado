# -*- coding: utf-8 -*-
"""Contas do radier estaqueado (sem PLAXIS)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from radier_estaqueado3d import contas as R, servidor  # noqa: E402
from estaca.plaxis3d.entrada import ErroEntrada  # noqa: E402

servidor.saida_utf8()
falhas = []


def checar(cond, msg):
    print(("ok    " if cond else "FALHA ") + msg)
    if not cond:
        falhas.append(msg)


def recusa(fn):
    try:
        fn()
    except ErroEntrada:
        return True
    return False


def est(nome, x, y, z=-1.0, L=12.0, D=0.5):
    return {"nome": nome, "x": x, "y": y, "z_topo": z, "comprimento": L, "D": D}


EL = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]          # em L, com canto reentrante em (4, 4)
r = {"nome": "R1", "contorno": EL, "z": -1.0}
checar(abs(R.distancia_borda(2, 7, EL) - 2) < 1e-9 and abs(R.distancia_borda(6, 6, EL) + 2) < 1e-9, "dentro e fora do L")
novas, por, av = R.associar([r], [est("E1", 2, 2), est("E2", 7, 7), est("E3", 9.9, 2), est("E4", 2, 8, z=-1.5)])
checar(por == {"R1": ["E1", "E3", "E4"]} and novas[1]["radier"] == "", "estaca no vão do L fica fora do radier")
checar(any("E3" in a and "borda" in a for a in av), "avisa a estaca que passa da borda")
checar(novas[3]["z_topo"] == -1 and novas[3]["comprimento"] == 12.5, "topo vai ao plano da placa e a ponta não muda")
checar(not any("E1" in a for a in av), "estaca certa não gera aviso")
checar(recusa(lambda: R.associar([r], [est("E1", 2, 2, z=-4)])), "cotas muito diferentes: recusa")
checar(recusa(lambda: R.associar([r, dict(r, nome="R2")], [est("E1", 2, 2)])), "estaca sob dois radiers: recusa")
d = R.divisao(9000.0, 1000.0, {"E1": 4000.0, "E2": 3000.0})
checar(d["alfa"] == 0.7 and d["contato_kN"] == 3000 and not R.conferir_divisao(d), "7000 de 10000 kN nas estacas: alfa 0,70")
# carga relida: distribuída de 10 kPa em 216 m2 e dois pilares de 0,16 m2 (o segundo sem distribuída embaixo em outro caso)
CG = [{"objeto": "SurfaceLoad_1", "F": 2160.0, "q": 10.0}, {"objeto": "SurfaceLoad_2", "F": 900.0, "q": 5625.0}, {"objeto": "PointLoad_1", "F": 50.0}]


def ped(*itens):
    return [{"nome": n, "valor": v, "ativa": a} for n, v, a in itens]


PT = ("PointLoad_1_1", -50.0, True)
checar(abs(R.carga_aplicada(CG, ped(("SurfaceLoad_1_1", -10, True), ("SurfaceLoad_1_SurfaceLoad_2_1", -10, True), PT)) - 2210) < 1e-6,
       "carga fundida como no real: sobra só a distribuída e a pontual")
checar(abs(R.conferir_carga(CG, ped(("SurfaceLoad_1_1", -10, True), ("SurfaceLoad_1_SurfaceLoad_2_1", -5635, True), PT))[0] - 3110) < 1e-6,
       "soma certa no pedaço sobreposto: 3.110 kN")
checar(abs(R.carga_aplicada(CG, ped(("SurfaceLoad_1_1", -10, True), ("SurfaceLoad_1_2", -10, True), PT)) - 2210) < 1e-6, "distribuída em dois pedaços conta uma vez")
for ruim in (ped(PT), ped(("SurfaceLoad_1_1", -10, False), ("SurfaceLoad_1_SurfaceLoad_2_1", -5635, True), PT), []):
    try:
        R.conferir_carga(CG, ruim)
        checar(False, "carga que falta deveria parar")
    except ValueError as e:
        checar("Parei antes de calcular" in str(e), "carga que falta para o cálculo")
checar(R.componentes("SurfaceLoad_1_SurfaceLoad_12_1") == {"SurfaceLoad_1", "SurfaceLoad_12"}, "nomes dos pedaços fundidos")
# números da rodada de 26/12/2026 no PLAXIS 3D 24.02.00.1144 (exemplo do repositório, solo fictício)
d = R.divisao(8560.0, 1382.4, {"E1": 1045.1, "E2": 1295.1, "E3": 1033.8, "E4": 1013.6, "E5": 1278.7, "E6": 1053.2})
checar(round(d["estacas_kN"]) == 6720 and round(d["alfa"], 2) == .68 and not R.conferir_divisao(d), "forças lidas no PLAXIS real: alfa 0,68")
checar(R.conferir_divisao(R.divisao(100.0, 0.0, {"E1": 150.0})) and R.divisao(0, 0, {})["alfa"] is None, "divisão que não fecha é avisada")
print(f"\n{len(falhas)} falha(s)")
sys.exit(1 if falhas else 0)
