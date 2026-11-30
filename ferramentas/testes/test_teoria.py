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


# ---------- navegação e módulo NBR 5426 ----------
def ir(pg, mod, sec=None):
    pg.evaluate("([m,s])=>{if(s)tsec[m]=s;if(route.p==='teoria'&&route.id===m)pgTeoria();else go('teoria',m)}", [mod, sec])
    pg.wait_for_timeout(120)


def texto(pg, sel="#page"):
    return pg.evaluate("(s)=>document.querySelector(s).innerText", sel)


@teste
def t_menu_e_rotas(pg):
    itens = pg.evaluate("()=>[...document.querySelectorAll('#nav .navbtn')].map(b=>b.innerText.trim())")
    assert "Teoria e Simulações" in itens and not any("Planos NBR" in i for i in itens), itens
    pg.click('#nav [data-go="teoria"]')
    igual(pg.evaluate("document.querySelectorAll('.thubc').length"), 3, "cards")
    pg.click('[data-tm="ppm"]'); pg.wait_for_timeout(150)
    igual(pg.evaluate("location.hash"), "#teoria/ppm", "hash do módulo")
    pg.go_back(); pg.wait_for_timeout(300)
    igual(pg.evaluate("document.querySelectorAll('.thubc').length"), 3, "voltar do navegador")
    pg.evaluate("location.hash='planos'"); pg.wait_for_timeout(300)
    igual(pg.evaluate("location.hash"), "#teoria/nbr", "endereço antigo")
    pg.evaluate("location.hash='teoria/xyz'"); pg.wait_for_timeout(300)
    igual(pg.evaluate("document.querySelectorAll('.thubc').length"), 3, "id desconhecido")
    pg.evaluate("location.hash='teoria/constructor'"); pg.wait_for_timeout(300)
    igual(pg.evaluate("document.querySelectorAll('.thubc').length"), 3, "id herdado do objeto")
    pg.evaluate("go('painel')"); pg.wait_for_timeout(400)
    pg.evaluate("()=>{if(!document.querySelector('#verRegras'))abrirComutacao();else document.querySelector('#verRegras').click()}"); pg.wait_for_timeout(300)
    assert pg.evaluate("location.hash==='#teoria/nbr'&&document.querySelector('#tb_com').open"), "comutação não abriu"
    pg.reload(); pg.wait_for_timeout(1200)
    igual(pg.evaluate("location.hash"), "#teoria/nbr", "recarregar")


def linhas(t):
    return [l.strip() for l in t.replace("\t", "\n").split("\n") if l.strip()]


@teste
def t_nbr_conteudo(pg):
    ir(pg, "nbr", "sim")
    atual = " ".join(linhas(texto(pg))).lower()
    ir(pg, "nbr", "formulas")
    pg.evaluate("()=>document.querySelectorAll('details[data-bl]').forEach(d=>d.open=true)")
    atual += " " + " ".join(linhas(texto(pg))).lower()
    abas = {"Simulador", "Tabela 1 · Código literal", "Tabelas 2 a 4 · Planos", "Regras de comutação"}
    faltam = []
    for aba, t in REF["nbr"].items():
        for l in linhas(t):
            if l in abas or l.startswith("Inspeciona n peças") or l in ("Referência", "Planos de amostragem · NBR 5426"):
                continue
            if "Demonstração" in l or "Versão piloto" in l or l.startswith("Os registros marcados") or l == "Remover":
                continue
            if l.lower() not in atual:
                faltam.append((aba, l[:80]))
    assert not faltam, f"{len(faltam)} linha(s) sumiram: {faltam[:6]}"


@teste
def t_nbr_simulador_reage(pg):
    ir(pg, "nbr", "sim")
    for campo, valor in [("#sN", "5000"), ("#sNiv", "III"), ("#sNqa", "12"), ("#sReg", "T")]:
        if campo == "#sN":
            pg.fill(campo, valor); pg.dispatch_event(campo, "change")
        else:
            pg.select_option(campo, valor)
        pg.wait_for_timeout(150)
        ok = pg.evaluate("()=>{const p=samplingPlan(sim.N,sim.nivel,+sim.nqa,sim.reg);return [...document.querySelectorAll('.bigs .v')].map(e=>e.innerText).join()===[p.letter,p.n,p.ac,p.re].join()}")
        assert ok, f"resultado não acompanhou {campo}={valor}"
    ir(pg, "nbr", "formulas")
    pg.evaluate("()=>{const d=document.querySelector('#tb_tab');d.open=true}"); pg.wait_for_timeout(100)
    pg.click('[data-sreg="R"]'); pg.wait_for_timeout(200)
    assert pg.evaluate("sim.reg==='R'&&document.querySelector('#tb_tab').open"), "seletor de regime não manteve o bloco aberto"


@teste
def t_nbr_veredito(pg):
    ir(pg, "nbr", "sim")
    igual(pg.evaluate("()=>[...document.querySelectorAll('.bigs .v')].map(e=>e.innerText)"), ["H", "50", "1", "2"], "plano padrão")
    for d, trecho in [("0", "Aceitar o lote"), ("1", "Aceitar o lote"), ("2", "Rejeitar o lote"), ("50", "Rejeitar o lote")]:
        pg.fill("#sD", d); v = texto(pg, "#nbrVer")
        assert trecho in v, (d, v)
    for d in ["51", "-1", "1.5", "abc"]:
        pg.fill("#sD", d)
        assert pg.evaluate("!document.querySelector('#nbrVer .verdict')&&!!document.querySelector('#nbrVer .terro')"), f"d={d} deveria ser recusado"
    pg.fill("#sD", "40"); pg.fill("#sN", "2"); pg.dispatch_event("#sN", "change"); pg.wait_for_timeout(200)
    assert pg.evaluate("!document.querySelector('#nbrVer .verdict')&&!!document.querySelector('#nbrVer .terro')"), "d maior que n depois de mudar o lote"
    r = pg.evaluate("""()=>{const out=[];for(const N of [2,3,5,8,13])for(let q=0;q<16;q++)for(const reg of ["N","T","R"]){const p=samplingPlan(N,"II",q,reg);
      for(let d=0;d<=p.n;d++){const v=nbrVeredito(String(d),p);const h=nbrRegua(p,v);if(!v.ok||v.res!==resultadoAmostra(d,p)||!h.includes("d = "+d+"</em>"))out.push([N,q,reg,d])}}return out.slice(0,5)}""")
    igual(r, [], "amostra pequena ou igual ao lote")
    pg.fill("#sN", "500"); pg.dispatch_event("#sN", "change"); pg.wait_for_timeout(150)
    achou = pg.evaluate("""()=>{for(const N of [500,800,1200,3200,10000])for(let q=0;q<16;q++){const p=samplingPlan(N,"II",q,"R");if(p.re>p.ac+1){Object.assign(sim,{N:String(N),nivel:"II",nqa:String(q),reg:"R",d:String(p.ac+1)});pgTeoria();return document.querySelector('#nbrVer').innerText}}}""")
    assert "voltar à inspeção normal" in achou, achou


@teste
def t_nbr_exemplo(pg):
    ir(pg, "nbr", "exemplo")
    tela = pg.evaluate("()=>[...document.querySelectorAll('#nbrCasos tbody tr')].map(r=>[...r.cells].slice(5,9).map(c=>c.innerText.trim()))")
    certo = pg.evaluate("()=>nbrCasos().map(x=>{const p=samplingPlan(x.c.N,x.c.nivel,x.c.nqa,x.c.reg);return [p.letter,String(p.n),String(p.ac),String(p.re)]})")
    igual(tela, certo, "tabela do exemplo")
    igual(tela[0], ["H", "50", "1", "2"], "caso base")
    assert len(set(pg.evaluate("()=>nbrCasos().map(x=>x.res)"))) > 1, "o exemplo deveria mostrar decisões diferentes"


# ---------- PPM ----------
@teste
def t_ppm_calculo(pg):
    c = lambda t, nc: pg.evaluate("([t,n])=>{const r=ppmEntrada(t,n);return {...r,txt:r.ok?ppmTxt(r.ppm):null}}", [t, nc])
    r = c("1200", "16"); assert abs(r["ppm"] - 13333.333333) < 1e-3 and r["txt"] == "13.333", r
    igual(c("1000000", "1")["txt"], "1", "1 em um milhão")
    igual(c("2000000", "1")["txt"], "0,5", "0,5 PPM")
    igual(c("1000000000000", "1")["txt"], "0,000001", "valor minúsculo não vira 0")
    igual(c("10", "10")["txt"], "1.000.000", "tudo defeituoso")
    z = c("10", "0"); assert z["ppm"] == 0 and z["umEm"] is None, z
    igual(c("1.200", "16")["t"], 1200, "separador de milhar")


@teste
def t_ppm_entradas(pg):
    for t, n, campo in [("", "1", "t"), ("100", "", "nc"), ("-1", "0", "t"), ("100", "-1", "nc"), ("1,5", "0", "t"), ("100", "1.5", "nc"), ("abc", "0", "t"),
                        ("1e9", "0", "t"), ("0", "0", "t"), ("10", "11", "nc"), ("1000000000001", "0", "t"), ("9" * 20, "0", "t"), ("12.00", "1", "t")]:
        r = pg.evaluate("([t,n])=>ppmEntrada(t,n)", [t, n])
        assert r["ok"] is False and r["campo"] == campo and r["msg"], (t, n, r)


@teste
def t_ppm_tela(pg):
    antes = pg.evaluate("JSON.stringify(S)")
    ir(pg, "ppm", "sim")
    assert "proporção observada" in texto(pg, "#ppmAviso")
    pg.fill("#ppmT", "1200"); pg.fill("#ppmNC", "16")
    r = texto(pg, "#ppmRes"); assert "13.333" in r and "1,33%" in r and "1 a cada 75" in r, r
    assert "sigma" not in r.lower() and "σ" not in r, r
    pg.fill("#ppmNC", "0"); assert "não garante processo sem defeito" in texto(pg, "#ppmRes")
    pg.fill("#ppmNC", "1300")
    assert pg.evaluate("!document.querySelector('#ppmRes .bigs')&&!!document.querySelector('#ppmRes .terro')")
    ir(pg, "ppm", "exemplo")
    igual(texto(pg, "#ppmExV"), pg.evaluate("ppmFmt(ppmDe(16,1200))"), "exemplo")
    for sec in ["conceito", "formulas"]:
        ir(pg, "ppm", sec); assert len(texto(pg, "#tcorpo")) > 300, sec
    igual(pg.evaluate("JSON.stringify(S)"), antes, "nada gravado")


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
