"""Abre o index.html local no Chromium, em modo local (sem banco na nuvem)."""
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parents[2]
URL = (RAIZ / "index.html").as_uri()


def abrir(navegador, largura=1280, altura=900):
    ctx = navegador.new_context(viewport={"width": largura, "height": altura})
    pg = ctx.new_page()
    pg.erros = []
    pg.on("pageerror", lambda e: pg.erros.append(str(e)))
    pg.on("console", lambda m: pg.erros.append(m.text) if m.type == "error" and "net::ERR" not in m.text and "Failed to load resource" not in m.text else None)
    pg.goto(URL)
    pg.wait_for_timeout(700)
    pg.click("summary")
    pg.click("#lgLocal")
    pg.wait_for_timeout(500)
    return pg


# Grade usada para conferir que os planos da NBR 5426 não mudaram
JS_PLANOS = """()=>{const Ns=[1,2,8,9,15,16,25,26,50,51,90,91,150,151,280,281,500,501,1200,1201,3200,3201,10000,10001,35000,35001,150000,150001,500000,500001],out=[];
 for(const N of Ns)for(const l of LEVELS)for(let j=0;j<16;j++)for(const r of ["N","T","R"]){const p=samplingPlan(N,l,j,r);out.push([N,l,j,r,p?[p.letter0,p.letter,p.n,p.ac,p.re,!!p.full,!!p.arrow]:null])}return out}"""

# Pesagens fixas (geradas por semente) em vários cenários; devolve a saída de cepDados de cada um
JS_CEP = """()=>{const guardadas=S.pesagens,res={};
 const gera=(K,seed,o={})=>{let t=seed>>>0;const rnd=()=>{t+=0x6D2B79F5;let x=t;x=Math.imul(x^x>>>15,x|1);x^=x+Math.imul(x^x>>>7,x|61);return((x^x>>>14)>>>0)/4294967296};
  const L=[];for(let i=0;i<K;i++){const em=new Date(Date.UTC(2026,9,1,8)+i*36e5).toISOString();let m=1.208,s=.016;
   if(o.salto&&i===K-3)m+=.09;if(o.larga&&i===K-5)s*=4;if(o.desvio&&i>=K-10)m+=.012;if(o.sobe&&i>=K-8)m+=(i-(K-8))*.004;
   L.push({id:"t"+seed+"_"+i,createdAt:i,kind:"sg",tipo:"seco",productId:PESO_PROD,n:5,em,lote:"1",turno:"1º",por:"teste",valores:Array.from({length:5},()=>+(m+(rnd()-.5)*2*s).toFixed(3)),incompleto:false,demo:false,foraBase:o.fora===i})}
  if(o.incompleto)L[4].valores=L[4].valores.slice(0,3);return L};
 const casos={poucos:gera(6,1),provisorio:gera(14,2,{salto:true}),estabelecido:gera(30,3,{salto:true,larga:true}),sequencias:gera(45,4,{desvio:true,sobe:true}),
  fora_da_base:gera(30,5,{fora:3,desvio:true}),incompleto:gera(26,6,{incompleto:true,larga:true})};
 casos.base_nova=gera(40,7,{salto:true,desvio:true});casos.base_nova.push({id:"base_seco",kind:"base",tipo:"seco",productId:PESO_PROD,inicioEm:casos.base_nova[12].em,inicioSeq:13});
 for(const [nome,L] of Object.entries(casos)){S.pesagens=L;const D=cepDados("seco");
  res[nome]=JSON.parse(JSON.stringify(D,(k,v)=>k==="pid"?undefined:v instanceof Set?[...v]:v))}
 S.pesagens=guardadas;return res}"""
