# -*- coding: utf-8 -*-
"""Monta, calcula e lê um radier estaqueado com um plxscripting FALSO (o de estacas/testes, completado pelo de radier/testes).
Números do Output inventados: testa o fluxo, os comandos enviados e as contas, não as grafias da API real."""
import copy
import csv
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


def getresults(self, passo, tipo, loc):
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

# ---------------------------------------------------------------- cargas no modo Staged, como no PLAXIS real (24.02.00.1144): as de
# superfície que se sobrepõem viram SurfaceLoad_1_SurfaceLoad_2_1 e ficam todas com o valor da primeira, sem erro
class PorFase:
    def __init__(self, padrao):
        self.padrao, self.fases = padrao, {}

    def __getitem__(self, fase):
        return F.Valor(self.fases.get(str(fase), self.padrao))


_surfload, _stages, _activate = (getattr(plaxis_falso.Entrada, k) for k in ("surfload", "gotostages", "activate"))
SEM_LEITURA, NAO_ATIVAR = [False], set()


def surfload(self, poly):
    s = _surfload(self, poly)
    self.__dict__.setdefault("area_da_carga", []).append((s, [q[:2] for q in dict((str(a), b) for a, b in self.poligonos)[str(poly)]]))
    return s


def gotostages(self):
    _stages(self)
    areas, sup, pon = self.__dict__.pop("area_da_carga", []), F.Colecao("SurfaceLoads"), F.Colecao("PointLoads")
    for i, (s, pts) in enumerate(areas):
        mae = next((m for m, q in areas[:i] if all(C.distancia_borda(x, y, q) > -1e-6 for x, y in pts)), None)
        nome = f"{mae}_{s}_1" if mae is not None else f"{s}_1"
        sup.append(F.Obj(nome, sigz=PorFase((mae if mae is not None else s).sigz.value), Active=PorFase(False)))
    for p in self.PointLoads:
        pon.append(F.Obj(f"{p}_1", Fz=PorFase(p.Fz.value), Active=PorFase(False)))
    self.SurfaceLoads, self.PointLoads = sup, pon
    if SEM_LEITURA[0]:
        for o in sup + pon:
            o._p.pop("Active")


def activate(self, obj, fase):
    _activate(self, obj, fase)
    for o in list(self.SurfaceLoads) + list(self.PointLoads):
        if C.componentes(str(o)) & {str(obj)} and str(obj) not in NAO_ATIVAR and "Active" in o._p:
            o.Active.fases[str(fase)] = True


plaxis_falso.Entrada.surfload, plaxis_falso.Entrada.gotostages, plaxis_falso.Entrada.activate = surfload, gotostages, activate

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

# a carga que ficou ativa é relida e tem de bater com a do caso
lida = info["nomes"]["carga_conferida"]
checar(abs(lida["aplicada_kN"] - 8560) < .01 and len(info["nomes"]["cargas_lidas"]) == 7, "carga em ponto: relidos os 8.560 kN antes de calcular")
NAO_ATIVAR.add("PointLoad_2")
cod, p6 = rodar(BASE)
checar(cod == 1 and "calculate" not in [c[0] for c in F.LOG] and "7.160 kN" in json.load(open(p6 / "modelo_info.json", encoding="utf-8"))["erro"],
       "um pilar que não foi ativado: para antes de calcular")
NAO_ATIVAR.clear()

# pilar com seção
S = json.load(open(AQUI.parent / "exemplos" / "radier_estaqueado_exemplo_pilar_040_plaxis3d.json", encoding="utf-8"))
checar("o PLAXIS perde a carga" in recusa(S) and rodar(S)[0] != 0 and not F.LOG, "pilar com seção e carga distribuída: recusa sem tocar no PLAXIS")
cargas = C.RC.cargas                                    # um radier3d sem a recusa: monta as duas cargas, uma de cada vez
C.RC.cargas = lambda rs, fator=1.0: (cargas([dict(x, pilares=[]) for x in rs], fator) + cargas([dict(x, q_kPa=0) for x in rs], fator))
cod, p7 = rodar(S)
i7 = json.load(open(p7 / "modelo_info.json", encoding="utf-8"))
checar(cod == 1 and "calculate" not in [c[0] for c in F.LOG] and "2.160 kN" in i7["erro"] and "8.560 kN" in i7["erro"],
       f"mesmo sem a recusa, a soma relida pega a perda: {i7['erro']}")
C.RC.cargas = cargas
S0 = copy.deepcopy(S)
S0["radiers"][0]["q_kPa"] = 0
cod, p8 = rodar(S0)
i8 = json.load(open(p8 / "modelo_info.json", encoding="utf-8"))
f8 = list(csv.DictReader(open(p8 / "divisao_carga.csv", encoding="utf-8-sig"), delimiter=";"))[-1]
cmd = [c[0] for c in F.LOG]
checar(cod == 0 and cmd.count("pointload") == 0 and cmd.count("surfload") == 6 and num(f8["carga_kN"]) == 6400
       and abs(i8["nomes"]["carga_conferida"]["aplicada_kN"] - 6400) < .01, "pilar com seção, sem distribuída: calcula, com 6.400 kN conferidos")
checar(len(i8["nomes"]["refino"]["R1"]) == 7, "refino no radier e nas 6 áreas dos pilares")
checar(P.main([str(p8 / "caso.json"), "--so-conferir"]) == 0 and '"a": 0.4' in (p8 / "caso.json").read_text(encoding="utf-8"),
       "a seção do pilar continua no caso.json salvo")
SEM_LEITURA[0] = True
cod, _ = rodar(S0)
checar(cod == 1 and "calculate" not in [c[0] for c in F.LOG], "cargas ilegíveis com pilar de seção: para antes de calcular")
cod, p9 = rodar(BASE)
checar(cod == 0 and any("não consegui reler as cargas" in a for a in json.load(open(p9 / "modelo_info.json", encoding="utf-8"))["avisos"]),
       "cargas ilegíveis com carga em ponto: calcula e avisa")
SEM_LEITURA[0] = False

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

tmp.cleanup()
if __name__ == "__main__":
    print(f"\n{len(falhas)} falha(s)")
    sys.exit(1 if falhas else 0)
