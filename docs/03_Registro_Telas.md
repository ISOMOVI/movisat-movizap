# 03 — Registro de telas e barra de status

Toda tela do MoviZap tem um **código imutável**. O código é ao mesmo tempo **endereço**, **chave de permissão** e **âncora de auditoria**.

---

## Por que existe

Quando alguém diz "deu erro na tela de cadastro", começa uma investigação. Quando diz **"deu erro na `CAD_1.2`, requisição `a3f9`"**, a investigação já acabou.

```
Objetivo:     achar em segundos o código por trás de qualquer erro relatado
Hoje:         = o objetivo, desde a primeira tela
Por quê:      pedido do usuário em 2026-08-04, no modelo de bloco de notas/Excel
Reavaliar se: — fechado
```

## Formato

```
MOD_a.b[.c]
```

| Parte | Significado |
|---|---|
| `MOD` | módulo — `INI` início · `ATD` atendimento · `EML` e-mail · `CAD` cadastro · `CFG` configuração · `REL` relatório |
| `a` | submódulo |
| `b` | tela |
| `c` | aba dentro da tela (opcional) |

🚨 **O código nunca muda.** Título muda, rota muda, arquivo muda — código não. Se uma tela for aposentada, o código é **aposentado junto**, nunca reaproveitado. Reaproveitar código faz o log antigo mentir.

---

## Grupo e subgrupo do menu (21/10)

🔵 Pedido dele em 19/10: o menu abrindo **em grupos e subgrupos**, que ficam
abertos até clicar de novo, e **Ligações dentro de Atendimento**.

🚨 **O grupo saía do PREFIXO do código até 21/10**, num mapa dentro do
`MenuLateral.vue`. Como o código é imutável por regra deste registro, mover
uma tela de grupo era impossível sem fazer o código mentir. Agora:

| Onde | O que |
|---|---|
| `telas.py` | cada tela pode trazer `grupo` e `subgrupo` |
| `telas.GRUPO_PELO_PREFIXO` | o **fallback**: tela sem `grupo` cai onde caía antes |
| `telas.GRUPOS` | os grupos que **existem**, e os subgrupos de cada um |
| `telas.do_usuario()` | leva os dois campos ao frontend |
| `MenuLateral.vue` | desenha dois níveis e o acordeão |

⚠️ **O fallback não é zelo, é a regressão que ele evita:** sem ele, toda tela
que uma entrega não tocar muda de lugar em silêncio.

🚨 **Grupo sem nenhuma tela visível não é desenhado.** É o que deixa um grupo
existir declarado e nascer vazio (decisão dele) sem mentir na tela. Vale igual
para permissão: quem não tem nenhuma tela do grupo não vê o grupo.

⚠️ **O exemplo mudou em 22/10.** Era "Painéis › Operacional"; o grupo
**Painéis** ganhou a `PNL_1.1` (Operação) e o subgrupo "Operacional" **saiu**
— ele nunca teve tela, e o painel chama-se "Operação". Hoje o grupo declarado
e vazio é o **"E-mail"**, porque o item do e-mail mora dentro de
"Atendimento".

**Agrupar não reordena.** A ordem na tela é a de `TELAS`, e `INI_1.1` é a
primeira de propósito — a rota `/` redireciona para `sessao.telas[0].rota`.

**O acordeão guarda o que está FECHADO**, em `localStorage`
(`movizap_menu_grupos`), por pessoa e por navegador. Guardar os abertos faria
toda tela nova nascer escondida para quem já usa o painel. O grupo da tela
aberta agora nasce aberto mesmo se estiver gravado como fechado, e no menu
compacto não há acordeão: o nome do grupo some por CSS, então os itens
aparecem todos.

---

## Telas — espelho de `movizap/telas.py`

> 🚨 **ESTA TABELA É A ÚNICA.** Até 12/08 este arquivo tinha **duas** tabelas
> de telas — "Registro — Fase 1" e "Telas de hoje" — e elas divergiram em
> silêncio: a primeira dava `admin` a seis telas que o código trata como
> `owner`, e não tinha `EML_1.1`, `INI_1.1` nem `CFG_2.2`. Só a segunda tinha
> teste. Duas tabelas do mesmo fato é uma que vai mentir; o conserto não foi
> corrigir células, foi apagar a cópia.
>
> ⚠️ `teste_telas.py` reprova se um código existir no `telas.py` e não
> aparecer aqui. Foi assim que `INI_1.1` e `EML_1.1` ficaram de fora até 10/08.

| Código | Tela | Rota | Permissão | Fase |
|---|---|---|---|---|
| `INI_1.1` | Início | `/inicio` | `atendimento` | 1 |
| `ATD_1.1` | WhatsApp | `/atendimento` | `atendimento` | 1 |
| `ATD_1.2` | Conversa | `/atendimento/{id}` | `atendimento` | 1 |
| `ATD_1.3` | Fila | `/atendimento/fila` | `equipe` | 1 |
| `ATD_3.1` | Informativos | `/informativos` | `informativos` | 1 |
| `ATD_5.1` | Histórico | `/atendimento/historico` | `equipe` | 1 |
| `ATD_6.1` | Chat interno | `/chat` | `atendimento` | 1 |
| `EML_1.1` | E-mail | `/email` | `atendimento` | 1 |
| `FRM_1.1` | Solicitações | `/solicitacoes` | `owner` | 1 |
| `PNL_1.1` | Operação | `/paineis/operacao` | `owner` | 1 |
| `PNL_1.4` | Financeiro | `/paineis/financeiro` | `owner` | 1 |
| `PNL_1.5` | Contratual | `/paineis/contratual` | `owner` | 1 |
| `PNL_1.6` | Serviço dos técnicos | `/paineis/servico-dos-tecnicos` | `owner` | 1 |
| `PNL_1.7` | Compras | `/paineis/compras` | `owner` | 1 |

### 🚨 `PNL_1.1` mudou de natureza em 29/10 — o card é a OS

Até 28/10 este painel lia **só** `formulario_solicitacao`, e a base tinha **uma**
solicitação: a tela estava tecnicamente certa e praticamente vazia.

🔵 **Decisão D8 dele:** o card é a **OS**, de qualquer origem — *"seja pelo
painel, seja pelo FPSL, seja pelo formulario, seja a mão"*.

O quadro passou a ser a **união de duas fontes**, deduplicada pelo
`numero_ordem`:

1. **as OS do ERP** desde a data matriz, pela ponte do FPSL
   (`GET /api/os/por-situacao`);
2. **as nossas solicitações** que já têm OS — para a OS anterior à data matriz,
   a finalizada com o interruptor ligado, e **a ponte fora do ar**.

| o que | onde |
|---|---|
| a **data matriz** (D9: 24/10/2026, **só o owner muda**) | `config.painel_operacao_desde` · `PUT /api/paineis/operacao/desde` (**403** para quem não é owner) |
| o interruptor **"só as abertas"** | `GET /api/paineis/operacao?so_abertas=0|1`, ligado por padrão |
| as 17 colunas | `movizap/paineis.py` — `SITUACOES` |

🚨 **PONTE FORA DO AR NÃO ESVAZIA O PAINEL**, e a tela **diz**: sem o FPSL o
quadro cai de 10 para 2 cards. Quadro pequeno sem explicação faria o operador
concluir que não há trabalho — e é justo nessa hora que há. É o
`ponte_respondeu` da resposta.

### Mover o card — existe desde 29/10 (Bloco D)

🔵 **Quatro decisões dele, uma frase cada:** *"O card pode ser por arrastar"* ·
*"deve ter o log de quem faz o que SEMPRE"* · *"que tal de caminho proibido é
esse??"* · *"pode mover que tiver acesso a tela, por enquanto somente owner"*.

| peça | como ficou |
|---|---|
| o gesto | **arrastar** o card para a coluna · **e** um `select` das 17 em cada card, porque arrastar não alcança teclado |
| a ordem | 🚨 **LIVRE.** Nada valida transição — nem aqui, nem na ponte, nem o Harmonit. O único recusado é id **fora das 17**, e não por ser proibido: o card ficaria sem coluna |
| quem move | `requer_tela("PNL_1.1")` e **nada além**. Hoje a aba é `owner`, então o alcance é ele; concedida a aba, quem a receber **já move** |
| o log | **toda** passagem em `os_passagem` (migração 083), **inclusive a recusada** |
| a trava de concorrência | a tela manda a situação que **ela** carregou; se o ERP já estiver em outra, a escrita é **recusada** e o painel recarrega |
| `pode_mover` | passou de `False` para **`True`**, e continua sendo a verdade do gesto |

⚠️ **O movimento na tela é otimista e o quadro RECARREGA sempre**, deu certo ou
não: a verdade é o que o ERP confirmou, nunca o que a tela achou que ia
acontecer. A recusa aparece com `role="alert"`.

🚨 **A escrita é a OS INTEIRA** (`SalvarOrdemServico` — o Harmonit não tem
"alterar só a situação"), então a rota lê, remonta, grava, **relê e compara os
40 campos**: diferença fora do `situacaoId` devolve o card para a coluna de
origem.

⚠️ **E a frase que explicava a ausência do gesto não voltou** — ela saiu em
29/10 a pedido dele (*"os comentários tbm devem sumir dali"*) e o quadro
continua sem `porque_nao_move`. Tem trava própria.

### A linha de aviso: três casos de "sem OS", não um

🚨 **Até 29/10 a tela chamava todos de falha** — e ele achou o defeito na tela
minutos depois de ela subir: *"1 sem OS (a escrita no Harmonit falhou)"*, quando
**nada havia falhado**.

| na `solicitacao_os` | significa | a tela escreve |
|---|---|---|
| nenhuma linha | **nunca se tentou** (chamado anterior ao Bloco A, ou formulário que não abre OS) | *"N chamados sem OS, de antes de a abertura ser automática"* |
| linha com `erro` | tentou e **falhou** | *"N OS não abriram em M chamados"* |
| a sobra das duas contas | linha preparada e nunca tentada | *"N sem OS e sem motivo registrado"* |

⚠️ **A terceira frase existe de propósito**: sem ela aquele chamado
desapareceria **entre** as duas outras.

### Os efeitos visuais (do mockup que ele aprovou)

A cor do **catavento** como código de etapa (borda de cima da coluna, borda
esquerda do card), o contador **cheio** com card e **vazado** sem, a **OS na
frente** do card, e sombra com levantada na passagem.

🚨 **A COR NUNCA É O ÚNICO PORTADOR** — regra desta casa, com trava própria: o
**nome da etapa** fica na coluna e o **número da situação** no card.
⚠️ `prefers-reduced-motion` desliga o movimento e **mantém** a sombra.
⚠️ Os **hexes do mockup não entraram**: cada um deles já é um token desta casa,
e duplicá-los quebraria a tela quando o tema mudar.

📘 **O detalhe inteiro, com as 12 decisões dele e a auditoria:**
`docs/16_Pipeline_da_Operacao.md`.
| `CAD_1.1` | Clientes | `/cadastro/clientes` | `cadastro` | 1 |
| `CAD_1.2` | Contatos | `/cadastro/contatos` | `cadastro` | 1 |
| `CAD_2.1` | Atendentes | `/cadastro/atendentes` | `equipe` | 1 |
| `CAD_2.2` | Times | `/cadastro/times` | `equipe` | 1 |
| `REC_1.1` | Resumo (Financeiro) | `/financeiro/resumo` | `owner` | 1 |
| `CAR_1.1` | Contas a Receber | `/financeiro/contas-a-receber` | `owner` | 1 |
| `CAR_1.2` | Gerar Contas a Receber | `/financeiro/contas-a-receber/gerar` | `owner` | 1 |
| `COB_1.1` | Cobrança | `/financeiro/cobranca` | `owner` | 1 |
| `FIN_1.1` | Conferência de Fechamento | `/financeiro/conferencia` | `owner` | 1 |
| `COB_2.1` | Regras de Cobrança | `/financeiro/regras-de-cobranca` | `owner` | 1 |
| `FIN_3.1` | Gastos | `/financeiro/gastos` | `owner` | 1 |
| `CTR_2.1` | Resumo (Contratual) | `/contratual/resumo` | `owner` | 1 |
| `CTR_1.1` | Gestão de Contratos | `/contratual/gestao` | `owner` | 1 |
| `CTR_2.2` | Movimentação | `/contratual/movimentacao` | `owner` | 1 |
| `CTR_2.3` | Auditoria de Contratos | `/contratual/auditoria` | `owner` | 1 |
| `CAD_3.1` | Resumo (Cadastro) | `/cadastro/resumo` | `owner` | 1 |
| `CAD_3.2` | Empresas e Pessoas | `/cadastro/empresas` | `owner` | 1 |
| `CAD_3.3` | Parceiros | `/cadastro/parceiros` | `owner` | 1 |
| `CAD_3.4` | Interno | `/cadastro/interno` | `owner` | 1 |
| `CAD_3.5` | Catálogo | `/cadastro/catalogo` | `owner` | 1 |
| `OPE_1.1` | Ordem de serviço | `/operacional/os` | `owner` | 1 |
| `OPE_2.1` | Hub Técnicos | `/operacional/tecnicos` | `owner` | 1 |
| `OPE_3.1` | Checklist interno | `/operacional/checklist` | `owner` | 1 |
| `EST_1.1` | Resumo (Estoque) | `/estoque/resumo` | `owner` | 1 |
| `EST_1.2` | Compras (Estoque) | `/estoque/compras` | `owner` | 1 |
| `EST_1.3` | Inventário (Estoque) | `/estoque/inventario` | `owner` | 1 |
| `EST_1.4` | Base tecnológica (Estoque) | `/estoque/base` | `owner` | 1 |
| `EST_1.5` | Relatórios (Estoque) | `/estoque/relatorios` | `owner` | 1 |
| `CFG_0.1` | Configurações | `/config` | `atendimento` | 1 |
| `CFG_1.1` | Canais | `/config/canais` | `owner` | 1 |
| `CFG_2.1` | IA — prompt | `/config/ia/prompt` | `owner` | 1 |
| `CFG_3.1` | Sincronização | `/config/sync` | `owner` | 1 |
| `CFG_4.1` | Classificações | `/config/classificacoes` | `owner` | 1 |
| `CFG_5.1` | Automação por tipo | `/config/automacao` | `owner` | 1 |
| `CFG_6.1` | Atalhos de teclado | `/config/atalhos` | `owner` | 1 |
| `CFG_7.1` | Geral | `/config/geral` | `owner` | 1 |
| `CFG_8.1` | Eventos do WhatsApp | `/config/eventos` | `owner` | 1 |
| `CFG_9.1` | Registro de telas | `/config/telas` | `owner` | 1 |
| `CFG_10.1` | Minha conta | `/config/minha-conta` | `atendimento` | 1 |
| `CFG_11.1` | Notificações | `/config/notificacoes` | `atendimento` | 1 |
| `CFG_12.1` | Mensagens rápidas | `/config/mensagens-rapidas` | `atendimento` | 1 |
| `CFG_2.2` | IA — analytics | `/config/ia/analytics` | `owner` | 2 |
| `LIG_1.1` | Ligações | `/ligacoes` | `atendimento` | 1 |
| `ATD_7.1` | Agendamentos | `/agendamentos` | `atendimento` | 1 |
| `ORC_1.1` | Orçamentos | `/orcamentos` | `atendimento` | 1 |
| `CFG_13.1` | Orçamento (numeração) | `/config/orcamento` | `owner` | 1 |
| `CFG_14.1` | Vínculo dos técnicos | `/config/vinculo-tecnicos` | `owner` | 1 |
| `CFG_15.1` | Permissão dos painéis | `/config/permissao-paineis` | `owner` | 1 |
| `CFG_17.1` | Checklist de Cards | `/config/checklist-de-cards` | `owner` | 1 |
| `CFG_16.1` | Disparos Operação | `/config/disparos-operacao` | `owner` | 1 |
| `TEC_1.1` | Técnicos | `/tecnicos` | `atendimento` | 1 |
| `TEC_1.2` | Credenciamento de técnicos | `/tecnicos/credenciar` | `atendimento` | 1 |
| `REL_1.1` | Relatórios | `/relatorios` | `owner` | 3 |

🚨 **AS SEIS TELAS `CFG_*` SÃO ABAS DA `CFG_0.1` DESDE 27/08** (decisão do
usuário). Elas continuam **existindo** — código, rota e permissão próprios, e
link antigo continua abrindo. O que mudou é que deixaram de ser item de menu:
o registro marca `"aba_de": "CFG_0.1"` e o `MenuLateral` pula quem tem esse
campo, do mesmo jeito que já pulava rota com parâmetro.

⚠️ **`aba_de` É APRESENTAÇÃO, NÃO PERMISSÃO.** As telas-aba continuam sendo
devolvidas por `do_usuario()`, e têm de continuar: a guarda de rota do frontend
usa `sessao.telas` para saber o que este usuário pode abrir. Tirá-las de lá
barraria `/config/canais` para o próprio owner.

🚨 **A `CFG_0.1` PASSOU A `atendimento` EM 22/09, E ISSO NÃO CONCEDE NADA.**
Cada aba mantém a permissão dela e o `Configuracoes.vue` só desenha as que
`sessao.telas` traz: o owner vê dez abas, o atendente vê **uma** — Minha conta.
A casca é casca.

🔵 **ATALHOS (`CFG_6.1`) PASSOU A `owner` EM 24/09**, decisão dele: *"pode
exibir a atalhos somente para o owner tbm"*. Até ali o atendente via duas abas.
🚨 **O Enter não foi junto.** `GET /api/eu/atalhos` (de onde Caixa de entrada,
Chat interno e E-mail leem o `enviar_com_enter`) e `PUT /api/eu/enviar-com-enter`
(o interruptor da Minha conta) saíram da `CFG_6.1` para `get_usuario` —
presas a ela, dariam 403 ao atendente e as três telas cairiam no Enter
desligado em silêncio. Ligar atalhos e trocar teclas continuam presos à tela.
Teste: `TestPortaDoConfig.test_enter_nao_depende_da_tela_de_atalhos`.

⚠️ **ERA UMA PORTA TRANCADA, e ninguém tinha visto.** `CFG_6.1` e `CFG_10.1`
nasceram `atendimento` de propósito (*"cada um mexe em SI MESMO"*), mas têm
`aba_de` — e o `MenuLateral` pula quem tem `aba_de`. Sem item de menu, e com o
`/config` em `owner`, as duas telas PESSOAIS não tinham entrada nenhuma: só
digitando a URL. Medido em 22/09: **9 dos 10 atendentes ativos** sem acesso, e a
tabela `preferencia_atendente` com **uma linha só**, a do owner. Foi o que fez
"nasce desligada, quem quiser liga" nunca ter sido uma escolha de verdade.

🚨 **`do_usuario()` PRECISOU DE UMA LINHA.** Ela monta a resposta à mão, com
quatro campos; um campo novo no registro não chegava ao frontend sozinho —
falha calada, menu igual, suíte verde. Achado validando antes de escrever.

⚠️ **A POSIÇÃO DA `CFG_0.1` NA LISTA NÃO É ESTÉTICA.** A rota `/` do frontend
manda para `sessao.telas[0].rota`: a primeira tela do registro é a tela de
entrada de todo login. Por isso ela entra no bloco das CFG, e a `INI_1.1`
continua sendo a primeira.

## O ícone de cada tela, e o ícone da ajuda

O campo **`icone`** deste registro é o que o menu desenha, e ele é **a fonte
única**: o `MenuLateral` não escolhe ícone, ele desenha o que vem daqui.

| Módulo | Ícone | Onde |
|---|---|---|
| `INI_1.1` Início | `bi-house` | menu |
| `EML_1.1` E-mail | `bi-envelope` | menu |
| `ATD_1.1` WhatsApp | `bi-chat-dots` | menu |
| `ATD_1.2` Conversa | `bi-chat-text` | fora do menu (rota com parâmetro) |
| `ATD_1.3` Fila | `bi-list-ol` | menu |
| `ATD_5.1` Histórico | `bi-clock-history` | menu |
| `ATD_6.1` Chat interno | `bi-chat-left-dots` | menu |
| `LIG_1.1` Ligações | `bi-telephone` | menu |
| `ATD_7.1` Agendamentos | `bi-calendar-check` | menu |
| `ORC_1.1` Orçamentos | `bi-receipt-cutoff` | menu |
| `CFG_13.1` Orçamento | `bi-receipt` | aba |
| `CFG_14.1` Vínculo dos técnicos | `bi-person-vcard` | aba |
| `CFG_15.1` Permissão dos painéis | `bi-shield-lock` | aba |
| `CFG_17.1` Checklist de Cards | `bi-list-check` | aba |
| `CFG_16.1` Disparos Operação | `bi-send` | aba |
| `TEC_1.1` Técnicos | `bi-person-badge` | menu |
| `TEC_1.2` Credenciamento de técnicos | `bi-patch-check` | aba (sem tela própria) |
| `ATD_3.1` Informativos | `bi-megaphone` | menu |
| `FRM_1.1` Solicitações | `bi-ui-checks` | menu |
| `PNL_1.1` Operação | `bi-kanban` | menu (grupo Painéis) |
| `PNL_1.4` Financeiro | `bi-cash-coin` | menu (grupo Painéis) |
| `PNL_1.5` Contratual | `bi-file-earmark-text` | menu (grupo Painéis) |
| `PNL_1.6` Serviço dos técnicos | `bi-cash-coin` | menu (grupo Painéis) |
| `PNL_1.2` Pós-venda | `bi-clipboard-check` | menu (grupo Painéis) |
| `PNL_1.3` Pós-venda | `bi-clipboard-check` | **sem item** — tem `aba_de` |
| `PNL_1.7` Compras | `bi-cart` | menu (grupo Painéis) |
| `CAD_1.1` Clientes | `bi-building` | menu |
| `CAD_1.2` Contatos | `bi-person-lines-fill` | menu |
| `CAD_2.1` Atendentes | `bi-people` | menu |
| `CAD_2.2` Times | `bi-diagram-2` | menu |
| `REC_1.1` Resumo (Financeiro) | `bi-graph-up` | menu (migrada do FPSL, 09/12) |
| `CAR_1.1` Contas a Receber | `bi-receipt` | menu (migrada do FPSL, 09/12) |
| `CAR_1.2` Gerar Contas a Receber | `bi-file-earmark-plus` | menu (migrada do FPSL, 09/12) |
| `COB_1.1` Cobrança | `bi-cash-stack` | menu (migrada do FPSL, 09/12) |
| `FIN_1.1` Conferência de Fechamento | `bi-clipboard-check` | menu (migrada do FPSL, 09/12) |
| `COB_2.1` Regras de Cobrança | `bi-bell` | menu (09/12, nova) |
| `FIN_3.1` Gastos | `bi-wallet2` | menu (09/12, nova) |
| `CTR_2.1` Resumo (Contratual) | `bi-graph-up` | menu (migrada do FPSL, 09/12) |
| `CTR_1.1` Gestão de Contratos | `bi-file-earmark-text` | menu (migrada do FPSL, 09/12) |
| `CTR_2.2` Movimentação | `bi-arrow-left-right` | menu (migrada do FPSL, 09/12) |
| `CTR_2.3` Auditoria de Contratos | `bi-search` | menu (migrada do FPSL, 09/12) |
| `CAD_3.1` Resumo (Cadastro) | `bi-graph-up` | menu (migrada do FPSL, 09/12) |
| `CAD_3.2` Empresas e Pessoas | `bi-buildings` | menu (migrada do FPSL, 09/12) |
| `CAD_3.3` Parceiros | `bi-person-badge` | menu (migrada do FPSL, 09/12) |
| `CAD_3.4` Interno | `bi-house-gear` | menu (migrada do FPSL, 09/12) |
| `CAD_3.5` Catálogo | `bi-collection` | menu (10/12, nova) |
| `OPE_1.1` Ordem de serviço | `bi-clipboard-check` | menu (14/12, nova) |
| `OPE_2.1` Hub Técnicos | `bi-person-gear` | menu (14/12, nova) |
| `OPE_3.1` Checklist interno | `bi-card-checklist` | menu (14/12, nova) |
| `EST_1.1` Resumo (Estoque) | `bi-box-seam` | menu (09/12, nova) |
| `EST_1.2` Compras (Estoque) | `bi-cart-plus` | menu (09/12, nova) |
| `EST_1.3` Inventário (Estoque) | `bi-clipboard-data` | menu (09/12, nova) |
| `EST_1.4` Base tecnológica (Estoque) | `bi-cpu` | menu (09/12, nova) |
| `EST_1.5` Relatórios (Estoque) | `bi-bar-chart` | menu (09/12, nova) |
| `CFG_0.1` Configurações | `bi-sliders` | menu |
| `CFG_1.1` Canais | `bi-whatsapp` | aba |
| `CFG_2.1` IA — prompt | `bi-robot` | aba |
| `CFG_3.1` Sincronização | `bi-arrow-repeat` | aba |
| `CFG_4.1` Classificações | `bi-tags` | aba |
| `CFG_5.1` Automação por tipo | `bi-robot` | aba |
| `CFG_6.1` Atalhos de teclado | `bi-keyboard` | aba |
| `CFG_7.1` Geral | `bi-sliders` | aba |
| `CFG_8.1` Eventos do WhatsApp | `bi-broadcast` | aba |
| `CFG_9.1` Registro de telas | `bi-list-check` | aba |
| `CFG_10.1` Minha conta | `bi-person-circle` | aba |
| `CFG_11.1` Notificações | `bi-bell` | aba |
| `CFG_12.1` Mensagens rápidas | `bi-lightning` | aba |

### `bi-question-circle` — a ajuda da tela (27/08)

Pedido dele: *"as abas tem textos explicativos do que as telas são, o que
fazem e o que falta... transforme em balões ícones apenas, se passar mouse
aparece os textos"*.

**O texto explicativo do cabeçalho virou um ícone** em **15 telas**, com o
componente `componentes/AjudaDaTela.vue`.

🚨 **ERAM 15 E EU ENTREGUEI 13 (corrigido em 28/08).** A varredura de 27/08
procurou a FORMA da marcação — `<h1>Título</h1>` seguido de
`<p class="apagado pequeno">` — e não o alcance do pedido. Ficaram de fora
exatamente as duas telas de prioridade: o **E-mail**, cujo `<h1>` tem
`class="tela__titulo"` e por isso não casou com o padrão, e a **Caixa de
entrada**, cujo texto não estava no cabeçalho e sim dentro do campo de busca
(`campo__ajuda`). Ele cobrou: *"notei que as mensagens que ficam aparecendo
ainda estão pelo sistema todo, e já pedi ocultação dela"*.

⚠️ **A TRAVA QUE ISSO DEIXA:** demanda de varredura ("em todas as telas",
"pelo sistema") começa por uma **lista nominal de telas**, escrita antes de
mexer em código e conferida uma a uma — nunca por padrão de marcação. E as
telas de prioridade entram primeiro, não por último. **O ícone é sempre o mesmo** —
`bi-question-circle` — e é convenção, não escolha por tela: um símbolo
diferente em cada lugar obrigaria a reaprender o que ele faz.

🚨 **O TEXTO NÃO SE PERDE, ELE SE RECOLHE.** Continua no fonte, no DOM e
legível por leitor de tela; some só da vista de quem já sabe o que a tela faz.
Esconder informação atrás de um ícone que não a devolve seria trocar um
problema por outro.

⚠️ **ABRE NO HOVER E NO FOCO.** Só no hover, quem usa teclado e quem usa toque
nunca leriam o texto — é o mesmo defeito que as ações do balão tiveram até
27/08, e que custou uma auditoria.

⚠️ **`visibility`, não `display: none`.** Com `display:none` o conteúdo sai da
árvore e alguns leitores de tela deixam de anunciá-lo — e foi exatamente o
`display:none` que tirou as ações do balão do alcance do teclado.

⚠️ **As telas sem cabeçalho padrão ficaram de fora**, e é correto: Caixa de
entrada, Chat interno, E-mail, Configurações, Início e as auxiliares não têm o
parágrafo explicativo que este ícone substitui.

🚨 **TODA CONFIGURAÇÃO É `owner`, E ISSO É DECISÃO, NÃO DESCUIDO.** A tabela
antiga dizia `admin` em seis dessas linhas. Quem lesse criaria um perfil
`admin` esperando que ele configurasse Canais ou Sincronização, e levaria 403
sem entender: `pode_acessar` devolve **False** para tela `owner` a menos que a
pessoa seja o owner. Em 12/08 o perfil `admin` saiu do vocabulário — ver
"Perfis" abaixo.

## Abas e componentes

Não entram no `telas.py`: **não têm rota nem permissão próprias**, e o
`telas.py` é o registro das rotas — é ele que gera menu e resolve permissão.
Herdam a permissão da tela que os hospeda. **Não é drift.**

Continuam valendo como âncora de auditoria: o log grava `CAD_1.2.2` quando o
erro foi na aba de telefones, e é isso que se procura.

| Código | O quê | Dentro de |
|---|---|---|
| `CAD_1.2.1` | Contato — dados | `CAD_1.2` |
| `CAD_1.2.2` | Contato — telefones | `CAD_1.2` |
| `CAD_1.2.3` | Contato — papéis | `CAD_1.2` |
| — | Gaveta do contato (painel lateral) | `ATD_1.2` — **sem código próprio** |

⚠️ **A gaveta que existe hoje NÃO é a `ATD_2.1`.** Ela abre por botão dentro da
conversa e mostra o que o Harmonit e o Bitrix sabem do número. A `ATD_2.1` é
outra coisa, ainda não construída: a ficha do cliente **consultando o FPSL** —
é o que o próprio texto da tela vazia promete. Até 12/08 a `ATD_2.1` aparecia
nesta tabela como se fosse a gaveta, contradizendo o `docs/10`, que dizia que a
gaveta está "fora do registro". Eram duas coisas com um nome só.

**Reservados, não implementar agora:**
`ATD_2.1` Ficha do cliente com FPSL · `CFG_2.2` IA — analytics · `REL_1.1` Relatórios

🚨 **`ATD_3.1` SAIU DA RESERVA EM 2026-08-07** e subiu para a Fase 1.
Decisão do usuário: *"o informativo é o que vai enviar, sem resposta de
cliente"*. O chip foi pareado no mesmo dia e o canal já entrega (TESTE
BOT com `DELIVERY_ACK` em 2 s).

⚠️ **É a única tela do sistema que alcança cliente de verdade EM LOTE**, e
o canal é irreversível. Por isso a permissão dela é `informativos`, que
**não está em nenhum perfil** além do owner: disparo em massa não é coisa
que se libera por padrão. Para dar a alguém, é acrescentar `informativos`
ao perfil em `telas.PERFIS` — decisão consciente, não efeito colateral.

⚠️ **Por que o chat é `ATD_6.1` e não cabe dentro de `ATD_1`.** Acrescentado
em 12/08. O submódulo `ATD_1` é atendimento a **cliente** — caixa, conversa,
fila. O chat interno é outro assunto: conversa entre atendentes, que nunca sai
para o WhatsApp. Pendurá-lo em `ATD_1` faria o log de auditoria misturar
"falou com cliente" e "falou com colega", que é justamente o que se quer poder
distinguir. Submódulo próprio custa três dígitos.

⚠️ **Por que o Histórico é `ATD_5.1` e não `ATD_2.2`.** Acrescentado em
2026-08-06. O submódulo `ATD_2` é a ficha do contato, e `ATD_3`/`ATD_4` já
estão reservados acima. Poderia ter virado `ATD_2.2`, mas ficaria pendurado no
submódulo da ficha, com quem não tem parentesco nenhum. Histórico é assunto
próprio, então ganha submódulo próprio. **Custo: nenhum — são três dígitos.**

⚠️ **Contagem de linhas não serve como reconciliação.** Até 12/08 este trecho
dizia "a tabela tem 17 linhas e o `telas.py` tem 13 de Fase 1 — a diferença são
`ATD_2.1` e as três abas". A conta estava errada e ninguém percebeu, porque
número em prosa não tem teste. A separação agora é estrutural: **tela** e
**aba/componente** são duas tabelas diferentes, e só a primeira é espelho do
`telas.py`. Quem quiser conferir roda `teste_telas.py`, não conta linha.

---

## Fonte única

Espelha o `abas.py` do MoviServer, sem desvio:

```
telas.py  →  código · título · rota · arquivo · permissão · fase · ativo
```

- **Tela que não está no registro não existe.** Rota sem código registrado não sobe.
- A **navegação** é gerada do registro — menu não se escreve à mão.
- A **permissão** vem do registro: `requer_tela("CAD_1.2")` como dependency da rota. A permissão vive no backend, nunca no `localStorage`.
- O **log de auditoria** grava o código, não a URL. URL muda; código não.
- Conta nova nasce **sem nenhuma tela**: falha fechado.

---

## 🚨 Mexeu na tela? Atualiza o registro NO MESMO COMMIT

Regra pedida pelo usuário em 2026-08-05, e a mais fácil de esquecer.

Mudou **rota, título, ícone, permissão ou fase** de uma tela, o
`movizap/telas.py` muda junto — não no dia seguinte, não "depois que
estabilizar". No mesmo commit.

**Por que isto não é burocracia:**

| Se o registro desatualizar | O que quebra |
|---|---|
| rota mudou, registro não | o menu leva ao **lugar errado** — e o frontend desenha o que vem, então ele obedece o registro errado sem reclamar |
| permissão mudou, registro não | alguém enxerga o que não devia, ou perde acesso sem motivo aparente |
| título mudou, registro não | o log de auditoria descreve uma tela que **já não é aquela** |
| tela saiu, código reaproveitado | 🚨 **o log antigo passa a mentir** — aponta para uma tela que nunca visitou |

**Código aposentado nunca volta.** Tela removida deixa o código queimado para
sempre; a próxima usa número novo. É barato: são três dígitos.

**Como conferir:** `CFG_9.1` mostra o registro inteiro, e
`tests/teste_telas.py` reprova código duplicado, rota duplicada e permissão
vazando. Se o teste passar e a tela estiver errada, é porque o registro
mentiu junto — por isso a atualização é no mesmo commit, não depois.

---

## Barra de status

Fixa no rodapé de **toda** tela principal. Modelo mental: barra do Excel / bloco de notas.

```
┌──────────────────────────────────────────────────────────────────────┐
│ Iago Santos · sessão 01:47 · 04/08/2026 14:52 · CAD_1.2 · req a3f9  │
└──────────────────────────────────────────────────────────────────────┘
```

| Campo | Fonte |
|---|---|
| Usuário logado | sessão |
| Duração da sessão | relógio do cliente, desde o login |
| Data e hora | fuso do usuário |
| **Código da tela** | registro |
| **Id da requisição** | gerado no backend a cada requisição, ecoado no header e no log |

**Por que o id da requisição:** no erro, o que se procura no log não é a tela — é *aquela* requisição. Com o código você acha o arquivo; com o id você acha a linha.

⚠️ A barra faz parte do sistema de design desde a primeira tela. Pregada por cima depois, fica com cara de remendo.

---

## Perfis

| Perfil | Permissões | Telas na prática |
|---|---|---|
| `owner` | todas | tudo, inclusive o que é exclusivo do owner |
| `admin` | `atendimento` `equipe` | as de `atendimento` + `ATD_1.3` `ATD_5.1` `CAD_2.1` `CAD_2.2` `TEC_1.2` (as cinco de `equipe` -- a `FRM_1.1` saiu em 11/11, por decisao dele: *"deixe exclusiva ao owner mesmo assim"*); no `/config`, só `CFG_10.1`, `CFG_11.1` e `CFG_12.1` (25/09: *"Owner e admin criam"* os Padrões e Formulários) |
| `atendimento` | `atendimento` | `INI_1.1` `ATD_1.*` `ATD_6.1` `ATD_7.1` `LIG_1.1` `ORC_1.1` `TEC_1.1` `EML_1.1` `CFG_0.1` › `CFG_10.1` `CFG_11.1` `CFG_12.1` |
| `cadastro` | `cadastro` | `CAD_1.1` `CAD_1.2` |

Perfil é conjunto de **permissões**, e a permissão de cada tela vem do registro.
**Não existe permissão escrita fora dele.**

🚨 **`admin` SAIU DO VOCABULÁRIO EM 12/08.** Ele existia como perfil e como
permissão, e destravava exatamente duas telas — `CFG_2.2` (Fase 2) e `REL_1.1`
(Fase 3) —, **nenhuma das quais existe**. Na prática, um `admin` tinha o mesmo
alcance de quem tem `atendimento` + `cadastro`, e a doc prometia que ele
configuraria Canais e Sincronização, o que o código nunca permitiu. Ninguém
usava: a base tinha 1 `owner` e 3 `atendimento`.

Decisão do usuário no mesmo dia: **owner é o único administrador, e não nascem
mais owners.** As duas telas futuras passaram a `owner`, o perfil saiu de
`telas.PERFIS` e o `CHECK` da coluna `atendente.perfil` perdeu o valor
(migração 024).

🔵 **`admin` VOLTOU EM 24/09, COM OUTRO ALCANCE.** Decisão dele: *"o perfil
admin deve possuir exibição de telas de atendimento + Times + Atendentes +
Configurações > Minha conta, apenas"*. Não é o admin de 12/08: destrava a
permissão nova `equipe` (Times e Atendentes, antes `owner`) e nada de
`cadastro`. Migração 051 devolve o valor ao `CHECK`.

🚨 **O OWNER CONTINUA ÚNICO, e a trava não é a tela.** A conta do owner passa
de mão trocando o e-mail dela; um admin que editasse a linha do owner viraria
owner. Por isso, em `main.py`: `_so_owner_mexe_no_owner` (dados, senha,
jornada, desligar) e `_so_owner_da_admin` (só o owner cria, promove ou rebaixa
admin). As duas travas são 🟡 minhas, não pedido dele.
⚠️ Ainda em 24/09 ele pediu que o admin pudesse dar admin (*"do Admin permite
tem todos menos owner"*). A remoção da segunda trava foi barrada pelo
classificador de permissões da sessão, e **ele decidiu mantê-la** (*"1 mantem,
admin não vira owner"*): o admin não dá admin.

⚠️ **`informativos` não está em nenhum perfil**, de propósito — só o owner
alcança a `ATD_3.1`. Disparo em massa não se libera por padrão; para dar a
alguém, acrescenta-se `informativos` ao perfil em `telas.PERFIS`, como decisão
consciente.

---

## Códigos aposentados

🚨 **Nunca reaproveitados** — reusar faria o log antigo mentir.

- `ATD_4.1` — era o e-mail dentro do módulo de atendimento. Aposentado em 10/08: o usuário decidiu que e-mail **jamais** se mistura com WhatsApp, e ele virou `EML_1.1`, módulo próprio. A tela nunca existiu, então nada foi logado com ele.

## 21/10, terceira volta — `CFG_14.1`, a aba que fecha uma porta trancada

🟡 **Ponta 4 do plano de Agendamentos, e sugestão minha, não pedido dele.**
A rota `/api/tecnicos-harmonit/pendencias` entrou no ar em 21/10 **sem tela
nenhuma**: o dado existia e ninguém o via. A alternativa honesta era tirar a
rota.

| O que | Onde |
|---|---|
| a tela | `frontend/src/telas/VinculoTecnicos.vue` |
| a aba | `CFG_14.1`, `aba_de: CFG_0.1`, **só owner**, entre Sincronização e Orçamento |
| a rota de dados | `GET /api/tecnicos-harmonit/pendencias` |

⚠️ **A permissão dessa rota mudou de `CFG_7.1` para `CFG_14.1`**: a permissão
de uma rota é a da tela que a consome, e `CFG_7.1` é a Geral, que pode estar
concedida a quem não tem esta aba. O owner enxerga as duas, então ninguém
perdeu acesso.

🚨 **SÓ LEITURA.** Ela mostra os três buracos de cadastro e **não conserta
nada** — 🔵 a conclusão é dele, de 21/10: *"nenhuma regra resolve, é trabalho
de cadastro"*. Quem vincula à mão continua sendo a ficha do contato, na
conversa.


## 🚨 Rotas que exigem OWNER mesmo dentro de uma aba aberta a todos (26/10)

A permissão da tela **não é sempre a permissão de tudo o que se faz nela**. Há
caso em que a aba é aberta e **uma ação dentro dela não é**, e isto fica
registrado aqui porque é neste documento que alguém procura *"quem pode o
quê"*.

| rota | tela | permissão da tela | quem pode | por quê |
|---|---|---|---|---|
| `PUT /api/ligacoes/agentes/{agente_id}/pastas` | `LIG_1.1` | `atendimento` | **owner** | O campo manda um programa no computador de outra pessoa **ler uma pasta e subir o conteúdo**. A aba é `atendimento` por decisão dele de 15/10 (*"pode exibir a aba para todos"*) — e *"todo atendente vê a aba"* não pode virar *"todo atendente aponta o agente do colega para onde quiser"*. **Ver** continua aberto; **escrever** o caminho, não. |

⚠️ **A trava mora na rota, não na tela:** ela usa `auth.get_usuario` e confere
`usuario.get("owner")` por dentro, em vez de `requer_tela("LIG_1.1")` — que é o
que o resto da aba usa. Um teste prende isso
(`tests/teste_pasta_agente.py::test_a_rota_NAO_usa_a_permissao_da_aba`), porque
trocar a guarda por `requer_tela` abriria a ação para todo atendente **sem
mudar uma linha da tela**.

## 04/11 — `TEC_1.1` e `TEC_1.2`: a ficha do técnico e a chave da escrita

🔵 Pedido dele: *"no Movizap, abaixo de 'orçamentos' vamos propor uma tela CRUD
dos tecnicos (...) mas vamos, nessa aba ter uma ficha de cada 1. como no
formulario de credenciamento (...) Dai o cadastro do tecnico e validação dele
passará por essa tela."*

| o quê | onde |
|---|---|
| a tela | `TEC_1.1`, `/tecnicos`, permissão `atendimento`, grupo **Cadastro › Operação** desde 09/12 (era Atendimento), logo depois da `ORC_1.1` |
| a chave da escrita | `TEC_1.2`, `aba_de: TEC_1.1`, permissão **`equipe`** — que é exatamente owner + admin |
| módulo novo | `TEC`, registrado em `GRUPO_PELO_PREFIXO` e em `tests/teste_telas.py` |

🚨 **DUAS TELAS PARA UMA, E O MOTIVO É A DECISÃO DELE:** *"Ler todo atendente,
escrever owner e admin."* O registro tem um campo `permissao` por tela, então a
leitura e a escrita precisam de dois códigos. A `TEC_1.2` não desenha tela
nenhuma: o que ela faz é dar um código para as rotas de gravar ficha, preço e
credenciamento exigirem.

⚠️ **MAS ELA TEM ROTA NO FRONTEND**, `/tecnicos/credenciar`, que **redireciona**
para `/tecnicos`. Isto foi achado pela suíte (`teste_router.py`) e não é
formalidade: `aba_de` esconde do menu e **não** impede alguém de chegar pelo
endereço, e tela do registro sem rota leva a *"não encontrada"* — o defeito que
a `ATD_5.1` teve em 06/08.

É a mesma régua da `CFG_4.1` (a LISTA de classificações é `ATD_1.2`, o cadastro
é `CFG_4.1`), que existe porque, até 23/09, exigir a permissão de configuração
para ler derrubava a tela de quem atende.

⚠️ **E NÃO É UMA PORTA TRANCADA** (`M10`): a `TEC_1.1` é `atendimento` e abre
para todos. O que falta a quem não tem a `TEC_1.2` são os **botões**, e a tela
diz em texto o que acontece — não quem decidiu.

⚠️ **E A FICHA TEM CAMINHO PRÓPRIO DESDE A SEGUNDA VOLTA DE 04/11:**
`/tecnicos/ficha/:contatoId`, com `meta.codigo` = **`TEC_1.1`**. Não é tela
nova, é a mesma em outro caminho — por isso não há entrada nova no registro.
O `name` da rota (`tecnico-ficha`) de propósito **não** segue o padrão
`XXX_N.N`, para não ser lido como código de tela por quem compara os dois lados.

⚠️ **EFEITO COLATERAL, DITO ONDE SE VÊ:** `equipe` passa a significar três
coisas (Times/Atendentes, Fila/Histórico/Solicitações e agora preço de
técnico). Hoje é o mesmo conjunto de pessoas; separar é decisão dele, e aí nasce
permissão própria.

### 🔵 05/11 — `PNL_1.2` e `PNL_1.3`: as duas abas do Pós-venda

| código | título | rota | permissão | fase |
|---|---|---|---|---|
| `PNL_1.2` | Pós-venda | `/paineis/pos-venda` | `owner` | 1 |
| `PNL_1.3` | Pós-venda | `/paineis/pos-venda/realizado` | `owner` | 1 |

🔵 Pedido dele: *"a aba 'Operação' do Movizap é a mesma lógica para os demais:
Pós-venda - Abas - Permissão por abas / Aba 1: Treinamentos / Solicitação:
Agenda* / Treinamento 1: / Treinamento 2: / Entregue: / Aba 2: Pós-venda"*, com
as colunas da segunda logo depois: *"Solicitação: Testes: Realizar Pós-venda:
Pós-venda Realizado:"*.

🚨 **UM ITEM DE MENU, DUAS ABAS DENTRO DELE** — correção dele no mesmo dia:
*"Aba no Menu Pós-venda = abas de pipeline: Treinamento / Pós venda"* · *"Ou
seja, só aba principal no menu. As demais são dentro dela já."* A `PNL_1.3`
leva **`aba_de: "PNL_1.2"`**, que é a convenção da casa para tela que fica no
registro e **não desenha item de menu** — a mesma das seis `CFG_*`.

🚨 **POR QUE DUAS ENTRADAS, SE É UM ITEM SÓ:** porque a **permissão é por aba**
— *"será por abas (…) a Karla terá permissão para ver o 'Financeiro' e todas as
abas. A Erika, apenas a aba 3 do financeiro"*. `permissao` é campo da entrada,
então duas abas com permissões diferentes não cabem numa entrada.

⚠️ **AS COLUNAS NÃO MORAM NO `telas.py`**, e sim no banco (`pipeline_etapa`,
migração 094). A entrada é a **porta**: código, rota e quem entra. É o que
permite **uma tela** (`PainelAba.vue`) servir as duas abas — e as do Financeiro,
quando ele der as colunas.

🔴 **A PORTA TRANCADA, escrita antes de acontecer:** se ele conceder **só** a
`PNL_1.3` a alguém, essa pessoa fica **sem item de menu**, porque o item é da
`PNL_1.2`. É a mesma armadilha que a casa já catalogou (`aba_de` + permissão
apertada). O conserto é o `MenuLateral` desenhar o item quando a pessoa alcança
**qualquer** aba do conjunto — frente própria. Hoje as duas são `owner`, que vê
tudo, então o defeito não tem como aparecer ainda.

## 06/11 — `CFG_15.1`, e a PRIMEIRA permissão que não é por perfil

🔵 **Pedido dele:** *"em configuração, crie uma aba de permissão para os
paineis, ali vou definir quem pode ver o que e por aba tbm, como notará que o
pós venda ja possui abas"*.

| o quê | onde |
|---|---|
| a aba | `CFG_15.1`, `aba_de: CFG_0.1`, **só owner**, entre Sincronização e Vínculo |
| a tabela | `tela_concedida` (migração 095) — uma linha por pessoa e tela |
| a regra | `telas.pode_acessar` passa a honrar a concessão **antes** de recusar tela `owner` |
| a identidade | `auth.buscar_usuario` traz `telas_concedidas`, lido **a cada requisição** |
| as rotas | `GET` e `PUT /api/config/permissao-paineis` |

🚨 **ATÉ 06/11 A PERMISSÃO DO MOVIZAP ERA SÓ POR PERFIL**, e perfil não sabe
dizer *"esta pessoa, esta aba"*. `atendente.perfil` dá um conjunto de nomes
(`PERFIS`), cada tela declara **um** desses nomes, e `pode_acessar` recusava
toda tela `owner` a todo não-owner. As três telas de painel são `owner` — então
**não existia caminho de concessão nenhum**. Medido em 06/11: só o Iago (121)
alcançava qualquer painel, e a `atendente_time_permissao` estava **vazia**.

🚨 **A CONCESSÃO VENCE O `permissao: owner` DA TELA.** É a linha mais
importante da entrega; sem ela a aba gravaria sem efeito. ⚠️ **A tela não é
rebaixada:** continua `owner` no registro, e quem não tem linha em
`tela_concedida` continua barrado. O que existe é uma lista de exceções
**nomeadas**, cada uma com quem concedeu e quando. Rebaixar a tela para
`equipe` seria outra coisa inteiramente: abriria o painel para todo admin de
uma vez, sem ninguém marcar nada.

🚨 **SÓ O GRUPO "PAINÉIS" É CONCEDÍVEL, e a trava é no backend.** A lista sai do
REGISTRO (`grupo == "Painéis"`), não de uma lista escrita à mão: painel novo
entra sozinho — é o que o **Financeiro** vai precisar quando as colunas dele
chegarem. ⚠️ E a `CFG_15.1` **não pode conceder a si mesma**: ela é do grupo
"Configuração". Ninguém se concede a própria chave, nem concede `CFG_1.1` (os
canais do WhatsApp) por descuido.

⚠️ **FORA DO TOKEN DE PROPÓSITO.** Com a lista no JWT, revogar um painel só
valeria no próximo login — e o token do MoviZap vale até a virada do dia.
Permissão que demora um dia para sair não é permissão.

⚠️ **O OWNER APARECE NA GRADE, marcado e sem caixa:** tirá-lo faria a grade
parecer incompleta; deixá-lo marcável ofereceria um gesto sem efeito (o
precedente é o `ModalAgendar`).

### 🚨 A PORTA TRANCADA, que deixou de ser hipótese no mesmo dia

Até 06/11 o `MenuLateral` pulava **toda** tela com `aba_de`. Isso bastava porque
toda aba vinha acompanhada da mãe: a casca `/config` é `atendimento`, então quem
tem `CFG_1.1` tem a `CFG_0.1` junto. Com esta aba deixou de ser verdade —
conceder **só** a `PNL_1.3` dava uma pessoa com tela, com rota e com permissão e
**sem nenhum item de menu**, porque o item é da `PNL_1.2`. O 403 nunca
apareceria: a tela simplesmente não existiria para ela.

🔵 Decisão dele: *"4 ok"*. A condição virou **"a mãe chegou?"**: aba com a mãe
presente continua escondida (as quinze `CFG_*`), aba órfã desenha o próprio
item, com o título e a rota dela. ⚠️ A regra antiga não foi afrouxada, foi
**condicionada** — e uma fixture do `menu_grupos_2110.teste.js` que tinha uma
aba órfã (situação que o sistema não produz) foi corrigida, e não o código.

## 06/11 — `PNL_1.4` Financeiro e `PNL_1.5` Contratual: os quatro painéis existem

🔵 **Pedidos dele, na ordem:** *"do 1"* + a lista de dez colunas, e *"conclua e
exiba o financeiro no paniel para owner"*; depois *"Depois gere a mesmta tela do
'Financeiro' para o 'Contratual'"* + a lista, e *"as regras de criação de cards
em 'financeiro', 'pós-venda' e 'Contratual' ainda ficam em branco mesmo. Mas
eleas ja devem aparecer no menu para owner"*.

| painel | código | rota | colunas | migração |
|---|---|---|---|---|
| Financeiro | `PNL_1.4` | `/paineis/financeiro` | **10** | 096 |
| Contratual | `PNL_1.5` | `/paineis/contratual` | **6** | 097 |

**O vocabulário de `paineis.PAINEIS` declarava quatro desde 22/10, e agora os
quatro têm tela.** ⚠️ `COM_TELA` continua sendo só `("operacao",)`, e é certo:
ele governa o `quadro()`, que fala com o Harmonit. Os três novos passam pelo
`quadro_da_aba`, que não fala com ninguém de fora.

🚨 **UMA ENTRADA POR PAINEL, E NENHUMA COM `aba_de`.** Cada um é um item de menu
próprio. O Pós-venda continua sendo **um** item com duas abas dentro (correção
dele de 05/11) — é o único com `aba_de`.

🚨 **CÓDIGOS:** o comentário da `PNL_1.1` reservava `1.2`, `1.3` e `1.4` para os
outros três painéis desde 22/10. O Pós-venda gastou **duas** (`1.2` e `1.3`,
porque são duas abas), então o Financeiro ficou com `1.4` e o Contratual com
`1.5`. Os dois conferidos contra `CODIGOS_APOSENTADOS` antes de escrever.

🚨 **OS DOIS APARECERAM NA ABA `CFG_15.1` SEM UMA LINHA DE CÓDIGO.** A aba de
permissão nasceu de manhã com três painéis e **não foi tocada** por estas duas
entregas: a lista de concedíveis sai do grupo "Painéis" do REGISTRO. Era o
desenho, e estas são as duas primeiras provas dele. ⚠️ Há trava em cada um dos
dois arquivos de teste — e a do Financeiro teve de ser **consertada**: a primeira
versão fixava a lista inteira de painéis e ficou vermelha quando o Contratual
entrou, meia hora depois. Teste que existe para provar que *"painel novo entra
sozinho"* não pode ser o que obriga a editar teste quando um painel novo entra.


## 11/11 — `CFG_17.1` Checklist de Cards: a PORTA que faltava

🔵 Sugestão minha que ele aceitou: *"boa sugestão, pode fazer uma outra aba só
para isso de 'Checklist de Cards' vamos centralizar os fixos ali"*.

🚨 **AS ROTAS JÁ ESTAVAM NO AR DESDE 04/11, SEM TELA E SEM TRAVA.** As três de
modelo do checklist (`GET /checklist/modelos`, `POST` e `PUT`
`/checklist/modelo`) existiam com permissão da Geral (`CFG_7.1`) e
**ninguém nunca pôde usá-las**: não havia tela, e `grep` por
`checklist/modelo` nos testes dava **zero**. Acrescentar item na lista de uma
etapa só era possível escrevendo migração.
⚠️ **Código no ar sem porta e sem trava é pior que código ausente: parece
pronto.**

| o quê | onde |
|---|---|
| a aba | `CFG_17.1`, `aba_de: CFG_0.1`, **só owner**, depois da Permissão dos painéis |
| a leitura | `GET /api/config/checklist-de-cards` — as **17 etapas**, inclusive as vazias |
| a escrita | `POST`/`PUT /api/paineis/operacao/checklist/modelo` — passou de `CFG_7.1` para **`CFG_17.1`** |
| a tela | `frontend/src/telas/ChecklistDeCards.vue` |

🚨 **A LEITURA DEVOLVE AS 17, INCLUSIVE AS VAZIAS.** Uma tela que só mostrasse
etapa com lista não deixaria acrescentar na que está vazia -- e são as vazias que
ele precisa preencher. A coluna `Chamados` **não entra**: não é situação do
ERP, e `checklist._etapa_conhecida` recusaria o item.

⚠️ **O item DESATIVADO aparece, marcado.** Ele continua no card de quem já o
tinha (regra da 090), então esconder aqui faria a tela mentir sobre o que existe.
E a ação se chama **"Desativar"**, por extenso: um ✕ pareceria apagar, e apagar
é o que esta tela não faz.

✅ **Acrescentar é ADITIVO:** o item novo entra no card na próxima abertura
daquela etapa, inclusive em card que já estava aberto, sem tocar no que está
marcado (`do_card`, `NOT EXISTS ... de_modelo_id`).

⚠️ **Ler continua sendo de quem opera** (`PNL_1.1`): o card precisa saber onde
há checklist, para mostrar o botão e dar o aviso ao entrar.


## 11/11 — `CFG_16.1` Disparos Operação: a primeira que fala com o cliente

🔵 Dele: *"Em configurações tela nova de 'Disparos Operação' -> Deixar o campo de
menagens que são enviadas em cada etapa do fluxo com interruptor de 'ligado e
desligado'"* · *"nasce em branco e com interruptor desligado ainda, na tela de
config exclusiva owner"* · *"por hora só whatsapp"* · *"por enquanto somente
cliente deixe no painel de disparos uma nota que nenhuma vai ao tecnico"*.

🚨 **ATÉ AQUI NADA NO PAINEL ENVIAVA NADA SEM ALGUÉM CLICAR.** Com o interruptor
ligado, mover um card para a etapa **envia**, sem outra confirmação -- e isso
afrouxa, por decisão dele, a régua da ÁREA F de 04/11.

**As quatro coisas que protegem, no lugar da confirmação:**

1. **nasce vazia e desligada** (as 17 linhas da migração 102), e o
   `CHECK etapa_mensagem_ligada_tem_texto` **não deixa ligar sem texto** -- nem
   pela tela, nem por `UPDATE` à mão;
2. **nunca vai ao técnico:** o destinatário é DERIVADO da OS
   (`ficha.cliente_telefone`), não escolhido -- não existe caminho no código
   para mandar a outro alguém;
3. **falhar não desfaz o mover**, e o motivo da falha vira **observação do
   sistema no card** -- quem opera precisa saber se o cliente foi avisado;
4. **só canal de ATENDIMENTO:** o informativo é de campanha, e usá-lo mostraria
   ao cliente o número errado.

⚠️ **O envio passa pelo `conversas.iniciar_conversa`**, nunca pelo
`evolution` cru: ele confere se o número tem WhatsApp, reusa a conversa aberta e
**grava a mensagem na conversa**. Enviar por fora deixaria o cliente com uma
mensagem que a operação não vê.

⚠️ **NENHUM TEXTO FOI SEMEADO, e é um fato, não esquecimento:** o texto que ele
passou em 04/11 **não sobreviveu em documento nenhum** -- do bloco daquele dia
restaram só as três variáveis (`{{Contato: Primeiro nome}}`, `{{Nome}}`,
`{{Código de envio/acompanhamento transporte}}`). Semear um texto inventado
seria pôr palavra dele na boca do sistema. Ele disse *"depois colo"*.

🚨 **A tela mostra o texto RESOLVIDO com valores de exemplo**, e é o que a torna
uma conferência de verdade: ler `{{Nome}}` não diz nada sobre o que o cliente
vê. Variável desconhecida **sai fora** do texto final, nunca crua.

## 18/11 — `PNL_1.6` Serviço dos técnicos: a aba 2 do Financeiro

🔵 Pedido dele: *"Nova aba2 no painel do Financeiro Movizap: 'Serviço dos
técnicos'"*, com cinco colunas — Movimentação, Preparação, Validação, Procfy e
Pagamento enviado.

🚨 **TELA PRÓPRIA, e não a `PainelAba`.** As outras abas de pipeline desenham
`pipeline_etapa`; estas cinco colunas **não são etapas nossas nem situações do
ERP** — são estados do *artefato de pagamento*, que vive no FPSL. A `PainelAba`
mostraria cinco colunas vazias para sempre.

🔵 *"É possível fazer tudo no FPSL com as rotas e etc, mas o painel é aqui"*: os
dados e os gestos moram no FPSL (3 tabelas e 12 rotas de ponte); esta tela
desenha, e o **orçamento** é o único dado que nasce deste lado.

⚠️ Nasce **só owner**, como toda aba nova — e aqui pesa mais: esta tela move
dinheiro e gera o arquivo que vai ao Procfy.

⚠️ **26/11: a `ATD_7.1` entrou**, com o cabeçalho no padrão (`G2`) — `tela__cabecalho`, `<h1>`, `AjudaDaTela` e o chip do código. São **28 das 41** telas com ajuda.

🚨 **E a faixa de cobertura dela virou o texto do balão.** Era um `aviso--info` de linha inteira, todo dia, dizendo uma coisa que se aprende uma vez: *"aparece aqui o que foi agendado por este painel; serviço combinado por fora, ou marcado direto no Harmonit, não entra nesta lista"*. A frase é a MESMA, e há teste que prende que ela continua no DOM — texto que se recolhe não é texto que se perde.


## 🆕 09/12/2026 — os grupos migrados do FPSL (Financeiro, Contratual, Cadastro)

🔵 Dele: *"devem seguir o estilo do painel movizap"*; *"abrir inicialmente
somente para o owner e depois irem para a tela de permissões de visualização,
que deve ter botão de salvar por página e não por linha"*; *"escrita já"*.

- As 13 telas nascem `owner` e entram SOZINHAS na `CFG_15.1` (uma página por
  grupo: `permissao_paineis.GRUPOS_CONCEDIVEIS`).
- O FPSL continua dono do dado e da regra. A tela chama `/api/fpsl/<caminho>`
  (`frontend/src/api/fpsl.js`) e o backend repassa a `<FPSL>/painel/api/<caminho>`
  com `X-Ponte-Key` e `X-Ponte-Usuario` (`movizap/ponte_painel_fpsl.py`, lista
  FECHADA de prefixos por tela). No FPSL, quem chega pela ponte grava como
  `movizap:<nome>` (`fpsl_weso/painel/auth.py::_usuario_da_ponte`) e não alcança
  a gestão de usuários de lá.
- `FIN_2.1` (Fechamento Técnicos do FPSL) NÃO migrou: extinta por ele em 09/12,
  substituída pelo painel do MoviZap.
- Códigos do Cadastro viraram `CAD_3.x` (os `CAD_2.x` do FPSL colidem com
  Atendentes e Times).

## 🆕 09/12 — Orçamentos, Técnicos e Ligações no "Cadastro"

🔵 Dele: *"itens 'Orçamentos', 'Técnicos', 'Ligações' devem ir para o
'Cadastro'"*. `ORC_1.1`, `TEC_1.1` (com a aba `TEC_1.2`) e `LIG_1.1` passaram
para o grupo "Cadastro", subgrupo "Operação". A permissão continua
`atendimento`: quem via continua vendo; elas NÃO entram na página "Cadastro"
da `CFG_15.1`, que concede só tela que nasce owner.

## 🆕 09/12 — o grupo Estoque (EST_1.1 a EST_1.5)

🔵 Dele: *"seguindo a mesma lógica das demais, para FPSL criar: Estoque ›
Resumo, Compras, Inventário, Base tecnológica, Relatórios, e já migrar acesso
para o MoviZap"*. Dados no FPSL (`/painel/api/estoque`, doc dono
`docs/fpsl/36_Estoque.md`), pela passagem `/api/fpsl/estoque`. Nascem `owner`,
página "Estoque" na `CFG_15.1`. Padrão dele para as cinco: cabeçalho + grade +
ficha na gaveta, **sem cartões no topo**.

## 🆕 14/12 — o grupo Operacional (OPE_1.1, OPE_2.1, OPE_3.1) e o FPSL interno

🔵 Dele, 14/12: a OS, o checklist do técnico e o termo nascem no **FPSL interno**
(o novo: `~/fpsl_interno`, serviço próprio em `127.0.0.1:8016`, banco próprio) e
vêm para o MoviZap como o grupo **Operacional**, com TRÊS itens — Ordem de
serviço · Hub Técnicos · Checklist interno —, *"inicialmente somente owner"*.
**O FPSL atual não se mexe e não participa.**

🚨 A primeira versão do mesmo dia era UMA tela "Operacional" com cartões de
resumo e abas Veículos/Termo/Pendências. Ele mandou refazer: *"não pedi resumo
de itens nenhum"* e *"esses dados é para o contratual, para o inventário do
cliente lá dentro"*. Por isso o inventário do cliente (veículos, rastreador,
chip e itens) é a aba **Inventário** da ficha do cliente na `CTR_1.1`.

As três estão na tabela única de telas e na de ícones, acima. Dados pela
passagem `/api/fpsl-interno/<caminho>` (`movizap/ponte_fpsl_interno.py`), que é
OUTRA em relação a `/api/fpsl` (essa continua falando com o FPSL atual). A chave
do serviço é lida do arquivo dele (`~/fpsl_interno/.chave`, 600): não entra em
`.env` nem em `Settings`. O grupo fica depois de "Painéis" e ainda não é
concedível na `CFG_15.1`.

## 🆕 15/12 — o Inventário do estoque no MoviZap (EST_1.3) e o Catálogo no grupo Estoque

🔵 Dele, 15/12: *"o catálogo deve ser movido para esse grupo do estoque e certificar
que todo produto ou serviço mapeado tenha um código, cadastre os itens no inventário e
use o mesmo código"* · *"toda base de estoque sai daqui"* · *"todos eles podem nascer com
a quantidade 1"* · *"serviços não entram aqui"* · *"a aba 'inventário' das telas de gestão
de contrato deve ter a mesma origem"* · *"itens de contrato ganham vínculo de nascimento
do inventário"*. Mockup aprovado: `C:\code\fpsl_interno\mockup\estoque_inventario.html`.

- **O item do estoque É o produto do catálogo** (`estoque_item.catalogo_id` único,
  migração 150): o código (P-001) e o nome moram em `catalogo_item`. Item novo nasce no
  Inventário e entra no catálogo na mesma transação (origem `estoque`).
- **`EST_1.3` deixou de ler o FPSL atual**: dado do MoviZap, rotas `/api/estoque/inventario`
  (`rotas_estoque_1512.py`, regra em `estoque_inventario.py`). Abas: Itens · O item ·
  Contagem · Movimentos · Cadastros (tipo › grupo › subgrupo). As outras quatro `EST_1.x`
  continuam lendo o FPSL atual (tabelas de lá vazias).
- **`CAD_3.5` (Catálogo) mudou de GRUPO** para "Estoque", depois do Inventário. O código e
  a rota `/cadastro/catalogo` ficaram (identidade das concessões).
- **Carga inicial** (`scripts/semear_estoque_1512.py`, idempotente, base em
  `dados/estoque_1512/itens.json`): 128 itens, 6 tipos, 24 grupos, 56 subgrupos; 22
  produtos novos no catálogo (P-107 a P-128); cada item com saldo 1 em "novo", provisório.
- **Contrato (FPSL interno)**: `fpsl_interno/amarracao.py`. O rastreador e o chip de cada
  veículo e a linha de contrato (`inventario.codigo`) carregam o código do catálogo; a
  reclonagem (`exportar_catalogo_movizap.py` + `clonar_bases.py`) recalcula. Sem vínculo =
  sem código, e a tela mostra "a definir". Veículo sem equipamento continua ativo.
- Testes: `tests/teste_estoque_inventario_1512.py`, `frontend/src/estoque_inventario_1512.teste.js`,
  `~/fpsl_interno/tests/teste_amarracao.py`.

## 🆕 15/12 (tarde) — Comprar ponta a ponta, menu de um grupo por vez, base do cliente

**Comprar (migração 151).** 🔵 Dele: do pedido no Chat interno até o painel, *"para a coluna de comprado e
botão final de vincular a compra a qual item do inventário, adicionar comprovante e depois entra como gasto no
financeiro e entra no estoque de compras como registro e por fim como saldo"*.
- No card do painel Compras (`PNL_1.7`), na etapa "Comprado", o botão **Registrar compra** (`RegistrarCompra.vue`,
  aberto pelo `DialogoDeChamado.vue`): item do inventário pelo código (ou "sem item"), quantidade, valor,
  fornecedor, comprovante obrigatório. Grava em `estoque_compra` e lança o gasto no Financeiro (FPSL atual, pela
  ponte, sem mudar código de lá). Gasto que falha fica DITO na compra, com "Tentar o gasto de novo".
- `EST_1.2` (Estoque › Compras) lê a base nova: `/api/estoque/compras` (`estoque_compras.py`,
  `rotas_compras_1512.py`). "Receber" soma no saldo do item com movimento de origem `compra`.
- Não feito: campo "item do inventário" no formulário de sugestão; "Nova compra" direto pela tela do Estoque;
  séries no recebimento; chave contra gasto em dobro se a resposta do FPSL se perder.
- Testes: `tests/teste_compras_1512.py`, `frontend/src/compras_1512.teste.js`, `compras_botao_no_card_1512.teste.js`.

**Menu lateral.** 🔵 Dele: *"somente 1 menu aberto na aba lateral ... se tiver duas abertas e clicar em outro
grupo, fecha os demais grupos abertos - mas coloque interruptor nas configurações"* · *"o interruptor entra em
minha conta, cada um gere o seu"*. Preferência por pessoa `menu_um_grupo` (nasce ligada), rotas `/api/eu/menu` e
`/api/eu/menu-um-grupo`; `MenuLateral.vue` fecha os outros grupos ao ABRIR um (o da tela atual nunca fecha);
interruptor em Minha conta (`CFG_10.1`). Desligado, vale a decisão de 19/10 (vários abertos).
Testes: `tests/teste_menu_um_grupo_1512.py`, `frontend/src/menu_grupos_2110.teste.js`.

**Base do cliente (FPSL interno).** `base_cliente.py`, `deploy/carregar_base_cliente.py`, `deploy/lote_base.py`,
`deploy/criar_planos_no_catalogo.py`. Cada veículo ativo da WESO tem uma linha mensal com o plano (perfil da WESO,
serviço S-156 a S-171 no catálogo), valor e termo da Planilha Lei; termo de base é negativo; o que não casa entre
Termos × WESO × OS × Planilha Lei é pendência nomeada. A aba Inventário da ficha do cliente (`CTR_1.1`) mostra o
termo de origem ("termo 8711 · planilha", "sem termo · WESO") e as pendências do cliente.
No ar em 15/12: 1.897 linhas, R$ 128.637,52 por mês, 1.732 pendências abertas.

## 🆕 15/12 (tarde, 2ª parte) — formulário de Substituição, melhorias de UX e a auditoria do dia

**Formulário de Substituição (migrações 152 e 153).** 🔵 Dele: *"precisa ter veículo que sairá e que entrará, pode ser um
ao lado do outro ... para quando os dados entrarem ficarem 'sai: -> Entra:'"* · *"mockup aprovado, pode subir"* · *"só daqui
pra frente, os antigos já foi"*. O campo dos veículos virou o editor de pares (`ParesSaiEntra.vue`, desenhado por
`CamposDoFormulario.vue`); quem liga é o dado: `validacao = 'par_sai_entra'` no campo e `'conta_pares'` na quantidade.
O valor gravado continua lista de textos, uma linha por par: `Sai: ABC1D23 · FIAT/STRADA → Entra: XYZ9Z99 · VW/SAVEIRO`.
O servidor (`formularios.py`) recusa placa faltando, entra igual à que sai e placa de saída repetida, e conta a quantidade.
`scripts/carregar_formularios.py` leva as duas marcas (senão a próxima carga devolveria o texto livre).

**Melhorias de UX** (apuração em `docs/ux_apuracao_151226.md`; 🔵 dele: *"das outras coloque em ordem e pode seguir com todas"*):
- **Bloco A:** lista do WhatsApp mais larga a partir de 1280 px, nome inteiro e prévia em duas linhas; alvo mínimo de 32 px
  (44 px em tela estreita) para botão de ícone e para o "?"; um botão principal por tela (Fila, E-mail, Agendamentos; no
  WhatsApp, nenhum sem conversa aberta); título "Orçamento"; a lista de conversas traz `sem_foto` e a tela não pede a foto
  que não existe; cinco telas deixaram de rolar de lado no celular; a Conferência de Fechamento só diz a última passada;
  Inventário e Ordem de serviço com abas que quebram e grade resumida no celular.
- **Bloco B (painéis):** o card muda de coluna na hora, com "gravando…", e volta com o aviso se a gravação for recusada
  (inclusive `ok: false`) ou falhar; coluna sem card vira faixa de 52 px (a primeira coluna e "Pagamento técnicos" nunca);
  saiu a frase "solte um card aqui".
- **Bloco C (conversa):** o envio recusado diz a causa (`conversas.motivo_do_envio`; a causa do Evolution deixou de ser
  descartada em `evolution.py`), o texto digitado fica e o aviso tem "Tentar de novo"; "Ir para a conversa #N" quando o
  grupo já tem conversa aberta; "Entrar e concluir"; o "×" do próprio nome vira Sair; "Salvar" da edição só acende com o
  texto mudado; citação de outra conversa cai na origem. 🔵 Dele: *"as conversas que já tem dono não precisam de botão de
  entrar novamente na aba 'minhas'"* — o "Entrar" saiu da aba Minhas e das conversas próprias.
- **Bloco E (Financeiro):** "Placas ativas sem cobrança" do Gerar em páginas (10/25/50/100/Todos); seleção, total e envio
  continuam valendo para a lista inteira.
- Não mudados por serem decisão dele registrada em teste: os títulos "Financeiro" (Serviço dos técnicos), "Técnicos"
  (Credenciamento) e "Geral" (Configurações), e os dois itens "Pós-venda".
- Testes novos: `ux_bloco_a/b/c/e_1512.teste.js`, `tests/teste_ux_conversa_1512.py`, `teste_sem_foto_na_lista_1512.py`,
  `teste_substituicao_pares_1512.py`, `substituicao_pares_1512.teste.js`.

**Auditoria de 15/12 (medida):** suíte inteira de frontend 1.770 testes em 142 arquivos; varredura de sombra
(`auditoria_1911.py`) com 428 rotas do MoviZap e 274 do FPSL, nenhuma escondida, nenhum caminho da ponte sem rota;
13 conferências de CSS; nenhuma sobra de teste no banco; saldo de cada item igual à soma dos movimentos.
🚨 `auditar_segredo_em_log.py` acusa o segredo do webhook no journal do serviço: o registro de requisições do `main.py`
(`identificar_requisicao`) grava `request.url.path` quando o pedido passa de 1 s ou dá erro, e o caminho do webhook leva
o segredo. 18 ocorrências desde 09/12. Correção proposta (mascarar o caminho do webhook nessa linha) e rotação com
`scripts/rotacionar_webhook.py` esperam a palavra dele.

## 15/12/2026 (noite) — painel Pós-venda ELIMINADO; `PNL_1.2` e `PNL_1.3` aposentadas

🔵 Dele: *"pode eliminar, nada nasce ali ... vai parar no CRM externo"*.

- As telas `PNL_1.2` (Pós-venda › Treinamentos) e `PNL_1.3` (Pós-venda › Pós-venda) saíram do registro (`movizap/telas.py`) e estão em `CODIGOS_APOSENTADOS`: **os dois códigos não voltam**. O registro tem 67 telas.
- Grupo Painéis: `PNL_1.1` Operação · `PNL_1.4` Financeiro · `PNL_1.5` Contratual · `PNL_1.6` Serviço dos técnicos (aba de dentro do Financeiro) · `PNL_1.7` Compras. Quatro itens de menu.
- As rotas `/paineis/pos-venda` e `/paineis/pos-venda/realizado` saíram do roteador; o endereço antigo cai em "Rota não encontrada".
- Banco: migração 154 (ver `02_Modelo_Dados.md`).
- Formulários `ces`, `nps`, `contato` e `ideias-sugestoes` ficaram SEM painel: a resposta entra em Solicitações e não nasce card. A carga (`scripts/carregar_formularios.py`) já traz `None` para CES e NPS.
- A situação 15695 "Pós venda" do ERP saiu de `SITUACOES_REENDERECADAS`: uma OS posta nela é contada em "fora do quadro", com o número cru.
- Provas: `tests/teste_abas.py` (prova da eliminação + mecanismo de aba na `PNL_1.7`), 415 testes nos 19 arquivos afetados, vitest 1.786; aberto no Chromium (menu sem o item, endereço antigo recusado, Compras com as 6 colunas).
- Cópias: `*.bak_2026-12-15_posvenda`; banco `backups/db/movizap_20261215_2033.sql.gz`; build anterior `frontend/dist_anterior_1512c`.

## 15/12/2026 (noite) — lista do WhatsApp volta aos 348 px

🔵 Dele: *"a tela de filas ficou muito grande, houveram reclamações, a tela a direita com mais espaços para conversas deve ser retornada ao tamanho anterior"* · *"ficou com muito espaço à toa"*.
O bloco de tela grande do item 7 de UX (lista de 420 a 520 px e prévia em duas linhas a partir de 1280 px, de 15/12 de manhã) foi retirado de `CaixaDeEntrada.vue`. Medido no Chromium depois: lista 348 px e conversa 852 px a 1440; 348 e 1.332 px a 1920; prévia em uma linha. Trava invertida em `ux_bloco_a_1512.teste.js`. **Não alargar de novo sem ele pedir.** Build anterior: `dist_anterior_1512d`.
