# -*- coding: utf-8 -*-
"""App local do radier estaqueado, do clique em Rodar até o resultado na tela, com PLAXIS FALSO (números inventados).
A parte da tela só roda com o Playwright instalado."""
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import teste_fluxo_falso as T  # noqa: E402  (liga o PLAXIS falso com força nas estacas)
from radier_estaqueado3d import servidor as V  # noqa: E402

checar, falhas, BASE, S = T.checar, T.falhas, T.BASE, V.S
os.environ.pop("PLAXIS_PASSWORD", None)
T.plaxis_falso.ligar()
T.F.SAIDA = None
tmp = tempfile.TemporaryDirectory()
S.RESULTADOS, S.RAIZ = Path(tmp.name) / "resultados", Path(tmp.name)
S.RESULTADOS.mkdir()
srv, porta, _ = S.criar(18791)
threading.Thread(target=srv.serve_forever, daemon=True).start()
U = f"http://127.0.0.1:{porta}"


def req(rota, corpo=None, chave=None):
    q = urllib.request.Request(U + rota, data=json.dumps(corpo).encode() if corpo is not None else None,
                               headers={"X-Chave": chave} if chave else {})
    try:
        with urllib.request.urlopen(q, timeout=10) as x:
            t = x.read().decode("utf-8")
            return x.status, (json.loads(t) if "json" in x.headers["Content-Type"] else t)
    except urllib.error.HTTPError as e:
        return e.code, None


pagina = req("/")[1]
chave = pagina.split('__LOCAL__ = "')[1].split('"')[0]
checar(req("/api/ping")[1]["app"] == V.APP, "o app se identifica como radier estaqueado")
checar(req("/api/rodar", {"contrato": BASE, "senha": "x"})[0] == 403, "sem a chave da página: não roda")
checar("soma das resistências das estacas" in req("/api/conferir", {"contrato": BASE}, chave)[1]["resumo"], "conferência com as estacas")
checar("não tem estacas" in req("/api/rodar", {"contrato": dict(BASE, estacas=[]), "senha": "x"}, chave)[1]["erro"], "sem estacas: recusa")
idr = req("/api/rodar", {"contrato": BASE, "senha": "segredo123"}, chave)[1]["id"]
for _ in range(300):
    e = req("/api/estado", chave=chave)[1]
    if not e["rodando"]:
        break
    time.sleep(.1)
x = req("/api/caso?id=" + idr, chave=chave)[1]
checar(x["ok"] and len(x["estacas"]) == 6 and x["divisao"][-1]["final"] and x["placas"]["R1"], f"rodou pelo app ({x['erro']})")
textos = "".join(p.read_text(encoding="utf-8", errors="ignore") for p in (S.RESULTADOS / idr).iterdir() if p.suffix in (".json", ".csv"))
checar("segredo123" not in textos + json.dumps(e), "senha não vai para arquivo nem log")

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("(Playwright não instalado: tela não testada)")
else:
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1500, "height": 950}, device_scale_factor=2 if os.environ.get("PRINT") else 1)
        erros = []
        pg.on("pageerror", lambda x: erros.append(str(x)))
        pg.goto(U)
        checar(pg.evaluate("window.__MODELADOR__") == "radier-estaqueado", "a página sabe qual modelador a abriu")
        pg.evaluate("c => __app.carregarContrato(c)", BASE)
        # a tela tem de rodar o mesmo modelo que o arquivo na linha de comando
        C = V.contas
        for arq in sorted((Path(__file__).resolve().parent.parent / "exemplos").glob("*.json")):
            cru = json.loads(arq.read_text(encoding="utf-8"))
            pg.evaluate("c => __app.carregarContrato(c)", cru)
            tela = pg.evaluate("__app.contrato()")
            a, c = (C.derivados(C.de_contrato(x)[0]) for x in (cru, tela))
            mostrado = {k: tela["dominio_sugerido"][k] for k in ("xmin", "xmax", "ymin", "ymax", "profundidade")}
            checar(a["dominio"] == c["dominio"] and a["dominio"]["fonte"] == "automático" and mostrado == {k: a["dominio"][k] for k in mostrado}
                   and a["cargas"] == c["cargas"] and a["camadas"] == c["camadas"] and a["avisos"] == c["avisos"], f"tela e linha de comando dão o mesmo modelo: {arq.stem}")
        pg.evaluate("c => __app.carregarContrato(c)", BASE)
        auto = C.derivados(C.de_contrato(pg.evaluate("__app.contrato()"))[0])["dominio"]
        for campo, v in (("#domDepth", "40"), ("#domMargin", "30")):
            pg.evaluate("([s, v]) => { const e = document.querySelector(s); e.value = v; e.dispatchEvent(new Event('change')); }", [campo, v])
            d = C.derivados(C.de_contrato(pg.evaluate("__app.contrato()"))[0])["dominio"]
            if campo == "#domDepth":
                checar(d["profundidade"] == 40 and d["xmin"] == auto["xmin"] and "profundidade informada" in d["fonte"], "só a profundidade preenchida: vale ela, e a folga segue automática")
        checar(d["profundidade"] == 40 and d["xmin"] == -30 and d["fonte"] == "informado", "os dois campos preenchidos valem")
        pg.evaluate("() => { const e = document.querySelector('#domDepth'); e.value = ''; e.dispatchEvent(new Event('change')); }")
        d = C.derivados(C.de_contrato(pg.evaluate("__app.contrato()"))[0])["dominio"]
        checar(d["profundidade"] == auto["profundidade"] and d["xmin"] == -30, "só a folga preenchida: a profundidade segue automática")
        pg.evaluate("c => __app.carregarContrato(c)", dict(BASE, app={"dominio": {"margem": None, "profundidade": None}}))
        # só radier e estacas na tela
        checar(not any(pg.locator(f'.tool[data-mode="{m}"]').is_visible() == (m == "sapata") for m in ("sapata", "estaca", "radier", "pilar"))
               and pg.input_value("#mod_malha") and not pg.locator("#dS_L").is_visible(), "ferramentas só de radier e estaca")
        pg.click("#tabs button[data-t=el]")
        checar(pg.locator("#dE_D").is_visible() and "apata" not in pg.inner_text("body") and not pg.locator("#dE_carga").is_visible(),
               "aba Estacas sem sapata e sem carga própria")
        pg.keyboard.press("s")
        checar(pg.locator('.tool[data-mode="sel"].on').count() == 1, "tecla S não faz nada")
        pg.click("#tabs button[data-t=tab]")
        pg.click("#pasteExample")
        t = pg.input_value("#pasteTxt")
        pg.fill("#pasteTxt", "nome\ttipo\tx\ty\nS9\tsapata\t5\t5\nE9\testaca\t5\t5")
        pg.click("#pasteGo")
        checar(t.startswith("nome\tx\ty\tD\tcomp\tztopo\nE1") and [q["nome"] for q in pg.evaluate("__app.contrato().estacas")][-1] == "E9"
               and not pg.evaluate("__app.contrato().sapatas.length") and "não entra" in pg.inner_text("#pasteResult"), "colar traz só estacas e avisa o resto")
        checar("E9" not in pg.text_content("#warns"), "estaca sob o radier não gera aviso")
        pg.evaluate("c => __app.carregarContrato(c)", dict(BASE, sapatas=[{"nome": "S1", "x": 4, "y": 4, "L": 1, "W": 1, "d": .5, "cz": -1}],
                                                           estacas=BASE["estacas"] + [dict(BASE["estacas"][0], nome="E9", x=40)]))
        W = pg.text_content("#warns")
        checar("1 sapata(s)" in W and "fora do radier" in W and "E9" in W, "sapata do arquivo e estaca fora do radier são avisadas")
        pg.evaluate("c => __app.carregarContrato(c)", BASE)
        pg.click("#tabs button[data-t=rad]")
        pg.select_option("#rad0_lig", "rotulada")
        checar(pg.evaluate("__app.contrato().radiers[0].ligacao_estacas") == "rotulada", "ligação das estacas escolhida na tela")
        W = pg.text_content("#warns")
        checar(W and "sem carga" not in W and "deixa o radier de fora" not in W, "sem aviso de estaca sem carga sob o radier")
        pg.click("#tabs button[data-t=exp]")
        pg.fill("#plxSenha", "x")
        pg.click("#plxRodar")
        pg.wait_for_selector("#plxConfirma:visible")
        pg.click("#plxSim")
        pg.wait_for_selector("#gDiv", timeout=20000)
        t = pg.inner_text("#res")
        checar("6.000" in t and "Solo sob o radier" in t, "tabela da divisão da carga")
        checar(all(pg.locator(f"#{g} svg path").count() > 2 for g in ("gCurva", "gDiv", "gNormal")), "curva, parcela e força normal")
        checar(pg.locator("#gMapa svg circle").count() == 7, "estacas desenhadas no mapa")
        pg.hover("#gMapa svg")
        checar("mm em x" in pg.inner_text("#gMapa .dica"), "dica do mapa")
        nome = BASE["estacas"][3]["nome"]
        pg.click(f'#res tr[data-e="{nome}"]')
        checar(pg.input_value("#selNormal") == nome, "clicar na estaca mostra a força dela")
        if os.environ.get("PRINT"):
            pg.evaluate("document.querySelector('#res').style.cssText += ';position:absolute;height:auto;overflow:visible'")
            pg.screenshot(path=os.environ["PRINT"] + "_res.png", full_page=True)
        checar(not erros, f"sem erros de JavaScript {erros}")
        b.close()
srv.shutdown()
tmp.cleanup()
print(f"\n{len(falhas)} falha(s)")
sys.exit(1 if falhas else 0)
