# -*- coding: utf-8 -*-
"""Monta, calcula e lê um radier estaqueado com um plxscripting FALSO (o de estacas/testes, completado pelo de radier/testes).
Números do Output inventados: testa o fluxo, os comandos enviados e as contas, não as grafias da API real."""
import contextlib
import copy
import csv
import io
import json
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
import radier_estaqueado3d as pacote  # noqa: E402

sys.path.insert(0, str(pacote.achar("estaca", "estaca/plaxis3d") / "testes_plaxis3d" / "fakes"))
sys.path.insert(0, str(pacote.achar("radier", "radier3d") / "testes"))
import plaxis_falso  # noqa: E402  (o falso das estacas mais a placa, do repositório radier)
import plxscripting.easy as F  # noqa: E402

import programa_radier_estaqueado as P  # noqa: E402
from estaca.plaxis3d.entrada import ErroEntrada  # noqa: E402
from estaca.plaxis3d import api  # noqa: E402
from radier_estaqueado3d import contas as C  # noqa: E402
from radier_estaqueado3d.extrair import nome_da_fase  # noqa: E402
from radier3d import modelo as RM  # noqa: E402

P.servidor.saida_utf8()
IN3, OUT3, IN2 = (f"C:\\Program Files\\Bentley\\{x}.exe" for x in ("Plaxis3DInput", "Plaxis3DOutput", "Plaxis2DXInput"))
api.donos_da_porta = lambda porta: [IN3 if porta == 10000 else OUT3]
falhas = []


def checar(cond, msg):
    print(("ok    " if cond else "FALHA ") + msg)
    if not cond:
        falhas.append(msg)


# ---------------------------------------------------------------- Output: N no topo = 100 kN na fase Radier e 100 + 900·ΣMstage na Carga
def fase_saida(nome, n, codigo):
    f = F.Phase(f"{nome} [{codigo}]")                     # como no Output real (24.02.00.1144); no Input vem só o nome
    f._p["Steps"] = F.Valor([F.Obj(f"{nome}_{i}", Reached=F.Obj("Reached", SumMstage=F.Valor(i / n))) for i in range(1, n + 1)])
    return f


NAO_GUARDADOS = set()


class RedeCaiu(OSError):
    """Como requests.exceptions.ConnectionError: não é a do Python, só tem o mesmo nome."""


RedeCaiu.__name__ = "ConnectionError"
QUEDA = {"depois_de": None, "volta": True, "aberturas": 0}      # o Output cai depois de n leituras; "volta" = abrir de novo resolve


def getresults(self, passo, tipo, loc):
    if QUEDA["depois_de"] is not None:
        QUEDA["depois_de"] -= 1
        if QUEDA["depois_de"] < 0:
            raise RedeCaiu("Max retries exceeded: WinError 10061")
    if str(passo) in NAO_GUARDADOS:
        raise RuntimeError("passo não guardado")
    campo = str(tipo).split(".")[-1]
    m = float(passo.Reached.SumMstage) if str(passo).startswith("Carga") else 0.0
    out = {k: [] for k in "XYZN"}
    for x, y, zt, zp in self.e.geom:
        for k in range(10, -1, -1):                       # da ponta para o topo: a ordem não pode importar
            for c, v in zip("XYZN", (x, y, zt + (zp - zt) * k / 10, -(100 + 900 * m) * (1 - .7 * k / 10))):
                out[c].append(v)
    return out.get(campo, [0.0] * len(out["X"]))


_init = plaxis_falso.Saida.__init__


def init(self, entrada):
    _init(self, entrada)
    self.Phases = [fase_saida("Initial phase", 1, "InitialPhase"), fase_saida("Estacas", 1, "Phase_1"),
                   fase_saida("Radier", 3, "Phase_2"), fase_saida("Carga", 20, "Phase_3"),
                   fase_saida("Outra", 1, "Phase_4")]     # depois da Carga: quem só pega a última fase lê errado


plaxis_falso.Saida.__init__, F.Output.getresults = init, getresults
_view, _curva = F.Input.view, F.Output.getcurveresults


def view(self, fase):
    QUEDA["aberturas"] += 1
    if QUEDA["aberturas"] > 1 and QUEDA["volta"]:
        QUEDA["depois_de"] = None
    return _view(self, fase)


F.Input.view = view

# ---------------------------------------------------------------- valor por fase, como no PLAXIS real (24.02.00.1144): o plxscripting
# devolve um PlxProxyIPDouble, que float() recusa com TypeError e print() mostra. O .value ali não foi visto no real.
MODO = {"value": True, "str": True}


class Proxy:
    def __init__(self, v):
        self.v = v

    def __str__(self):
        return str(self.v) if MODO["str"] else "PlxProxyIPDouble"

    @property
    def value(self):
        if not MODO["value"]:
            raise TypeError("sem value por fase")
        return self.v


_por_fase = plaxis_falso.PorFase.__getitem__


def com_proxy(self, fase):
    v = _por_fase(self, fase)
    return Proxy(getattr(v, "v", v))


plaxis_falso.PorFase.__getitem__ = com_proxy
plaxis_falso.PorFase.echo = lambda self: "sem eco"

BASE = json.load(open(AQUI.parent / "exemplos" / "radier_estaqueado_exemplo_plaxis3d.json", encoding="utf-8"))
tmp = tempfile.TemporaryDirectory()


def rodar(dados, *op):
    plaxis_falso.ligar()
    F.SAIDA = None
    arq = Path(tmp.name) / "caso_plaxis3d.json"
    arq.write_text(json.dumps(dados), encoding="utf-8")
    antes = set((Path(tmp.name) / "r").glob("*"))
    cod = P.main([str(arq), "--senha", "segredo123", "--pasta", str(Path(tmp.name) / "r"), *op])
    novas = set((Path(tmp.name) / "r").glob("*")) - antes
    return cod, (novas.pop() if novas else None)


def recusa(dados):
    try:
        C.derivados(C.de_contrato(dados)[0])
    except (ErroEntrada, ValueError) as e:
        return str(e)
    return ""


cod, pasta = rodar(BASE)
info = json.load(open(pasta / "modelo_info.json", encoding="utf-8"))
checar(cod == 0 and info["ok"], f"montou, calculou e leu ({info.get('erro')})")
cmd = [c[0] for c in F.LOG]
checar(cmd.count("embeddedbeam") == 6 and cmd.count("plate") == 1 and cmd.count("pointload") == 6 and cmd.count("surfload") == 1,
       "6 estacas, 1 placa, 6 pilares e a carga distribuída; nenhuma carga solta nas estacas")
vigas = [c for c in F.LOG if c[0] == "embeddedbeam"]
checar(all(v[1][2] == info["radiers"][0]["z"] for v in vigas), "topo das estacas no plano da placa")
checar(info["nomes"]["fases"] == ["Estacas", "Radier", "Carga"], "fases na ordem Estacas, Radier, Carga")
ativ = [(str(c[1]), str(c[2])) for c in F.LOG if c[0] == "activate"]
fases = {str(c[1]): c[3] for c in F.LOG if c[0] == "set" and c[2] == "Identification" and str(c[1]).startswith("Phase")}
checar(fases[ativ[0][1]] == "Estacas" and ativ[0][0] == "EmbeddedBeams" and fases[ativ[1][1]] == "Radier"
       and ativ[1][0].startswith("Plate") and {fases[f] for _, f in ativ[2:]} == {"Carga"}, "cada objeto ativado na fase certa")
checar(not any(c[0] == "set" and c[2] == "Connection" for c in F.LOG), "ligação rígida: fica o padrão do PLAXIS")

with open(pasta / "divisao_carga.csv", encoding="utf-8-sig") as fh:
    div = list(csv.DictReader(fh, delimiter=";"))
num = lambda t: float(t.replace(",", "."))  # noqa: E731
r = info["radiers"][0]
fim, ini = div[-1], div[0]
checar(ini["fase"] == "Radier" and num(ini["estacas_kN"]) == 600 and num(ini["carga_kN"]) == 0, "fase Radier: só o peso próprio")
checar(num(fim["SumMstage"]) == 1 and num(fim["estacas_kN"]) == 6000
       and abs(num(fim["total_kN"]) - r["carga_kN"] - r["peso_aplicado_kN"]) < .1
       and abs(num(fim["alfa"]) - 6000 / (r["carga_kN"] + r["peso_aplicado_kN"])) < 1e-3, "divisão final fecha com o equilíbrio")
checar([nome_da_fase(F.Phase(n)) for n in ("Radier [Phase_2]", "Radier", "Fase [A] [Phase_4]")] == ["Radier", "Radier", "Fase [A]"],
       "nome da fase com e sem o código que o Output acrescenta")
meio = [x for x in div if x["fase"] == "Carga"]
checar(len(meio) == 8 and all(abs(num(x["estacas_kN"]) - 6 * (100 + 900 * num(x["SumMstage"]))) < .2 for x in meio),
       "cada passo usa a força daquele passo")
curva = list(csv.DictReader(open(pasta / "radier_curva.csv", encoding="utf-8-sig"), delimiter=";"))
checar(curva and abs(max(num(x["carga_kN"]) for x in curva) - r["carga_kN"]) < .1, "curva do radier com a carga do radier")
res = json.load(open(pasta / "resultado.json", encoding="utf-8"))
checar(abs(res["resumo"][0]["recalque_max_mm"] - 48) < .01 and (pasta / "radier_placa.csv").is_file() and len(res["estacas"]) == 6
       and res["divisao"][-1]["final"] and len(res["radiers"][0]["estacas"]) == 6, "recalque, momentos, forças e divisão no mesmo resultado")
checar(not any("não veio" in a or "não consegui" in a for a in res["avisos"]), f"sem aviso de leitura {res['avisos']}")
faces = info["nomes"]["refino"]["R1"]
checar(faces and all(f["depois"] == 0.5 for f in faces) and not any("não foi aplicado" in a for a in res["avisos"]),
       f"refino aplicado nas faces do radier e lido de volta {faces}")
checar(any("junto ao topo das estacas não servem para dimensionar" in a and "a partir de 0,50 m do eixo" in a for a in res["avisos"]), "aviso dos picos no topo das estacas no resultado")
checar(any("SOLO DE EXEMPLO" in a for a in res["avisos"]), "solo de exemplo é avisado no resultado")
textos = "".join(p.read_text(encoding="utf-8", errors="ignore") for p in pasta.rglob("*") if p.suffix in (".json", ".csv"))
checar("segredo123" not in textos, "senha não vai para arquivo")
cod, p2 = rodar(BASE)
checar(cod == 0 and p2.name == pasta.name + "_2", "rodar de novo não apaga o resultado anterior")
cod, p3 = None, None
F.LOG.clear()
F.SAIDA = None
checar(P.main([str(pasta / "caso.json"), "--so-conferir"]) == 0 and not F.LOG, "caso.json salvo abre de novo; conferir não toca no PLAXIS")

# a porta 10000 também é a do PLAXIS 2D: new() lá fecharia o projeto aberto
certo = api.donos_da_porta
for donos, quem in (([IN2], "PLAXIS 2D"), (["?"], "programa desconhecido"), (None, "consulta impossível"), ([], "ninguém")):
    api.donos_da_porta = lambda porta, d=donos: d
    cod, pasta2 = rodar(BASE)
    checar(cod == 3 and pasta2 is None and not {c[0] for c in F.LOG} & {"new_server", "new"}, f"porta com {quem}: não conecta nem chama new()")
api.donos_da_porta = certo

NAO_GUARDADOS.update({"Carga_20"})
cod, p4 = rodar(BASE)
log4 = json.load(open(p4 / "extracao_log.json", encoding="utf-8"))
d4 = list(csv.DictReader(open(p4 / "divisao_carga.csv", encoding="utf-8-sig"), delimiter=";"))
checar(num(d4[-1]["SumMstage"]) < 1 and any("[ignorado] divisão" in x for x in log4), "passo sem resultado é pulado, sem inventar valor")
NAO_GUARDADOS.clear()

# a carga que ficou ativa é relida por radier3d, com as estacas no modelo, e tem de bater com a do caso
def sem_calculo():
    return "calculate" not in [c[0] for c in F.LOG]


def lida(pasta):
    return json.load(open(pasta / "modelo_info.json", encoding="utf-8"))


c1 = info["nomes"]["conferencia_cargas"]
checar(abs(c1["ativo_kN"] - 8560) < .01 and len(c1["objetos"]) == 7, "carga em ponto: relidos os 8.560 kN antes de calcular")
MODO["value"] = False
cod, p6 = rodar(BASE)
checar(cod == 0 and abs(lida(p6)["nomes"]["conferencia_cargas"]["ativo_kN"] - 8560) < .01, "sem .value por fase: lê pelo texto e calcula")
MODO["str"] = False
cod, p6 = rodar(BASE)
checar(cod == 1 and sem_calculo(), f"nenhuma forma de leitura funciona: para antes de calcular ({lida(p6)['erro'][:90]})")
MODO.update(value=True, str=True)
plaxis_falso.FALHAS.add("ponto")
cod, _ = rodar(BASE)
checar(cod == 1 and sem_calculo(), "um pilar que não foi ativado: para antes de calcular")
plaxis_falso.FALHAS.clear()

# pilar com seção sobre a carga distribuída, com uma estaca embaixo de cada um
S = json.load(open(AQUI.parent / "exemplos" / "radier_estaqueado_exemplo_pilar_040_plaxis3d.json", encoding="utf-8"))
for modo in (True, False):
    MODO["value"] = modo
    cod, p7 = rodar(S)
    i7 = lida(p7)
    checar(cod == 0 and abs(i7["nomes"]["conferencia_cargas"]["ativo_kN"] - 8560) < .01, f"pilar com seção: 8.560 kN ativos (.value {modo})")
MODO["value"] = True
f7 = list(csv.DictReader(open(p7 / "divisao_carga.csv", encoding="utf-8-sig"), delimiter=";"))[-1]
checar(all(f7[k] == fim[k] for k in ("carga_kN", "total_kN", "estacas_kN", "contato_kN", "alfa")), "a divisão usa a mesma carga total")
checar(len(i7["nomes"]["refino"]["R1"]) == 7, "refino no radier e nas 6 áreas dos pilares")
checar(P.main([str(p7 / "caso.json"), "--so-conferir"]) == 0 and '"a": 0.4' in (p7 / "caso.json").read_text(encoding="utf-8"),
       "a seção do pilar continua no caso.json salvo")
S25 = json.load(open(AQUI.parent / "exemplos" / "radier_estaqueado_exemplo_pilar_040_refino_025_plaxis3d.json", encoding="utf-8"))
cod, p8 = rodar(S25)
checar(cod == 0 and [f["depois"] for f in lida(p8)["nomes"]["refino"]["R1"]] == [0.25] * 7 and dict(S25, projeto=0, modelo_radier=0)
       == dict(S, projeto=0, modelo_radier=0), "exemplo de refino 0,25: só o refino muda, aplicado nas 7 faces")
for t, fator in (("0050", 0.05), ("0035", 0.035)):
    SP = json.load(open(AQUI.parent / "exemplos" / f"radier_estaqueado_exemplo_pilar_040_refino_025_pilares_{t}_plaxis3d.json", encoding="utf-8"))
    cod, p9 = rodar(SP)
    faces = sorted(f["depois"] for f in lida(p9)["nomes"]["refino"]["R1"])
    r9 = json.load(open(p9 / "resultado.json", encoding="utf-8"))
    checar(cod == 0 and faces == [fator] * 6 + [0.25] and not any("malha sob os pilares" in x for x in r9["avisos"])
           and "nos_secao" in r9["resumo"][0]["pilares"][0], f"refino próprio dos pilares, {fator}: 6 áreas com ele e o resto com 0,25")
SA = copy.deepcopy(S25)
del SA["modelo_radier"]["refino_pilares"]
cod, p9 = rodar(SA)
checar(cod == 0 and sorted(f["depois"] for f in lida(p9)["nomes"]["refino"]["R1"]) == [0.035] * 6 + [0.25]
       and not any("malha sob os pilares" in x for x in lida(p9)["avisos"] + C.derivados(C.de_contrato(SA)[0])["avisos"]),
       "refino dos pilares em branco: automático, 0,035 neste domínio")
for falha in ("sigz", "some"):
    plaxis_falso.FALHAS.add(falha)
    cod, _ = rodar(S)
    checar(cod == 1 and sem_calculo(), f"carga do pilar perdida ({falha}): para antes de calcular")
    plaxis_falso.FALHAS.clear()
conferir = RM.RadierPlaxis3D.conferir_cargas
del RM.RadierPlaxis3D.conferir_cargas
checar("pasta radier" in (P.servidor.pasta_antiga() or ""), "pasta radier antiga, sem a conferência: não conecta")
RM.RadierPlaxis3D.conferir_cargas = conferir
perdida = api.ConexaoPerdida
del api.ConexaoPerdida
checar("pasta estaca" in (P.servidor.pasta_antiga() or ""), "pasta estaca antiga, que não percebe a queda: não conecta")
api.ConexaoPerdida = perdida
checar(P.servidor.pasta_antiga() is None, "pastas vizinhas atuais: conecta")

# o Output cai durante a leitura (visto no real, com as sapatas): abre de novo uma vez; se não resolver, não pode sair "OK"
def com_queda(n, volta):
    QUEDA.update(depois_de=n, volta=volta, aberturas=0)
    s = io.StringIO()
    with contextlib.redirect_stdout(s):
        cod, pasta = rodar(BASE)
    QUEDA.update(depois_de=None, aberturas=0)
    return cod, json.load(open(pasta / "resultado.json", encoding="utf-8")), s.getvalue()


for n, onde in ((2, "na força normal"), (9, "na divisão da carga")):
    cod, rq, txt = com_queda(n, True)
    checar(cod == 0 and rq["ok"] and rq["divisao"] == res["divisao"] and rq["N"] == res["N"], f"Output cai uma vez {onde}: abre de novo e lê tudo")
    cod, rq, txt = com_queda(n, False)
    checar(cod == 1 and not rq["ok"] and rq["incompleto"] and "\nINCOMPLETO" in txt and "\nOK" not in txt and "divisão final da carga" in rq["erro"]
           and ("força normal" in rq["erro"]) == (n == 2) and rq["curva"] and rq["erro"].count("não trouxe") == 1,
           f"Output cai de vez {onde}: INCOMPLETO, saída 1, com o que foi lido")
    checar(not any(x["final"] for x in rq["divisao"]), "nenhuma divisão parcial passa por final")


def curva_cai(self, *a):
    if QUEDA["volta"] and QUEDA["aberturas"] > 1:
        return _curva(self, *a)
    raise RedeCaiu("Max retries exceeded: WinError 10061")


F.Output.getcurveresults = curva_cai
cod, rq, txt = com_queda(None, True)
checar(cod == 0 and rq["ok"] and rq["curva"] == res["curva"] and rq["divisao"] == res["divisao"], "Output cai uma vez na curva do radier: abre de novo e lê tudo")
cod, rq, txt = com_queda(None, False)
checar(cod == 1 and rq["incompleto"] and "\nOK" not in txt, "Output cai de vez na curva do radier: INCOMPLETO")
F.Output.getcurveresults = _curva
NAO_GUARDADOS.add("Carga_20")
cod, rq, txt = com_queda(None, True)
checar(cod == 1 and rq["incompleto"] and "divisão final da carga entre estacas e solo em R1" in rq["erro"], "último passo ilegível, sem queda: também é incompleto")
NAO_GUARDADOS.clear()

D = copy.deepcopy(BASE)
D["radiers"][0].update(ligacao_estacas="rotulada", interface=True)
cod, _ = rodar(D)
checar(cod == 0 and [c[3] for c in F.LOG if c[0] == "set" and c[2] == "Connection"] == ["Hinged"] * 6, "ligação rotulada vai para as 6 estacas")
checar("neginterface" in [c[0] for c in F.LOG], "interface sob a placa")
_set = F.Obj.__setattr__


def sem_ligacao(self, k, v):
    if k.startswith("Connection"):
        raise RuntimeError("propriedade recusada")
    _set(self, k, v)


F.Obj.__setattr__ = sem_ligacao
cod, p5 = rodar(D)
checar(cod == 1 and "calculate" not in [c[0] for c in F.LOG], "ligação recusada pelo PLAXIS: para antes de calcular")
F.Obj.__setattr__ = _set
for arq, carga, tipos, n in (("L_escavado", 7580, [], {"R1": 7}), ("dois_radiers_ligacoes", 7680, ["Hinged"] * 4 + ["Free"] * 4, {"R1": 4, "R2": 4}),
                             ("interface_escavado", 3840, ["Hinged"] * 4, {"R1": 4})):
    D = json.load(open(AQUI.parent / "exemplos" / f"radier_estaqueado_exemplo_{arq}_plaxis3d.json", encoding="utf-8"))
    cod, px = rodar(D)
    ix = lida(px)
    checar(cod == 0 and abs(ix["nomes"]["conferencia_cargas"]["ativo_kN"] - carga) < .01 and {r["nome"]: len(r["estacas"]) for r in ix["radiers"]} == n
           and [c[3] for c in F.LOG if c[0] == "set" and c[2] == "Connection"] == tipos, f"exemplo {arq}: carga, estacas e ligações")
    A = json.load(open(px / "resultado.json", encoding="utf-8"))["avisos"]
    livre = [x.split(":")[0] for x in A if "ligação livre" in x]
    checar(livre == (["radier R2"] * 2 if arq.startswith("dois") else []) and any("maior força normal lida no fuste" in x for x in A) == bool(livre),
           f"exemplo {arq}: aviso de ligação livre só onde há")
    em_branco = [r["estaca"] for r in csv.DictReader(open(px / "estacas_resumo.csv", encoding="utf-8-sig"), delimiter=";") if not r["mobilizado_pct"]]
    checar(em_branco == (["E5", "E6", "E7", "E8"] if livre else []), f"exemplo {arq}: mobilizado em branco só na ligação livre")

# ---------------------------------------------------------------- entrada
D = copy.deepcopy(BASE)
D["estacas"][0].update(z_topo=0, comprimento=13, carga_kN=500)
D["estacas"].append(dict(BASE["estacas"][0], nome="E9", x=25))
caso, _ = C.de_contrato(D)
der = C.derivados(caso)
A = " ".join(der["avisos"])
checar(len(der["estacas"]) == 6 and "E9" in A and "carga informada em 1" in A and der["estacas"][0]["z_topo"] == -1
       and der["estacas"][0]["z_ponta"] == -13, "estaca fora, carga na estaca e topo desalinhado são tratados e avisados")
D = copy.deepcopy(BASE)
del D["solo"]
checar("falta o solo" in recusa(D), "sem solo: recusa")
D = copy.deepcopy(BASE)
del D["solo"]["camadas"][1]["qs"]
checar("qs" in recusa(D), "camada sem q_s: recusa")
checar("não tem estacas" in recusa(dict(BASE, estacas=[])) and "radier" in recusa(dict(BASE, radiers=[])), "sem estacas ou sem radier: recusa")
D = copy.deepcopy(BASE)
D["dominio_sugerido"] = {"xmin": -20, "xmax": 38, "ymin": -20, "ymax": 32, "profundidade": 14}
d = C.derivados(C.de_contrato(D)[0])
checar(d["dominio"]["profundidade"] == 19 and any("abaixo da ponta" in a for a in d["avisos"]), "domínio raso é aprofundado e avisado")
D = json.load(open(AQUI.parent / "exemplos" / "radier_estaqueado_exemplo_interface_escavado_plaxis3d.json", encoding="utf-8"))
D["dominio_sugerido"] = {"xmin": -12, "xmax": 20, "ymin": -12, "ymax": 20, "profundidade": 19}      # o que a página mandou em 02/01/2027
for esc, prof, fonte in (({"margem": None, "profundidade": None}, 21, "automático"), ({"margem": None, "profundidade": 19}, 19, "automático, com a profundidade informada"),
                         ({"margem": 12, "profundidade": None}, 21, "automático, com a folga lateral informada"), (None, 19, "informado")):
    d = C.derivados(C.de_contrato(dict(D, app={"dominio": esc}) if esc else D)[0])
    checar((d["dominio"]["profundidade"], d["dominio"]["fonte"], d["dominio"]["xmin"]) == (prof, fonte, -12), f"domínio da página, {fonte} ({esc}): {prof} m")
D["app"] = {"dominio": {"margem": None, "profundidade": None}}
cod, px = rodar(D)
r = json.load(open(px / "resultado.json", encoding="utf-8"))
checar(cod == 0 and len([x for x in r["avisos"] if "não use a pressão" in x.lower()]) == 1 and any(x.startswith("radier R1: não use a pressão") for x in r["avisos"]),
       "aviso da pressão da interface sai uma vez só, com o nome do radier")
c2 = C.ler(str(px / "caso.json"))[0]
checar(C.derivados(c2)["dominio"]["profundidade"] == 21, "caso.json salvo repete o mesmo domínio")

tmp.cleanup()
if __name__ == "__main__":
    print(f"\n{len(falhas)} falha(s)")
    sys.exit(1 if falhas else 0)
