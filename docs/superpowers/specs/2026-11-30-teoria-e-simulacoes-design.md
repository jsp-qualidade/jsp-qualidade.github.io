# Desenho: área "Teoria e Simulações"

Data: 30/11/2026. Situação: aguardando aprovação.

## Intenção

A tela "Planos NBR 5426" passa a ser uma área de consulta, aprendizado e simulação dos três métodos usados no sistema: amostragem pela NBR 5426, PPM e gráficos de controle X̄-R. Quem não conhece Engenharia da Qualidade deve conseguir entender de onde vem cada número. A área também será apresentada à JSP.

## Objetivos, o que fica de fora e o que não pode acontecer

**Objetivos**
- Página inicial com três cards e uma tela por módulo.
- Em cada módulo: conceito, fórmulas e variáveis, exemplo, interpretação, representação visual e simulação.
- Teoria, exemplos e simulações coerentes com o que o sistema calcula, usando as mesmas funções.

**Fica de fora**
- Acesso do Inspetor. A área é só de Gestor e Administrador, como a tela atual.
- Cálculos novos que o sistema não usa: curva característica de operação, capacidade (Cp, Cpk), DPMO, outras cartas.
- Mudança em regras de inspeção, aprovação, rejeição, PPM, nível sigma ou carta X̄-R.
- Biblioteca nova (de fórmulas ou de gráficos).
- Atualização dos slides da apresentação.

**Seria um fracasso, mesmo funcionando**
- O simulador da NBR 5426 perder alguma aba, campo ou comportamento.
- Um valor simulado ser gravado ou aparecer como resultado real.
- A teoria dizer uma coisa e o sistema calcular outra.
- Virar um texto longo, difícil de consultar numa apresentação.

## Como o sistema está hoje (o que foi conferido no `index.html`)

- `pgPlanos()` desenha quatro abas (`ptab`): simulador, Tabela 1, Tabelas 2 a 4 e regras de comutação. O estado do simulador fica em `sim` (`N`, `nivel`, `nqa`, `reg`). `regimeDiagram()` desenha o diagrama de comutação.
- O plano vem de `samplingPlan(N, nivel, indiceNQA, regime)`, com `codeLetter`, `cell` e as constantes `T1`, `N_NS`, `N_AT`, `P_*`, `T17`. Só são oferecidos NQA de 0,010 a 10 (`NQA_P`).
- O simulador atual não recebe a quantidade de peças não conformes (d) e não dá veredito.
- PPM: `ppmDe(nc, total) = total > 0 ? nc / total × 1.000.000 : null`. É usado só nas inspeções 100%. `sigmaDe(ppm) = normInv(1 − ppm/10⁶) + 1,5`, com mínimo 0; com PPM = 0 mostra "> 6".
- X̄-R: `cepDados(tipo)` lê as pesagens salvas e calcula limites e sinais; `cepSvg()` desenha a carta em SVG; as constantes estão em `CEP_K` (n de 2 a 10); a Pesagem usa n = 5.
- Há um botão no Painel (`#verRegras`) que abre a aba de comutação.
- O manual tem o tópico `planos`, com captura `manual/img/planos.webp`, e cita "Planos NBR 5426" em outros pontos.

## Formas de construir consideradas

| Forma | A favor | Contra |
|---|---|---|
| **A. Página inicial com cards e uma tela por módulo, no `index.html` (escolhida)** | Telas curtas, cada módulo com endereço próprio, é a organização pedida | Um clique a mais até o simulador |
| B. Uma página com três abas e seções que abrem e fecham | Menos telas | Rolagem longa e abas dentro de abas |
| C. Arquivo separado para a teoria | Não mexe no `index.html` | Duplica cálculos e fica fora do controle de acesso |

O Rafael escolheu a A porque ela segue a organização pedida e facilita a consulta e a apresentação.

## Navegação

- Menu lateral, grupo "Referência": o item `planos` vira `teoria`, com o nome **Teoria e Simulações**.
- Endereços: `#teoria` (cards), `#teoria/nbr`, `#teoria/ppm`, `#teoria/xr`. O roteador já aceita esse formato (`página/id`). Um id desconhecido mostra os cards.
- O endereço antigo `#planos` leva para `#teoria/nbr`.
- O botão do Painel continua abrindo as regras de comutação: vai para `#teoria/nbr`, na seção "Fórmulas e tabelas", com o bloco de comutação aberto.
- Em cada módulo há um link para voltar aos cards e uma barra de seções. A seção escolhida fica em memória, e a primeira visita abre em "Conceito".
- O Inspetor continua sendo levado para a Tela do operador.

| Módulo | Seções |
|---|---|
| NBR 5426 | Conceito · Fórmulas e tabelas · Exemplo · Simulação |
| PPM | Conceito · Fórmulas · Exemplo · Calculadora |
| X-R | Conceito · Fórmulas · Exemplo · Sinais · Simulação |

## Página inicial

Três cards, cada um com o nome do método, a pergunta que ele responde e um desenho pequeno do assunto:
- NBR 5426: "Quantas peças inspecionar e quando rejeitar o lote?"
- PPM: "Quantas não conformes isso representa em um milhão?"
- X-R: "O processo está estável?"

Uma linha abaixo mostra onde cada método aparece no sistema (inspeção do lote, inspeção 100% e Painel, Pesagem).

## Módulo NBR 5426

**Conceito.** Para que serve a amostragem. Cards curtos para: tamanho do lote, nível de inspeção (o sistema usa o II na inspeção real), NQA, código da amostra, tamanho da amostra, Ac e Re. Um quadro compara os regimes normal, severa e atenuada: quando entra, quando sai, efeito. Deixar claro que o NQA não é uma permissão para entregar peças não conformes.

**Fórmulas e tabelas.** A NBR 5426 não calcula n, Ac e Re por fórmula: eles são lidos em tabelas. A seção diz isso e mostra:
- a regra de decisão: d ≤ Ac aceita; d ≥ Re rejeita; na atenuada, Ac < d < Re aceita o lote e volta ao regime normal;
- a explicação de cada símbolo (N, n, d, Ac, Re, NQA);
- três blocos que abrem e fecham, com o conteúdo atual sem mudança: Tabela 1 (com o destaque do N e nível do simulador), Tabelas 2 a 4 (com o seletor de regime, que continua ligado ao simulador) e regras de comutação (diagrama, quadro do sistema de comutação e Tabela 17).

**Exemplo.** Caso base: N = 500, nível II, NQA 1,0, normal. Depois, uma tabela muda um parâmetro por vez (lote, nível, NQA, regime) e mostra letra, n, Ac, Re e o resultado para o mesmo d. Todos os valores são calculados na hora por `samplingPlan`, nunca digitados no texto.

**Simulação.** O simulador atual inteiro, com os mesmos campos, o mesmo quadro de resultado, as mesmas observações (seta, amostra igual ao lote) e a lista "Como o sistema chega ao plano". **Decisão de construção:** o passo 5 dessa lista hoje só fala em aceitar e rejeitar; ele ganha o terceiro caso da atenuada, para não contradizer o veredito ao lado. É só texto. Acrescentar:
- uma trilha visual: N → letra → n → Ac e Re;
- o campo opcional "Peças não conformes encontradas (d)", inteiro de 0 a n. Com ele, aparece uma régua de 0 a n com as faixas de aceitação e rejeição e o veredito em texto (aceitar, rejeitar ou, na atenuada, aceitar e voltar ao normal);
- a frase que explica o veredito com os números usados.

O veredito fica numa função própria de leitura, usada pelo simulador e pelo exemplo. Os fluxos de registro de inspeção não são tocados. Se d ficar fora de 0 a n ou não for inteiro, aparece a explicação e não há veredito.

## Módulo PPM

**Conceito.** O que é PPM, para que serve, como interpretar, por que acompanhar. No sistema, o PPM conta **peças** não conformes das inspeções 100% (uma peça com dois defeitos conta uma vez). Não é DPMO.

**Fórmulas.** `PPM = (NC ÷ T) × 1.000.000`, com NC = peças não conformes e T = peças inspecionadas ou produzidas. Também `percentual = NC ÷ T × 100`, e a relação 1% = 10.000 PPM. Um bloco separado explica o nível sigma que o Painel mostra: fórmula do sistema, deslocamento de 1,5σ (convenção Seis Sigma, não é lei estatística) e o aviso de que, com zero não conformes, o "> 6" aparece com qualquer tamanho de amostra e não prova que o processo é 6 sigma.

**Exemplo.** 16 não conformes em 1.200 peças = 13.333 PPM = 1,33% (o mesmo caso do manual), calculado por `ppmDe`.

**Calculadora.** Dois campos inteiros: total de peças e peças defeituosas. Atualiza ao digitar, sem botão.
- Validações: campo vazio pede o valor; recusa negativo, decimal e texto; total mínimo 1; defeituosas não podem passar do total. Com entrada inválida não há resultado.
- Resultado: PPM, percentual e "1 a cada X peças". O cálculo usa `ppmDe`. Abaixo de 10 PPM, mostra casas decimais para não virar 0 (a formatação do resto do sistema não muda).
- Visual: barra da proporção com um trecho ampliado, e uma escala logarítmica de 1 a 1.000.000 PPM com o ponto marcado. Sem faixas "bom" ou "ruim", porque não há meta definida pela JSP.
- Com zero defeituosas: "nenhuma não conforme observada nesta contagem; isso não garante processo sem defeito".
- Aviso fixo: o resultado é a proporção observada no total informado e não é, por si só, previsão do desempenho futuro do processo.
- A calculadora não mostra nível sigma e não grava nada.

## Módulo X̄-R

**Conceito.** Variação natural, causas comuns e especiais, o que mostra a carta X̄ e a carta R, por que analisar as duas juntas (olhar a R primeiro, porque os limites de X̄ dependem de R̄), como saber se o processo está sob controle, e limite de controle × especificação.

Separar o conceito estatístico do rótulo do sistema: a tela de Pesagem mostra "Sob controle" quando não há sinal nos **10 últimos** subgrupos. Isso é um critério de acompanhamento do sistema; avaliar a estabilidade de uma base exige olhar todos os pontos.

**Fórmulas.** X̄ᵢ = Σx ÷ n; Rᵢ = máx − mín; X̿ = ΣX̄ᵢ ÷ k; R̄ = ΣRᵢ ÷ k; LSC/LIC de X̄ = X̿ ± A₂·R̄; LSC de R = D₄·R̄; LC de R = R̄; LIC de R = D₃·R̄; σ̂ = R̄ ÷ d₂; largura de cada zona = (LSC − LC) ÷ 3. Explicar cada variável, inclusive k e d₂.

Tabela de constantes para n de 2 a 10, lida de `CEP_K`, com a linha n = 5 em destaque. Fonte a citar: tabela de constantes AIAG/ASTM (reproduzida em material do MIT, curso 2.810) e Montgomery. Nota: o manual online do NIST mostra D₄ = 2,575 (n = 3) e 2,115 (n = 5); o sistema usa 2,574 e 2,114. A diferença é só de arredondamento. Conferido em 30/11/2026.

Fases dos limites usadas no sistema: menos de 10 subgrupos completos, sem limites; de 10 a 19, provisórios com todos; 20 ou mais, os 20 primeiros da base, depois fixos. O 10 é escolha do sistema; a recomendação usual é de 20 a 25 subgrupos. O sistema não retira sozinho pontos fora de controle da base: o Gestor pode retirar, e o texto recomenda fazer isso só com causa identificada.

**Sinais.** Referência adotada: numeração dos testes de L. S. Nelson, "The Shewhart Control Chart: Tests for Special Causes", *Journal of Quality Technology*, 1984. O código e o material da disciplina citam a ISO 8258. A ISO 8258:1991 foi substituída pela ISO 7870-2:2013, e esta pela edição de 2023. O texto das regras na edição de 2023 não foi conferido, e a tela deve dizer isso de forma simples.

| Nº | Regra aplicada pelo sistema | Carta X̄ | Carta R |
|---|---|---|---|
| 1 | Um ponto fora do LSC ou do LIC (na R, o LIC só conta quando é maior que 0) | sim | sim |
| 2 | 9 pontos seguidos do mesmo lado da linha central | sim | sim |
| 3 | 6 pontos seguidos só subindo ou só descendo | sim | sim |
| 5 | 2 de 3 pontos seguidos além de 2σ, do mesmo lado | sim | não |
| 6 | 4 de 5 pontos seguidos além de 1σ, do mesmo lado | sim | não |

Critérios numéricos a escrever: comparações estritas (um ponto exatamente na linha central interrompe a sequência); o sinal é marcado no último ponto da janela; nas regras 5 e 6, o ponto atual precisa ser um dos que estão além do limite da zona. Os testes 4, 7 e 8 de Nelson não são usados.

Nelson indica os testes para cartas X̄ e de valores individuais, supondo distribuição normal. **Usar as regras 2 e 3 na carta R é uma escolha do sistema, fora dessa referência**, e a amplitude não tem distribuição simétrica. A tela deve identificar isso. O comportamento não muda. Não citar probabilidade combinada de alarme falso, porque o conjunto do sistema não é o conjunto que Nelson calculou.

Para cada regra: nome, o que representa, como ver no gráfico, o que pode indicar (como hipóteses a investigar) e um gráfico ilustrativo. Cada série ilustrativa é fixa, marcada como exemplo, e os pontos destacados vêm do mesmo motor de cálculo. Um teste confere que cada série dispara a sua regra e nenhuma outra, com os limites do exemplo informados ao motor. A ISO 8258 não é apagada. **Decisão de construção:** a linha "Regras" da Pesagem (que ganha um link para a seção Sinais), o tópico do manual que cita "regras da ISO 8258", os dois comentários do código e a lista de bases teóricas do `CLAUDE.md` passam a usar a mesma referência: "testes de Nelson (1984), com a numeração citada no material da disciplina como ISO 8258". A tela não deve dizer que Nelson substitui a norma.

**Exemplo.** 20 subgrupos de n = 5, fixos e marcados como fictícios, com a conta aberta de um subgrupo, de X̿, de R̄ e dos limites, e as duas cartas. Todos os números saem do motor de cálculo.

**Simulação.** O usuário escolhe n (2 a 10) e digita os subgrupos numa tabela (acrescentar e remover linhas) ou cola várias linhas de uma vez (um subgrupo por linha; valores separados por espaço, tabulação ou ponto e vírgula; vírgula decimal aceita). Botões "Carregar exemplo" e "Limpar".
- Mostra X̄ e R de cada linha, os limites, as duas cartas, os sinais com a regra e a fase dos limites, com as mesmas fases do sistema.
- Cada linha precisa ter exatamente n números finitos, maiores ou iguais a zero (a simulação é voltada a medidas físicas, como peso e dimensão). Linha incompleta ou inválida fica marcada e fora do cálculo.
- Com R̄ = 0, mostra que não há variação para calcular limites e não aponta sinais.
- Limite de 100 subgrupos.
- Não grava nada, não lê as pesagens reais e leva o selo "Simulação".

**Mudança no motor.** Separar de `cepDados` uma função pura, `cepCalc`, que recebe os subgrupos já com X̄ e R (e quais estão fora da base ou antes do início dela), as constantes e, opcionalmente, limites prontos; devolve fase, limites e sinais. `cepDados` continua lendo e filtrando as pesagens e passa a chamar `cepCalc`. O simulador, o exemplo e as ilustrações chamam a mesma função. A saída de `cepDados` tem que ser idêntica à de antes.

## Visual

- Mantém as cores, a fonte (IBM Plex Sans) e os componentes atuais (`card`, `tabs`, `pill`, `banner`, `table`, `details`).
- O destaque fica nos desenhos que explicam: trilha do plano e régua de aceitação, proporção do PPM e os gráficos dos sinais.
- Fórmulas em HTML e CSS (frações empilhadas, índices e barras sobre as letras), com a legenda das variáveis logo abaixo. Cada fórmula também tem texto para leitor de tela.
- Pouco texto corrido: cards, tabelas e blocos que abrem e fecham.
- Funciona em 375, 768 e 1280 px; tabelas largas rolam dentro do próprio quadro; navegação por teclado com foco visível.

## Outras mudanças necessárias

- Manual: atualizar o tópico `planos` (nome, caminho, passos), criar tópicos curtos para PPM e X-R dentro da área e trocar as outras citações a "Planos NBR 5426". Refazer a captura e criar as novas com `manual/gerar_capturas.py`. As capturas da Pesagem só são refeitas se a mudança aparecer nelas.
- `README.md` e `CLAUDE.md`: registrar a nova área.

## Restrições

- Tudo no `index.html`, sem CDN nem biblioteca.
- Não alterar `samplingPlan`, `cell`, as tabelas, `regimeState`, `ppmDe`, `sigmaDe`, `CEP_K`, `CEP_REGRAS` (os nomes das regras) nem o registro de inspeções.
- Textos em português, escrita natural. Para árvores de falha, só os termos já usados no sistema.

## Problema encontrado, fora deste trabalho

No registro feito pela Tela do operador (`opRegistrar`), o resultado é `d <= Ac ? "A" : "R"`. O formulário antigo (`pgNova`) tem o terceiro caso: na atenuada, com Ac < d < Re, o lote é **aceito** e a série volta ao normal ("AR"). Pelo código, um lote nessa faixa registrado pelo operador fica **rejeitado**. Pelo `render()`, o formulário antigo não é aberto para nenhum perfil. Isso foi visto na leitura do código e não foi reproduzido na tela.

A teoria e o simulador seguem a regra da norma. Textos que serão mantidos já dizem que o sistema aplica as regras automaticamente e mostram o terceiro caso. Publicar a nova área sem resolver isso faria o simulador dizer "aceitar" onde o registro do operador diz "rejeitar".

**Decisão pendente (só o Rafael pode tomar):**
- **Corrigir antes (recomendado):** mudança separada, com teste próprio, num commit só dela, publicada antes ou junto da nova área. Lotes já registrados não são alterados.
- **Não corrigir agora:** o simulador e a seção de fórmulas mostram um aviso de que o registro pela Tela do operador ainda marca essa faixa como rejeitado, e o texto "O sistema aplica as regras automaticamente" ganha a mesma ressalva.

## Como validar

Antes de mexer, gravar a referência: saída de `samplingPlan` para uma grade de N (inclusive limites de faixa e N = 1), todos os níveis, os 16 NQA e os 3 regimes; saída de `cepDados` para conjuntos fixos de pesagens (com menos de 10, de 10 a 19, 20 ou mais, base redefinida e subgrupo fora da base); texto das tabelas e do quadro de resultado atuais.

1. O menu mostra "Teoria e Simulações"; `#planos` e o botão do Painel chegam ao lugar certo.
2. `samplingPlan` idêntico à referência; as quatro partes antigas com o mesmo conteúdo e comportamento.
3. PPM conferido em casos conhecidos e nas entradas inválidas (vazio, negativo, decimal, texto, total 0, defeituosas > total, zero defeituosas).
4. Constantes da tela iguais a `CEP_K`, e `CEP_K` igual à tabela citada.
5. Limites do exemplo e do simulador conferidos por um cálculo independente no teste; `cepDados` idêntico à referência.
6. Cada ilustração dispara só a sua regra; casos de borda (ponto na linha, 8 pontos em vez de 9).
7. Números dos exemplos iguais aos das funções.
8. Navegação entre cards, módulos e seções, botão voltar do navegador e recarregar a página.
9. Sem erros no console; Painel, Pesagem, inspeção e manual continuam abrindo; Inspetor continua sem acesso; larguras de 375, 768 e 1280 px sem rolagem horizontal da página.

## Entrega

Desenvolver no ramo `teoria-e-simulacoes` (cópia isolada em `.worktrees/`). **Aprovar este desenho inclui publicar no site depois que todos os testes passarem** (regra do `CLAUDE.md`: enviar direto para a `main`). Se algum teste falhar, nada é publicado. Depois dos testes: juntar na `main` e enviar, gerar o piloto (`python ferramentas/gerar_piloto.py piloto --site` e a cópia em `01_Sistema`), refazer as capturas e copiar os arquivos para `01_Sistema` e `08_Codigo_fonte` em `C:\Users\rafae\OneDrive\Projeto_JSP_Qualidade`.

## O que fica a critério de quem construir

Nomes de funções e classes, disposição interna dos cards, os valores das séries de exemplo (desde que passem nos testes) e a redação dos textos, seguindo as regras acima.

## Referências conferidas em 30/11/2026

- L. S. Nelson (1984), testes e condições de uso: leitura do artigo.
- Constantes: https://web.mit.edu/2.810/www/files/readings/ControlChartConstantsAndFormulae.pdf e https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc321.htm
- Substituição da ISO 8258:1991: https://standards.iteh.ai/catalog/standards/iso/c18c35ac-03c8-4a96-8a2e-4038890a6e8b/iso-7870-2-2013 (trecho em resultado de busca) e amostra da ISO 7870-2:2023: https://cdn.standards.iteh.ai/samples/78859/6c83dddb94864b6596cb6bbe897b1cc9/ISO-7870-2-2023.pdf (a amostra não traz o texto das regras).
- NBR 5426 (1985): as tabelas e os itens citados são os já codificados no sistema; não foram reconferidos na norma neste trabalho.
