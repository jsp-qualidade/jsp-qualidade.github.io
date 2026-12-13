# Sistema JSP Qualidade e Amostragem: contexto do projeto

Este arquivo é lido automaticamente pelo Claude Code ao abrir esta pasta. Ele resume tudo o que já foi feito, para continuar o trabalho sem repetir explicações.

## O que é o projeto

Trabalho em grupo da disciplina Engenharia da Qualidade (Engenharia de Produção, PUC-Campinas, professor E. Prancic). O grupo é o de **Processos e Qualidade**; outro grupo da turma cuida da Manutenção. A empresa é a **JSP Brasil** (peças de espuma moldada para a indústria automotiva). Produto usado como exemplo: BOX, DECK FLOOR, RR, código JSP 1500130050, cliente Toyota 64993-BZ100.

A pedido do professor, o grupo entrega à JSP um sistema web com banco de dados que reúne:

- inspeção por amostragem por atributos (NBR 5426): tamanho do lote → letra-código → amostra, Ac/Re pelo NQA;
- árvores de falha, que partem do defeito encontrado no fim do processo e voltam etapa por etapa até a origem;
- biblioteca causa/efeito e ação/decisão para os defeitos definidos pela JSP (incluindo rebarba);
- decisão sobre o lote: aceitar mesmo assim, segregar com inspeção 100% ou rejeitar;
- pesagem (peso seco e peso úmido) com carta de controle X̄-R e especificação;
- PPM, painel de acompanhamento, ocorrências, auditoria e manual de uso por perfil.

O custo da não qualidade fica a cargo da JSP, não do grupo.

## Onde está cada coisa

| O quê | Onde |
|---|---|
| Sistema publicado | https://jsp-qualidade.github.io/ |
| Versão piloto online (sem login, dados de demonstração) | https://jsp-qualidade.github.io/piloto/ |
| Repositório | github.com/jsp-qualidade/jsp-qualidade.github.io (organização criada para o nome pessoal não aparecer no link; antes era rafaelbt04/jsp-qualidade) |
| Banco | Supabase, projeto `okcnwdoxxwslmpptlyhs` ("JSP Qualidade Amostragem"), organização "JSP", plano gratuito, região sa-east-1 |
| Pasta com todas as entregas | `C:\Users\rafae\OneDrive\Projeto_JSP_Qualidade` (antes ficava em Downloads; ver abaixo) |

### Arquivos do repositório

- `index.html`: o sistema inteiro (≈4.000 linhas). Telas, regras, cálculos NBR 5426, X̄-R, PPM, manual (constantes `MANUAL`, `MAN_MOD`, `MAN_PERFIL`) e estilo. `supabase-js` embutido, sem CDN.
- `banco/01` a `banco/17`: scripts SQL na ordem em que foram aplicados no Supabase. `banco/testes/`: testes de permissão por perfil e da orientação de primeiro acesso.
- `manual/gerar_capturas.py`: gera as 30 capturas WebP do manual (Playwright) com marcadores numerados; saída em `manual/img`.
- `ferramentas/gerar_piloto.py`: gera a versão piloto (troca `PILOTO=false` por `true`, apaga `CLOUD_CFG`, usa outro nome de banco local). `--site` grava em `piloto/index.html`.
- `fontes/`: IBM Plex Sans (OFL), servida pelo próprio site.
- `sw.js`, `manifest.webmanifest` e `icones/`: sistema instalável no tablet e abrindo sem internet (página buscada na rede primeiro; nenhum dado do banco no cache). O piloto tem cópia própria em `piloto/`, gerada pelo `gerar_piloto.py --site`.
- Confirmações e perguntas usam as janelas do próprio sistema (`pergunta`, `pedeTexto`, `aviso` no `index.html`), nunca `confirm`, `prompt` ou `alert` do navegador.
- `.github/workflows/`: segurança (TruffleHog, CodeQL, OWASP ZAP), backup semanal criptografado, manter o Supabase ativo. `.zap/rules.tsv` explica os alertas aceitos.
- **O site é publicado por `publicar-site.yml`**, não pela pasta do repositório (desde 02/12/2026; Settings > Pages > Source = GitHub Actions). Só vão para o ar `index.html`, `sw.js`, `manifest.webmanifest`, `fontes/`, `icones/`, `manual/img/` e `piloto/`. CLAUDE.md, `docs/`, `banco/`, `ferramentas/`, README e SECURITY.md ficam só no repositório. **Arquivo ou pasta nova que o site precise ler tem de entrar na lista do passo "Montar a pasta do site"**, senão dá 404 no ar.
- `README.md` e `SECURITY.md`: documentação; o SECURITY.md é o checklist de quem assumir o sistema.

### Pasta de entregas (`OneDrive\Projeto_JSP_Qualidade`)

- `01_Sistema`: sistema oficial, versão piloto (`Sistema_JSP_Piloto.html`), fontes, manual/img e scripts do banco.
- `02_Apresentacao`: `Apresentação JSP Qualidade.pptx` (39 slides, 25 à mostra e 14 ocultos como reserva para perguntas; segue os sete blocos do A3, com tempos nas anotações somando 15 minutos). A versão antes do A3 ficou em Downloads. Fontes trocadas por Arial (as embutidas embaralhavam texto novo).
- `03_Roteiro`: roteiro de fala (.docx e .pdf). Ainda não inclui os slides 28 a 33.
- `04_Fluxogramas`, `05_Documentos_do_projeto` (A3, relatório de diagnóstico), `06_Documentos_JSP` (FS 070 rev. 06, FS 071, Plano de Controle 64993-BZ100, Formulário A de auditoria), `07_Seguranca`, `08_Codigo_fonte` (cópia do repositório e `Codigo_fonte_completo.zip`).

## Como o sistema funciona por dentro

- **Teoria e Simulações** (Gestor e Administrador; substituiu "Planos NBR 5426"): rotas `#teoria`, `#teoria/nbr`, `#teoria/ppm`, `#teoria/xr`. Exemplos e simulações usam `samplingPlan`, `resultadoAmostra`, `ppmDe` e `cepCalc` e não gravam nada. Testes em `ferramentas/testes/` (comparam com `referencia.json`, gravado antes de a área existir). Desenho e plano em `docs/superpowers/`.
- Funil de NQA (`NQA_FUNIL`, `nqaDoPonto`, `presetOf`): só `preset.FL.nqa` é lido; EST = FL+5 e MOLD = FL+10 degraus, teto no índice 15 (10%). `preset.EST.nqa` e `preset.MOLD.nqa` gravados são ignorados. Produto de referência com 1,0 ainda "proposto" é lido como 0,010. Lotes já registrados não mudam; a série de regime é por NQA, então o NQA novo começa em normal.
- Carta X̄-R por produto: `pesoProd()` (escolha guardada no aparelho); base dos limites em `pesoBaseId` (a Toyota mantém `base_seco`/`base_umido`; os outros, `base_<tipo>_<código>`, que o banco também reserva ao Gestor).
- Atenuada: aprovada no Painel (Gestor e Administrador) e gravada no último lote da série (`comutacao`, histórico em `comutacaoHist`); `regimeState` só aceita a aprovação com as condições 5.3.3 atendidas. "Voltar ao normal" grava o motivo. A aprovação é protegida também no banco (script 13): o Inspetor não consegue criá-la, alterá-la nem apagá-la; a decisão de disposição continua restrita só pela tela (a auditoria registra).
- Aceite: `resultadoAmostra` é a única regra (A, R ou AR). Até 30/11/2026 a Tela do operador marcava como rejeitado o lote com Ac < d < Re na atenuada; foi corrigido sem alterar lotes já gravados.
- Sincronização (`persist`, `pushRow`, `enviarLinha`, `flushQueue`, `pullCloud`): o registro entra na fila antes do envio e sai dela só depois do sucesso; o envio confere a versão do banco (vale a mais nova; registro excluído não volta); a fila não é apagada na troca de conta; o primeiro acesso à nuvem de um aparelho com registros do modo local pergunta se envia (nada é apagado); "Limpar dados deste aparelho" recusa enquanto houver alteração não enviada. `sanear()` converte números e códigos vindos do banco ou de backup. Testes com banco falso em `test_teoria.py` (`t_sync_*`).
- Banco, script 13: administrador não apaga a própria linha; só Gestor/Administrador alteram `comutacao`/`comutacaoHist` do lote; `authenticated` sem DELETE/TRUNCATE nas tabelas de dados. Script 16: o banco recusa (erro 54000) registro com `dados` acima de 256 KB; a tela tira da fila e avisa. Script 17: `public.uso_do_banco()` (só Administrador) alimenta o cartão "Uso do banco de dados" em Dados e configuração e o aviso do Painel a 70% e 90% (constantes `BANCO_LIMITE_MB`, `BANCO_AVISO`, `BANCO_CRITICO`; ao sair do plano gratuito, mude o limite). Script 14: o banco ignora gravação com `updatedAt` menor, só Gestor/Administrador restauram registro excluído ou excluem lote aprovado. Teste: `banco/testes/teste_protecoes.sql` (cobre 13 e 14).
- Perfis: **Inspetor** (Tela do operador), **Gestor** e **Administrador**. O perfil fica na tabela `colaboradores`, que só o Administrador altera.
- Proteção dos dados: RLS em todas as tabelas, funções de verificação no esquema `private` (`e_colaborador()`, `sessao_ok` exigindo aal2 para quem ativou a verificação em duas etapas), padrão `(select auth.uid())`, grants por coluna, funções `security invoker` sempre que possível.
- Funções `SECURITY DEFINER` intencionais (o Security Advisor avisa e está aceito): `acessos_pendentes`, `auditoria_recente`, `excluir_usuario`, `primeiro_acesso_admin`. Cada uma confere no início se quem chama é Administrador.
- Modo local: sem conta, "Usar modo local" grava no navegador (IndexedDB). A versão piloto entra direto nesse modo e carrega dados de demonstração.
- Orientação de primeiro acesso: tabela `orientacao_usuario` (uma linha por usuário), com cache em `localStorage` (`jsp-orient-<uid>`).
- Manter ativo: `public.manter_ativo()` atualiza a tabela `batimento` (uma linha, sem dados da JSP). A rotina do GitHub tenta de hora em hora e faz 12 chamadas por execução (o GitHub cumpre só 1 a 3 execuções por dia). Em 13/12/2026 o projeto foi pausado mesmo assim: o Supabase exige atividade real de usuário no banco, e só a Pro (US$ 25 por mês) garante que nunca pause. Com o segredo `SUPABASE_ACCESS_TOKEN` (token com permissão só neste projeto) a rotina reativa o projeto sozinha. Motivo: em 28/11/2026 o Supabase avisou que ia pausar o projeto, porque a chamada antiga (1 por dia, só lia a hora) não contava como atividade.

## Bases teóricas usadas no sistema e na apresentação

- ABNT NBR 5426 (1985): planos de amostragem por atributos.
- Montgomery, *Introdução ao controle estatístico da qualidade*, 7. ed. (2016) e ISO 8258 (1991, substituída pela ISO 7870-2): CEP, causas comuns × especiais, carta X̄-R (subgrupos racionais, LSC/LIC com A2, D3, D4). Os sinais seguem a numeração dos testes de L. S. Nelson (1984), citada no material da disciplina como ISO 8258; usar as regras 2 e 3 na carta R é escolha do sistema.
- Ishikawa, *Controle de qualidade total* (1993): causa e efeito.
- AIAG/VDA, *FMEA Handbook* (2019): gravidade e decisão sobre o defeito.
- Vesely et al., *Fault tree handbook* NUREG-0492 (1981): árvore de falha.
- Juran e De Feo, *Juran's quality handbook*, 7. ed. (2016); Pyzdek e Keller, *The Six Sigma handbook*, 4. ed. (2014): PPM e gestão da qualidade.
- Prancic, material de aula de inspeção por amostragem (PUC-Campinas, 2025).
- Documentos da JSP: FS 070 rev. 06 (inspeção visual de defeitos), FS 071 rev. 03 (POP final de linha), Plano de Controle 64993-BZ100.
- Mensagem central da apresentação: limite de controle (o que o processo faz) é diferente de especificação (o que o cliente aceita).

## Regras de trabalho (não mudar sem combinar)

- **Nunca** colocar a chave `service_role`/secret do Supabase no HTML, no repositório, num workflow ou num log. O navegador usa só a chave publicável que já está no `index.html`.
- Não pedir senha do banco, frase do backup ou chave secreta do Turnstile no chat. A chave secreta do Turnstile vai só no painel do Supabase.
- Para as árvores de falha, usar só os termos que já estão no sistema ("árvore de falha", "do fim do processo para o início"); há uma palavra que o Rafael pediu para não usar e que não deve aparecer em nenhum texto.
- Enviar mudanças direto para a `main` (o GitHub Pages atualiza o link sozinho). Commits com:
  `git -c user.name="Rafael Teixeira" -c user.email="rafaelbt04@users.noreply.github.com" commit ...`
- Textos em português, com escrita natural (sem vícios de texto de IA).
- Depois de mudar o `index.html`: regenerar o piloto (`python ferramentas/gerar_piloto.py piloto --site` e a cópia em `01_Sistema`), atualizar as capturas do manual se a tela mudou e copiar os arquivos alterados para `OneDrive\Projeto_JSP_Qualidade`. Antes de publicar, rodar `python ferramentas/testes/test_teoria.py`.
- Arquivos criados no computador do Rafael ficam em `C:\Users\rafae\Downloads`, sempre informando o caminho completo.

## Pendências

- Conferido em 30/11/2026, tudo funcionando: CAPTCHA do Turnstile ativo no Supabase (login sem token é recusado, e a chave secreta é aceita pela Cloudflare); verificação em duas etapas (TOTP) ativa na conta de administrador, e o banco recusa essa conta sem o segundo passo; segredos `SUPABASE_DB_URL` e `BACKUP_PASSPHRASE` cadastrados, com o backup de 29/11 gerado e guardado em Actions > Artifacts. Em 30/11/2026 o Rafael baixou o backup de 29/11, descriptografou com a frase e conferiu as tabelas e os dados (passo a passo: Actions > Backup semanal do banco > Artifacts; extrair o .zip; `gpg --pinentry-mode loopback -o backup.sql.gz -d <arquivo>.gpg`; `gzip -d`; apagar tudo depois). Não foi testada a restauração num projeto novo.
- Ofertas que ficaram sem resposta: incluir os slides 28 a 33 no roteiro (Word); gerar o manual por perfil em PDF/Word; tabela de boas práticas e referências pedidas pelo professor.
- Acompanhar se o Supabase volta a avisar sobre pausa (o GitHub pula parte das execuções a cada 4 horas).
- **Só depois da apresentação à JSP:** transferir o banco e o repositório para a pessoa responsável na JSP e limpar os dados de demonstração.

## Equipe, skills e Gemini (vale para todo trabalho)

Estas regras valem para todo pedido que não seja só um cumprimento. Onde alguma regra mais antiga disser o contrário sobre quando delegar ou quando usar o Gemini, vale esta seção. As regras de privacidade e segurança nunca são afrouxadas por ela.

- **Skills:** antes de começar, procure e carregue todas as skills que o trabalho precisar. Diga em uma linha quais vai usar.
- **Sonnet (principal):** planeja, divide, faz as edições pequenas, confere tudo e entrega.
- **Haiku (`haiku-simples`), ajudante:** buscas em muitos arquivos, leitura de arquivos ou páginas grandes, listagens, contagens, rodar testes e resumir a saída. Um ou dois comandos curtos o principal faz sozinho.
- **Sonnet (`sonnet-mediano`), ajudante:** partes médias que dá para separar (implementação já definida, testes, textos, pesquisa).
- **Opus (`opus-especialista`), consultor e ajudante:** entra nas partes difíceis (arquitetura, bug sem causa clara, segurança, banco de dados, cálculo complexo, decisão difícil de desfazer) e na conferência final delas. Diga o motivo em uma linha.
- **Gemini, sempre:** como editor, ajudante e consultor, em todo trabalho, dentro dos limites abaixo. Editar e ajudar: skill `gemini-editor`, só em projeto autorizado. Opinar e conferir (somente leitura): skill `consultor-gemini`. Confiro tudo o que ele fizer; se estiver indisponível, aviso.
- **Fable:** proibido. Publicar, fazer push, apagar e mudar o banco de dados continuam só com o principal, com a minha aprovação.
- Na entrega, diga o que cada ajudante e consultor fez.
- **Limites do Gemini neste projeto:** pasta autorizada para ele editar. Pergunte antes de ele ler `07_Seguranca`. Nunca envie senhas, chaves, tokens, o conteúdo do banco ou dados pessoais.
