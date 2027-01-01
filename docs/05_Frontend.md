# 05 — Frontend

**Escrito em 2026-08-05**, quando o esqueleto do painel subiu. Cobre o que os
outros documentos não cobrem: o sistema de design, o contrato entre frontend e
backend, e como se constrói e publica.

Herda `00_Metodologia.md`. Onde divergir, a metodologia ganha.

---

## Stack

**Vue 3 + Vite 5**, só web. Servido pelo próprio FastAPI: `movizap/main.py`
monta `/assets` e devolve `frontend/dist/index.html` para toda rota que não
seja `/api`. Não há segundo processo, não há segunda porta, não há CORS.

| Dependência | Por quê |
|---|---|
| `vue` | decidido em 04/08 — inbox ao vivo é mais pesada que painel de abas |
| `vue-router` | rota é o que carrega o código da tela |
| `bootstrap-icons` | o backend já manda `icone: "bi-chat-dots"` no registro |

**Sem biblioteca de store.** O estado é um `reactive()` exportado
(`src/estado/sessao.js`). Proposital: quem mantém este projeto escreve Python,
e `defineStore` + `storeToRefs` é vocabulário a mais para resolver o que 40
linhas resolvem.

```
Objetivo:     estado de sessão legível por quem não vive em JavaScript
Hoje:         = o objetivo. reactive() exportado, sem Pinia
Por quê:      cada conceito a mais é custo permanente de manutenção, e hoje o
              estado é usuário + telas + início da sessão
Reavaliar se: a caixa de entrada ao vivo (conversas, websocket, não-lidos)
              começar a precisar de estado compartilhado entre telas distantes
```

---

## 1. O contrato: o frontend DESENHA, não decide

🚨 A regra mais importante deste documento.

- O menu vem de `GET /api/telas`. Título, rota e ícone são do backend.
  `MenuLateral.vue` **não tem uma linha** de "se for admin, mostra".
- Tela nova nasce em `movizap/telas.py`. Só depois ganha rota aqui.
- A guarda do router nega navegação para código que não veio na lista — isso é
  **cortesia**, não segurança. A barreira que vale é `requer_tela()` no
  backend, que checa de novo em toda requisição.

Se um dia o menu e a tela discordarem, quem está errado é o frontend.

## 2. Sistema de design — item 17 do escopo

Três arquivos em `src/estilo/`, nesta ordem de import:

| Arquivo | O que é |
|---|---|
| `tokens.css` | cor, tipografia, espaçamento, forma, movimento |
| `base.css` | reset curto e comportamento dos elementos |
| `componentes.css` | `.botao`, `.campo`, `.cartao`, `.chip`, `.aviso`, `.tabela`, `.vazio` |

**Regra:** nenhuma tela escreve cor, tamanho de fonte, raio ou espaçamento na
mão. Se um valor não existe em `tokens.css`, ou ele vira token, ou não entra.
Peça nova nasce em `componentes.css`, não dentro de um `.vue`.

Existe desde a primeira tela de propósito: improvisar tela a tela é exatamente
o que dá cara de painel interno feito às pressas — e depois não se conserta,
porque conserto vira reescrita de tudo.

🚨 **Os VALORES dos tokens não são escolha deste projeto.** Eles vêm do
`theme.css` do MoviChat, que é o padrão visual da casa — ver
`/home/claude/docs/02_Padrao_Visual.md`, que vale para os quatro painéis.

⚠️ **Correção de 05/08.** O MoviZap nasceu em 04/08 com a paleta do MoviServer
(GitHub: `#0d1117`, `#1f6feb`) — próxima da do MoviChat, mas diferente. Isso
foi errado e está corrigido. *Quase* a mesma cor lê como defeito, não como
escolha. A arquitetura de tokens salvou o conserto: foi troca de valor num
arquivo, não reescrita de tela.

O menu lateral usa tokens próprios (`--menu-*`) porque é **escuro nos dois
temas** — é a assinatura do MoviChat e não segue claro/escuro.

**Tema: UM SÓ, CLARO.**

> 🚨 **ESTE PARÁGRAFO DESCREVIA UM MECANISMO QUE NÃO EXISTE.** Ele explicava
> `<html data-tema="claro|escuro">`, a preferência em `localStorage` e o
> cálculo inline no `<head>` "antes da primeira pintura". O tema escuro foi
> **removido em 10/08, a pedido do usuário**: `tokens.css` diz, na terceira
> linha, *"não há data-tema, não há @media prefers-color-scheme"*. Quem lia
> este doc procurava um `src/estado/tema.js` que não existe.

Um valor só, num lugar só. O menu lateral continua escuro pelos tokens
`--menu-*`, que nunca seguiram tema nenhum — é a assinatura do MoviChat.

## 3. Cliente HTTP — um lugar só

`src/api/cliente.js` é o único módulo que fala com o backend. Três coisas
valem para toda requisição, sem depender de disciplina:

1. o token vai no `Authorization`;
2. o `X-Request-Id` da resposta alimenta a barra de status;
3. **401 encerra a sessão em UM lugar** — espalhar isso pelas telas é como se
   perde sessão expirada virando tela em branco.

🚨 **200 com corpo que não é JSON vira erro explícito.** É o sintoma de rota de
API inexistente caindo no `index.html` da SPA. O backend agora responde 404 em
JSON para `/api/*` desconhecido, e o cliente ainda checa — as duas pontas,
porque este é o erro que aparece longe da causa.

## 4. Barra de status — critério de pronto nº 10

Mora em `App.vue`, **fora do `<RouterView>`**. Assim vale em toda tela sem que
nenhuma tela precise lembrar de incluí-la: o critério de pronto não pode
depender da disciplina de quem escrever a próxima tela.

Mostra: código da tela · quem está logado · duração da sessão · indicador de
requisição em voo · `req_id` · data/hora.

O `req_id` é o que muda o suporte: o atendente lê `req a3f9` na tela e o
journal da VPS tem `req=a3f9` naquela requisição exata. Sem isso, o que se
procura no log é "por volta das 14h, na tela de conversa".

## 4b. Tela de login

Estrutura, logo e tamanhos são os mesmos dos outros três painéis — ver
`/home/claude/docs/02_Padrao_Visual.md`. O que é específico daqui:

- a **proteção da rota** (limite de tentativas, mensagem única, teto de
  tamanho do corpo) está em `/home/claude/docs/01_Seguranca_Login.md`;
- **"Esqueci minha senha" está desabilitado** e continua assim até o
  `CAD_2.1` existir: hoje o usuário vem do `.env` e não há onde gravar senha
  nova, nem envio de e-mail.

## 5. Estado das telas

> 🚨 **ESTA SEÇÃO DESCREVIA 05/08 E FICOU ASSIM POR VINTE DIAS.** Ela dizia
> que `CFG_9.1` era "a única com backend pronto", que "as outras 11 de fase 1"
> estavam sem conteúdo, e listava `ATD_4.1` como código reservado — ele foi
> **aposentado** em 10/08, quando o e-mail virou módulo próprio. É exatamente a
> doença que a seção 7 deste mesmo arquivo denuncia: doc que descreve um
> estágio superado é pior que doc faltando, porque quem lê para de procurar.

**Hoje (2026-08-25): 18 telas ativas, todas com conteúdo, e 2 reservadas.**

⚠️ **O NÚMERO NÃO SE ESCREVE AQUI.** Quem conta é `movizap/telas.py`, e
`scripts/verificar_ao_vivo.py` compara os dois lados a cada deploy — foi por
escrever "12" e "16" à mão que aquele portão passou semanas gritando à toa.
Para saber o estado agora:

```bash
./venv/bin/python scripts/verificar_ao_vivo.py     # ativas x registradas
```

As reservadas são `CFG_2.2` (IA — analytics, fase 2) e `REL_1.1`
(Relatórios, fase 3). `ATD_4.1` está **aposentado** desde 10/08 e nunca volta.

⚠️ A **`CFG_5.1` — Automação por tipo** nasceu em 25/08 com **código novo**,
não reaproveitando nenhum reservado: código aposentado ou já usado faria o log
antigo mentir (`docs/03`).

O placeholder — quando existir — diz **o que vem ali e o que trava**. Dizer
"em breve" sem dizer o motivo foi como o MoviServer ficou com 4 telas em
branco sem ninguém saber por quê.

## 6. Construir e publicar

```bash
cd /home/claude/movizap_painel/frontend
npm ci                 # primeira vez: npm install
npm run build          # gera frontend/dist
systemctl --user restart movizap.service
./venv/bin/python scripts/verificar_ao_vivo.py   # prova pelo estado
```

🚨 **`FRONTEND` em `main.py` e `outDir` em `vite.config.js` são o mesmo
contrato.** Mudar um sem o outro derruba o painel **sem** derrubar a API: o
serviço continua `active` e nada acusa. `tests/teste_frontend.py` cobre isso.

⚠️ `frontend/dist` e `frontend/node_modules` estão fora do git. `dist` é
reconstruível; versionar bundle minificado suja todo diff e mente sobre o que
mudou.

⚠️ **O processo escuta em `127.0.0.1:8008`; quem publica é o nginx.** O painel
está em **`https://movizap.movisat.com.br`**. O túnel SSH
(`ssh -L 8008:127.0.0.1:8008 vps`) continua servindo para depurar sem passar
pelo nginx, mas não é mais o caminho de uso.

## 7. O que este frontend NÃO tem

> 🚨 **ESTA SEÇÃO DESCREVIA UM ESQUELETO QUE NÃO EXISTE MAIS.** Até 12/08 ela
> afirmava três coisas falsas: que não havia banco, que `ATD_1.1`/`ATD_1.2`
> eram placeholder e que o acesso era por túnel SSH. Doc que descreve um
> estágio já superado é pior que doc faltando — quem lê para de procurar.
> Hoje são 31 tabelas, 18 telas registradas e o painel está publicado.

Está escrito para não ser redescoberto:

- **nenhum teste de frontend** — não existe runner de JS no projeto. O `build`
  pega import quebrado e erro de template, e `tests/teste_frontend.py` prova
  que o `dist` está onde o `main.py` procura. Nada disso pega **lógica**: o
  recorte da busca (`partir`/`marcar` na `CaixaDeEntrada.vue`) e a navegação
  entre ocorrências não têm teste, e é o maior buraco de cobertura do painel;
- **nenhuma verificação em navegador automatizada** — o `verificar_ao_vivo.py`
  prova a API e o HTML servido, não a renderização. Tela nova continua exigindo
  um humano abrindo e clicando;
- **nenhuma rolagem virtual, e ela não é mais o plano** — a conversa desenha
  todos os balões de uma vez, com teto de 1.000
  (`conversas.TETO_MENSAGENS_NA_TELA`).

  🚨 **AS TRÊS AFIRMAÇÕES ANTERIORES DESTE ITEM ESTAVAM ERRADAS.** Ele dizia
  que a maior conversa tinha 130 e que "sobra folga" — medido em 25/08, a
  maior tem **776**, 78% do teto. E dizia que a saída seria rolagem virtual,
  "não baixar o teto de volta": isso era **recomendação minha**, e o usuário
  fechou rolagem virtual como demanda que eu inventei. Doc meu não é decisão
  dele.

  A saída decidida por ele em 25/08 é **paginar**: 60 mensagens ao abrir,
  "carregar 200 anteriores" no topo, sem teto rígido — **e a busca dentro da
  conversa vai para o servidor no mesmo bloco**, senão ela deixa de achar o
  que existe. Ver `06_Conteudo_das_Telas.md`, revisão de 25/08.

## 8. Documentos irmãos

Estes valem para os **quatro painéis**, não só para o MoviZap. Se algo aqui
divergir deles, eles ganham:

| Documento | Assunto |
|---|---|
| `/home/claude/docs/00_Commit_e_Segredos.md` | git, segredo em repositório, trava do commit automático |
| `/home/claude/docs/01_Seguranca_Login.md` | limite de tentativas, mensagem única, IP atrás do nginx |
| `/home/claude/docs/02_Padrao_Visual.md` | paleta, menu escuro, tela de login, os 16px do iOS |

🆕 11/12 — **Avisos de evento** (o cartão no canto superior direito, agenda do
Google 30 e 5 min antes): mora na casca (`App.vue` → `AvisosDeEvento.vue`), ao
lado do `Notificador` e do `AvisoVersao`. Regra, formato e como entra uma fonte
nova: `docs/20_Avisos_de_Evento.md`.

---

## 14/10/2026 — o botão "Ficha" era recortado pelo nome do cliente (NO AR)

**Queixa dele:** *"o botão 'Ficha' de cada conversa tem ficado invisível"*. O **"tem ficado"** era a
assinatura do defeito: ele dependia do **tamanho do nome**, e só acontecia no computador.

### O mecanismo
1. A classe `conversa__quem` servia a **dois lugares com necessidades opostas**: o item da **lista**
   (`CaixaDeEntrada.vue:2593`, onde cortar com reticências é o certo) e a caixa que envolve o **botão
   Ficha** no cabeçalho da conversa (linha 2727).
2. Uma regra **global** — escrita para a lista, ao lado de `.conversa__previa`, que só existe lá — dava
   `overflow:hidden; text-overflow:ellipsis; white-space:nowrap`.
3. No cabeçalho isso punha o nome (`<strong>`, inline, com a foto dentro) e o `<button>` na **mesma linha
   sem poder quebrar**. Nome comprido empurrava o botão para fora da caixa, e o `overflow:hidden`
   **recortava** ele.
4. **No celular não aparecia:** `@media (max-width: 860px)` tem `.conversa__quem > strong{display:block}`,
   o nome ganha linha própria e o botão volta. No computador essa linha não existe.

🚨 **Nenhum teste viu, e nem podia:** `jsdom` não calcula layout, então recorte não aparece em teste de
DOM. Foi suíte verde e build limpo com o botão invisível — a família do `M9`. **De novo o problema era a
tela, não a função:** em 28/08 ele já havia dito *"não vejo mais a ficha nas conversas"*, e a ficha estava
lá o tempo todo.

### A decisão dele, 14/10
*"proponha limite do tamanho da exibição de nome, com a prioridade do botão não sumir. ao abrir a ficha ele
aparece completo mesmo."*

### O conserto (só CSS; o template não mudou)
| O que | Por quê |
|---|---|
| A regra de reticências passou a `.conversa__topo .conversa__quem` | **tira a origem**: a classe não serve mais a dois lugares com regras opostas |
| `.conversa__cabecalho .conversa__quem` virou `flex` com `flex-wrap: wrap` | a linha pode quebrar em vez de recortar |
| O nome ganhou `max-width: 32ch` + reticências + `min-width: 0` | o teto que ele pediu; em `ch` para acompanhar a fonte, e sem `min-width:0` o item de flex se recusa a encolher e as reticências viram enfeite |
| O botão ganhou `flex: none` | 🚨 **a prioridade dele**: o botão não encolhe, não quebra e não é recortado — nem com nome absurdo, nem com janela estreita |
| O telefone ganhou `flex: 1 0 100%` | segunda linha da identificação, não concorrente do botão |

⚠️ A linha `display:block` do `strong` na media query de 860px ficou **redundante** e **continua lá, anotada**:
tirar linha de layout sem olhar o celular é exatamente como o defeito nasceu. Sai quando ele conferir no
aparelho.

### Guarda nova
`frontend/src/ficha_visivel_1410.teste.js` (5 verificações): falha se o seletor solto voltar, se o botão
perder o `flex: none`, se o teto do nome sair ou se o rótulo "Ficha · vincular" desaparecer.
⚠️ **É guarda de TEXTO, não de layout.** Ela impede a volta desta regra; não descobre a próxima.

### Conferido pelo estado
```
suíte JS      16 arquivos, 222 testes, 0 falhas
suíte Python  1.312 passando, 0 falhas
build         vite 11,49s -> index-xQKFEq-3.css (189 kB)
no CSS servido: zero regra de recorte em `.conversa__quem` solto
                (sobram só min-width/flex da media query e overflow-wrap)
porta 8008: index.html 200, CSS 200, JS 200, e a regra do botão está no CSS entregue
```
**Backups:** `frontend/src/telas/CaixaDeEntrada.vue.bak_pre_ficha_2026-10-14` (5.560 linhas conferidas) e
`frontend/dist.bak_pre_ficha_2026-10-14`.

🔴 **Falta ele validar no navegador** — e são três casos: nome curto, **nome longo** (o que falhava) e
conversa **sem cadastro** (`Ficha · vincular`, 61% das conversas), mais uma passada no celular.


## 17/12/2026 — publicar por troca de pasta (script) e tela que não carrega depois de publicação

**O defeito medido.** Cada tela é um arquivo com o hash do build no nome. Publicado um build novo, quem
estava com o painel aberto pedia o arquivo antigo, recebia 404 e o clique não fazia nada. Em 16/12 às
12:09 foram 6 cliques em Conferência de Fechamento e 2 em Gastos sem a tela abrir.

**Duas correções, as duas no ar:**

1. `frontend/src/router/recarga.js` + `router.onError` no `router/index.js`: a falha de carregar o
   arquivo de uma tela recarrega a página já na tela pedida. Uma vez por tela a cada 30 s, para não
   entrar em laço se o arquivo faltar de verdade.
2. `frontend/scripts/publicar_por_troca.sh <sufixo>`: faz o build em `dist_novo`, troca as pastas
   (`dist` vira `dist_anterior_<sufixo>`), roda o `conferir:css` e copia para `dist/assets` os arquivos
   do build ANTERIOR (só o anterior; a lista de cada build fica em `dist/.arquivos_do_build`). Quem
   está com o painel aberto segue achando os arquivos da versão que carregou.

**Publicar o frontend passa a ser:** `sh scripts/publicar_por_troca.sh 1712m` (o sufixo é o nome do
`dist_anterior`). O `npm run build` direto continua esvaziando o `dist` e não deve ser usado em produção.

**Provado em 17/12:** `financeiro_auditoria_1712.teste.js` (7 testes) e a sonda de navegador no painel
publicado: com o arquivo da tela Gastos abortado uma vez, o clique no menu terminou em
`/financeiro/gastos` com a tela montada.

## 17/12/2026 — Serviço dos técnicos (PNL_1.6): o card compara o pedido das OS que ele tem

Desde 16/12 só o pedido aprovado segue para a Movimentação, então o card carrega uma parte das OS do
técnico. A tela comparava o total pedido por ele com o ERP só das OS do card e acusava "pedido difere do
ERP" sem haver diferença (Franck: R$ 2.126,40 pedidos, R$ 680,00 aprovados e no card, batendo).

- `pagamento_tecnicos.por_tecnico` devolve também `por_os`: para cada OS, os pedidos que a cobrem, com
  valor, estado e o ERP que o servidor somou para aquele pedido. Inclui o técnico sem cadastro no Harmonit.
- O card soma os pedidos das OS que ele tem e acusa diferença pedido a pedido, com a mesma conta da
  coluna Pagamento técnicos.
- O card "não cadastrados no Harmonit" acha o pedido pela OS: mostra o valor pedido, a contagem de OS
  pedidas e, no lugar de "não há a quem pagar", "Técnico do pedido sem cadastro no Harmonit: <nome>".
  Sem pedido, a frase de antes continua.

## 17/12/2026 (fim da tarde) — Pagamento técnicos: cadastro obrigatório e o valor aprovado segue

Regras dele em 17/12: *"na aba movimentação tem card de técnico sem cadastro, não pode aprovar técnico sem
cadastro na etapa anterior"* e *"quando o pedido é aprovado, o pedido é aprovado portanto o dele segue"*.

**1. Técnico sem cadastro no Harmonit não se aprova** (`pagamento_tecnicos._exigir_cadastro_do_tecnico`).
Vale para "Aprovar", "Aprovar com justificativa" e "Aprovar os conferidos"; pedido sem técnico identificado
também não. Devolver e descartar continuam. Na tela, o grupo aberto diz "Técnico sem cadastro no Harmonit:
cadastre o técnico para poder aprovar." e os três botões ficam travados.

**2. O valor aprovado segue** (`pagamento_tecnicos._levar_valor_aprovado`). O valor que vai ao arquivo do
Procfy é o da OS no Harmonit, lido pelo FPSL; o MoviZap não tem onde sobrepor. Por isso, ao aprovar um pedido
cujo valor difere do ERP, o valor do pedido é gravado na OS pela mesma porta do orçamento
(`fpsl_ponte.gravar_valores_de_servico`), ANTES de registrar a aprovação:

- a repartição entre pagamento e km sai do orçamento que o pedido cita (`orcamento.valores_por_os`), e só
  quando o orçamento diz o MESMO valor e as MESMAS OS do pedido;
- fora disso a aprovação é recusada com o que fazer (corrigir o orçamento, ajustar a OS no Harmonit ou
  devolver ao técnico);
- se a OS não aceitar a gravação, o pedido não fica aprovado;
- pedido que confere com o ERP aprova sem tocar na OS;
- depois de gravar, o MoviZap pede ao FPSL que releia só aquelas OS, e a tela diz "Valor do pedido gravado
  na OS N".

**Interruptor:** `config.pagamento_aprovado_escreve_os` (`1` ligado, `0` desligado), separado do
`orcamento_escreve_os`. Ligado em 17/12. Desligado, a aprovação volta a ser como antes (sem gravar e sem a
recusa do item 2); a trava do cadastro não depende dele.

**Provado:** `tests/teste_pagamento_valor_aprovado_1712.py` (18) e
`frontend/src/pagamento_cadastro_e_valor_1712.teste.js` (5), com o FPSL sempre trocado por duplo; e a sonda no
painel publicado (aviso e botões travados no grupo sem cadastro, e o servidor respondendo 400 com a frase).
**Não provado em produção:** nenhuma gravação real de valor na OS foi feita a partir de uma aprovação; a
primeira aprovação com valor diferente será o primeiro uso real desse caminho.

**O pedido #10445 (Bruno de Góis), aprovado antes da regra, não mudou sozinho:** segue aprovado, com a OS
17239 em R$ 113,81 no ERP e o pedido em R$ 54,70. O plano calculado para ele é pagamento 40,00 + km 14,70.


## 17/12/2026 (noite) — Configurações em duas fileiras de abas

Dele, sobre o mockup: *"mockup de configurações fica melhor com as abas mesmo, se não o menu lateral fica muito
longo"* e, visto o segundo, *"mockup novo das configurações ok"* · *"pode subir"*.
Mockup: `C:\code\movizap_painel\mockup\configuracoes.html` (na máquina dele).

- `telas/Configuracoes.vue`: a barra única de 17 abas virou duas fileiras. Em cima o GRUPO com a contagem; embaixo
  só as abas do grupo escolhido, com o código da tela ao lado.
- Grupos: **Geral** (Geral, Minha conta, Notificações, Atalhos) · **Atendimento** (Canais, Classificações,
  Mensagens rápidas, Automação, IA) · **Operação e painéis** (Permissão dos painéis, Checklist de Cards, Disparos
  Operação, Vínculo dos técnicos, Orçamento) · **Sistema** (Sincronização, Eventos, Telas).
- Busca por nome ou código, atravessando os grupos; abrir pela busca limpa a busca.
- Trocar de grupo abre a última aba usada nele nesta visita.
- As duas fileiras rolam de lado em vez de quebrar linha.
- **Não mudou:** as 17 abas, os componentes, as rotas `/config/...` e a permissão por tela. Grupo sem aba visível
  não aparece; aba que ninguém pôs em grupo cai em "Sistema".
- O ponto verde de "tem interruptor" do mockup NÃO entrou: não há no registro a informação de qual aba tem
  interruptor.

**Provado:** `config_grupos_1712.teste.js` (7) e `config_rotas.teste.js` (2); sonda no painel publicado em
`/config/checklist-de-cards` (grupos, abas, busca, rota, celular sem rolagem horizontal, sem erro de script).

## 17/12/2026 (noite) — Formulário "Compra de equipamento" (migrações 159 e 160)

Dele: *"propor formulário novo que deve substituir o item no administrativo de 'Compra de equipamento'"*, *"o
mockup do compras deve usar o mesmo padrão dos formulários atuais"* e *"os itens pode ser em campos de Tipo por
exemplo: 'Identificador de motorista', 'Rastreadores', 'Cartões de ID motorista', 'Chaveiro iButton motorista'
... pode subir com esses também"*. Mockup: `C:\code\movizap_painel\mockup\compra_de_equipamento.html`.

- Formulário público `compra-de-equipamento` (código `COMPRA_EQUIPAMENTO`), formato novo, três etapas: Contrato e
  Seus dados (cópia dos campos do administrativo, com a mesma regra de PF/PJ) e O pedido.
- O pedido: um campo de QUANTIDADE por tipo (Rastreadores, Identificador de motorista, Cartões de ID motorista,
  Chaveiro iButton motorista), mais "Outro item" e "Observação". Campo por tipo porque o motor não tem campo
  composto (item + quantidade); a quantidade é texto.
- Destino: a primeira coluna do Contratual, a mesma do administrativo. Busca de cliente ligada.
- **Nasce DESLIGADO**: quem liga é ele, na tela de formulários.
- Declarado em `scripts/carregar_formularios.py` (`VALIDACOES` e `BUSCA_CLIENTE`), que é a fonte das validações;
  as contagens dos testes passaram de 16 para 17 formulários, 66 para 70 validações e 251 para 265 campos.

**O que NÃO foi feito:** o item "Compra de Equipamento" continua no administrativo; "Venda lançada" (com o PDF),
"Gerar Venda" na Operação e o card "Venda de Equipamento" no Financeiro seguem só no mockup, esperando as
respostas dele. "Outro item" é acréscimo meu; nada obriga a preencher ao menos um tipo.

**Provado:** 196 testes de formulário; a página pública real desenhou o formulário (definição no formato público,
entregue pela sonda porque ele está desligado) nas três etapas, com a regra de PF/PJ e a trava de campo
obrigatório funcionando, sem enviar nada.

## 18/12/2026 — Financeiro (PNL_1.4): colunas novas, "Concluir" e "Finalizar" que confirma (migração 161)

Da lista dele de 17/12 (item 30, letra c), cobrada em 18/12: *"o que pedi ontem era para ser feito e não faz parte
de inventário"*. A trava do Financeiro e do Contratual (16/12) é da base da verdade e do inventário; não cobre as
telas e os fluxos que ele pede no painel.

- **Migração 161:** "Aguardando prazo" passou a se chamar **"Aguardando Aviso Prévio"**; "Aguardando Datascope"
  passou a se chamar **"Aguardando Datascope + Oficina"**; nasceu a coluna **"Dados corretos"**, logo depois dela
  (posição escolhida por mim). O Financeiro tem 11 colunas. Os ids não mudaram e os 8 cards abertos ficaram onde
  estavam (1 e 7). O histórico de passagens guarda o nome que a coluna tinha no dia.
- **`componentes/DialogoDeChamado.vue`, só na aba PNL_1.4:**
  - na "Nova solicitação" há o botão **"Concluir"**, que move o card para "Aguardando Datascope + Oficina" pela
    rota de mover de sempre; a coluna de destino é achada pelo título e, se não existir, o botão não aparece;
  - na "Dados corretos" o **"Finalizar"** pergunta só "Finalizar e levar para Atendimento feito?" (Confirmar /
    Cancelar) e grava o desfecho `resolvido`, que leva o card para "Atendimento feito";
  - nas outras colunas a pergunta do Finalizar continua a de antes (Resolvido / Não resolvido / Não atendido).
- **Nada mudou no servidor além da migração:** nenhuma rota nova, nenhum desfecho novo.

**Provado:** `financeiro_colunas_1812.teste.js` (9) com os outros 8 arquivos que montam o diálogo (84 no total);
`tests/teste_painel_financeiro.py` e `tests/teste_card_anda_ao_finalizar.py` (26) depois da migração; e a sonda de
navegador no painel publicado (`~/fpsl_interno/sonda/sonda_fin_1812.cjs` com `usuario_sonda_fin.py`): as 11 colunas
na ordem, o card real sem "Concluir" e com a pergunta de sempre, e, com a ficha respondendo "Nova solicitação" e
"Dados corretos", o "Concluir" visível pedindo o mover para a etapa 879 e a confirmação pedindo o finalizar
`resolvido`. A sonda aborta toda escrita: **nenhum card real foi movido nem finalizado**; o primeiro uso real dos
dois botões será o dele ou o da equipe.

**O que NÃO entrou nesta entrega (segue na lista):** o prazo do aviso no card fechado, o assunto "OS · TERMO · tipo"
nos cards (7 dos 8 cards mostram só a OS, embora a descrição da OS traga o termo) e as situações Datascope, Oficina
e WESO no card.

## 18/12/2026 — Painel operacional: botão "Visita improdutiva" (migração 162)

Da lista dele de 17/12 (item 30, letra f): *botão "Visita improdutiva" ao lado de "Mover em grupo", que pede uma ou
mais OS e abre card "Visita Improdutiva" na "Nova solicitação" do Financeiro*.

- **Tela:** `telas/PainelOperacao.vue` ganhou o botão ao lado de "Mover em grupo" (aparece para quem pode mover);
  ele abre `componentes/VisitaImprodutiva.vue`. A pessoa digita uma ou mais OS (vírgula, ponto e vírgula ou espaço) e,
  se quiser, uma observação. Para cada OS a tela mostra o cliente e as placas que o quadro sabe; OS que não está no
  quadro é dita como "não está no quadro" e entra do mesmo jeito. O que não é número trava o envio. Teto de 30 OS.
- **Um card por envio**, com todas as OS dentro (leitura minha de "abre card", no singular).
- **Servidor:** `movizap/visita_improdutiva.py` e a rota `POST /api/paineis/operacao/visita-improdutiva`
  (em `rotas_grupo_1012.py`, permissão `PNL_1.1`). Não fala com o Harmonit e não muda a OS.
- **Como o card nasce:** formulário interno `visita-improdutiva` (código `VISITA_IMPRODUTIVA`, migração 162), ligado,
  com destino na "Nova solicitação" do Financeiro. Campos: OS, Cliente, Observação e Solicitante (quem está logado,
  posto pelo servidor). Por ser card de formulário, tem resumo, observações e histórico como os outros.
- **O "Solicitar" do chat interno não lista esse formulário** (`formularios.internos()` o deixa de fora): quem o
  envia é só o botão do Painel operacional.
- **Na coluna do Financeiro** o card fechado mostra o cliente, "Visita Improdutiva" e o resumo
  "OS 17120, 17133 · observação". Aberto, tem os botões do Financeiro, inclusive o "Concluir" de 18/12.

**Provado:** `tests/teste_visita_improdutiva_1812.py` (17), `frontend/src/visita_improdutiva_1812.teste.js` (7) e os
vizinhos (138 no servidor ao todo; `teste_formulario_interno.py` foi ajustado à regra da lista do chat); sonda de
navegador no painel publicado (`~/fpsl_interno/sonda/sonda_vis_1812.cjs`): o botão ao lado do "Mover em grupo", o
modal com duas OS reais do quadro e uma de fora, a trava com texto que não é número, o pedido certo saindo (respondido
pela própria sonda, sem gravar), e um card de teste "Zz" criado pelo módulo, visto na coluna e aberto, e apagado em
seguida. **Nenhum card real foi aberto por mim.**

**Não decidido por ele, feito pela leitura mais simples:** um card para várias OS; o card não tem checklist; o
botão "Enviar para ficha" aparece no card aberto porque ele aparece em todo card de formulário.

## 18/12/2026 — Compras vira aba do Financeiro (migração 163)

Da lista dele de 17/12 (item 30, letra a): *"Compras vira aba do Financeiro, mantendo funcionamento e amarrações"*.
A decisão de 27/11 (Compras como item próprio no menu, sem `aba_de`) foi trocada por ele.

- **Migração 163:** a aba `PNL_1.7` passou de `painel_aba.painel = 'compras'` para `'financeiro'`, como a terceira
  aba (ordem 3). Id, colunas (as 6), cards, rota `/paineis/compras` e permissão não mudaram. O valor `compras`
  continua aceito no CHECK: desfazer é um `UPDATE` de volta.
- **`movizap/telas.py`:** a entrada da `PNL_1.7` ganhou `aba_de: "PNL_1.4"`.
- **Na tela:** quem tem o Financeiro deixa de ver o item "Compras" no menu e entra por uma terceira aba na tira
  (Financeiro · Serviço dos técnicos · Compras), com o Financeiro aceso no menu. **Quem tem Compras e não tem o
  Financeiro** (4 pessoas em 18/12) continua com o item "Compras" no menu e abre a mesma tela, sem tira.
- **Amarrações mantidas:** o formulário `COMPRAS` segue com o rótulo `painel = 'compras'` (o chat interno diz "nasceu
  no painel Compras"), o destino continua sendo a "Nova solicitação" da aba Compras, e o "Registrar compra" segue só
  no card da coluna "Comprado" da `PNL_1.7`. Por isso `paineis.PAINEIS` mantém `compras`: a trava do vocabulário
  passou a exigir que todo painel ativo no banco tenha nome nele, e que a única sobra seja `compras`.
- **Texto que envelheceu e não foi trocado:** o botão "Abrir o painel Compras" da tela Estoque › Compras
  (`telas/estoque/Compras.vue`). O link leva à tela certa; só o nome ficou antigo.

**Provado:** 8 arquivos de teste reescritos para a regra nova (`teste_painel_compras`, `teste_abas_por_painel`,
`teste_painel_contratual`, `teste_menu_grupos`, `teste_paineis`, `teste_compras_no_chat_interno`, `teste_abas`,
`teste_card_anda_ao_finalizar`; cópias anteriores em `/tmp/t163_antes/`) e os 20 arquivos de Compras, abas e das
entregas de hoje: 381 passaram, 1 pulado por falta de dado (`teste_anexo_do_formulario_no_card.py:204`); 7 arquivos
de tela, 60 passaram. Sonda de navegador no painel publicado (`~/fpsl_interno/sonda/sonda_cmp_1812.cjs` com
`usuario_sonda_cmp.py`, dois usuários efêmeros apagados na mesma chamada, nenhuma escrita): o usuário com as três
telas viu o menu só com "Financeiro", a tira com as três abas e a aba Compras com as 6 colunas; o usuário só com
Compras viu o item "Compras" no menu e a tela com as 6 colunas. Sem erro de script. **Não testado com o dono**: a
sonda usa usuário comum (não se cria dono efêmero); o dono vê todas as abas pela mesma regra.

## 18/12/2026 (tarde) — o resto da lista de 17/12 e o perfil de cores (migração 164)

Dele, 18/12: *"faça esses também"* (os itens 30 b, c, d, e, o perfil de cores e a regra nova dos temas) e *"valide, audite e suba"*.
Feito em quatro frentes paralelas, por arquivos que não se cruzam; migração, reinício e publicação pela sessão principal
(`main.py` com três rotas novas, migração 164, restart às 12:30, publicação `1812c`).

**30 (b) Serviço dos técnicos, Movimentação** (`PainelServicoDosTecnicos.vue`, `PagamentoTecnicos.vue`, `pagamento_tecnicos.py`):
- o filtro do card aberto ganhou o seletor "pela Data do serviço / do pedido / da aprovação", com UM par de datas (o do serviço
  continua o padrão). O dia do pedido e o da aprovação vêm do índice por OS (`por_os`); a aprovação sai da última aprovação no log
  de estados do pedido. Com período ativo a caixa diz "N de M no período, pela data X"; OS sem pedido (ou sem aprovação) fica fora e
  a caixa avisa.
- "X" e clique fora em todos os diálogos desta tela e no card aberto da coluna Pagamento técnicos. Se algo se perderia (marcação,
  OS tiradas do preparo, justificativa, recibo, motivo), pergunta "Manter as alterações?": Manter (fecha e guarda), Descartar
  (fecha e apaga), Continuar editando. Sem alteração, fecha direto. Não vale em outras telas.

**30 (c), o resto: card do Financeiro** (`CorpoDoCard.vue`, `paineis.quadro_da_aba` só na PNL_1.4):
- assunto "OS n · TERMO n · tipo"; o termo vem também das OS do mesmo termo (o quadro lia só OS abertas, e a OS financeira já vem
  "Finalizado" do Harmonit: 6 dos 8 cards chegavam sem termo);
- "prazo do aviso dd/mm/aaaa" no lugar da previsão, quando há OS do mesmo termo em 15797 (é a `data_previsao` dela, a mesma do card
  da OP);
- pílulas "Oficina N de M OS" (só as OS operacionais do termo) e "WESO N de M placas ativas"; DataScope só aparece quando houver
  estado medido (hoje nenhum dos 8 termos tem).

**30 (e) Checklist por tipo de card do Financeiro** (migração 164; `checklist_financeiro.py`, `rotas_checklist_fin_1812.py`,
`ChecklistFinanceiroCard.vue` no card aberto, `ChecklistFinanceiroConfig.vue` na aba Checklist de Cards):
- os 4 tipos e os itens do `Checklist de processos.docx`; o tipo é deduzido por palavras do título/tipo da OS e das OS do termo
  (palavras editáveis na aba) e pode ser escolhido à mão no card, valendo sobre a dedução; marca por card; card finalizado trava.
- Visita Improdutiva e Venda de Equipamento ficam sem checklist.

**30 (d) Venda de equipamento** (`venda_equipamento.py`, `rotas_venda_1812.py`, `GerarVenda.vue`, `DialogoDeChamado.vue`):
- Contratual: "Venda lançada" no card de compra pede o PDF da venda (PDF de verdade, até 20 MB), anexa à solicitação, finaliza o
  card e abre o chamado "Compra de equipamento" em Chamados da Operação;
- Operação: nesse chamado, "Gerar Venda" no lugar do "Gerar OS", modal próprio de 4 passos, pelo perfil "Venda" do FPSL atual
  (ponte, lista fechada); a OS nasce em 16487 e abre o card "Venda de Equipamento" na Nova solicitação do Financeiro, ligado ao card
  do Contratual;
- nesse card o "Concluir" vai direto para "Atendimento feito".
- **Depende de gesto dele:** o formulário `compra-de-equipamento` segue DESLIGADO; a migração 166 (tira a opção 5462 do
  administrativo) só se aplica depois de ligar (o script recusou hoje, como esperado: ela só se registra com o formulário ligado).
  O FPSL gera venda de UM item; código sem produto no Harmonit manda para a tela Operações do FPSL.

**Perfil de cores e temas** (`cores.py`, `rotas_cores_1812.py` `GET/PUT /api/eu/cores`, `util/cores.js`, `MinhaConta.vue`,
`fonte.js`, fim do `tokens.css`, `tema.py`, `preferencia.py`):
- o cartão Aparência troca "Fundo do menu / Cor da letra" por 13 perfis prontos (os 8 de 09/12 + Grafite, Areia e três neons),
  a bolinha, a régua Matiz/Intensidade/Claridade, o código da cor, o acabamento Fosco/Brilhante/Neon e o quadro de Legibilidade
  (aparece quando a cor sai do padrão). Letra e tons são calculados para passar 4,5 e o servidor recusa o que não passa (mesma conta
  na tela e no servidor, 40 casos iguais). "Movisat" apaga a escolha: quem não escolheu vê o painel igual a antes.
- tema: a cor pode ser trocada com tema no ar; "Sem tema" e tema escolhido à mão valem até começar a janela do próximo tema, e aí
  volta o automático (vale na leitura, sem reescrever o banco).

**Também:** o botão da tela Estoque › Compras passou a "Abrir Compras no Financeiro"; o checklist do card ficou tolerante a resposta
fora do formato (derrubava o card aberto nos testes).

**Provado:** servidor 604 testes em 34 arquivos (inclui os das quatro frentes, com a 164 aplicada); tela 317 em 35 arquivos;
build com as 13 conferências de CSS; sonda no painel publicado (`sonda_tudo_1812.cjs` e `sonda_cores_1812.cjs`, usuário efêmero,
toda escrita abortada): os 8 cards do Financeiro com assunto e termo, a 17227 com "prazo do aviso 09/03/2027", Oficina e WESO;
o checklist no card aberto (0 de 4, Rescisão); o seletor das três datas e o "Manter as alterações?" no clique fora; os 13 perfis,
a régua, o acabamento e a legibilidade (todas as linhas passam) com o menu mudando na hora; o Contratual abrindo sem erro; os dois
botões da Operação; o texto novo do Estoque. Sem erro de script e sem chamada com erro.
**Não provado em uso real:** nenhuma gravação real de checklist, filtro por pedido/aprovação com pedido de verdade, perfil de cor
salvo, nem venda (o formulário está desligado e não há card de compra).

**18/12, 12:47 (por ordem dele):** formulário `compra-de-equipamento` ligado e migração 166 aplicada (o registro foi reescrito em `VALUES`, a forma que o `aplicar_migracao.py` reconhece; o administrativo ficou com 11 opções, sem a 5462). Link enviado às Anotações dele no chat interno.


## 18/12 (fim da tarde): foto e telas ao vivo, sem F5 (publicação `1812d`)

Pedido dele: *"alterou, muda tudo"*; *"seja no menu lateral, seja Minha conta, seja na foto do chat interno, e também habilite visualizar a foto do perfil quando clicar no ícone"*; *"igual do WhatsApp mesmo, um quadrado com a foto"*; *"no chat com outra pessoa, foto ao lado do nome no topo também"*.

- **Foto num lugar só:** `frontend/src/util/fotos.js` (`fotoDe`, `urlFoto(id)` com `?v=<versão>`). Relê `GET /api/fotos/atendentes` (rota nova no `main.py`, `{versoes: {id: ms}}`, a hora em que o arquivo foi gravado) a cada 60 s com a aba à vista e ao voltar para a aba; quem troca a própria foto relê na hora. A rota da foto responde `Cache-Control: no-cache`. Trava no teste: nenhuma tela monta `/api/atendentes/${id}/foto` por conta própria.
- **Onde:** menu lateral, Início, Minha conta, chat (lista, "Começar conversa", que antes só tinha iniciais, e avatar novo no topo da conversa direta), Cadastro > Atendentes (o `<img src="/api/...">` direto dava 401 e nunca mostrava foto) e Cadastro > Interno.
- **Visualizador:** `componentes/VerFoto.vue`, montado uma vez no `App.vue`. Quadrado 1:1, `object-fit: cover`, nome em cima, fecha no X, no Esc e no clique fora; sem foto não abre. Abre no clique da foto no Início, na Minha conta, no topo da conversa, no Cadastro > Atendentes e no Interno. **Não** abre no menu lateral (o clique continua levando à Minha conta) nem na lista do chat (o clique continua abrindo a conversa): decisão dele pendente.
- **Telas liberadas ao vivo (Karla, FRM_1.1):** `estado/sessao.js` relê `/api/telas` a cada 60 s com a aba à vista e ao voltar para a aba. Antes a lista só vinha no login e no F5: a Karla ganhou a tela às 12:45, já logada desde 12:24, e não via. Revogar também passa a valer em até 1 minuto.
- **Testes:** `fotos_ao_vivo_1812.teste.js` (10) e `telas_ao_vivo_1812.teste.js` (7); na cópia, 41 arquivos / 483 testes; no vivo, os dois novos + `telas_novas` 30/30 e pytest `teste_sem_foto_na_lista_1512`, `teste_auth`, `teste_abas`, `teste_paineis` 97/97.
- **Prova no ar (8008, 1812d), dois usuários efêmeros sem foto:** A sobe a foto, o menu de A muda na hora; B, sem recarregar, vê a foto nova no chat (lista e topo) em 53 s e no Cadastro > Atendentes em 58 s; visualizador 560×560, raio 6 px, cover; A tira a foto e B volta às iniciais. Únicas escritas: POST e DELETE `/api/eu/foto` do próprio A; usuários apagados (restam 0) e a pasta de A removida.
- Backups `*.bak_2026-12-18_foto2`; build anterior em `dist_anterior_1812d`.
- **Decidido por ele em 18/12:** *"não, do menu lateral abre o menu mesmo, tranquilo - está ok já"*. O clique na própria foto no menu lateral continua abrindo a Minha conta, e na lista do chat continua abrindo a conversa. O visualizador fica só onde já está. Não reabrir.

- **18/12, 16:54 — migração 167, dele:** *"remova o item de compra de equipamento do formulario administrativo"* (proposta aprovada: *"pode aplicar a 167 e o ajuste no carregador"*). Saiu do administrativo o que sobrou da Compra depois da 166: o campo "Solicitação de Produto/Serviço" (a lista de equipamentos, `DEAL_UF_CRM_1771949617`), a regra "mostrar quando Tipo = 5462" e a citação na etapa "A solicitação". O campo estava escondido para sempre e era obrigatório, mas sem efeito: o envio ignora campo escondido. `scripts/carregar_formularios.py` tem o mesmo corte (`AJUSTES["ADMINISTRATIVO"]["fora"]` e `REGRAS_FORA`, que tira a regra do bruto do Bitrix sem tocar no `mapa`). Rota pública: 11 campos, 3 regras (só PF/PJ), "A solicitação" com 3 campos. Testes: `teste_rotas_formularios` (trava invertida e teste novo do carregador) e `teste_etapas_dos_formularios` (265 → 264 campos), 239 verdes nos 8 arquivos que leem o carregador. A solicitação 8062 (03/12, a única com 5462) continua legível: tipo "5462" cru e "DEAL_UF_CRM_1771949617 => 5 Cartões RFID", fora da definição. Backups `*.bak_2026-12-18_167`. Sem restart (só dado) e sem publicar tela.

- **18/12, 17:38–17:41 — jornada nova e mensagem de fora do expediente (migrações 168 e 169, publicação `1812e`), dele:** *"ajustar os novos horários de todos: entrada 08h15, saída 18h00; às sextas: 08h15 e 17h30"*; *"está individual a jornada, ajustar lá e na mensagem de fora do expediente e ligar ela para novas conversas"*; *"caso a mensagem sem dono entre fora do expediente, mensagem de fora do expediente; se já tiver dono, chega normalmente para o dono"*.
  - **Jornada (168):** as 10 pessoas ativas, todas antes com segunda a sexta 08:00–18:00, passaram a segunda a quinta 08:15–18:00 e sexta 08:15–17:30 (`dia_semana` 1 a 5, 0 = domingo). Cópia de antes em `atendente_jornada_bak_168` (50 linhas). A régua da jornada só age na borda: mudar às 17:38 de sexta não desconectou ninguém.
  - **Texto (168):** a linha "🕒 08:00 as 18:00;" virou "🕒 Segunda a Quinta: 08h15 às 18h00;" e "🕒 Sexta: 08h15 às 17h30;"; o resto do texto dele ficou igual.
  - **Regra (código, `automacao.fora_do_expediente`):** era o contrário (só conversa COM dono, pela jornada do dono). Agora: conversa SEM dono (nova, na fila) recebe quando NINGUÉM ativo com jornada está no turno (`automacao.equipe_em_expediente`, que usa `operacao.em_jornada_agora`); conversa com dono não recebe (motivo "com dono"), e a mensagem do cliente chega ao dono como sempre. Ficam: uma vez a cada 12 h por conversa, nunca em grupo, só canal de atendimento, sem transferir. A ajuda da tela Geral (CFG_7.1) foi reescrita para a regra nova.
  - **Ligada (169)** depois do código no ar, para não ligar com a regra antiga.
  - **Testes:** `teste_presenca` reescrito na classe `TestFimDeExpediente` (a equipe é simulada, para não depender da hora da suíte), 62 verdes; `teste_horas_uteis` 20; vitest `presenca_2409` + `telas_novas` 29. Às 17:39 o sistema já dava "equipe fora do expediente". Nenhuma conversa nova chegou até o registro: a mensagem ainda não foi vista saindo de verdade.
  - **Não mexido:** a janela fixa do prazo de chamado (`horas_uteis.py`, 08:30–17:00, decisão dele de 11/11) é outra régua.
  - Backups `*.bak_2026-12-18_expediente`; build anterior em `dist_anterior_1812e`.
  - **Borda perdida de 18/12, aplicada às 17:55:** a jornada nova foi gravada às 17:38, depois da saída nova de sexta (17:30), e a régua só age na borda. Às 17:30 a jornada ainda dizia 18:00, e a borda das 18:00 deixou de existir: ninguém sairia sozinho hoje. Por pergunta dele, rodei a mesma `presenca.aplicar_jornada` com a janela (17:29, agora]. Ficaram "Fora do expediente" Aline, Claudia, Erika, Ludmila, Karla e Iago; Rodrigo, Relison e Thiago já estavam. O Iago tinha desmarcado o "sempre online" minutos antes (dele: *"desmarquei o meu e tudo certo"*); com ele ligado, a régua pula o dono, de propósito.

## 🆕 28/12 — Lista de OS em branco, atalhos do Início, toque do chat interno, abas do Hub e pagamento sem Harmonit

- **`OPE_1.1` › Lista (`OsLista.vue`):** nasce em branco e só vai ao servidor no Buscar, no seletor de prazo ou numa visão (dele: *"abre em branco, aguardando dados do filtro"*); o Limpar volta ao branco; o período sugerido é o dia de hoje (*"para evitar clique automático e lotar a base"*); a grade usa a `BarraDeRolagem` dos painéis, grudada no alto.
- **Atalhos do grupo Início (`MenuLateral.vue`):** 3 lugares por pessoa ("Atalho 1/2/3"); o modal anda pela árvore de telas da própria pessoa (`sessao.telas`), fora Início e Configuração; `GET /api/eu/menu` devolve `atalhos`, `PUT /api/eu/menu-atalhos` grava (`preferencia.menu_atalhos`). Teste: `tests/teste_menu_atalhos_2812.py`.
- **Toque do chat interno (`Notificador.vue`, `util/regraToque.js::decidirToqueChat`):** `/api/eu/notificacoes` devolve `chat_nao_lidas`; conta que sobe toca e mostra balão, com o mesmo interruptor, tom e volume do WhatsApp; primeira leitura e chat à vista não tocam.
- **Hub Técnicos (`OPE_2.1`):** permissão `atendimento`, igual à `TEC_1.1`; `TEC_1.1`, `ATD_7.1` e `ORC_1.1` são `aba_de: OPE_2.1` e mostram `telas/operacional/AbasDoHub.vue`. A ponte do FPSL interno só deixa quem tem SÓ o Hub ler `os/por-tecnico` e `os`.
- **Pagamento de técnicos (`PagamentoTecnicos.vue`, `pagamento_tecnicos.py`):** aprovar não exige mais o vínculo com o Harmonit; o cadastro que vale é a ficha do técnico aqui.
- **Publicação:** `sh scripts/publicar_por_troca.sh <sufixo>` (o arquivo está sem permissão de execução). Builds do dia: `dist_anterior_2812a` a `_2812f`.
- ⚠️ `visual_1612.teste.js` falha em 2 casos por causa do botão "Continuar editando" (`botao--fantasma`) de 18/12; já falhava antes de 28/12. **Corrigido em 29/12 (dele: "corrija"):** os dois "Continuar editando" (`PainelServicoDosTecnicos.vue` e `componentes/PagamentoTecnicos.vue`) passaram a `botao--contorno`; `visual_1612.teste.js` 6 de 6; publicado (`dist_anterior_2912b`). A regra "botão de texto sempre tem borda" vale só para essas duas telas; no resto do painel há 132 botões de texto sem borda em 44 arquivos, que são o estilo `botao--fantasma` em uso normal e não foram mexidos.


## 29/12/2026 — a regra da borda dos botões, conferida (dele: "verifique se a regra é essa")

**A regra NÃO é "todo botão de texto tem borda" no painel inteiro.** O que está escrito:

- **25/11 (`06_Conteudo_das_Telas.md`, "os 19 botões da aba 2"):** ação que faz algo = `botao--contorno`; desistir, fechar, limpar = `botao--fantasma` (sem borda); a ação principal do bloco = `botao` puro.
- **16/12 (dele, sobre a aba Serviço dos técnicos):** *"nessa mesma aba tem botões meio tortos, com os cards abertos ou sem bordas"*. Só NESSA aba o botão de texto passou a ter sempre borda; sem borda, só os de ícone. A trava é `visual_1612.teste.js` e lê duas telas: `PainelServicoDosTecnicos.vue` e `componentes/PagamentoTecnicos.vue`.

**Medido em 29/12:** fora dessas duas telas há 132 botões de texto `botao--fantasma` em 44 arquivos (E-mail 27, Caixa de entrada 17, Agendamentos 10, Chat interno 8...). Estão dentro da regra de 25/11 e não foram mexidos. Os dois que quebravam a regra de 16/12 ("Continuar editando", entrados em 18/12 e 28/12) foram corrigidos e publicados em 29/12.

**Para não repetir:** botão novo nessas duas telas nasce `botao--contorno` ou `botao`; e falha conhecida de suíte se corrige na hora, não se anota para depois (esta ficou anotada de 28/12 a 29/12).


## 29/12/2026 — Operacional: selo "histórico" na Lista de OS e Checklist interno com o DataScope

- `telas/operacional/osUtil.js`, função `prazo`: o FPSL interno devolve `prazo: 'historico'` para a OS importada do retrato do Harmonit (2017 a 2024); o selo mostra "histórico", sem cor. Sem isso a OS antiga ainda aberta sairia com o selo verde "no prazo". Cópia: `osUtil.js.bak_2026-12-29_historico`. Publicação `2912c`.
- `telas/operacional/ChecklistInterno.vue`: aba **Lista** (a que abre), com os estilos da Lista de OS (segundo bloco `<style scoped src="./os.css">`). `telas/operacional/OsFicha.vue`: a seção "Checklist do técnico" virou **Checklist interno** e lista os checklists do DataScope da OS. Detalhe em `06_Conteudo_das_Telas.md`, seção de 29/12. Cópias `.bak_2026-12-29_lista`. Publicações `2912d`, `2912e` (nasce em branco) e `2912f` (botão PDF).
- Testes: `src/checklist_lista_2912.teste.js` (5); `operacional_1412.teste.js` segue com 36 (o nome da seção mudou no teste).
- Visto por sonda no painel publicado, só leitura; falta o uso dele (M17).

## 30/12/2026 — OS e Checklist interno ligados um ao outro (publicação `3012a`)

Dele: *"linkar os itens de OS interno e checklist interno do movizap"*.

- **Do checklist para a OS:** o número da OS virou caminho para a própria OS nos quatro lugares em que aparece no `ChecklistInterno.vue` (Lista, checklist do DataScope aberto, aba Respostas e resposta aberta). Só para quem tem a `OPE_1.1`; os outros veem o número como antes. Número só digitado, sem OS ligada, não vira caminho.
- **`/operacional/os?os=17165`** abre aquela OS direto na aba "A OS" (`OrdemDeServico.vue`); só dígitos entram; sem `?os=` a tela abre na Lista, como antes.
- **Da OS para os checklists:** na seção Checklist interno da ficha (`OsFicha.vue`), "Abrir na lista de checklists" leva a `/operacional/checklist?ver=17165`, que abre a Lista já filtrada por aquela OS, em qualquer data. Só para quem tem a `OPE_3.1`. O `?os=` do Checklist interno continua sendo o do checklist técnico.
- **Testes:** `os_checklist_ligados_3012.teste.js` (7). O `operacional_1412.teste.js` simulava `?os=17251` em todas as telas; passou a ter o endereço por teste (`estado.query`) e a sessão simulada ganhou `codigosPermitidos`. Suíte do frontend: 168 arquivos, 1.981 testes.
- **Prova no ar (8008, sonda `fpsl_interno/sonda/sonda_3012lig.cjs`, usuário efêmero):** na Lista o número 17165 é link; o clique abre a OS 17165 na aba "A OS"; da seção Checklist interno o caminho abre a Lista filtrada com 1 linha, da OS; no checklist aberto a OS também é link; sem `?os=` e com `?os=abc` a tela abre na Lista. Nenhum erro de página nem resposta 4xx.
- Cópias `*.bak_2026-12-30_ligar`; build anterior em `dist_anterior_3012a`.

## 31/12/2026 — a pergunta da WESO na oficina da OS (publicação `3112a`)

Dele: *"pode ligar o desligado da weso pela oficina da OS interna somente, mas com a caixa de pergunta tbm ao confirmar, bem como caixa em caso de erro e etc"*.

- **`OsFicha.vue`, seção Equipamentos (oficina):** o botão Desinstalar abre a caixa "Desativar este rastreador na WESO?" com placa, número de série e cliente. Botões: Cancelar (não faz nada), "Não, só desinstalar" e "Sim, desativar". Com a pergunta desligada no FPSL interno (`weso_ligada` falso na ficha) o Desinstalar age direto, como antes.
- **O Sim abre sempre a caixa de resposta** (`role="alertdialog"`): desativado, já estava desativado, ou erro com a frase que o FPSL interno devolveu. No erro há "Tentar de novo", que volta à pergunta sem desinstalar de novo. Nada tenta sozinho.
- **Na linha do equipamento:** selo `WESO: ...` com a última resposta (a frase fica no `title`) e, enquanto não estiver desativado, o botão "Desativar na WESO". Linha desinstalada sem pergunta respondida (OS antiga) não ganha botão.
- **Ordem dos pedidos:** `os/N/equipamento/E/desinstalar` e, só se ele passar, `os/N/equipamento/E/weso` com `{resposta: 'sim' | 'nao'}`.
- **Estilo:** classes `os__weso-*` no `os.css`.
- **Testes:** `os_weso_3112.teste.js` (11, montando a ficha e clicando; 9 de 9 defeitos plantados acusados). Suíte do frontend 1.992 de 1.992.
- **Prova no ar (8008, sonda `fpsl_interno/sonda/sonda_3112weso.cjs`, usuário efêmero):** 14 de 14; os pedidos de escrita foram interceptados pela sonda e nada foi gravado na OS 17253. Falta o uso dele ou da operação (M17).
- Cópias `OsFicha.vue.bak_2026-12-31_weso` e `os.css.bak_2026-12-31_weso`; build anterior em `dist_anterior_3112a`.
