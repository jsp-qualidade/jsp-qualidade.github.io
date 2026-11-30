"""Testes da área Teoria e Simulações e da regra de aceite. Uso: python ferramentas/testes/test_teoria.py [nome...]"""
import json, pathlib, sys, traceback
from playwright.sync_api import sync_playwright
from comum import abrir, JS_PLANOS, JS_CEP

REF = json.loads(pathlib.Path(__file__).with_name("referencia.json").read_text(encoding="utf-8"))
TESTES = []


def teste(f):
    TESTES.append(f)
    return f


def igual(a, b, nome):
    assert a == b, f"{nome}: esperado {b!r}, veio {a!r}"


@teste
def t_planos_iguais(pg):
    igual(pg.evaluate(JS_PLANOS), REF["planos"], "samplingPlan")


# ---------- aceite na atenuada ----------
@teste
def t_resultado_amostra(pg):
    r = pg.evaluate("""()=>[0,1,2,3,4].map(d=>resultadoAmostra(d,{ac:1,re:3})).concat([resultadoAmostra(2,{ac:1,re:2})])""")
    igual(r, ["A", "A", "AR", "R", "R", "R"], "resultadoAmostra")


def _operador(pg, regime, d_de):
    """Percorre a Tela do operador até o passo 3 e registra. d_de = função JS (plano)->d."""
    plano = pg.evaluate("""([reg])=>{window.__rs=window.__rs||regimeState;regimeState=()=>({reg,reason:"teste",lots:0});
      const p=S.produtos[0];OP=null;go("operador");go("opnova");OP=opNovo();
      for(const N of [500,800,1200,3200,200,5000,10000]){Object.assign(OP,{ponto:"FL",productId:p.id,maquina:"K1014",lote:"T-"+reg,N:String(N)});
        const P=opPlan(OP);if(P.plan&&(reg!=="R"||P.plan.re>P.plan.ac+1))return P.plan}return null}""", [regime])
    assert plano, "nenhum plano com Re > Ac+1"
    d = pg.evaluate(d_de, plano)
    quadro = pg.evaluate("()=>{OP.step=1;pgOpNova();return document.getElementById('opPlanBox').innerText}")
    telas = pg.evaluate("""([d])=>{Object.assign(OP,{step:2,nc:String(d),defs:d?[defsSeg("FL")[0].id]:[],confirmado:true,ns:{}});pgOpNova();
      const cor=document.querySelector(".optri div:last-child b").getAttribute("style");OP.step=3;pgOpNova();return {cor,res:document.querySelector(".opres").innerText}}""", [d])
    rec = pg.evaluate("""async()=>{const antes=new Set(S.inspecoes.map(x=>x.id));await opRegistrar();const x=S.inspecoes.find(i=>!antes.has(i.id));
      const out={result:x.result,etapa:lotStage(x).k,rotulo:lotStage(x).label,d:x.d,aviso:opInstr({...x,disp:null,c100:null}),lote:x.id};
      for(const v of lotTrees(x))await delLocal("investigacoes",v.id);await delLocal("inspecoes",x.id);regimeState=window.__rs;return out}""")
    return plano, d, quadro, telas, rec


@teste
def t_operador_atenuada_intervalo(pg):
    plano, d, quadro, telas, rec = _operador(pg, "R", "p=>p.ac+1")
    assert "volta ao regime normal" in quadro, quadro
    assert "Lote aprovado" in telas["res"] and "volta ao regime normal" in telas["res"], telas["res"]
    assert "--nc" not in telas["cor"], telas["cor"]
    igual(rec["result"], "AR", "result")
    assert rec["rotulo"] != "Rejeitado" and rec["etapa"] != "disp", rec


@teste
def t_operador_atenuada_re(pg):
    plano, d, quadro, telas, rec = _operador(pg, "R", "p=>p.re")
    assert "Lote reprovado" in telas["res"], telas["res"]
    igual(rec["result"], "R", "result")


@teste
def t_operador_normal(pg):
    for f, esperado in [("p=>p.ac", "A"), ("p=>p.re", "R")]:
        plano, d, quadro, telas, rec = _operador(pg, "N", f)
        igual(rec["result"], esperado, f"normal {f}")
        assert "volta ao regime normal" not in quadro + telas["res"]


# ---------- motor X-R ----------
@teste
def t_cep_igual(pg):
    r = pg.evaluate(JS_CEP)
    for caso, ref in REF["cep"].items():
        igual(r[caso], ref, f"cepDados {caso}")


def limites_independentes(grupos, A2, D3, D4, d2):
    xb = [sum(g) / len(g) for g in grupos]
    am = [max(g) - min(g) for g in grupos]
    X, R = sum(xb) / len(xb), sum(am) / len(am)
    return {"lc": X, "lsc": X + A2 * R, "lic": X - A2 * R, "rlc": R, "rlsc": D4 * R, "rlic": D3 * R, "sig": R / d2}


# 20 subgrupos de n = 5 usados só na conferência do motor
GRUPOS = [[round(10 + ((i * 7 + j * 3) % 11 - 5) / 20, 2) for j in range(5)] for i in range(20)]


@teste
def t_cep_manual(pg):
    L = pg.evaluate("""(G)=>cepCalc(G.map((v,i)=>({r:{id:"g"+i,em:String(i).padStart(3,"0")},seq:i+1,xb:media(v),R:Math.max(...v)-Math.min(...v)})),CEP_K[5]).L""", GRUPOS)
    for k, v in limites_independentes(GRUPOS, .577, 0, 2.114, 2.326).items():
        assert abs(L[k] - v) < 1e-9, (k, L[k], v)


if __name__ == "__main__":
    pedidos = set(sys.argv[1:])
    falhas = 0
    lista = [t for t in TESTES if not pedidos or t.__name__ in pedidos]
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        for t in lista:
            pg = abrir(nav)
            try:
                t(pg)
                assert not pg.erros, f"erros no console: {pg.erros[:3]}"
                print("ok   ", t.__name__)
            except Exception as e:
                falhas += 1
                print("FALHA", t.__name__, "·", str(e).splitlines()[0][:400])
            finally:
                pg.context.close()
        nav.close()
    print(f"{len(lista) - falhas}/{len(lista)} testes passaram")
    sys.exit(1 if falhas else 0)
