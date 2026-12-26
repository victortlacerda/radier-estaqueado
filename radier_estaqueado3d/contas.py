# -*- coding: utf-8 -*-
"""Radier estaqueado: quais estacas ficam sob cada radier, conferências e divisão da carga entre estacas e solo.

Só contas; não fala com o PLAXIS. O radier é definido em radier3d.contas (campos em locacao-fundacoes/CONTRATO.md) e a
resistência das estacas em estaca.plaxis3d.entrada; aqui só entra o que é da combinação dos dois.

Ligação estaca-radier (PLAXIS 3D 2025.1, Reference Manual, "Embedded beams"): se a estaca e a estrutura estão ativas e
têm o mesmo ponto, o nó do topo fica ligado de forma rígida à estrutura; com a estrutura inativa, fica ligado
(rotulado) ao solo. Havendo interface sob a placa, a estaca se liga à placa, e não à interface (corrigido no 2011.01).
Por isso o topo de cada estaca precisa estar exatamente no plano da placa.

Divisão da carga: coeficiente do radier estaqueado (ISSMGE TC 212, Combined Pile-Raft Foundation Guideline, 2013)
    alfa = soma das forças no topo das estacas / carga vertical total
  alfa = 1: só as estacas carregam (grupo com bloco sem contato); alfa = 0: radier sem estacas.
"""
from __future__ import annotations

import copy
import json
import math
import re

from estaca.plaxis3d import contrato_locacao as CL
from estaca.plaxis3d import entrada as E
from estaca.plaxis3d.entrada import ErroEntrada, br
from radier3d import contas as RC
from radier3d.contas import distancia_borda

LIGACOES = {"rigida": "Rigid", "rotulada": "Hinged", "livre": "Free"}
AJUSTE_MAX = 1.0        # m; diferença de cota entre topo da estaca e radier que o programa corrige sozinho


def associar(radiers, estacas):
    """Põe cada estaca no radier que contém o seu centro e leva o topo ao plano da placa, mantendo a ponta.
    radiers: [{"nome", "contorno", "z"}]. Devolve (estacas novas com o campo "radier", {radier: [nomes]}, avisos)."""
    novas, por, avisos = [], {r["nome"]: [] for r in radiers}, []
    for e in estacas:
        e = dict(e, radier="")
        for r in radiers:
            db = distancia_borda(e["x"], e["y"], r["contorno"])
            if db < -1e-6:
                if db > -e["D"] / 2:
                    avisos.append(f"{e['nome']}: parte da estaca cai sob o radier {r['nome']}, mas o centro está fora; "
                                  "ela fica solta do radier.")
                continue
            if e["radier"]:
                raise ErroEntrada(f"{e['nome']}: está sob dois radiers ({e['radier']} e {r['nome']})")
            e["radier"] = r["nome"]
            por[r["nome"]].append(e["nome"])
            if db < e["D"] / 2 - 1e-6:
                avisos.append(f"{e['nome']}: a estaca passa da borda do radier {r['nome']}.")
            dz = r["z"] - e["z_topo"]
            if abs(dz) > 1e-6:
                if abs(dz) > AJUSTE_MAX or e["comprimento"] + dz <= 0:
                    raise ErroEntrada(f"{e['nome']}: topo em z = {br(e['z_topo'])} m e radier {r['nome']} em z = "
                                      f"{br(r['z'])} m; iguale as cotas.")
                avisos.append(f"{e['nome']}: topo levado de z = {br(e['z_topo'])} para {br(r['z'])} m (plano do radier), "
                              f"com a ponta na mesma cota; comprimento {br(e['comprimento'] + dz)} m.")
                e["comprimento"] = round(e["comprimento"] + dz, 6)
                e["z_topo"] = r["z"]
        novas.append(e)
    return novas, por, avisos


def divisao(carga, peso_radier, N_topo):
    """Divisão da carga vertical num instante. Forças em kN, compressão positiva.
    carga = externa aplicada sobre o radier até ali; N_topo = {estaca: N no topo}, das estacas do radier."""
    total = carga + peso_radier
    est = sum(N_topo.values())
    return {"carga_kN": carga, "peso_radier_kN": peso_radier, "total_kN": total, "estacas_kN": est,
            "contato_kN": total - est, "alfa": est / total if total > 1e-9 else None}


def conferir_divisao(d):
    """Avisos sobre um resultado de divisao() que não fecha com o equilíbrio."""
    a = d["alfa"]
    if a is None:
        return []
    if a > 1.02:
        return [f"as estacas somam {br(100 * a, 0)} % da carga: mais do que o total aplicado. Pode ser atrito negativo "
                "sob o radier ou leitura errada da força no topo; confira no Output."]
    if a < 0:
        return ["a soma das forças no topo das estacas deu tração; confira a leitura no Output."]
    return []


# ---------------------------------------------------------------------- carga que chegou ao PLAXIS
# Cargas de superfície sobrepostas são fundidas pelo PLAXIS 3D: visto no real (24.02) com pilar de seção sobre carga distribuída,
# em que todas ficaram com o valor da distribuída e a dos pilares sumiu sem erro. radier3d.contas.cargas recusa essa combinação;
# aqui fica a segunda trava, que relê as cargas e vale para qualquer outra perda.
def componentes(nome):
    """Cargas que formam um pedaço do modo Staged: "SurfaceLoad_1_SurfaceLoad_7_1" -> {"SurfaceLoad_1", "SurfaceLoad_7"}."""
    return frozenset(re.findall(r"(?:Surface|Point)Load_\d+", nome))


def carga_aplicada(cargas, pedacos):
    """Carga vertical ativa no modelo (kN, para baixo) pelos valores relidos do PLAXIS.
    cargas: as do caso com "objeto" (nome no modo Structures); pedacos: [{"nome", "valor", "ativa"}], sigz em kPa ou Fz em kN.
    A área de cada pedaço vem do caso: onde há pilar, a seção dele; na distribuída, o que sobra da área do radier.
    Quem não aparece em pedacos conta como zero, e a soma não bate com a do caso."""
    por = {c["objeto"]: c for c in cargas}
    grupos = {}
    for p in pedacos:
        comp = componentes(p["nome"]) & set(por)
        if comp:
            grupos.setdefault(comp, set()).add(round(p["valor"], 6) if p["ativa"] else 0.0)
    for comp, vals in grupos.items():
        if len(vals) > 1:
            raise ErroEntrada(f"pedaços de {', '.join(sorted(comp))} com valores diferentes: {sorted(vals)}")
    area = {k: c["F"] / c["q"] for k, c in por.items() if c.get("q")}

    def menor(comp):
        return min(comp, key=lambda k: area[k])
    total = 0.0
    for comp, vals in grupos.items():
        v = -next(iter(vals))
        if not comp <= set(area):                 # carga em ponto
            total += v
            continue
        A = area[menor(comp)]
        if len(comp) == 1:
            A -= sum(area[menor(o)] for o in grupos if len(o) > 1 and comp < o and menor(o) not in comp)
        total += v * A
    return total


def conferir_carga(cargas, pedacos):
    """(aplicada, prevista) em kN. Recusa se diferirem mais que 0,5 %."""
    aplicada, prevista = carga_aplicada(cargas, pedacos), sum(c["F"] for c in cargas)
    if abs(aplicada - prevista) > max(0.5, 0.005 * prevista):
        raise ErroEntrada(f"a carga que ficou ativa no PLAXIS soma {br(aplicada, 0)} kN, e a do caso, {br(prevista, 0)} kN. "
                          "Parei antes de calcular; veja cargas_lidas em modelo_info.json.")
    return aplicada, prevista


# ---------------------------------------------------------------------- caso
def de_contrato(dados):
    """Contrato v1 (dicionário) -> (caso, avisos). Exige radier, estacas e solo."""
    loc = CL.ler_dict(dados)
    if not loc.estacas:
        raise ErroEntrada("o arquivo não tem estacas; para radier sem estacas, use a pasta radier")
    caso, _ = RC.de_contrato(dados)
    caso["id"] = E._slug(loc.nome or "obra") + "_radier_estaqueado"
    caso["titulo"] = f"PLAXIS 3D: radier estaqueado - {loc.nome}"[:80]
    caso["estaca"] = E.padrao()["estaca"]
    fck = loc.modelo_estacas.get("fck_MPa")
    if fck is not None:
        caso["estaca"]["fck"] = fck
    caso["estacas"] = [{"nome": e.nome, "x": e.x, "y": e.y, "z_topo": e.z_topo, "comprimento": e.comprimento, "D": e.D,
                        "carga_kN": e.carga_kN} for e in loc.estacas]
    avisos = [a for a in loc.avisos if "sapata" not in a]
    if loc.sapatas:
        avisos.append(f"{len(loc.sapatas)} sapata(s) no arquivo ficaram de fora deste modelo.")
    return caso, avisos


def ler(caminho):
    """JSON do app (contrato v1) ou caso.json de uma rodada anterior -> (caso, avisos)."""
    with open(caminho, encoding="utf-8-sig") as fh:
        dados = json.load(fh)
    if dados.get("formato") == CL.FORMATO:
        return de_contrato(dados)
    if not dados.get("estacas"):
        raise ErroEntrada("o caso não tem estacas")
    caso, avisos = RC.ler(caminho)
    caso["estaca"] = dict(E.padrao()["estaca"], **(caso.get("estaca") or {}))
    return caso, avisos


def derivados(caso):
    """Tudo que o modelo precisa: o der do radier mais estacas, materiais e a lista de estacas de cada radier."""
    estacas, por, av = associar(caso["radiers"], caso["estacas"])
    ex = [c["nome"] for c in caso["camadas"] if "exemplo" in str(c.get("nome", "")).lower()]
    if ex:
        av.insert(0, f"SOLO DE EXEMPLO ({', '.join(ex)}): os parâmetros são fictícios e o resultado só serve para testar o "
                     "programa. Troque pelos da sua sondagem.")
    dentro = [e for e in estacas if e["radier"]]
    fora = [e["nome"] for e in estacas if not e["radier"]]
    if not dentro:
        raise ErroEntrada("nenhuma estaca está sob um radier; confira o contorno e as coordenadas")
    if fora:
        av.append(f"{len(fora)} estaca(s) fora dos radiers ficaram de fora do modelo: {', '.join(fora[:8])}"
                  + ("…" if len(fora) > 8 else "") + ".")
    com_carga = [e["nome"] for e in dentro if e.get("carga_kN")]
    if com_carga:
        av.append(f"a carga informada em {len(com_carga)} estaca(s) não é usada: no radier estaqueado, a carga entra pelo "
                  "radier (distribuída e pilares) e o cálculo mostra quanto chega a cada estaca.")

    base = copy.deepcopy(caso)
    base["dominio"], abaixo = _dominio(caso, dentro)
    der = RC.derivados(base)
    est = E.derivados(E.mesclar(E.padrao(), {
        "id": caso["id"], "nivel_agua": caso["nivel_agua"], "camadas": caso["camadas"], "estaca": caso["estaca"],
        "dominio": der["dominio"], "blocos": {"criar": False}, "estacas": dentro}))
    der.update({k: est[k] for k in ("estacas", "materiais", "E_estaca", "memoria_E")})
    der["por_radier"] = por
    B = max(r["B"] for r in der["radiers"])
    if abaixo < B:
        av.append(f"só {br(abaixo)} m de solo abaixo da ponta das estacas (menos que B = {br(B)} m do radier); o recalque do "
                  "conjunto tende a sair menor. Aumente a profundidade.")
    R = {e["nome"]: e["R_total"] for e in der["estacas"]}
    for r in der["radiers"]:
        n = por[r["nome"]]
        r["estacas"], r["R_estacas_kN"] = n, sum(R[k] for k in n)
        if not n:
            av.append(f"radier {r['nome']}: sem estacas embaixo.")
    der["avisos"] = list(dict.fromkeys(av + der["avisos"] + est["avisos"]))
    return der


def _dominio(caso, estacas):
    """Domínio do radier, aprofundado para as estacas: no mínimo max(5 m, 0,5·L) abaixo da ponta e, se for automático,
    também B do maior radier. Devolve (domínio, metros de solo abaixo da ponta)."""
    d = RC.dominio(caso)
    ponta = max(e["comprimento"] - e["z_topo"] for e in estacas)
    folga = max(5.0, 0.5 * max(e["comprimento"] for e in estacas))
    if not caso.get("dominio"):
        folga = max(folga, max(RC.largura_minima(r["contorno"]) for r in caso["radiers"]))
    d = {k: v for k, v in d.items() if k != "fonte"}
    d["profundidade"] = max(d["profundidade"], math.ceil(ponta + folga))
    return d, d["profundidade"] - ponta


def resumo(caso, der):
    L = [RC.resumo(caso, dict(der, avisos=[])), "Estacas: " + der["memoria_E"]]
    for m in der["materiais"]:
        L.append(f"  {m['nome']}: D {br(m['D'])} m, γ {br(m['gamma'])} kN/m³, T_início {br(m['TSkinStartMax'], 1)} kN/m, "
                 f"T_fim {br(m['TSkinEndMax'], 1)} kN/m, F_max {br(m['FMax'], 0)} kN")
    L.append(f"  {'nome':<8}{'x':>8}{'y':>8}{'topo':>7}{'L':>7}{'D':>6}{'R_lat':>8}{'R_ponta':>9}{'R_total':>9}  radier")
    for e in der["estacas"][:100]:
        L.append(f"  {e['nome'][:7]:<8}{br(e['x']):>8}{br(e['y']):>8}{br(e['z_topo']):>7}{br(e['comprimento']):>7}{br(e['D']):>6}"
                 f"{br(e['Rl'], 0):>8}{br(e['Rp'], 0):>9}{br(e['R_total'], 0):>9}  {e['radier']}")
    if len(der["estacas"]) > 100:
        L.append(f"  ... mais {len(der['estacas']) - 100} estacas")
    for r in der["radiers"]:
        tot = r["carga_kN"] + r["peso_aplicado_kN"]
        L.append(f"Radier {r['nome']}: {len(r['estacas'])} estacas, ligação {r['ligacao_estacas']}; carga total {br(tot, 0)} kN "
                 f"(com o peso aplicado); soma das resistências das estacas {br(r['R_estacas_kN'], 0)} kN")
    if der["avisos"]:
        L += ["Avisos:"] + ["  - " + a for a in der["avisos"]]
    return "\n".join(L)
