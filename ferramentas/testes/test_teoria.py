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
      const p=S.produtos[0];p.preset.FL={...p.preset.FL,nqa:10,proposta:false}; // NQA 1,0 confirmado, para haver plano atenuado com folga
      OP=null;go("operador");go("opnova");OP=opNovo();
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
            if l.startswith("Toda série (produto + ponto + NQA)") or l.startswith("O sistema aplica as regras automaticamente"):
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
    assert "nível sigma" in r.lower() and "3,72" in r, r
    pg.fill("#ppmNC", "0"); assert "não garante processo sem defeito" in texto(pg, "#ppmRes")
    pg.fill("#ppmNC", "1300")
    assert pg.evaluate("!document.querySelector('#ppmRes .bigs')&&!!document.querySelector('#ppmRes .terro')")
    ir(pg, "ppm", "exemplo")
    igual(texto(pg, "#ppmExV"), pg.evaluate("ppmFmt(ppmDe(16,1200))"), "exemplo")
    for sec in ["conceito", "formulas"]:
        ir(pg, "ppm", sec); assert len(texto(pg, "#tcorpo")) > 300, sec
    igual(pg.evaluate("JSON.stringify(S)"), antes, "nada gravado")


# ---------- módulo X-R ----------
AIAG = {2: (1.880, 0, 3.267, 1.128), 3: (1.023, 0, 2.574, 1.693), 4: (.729, 0, 2.282, 2.059), 5: (.577, 0, 2.114, 2.326), 6: (.483, 0, 2.004, 2.534),
        7: (.419, .076, 1.924, 2.704), 8: (.373, .136, 1.864, 2.847), 9: (.337, .184, 1.816, 2.970), 10: (.308, .223, 1.777, 3.078)}


def num(t):
    return float(t.replace(".", "").replace(",", "."))


@teste
def t_xr_constantes(pg):
    ir(pg, "xr", "formulas")
    tela = pg.evaluate("()=>[...document.querySelectorAll('#xrConst tbody tr')].map(r=>[...r.cells].map(c=>c.innerText.trim()))")
    igual({int(l[0]): tuple(num(v) for v in l[1:]) for l in tela}, {n: tuple(float(v) for v in k) for n, k in AIAG.items()}, "tabela de constantes")
    igual(pg.evaluate("()=>Object.entries(CEP_K).map(([n,k])=>[+n,k.A2,k.D3,k.D4,k.d2])"), [[n, *k] for n, k in AIAG.items()], "CEP_K")


@teste
def t_xr_exemplo(pg):
    ir(pg, "xr", "exemplo")
    G = pg.evaluate("XR_EXEMPLO")
    certo = limites_independentes(G, .577, 0, 2.114, 2.326)
    tela = pg.evaluate("()=>[...document.querySelectorAll('#xrLim tbody tr')].map(r=>[...r.cells].slice(1).map(c=>c.innerText.trim()))")
    esperado = [[certo["lsc"], certo["lc"], certo["lic"]], [certo["rlsc"], certo["rlc"], certo["rlic"]]]
    for lt, le in zip(tela, esperado):
        for a, b in zip(lt, le):
            assert abs(num(a) - b) <= 5.1e-5, (a, b)
    igual(pg.evaluate("xrExemploDados().sinais.length"), 0, "o exemplo é estável")
    assert "Nenhum sinal" in texto(pg, "#tcorpo")


@teste
def t_xr_sinais(pg):
    r = pg.evaluate("()=>Object.keys(XR_SINAIS).map(k=>{const {D}=xrIlustra(+k);return [+k,[...new Set(D.sinais.map(g=>g.carta+g.r))]]})")
    for regra, achou in r:
        igual(achou, ["X̄" + str(regra)], f"ilustração {regra}")
    roda = """(v)=>{const comp=v.map((x,i)=>({r:{id:"b"+i,em:String(i).padStart(3,"0")},seq:i+1,xb:x,R:2}));return cepCalc(comp,CEP_K[5],{limites:XR_SL}).sinais.map(g=>g.r)}"""
    oito = [10.3, 10.5, 10.2, 10.6, 10.4, 10.7, 10.3, 10.5]
    igual(pg.evaluate(roda, oito), [], "8 pontos não disparam a regra 2")
    igual(pg.evaluate(roda, oito + [10.4]), [2], "9 pontos disparam")
    igual(pg.evaluate(roda, oito[:4] + [10] + oito[4:] + [10.4]), [], "ponto na linha central interrompe")
    igual(pg.evaluate(roda, [13.0]), [], "ponto exatamente no LSC não está fora")
    ir(pg, "xr", "sinais")
    igual(pg.evaluate("document.querySelectorAll('.xsinal svg .cep-pt.sinal').length>=5"), True, "pontos destacados")
    t = texto(pg, "#tcorpo")
    for trecho in ["Nelson", "ISO 8258", "ISO 7870-2", "não foi conferido", "escolha do sistema"]:
        assert trecho in t, trecho


@teste
def t_xr_colar(pg):
    r = pg.evaluate("t=>xrLer(t,5).map(a=>[a.ok,a.valores])", "\n1,2 1,3;1,4\t1,5 1,6\n\n1 2 3 4 5 6\n1 -2 3 4 5\n1e3 1 1 1 1\n1.5 1 1 1 1\n1 2 3\n")
    igual([a[0] for a in r], [True, False, False, False, True, False], "validade das linhas")
    igual(r[0][1], [1.2, 1.3, 1.4, 1.5, 1.6], "vírgula decimal")


def linhas_n(pg, k, n=5):
    return "\n".join(" ".join(str(round(10 + ((i * 7 + j * 3) % 11 - 5) / 20, 2)).replace(".", ",") for j in range(n)) for i in range(k))


@teste
def t_xr_simulacao(pg):
    antes = pg.evaluate("JSON.stringify(S)")
    ir(pg, "xr", "sim")

    def colar(t):
        pg.evaluate("t=>{xrSim={n:5,linhas:[xrLinhaVazia(5)],cola:'',aviso:''};xrAdiciona(t);pgTeoria()}", t)

    colar(linhas_n(pg, 9)); assert "Sem limites ainda" in texto(pg, "#xrOut") and not pg.query_selector("#xrLim")
    colar(linhas_n(pg, 10)); assert "provisórios" in texto(pg, "#xrOut") and pg.query_selector("#xrLim")
    colar(linhas_n(pg, 25)); assert "estabelecidos" in texto(pg, "#xrOut")
    r = pg.evaluate("()=>{const D=xrCalc(xrSim.linhas,5);return {L:D.L,G:D.comp.slice(0,20).map(s=>s.vals)}}")
    for k, v in limites_independentes(r["G"], .577, 0, 2.114, 2.326).items():
        assert abs(r["L"][k] - v) < 1e-9, (k, r["L"][k], v)
    colar("\n".join(["5 5 5 5 5"] * 12)); assert "não há variação" in texto(pg, "#xrOut")
    igual(pg.evaluate("document.querySelectorAll('#xrOut .cep-pt.sinal').length"), 0, "sem sinais com R zero")
    colar("\n".join(["0,3 0,3 0,3 0,3 0,3", "0,1 0,1 0,1 0,1 0,1"] * 8)); assert "não há variação" in texto(pg, "#xrOut")
    # trocar n não apaga o que foi digitado
    colar(linhas_n(pg, 12))
    pg.select_option("#xrN", "4"); pg.wait_for_timeout(150)
    assert pg.evaluate("xrSim.linhas.every(l=>l.filter(Boolean).length===5)&&document.querySelectorAll('#xrTab tr.xrbad').length===12")
    pg.select_option("#xrN", "5"); pg.wait_for_timeout(150)
    igual(pg.evaluate("document.querySelectorAll('#xrTab tr.xrbad').length"), 0, "voltando ao n original")
    # digitar atualiza o resultado e mantém o foco
    pg.fill('[data-xr="0,0"]', "abc")
    assert pg.evaluate("document.activeElement.dataset.xr==='0,0'&&document.querySelectorAll('#xrTab tr.xrbad').length===1")
    colar(linhas_n(pg, 130))
    igual(pg.evaluate("xrSim.linhas.length"), 100, "máximo de linhas")
    assert "30 linha(s) não entraram" in texto(pg, "#tcorpo")
    assert pg.evaluate("document.querySelector('#xrMais').disabled")
    # carregar exemplo pede confirmação quando há valores
    pg.click("#xrEx"); pg.wait_for_timeout(200)
    assert pg.evaluate("!!document.querySelector('#dlgQ[open]')"), "sem confirmação"
    pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
    igual(pg.evaluate("xrSim.linhas.length"), 100, "cancelar mantém")
    igual(pg.evaluate("JSON.stringify(S)"), antes, "nada gravado")


@teste
def t_xr_pesagem_link(pg):
    pg.evaluate("go('pesagem')"); pg.wait_for_timeout(400)
    t = texto(pg); assert "Nelson (1984)" in t and "ISO 8258" in t, "linha Regras"
    pg.click("#psSinais"); pg.wait_for_timeout(300)
    assert pg.evaluate("location.hash==='#teoria/xr'&&!!document.querySelector('.xsinal')")


# ---------- telas ----------
# elementos que passam da largura da janela, fora dos quadros que rolam
JS_VAZA = """()=>{const rola=e=>{for(let p=e.parentElement;p&&p.id!=='page';p=p.parentElement){const o=getComputedStyle(p).overflowX;if(o==='auto'||o==='scroll'||o==='hidden')return true}return false};
  return [...document.querySelectorAll('#page *')].filter(e=>{const r=e.getBoundingClientRect();return r.width&&(r.right>innerWidth+1||r.left<-1)&&!rola(e)&&!(e instanceof SVGElement&&e.tagName!=='svg')}).slice(0,3).map(e=>e.tagName+'.'+e.getAttribute('class')+' '+Math.round(e.getBoundingClientRect().right))}"""


@teste
def t_telas_larguras(pg):
    ruins = []
    for largura in [375, 768, 1280]:
        pg.set_viewport_size({"width": largura, "height": 900})
        pg.evaluate("()=>{sim.d='2';ppmSim={t:'1200',nc:'16'};xrSim={n:5,linhas:XR_EXEMPLO.map(g=>g.map(v=>String(v).replace('.',','))),cola:'',aviso:''}}")
        pg.evaluate("go('teoria')"); pg.wait_for_timeout(150)
        telas = [("hub", None)] + [(m, s) for m, secs in pg.evaluate("Object.entries(TMODS).map(([k,m])=>[k,m.sec.map(x=>x[0])])") for s in secs]
        for mod, sec in telas:
            if sec:
                ir(pg, mod, sec)
                pg.evaluate("()=>document.querySelectorAll('#tcorpo details').forEach(d=>d.open=true)"); pg.wait_for_timeout(80)
            v = pg.evaluate(JS_VAZA)
            rolagem = pg.evaluate("document.documentElement.scrollWidth-innerWidth")
            if v or rolagem > 0:
                ruins.append((largura, mod, sec, rolagem, v))
    assert not ruins, ruins[:5]


@teste
def t_rotas_do_sistema(pg):
    pg.evaluate("loadDemo()"); pg.wait_for_timeout(3000)
    for rota in ["painel", "operador", "inspecoes", "ocorrencias", "pesagem", "investigacoes", "biblioteca", "cadastros", "teoria", "dados", "ajuda"]:
        pg.evaluate("r=>go(r)", rota); pg.wait_for_timeout(200)
        assert len(texto(pg)) > 80, rota
        assert not pg.erros, (rota, pg.erros[:2])
    for js in ["go('inspecao',S.inspecoes[0].id)", "go('arvore',S.investigacoes[0].id)", "go('ajuda','teoria')"]:
        pg.evaluate(js); pg.wait_for_timeout(200)
        assert not pg.erros, (js, pg.erros[:2])


@teste
def t_inspetor_sem_acesso(pg):
    r = pg.evaluate("""()=>{colab={email:"i@x.com",nome:"I",papel:"inspetor",ativo:true};user={email:"i@x.com"};cloudState="ok";sessionStorage.removeItem("jsp-modo-local");
      const out=[];for(const h of [["teoria",null],["teoria","xr"],["planos",null]]){route={p:h[0],id:h[1]};render();out.push([soOperador(),route.p])}return out}""")
    igual(r, [[True, "operador"]] * 3, "inspetor")


# ---------- manual ----------
@teste
def t_manual(pg):
    for tid in ["planos", "teoria_ppm", "teoria_xr", "navegar"]:
        pg.evaluate("i=>go('ajuda',i)", tid); pg.wait_for_timeout(500)
        t = texto(pg)
        assert "Planos NBR 5426" not in t, tid
        if tid != "navegar":
            assert "Teoria e Simulações" in t, tid
            ok = pg.evaluate("()=>{const i=[...document.querySelectorAll('#page img')];i.forEach(x=>x.loading='eager');return Promise.all(i.map(x=>x.decode().then(()=>x.naturalWidth>0,()=>false))).then(r=>r.length>0&&r.every(Boolean))}")
            assert ok, f"imagem do tópico {tid}"
    html = (pathlib.Path(__file__).resolve().parents[2] / "index.html").read_text(encoding="utf-8")
    assert "Planos NBR 5426" not in html and "regras da ISO 8258" not in html


@teste
def t_manual_sem_tela_de_entrada_e_com_roteiros_validos(pg):
    # quem lê o manual já entrou no sistema: não há tópico de login, e todo "Comece por aqui" aponta para tópicos que existem
    r = pg.evaluate("()=>({tem:MANUAL.some(m=>m.id==='acesso'||/Criar a conta e entrar/.test(m.t)),ruins:Object.values(MAN_PERFIL).flatMap(p=>p.comece).filter(id=>!MANUAL.some(m=>m.id===id)),vazios:Object.values(MAN_PERFIL).filter(p=>!p.comece.length).length})")
    igual(r, {"tem": False, "ruins": [], "vazios": 0}, "manual sem login e roteiros válidos")
    pg.evaluate("go('ajuda')"); pg.wait_for_timeout(400)
    assert "Criar a conta e entrar" not in texto(pg, "body")


# ---------- achados da revisão ----------
@teste
def t_textos_fieis_ao_codigo(pg):
    # com 30 lotes aceitos em normal o sistema não muda sozinho para a atenuada: os textos não podem prometer isso
    r = pg.evaluate("""()=>{const p=S.produtos[0],antes=S.inspecoes;S.inspecoes=Array.from({length:30},(_,i)=>({id:"q"+i,createdAt:i+1,data:"2026-10-01",productId:p.id,ponto:"FL",nqa:10,regime:"N",result:"A",d:0,n:50,N:500}));
      const rs=regimeState(p.id,"FL",10,null,false);S.inspecoes=antes;return [rs.reg,!!rs.eligibleR?.ok]}""")
    igual(r, ["N", True], "premissa")
    ir(pg, "nbr", "formulas"); pg.evaluate("()=>document.querySelectorAll('details[data-bl]').forEach(d=>d.open=true)")
    t = texto(pg, "#tcorpo")
    assert "muda o regime sozinho" not in t and "aplica as regras automaticamente" not in t
    assert "não é automática" in t, "falta a ressalva da atenuada"
    ir(pg, "nbr", "conceito"); assert "não é automática" in texto(pg, "#tcorpo")
    ir(pg, "xr", "exemplo")
    t = texto(pg, "#tcorpo"); assert "só variação de causas comuns" not in t and "pelas regras aplicadas" in t, "exemplo X-R"


@teste
def t_ppm_sem_arredondar_para_o_extremo(pg):
    for tot, nc in [("100000", "99999"), ("1000000", "999999"), ("1000", "999"), ("1000000000000", "999999999999"), ("3", "2")]:
        ir(pg, "ppm", "sim"); pg.fill("#ppmT", tot); pg.fill("#ppmNC", nc)
        v = pg.evaluate("()=>[...document.querySelectorAll('#ppmRes .bigs .v')].map(e=>e.innerText)")
        assert v[1] != "100%" and v[0] != "1.000.000" and v[2] != "1 a cada 1", (tot, nc, v)
    pg.fill("#ppmT", "10"); pg.fill("#ppmNC", "10")
    igual(pg.evaluate("()=>[...document.querySelectorAll('#ppmRes .bigs .v')].map(e=>e.innerText)"), ["1.000.000", "100%", "1 a cada 1", "0,00"], "tudo defeituoso")


@teste
def t_nbr_lote_inteiro(pg):
    ir(pg, "nbr", "sim")
    for n in ["500.5", "8.5", "0", "-3"]:
        pg.fill("#sN", n); pg.dispatch_event("#sN", "change"); pg.wait_for_timeout(250)
        t = texto(pg, "#tcorpo")
        assert not pg.query_selector(".bigs") and not pg.query_selector("#sD") and "null" not in t and "número inteiro" in t, (n, t[-200:])


@teste
def t_nbr_foco_no_d(pg):
    ir(pg, "nbr", "sim")
    pg.click("#sN"); pg.fill("#sN", "800")
    pg.click("#sD"); pg.wait_for_timeout(150)
    igual(pg.evaluate("document.activeElement.id"), "sD", "foco no campo d")
    pg.keyboard.type("1"); pg.wait_for_timeout(1200)
    igual(pg.evaluate("[sim.N,sim.d,document.activeElement.id]"), ["800", "1", "sD"], "valor digitado mantido")


# ---------- sigma na calculadora, aviso de demonstração e aprovação da atenuada ----------
@teste
def t_ppm_sigma(pg):
    from statistics import NormalDist
    ir(pg, "ppm", "sim")
    v = lambda: pg.evaluate("()=>[...document.querySelectorAll('#ppmRes .bigs .v')].map(e=>e.innerText)")
    for tot, nc in [(500, 20), (1200, 16), (1000000, 3)]:
        pg.fill("#ppmT", str(tot)); pg.fill("#ppmNC", str(nc))
        certo = f"{NormalDist().inv_cdf(1 - nc / tot) + 1.5:.2f}".replace(".", ",")
        igual(v()[3], certo, f"sigma de {nc}/{tot}")
        assert "1,5" in texto(pg, "#ppmRes") and "Nível sigma" in texto(pg, "#ppmRes")
    pg.fill("#ppmT", "10"); pg.fill("#ppmNC", "0")
    igual(v()[3], "> 6", "sem não conformes")
    assert "não prova" in texto(pg, "#ppmRes"), "falta a ressalva do > 6"


@teste
def t_demo_remover_no_aviso(pg):
    real = "({id:'real1',createdAt:1,data:'2026-01-05',productId:S.produtos[0].id,produto:'x',ponto:'FL',nqa:10,nivel:'II',regime:'N',result:'A',d:0,n:50,N:500,ac:3,re:4,defeitos:{},lote:'R1'})"
    pg.evaluate("async()=>{await loadDemo();await persist('inspecoes'," + real + ")}")
    pg.evaluate("go('painel')"); pg.wait_for_timeout(500)
    conta = "()=>['inspecoes','investigacoes','pesagens'].map(k=>S[k].filter(x=>x.demo).length)"
    assert min(pg.evaluate(conta)) > 0, "premissa"
    pg.click("#demoBanner button", timeout=3000); pg.wait_for_timeout(2500)
    igual(pg.evaluate(conta), [0, 0, 0], "demo removida")
    igual(pg.evaluate("[location.hash,!!document.querySelector('#demoBanner'),S.inspecoes.map(x=>x.id)]"), ["#painel", False, ["real1"]], "fica na tela e mantém o real")


@teste
def t_demo_remover_na_tela_do_registro(pg):
    pg.evaluate("loadDemo()")
    pg.evaluate("go('inspecao',S.inspecoes.find(x=>x.demo).id)"); pg.wait_for_timeout(500)
    pg.click("#demoBanner button", timeout=3000); pg.wait_for_timeout(2500)
    igual(pg.evaluate("[S.inspecoes.length,!!document.querySelector('#demoBanner')]"), [0, False], "removida sem erro")
    assert texto(pg).strip(), "tela em branco"


SERIE = """async()=>{for(const x of [...S.inspecoes])await delLocal('inspecoes',x.id);const p=S.produtos[0];
  for(let i=0;i<10;i++)await persist('inspecoes',{id:'q'+i,createdAt:i+1,data:'2026-10-'+String(i+1).padStart(2,'0'),productId:p.id,produto:p.nome,ponto:'FL',nqa:10,nivel:'II',regime:'N',result:'A',d:0,n:50,N:500,ac:3,re:4,defeitos:{},lote:'Q'+i});
  window.__est=()=>{const r=regimeState(p.id,'FL',10,null,false);return r.reg+(r.eligibleR?.ok?'+eleg':'')};
  window.__lote=(id,dia,o)=>persist('inspecoes',Object.assign({id,createdAt:100+dia,data:'2026-11-'+String(dia).padStart(2,'0'),productId:p.id,produto:p.nome,ponto:'FL',nqa:10,nivel:'II',regime:'R',result:'A',d:0,n:20,N:500,ac:1,re:4,defeitos:{},lote:id},o||{}));
  go('painel')}"""


def _serie(pg):
    pg.evaluate(SERIE); pg.wait_for_timeout(500)


def _clica(pg, sel, motivo=None):
    pg.click(sel, timeout=3000); pg.wait_for_timeout(250)
    if motivo is None:
        pg.click('#dlgQ [data-q="ok"]', timeout=3000)
    else:
        pg.fill("#rsTxt", motivo, timeout=3000); pg.click("#rsOk", timeout=3000)
    pg.wait_for_timeout(500)


@teste
def t_atenuada_aprovar(pg):
    _serie(pg)
    igual(pg.evaluate("__est()"), "N+eleg", "premissa")
    pg.click("[data-aten]", timeout=3000); pg.wait_for_timeout(250)
    t = texto(pg, "#dlgQ")
    for trecho in ["10 lotes", "produção", "regular", "5.3.3"]:
        assert trecho in t, (trecho, t)
    pg.click('#dlgQ [data-q="c"]'); pg.wait_for_timeout(300)
    igual(pg.evaluate("__est()"), "N+eleg", "cancelar não aprova")
    _clica(pg, "[data-aten]")
    igual(pg.evaluate("__est()"), "R", "aprovada")
    igual(pg.evaluate("(()=>{const c=S.inspecoes.find(x=>x.id==='q9').comutacao;return [c.tipo,!!c.em,'por' in c]})()"), ["atenuada", True, True], "registro")
    assert "Atenuada" in texto(pg) and pg.query_selector("[data-normal]") and not pg.query_selector("[data-aten]")
    # a Tela do operador passa a usar o plano atenuado
    igual(pg.evaluate("(()=>{const p=S.produtos[0],o=opPlan({productId:p.id,ponto:'FL',N:'500'});return presetOf(p,'FL').nqa===10?o.reg:'R'})()"), "R", "operador")
    pg.evaluate("__lote('r1',1)"); igual(pg.evaluate("__est()"), "R", "lote aceito mantém")
    for res in ["AR", "R"]:
        pg.evaluate("r=>__lote('r2',2,{result:r,d:r==='R'?5:2})", res)
        igual(pg.evaluate("__est()"), "N", f"{res} volta ao normal, sem elegibilidade imediata")


@teste
def t_atenuada_cancelar_e_encerrar(pg):
    _serie(pg)
    _clica(pg, "[data-aten]")
    _clica(pg, "[data-normal]", "aprovado por engano")
    igual(pg.evaluate("__est()"), "N+eleg", "cancelada antes de qualquer lote: continua elegível")
    _clica(pg, "[data-aten]")
    pg.evaluate("__lote('r1',1)")
    pg.evaluate("go('painel')"); pg.wait_for_timeout(400)
    _clica(pg, "[data-normal]", "produção irregular <b>no molde</b>")
    igual(pg.evaluate("__est()"), "N", "encerrada: recomeça a contagem")
    r = pg.evaluate("()=>{const p=S.produtos[0],r=regimeState(p.id,'FL',10,null,false),x=S.inspecoes.find(i=>i.id==='r1');return [r.reason,x.comutacao.motivo,S.inspecoes.find(i=>i.id==='q9').comutacaoHist.length]}")
    assert "produção irregular" in r[0] and "molde" in r[1] and r[2] == 2, r
    assert "<b>no molde</b>" in texto(pg), "o motivo digitado precisa aparecer como texto, sem virar HTML"


@teste
def t_atenuada_so_vale_com_as_condicoes(pg):
    _serie(pg)
    _clica(pg, "[data-aten]")
    pg.evaluate("delLocal('inspecoes','q3')")
    igual(pg.evaluate("__est()"), "N", "excluiu um dos 10: aprovação deixa de valer")
    _serie(pg)
    _clica(pg, "[data-aten]")
    pg.evaluate("persist('inspecoes',{...S.inspecoes.find(x=>x.id==='q5'),id:'z',lote:'Z',createdAt:999,result:'R',d:9})")
    igual(pg.evaluate("__est()"), "N", "rejeitado com data anterior: aprovação deixa de valer")
    # aprovação gravada em série que nunca foi elegível é ignorada
    pg.evaluate("async()=>{for(const x of [...S.inspecoes])await delLocal('inspecoes',x.id);await __lote('so',1,{regime:'N',comutacao:{tipo:'atenuada',em:'2026-11-01',por:''}})}")
    igual(pg.evaluate("__est()"), "N", "sem elegibilidade")


# ---------- funil de NQA ----------
@teste
def t_funil_regra(pg):
    r = pg.evaluate("""()=>{const f=(fl,extra)=>{const p={id:'z',preset:{FL:Object.assign({nqa:fl},extra||{}),EST:{nqa:12,N:300},MOLD:{nqa:12}}};return ['FL','EST','MOLD'].map(k=>presetOf(p,k).nqa)};
      return {zero:f(0),meio:f(3),teto:f(8),sem:f(null),n:presetOf({preset:{FL:{nqa:0},EST:{nqa:12,N:300}}},'EST').N,
        toyota:['FL','EST','MOLD'].map(k=>NQA[presetOf(S.produtos.find(x=>x.id==='1500130050'),k).nqa]),
        antigo:presetOf({ref:true,preset:{FL:{nqa:10,proposta:true}}},'MOLD').nqa,
        confirmado:['FL','EST'].map(k=>presetOf({ref:true,preset:{FL:{nqa:10,proposta:false}}},k).nqa)}}""")
    igual(r["zero"], [0, 5, 10], "FL 0,010")
    igual(r["meio"], [3, 8, 13], "FL 0,040")
    igual(r["teto"], [8, 13, 15], "teto em 10%")
    igual(r["sem"], [None, None, None], "sem FL não há NQA")
    igual(r["n"], 300, "tamanho do lote continua por ponto")
    igual(r["toyota"], ["0,010", "0,10", "1,0"], "Toyota")
    igual(r["antigo"], 10, "cadastro antigo (1,0 proposto) passa a usar o funil de 0,010")
    igual(r["confirmado"], [10, 15], "NQA confirmado pela Qualidade é respeitado")


@teste
def t_funil_ordem(pg):
    # em todo lote, a chance de aceitar é: final de linha <= estufa <= moldagem (normal e severa)
    r = pg.evaluate("""()=>{const pa=(pl,p)=>{let s=0,t=Math.pow(1-p,pl.n);for(let k=0;k<=pl.ac;k++){s+=t;t*=(pl.n-k)/(k+1)*p/(1-p)}return s},ruins=[];
      for(let f=0;f<=15;f++)for(const reg of ['N','T'])for(const [a] of T1_RANGES)for(const N of [Math.max(2,a),a+1])for(const p of [.0005,.001,.005,.01,.03,.08]){
        const preset={FL:{nqa:f}},q=['FL','EST','MOLD'].map(k=>samplingPlan(N,'II',presetOf({preset},k).nqa,reg));if(q.some(x=>!x))continue;const v=q.map(x=>pa(x,p));
        if(v[1]<v[0]-.001||v[2]<v[1]-.001)ruins.push([f,reg,N,p])}
      const t=['FL','EST','MOLD'].map(k=>{const x=samplingPlan(500,'II',presetOf(S.produtos[0],k).nqa,'N');return [x.n,x.ac]});return [ruins.slice(0,5),t]}""")
    igual(r[0], [], "ordem do funil")
    igual(r[1], [[500, 0], [125, 0], [50, 1]], "planos da Toyota para lote de 500")


@teste
def t_funil_cadastro_e_operador(pg):
    pg.evaluate("go('produto','1500130050')"); pg.wait_for_timeout(500)
    igual(pg.evaluate("[...document.querySelectorAll('select[data-f=nqa]')].map(e=>e.dataset.pp)"), ["FL"], "só o final de linha é editável")
    t = texto(pg); assert "funil" in t.lower() and "não faz parte da NBR 5426" in t, t[:600]
    pg.select_option('select[data-pp="FL"][data-f="nqa"]', "2"); pg.wait_for_timeout(400)
    igual(pg.evaluate("()=>[...document.querySelectorAll('[data-nqaauto]')].map(e=>e.dataset.nqaauto+':'+e.innerText)"), ["MOLD:2,5", "EST:0,25"], "derivados atualizam na hora")
    pg.click("#pdS"); pg.wait_for_timeout(500)
    r = pg.evaluate("()=>{const p=S.produtos.find(x=>x.id==='1500130050');return ['FL','EST','MOLD'].map(k=>opPlan({productId:p.id,ponto:k,N:'500'}).nqa)}")
    igual(r, [2, 7, 12], "a Tela do operador usa o funil")


# ---------- carta X-R por produto ----------
DOIS = """async()=>{await persist('produtos',{id:'P2',nome:'Produto Dois',preset:{},ftp:{rev:'',data:'',params:ftpTemplate(false)}});
  const g=(pid,k,base)=>({id:pid+'_'+k,createdAt:k,kind:'sg',tipo:'seco',productId:pid,n:5,em:new Date(Date.UTC(2026,9,1,8)+k*36e5).toISOString(),lote:'1',turno:'1º',por:'t',valores:[0,1,2,3,4].map(i=>+(base+((k*3+i*7)%5)/1000).toFixed(3)),demo:false});
  for(let k=0;k<12;k++)await persist('pesagens',g(PESO_PROD,k,1.26));
  for(let k=0;k<22;k++)await persist('pesagens',g('P2',k,2.50));
  await persist('inspecoes',{id:'i1',createdAt:1,data:'2026-10-01',productId:PESO_PROD,produto:'x',ponto:'FL',nqa:0,nivel:'II',regime:'N',result:'A',d:0,n:50,N:50,ac:0,re:1,defeitos:{},lote:'I1'});
  await setMeta('pesoProd',null);go('painel')}"""


@teste
def t_xr_por_produto(pg):
    pg.evaluate(DOIS); pg.wait_for_timeout(700)
    resumo = lambda: texto(pg, "#cepCard .cepsum")
    assert "12 subgrupos" in resumo(), resumo()
    pg.select_option("#cepCard select[data-pesoprod]", "P2"); pg.wait_for_timeout(500)
    assert "22 subgrupos" in resumo() and "2,50" in resumo(), resumo()
    assert "Produto Dois" in texto(pg, ".kpi.pesok")
    # o filtro de produto do painel manda no gráfico
    pg.select_option("#pfP", "1500130050"); pg.wait_for_timeout(500)
    assert "12 subgrupos" in resumo() and pg.evaluate("document.querySelector('#cepCard select[data-pesoprod]').disabled")
    pg.select_option("#pfP", ""); pg.wait_for_timeout(500)
    assert "22 subgrupos" in resumo(), "volta à escolha do gráfico"
    # limites calculados só com os dados do próprio produto
    r = pg.evaluate("()=>[cepDados('seco','P2').L.lc,cepDados('seco',PESO_PROD).L.lc,cepDados('seco','P2').sgs.length]")
    assert r[0] > 2.4 and r[1] < 1.3 and r[2] == 22, r
    pg.evaluate("go('pesagem','seco')"); pg.wait_for_timeout(500)
    igual(pg.evaluate("document.querySelector('select[data-pesoprod]').value"), "P2", "a escolha acompanha")
    assert "Protótipo" not in texto(pg)
    # base redefinida de um produto não afeta o outro
    pg.evaluate("persist('pesagens',{id:pesoBaseId('seco','P2'),kind:'base',tipo:'seco',productId:'P2',inicioEm:S.pesagens.find(r=>r.id==='P2_5').em,inicioSeq:6})")
    igual(pg.evaluate("[pesoBaseId('seco',PESO_PROD),!!cepDados('seco','P2').base,!!cepDados('seco',PESO_PROD).base]"), ["base_seco", True, False], "base por produto")


@teste
def t_xr_operador_escolhe_produto(pg):
    pg.evaluate(DOIS); pg.wait_for_timeout(500)
    pg.evaluate("go('oppeso','seco')"); pg.wait_for_timeout(500)
    pg.select_option("select[data-pesoprod]", "P2"); pg.wait_for_timeout(500)
    assert "Produto Dois" in texto(pg, "#psFormCard")
    for i in range(5):
        pg.fill(f'[data-psv="{i}"]', "2,501")
    pg.dispatch_event('[data-psv="4"]', "change"); pg.wait_for_timeout(300)
    pg.click("#psSave"); pg.wait_for_timeout(600)
    r = pg.evaluate("()=>{const n=S.pesagens.filter(r=>r.kind==='sg');return [n.filter(r=>r.productId==='P2').length,n.filter(r=>r.productId===PESO_PROD).length]}")
    igual(r, [23, 12], "o subgrupo vai para o produto escolhido")
    # trocar de produto limpa o que foi digitado
    pg.fill('[data-psv="0"]', "2,5"); pg.dispatch_event('[data-psv="0"]', "change"); pg.wait_for_timeout(300)
    pg.select_option("select[data-pesoprod]", "1500130050"); pg.wait_for_timeout(500)
    igual(pg.input_value('[data-psv="0"]'), "", "formulário limpo")


# ---------- sincronização com o banco (banco falso), botão 100%, lote repetido ----------
SB_FALSO = """()=>{window.__db={};window.__falha=false;window.__aoGravar=null;window.__devolve=null;window.__grande=false;
  sb={from:t=>({select:()=>({eq:(k,v)=>({maybeSingle:async()=>({data:(__db[t]||{})[v]||null,error:null})})}),
    upsert:r=>({select:async()=>{if(__falha)return {error:{message:"Failed to fetch"}};if(__grande)return {error:{code:"54000",message:"Registro grande demais"}};if(__aoGravar){const f=__aoGravar;__aoGravar=null;await f()}
      (__db[t]=__db[t]||{})[r.id]={excluido:r.excluido,dados:__devolve?__devolve(r.dados):r.dados};return {data:[{dados:__db[t][r.id].dados}],error:null}}})})};
  user={email:"a@teste",id:"u1"};cloudState="ok"}"""
INSP = "{id:'%s',createdAt:1,data:'2026-11-05',productId:S.produtos[0].id,produto:'x',ponto:'FL',nqa:10,nivel:'II',regime:'N',result:'A',d:0,n:50,N:500,ac:3,re:4,defeitos:{},lote:'%s'}"


@teste
def t_sync_fila_e_envio(pg):
    pg.evaluate(SB_FALSO)
    pg.evaluate("window.__falha=true"); pg.evaluate("persist('inspecoes'," + INSP % ("s1", "S1") + ")"); pg.wait_for_timeout(300)
    igual(pg.evaluate("S.meta.fila.map(q=>q.id)"), ["s1"], "sem rede: fica na fila")
    # durante o envio entra outro item: a limpeza da fila não pode levá-lo junto
    pg.evaluate("cloudState='ok';window.__falha=false;window.__aoGravar=()=>enqueue('inspecoes','novo',false)")
    pg.evaluate("flushQueue()"); pg.wait_for_timeout(300)
    igual(pg.evaluate("[S.meta.fila.map(q=>q.id),!!__db.inspecoes.s1]"), [["novo"], True], "envia o que estava e mantém o que chegou no meio")
    # envio bem-sucedido não deixa nada na fila
    pg.evaluate("persist('inspecoes'," + INSP % ("s2", "S2") + ")"); pg.wait_for_timeout(300)
    igual(pg.evaluate("[S.meta.fila.some(q=>q.id==='s2'),!!__db.inspecoes.s2]"), [False, True], "enviado")


@teste
def t_uso_do_banco_aviso_70_e_90(pg):
    pg.evaluate(SB_FALSO)
    pg.evaluate("colab={papel:'admin',email:'a@teste',nome:'A'};cloudState='ok'")
    def faixa(mb):
        pg.evaluate(f"usoBanco={mb}*1048576;go('painel')"); pg.wait_for_timeout(400)
        return pg.evaluate("[...document.querySelectorAll('#page .banner')].filter(b=>b.textContent.includes('banco de dados')).map(b=>b.className+'|'+b.textContent.slice(0,60))")
    igual(faixa(200), [], "40%: sem aviso")
    igual(faixa(349), [], "69,8%: sem aviso")
    a = faixa(350); assert len(a) == 1 and "warn" in a[0] and "70%" in a[0], a
    a = faixa(449); assert len(a) == 1 and "warn" in a[0], a
    a = faixa(450); assert len(a) == 1 and "nc" in a[0] and "quase cheio" in a[0], a
    # gestor não vê o aviso
    pg.evaluate("colab={papel:'gestor',email:'g@teste',nome:'G'};usoBanco=480*1048576;go('painel')"); pg.wait_for_timeout(300)
    igual(pg.evaluate("document.body.innerText.includes('quase cheio')"), False, "só o Administrador")
    # cartão em Dados e configuração, sempre visível para o Administrador
    pg.evaluate("colab={papel:'admin',email:'a@teste',nome:'A'};usoBanco=125*1048576;go('dados')"); pg.wait_for_timeout(400)
    t = texto(pg, "#usoBancoCard")
    assert "125,0 MB" in t and "25,0% preenchido" in t and "500 MB" in t, t


@teste
def t_sync_registro_grande_demais_sai_da_fila(pg):
    # o banco recusa registro acima de 256 KB (código 54000): repetir não adianta, então sai da fila e o usuário é avisado
    pg.evaluate(SB_FALSO)
    pg.evaluate("window.__grande=true"); pg.evaluate("persist('inspecoes'," + INSP % ("g1", "G1") + ")"); pg.wait_for_timeout(400)
    igual(pg.evaluate("[S.meta.fila.some(q=>q.id==='g1'),$('#toast').textContent.includes('256 KB')]"), [False, True], "sai da fila e avisa")
    pg.evaluate("window.__grande=false;flushQueue()"); pg.wait_for_timeout(300)
    igual(pg.evaluate("!!(__db.inspecoes||{}).g1"), False, "não é reenviado sozinho")


@teste
def t_sync_nao_sobrescreve_versao_mais_nova(pg):
    pg.evaluate(SB_FALSO)
    # o banco tem a decisão do gestor (mais nova); o aparelho tem a cópia antiga
    pg.evaluate("""async()=>{await persist('inspecoes',""" + INSP % ("v1", "V1") + """);
      __db.inspecoes.v1={excluido:false,dados:{...S.inspecoes.find(x=>x.id==='v1'),updatedAt:Date.now()+1e7,disp:{tipo:'rejeitar'}}};
      const velha={...S.inspecoes.find(x=>x.id==='v1'),updatedAt:1,obs:'velha'};await putLocal('inspecoes',velha);await enqueue('inspecoes','v1',false);await flushQueue()}""")
    r = pg.evaluate("[__db.inspecoes.v1.dados.disp?.tipo,S.inspecoes.find(x=>x.id==='v1').disp?.tipo,S.meta.fila.length]")
    igual(r, ["rejeitar", "rejeitar", 0], "vale a versão mais nova do banco")
    # lote excluído no banco não ressuscita
    pg.evaluate("""async()=>{__db.inspecoes.v1={excluido:true,dados:{}};await persist('inspecoes',S.inspecoes.find(x=>x.id==='v1'))}""")
    igual(pg.evaluate("[__db.inspecoes.v1.excluido,S.inspecoes.some(x=>x.id==='v1')]"), [True, False], "excluído continua excluído")
    # restaurar de propósito (administrador) grava de novo e tira a marca de excluído
    pg.evaluate("""async()=>{await persist('inspecoes',{id:'v1',createdAt:1,lote:'V1',productId:'x',ponto:'FL',data:'2026-11-05'},{recria:true})}""")
    igual(pg.evaluate("[__db.inspecoes.v1.excluido,S.inspecoes.some(x=>x.id==='v1')]"), [False, True], "restaurado de propósito")


@teste
def t_sync_troca_de_conta_e_limpar(pg):
    pg.evaluate(SB_FALSO)
    pg.evaluate("window.__falha=true"); pg.evaluate("persist('inspecoes'," + INSP % ("p1", "P1") + ")"); pg.wait_for_timeout(300)
    pg.evaluate("cloudState='ok'")  # a falha de rede marca o estado como sem conexão; aqui a conexão "volta" mas o envio ainda falha
    # "limpar dados do aparelho" com alteração pendente: recusa e avisa
    pg.evaluate("go('dados')"); pg.wait_for_timeout(400)
    pg.click("#wipe", timeout=3000); pg.wait_for_timeout(500)
    assert "não foram enviadas" in texto(pg, "#dlgQ"), texto(pg, "#dlgQ")
    pg.click('#dlgQ [data-q="ok"]'); pg.wait_for_timeout(300)
    igual(pg.evaluate("S.inspecoes.some(x=>x.id==='p1')"), True, "nada foi apagado")
    # sem conexão (estado "offline") a regra é a mesma: pendência impede limpar
    pg.evaluate("sessionStorage.removeItem('jsp-modo-local');cloudState='offline'"); pg.evaluate("go('dados')"); pg.wait_for_timeout(400)
    pg.click("#wipe", timeout=3000); pg.wait_for_timeout(500)
    assert "não foram enviadas" in texto(pg, "#dlgQ"), texto(pg, "#dlgQ")
    pg.click('#dlgQ [data-q="ok"]'); pg.wait_for_timeout(300)
    igual(pg.evaluate("S.inspecoes.some(x=>x.id==='p1')"), True, "nada foi apagado offline")
    pg.evaluate("sessionStorage.setItem('jsp-modo-local','1');cloudState='ok'")
    # outra conta entra no mesmo aparelho: a fila continua e o registro não é apagado pela carga completa
    r = pg.evaluate("""async()=>{window.__falha=false;S.meta.cloudUid='u-ana';
      sb.from=(t)=>({select:(c)=>{const q={order:()=>q,gt:()=>q,eq:()=>q,range:async()=>({data:Object.entries(__db[t]||{}).map(([id,r])=>({id,dados:r.dados,excluido:r.excluido,atualizado_em:'2026-01-01T00:00:00Z'})),error:null}),maybeSingle:async()=>({data:null,error:null})};
        if(c==='email,nome,papel,ativo')q.maybeSingle=async()=>({data:{email:'b@teste',nome:'B',papel:'admin',ativo:true},error:null});return q},
        upsert:r=>({select:async()=>{(__db[t]=__db[t]||{})[r.id]={excluido:r.excluido,dados:r.dados};return {data:[{dados:r.dados}],error:null}}})});
      sb.auth={mfa:{getAuthenticatorAssuranceLevel:async()=>({data:{currentLevel:'aal1',nextLevel:'aal1'}}),listFactors:async()=>({data:{totp:[]}})}};
      sb.rpc=async()=>({data:false});user={email:'b@teste',id:'u-bruno'};await checkColab();
      return [!!__db.inspecoes?.p1,S.inspecoes.some(x=>x.id==='p1')]}""")
    igual(r, [True, True], "registro pendente foi enviado e continua no aparelho")
    # a carga completa não apaga do aparelho o que o banco não tem (registro do modo local, por exemplo)
    r = pg.evaluate("""async()=>{await persist('inspecoes',"""+INSP % ("local1","L1")+""");__db.inspecoes={};const ok=await pullCloud(true);return [ok,S.inspecoes.some(x=>x.id==='local1')]}""")
    igual(r, [True, True], "pull completo não apaga registro que só existe no aparelho")


@teste
def t_sync_adota_o_que_o_banco_gravou(pg):
    pg.evaluate(SB_FALSO)
    # o banco (gatilho) devolve o lote com a aprovação que o Inspetor não pode apagar
    pg.evaluate("window.__devolve=d=>({...d,comutacao:{tipo:'atenuada'}})")
    pg.evaluate("persist('inspecoes'," + INSP % ("g1", "G1") + ")"); pg.wait_for_timeout(300)
    igual(pg.evaluate("S.inspecoes.find(x=>x.id==='g1').comutacao?.tipo"), "atenuada", "cópia local igual à do banco")
    # a versão sobe a cada edição, mesmo com o relógio do aparelho atrasado
    r = pg.evaluate("""async()=>{const x=S.inspecoes.find(i=>i.id==='g1');const base=Date.now()+5e6;x.updatedAt=base;window.__devolve=null;await persist('inspecoes',x);return S.inspecoes.find(i=>i.id==='g1').updatedAt>base}""")
    igual(r, True, "versão sempre maior que a anterior")


@teste
def t_operador_lote_reapresentado_rejeitado(pg):
    r = pg.evaluate("""()=>{const p=S.produtos[0],x={id:'rr',createdAt:1,data:'2026-11-05',productId:p.id,produto:'x',ponto:'FL',nqa:10,nivel:'II',regime:'N',result:'R',d:5,n:50,N:500,ac:3,re:4,defeitos:{},lote:'RR',reap:true,refId:'zz'};
      return opInstr(x).tit}""")
    assert "rejeitado" in r.lower(), r
    # árvore sem causa cadastrada para a origem não prende o lote
    r = pg.evaluate("""()=>{const v={id:'t',ponto:'MOLD',defeito:'__sem_causa__',presenca:{},respostas:{}};return treeFilled(v)}""")
    igual(r, True, "árvore sem causas cadastradas conta como preenchida")


@teste
def t_botao_100_chega_ao_gestor(pg):
    pg.evaluate("persist('inspecoes',{..." + INSP % ("c1", "C1") + ",result:'R',disp:{tipo:'segregar',em:'2026-11-05T10:00:00Z',por:'g'},c100:{status:'andamento',N:500,qtd:{},novos:[]}})")
    pg.evaluate("go('cem','c1')"); pg.wait_for_timeout(500)
    igual(pg.evaluate("location.hash"), "#opcem/c1", "Gestor chega à inspeção 100%")


@teste
def t_operador_lote_repetido_e_lote_de_uma_peca(pg):
    reg = """async()=>{const p=S.produtos[0];OP=null;go('operador');go('opnova');OP=opNovo();
      Object.assign(OP,{ponto:'FL',productId:p.id,maquina:'K1014',lote:'DUP-1',N:'500',step:3,nc:'0',defs:[],confirmado:true,ns:{}});return opRegistrar()}"""
    pg.evaluate(reg); pg.wait_for_timeout(300)
    n1 = pg.evaluate("S.inspecoes.filter(x=>x.lote==='DUP-1').length")
    pg.evaluate("setTimeout(()=>{(" + reg + ")()},0)"); pg.wait_for_timeout(500)
    assert "já foi inspecionado" in texto(pg, "#dlgQ"), texto(pg, "#dlgQ")
    pg.click('#dlgQ [data-q="c"]'); pg.wait_for_timeout(300)
    igual([n1, pg.evaluate("S.inspecoes.filter(x=>x.lote==='DUP-1').length")], [1, 1], "cancelar não registra de novo")
    # lote de 1 peça vira inspeção 100%
    r = pg.evaluate("()=>{const p=S.produtos[0];const o={ponto:'FL',productId:p.id,N:'1'};const P=opPlan(o);return [!!P.plan,P.plan&&P.plan.n]}")
    igual(r, [True, 1], "lote de 1 peça")


@teste
def t_sanear_recusa_ids_perigosos(pg):
    r = pg.evaluate("""()=>({
      ruim:sanear('inspecoes',{id:'a"onmouseover="x'}),
      ruimProd:sanear('inspecoes',{id:'ok1',productId:'<img>'}),
      bom:sanear('inspecoes',{id:'ok-1',productId:'1500130050',ponto:'FL',result:'<b>',qtd:1}).result,
      pecas:sanear('investigacoes',{id:'i1',pecas:'<x>'}).pecas})""")
    igual(r["ruim"], False, "id com aspas")
    igual(r["ruimProd"], False, "productId com <")
    igual(r["bom"], "", "result fora de A/R/AR")
    igual(r["pecas"], 0, "pecas numérico")


# banco falso só de leitura: devolve as linhas de __db, como o pull do sistema espera
SB_LE = """()=>{window.__db={};sb={from:t=>{const q={select:()=>q,order:()=>q,gt:()=>q,eq:()=>q,
    range:async()=>({data:Object.entries(__db[t]||{}).map(([id,r])=>({id,dados:r.dados,excluido:r.excluido,atualizado_em:'2026-12-07T10:00:00Z'})),error:null})};return q}};
  user={email:"a@teste",id:"u1"};cloudState="ok"}"""


@teste
def t_sync_mantem_o_regime_do_lote(pg):
    igual(pg.evaluate("['N','T','R','x',''].map(r=>sanear('inspecoes',{id:'a',regime:r}).regime)"), ["N", "T", "R", "", ""], "regimes válidos")
    # o jsonb do banco devolve as chaves em outra ordem: o lote é regravado no aparelho e não pode perder o regime
    pg.evaluate(SB_LE)
    r = pg.evaluate("""async()=>{const x={..."""+INSP % ("r1", "R1")+""",regime:'T',updatedAt:1000};await putLocal('inspecoes',x);
      __db.inspecoes={r1:{excluido:false,dados:Object.fromEntries(Object.entries(x).reverse())}};await pullCloud(false);return S.inspecoes.find(i=>i.id==='r1').regime}""")
    igual(r, "T", "regime depois de sincronizar")


@teste
def t_texto_do_banco_nao_vira_codigo(pg):
    # data, número da peça, quantidade por falha e chave do defeito vêm do banco ou de um backup: entram na tela como texto
    pg.evaluate("""async()=>{window.__x=0;const mau='<img src=q onerror="window.__x=1">',b={..."""+INSP % ("x1", "X1")+""",updatedAt:Date.now()};
      await mergeIn({inspecoes:[{...b,data:mau,result:'R',d:1,pecas:[{n:mau,def:['rebarba']}],defeitos:{[mau]:1,rebarba:mau},naoSeg:{rugosa:mau}}],
        investigacoes:[{id:'xo',createdAt:2,updatedAt:Date.now(),productId:b.productId,ponto:'FL',defeito:'rebarba',presenca:{},respostas:{},oc:{data:mau,qtd:1,lote:'X',turno:'1º'}}]})}""")
    for r in ["inspecoes", "inspecao/x1", "ocorrencias", "operador", "arvore/xo", "investigacoes", "painel", "disposicao/x1", "dados"]:
        pg.evaluate(f"location.hash='#{r}'"); pg.wait_for_timeout(350)
        igual(pg.evaluate("window.__x"), 0, "nada é executado em " + r)


@teste
def t_codigo_de_produto_valido(pg):
    for cod, aceito in [("64993/BZ", False), ("CAIXA 01", False), ("A&B", False), ("64993-BZ100.v_2", True)]:
        pg.evaluate("go('cadastros')"); pg.evaluate("go('produto','novo')"); pg.wait_for_timeout(300)
        pg.fill("#pd_id", cod); pg.fill("#pd_nome", "Peça teste"); pg.click("#pdS"); pg.wait_for_timeout(300)
        igual(pg.evaluate("c=>S.produtos.some(p=>p.id===c)", cod), aceito, "código " + cod)
        if not aceito:
            assert "Código JSP" in texto(pg, "#toast"), texto(pg, "#toast")


@teste
def t_mostra_carregando_ao_abrir(pg):
    # com o banco lento, a tela não pode ficar em branco enquanto conecta
    assert "Carregando" in (pathlib.Path(__file__).resolve().parents[2] / "index.html").read_text(encoding="utf-8").split('id="page"')[1][:200]


@teste
def t_arvore_de_falha_removida_do_cadastro_abre(pg):
    pg.evaluate("putLocal('investigacoes',{id:'fr',createdAt:1,productId:S.produtos[0].id,ponto:'FL',defeito:'falha_apagada',presenca:{},respostas:{},oc:{data:'2026-11-05',qtd:1,lote:'F',turno:'1º',em:1}})")
    pg.evaluate("go('arvore','fr')"); pg.wait_for_timeout(400)
    assert "Falha removida do cadastro" in texto(pg, "body") and pg.query_selector("#delV"), texto(pg)


@teste
def t_separar_causa_nao_duplica_o_desvio(pg):
    r = pg.evaluate("""async()=>{const c=CAUSES.find(c=>c.defs.length>1),df=c.defs[0];
      await putLocal('investigacoes',{id:'sp',createdAt:1,productId:S.produtos[0].id,ponto:'FL',defeito:df,presenca:{},respostas:{[c.id]:{a:'S'}}});
      const nid=await splitCause(c,df,{...c,nome:c.nome+' (só desta falha)'},'teste');const v=S.investigacoes.find(i=>i.id==='sp');
      return [probable(v).length,Object.keys(v.respostas).length,!!v.respostas[nid]]}""")
    igual(r, [1, 1, True], "um desvio só, na causa nova")


@teste
def t_sair_descarta_a_inspecao_nao_terminada(pg):
    pg.evaluate("()=>{OP=opNovo();Object.assign(OP,{lote:'A-1',productId:S.produtos[0].id});opSave()}"); pg.wait_for_timeout(200)
    pg.evaluate("()=>{signOut()}"); pg.wait_for_timeout(300)
    assert "inspeção em andamento" in texto(pg, "#dlgQ"), texto(pg, "#dlgQ")
    pg.click('#dlgQ [data-q="ok"]'); pg.wait_for_timeout(1500)
    igual(pg.evaluate("S.meta.opRascunho||null"), None, "o próximo usuário não herda o rascunho")


@teste
def t_plano_que_muda_no_meio_pede_nova_conferencia(pg):
    pg.evaluate("()=>{go('operador');OP=opNovo();Object.assign(OP,{ponto:'MOLD',productId:S.produtos[0].id,maquina:'K1014',lote:'PL-1',N:'500',step:2});go('opnova')}"); pg.wait_for_timeout(300)
    pg.check("#opConf"); pg.wait_for_timeout(300)
    pg.click("#opNext"); pg.wait_for_timeout(300)  # passo 3
    # a Qualidade aperta o NQA antes de o operador registrar
    pg.evaluate("()=>{const p=S.produtos[0];p.preset={...p.preset,FL:{...(p.preset?.FL||{}),nqa:5,proposta:false}}}")
    pg.click("#opNext"); pg.wait_for_timeout(500)
    igual(pg.evaluate("[S.inspecoes.some(x=>x.lote==='PL-1'),OP.step,OP.confirmado]"), [False, 2, False], "não grava; volta à conferência")
    assert "plano mudou" in texto(pg, "#toast"), texto(pg, "#toast")


@teste
def t_aviso_do_operador_nao_some_com_14_dias(pg):
    pg.evaluate("""async()=>{const velho=Date.now()-40*864e5,b={..."""+INSP % ("av1", "AV1") + """,createdAt:velho,result:'R',d:5};
      await putLocal('inspecoes',{...b,disp:{tipo:'segregar',em:new Date(velho).toISOString()},c100:{status:'andamento',N:500,qtd:{},novos:[]}});
      await putLocal('inspecoes',{...b,id:'av2',lote:'AV2',disp:{tipo:'rejeitar',em:new Date().toISOString()}});
      await putLocal('inspecoes',{...b,id:'av3',lote:'AV3',disp:{tipo:'rejeitar',em:new Date(velho).toISOString()}});go('operador')}""")
    pg.wait_for_timeout(400)
    t = texto(pg).split("Inspeções recentes")[0]
    igual(["AV1" in t, "AV2" in t, "AV3" in t], [True, True, False], "pendente e decisão recente aparecem; decisão antiga não")


@teste
def t_relogio_atrasado_nao_regride_a_versao(pg):
    futuro = pg.evaluate("Date.now()+5e6")
    r = pg.evaluate("""f=>{const x={..."""+INSP % ("rk", "RK") + """,updatedAt:f,demo:true,c100:{status:'andamento',N:500,qtd:{},novos:[]}};S.inspecoes.push(x);c100Save(x);return x.updatedAt>f}""", futuro)
    igual(r, True, "inspeção 100%")
    pg.evaluate("""f=>putLocal('investigacoes',{id:'rka',createdAt:1,updatedAt:f,productId:S.produtos[0].id,ponto:'FL',defeito:'rebarba',presenca:{},respostas:{},oc:{data:'2026-11-05',qtd:1,lote:'R',turno:'1º',em:1}})""", futuro)
    pg.evaluate("go('oparvore','rka')"); pg.wait_for_timeout(400)
    pg.click("[data-oppres] >> nth=0"); pg.wait_for_timeout(400)
    igual(pg.evaluate("f=>S.investigacoes.find(v=>v.id==='rka').updatedAt>f", futuro), True, "respostas da árvore")


@teste
def t_atualizacao_automatica_nao_apaga_o_qr(pg):
    pg.evaluate("go('dados')"); pg.wait_for_timeout(400)
    pg.evaluate("""()=>{document.querySelector('#page').insertAdjacentHTML('beforeend','<input id="mfaCode">');cloudState='ok';
      window.pullCloud=async()=>{pullCloud.mudou=true};document.dispatchEvent(new Event('visibilitychange'))}""")
    pg.wait_for_timeout(500)
    assert pg.query_selector("#mfaCode"), "a tela foi redesenhada com o QR aberto"


@teste
def t_base_refeita_sem_internet_nao_se_perde(pg):
    pg.evaluate(SB_LE)
    r = pg.evaluate("""async()=>{await putLocal('pesagens',{id:'base_seco',kind:'base',updatedAt:2000});await enqueue('pesagens','base_seco',false,null,true);
      __db.pesagens={base_seco:{excluido:true,dados:{}}};await pullCloud(false);return [S.pesagens.some(x=>x.id==='base_seco'),S.meta.fila.some(q=>q.id==='base_seco')]}""")
    igual(r, [True, True], "continua no aparelho e na fila para envio")


@teste
def t_painel_e_operador_veem_o_mesmo_regime(pg):
    # com banco na nuvem, lotes DEMO não mudam o regime em lugar nenhum; no modo local, mudam nos dois
    js = """async nuvem=>{if(nuvem)sessionStorage.removeItem('jsp-modo-local');else sessionStorage.setItem('jsp-modo-local','1');
      const p=S.produtos[0],nq=presetOf(p,'MOLD').nqa;S.inspecoes=[1,2].map(i=>({id:'d'+i,lote:'D'+i,n:50,ac:1,re:2,createdAt:i,data:'2026-11-05',productId:p.id,ponto:'MOLD',nqa:nq,regime:'N',result:'R',d:9,demo:true,defeitos:{}}));
      return [regimeState(p.id,'MOLD',nq)?.reg||'N',opPlan({ponto:'MOLD',productId:p.id,N:'500'}).reg]}"""
    igual(pg.evaluate(js, True), ["N", "N"], "nuvem")
    igual(pg.evaluate(js, False), ["T", "T"], "modo local")
    # um lote real na série tira os DEMO da contagem, também no modo local
    r = pg.evaluate("()=>{const x=S.inspecoes[0],y={...x,id:'real',lote:'R1',createdAt:9,demo:false,result:'A',d:0};S.inspecoes.push(y);return [regimeState(y.productId,'MOLD',y.nqa).reg,opPlan({ponto:'MOLD',productId:y.productId,N:'500'}).reg]}")
    igual(r, ["N", "N"], "demo não se mistura com lote real")


@teste
def t_operador_volta_as_perguntas_de_lote_aprovado(pg):
    pg.evaluate("""async()=>{const b={...""" + INSP % ("ap1", "AP1") + """,createdAt:Date.now()-40*864e5,d:1,result:'A',defeitos:{rebarba:1}};
      await putLocal('inspecoes',b);await putLocal('investigacoes',{id:'ap1t',inspecaoId:'ap1',createdAt:1,productId:b.productId,ponto:'FL',defeito:'rebarba',presenca:{},respostas:{}});go('operador')}""")
    pg.wait_for_timeout(400)
    assert "AP1" in texto(pg).split("Inspeções recentes")[0], texto(pg)
    pg.click('[data-oparv="ap1"]'); pg.wait_for_timeout(400)
    igual(pg.evaluate("location.hash"), "#oparvore/ap1t", "abre as perguntas")
    pg.evaluate("go('oplote','ap1')"); pg.wait_for_timeout(400)
    assert pg.query_selector('[data-oparv="ap1"]') and "Faltam perguntas" in texto(pg), texto(pg)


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
                print("FALHA", t.__name__, "·", (str(e).splitlines() or [type(e).__name__])[0][:400])
            finally:
                pg.context.close()
        nav.close()
    print(f"{len(lista) - falhas}/{len(lista)} testes passaram")
    sys.exit(1 if falhas else 0)
