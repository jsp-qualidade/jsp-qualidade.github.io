"""Grava o comportamento atual (antes das mudanças) em referencia.json."""
import json, pathlib
from playwright.sync_api import sync_playwright
from comum import abrir, JS_PLANOS, JS_CEP

with sync_playwright() as pw:
    nav = pw.chromium.launch()
    pg = abrir(nav)
    ref = {"planos": pg.evaluate(JS_PLANOS), "cep": pg.evaluate(JS_CEP), "nbr": {}}
    pg.evaluate('go("planos")')
    for aba in ["sim", "t1", "tab", "com"]:
        ref["nbr"][aba] = pg.evaluate(f'(()=>{{ptab="{aba}";pgPlanos();return document.getElementById("page").innerText}})()')
    print("erros:", pg.erros)
    nav.close()
saida = pathlib.Path(__file__).with_name("referencia.json")
saida.write_text(json.dumps(ref, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print("planos:", len(ref["planos"]), "| casos X-R:", {k: (v["fase"], len(v["sinais"])) for k, v in ref["cep"].items()})
print({k: len(v) for k, v in ref["nbr"].items()}, saida.stat().st_size, "bytes")
