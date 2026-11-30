# Teoria e Simulações: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (execução na própria sessão). Passos com `- [ ]`.

**Goal:** trocar a tela "Planos NBR 5426" pela área "Teoria e Simulações" (NBR 5426, PPM e X̄-R) e corrigir antes o aceite do operador na inspeção atenuada.

**Architecture:** tudo no `index.html`. Uma página `teoria` com id `nbr|ppm|xr`; a seção de cada módulo fica em memória. Os cálculos continuam nas funções atuais; o motor X̄-R é separado em `cepCalc`.

**Tech Stack:** HTML, CSS e JavaScript sem biblioteca nova; testes em Python com Playwright (Chromium já instalado).

**Spec:** `docs/superpowers/specs/2026-11-30-teoria-e-simulacoes-design.md` (os textos, validações e critérios de cada módulo estão lá e valem como requisito).

## Global Constraints

- Sem CDN nem biblioteca.
- Não alterar `samplingPlan`, `cell`, tabelas, `regimeState`, `ppmDe`, `sigmaDe`, `CEP_K`, `CEP_REGRAS`. Do registro de inspeção, muda só o aceite da atenuada (Tarefa 2).
- Lotes já gravados não são alterados.
- Textos em português, escrita natural. Árvores de falha só com os termos já usados.
- Área só para Gestor e Administrador.
- Nada simulado é gravado.
- Larguras 375, 768 e 1280 px sem rolagem horizontal da página.
- Commits com `git -c user.name="Rafael Teixeira" -c user.email="rafaelbt04@users.noreply.github.com"`.

## Review Focus

1. Lote de 2 peças ou amostra igual ao lote no simulador, com d: a régua e o veredito continuam corretos. (Tarefa 4)
2. Campo d preenchido e depois o plano muda para n menor que d: sem veredito, com explicação. (Tarefa 4)
3. Colar no X̄-R com linhas em branco, vírgula decimal, ponto e vírgula e linha com valores a mais: só as válidas entram e as outras ficam marcadas. (Tarefa 6)
4. Trocar n depois de digitar linhas: os valores não somem calados; linhas que deixam de ter n valores ficam marcadas. (Tarefa 6)
5. PPM com números enormes ("1e9", 20 dígitos) ou com separador de milhar ("1.200"): "1.200" vale 1200; notação científica e decimal são recusados; acima de 1.000.000.000.000 é recusado. (Tarefa 5)

## Arquivos

- `index.html`: tudo da área, a correção e o motor.
- `ferramentas/testes/comum.py`: abre o `index.html` local em modo local no Chromium e devolve a página; `ferramentas/testes/referencia.py`: grava `ferramentas/testes/referencia.json`; `ferramentas/testes/test_teoria.py`: todos os testes (funções `t_*`, executadas por um laço simples; saída "OK n/n", código 1 se falhar).
- `manual/gerar_capturas.py`, `manual/img/*`, `README.md`, `CLAUDE.md`, `piloto/`.

Comando de teste (todas as tarefas): `python ferramentas/testes/test_teoria.py`

---

### Tarefa 1: Referência do comportamento atual

**Produces:** `referencia.json` com `planos` (resultado de `samplingPlan` para N em 1, 2, 8, 9, 15, 16, 25, 26, 50, 51, 90, 91, 150, 151, 280, 281, 500, 501, 1200, 1201, 3200, 3201, 10000, 10001, 35000, 35001, 150000, 150001, 500000, 500001 × 7 níveis × NQA 0–15 × N/T/R), `cep` (saída serializada de `cepDados`, com `Set` virando lista, para pesagens fixas geradas por semente: 6, 14, 30 subgrupos, base redefinida, um `foraBase`, um incompleto, e sinais forçados) e `nbr` (texto visível das quatro abas atuais com `sim` padrão).

- [ ] Escrever `comum.py` e `referencia.py`; rodar sobre o código atual; commit.

### Tarefa 2: Aceite do operador na atenuada

**Produces:** `resultadoAmostra(d:number, plan:{ac,re}) -> "A"|"R"|"AR"` junto de `samplingPlan`.

**Consumers:** `opRegistrar`, passo 3 e quadro do plano em `pgOpNova`, cor de "Não conformes" no passo 2, texto "Lote aprovado" em `opInstr`, `pgNova` e `loadDemo` (os dois passam a usar a função, sem mudar o resultado).

- [ ] Teste `t_resultado_amostra`: com `{ac:1,re:3}`: d=0,1 → "A"; 2 → "AR"; 3,4 → "R"; com `{ac:1,re:2}`: 2 → "R".
- [ ] Teste `t_operador_atenuada`: com uma série em atenuada (stub de `regimeState` devolvendo `{reg:"R"}`) e N com Re > Ac+1, percorrer a Tela do operador com d = Ac+1: o passo 3 mostra "Lote aprovado", o registro fica `result==="AR"`, `lotStage(rec).label==="Aceito"`; com d = Re, "R". No regime normal, o resultado é igual ao de antes.
- [ ] Rodar: falha. Implementar. Textos: quadro do plano, quando `re>ac+1`: "Entre {ac+1} e {re-1}: lote aprovado, e a inspeção volta ao regime normal."; passo 3 em "AR": explica o mesmo; `opInstr` em "AR": "{d} peça(s) não conforme(s): lote aprovado na inspeção atenuada. A série volta ao regime normal. Separe só essas peças na gaiola vermelha e libere o lote."
- [ ] Rodar: passa. Commit só desta correção.

### Tarefa 3: Motor X̄-R

**Produces:** `cepCalc(comp, K, op) -> {elig, fase, L, sinais, instavel, recentes}`; `comp` = lista de `{r:{id,em,foraBase}, seq, xb, R}` (recebe `sx`/`sr`); `op = {inicioEm?:string, limites?:L}` (com `limites`, não calcula e avalia os sinais com eles).

- [ ] Teste `t_cep_igual`: `cepDados` sobre os mesmos dados = `referencia.json.cep`. Teste `t_cep_manual`: para 20 subgrupos fixos, `L` igual a conta independente em Python (tolerância 1e-9).
- [ ] Rodar: `t_cep_manual` falha (`cepCalc` não existe). Mover o trecho de `cepDados`; rodar: passa; commit.

### Tarefa 4: Navegação, página inicial e módulo NBR 5426

**Produces:** `pgTeoria()`; estado `tsec={nbr:"conceito",ppm:"conceito",xr:"conceito"}`, `tabre={t1,tab,com}`; ajudantes `tSecoes(mod, lista)`, `fx(html, falado)` (fórmula), `frac(num, den)`, `vars(lista)`; `abrirComutacao()`.

- [ ] Testes: `t_menu_e_rotas` (item "Teoria e Simulações"; 3 cards; `#planos` → `#teoria/nbr`; `#teoria/xyz` mostra cards; `#verRegras` abre Fórmulas com comutação aberta; voltar do navegador); `t_planos_iguais` (grade = referência); `t_nbr_conteudo` (cada linha de texto de `referencia.json.nbr` continua presente na seção correspondente, exceto o passo 5, que muda; simulador reage a N, nível, NQA e regime); `t_nbr_veredito` (N=500, II, NQA índice 10, N: H, 50, 1, 2; d=1 aceita, d=2 rejeita; d=51, -1, 1.5 sem veredito; d preenchido e N alterado para 2; amostra = lote; atenuada com Ac<d<Re); `t_nbr_exemplo` (valores da tabela iguais a `samplingPlan`).
- [ ] Rodar: falha. Implementar conforme a especificação; `pgPlanos` deixa de existir (o conteúdo vira funções `nbrSim()`, `nbrT1()`, `nbrTabelas()`, `nbrComutacao()`).
- [ ] Rodar: passa; commit.

### Tarefa 5: Módulo PPM

**Produces:** `ppmEntrada(totalStr, ncStr) -> {ok:true,t,nc,ppm,pct,umEm} | {ok:false,campo:"t"|"nc",msg}`; `ppmTxt(v)`.

- [ ] Testes: `t_ppm_calculo` (1200/16 → ppm 13333.33…, `ppmTxt` "13.333"; 1000000/1 → "1"; 2000000/1 → "0,5"; 10/10 → "1.000.000"; nc=0 → 0 e `umEm` null); `t_ppm_entradas` (vazio, "-1", "1,5", "abc", "1e9", total "0", nc>total, acima de 1e12 recusados; "1.200" = 1200); `t_ppm_tela` (atualiza ao digitar; mensagem de zero; aviso fixo; sem sigma na calculadora; nada gravado: contagem de `S.*` igual).
- [ ] Rodar: falha. Implementar; passa; commit.

### Tarefa 6: Módulo X̄-R

**Produces:** `XR_EXEMPLO` (20 subgrupos n=5); `XR_SINAIS` = `{1,2,3,5,6}` → `{L, valores}` (série de médias com limites fixos); `xrLer(texto, n) -> [{valores:number[], ok:boolean, erro:string}]`; `xrCalc(linhas, n)` que monta `comp` e chama `cepCalc`.

- [ ] Testes: `t_xr_constantes` (tabela na tela = `CEP_K` n 2–10 e = valores AIAG digitados no teste); `t_xr_exemplo` (limites da tela = conta independente); `t_xr_sinais` (cada série de `XR_SINAIS` dispara só a sua regra; regra 2 com 8 pontos não dispara; ponto na linha central interrompe); `t_xr_colar` (linhas em branco ignoradas; "1,2 1,3;1,4\t1,5 1,6" válido; 6 valores e negativo inválidos); `t_xr_simulacao` (9 linhas sem limites; 10 provisórios; 25 estabelecidos com os 20 primeiros; R̄=0 sem sinais; troca de n mantém e marca linhas; máximo 100; nada gravado).
- [ ] Rodar: falha. Implementar, incluindo a nova linha "Regras" da Pesagem com link `#teoria/xr` (abre Sinais) e os comentários do código. `cepSvg` é reutilizado sem especificação.
- [ ] Rodar: passa; commit.

### Tarefa 7: Manual, capturas e documentos

- [ ] Atualizar o tópico `planos`, criar `teoria_ppm` e `teoria_xr`, trocar as citações antigas e a de "regras da ISO 8258"; no tópico do operador, citar o terceiro caso se o texto falar em aprovação.
- [ ] `python manual/gerar_capturas.py planos teoria_ppm teoria_xr`; conferir as imagens. Teste `t_manual` (os três tópicos abrem e as imagens carregam; nenhum "Planos NBR 5426" no `index.html`).
- [ ] `README.md` e `CLAUDE.md` (área nova, referência dos sinais, pasta de entregas no OneDrive); commit.

### Tarefa 8: Verificação final

- [ ] `t_telas` (todas as rotas principais sem erro de console; Inspetor em `#teoria` cai no operador; 375/768/1280 sem rolagem horizontal em todas as seções dos 3 módulos).
- [ ] Olhar capturas das telas novas nas três larguras e ajustar o visual.
- [ ] Revisão independente do diff completo (`sonnet-mediano`; `opus-especialista` só para o trecho de aceite, se sobrar dúvida).

### Tarefa 9: Publicação

- [ ] Só com todos os testes passando: juntar na `main`, gerar o piloto, enviar, conferir o site publicado, copiar para `01_Sistema` e `08_Codigo_fonte` no OneDrive.
