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
| `FIN_4.1` | Notas fiscais | `/financeiro/notas-fiscais` | `owner` | 1 |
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
| `OPE_2.1` | Hub Técnicos | `/operacional/tecnicos` | `atendimento` | 1 |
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
| `CFG_18.1` | Caixas de e-mail | `/config/caixas-de-email` | `owner` | 1 |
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
| `CFG_18.1` Caixas de e-mail | `bi-envelope-at` | aba |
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
| `FIN_4.1` Notas fiscais | `bi-file-earmark-text` | menu (29/12, nova) |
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

## 16/12/2026 — Estoque na base nova, permissões e Comprar

🔵 Dele, 16/12: *"9 e 10 ok"* (Estoque e Comprar) · *"pode desfazer já a permissão, manter owner e coloque essa tela na tela de permissões e qualquer outra que esteja faltando também"*.

**Estoque › Resumo (`EST_1.1`), Base tecnológica (`EST_1.4`) e Relatórios (`EST_1.5`) leem a base nova.** Até 15/12 liam o estoque do FPSL atual pela ponte (`/api/fpsl/estoque/...`), que estava vazio (as 9 tabelas `estoque_*` com 0 linha). Agora:
- rotas `GET /api/estoque/resumo`, `/api/estoque/base?tipo=rastreador|chip` e `/api/estoque/relatorios` (`movizap/rotas_estoque_1612.py`; a conta em `movizap/estoque_base.py`; só leitura);
- o que está EM VEÍCULO (rastreador e chip, com série, placa e o código do inventário) vem do FPSL interno, pela rota nova `GET /api/base/equipamentos` (lida no servidor, com a chave do serviço);
- o que está EM ESTOQUE é o saldo do Inventário (`estoque_item_saldo`), sem o estado "danificado"; "Rastreador" e "Chip" são reconhecidos pelo NOME do tipo do cadastro do Inventário;
- a base nova não guarda série de aparelho fora de veículo: "Fora de veículo por item" é quantidade, sem ficha de séries; "Instalados por modelo" abre a ficha com as séries;
- FPSL interno fora do ar vira 502 com a frase na tela, nunca zero.

O que mudou na tela: no Resumo a árvore é tipo › grupo › subgrupo com Itens e Saldo; saíram os interruptores "Espelho diário" e "Compras vão ao Harmonit" (eram do estoque do FPSL) e o "Atualizar agora" virou o botão de atualizar só com ícone. Na Base tecnológica entrou a coluna Código e saíram "Situação" (todo aparelho listado está em veículo) e "Id no Harmonit". Nos Relatórios, "Chips" mostra Em rastreador e Em estoque.

Medido no ar (16/12 ~09:45): 119 itens ativos, saldo 119; 1.878 rastreadores e 1.848 chips em veículos (3 chips sem código); 20 modelos instalados; 39 itens de rastreador com saldo. Aberto no Chromium em 1440 e 390 px: largura igual à da tela padrão (1.176 px), sem rolagem lateral, 0 gravação, 0 resposta fora de 200.
Testes: `tests/teste_estoque_base_1612.py` (8, por HTTP, dublê na borda com o formato real) e `frontend/src/estoque_0912.teste.js` (12; trava que nenhuma das três fala mais com o FPSL).

**Permissões (`CFG_15.1`).** Entraram duas páginas: **Atendimento** (só a `FRM_1.1` Solicitações, a única `owner` do grupo) e **Operacional** (`OPE_1.1`, `OPE_2.1`, `OPE_3.1`). `Configuração` segue fora de propósito (canais do WhatsApp e a própria tela de permissões); trava em `tests/teste_permissao_pagina_0912.py`. As duas concessões temporárias da `FRM_1.1` (Erika e Karla, de 11/12) foram apagadas em 16/12; a tela segue `owner`. Visto no Chromium: quem recebe a concessão abre Solicitações. A tela de permissões em si não foi aberta no navegador (só o owner a abre).

**Comprar — chave contra gasto em dobro.** "Tentar o gasto de novo" agora confere antes, no Financeiro, se já existe gasto vivo com a marca da compra na observação (`MoviZap · compra #N`): se existe, adota o número e não lança outro; se não dá para conferir, não lança e diz a frase. Na 1ª tentativa não há conferência. `movizap/estoque_compras.py::_gasto_ja_lancado`; 7 testes novos em `tests/teste_compras_1512.py`.
**"Nova compra" direto pelo Estoque (16/12, tarde da manhã; dele: *"sim"*).** Botão no cabeçalho da `EST_1.2` abre o mesmo passo a passo do card (`RegistrarCompra.vue`, agora com o card opcional). Rotas `GET /api/estoque/compras/nova` (itens e listas do gasto) e `POST /api/estoque/compras` (multipart), as duas pela tela `EST_1.2` e registradas ANTES de `/api/estoque/compras/{compra_id}`. A compra nasce sem card (a tabela já aceitava) e segue igual: gasto no Financeiro e "Receber". Chave contra dobro: a mesma compra sem card (mesma pessoa, descrição, fornecedor, quantidade, valor e data) repetida em 2 minutos é recusada com 409 e não lança gasto.
**Campo "Item do inventário" no formulário de sugestão `compras` (migrações 155 e 156).** Lista opcional, logo depois da Justificativa; as opções NÃO ficam no banco: `fonte = 'estoque_itens'` faz o servidor ler os itens ativos do Inventário na hora (`formularios._opcoes_da_fonte`), e o valor gravado é o código do item. A chave é `ITEM_DO_INVENTARIO`, longa de propósito: o resumo do card usa as duas primeiras respostas na ordem do jsonb (por tamanho da chave), e uma chave curta tiraria a justificativa do resumo (a 155 nasceu com `ITEM` e a 156 corrigiu minutos depois, sem solicitação gravada no intervalo). No card em "Comprado", o item do pedido já nasce escolhido no passo a passo.
Visto no Chromium (1440 e 390 px): botão no padrão à direita do título, diálogo "Nova compra" com 119 itens e as listas do gasto, etapa 1 prende e solta o Avançar, etapa 2 prende sem comprovante, Cancelar fecha; nada gravado. NÃO visto: uma compra gravada de verdade e o modal do formulário de sugestão aberto pelo Chat interno com o campo novo.

Builds guardados: `dist_anterior_1612a` (anterior a esta entrega). Cópias: `*.bak_2026-12-16_estoque`, `_perm`, `_dobro`, `_link24`.

**16/12, mesma manhã — fora das telas.** (1) `tests/teste_rotas_pipeline.py` falava com gente de verdade: mover as OS fictícias 90990/90996 gravava observação e mandava alerta ao WhatsApp do Iago (saiu um às 09:39). Entrou a guarda `sem_falar_com_ninguem` (nenhum teste do arquivo manda WhatsApp; o preparo do aviso responde "desligado") e as 220 observações de teste foram apagadas. (2) Cron: as 5 rotinas frequentes foram desencontradas e rodam com `nice -n 10` (`ler_caixa` nos minutos ímpares + 20 s; `sincronizar_lixeira` em 8,23,38,53 + 40 s; `fila_das_passagens` em 2,7,12…; `canal_surdo` em 4,14,24…; `enviar_agendados` todo minuto). Medido antes: 60% dos pedidos acima de 1 s começavam em minuto múltiplo de 5. Cópia: `~/backups/crontab_antes_1612b.txt`. (3) Git: `frontend/dist*anterior*` e `frontend/dist_novo` ignorados e fora do índice (5.216 → 1.077 arquivos versionados), commit `afcdede`, histórico intacto.

**16/12, 10:12 — aviso da etapa: `TERMO:8943` e o erro que diz a causa (dele: *"arrume ... se não tiver termo descrito ou tiver divergência de campo, informar já na mensagem do erro"*).** A OS 17240 (MANUTENÇÃO COM TROCA) foi movida para a 251 às 09:37 e o aviso foi barrado por "não tem esse dado" com o termo escrito na descrição: o molde escreve `TERMO:8943` (dois-pontos, sem espaço) e o leitor só aceitava `TERMO 8943`. Mudou em `movizap/disparo_etapa.py`: (1) `_RX_TERMO` aceita espaço OU dois-pontos depois de TERMO ("TERMOS de uso" continua não sendo termo); (2) campo técnico no 2º segmento da descrição (TERMO, SAIRÁ, ENTRARÁ, O.S) não vira veículo — na 17240 `TERMO:8943` iria ao cliente como veículo; (3) `_porque_faltou`: a frase do "Não enviei" (tela e observação do card) passa a dizer a causa — "A descrição da OS não traz o termo (falta o trecho “TERMO 0000”)", "A descrição traz “…”, fora do formato “TERMO 0000”", "A descrição não está no formato “Serviço: placa | veículo | ...”", "A OS está sem descrição", "O cabeçalho da OS está sem o serviço". Só no card único; o aviso de GRUPO segue com a frase antiga. Testes: `TestTermoComDoisPontosEOErroQueDizACausa` em `tests/teste_disparo_etapa.py` (14). Medido: 4 avisos barrados por termo desde 09/12; só a 17240 era este defeito (17238, 17230 e 17218 não têm termo na descrição). O aviso da 17240 NÃO foi reenviado por mim. **Depois (10:17):** mensagem interna enviada à Erika no Chat interno, com o texto aprovado por ele (mensagem 39198); medido que o telefone da OS (11 3262-7407) não tem WhatsApp e que não há botão para reenviar o aviso de card que já está na coluna (o "Tentar de novo" só existe na caixa logo após mover e só quando o FPSL não respondeu).

**16/12, 10:45 — coluna sem card é faixa estreita em todo painel (dele: *"aplique em todas e incorpore no padrão das abas"*).** Faltava só a `PNL_1.6` Serviço dos técnicos; entrou igual à Operação e ao `PainelAba.vue`. Regra e trava em `/home/claude/docs/02_Padrao_Visual.md` (seção de 16/12) e `frontend/src/colunas_estreitas_1612.teste.js`. Medido no Chromium: Preparação, Procfy e Pagamento enviado com 52 px e nome na vertical; Validação (1 card) com 360 px; o clique alarga. Build anterior: `dist_anterior_1612c`.
**Orçamentos (dele, 16/12):** nº 6 cancelado (repetido do nº 7; "o mais antigo se cancela") e nº 1, 2 e 3 cancelados (testes de outubro), com motivo no histórico.

## 16/12/2026 (11:00–11:20) — Pagamento técnicos na aba Serviço dos técnicos, histórico, checklist e envio da OS

🔵 Dele, 16/12: *"Na aba 'Financeiro' a coluna inteira de pagamento técnicos, e suas amarrações, chegadas e saídas, deve ir para a aba 'Serviço dos Técnicos' - deverá ser a primeira coluna com o mesmo nome mesmo. O botão 'aprovar' são os itens que aparecerão na coluna movimentação apenas. Então na coluna movimentação só aparece os valores que foram clicados em aprovados pelo operador. Os itens aprovados, se forem antes da data de corte, consultam mesmo assim. Restante do fluxo segue normalmente."*

**A coluna "Pagamento técnicos" mora na `PNL_1.6` (migração 157).** A etapa (10481) e TODOS os cards de pedido de pagamento (12 abertos e 13 já finalizados) passaram da aba `PNL_1.4` para a `PNL_1.6`; o destino do formulário `pagamento-tecnicos` é a própria etapa. O Financeiro voltou às dez colunas de 06/11. Na tela `PainelServicoDosTecnicos.vue` ela é a PRIMEIRA coluna (azul, a fila de trabalho; nunca faixa estreita) e desenha o mesmo componente `PagamentoTecnicos.vue`. As 7 rotas `/api/pagamento-tecnicos/*` pedem a tela `PNL_1.6`. ⚠️ Pedido finalizado fica na própria etapa com o desfecho (a aba não tem coluna final de pipeline); quem mostra o pago é a coluna "Pagamento enviado". ⚠️ O `PainelAba.vue` ainda tem o ramo `agrupa === 'pagamento_tecnicos'`, que o servidor não manda mais.
**Quem deixa de ver / passa a ver (medido 16/12):** Claudia, Relison e Rodrigo têm só a `PNL_1.4` e deixaram de ver a coluna; Aline tem só a `PNL_1.6`. Nenhuma concessão foi mexida.

**Movimentação só com o aprovado.** A rota do quadro (`main.quadro_do_servico`) deixa na Movimentação só o serviço cuja OS está em pedido com estado `aprovado` e card vivo (`pagamento_tecnicos.os_aprovadas`, `so_aprovados_na_movimentacao`): refaz os totais do card, tira o card sem serviço e CONTA o que ficou fora (`sem_aprovacao`, escrito na linha do corte: "N serviços sem pedido aprovado, fora da Movimentação"; desde 12:40 há também o ícone de olho com a lista só de consulta, ver a seção do fluxo abaixo); o contador "N artefatos" do cabeçalho acompanha. A data de corte não entra na conta (OS aprovada anterior ao corte fica). As colunas seguintes não mudam. Aprovar um pedido na 1ª coluna relê o quadro (evento `mudou`). 📏 No ar em 16/12 11:06: 12 pedidos na coluna, nenhum aprovado → Movimentação com 0 card, 69 serviços fora, 2 artefatos visíveis (Validação).
Testes: `tests/teste_pagamento_na_aba2_1612.py` (9 às 11:06; 25 no fim do dia), `frontend/src/pagamento_na_aba2_1612.teste.js` (5); atualizados para a regra nova: `teste_painel_financeiro.py` (volta a dez), `teste_rota_servico_dos_tecnicos.py`, `teste_aba2_os_e_abas_1911.py`. Visto no Chromium (1440 px): Pagamento técnicos em 1º com 12 pedidos e os grupos, Movimentação em faixa com zero, Financeiro com dez colunas.

**Histórico de alterações nas duas abas do Financeiro** (dele: *"nas abas financeiro, em ambas, botão para ver o histórico de logs de alteração, botão sutil, pode ser um ícone"*). Ícone de relógio no cabeçalho (`componentes/HistoricoDoPainel.vue`, nome no `aria-label` e no `title`), só na `PNL_1.4` e na `PNL_1.6`. Rota `GET /api/historico-do-painel/{codigo_tela}` (`movizap/historico_painel.py`, só leitura, pede a tela da aba): chegada, mudança de coluna e finalização de card (`pipeline_passagem`, desfecho) e, na `PNL_1.6`, cada mudança de estado de pedido (`pagamento_pedido_log`) com o motivo; as 200 mais recentes. 🚨 O que acontece com o serviço depois da Movimentação é registrado no FPSL (`pagamento_evento`), que não tem rota de leitura: NÃO aparece, e o diálogo diz isso **(deixou de valer às 11:41, ver abaixo: o MoviZap passou a ler esse registro direto do arquivo do banco do FPSL, só leitura, e a nota saiu do diálogo)**. Testes: `tests/teste_historico_painel_1612.py` (5), `frontend/src/historico_do_painel_1612.teste.js` (7) (hoje 12 e 11, ver 11:41). Visto no Chromium: ícone de 34 px na linha do título nas duas abas, 62 e 65 linhas, ausente no Contratual.

**Checklist do técnico: o link novo reabre a resposta** (dele: *"o operador pode clicar em gerar link sobre o mesmo atendimento e daí pode (então ela fica aberta, só o link que expira mesmo)"*). No FPSL interno, link gerado para OS que já tem resposta do mesmo tipo traz `anterior` (valores e quantos arquivos por campo) e o envio CORRIGE a mesma resposta (`checklist.corrigir`): o retrato de antes vai para `checklist_resposta_versao`, foto reenviada marca a antiga como substituída (`checklist_arquivo.substituido_em`; nada é apagado), o que não foi mexido continua, a resposta volta a `recebido` e a OS ganha "Checklist corrigido" no histórico. A página pública (`publico/ChecklistPublico.vue`) nasce preenchida, diz que é correção e conta foto e assinatura já enviadas como feitas. Testes: 12 verificações novas em `~/fpsl_interno/tests/teste_checklist_link.py`, `frontend/src/checklist_reabre_1612.teste.js` (3). NÃO visto no navegador de ponta a ponta com uma OS de verdade.

**Envio da OS e do checklist: erro com as regras do "Não enviei"** (dele: *"OS num arquivo e checklist no outro, se der erro de envio, mesmas regras dos disparos de cards para o operador"*). `movizap/os_envio.py` usa a régua do disparo (`disparo_etapa._falha_envio`): confere o canal e se o celular da OS tem WhatsApp antes de mandar; uma tentativa a mais quando o WhatsApp recusa e o canal segue conectado; a frase diz o motivo, quem resolve (operador ou Iago) e como; causa do Iago é avisada a ele na hora (um por causa por hora). Checklist que falha depois da OS diz "a OS foi enviada, mas o checklist não". 7 testes novos em `tests/teste_os_envio_1412.py`. A ficha mostra a frase no aviso de erro que já existia (sem diálogo novo).

Builds guardados desta manhã: `dist_anterior_1612a` a `_1612e` (até 11:20; no fim do dia, até `_1612j`), `dist_publico_anterior_1612`. Cópias `*.bak_2026-12-16_*`.

**16/12, 11:26 — coluna "Pagamento técnicos": filtro pela data do pedido e de quando são os valores** 🚨 **(RECUSADO por ele e substituído às 11:32, ver o parágrafo seguinte: os campos no topo da coluna NÃO existem mais; do que está descrito aqui ficaram o parâmetro `de`/`ate` no servidor, sem uso pela tela, e a linha "Valores do ERP lidos em...", que foi para dentro do card)** (dele: *"a primeira e nova coluna da aba 'serviços dos técnicos' precisa ter filtro de data do formulário pedido e + a data atual da origem dos valores"*). No topo da coluna, dois campos de data ("Pedidos de" / "até", `pgt-de` e `pgt-ate`) e "Limpar". Quem filtra é o servidor: `GET /api/pagamento-tecnicos/grupos?de=AAAA-MM-DD&ate=AAAA-MM-DD` filtra pela data em que o formulário chegou (nosso fuso; os dois dias entram), refaz os totais dos grupos e do topo e CONTA o que ficou fora (`fora_do_periodo`, escrito na coluna); a conferência de duplicado continua olhando todos os pedidos; período invertido ou data torta é 400 com a frase. "Valores do ERP lidos em dd/mm/aaaa hh:mm" (`erp_lido_em`) é o carimbo da varredura do FPSL que trouxe os valores; não aparece quando o ERP não respondeu. ⚠️ Interpretação minha da 2ª metade do pedido ("a data atual da origem dos valores"): a data da leitura do ERP. O contador do título da coluna segue contando todos os pedidos. Testes: 6 novos em `tests/teste_pagamento_na_aba2_1612.py`, `frontend/src/pagamento_filtro_de_data_1612.teste.js` (5). Visto no Chromium: os campos cabem na coluna (442 px); "de 10/12" mostra 5 dos 12 pedidos e "7 pedidos fora do período"; período invertido mostra a frase e mantém a lista; Limpar volta aos 12. Build anterior: `dist_anterior_1612f`.

**16/12, 11:32 — CORREÇÃO: o filtro de data do Pagamento técnicos é DENTRO DO CARD ABERTO do técnico.** A versão das 11:26 (campos no topo da coluna) ele recusou: *"ficou horrível o filtro, obviamente era dentro do card aberto, pois cada técnico é um fechamento"* · *"e mantenha o design dos filtros também, poxa"*. Como ficou: a coluna não tem campo de data; o card aberto do técnico (`PagamentoTecnicos.vue`) tem o quadro "Filtrar pela data do pedido" com a MESMA marcação e o MESMO estilo do filtro do card da Movimentação (`.acoes` › `.acoes__grupo` › `.acoes__titulo` + `.card__filtro` com "de"/"até" em `campo__rotulo--lado` e o botão "Limpar o filtro"; o CSS foi copiado porque lá é scoped). O filtro é DESTE técnico (chave = técnico, não herda ao abrir outro), é feito na tela sobre `pedido.data_iso` (campo novo do servidor), refaz as quatro caixas do card só com o período, conta "N pedidos fora do período" e usa as duas travas da Movimentação (`change` e ano implausível). "Aprovar os conferidos" passa a mandar `de`/`ate` e aprova só o período à vista (`aprovar_conferidos(..., de, ate)`). A linha "Valores do ERP lidos em ..." foi para dentro do card. O parâmetro `de`/`ate` de `GET /grupos` ficou no servidor, sem uso pela tela. Testes: `frontend/src/pagamento_filtro_de_data_1612.teste.js` reescrito (7) e 2 novos em `tests/teste_pagamento_na_aba2_1612.py`. Visto no Chromium no card do Franck: 9 pedidos; "de 10/12" → 3 linhas, R$ 510,00 dos dois lados, "6 pedidos fora do período", "Aprovar os 3 conferidos"; nada foi aprovado pela sonda. Build anterior: `dist_anterior_1612g`.

**16/12, 11:41 — histórico de alterações DENTRO DOS CARDS do fechamento técnico** (dele: *"não encontrei o ícone para verificar os logs de alteração nos cards das etapas do fechamento técnico - proponha e corrija se precisar"*). O ícone do cabeçalho da aba (11:18) ficou; entrou o mesmo ícone de relógio em cada card ABERTO da `PNL_1.6`: (a) no card de etapa (Movimentação, Preparação, Validação, Procfy, Pagamento enviado), ao lado do nome do técnico e do lote, mostrando o registro dos SERVIÇOS daquele card e do lote dele; (b) no card do técnico na coluna "Pagamento técnicos", ao lado do Fechar, mostrando o registro dos PEDIDOS dele. Rota `GET /api/historico-do-painel/PNL_1.6/card?artefatos=...&pedidos=...` (pede a tela `PNL_1.6`). `HistoricoDoPainel.vue` ganhou `artefatos`, `pedidos` e `nome`.
🚨 **De onde vem o registro do serviço:** o FPSL atual grava em `pagamento_evento` (preparar, devolver, ciente, auditar, comprovante, arquivo, valor atualizado...) e não tem rota de leitura. Como o FPSL atual não se mexe, o MoviZap LÊ essas duas tabelas (`pagamento_evento`, `pagamento_artefato`) direto do arquivo `~/fpsl_weso/data/fpsl.db`, aberto só para leitura (`mode=ro`, espera de 2 s); o FPSL não foi alterado nem reiniciado. É acoplamento ao arquivo e ao formato das tabelas: se a leitura falhar, nada cai e o diálogo diz que não leu. Com isso o histórico da ABA também passou a trazer esses registros (a nota "não aparece nesta lista" saiu). A ordem mistura as duas fontes pela hora de verdade (Postgres em -03:00, FPSL em UTC). Ação que o MoviZap não conhece aparece com o nome cru.
Testes: `tests/teste_historico_painel_1612.py` (12), `frontend/src/historico_do_painel_1612.teste.js` (11). Visto no Chromium: card da Validação (Pedro Felipe Aguilar, lote 8) com 7 registros; card de pedidos do Felipe Aguilar sem registro ("Nenhuma alteração registrada."); o diálogo abre por cima do card e, ao fechar, o card continua aberto; 0 gravação. Build anterior: `dist_anterior_1612h`.

## 16/12/2026 (12:40) — O FLUXO DO FECHAMENTO TÉCNICO, como ficou, e os ajustes do dia

🔵 Dele, 16/12, ao responder a minha releitura do fluxo: etapa 1 — *"o objetivo não é aprovar com divergência, esse é justamente o trabalho do operador, encontrar onde a divergência está, se é no orçamento (OS) ou no pedido dele mesmo, por isso ele pode aprovar justificando ou alterar à mão ou pedir para gerar outro pedido"* · etapa 2 — *"ok, pode ter um ícone para visualizar isso, mas de toda forma, para não perder eles, mas a regra é eles pedirem. Se for pedido por um pagamento passado, por isso a regra de consulta, vai achar ele e trazer de volta, mas [não] deve ser o foco ou atrapalhar o fato de que só as aprovadas seguem"* · *"3 e 5 ok"* · *"6 ok"* · permissões *"isso mesmo"* · histórico *"ok"* · largura *"sim ajuste de volta"* · *"os demais ajustes seus, também estão ok, com minhas ressalvas"*.

**O fluxo, por etapa (aba Serviço dos técnicos, `PNL_1.6`):**
0. **Chegada.** O técnico preenche o formulário `pagamento-tecnicos`; o pedido cai na coluna "Pagamento técnicos", agrupado por técnico e sexta de pagamento.
1. **Pagamento técnicos — conferir e aprovar.** O operador abre o card do técnico (filtro pela data do pedido dentro do card) e confere pedido × orçamento × ERP. O trabalho dele é achar ONDE está a divergência. Saídas: pedido que confere → "Aprovar"; pedido que diverge → "Aprovar com justificativa" (a justificativa é obrigatória e fica no registro), ou corrigir a origem à mão (orçamento ou OS, nas ferramentas que já existem), ou "Devolver" para o técnico gerar outro pedido. Aprovação cujo serviço já saiu da Movimentação não se desfaz (primeiro o serviço volta). Pedido aprovado cuja OS não está nos serviços ganha o selo "aprovado, mas a OS N não está nos serviços".
2. **Movimentação — montar o lote.** Só entra serviço de pedido aprovado (inclusive OS anterior à data de corte, que a consulta traz pelo pedido). O que ficou fora é contado na linha do corte e pode ser VISTO pelo ícone de olho (lista só de consulta, com o total). O "Preparar" recusa serviço sem pedido aprovado — na tela (trava na conferência) e na rota (422).
3. **Preparação**, 4. **Validação**, 5. **Procfy:** sem mudança.
6. **Pagamento enviado.** Marcar o lote como enviado conclui na hora os pedidos pagos (antes dependia do botão "Concluir os pagos", que continua na coluna como reserva). Os pedidos encerrados do técnico ficam no card dele, recolhidos, só para consulta.

**O que mudou no código (16/12, 12:00–12:40):**
- `movizap/pagamento_tecnicos.py`: `mudar_estado` exige justificativa para aprovar o que diverge e recusa desfazer aprovação com serviço adiante (`_linha_do_pedido`, `COLUNA_POR_EXTENSO`); cada pedido ganha `sem_servico`, `ja_seguiu`, `pode_desfazer`; cada grupo ganha `encerrados` (com `desfecho` por extenso: pedido finalizado antes de 10/12 não tem estado gravado); `previa_do_preparar` passa a TRAVAR o que não tem pedido aprovado; `sem_pedido_aprovado(ids)`; `so_aprovados_na_movimentacao` devolve também `sem_aprovacao_lista`.
- `movizap/main.py`: a rota do Preparar recusa (422) serviço sem pedido aprovado e (502) quando o ERP não responde para conferir; a rota do "enviar" chama `concluir_pagos` e devolve `pedidos_concluidos` (ou `pedidos_erro`, sem desfazer o envio).
- `movizap/historico_painel.py`: `_legivel` traduz o que o FPSL grava cru (coluna pelo nome; "130.00 + 63.80" → "R$ 130,00 + R$ 63,80 de km").
- Tela: `componentes/ServicosSemPedido.vue` (o ícone de olho e a lista); `PagamentoTecnicos.vue` (Aprovar com justificativa, selo, Desfazer cinza com o motivo, "Pedidos encerrados"); `PainelServicoDosTecnicos.vue` (`.coluna:not(.coluna--fila) { min-width: 0 }`: a Movimentação voltou de 1.175 px para os 360 px das outras).
- Testes: `tests/teste_pagamento_na_aba2_1612.py` (25), `frontend/src/fluxo_1612.teste.js` (7); `teste_pagamento_tecnicos_1012.py::test_previa_do_preparar...` atualizado para a trava.
- Visto no Chromium (12:38): colunas 442 / 360 / 52 / 360 / 52 / 52 px; "67 serviços sem pedido aprovado" com o ícone e a lista (67 linhas, R$ 7.170,68, só o botão Fechar); card do Franck com "Aprovar com justificativa" e a pergunta "Justificativa para aprovar o #8061 com divergência" (Confirmar cinza sem texto); "Pedidos encerrados · 6". A sonda não aprovou, não devolveu e não confirmou nada.
- ⚠️ Leitura minha, não confirmada: "alterar à mão" = corrigir o orçamento ou a OS na origem; NÃO foi criada edição do pedido dentro do painel.

**Apuração orçamento × OS (16/12 12:38, só leitura, `~/sessao_1612/apurar_orc.py`):** 33 orçamentos, 13 cancelados, 20 vivos. Dos vivos, 18 batem ao centavo com a OS (pagamento + km), 1 tem OS fora do quadro (nº 16, OS 12217, o número fictício) e **1 quebra: nº 14 (Felipe Aguilar, OS 17185), orçamento R$ 134,40 × OS R$ 205,12** — os R$ 70,72 são a linha de KM digitada à mão no hControl (decisão dele: não se mexe). Nenhuma OS em dois orçamentos vivos. **A OS NÃO acompanha edição nem cancelamento de orçamento:** o interruptor "salvar o orçamento grava o valor na OS" está desligado desde 11/12 16:38 e nenhum orçamento tem gravação na OS registrada; o que bate hoje foi acertado à mão em 11/12. Cancelados cuja OS segue com valor: os de 11/12 estão cobertos por outro orçamento vivo; **o nº 6, cancelado em 16/12, deixou a OS 17139 com R$ 262,00 no ERP e sem orçamento vivo** (o nº 7, que ficou, é da OS 17153).

**16/12 — o que mais foi feito fora das telas (saiu do `Proximos_Passos.md` na limpeza de 16/12; texto como estava lá).**
- Cron: saiu a linha da varredura para trás (104 → 103; cópia em `~/backups/crontab_antes_1612.txt`).
- Limpeza: 33 pastas de build e 81 `.bak` de 15/12 fora (pacote `~/backups/limpeza_1612_bak_de_1512.tar.gz`); ficaram `dist_anterior_1512d`, `dist_anterior_1612a` e `dist_publico_anterior_1512`.
- Imagens velhas do Evolution apagadas pelo nome (os dois contêineres seguem no ar, fixados por digest).
- Ensaio de restauração: backup de 16/12 02:40 do MoviZap restaurado em 40 s num Postgres descartável, 0 erro, 103 tabelas, contagens iguais às da produção na hora do backup; Evolution em 22 s (os 44 erros são só o papel `evolution` que o ensaio não criou). Script: `~/sessao_1612/ensaio_restauracao.sh`.
- Varredura de dublês: 50 comparáveis, nenhum repete o caso de 10/12; 6 com formato diferente do real, sem efeito hoje (`teste_grupo_whatsapp.py:193`, `teste_reabrir.py:146`, `teste_os_envio_1412.py:74`, `teste_obs_do_card_de_os.py:127`, `teste_anexo_do_envio_interno.py:127`, `teste_formulario_interno.py:123`). Script: `~/sessao_1612/dubles.py`.
- Reparo `@lid`: nada a aplicar (9 já reparadas e vazias; 8 seguem sem número e sem mensagem nova desde 09/12). NÃO rodar `--todos`: remexe as já consertadas.
- (15/12, noite) Suíte inteira do `pytest` rodada fora do horário (20:06–20:16): 5 falhas e 1 erro, todos explicados e tratados — 4 do painel Financeiro (teste passou a esperar as 11 colunas), 1 de `teste_etapas_dos_formularios` (64 → 66 campos validados, pelos 2 da Substituição), 1 erro de `teste_rota_anexo_do_comprovante` que só aparece dentro da suíte (sozinho, os 11 passam: instabilidade de ordem, ficou anotado). O total de testes aprovados não foi capturado.

**16/12, 12:52 — FORMATAÇÃO DA ABA Serviço dos técnicos** (dele: *"nessa mesma aba tem botões meio tortos, com os cards abertos ou sem bordas, veja as ações deles também e ajuste - a visão do card fechado também está com problemas de formatação - apure todas as etapas ... se precisar produzir algo nessa etapa que levantar, apenas proponha em próximos passos"*). Medido no Chromium antes e depois:
- **Card fechado das etapas:** a regra `.card__abrir--botao` vinha depois da `.card__abrir` e apagava borda, respiro e fundo (`border: 0; padding: 0; background: none`); o texto encostava na coluna. Ela passou a acertar só o que é de botão. O card voltou a ter borda, fundo e respiro (altura 141 → 159 px).
- **Card aberto:** os dois blocos de ação do rodapé tinham alturas diferentes ("Marcar todos" 60 px ao lado de "Preparar" 78 px); agora os dois têm 78 px (`.acoes--rodape` em `stretch`, grupos em coluna).
- **Botões sem borda:** 12 botões de texto da aba e 6 da coluna de pedidos (Fechar, Cancelar, Voltar, Devolver, Desfazer, Limpar o filtro, Concluir os pagos, Corrigir situação no DataScope) eram `botao--fantasma`; passaram a `botao--contorno`. Sem borda ficaram só os de ícone (histórico, olho). O teste de 25/11 "o Fechar não é a ação de maior peso" foi mantido na intenção (contorno, nunca primário).
- **Coluna de pedidos, ações da linha:** a célula era um `td` em flex e os botões quebravam em três linhas tortas; agora a célula é célula de tabela (`pgt__acao-celula`) com a faixa `pgt__acoes` dentro: os botões da fileira têm a mesma largura, e "Aprovar com justificativa" e "Substituir" ocupam a fileira inteira.
- **Filtro de data do card de pedidos:** faltava a regra `.campo__rotulo` (o "de"/"até" ficava ao lado e torto); com ela o rótulo fica em cima do campo, igual ao da Movimentação (o teste compara as quatro regras das duas telas, texto a texto).
- **Ações:** nenhuma ação mudou de comportamento; só classe e estilo. As ações são cobertas pelos testes de tela da aba (172 passam); nenhuma ação de escrita foi clicada em produção pela sonda.
- **Etapas sem card no dia (Preparação, Validação, Procfy, Pagamento enviado):** o card fechado e o aberto delas usam as mesmas classes corrigidas, mas NÃO foram vistos no navegador (não havia card).
- Trava: `frontend/src/visual_1612.teste.js` (6). Build anterior: `dist_anterior_1612k`.
- **Só PROPOSTO (está no `Proximos_Passos.md`), nada feito:** (1) o card fechado da Movimentação compara o TOTAL pedido pelo técnico (ex.: R$ 2.026,40) com o ERP do que foi aprovado (R$ 170,00) e acusa "pedido difere do ERP" — a caixa veio do mockup aprovado em 10/12, de antes da regra "só o aprovado segue"; (2) os campos de data dos dois filtros têm a aparência padrão do navegador; (3) ver as quatro etapas vazias com card de verdade quando houver.

## 17/12/2026 — celular: figurinha, botões do chat, leitura do e-mail e a frase de status

Pedidos dele do dia, todos NO AR (builds trocados; anteriores em `frontend/dist_anterior_1712a` a `_1712e`; painel reiniciado uma vez, para a rota nova).

- **Figurinha no Chat interno (`ATD_6.1`)** — *"diminua só um pouco o tamanho dela no chat interno"* e *"quando clica na figurinha para salvar, não tem essa função"*. A figurinha viaja como arquivo `figurinha.<ext>`; a tela a reconhece pelo nome (`ehFigurinha`), mostra em até 150 px (`.balao__imagem--figurinha`) e, ao tocar, abre a tela cheia com **Salvar figurinha**. Rota nova `POST /api/chat/salas/{sala}/mensagens/{id}/salvar-figurinha` (`conversas.salvar_figurinha_do_chat`): só arquivo de imagem com esse nome, só de sala em que a pessoa está, sem duplicar (chave = hash). A figurinha salva aponta para a mídia da sala.
- **Botões do campo do Chat interno no celular** — *"podem ficar ocultos tbm, até que eu os abra, dando mais espaço de leitura em tela"*. Abaixo de 860 px a fileira mostra só o "+" (`.ci__mais`) e o Enviar (`.ci__sempre`); o "+" abre o resto. No computador nada muda. A Caixa do WhatsApp não foi tocada (o campo dela já recolhe os extras).
- **E-mail no celular (`EML_1.1`)** — *"não abrem leitura ao clicar no mobile, pois não há espaço em tela, poderia sobrepor e ter 'x'"*. Abaixo de 760 px a leitura só existe com mensagem aberta e cobre a tela (`.email__leitura--aberta`, `position: fixed`, `--z-modal`), com o botão Fechar; os botões do cabeçalho quebram linha. Antes a leitura abria embaixo da lista, fora da vista.
- **Frase de "como se sente hoje" no chat aberto** — *"apareça dentro do chat aberto tbm e fica passando em movimento, para quando for maior do que a dimensão do campo, mas não altere a dimensão, somente o sentimento"*. O campo (`.ci__recado-cab`) mantém a largura (40 caracteres no computador); a tela mede se o texto sobra (`medirRecado`) e só então ele corre, vai e volta, com pausa nas pontas; quem pede menos movimento no sistema não vê a animação. No celular o campo ficava com largura ZERO na fileira do cabeçalho: ganhou uma linha própria no pé do cabeçalho.
- **Provas:** `tests/teste_figurinha_do_chat_1712.py` (4, sem banco), `frontend/src/celular_1712.teste.js` (6), `teste_rotas.py` 30, vitest do chat e do e-mail verdes, 13 conferências de CSS a cada troca. **Aberto em 390 px no painel publicado** com dois usuários efêmeros (`~/fpsl_interno/sonda/sonda_cel_1712.cjs` e `sonda_cel_usuarios.py`): fileira recolhida = "+" e Enviar; figurinha de 400 px mostrada em 150; salvar pela tela cheia gravou na coleção; frase longa com campo de 324 px correndo; leitura do e-mail cobrindo 390 × 844 e fechando no botão (lista e mensagem do e-mail dubladas, porque o efêmero não tem caixa); 0 erro de página; sem rolagem lateral. Dados de teste apagados. **Não visto:** a frase correndo no computador (só o teste) e um e-mail de verdade no celular.
- **Carrossel da frase também na LISTA de conversas (17/12, tarde)** — dele: *"o efeito de carrossel no status, tbm na conversa fechada na lista de chats"*. Cada item da lista mede a si mesmo pela diretiva `v-corre` (`medirCorre`) e só corre quando a frase não cabe; a largura do item não muda. Build `dist_anterior_1712f`. Aberto no painel publicado com frase longa: lista no celular (campo 244 px, texto 637) e no computador (281 px) correndo, e o chat aberto no computador (211 px) também; 0 erro.

## 17/12/2026 — temas de época, winks, barra do chat na cor do menu e emoji no status

Dele, depois dos mockups (`C:\code\fpsl_interno\mockup\tema_natal.html` e `temas_midia_kit.html`): *"100% aprovado - pode mandar já"*. NO AR em 17/12 ~11:35 (painel reiniciado; build anterior em `frontend/dist_anterior_1712g`). Sem migração.

**Regras dele**
- *"temas nascem ligados e com datas programadas, usuario pode desligar e alterar manualmente tbm se quiser, ou ligar e deixar automatico conforme 20 dias antes das datas de cada tema e 1 depois"* · *"de todos nascem no automatico ativado o tema"*.
- *"Se o tema estiver aplicado, cores não podem ser alteradas, somente a fonte com aviso"*.
- Winks: *"pack com 4 winks ... moderadamente - igual era no MSN"*. · *"no status, tem botão para emoji tbm"*.
- *"na barra que fica do chat interno, que tem o nome, status e botões, a cor do menu lateral tbm - se for tema, o mesmo vale"*. · A barra branca sobre a aba do menu NÃO existe (ele tirou do mockup).

**Onde mora**
- `movizap/tema.py`: os 13 temas, o calendário (`janelas`, `do_dia`; Páscoa e Carnaval calculados), a escolha da pessoa (`preferencia_atendente`, chave `tema`: ausência de linha = `auto`, é assim que todos nascem ligados; `nenhum`; ou o id de um tema), `de_varios` (o tema de cada colega numa consulta) e `enviar_wink`.
- Rotas: `GET`/`PUT /api/eu/tema` · `POST /api/chat/salas/{sala}/wink` · `/api/eu` devolve `tema` · `/api/chat/salas` devolve `com_tema` e os membros, `tema` · `PUT /api/eu/aparencia` recusa trocar fundo ou letra com tema aplicado (a fonte passa) · `escrever` recusa texto que começa com `[wink] `.
- Tela: `util/tema.js` (cores, desenhos em SVG fixo, winks, `lerWink`), `componentes/TemaDesenho.vue`, `estado/sessao.js` (`sessao.tema`), `MenuLateral.vue` (fio de luzes e desenho no pé), `ChatInterno.vue` (barra na cor do menu, fio do tema, canto e borda do quadro, Enviar do tema, enfeite em volta da foto do colega, bandeja de winks, cena de 3 s, nota do wink), `MinhaConta.vue` (cartão Tema com os três modos e a programação; cores travadas com aviso), `Inicio.vue` (botão de emoji no status).

**Como se decide a época**
- Entra 20 dias antes da data e sai 1 dia depois. Quando duas épocas se cruzam, a anterior vai até o fim e só então entra a seguinte (Ano novo começa em 27/12, Dia do Trabalho em 23/04, Consciência Negra em 17/11).
- "Início de ano" não tem data: vai de 03/01 até a véspera do tema seguinte, no máximo 31/01 (em 2027: até 19/01, porque o Carnaval entra em 20/01).
- "Aniversário" só existe escolhendo à mão: o painel não guarda data de nascimento. Finados não tem tema.

**Winks**
- É uma mensagem de texto fixo (`[wink] Natal · Neve`) gravada pela rota própria; a tela mostra como nota com "Ver" e toca a cena de 3 s, sem som. Só sai wink do tema que a pessoa tem aplicado; um por minuto em cada conversa; quem recebe com a conversa aberta vê a cena uma vez e pode marcar "Não tocar os winks que eu receber" (guardado no navegador). Os quatro winks de um tema usam o mesmo desenho e mudam o movimento (chuva, salto, balanço, risco).

**Provas:** `tests/teste_tema_1712.py` (11, sem banco), `teste_rotas.py`, 97 testes de tela das suítes tocadas, 13 conferências de CSS. **Aberto no painel publicado** com dois usuários efêmeros (`~/fpsl_interno/sonda/sonda_tema_1712.cjs`): os dois nasceram no automático com o Natal; fio de luzes e desenho no pé do menu; enfeite de 54 px em volta da foto de 44 px do colega; barra do chat com o MESMO fundo do menu e o fio do tema; canto, borda e Enviar do tema; bandeja com os 4 winks; a cena tocou no remetente e no destinatário; segundo wink em menos de 1 minuto = 429; texto `[wink]` digitado à mão = 422; Minha conta com 13 temas e o Natal "no ar agora"; trocar a cor com tema = 422 e só a fonte = 200; "Sem tema" tira o fio do menu e libera as cores; botão de emoji no status abre o seletor; celular sem rolagem lateral; 0 erro de página. Dados de teste apagados. Fotos em `C:\code\fpsl_interno\sonda\fotos_1712` (t1 a t6).
**Não visto:** os outros 12 temas na tela (só o Natal está no ar hoje); a cor do menu diferente da padrão com a barra do chat; um wink recebido com a conversa FECHADA (não toca, só aparece a nota ao abrir).
- **Natal fiel ao mockup e desenho próprio por wink (17/12, ~11:45)** — dele, ao ver a 1ª entrega: *"cadê os ícones bonitinhos nas animações: presentes, neve, sino e etc? bem como por tema"*, *"estava melhor"*, *"faz o de natal primeiro para subir e ganhar tempo ... depois os demais"*, *"chapeuzinho de natal tbm, esse foi o mockup dos desenhos aprovados, no ícone do user"*. Eu tinha usado um desenho só por tema. Agora: `util/winks_desenhos.js` tem UM desenho por wink (os 52) e o jeito de cada um se mover (chuva, salto com brilho, balanço, risco, estouro, subida, giro); o NATAL ganhou as peças do mockup em `PROPRIOS` de `util/tema.js` — gorro na foto (na lista do chat e na MINHA foto do menu), dois pinheiros no pé do menu, azevinho de três folhas no canto de cima e estrela no de baixo, Enviar vermelho e verde com a estrela, fundo pontilhado das mensagens. Só frontend; build anterior em `dist_anterior_1712h`. Aberto no painel publicado: bandeja com os 4 desenhos, a neve (22 flocos) e o presente em cena, as 4 notas com o desenho de cada wink, gorro na lista e no menu, 0 erro. Fotos `n1` a `n4` em `C:\code\fpsl_interno\sonda\fotos_1712`. **Falta (pedido dele, "depois os demais"):** as peças próprias dos outros 12 temas (enfeite da foto, pé do menu, cantos e Enviar), que hoje usam o desenho pequeno do tema; os winks deles já têm desenho, mas não foram vistos em tela.
- **Os outros 12 temas, wink ao entrar, grupos e o cartão recolhido (17/12, ~12:00)** — dele: *"informação de temas 'Minha conta' pode ficar [recolhida] para economizar espaço em tela"* · *"ao receber fora do chat e entrar, ele roda mesmo? só rodar o último, se houver mais de 1"* · *"siga os demais temas"* · *"nos grupos tbm deve rodar, certo? com o mesmo limite"*. (1) **Peças próprias dos 12 temas** em `PROPRIOS` de `util/tema.js` (montadas por `pecas()`, reaproveitando os desenhos dos winks): enfeite da foto com "chapéu" ou selo (cone de festa no Ano novo e no Aniversário, orelhas de coelho na Páscoa, capacete no Dia do Trabalho, coroa em Nossa Senhora Aparecida; selo do tema nos demais), pé do menu, os dois cantos e a estrela do Enviar. (2) **Wink ao ENTRAR na conversa:** `tocarWinksNovos` recebe as não lidas do item da lista e toca só o ÚLTIMO wink entre elas; o que já foi lido não toca de novo. (3) **Grupos:** o wink vale em grupo com o mesmo limite (um por minuto por conversa) — nada mudou no código, foi provado. (4) **Minha conta:** o cartão Tema nasce RECOLHIDO, com o tema no ar e o modo na linha do título; abre no clique. Só frontend; build anterior em `dist_anterior_1712i`. **Aberto no painel publicado:** dois winks recebidos com a pessoa fora do chat (Neve, depois Sino) → ao entrar tocou só o Sino; ao entrar de novo, nada; grupo de teste: cena no remetente e no outro membro, segundo wink = 429; cartão recolhido sem a tabela, aberto com os 13 temas; 0 erro. Os 13 temas vistos numa galeria de conferência (fotos `galeria_temas_1.png` e `_2.png` em `C:\code\fpsl_interno\sonda\fotos_1712`). **Não visto:** os 12 temas dentro do painel (só o Natal está na época); a animação dos winks deles.
- **Faixa "Conversa interna" removida (17/12, ~12:05)** — dele: *"pode remover essa mensagem finalmente"*. Saíram do Chat interno a faixa "Conversa interna. Nada aqui chega ao cliente — para falar com ele, use o WhatsApp." e as regras de CSS dela; o selo "interno" na barra da conversa ficou. Nenhum teste dependia do texto. Só frontend; build anterior em `dist_anterior_1712j`; o texto não existe mais no build publicado. Não abri a tela depois dessa retirada.
- **Correção desta nota e dos testes (17/12, ~18:50).** A linha acima dizia "Nenhum teste dependia do texto", e era falso: `tests/teste_esconder_chat.py` tinha dois testes que EXIGIAM a faixa (`class="barra-interna"` e a posição dela antes do cabeçalho). Ficaram vermelhos na suíte inteira do mesmo dia. A trava mudou de alvo: `test_a_faixa_saiu_por_decisao_dele` guarda agora que a faixa e o CSS dela não voltam. Na mesma rodada: `teste_aparencia_0912::test_rota_e_sessao` falhava conforme o calendário dos temas (com tema aplicado a rota recusa trocar cor); a pessoa de sentinela passou a escolher "Sem tema", e nasceu `test_com_tema_aplicado_a_cor_nao_muda_e_a_fonte_muda`, porque a regra dele de 17/12 não tinha teste de rota. E `teste_paineis.py` passou a contar 6 formulários no Contratual (formulário "Compra de equipamento", migração 159). Regra dele do dia: falha na suíte se investiga sempre.
- **Título de TODAS as telas na letra da marca, com o fio do tema (17/12, ~12:15) — fecha a edição de temas** — dele, sobre o mockup `C:\code\fpsl_interno\mockup\titulo_e_sugestoes_natal.html`: *"pode montar, mas sem as sugestões - depende de validação do DP para isso // vale para todas as telas e os temas tbm, para todas elas, daí fechamos essa edição de tema"*. O título (`.tela h1`, em `estilo/base.css`) ganhou a forma da marca do menu (`.menu__nome`): peso forte, MAIÚSCULAS, letras afastadas (.08em), 17 px; com tema de época aplicado, um fio de 120 × 3 px nas cores do tema embaixo (`--tema-fio`, declarado em `tokens.css` e posto na raiz por `aplicarTema`, que o `estado/sessao.js` chama a cada mudança de `sessao.tema`). Só dentro de `.tela`: Login e formulário público não mudam. Build anterior em `dist_anterior_1712k`. **Provas:** a suíte inteira de tela (152 arquivos, 1.858 testes) e as 13 conferências de CSS; aberto no painel publicado em Início, Chat interno, E-mail e Minha conta, no computador e em 390 px: maiúsculas, mesmo peso e mesma família da marca, fio do Natal presente, sem rolagem lateral, 0 erro. **Não visto:** as outras telas uma a uma (a regra é global) e os painéis (`CabecalhoDoPainel`). **Ficou de fora, por decisão dele:** as sugestões do mockup (lembrete de olhar longe, pausa de descanso, fundo liso, troca suave), que dependem de validação do DP.

## 🆕 28/12 — o Hub Técnicos abre para quem tem Técnicos, e Técnicos, Agenda e Orçamentos entram nele

Dele, 28/12: *"a aba 'Técnicos' já pode vir para dentro da aba dele em 'Hub técnicos'; bem como agendas e orçamentos; 'Serviços e pagamentos' ainda não, pois é financeiro"* e *"só dê a mesma permissão dele para quem tem o 'técnicos'"*.

- `OPE_2.1` passou de `owner` para `atendimento`, a mesma permissão da `TEC_1.1`.
- `TEC_1.1`, `ATD_7.1` e `ORC_1.1` ganharam `aba_de: OPE_2.1`: saem do menu de quem alcança o Hub e são alcançadas pelas abas dele (`telas/operacional/AbasDoHub.vue`). Rota e permissão delas não mudaram.
- A ponte do FPSL interno (`ponte_fpsl_interno.conferir`) não abriu junto: quem tem só a `OPE_2.1` lê `os/por-tecnico` e `os` (GET) e mais nada. `OPE_1.1` e `OPE_3.1` seguem `owner`.
- Na página Operacional da `CFG_15.1` a `OPE_2.1` deixa de aparecer (só tela `owner` é concedida página a página).
- No mesmo dia: os 3 atalhos do grupo Início (`/api/eu/menu`, `/api/eu/menu-atalhos`) e o toque do chat interno (`chat_nao_lidas` em `/api/eu/notificacoes`).
