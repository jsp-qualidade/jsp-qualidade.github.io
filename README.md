# JSP · Qualidade e Amostragem

Sistema de inspeção por amostragem (NBR 5426, por atributos) e árvores de falha da JSP Brasil.

Acesse: https://jsp-qualidade.github.io/

O site é publicado automaticamente pelo GitHub Pages a partir do arquivo `index.html` da branch `main`.

## Manual de uso

O manual fica dentro do sistema (menu **Manual de uso**; na Tela do operador, botão **Manual**). Cada perfil (Inspetor, Gestor, Administrador) vê só as telas a que tem acesso. No primeiro acesso de cada pessoa aparece uma mensagem de boas-vindas recomendando a leitura; o registro de que ela já viu fica no banco (tabela `orientacao_usuario`, script `banco/12_orientacao_primeiro_acesso.sql`), então a mensagem não volta em outro aparelho.

O texto do manual fica no `index.html`, na constante `MANUAL`. As capturas de tela ficam em `manual/img` e são geradas a partir das telas reais, com os marcadores numerados:

```
pip install playwright pillow
python -m playwright install chromium
python manual/gerar_capturas.py
```

Ao mudar uma tela, atualize o tópico correspondente em `MANUAL` e rode o script de novo.

## Teoria e Simulações

Menu **Teoria e Simulações** (Gestor e Administrador): fundamentos, fórmulas, exemplos e simulações da amostragem pela NBR 5426, do PPM e da carta X̄-R. As simulações usam os mesmos cálculos do sistema e não gravam nada. A calculadora de PPM mostra também o nível sigma.

**Funil de NQA:** só o NQA do final de linha é informado no cadastro do produto. Estufa fica 5 degraus acima na série da norma e Moldagem 10 (cada etapa para trás é 10 vezes mais liberal), até o limite de 10%. Na Toyota: 0,010 → 0,10 → 1,0. É uma regra deste sistema, não da NBR 5426.

**Pesagem por produto:** a carta X̄-R tem escolha de produto (Painel, Pesagem e Tela do operador); cada produto tem subgrupos, limites e base próprios.

**Inspeção atenuada:** quando uma série (produto, ponto e NQA) fica elegível (NBR 5426, 5.3.3), o Gestor ou o Administrador usa **Aprovar atenuada** no Painel. **Voltar ao normal** encerra, com o motivo.

Testes (precisam do Playwright com Chromium):

```
python ferramentas/testes/test_teoria.py
```

## Instalar no tablet

O site pode ser instalado como aplicativo (`manifest.webmanifest`, ícones em `icones/` e `sw.js`). Na Tela do operador aparece o aviso **Instale o sistema neste aparelho**; no iPad e no iPhone, use Compartilhar › Adicionar à Tela de Início. Instalado, o sistema abre em tela cheia e continua abrindo sem internet.

O `sw.js` guarda só a página, as fontes, os ícones e as imagens do manual. Nenhum dado do banco vai para esse cache: as chamadas ao Supabase passam direto. A página é sempre buscada na rede primeiro, então cada mudança publicada chega aos aparelhos na próxima abertura com internet. Se um dia for preciso forçar a troca dos arquivos guardados, mude o nome `jsp-qualidade-v1` no `sw.js`.

## Versão piloto (para compartilhar)

`python ferramentas/gerar_piloto.py pasta_de_saida` gera `Sistema_JSP_Piloto.html`: o mesmo sistema, mas que abre direto, sem login e sem o endereço do banco, com dados de demonstração. O que for registrado fica só no navegador de quem abriu. Serve para mostrar e testar o sistema sem dar acesso aos dados da JSP. A mesma versão fica publicada em https://jsp-qualidade.github.io/piloto/ (`python ferramentas/gerar_piloto.py piloto --site`).

## Segurança

Veja [SECURITY.md](SECURITY.md): o que protege o sistema, as rotinas automáticas do GitHub, a configuração manual pendente e o que fazer em caso de incidente.
