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
    if a < -0.01:           # com ligação livre, o real deu -0,2 kN em 4.250: ruído, não tração
        return ["a soma das forças no topo das estacas deu tração; confira a leitura no Output."]
    return []


# ---------------------------------------------------------------------- caso
def de_contrato(dados):
    """Contrato v1 (dicionário) -> (caso, avisos). Exige radier, estacas e solo."""
    loc = CL.ler_dict(dados)
    if not loc.estacas:
        raise ErroEntrada("o arquivo não tem estacas; para radier sem estacas, use a pasta radier")
    caso, _ = RC.de_contrato(dados)
    _dominio_da_pagina(caso, dados)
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


def _dominio_da_pagina(caso, dados):
    """A página sempre manda dominio_sugerido, mesmo com os campos em "auto"; app.dominio diz o que a pessoa preencheu.
    O que ficou em "auto" é calculado aqui. Sem app.dominio, o domínio do arquivo vale como escolhido."""
    escolha = (dados.get("app") or {}).get("dominio")
    if not caso["dominio"] or not isinstance(escolha, dict):
        return
    cheio = lambda v: isinstance(v, (int, float)) and math.isfinite(v) and v > 0  # noqa: E731
    auto = [n for n, k in (("lateral", "margem"), ("profundidade", "profundidade")) if not cheio(escolha.get(k))]
    if len(auto) == 2:
        caso["dominio"] = None
    elif auto:
        caso["dominio_auto"] = auto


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
    der["dominio"]["fonte"] = base["dominio"]["fonte"]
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
        r["FS_estacas"], aviso = seguranca_conjunto(r["nome"], r["carga_kN"] + r["peso_aplicado_kN"], r["R_estacas_kN"]) if n else (None, None)
        if aviso:
            av.append(aviso)
        if not n:
            av.append(f"radier {r['nome']}: sem estacas embaixo.")
        elif r["ligacao_estacas"] == "livre":       # no real: N no topo zero, e até 320 kN no meio do fuste
            av.append(f"radier {r['nome']}: com ligação livre, o topo das estacas não recebe carga do radier. A parcela das estacas (medida "
                      "no topo) sai zero por definição, e o atrito e o mobilizado, que partem dela, ficam em branco; isso não quer dizer que elas não trabalham. O solo passa carga a "
                      "elas pelo fuste: veja a força normal ao longo da estaca em estacas_N.csv.")
        else:                       # visto no real com pilar de seção sobre a estaca; com carga em ponto ali, ela esconde o pico
            av.append(f"radier {r['nome']}: momentos e cortantes da placa junto ao topo das estacas não servem para dimensionar. A "
                      "estaca se liga à placa em um ponto, e ali surgem picos, que crescem com o refino e podem ser os máximos da "
                      "tabela e do mapa. No exemplo rodado no PLAXIS real (estaca de 0,50 m, pilar de 0,40 m, placa de 0,80 m), os "
                      "valores só ficaram estáveis a partir de 0,50 m do eixo da estaca. No seu caso, rode com dois refinos e compare "
                      "fora dessa região.")
    der["avisos"] = list(dict.fromkeys(av + der["avisos"] + est["avisos"]))
    return der


FS_NBR6122 = 2.0      # NBR 6122, fator de segurança global da estaca comprimida que leva sozinha a carga


def seguranca_conjunto(nome, carga, R):
    """Soma das resistências das estacas dividida pela carga total, sem contar o contato do radier. Devolve (FS, aviso ou None)."""
    if carga <= 0:
        return None, None
    fs = R / carga
    if fs >= FS_NBR6122:
        return fs, None
    txt = (f"radier {nome}: a soma das resistências das estacas, {br(R, 0)} kN, dividida pela carga total, {br(carga, 0)} kN, dá {br(fs)}")
    if fs < 1:
        return fs, txt + (". As estacas sozinhas não seguram a carga: todas chegam ao limite, e o equilíbrio depende do contato do radier com o solo. "
                          "Verifique à parte a capacidade de carga do conjunto.")
    return fs, txt + (f", abaixo do {br(FS_NBR6122, 1)} que a NBR 6122 pede quando as estacas levam toda a carga. A segurança depende também do contato do radier "
                      "com o solo: verifique à parte a capacidade de carga do conjunto.")


def _dominio(caso, estacas):
    """Domínio do radier, aprofundado para as estacas: no mínimo max(5 m, 0,5·L) abaixo da ponta e, na profundidade
    automática, também B do maior radier. Folga lateral automática: max(1,5·B; 10·D; 5 m). É a mesma regra que a página
    mostra. Devolve (domínio, metros de solo abaixo da ponta)."""
    auto = set(caso.get("dominio_auto") or ()) if caso.get("dominio") else {"lateral", "profundidade"}
    d = RC.dominio(caso)
    B = max(RC.largura_minima(r["contorno"]) for r in caso["radiers"])
    if "lateral" in auto:
        f = max(1.5 * B, 10 * max(e["D"] for e in estacas), 5.0)
        pts = [p for r in caso["radiers"] for p in r["contorno"]]
        for k, i in (("x", 0), ("y", 1)):
            d[k + "min"] = round(min([p[i] for p in pts] + [e[k] - e["D"] / 2 for e in estacas]) - f, 3)
            d[k + "max"] = round(max([p[i] for p in pts] + [e[k] + e["D"] / 2 for e in estacas]) + f, 3)
    ponta = max(e["comprimento"] - e["z_topo"] for e in estacas)
    folga = max(5.0, 0.5 * max(e["comprimento"] for e in estacas))
    if "profundidade" in auto:
        d["profundidade"] = RC.dominio(dict(caso, dominio=None))["profundidade"]
        folga = max(folga, B)
    d["profundidade"] = max(d["profundidade"], math.ceil(round(ponta + folga, 6)))
    d["fonte"] = {2: "automático", 0: "informado"}.get(len(auto), "automático, com " + ("a profundidade informada" if "lateral" in auto else "a folga lateral informada"))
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
                 f"(com o peso aplicado); soma das resistências das estacas {br(r['R_estacas_kN'], 0)} kN"
                 + (f"; fator de segurança do conjunto de estacas, sem contar o radier: {br(r['FS_estacas'])}" if r["FS_estacas"] else ""))
    if der["avisos"]:
        L += ["Avisos:"] + ["  - " + a for a in der["avisos"]]
    return "\n".join(L)
