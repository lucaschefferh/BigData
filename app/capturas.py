"""Captura as telas do painel (3 abas, fonte à escolha) via Chrome headless + DevTools Protocol, em reports/figuras/p2_painel_*.png.
Uso: python app/capturas.py [url=http://localhost:8501]"""
import base64
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import websocket

RAIZ = Path(__file__).resolve().parents[1]
URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8501"
PORTA = 9333
chrome = subprocess.Popen(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", f"--remote-debugging-port={PORTA}", f"--remote-allow-origins=http://localhost:{PORTA}",
                           "--user-data-dir=/tmp/p2/chrome-perfil", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(40):
        try:
            alvo = [t for t in json.load(urllib.request.urlopen(f"http://localhost:{PORTA}/json")) if t["type"] == "page"][0]
            break
        except Exception:
            time.sleep(0.5)
    ws = websocket.create_connection(alvo["webSocketDebuggerUrl"], timeout=60)
    n = [0]

    def cdp(metodo, **params):
        n[0] += 1
        ws.send(json.dumps({"id": n[0], "method": metodo, "params": params}))
        while True:
            r = json.loads(ws.recv())
            if r.get("id") == n[0]:
                return r.get("result", {})

    def js(expr):
        return cdp("Runtime.evaluate", expression=expr, returnByValue=True).get("result", {}).get("value")

    cdp("Emulation.setDeviceMetricsOverride", width=1500, height=3300, deviceScaleFactor=1, mobile=False)
    cdp("Page.navigate", url=URL)
    time.sleep(12)

    def salvar(nome):
        dados = cdp("Page.captureScreenshot", format="png")["data"]
        caminho = RAIZ / "reports" / "figuras" / f"{nome}.png"
        caminho.write_bytes(base64.b64decode(dados))
        from PIL import Image, ImageChops  # apara o branco do fim da página
        im = Image.open(caminho).convert("RGB")
        fundo = Image.new("RGB", im.size, im.getpixel((im.width - 5, im.height - 5)))
        caixa = ImageChops.difference(im.crop((320, 0, im.width, im.height)), fundo.crop((320, 0, im.width, im.height))).getbbox()  # ignora a barra lateral
        if caixa:
            im.crop((0, 0, im.width, min(im.height, caixa[3] + 40))).save(caminho)
        print("ok", nome, flush=True)

    def aba(i):
        js(f"document.querySelectorAll('[role=tab]')[{i}].click()")
        time.sleep(9)

    def fonte(rotulo):
        js("(r => { const l=[...document.querySelectorAll('label')].find(e=>e.innerText.includes(r)); if(l) l.click(); })(" + json.dumps(rotulo) + ")")
        time.sleep(9)

    salvar("p2_painel_geral_supabase")
    aba(1); salvar("p2_painel_analises_supabase")
    aba(2); salvar("p2_painel_desempenho")
    fonte("MongoDB Atlas"); aba(0); salvar("p2_painel_geral_atlas")
    aba(1); salvar("p2_painel_analises_atlas")
    ws.close()
finally:
    chrome.terminate()
