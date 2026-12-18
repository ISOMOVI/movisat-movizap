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
