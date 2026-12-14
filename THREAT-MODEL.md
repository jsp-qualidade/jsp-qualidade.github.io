# Threat model: Sistema JSP Qualidade e Amostragem
<!-- threat-model-format: 1 -->
<!-- Rascunho escrito por um agente a partir do código, do README e do SECURITY.md. Entradas marcadas (assumed) precisam da confirmação do responsável. -->

## System
Sistema web de uma página só (`index.html`, JavaScript no navegador, sem servidor próprio) publicado no GitHub Pages e instalável como PWA (`sw.js`). Os dados ficam num banco Postgres do Supabase (plano gratuito), acessado direto do navegador com a chave publicável; quem protege os dados é a RLS e as funções do banco (`banco/`). Sem conta, o "modo local" e a versão piloto (`piloto/`) gravam só no navegador (IndexedDB), sem banco. Não vão para o ar: `banco/`, `docs/`, `ferramentas/`, `manual/gerar_capturas.py`, documentação. O repositório é público (assumed: o código é conhecido de qualquer atacante).

## Principals
- P1 Visitante anônimo da internet: qualquer pessoa com a URL do site, a chave publicável e a URL do Supabase (ambas públicas). Controla: requisições HTTP ao site e à API REST/Auth do Supabase com o papel `anon`, o hash da URL, arquivos que escolher importar. Trusted for: nada.
- P2 Usuário autenticado sem cadastro aprovado: criou conta (CAPTCHA do Turnstile) mas não está em `colaboradores`. Controla: tudo do P1 mais chamadas com papel `authenticated`. Trusted for: nada.
- P3 Inspetor: colaborador aprovado, perfil mais baixo. Controla: registros de inspeção, ocorrências, pesagens, respostas de árvore de falha. Trusted for: registrar; não decidir lote, não aprovar regime atenuada, não editar cadastros.
- P4 Gestor: decide lotes, edita cadastros, biblioteca de causas, base dos limites. Trusted for: dados de qualidade; não administra contas.
- P5 Administrador: aprova contas, define perfis, vê auditoria e uso do banco, exclui lotes. Trusted for: tudo no sistema; usa verificação em duas etapas (TOTP).
- P6 Quem mantém o repositório (GitHub, Supabase): publica o site, guarda segredos de backup. Trusted for: tudo. Fora do escopo de ataque pelo código.
- P7 Dados vindos do banco, de backups importados e de arquivos CSV/JSON: tratados como não confiáveis pelo cliente (um colaborador mal-intencionado pode gravar conteúdo que outro usuário renderiza).

## Assets
- A1 Registros de qualidade da JSP (inspeções, árvores de falha, pesagens, ocorrências): integridade e confidencialidade; custo de uma decisão errada sobre um lote.
- A2 Contas e perfis (`colaboradores`, `auth.users`): quem vira Gestor ou Administrador.
- A3 Trilha de auditoria (`auditoria`): deve registrar quem alterou o quê e não ser apagada.
- A4 Disponibilidade do banco gratuito (500 MB, pausa por inatividade): encher o banco ou deixá-lo pausar interrompe a JSP.
- A5 Segredos de CI: `BACKUP_PASSPHRASE`, `SUPABASE_DB_URL`, (opcional) `SUPABASE_ACCESS_TOKEN`. A chave `service_role` não existe em nenhum lugar do repositório (invariante G1).
- A6 Integridade do que o site serve: um `index.html` adulterado rouba sessões de todos.

## Wanted
- W1 Um usuário de perfil mais baixo (ou anônimo) lê ou grava dados de qualidade além do que o perfil permite (RLS, grants, funções). Where: S2. Why: o banco é a única barreira real.
- W2 Elevação de perfil: P2/P3 vira Gestor ou Administrador, ou passa pela exigência de segundo fator. Where: S2. Why: A2.
- W3 XSS armazenado ou DOM: conteúdo gravado por um colaborador executa script no navegador de outro. Where: S1. Why: CSP tem `unsafe-inline`, então `esc`/`sanear` são a defesa.
- W4 Apagar, reescrever ou esconder a auditoria, ou excluir/alterar registro sem rastro. Where: S2. Why: A3.
- W5 Esgotar o plano gratuito com poucas gravações de uma conta comum. Where: S2. Why: A4 (limite de 256 KB por registro já existe).
- W6 Segredo ou chave privilegiada exposta no repositório, em workflow ou em log. Where: S4. Why: A5.
- W7 Alteração do site publicado por quem não é P6 (workflow, dependências de CI, injeção em PR). Where: S4. Why: A6.

## Not wanted
- N1 Ausência de "Leaked password protection" e de limite de taxa próprio: plano gratuito; compensado por senha mínima de 8 e segundo fator. Reason: risco aceito. Source: SECURITY.md.
- N2 Avisos do Security Advisor sobre `acessos_pendentes`, `excluir_usuario`, `auditoria_recente`, `primeiro_acesso_admin` (`SECURITY DEFINER`): cada uma confere no início se quem chama é Administrador. Reason: intencional. Source: SECURITY.md. (Um defeito *dentro* dessas funções continua sendo achado.)
- N3 `unsafe-inline` na CSP em si, sem um caminho de injeção concreto: o sistema é um arquivo único com script e estilo embutidos. Reason: limitação de arquitetura. (assumed)
- N4 A chave publicável e a URL do Supabase no `index.html`: são públicas por projeto.
- N5 Dados e comportamento da versão piloto e do modo local: não há banco nem dado real; o piloto roda só no navegador do visitante. (assumed)
- N6 Código que não vai para o ar (`ferramentas/`, `manual/gerar_capturas.py`, `docs/`, testes). (assumed)
- N7 Negação de serviço que exige conta de Administrador ou acesso ao painel do Supabase.

## Validation
- V1 Um achado nomeia o principal (P1 a P5), a requisição ou tela, o arquivo e o símbolo do caminho, e o resultado concreto (dado lido, perfil obtido, script executado).
- V2 Achados de banco citam o script em `banco/` e a política, função ou grant em questão; o padrão de prova é uma sequência que um usuário de teste executaria (ver `banco/testes/teste_permissoes.sql` e `teste_protecoes.sql`).
- V3 Achados de XSS mostram o campo gravável, a rota de gravação permitida ao perfil e o ponto de `innerHTML`/atributo sem `esc` ou sem `sanear`.
- V4 Achados sobre pausa ou limite do banco só valem se uma conta comum causa o efeito; o limite de 256 KB por registro e o plano gratuito são premissas.
- V5 Testes locais: `python ferramentas/testes/test_teoria.py` (65 testes) para a lógica do cliente; os SQL de `banco/testes/` rodam num Supabase real e não são executados pela auditoria.

## Surfaces
### S1 Aplicação no navegador (`index.html`)
- paths: `index.html`, `piloto/index.html`
- reached by: P1, P3, P4, P5, P7
- input: hash da URL (`#rota/id`), campos de formulário, linhas vindas do Supabase, arquivos de backup/CSV importados, mensagens de erro do servidor.
- invariants:
  - I1 Todo texto de usuário ou do banco inserido em HTML passa por `esc` (escapa `& < > " '`). Enforced: `index.html` `esc`.
  - I2 Registros vindos do banco ou de backup passam por `sanear` antes de entrar no estado: números e códigos convertidos, campos que viram atributo ou classe validados. Enforced: `index.html` `sanear`.
  - I3 Confirmações e perguntas usam as janelas do sistema, nunca `confirm`/`prompt`/`alert`. Enforced: `index.html` `pergunta`, `pedeTexto`, `aviso`.
  - I4 O perfil mostrado na tela é só conveniência; nenhuma ação sensível depende só da tela (o banco repete a regra). Enforced: `banco/04_tres_papeis.sql`, `banco/13_protecoes_extras.sql`.
  - I5 A sincronização não apaga registro por erro de rede: entra na fila antes de enviar e só sai após o sucesso; registro excluído não volta. Enforced: `index.html` `persist`, `enqueue`, `flushQueue`, `enviarLinha`.
  - I6 Só a chave publicável está no arquivo. Enforced: workflow `seguranca-segredos.yml`.
- sinks: `innerHTML`/`insertAdjacentHTML` em dezenas de pontos, montagem de atributos `data-*` e `onclick` em template strings, `JSON.parse` de importação, download de CSV (fórmulas), IndexedDB.

### S2 Banco Supabase: RLS, grants e funções (`banco/`)
- paths: `banco/*.sql`
- reached by: P1, P2, P3, P4, P5 (todos por REST/RPC direto, sem passar pelo `index.html`)
- input: qualquer corpo JSON que o papel permita; campo `dados` jsonb livre; `updatedAt` informado pelo cliente.
- invariants:
  - I7 Toda tabela em `public` tem RLS ligada; `anon` não tem acesso a dados. Enforced: `banco/01_estrutura_do_banco.sql`, `banco/02_reforco_de_seguranca.sql`.
  - I8 O perfil vem da tabela `colaboradores` (só o Administrador altera), nunca de `user_metadata`. Enforced: `banco/04_tres_papeis.sql`, funções do esquema `private`.
  - I9 Quem ativou a verificação em duas etapas só acessa dados com `aal2`. Enforced: `banco/09_exige_segunda_etapa.sql` `sessao_ok`.
  - I10 `authenticated` não tem DELETE/TRUNCATE nas tabelas de dados; exclusão é lógica com motivo. Enforced: `banco/13_protecoes_extras.sql`, `banco/14_versao_e_exclusao.sql`.
  - I11 Administrador não apaga a própria linha; só Gestor/Administrador alteram `comutacao`, restauram ou excluem lote aprovado. Enforced: `banco/13_protecoes_extras.sql`, `banco/14_versao_e_exclusao.sql`.
  - I12 Registro com `dados` acima de 256 KB é recusado (erro 54000); `updatedAt` futuro é cortado para agora + 2 min. Enforced: `banco/16_limite_de_tamanho.sql`, `banco/15_versao_futura.sql`.
  - I13 Toda alteração grava auditoria com antes e depois; ninguém além do sistema escreve ou apaga a auditoria. Enforced: `banco/08_auditoria.sql`.
  - I14 Funções `SECURITY DEFINER` conferem no início que quem chama é Administrador e fixam `search_path`. Enforced: `banco/08_auditoria.sql`, `banco/10_primeiro_acesso_admin.sql`, `banco/17_uso_do_banco.sql`, `banco/04_tres_papeis.sql`.
  - I15 `primeiro_acesso_admin` só funciona enquanto não existe Administrador. Enforced: `banco/10_primeiro_acesso_admin.sql`.
- sinks: grants por coluna, políticas de UPDATE sem `WITH CHECK`, funções expostas via RPC, triggers de auditoria e de versão.

### S3 Service worker e instalação (`sw.js`, `manifest.webmanifest`)
- paths: `sw.js`, `manifest.webmanifest`, `piloto/sw.js`
- reached by: P1 (requisições same-origin), P6
- input: requisições GET da própria origem.
- invariants:
  - I16 Nenhum dado do banco entra no cache: chamadas ao Supabase passam direto. Enforced: `sw.js` filtro de origem e de caminho no `fetch`.
  - I17 A página é buscada na rede primeiro (e conferida no servidor); a cópia guardada só serve se a rede falhar. Enforced: `sw.js` ramo `navigate`.
- sinks: `cache.put` de respostas, resposta servida a navegações.

### S4 Publicação e automação (`.github/workflows/`)
- paths: `.github/workflows/*.yml`
- reached by: P6, e P1 por pull request de fork (assumed: repositório público)
- input: eventos de push, agenda, `workflow_dispatch`, conteúdo de pull requests.
- invariants:
  - I18 Só `index.html`, `sw.js`, `manifest.webmanifest`, `fontes/`, `icones/`, `manual/img/` e `piloto/` vão para o ar. Enforced: `publicar-site.yml` passo "Montar a pasta do site".
  - I19 Actions fixadas por hash de commit; `permissions` mínimas por workflow. Enforced: todos os `.yml`.
  - I20 Segredos nunca são impressos nem usados em contexto de pull request de fork. Enforced: `backup-banco.yml`, `manter-supabase-ativo.yml`.
  - I21 O backup sai criptografado (GPG) e a frase fica só no segredo do repositório. Enforced: `backup-banco.yml`.
- sinks: `run:` com expressões `${{ }}`, `curl` com chaves, upload de artefato, `gh api` com `GITHUB_TOKEN`.

## Global invariants
- G1 A chave `service_role`/secret do Supabase não aparece no repositório, no HTML, em workflow ou em log. Enforced: `seguranca-segredos.yml` (TruffleHog), revisão manual.
- G2 Toda decisão de acesso é tomada no banco; o navegador é não confiável. Enforced: `banco/` (S2).
- G3 Nenhuma ação sensível depende de `confirm`/`alert` do navegador nem de estado só do cliente. Enforced: `index.html`.
