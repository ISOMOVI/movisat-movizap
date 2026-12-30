# 06 — Conteúdo das telas

**Proposta, 2026-08-05.** Responde às perguntas do usuário sobre o que vai
dentro de cada tela do registro. Nada aqui está implementado.

⚠️ **Depende de `02_Modelo_Dados` aprovado.** As telas de cadastro não nascem
antes do banco, e o banco não nasce antes da sua aprovação.

---

## 0. Antes de tudo: a chave da IA

🚨 A chave DeepSeek de `IA_agente_Movichat/.env` é **a que vazou no GitHub em
04/08** e ainda não foi rotacionada. O MoviZap pode usá-la — mas então nasce
sobre credencial queimada, e quem tiver o commit `2e2e877` fala com a IA por
nossa conta.

```
Rotacionar -> colocar a nova no .env -> LLM_PROVIDER=deepseek
```

O código de LLM vem pronto do MoviChat: `services/llm/` (706 linhas, gateway +
providers deepseek/groq + tool-calling). Não se reescreve nada.

⚠️ O `PROJETO.md` do MoviChat diz *"DeepSeek dormente — aguarda saldo"*. Isso é
retrato antigo: hoje `LLM_PROVIDER=deepseek` e o custo medido é
**~US$ 0,0027/mensagem**. Confirmar saldo antes de ligar a triagem.

---

## ATD_1.1 — Caixa de entrada

> ⚠️ **Reescrita em 12/08.** A versão anterior desenhava uma tela que nunca
> foi construída: abas por canal, botões *Adiar* e *IA*, foto do contato,
> etiqueta de papel colorida e coluna de time na linha. Nada disso existe, e
> faltava tudo que existe. Desenho que promete botão inexistente faz quem lê
> procurar na tela o que não está lá.

### Layout de hoje — duas colunas, não três

```
┌──────────────────────┬──────────────────────────────────────┐
│ LISTA                │ CONVERSA (ATD_1.2)                   │
│ [Todas][Sem dono]    │  cabeçalho · nome · telefone · estado │
│ [Minhas]             │  [Assumir] ou [Reabrir e assumir]     │
│ 🔍 Buscar conversa   │  ─────────────────────────────────    │
│ ──────────────────   │  🔍 Buscar na conversa      3/17 ↑↓   │
│ Iago Do Ó       2min │  ─────────────────────────────────    │
│ …boleto vence hoje   │  balões                               │
│ [não identificado]   │  ▸ gaveta do contato (abre por botão) │
│              [Assumir]│  ─────────────────────────────────   │
│ …                    │  [⇄][+][↩][⇤]            [Encerrar]  │
│                      │  [Responder][Nota interna]            │
│                      │  [ campo de texto                  ]  │
└──────────────────────┴──────────────────────────────────────┘
```

**A ficha do cliente com dados do FPSL (veículos, contratos, faturas) é a
`ATD_2.1` e ainda não existe.** O que existe é a *gaveta*, componente da
`ATD_1.2`, que mostra o que o Harmonit e o Bitrix sabem do número.

### Cada linha da lista

nome · há quanto tempo · prévia · selos · **[Assumir]** quando cabe.

- **O nome** sai de `nome_whatsapp || contato_nome || telefone`, nessa ordem.
  O apelido do WhatsApp vem primeiro porque 65% das conversas não têm vínculo
  com o cadastro — com o nome do cadastro na frente, a tela mostrava número
  cru quase sempre.
- **A prévia** é a última mensagem — **ou o trecho achado**, quando a conversa
  entrou na lista por causa do texto de uma mensagem e não do nome. Ver busca,
  abaixo.
- **Selos:** `não identificado` (fala do cadastro, não do nome) · nome do
  cliente · quem atende, ou `sem dono` · `encerrada`.
- **[Assumir]** aparece em conversa sem dono; em conversa encerrada ele vira
  **[Reabrir]**, e abre a conversa antes de perguntar.

### 🔍 Buscar conversa

Um campo só, e o **filtro ao lado dele decide onde procurar** (30/09). No
padrão ele procura em quem a conversa é:

| Onde | Exemplo | No padrão |
|---|---|---|
| apelido do WhatsApp | `ago` acha Iago, Thiago, Tiago, Yago | sim |
| **nome do grupo** | `Tecnofrota`, `x3tech` | sim |
| nome do contato e do **cliente** | `keeva` | sim |
| telefone, **em pedaço** | `6168`, `998116168` (sem DDD), `(18) 99811-6168` | sim |
| texto das mensagens, **inclusive notas internas** | `rastreador`, `boleto` | **não — precisa ligar** |

🚨 **É `OR` em tudo, não escolha por formato.** Até 12/08 o código decidia
entre telefone *ou* nome pelo que tinha sido digitado: `998116168` não
normalizava (falta DDD), caía no ramo de nome e devolvia **vazio, sem dizer
por quê**. Escolher o campo pelo formato do que a pessoa digitou é adivinhar.

⚠️ **A nota interna continua na busca** — decisão do usuário em 12/08: *"a
nota, uma vez dentro da conversa, faz parte da conversa"*. O que mudou em 30/09
é que ela entra com o interruptor **"O que foi dito na conversa"** ligado, não
por padrão. A capacidade não saiu; o padrão saiu.

#### 🚨 Os dois defeitos achados em 30/09

**1. `grupo_nome` não estava na busca, e nenhum grupo era encontrável pelo
próprio nome.** Medido: das 15 conversas de grupo, **14 têm `grupo_nome` e
ZERO têm `nome_whatsapp`** — e só `nome_whatsapp` era olhado. Buscar
`Tecnofrota` devolvia **0** existindo dois grupos com esse nome. É a mesma
família do defeito do `assumir`, corrigido no mesmo dia: coluna de grupo
esquecida em código escrito para conversa direta.

**2. Um dígito solto no meio de letras arrastava a base inteira.** `x3tech`
tem o `3`, e o código montava `telefone_e164 LIKE '%3%'` — que casa com quase
todo telefone. A busca devolvia **100 conversas**, o teto da lista, e parecia
não fazer nada: ela respondia com a base cortada no limite, não com o que se
procurou. Era **isto** que o usuário estava vendo ao relatar *"quando busco por
x3tech, por exemplo, não muda muita coisa"*.

A regra nova: pedaço de telefone só quando o termo **não tem letra** (telefone
não tem) e traz ao menos 3 dígitos. `6168` continua achando o celular.

Efeito medido antes e depois:

| termo | antes | depois |
|---|---|---|
| `x3tech` | 100 (o teto) | **2** — os dois grupos |
| `Tecnofrota` | 0 | **2** |
| `weso` | 10, sendo 6 só menções | **4** — os grupos |
| `6168` | achava | achava |

⚠️ **O girando só aparece depois de 3 s.** O normal é responder entre 5 e 30
ms; piscar indicador a cada tecla cansa mais do que espera nenhuma. Passando
de 3 s o silêncio é que engana, e a pessoa acha que travou.

---

## ATD_1.2 — Conversa

Vive **dentro** da `ATD_1.1`, na coluna direita — não é tela separada, embora
tenha rota própria (`/atendimento/{id}`) para dar link direto e para o log de
auditoria saber distinguir. As 16 rotas de API do atendimento exigem esta tela.

### A barra de ações

Quatro são **só ícone**, com `title` e `aria-label`; *Encerrar* mantém o texto,
por ser o fim do atendimento e o único que não deve depender de reconhecer
desenho.

| | Ação | O que faz | Confirma? |
|---|---|---|---|
| ⇄ | **Transferir** | manda para um time; **tira o dono** | modal com time + resumo |
| + | **Convidar** | chama atendentes; **vários de uma vez**, por caixa de seleção | modal |
| ↩ | **Devolver à fila** | larga sem fechar; fica sem dono | **sim** |
| ⇤ | **Sair da conversa** | some da sua lista; se você era o dono, a posse passa | **sim** |
| | **Encerrar** | vai para o Histórico; classificar é **opcional**, e fica no fim | **sim** |

🚨 **Convidar NÃO dá acesso.** Qualquer atendente com `ATD_1.2` já abre
qualquer conversa — **não existe isolamento por conversa**. O convite faz a
conversa **aparecer na lista** de quem foi chamado. Quem responde por ela
continua sendo o dono.

🚨 **O dono que sai passa a posse** a quem está acompanhando há mais tempo; sem
ninguém, a conversa volta para a fila. Fica gravado com motivo
`saida_do_dono` — não `manual`, que faria o histórico dizer que uma pessoa
transferiu à mão.

### Reabrir

Conversa encerrada mostra **[Reabrir e assumir]**. Até 12/08 encerrar era porta
só de ida: `responder` recusa conversa resolvida e a tela escondia a barra
inteira, então só o cliente escrevendo de novo trazia a conversa de volta.

🚨 **Reabrir esbarra no `ux_conversa_aberta`** — único em
`(canal_id, COALESCE(grupo_jid, telefone_e164))` para conversa não resolvida,
que é o que faz o cliente que volta reabrir em vez de duplicar. Se ele já
escreveu depois do encerramento, existe outra conversa aberta: o sistema **não
força**, avisa qual é a conversa viva e manda falar nela.

🚨 **ESTA LINHA DIZIA `(canal_id, telefone_e164)`, SEM O `COALESCE`, E ESTAVA
ERRADA — e foi essa descrição que guiou o defeito.** Até 30/09 a guarda do
`assumir` comparava só `telefone_e164`, que é **NULL em conversa de grupo**:
`telefone_e164 = NULL` nunca é verdade em SQL, a trava passava batido, o
`UPDATE` seguia e estourava o índice com **500 Internal Server Error** na cara
do atendente. **4 conversas de grupo** estavam nesse estado. O código seguiu o
comentário em vez do índice, e o comentário era este.

🔵 **E a ação oferecida ainda não é a certa.** Observação dele em 30/09: *"Se o
grupo já está aberto e com alguém, não deve ter reabrir e assumir, deveria
entrar pelo botão de entrar pois está em andamento"*. O mecanismo existe —
`conversa_participante`, migração 021, o "acompanhar" — e funciona: em 30/09
10:24:32 ele entrou na #55760 como participante e o dono (Thiago) continuou.
Mas **a tela só oferece "assumir"**, que em conversa com dono responde *"já foi
assumida por X"*: beco sem saída quando o caminho certo existe. 🔴 Pendente.

⚠️ **E a lista mostra várias linhas do mesmo grupo sem dizer qual é a viva.**
*"porque parece que tem duas conversas então?"* — porque `conversa` é **uma
linha por atendimento**, não por contato. O grupo "Suporte Movisat -> Weso" tem
3 encerradas e 1 aberta, nome idêntico nas quatro. 🔴 Pendente.

⚠️ Reabrir limpa `resolvida_em` e `segundos_total`, que são métricas congeladas
no fechamento. Deixá-las preenchidas faria a `ATD_5.1` listar como encerrada
uma conversa que voltou a andar.

### Os balões

- **Nota interna** é amarela, centralizada, e diz **quem escreveu**. O nome
  sempre veio da API; a tela é que não o imprimia — meses depois, *"cliente
  pediu desconto"* não dizia de quem era.
- **Resposta enviada pelo painel** mostra o nome de quem respondeu no rodapé.
  O eco do WhatsApp (mensagem mandada pelo celular ou pelo sistema antigo)
  chega **sem atendente**, e aí não há nome a mostrar — não é defeito.
- **Mídia** aparece no próprio balão; ela vem no webhook em base64, não por
  download. Documento não é pré-carregado.

### 🔍 Buscar na conversa

Pergunta diferente da busca da lista: lá é *"com quem eu falei"*, aqui é
*"onde ele disse isso"*. Destaca as ocorrências, conta `3/17` e navega com ↑↓,
dando a volta nas duas pontas.

⚠️ **Roda no navegador**, sem rota nova: as mensagens já estão carregadas.

🚨 **Só acha o que foi carregado.** O teto é de 1.000 mensagens
(`conversas.TETO_MENSAGENS_NA_TELA`) e a conversa avisa quando está truncada —
*"não encontrado"* numa conversa cortada seria mentira. Nenhuma passou do teto
ainda: a maior tem 130.

⚠️ **A marcação é feita em pedaços, nunca com `v-html`.** O texto é o que o
cliente escreveu; montar `<mark>` numa string e injetar entregaria a tela a
quem manda a mensagem.

### Envio

⚠️ **Envio de arquivo fica visível e desabilitado**, com o motivo: *"Envio de
mídia entra na Fase 2. Recebimento já funciona."* O cliente **manda** áudio,
foto e vídeo e nós vemos — só não devolvemos arquivo.

🚨 **O destinatário não é parâmetro: sai da conversa.** Não existe caminho para
escolher para quem enviar, e é isso que impede o painel de virar ferramenta de
disparo — que é a `ATD_3.1`, com decisão própria.

---

## ATD_1.3 — Fila

**O que é:** conversas **sem dono**, esperando alguém assumir.

Chegam aqui por três caminhos:
1. a IA concluiu a triagem e transferiu para um time;
2. um atendente devolveu para a fila;
3. uma conversa adiada venceu o prazo e voltou.

**Não é** a caixa de entrada filtrada: a caixa mostra o que é seu; a fila
mostra o que **não é de ninguém** — e é responsabilidade coletiva.

```
Time         Esperando   Mais antiga   Ação
Suporte          3         12 min      [Assumir]
Financeiro       1          2 min      [Assumir]
Contratual       0            —
```

**Ordenação por espera, não por chegada** — quem esperou mais aparece primeiro.

🚨 **Assumir é atômico.** Dois atendentes clicando ao mesmo tempo: um ganha, o
outro recebe *"a conversa já foi assumida por Erika"*. Sem isso, dois humanos
respondem o mesmo cliente e ele vê a bagunça.

---

## CAD_1.1 — Clientes

### A base ainda NÃO existe. Nenhuma delas serve como está.

| Fonte | O que tem | Por que não basta |
|---|---|---|
| **Harmonit** | o cadastro comercial de verdade | é de terceiro, e a API mente no código de retorno |
| **Cache WESO** | 1.964 veículos, 3.748 rastreadores | **não tem vínculo veículo↔cliente** |
| **MoviChat** `Client` | empresas que usam o MoviChat | outro conceito — é quem contrata o chat |
| **FPSL** | consulta o Harmonit ao vivo | não guarda base própria |

**A base do MoviZap nasce vazia e é preenchida pelo sync do Harmonit.** É a
decisão de 03/08: *"o cadastro do MoviZap é o cadastro do ERP nascendo"*.

### A tela

Busca no topo (nome, CNPJ/CPF, telefone, placa) → lista → ficha.

🚨 **Busca por telefone usa o normalizado, nunca o que foi digitado.** O nono
dígito faz a mesma pessoa ter dois números.

Cada linha traz a **origem**: `harmonit` (cinza) ou `movizap` (azul). O sync
só toca linha `harmonit`; linha `movizap` é intocável.

---

## CAD_1.2 — Contatos

**As duas coisas, e é isso que dá trabalho:**

| Origem | Como nasce |
|---|---|
| `harmonit` | pelo sync de 12h |
| `movizap` | **automaticamente, na primeira mensagem de um número desconhecido** |

Quando um número novo escreve, o contato **já nasce** com o telefone, o nome
do perfil do WhatsApp e `origem = movizap`. O atendente completa depois.

🚨 **Não esperar o atendente cadastrar.** Se o contato só nascesse por
cadastro manual, toda conversa começaria órfã e o histórico se perderia.

### Papéis, e a sua ideia das cores

Um contato tem **papéis** (vários ao mesmo tempo):

| Papel | Cor sugerida |
|---|---|
| Cliente | 🔵 azul |
| Fornecedor | 🔴 vermelho |
| Parceiro | 🟡 amarelo |
| Técnico | 🟣 roxo |
| Lead | ⚪ cinza |

⚠️ **Isto não é "classificação" — ver `CFG_4.1`.** São duas coisas
diferentes com nomes parecidos, e confundi-las estraga o analytics:

```
ETIQUETA DE PAPEL  = o que a PESSOA é.      Dura para sempre. Automática.
CLASSIFICAÇÃO      = o que a CONVERSA foi.  Vale para uma conversa. Manual.
```

A cor do papel **é automática**, sim: sai do cadastro, ninguém marca à mão.

---

## CAD_2.1 — Atendentes

Do Chatwoot vêm 4: **Administrador, Karla Financeiro, Suporte Erika,
Comercial Claudia**.

### O que falta e você pediu

| Campo | Para quê |
|---|---|
| **Nome de exibição** | é o que o cliente vê. Hoje só existe login |
| **Jornada** (dias + horários) | 🚨 evita transferência fantasma |
| **Fuso** | fixo `America/Sao_Paulo`, mas explícito |
| **Estado** | Disponível · Ausente · Não perturbe |
| **Times** | a quais pertence |
| **Teto de conversas simultâneas** | evita empilhar tudo em quem é rápido |

### 🚨 Transferência fantasma

**O problema:** transferir para alguém que saiu às 18h e a conversa dormir a
noite inteira sem ninguém saber.

**A regra proposta:**

```
Transferir PARA PESSOA fora da jornada  -> avisa e sugere o time
Transferir PARA TIME sem ninguém on-line -> aceita, MAS marca "fora do
                                            horário" e a fila mostra em
                                            vermelho
Nenhum time disponível                   -> IA responde o horário de
                                            atendimento e registra retorno
```

⚠️ **Nunca bloquear a transferência.** Bloquear faz o atendente fechar a
conversa para se livrar dela — e aí o cliente some do radar de vez. Deixa
transferir, mas **deixa visível**.

### Ainda falta decidir

- **férias/afastamento** — jornada não cobre;
- **quem cobre quem** fora do horário;
- **plantão** (a Movisat tem central 24h? o papel existe no modelo);
- **o que acontece com conversa aberta quando a jornada acaba**.

---

## CAD_2.2 — Times

**Copiar os 7 do Chatwoot**, como você pediu:

| Time | Observação |
|---|---|
| Contratual | |
| Comercial | |
| Financeiro | |
| Suporte | |
| Geral | provável destino padrão da IA quando não souber |
| Pós Venda | |
| agendamento | descrição: *"Agendamento de instalacao/manutencao"* |

⚠️ Os ids 3 e 8 não existem — times apagados no Chatwoot. **Numeração nova
aqui**, sem herdar buraco.

Cada time ganha: **descrição** (a IA lê para decidir o destino), membros,
horário de funcionamento e destino de transbordo.

🚨 **A descrição do time é entrada da IA, não enfeite.** É por ela que a IA
escolhe para onde mandar. Time sem descrição = IA chutando.

---

## O que mudou em 27/08 — a rodada dos ajustes

Todos vieram de frases dele, e a frase fica junto do item: é o que separa
demanda de invenção minha quando alguém ler isto daqui a três meses.

### `ATD_1.1` / `ATD_1.2` — Caixa de entrada

**O desenho da conversa** passou a ser o da opção *"Familiar"*, escolhida por
ele entre cinco mockups vistos lado a lado. A razão é de uso, não de gosto:
quem atende passa o dia no WhatsApp, e uma tela parecida com o que a pessoa já
sabe usar custa quase nada de treinamento. Papel com textura, balão branco na
entrada e verde na saída com bico, nota interna centrada e sem bico, hora à
direita, e **o tique no lugar da palavra** — `enviada / entregue / lida` é
vocabulário do CHECK do banco; ✓ e ✓✓ se leem sem pensar. `pendente` e
`falhou` continuam por extenso, que são os dois casos em que é preciso parar
e ler.

🚨 **O escopo foi dito duas vezes por ele: só o interior desta tela.** Menu
lateral, paleta da casa e as outras telas não mudaram — o padrão visual dos
quatro painéis (05/08) continua de pé.

🚨 **O balão tinha escapado do sistema**, e é a peça mais vista do painel:
usava `var(--raio, 12px)` — token que **nunca existiu**, então caía no valor
de emergência, em silêncio — e três `rgba()` escritos à mão. Agora tudo é
token (`--conversa-*`), e `teste_estilo_conversa.py` impede a volta.

**A busca da conversa abre por botão** — *"pode abrir de um botão, pois ocupa
muito espaço"*. Era uma faixa fixa na altura mais disputada da tela, e altura
ali é conversa visível. ⚠️ **Fechar limpa o termo**: com ele guardado, os
balões continuariam marcados e o contador sumiria junto com o campo — um
filtro ativo sem nada dizendo que existe.

**A ficha mostra o tipo mesmo sem cadastro** — *"lista para selecionar o tipo
ainda não aparece na Ficha do contato"*. Medido: `relacao` é coluna de
CONTATO, e **63% das conversas abertas não têm contato** (234 de 374). A ficha
ficava muda no caso mais comum. Agora mostra "Sem cadastro", que é o tipo que
a automação e a IA de fato usam, e diz que trocar exige vincular.
🚨 **"Sem cadastro" não entra no seletor**: `contato.relacao` tem 8 valores no
CHECK e este não é um deles — ele é chave da `relacao_automacao`. Oferecê-lo
faria a tela propor um valor que o banco recusa.

**Menção `@` em grupo** — ver `docs/02`. Só em grupo: fora dele o WhatsApp
ignora `mentioned`.

### `ATD_6.1` — Chat interno

**A barra alta de distinção** — *"design replicado de caixa de entrada do zap,
porém com barra alta evidente para distinção"*. O pedido é de desenho e a
razão é de **risco**: quanto mais esta tela se parecer com a caixa de entrada,
mais fácil escrever para o colega achando que é o cliente. Primeira coisa da
tela, largura toda, não rola junto, faixa grossa à esquerda.
⚠️ **Âmbar, não vermelho**: vermelho é erro, e aqui não há erro, há contexto.
Vermelho para o que é normal treina a equipe a ignorar vermelho.
⚠️ E o aviso **saiu do cabeçalho**: ele já esteve em três lugares ao mesmo
tempo, e três avisos iguais viram decoração que o olho pula.

**Excluir conversa** esconde para mim e não apaga para o outro — ver `docs/02`,
migração 038.

**Reagir e buscar, "como do externo" (16/10)** — *"verifique recursos de
reagir a mensagens internas, como do externo e pesquisar conteudo dentro das
conversar tbm"*.

- **Reagir:** botão de carinha nas ações do balão, os **mesmos seis** da Caixa,
  o meu marcado no seletor (clicar nele de novo tira). A reação fica pendurada
  no canto do balão; a conta aparece de **dois para cima**, e **passar o mouse
  diz quem reagiu** — diferença deliberada da Caixa: lá quem reage é o cliente
  e um "nós" coletivo, aqui são colegas. Apagada não oferece reagir.
- **Buscar:** lupa no cabeçalho da sala, mesmo gesto da Caixa (contador `3/7`,
  setas, `Enter` vai ao próximo, `Esc` fecha e **fechar limpa o termo**). Roda
  **no servidor** (`/api/chat/salas/{id}/buscar`), teto de 200 declarado.
  🚨 **A sala carrega as 500 mais recentes e não pagina**: acerto mais antigo
  que isso é achado e **dito** ("1 acerto é mais antigo que as mensagens
  mostradas aqui"), não rola para o nada nem vira "0" calado. Paginar o chat é
  outro trabalho — hoje a maior sala tem 330.
- **Busca da Caixa, junto (16/10):** passou a procurar também nas **conversas
  irmãs** (`_ids_do_historico`) — desde 07/10 a tela mostrava o fio inteiro e a
  busca olhava só a conversa aberta.

### `EML_1.1` — E-mail

**As 12 estrelas coloridas do Gmail somem da lista** — *"o tip 'YELLOW_STAR'
ajustar para 'Com estrela' como no gmail"*. A saída não foi traduzir:
`YELLOW_STAR`, `RED_STAR`, `BLUE_INFO` e as outras nove apontam para a **mesma
lista** que o `STARRED` já mostra como "Com estrela". Dois itens com o mesmo
nome seriam pior que um id feio.

**Tirar a estrela sai da lista** — *"tirar estrela não removeu ele da lista"*.
⚠️ **Só dentro de "Com estrela"**: na caixa de entrada, tirar a estrela não
muda nada sobre estar na caixa, e remover ali faria a mensagem sumir por um
motivo que não tem a ver com o lugar onde ela está.

**A assinatura por imagem voltou à tela** — *"assinatura por upload de imagem
oculto? onde foi parar"*. 🚨 **O backend estava inteiro desde a migração 017**:
rota de subir, de tirar, pasta por atendente, e o envio já embutia por CID.
Faltava só o controle na tela — o recurso existia e ninguém podia usar.
⚠️ Mostra o **nome** do arquivo, não a imagem: não há rota que devolva o
arquivo, e criar uma só para a prévia seria escopo que ninguém pediu.

**A leitura pagina, e o `puxar_desde` passou a valer** — *"pagine o gmail, o
puxar_desde tem que valer"*. 🚨 A listagem parava na primeira página e o Gmail
devolve os mais recentes primeiro: o cron relia os mesmos 40 a cada 2 minutos
e contava o resto como "repetidas", **com log de sucesso**. Faltavam 111
mensagens. A correção é a distinção entre **listar** (uma chamada por 500 ids)
e **baixar** (uma chamada por mensagem): o teto por execução foi para os
downloads, onde ele precisa estar.
⚠️ **Um número meu que a medição derrubou:** afirmei que o sistema "nunca
alcançou janeiro" olhando `recebido_em` — que é `now()`, a data em que o
painel importou. A data do e-mail é `enviado_em`, ia de 02/01 desde sempre, e
a lista já ordenava por ela.

### As 13 telas com cabeçalho — o ícone de ajuda

Ver `docs/03_Registro_Telas.md`, seção do `bi-question-circle`.

---

## CFG_0.1 — Configurações

**A casca com abas.** Criada em 27/08, a pedido do usuário: *"precisamos ter
uma aba para as configurações e os acionadores dos interruptores devem ficar
lá"*.

As seis telas `CFG_*` viraram abas dela — `IA`, `Canais`, `Automação`,
`Classificações`, `Sincronização`, `Telas` — e o grupo "Configuração" do menu,
que tinha seis linhas, passou a ter uma.

🚨 **NENHUMA DAS SEIS FOI REESCRITA.** Cada uma continua no seu arquivo, com
seu código, sua rota e sua permissão. As sete rotas montam a mesma casca, que
lê `meta.codigo` e abre na aba certa — é isso que faz **link antigo, favorito
e histórico do navegador continuarem funcionando**.

### A escada da IA — o motivo de tudo isto

Em 26/08 o usuário disse: *"não tem botão nenhum ali, nem por canal, nem por
prompt e nem por tipo"*. Os três botões existiam, **em três telas diferentes**,
e o journal mostrou que ele estava com o bundle certo — não era cache. O que
havia era um padrão:

| Onde | O que acontecia |
|---|---|
| `CFG_1.1` | "Ligar IA" era o **quarto botão de contorno** de uma fileira cinza |
| `CFG_5.1` | botão sempre `:disabled`, sem dizer o que o destravaria |
| `CFG_2.1` | a sala de ensaio **sumia inteira** quando faltava prompt — a tela escondia o caminho que levava ao prompt |

🚨 **A REGRA NOVA, E VALE PARA TODO DEGRAU: nada some.** Degrau travado fica
cinza, **com o motivo escrito** e o link para o degrau que o destrava. Botão
que desaparece não ensina nada; botão cinza que diz "precisa de prompt
publicado" ensina.

Os quatro passos, na ordem de uso:

| # | Degrau | Trava quando |
|---|---|---|
| 1 | **Prompt publicado** | nunca — é ele que destrava o resto |
| 2 | **Ensaio** | não há prompt publicado (o motivo vem do motor, não da tela) |
| 3 | **Tipos de contato** | o motor não está disponível. Mostra quantas pessoas os tipos ligados alcançam |
| 4 | **Canal de atendimento** | falta prompt, ou nenhum tipo ligado. **Desligar nunca trava** |

⚠️ **O passo 3 e o passo 4 são travas separadas de propósito.** Ligar um sem o
outro não põe a IA para responder ninguém, e a tela diz isso.

⚠️ **"Ligar IA" SAIU DA `CFG_1.1`.** O ato deliberado do `docs/04` continua
sendo um ato — a confirmação diz o que vai acontecer com o cliente do outro
lado, e o que **não** vai (a IA não responde nada que já esteja na caixa). Ele
só mudou de lugar. O chip **"IA no ar"** ficou em Canais: é estado, não
interruptor.

⚠️ **`aba_de` É APRESENTAÇÃO, NÃO PERMISSÃO.** As telas-aba continuam vindo em
`sessao.telas`, porque é essa lista que a guarda de rota usa. Quem não desenha
item de menu para elas é o `MenuLateral`.

🚨 **As provas montam o componente de verdade** (`src/configuracoes.teste.js`,
10 verificações). Três placares verdes deste projeto já não viram tela
quebrada: 677 com o painel derrubado, 1.322 com a trava só no comentário, 1.568
com o menu lateral morto. Teste que lê `.vue` como texto entraria na mesma
lista.

---

## CFG_1.1 — Canais

Sim: é onde o QR aparece e onde se vê o que está conectado.

```
┌─────────────────────────────────────────────────────┐
│ ATENDIMENTO            ● conectado                  │
│ +55 18 9xxxx-xxxx  ·  Baileys/QR                    │
│                                                     │
│ Pareado em      05/08/2026 14:32                    │
│ Conectado há    2 d 04 h                            │
│ Última mensagem 05/08/2026 16:41                    │
│ Reconexões(24h) 0                                   │
│ Versão WA Web   2.3xxx                              │
│                                                     │
│ [ Reconectar ]  [ Desconectar ]  [ Ver QR ]         │
└─────────────────────────────────────────────────────┘
```

**Estados:** `desconectado` · `aguardando QR` · `pareando` · `conectado` ·
`caiu`.

**O QR expira** (~60 s no Baileys): a tela **conta o tempo e renova sozinha**,
sem pedir F5.

### Registro que fica

Toda mudança de estado vira linha: quando, estado, e o motivo quando houver.
🚨 **É isso que responde "desde quando parou de chegar mensagem?"** — pergunta
que sem histórico não se responde, só se chuta.

**Settings aplicadas no pareamento:** `groupsIgnore: true`,
`syncFullHistory: false`, `readMessages: false`.

---

## CFG_2.1 — IA, prompt

### As camadas do prompt

```
1. QUEM SOMOS       Movisat, rastreamento de frotas. Tom, tratamento.
2. O QUE PODE FAZER consultar cliente/veículo/contrato/fatura (tool-calling)
3. O QUE NÃO PODE   prometer prazo, dar desconto, cancelar, falar de valor
                    que não leu, inventar protocolo
4. COMO TRIAR       identificar quem é -> entender o que quer -> resolver
                    se der -> transferir com resumo
5. PARA ONDE MANDAR a descrição de cada time (vem do CAD_2.2)
6. QUANDO CALAR     🚨 humano assumiu = IA muda e não volta sozinha
7. LIMITES DO CANAL "envio de arquivo ainda não disponível" — a IA avisa em
                    vez de prometer e falhar
```

**Sem menu numerado.** Está no escopo e é o ponto do projeto.

### Receptivo, com as camadas do bot

O MoviBot tinha fluxo fixo. Aqui a IA faz o mesmo trabalho conversando, mas as
**etapas continuam existindo** — só não aparecem para o cliente:

```
identificar -> entender -> consultar -> resolver ou transferir -> registrar
```

🚨 **Prompt versionado, e a conversa grava qual versão a atendeu.** Sem isso,
"a IA respondeu errado semana passada" é irrespondível.

### O que a tela mostra

Versão ativa · editor · **rascunho testável antes de publicar** · histórico
com data e autor · botão de voltar para a versão anterior.

⚠️ **Testar antes de publicar não é luxo:** prompt ruim em produção responde
errado para cliente de verdade, e não tem `Ctrl+Z`.

---

## CFG_3.1 — Sincronização

### O ponto dela

Responder **"o cadastro está atualizado?"** sem ter que confiar.

```
Última execução   05/08/2026 12:00   ✅
Lidos 1.964 · Criados 3 · Atualizados 41 · Sem mudança 1.920 · Erros 0
Duração 42 s                        [ Sincronizar agora ]
```

### Log de erro: sim, e ele separa três coisas

🚨 **`ok` / `vazio` / `erro` são estados diferentes.** Foi por não separar que
um painel acusou **76% de falha num sistema saudável** — a numeração do
Harmonit tem buracos, e resposta vazia **não é falha**.

| Estado | Significa | Aparece como |
|---|---|---|
| `ok` | veio dado | contagem |
| `vazio` | id não existe no Harmonit | contagem, **não é erro** |
| `erro` | timeout, 500, formato inesperado | **linha no log, com o id** |

🚨 O Harmonit responde *"encontrado"* como `list` e *"não encontrado"* como
`dict` — e o `dict` é *truthy*. **Checar o tipo, não a veracidade.**

Cada execução guarda: quando, origem (cron ou botão), as contagens, duração e
os erros com id. **Sync que só diz "ok" não serve para nada.**

---

## CFG_4.1 — Classificações

**Isto é o motivo do FECHAMENTO da conversa — não o papel do contato.**

| | Etiqueta de papel (CAD_1.2) | Classificação (aqui) |
|---|---|---|
| descreve | a **pessoa** | a **conversa** |
| dura | para sempre | uma conversa |
| quem põe | automático, do cadastro | o atendente, ao encerrar |
| serve para | achar e colorir | analytics: *no que gastamos atendimento* |

Sugestão inicial: `Dúvida de fatura` · `Solicitação de instalação` ·
`Manutenção` · `Rastreador sem sinal` · `Segunda via` · `Cancelamento` ·
`Comercial` · `Outro`.

⚠️ **`Outro` precisa de campo de texto obrigatório.** Sem isso vira o vale-tudo
onde metade das conversas acaba, e o analytics morre.

**Obrigatória no fechamento** — item 11 do escopo.

---

## CFG_9.1 — Registro de telas

Já implementada. **Regra que passa a valer:**

🚨 **Mudou rota, título, ícone ou permissão de uma tela? Atualiza
`movizap/telas.py` no MESMO commit.** O registro serve navegação, permissão e
auditoria: se ele mentir, o menu leva ao lugar errado e o log de auditoria
aponta para uma tela que já não é aquela. **Código nunca é reaproveitado** —
reusar faz o log antigo mentir.

---

## O que falta, e você não perguntou

| # | O que | Por quê |
|---|---|---|
| 1 | **Perfil do próprio usuário** | trocar a própria senha. Hoje o usuário vem do `.env` |
| 2 | **Notas internas na conversa** | recado entre atendentes que o cliente não vê. Sem isso vira grupo de WhatsApp paralelo |
| 3 | **Respostas prontas** | as 10 frases repetidas 50x/dia |
| 4 | **Busca no histórico** | *"o que esse cliente falou mês passado?"* |
| 5 | **Mensagem fora do horário** | resposta automática dizendo quando volta |
| 6 | **Transferência com resumo** | a IA escreve 2 linhas do que já apurou. Sem isso o cliente repete tudo e a triagem não valeu nada |
| 7 | **Auditoria de quem viu o quê** | ficha tem dado de cliente; quem abriu precisa ficar registrado |
| 8 | **Sinal de digitando / lida** | o cliente sabe que tem alguém do outro lado |

**Recomendo para a Fase 1:** os itens **2** e **6**. O 6 principalmente — sem
resumo na transferência, a triagem por IA não entrega o que promete.

Os outros cabem na Fase 2 sem prejuízo.

---

# Revisão das telas — 2026-08-25

> Escrito a partir dos pedidos do usuário em 25/08, com o estado de cada tela
> **medido no código e no banco antes de propor**. Substitui o
> `16_Repaginacao_das_Telas.md`, que era doc paralelo sobre este mesmo assunto
> e foi apagado: uma fonte só.

**Medido em 25/08:** 332 conversas (326 diretas, 6 grupos) · **211 sem cadastro
(64%)** · maior conversa com **776 mensagens** de um teto de 1.000 · 1.750 de
1.754 contatos como `cliente` · 5 atendentes ativos, nenhum com teto de
conversas · 7 times, todos com membro · 1 caixa de e-mail com 336 mensagens ·
Evolution **2.3.7** · escopo Google `gmail.modify` + `gmail.send`.

---

## INI_1.1 — no ar em 25/08; VARIANTE aprovada no ar em 09/12

### 🆕 09/12 — a variante "uma lista única de pendências"

```
Objetivo:     dele, 09/12: *"mockup 'Início — variante: uma lista única de
              pendências' aprovado"* (canvas FN2t8bYfwhS8BWMj3tEdBA, linha
              "Tela de Início — proposta e variante", a variante)
Hoje:         = o objetivo. De cima para baixo: cabeçalho "Início" + data +
              ajuda + canal Atendimento (conectado / "Desconectado — acione
              Iago"); barra "Você" (avatar com o ponto do status e a foto da
              Minha conta, status em menu, recado 139 sem seletor de validade
              -- grava "sempre" --, e UM botão de turno: Iniciar turno / Pausa
              / Voltar da pausa); agenda em faixa (próximo compromisso em
              destaque com "em N min" e "Entrar no Meet"; os seguintes em
              pílulas que abrem o evento); a lista "Para fazer" com filtros
              Tudo / Conversas N / Menções N / Agenda N; só owner, a faixa
              "Sistema" (canais e fila técnica) numa linha. Sem turno ou em
              pausa, a faixa pede o play e o resto fica esmaecido
Por quê:      a tela de número ("O seu dia", desfecho) não dizia O QUE fazer;
              a lista diz e leva lá (Abrir → /atendimento/{id}; Responder →
              /chat?sala={id}; Ver → /agendamentos)
Reavaliar se: ele pedir de volta algum número da tela antiga
```

- **Backend:** `inicio.resumo()` ganhou `para_fazer` (`_para_fazer`):
  `conversas` (minhas em aberto cuja ÚLTIMA mensagem é do cliente; adiada que
  não venceu fica fora; teto 30), `mencoes` (a mais recente de cada sala com
  menção não lida, pelo mesmo `lido_ate`) e `agendamentos` (hoje em São
  Paulo, sem cancelados). 🚨 Menção só para quem abre `ATD_6.1`, agendamento
  só para quem abre `ATD_7.1` -- resolvido em `inicio._pode_abrir` pela mesma
  `telas.pode_acessar` das rotas; sem a tela a lista nem consulta.
- **Saíram da TELA** (o JSON continua trazendo, a rota é aditiva): os cartões
  "O seu dia", o desfecho com período e o "Como você está configurado" (que
  também levava o aviso "sem jornada — a fila te conta como fora do
  expediente"). Decisão do mockup aprovado; se voltar a fazer falta, o dado
  já está na rota.
- Espera de 30 min ou mais aparece em vermelho (da proposta, mantido na variante).
- Provas: `tests/teste_inicio_para_fazer_0912.py` (6, inclusive permissão
  comparada por valor e agendamentos comparados com `agendamento.do_dia`) e
  `frontend/src/inicio_variante_0912.teste.js` (12). 📏 No ar em 09/12 17:39
  (`index-D-Wgzss-.js`; com o M5, os campos e o hub unificado: `index-n0QOMdf2.js`, 18:01); medido no mesmo minuto: Claudia com 25 conversas
  esperando, Erika/Ludmila/Thiago 2, os demais 0; 2 agendamentos hoje.

### A tela mostra desfecho, não só pendência (25/08 — SUBSTITUÍDO em 09/12 pela variante)

```
Objetivo:     a tela inicial responder "o que espera alguém" E "o que eu já
              concluí" -- o mini-CRM de atendimento que o usuário pediu
Hoje:         = o objetivo. Três faixas: o seu dia (esperando você,
              acompanhando, concluídos por você com período) · a operação (em
              aberto, sem dono, adiadas vencidas) · owner
Por quê:      decisão do usuário em 25/08. A régua anterior ("aqui não entra
              número, isso é relatório") era MINHA, e vale para VOLUME --
              mensagens processadas continua fora. Desfecho é o outro lado do
              que está aberto
Reavaliar se: a REL_1.1 nascer. Aí o que é análise sai daqui e fica lá; o que
              fica é o número do dia, com rota
```

### Canais só para owner, travado no servidor

```
Objetivo:     dado de owner não sair pela porta da frente
Hoje:         = o objetivo. `inicio.resumo()` não monta as chaves `canais`,
              `saude` e `alcance` quando quem pede não é owner
Por quê:      a CFG_1.1 é tela de owner desde sempre, e esta rota entregava a
              mesma informação para qualquer perfil. Esconder no `v-if` deixa
              a rota respondendo a quem souber pedir
Reavaliar se: — fechado
```

⚠️ (Até 09/12; a rota ainda manda, a tela não mostra mais.) No lugar, quem não é owner recebe **"Como você está configurado"**: perfil,
estado, jornada de hoje, times, filas que enxerga e se recebe transferência,
tudo só-leitura. Existe porque quem não é owner não abre CAD_2.1 nem CAD_2.2 e
não tinha **nenhum** lugar onde descobrir por que não vê uma tela ou uma fila —
a conclusão natural era "o painel está quebrado".

---

## ATD_1.1 / ATD_1.2 — caixa de entrada

### Concluir atendimento (no ar em 25/08)

Rótulo, comportamento e a coluna `resolvida_por` estão no `02_Modelo_Dados.md`.
O que é da tela: o botão diz **"Concluir atendimento"**, o modal avisa que a
conversa volta para "sem dono", e quando há gente acompanhando ele diz quantas
pessoas serão tiradas.

### A ordem da aba "Sem dono"

```
Objetivo:     "Sem dono" responder "o que ninguém assumiu ainda", em ordem de
              quem espera há mais tempo por resposta
Hoje:         ordena só por `ultima_atividade_em` -- e concluir não toca nesse
              campo, então a conversa concluída logo após a última mensagem
              FICA NO TOPO, acima de quem espera
Por quê:      o usuário descreveu o comportamento esperado em 25/08: a
              concluída "volta a ficar sem dono, mas vai para o fim da fila".
              Isso é ordenação explícita, não efeito colateral da data
Reavaliar se: — a construir no bloco 1: `ORDER BY (estado = 'resolvida'),
              ultima_atividade_em DESC`
```

### O botão `+` — falar primeiro com quem ainda não é cadastro

🚨 **Hoje não existe caminho de saída**: conversa só nasce quando CHEGA
mensagem (`garantir_conversa` roda no webhook). Não há tela para falar antes.

Spec, conforme o usuário em 25/08 (*"o foco do botão + seria enviar mensagem
para um número que ainda não temos salvo"*):

1. `+` logo depois da aba **Minhas**;
2. campo de número **ou** busca no cadastro;
3. 🚨 **valida se tem WhatsApp antes de enviar** — `/chat/whatsappNumbers`, que
   hoje só existe dentro de `scripts/verificar_whatsapp.py` e sobe para
   `evolution.py` como função. Cópia que diverge é defeito que esta base já
   pagou uma vez (ver `_condicao_busca`);
4. número que **não** tem WhatsApp não envia, e a tela diz isso — metodologia
   §4 proíbe enviar para `tem_whatsapp = false`;
5. envia a mensagem e abre a conversa já com dono (quem clicou);
6. **depois de enviar**, tenta identificar: casou com exatamente um cadastro,
   vincula; casou com vários, fica como sugestão, exatamente como a gaveta já
   faz hoje; não casou, nasce contato com `origem = movizap`;
7. **cadastrar cliente novo pela tela também entra** (resposta do usuário:
   "ambos").

⚠️ Um destinatário por vez neste caminho — não por regra de disparo, que caiu
(ver abaixo), mas porque este botão responde "falar com esta pessoa".

### Encaminhar entra, e a regra de "não é caixa de disparo" cai

```
Objetivo:     poder repassar o que já foi dito, de qualquer tipo
Hoje:         não existe. `enviar_texto` e `enviar_midia` são as duas únicas
              rotas do Evolution que o painel usa
Por quê:      decisão do usuário em 25/08: "pode sim, para todo tipo de
              mensagem, a regra que não é caixa de disparo pode cair já que
              voltamos ao projeto"
Reavaliar se: aparecer uso de encaminhar como disparo em massa. Aí o que
              falta é a ferramenta certa (lista, template, ritmo), não uma
              trava no encaminhar
```

⚠️ **Encaminhar não é disparo em massa.** Encaminhar leva uma mensagem
existente a destinatários escolhidos, com confirmação mostrando quais. Disparo
com lista, template e ritmo continua sendo outra construção — e quando for
pedida, o §4 da metodologia (ritmo, não rajada; teto por hora em código) vale
inteiro.

### Rolagem

```
Objetivo:     ninguém perder mensagem antiga, e a busca dentro da conversa
              nunca dizer "não achei" sobre algo que existe
Hoje:         1.000 carregadas de uma vez; a maior conversa tem 776
Por quê:      60 iniciais + 200 por vez, decisão do usuário em 25/08. A
              recomendação contrária do `05_Frontend.md` ("a saída é rolagem
              virtual, não baixar o teto") é justificativa escrita por MIM, e
              rolagem virtual está na lista de fechado como demanda que eu
              inventei
Reavaliar se: o navegador travar com 260 balões -- aí o problema é render, e
              aí sim a conversa é sobre virtualizar
```

🚨 **A busca dentro da conversa vai para o servidor no mesmo bloco.** Ela roda
hoje no navegador sobre o que foi carregado; paginar sem mover a busca faz ela
deixar de achar o que existe — e o usuário registrou em 25/08 que essa busca
"está ótima". É um item só, não dois.

### Margem lateral, e o que ela NÃO carrega

Faixa de 4px na borda esquerda do item, com **um significado só: conversa
direta × grupo**. É o fichário que o usuário pediu. "Não identificado" e
"concluída" continuam como chip — duas leituras na mesma faixa é a faixa não
querer dizer nada.

### Filtro: onde buscar, contato ou grupo, e tipo

Chips de `relacao` combináveis com Todas / Sem dono / Minhas / Time /
Bloqueados, entrando como mais uma condição no `listar()`.

🔵 **30/09 — três seções no painel do filtro**, pedido dele: *"no botão filtro
pode ter abas de opção como Contato; Grupos // Se é na conversa ou nome // e os
tipos em um grupo de 'Tipos' no filtro mesmo"*.

| Seção | O que oferece | Padrão |
|---|---|---|
| **Buscar em** | `Nome, telefone e empresa` · `O que foi dito na conversa` | só o primeiro |
| **Onde** | `Tudo` · `Contatos` · `Grupos` | Tudo |
| **Tipos** | os chips de `relacao` que já existiam | nenhum |

🚨 **"Onde" é FILTRO, NÃO ABA, de propósito.** A migração 027 criou uma aba
separada de grupo e a **028 desfez** — a decisão registrada é *"grupo e
conversa direta na mesma lista, como no WhatsApp"*. Um chip estreita quando se
pede; uma aba dividiria a lista por padrão e reabriria aquilo.

🚨 **Os dois interruptores de "Buscar em" não podem ficar desligados.**
Condição de busca vazia quer dizer "sem filtro", e a lista voltaria **inteira**
para quem digitou um termo — o pior resultado possível, e calado. A tela religa
o outro ao desmarcar o último; o backend, por garantia, cai no nome.

⚠️ **O padrão de `_condicao_busca` continua com mensagens LIGADAS**, porque a
função é compartilhada com o **Histórico** e mudar o padrão dela mudaria aquela
tela em silêncio. Quem nasce com mensagens desligado é a Caixa, em `listar`.

⚠️ **O placeholder do campo mudou junto**: era *"nome, telefone ou o que foi
dito"* e virou *"nome, telefone ou empresa"*. Com o conteúdo desligado por
padrão, o texto antigo prometia o que a tela deixou de fazer — o M12 outra vez.

🟡 **O que NÃO entrou, por decisão dele:** o selo de "por que esta linha casou"
(`no nome` / `na mensagem` / `no telefone`) e a contagem por escopo no topo do
resultado. Ficaram para depois.

### Ver ficha

Botão de contorno com o nome dentro (*"Ficha · Pastelaria Velasco"*) ou, sem
cadastro, *"Ficha · vincular"* em âmbar. Medido em 28/08: **231 das 381
conversas (61%) não têm cadastro**, então esse é o estado mais comum e é o
convite para resolver.

🚨 **O RÓTULO MUDOU EM 28/08, E POR UM DEFEITO MEU.** Ele estava escrito
*"Sem ficha — vincular"* desde 25/08 (`48bdfd4`), e ele disse: *"não vejo
mais a ficha nas conversas"*. A ficha estava lá o tempo todo — o botão é que
anunciava uma AUSÊNCIA em 61% das conversas, no lugar de anunciar uma porta.
A palavra "Ficha" agora abre os três casos; **o que distingue é o contorno
âmbar e o ícone, não a palavra**. Cor diz estado, palavra diz que coisa é.

---

## O que o WhatsApp tem e nós não temos — medido em 25/08

🚨 **Medido contra a instância real (Evolution 2.3.7)**, probando cada rota com
corpo vazio: 400 significa que a rota existe e recusou o corpo, nunca um envio.
Antes disso eu havia afirmado suporte de memória, que é o `M5`.

| Recurso | Rota | Estado |
|---|---|---|
| Reagir com emoji | `POST /message/sendReaction` | existe |
| Enviar áudio | `POST /message/sendWhatsAppAudio` | existe |
| Apagar mensagem enviada | `DELETE /chat/deleteMessageForEveryone` | existe |
| Marcar lida no WhatsApp | `POST /chat/markMessageAsRead` | existe |
| Enviar contato / localização | `sendContact` / `sendLocation` | existem |
| Digitando | `POST /chat/sendPresence` | existe |
| Arquivar conversa | `POST /chat/archiveChat` | existe |
| Responder citando | campo `quoted` do `sendText` | **parâmetro, não rota — só se prova enviando** |

Do nosso lado, faltam ainda: emoji no compositor, colar print (Ctrl+V), mídia
em tela cheia, rascunho por conversa, respostas rápidas (`/atalhos`), galeria
da conversa, fixar, silenciar grupo e info do grupo.

---

## EML_1.1 — e-mail

### Estrela, seleção e leitura

O escopo concedido é `gmail.modify` + `gmail.send` — o comentário no topo do
`gmail.py` diz `readonly` e **está errado**. Estrelar, marcar não lida e
arquivar não pedem consentimento novo.

Spec: ícone de estrela clicável na linha e no cabeçalho · caixa de seleção por
linha com barra de ações (lida · não lida · estrela · arquivar) · selecionar
tudo com contagem. *"Botão de leitura"* é **marcar como lida/não lida**,
confirmado pelo usuário em 25/08 — não é painel de leitura.

⚠️ Arquivar no painel arquiva **no Gmail também**, senão as duas caixas
divergem em uma semana e ninguém sabe qual é a verdade.

### Assinatura com imagem

`atendente.assinatura_imagem` existe desde a migração 017, guarda o **caminho**
(nunca os bytes) e `enviar._assinatura()` já a embute por **CID**. Falta rota de
upload e interface: duas abas, `HTML` e `Imagem`, com pré-visualização
renderizada; a ativa é a que sai no e-mail.

### Mais de uma caixa — cada um vê a que conectou

```
Objetivo:     um atendente poder ter a caixa dele e uma caixa compartilhada
              (sac@) lado a lado, sem login novo no painel
Hoje:         `email_conta` já é tabela de N contas e `ler()` já lê todas as
              ativas -- mas a listagem NÃO filtra por conta e
              `POST /api/email/enviar` faz `SELECT ... WHERE ativa LIMIT 1`.
              Com a segunda caixa, todo e-mail sairia pela primeira, calado
Por quê:      decisão do usuário em 25/08: "cada um vê a que logou no seu
              acesso... a Erika poderia logar o sac@movisat na caixa dela
              também, na outra aba"
Reavaliar se: alguém precisar ver caixa que não conectou -- aí quem concede é
              o owner, pela tabela de acesso, e não se duplica a caixa
```

🚨 **UMA caixa, N acessos — não N cópias da caixa.** `email_conta.endereco` é
UNIQUE e continua sendo: a caixa é sincronizada uma vez só. Quem vê é uma
tabela de ligação `email_conta_acesso (conta_id, atendente_id)`. Sem isso, o
dia em que a Karla também precisar do `sac@` esbarra no UNIQUE — e a saída
errada seria duplicar a conta, o que duplicaria a leitura e as mensagens.

Na tela: abas no topo, estilo pasta de planilha, com o endereço inteiro visível
na ativa e faixa de cor por caixa; o compositor herda a aba e mostra "De:" em
campo fixo; `conta_id` obrigatório na listagem e no envio — sem ele, erro,
nunca "escolhe a primeira".

### Design da tela

Três painéis fixos (pastas 240px recolhível · lista 380px · mensagem no resto).
Linha com remetente, assunto e trecho; não lida com barra de 3px à esquerda.
**Chip do cliente vinculado na linha** — é o que faz esta caixa valer mais que
o Gmail, e hoje o vínculo só aparece dentro da mensagem. Corpo com
`max-width: 68ch` pelo token `--largura-texto`, que existe e não é usado.
Compositor em gaveta lateral, não modal. Agrupamento por fio — `thread_externa`
é coluna e não é usada. Atalhos `j` `k` `e` `r` `s`.

---

## ATD_6.1 — chat interno

Estado hoje: pessoas e grupos misturados numa coluna, uma **fileira de botões
com o nome de cada atendente** embaixo, balões sem separador de dia, sem foto,
sem estado, `Ctrl+Enter` para enviar, sem busca, sem anexo, e o aviso "não
chega ao cliente" repetido **três vezes** na mesma tela.

Spec: seções **Pessoas** e **Grupos** com busca no topo (a fileira de botões
sai) · avatar com iniciais e cor derivada do nome — a função já existe pronta
na tela de e-mail · **ponto de estado no avatar**, de `atendente.estado`, que é
coluna e nenhuma tela usa · separador de dia e agrupamento de mensagens
seguidas · **Enter envia, Shift+Enter quebra linha** · um aviso de "interno",
não três · busca · linha divisória "novas" · anexo · menção `@nome`.

⚠️ **Continua sendo 1-a-1 mais grupos**, não canais por assunto — decisão do
usuário em 25/08: *"podemos criar grupos com os temas"*.

⚠️ **`Ctrl+Enter` fica na caixa de entrada.** Lá a mensagem vai para o cliente
e não volta; aqui é conversa de equipe, e a fricção não se paga.

### Emoji

Não existe biblioteca nenhuma no projeto (as dependências são Vue, vue-router,
bootstrap-icons e Vite/Vitest). **Grade própria, ~150 emojis curados, ~4 KB,
zero dependência**, servindo os dois compositores. Emoji é caractere de texto —
biblioteca só serve para *procurar*. Se faltar busca por nome, troca-se pelo
`emoji-picker-element` (40 KB) sem mexer no resto.

---

## CAD_1.1 / CAD_1.2 — clientes e contatos

🚨 **Cliente é EMPRESA, contato é PESSOA.** Cliente tem documento e **não tem
telefone**; contato tem os telefones (tabela própria, N por pessoa) e pode
existir sem empresa. **A conversa liga no contato, nunca na empresa** — um
número identifica quem fala, não a empresa do assunto; a empresa vem por
tabela, via `contato.cliente_id`. É por isso que existe a gaveta "Empresas
vinculadas": a mesma pessoa responde por várias.

Spec: mestre-detalhe lado a lado (hoje o detalhe abre embaixo da tabela e some
da vista) · ficha de cliente com contatos, telefones, se tem WhatsApp, últimas
conversas, últimos e-mails e **botão "Abrir conversa" por telefone** — hoje a
ficha não leva a lugar nenhum · filtro por relação e por "tem WhatsApp / não
verificado / não tem" (`tem_whatsapp` distingue NULL de false e isso não
aparece em tela nenhuma) · **marcação de relação em lote**, que é o que
destrava a automação por tipo · selo de origem · lista de duplicados por
documento ou telefone.

⚠️ Os papéis (assinar · central 24h · financeiro) continuam gravando e não
acionando nada. O aviso na tela fica.

---

## CAD_2.1 — atendentes, como controle de RH

🔵 **REPAGINADA EM 24/09, com as regras dele sobre os campos:**

| Campo | Owner | Admin | Atendimento/cadastro (Minha conta) |
|---|---|---|---|
| Nome de exibição | edita | edita | edita o próprio (*"pode ser alterado por todos os tipos"*) |
| E-mail | vê e edita | vê e edita | não vê (*"somente para admin e owner"*) |
| Login | vê e edita | não vê | não vê (*"oculto a todos menos owner, pois usamos o auth google"*) |
| Perfil | admin/atendimento/cadastro | atendimento/cadastro | só lê |

- **O Editar abre um modal** (`componentes/ModalEdicao.vue`): clique fora ou
  Esc, com mudança, pergunta *"Descartar"* / *"Continuar editando"*; no fim,
  *"Salvar"* / *"Cancelar alterações"*. Sem mudança, fecha direto. Arrastar
  uma seleção de dentro para fora não conta como clique fora.
- **Conta nova criada pelo admin nasce com login = e-mail**: o banco exige
  login e ele não vê o campo. Para ele, o e-mail é obrigatório na criação.
- **`owner` saiu do seletor de todos**: não se promove ninguém a owner, e a
  opção só dava erro ao salvar.
- 🚨 **"SEM SENHA" DEIXOU DE SER AVISO.** A entrada pelo Google casa pelo
  e-mail, sem senha (`google_auth.py`). A tela dizia *"conta sem senha existe
  mas não entra no painel"* -- falso para quem tem e-mail (os 11, medido em
  24/09; 2 deles sem senha). A coluna virou **"Entra por"**: Google, senha ou
  *não entra*.
- 🚨 **`offline` NÃO SE SALVAVA AQUI.** A Minha conta oferece quatro estados e
  o CHECK da 044 aceita quatro, mas `operacao.ESTADOS` tinha três: quem se
  marcasse *fora do expediente* não podia mais ser editado. Corrigido, e os
  rótulos agora são os mesmos da Minha conta.
- ⚠️ **PEDIDO DELE QUE NÃO ENTROU:** *"do Admin permite tem todos menos
  owner"* -- o admin deveria poder dar admin. A trava `_so_owner_da_admin`
  (🟡 minha) continua: removê-la foi barrado pelo classificador de permissões
  da sessão, e **ele decidiu mantê-la** (*"1 mantem, admin não vira owner"*).
- Resumo no topo (ativos, em aberto, concluídas 7d, sem como entrar), avatar
  com foto quando existe, times em chips.

🔵 **OS TIMES AQUI SÃO SÓ LEITURA DESDE 24/09** (mesma decisão, ver CAD_2.2):
chips com os times da pessoa e um link para Times. Desde a mesma data o
**admin** entra nesta tela, e duas travas 🟡 minhas o seguram: não edita a
conta do owner (o botão Editar nem aparece na linha dele) e não cria, promove
nem rebaixa admin — o seletor não oferece `owner` nem `admin` a ele. Para o
admin, o chip "Jornada" é só leitura: Configurações › Geral é do owner.

### O teto de conversas simultâneas sai da tela

```
Objetivo:     a tela não prometer comportamento que não existe
Hoje:         `atendente.max_conversas` é gravado e LIDO POR NADA -- nenhuma
              fila, distribuição ou transferência consulta a coluna, e os 5
              atendentes estão com NULL
Por quê:      decisão do usuário em 25/08: "essa função não precisa"
Reavaliar se: existir distribuição automática. Aí o campo volta com o
              comportamento junto, não antes
```

A coluna fica no banco: removê-la exige migração para ganhar zero.

### Exclusão é desligamento, e desligamento solta as conversas

🚨 **Não existe apagar, e não deve existir**: `conversa`, `transferencia`,
`mensagem` e `chat_mensagem` apontam para o atendente, e apagar a linha faria o
histórico mentir sobre quem atendeu.

⚠️ **O que falta é o que o desligamento NÃO faz hoje.** Ele só grava
`ativo = false`: as conversas da pessoa continuam com ela, os times continuam,
a senha continua. Quem sai da empresa com conversas abertas deixa dono que
nunca mais entra. Spec: ação nomeada **"Desligar atendente"**, com confirmação
dizendo o que acontece, devolvendo as conversas dele à fila e informando
quantas, tirando dos times e revogando a senha no mesmo ato; lista com filtro
Ativos / Desligados.

### Jornada com interruptor

```
Objetivo:     poder montar a escala sem que ela passe a valer antes da hora
Hoje:         a jornada existe em tabela, não bloqueia nada, e nenhuma tela
              mostra se a pessoa está no horário
Por quê:      decisão do usuário em 25/08: "pode colocar interruptor na
              configuração do owner de usar jornada ou não, daí pode montar
              ela mas deixando desligado"
Reavaliar se: — o interruptor É a condição de reavaliar. Ligar é decisão do
              owner, na tela dele
```

Spec: grade semanal com blocos e total de horas · coluna "está no horário
agora?" usando `atendente.fuso`, que existe e não é usado · interruptor
`jornada_ativa` na configuração do owner, **nascendo desligado** · e enquanto
desligado, nada na fila muda de comportamento.

⚠️ Mesmo ligada, a jornada **avisa, não bloqueia** — bloquear faria o atendente
fechar a conversa para se livrar dela, e aí o cliente some do radar de vez.

Mais na ficha: acesso (último login, tem senha, entra por Google ou senha,
convite pendente — `convite_token` existe e não aparece), assinatura de e-mail,
e `transferivel` (migração 013), que é o "não me mandem conversa" e não está em
tela nenhuma.

---

## CAD_2.2 — times

🟡 **REPAGINADA EM 24/09**: a edição abre no mesmo modal da CAD_2.1, com os
atendentes em cartões marcáveis; o cartão do time ganhou cabeçalho, contador
da fila em pílula, avatares sobrepostos e sombra ao passar o mouse. O texto
*"Três dos sete estão assim"* saiu do cabeçalho do arquivo: era do Chatwoot,
não daqui (corrigido na doc em 25/08, não no código).

🔵 **QUEM ESTÁ NO TIME SE DECIDE AQUI DESDE 24/09.** Decisão dele: *"vamos deixar a tela de times vincular os atendentes e no cadastro do atendentes pode ter os times dos quais são vinculados, mas só visualizar"*. O formulário do time ganhou **"Atendentes neste time"** (caixinhas dos ativos), e grava por
`PUT /api/times/{id}/membros`. Troca só o vínculo dos **ativos**: um inativo
que não aparece na lista não perde o vínculo por isso. A rota antiga
`PUT /api/atendentes/{id}/times` **saiu** — duas portas gravando o mesmo
vínculo, uma delas sem tela, é como uma some sem ninguém ver.
Desde a mesma data, a tela é permissão `equipe`: owner e **admin**.

Cartões em vez de tabela: nome, descrição (que é entrada da IA), membros como
avatares, transbordo como seta. **Cadeia de transbordo desenhada** — hoje é uma
célula com um nome e a cadeia inteira ninguém enxerga. Contagem de fila por
time no cartão. **Quem enxerga a fila deste time**
(`atendente_time_permissao` é eixo diferente de `atendente_time` e não aparece
em nenhuma tela; sem linha = vê a fila inteira, que é o padrão permissivo).

⚠️ Medido em 25/08: **os 7 times têm de 2 a 4 membros, nenhum vazio.** A
anotação de "3 times sem ninguém" é do **Chatwoot**, não daqui, e o bloqueio
que ela representava para a triagem por IA caiu.

---

## ATD_5.1 e ATD_3.1 — não mexer

Histórico e Informativos ficam como estão, por decisão do usuário em 25/08.

### ✅ Validado em 25/08 — o `+` e o filtro por tipo

Comportamento **real confirmado**, não spec:

| O quê | Confirmado |
|---|---|
| Número sem WhatsApp | recusa e **não cria conversa nenhuma** — nada é gravado antes de saber que dá para falar |
| Evolution mudo sobre o número | recusa também: `None` é "não sei", nunca "não tem" |
| Número já com conversa aberta | **abre a que existe**, não cria outra |
| Conversa nova | nasce com dono (quem clicou) e estado `humano` |
| Identificação | acontece **depois** do envio; um cadastro vincula, vários ficam como sugestão |
| Filtro medido | `sem_cadastro` 214 · `cliente` 126 · `tecnico` 0 · `sem_identificacao` 0 · sem filtro 343 |

`tests/teste_conversa_nova.py`, 18 testes, com envio e consulta ao WhatsApp
mockados por fixture `autouse` — depender de alguém lembrar de mockar é o
mesmo que não ter.

🚨 **A regra "o painel não é caixa de disparo" saiu dos docstrings** (decisão
do usuário em 25/08: *"elimine a regra e foco no escopo atual"*). O que fica no
lugar é a descrição do que cada função faz: `responder` responde uma conversa
que já existe; `iniciar_conversa` fala com quem ainda não escreveu.

⚠️ **Uma lição do próprio teste:** o mock de envio devolvia sempre o mesmo
`id_externo`, e a segunda mensagem sumia. Não era defeito do código — é a
trava de idempotência (`UNIQUE` em `mensagem.id_externo`) funcionando, porque
o Evolution reentrega. Mock que repete id acusa o código por defeito do teste.

### ✅ Validado em 25/08 — rolagem e busca dentro da conversa

O teto de 1.000 mensagens **saiu**. `TETO_MENSAGENS_NA_TELA` não existe mais, e
com ele saiu o aviso de "truncada" — ele existia porque não havia como buscar o
resto, e agora há.

| O quê | Confirmado na conversa 766, a maior (776 mensagens) |
|---|---|
| Abrir | 60 mensagens, `tem_anteriores: true` |
| Carregar anteriores | 200 por vez, e diz se ainda há mais |
| Busca | roda no servidor e alcança a conversa inteira |

**Paginação por cursor, não por `OFFSET`.** O cursor é o par
`(criada_em, id)` da mensagem mais antiga que a tela tem. Com offset, uma
mensagem nova chegando entre dois cliques empurra tudo e a pessoa vê a mesma
linha duas vezes, ou pula uma. E o par, não só a data: duas mensagens podem ter
o mesmo `criada_em` — o WhatsApp entrega em lote — e cortar pela data perderia
uma delas em silêncio.

🚨 **O acerto pode estar acima do que está carregado.** A busca vê a conversa
inteira; a tela, não. Sem tratar isso, o contador diria "3/7" e nada se
mexeria — pior do que não achar. `rolarAteAchado` carrega para trás até o balão
existir, com limite de voltas para nunca virar laço infinito.

⚠️ **O scroll é preservado ao carregar anteriores.** Guarda-se a altura antes
de prepender e recompõe-se depois; sem isso o conteúdo novo entra por cima e a
pessoa perde o lugar onde estava lendo.

### 🚨 O teto que quase se repetiu

A busca no servidor devolvia **exatamente 200** acertos numa conversa longa — o
próprio limite dela, calado. É a **mesma mentira por omissão** do teto de
1.000: quem procura conclui que achou tudo. Corrigido no mesmo bloco:
`TETO_ACHADOS_NA_CONVERSA` é declarado, a rota devolve `limitado`, e a tela
diz *"mostrando os primeiros 200 acertos"*.

Fica registrado porque o padrão é o que importa: **todo teto tem de aparecer na
resposta.** Um teto que ninguém vê não é limite, é dado sumindo.

---

# ✅ Validado em 2026-08-25 — o resto dos onze blocos

> ⚠️ **ESTA SEÇÃO EXISTE PORQUE EU PULEI A ETAPA 4 DO CICLO.** O `+`, a rolagem
> e a busca ganharam o "validado" no mesmo dia; os outros sete blocos foram
> entregues, testados e commitados **sem** o comportamento confirmado voltar
> para cá. Doc que descreve só metade do que existe manda quem lê procurar no
> código — e o código não conta por que uma coisa é assim.

---

## CAD_1.2 — classificar em lote

| O quê | Confirmado |
|---|---|
| Marcação em lote | teto de **500 por vez** |
| A resposta | diz **quantos mudaram**, não "ok" |
| Id repetido | conta uma vez |
| Id inexistente | não derruba o lote |
| Filtro por tipo | combina com a busca |

⚠️ **O teto não é medo do banco:** lote sem teto aceita "marcar a base inteira"
num clique, e não existe desfazer.

⚠️ **Pedir 40 e mudar 37** quer dizer que 3 já estavam assim — silêncio aqui
vira "marquei e não pegou".

🚨 **`cadastro.RELACOES` tinha ficado para trás da migração 029:** a rota
recusava, com "relação inválida", um valor que o banco aceita. Espelho que não
se atualiza junto vira mentira, e agora há teste lendo o CHECK do próprio banco.

---

## CFG_5.1 — Automação por tipo de contato

A tela que o registro de telas ganhou em 25/08. **Só owner.**

```
Objetivo:     a mensagem que chega ser filtrada antes de gastar atendimento
Hoje:         boas-vindas por tipo de contato, acionando de verdade e nascendo
              desligada. O interruptor de IA aparece TRAVADO, com o motivo
Por quê:      pedido do usuário em 25/08. `docs/09` item 4: configuração não
              afirma o que o código não faz -- e `canal.ia_ligada` é lido em
              quatro lugares sem que nenhum aja sobre ele
Reavaliar se: o `services/llm/` migrar. Aí o interruptor destrava num lugar só
```

| O quê | Confirmado |
|---|---|
| Ligar sem texto | **recusado** — mandaria mensagem em branco ao cliente |
| Grupo | nunca recebe saudação |
| Conversa em andamento | não recebe: só na **primeira mensagem de entrada** |
| Reentrega de webhook | não repete: a trava é `UPDATE ... WHERE boas_vindas_em IS NULL` |
| Autor da mensagem | `sistema`, não um atendente |
| Tempo de primeira resposta | **não** conta a saudação |

🚨 **CADA LINHA MOSTRA QUANTOS CONTATOS ALCANÇA.** Ligar "Cliente" hoje atinge
**1.750 pessoas** — o número precisa estar à vista na hora de ligar, e não
depois.

🚨 **`sem_cadastro` é linha da automação e NÃO é valor de `contato.relacao`.**
64% das conversas chegam de número sem contato nenhum: é o caso majoritário, e
sem essa linha ele não teria como ser configurado.

---

## EML_1.1 — o que entrou no e-mail

### Estrela, não lida, arquivar e lote

🚨 **NADA DISSO PEDIU CONSENTIMENTO NOVO.** O escopo é `gmail.modify` +
`gmail.send`; o cabeçalho do `gmail.py` dizia `readonly` e **estava errado**.
Foi a frase, não a permissão, que atrasou o recurso.

- `_mexer_rotulo` é **uma função, não três cópias**: estrela, não-lida e
  arquivar são a mesma chamada com rótulos diferentes
- **arquivar arquiva no Gmail também** — só aqui, as duas caixas divergem em
  uma semana e ninguém sabe qual é a verdade
- no lote, **um erro não derruba os outros**, e a dona da caixa é conferida
  **item a item**: um id alheio no meio de ids meus passaria despercebido
- `email_mensagem.estrela` é reflexo local do `STARRED`; quem manda é o Google

### Assinatura com imagem

Metade já existia desde a migração 017 e ninguém podia usar: a coluna estava
lá e `enviar._assinatura()` já embutia por **CID**. Faltava só a rota de
upload. O nome do arquivo **nunca vira caminho** — o diretório é nosso, por
atendente.

### Multi-caixa

```
Objetivo:     ter a caixa própria e uma compartilhada lado a lado, sem login
              novo no painel
Hoje:         = o objetivo. Abas por caixa, `conta_id` obrigatório na listagem
              e no envio, e cada atendente vê só o que conectou
Por quê:      decisão do usuário em 25/08. A migração 030 foi ANTECIPADA
              porque nenhuma rota filtrava por conta: o próximo login abriria
              a caixa do owner inteira -- 336 mensagens. Não dava erro
Reavaliar se: alguém precisar ver caixa que não conectou
```

🚨 **`POST /api/email/enviar` fazia `SELECT ... ativa LIMIT 1`.** Com uma caixa
acertava sempre; com a segunda, **todo e-mail sairia pela primeira**, calado, e
o destinatário responderia para o endereço errado.

⚠️ Caixa alheia responde **404, não 403**: dizer "existe, mas não é sua" já
entrega que aquele endereço está conectado por alguém.

### O fio, o cabeçalho e os atalhos

`thread_externa` era coluna desde a 014 e **nunca foi usada** — uma troca de
seis e-mails virava seis linhas idênticas. O maior fio da base tem 8 mensagens.
Cabeçalho fixo na leitura (rolar fazia sumir de quem a mensagem é) e atalhos
`j` `k` `r` `e` `u` `s`, **nunca dentro de campo de texto**.

---

## ATD_6.1 — chat interno

| Antes | Agora |
|---|---|
| pessoas e grupos misturados | duas seções, com busca |
| fileira de botões com o nome de cada atendente | some: buscar acha conversa E começa uma nova |
| sem estado | **ponto de estado no avatar** (`atendente.estado`, coluna que nenhuma tela usava) |
| balões sem separador | separador de dia e agrupamento de mensagens seguidas |
| `Ctrl+Enter` | **Enter envia, Shift+Enter quebra linha** |
| aviso "não chega ao cliente" **três vezes** | uma |

⚠️ **`Ctrl+Enter` fica na caixa de entrada**, onde a mensagem vai para o cliente
e não volta. Aqui é conversa de equipe: a fricção aparecia em toda mensagem.

**Emoji: grade própria, ~150 curados, ~4 KB, zero dependência.** Emoji é
caractere de texto — biblioteca só serve para *procurar*. `emoji-picker-element`
custa 40 KB e `vue3-emoji-picker` 90 KB, num bundle de 300 KB, para inserir um
caractere.

---

## ATD_1.2 — mídia do WhatsApp

Os cinco aprovados em 12/08, nunca começados até 25/08, mais o encaminhar.

| Recurso | Como ficou |
|---|---|
| **Reagir** | seis emojis, os mesmos do WhatsApp. **Emoji vazio TIRA a reação** — é assim que o WhatsApp desfaz |
| **Citar** | `quoted` é **campo do `sendText`, não rota**. Citar de outra conversa é recusado |
| **Áudio** | `sendWhatsAppAudio`, **não `sendMedia`** |
| **Tela cheia** | clique na imagem; a foto abria do tamanho do balão |
| **Colar print** | `Ctrl+V`, com nome carimbado pela hora |
| **Encaminhar** | até **5 por vez** (limite do próprio WhatsApp), chega como mensagem nova marcada |

🚨 **ÁUDIO PELA ROTA DE VOZ MUDA O QUE O CLIENTE VÊ.** Por `sendMedia` o mesmo
arquivo chega como anexo para baixar; por `sendWhatsAppAudio`, como mensagem de
voz com onda e tocar-seguido. A diferença é o recurso inteiro.

🚨 **A CHAVE DO WHATSAPP É RECONSTRUÍDA, NÃO GUARDADA.** Reagir e citar precisam
do trio `{remoteJid, fromMe, id}`; ele sai de `id_externo` + `direcao` + o
destino da conversa. Guardar o trio seria copiar o que já está lá.

⚠️ **Nota interna não reage nem é citada:** nunca foi ao WhatsApp, então não há
chave para apontar.

✅ **Encaminhar arquivo ENTROU em 26/08.** O arquivo é relido do disco e vai
junto com a legenda. O que esta nota dizia — mandar só a legenda seria pior que
recusar — continua valendo e virou regra: arquivo que sumiu do disco é
**recusado com o motivo**, nunca enviado só como legenda.

⚠️ **Reação do cliente ainda não é tratada:** chega como `reactionMessage` e cai
no ramo de "tipo ainda não tratado".

---

## CAD_1.1 · CAD_2.1 · CAD_2.2 — cadastro e operação

**Clientes:** a ficha mostrava dados e **acabava ali**. Agora traz últimas
conversas e e-mails com o id que abre a tela certa, botão **"Conversar"** por
telefone (**só onde há WhatsApp** — oferecer onde não há é oferecer erro), e o
alcance no topo, onde `tem_whatsapp` distingue NULL de false.

**Atendentes como RH:** em aberto, concluídas na semana, "está no horário
agora?" e total de horas.

```
Objetivo:     montar a escala sem que ela passe a valer antes da hora
Hoje:         interruptor `config.jornada_ativa`, nascendo DESLIGADO
Por quê:      decisão do usuário em 25/08
Reavaliar se: — o interruptor É a condição. Ligar é decisão do owner
```

🚨 **"SEM JORNADA" E "FORA DO HORÁRIO" SÃO ESTADOS DIFERENTES.** Sem a
distinção, quem nunca cadastrou escala aparece como fora do expediente — e isso
lê como defeito. Medido: nenhum dos 5 tem jornada.

🚨 **DESLIGAR SOLTA AS CONVERSAS.** O que faltava não era o botão, era o efeito:
desativar gravava `ativo = false` e nada mais, e quem saía com 12 conversas
abertas deixava dono que nunca mais entra — **invisíveis**, porque não aparecem
em "sem dono" (elas *têm* dono). Agora voltam para a fila, os times são
desfeitos e senha e `google_sub` são revogados. O histórico continua com o nome.

⚠️ **O teto de conversas saiu da tela**: era gravado e lido por nada. A coluna
fica no banco — removê-la exige migração para ganhar zero.

**Times em cartões:** fila por time, cadeia de transbordo desenhada em dois
elos, e **quem enxerga a fila** (`atendente_time_permissao`, eixo diferente de
`atendente_time`, que não aparecia em tela nenhuma). Lista vazia ali significa
que **todo mundo vê** — padrão permissivo da 001.

---

## O redesenho — e por que ele não é bloco separado

⚠️ **EU TINHA POSTO DESIGN COMO ITEM 13 DE 13.** O usuário corrigiu em 25/08,
olhando um filtro que eu tinha entregue como fileira de chips: *"ficou horrível
assim, onde foram parar as demandas de design e UX/UI?"*. Design deixou de ser
bloco e virou **condição de entrega** — nenhum bloco fecha com a tela em estado
pior do que começou.

O que mudou de fundo nas duas telas do dia a dia:

- **filtro dentro do campo de busca**, não numa fileira de chips: buscar e
  filtrar são a mesma pergunta, e separá-las enchia a coluna de botões
- caixa de entrada: **4 chips do mesmo peso viraram 2 números com hierarquia**;
  abas como controle segmentado; avatar com cor **derivada** do nome (a lista
  recarrega a cada 8 s — cor sorteada destruiria o reconhecimento); prévia
  truncada em uma linha (altura variável impede varrer); **separador de dia**
- e-mail: linha única virou **duas alturas de informação**; não lida com barra
  de 3px (negrito muda a largura das palavras e faz a lista tremer); estrela
  clicável fora do que abre; **chip do cliente na lista**, que é o que esta
  caixa tem e o Gmail não

---

## 🚨 A auditoria do mesmo dia — seis defeitos meus

Nenhum quebrava nada. Todos faziam a coisa errada em silêncio, com a suíte
inteira passando. Ficam aqui porque o padrão é o que importa.

| # | Defeito | Por que passou |
|---|---|---|
| 1 | **Encaminhar tornava quem clicou dono de até 5 conversas** | `responder` tem "quem responde assume", e encaminhar o reusava sem pensar. Há 336 conversas sem dono |
| 2 | **Encaminhar não exigia estar na conversa de origem** | era o único caminho de escrita sem `_exige_estar_na_conversa` |
| 3 | **A saudação dispararia em conversa em andamento** | a trava era só `boas_vindas_em IS NULL`, e as 332 conversas existentes têm o campo nulo |
| 4 | **A fila da automação era lista de módulo** | `processar_pendentes` roda no laço E na rota; o `clear()` de um apagava o do outro |
| 5 | **O microfone não era solto ao sair da tela** | tratei o `onstop` e esqueci a saída pela porta |
| 6 | **A citação não era limpa ao trocar de conversa** | o backend recusa, mas a tela mentia até a pessoa tentar |

⚠️ **O teste da automação passava porque a fixture criava conversa SEM MENSAGEM
NENHUMA** — um estado que não existe na vida real. Teste que monta cena
impossível aprova regra frouxa.

🚨 **A REGRA QUE FICOU:** *todo teto tem de aparecer na resposta.* A busca
devolvia 200 acertos calada — a mesma mentira por omissão do teto de 1.000
mensagens. Vale para qualquer limite novo.

---

# 2026-08-26 — o que mudou nas telas

⚠️ **ESTA SEÇÃO EXISTE PORQUE O DOC TINHA ATRASADO.** Ele perguntou, em 26/08,
se a documentação das telas estava em dia. Estava para o **registro** (as 20
telas do `movizap/telas.py` aparecem todas no `docs/03`), e **não estava para o
conteúdo**: este arquivo ainda dizia *"encaminhar arquivo ainda não"* depois de
o encaminhar arquivo existir. Ficou a trava
`tests/teste_telas_documentadas.py`, que reprova tela sem seção aqui.

## CFG_2.1 — a sala de ensaio

O `docs/04` sempre teve uma sequência de ativação de quatro passos: parear o
chip, conferir que a mensagem chega, **validar o bot respondendo**, ligar o
interruptor. O passo 3 não tinha como ser cumprido — não havia motor.

| O quê | Onde |
|---|---|
| Campo com o **número da conversa** e uma pergunta opcional | fim da CFG_2.1 |
| Devolve o texto, as **ferramentas** que ela usou e a **ação** que teria tomado | balão, no formato de mensagem |

🚨 **ENSAIAR NÃO É OPERAR.** Roda o motor inteiro — prompt publicado, catálogo
de ferramentas, modelo — e **não envia, não grava, não transfere e não liga
nada**. Ele mostra o que ela *teria* feito. Se ensaiar operasse, não seria
ensaio, e o primeiro erro da IA aconteceria em público.

⚠️ **A seção só aparece com o motor disponível.** Sem chave ou sem versão de
prompt publicada, no lugar dela fica o motivo escrito.

## CFG_5.1 — o interruptor de IA destravou

Até 25/08 o botão de IA aparecia **cinza com o motivo**, porque não havia
motor. Ele agora liga e desliga de verdade — e continua cinza, com o motivo,
sempre que o motor estiver indisponível. **A tela não decide:** `ia_disponivel`
vem do próprio motor.

🚨 **LIGAR AQUI NÃO PÕE A IA NO AR, E A TELA DIZ ISSO.** São duas travas
separadas de propósito: aqui é o **filtro por tipo de contato**; quem coloca no
ar é o interruptor do **canal**, na CFG_1.1. Sem esse aviso, alguém liga
"Cliente", sai da tela achando que a IA está atendendo, e nada acontece — o
pior tipo de silêncio.

⚠️ **O alcance aparece na hora de ligar:** *"ligar a IA aqui a coloca para
conversar com 1.750 pessoas"*. É o mesmo número que a saudação já mostrava, na
mesma lógica.

## CFG_1.1 — "Ligar IA", o ato

Botão novo no cartão do canal, e um selo **"IA no ar"** antes do estado da
conexão — é a informação mais consequente da tela.

🚨 **A CONFIRMAÇÃO DIZ O QUE VAI ACONTECER, E O QUE NÃO VAI:** que ela passa a
responder sozinha, e que **não responde nada que já esteja na caixa** — só o
que chegar depois do clique. Sem essa segunda frase, ligar responderia às 363
conversas abertas.

⚠️ **Só no canal de atendimento.** O informativo é disparo; a rota recusa e a
tela nem oferece.

## ATD_1.2 — reação do cliente

| Antes (até 25/08) | Agora |
|---|---|
| a reação virava **uma mensagem** `[reactionMessage — tipo ainda não tratado]` no meio da conversa | ela fica **pendurada no balão reagido**, como no WhatsApp |
| um emoji só, o nosso | **lista agrupada por emoji, com a contagem** a partir de 2 |
| — | a **nossa** fica com a borda de acento, no balão e no seletor |

🚨 **Eram 161 mensagens falsas em conversas reais.** 159 foram recuperadas para
o lugar certo e as falsas apagadas; **2 ficaram**, porque reagiam a mensagens
anteriores ao painel.

⚠️ **A conta só aparece a partir de dois.** Num grupo, "👍 3" é informação; numa
conversa direta, "👍 1" seria ruído em todo balão.

## ATD_1.2 — encaminhar arquivo

**O arquivo vai junto, com a legenda.** O aviso no modal diz isso antes do
clique, junto com o teto de 25 MB.

⚠️ **A falha agora diz o MOTIVO, não só o número.** "1 não deu" manda o
atendente adivinhar; com arquivo o motivo costuma ser o teto, e é isso que ele
precisa ler para não achar que o número está errado.

🚨 **Arquivo que sumiu do disco é RECUSADO.** Mandar só a legenda deixaria o
outro lado sem o anexo — e o balão diria "encaminhada".

## ATD_1.2 — a ficha ganhou o TIPO da pessoa

**Apontado por ele em 26/08:** a faixa mostrava empresa, CNPJ e e-mail, e não
mostrava nem deixava escolher o tipo — cliente, técnico, fornecedor, lead.

🚨 **ISSO DEIXOU DE SER ETIQUETA DE CADASTRO EM 25/08.** O tipo decide se a
**saudação automática** dispara e, desde 26/08, se a **IA atende**. Quem fala
com a pessoa é quem sabe o que ela é; mandá-lo a outra tela para marcar isso é
o caminho que ninguém faz.

⚠️ **Quem não tem `CAD_1.2` vê o tipo, mas não troca.** A rota exige essa
permissão, e oferecer um seletor que responde 403 é pior que mostrar o valor —
o frontend desenha, não decide.

## ATD_1.2 — o alinhamento do fio com o compositor

**Apontado por ele em 26/08**, e os dois defeitos eram reais:

| Sintoma | Causa | Correção |
|---|---|---|
| o campo de escrever parecia **mais estreito** que as mensagens | o fio usava `--e-3` de margem lateral e o compositor vive em `.cartao__corpo`, que usa `--e-4` — 4px de cada lado | o fio passou a usar o **mesmo token**, não um ajuste a olho |
| o fio rolava numa **janelinha** com metade da tela vazia embaixo | `max-height: 52vh` fixo | a coluna virou pilha com altura, e o fio **ocupa o que sobra** |

⚠️ **`max-height`, não `height`:** conversa curta continua sendo um cartão
curto, sem vão cinza embaixo. **Altura fixa em `vh` é chute sobre o monitor de
quem usa.**

⚠️ **A ficha também passou a saber encolher.** Com a coluna tendo altura, uma
ficha de pessoa com muitas empresas empurraria o fio e o compositor para fora
do cartão — e `.coluna { overflow: hidden }` cortaria **em silêncio**, sem
barra para rolar.

---

# ✅ Validado em 2026-08-28 — a ficha, o modal de vínculo e os rótulos

> 🚨 **AS TRÊS COISAS DESTA RODADA SÃO O MESMO DEFEITO**, e nenhuma delas era
> função quebrada: em todas, o mecanismo respondia e a **palavra que levava
> até ele** tinha sumido da tela. Ele achou as três usando; eu não achei
> nenhuma com suíte verde e build limpo.
>
> ⚠️ **A trava nova:** antes de mexer em rótulo de botão que já existe, rodar
> `git log -S"<o texto atual>"`. Se a palavra já esteve na tela e saiu, é
> **regressão** e se trata como regressão — não como ajuste de desenho.

## ATD_1.2 — vincular empresa virou modal

Pedido dele: *"ao selecionar algumas empresas pelo campo de busca, na ficha,
para vínculo, não está exibindo claramente, verifique o uso de uma caixa
modal, acaba sendo uma saída para não ficar espremendo as coisas"*.

```
Objetivo:     escolher a empresa sem disputar altura com o resto da ficha
Hoje:         modal próprio (`painelAcao === 'vincular'`), 560px, com os
              candidatos por telefone antes da busca e a lista dos achados
              em largura cheia
Por quê:      a gaveta tem teto de 42vh e carregava, ACIMA da lista, o nome,
              o telefone, o botão de empresas, o Tipo, o selo do Bitrix, um
              parágrafo e o campo de busca -- os 10 resultados caíam em ~180px
              numa janela de 900px, com uma SEGUNDA barra de rolagem
Reavaliar se: o modal atrapalhar quem quer ler a conversa enquanto procura a
              empresa. Aí o certo é gaveta lateral, não modal
```

⚠️ **A gaveta ficou com o que é ESTADO** (quem é, que tipo é, o que o Bitrix
acha) **e o modal com o que é ESCOLHA.** Era a mistura dos dois no mesmo teto
que espremia.

| O quê | Confirmado |
|---|---|
| O teto de 10 da rota | **aparece na tela**: *"Mostrando as 10 primeiras"* |
| Empresa sem CNPJ | a linha diz **"sem CNPJ"**, não fica em branco |
| Fechar o modal | limpa o termo e os achados, como os outros painéis |
| O modal fecha | **no sucesso, não no clique** — falha precisa de lugar para aparecer |

🚨 **`limparPaineis()` passou a limpar o termo do vínculo.** Sem isso, quem
procura "Velasco", desiste e abre o vínculo de OUTRA conversa encontraria a
lista anterior já montada — e um clique ali vincularia a empresa certa ao
telefone errado.

## ATD_6.1 — "Criar grupo" voltou a ter texto

Ele perguntou: *"o botão de + não tem opção para criar o grupo"* e, depois,
*"não tínhamos uma demanda de criar o grupo que havia sido entregue?"*.

**Tínhamos.** A demanda é dele (*"podemos criar grupos com os temas"*, 25/08) e
a função foi entregue em **12/08** (`e6eaef8`), com o texto "Criar grupo" na
tela. Em **25/08** (`dbb0600`), refazendo o chat interno, **eu** troquei o
botão por um quadrado de 30px só com o ícone `bi-people`, deixando a palavra
apenas no `title`.

```
Objetivo:     a função entregue continuar achável
Hoje:         botão com ícone E texto, e `.ci__topo` com `flex-wrap` para o
              par busca+botão não se espremer na coluna estreita
Por quê:      regressão minha numa demanda dele já entregue -- a função nunca
              parou de funcionar e ficou inalcançável por três semanas
Reavaliar se: nada. É restituição, não escolha de desenho
```

⚠️ **`title` não é rótulo.** O balão do navegador demora cerca de um segundo e
**não existe em toque** — quem não passa o mouse nunca descobre o que o
quadrado faz.

## ATD_1.2 / EML_1.1 — a régua dos rótulos

**O ícone fica sozinho quando as duas coisas valem: é convenção do gênero e
mora colado ao campo que serve. Ganha palavra o que age sobre a conversa.**

O teste da régua era a própria barra de ações: **cinco botões só de ícone e um
com texto** — e o único legível era "Concluir atendimento", o que encerra.

🚨 **O par perigoso:** *devolver à fila* e *sair da conversa* eram **duas setas
apontando para a esquerda, lado a lado** (`arrow-return-left` e
`box-arrow-left`), fazendo coisas diferentes — uma larga a conversa para a
fila, a outra tira você dela.

| Ganharam palavra | Continuam só ícone |
|---|---|
| Transferir · Convidar · Devolver à fila · Sair · Arquivar (EML) · Criar grupo (ATD_6.1) | lupa · funil · clipe · microfone · emoji · X · anterior/próxima ocorrência · `+` nova mensagem · envelope de não-lida |

⚠️ **O `+` passa na régua e ainda assim confundiu.** "Nova mensagem" e "novo
grupo" são a mesma intenção para quem vem do WhatsApp, e no painel moram em
telas diferentes. Isso **não se conserta com texto no botão** — depende de
decidir se criar grupo do WhatsApp entra no escopo. **`evolution.py` só LÊ
grupo** (`participantes_do_grupo`, `nome_do_grupo`); criar não existe.

## EML_1.1 — a tela deixou de mentir sobre si

O cabeçalho dizia *"Por enquanto dá para ler e consultar. Responder pela tela
vem em breve"* — e a tela tem **Responder** (`Email.vue`), **Encaminhar**,
atalho `r` e a rota `/api/email/enviar` no ar. O `gmail.send` já estava em
`google_auth.ESCOPO_CAIXA`; o comentário de lá também dizia "SÓ LEITURA".

```
Objetivo:     a tela não anunciar capacidade que já tem, nem prometer o que
              já entregou
Hoje:         ícone de ajuda dizendo o que ela faz de verdade; os dois
              comentários obsoletos corrigidos no fonte
Por quê:      o texto era verdade quando foi escrito e nunca fez parte da
              entrega seguinte voltar e matá-lo
Reavaliar se: nunca. Texto que descreve capacidade existente é defeito
```

⚠️ **A trava:** entrega de função nova inclui **varrer o que a tela diz sobre
si mesma**. Tela que anuncia "vem em breve" ou recebe o recurso, ou perde a
frase — as duas coisas convivendo é a tela mentindo.

## Como isto se testa

`frontend/src/ficha_e_rotulos.teste.js`, **12 verificações**, monta as três
telas de verdade.

🚨 **ELE AFIRMA TEXTO VISÍVEL, NUNCA `aria-label` NEM `title`.** Foi
exatamente a confusão entre os dois que deixou o "Criar grupo" inachável: o
`aria-label` estava lá, perfeito, e a tela não dizia nada. `wrapper.text()` só
devolve o que está escrito — é a única afirmação que responde *"dá para
achar?"*.

⚠️ **Não substitui abrir a tela.** Isto prova que a palavra está no DOM; que
ela **cabe**, e onde, só o uso diz. Por isso esta seção fecha em *entregue*,
e vira **Validado** quando ele abrir.

---

## O tipo do contato: um campo, uma cara (28/08)

Pedido dele: *"o tipo… pode ser um botão menor e mais aderente ao design"*.

```
Objetivo:     o tipo ler como etiqueta, não como formulário, e ser o MESMO
              controle nas duas telas onde ele aparece
Hoje:         `<select class="campo__entrada campo__entrada--compacto">` na
              ficha da conversa (ATD_1.2) e na ficha do contato (CAD_1.2),
              com a classe definida UMA vez em `componentes.css`
Por quê:      pedido dele. E a primeira proposta minha (chip + popover só na
              conversa) foi recusada na validação: o mesmo campo passaria a
              ter duas aparências no mesmo sistema
Reavaliar se: a lista de 8 tipos crescer a ponto de o `<select>` nativo
              atrapalhar. Aí a saída é popover NAS DUAS, nunca em uma
```

🚨 **O QUE NÃO ENCOLHEU, E POR QUÊ.** `font-size` continua **16px** e a altura
**44px**: abaixo de 16px o iOS dá zoom sozinho ao focar, e 44px é o alvo de
toque mínimo — regra do padrão dos quatro painéis (05/08), que ganha do
"menor". O que encolheu foi a **largura e o peso**: o campo deixou de ocupar a
linha inteira, ganhou raio de chip e fundo `--superficie-2`.

⚠️ **Continua sendo `<select>` nativo.** Teclado, leitor de tela e a roda do
iOS vêm de graça; popover próprio reproduz isso com dívida.

⚠️ **Os dois tetos por tela saíram** (`.gaveta__tipo`, 12rem, e `.cad__relacao`,
14rem). Quem dimensiona é a classe compartilhada — teto por tela devolveria a
divergência que esta mudança existe para fechar.

### Como isto se defende

`ficha_e_rotulos.teste.js` afirma que **as duas telas usam a mesma classe**. É
afirmação sobre a fonte de propósito: ela não defende o render de hoje, defende
a **próxima edição** — foi por edição isolada numa tela só que o "Criar grupo"
e o rótulo da ficha se perderam.

### A pergunta dele que derrubou a proposta anterior

*"ficou aderente? recursos relacionados se mantêm? tem o melhor caminho?"* —
as três respostas mudaram o trabalho, e eu não as tinha feito antes de propor:

1. **Aderente: não.** O tipo já era `<select>` em `<dl>` nas duas telas; eu ia
   quebrar a consistência que existia, invocando o padrão `.filtro` — que é de
   escolha MÚLTIPLA sobre lista, e o tipo é valor ÚNICO de um registro. Peguei
   o padrão pela aparência, não pela função.
2. **Recursos relacionados: não todos** — ver a seção do E.1, ainda aberto.
3. **Melhor caminho: separar.** O controle menor não depende de decisão dele,
   não cria registro e não mexe em automação. Criar contato pela conversa
   carrega tudo isso e continua esperando.

---

## Migração 039 e o backup que não existia (28/08)

Ele perguntou: *"na aba 'minhas', porque continuam conversas lá que eu
encerrei?"* — e mandou auditar antes de corrigir: *"antes de rodar a migração
039, audite e valide backup"*. A auditoria achou coisa maior que a migração.

### 🚨 O backup do banco do MoviZap NÃO EXISTIA

O cron salvava o banco do hub-fotos (03:00) e o do MoviChat (03:30). O
`backup_projetos.sh` (02:00) empacota o **diretório** `movizap_painel` —
código, docs, migrações — e **não toca no banco**. Busca por qualquer `.sql`,
`.dump` ou `.pgdump` do MoviZap em `/home/claude`, `/var/backups`, `/opt` e
`/srv`: **zero arquivos**. São 192 MB, 37 tabelas, o histórico de atendimento
inteiro. Código se reconstrói do git; isto não.

Agora: `scripts/backup_db.py`, no cron às **02:40**, retenção de 14 dias.

- 🚨 **A senha sai do `.env` dentro do processo** e vai para um `.pgpass` 0600
  apagado no `finally`, inclusive quando o dump falha. Nunca em `argv` — os
  dois scripts antigos usam `PGPASSWORD=<valor> pg_dump`, e `argv` o `auditd`
  grava. É a regra que o `aplicar_migracao.py` já tinha escrito aqui.
- ⚠️ **O arquivo só vira definitivo depois de ABRIR** e de conter as 7 tabelas
  essenciais. Backup que não abre é pior que backup nenhum: dá confiança.

### O defeito que a própria verificação pegou

Na primeira execução o `pg_dump` gravou **SQL cru dentro do `.gz`**: passar um
`gzip.GzipFile` como `stdout=` do subprocess não comprime — o subprocess usa o
`fileno()`, que é o do arquivo de baixo. O `pg_dump` devolveu **0**, satisfeito,
e o arquivo ficou com nome de comprimido e conteúdo de texto. Quem pegou foi a
conferência, não o código de retorno. Hoje o dump vai por um cano e a
compressão é feita em Python.

### O backup foi VALIDADO, não declarado

1. `gzip -t` íntegro; **28 MB, 37 tabelas, 107.775 linhas**.
2. As 3 linhas-alvo estão no dump com o `atendente_id` de antes — prova de que
   ele carrega o que o rollback precisaria.
3. **Restauração de verdade**, em banco separado (`movizap_restore_teste`), com
   `ON_ERROR_STOP=1`: **zero erros**.
4. Contagem tabela a tabela contra o vivo. `conversa`, `contato`, `cliente`,
   `atendente`, `conversa_participante`, `email_mensagem`: iguais. `mensagem` e
   `webhook_evento` divergiam — e a divergência foi **provada** como tráfego
   posterior: o restaurado termina exatamente no evento **45876 (10:00:47)**, e
   toda linha a mais no vivo tem carimbo depois disso.
5. Banco de teste removido.

⚠️ **Restauração exige `vps-root`:** o papel `movizap` tem `rolcreatedb = false`.
Foi autorizado por ele para esta operação, e só para ela.

### A migração

```
Objetivo:     conversa concluída não ficar na lista de ninguém
Hoje:         as 3 concluídas do painel inteiro estavam com dono preso -- 100%
              delas --, e uma com participante sem `saiu_em`
Por quê:      a regra está certa desde a 029 (25/08 10:27); as três foram
              concluídas ANTES dela, a última por 1h40. A 029 mudou o
              comportamento e não corrigiu as linhas que já existiam
Reavaliar se: nada. É correção de dado, e não se repete
```

🚨 **A ORDEM É A REGRA.** `resolvida_por` era NULL nas três, e `atendente_id`
era o ÚNICO lugar onde o autor do fechamento existia — por isso a cópia e a
limpeza vão na MESMA instrução. E `saiu_em` recebe a data da **conclusão**, não
`now()`: datar com hoje faria o histórico dizer que a pessoa ficou dentro da
conversa por 11 dias.

**Conferido relendo o estado:** 0 resolvidas com dono · 0 participantes presos ·
`resolvida_por` preenchido nas três (2157 Erika, 12778 e 12826 Iago) ·
`conversas.listar(atendente_id=121)` devolve **0** · 82 testes de conversa,
conclusão, fila, participantes e caixa por atendente passando.

⚠️ **A 039 quase não rodou.** O `aplicar_migracao.py` recusa arquivo que não
registra a própria versão em `schema_migracao`, e a minha primeira versão não
registrava. Achado na auditoria de backup, não em teste.

⚠️ **O dump avulso foi apagado após o êxito, por decisão dele.** Fica o
`backups/db/desfazer_039.sql` — rollback de uma linha, com os valores lidos
imediatamente antes de aplicar — e a rotina diária a partir de hoje.

---

# ✅ Validado em 2026-08-28 — os textos educativos saíram das telas

Pedido dele, com a régua dentro do próprio pedido: *"as mensagens que ficam
aparecendo ainda estão pelo sistema todo, e já pedi ocultação dela… ocupam
espaços úteis… já entendeu o padrão? elas ajudaram nas etapas de lógica, mas
agora em teste 'sujam' a tela"*.

```
Objetivo:     a tela dizer o que É e o que vai ACONTECER, não por que ela foi
              desenhada assim
Hoje:         143 textos fixos de 6+ palavras no painel, e o que sobrou é
              rótulo, estado vazio, dica de campo e o conteúdo DENTRO do ícone
              de ajuda -- que é o texto já recolhido
Por quê:      pedido dele. O texto de projeto serviu enquanto a lógica estava
              sendo construída; em uso ele come a altura que é do trabalho
Reavaliar se: alguém de fora do time começar a errar o uso de uma tela por
              falta do texto. Aí a resposta é o ícone de ajuda, não a faixa
```

## A régua, e ela veio de um exemplo dele

> *"376 conversa(s) sem triagem. Quem atribui o time é a triagem, e a IA está
> desligada — então hoje a triagem é manual: abra, leia e transfira para o time
> certo. Quando a IA entrar, ela faz isso e estas caem nos times sozinhas."*

O número é **fato** e fica. Tudo depois dele é **aula** e sai.
**Corta-se a frase no fato.**

| Fica | Sai |
|---|---|
| número ao vivo | por que o sistema é assim |
| consequência no momento de agir | o que aconteceria se não fosse |
| o que fazer a seguir | história e data de decisão |
| limite de campo | código de tela e jargão de porão |

## 🚨 Duas telas estavam MENTINDO, e é a mesma falha

| Tela | O que dizia | A verdade |
|---|---|---|
| **E-mail** | *"Por enquanto dá para ler e consultar. Responder pela tela vem em breve."* | tem Responder, Encaminhar, atalho `r` e `/api/email/enviar` no ar |
| **Histórico** | *"classificar é obrigatório justamente para este histórico servir de analytics"* | deixou de ser obrigatório em **11/08** |

Os dois textos eram verdade quando foram escritos, e **nenhuma entrega seguinte
voltou para matá-los**. É o `M12`: função nova inclui varrer o que a tela diz
sobre si mesma. Agora com duas ocorrências provadas, não uma.

## 🚨 A varredura falhou QUATRO vezes por medir a forma da marcação

1. **27/08** — varri por `<h1>` + `<p class="apagado pequeno">` e entreguei
   **13 de 15** telas. Ficaram de fora exatamente as duas de prioridade: o
   E-mail (o `<h1>` de lá tem `class`) e a Caixa de entrada (o texto estava
   dentro do campo de busca).
2. **28/08, manhã** — corrigi as duas que ele citou e deixei a **idêntica** no
   Histórico (`campo__ajuda` sob campo de busca). Exemplo não é escopo.
3. **28/08, tarde** — varri por classe CSS (`apagado|pequeno|fraco|
   campo__ajuda|aviso`) e passei quatro lotes assim.
4. **Ele achou o que isso escondia:** *"A ficha do cliente entra aqui na
   ATD_2.1, consultando o FPSL"* — um `<p>` **sem classe nenhuma**, no estado
   vazio da coluna da conversa, que é a primeira coisa que se vê ao abrir a
   tela. Promessa de roadmap com código de tela dentro.

⚠️ **A varredura definitiva não olha classe:** lê TODO nó de texto de TODO
template, tira interpolação e atributo, e sobra o que a pessoa lê.
`scripts/` não guarda esse script porque ele é de auditoria, não de rotina —
mas o método fica escrito aqui: **varre-se o que está na tela, nunca o seletor
que eu supus que ele usa.**

## O que saiu, por tela

| Tela | O que saiu |
|---|---|
| **Caixa de entrada** | a promessa da ATD_2.1 · a lição da fila parada · encaminhar · convidar · concluir · a data "11/08" da classificação · o "vale-tudo" do comentário · o código ATD_5.1 · a checagem no WhatsApp · a explicação do tipo · a faixa de aviso de "não identificado", que aparecia em **61% das conversas** dizendo o que o botão da ficha já diz |
| **Fila** | cortada no número; e o rodapé sobre atomicidade do "Assumir" |
| **E-mail** | o cabeçalho falso · assinatura · imagem · compositor · vincular remetente · o vazio da caixa |
| **Histórico** | a faixa da busca (para o ícone) · o vazio que mentia |
| **Atendentes** | o Chatwoot e o "falha-fechado funcionando" · o porquê do desligamento · "conversa e transferencia apontam para ele" |
| **Informativos** | "não por recusarem WhatsApp" · o mecanismo do estado de entrega · "gente responde boleto" |
| **Contatos** | o parágrafo do bruto × E.164 · o "não para gerar demanda" dos papéis |
| **IaPrompt** | "o primeiro erro dela em particular" · o congelamento dos times · "o que ela estava lendo naquele dia?" |
| **Sincronização** | "insistir num servidor caído só piora" · o "que seria mentira" · metade da legenda |
| **Automação** | "botão que não faz nada é pior que botão nenhum" · o parágrafo da idempotência |
| **Times · Classificações · Canais · Registro · Sem permissão · Não encontrada** | as justificativas de desenho, mantendo a instrução |

## ⚠️ Corte não pode atravessar abertura de tag

Três cortes levaram junto um `<strong>` ou um `<span class="pequeno">` de
abertura e deixaram o fechamento órfão — `Contatos`, `Informativos` e
`Sincronização` ficaram com marcação inválida.

🚨 **A suíte passou com 75 verdes.** Nenhum teste monta essas três telas. Quem
pegou foi o `npm run build`. É o `M9` por outro lado: placar verde não vê nem
layout nem markup de tela que ninguém monta. **Build entra na conferência de
toda mexida em template, mesmo quando só se apaga texto.**

⚠️ **E o heredoc por `ssh` comeu o travessão**, de novo — terceira vez no mesmo
dia. O MIOLO já manda ir por arquivo + `scp`; passei a fazer assim no meio do
trabalho, e devia ter começado assim.

---

## O tipo não depende mais de empresa vinculada — E.1 (28/08)

Pedido dele: *"o tipo: 'cliente, teste, tecnico, etc' não precisa depender de
empresa vinculada para ter o campo"*.

⚠️ **Ele disse EMPRESA, não contato.** O tipo mora em `contato.relacao`, então
o que faltava não era o campo: era o **registro**.

```
Objetivo:     marcar o que a pessoa é sem precisar achar a empresa dela
Hoje:         escolher o tipo numa conversa sem cadastro CRIA o contato --
                sem empresa (`cliente_id IS NULL`), `origem='movizap'`,
                telefone com `origem_campo='atendimento'`, e nascendo já com
                o tipo escolhido. Rota `PUT /api/conversas/{id}/tipo`
Por quê:      pedido dele, e é o S9 respondido: 61% das conversas não têm
                cadastro, e sem linha em `contato` não havia onde gravar
Reavaliar se: começarem a nascer contatos duplicados do mesmo telefone quando
                o Harmonit trouxer a pessoa depois. A saída é fundir, não
                impedir de criar
```

### O que a validação provou ANTES de eu escrever

| Pergunta | Resposta medida |
|---|---|
| Pode existir contato sem empresa? | **sim** — `contato.cliente_id` é anulável |
| O painel pode criar? | **sim** — `origem` já aceita `'movizap'` no CHECK |
| O sync destruiria? | **não** — toda escrita filtra `origem='harmonit'`, inclusive `_inativar_sumidos` e o DELETE de telefone |
| O telefone conflita? | **não** — o índice único é `(contato_id, e164)` |
| 🚨 Alguém já exercitou? | **não. 0 dos 1.756 contatos existiam sem empresa** |

O último é o que mudou a postura: o schema permitia e **a vida nunca produziu
um**. Tratado como caminho novo, não como caminho existente.

### 🚨 Os quatro consertos que a validação achou

Sem eles a função "funcionaria" e estragaria o resto da ficha:

1. **Os candidatos sumiriam.** `conversa()` só calculava `candidatos` com
   `contato_id IS NULL`. Marcar o tipo cria o contato — e a pessoa perderia a
   lista que leva à empresa certa, **como castigo por ter classificado**. O
   critério passou a ser **sem empresa**, não sem contato.
2. **O selo do Bitrix sumiria junto**, pela mesma linha. Ele serve para ACHAR
   a empresa: vale enquanto ela não existe.
3. **A gaveta continuaria dizendo "Sem cadastro".** O template chaveia em
   `empresa.cliente`, e contato sem empresa devolve `cliente: None`. Ganhou o
   **terceiro estado**: *cadastro sem empresa*.
4. **O contato nasceria com o default.** `relacao` tem default
   `sem_identificacao` (migração 031) — criar e depois atualizar deixaria uma
   janela em que o contato existe dizendo o que ninguém disse.

### Decisões que ele deixou comigo, declaradas

- **Nome do contato:** apelido do WhatsApp; o telefone quando não houver.
  `nome` é `NOT NULL`.
- **`sem_identificacao` fora da lista de escolha:** é o valor de nascimento,
  não uma marcação. Continua em `RELACOES` porque é valor válido do banco.

### ⚠️ A automação troca de linha NA HORA, e a tela avisa

Sem contato, `automacao.chave_do_contato()` devolve `sem_cadastro`; com
contato, devolve a `relacao`. Boas-vindas e `ia_ligada` daquela pessoa passam a
seguir outra regra no instante da marcação. A resposta traz
`automacao_antes`/`automacao_depois`, e a tela escreve: *"Cadastro criado e
marcado como X. A automação por tipo passa a valer para esta pessoa."*

### 🚨 A permissão é ATD_1.2, não CAD_1.2

O perfil `atendimento` não tem CAD_1.2 desde 10/08. Exigir a do cadastro
esconderia o seletor justamente de quem está falando com a pessoa — que é quem
sabe o que ela é. Mesma razão da `buscar-empresa`.

### O que o banco me ensinou no caminho

🚨 **`ck_conversa_identidade`:** grupo tem `grupo_jid` e **não tem telefone**
(`tipo='grupo' AND grupo_jid IS NOT NULL AND telefone_e164 IS NULL`). Eu tinha
escrito o teste supondo que grupo era só um `tipo` diferente, e o banco
recusou. A regra estava no schema o tempo todo.

⚠️ **Um teste de 27/08 ancorava num COMENTÁRIO meu** (`"SEM vínculo: o caso
comum"`), que esta mudança reescreveu. Âncora em comentário é frágil: o
comentário é meu, e eu o reescrevo. Passou a apontar para o que a tela mostra,
e a afirmação ficou mais forte — exige a **escolha**, não só a exibição.

### Como se defende

`tests/teste_tipo_sem_empresa.py`, **11 verificações**, sendo **3 dedicadas aos
quatro consertos** — as que provam que a ficha não se estraga ao classificar.

---

# ✅ Validado em 2026-08-28 — os cinco que ele aprovou da minha lista

Ele mandou: *"3,5,6,7,13 pode validar e fazer, depois vemos os demais"* — cinco
das dezoito sugestões, todas minhas, nenhuma pedida por ele antes.

⚠️ **Esta seção nasceu de uma auditoria dele, não do meu ciclo.** Eu entreguei
os cinco, subi, e ele me chamou para o FPSL. Não voltei para fechar a etapa 4 —
foi ele quem perguntou *"veja se tudo foi documentado"*. É o
`feedback_documentar_antes_de_seguir` furado, e o furo tem a mesma forma de
sempre: o trabalho parece pronto porque está no ar.

## 3 — O freio do informativo (ATD_3.1)

```
Objetivo:     um disparo em andamento poder ser parado pela tela
Hoje:         botão "Pausar" ao lado de "Enviar próximos 20"
Por quê:      `POST /api/informativos/{id}/pausar` existia com ZERO
              chamadores. Envio em massa sem freio na tela
Reavaliar se: nada. É a rota que já existia ganhando porta
```

⚠️ **Só vale enquanto `enviando`** — é a condição do próprio backend. E quando
não vale, o botão **fica cinza dizendo por quê**, em vez de sumir: *"Só dá para
pausar um disparo em andamento — este está rascunho"*.

## 5 — Conectar a caixa de e-mail (EML_1.1)

🚨 **EU IA APAGAR ESTA ROTA.** Tinha proposto remover `/api/email/autorizar`
como duplicata de `/api/auth/google/inicio`. **Errado, e a validação pegou:**

| Rota | O que é | Escopo |
|---|---|---|
| `/api/auth/google/inicio` | **login** | `openid email profile` |
| `/api/email/autorizar` | **consentimento para LER a caixa** | `gmail.modify` + `gmail.send` + calendar |

Não são duplicatas. O que faltava era **o botão**: a única caixa da base
(`iago@movisat.com.br`, 10/08) foi conectada na mão, e a tela dizia *"peça ao
administrador"* — que também não tinha botão.

```
Objetivo:     o owner conectar a própria caixa pela tela
Hoje:         botão "Conectar minha caixa" no vazio da EML_1.1
Por quê:      a rota existia com zero chamadores desde sempre
Reavaliar se: mais de uma pessoa precisar conectar caixa. Hoje é CFG_1.1
```

⚠️ **Só aparece para quem tem CFG_1.1**, que é a permissão que a rota exige —
mostrar para os outros seria oferecer um 403. E navega na **mesma aba**: o
Google devolve para o nosso callback, e aba nova deixaria a original mostrando
"nenhuma caixa" para sempre.

## 6 — Motivo nos botões cinzas

A regra que ele aprovou na escada da IA — *nada some; o travado diz o que
falta* — estava aplicada nos degraus da IA e em lugar nenhum mais.

🚨 **NÃO SÃO OS 17 BOTÕES DESABILITADOS, SÃO NOVE.** Oito ficam cinza enquanto
a ação está **em voo** (`mexendo`, `enviando`, `ocupado`, `vinculando`,
`conectando`, `carregandoAnteriores`): mostram o girando e duram um instante.
Texto neles devolveria o ruído que a rodada dos textos educativos tirou no
mesmo dia.

Ganharam motivo os nove em que o cinza é **uma pergunta sem resposta**:

| Onde | O que passou a dizer |
|---|---|
| compositor (enviar e nota) | *Escreva algo ou anexe um arquivo* |
| encaminhar | *Marque ao menos uma conversa de destino* |
| nova mensagem | *Informe o número, com DDD* / *Escreva a mensagem* |
| convidar | *Marque quem você quer chamar* |
| transferir | *Escolha o time de destino* |
| concluir | *Esta classificação exige um comentário dizendo o que foi* |
| e-mail: responder e encaminhar | *Abra uma mensagem primeiro* |

## 7 — Atalhos na Caixa de entrada

O E-mail tinha **6 teclas** e as ensinava; a Caixa de entrada tinha **zero**. A
tela mais usada era a com menos ferramenta.

```
Objetivo:     quem atende o dia inteiro não precisar do mouse para andar
Hoje:         j / k passam de conversa · / vai para a busca · a assume ·
              c abre o concluir
Por quê:      pedido dele ("3,5,6,7,13 pode validar e fazer"). As teclas
              espelham as do E-mail onde a ação é a mesma, e `/` é
              convenção (Gmail, Slack, GitHub)
Reavaliar se: ele quiser outras teclas — atalho é regra de uso, e a
              escolha continua sendo dele
```

🚨 **NUNCA DENTRO DE CAMPO DE TEXTO** — mesma guarda do E-mail. Sem ela,
escrever "javali" para o cliente pularia de conversa no meio da palavra.
`Ctrl`/`Cmd`/`Alt` também saem: são atalhos do navegador.

⚠️ **Nenhuma tecla destrói.** `c` abre o modal de concluir, não conclui — a
confirmação continua sendo o que decide. E as teclas são **ensinadas** no ícone
de ajuda: atalho que ninguém descobre é o mesmo que não existir.

## 13 — `gerar_env.py` foi para `scripts/`

Ninguém o chamava — nem código, nem cron, nem doc.

🚨 **MOVER NÃO ERA TRIVIAL.** Ele resolve caminho por `Path(__file__).parent`,
que era a raiz do repositório. Com um `.parent` só, ele passaria a gravar o
`.env` **dentro de `scripts/`** — sem erro, sem aviso, e o painel continuaria
lendo o `.env` antigo. Corrigido para `.parent.parent`.

⚠️ **Arquivo que resolve caminho por `__file__` nunca é só mover: é mover e
conferir a âncora.**

## Como isto se defende

`frontend/src/ficha_e_rotulos.teste.js` cresceu para cobrir o 3, o 6 e o 7 —
**80 verificações JS** no total.

🚨 **E o duplo do teste tinha um defeito que reprovava código bom.** Ele casava
rota por prefixo na ordem de inserção, então `/api/informativos` engolia
`/api/informativos/9` e devolvia a LISTA no lugar do disparo: a tela montava
com `aberto` errado e o teste acusava botão desabilitado que na tela real está
ativo. Agora **a chave mais longa vence**. Duplo que mente sobre a rota é pior
que duplo nenhum.

⚠️ E o primeiro teste do informativo que eu escrevi era `expect(... || true)` —
teste de mentira. Trocado por um que monta a tela com o disparo em `enviando` e
em `rascunho`, e afirma os dois estados do botão.

---

## CFG_6.1 — Atalhos de teclado (28/08)

Pedido dele: *"crie nas configurações tela de atalhos e interruptor desligado
para eles e permita edição por lá também"*.

🔵 **SÓ O OWNER VÊ DESDE 24/09**, decisão dele: *"pode exibir a atalhos
somente para o owner tbm"*. Nasceu `atendimento`. No dia da mudança nenhum
atendente tinha ligado atalho (a `preferencia_atendente` tinha uma linha só,
`enviar_com_enter`), então ninguém ficou com tecla ligada sem ter onde desligar.

🚨 **FECHAR SÓ A TELA TERIA DESLIGADO O ENTER DE TODO ATENDENTE, EM SILÊNCIO.**
A Caixa de entrada, o Chat interno e o E-mail leem `enviar_com_enter` de
`GET /api/eu/atalhos`, e a Minha conta grava em `PUT /api/eu/enviar-com-enter` —
as duas presas à `CFG_6.1`. Com ela em `owner`, viria 403, o `catch` das três
telas cairia no desligado, e a decisão de 22/09 (Enter ligado para todos)
morreria sem erro na tela. As duas rotas passaram a `get_usuario`, como foto e
estado; `PUT .../ligados` e `PUT .../teclas` continuam presas à tela.

🚨 **A TELA NASCEU DE UMA PERGUNTA QUE DERRUBOU UM RECURSO MEU.** Ele
perguntou: *"quem pediu esses atalhos? ou eles já são nativos do WhatsApp?"* —
e a resposta honesta era **ninguém pediu, e não são**:

- `j` / `k` vêm do **Gmail** (e antes dele, do `vi`). Está escrito no meu
  próprio commit da tela de e-mail: *"os mesmos do Gmail"*.
- Eu os levei para a **Caixa de entrada**, que é a tela que ele escolheu entre
  cinco mockups **para parecer o WhatsApp**, com a razão registrada: *"quem
  atende passa o dia no WhatsApp"*.
- O meu argumento para propor era *"o E-mail tem 5 atalhos e a Caixa de entrada
  tem zero"* — que compara a tela com **outra tela minha**, não com o que a
  pessoa já sabe usar. Simetria interna, não usabilidade.
- E o `a` **assumia a conversa sem perguntar**, com 380 conversas sem dono e
  nove pessoas testando ao mesmo tempo.

```
Objetivo:     atalho existir sem virar surpresa para quem não o pediu
Hoje:         CFG_6.1 lista os 11 atalhos das duas telas, com interruptor
              por pessoa, DESLIGADO de nascença, e troca de tecla por captura
Por quê:      pedido dele, depois de a pergunta dele mostrar que o recurso
              era meu e que um dos atalhos agia sem confirmar
Reavaliar se: ele quiser as teclas do WhatsApp em vez das do Gmail na Caixa
              de entrada. Aí muda o PADRÃO, e a tela continua igual
```

### 🚨 Desligado é a ausência, não uma opção

Sem linha em `preferencia_atendente` = **desligado**. Quem nunca abriu esta
tela não tem atalho nenhum. Se ausência significasse "ligado", quem não sabe
que existem teria o teclado agindo — que é justamente o risco que o pedido veio
fechar.

⚠️ E no navegador `atalhosLigados` **começa falso** e só vira verdadeiro quando
`/api/eu/atalhos` responde: entre montar a tela e a resposta chegar, nenhuma
tecla age. Se a chamada falhar, continua falso — o lado seguro é o teclado
inerte.

### Por pessoa, não no `config`

A tabela `config` é do **sistema** (repasse por inatividade, horário, avaliação).
Atalho é a **mão de quem usa** — e ele já tinha fixado isso em 27/08: *"quais
teclas é decisão sua — atalho é regra de uso"*. Guardar em `config` faria a
tecla de uma pessoa mudar a de todas, com nove em teste.

Migração **040**: `preferencia_atendente (atendente_id, chave, valor)`, genérica
de propósito — a próxima preferência entra sem migração.

### O catálogo vem do backend

A tela **não sabe** quais atalhos existem: desenha o que `/api/eu/atalhos`
devolver. Escrever a lista no navegador criaria duas verdades, e a que o
operador vê seria a errada — a mesma família do defeito de 17/08, em que a
sidebar lia um contrato de JSON que o servidor tinha deixado de cumprir.

⚠️ O catálogo marca `perigo` no que **muda estado sem perguntar** (`a` assumir,
`e` arquivar), e a tela **avisa antes de a pessoa ligar**, em vez de ela
descobrir apertando.

### Trocar tecla é capturar, não digitar

Clicar na tecla arma a captura e a **próxima tecla apertada** vira o atalho.
Campo de texto aceitaria "Enter" escrito por extenso, espaço, duas letras — e o
backend recusaria depois. Capturar é o gesto real.

🚨 **Duas ações com a mesma tecla na mesma tela é recusa**, com a frase dizendo
quais são. Sem isso, `j` para "próxima" e para "assumir" faria a pessoa assumir
conversa tentando andar na lista, sem ter como saber por quê.

### As 11 ações

| Tela | Ação | Padrão | Age sem perguntar? |
|---|---|---|---|
| WhatsApp | próxima conversa | `j` | não |
| WhatsApp | conversa anterior | `k` | não |
| WhatsApp | ir para a busca | `/` | não |
| WhatsApp | **assumir a conversa** | `a` | 🔴 **sim** |
| WhatsApp | abrir o concluir | `c` | não — abre a janela |
| E-mail | próxima / anterior | `j` `k` | não |
| E-mail | responder | `r` | não |
| E-mail | **arquivar** | `e` | 🔴 **sim** |
| E-mail | marcar não lida | `u` | reversível |
| E-mail | estrela | `s` | reversível |

⚠️ **Fora deste catálogo continuam as teclas presas a campo**, que não passam
pelo interruptor porque não são atalho de tela: `Ctrl+Enter` envia no
compositor da conversa, `Enter` envia no chat interno, `Esc` fecha a busca e a
lista do `@`, `↑`/`↓` andam na lista do `@`.

🚨 **E fica registrada uma incoerência que o teste de usuário vai encontrar:**
na Caixa de entrada `Enter` quebra linha e `Ctrl+Enter` envia; no Chat interno
`Enter` **envia**. É decisão registrada — *"lá a mensagem vai para o cliente e
não volta"* — mas a mesma pessoa escreve nas duas e a mesma tecla faz coisas
opostas.

---

## CFG_7.1 — Geral: os interruptores do sistema (28/08)

Pedido dele em 27/08: *"os acionadores dos interruptores devem ficar lá"*. Em
28/08 ele mandou conferir: *"aproveite para verificar se todos os interruptores
aparecem em suas respectivas telas nas configurações"*.

**Auditei os nove. Sete estavam certos. Dois não.**

| Interruptor | Onde acionava | Estava em `/config`? |
|---|---|---|
| IA por canal · canal ativo | CFG_1.1 | ✅ |
| Boas-vindas e IA por tipo | CFG_5.1 | ✅ |
| Classificação ativa · exige comentário | CFG_4.1 | ✅ |
| Atalhos de teclado | CFG_6.1 | ✅ |
| 🔴 **`jornada_ativa`** | **Atendentes (CAD_2.1)** | **não** |
| 🔴 **`avaliacao_ativa`** | **lugar nenhum** | **não existia** |

### 🔴 A jornada acionava numa tela de cadastro

`config.jornada_ativa` muda **como a fila distribui** — é interruptor do
sistema. O botão vivia em Atendentes, que é tela de cadastro. Escondido onde
ninguém procura configuração: o mesmo padrão que motivou a escada da IA em
27/08.

```
Objetivo:     interruptor do sistema ter um lugar só, e ser esse lugar
Hoje:         o botão está na aba Geral; Atendentes mostra o ESTADO em um
              chip que leva para lá
Por quê:      pedido dele de 27/08, conferido em 28/08 -- e a conferência
              achou que dois não tinham chegado
Reavaliar se: aparecer interruptor de sistema que faça mais sentido junto
              do que ele afeta. A jornada não é o caso: ela afeta a fila,
              não o cadastro da pessoa
```

🚨 **A LEITURA CONTINUA EM ATENDENTES, SÓ A CHAVE MUDOU DE LUGAR.** Aquela tela
precisa do estado para marcar quem está fora do horário na lista. O que saiu de
lá foi o **botão**. Interruptor tem um lugar só; estado se lê onde faz falta.

⚠️ **E a permissão passou a dizer isso:** `GET /api/config/jornada` continua
`CAD_2.1` (quem monta escala lê), e `PUT` passou a exigir **`CFG_7.1`** (quem
configura o painel liga). A regra não vive mais só no desenho da tela.

⚠️ A função `alternarJornadaAtiva` saiu do `Atendentes.vue` junto com o botão —
função sem chamador é peso morto que a próxima pessoa tenta entender.

### 🔴 `avaliacao_ativa` não tinha acionador em tela nenhuma

A chave existe no banco desde o começo, com descrição — *"Pedir nota de 1 a 5 ao
encerrar a conversa"* — e **nenhuma das 20 telas a mencionava**. Um interruptor
invisível.

Ela aparece agora na aba Geral, **travada, com o motivo escrito**: a avaliação
ainda não existe no atendimento, então ligar não faria nada.

🚨 **É a regra que ele aprovou na escada da IA**: nada some, e o que não dá para
usar aparece dizendo o que falta. Ligar um interruptor cujo comportamento não
existe seria pior que escondê-lo — e escondê-lo foi o que estava acontecendo.

⚠️ Bate com o MIOLO: *"Classificar e avaliação de atendimento ⏸️ 31/08"*. **A
chave nasceu antes da funcionalidade**, e agora isso está à vista em vez de
enterrado no banco.

### O que NÃO foi movido, e por quê

`atendente.ativo`, `time.ativo` e `contato.ativo` aparecem fora de `/config` e
**não são interruptores do sistema**: são o estado de um registro, e pertencem
à tela onde o registro vive. Desativar um atendente é ato de cadastro, não
configuração — movê-los faria você sair da ficha da pessoa para desativá-la.

⚠️ **Eu deveria ter feito esta varredura em 27/08**, quando entreguei a aba de
Configurações. Entreguei seis telas e não conferi se todo interruptor tinha
chegado nela. Foi ele quem perguntou, um dia depois.


---

## `CFG_8.1` — Eventos do WhatsApp (15/09)

🟡 **Sugestão minha (S13), aprovada por ele em 15/09** junto com o resto da
lista do que faltava.

A rota `/api/webhook/eventos` existia **desde o começo do projeto** e só era
alcançável por `curl`. Foi ela que achou, em 27/08, o `listMessage` e o
`listResponseMessage` que **nenhuma consulta tinha visto** — e um deles era
uma pessoa respondendo a um menu, que o painel tratava como ruído.

🚨 **O valor da tela é ver o que ninguém sabe procurar.** Consulta SQL responde
pergunta que já se sabe fazer; esta tela mostra o que está chegando, e é assim
que formato novo aparece antes de virar defeito calado.

**O que ela mostra:** os 50 eventos mais recentes com hora, tipo, telefone e
estado (processado, esperando, erro). Clicar em um abre o **corpo cru**.

⚠️ **O payload só é buscado ao abrir UM evento**, nunca na lista: ele carrega o
`base64` de mídia e tem milhares de linhas. Por isso também rola dentro da
própria caixa, com teto de altura — sem isso ele empurraria a tabela para fora
da tela e a pessoa perderia o lugar de onde clicou.

**Permissão:** `owner`. É tela de diagnóstico do sistema, não de atendimento.

⚠️ **A permissão das duas rotas mudou junto** (`CFG_1.1` → `CFG_8.1`): elas
pediam a permissão da tela de Canais porque não havia tela própria. Conferido
antes de trocar — nenhum outro ponto do frontend as chama.

---

# A rodada de 15/09 — achabilidade, erros e o que os quatro pediram

Igual às de 27 e 28/08: separando o que é frase dele (🔵), o que é dos
usuários passada por ele (🟢) e o que eu deliberei (🟡). `CFG_8.1`, acima,
já é parte desta rodada e tem seção própria.

## Achabilidade — o mecanismo já respondia, faltava chegar até ele

**Tique de entrega/leitura** (🟢 Claudia: *"poderia ter uma forma de sabermos
que as mensagens foram enviadas e lidas"*). A tela já sabia desenhar ✓✓ azul
quando `m.entrega === 'lida'` — quem nunca chegava era o dado. O Evolution
manda o status num formato achatado (`data.keyId`) diferente do que a
mensagem original usa (`data.key.id`), e a extração só conhecia o segundo.
**100% dos 31.573 eventos de status já recebidos** caíam fora, sempre.
Corrigido lendo os dois formatos direto do payload cru, sem tocar na
dedução de reentrega. Medido depois: 420 mensagens "lida" no primeiro dia,
contra zero em toda a história antes disso.

**Modal de transferir vazio** (🟢 Claudia: *"cadê os atendentes?"*).
`GET /api/times` exigia `CAD_2.2` — tela de cadastro, permissão só de owner.
Nenhum atendente comum via a lista; o `catch` da tela engolia o 403 em
silêncio (o próprio comentário do código já dizia isso: *"sem estes a tela
ainda mostra conversa; só as ações ficam sem opção"*). Passou a exigir
`ATD_1.1`, que todo perfil de atendimento tem — criar e editar time
continuam só do owner.

**Transferir para uma pessoa.** `conversas.transferir()` aceita
`para_atendente_id` **desde a primeira versão rastreável do projeto** — e a
tela nunca teve o seletor, só o de time. Achado ao investigar o item acima
mais a fundo, a pedido dele. O modal agora tem os dois campos, mutuamente
exclusivos, com a consequência de cada um escrita (time larga na fila,
pessoa já entrega com dono — é o que a própria função sempre disse na
docstring).

**Resposta do cliente só aparecia na lista** (🟢 Rodrigo). O polling de 8s
só chamava `carregar()` (a lista), nunca a conversa aberta. Nova função
`atualizarMensagens()` também refresca a conversa em uso, sem resetar
citação, busca, gaveta ou menção — que é o que `abrir()` faria se fosse
reaproveitada para isto.

🚨 **Essa correção nasceu com um bug, achado no mesmo dia**: a mídia de
mensagem nova não carregava sozinha (caía em "Baixar") porque
`atualizarMensagens()` não chamava `carregarMidiasDaConversa()`. Corrigido
antes de qualquer usuário reportar — achado perguntando "o que acontece
DEPOIS do que acabei de consertar", o mesmo método do `M` do
`Proximos_Passos`.

**Nome de quem enviou** (🟢 Erika: *"não aparece mesmo no carimbo interno o
usuário que enviou"*). `atendente_nome` já vinha em cada mensagem
(`conversas.mensagens()` faz o JOIN desde sempre); só notas internas
desenhavam o autor. Ajuste de template, zero mudança de backend.

**Contato compartilhado sem número** (🟢 Erika). O parser lia
`displayName` do vCard e descartava o `vcard` inteiro. Extrai agora o
`TEL` de dentro dele. ⚠️ Só vale para mensagens **novas**: o vCard não é
gravado em nenhuma coluna, só existe no payload cru do webhook, que expira
em 30 dias.

**Localização sem conteúdo** (🟡 achado ao consertar o item acima, mesmo
padrão). `locationMessage` trazia `degreesLatitude`/`degreesLongitude` e o
parser não olhava. Agora extrai a coordenada e a tela desenha um link
"Ver no mapa". **10 das 14 localizações já recebidas foram recuperadas**
reprocessando o payload ainda vivo; as outras 4 já tinham perdido o payload
no expurgo de 30 dias.

## Erros

**Nome do contato ao vincular** (🟢 Claudia: *"verificar se ao vincular na
ficha, o nome do contato está puxando certinho"*). Eu tinha respondido
"conferido, está certo" **lendo o código**. Medindo o dado: dos 23 contatos
criados pelo atendimento, **5 tinham nome sujo** — três eram só o emoji
`🙏🏼`, um tinha emoji colado ao nome com espaço duplo. O apelido do
WhatsApp entra cru como nome do cadastro. `_nome_para_cadastro()` agora
tira emoji, modificador de tom de pele e juntor invisível antes de gravar;
se sobrar só símbolo, usa o telefone. Um campo "Nome da pessoa" no modal
de vincular deixa quem atende escrever o nome certo na hora. **Os 5
registros sujos foram corrigidos**, autorizado por ele.

**Auth do Google não conectava a caixa de e-mail.** Não era o login — era
`/config/canais`, conectar a caixa. A migração 030 (25/08) trocou o
`UNIQUE` de `email_conta` de `endereco` sozinho para
`(atendente_id, endereco)`, e o `INSERT` de `conectar_caixa()` nunca foi
atualizado: todo `ON CONFLICT (endereco)` quebrava com
`InvalidColumnReference`. Corrigido threading o `atendente_id` pelo
`state` assinado do OAuth — único jeito de saber quem clicou, já que o
callback do Google não carrega sessão.

**Trava de identidade faltando ao criar contato pelo tipo.**
`conversas.definir_tipo()` criava contato novo sem checar se o telefone já
existia em outro cadastro — a mesma checagem que `vincular()` e o parser
do webhook sempre fizeram. Achado ao vivo: o número de teste dele
(`+5518998116168`) virou um contato órfão sem empresa nesse caminho, antes
de ele mesmo vincular corretamente à Velasco pela ficha. Agora
`definir_tipo()` chama `cadastro.por_telefone()` antes do `INSERT`; se
achar candidato, recusa e pede para vincular por lá. O contato órfão
(`91040`) foi apagado, e os 3 testes que documentavam a regra antiga
("este número nunca tem dono") foram reescritos para a realidade atual —
ele vinculou de propósito, e o número tem dono desde 15/09.

## Journals — para não depender de print na hora

**Erro de botão** (🔵: *"proponha um journal para logs de erros de botões,
simples"*, pelo caso da Aline com "Reabrir e assumir"). 17 ações da
Caixa de Entrada agora reportam para `/api/erros/frontend` dentro do
próprio `catch`, sem travar a tela se o próprio reporte falhar. Grava em
`logs/movizap_erros_botao.log`: quem, ação, conversa, URL, navegador,
mensagem. Fica de fora o polling silencioso, de propósito — logar cada
falha de fundo encheria o arquivo sem servir para nada.

Na mesma investigação: achei que `convidar()` era a única das quatro
funções que usam a trava `mexendo` sem `try/finally` em volta do corpo
inteiro — uma exceção fora do laço travava `mexendo` em `true` para
sempre, e o modal de confirmação (o mesmo do "Reabrir e assumir") para de
responder enquanto isso. Corrigido. **Não é a causa confirmada** do caso
da Aline, só a única fresta real achada lendo o código inteiro.

**16/10 — o journal passou a gravar o ALVO** (item 2, pelo erro do "apagar" da
Aline às 11:55, que ficou sem diagnóstico: o id que o navegador mandou não
existia na conversa, e o journal registrava tudo **menos** o `mensagem_id`).
Três mudanças, no ar desde 16/10 18:12:
- `ErroDeBotao` ganhou `alvo_id`, e a linha do journal grava `alvo=`. O
  `relatarErroDeBotao` do frontend manda o id da mensagem no apagar e no
  editar. Se o erro voltar, o diagnóstico fecha pelo log.
- **Duas frases, não uma:** "Esta mensagem não existe mais." e "Esta mensagem
  é de outra conversa — recarregue a página." Antes as duas causas, opostas,
  davam o mesmo texto.
- **Apagar congela a conversa no clique:** a confirmação lia `aberta.value.id`
  só no "sim"; se a conversa aberta mudasse com o diálogo na tela, o pedido ia
  para a conversa nova com o id da mensagem da antiga. Defeito real, achado no
  caminho — **não é a causa confirmada** do caso dela.

**Vínculos** (🔵, ao ver as fichas duplicadas do `+5583987916210`: *"acho
legal termos o log de vínculos, para saber quem vincula o que"*). Grava em
`logs/movizap_vinculos.log`: VINCULOU, DESVINCULOU (lendo o vínculo ANTES
de desfazer, senão o log não diria de quem era) e CRIOU FICHA.

## Features

**Menu lateral recolhível** (🟢 Rodrigo, com a especificação exata: botão
sanduíche, hover expande sem fixar, só o botão fixa). O modo compacto já
existia como `@media` de tela estreita; virou também uma classe
acionável por escolha, independente da largura da tela. Estado salvo por
navegador (`localStorage`), não por preferência do banco — é conveniência
de UI, não regra de uso.

**Selo de mensagem nova e de menção** (🟢 Erika + 🟡 S10/S11 antigos,
confirmados por ela). `/api/chat/nao-lidas` já existia ("o selo do menu"
na própria docstring) sem chamador; `/api/chat/mencoes` também. Um selo só
no menu, que muda de cor quando há menção — dois badges brigariam por
18px.

**Enter para enviar** (🟢 Erika). Preferência por pessoa
(`preferencia_atendente`, mesma tabela dos atalhos). Nasceu desligada em
15/09; **desde 22/09 nasce LIGADA** por decisão dele (*"mudar o envio para
todos pelo 'enter' conforme a opção no perfil"*) -- quem desligar grava
`"false"` e fica desligado.
Ligada: Enter envia, Shift+Enter quebra linha. Desligada: comportamento de
sempre (Ctrl+Enter envia).

**Quadro de tipos de mensagem não tratados** (🟡 S4). 🚨 **Ele já tinha
autorizado isto em agosto e eu deixei cair** — a auditoria de 15/09 achou
que a tela nunca foi escrita. Nova seção na `CFG_3.1` (Sincronização, que
já é a tela de diagnóstico) mostrando o que o parser descartou e por quê,
lendo `webhook_evento.motivo_ignorado` (0,035s a consulta, contra 1,10s por
chave varrendo o payload cru). Hoje: 227 eventos do canal informativo, zero
tipo desconhecido.

**Tela sobrevive ao banco piscar** (🟡 S3). O `apt upgrade` dele reinicia
o Postgres por ~12s; o pool já reconectava sozinho, mas toda tela aberta
cuspia erro cru de driver na janela. Handler novo devolve 503 com um motivo
legível; o cliente HTTP tenta de novo **uma vez, só em GET** — repetir POST
reenviaria mensagem para o cliente, que é pior que o erro na tela.

**O delay de ~7s** (🟡 S16). Sem mexer em nenhum teto: o laço que processa
a fila do webhook dormia os 5s inteiros mesmo com evento esperando. Agora
o webhook "cutuca" um `asyncio.Event` ao gravar, e o laço acorda na hora.
Medido com evento real: **0,01s contra a média de 2,65s** (pior caso 4,99s)
que valia antes.

**Criar grupo do WhatsApp** (🟡 S15). `evolution.py` só lia grupo. Rota
nova (`POST /api/grupos`) confere o WhatsApp de cada número antes de
tentar — o Evolution recusa o lote inteiro por causa de um número ruim.
⚠️ **Não testado com grupo real**: criar grupo com pessoas de verdade não
se desfaz.

**Foto de perfil** (🟢 Erika). Tabela nova `foto_perfil`, por telefone (não
por contato — 61% das conversas não têm cadastro). 🚨 **O arquivo fica em
disco, nunca a URL**: medido no payload real, a URL do WhatsApp expira
(`oe=` no fim). Uma consulta ao Evolution por número por dia; `sem_foto`
distingue "perguntei e não tem" de "nunca perguntei". Provado com a foto
real dele, baixada e em disco.

**Não lidas nas conversas do WhatsApp** (🟢 Erika: *"como no bitrix e
whatsapp"*). Tabela nova `conversa_leitura`, espelhando o
`chat_membro.lido_ate` que o chat interno já usa — por pessoa, porque a
mesma conversa está lida para quem acabou de atender e não lida para quem
vai pegar o plantão. 🚨 **Marco zero aplicado na entrega**: sem isso, toda
conversa antiga apareceria com centenas de "não lidas" no primeiro dia —
medido antes de ligar, uma conversa de agosto já atendida mostrava 536.
O passado entrou como lido (4.500 marcadores); a contagem vale dali para a
frente. Reversível com um `DELETE`.

## O que este erro de escopo me ensinou, de novo

Fui direto duas vezes nesta rodada e as duas vezes o dado provou o
contrário do que eu tinha lido no código: "transferir para pessoa não
existe" (existia desde sempre, um `grep` cortado na primeira linha da
assinatura) e "o nome do contato está certo" (5 de 17 estavam sujos,
lidos no código em vez de medidos no banco). As duas vezes a correção veio
de enumerar TUDO — todos os `INSERT INTO contato`, todos os nomes reais —
em vez de confiar numa amostra ou numa leitura rápida.

## CFG_10.1 — Minha conta

🔵 **24/09: o nome se edita aqui** (`PUT /api/eu/nome`, sem `requer_tela`,
como foto e estado), e **e-mail só aparece para owner e admin, login só para o
owner**. Ver a tabela na CAD_2.1.

🔵 **Pedido dele em 17/09:** *"central de perfil 'minha conta' para foto de
usuario, dados de perfil, tipo de envio 'entrer ou clique'"*. O status é
🟢 pedido do Rodrigo, trazido por ele em 15/09.

🚨 **A COLUNA JÁ EXISTIA E EU AFIRMEI DUAS VEZES QUE NÃO.** O
`atendente.estado` nasceu na migração **001**, com
`disponivel`/`ausente`/`nao_perturbe` — exatamente os três valores que a
memória dizia. Ela não apareceu nas minhas buscas porque **se chama `estado`,
não `status`**, e eu procurei por `status`, `online`, `pausa` e `presenca`.
Fica a regra: **ausência se afirma lendo o `CREATE TABLE`, nunca por `grep` de
uma palavra que eu supus** — é a mesma família do `M13`.

🚨 **O QUE FALTAVA NÃO ERA A COLUNA, ERA O PRODUTO.** Medido em 17/09: `estado`
aparecia em **um** lugar do código (`main.py`, modelo `AtendenteEntrada`), não
chegava ao `/api/sessao/eu`, não era desenhado em tela nenhuma e não decidia
nada. Por isso ele lembrava do status e não o via.

### O que a tela tem

| Bloco | O que faz |
|---|---|
| **Como você está** | os 4 estados, um clique cada, com a explicação do que cada um significa ao lado |
| **Sua foto** | sobe PNG/JPG até 2 MB; sem foto, a tela cai nas **iniciais do nome** |
| **Como você envia** | o mesmo interruptor `enviar_com_enter` da CFG_6.1 |
| **Seus dados** | nome, login, e-mail, perfil e teto de conversas, **em leitura** |

### As decisões, e por quê

⚠️ **`offline` É ESCOLHIDO, NÃO DEDUZIDO.** Não é "sem sessão aberta": é a
pessoa dizendo *"encerrei"*. Deduzir de atividade exigiria bater ponto por
requisição, e o painel fica aberto em aba esquecida o dia inteiro — o derivado
mentiria mais do que informaria.

⚠️ **O TIPO DE ENVIO É ESPELHO, NÃO CÓPIA.** O mesmo interruptor mora na
CFG_6.1, onde responde *"o que o teclado faz por mim"*; aqui responde *"como
EU envio"*. Mesma preferência (`enviar_com_enter`), mesma rota — **duas portas
para o mesmo quarto, nunca dois quartos.** Desde 24/09 a porta da CFG_6.1 é
só do owner; para o atendente, **a Minha conta é a única**, e a rota do Enter
deixou de depender da CFG_6.1 (ver a seção dela).

⚠️ **NOME, LOGIN, E-MAIL E PERFIL SÃO LEITURA.** Todos entram por Google com
domínio travado, então nome e e-mail vêm de lá; perfil é **permissão**, e
permissão é decisão do owner, na tela de cadastro. Mostrar em leitura é melhor
que esconder — regra *"nada some"* (27/08): a pessoa vê o que vale para ela e
por que não pode mudar.

⚠️ **AS ROTAS DE "EU" NÃO PEDEM `requer_tela`.** Trocar a própria foto e dizer
que está em pausa não é permissão de tela: é a pessoa mexendo nela mesma.
Prender isso a um código faria quem não enxerga a `CFG_10.1` ficar preso em
"disponível" — e o status existe justamente para quem atende.

⚠️ **A FOTO GUARDA O CAMINHO, NUNCA OS BYTES**, e o caminho **nunca vem da
tela**: o nome que o navegador manda vira só o nome-base, a pasta é nossa, por
atendente (`/home/claude/movizap_midia/atendente/<id>/`). Mesma decisão da
assinatura (017) e da foto de contato (041).

### O que ficou de fora desta entrega

🔴 **O estado ainda não aparece PARA OS OUTROS.** Esta tela é onde a pessoa se
declara; mostrar a bolinha ao lado do nome de cada um no Chat interno e na
conversa é o passo seguinte, e é o que fecha o pedido do Rodrigo por inteiro.
Sem ele, o estado vale como registro e não como aviso à equipe.


## EML_1.1 — as duas abas que faltavam: Arquivadas e Lixeira (17/09)

🔵 **Pedido dele:** *"não temos lixeira também no movizap? não deveria se
espelhado o uso?"*

Antes de hoje só existia "Entrada". Arquivar já era possível desde a 014, mas
sem tela: a mensagem só sumia. Exclusão não era detectada de jeito nenhum.

### O que a tela ganhou

- Uma segunda fileira de abas, abaixo das contas: **Entrada · Arquivadas ·
  Lixeira**
- Botão **Excluir**, ao lado de Arquivar, na mensagem aberta
- Botão **Restaurar** no lugar de Excluir, quando a mensagem já está na
  lixeira — os dois nunca aparecem juntos
- Aviso vermelho quando a mensagem **sumiu de vez** do Gmail: *"Removida do
  Gmail — esta é a cópia que já tínhamos. Não dá para restaurar lá."*

⚠️ **Restaurar devolve para a Caixa, não para Arquivadas** — decisão dele.
Tecnicamente o Gmail exige as duas operações (`untrash` sozinho não recoloca
o `INBOX`, medido ao vivo em 17/09); o botão faz as duas de uma vez.

📁 Detalhe técnico completo — a varredura, os dois campos novos, os
achados medidos: `docs/02_Modelo_Dados.md`, seção `email_mensagem.na_lixeira_desde`.

---

# ✅ Validado em 2026-09-18 — o botão da ficha e o campo Tipo

> 🚨 **AS DUAS COISAS DESTA RODADA NASCERAM DE SUGESTÃO MINHA QUE ELE NÃO
> PEDIU.** Uma (o S17) ele mandou desfazer; a outra (tirar "Sem identificação"
> da lista) ele corrigiu. Registro aqui porque a origem é o que separa
> demanda de dívida minha — e as duas eram dívida minha.

## ATD_1.2 — o botão "Ficha" volta a abrir só a gaveta

Pedido dele: *"proponha o botão Ficha - vincular para a tela original, de
volta, pois não pedi isso a você. Era para abrir o modal a partir do botão
'vincular empresa', já dentro da ficha e não no botão de Ficha-Vincular"*.

```
Objetivo:     um botão, um efeito -- Ficha abre a ficha
Hoje:         `abrirFicha()` só alterna a gaveta, com cadastro ou sem. O
              modal de vínculo abre pelo botão "Vincular a uma empresa",
              que mora dentro da gaveta
Por quê:      o S17 (15/09, sugestão minha) fazia o botão pular a gaveta e
              abrir o modal direto quando não havia cadastro. Economizava um
              clique e escondia o resto: o Tipo e o selo do Bitrix moram na
              gaveta, e com 319 conversas sem contato a gaveta simplesmente
              nunca abria para a maioria
Reavaliar se: ele achar o clique a mais caro no uso diário -- aí a saída é
              atalho, não sumir com a gaveta
```

## ATD_1.2 — o Tipo mostrava "sem cadastro" para quem tinha tipo

🚨 **O DEFEITO:** no estado "contato sem empresa", o seletor de Tipo estava
preso a um `ref` local (`tipoSemCadastro`) que nascia vazio e **só era
escrito ao SALVAR, nunca ao abrir a ficha**. Quem já tinha tipo via "sem
cadastro" no lugar dele.

**Medido em 18/09, na produção:** 5 contatos `tecnico` sem empresa (7
conversas). E não é cosmético — `contato.relacao` é chave primária da
`relacao_automacao`, a tabela que decide se a saudação automática e a IA
atendem a pessoa (`CFG_5.1`). A tela mentia sobre o que governa o
atendimento.

⚠️ **Atingia os dois públicos:** quem tem `ATD_1.2` via o seletor errado;
quem não tem via o chip fixo *"Sem cadastro"*, que mentia igual.

```
Objetivo:     o campo mostra o que a pessoa É, sempre
Hoje:         `tipoAtual`, um `computed` com get/set: o getter lê
              `empresa.contato.relacao` do servidor, o setter chama
              `trocarTipo`. Não há mais cópia local para dessincronizar
Por quê:      estado de tela duplicando dado de servidor diverge em silêncio
              -- ninguém erra, nada estoura, e o campo mente
Reavaliar se: aparecer um caso em que a tela precise segurar uma escolha
              antes de gravar (rascunho); aí a cópia volta, mas semeada
```

⚠️ **O que isto NÃO conserta, e é anterior:** sem contato nenhum, o
`trocarTipo` não grava otimista (não há `contato` para escrever), então um
PUT que falha deixa a escolha aparente no seletor. Quem avisa é a faixa de
erro. Vale igual para o `:value` de antes e o `v-model` de agora.

## 🚫 "Sem identificação" VOLTOU à lista — decisão dele, corrigindo a minha

Em 28/08 **eu** tirei `sem_identificacao` da escolha, chamando-o de valor de
nascimento da migração 031. Ele corrigiu em 18/09:

> *"sem identificação é sem identificação mesmo, não é só porque tem empresa
> vinculada que é cliente. esse cad deve ser feito a mão"*

**E o banco já concordava com ele:** `conversas.vincular()` insere o contato
**sem definir `relacao`**, então ele nasce `sem_identificacao` pelo default da
coluna. **Vincular empresa nunca marcou ninguém como cliente.** Medido em
18/09: **19 contatos `sem_identificacao`, todos COM empresa** — pessoas que
ninguém identificou ainda, não clientes.

| Onde o Tipo aparece | Antes de 18/09 | Agora |
|---|---|---|
| Contatos (`CAD_1.2`) | 8 valores | 8 valores |
| Conversa, **com** empresa | 8 valores | 8 valores |
| Conversa, **sem** empresa | 7 (sem `sem_identificacao`) | **8** |

Sem o valor na lista não havia como desfazer uma classificação errada de
dentro da conversa — só pela tela de Contatos. `RELACOES_ESCOLHIVEIS` saiu do
código, sem uso.

🚨 **O placeholder `<option value="">"sem cadastro"` agora só aparece enquanto
é verdade** (`v-if="!aberta.contato_id"`): com contato criado não há volta, e
opção que não leva a lugar nenhum é ruído. Ele fica **selecionável, não
cinza** — o painel inteiro não tem uma única `<option>` desabilitada (22
`<option>` em 6 telas, conferido), e a convenção de placeholder aqui é
`<option value="">`, como nas outras 7. A regra do "cinza com motivo" vive em
**botão**, não em item de lista.

## O que a suíte passou a defender

Os 21 testes de `ficha_e_rotulos.teste.js` afirmavam o rótulo do botão, o
modal e a classe do campo — **nenhum afirmava o valor selecionado do Tipo**, e
é por isso que o defeito passou por suíte verde. Entraram 4:

| Teste | O que trava |
|---|---|
| contato `tecnico` sem empresa | o seletor mostra `tecnico`, não `""` |
| sem contato nenhum | o seletor fica em `""` e diz "sem cadastro" |
| `sem_identificacao` escolhível | está nas opções; o placeholder some com cadastro |
| sem permissão | o chip **lê** "Técnico", em vez de "Sem cadastro" fixo |

⚠️ `codigosPermitidos` no duplo virou `ref` (era `computed`, somente leitura):
sem isso não dá para tirar a permissão e conferir o que o outro público vê.


---

# 2026-09-23 — a rodada dos dez itens (ordem de execução aprovada por ele)

Origem de cada linha: 🔵 frase dele · 🟡 sugestão minha. Tudo com teste que
**reprova sem a mudança** (conferido rodando contra a versão anterior), suíte
inteira uma vez antes de publicar, servidor primeiro e tela por último.

| # | Item | O que mudou | Prova |
|---|---|---|---|
| 1 | 🔵 20 | "Sem preferência = desligado" corrigido em `Atalhos.vue`, `preferencia.py` e aqui (linha do Enter): **o Enter é a exceção desde 22/09, nasce LIGADO** | leitura |
| 2 | 🔵 19 | `partesDoTexto` foi para `util/mencao.js`; a tela e o `mencao.teste.js` importam a MESMA função. Teste novo monta o Chat interno e confere o destaque no balão | 9 + 1 |
| 3 | 🔵 18 | O laço de 5 s do Chat interno: **sala primeiro, lista depois, uma vez** (era lista, sala, lista) | reprova na versão antiga: lista ia 2× |
| 4 | 🟡 6 | Teste que trava a porta do `/config` para o atendente, e a REGRA geral: nenhuma aba visível com a mãe invisível, em qualquer perfil | com `CFG_0.1` trancado em memória, 2 reprovam |
| 5 | 🔵 13 | Lista: **não lidas primeiro**, depois a mais recente; concluída no fim; **busca continua só pela mais recente** | reprova na versão antiga |
| 6 | 🔵 21 | O resumo da transferência vira **nota interna** na conversa; o convite ganha "Recado (opcional)", que também vira nota | 5 backend + 3 tela |
| 7 | 🔵 17 | Bolinha do estado de quem responde: lista, cabeçalho (em texto), convidar e transferir (em texto no `<option>`) | 4 backend + 3 tela |
| 8 | 🔵 22 | Aba **Time**: conversas sem dono dos times de que eu sou membro | 4 backend + 2 tela |
| 9 | 🔵 11 | **Bloquear / desbloquear** pelo painel, filtro "Bloqueados (N)", envio ao cliente travado para bloqueado | 9 backend + 4 tela |
| 10 | 🔵 16 | **Editar** (15 min) e **apagar para todos** (48 h) a MINHA mensagem | 11 backend + 5 tela |

Medido antes do item 5: na aba Todas, para uma atendente real, a 1ª conversa
estava **lida** e a última não lida na **posição 98 de 100**. Depois: as 91
não lidas nas posições 0–90 — **23 delas nem entravam nas 100 antes**.

## Prova real (23/09, número dele, conversa 12845, `assumir=False`)

| Passo | Resultado |
|---|---|
| Enviar, **editar** | ✅ o WhatsApp aceitou; `conteudo` novo, `conteudo_original` guardado |
| **Apagar para todos** | ✅ aceito; `apagada_em` marcado, texto preservado |
| **Bloquear** | 🔴 **o WhatsApp recusou: "Error blocking user / bad-request"**. Nada foi anotado nem bloqueado |
| A conversa 12845 | igual antes e depois (`fila`, sem dono) |

🚨 **O BLOQUEIO NÃO FUNCIONA COM O NÚMERO DELE.** O webhook mostra o contato
em `addressingMode: lid`; a Evolution 2.3.7 **não expõe o LID** por nenhuma
rota de leitura (`whatsappNumbers`, `findContacts`). Não provei se vale para
todos — provar exigiria bloquear o número de outra pessoa. A tela agora diz a
causa em vez de "Internal Server Error".

## Decisões que tomei dentro do meu limite

1. **Ordem por "tem não lida", não por quantas** — e o `EXISTS` na ordem, com
   a contagem exata só nas linhas mostradas: 117 ms → **38 ms** (antes da
   mudança eram 25 ms).
2. **A migração 049 trouxe só resumo manual** — 21 dos 22 eram texto
   automático da saída do dono.
3. **Recado de convite só vira nota se alguém entrou**; falhou a nota, o
   convite vale e a tela diz.
4. **Uma régua de estado** (`util/estado.js`), com os rótulos do Chat interno.
   A tela de Atendentes diz "Ausente" onde as outras dizem "em pausa" — **não
   mexi**.
5. **Aba Time é filtro de vista, não permissão** — quem não é do time continua
   vendo a conversa em "Sem dono".
6. **Bloqueio:** sai das abas mas **aparece na busca, marcado**; nota interna
   continua; **só quem está na conversa bloqueia**, **qualquer um desbloqueia**;
   grupo não se bloqueia; histórico, não estado.
7. **Editar e apagar: só o autor.** Janelas 15 min e 48 h (o WhatsApp dá ~2
   dias para apagar; ficamos abaixo).
8. **O acesso a "Bloqueados" só aparece quando há algum** — não é uma quinta aba.

## ⚠️ O que só o uso fecha

- a **barra com quatro abas** (Todas · Sem dono · Minhas · Time) cabendo na
  coluna da lista — build limpo não vê layout (`M9`);
- a aba Time **com 8–9 membros por time** mostra quase tudo para todos: ela
  só separa de verdade quando os times forem revisados na tela Times.


---

# ✅ A verificação de 23/09 (16h), depois da rodada — só leitura

🔵 Pedido dele: *"verifique se os serviços e recursos para uso do movizap
funcionam corretamente"*. Nada foi enviado nem alterado.

| Recurso | Medido |
|---|---|
| Serviço `movizap` | ativo; **3.767 requisições na última hora, 0 erro** no log |
| Tela | a publicada é a nova (`index-nQqmIY-R.js`) |
| WhatsApp | Atendimento e Informativos com estado `open` |
| Webhook | 349 eventos na última hora; **0 pendente; 0 erro em 24 h**; mensagem entrando e saindo |
| E-mail (`ler_caixa`, a cada 2 min) | lendo; 2 `ReadTimeout` do Gmail no log inteiro, recuperados na rodada seguinte |
| Chat interno | 18 mensagens nas últimas 24 h |
| Sync do Harmonit | 05:45 e 17:45 em dia (#106); **os mesmos 7 erros por rodada** há dias |
| Backup do banco | 02:40 (cron) e 15:22 (manual, antes da 049/050) |
| Migrações | 049 e 050 aplicadas; `numero_bloqueado` existe |

## 🔴 O defeito que a verificação achou (existe desde 07/08)

**O atendente fica SEM a lista de times e SEM as classificações na Caixa.**

- A Caixa carrega `/api/times` e `/api/classificacoes` num `Promise.all`;
- `/api/classificacoes` exige `CFG_4.1` (tela de configuração) — atendente
  recebe **403** (20 vezes em 12 h);
- a rejeição derruba o `Promise.all` inteiro, e `times` também fica vazio,
  embora `/api/times` responda 200 (é aberta a `ATD_1.1`).

**Efeito:** no "Transferir", o seletor de time aparece vazio para quem não é
dono — **é por isso que nenhuma conversa tem time**, e a aba Time (entregue
hoje) não recebe nada. No "Concluir", a classificação fica sem opção (ela
não é obrigatória desde 11/08, então concluir funciona).

🟡 **Proposta, não aplicada:** pedir as duas listas separadas e abrir a
LEITURA das classificações a quem atende (`ATD_1.2`); a escrita continua em
`CFG_4.1`. Teste de tela com o 403 simulado. **Esperando a palavra dele.**

⚠️ **Por que a suíte não pegou:** os testes da Caixa montam a tela com o dublê
devolvendo 200 para tudo — o 403 é do perfil, e o dublê não tem perfil.

## A Evolution — avaliada, atualização adiada por ele

As 4 rodam **2.3.7**, a última estável; acima só a 2.4.0-rc (mai/2026), com
licença obrigatória. Detalhe e propostas no `Proximos_Passos` › 0.5 › 3.


## ✅ Corrigido em 23/09 (16h30), com a palavra dele (*"pode aplicar 1"*)

- `GET /api/classificacoes` passou a exigir **`ATD_1.2`** (quem atende); criar,
  editar e desativar continuam em `CFG_4.1`; as **inativas** só vêm para quem
  alcança `CFG_4.1`.
- A Caixa carrega times e classificações com `Promise.allSettled`: uma lista
  que falha não apaga a outra.

**Prova:** `tests/teste_classificacoes_leitura.py` (atendente real de teste)
e o caso novo do `caixa_2309.teste.js` — **os dois reprovam com o código
anterior**; o caso das inativas reprova sem a guarda. Suíte **1.148 verdes**
antes de publicar. **No serviço no ar, como a atendente Karla:** as duas rotas
respondem 200 e os **7 times** aparecem.

⚠️ **Achado da mesma medição:** o cadastro de classificações está **vazio**
(0 linhas; nenhuma das 121 concluídas tem classificação). A lista vazia é
correta — "Classificar" está pausado por ele desde 31/08.

⚠️ **E um defeito MEU no caminho:** a primeira versão do teste das inativas
lia a coluna `ativa`, que não existe (é `ativo`), e passaria sempre. Pego ao
medir o banco; o teste passou a criar uma ativa e uma inativa e conferir pelo
nome.


## 24/09 — presença: status por tempo, offline não recebe, afastamento, fim de expediente

🔵 Pedidos dele, com as respostas que ele deu às perguntas:

| # | Pedido | Onde |
|---|---|---|
| 1 | *"painel de regra de tempo por status, igual ao MSN = 15min sem interação -Ausente; 1h sem interação Offline"* -- interação = **só ação de atendimento** | Configurações › Geral; `presenca.py` |
| 2 | *"Não é possivel receber conversa se estiver offline, ao transferir, no painel, aparece informação para o atendente 'O atendente escolhido está offline e não poderá continuar o atendimento'"* | `conversas.transferir` + painel Transferir |
| 3 | *"Para o owner, pode ter o status para marcar 'sempre online' - dentro da jornada que o owner tbm terá, mas será exclusivo dele"* | Minha conta |
| 4 | modal obrigatório de transferência *"somente em caso de férias ou algo do tipo"* | Atendentes › Editar › Afastamento |
| 5 | *"fim do expediente não transfere, só informará mensagem pronta"*, em branco e com *"'ativar' ou 'não'"* | Geral; `automacao.fora_do_expediente` |
| 6 | jornada: *"copiar para os dias"* e *"mostrar a duração"* | Atendentes › Editar › Jornada |

🟡 **Decisões minhas**, cada uma com o porquê:
- **Ler não é ação.** A Caixa relê a conversa aberta a cada 8 s; contar leitura
  manteria online quem só deixou a aba aberta. Contam as rotas que passam por
  `_exige_estar_na_conversa` (quem ESCREVE) mais assumir e entrar.
- **O sistema só desfaz o que ele fez** (`estado_automatico`): como o MSN, a
  próxima ação devolve a "disponível" quem a regra derrubou; o que a pessoa
  escolheu fica. Escolher estado conta como ação.
- **A regra nasce desligada**; ligar dá "agora" como ponto de partida a quem
  nunca agiu. Ligada de cara, os 10 iriam para offline no mesmo minuto.
- **Mensagem de fim de expediente** só quando a conversa tem dono, a jornada
  está ligada, o dono tem jornada e está fora dela; uma vez a cada 12 h por
  conversa; nunca em grupo. Mesmas travas da saudação.
- **Afastar** exige destino também no backend, transfere uma a uma pelo
  caminho de sempre (rastro + nota) e só afasta se TODAS passaram. Escolher
  estado na Minha conta encerra o afastamento.
- No Transferir, o offline **continua escolhível** (é assim que se lê o aviso);
  quem trava é o botão, e a API.

🚨 **CAIU A REGRA DE 17/09** (*"offline é escolhido, não deduzido"*), por
decisão dele. As frases que a afirmavam na Minha conta passaram a depender da
regra: com ela ligada, a tela diz que o sistema também muda o estado.

🚨 **ACHADO NO CAMINHO — `em_jornada` IGNORAVA O FUSO.** Recebia `now(utc)` e
comparava com a jornada gravada em hora local: 08:00-12:00 virava "fora" às
09:00 de Brasília. O comentário de quem chamava dizia que respeitava o fuso.
Ninguém tinha jornada (medido em 24/09), então nada foi afetado; o teste
`test_em_jornada_usa_o_fuso_da_pessoa` reprova no código antigo.


## 24/09 (tarde) — lote para a Ludmila, auditoria e distribuição automática da fila

### O lote (🔵 *"os que tem mensagem não lida e sem atendimento a mais de 1 dia, pode colocar para ludmilla"*)

Regra lida: conversa direta, sem dono, com a última mensagem sendo do
cliente e com mais de 1 dia. Medido antes: **43** (8 de 1 a 7 dias, 16 de 7 a
30, 19 com mais de 30; a mais antiga de 07/08), nenhuma com time. Feito pelo
caminho de sempre (`conversas.transferir`), registrado em nome do owner e com
a nota *"Transferida em lote para Ludmila por decisão do owner (24/09)"*.
**Uma primeiro, conferida relendo o banco; depois as 42.** 43 de 43 certas,
0 falhas. A Ludmila passou de 13 para 56 conversas abertas.

### A auditoria (pedida por ele) — 8 pontos, 4 achados, todos corrigidos

| # | Ponto | Resultado |
|---|---|---|
| 1 | Trava do owner | 6 de 6 rotas OK. 🚨 **Achado:** e-mail não era único e a entrada pelo Google casava por `sub` OU e-mail sem ordem -- um admin criando conta com o e-mail do owner deixava a entrada dele ambígua, podendo derrubá-la. **Migração 053** (e-mail único) + entrada prefere quem já tem o `sub` |
| 2 | Offline não recebe | 🚨 **Achado:** quando o dono sai, o herdeiro era escolhido sem olhar offline/afastado. Corrigido; o teste reprova no código antigo |
| 3 | Corrida da regra de tempo | OK |
| 4 | Afastamento pela metade | Backend OK; a tela passou a reler a lista quando falha |
| 5 | Fim de expediente | OK (só mensagem do cliente, nunca grupo, nunca duas vezes) |
| 6 | O que a API dá ao admin | OK; o login vai na resposta (não é segredo; a tela esconde) |
| 7 | Rota removida | OK, ninguém a chama |
| 8 | Textos falsos | 🚨 **Achado:** a ajuda da Caixa ensinava j/k/a/c SEMPRE, e os atalhos nascem desligados. Agora só aparece com eles ligados, e mostra a tecla DA PESSOA |

### Distribuição automática da fila (Configurações › Geral)

🔵 Pedido: *"as conversas novas ou que fiquem 10min sem ninguem assumir, vão
automatiamente para a Ludmilla, coloque em uma caixa de seleção"*. Respostas
dele: **1a** só entra conversa em que o cliente escrever depois de ligar;
**2b** nenhuma vai na hora, todas após o tempo; **3** *"se tiver time não vai
a ela"*; **4a** *"Vão para Erika na mesma regra e depois fila se ambas
estiverem offline"*, com aviso.

- Caixas de seleção **Quem recebe** e **Se estiver offline, vai para**, e o
  tempo (10 min). Nasce **desligada**; ligar grava o marco da regra 1a.
- 🟡 Os minutos contam da **primeira** mensagem do cliente depois da última
  resposta nossa; grupos ficam de fora; a nota é do **sistema**; motivo
  `inatividade` (existia no vocabulário e nunca tinha sido usado).
- 🚨 **A trava da corrida:** `transferir(..., so_se_sem_dono=True)` põe a
  condição no próprio UPDATE -- quem assumir no mesmo segundo ganha.
- Fila e Início mostram para onde está indo, que o primeiro está offline, ou
  que parou (`AvisoDistribuicao.vue`).
- Roda no laço de 1 min da presença, **depois** da regra de status.


## 24/09 (fim da tarde) — notificações (CFG_11.1) e a regra de status em 30 min

### Notificações

🔵 Pedidos dele, com as respostas às quatro perguntas: contador nas **abas**
(*"somente minhas e time, por enquanto"*); notificação *"somente de conversas
assumidas"*; teto de **4**, e *"entrar uma nova, dai toca uma vez só e para,
assim não some a atenção"*; *"pisca aba obrigatoriamente"*; tom e volume
*"com minimo de 1 (1 até 5)"* por pessoa; o liga/desliga por pessoa *"só
aparece ao Owner"*, e desligada *"some tudo"*.

| Peça | Onde |
|---|---|
| Verificador (em toda tela, a cada 8 s) | `componentes/Notificador.vue`, montado na casca (`App.vue`) |
| A regra de quando toca, em função pura | `util/regraToque.js` — testada com 2, 20, "conversa nova" e F5 |
| Os tons (Clássico, Suave, Sino, Alerta), gerados no navegador | `util/som.js` — sem arquivo; volume 1–5 sem mudo |
| Rota | `GET /api/eu/notificacoes` (abas, `assumidas`, `donas`, ativa, tom, volume) — conta com a MESMA `conversas.listar` da Caixa |
| Tela | Configurações › **Notificações** (`CFG_11.1`, `atendimento`) |
| Liga/desliga do owner | `atendente.notificacao_ativa` (054); `GET /api/notificacoes/equipe` e `PUT /api/atendentes/{id}/notificacao` recusam quem não é owner |

🟡 Decisões minhas: a primeira leitura depois de abrir o painel **nunca toca**
(senão todo F5 tocaria até 4 vezes); mensagem nova numa conversa que já estava
não lida não toca de novo; a aba só pisca com o painel em **segundo plano**;
desligada pelo owner, o **contador fica** (é informativo); o navegador bloqueia
som antes do primeiro clique, e a tela mostra *"Clique para ativar o som das
notificações"* em vez de falhar calada.

⚠️ **O contador da aba é selo no canto**, fora do fluxo: em linha ele alargava
as abas e as quatro quebravam em duas linhas (visto na prévia).

Medido no ar (24/09, 16:14): a rota leva 92–162 ms por pessoa; os 11 nascem
com notificação ligada. A Ludmila tinha 1 não lida em Minhas numa conversa
que ela só **acompanha** — não toca, porque não é dona. É a regra.

### A regra de status em 30 min

🔵 *"pode ajustar para 30, mas deve ser ajustada no painel por mim mesmo"*:
Ausente = **30 min** (era 15), Offline = 60, gravados na `config`. A regra
**continua desligada** — ele liga na Geral.

### S20 — o script revisado, NÃO aplicado

🔵 *"corrija o script do S20 mas nao implante ainda"*. Dois defeitos corrigidos
(rodar duas vezes deixava o nginx quebrado no disco; falha no `nginx -t` não
restaurava) e backups fora de `sites-enabled`. Exercitado em cópia: aplica uma
vez, na segunda não faz nada, e no caminho de falha restaura idêntico (hash).
Espera a decisão dele.


## 25/09 — o owner sai dos textos, e o Plano 1 (Atendentes e Times)

### O owner é invisível para a operação

🔵 *"owner é invisível para operação do Movizap, não pode ficar sendo usado como
justificativa ou explicação."* Texto de tela diz o que acontece, não quem
decidiu. No ar às 09:28: 9 textos trocados (Notificações, Minha conta, Geral,
Atendentes, Início) e as 4 recusas da API viraram *"Você não tem permissão
para esta alteração."*. Os 43 resumos do lote de 24/09 (*"por decisão do
owner"*) foram reescritos no banco para *"Cliente esperando há mais de 1 dia,
sem atendimento."*, 43 de 43 relidos.

**🚨 Configurações: seis abas abriam sem a barra de abas (corrigido 25/09, 11:27).**
Geral e Atalhos (28/08), depois Eventos, Minha conta (22/09), Notificações
(24/09) e Mensagens rápidas (25/09) montavam a página direto em vez da casca:
clicar na aba sumia com a barra e a pessoa ficava presa. O comentário do
roteador dizia o contrário. Achado pelo owner (*"não encontrei nas minhas
configurações como owner"*). Agora todas montam a casca, e
`config_rotas.teste.js` reprova se uma voltar a montar direto. Detalhe: a
lista de abas é lida ao abrir o painel -- aba nova só aparece depois de
recarregar.

**Plano 1 no ar em 25/09, 10:47** (restart → build → migração 056; a 055 entrou
às 10:31). Suíte completa 1.231 verde antes; conferido depois em produção:
11 ativos, owner fora da lista do admin, laço de afastamentos sem erro.

### Atendentes (CAD_2.1)

| O quê | Como ficou | Origem |
|---|---|---|
| Ativo/Inativo | interruptor na seção **Acesso** do Editar, no lugar do botão "Desligar". Inativar confirma e pede quem recebe as conversas abertas (obrigatório); reativar é direto. A própria conta não tem interruptor. Inativo não entra e a sessão cai; conta, times e histórico ficam | 🔵 *"um interruptor, inativo não loga a conta permanece lá"* |
| Owner para o admin | some da lista, do detalhe (404) e dos membros dos times; salvar um time sem vê-lo não o tira de lá | 🔵 *"owner não deve aparecer para admin"* |
| Teto de conversas | saiu da tela, da API e da Minha conta | 🔵 *"não deve haver máximo de conversas"* |
| Afastar | **Saída** (hoje por padrão) e **Volta** (obrigatória). Saída hoje: transfere já. Saída futura: "Marcar afastamento", substituto obrigatório (offline agora pode ser escolhido; se no dia não puder receber, as conversas vão para a fila). A lista mostra "Férias de dd/mm a dd/mm"; o Editar tem "Cancelar afastamento marcado" | 🔵 *"um calendário já indica a saída e a volta, daí volta"* |
| Volta | automática no dia; a pessoa volta **offline** | 🔵 a volta; 🟡 o offline |
| "mostrar desligados" | virou "mostrar inativos"; o chip, "inativo" | 🟡 |

### Minha conta (CFG_10.1)

Afastado ou com afastamento marcado, aparece o campo **Dia da volta**: hoje ou
antes encerra (ou cancela o marcado). 🔵 *"ela loga e vai na configuração
dela e coloca o dia de ontem"*. Os quatro estados ficam **travados** (e com
cara de travados) enquanto está afastada; o backend recusa também. A frase
antiga, *"Escolher um estado abaixo encerra o afastamento"*, saiu (M12).

### Caixa de entrada › aba Time

🔵 *"o filtro dele pode ter filtro por times que a pessoa estiver inserida"*.
Quem está em dois ou mais times ganha **Filtrar por time** ("Todos os meus
times" ou um deles); com um time só, não aparece. Cada conversa da aba mostra
o selo do time. `/api/times` passou a trazer `sou_membro`.

### Achado lateral, sem mexer

Na Caixa em largura de celular (390 px) a lista já aperta: nomes cortados em
"J..." e as marcas de uma conversa passam por baixo do painel vazio. É
anterior a 25/09.

## 25/09 — Plano 2: notificações

**No ar em 25/09, 10:57** (restart → build; sem migração). Suíte completa
1.236 verde antes.

| O quê | Como ficou | Origem |
|---|---|---|
| Só marca lida o que foi visto | a Caixa relê a conversa aberta a cada 8 s com `?ler=false` quando a aba está escondida; ao voltar para a aba, relê já e marca. Abrir a conversa continua marcando (regra da Erika, 15/09). Antes, a mensagem que chegava com a pessoa fora da tela virava "lida" em até 8 s, sem tocar | 🔵 *"Só marca lida vista"* |
| A conversa à vista não toca | a Caixa avisa ao Notificador qual está aberta (`notificacoes.conversaAberta`); com a aba à vista, ela não toca (e continua contando para o teto de 4) | 🔵 mesma resposta |
| Aviso no canto da tela ("igual do MSN") | balão do navegador com **nome + trecho** (até ~100 caracteres; mídia vira "Foto", "Áudio"...), só com o painel fora de foco, um por conversa (`tag`); clicar abre a conversa. Permissão pedida em contexto: convite no canto ("Ativar avisos na tela" / "Agora não", que some por 7 dias) e linha na CFG_11.1 com o estado (ativado / ativar / bloqueado, com o passo a passo) | 🔵 *"igual do MSN?"*, *"considere UX/UI"*, *"Nome + trecho"*; 🟡 o desenho |
| Contagem das abas | `listar(so_nao_lidas=True)` pela mesma régua da bolinha, sem o teto de 500 que cortava calado; medida em 25/09: de 71–131 ms para 29–45 ms por pessoa a cada 8 s, e o mesmo resultado da lista antiga para os 3 atendentes com mais conversas | 🟡 |
| Ligar/desligar de id inexistente | 404 (era 200 vazio) | 🟡 |

**Fica de fora, com o motivo:** várias abas (medido: ~1 aba por IP, sem dado
por pessoa) · conversa sem dono não toca (a distribuição para a Ludmila existe
e toca pelo fluxo normal, mas **está desligada e sem ninguém escolhido** --
quem liga é ele, na Geral) · Chat interno e E-mail (*"somente minhas e time,
por enquanto"*).

**Limites que a tela diz:** o aviso só sai com uma aba do MoviZap aberta, e o
"Não perturbe" do Windows o cala. Clicar no aviso com a Caixa já aberta agora
abre a conversa (antes a URL mudava e a conversa não: faltava o `watch` no id
da rota).

## 25/09 — Plano 3: mensagens rápidas (CFG_12.1)

**No ar em 25/09, 11:12** (migração 057 às 11:01 → restart → build). Testes
direcionados verdes (214 Python, 207 JS); a suíte completa já tinha rodado
duas vezes na sessão, o teto combinado.

### Configurações › Mensagens rápidas

| O quê | Como ficou | Origem |
|---|---|---|
| Três abas | **Padrões** (owner e admin criam; quem atende vê só para leitura), **Minhas notas** (cada um as suas; só a pessoa vê), **Formulários** (links; owner e admin) | 🔵 *"Serão em tipos: pode criar uma aba disso nas configurações"*, *"Owner e admin criam as do tipo 'Padrões'"*, *"O formulario serão links"* |
| Apelido | obrigatório, até 60; é o que aparece na lista da conversa. Único por tipo (e por dono, nas notas) | 🔵 *"apelido curto como 'Mensagem de encerramento'"* |
| Variáveis | três botões inserem no cursor: **Cliente** `{cliente}` (a empresa), **Nome do contato** `{contato}` (a pessoa; sem cadastro, o nome do WhatsApp), **Saudação do horário** `{saudacao}` (Bom dia até 12h, Boa tarde até 18h, Boa noite). Prévia com "Pastelaria Velasco" e "João" | 🔵 as três e *"Empresa × pessoa"*; 🟡 os cortes, os botões, a prévia, o nome do WhatsApp como reserva |
| Formulário | campo de link; recusa o que não começa com `https://` | 🔵 links; 🟡 a validação |
| Desativar e apagar | "Aparece na conversa" desliga sem apagar; apagar pede confirmação e não mexe no que já foi enviado | 🟡 |

### O botão na conversa

Botão **redondo** com o raio, ao lado do microfone, na Caixa de entrada e no
Chat interno. Abre o menu **Mensagens rápidas** com as abas dos tipos, busca
pelo apelido e teclado (setas, Enter, Esc). Escolher preenche as variáveis com
a conversa aberta e põe o texto **no cursor** do campo, **ainda editável**;
variável sem dado fica em branco e aparece o aviso *"Sem dado para Cliente:
ficou em branco. Confira antes de enviar."* No Chat interno aparecem só
**Minhas notas e Formulários**. No celular, o menu vira folha fixa com 16 px
de margem.
🔵 *"no canto inferior das conversas, pode ter o botão redondinho"*, *"Só o
botão"*, *"Minhas notas e Formulários"* (interno); 🟡 busca, teclado e aviso.

### Anexo com texto, e o áudio

O texto do campo já ia junto do anexo (é a legenda). 🔵 *"se não estiver
assim hoje, já aproveite revisitar e ajustar"*: com **áudio**, o WhatsApp não
mostra legenda, e o cliente não recebia o texto. Agora, com áudio, o texto sai
**numa mensagem própria, logo depois**; imagem, vídeo e documento continuam
com legenda. Falta provar num envio real.

## 25/09 — modo celular (Caixa e Chat interno)

🔵 *"verifique a compatibilidade do movizap somente para chat interno e
externo via navegador mobile, os mesmos recursos, porém somente os chats"*.
No ar às 17:22, com a palavra dele (*"pode sim"*); o computador não mudou.

**Como foi medido antes de construir:** prévia Playwright em 390×844 com
toque (Chromium), frontend copiado em `/tmp`, API simulada. Achou que
**nenhuma das duas telas era usável no celular**: lista e conversa
empilhadas na mesma tela, mensagens somem numa faixa de ~30 px entre
cabeçalho e campo de escrever, ações do balão só apareciam no hover (0
visíveis no toque), menu lateral ocupava 62 px dos 390, alvos de toque
abaixo de 40 px.

| O quê | Como ficou |
|---|---|
| `BarraCelular.vue` | Caixa, Chat interno, Sair — nasce só em largura de celular |
| Navegação | lista **ou** conversa, nunca as duas juntas; botão Voltar e o voltar do aparelho funcionam |
| Ações do balão | viram acessíveis por toque (antes só apareciam com o mouse em cima) |
| URL | `/chat?sala=`, para abrir direto numa sala |
| Alvos de toque | 44 px, o piso já usado no resto do painel |
| Altura da tela | `dvh` no lugar de `vh` — o teclado do celular não empurra o layout |
| Áudio do iPhone | rótulo `audio/mp4` em vez de `audio/ogg` (o iPhone grava MP4/AAC, não Ogg) |

**Provado na prévia:** fluxo inteiro em 390 px, 0 erros de JavaScript, 209
testes JS verdes, computador idêntico em 1280 px. **Falta ele:** testar no
celular real, inclusive o áudio pelo iPhone para `+5518998116168`, e o
celular deitado.

## 15/10 — Ligações do MicroSIP: a aba (LIG_1.1)

🔵 *"considere que vamos precisar de uma aba nova no Movizap para 'Ligações' -
a idéia é um grid simples que tenha as ligações do historico do MicroSip,
consultadas por cliente - ja da base Movizap, ou por Atendente, ou por data ou
por numero, etc, exportar e importar e um botão para baixar a ligação se quiser
ou reproduzir por lá"*.

### A aba Ligações

Grid com uma linha por ligação: quando, sentido (feita, recebida, perdida),
número, cliente, atendente (com o ramal), duração e a gravação. Filtros de
período, atendente, sentido, número e "só com gravação"; paginação de 50.

- **Ouvir e baixar na própria linha.** O áudio vem por `pedirBlob` (o token
  vive no cabeçalho, e `<audio src>` não o manda); arrastar funciona porque o
  blob está inteiro na memória. Um player por vez, e o blob é liberado ao
  trocar ou sair da tela.
- **Exportar CSV** do que está filtrado, com rastro: quem exportou, quando,
  com que filtros e quantas linhas (`ligacao_exportacao`).
- **Faixa de cobertura no topo**, e é ela que impede a tela de mentir por
  omissão: diz quantos atendentes têm agente, com o último contato de cada um,
  e **nomeia quem está de fora**. Sem isso, quem não tem agente instalado
  pareceria não ter ligado. A mesma frase aparece no estado vazio.
- **Cliente em várias empresas** vira "nome +N", nunca uma empresa escolhida
  no lugar das outras. Sem cadastro aparece como "sem cadastro", que é
  diferente de vazio.
- ⚠️ **Não há busca de empresa por nome:** isso é `CAD_1.1`, permissão que
  esta aba não tem. Quando se chega aqui pela ficha de uma conversa, o
  `cliente_id` vem na URL e aparece como chip removível.
- 🚨 **Nasceu só do owner e durou um dia.** Horas depois, em 15/10: *"pode
  exibir a aba para todos"*. Passou à permissão **`atendimento`** — todo
  atendente (e o admin) vê a aba, ouve, baixa e exporta. Fica de fora só o
  perfil `cadastro`. É por isso que o rastro de `ligacao_exportacao` deixou de
  ser detalhe: com a aba aberta a todos, ele é a única resposta para "quem
  levou o quê".
- O **import** que ele pediu junto é o Bloco 9 do plano (retroativo de PC que
  ainda não tinha agente) e não entrou nesta rodada.

## 28/09 — Plano 4: nota editável, Chat interno com a cara da Caixa, anexos em lote

**No ar em 28/09** (migração 061 → restart → build). Suíte completa
1269/1272 antes de publicar (as 3 falhas são de antes desta sessão, sem
relação — dois testes de layout e a documentação da migração 060).
Detalhe técnico em `docs/02_Modelo_Dados.md`.

### Nota interna (Caixa de entrada)

🔵 *"nota interna editável/apagável por quem escreveu, com 'editada por X,
em…' e ícone da versão anterior"*. Mesmo botão de editar/apagar que a
mensagem enviada já tinha, agora também no balão de nota (`.balao--interna`).
**Sem janela de tempo** (decisão dele, 28/09) — é registro interno, nunca
sai para o cliente. Reaproveita as colunas que a Caixa já tinha desde 17/09;
não precisou de tabela nova.

### Chat interno: editar, apagar e o visual da Caixa

🔵 *"editar (15 min) e apagar (48h) a própria mensagem, como na Caixa"* +
*"ajustar o painel interno visualmente igual ao do externo e as
confirmações de envio e leitura tbm"*. O balão do Chat interno passou a
usar o mesmo desenho da Caixa — cor, bico, tique — no lugar da cor de
acento genérica de antes. Tique de leitura: em conversa de duas pessoas,
mostra ✓✓ azul quando o outro leu; em grupo, só quando **todos** leram
(decisão dele). Não existe "entregue" aqui — é tudo local, sem WhatsApp
envolvido.

### Até 10 anexos por envio

🔵 *"até 10 anexos por envio, texto na 1ª mensagem, 25 MB cada"* — Caixa e
Chat interno. Seleciona vários de uma vez; cada um vira um balão, o texto
digitado vai só no primeiro. Se um arquivo do meio falhar, para e avisa
quantos já foram enviados.

**Fica de fora, registrado, não pedido:** o Chat interno ainda marca como
lida mesmo com a aba em segundo plano (a Caixa só marca com a aba visível,
desde o Plano 2) · decifrar a edição cifrada de cliente em grupo (achado de
25/09, é criptografia real, não virou código).


## ATD_1.2 — Ligações, Outros contatos e rascunho (15/10)

**Botão `Ligações`** na ficha: modal com as ligações daquele número nos
**últimos 7 dias**, separadas em `Feitas`, `Recebidas` e `Perdidas`, com hora,
duração, quem atendeu, e ouvir/baixar a gravação na própria linha. O modal diz
**quantos atendentes têm agente instalado** — sem essa linha, "nenhuma ligação"
e "aquele PC não manda" ficam iguais na tela. O rodapé **Ver todas na aba
Ligações** aparece só para quem tem `LIG_1.1`.

**Botão `Outros contatos`** na ficha: os contatos da empresa vinculada, com
papel e telefone, o atual marcado como "este", chip `sem WhatsApp` para quem
foi conferido e não tem, e **Mensagem** por linha, que pula para a conversa
daquele número (ou abre "Nova mensagem" preenchida, se ela ainda não existe).
Vazio **diz por quê**: número sem cadastro é um caso, empresa com um contato só
é outro.

**O `dt>Contato` passou a mostrar o telefone** — os dois primeiros, com `+N`
quando há mais.

**Rascunho por conversa:** o que foi digitado e não enviado fica guardado
naquela conversa (`localStorage`, chave `movizap.rascunho.<id>`), sobrevive a
F5 e à troca de conversa, aparece como chip **rascunho** na lista, e morre em
três momentos: envio bem-sucedido, texto apagado, e fim da sessão do dia.
🚨 Antes disso o texto **vazava** para a conversa seguinte.

**A barra de status** passou a dizer `sessão do dia · até HH:MM`, em cor de
aviso nos últimos 15 minutos.


## ATD_1.2 — a ficha, desenho A (15/10)

🔵 *"essa tela dentro da ficha esta redundante e um pouco feia"* → três mockups
→ *"Tipo A 100%"*.

**O defeito que ele viu:** o mesmo telefone **três vezes** na mesma tela — no
topo, em "Contato" (o nome do contato, derivado, era o próprio número) e na
linha de telefones acrescentada horas antes no Bloco 6. Duas das três eram
minhas, do mesmo dia.

O que está no ar:

1. **O telefone aparece uma vez.** A linha de telefones do Bloco 6 saiu.
2. **Nome derivado não se mostra como nome:** quando `contato.nome` é o próprio
   telefone, a ficha diz **"sem nome no cadastro"**. Ausência de dado com cara
   de dado é tela que mente. A comparação é por dígitos e exige 10 ou mais,
   para não confundir nome com número.
3. **As três consultas dividem uma linha** (`Ligações`, `Contatos`, `Empresas`),
   em vez de três botões soltos numa gaveta que é `flex-direction: column` e
   tem `max-height: 45%`. Rótulo curto na barra, nome inteiro no `title`.
4. **A empresa é um cartão:** razão social com peso, nome fantasia como
   subtítulo, CNPJ e e-mail numa linha de apoio com ícone. Os rótulos "Nome
   fantasia" e "CNPJ/CPF" saíram — o dado fala por si. O e-mail **quebra** em
   vez de cortar com reticências: e-mail cortado não dá para copiar.
5. **Desvincular saiu da pilha das consultas** e foi para o pé, depois de um
   fio, ao lado da contagem de empresas. Eram três botões de ler e um de
   apagar, todos iguais.
6. **O botão `Contatos` só existe havendo empresa** — sem ela o modal só teria
   "este número não está no cadastro", que a ficha já diz em âmbar.

⚠️ **Uma coisa do mockup A que NÃO foi feita:** lá o "Tipo" era chip no topo.
Aqui ele **fica na lista de dados**, porque para quem tem `podeTrocarTipo` ele é
um `<select>` — um controle, não um rótulo. Chip no topo mais campo embaixo
recriaria a duplicação que o desenho existe para matar.

**Provado:** 32 testes em `frontend/src/ficha_1510.teste.js` (a guarda do Bloco
6 que afirmava o contrário foi **reescrita**, não apagada: ela passou a guardar
a decisão nova), suíte de frontend **261 verdes**, e os 4 arquivos de teste que
leem a `CaixaDeEntrada.vue` conferidos à parte.


## ATD_1.2 — o log de ações na conversa (Bloco 11, 15/10)

🔵 *"ao final proponha log dentro da conversa interno apenas sobre ações de
transfernecia, inserir pessoas, etc, pode ser em Nota interna do Movizap"*.

Treze ações passam a deixar **uma linha** na conversa, no ponto do tempo em que
aconteceram: assumir, entrar, convidar, sair, remover alguém, devolver à fila,
transferir, encerrar, vincular, desvincular, mudar o tipo, bloquear e
desbloquear.

🚨 **LINHA, NÃO BALÃO.** Como balão o log entraria no fio com o mesmo peso do
que o cliente escreveu, ganharia o menu de editar e apagar, e a conversa viraria
metade conversa e metade log. Como linha discreta (ícone, quem fez, o que fez,
hora à direita) ele se lê de relance e se ignora de relance.

- **A frase vem do servidor**, nunca montada na tela: montá-la aqui faria o
  mesmo log ter dois textos quando esta tela mudasse, e o histórico não se
  reescreve junto com o frontend.
- **Evento que a tela não reconhece ainda aparece**, com um ponto no lugar do
  ícone. Tela que esconde o que não entende mente por omissão.
- **Sem os fios do separador de dia**: separador de dia aparece uma vez por
  dia; evento, várias vezes por atendimento. Com dois traços cada, o fio da
  conversa viraria uma escada.
- No celular a hora sai da linha — ali o que importa é o que aconteceu.
- **Transferência agora deixa rastro mesmo sem resumo.** A nota de resumo
  (23/09) só é gravada quando há resumo; até hoje, transferir sem escrever nada
  não deixava nenhuma marca na conversa. O evento e a nota de resumo são coisas
  diferentes e os dois continuam: a nota é o texto que quem assume precisa ler,
  o evento é o log.

**Provado:** 14 testes em `tests/teste_eventos_conversa.py` (cada ação, a
recusa de editar e apagar o evento, nota comum continuando editável, não contar
como não lida) e 8 em `frontend/src/eventos_1510.teste.js`.

⚠️ **Um teste que eu tive de desfazer:** a primeira versão chamava
`conversas.bloquear()`, que fala com a **API do WhatsApp de verdade** — a suíte
ficou pendurada nas retentativas de rede e o `timeout` teve de derrubar. Pior:
ia além de ler produção, ia tentar bloquear um número. Hoje o teste prova que
os dois eventos existem para o banco, e diz por escrito que quem prova o resto
é bloquear um número na tela.


## ATD_1.2 — "visto por" na nota (Bloco 12, 15/10)

🔵 *"um icone que ao clicar mostra que ja leu aquela nota, junto ao carimbo de
data e hora, bem pequeno mesmo"*.

Um olho pequeno ao lado do carimbo da nota, com o número de pessoas que a
tiveram na tela. Clicando, a lista: nome e hora de cada uma.

- 🚨 **"Visto por", nunca "leu".** O sistema sabe que a nota esteve na tela.
- 🚨 **Marca ao aparecer**, por `IntersectionObserver`, em lote e com 1,2 s de
  espera: rolar a conversa passa por dezenas de notas, e uma requisição por
  nota seria uma rajada.
- **Falhar ao marcar não vira erro na tela:** a pessoa está lendo e não pediu
  nada; o carimbo se perde e a nota é marcada na próxima vez em que aparecer.
- **Nota anterior ao início do registro diz isso**, em vez de "ninguém viu". A
  data mora no backend; repeti-la na tela criaria uma segunda verdade.
- O observador é remontado ao trocar de conversa e quando chega mensagem nova
  (o refresh de 8 s): elemento novo não nasce observado, e sem isso o recurso
  pareceria funcionar — as notas antigas apareceriam certas.

**Provado:** 11 testes em `tests/teste_nota_vista.py` e 9 em
`frontend/src/visto_por_1510.teste.js`.


## 19/10 — três pedidos dele, medidos antes de escritos

### LIG_1.1 — o REC de cada PC na faixa de cobertura

🔵 *"ajuste a mensagem do painel atual (...) inserindo no fim de cada linha de
o REC está ativado ou não"*.

O que fez o pedido existir: em 19/10, **4 dos 5 PCs com agente estavam com a
gravação automática desligada** no MicroSIP, e a faixa dizia "30 ligações" de
um PC que não tinha gravado nenhuma delas. Medido: 3404 com 32 ligações e 20
gravações; 3348 com 30 e **zero**; 3399 com 11 e zero; 3401 com 3 e zero; 3405
com 116 e zero.

- 🚨 **TRÊS estados, não dois.** O agente só fala do problema: manda
  `gravacao automatica desligada no MicroSIP` quando `Settings.autoRecording`
  ≠ 1, e **cala quando está ligada**. Então "REC ligado" é a ausência do aviso
  na **última** passada, e isso só vale para quem já falou. PC que nunca fez
  passada recebe **"REC não informado"** — dizer "ligado" ali seria a tela
  mentindo (`M12`).
- Quem não tem agente **não ganha chip nenhum**: a pergunta nem existe, e ele
  continua na linha "Sem agente".
- A régua mora no backend (`ligacoes_consulta.rec_do_agente`), uma função pura
  que a suíte exercita nos quatro casos; a tela só escolhe rótulo e cor.

**Provado:** 5 testes em `tests/teste_ligacoes_consulta.py` e 2 em
`frontend/src/ligacoes_1510.teste.js`.

### ATD_1.2 — TÉCNICO edita o nome, como LEAD

🔵 *"para tecnicos, adicione ele na regra do tipo 'LEAD' que permite editar o
nome"*.

O caso real são os técnicos importados em 02/10: o nome do WhatsApp divergia do
cadastro em 7 conversas (08/10), e quem atende não tinha como corrigir dali.
A regra virou uma lista (`RELACOES_COM_NOME_EDITAVEL = ['lead', 'tecnico']`),
nos dois lugares da ficha — com empresa e sem empresa, que é o caso do técnico
por desenho.

⚠️ **A trava de identidade não mudou:** isto edita o `contato.nome`, nunca o
telefone nem o vínculo. O backend já não filtrava por tipo — a regra era só da
tela, e continua sendo.

### CFG_7.1 — logado dentro da jornada não cai em offline

🔵 *"o status dos atendentes devem permanecer online ou ausente quando logados
dentro da jornada"*. Veio de ver o Thiago offline estando logado.

🚨 **O sistema não sabia quem estava logado.** O único relógio era
`ultima_acao_em`, e "ação" é **escrever** (mensagem, nota, chat interno, anexo,
editar, apagar, reagir). Quem passava a manhã lendo conversa não tocava o
relógio: ia a `ausente` em 30 min e a `offline` em 60, logado e olhando a tela.

O sinal que faltava já existia e ninguém usava: **a Caixa pede a lista a cada
8 s** enquanto a aba vive. Essa rota passou a carimbar `atendente.painel_visto_em`
(migração 067), no máximo uma escrita por minuto por pessoa.

- **Dentro da jornada + painel carimbado nos últimos 5 min:** a régua **não**
  põe em offline. O máximo é `ausente`.
- **`ausente` continua valendo**, e isto é de propósito: 30 min sem escrever é
  real, e dizer "disponível" para quem largou a aba aberta seria outra tela
  mentindo. Só `offline` barra distribuição; `ausente` não.
- **Painel fechado volta ao de antes:** 5 min depois o carimbo envelhece e o
  offline por tempo volta a valer.
- **Fora da jornada, nada muda.** E quem **não tem jornada cadastrada** não
  entra na proteção: jornada vazia é "ninguém disse quando", e supor 24 h
  deixaria a pessoa fora do offline para sempre.
- ⚠️ **O carimbo não é ação:** não devolve ninguém a "disponível" e não zera
  `ultima_acao_em`. Se contasse, abrir a Caixa zeraria o relógio de todo mundo
  e a régua nunca marcaria ninguém — há teste só para isso.
- ⚠️ **Escolha manual continua intocada.** Quem escolhe "Fora do expediente"
  na Minha conta fica assim, dentro ou fora da jornada — e era isso que o
  Thiago tinha (`estado_automatico = false`). A régua nova não o conserta;
  **decisão dele** se o sistema deve recusar essa escolha dentro do turno.
- **Os textos da Geral foram corrigidos junto**, porque passaram a mentir: a
  frase "ficar com a tela aberta sem agir não conta" virou "não conta para
  voltar a Disponível", e o cartão ganhou o aviso do novo teto.

**Provado:** 9 testes em `tests/teste_presenca.py` (50 no arquivo).


## 19/10, segunda volta — a jornada manda no status (CFG_7.1, CFG_10.1, ATD_1.1)

🔵 A regra dele, fechando o que de manhã eu tinha lido pela metade: *"dentro da
jornada cadastrada, impossível ficar fora do expediente e se for colocado offline,
volta automaticamente ao enviar mensagem para online e segue regras de tempo para
ausencia"*. E, revendo as seis propostas: *"pode remover esse status então"* (o Não
perturbe), *"se for ausente já cria caixa de aviso de ausência"*, e o prazo da fila
**ajustável na Geral**.

### O que ficou de pé, por dentro

`presenca.aplicar_regra` passa a régua em **três tempos, e a ordem é o desenho**:

1. **offline** — só para quem está **fora** da jornada (ou sem jornada cadastrada);
2. **curativo** — tira do offline quem está **dentro** da jornada, sem afastamento;
3. **ausente** — por último, de propósito: quem o curativo acabou de tirar do
   offline e está parado há mais de meia hora sai **na mesma passada** como "em
   pausa". 🚨 Medido ao vivo com o curativo no fim: **três pessoas ficaram um minuto
   inteiro aparecendo como "Disponível" sem ter aberto o painel**.

E mais três pontas, porque "impossível" só é invariante se alguém **cura**, e não
apenas se a régua deixa de causar:

- `definir_estado_manual` **recusa** `offline` dentro da jornada, com a frase que diz
  o caminho ("use Em pausa… no fim do turno o sistema põe você fora sozinho").
  🚨 Quem barra é o backend; a Minha conta desabilita o botão e **escreve o motivo em
  texto** (`title` não é rótulo, `M10`).
- `registrar_acao` passa a desfazer o `offline` **mesmo escolhido à mão**, dentro da
  jornada. 🚨 Só `offline`: "em pausa" escolhido fica, senão o único estado de uso
  que sobrou deixaria de existir para quem escreve uma mensagem.
- ⚠️ **Dois filtros de afastamento que faltavam.** Sem eles, qualquer nota ou reação
  de quem está de férias a poria "Disponível" com o afastamento de pé; e a borda de
  início do turno — defeito **anterior a hoje**, que estava latente porque a régua
  corrigia em 60 min — acordaria o afastado todo dia às 08:00.

### A trava de FILA, que é outra pergunta

🚨 Sem ela, `B1a` **mataria a reserva da distribuição**: `_destino` só caía da Ludmila
para a Erika quando `pode_receber` falhava, isto é, **só por offline** — e offline
dentro da jornada deixou de existir. A fila ficaria na Ludmila das 08h às 18h e o
"4a" (parada sem destino) nunca mais dispararia.

Então: **painel fechado há mais de 15 min (ajustável) sai da distribuição
automática**, e continua aceitando transferência à mão.

- Mora em `distribuicao._pode_receber_da_fila`, usada pelo `_destino` **e** pelo
  `situacao()` — a mesma função nos dois, senão a tela diria "vai para a Ludmila"
  enquanto a fila ia para a Erika.
- 🚨 **Não** mora em `presenca.pode_receber`: aquela régua serve também o substituto
  de afastamento, e barrar ali significaria não conseguir afastar alguém porque o
  substituto não estava com a aba aberta.
- `situacao()` devolve `parada_motivo`, para o aviso não chamar "painel fechado" de
  "offline" (`M12`).
- 🚨 **O carimbo do painel ganhou um segundo ponto.** Antes só a lista da Caixa
  escrevia `painel_visto_em` — quem passasse 20 min no Chat interno sairia da fila
  **trabalhando**. Agora o pedido de notificações também carimba, e ele roda em toda
  tela (`Notificador.vue` no `App.vue`), sem código novo no navegador.

### "Não perturbe" saiu (migração 068)

Medido antes de propor: ele **não perturbava nada**. Quem barra receber conversa é
`presenca.pode_receber`, e lá só `offline` e afastamento barram — a pessoa marcava,
continuava recebendo distribuição e transferência, e o botão não dizia isso. Zero
linhas no banco usavam o valor.

⚠️ E a remoção expôs um campo morto: **`estados_possiveis`**, que o backend manda em
`GET /api/eu/perfil`, **não era usado por tela nenhuma** — os botões saíam de uma
lista escrita à mão na Minha conta. Tirar o valor do backend não tirava o botão. Agora
a lista local diz o **rótulo** e o backend diz **quais**, que é a divisão certa.

### A Geral passou a dizer os três números e a última passada

Os três que governam o status ficam no mesmo cartão: ausente, offline (fora do turno)
e **sai-da-fila**. E uma linha nova: *"a régua passa a cada 1 min; a última vez que
mexeu em alguém foi …"*. 🚨 **Não existe carimbo de "passada"** e ler
`atendente.atualizado_em` seria mentira — nome, foto, times e afastamento carimbam a
mesma coluna. Grava-se o que é verdade (a última vez que a régua **mudou** alguém,
com as contagens), e o texto diz, em palavras, que silêncio significa *não mexeu em
ninguém*, não *não rodou*.

**Provado:** `tests/teste_presenca.py` e `tests/teste_distribuicao.py` (a trava de
fila, o curativo, a recusa dentro do turno, o afastado que não é ressuscitado, e o
"em pausa" que não é desfeito). Suítes: **1478 Python, 292 JS**.

🔴 **Não entrou, e segue na fila:** o aviso de "em pausa" ao transferir e ao
convidar; o rótulo único nas telas de Atendentes e na lista "Começar conversa" do
chat; o "painel aberto agora" em Atendentes; e o "online há X min" no chat interno.

---

## 21/10 — Agendamentos: o menu em grupos, o orçamento e o compromisso

🔵 Pedido dele de 19/10, em quatro partes: **Ligações para dentro de
Atendimento** · o menu **abrindo em grupos e subgrupos** · o grupo
**Painéis › Operacional** · e a tela **Agendamentos**, servida por um botão
**Agendar** na conversa, com três abas. Plano fechado em
`.claude\plans\1-n-o-dentro-da-merry-raven.md`, com 14 decisões dele.

### O menu (todas as telas)

Grupo e subgrupo passaram a ser **dado da tela** (`telas.py`), com fallback
pelo prefixo para nada sair do lugar. O nome do grupo virou botão: abre e
fecha, vários abertos ao mesmo tempo, lembrado por pessoa em `localStorage`
(`movizap_menu_grupos`, guardando **o que está fechado**). Grupo sem nenhuma
tela visível não é desenhado — é o que deixa **Painéis › Operacional** existir
declarado e nascer vazio. Detalhe em `docs/03_Registro_Telas.md`.

### `ATD_7.1` — Agendamentos

🔵 Decisão 14 dele: **é tela**, em Atendimento, **aberta a todo atendente**.
Mostra o carrossel da semana (ontem, hoje e os 5 próximos), o grid do dia com
hora, cliente, técnico, placas, OS, endereço, responsável, orçamento e estado,
e as ações de cada linha: reagendar, cancelar com motivo, reenviar confirmação
e abrir a conversa de origem.

🚨 **A tela diz a cobertura:** só aparece aqui o que foi agendado pelo
MoviZap. Mesma régua da faixa da aba Ligações — ausência não pode parecer
"não tem".

### `ATD_1.2` — o botão Agendar, atrás do `+`

🔵 Decisão 4 dele: o Agendar fica **junto de anexo, áudio e mensagem rápida**.
Leva ícone **e** palavra, pela régua de rótulo escrita na própria tela ("ganha
palavra o que age sobre a conversa"). A aba que abre depende do contato:
técnico vê **Orçamento** e **Agendar**; cliente vê **Confirmar**. Em conversa
sem contato o botão **explica por que não dá**, em vez de sumir.

O orçamento é documento numerado, com PDF anexado à conversa. 🚨 **O número só
se gasta quando o PDF existe** — reservar antes deixaria buraco na sequência
toda vez que alguém fechasse o modal. 🔵 Decisão 13: deslocamento é **por km**,
e o PDF imprime "77,7 km" (o documento de hoje imprime "77.7 un", e é isso que
faz a coluna parecer trocada). 🔵 Decisão 12: o catálogo tem **dois itens**,
com os nomes tirados do Harmonit uma vez, em 21/10: `KM DESLOCAMENTO` (6971) e
`PAGAMENTO DE TECNICO` (653939) — os mesmos ids que o Painel Financeiro do
FPSL já usa. Emitir orçamento **não depende do Harmonit estar no ar**.

### `CFG_13.1` — a numeração do orçamento (só owner)

O próximo número a ser emitido. ⚠️ A aba diz, em texto, que mudá-lo pode
**repetir documento já emitido pelo sistema atual**, que segue existindo fora
desta VPS.

### A ponte com o FPSL

As OS vivem no FPSL (SQLite, `os_historico`); o MoviZap é Postgres. A ponte é
de **leitura**, autenticada por segredo compartilhado, e cruza pelo
`harmonit_id`. ⚠️ **Lista vazia e FPSL fora do ar são coisas diferentes**: a
falha sobe como erro legível, nunca como "este cliente não tem OS".

## 21/10, terceira volta — as quatro pontas do plano de Agendamentos

### Ponta 1 — o cabeçalho diz o TIPO DA OS (`ATD_1.2`, modal Agendar)

🚨 **A ÚNICA DAS QUATRO QUE SAI PARA O CLIENTE.** O cabeçalho das duas
confirmações era `(SERVIÇO) | placas | cliente`, com a palavra literal; agora é
o **nome do tipo da OS**, em maiúsculas. Sem nome, o segmento **sai fora**:
`FZU5D16 | VELASCO`. Os números e o porquê estão no `docs/02`, na migração 072.

A lista de OS do passo 2 passou a mostrar o tipo ao lado da situação — o
operador vê, **antes de marcar**, o que o cliente vai ler — e diz
"tipo não nomeado no Harmonit" quando é o caso, em vez de calar.

🚨 **A MONTAGEM DAS DUAS MENSAGENS SAIU DO MODAL** para
`frontend/src/util/mensagem_agendamento.js`, porque a `ATD_7.1` também as monta
agora (ponta 2): a mesma mensagem escrita em dois lugares viraria duas
mensagens diferentes no primeiro ajuste de campo.

### Ponta 2 — "Reenviar confirmação" (`ATD_7.1`)

A quarta ação da linha; entregaram-se três em 21/10 (Reagendar, Cancelar, Abrir
conversa).

🚨 **NÃO ENVIA NADA**, e diz isso na tela — 🔵 decisão 6 dele ao pé da letra:
as duas confirmações saem pré-escritas e **quem envia é o atendente**. Ela
mostra os dois textos para copiar e oferece **abrir a conversa com o texto já
no compositor**, pelo rascunho por conversa do Bloco 7 (15/10).

🚨 **MONTA COM A MESMA REGRA DE AGRUPAMENTO** (mesma data e hora ⇒ uma
mensagem só, placas e OS somadas), e por isso junta os compromissos **irmãos**
daquele cliente naquela hora, menos os cancelados: reenviar só a linha clicada
mandaria ao cliente um texto diferente do que ele recebeu.

⚠️ **Compromisso ainda `aguardando` não tem responsável:** o campo sai vazio e
a tela **diz por quê** — quem o preenche é a aba Confirmar, na conversa do
cliente. ⚠️ E não sobrescreve rascunho do colega sem perguntar: perder meia
frase digitada é o defeito que o Bloco 7 nasceu para corrigir.

### Ponta 3 — o mês navegável ao lado do carrossel (`ATD_7.1`)

O carrossel entregava semana anterior / hoje / próxima. O mês é **atalho de
navegação, não uma segunda lista**: escolher um dia move a âncora do carrossel
e recarrega os sete dias. 🚨 **O selo de "tem serviço" não aparece no mês**, de
propósito: o que está carregado é a semana da âncora, então o mês saberia de uns
dias e não de outros — e um mês com pontos em três dias afirmaria que nos
outros não há nada. A tela diz onde as marcas estão.

### Ponta 4 — `CFG_14.1`, Vínculo dos técnicos

🟡 Sugestão minha, não pedido dele. A rota de pendências do vínculo existia
**sem tela**. A aba é **só owner** e mostra os **três buracos separados** —
juntá-los num número só esconderia o que fazer com cada um: técnico daqui sem
cadastro lá, cadastro lá sem contato aqui, e quem casa pelo telefone e ainda
não é do tipo técnico.

🚨 **SÓ LEITURA: ela mostra o trabalho, não o faz.** 🔵 *"nenhuma regra
resolve, é trabalho de cadastro"*. ⚠️ E **lista vazia é diferente de ponte fora
do ar**: se o FPSL não responder, a tela diz que não deu para consultar, em vez
de deixar o cadastro parecer em dia.

## 21/10, quarta volta — as cinco frentes depois do teste dele no navegador

🚨 **O QUE ABRIU ESTA VOLTA FOI USO, NÃO LEITURA.** Ele exercitou o fluxo às
15:11: orçamento nº 2, agendamento 211 criado e confirmado, tipo da OS gravado.
Sete apontamentos saíram dali, e nenhum deles qualquer teste tinha visto — a
família do `M9`.

### F1 — a barreira do técnico saiu (`ATD_1.2` → ponte → Harmonit)

🔵 *"a barreira de agendamento do tecnico não deve existir, no harmonit ja foi
liberada tbm"*. 🚨 **A barreira era NOSSA**: o `os_ponte._escolher_vinculo`
recusava antes de chamar, e foi o que derrubou o teste dele (*"Iago Santos do Ó
Souza ja tem compromisso nesta OS"*).

🚨 **E o Harmonit ainda recusa** — medido ao vivo: com a nossa barreira fora,
`AgendarTecnico` responde `Erro ao cadastrar Evento: TecnicoJaAgendado`. A
recusa dele é **do vínculo**, não do técnico, e a medição mostrou o caminho: nas
547 OS da base, o mesmo técnico tem vários compromissos, inclusive **dois na
mesma OS** (`usuarioId 14316` aparece duas vezes na OS 16921). Cada linha
`ordemServicoxTecnico` guarda **um** `agendamentoId`.

Então a ponte passou a fazer o que o próprio Harmonit faz: quando o vínculo
escolhido já tem compromisso, **cria outro vínculo** para o mesmo técnico
(`SalvarTecnicoOrdemServico`) e agenda nele. Provado na OS 16991: vínculo 1143048
→ compromisso 945220, com o 930447 dele intacto ao lado.

⚠️ **O QUE SOBROU DA GUARDA, e tinha de sobrar:** ambiguidade. Vários técnicos
na OS e nenhuma pista de qual continua sendo recusa — e a conta passou a ser
sobre **todos** os técnicos, não só os livres, senão a OS de três técnicos com
dois agendados escolheria o terceiro sozinha e em silêncio.

🚨 **A PROVA MUDOU JUNTO COM A BARREIRA.** Antes, "a OS tem `agendamentoId`" só
podia ser verdade depois da escrita. Agora é verdade **antes**, e relatar
sucesso por ela seria dizer "agendei" sobre o compromisso de outra pessoa.
Guarda-se o id anterior, e só vale se ele **mudou**.

### F2 — o tipo da OS em selo (`ATD_1.2`, passo 2)

🔵 *"o tipo da OS pode ter mais destaque"*. Era linha miúda cinza junto da
situação; virou **selo com cor por tipo**, ao lado do número da OS — o mesmo
peso, porque é o que o cliente lê no cabeçalho da mensagem. ⚠️ Mapa de cores
**fechado** nos 5 nomes que o Harmonit devolve: tipo fora dele cai no selo
neutro, que **diz** que não tem nome em vez de desaparecer.

### F3 — o calendário sempre aberto, e a trava do modal (`ATD_1.2`, passo 1)

🔵 *"o botão do calendário pode ficar um pouco mais perto ou ja aparecer em
aberto mesmo, ficar sempre aberto"*. 🚨 **Não foi o `showPicker()` do
navegador**: ele depende de cada navegador e fecha sozinho ao clicar fora —
"sempre aberto" não se sustentaria. O calendário é desenhado na tela, com os
horários ao lado, **de 30 em 30 minutos das 7h às 19h** (escolha minha,
declarada). ⚠️ O campo digitado **fica**, e é por ele que entra horário fora do
expediente — e é ele que o teclado e o teste usam. ⚠️ Dia passado não é
proibido: a tela avisa, não barra.

🔵 *"coloque trava nesse modal, se clicar fora dele no movizap ele aparece aviso
de 'cancelar' ou 'continuar'"*. Clicar no fundo **e o X** passam a perguntar.
🚨 O motivo é trabalho perdido: o modal guarda orçamento em digitação, OS
marcadas, data e endereço, e um clique no fundo apagava tudo sem avisar.
⚠️ O aviso diz que fechar perde o que não foi gravado — botão que promete o que
não cumpre é o defeito do "Não perturbe".

### F4 — o endereço em campos separados, com CEP (`ATD_1.2`, passo 3)

Os sete campos do Harmonit, **pré-preenchidos com o endereço da própria OS**
(nova rota `GET /api/agendamento/os/{numero}/endereco`, ao vivo). Endereço
vindo da fonte é melhor que endereço digitado — e das 30 OS amostradas, 23 têm
rua.

🔵 *"não poderíamos ter a consulta do CEP dentro do modal nesse momento? daí
preenche os campos e ela ainda edita se precisar?"* — sim: `GET /api/cep/{cep}`.
🚨 **O Harmonit não tem rota de CEP** (conferido nas 17 rotas de OS e nas de
dados de suporte), então a fonte é o **ViaCEP**, consultado **pelo nosso
backend** e não pelo navegador (escolha declarada: o CEP não sai do computador
do atendente, dá para guardar em memória e não há CORS no caminho).

🚨 **TRÊS RESPOSTAS DIFERENTES, e a tela mostra as três:** achou; o serviço
disse que **não existe**; e **não deu para consultar**. ⚠️ A última **não** é
CEP errado, e confundi-las faria o operador apagar um CEP certo. O ViaCEP
responde **200 com `{"erro": true}`** para CEP inexistente — quem olhasse só o
código HTTP preencheria a tela com campos vazios.

⚠️ O CEP preenche rua, bairro, cidade e UF, e **nunca o número** — ele não
sabe. ⚠️ Tudo continua editável (*"ela ainda edita se precisar"*). ⚠️ Sem rua,
o endereço **não** vai para a OS, e a tela diz isso: mandar CEP sozinho
sobrescreveria o endereço da OS por um que não leva ninguém a lugar nenhum.

A tela mostra, antes de gravar, **a linha que o cliente vai ler**.

**Validado com o que ele mandou:** CEP `19013180`, número `26`. O ViaCEP e a OS
16991 concordam campo a campo, e a escrita mudou `numero` de `S/N` para `26` sem
tocar em mais nada.

### F5 — "Enviar ao cliente" e "Abrir na conversa do técnico" (`ATD_1.2`, aba Confirmar)

🔵 *"os botões de cada texto podem ser: 'Enviar ao cliente' e do outro 'Abrir na
conversa do tecnico', então envia o primeiro e o modal persiste, como orçamento
faz, dai operador decide clicar no outro ou não, não sendo obrigatório"*.

As duas mensagens passam a ser **editáveis no próprio modal** (*"ao invés de
editar na caixa de mensagem, pode editar ali no modal mesmo"*), e o texto
editado é o que vai enviado.

🚨 **O MODAL PERSISTE DEPOIS DE ENVIAR**, como o orçamento: fechar sozinho
levaria embora o texto do técnico, que é o segundo passo — e **opcional**, por
decisão dele.

⚠️ **A DECISÃO 6 DELE CONTINUA VALENDO** (*"quem envia é o atendente"*): o
botão é um clique dele; o que desapareceu foi o desvio pelo compositor.

🚨 **O segundo botão ABRE, não envia**, e isto é limite da rota, não escolha de
desenho: `/responder` exige **estar na conversa**, e a do técnico é outra.
Prometer envio ali seria botão que não cumpre. O texto vai no compositor pelo
rascunho por conversa (Bloco 7), e **não sobrescreve texto não enviado sem
perguntar**.

## 21/10, quinta volta — o `@` na nota interna chama gente NOSSA

Pergunta dele: *"E o @ nas notas internas tbm funcionaria, certo?"* — e a
resposta medida foi **não**, em três lugares: a lista do `@` não abria fora de
grupo, a tela **apagava** as menções ao salvar nota (`const vivos = interna ?
[]`) e o `anotar()` não tinha onde recebê-las. Era recusa deliberada, da época
em que menção só existia como `mentioned` do WhatsApp — que de fato o WhatsApp
ignora em conversa direta.

Depois: *"foco nos nomes internos no caso dos chats, que ja temos por convite
de usuarios"* e *"tem um caminho mais pratico para os @ em chats?"*. Tem, e é
o que entrou.

### 🚨 Não há tabela nova — a máquina do chat interno é a mesma

O aviso de quem foi chamado **sai pelo chat interno**: a nota é gravada e, para
cada chamado, `chat.abrir_direta` acha ou cria a sala direta e `chat.escrever`
grava a mensagem com `mencionados`. Isso reaproveita, sem código novo,
`chat_mencao`, a recusa de quem não é da sala, o **contador separado** de
menção não lida e o selo no menu e na barra do celular.

| Antes seria | Ficou |
|---|---|
| migração `nota_mencao` | nenhuma migração |
| contador novo na `/api/eu/notificacoes` | o contador do chat, que já existe |
| selo novo na Caixa | o selo do chat |
| destaque do nome dentro da nota | o `@Nome` fica como texto na nota |

⚠️ **O preço, dito aqui porque é real:** a nota **não guarda** quem foi
chamado — o registro é a mensagem do chat. Apagada ela, o aviso se perde (a
nota, não). Se algum dia o registro na própria nota for necessário, a tabela
entra em cima disto sem desfazer nada.

### 🚨 A mesma tecla, dois universos

| Onde | O `@` chama | Como o aviso chega |
|---|---|---|
| **Grupo** do WhatsApp | participante do grupo, por **JID**, lista do Evolution ao vivo | o próprio WhatsApp notifica (`mentioned`) |
| **Conversa direta** | **atendente** nosso, por **id** — dono + convidados ativos | mensagem no **chat interno**, com o link da conversa |

Nunca os dois juntos: cliente não se chama em nota, e colega não se chama em
grupo do WhatsApp. Quem resolve é `ehGrupo`, e as duas rotas são irmãs e
separadas de propósito — `/quem-chamar` (grupo, JID) e
`/quem-chamar-interno` (atendente, id).

🚨 **Quem pode ser chamado é quem pode AGIR**, pela mesma régua de
`esta_na_conversa`: dono e convidado ativo, e só atendente **ativo**. Oferecer
na tela quem a rota recusaria seria o defeito; chamar quem não está é **recusa
que diz o nome**, nunca aceitar e ignorar.

### O destino vem do botão, e por isso a tela pergunta

O compositor não sabe, enquanto se digita, se aquilo vai ser nota ou mensagem:
**o destino vem do botão clicado** (decisão dele, de quando o `modoNota` caiu).
Então em conversa direta o `@` é sempre interno, e se o texto for enviado **ao
cliente** a tela avisa antes: o `@Fulano` segue como **texto comum** e ninguém
é chamado. Avisar é o que separa isto de prometer o que não acontece.

### O que a tela diz depois é o que o backend respondeu

A rota devolve `chamados` e `avisos_falhos`. Aviso que saiu: *"Avisei Thiago
pelo chat interno"*. Aviso que falhou: *"A nota ficou gravada, mas não consegui
avisar Thiago pelo chat interno"* — porque **falha no aviso não desfaz a
nota**, e perder o texto escrito para punir uma falha de aviso seria pior.

⚠️ **O recado vem DEPOIS do recarregar da conversa**: `abrir()` limpa o recado,
e um recado posto antes dele morria sem aparecer. Achado pelo teste, não pela
leitura.

### O aviso leva um clique, não um caminho para copiar

`partesDoTexto` (em `util/mencao.js`, a função que a tela e o teste
compartilham) passou a quebrar também o caminho `/atendimento/<id>`, que o
balão do chat rende como link. 🚨 **Só caminho nosso** — acender URL qualquer
seria outra decisão, com outro risco: texto de cliente passa por ali.

### Base da medição, e o que falta

Medido na conversa **80355**, a do número **+5511932726146** (*"a conversa de
base é a do numero +5511932726146"*): contato **Murilo Augusto | YUV**, dona
**Claudia**, 29 mensagens e **11 notas**, com **Erika, Iago, Rodrigo e Thiago**
como convidados ativos. Cinco pessoas nossas dentro de uma conversa direta.

No ar: **508 notas** (492 nos últimos 30 dias) em 249 conversas; **23 convites
ativos** em 17 conversas. Fora dessas 17, a lista do `@` traz só o dono.

### ✅ Decisão dele, 21/10: *"convite é convite, mencioanr é mencionar"*

Eu propus que **mencionar convidasse junto** quem está fora da conversa, e ele
**recusou**. 🚨 **NÃO REABRIR.** São duas ações distintas, e cada uma é uma
decisão de quem atende: a menção continua **recusando com o nome** de quem está
fora e dizendo *"convide primeiro, senão a pessoa recebe o aviso e não consegue
agir"*.

⚠️ A consequência é conhecida e aceita: nas 232 conversas com nota e sem
convidado, a lista do `@` traz só o dono. Quem quiser chamar alguém convida
antes — um clique que a tela já tem.

🔴 **Falta dele:** exercitar na 80355 (chamar alguém numa nota e ver o selo
chegar do outro lado). **Grupos ficam para depois** (*"proponha o ajuste para conversas primeiro e somente depois o de
grupos"*): a ficha de grupo com participantes e as quatro ações, os
participantes oferecidos com o número como rótulo quando não houver nome, o
"diga por que a lista está vazia" quando o Evolution recusa, e o registro da
menção enviada.

---

## 22/10 — a aba Atendimento: ordem, nome, porta e os três selos

🔵 **Pedido dele, numa frase:** *"Na Aba 'atendimento' do movizap, deixar na
orde 'Caixa de entrada' (mudar nome para Whatsapp); abaixo colocar o 'Chat
Interno' e em seguida 'E-mail's' - Itens Fila, Histórico não só aparecem para
Admin e Owner; tbm veja que a quantidade de notificações que aparece no 'Chat
interno' deve aparecer tbm na aba 'Whatsapp' (antiga 'Caixa de entrada' a esse
ponto), conforme notificações da aba 'Minhas' e o mesmo para 'e-mail's' (não
lidos) e na Aba "Atendimento', quando fechada informar a soma dos 3."*

Confirmação dele antes de executar: *"siga com os ajustes do painel, isso mesmo
somente visual para e-mail, pessoal deu feedback que é melhor nessa ordem"*.

### O que entrou

| ponta | onde | como |
|---|---|---|
| **"Caixa de entrada" virou "WhatsApp"** | `telas.py` (`ATD_1.1`) + 9 lugares que o operador lê | o menu é desenhado a partir de `/api/telas`, então o título sai do registro |
| **Ordem: WhatsApp › Chat interno › E-mail** | `telas.py`, movendo os dicts | a ordem do menu **é** a ordem do registro — nenhum mecanismo novo |
| **E-mail dentro do grupo Atendimento** | `EML_1.1` ganhou `grupo: "Atendimento"` | **só visual**, decisão dele |
| **Fila e Histórico só para Admin e Owner** | `ATD_1.3` e `ATD_5.1`: `atendimento` → `equipe` | permissão que já existia; `PERFIS` dá `equipe` a owner + admin, e a mais ninguém |
| **Selo de não lidas no WhatsApp** | `MenuLateral.vue`, lendo `notificacoes.abas.minhas` | o mesmo número da aba "Minhas" |
| **Selo de não lidos no E-mail** | `_email_nao_lidos` em `/api/eu/notificacoes` | mesmo filtro da aba "Entrada" |
| **Soma dos três no grupo fechado** | `somaDoGrupo` no cabeçalho | com as três parcelas nomeadas no `title` |

Resultado medido, por perfil:

| perfil | o que vê em Atendimento |
|---|---|
| `owner` | WhatsApp · Chat interno · E-mail · Fila · Histórico · Informativos · Ligações · Agendamentos |
| `admin` | WhatsApp · Chat interno · E-mail · Fila · Histórico · Ligações · Agendamentos |
| `atendimento` | WhatsApp · Chat interno · E-mail · Ligações · Agendamentos |

### 🚨 `"jamais misturemos whatsapp com gmail"` — e por que isto não viola

A decisão dele de 10/08 aposentou o código `ATD_4.1` e criou o módulo `EML`.
Ela continua inteira: o E-mail tem código, rota, caixa, marcadores, fila e
permissão próprios, e nada disso foi tocado. O que mudou é **um campo de
apresentação** (`grupo`), que o cabeçalho do `telas.py` chama de apresentação,
não permissão, desde 21/10. Ele confirmou isso em voz alta — *"isso mesmo
somente visual para e-mail"* — antes da execução.

O grupo `"E-mail"` continua declarado em `GRUPOS` e ficou **vazio**. O
`MenuLateral` não desenha grupo sem tela visível, então ele sai da tela
sozinho, como "Painéis › Operacional" desde 19/10. Três testes novos guardam
isso: o grupo declarado, o fallback do prefixo ainda apontando para "E-mail"
(para o caso de backend um passo atrás da tela), e o grupo ficar vazio.

### 🚨 O selo não abre um terceiro ritmo de polling

O `MenuLateral` já tinha chamada própria a cada 15 s (`/api/chat/nao-lidas` e
`/api/chat/mencoes`). Os dois selos novos **não** criaram uma terceira: o
`Notificador.vue` está montado no `App.vue`, roda em **toda tela** a cada 8 s,
e o contador de e-mail entrou **na resposta que ele já busca**. Rota nova
significaria um relógio a mais no navegador para o mesmo selo.

⚠️ **O do Chat interno continua com chamada própria**, de propósito:
`/api/chat/mencoes` exige a `ATD_6.1` e traz a conta de **menção** separada —
a que muda a **cor** do selo. Unificar os três numa resposta é limpeza de
outro dia, e exigiria mexer em permissão. A soma nunca discorda das parcelas
(as três saem das mesmas três variáveis); só a parcela do chat pode estar
alguns segundos mais velha.

### 🚨 O filtro do selo de e-mail é o da aba "Entrada", e isso não é detalhe

`_email_nao_lidos` conta `NOT lida AND NOT arquivada AND na_lixeira_desde IS
NULL`, nas caixas que **esta pessoa** conectou e que estão `ativa` — o mesmo
`WHERE` que `/api/email/mensagens?caixa=entrada` usa desde 17/09.

Selo que contasse arquivada ou lixeira mandaria a pessoa abrir a tela para
procurar uma mensagem que **a tela não mostra**. É a `M12` chegando pelo
número em vez do texto. É a mesma regra que o `abas.minhas` segue desde 24/09
("a bolinha não pode discordar da aba"), e foi por ela que este filtro foi
escolhido em vez de um `count` simples.

⚠️ **Quem não conectou caixa recebe `0`, não erro.** A rota serve todo mundo,
inclusive quem não tem a `EML_1.1`, e um erro ali apagaria também o selo do
WhatsApp e o do Chat interno, que vêm na mesma resposta. Medido: 61 não lidos
na única caixa conectada do sistema (atendente 121), `0` para quem não tem
caixa.

🔴 **Hoje só existe UMA caixa de e-mail conectada em todo o MoviZap.** O selo
de e-mail, na prática, só aparece para o owner até alguém mais conectar a sua.

### 🚨 Dois defeitos meus, no mesmo dia, achados antes de ele ver

**1. A varredura do rótulo era sensível a caixa.** O `grep` da Fase 0 procurou
`"Caixa de entrada"` com C maiúsculo e achou 9 lugares. Três textos que o
operador **lê** escrevem `"caixa de entrada"` em minúsculo, no meio da frase,
e passaram batido:

- `Fila.vue`, o `<AjudaDaTela>`: *"A caixa de entrada mostra o que é seu"*
- `CaixaDeEntrada.vue`, o modal de reabrir: *"volta para a caixa de entrada"*
- `Fila.vue`, o cabeçalho do arquivo

O `M13` diz que a varredura lê a tela e não o seletor. **Falta o irmão disso:
ler a tela também não é chutar a forma da palavra.** Varredura de rótulo se faz
sem sensibilidade a caixa, sempre. Quem achou foi um segundo `grep -i` que eu
rodei por outro motivo.

**2. Eu lia um campo que ninguém gravava, e as duas suítes ficaram verdes.** O
`MenuLateral` passou a ler `notificacoes.email_nao_lidos`; a rota passou a
devolver o número; e o `ler()` do `Notificador` **copia campo a campo** — a
linha do meio não existia. Em produção o selo do e-mail ficaria **sempre em
branco** e a soma do grupo fechado sairia sem essa parcela.

🚨 **Nenhuma das duas suítes podia pegar:** os testes do menu setam
`notificacoes.email_nao_lidos` à mão, porque o que eles defendem é o **desenho**
do selo; e nenhum teste ligava a resposta da rota ao estado. É a família do
`M9` — placar verde não vê —, mas **por dentro do estado em vez do layout**. O
que pegou foi ler a cadeia inteira antes do build: **quem devolve → quem grava
→ quem lê**.

É literalmente a lição que o `do_usuario` do `telas.py` carrega escrita no
corpo desde 27/08: *"esta função monta a resposta À MÃO, e é por isso que o
campo novo precisa estar listado aqui"*. Eu li esse comentário nesta mesma
sessão, para outra coisa, e repeti o defeito que ele descreve.

Os 4 testes que entraram em `notificacoes_2509.teste.js` defendem o elo —
**e 3 deles foram provados vermelhos** com a linha removida de propósito, antes
de eu deixá-los no verde. (O quarto, "zero é valor", passa dos dois jeitos: é
documentação, não defesa, e está marcado como tal.)

### O que foi deixado em pé de propósito

- `Email.vue`: `INBOX: 'Caixa de entrada'` é a pasta do **Gmail**, outro
  significado, dentro da tela de e-mail. Trocar ali seria **introduzir** o erro.
  Conferido no bundle publicado: é a única ocorrência que sobrou.
- Os comentários que **narram** história (`avatar.js`, `ChatInterno.vue`,
  `App.vue`, `Clientes.vue`, `sessao.js`, `Inicio.vue`): diário não se
  reescreve.
- **Informativos, Ligações e Agendamentos** ficaram depois dos três, na ordem
  em que já estavam. Ele não os citou; não inventei posição para eles.

### Testes

**1624 Python** (eram 1613) e **396 JS** (eram 392). Os novos:

| arquivo | quantos | o que defende |
|---|---|---|
| `tests/teste_selo_email.py` | 9 | o filtro do contador, a caixa de outra pessoa, caixa inativa, e quem não tem caixa receber 0 |
| `frontend/src/selos_menu_2210.teste.js` | 13 | os três selos, o zero não desenhar, 99+, a soma no grupo fechado, e a cor da menção ficar só no chat |
| `notificacoes_2509.teste.js` | +4 | o elo que faltava (3 provados vermelhos sem a correção) |
| `tests/teste_menu_grupos.py` | +2 | o fallback do `EML` e o grupo "E-mail" declarado e vazio |

Alterados por mudança pedida, não por conserto: `teste_telas.py` (o título, e
o conjunto fechado do admin, que agora nomeia `ATD_1.3`/`ATD_5.1` porque elas
saíram de `permissao == "atendimento"`), `menu_grupos_2110.teste.js` e
`telas_novas.teste.js` (fixtures que imitam o backend).

### Ordem de publicação (`M16`)

Backend primeiro: `telas.py` + `main.py` → restart → conferido ao vivo.
Depois `preferencia.py` (o rótulo dos 5 atalhos, que é backend e eu quase
deixei na fase do frontend) → segundo restart. Só então `npm run build`. Em
nenhum momento a tela pediu o que o servidor ainda não sabia responder.

### 🔴 Falta dele — `M9`, e nada aqui substitui

1. **Abrir o menu** e ver a ordem, o nome "WhatsApp" e os três selos. Nenhum
   teste vê o selo caber nos 18px do item, nem a cor, nem se ele cobre o
   rótulo.
2. **Fechar o grupo "Atendimento"** e conferir a soma — e que o `title` nomeia
   as três parcelas.
3. **Entrar como `atendimento`** e confirmar que Fila e Histórico não aparecem.
4. **Abrir a CFG_6.1 (Atalhos)** e ver se os 5 atalhos agora dizem "WhatsApp".

---

## 22/10, segunda volta — o e-mail: a mensagem que sumiu do Gmail

🔵 **Pedido dele:** *"agora parece que o e-mail não esta validando as não lidas
corretamente conforme integração gmail, talvez esteja considerando lixeira
ainda, o que não pode, evidentemnte"*.

**O palpite acertou o alvo e errou a flag.** A lixeira estava sendo excluída
corretamente; quem entrava era a irmã dela.

### A causa

A varredura (`gmail.sincronizar_exclusoes`, cron de 15 min — dados frescos, não
era defasagem) grava **três** estados, e o filtro das abas conhecia **dois**:

| estado no Gmail | flag | o filtro conhecia? |
|---|---|---|
| ativa | as duas em `NULL` | sim |
| na lixeira / spam | `na_lixeira_desde` | sim |
| **não existe mais** | `sumida_do_gmail_em` | **não** |

Medido na caixa real (conta 2, 826 mensagens):

| | antes | depois |
|---|---|---|
| **selo do menu** | **61** | **5** |
| aba Entrada | 394 msgs, **73 sumidas** | 321 msgs, **0 sumidas** |
| aba Lixeira | 432 | 505 (`+73`) |

As contas fecham: 394 − 73 = 321 e 432 + 73 = 505.

⚠️ **O sincronismo de leitura nunca foi o problema:** `lida` e o rótulo
`UNREAD` do Gmail concordam **perfeitamente** — zero divergências em 826
mensagens, nos dois sentidos. E as 358 não lidas que estão na lixeira sempre
foram excluídas certo.

### 🚨 O defeito era da TELA, e o selo só pôs um número em cima dele

A aba "Entrada" mostrava as 73 desde sempre; a rolagem da lista escondia. Ao
criar o selo (22/10, primeira volta) eu copiei o `WHERE` da aba **de propósito**
— "a bolinha não pode discordar da aba" — e **herdei o defeito junto**.

É da família do `M15`: eu li o `WHERE` e copiei, em vez de ler **o que cada
flag significa**. A coluna `sumida_do_gmail_em` estava no `SELECT` logo ao
lado, com um comentário dizendo que é *"sumiu de vez, isto é só a nossa
cópia"*. Passei por ele e não perguntei por que não estava no `WHERE`.

### 🚨 O segundo buraco, pelo outro lado

A aba Lixeira filtrava só por `na_lixeira_desde`. A mensagem que foi de ativa a
inexistente **entre duas varreduras** (apagada de vez no Gmail, ou purgada
pelos 30 dias) nunca passou pela lixeira — e ficava **presa na Entrada para
sempre**. Eram as 73. Das 266 sumidas, as outras 193 tinham as duas flags e
caíam na Lixeira certo.

🔵 **Decisão dele (opção 1):** a sumida vai para a **Lixeira**, marcada como
*"só a nossa cópia"*. Esconder de todas as abas perderia de vista a única cópia
que existe — o Gmail já não tem a dele, e o conteúdo (texto, HTML, anexos) foi
baixado na importação.

### A correção

| parte | o que mudou |
|---|---|
| **A** | Entrada e Arquivadas passam a exigir `sumida_do_gmail_em IS NULL` |
| **A** | Lixeira passa a `(na_lixeira_desde IS NOT NULL OR sumida_do_gmail_em IS NOT NULL)` — **sem isso as 73 desapareceriam de todas as abas**, que é pior que estarem na errada |
| **B** | `_email_nao_lidos` usa o mesmo filtro |
| **C** | `FILTRO_ENTRADA` / `FILTRO_ARQUIVADAS` / `FILTRO_LIXEIRA` + `filtro_da_caixa()`, num lugar só |

### 🚨 A parte C importa mais que A e B

O filtro existia **copiado à mão em dois lugares**, e foi isso que deixou o
selo errar junto. Agora é **um** fragmento nomeado, lido pela lista e pelo
contador, e dois testes defendem a **causa**:

- `test_o_selo_e_igual_ao_que_a_aba_entrada_mostra` — não afirma nenhum
  filtro; afirma que os **dois caminhos dão o mesmo número**
- `test_a_lista_e_o_contador_leem_a_MESMA_constante` — lê o próprio `main.py` e
  reprova quem voltar a escrever as condições à mão

⚠️ **Limite honesto desses dois:** eles pegam **divergência**, não um filtro
errado-mas-compartilhado. Com o filtro antigo nos dois lugares, o primeiro
passa. Quem pega filtro errado são os casos nomeados por estado
(`test_a_sumida_nao_aparece_na_entrada` e irmãos) — e desses, **6 de 14 foram
provados vermelhos** com o filtro antigo restaurado de propósito.

### 🚨 A tela: quatro botões que mentiam, e fui eu que os tornei alcançáveis

Para uma mensagem que não existe mais no Gmail, **toda** escrita devolve
**404** (`messages/{id}/modify` → `GmailIndisponivel` → 503 na tela): "marcar
não lida", "Arquivar", "Excluir" e "Restaurar".

E o pior: o botão **"Restaurar"** ficava **colado no aviso** que diz
*"Não dá para restaurar lá"*. `M12` na forma mais crua que existe.

Isso era **latente** antes de hoje — a sumida ficava presa na Entrada, onde o
botão era "Excluir". **Mover as sumidas para a Lixeira é o que pôs o
"Restaurar" na frente delas.** Eu criei o alcance, então consertar faz parte da
mudança, não é escopo novo.

O que a tela ganhou:

- **chip "só a nossa cópia"** na lista — antes o aviso só existia com a
  mensagem **aberta**, e na Lixeira convivem agora duas coisas diferentes (a
  que dá para restaurar e a que não existe mais). Sem a marca, distinguir
  custava um clique por mensagem
- um `computed` só, `semEscritaNoGmail`, governando as quatro ações — quatro
  condições separadas divergiriam na primeira correção
- **"Responder" FICA**: compõe mensagem nova, não toca na original. É a única
  ação que ainda faz sentido sobre uma cópia órfã
- o aviso passou a dizer o que saiu e por quê (*"não dá para restaurar,
  arquivar nem excluir lá; só responder"*) — com os botões fora, ele é a
  **única** explicação, e botão que desaparece sem palavra é o rótulo que
  mente, pelo avesso

### Testes

**1638 Python** (eram 1624) e **406 JS** (eram 396).

| arquivo | quantos | provados vermelhos sem a correção |
|---|---|---|
| `tests/teste_filtro_sumida.py` | 14 | **6** |
| `frontend/src/email_sumida_2210.teste.js` | 10 | **5** |

⚠️ **Um defeito na primeira versão do meu próprio teste JS:** a fixture da
sumida vinha com `na_lixeira_desde` preenchido, e nesse caso "Arquivar" e
"Excluir" **já estavam escondidos pela condição antiga** — os testes passavam
sem defender nada. As 73 reais têm `na_lixeira_desde` **nulo**. Corrigida a
fixture para o caso real, os vermelhos subiram de 4 para 5.

### Ordem de publicação (`M16`)

Backend (`main.py`) → restart → conferido ao vivo (selo 5, abas 321/0/505) →
testes → só então `npm run build`.

⚠️ **Houve uma janela**, entre o restart e o build, em que o backend já movia
as sumidas para a Lixeira e o frontend publicado era o antigo: nela, o botão
"Restaurar" estava à vista para as 73. Foi curta e o build a fechou, mas é o
mesmo padrão do `M16` — meio deploy não é "metade pronta". Da próxima vez numa
mudança que **move dados entre telas**, o frontend tem de ir no mesmo passo.

### 🔴 Falta dele (`M9`)

1. **Comparar o selo com o Gmail.** Deve dizer **5**. Se o seu Gmail mostrar
   outro número, a causa é outra e eu volto a medir antes de mexer — esta é a
   confirmação que só ele pode dar.
2. **Abrir a Lixeira**: as 73 novas com o chip *"só a nossa cópia"*, as outras
   sem.
3. **Abrir uma delas**: sem Restaurar, Arquivar e não-lida; com Responder e o
   aviso.
4. **Abrir uma que está só na lixeira**: "Restaurar" tem de estar lá, e
   funcionar.
5. **Conferir a Entrada**: 321 mensagens, nenhuma com o chip.

---

## 22/10, terceira volta — as quatro caixas pelo modelo do Gmail

🔵 **Dois pedidos dele, no mesmo passo:** *"siga com a 2"* (a Entrada e o selo
passam a exigir o rótulo `INBOX`) e *"enviadas devem ter seu proprio grupo,
igual no Gmail"*.

🔵 **E o porquê, que ele deu:** *"precsamos ter ela funcionando, depois dos
formularios, vamos ter caixas fixas logadas compartilhadas, então para
chegarmos la, precisamos que funciona a pessoal"*. A caixa pessoal é o ensaio
da caixa compartilhada — defeito que hoje é chato com uma conta, com várias
viraria outro problema.

### ⚠️ Antes de tudo: um número que eu dei errado

Na volta anterior eu afirmei que *"a aba Entrada está mostrando 219 mensagens
enviadas"*. **Estava errado.** Eu medi chamando a rota **sem** o parâmetro
`marcador`, e a tela manda `marcador=INBOX` — dá para ver no log:
`GET /api/email/mensagens?marcador=INBOX&busca=&caixa=lixeira&conta_id=2`.

| | |
|---|---|
| Entrada **como a tela pede** | 101 msgs, **0** não lidas |
| Entrada como eu medi (sem marcador) | 321 msgs, 1 não lida |

A aba Entrada **nunca** mostrou as enviadas. O defeito real era mais estreito:
**a tela filtrava por `INBOX` e o selo não** — e por isso o selo dizia 1 onde a
tela e o Gmail diziam 0. É o mesmo erro de método do `M15` outra vez: medi uma
coisa parecida com a que importava.

### 🚨 Mas a medição errada achou um defeito verdadeiro: a duplicação

"Entrada" existia em **dois controles** — as abas de caixa
(Entrada/Arquivadas/Lixeira) e a lista de **marcadores** (Caixa de
entrada/Enviados/Com estrela/...) — e a tela mandava **os dois juntos** ao
servidor.

Consequência medida: **11 mensagens enviadas que estão na lixeira ficavam
invisíveis**, porque a aba Lixeira era filtrada pelo rótulo da Entrada. E a
barra "onde estou" escrevia *"Caixa de entrada"* **com a Lixeira aberta** —
`M12` que ninguém viu, porque os dois controles concordavam por acidente
enquanto o marcador começava em `INBOX`.

🔵 O modelo que ele pediu, e que resolve os dois: **caixa é LUGAR, marcador é
ETIQUETA.** `INBOX` e `SENT` saem da lista de marcadores porque viraram lugar;
sobram "Com estrela", "Importantes" e as etiquetas dele.

### As quatro caixas, e a ordem que garante "exatamente uma"

| precedência | condição | caixa |
|---|---|---|
| 1 | `na_lixeira_desde` ou `sumida_do_gmail_em` | **Lixeira** |
| 2 | nossa coluna `arquivada` | **Arquivadas** |
| 3 | tem `INBOX` | **Entrada** |
| 4 | tem `SENT` e **não** tem `INBOX` | **Enviados** |
| 5 | não tem nenhum dos dois | **Arquivadas** (= arquivada no Gmail) |

Medido na caixa real para decidir cada linha:

- **1** mensagem tem `INBOX` **e** `SENT` → a Entrada ganha (linha 4 exige
  `NOT INBOX`). Isso mantém "exatamente uma caixa" verdadeiro; o Gmail
  mostraria nas duas, e essa é a diferença aceita de propósito.
- **1** mensagem não tem nenhum dos dois → é o *"Alerta de segurança"* do
  Google, não lido desde 22/04, **arquivado no Gmail**. Sem a linha 5 ela
  cairia em caixa **nenhuma** — o mesmo defeito das 73 sumidas, que custou a
  volta anterior do mesmo dia. **Foi por ter acabado de errar nisso que eu
  procurei por ela.**
- **0** mensagens têm a coluna `arquivada` — a aba Arquivadas estava vazia, e
  ganhou a primeira ocupante de verdade.

⚠️ **A linha 2 parece redundante e não é:** arquivar pelo painel chama o Gmail
para tirar o `INBOX` **lá**, mas não apaga o marcador **local** (só o `UNREAD`
é apagado, em `marcar_lida`). Sem a nossa coluna com precedência, a mensagem
arquivada pelo painel voltaria para a Entrada.

### O resultado

| caixa | antes | agora |
|---|---|---|
| **Entrada** | 101 (via marcador) | **101** |
| **Enviados** | só via marcador | **219** |
| **Arquivadas** | 0 | **1** |
| **Lixeira** | 505, sem as enviadas | **505**, com as **11** |
| **selo** | **1** | **0** — bate com o Gmail |

**826 mensagens, cada uma em exatamente uma caixa, soma igual ao total.** Não é
inspeção: é consulta que confere as quatro por mensagem.

### 🚨 O limite que fica escrito no código

Os rótulos do Gmail são gravados **uma vez, na importação, e nunca mais
atualizados** — medido: existe **um** `INSERT` (no caminho de importação de
`gmail.ler`) e **um** `DELETE` (do `UNREAD`, em `marcar_lida`). A varredura de
15 min compara **ids**, não rótulos.

Então `INBOX` é a **foto do dia da importação**: arquivar no Gmail *depois*
disso não chega até nós. Hoje isso não aparece, porque a mensagem que motivou
a correção já estava arquivada **antes** de entrar. Ressincronizar rótulos é
frente própria, mais cara (o `docs/02` registra a régua: *"listar é barato,
baixar é caro"*), e está anotada — não prometida.

### Testes

**1651 Python** (eram 1638) e **410 JS** (eram 406).

| arquivo | o que entrou |
|---|---|
| `tests/teste_filtro_sumida.py` | `TestEnviadosEhLugar` (6) + 4 casos de rótulo na parametrização de "exatamente uma caixa" |
| `tests/teste_selo_email.py` | `TestOSeloEhSoDaENTRADA` (3): sem `INBOX` não conta, enviada não conta, com `INBOX` conta |
| `frontend/src/email_sumida_2210.teste.js` | as 4 abas na ordem, as etiquetas **sem** Entrada/Enviados, e o pedido mandando `caixa=lixeira&marcador=` |

🚨 **As fixtures dos testes precisaram ganhar RÓTULO, e isso é parte do
conserto.** Antes, "mensagem na Entrada" era `NOT arquivada AND viva`, e uma
linha sem rótulo nenhum servia de fixture. Com a Entrada exigindo `INBOX`, essa
linha passa a cair em Arquivadas — **e está certo**. A fixture é que era
irreal: mensagem de caixa de entrada sempre tem `INBOX` no Gmail. Afrouxar o
filtro para a fixture passar seria escrever o defeito no código para agradar o
teste.

⚠️ **E um teste JS que precisou de aparato novo:** metade do defeito não estava
no que a tela **desenhava**, e sim no que ela **mandava** (`caixa=lixeira` junto
com `marcador=INBOX`). O duplo de `api.get` passou a **registrar as rotas
pedidas** — sem isso nenhum teste de DOM veria: a lista só vinha vazia, e vazio
parece "não tem mensagem".

### 🔴 Falta dele (`M9`)

1. **O selo deve estar em branco** (0). Confirmar contra o Gmail.
2. **As quatro abas**: Entrada 101 · Enviados 219 · Arquivadas 1 · Lixeira 505.
3. **A lista de etiquetas** não deve mais oferecer "Caixa de entrada" nem
   "Enviados" — só "Com estrela", "Importantes" e as dele.
4. **Abrir a Lixeira e procurar uma enviada**: eram 11 invisíveis.
5. **A barra de cima** deve dizer o lugar onde ele está, não "Caixa de
   entrada" em toda aba.

### O que a suíte achou nesta volta — e só uma coisa era fixture

**1. 🚨 Defeito de produção que esta mudança IA INTRODUZIR.** `restaurar()`
punha o `INBOX` **no Gmail** e limpava `na_lixeira_desde` **aqui**, mas nunca
gravava o marcador local. Com a Entrada passando a exigir `INBOX`, restaurar da
lixeira mandaria a mensagem para **Arquivadas**.

A ironia está escrita no corpo da própria `restaurar`, desde 17/09, sobre o
outro lado: *"o `untrash` SOZINHO NÃO DEVOLVE O `INBOX` (...) sem ele a pessoa
clicaria 'restaurar' e o e-mail sumiria de vez visualmente, mesmo sem ter sido
apagado."* Mesmo defeito, mesma frase, outro lado da casa.

Consertado no **ponto único** (`_mexer_rotulo`, por onde estrela, não-lida,
arquivar, excluir e restaurar passam — o cabeçalho dela já proíbe cópias, pela
lição do `_condicao_busca`). Isso corrigiu de passagem três buracos que ninguém
pediu: `arquivar(True)` deixava o `INBOX` local, `marcar_nao_lida` gravava
`lida = false` sem o marcador `UNREAD`, e `excluir` não gravava `TRASH`.

**2. 🚨 O DUPLO DOS TESTES FICOU IRREAL, por minha causa.** Os dois arquivos de
teste trocavam `gmail._mexer_rotulo` inteiro por um falso, e a docstring deles
diz a intenção: *"Nenhum teste fala com o Gmail."* Enquanto aquela função era
**só rede**, trocá-la inteira cumpria isso. Quando o espelho local entrou nela,
o duplo passou a desligar **regra** junto com a rede — e o teste de restaurar
**reprovou com o código certo**.

A chamada HTTP saiu para `_modificar_no_gmail`, e o duplo desceu para lá. Agora
os testes não tocam a rede **e** exercitam o espelho de verdade: ganharam
cobertura em vez de perder.

> **A regra que fica: duplo se põe na BORDA, nunca no meio da regra.** Duplo
> que cobre regra para de provar a regra — e o sintoma é o pior que existe,
> porque fica verde em produção quebrada ou vermelho em produção boa, sem
> distinguir os dois.

**3. Fixtures irreais em quatro arquivos** (`teste_selo_email`,
`teste_filtro_sumida`, `teste_email_acoes`, `teste_caixa_por_atendente`):
mensagens nascendo **sem rótulo nenhum**. Corrigidas as **fixtures**, não o
filtro — mensagem de caixa de entrada sempre tem `INBOX` no Gmail, e afrouxar o
filtro para a fixture passar seria escrever o defeito no código para agradar o
teste, sendo que o defeito era exatamente contar uma mensagem arquivada.

**4. 🚨 Uma âncora de teste que era PREFIXO de outro nome.**
`teste_gmail_pagina.py` recorta o fonte do `gmail.py` com
`corpo.index("INSERT INTO email_mensagem")` — e isso casa com
`"INSERT INTO email_mensagem_marcador"`. A função nova entrou **antes** no
arquivo, o `index()` passou a recortar a janela errada, e o teste reprovou com a
regra que ele defende (`enviado_em` vem do cabeçalho `Date`) **intacta**.

⚠️ **E nesse eu errei duas vezes:** troquei a âncora suposta por **outra âncora
suposta** (`"INSERT INTO email_mensagem (conta_id"`), chutando a formatação — o
`INSERT` real quebra a linha antes das colunas. Só acertou quando fui **ler** o
arquivo: a âncora exata é o nome da tabela seguido de **quebra de linha**. É o
`M15` dentro da correção do próprio `M15`.

### Ordem de publicação (`M16`)

`main.py` → restart → conferido ao vivo → `gmail.py` (o espelho) → **segundo
restart** → suítes fechadas → `npm run build`. O backend nunca ficou atrás da
tela.

### Placar

**1651 Python** (eram 1638) e **410 JS** (eram 406).

## 22/10 — Formulários próprios: a FRM_1.1 e o link público

🔵 Decisão dele: *"nenhuma possibilidade irá usar o bitrix, esse projeto é
movizap"*. Os 15 formulários de `solicite.movisat.com.br` eram **Bitrix24 CRM
Webforms** e concentravam toda a entrada de demanda da Movisat. Eles passam a
viver aqui; o Bitrix fica no ar só até ele desligar.

**O que entrou nesta primeira volta (Etapa 1):**

- **`forms.movisat.com.br/f/<slug>`** — o formulário aberto, sem login. Nesta
  volta no ar **só o CES** (5 campos); os outros 14 entram como DADO, depois
  que ele validar este no navegador.
- **`FRM_1.1` Solicitações** — a tela que recebe. Lista à esquerda, ficha à
  direita, três estados (`nova`, `em_andamento`, `concluida`), anexo para
  baixar. Grupo **Atendimento**, permissão **`equipe`** (owner e admin, a
  mesma régua da Fila e do Histórico).
- **o selo no menu** — o quarto, ao lado de WhatsApp, Chat interno e E-mail, e
  somado no grupo fechado. Conta as solicitações `nova` **pela mesma coluna
  que a tela filtra**.
- **o interruptor por pessoa**, na `CFG_11.1` — pedido dele: *"controle de
  notificações no 'minha conta' de cada usuário, igual as demais"*. Nasce
  LIGADO, e só aparece para quem tem a FRM_1.1.
- **o interruptor do sistema**, na `CFG_7.1` › Geral — pedir a conta de somar
  em TODO envio. Nasce desligado, e fica **no fim da tela** (dois testes da
  Geral escolhem a caixa pelo índice).

🚨 **A definição do formulário é DADO, não arquivo.** `formulario`,
`formulario_campo` e `formulario_regra` (migração 074) guardam campos,
rótulos, opções com os IDs do Bitrix e as regras condicionais; **uma** tela os
desenha (`CamposDoFormulario.vue`). Formulário novo é linha em tabela.

🚨 **A validação é NOSSA, no servidor.** Medido em 22/10: o Bitrix aceitou
`values=[]` vazio e criou o registro `15620` — toda a validação dos 239 campos
era no navegador, e navegador é do cliente.

🚨 **Campo escondido por regra SOME do registro**, não vira vazio: *"a pessoa
não respondeu"* e *"a pergunta não foi feita"* são coisas diferentes.

🚨 **Alvo de regra `show` nasce escondido, e isso foi medido:** nos 15
formulários **nenhum** campo vem com `visible: false` no loader do Bitrix, e
há **60 ações `show`**. Quem traduz é a carga. Confiar no `visible` faria todo
campo condicional aparecer sempre.

🚨 **O bundle público é separado** (`frontend/dist_publico`, servido em
`/pub/assets` e `/f/{slug}`). Pergunta dele: *"qual a mais segura para os
links que terão acesso externos"*. O bundle do painel publica `sourcemap:
true` — uma rota pública dentro dele entregaria o código-fonte do painel a
qualquer anônimo.

**As defesas do envio, nesta ordem:** isca invisível → tempo mínimo de 3 s
entre abrir e enviar (token assinado, sem sessão) → contagem de envios por IP
→ e **só então** a conta de somar, servida por nós. Decisão dele: *"captcha no
final pode se legal, mas tbm usam pelo cel então não pode virar entrave de
processo"*.

**Os anexos ficam isolados** em `/home/claude/movizap_formularios_anexos`,
fora do projeto e fora do `dist` (*"isolar os anexos sem perder controle na
VPS"*), com lista branca de extensão, 10 MB por arquivo e 25 MB por envio.
⚠️ **O host público nunca serve anexo** — baixar é rota autenticada do painel.

🔴 **O que ainda espera ele:** apagar os 14 registros de teste no Bitrix24
(`resultId` 15620–15646) · dizer para onde cada formulário cai no CRM hoje ·
confirmar o mapa formulário → `problemaId` · o texto dos nossos termos de uso
(o do Bitrix é *boilerplate* em inglês) · revisar os `nosso_nome` dos 239
campos.

### 22/10, ainda na Etapa 1 — os 15 carregados, e a conferência que roda antes de ligar

Os **15 formulários estão carregados** (239 campos), cada um como linha em
tabela. **Só o CES está ligado**; os outros 14 nascem desligados, e ligar é do
owner, na própria tela de Solicitações.

| formulário | campos | de pé no início | regras | arquivo | produto |
|---|---|---|---|---|---|
| CES | 5 | 5 | 0 | 0 | 0 |
| NPS | 9 | 4 | 2 | 0 | 0 |
| Suporte | 13 | 10 | 1 | 1 | 0 |
| Demonstração | 15 | 15 | 0 | 0 | 0 |
| Teste gratuito | 14 | 14 | 0 | 3 | 0 |
| Contato | 8 | 8 | 0 | 0 | 0 |
| Ficha cadastral | 36 | 26 | 2 | 3 | 0 |
| Aditivo | 18 | 14 | 1 | 1 | 1 |
| Substituição de veículos | 17 | 13 | 1 | 1 | 1 |
| Rescisão | 17 | 9 | 2 | 0 | 0 |
| Administrativas | 11 | 7 | 1 | 0 | 0 |
| Financeiras | 10 | 7 | 1 | 0 | 0 |
| Credenciamento técnico | 34 | 31 | 3 | 0 | 0 |
| Pagamento de técnicos | 16 | 16 | 0 | 1 | 0 |
| Fornecedores | 16 | 16 | 0 | 1 | 0 |

🚨 **"De pé no início" é a coluna que o Bitrix não mostrava.** Na ficha
cadastral, **10 dos 36** campos só existem depois de uma escolha; na rescisão,
**8 dos 17**. É esse número que a regra condicional governa, e é por isso que
campo escondido **some do registro** em vez de virar vazio.

**`scripts/conferir_formularios.py` — a conferência antes de ligar.** Ligar um
formulário é abrir uma porta para a internet, e defeito de definição só
apareceria com um cliente real preso numa tela que não envia. O script
**preenche cada formulário em voltas**, como gente (escolher uma opção faz
nascer campo novo), **uma vez por opção do primeiro campo de lista** — que nos
15 é sempre o gatilho (pessoa física/jurídica, tipo de solicitação) — e diz
`ENVIAVEL` ou `TRAVA`. Também confere que a contagem bate com o
`mapa_bruto.json`, que o `nosso_nome` é único e legível, e se existe campo
obrigatório que nenhuma regra alcança (seria formulário impossível de enviar).

**Resultado em 22/10: os 15 ENVIÁVEIS**, 0 problemas. ⚠️ Isto não substitui o
teste no navegador (`M9`): o script prova que a VALIDAÇÃO aceita, não que a
tela esteja legível no celular.

`venv/bin/python scripts/conferir_formularios.py --nomes <CODIGO>` imprime o
de-para **nome de origem → `nosso_nome`**, campo por campo: é a lista para ele
revisar os 239. 🚨 **Sai do banco, não de um documento à parte** — documento
com 239 linhas copiadas envelhece na primeira troca de nome.

### 22/10 — 🔵 ELE LIGOU OS 15: OS 15 NO AR

Pedido dele, textual: *"ligue todos os formulários no ar"*. Os 15 passaram a
`ativo = true` e foram conferidos **um por um pela internet** (`/f/<slug>` 200 e
a definição batendo o número de campos). São **15 links públicos vivos**:

`ces` · `nps` · `suporte` · `demonstracao` · `teste-gratuito` · `contato` ·
`ficha-cadastral` · `aditivo` · `substituicao-veiculos` · `rescisao` ·
`administrativo` · `financeiro` · `credenciamento-tecnico` ·
`pagamento-tecnicos` · `fornecedores`

⚠️ **O que muda de fato com isso, e ele sabe:**

1. 🔴 **Os três formulários com aceite de termo estão no ar SEM a caixa de
   aceite** — teste gratuito, ficha cadastral e fornecedores. O motivo está
   escrito acima: o termo que o Bitrix serve é *boilerplate em inglês* (*"Our
   rules are straightforward…"*), e copiá-lo seria pior que não ter. **No
   Bitrix esses três pedem o aceite; aqui, hoje, não.** Falta o texto dele.
2. ⚠️ **Os dois que tinham reCAPTCHA no Bitrix** (ficha cadastral e
   financeiras) agora se defendem pelas nossas quatro camadas: isca, 3 s
   mínimos, limite por IP e a conta de somar depois de 5 envios do mesmo IP na
   hora. Se aparecer abuso, o interruptor da `CFG_7.1` passa a pedir a conta
   em **todo** envio — é um clique, e não exige entrega.
3. ⚠️ **`product` (Aditivo e Substituição) é campo de TEXTO** nesta etapa: o
   catálogo do Bitrix não tem equivalente nosso. Quem preencher digita o
   produto.
4. ⚠️ **O Bitrix continua no ar em paralelo.** Enquanto os dois existirem, a
   mesma demanda pode entrar pelos dois caminhos; desligar o Bitrix é dele.

✅ Antes de ligar, `scripts/conferir_formularios.py` deu **os 15 ENVIÁVEIS, 0
problemas**. ⚠️ Isso prova que a validação aceita — **não** que os 36 campos da
ficha cadastral estejam confortáveis no celular. Essa leitura é `M9`.

## 22/10 — 🔵 PNL_1.1: o painel da Operação (opção A), e o plano dos outros três

🔵 **Escolha dele**, depois de ver três mockups lado a lado: *"vamos de A
somente para a Operação por enquanto, mas bem documentado para as demais
futuramente"*. Os mockups ficam em
`https://claude.ai/artifact/3mM5bs3gv1hYsyTaShsd6s`.

**No ar:** `PNL_1.1 Operação`, rota `/paineis/operacao`, grupo **Painéis**,
permissão **owner**. É o primeiro habitante do grupo que nasceu declarado e
vazio em 19/10 — e o subgrupo "Operacional" **saiu** (fecha a pendência 6 do
plano: ele nunca teve tela, e o painel chama-se "Operação").

**As 13 colunas, nesta ordem:** `Sem OS` → `Sem situação` → as **11 situações**
da OS do Harmonit (38 · 251 · 677 · 890 · 1316 · 15694 · 15695 · 15696 ·
15746 · 15747 · 15797).

🚨 **"Sem OS" é a primeira porque é de onde a OS nasce.** Hoje **todas** as
solicitações estariam nela — nenhuma virou OS ainda —, e esse é o estado
correto, não uma tela quebrada.

🚨 **"Sem situação" existe por um número medido:** das **574 OS** no cache do
FPSL em 22/10, **127 têm `situacao_id = 0` e 37 têm `NULL`** — 164 que não
estão em nenhuma das 11. Sem essa coluna elas desapareceriam da tela (`M12`).
E os **três** casos (nulo, zero, número fora da lista) caem nela com o número
cru à vista: é a régua do grid do FPSL, *"estado desconhecido mostra o valor
cru"*.

🚨 **Mover o card ainda NÃO existe, e a tela diz isso em vez de oferecer o
gesto.** A rota que escreve `situacaoId` no Harmonit é da volta seguinte e
depende de ele confirmar o mapa formulário → `problemaId`. Precedente: o
`ModalAgendar`, que explica em vez de sumir.

⚠️ **Coluna vazia nasce colapsada**, com o contador à vista — como a coluna
"Pago" do kanban do FPSL. As duas primeiras **nunca** colapsam.

⚠️ **A cor nunca é o único portador:** o estado da solicitação vem escrito na
etiqueta e a situação vem escrita no card.

O card leva para a **FRM_1.1** (`/solicitacoes?solicitacao=<id>`): a ficha dos
34 campos do credenciamento é de lá, e o painel não a repete.

### 🔵 Os outros três painéis — desenhados, medidos, e NÃO implementados

🚨 **Nenhum deles é este com outro filtro** — é por isso que só o da Operação
nasceu. Quando um entrar, entra com módulo e rota próprios, não com um `if`
dentro do `paineis.py`.

**PÓS VENDA** — NPS (9 campos) · CES (5).
🚨 **Não é fila, é MEDIÇÃO**, e isso saiu do formulário, não de gosto: a nota é
uma lista de **1 a 10**, e as regras do NPS já separam quem respondeu —
**8, 9 ou 10 pede INDICAÇÃO** (nome do indicado, telefone, e-mail, empresa) e
**7 ou menos pede O QUE OCORREU**, campo obrigatório. NPS e CES **não geram
OS**: coluna por situação ali não mede nada. A tela quer três medidas (NPS do
mês, CES, respostas), a distribuição das notas, e **duas filas de ação**:
indicações a contatar e reclamações a tratar.
🔴 Falta dele: **o corte do promotor, 8 ou 9** (o formulário do Bitrix trata 8
como promotor; no NPS de mercado 8 é neutro) · se nota baixa avisa alguém na
hora pelo chat interno.

**CONTRATUAL** — Ficha cadastral (36) · Aditivo (18) · Substituição (17) ·
Rescisão (17).
O que trava **não é a situação, é o documento**: três faixas — falta documento
→ a conferir → pronto. A ficha cadastral pede **3 anexos** e **10 dos seus 36
campos** só nascem depois de uma escolha; a rescisão, 8 de 17. O campo
`product` (Aditivo e Substituição) é **texto** nesta etapa.
🔴 Falta dele: **endereço** — puxar do Harmonit, pedir no formulário com
ViaCEP, ou os dois? (o cadastro do MoviZap **não tem endereço em forma
nenhuma**) · o que conta como "pronto" · se a conferência vira OS.

**FINANCEIRO** — Financeiras (10) · Pagamento de técnicos (16) ·
Administrativas (11) · Fornecedores (16).
Fila simples com três medidas, e o único com **elo externo**: *Pagamento de
parceiros técnicos* fala do mesmo assunto que o **Fechamento de Contas dos
Técnicos** do FPSL (`FIN_2.1`, 170 técnicos reais).
⚠️ Risco nomeado: virar **uma segunda contabilidade** ao lado dele. Enquanto o
elo for um link, não há duas verdades.
🔴 Falta dele: ligar ou não ao fechamento do FPSL · se o painel mostra
**valor** — e, se sim, **acrescentar o campo**, porque **nenhum dos quatro
tem** hoje.

⚠️ **O que falta para QUALQUER um deles mostrar OS:** duas rotas que a ponte do
FPSL ainda não tem — **criar OS** (`SalvarOrdemServico` com `id: 0`) e
**escrever `situacaoId`** —, as duas pelo caminho provado do
`os_ponte.py:_corpo_de_escrita` (relê, remonta inteira, grava, relê e compara
os 39 campos). Elas dependem do mapa formulário → `problemaId`, que é decisão
dele.

## 22/10 — 🔍 AUDITORIA DO DIA (pedido dele: *"quer documentar e auditar os feitos?"*)

Medida, não afirmada. O que ela achou, e o que foi feito no mesmo dia:

### 🔴 1. As dez rotas que entraram hoje não tinham teste HTTP nenhum

**17 arquivos** desta suíte usam `TestClient`, e as rotas de 22/10 não. A mais
exposta do projeto — o **POST público de formulário**, que qualquer um na
internet alcança — estava provada só por `curl` meu, à mão.

**Fechado:** `tests/teste_rotas_formularios.py`, **33 testes** cobrindo as três
rotas públicas, as seis do painel de solicitações e a do painel da Operação.
Entre eles: a isca responde sucesso e **não grava**; envio sem o carimbo de
abertura é recusado; anexo em campo que não aceita arquivo é recusado;
formulário desligado responde **404 igual a slug inexistente**; e o que é
interno (`nosso_nome`, `problema_id`, `bitrix_id`) **não sai** na resposta
pública.

⚠️ É a mesma lição de 21/10, quando a auditoria dele achou três módulos em
produção sem teste Python: **prova ao vivo não substitui teste.** O `curl`
provou o dia; só o teste prova a semana que vem.

### 🔴 2. Três funções que a tela usa e nenhum teste chamava

`formularios.listar_solicitacoes` (a lista da FRM_1.1, com os filtros de
formulário e estado), `formularios.lista_para_o_painel` (o cabeçalho com a
contagem de novas) e `formularios.registrar_envio`. Mais `desafio_sempre`,
`nome_legivel` (a desduplicação) e `paineis._resumo`. **Todas cobertas agora.**

### 🚨 3. A suíte nova passou na primeira rodada e REPROVOU na segunda

Achado contra mim mesmo, e o mais útil do dia. Cada envio bom chama
`registrar_envio`, que conta no **SQLite do `ratelimit`** — e esse contador
**sobrevive ao processo e ao restart, de propósito**. Em duas rodadas os envios
de teste passaram de 5 na mesma hora, a rota passou a exigir a conta de somar,
e todo teste seguinte recebia *"Responda a conta para enviar"* no lugar da
frase esperada.

**Remédio:** a fixture `contador_limpo` apaga os eventos da chave
`formulario|testclient` antes e depois de cada teste — só essa chave, porque o
contador dos IPs reais é de produção. Confirmado com **três rodadas seguidas**,
33 verdes em cada.

⚠️ **O que isso ensina além do conserto:** teste que escreve em contador
compartilhado não é determinístico, e *"passou"* na primeira rodada é a forma
mais convincente de esconder isso.

### 🚨 4. Cinco textos passaram a mentir quando o grupo "Painéis" ganhou tela

`M12`, e cada um era verdadeiro quando foi escrito: *"Painéis › Operacional
nasce vazio"* aparecia no cabeçalho de `GRUPOS`, em dois comentários de telas,
no `MenuLateral` (duas vezes) e no **`docs/03`**. Desde a `PNL_1.1` o grupo tem
tela e o subgrupo não existe — quem lesse aprenderia errado, e quem fosse
escrever o segundo painel procuraria um subgrupo que saiu.

**Corrigidos os cinco**, com o exemplo trocado pelo que é verdade hoje: o grupo
declarado e vazio passou a ser o **"E-mail"**.
⚠️ O **`docs/06` não entra nessa correção**: ele é diário, e entrada datada
descreve o que era verdade naquele dia.

### ✅ O que a auditoria conferiu e estava certo

| conferido | estado |
|---|---|
| migrações aplicadas | **076** é a última, e o `validar_miolo.py` confirma (58 tabelas) |
| segredo dos tokens públicos | no `.env`, 64 caracteres, **sem** o aviso de derivação no log |
| pasta de anexos | `/home/claude/movizap_formularios_anexos`, modo **700**, vazia |
| superfície do host público | `/f/`, `/pub/assets/` e `/api/publico/` passam; `/api/conversas` e `/inicio` dão **403**; a raiz dá 404 |
| formulário desligado | **404 na API**, igual a slug inexistente |
| sobras de teste | nenhum formulário `ZZ_`, nenhum anexo, nenhum evento de contador de teste |
| árvore do git | limpa (fora os `.bak_` do dia, que são o desfazer) |

### 🔴 A única sobra deliberada

A **solicitação 39** (`zz Externo · zz Pastelaria Velasco`) continua no banco,
de propósito: é a prova de ponta a ponta pela internet, e serve para ele ver a
tela com conteúdo. **É dele apagar.**

**Suítes depois da auditoria: 1746 Python · 440 JS** (eram 1713/440 antes
dela; 33 testes novos).

### 🔍 22/10 — e CONFERIR A DOCUMENTAÇÃO ACHOU TRÊS COISAS QUE FALTAVAM

Ele perguntou duas vezes *"tudo documentado?"*. Em vez de responder, procurei o
que **não** estava — por `grep`, lugar por lugar. Os três achados foram
consertados no mesmo dia, e **nenhum deles era de código do dia**: eram as
pontas que ficam fora do repositório e do diff.

**1. 🚨 `forms.movisat.com.br` não estava no `03_Exposicao_de_Rede.md`.** Um
domínio **público, sem login**, aberto hoje, fora do documento cuja única
função é dizer *"o que está aberto, e por quê"* — o mesmo tipo de buraco que
aquele doc nasceu para fechar em 11/08, quando a API do Evolution respondia na
internet. **Corrigido:** entrou na tabela de hosts e ganhou seção própria, com
os três caminhos que passam, o 403 genérico, as zonas de `limit_req`, o
certificado e o aviso dos dois formulários que perderam o reCAPTCHA.

**2. 🚨 A pasta de anexos dos formulários não estava em backup NENHUM.** O
`backup_midia.sh` espelha `/home/claude/movizap_midia`; o anexo de formulário
mora em `/home/claude/movizap_formularios_anexos` e ficou de fora. E o conteúdo
dela é o **pior de perder**: é a **única cópia** de um documento que o cliente
mandou (contrato social, comprovante de endereço) — o banco guarda o
**caminho**, não o arquivo, e no e-mail o Gmail tem a cópia, aqui ninguém tem.
**Corrigido:** o script passou a espelhar **duas** pastas, cada uma com o seu
instantâneo datado e a conferência de contagem dos dois lados. ⚠️ Pasta que
ainda não existe é **pulada com aviso no log**, não erro — ela só nasce no
primeiro upload; e **uma pasta que falha não impede a outra**, mas o script
sai diferente de zero, senão o cron ficaria calado. Rodado de verdade em
22/10: mídia **4.597 arquivos** intactos, anexos **0** (como esperado).

**3. O `.env` de um install novo não teria o segredo dos formulários.** O
`gerar_env.py` não o gerava, então máquina nova nasceria com o segredo
**derivado do `jwt_secret`** — que está escrito como *fallback*, não como
normal. **Corrigido:** a chave passou a ser gerada no `.env` novo.

⚠️ **A lição, que vale além destes três:** o diff de hoje estava documentado; o
que faltava era tudo o que vive **fora do repositório** — nginx, cron, backup,
`.env`. "Documentado" não é "o código tem comentário": é *alguém que não estava
aqui consegue achar isto depois*.

---

# 23/10 — Formulários: a ponte com o Harmonit e o desenho das telas

**Nada foi implementado nesta volta.** Decisão dele, dita no meio do trabalho:
*"primeiro proposta, depois ação"*. O que está aqui é **medição + decisão**, e
é o que sustenta o plano.

📘 **O desenho, a responsividade e a validação têm arquivo próprio**, por
pedido dele (*"monte um arquivo .md sobre esse assunto todo na area de
trabalho"*): `C:\Users\Lenovo\Desktop\Formularios_Movisat_Design.md`.
Mockup dos 4: `https://claude.ai/artifact/TaLTfBB9XBT35J8ykd8YBj`.

---

## 1. A pergunta que abriu o dia: formulário enviado gera OS?

**Não, e não havia amarração nenhuma.** Medido, não suposto:

- `grep SalvarOrdemServico` no repositório inteiro → **zero chamadas**;
- `formulario_solicitacao.os_id` aparece em 5 lugares, **todos de leitura**
  (`formularios.py:536`, `paineis.py:132/157/174`). Nada escreve;
- na base: **1 solicitação, `com_os = 0`, `com_situacao = 0`**;
- as 4 colunas da ponte (`gera_os`, `problema_id`, `tipo_os_id`,
  `prioridade_id`) nascem vazias **de propósito** — a migração 074 diz por quê:
  *"número de catálogo chutado é pior que nulo"*.

🚨 **O `SalvarOrdemServico` exige SETE campos, não três:** `clienteId`,
`tipoId`, `problemaId`, `situacaoId`, `produtoServicoId`, `prioridadeId` e
`descricaoDetalhada`. Metade das dúvidas do dia saiu daí.

---

## 2. O catálogo real do Harmonit (lido ao vivo em 23/10, empresaId 98)

| Lista | Rota | Quantidade |
|---|---|---|
| Problemas | `/Problema/ObterProblemas` | **24** |
| Tipos de OS | `/TipoOrdemServico/ObterListaTipoOrdemServico` | **5** |
| Prioridades | — | 4 (381 Baixa · 382 Normal · 383 Alta · 384 Urgente) |

⚠️ **`/Prioridade/ObterPrioridades` responde "não estruturada"** (HTTP 502 pelo
nosso cliente). Os 4 ids vêm de `templates_config.py`, validados por escrita
real em 24/07 (383 gravou "Alta"). **Não existe rota de leitura confiável para
prioridade** — tratar a lista como constante.

Os 5 tipos: `2` Contrato · `1782` Demanda Interna · `1783` Solicitação de
Cliente · `1784` Ordem de Serviço · `1785` Teste ou Treinamento.

---

## 3. As decisões dele, 23/10

### 3.1 O `tipoId` vem da ORIGEM, não do formulário

| Origem | `tipoId` |
|---|---|
| Botão na conversa do MoviZap (Etapa 2) | `1783` Solicitação de Cliente |
| Link livre (`forms.movisat.com.br`) | `1782` Demanda Interna |
| Painel de contratos / termo assinado (FPSL) | `2` Contrato |

⚠️ **Apontado por mim e aceito por ele:** pelo link livre quem preenche é o
cliente, e a OS nasce marcada "Demanda Interna". Quem filtrar o Harmonit por
origem para saber o que o cliente pediu **não verá essas**.

### 3.2 Situação, prioridade e produto

- **`situacaoId = 38`** ("Nova sollicitação") em todas. Confirmado por ele:
  *"todas elas abre como Nova Solicitação por padrão do harmonit"*. A diferença
  é **em qual painel ela aparece primeiro**, não na situação inicial.
- **`prioridadeId = 382`** (Normal) em todas — *"sempre padrão atual, normal"*.
- **`produtoServicoId = 670990`** — item **`ABERTURA DE OS`**, R$ 0,01, que ele
  criou para este fim. 🚨 **Está cadastrado como SERVIÇO**, não produto:
  aparece em `/Produto/ObterServicos`, não em `/Produto/ObterProdutos`.

🚨 **UM `ABERTURA DE OS` POR ENVIO, não por placa.** Decorre da decisão 3.5: um
envio vira **uma OS de análise**, mesmo com 20 placas. Nada de R$ 0,20.

### 3.3 O `clienteId`, e a busca por CNPJ

- **Pelo MoviZap:** já existe a trava de empresa vinculada. Resolvido.
- **Pelo link livre:** busca na base do Harmonit ao sair do campo CNPJ, com ou
  sem traços; se o CNPJ não achar, busca por nome (palavra no meio conta); mais
  de um resultado, mostra qual é. Antes de enviar, a caixa de diálogo com o
  texto dele:

  > *"Os dados para chamado da empresa XXX estão corretos? Deseja prosseguir?"*
  > — **"Sim, desejo"** · **"Espere, vou conferir os dados"**

🚨 **A armadilha que essa busca atravessa:** `/ObterClientePorCpfCnpj` devolve
`list` quando existe e **`dict` quando NÃO existe — e esse dict é truthy**.
Tratar a resposta como verdade diria que todo documento já é cliente.
E `take` tem teto de 100.

🔴 **Ressalva minha, aceita como ajuste:** o campo de nome vem **depois** do
CNPJ e em 4 formulários é o nome da própria pessoa. Buscar por nome enquanto
ela digita o nome dela casaria com clientes errados — por isso **nome só
quando o CNPJ não achar nada**.

### 3.4 Sem técnico

*"o tecnico é outro fluxo e talvez não chegue a ter tecnico, pois nem todo
chamado vira demanda"*. A OS nasce **sem técnico**.

### 3.5 🚨 UMA OS POR ENVIO, E ELA É DE ANÁLISE

> *"somente 1 OS para analise do problema mesmo, se for necessário manutenção,
> daí será gerada pelo painel de 'Operações' do FPSL. Não necessariamente todo
> chamado do cliente virá OS de serviço. Daí a importancia da 'Situação da OS'"*

É a decisão mais estruturante do dia: **o formulário não abre serviço, abre
análise.** O serviço, se houver, nasce no FPSL. Mata a dúvida de "uma OS por
placa ou uma só" em todos os formulários multi-placa.

### 3.6 Criação por BOTÃO, não automática

Confirmado por ele. A OS nasce conferida, e a coluna "Sem OS" do `PNL_1.1`
passa a ter função. 🚨 Automático num formulário público criaria OS de spam — e
os dois que tinham reCAPTCHA perderam essa camada ao irem para o ar.

### 3.7 Duplicata: aviso, não trava

Duas camadas:
1. **Mesma solicitação, dois cliques:** `UPDATE ... WHERE os_id IS NULL
   RETURNING`. Sem linha de volta, já tinha OS. Atômico.
2. **Mesmo cliente, dois envios:** procura outra solicitação do mesmo
   formulário + mesmo `cliente_id` com OS nos últimos **7 dias** e **avisa no
   card** — *"este cliente já tem a OS nº X deste formulário"*. 🟡 Aviso e não
   trava, porque o cliente pode legitimamente pedir duas vezes.

### 3.8 Anexo: link para o card, nunca link público

O anexo **só sai pela rota autenticada do painel** — o código diz por quê:
*"o host público nunca serve anexo; quem envia o arquivo é a internet, quem o
lê é a casa"*. Na `descricaoDetalhada` vai o link do card no MoviZap, que já
tem login.

🚨 **Link público assinado foi recusado por mim e aceito por ele:** seriam
contrato social, CPF, RG e documento de veículo atrás de uma URL que, colada
num grupo de WhatsApp, abre para qualquer um.

---

## 4. O vínculo de cada um dos 15

### 4.1 Não geram OS (6)

| Formulário | Motivo |
|---|---|
| **NPS** · **CES** | Medição, não fila. Confirmado por ele. |
| **CONTATO** | O campo `assunto` está **com lista vazia** na origem — não há como derivar problema. 🔵 Adiado por ele: *"cada formulario meio que ja tem o assunto... é um campo útil ao bitrix, talvez não seja para nós — deixe para o final como pendencia"*. |
| **PAGAMENTO_TECNICOS** | 🔵 **Vira frente própria.** Ver 4.4. |

### 4.2 Geram OS, vínculo direto

| Formulário | `problemaId` |
|---|---|
| **FICHA_CADASTRAL** | `7457` CONTRATO NOVO |
| **TESTE_GRATUITO** | `7485` TESTE GRATUITO DE TECNOLOGIA |
| **SUBSTITUICAO** | `7471` SUBSTITUIÇÃO/RETIRADA + `7472` SUBSTITUIÇÃO/INSTALAÇÃO |
| **DEMONSTRACAO** | 🆕 *"Abre OS normal para o painel do pós venda"* |
| **FORNECEDORES** · **CREDENCIAMENTO** | 🆕 *"abre OS mesmo assim, mas não gerará demanda tecnica, só administrativa. Mas a OS é o registro interno de controle de informações tbm"* |

### 4.3 Sub-mapa por opção de lista

**ADITIVO** (`tipo-contratual`) — confirmado:
| Opção | `problemaId` |
|---|---|
| Aditivo contratual - Nova aquisição | `7372` ADITIVO |
| [NOVO TITULAR] Transferência de titularidade | `7474` TRANSFERÊNCIA DE TITULARIDADE |

**RESCISAO** (`tipo-de-rescisao`) — confirmado, **com o prazo**:
| Opção | `problemaId` |
|---|---|
| as 4 variantes de rescisão | `7502` RESCISÃO |
| Transferência de titularidade | `7474` TRANSFERÊNCIA DE TITULARIDADE |

🔴 **SUPORTE** e **ADMINISTRATIVO** — sub-mapas **propostos, não confirmados**.
Ele pediu para deixar o Administrativo para depois: *"vamos deixar ele para
depois para os demais itens ainda não relacionados"*.

🚨 **Os dois "Backup" não têm candidato.** `Ativação de Backup` e `Desativação
de Backup` aparecem em SUPORTE e ADMINISTRATIVO, e **nenhum dos 24 problemas
nomeia backup**. Sem resposta dele, não há o que mapear.

---


### 4.4 🚨 DUAS PROPOSTAS DE MAPA, E ELAS DIVERGEM — erro meu, achado em 23/10

O `Desktop\MoviZap_Formularios_PLANO.md` (22/10, 37 KB, seção **7.4**) **já
trazia** uma proposta de mapa formulário → `problemaId`. Eu **não li esse
arquivo** ao montar a proposta de 23/10, e as duas não batem:

| Formulário | Proposta de **22/10** | Proposta de **23/10** | Bate? |
|---|---|---|---|
| Teste gratuito | `7485` TESTE GRATUITO | `7485` TESTE GRATUITO | ✅ |
| **Suporte** | `8616` **SOCORRO TECNICO** | sub-mapa: `7384` / `7518` / `7482` | ❌ |
| **Demonstração** | `7485` TESTE GRATUITO | `10281` VENDA *(ou nenhuma)* | ❌ |
| **Credenciamento** | `7482` TRATATIVA ADMIN. | "não gera OS" → depois "OS administrativa" | ❌ |
| **Pagamento de técnicos** | `11701` FINANCEIRO | "não cria OS, lança na OS citada" | ❌ |

🚨 **`8616 SOCORRO TECNICO` eu nem ofereci em 23/10.** Está nos 24 do
catálogo e é, pelo nome, o candidato mais direto para Suporte — a proposta de
23/10 o ignorou por completo.

🔴 **Nenhuma das duas foi aprovada.** A escolha é dele, e esta tabela existe
para que ele não decida olhando só um dos arquivos.

⚠️ **A lição:** antes de propor mapa, catalogar o que já foi proposto. O
arquivo de 22/10 se declara *"autossuficiente"*, e eu refiz o levantamento dele
do zero — gastando trabalho e criando conflito.

## 5. 🔴 A frente nova: rescisão → prazo → Painel Contratual

Decisão dele em 23/10, ao confirmar o mapa da rescisão:

> *"o prazo deverá ser informado como informação importante no card do painel e
> ajustado na OS [...] aviso prévio a partir da assinatura do Clicksign que
> precisaremos propor no Movizap um Painel 'Contratual' para isso tbm, com os
> contratos por etapas de assinatura"*

**Fluxo que ele descreveu:** cliente pede rescisão → gera OS + ticket → termo
vai para assinatura → card no painel contratual com **nº do termo + nº da OS**
→ rotina confere assinatura → ao bater **"Assinado 100%"**, o prazo da OS é
ajustado pelo aviso prévio.

✅ **Dá para escrever o prazo, e o número já existe:**
- `dataPrevisaoEntrega` é campo de escrita do `SalvarOrdemServico`;
- ⚠️ **lê como `dataPrevisao` em `dd/mm/aaaa` e escreve em ISO** — nomes
  diferentes nos dois lados, a armadilha central da ponte de OS;
- **`AVISO_PREVIO_DIAS = 90`** no FPSL (`painel/contratos_eventos.py:91`),
  contado **da data de assinatura**;
- `painel/operacoes_os.py:159` registra que *"quando o comercial concede prazo
  menor, o campo vira `(90) 30 DIAS DE AVISO PRÉVIO`"*.

🚨 **Não existe "atualizar só a data".** `SalvarOrdemServico` é save completo: o
que não for mandado se perde. O caminho é o que a ponte do FPSL já faz — ler a
OS, remontar os 39 campos, gravar e **reler para comparar**.

---

## 6. 🔵 Frente própria: pagamento de técnicos

Decisão dele, 23/10 — este formulário **não vira OS nem fica como está**:

> *"esse formulario é para os tecnicos solicitarem seu pagamento [...] quero
> que os tecnicos tbm possam ver o que tem em aberto, conforme aquela rotina do
> FPSL de fechamento dos tecnicos [...] um resumo por periodo de até 30 dias.
> Então só pede pagamento tecnico que fez o serviço"*

Peças que já existem e que a frente reaproveita:
- a `FIN_2.1 Fechamento Tecnicos` do FPSL (kanban de 5 colunas, 170 técnicos);
- os itens apurados: `653939` PAGAMENTO DE TECNICO e `6971` KM DESLOCAMENTO;
- **o login do técnico já tem regra:** e-mail **é o telefone dele**, com a
  senha padrão do app.
- o próprio formulário já tem `ordem-de-servico-executada` — **a OS já
  existe**, então aqui se lança na OS citada, não se cria uma nova.

🔵 **Fica para depois, com observações** — palavras dele.

---

## 7. O que ainda falta dele

| # | Pendência |
|---|---|
| 1 | Os sub-mapas de **SUPORTE** e **ADMINISTRATIVO** |
| 2 | 🚨 Os **dois "Backup"** — sem candidato nos 24 problemas |
| 3 | O **texto dos termos** de aceite (3 formulários), aberto desde 22/10 |
| 4 | `sistema-desejado` × `plano-desejado`: **a mesma pergunta duas vezes** |
| 5 | O catálogo de `product` (ADITIVO/SUBSTITUICAO) |

---

## 26/10 — Orçamentos: a aba de consulta (ORC_1.1)

🔵 *"Painel de orçamento salvo para consulta apenas; Consultar em grid os
orçamentos aba nova 'Orçamentos' (como das ligações)"*. Bloco A da sprint de
26/10 (controle em `Desktop\Sprint_2026-10-26_MoviZap.md`).

### O buraco que ela fecha

O orçamento é dado de primeira classe desde 21/10 (migração **069**: `numero`
UNIQUE, `total_centavos`, `ordens_os`, o PDF em `midia_id`), **mas só era
visível de dentro da conversa do técnico** — a única porta era a aba
*Orçamento* do `ModalAgendar`, e a única listagem era
`GET /api/conversas/{id}/orcamentos`, **por conversa**. Quem quisesse saber
"que orçamentos saíram esta semana" não tinha onde olhar.

### A aba

Grid com uma linha por orçamento: **nº · quando · técnico (e quem emitiu) ·
as linhas do documento · total · OS · agendamento · PDF**. Filtros de período,
nº, OS, técnico, quem emitiu e "só com PDF"; paginação de 50; no cabeçalho, a
contagem e a **soma do filtro**.

- **Permissão `atendimento`** — 🔵 decisão dele em 26/10, pelo molde que ele
  pediu (a `LIG_1.1` é `atendimento` desde 15/10) e porque **quem emite já
  precisa só de `ATD_1.2`**, a mesma permissão. Fica de fora só o perfil
  `cadastro`. ⚠️ A `CFG_13.1`, que configura a **numeração**, continua só do
  owner: ver e configurar são coisas diferentes.
- 🚨 **SÓ CONSULTA, E A TELA DIZ ISSO EM TEXTO.** Orçamento emitido **não muda
  de conteúdo** — o `reenviar()` remonta o MESMO papel a partir do que está
  gravado. Então não há editar, cancelar nem emitir, e um aviso na tela
  escreve isso **e diz onde se emite** (a conversa do técnico, botão
  *Agendar*). É o precedente do card do `PNL_1.1`, que explica por que não se
  arrasta: aba de grid sem botão de ação parece tela pela metade. Dois testes
  prendem as frases, e um terceiro prova que **nenhuma rota de
  `/api/orcamentos` aceita POST, PUT, PATCH ou DELETE**.
- 🚨 **O nome do técnico vem do Harmonit, não do contato.** Em conversa de
  técnico o `contato.nome` é o **telefone cru** — medido em 26/10: os três
  orçamentos emitidos sairiam todos como `+5518998116168` se o grid lesse a
  coluna óbvia. A consulta faz
  `COALESCE(contato.harmonit_tecnico_nome, contato.nome)`, e o telefone é o
  último recurso (degrada, não some).
- 🚨 **O dinheiro chega escrito do backend** (`total: "629,00"`), porque
  `orcamento.reais()` é o único lugar do projeto que escreve centavos em
  português. A quantidade usa `orcamento._quantidade_texto`, **o mesmo texto
  que o PDF imprime** ("77 km", não "77.000 km"): se o grid formatasse por
  conta, grid e papel divergiriam. Um teste de frontend proíbe `/ 100` na tela.
- 🚨 **A soma é do filtro inteiro, não da página** — senão o rodapé mentiria a
  cada virada. Mesma regra da `LIG_1.1`.
- 🚨 **O PDF NÃO GANHOU ROTA NOVA.** Ele é uma `midia` com `sala_id` nulo, e
  `/api/midia/{id}/ver` **já** serve esse caso a quem tem `ATD_1.2` — a mesma
  permissão da aba (conferido no banco nos três orçamentos reais). Rota própria
  seria um segundo caminho para o mesmo arquivo. O visor abre **dentro da
  tela**, num `iframe`: nova aba com `blob:` é bloqueada por bloqueador de
  pop-up, e o clique pareceria não fazer nada.
- **Busca por nº é EXATA.** Número de orçamento é **documento**: busca parcial
  faria o "1" casar com o 10 e o 21 — útil num telefone, errado aqui. Letra no
  campo é recusada com frase (**400**, não 500).
- ⚠️ **"Sem agendamento" é o estado comum, não defeito** — o elo
  (`agendamento.orcamento_id`) só existe quando o orçamento foi emitido
  **antes** do compromisso, no mesmo modal: 1 dos 3 em 26/10.
- ⚠️ **`ordens_os` é array de números, sem chave estrangeira** (migração 070):
  a OS vive no Harmonit. O grid mostra o número e não promete mais que isso; o
  filtro procura **dentro** do array.
- ⚠️ **Não existe exportar**, e é escolha: ele pediu *"para consulta apenas"*.
  Na `LIG_1.1` o exportar obrigou a gravar quem exportou
  (`ligacao_exportacao`), porque é dado de cliente saindo do sistema — aqui
  seria o mesmo, e portanto é frente própria, não um botão.

### O que entrou

| Arquivo | O quê |
|---|---|
| `movizap/orcamento_consulta.py` | **novo** — a leitura, separada da escrita, no molde do `ligacoes_consulta.py`. 🚨 O `orcamento.py` não foi tocado |
| `movizap/main.py` | `GET /api/orcamentos` e `GET /api/orcamentos/filtros`, as duas sob `requer_tela("ORC_1.1")` |
| `movizap/telas.py` | a `ORC_1.1` (módulo novo `ORC`, grupo **Atendimento**) + o fallback `ORC` em `GRUPO_PELO_PREFIXO` |
| `frontend/src/router/index.js` | a rota `/orcamentos` |
| `frontend/src/telas/Orcamentos.vue` | **nova** |
| `tests/teste_orcamento_consulta.py` | **33 testes**, incluindo as rotas por `TestClient` |
| `frontend/src/orcamentos_2610.teste.js` | **13 testes** |
| `docs/03_Registro_Telas.md` | a linha da tela, a do ícone, e a lista do perfil `atendimento` |

### 🚨 Dois textos que já mentiam, corrigidos de passagem (`M12`)

1. **`main.py`** dizia, no cabeçalho das rotas de Ligações: *"a aba é `LIG_1.1`,
   permissão que nenhum perfil tem: nasce só do owner"*. A `LIG_1.1` é
   `atendimento` **desde 15/10** (*"pode exibir a aba para todos"*). O
   `Ligacoes.vue` já trazia a correção; o `main.py` ficou meses atrás. ⚠️
   `M12` em **comentário** é pior que em tela: ninguém o vê para desconfiar.
2. **`docs/03`**, na tabela de perfis: a lista de telas do `atendimento` não
   trazia a **`ATD_7.1`** (Agendamentos, `atendimento` desde 21/10) e ainda
   trazia a **`ATD_5.1`** (Histórico, que passou a `equipe` em 22/10). As duas
   corrigidas, com a `ORC_1.1` entrando junto.

### ⚠️ O cuidado que o teste desta aba exigiu

**O teste não chama `orcamento.emitir()`**, e isso é de propósito: emitir
**gasta** o número do `config.orcamento_proximo_numero`, que é a numeração de
documento de verdade — um teste rodando dez vezes empurraria a numeração dele
dez números para frente, e buraco em documento numerado é exatamente o que o
`orcamento.py` existe para evitar. O teste **insere as linhas direto**, com
número na faixa **99.90x.xxx**, que nenhum documento real alcança (e o `numero`
é UNIQUE: se um dia chegar lá, o teste estoura em vez de sobrescrever
documento). Conferido depois de rodar: numeração ainda em **4**, os **3**
orçamentos reais e os **2** agendamentos reais intactos, nenhuma sobra.

---

## 26/10 — Agendamento: a base quadrada, a trava com nome e um calendário só

🔵 Pedido dele: *"verifique nos dois tipos, cliente e tecnico, o layout e
disposição de texto das telas, incluindo de pós agendamento e mensagens
informativas: Tela de agendar serviço · Layout para base quadrada de
resposta"*. Bloco B da sprint de 26/10 (controle em
`Desktop\Sprint_2026-10-26_MoviZap.md`).

### 1. A "base quadrada de resposta" — o corpo da mensagem virou quadro

🔵 Ele escolheu, entre duas leituras, o **bloco de texto alinhado** (a outra
era botão de resposta no WhatsApp, que **não existe** no projeto: o
`evolution.py` sabe `sendText`, `sendMedia`, `sendWhatsAppAudio` e
`sendReaction`, e nada de `sendButtons`/`sendList`).

```
(INSTALAÇÃO) | ABC1D23, EFG4H56 | Velasco Leite Pastelaria ME

DATA ........ 26/10
HORÁRIO ..... 14:30
ENDEREÇO .... Rua X, 123 · Centro
              Pres. Prudente - SP
TÉCNICO ..... João
PLACA(S) .... ABC1D23, EFG4H56
ACOMPANHA ...
```

🚨 **O BLOCO VAI CERCADO POR ``` (TRÊS CRASES), E SEM ISSO A ENTREGA NÃO
ACONTECE.** O WhatsApp usa fonte **proporcional**: em fonte proporcional os
pontinhos **não alinham**, porque cada letra tem largura diferente, e o quadro
sairia torto. As crases põem o bloco em monoespaçado — e é isso que também o
desenha numa caixa, que é o que ele chamou de "base quadrada".

Consequências que entraram no desenho, cada uma por um motivo:

- ⚠️ **Os rótulos encurtaram.** `RESPONSÁVEL DO CLIENTE POR ACOMPANHAR O
  TÉCNICO` tem **48 caracteres** e, como rótulo de coluna, empurraria o valor
  para fora de qualquer celular. Ficou **`ACOMPANHA`**; `VEÍCULO(S) /
  PLACA(S)` → `PLACA(S)`; `TÉCNICO RESPONSÁVEL` → `TÉCNICO`.
- **A largura da coluna é calculada** do rótulo mais longo do próprio quadro,
  nunca cravada: a mensagem do técnico tem duas linhas a mais (`OS` e
  `ORÇAMENTO`, 9 letras) e tem de continuar alinhada sozinha.
- **Teto de 36 colunas** (`LARGURA`, uma constante só), e a quebra é **nossa**:
  linha comprida é quebrada pelo celular, e quebra do celular destrói o
  alinhamento que o quadro existe para ter. A quebra acontece **na junta do
  dado** — o ` · ` do endereço, a `, ` das placas —, nunca no meio da palavra.
- ⚠️ **O separador não fica pendurado** no fim da linha (`Centro ·` com o resto
  embaixo): a própria quebra já separa.
- 🚨 **DUAS FORMAS, UMA REGRA.** Ao lado do rótulo sobram ~22 colunas, e isso
  basta para data, hora, técnico, placas e para o endereço curto. Um endereço
  real dos sete campos da migração 073 **não cabe** em 22, e forçá-lo ali daria
  `"Presidente Prudente -"` / `"SP"`. Então: cabendo em até **duas** linhas, o
  valor fica **ao lado**; passando disso, **desce para baixo** do rótulo com a
  linha quase inteira, e aí cada pedaço (rua, bairro, complemento, cidade, CEP)
  cabe numa linha só. ⚠️ A escolha é por **caber**, não por nome de campo — um
  técnico de nome comprido cai na mesma régua sem ninguém tocar no código.
- **O cabeçalho fica FORA da cerca** (tipo | placas | cliente): comprido por
  natureza, dentro do monoespaçado quebraria em três linhas e sujaria o quadro.
  Fora, o WhatsApp o trata como texto normal.
- ⚠️ **`ACOMPANHA` vazio sai em branco, sem `—`.** O desenho que foi mostrado a
  ele tinha um traço, e o traço era **meu**: a decisão de 21/10 é não inventar
  nome, e um `—` faria um campo que **espera** ser preenchido parecer resolvido.
  A linha é aparada no fim para não deixar espaço solto.

🚨 **Um defeito meu, achado pelo teste novo e não pela leitura:** eu
normalizava o acento para **medir** (`NFC`) e emitia o rótulo **como veio**. Em
NFD, `HORÁRIO` ocupa 8 unidades e desenha 7 colunas — e o quadro saía um
caractere torto. Agora normaliza para emitir.

⚠️ **Nenhum teste vê fonte (`M9`).** O `quadro_2610.teste.js` prova a geometria
(alinhamento, cerca, largura, acento, as duas formas); se 36 colunas é a
largura certa, **só o celular dele diz**.

### 2. A trava do modal ganhou botões com nome

🔵 Ele pediu em 21/10: *"se clicar fora dele no movizap ele aparece aviso de
'cancelar' ou 'continuar'"*. O que entrou naquele dia foi `window.confirm`, que
**não nomeia botão** — e o texto teve de **explicar a inversão**: *"OK cancela o
agendamento. Cancelar continua aqui"*. Era a tela pedindo desculpa pela
ferramenta.

Agora a pergunta mora **dentro da caixa**, com **"Cancelar o agendamento"** e
**"Continuar"** escritos, e dizendo o que se perde. Mais o que o `confirm` não
permitia ter:

- **`mousedown` + `click`**: a trava só vale para quem apertou **e** soltou no
  fundo. Quem seleciona texto num campo e solta o mouse além da borda dispara
  `click` no fundo — antes isso pediria para cancelar no meio de uma digitação.
- **`Esc` em dois níveis**: fecha a pergunta antes de falar do modal.

⚠️ **NÃO foi envolvido no `ModalEdicao.vue`**, e o plano dizia que seria: aquele
componente traz rodapé fixo de **Salvar / Cancelar alterações**, e este modal
tem **três abas** com botões próprios. Um "Salvar" a mais seria botão que não
cumpre o que promete. Reaproveitou-se o **mecanismo** dele, não a casca.

### 3. Tokens e toque

- 🚨 **A casca passou a ser a `.modal` global** (`componentes.css`), que já traz
  `position: fixed`, `inset: 0`, `z-index: var(--z-modal)` e o fundo. Até aqui
  o `.agm__fundo` copiava as seis propriedades à mão — com **`z-index: 60`**
  quando o token é **200**. Com 60, qualquer coisa em `--z-flutuante` (100)
  passava **por cima do modal**.
- **Toque de 44 px** no calendário e na grade de horas. `docs/02` §3: *"16px e
  44px não são estética"*, e isto é tela que se usa no celular.

### 4. Um calendário só, para as duas telas

🚨 **A grade do mês estava escrita DUAS VEZES** — no `ModalAgendar` e na
`ATD_7.1`: a mesma conta dos vazios antes do dia 1, o mesmo `andarMes`, o mesmo
`rotuloDoMes`, o CSS quase igual. Virou **`componentes/CalendarioMes.vue`**.

⚠️ **As duas cópias divergiam em QUATRO medidas, e ninguém escolheu nenhuma:**
coluna de 34 px × 36 px, altura 30 px × 32 px, `gap` 3 px × 4 px, fundo
`--superficie-2` × `--superficie`. **Nenhuma** chegava ao `--altura-toque` do
padrão. É o melhor retrato do que a cópia custa: ficou diferente sem decisão. E
foi exatamente por ela que o toque de 44 px, nesta mesma sessão, entrou **num
lugar só** antes da extração.

O componente **não sabe o que é um agendamento**: mostra um mês e avisa qual dia
foi clicado. O que isso significa é de cada tela (no modal, preenche o `quando`
preservando a hora; na `ATD_7.1`, move a âncora do carrossel). ⚠️ O **selo de
"tem serviço" continua fora** dele, pela justificativa original da `ATD_7.1`: o
que está carregado é a semana da âncora, então o mês saberia de uns dias e não
de outros — e um mês com pontos em três dias afirmaria que nos outros não há
nada.

🚨 **Uma sobra que o `grep` pegou e a suíte não:** ao tirar a grade do modal, a
função `andarMes` ficou lá, referenciando um `mesCursor` que **tinha saído**.
Chamá-la estouraria em tempo de execução, e nenhum teste a chamava. `M2` em ato:
o `grep` é pelo que **vai sair**.

### 5. Os três diálogos do navegador saíram da `ATD_7.1`

Eram **dois `window.prompt`** (cancelar e reagendar) e **um `window.confirm`** (o
"esta conversa já tem texto não enviado"). Todos viraram modal com as classes
`.modal` globais.

- 🚨 **O `prompt` não validava enquanto se digitava:** data errada só virava
  erro **depois** de o diálogo fechar, com o que a pessoa escreveu já perdido. O
  modal novo **fica aberto no erro**.
- Pedir data por texto (`AAAA-MM-DD HH:MM`) numa tela que **tem calendário** era
  oferecer o caminho pior; agora é `datetime-local`, que no celular abre o
  seletor do aparelho.
- 🚨 **O `confirm` do rascunho perguntava sem mostrar nada.** A pergunta é
  "substituir o que o colega digitou?" e a pessoa decidia **às cegas** sobre o
  texto de outra pessoa. O modal mostra o começo do que seria perdido.

### 6. A varredura dos avisos (`M11`)

Lista **nominal**, não por padrão achado na hora: **24 avisos** —
**18** no `ModalAgendar` e **6** na `ATD_7.1` (o `CalendarioMes` não tem
nenhum: quem avisa é a tela, pelo slot `nota`).

⚠️ **O plano falava em "9", e eram 24.** O número veio de uma contagem por
grupos de um relatório, não da lista nominal — que é exatamente o que o `M11`
manda não fazer.

**Resultado da leitura: nenhum dos 24 ficou falso.** Os três estados do CEP
seguem separando *"não existe"* de *"não deu para consultar"*; o
*"ainda não foi confirmado pelo cliente, então o campo sai vazio"* continua
descrevendo o que o quadro novo faz (a linha `ACOMPANHA` sem valor); o *"dia já
passou, dá para agendar, mas confira"* mudou de lugar (foi para o slot) e não de
sentido. 🚨 E **nenhum texto fora do diário descrevia o formato da mensagem** —
conferido por `grep` dos rótulos antigos em `frontend/` e em `docs/`: as únicas
ocorrências são os comentários que explicam a troca e as asserções que impedem
os rótulos antigos de voltar.

### O que entrou

| Arquivo | O quê |
|---|---|
| `frontend/src/util/mensagem_agendamento.js` | o quadro (`quadro`, `LARGURA`), a cerca, as duas formas, a normalização |
| `frontend/src/componentes/CalendarioMes.vue` | **novo** — um calendário para as duas telas |
| `frontend/src/componentes/ModalAgendar.vue` | trava com botões nomeados, `.modal` global, 44 px, usa o calendário |
| `frontend/src/telas/Agendamentos.vue` | os três diálogos do navegador viraram modal; usa o calendário |
| `frontend/src/quadro_2610.teste.js` | **novo**, 15 testes — a FORMA do quadro |
| `frontend/src/calendario_2610.teste.js` | **novo**, 10 testes — o componente que serve duas telas |
| `frontend/src/agendar_2110.teste.js` | 58 → **65** testes; os da trava e do rascunho reescritos **mantendo a intenção** |

### 🔴 Falta dele (`M9`)

1. **Receber uma mensagem de verdade no celular** — o quadro monoespaçado só se
   prova ali.
2. **Abrir o modal nos dois tipos** (conversa de técnico e de cliente) e fechar,
   para ver **"Cancelar o agendamento / Continuar"**.
3. Exercitar **reagendar** e **cancelar** na `ATD_7.1`, e o aviso de rascunho.

---

## 26/10 — A calculadora de KM do técnico (bloco C)

🔵 *"na parte de agendamento do tecnico: proponha no deslocamento uma
calculadora km técnico que pode abrir outro modal para calcular, dai o endereço
do tecnico sempre fica preenchido conforme o ultimo (...) se for alterado,
permanece alterado (...) E dali coloca os dados de endereço do cliente puxando
do CEP, etc para o orlamento"*. E, perguntado de onde sai a distância: *"o km é
o calculo a ser feito (...) Hoje é feita na mão via 'rotas' do google e dai esse
KM é inserido manualmente"*.

### 🚨 A entrega de hoje funciona SEM a chave da API — e isso não é consolo

O pedido dele tem **duas metades**, e elas não dependem uma da outra:

| metade | estado |
|---|---|
| *"o endereço fica salvo para proximas, se for alterado permanece alterado"* | ✅ **no ar, funcionando hoje** |
| *"o km é o calculo a ser feito"* | 🔴 espera a chave da Routes API |

O que faz a primeira metade valer sem chave é uma decisão de desenho: **a rota
grava a memória da origem mesmo quando o cálculo falha**. A origem é o que o
atendente **digitou** — guardá-la não depende de a API responder. Provado em
teste (`test_a_MEMORIA_e_gravada_mesmo_com_o_calculo_FALHANDO`) e ao vivo, com
a rota devolvendo 503 e a memória gravada na mesma chamada.

### A tela

Botão **`⚐ km`** ao lado da quantidade, **só na linha cuja unidade é `km`** —
pela unidade e não pelo nome do serviço, para um serviço novo por km ganhar a
calculadora sozinho. Ele abre o `ModalKm` por cima do de agendar (o que só
funciona porque o `--z-modal` foi arrumado no bloco B).

Dentro: **origem** (já preenchida com a última, dizendo **de quando** é) e
**destino** (vindo dos sete campos do passo 3, sem redigitar), os dois com
consulta de CEP pelo backend e os **três estados** separados — achou · não
existe · **não deu para consultar**.

🚨 **SEM CHAVE, A TELA DIZ POR QUÊ** e o campo de km fica manual, como é desde
21/10 — em vez de oferecer um botão que falha. E diz, na mesma frase, que a
origem fica guardada de qualquer forma.

✅ **Ida e volta é o padrão**, decidido por ele, e **as duas contas ficam à
vista** (`Ida 38.5 km · total a cobrar 77 km`): ninguém cobra errado por
distração. O número calculado **continua editável** — e um `—` nunca vira
zero, porque zero é um número que vai para orçamento.

### O que o backend faz, e as quatro respostas

`movizap/rotas.py`, no molde do `cep.py`, com **quatro** respostas
distinguíveis: achou · **não localizou a rota** · não deu para perguntar ·
**sem chave configurada**. A quarta não existe no `cep.py` porque o ViaCEP é
público.

🚨 **E a ordem das checagens importa:** *"falta a rua"* é sabível **sem chave
nenhuma**, e sai como **400**. A primeira versão conferia a chave antes e
devolvia 503 — o que mandaria o operador procurar defeito no serviço quando o
problema é o campo em branco na frente dele. **Achado pela prova ao vivo**, não
pela leitura.

🚨 **De quem é a origem NÃO vem do navegador.** A rota recebe `conversa_id` e
**o servidor** descobre o técnico — o mesmo caminho que a rota de emitir
orçamento já percorre. Com o id do contato no corpo, qualquer um com a tela
sobrescreveria a origem de outro técnico trocando um número. ⚠️ A primeira
versão fazia isso; o `defineProps` do modal (que **não tem** o id do contato) é
que forçou a olhar, e o desenho melhorou junto.

### O cache, e o princípio da casa que ele contraria

`rota_cache` guarda a distância por **par de endereços normalizados** — "Rua X,
123" e "rua x 123" são a mesma consulta, e pagar duas vezes por isso é
desperdício que ninguém vê na fatura.

🚨 **O `cep.py` diz, escrito:** *"Não vira tabela porque cache que sobrevive a
deploy é cache que guarda erro para sempre"*. Vale para o CEP, que é grátis.
Aqui cada consulta **custa**, e as duas condições que respondem ao medo dele
estão presas por teste: **falha nunca entra** (nem "não localizou") e
**`consultado_em` fica à vista**, com prazo de 90 dias — a mesma régua da
migração 076, que guardou a situação **com a hora**.

### ⚠️ O que está escrito e NÃO foi verificado ao vivo

`rotas._perguntar` — a chamada HTTP à Routes API. **Sem chave não dá para
exercitar a API**, e `M5` manda não afirmar o que não se mediu. Está isolada
nessa função de propósito, com o aviso no topo do módulo: quando a chave
existir, é **ela e só ela** que precisa ser conferida contra a resposta real. O
resto (cache, normalização, as quatro respostas, a memória) não depende da
forma dela, e está todo coberto com a consulta **dublada** — nenhum teste gasta
dinheiro, porque suíte que gasta é suíte que alguém desliga.

### O que entrou

| Arquivo | O quê |
|---|---|
| `migracoes/077_km_do_tecnico.sql` | `tecnico_origem` (memória) · `agendamento.origem_endereco` + `km` (retrato) · `rota_cache` |
| `movizap/rotas.py` | **novo** — distância, normalização, cache e a memória da origem |
| `movizap/main.py` | `GET /api/rotas/origem` · `POST /api/rotas/km`, sob `ATD_1.2` |
| `movizap/agendamento.py` | o `criar` grava o retrato do deslocamento |
| `movizap/config.py` + `scripts/gerar_env.py` | `MOVIZAP_ROTAS_CHAVE` (vazia = cálculo desligado) |
| `frontend/src/componentes/ModalKm.vue` | **novo** |
| `frontend/src/componentes/ModalAgendar.vue` | o botão na linha de km, e o retrato indo ao compromisso |
| `tests/teste_rotas.py` | **28 testes**, consulta dublada |
| `frontend/src/km_2610.teste.js` | **13 testes** |

### 🔴 Falta dele

1. **Criar a chave da Routes API no Google Cloud** e medir endpoint e preço
   correntes no console. Até então, o km é digitado — e a memória já funciona.
2. Depois da chave: conferir `rotas._perguntar` contra a resposta real.
3. ⏳ Abrir o modal numa conversa de técnico, calcular (ou digitar) e **emitir
   um orçamento de verdade**, conferindo que o km impresso é o que ficou na
   tela.

---

### 26/10, volta 2 do bloco C — o caminho SEM API, e por que o DeepSeek não serve

🔵 Perguntas dele, nesta ordem: *"se não me engano, temos uma API google dentro
da VPS nao temos? ela serviria?"* · *"veja do deepseek e teste para ver quanto
custaria"* · *"ainda acho que é possivel fazer isso sem API, talvez botões que
abrem no browser da pessoa e a rota pronta e pegue o KM"*.

#### 1. O que de Google existe no nosso ecossistema, medido

| Onde | O quê | Serve para rotas? |
|---|---|---|
| `movizap_painel/.env` · `fpsl_weso/.env` | **OAuth**: client id + secret, escopos `gmail.modify`, `gmail.send`, `calendar.readonly` | **não** — é credencial de "agir em nome de uma pessoa", não chave de API |
| `movizap_painel/.google_sa.json` | **conta de serviço** `movizap-e-mail@movisat-movizap...`, projeto **`movisat-movizap`**, usada pela delegação do Gmail | não como está |

🚨 **A boa notícia está no `project_id`:** existe um projeto Google **nosso**
(`movisat-movizap`). Habilitar a Routes API é tarefa de console **nesse
projeto** — não conta nova, não organização nova.

⚠️ E a chave de IA que havia na VPS era do **imagohub**, que **não faz parte
deste ecossistema** (dito por ele). Mesmo que servisse, compartilhar chave entre
dois produtos é chave que não se pode rotacionar sem derrubar o outro — a mesma
razão escrita no `config.py` para a chave de LLM do MoviZap ser própria.

#### 2. O DeepSeek: custa quase nada, e é por isso que a tentação existe

Medido em 26/10, três voltas com temperatura 0, e um teste de falsificação:

| caso | resposta |
|---|---|
| dois endereços reais, mesma cidade | **`4,3`** — estável nas três voltas |
| rua **inexistente** | recusou: *"o endereço de destino é inexistente"* |
| mesmo endereço nos dois lados | `0,0` |
| par de ~100 km (outra cidade) | **recusou**: *"Não tenho acesso a um roteador de mapas em tempo real"* |

**Custo: ~98 tokens de entrada + 3 de saída por consulta** — praticamente nada.
⚠️ O preço em reais sai do painel da conta, não da minha memória (`M5`).

🚨 **E ele se comportou melhor do que eu previa** — eu esperava número
inventado para a rua falsa, e ele recusou. Mas a conclusão é a mesma, e vem do
próprio modelo: ele **não tem mapa**. Responde o trajeto curto e recusa o
longo, e **campo de dinheiro que às vezes responde e às vezes recusa é pior que
campo manual**, porque ninguém sabe qual das duas aconteceu.

#### 3. A ideia dele é a certa, e virou o caminho PRINCIPAL

**Botão "Ver a rota no Google"**, que abre o Maps na aba nova **com os dois
endereços já preenchidos** (`/maps/dir/?api=1&origin=…&destination=…&travelmode=driving`
— o esquema público "Maps URLs", **sem chave**).

Por que é melhor que a API, e não só mais barato:
- **custa zero** e não depende de chave, projeto habilitado nem faturamento;
- o número sai da **mesma fonte que ele já confere à mão** — não há divergência
  entre "o que o sistema diz" e "o que o Google diz";
- o número que vai ao orçamento é **lido por uma pessoa**. Para campo de
  dinheiro, isso é vantagem, não limitação.

O que o link resolve é o trabalho real: hoje ele digita os dois endereços no
Google; agora chega lá com os dois prontos e só lê o km.

⚠️ **O botão de "Calcular aqui" ficou DEPOIS do link**, e só aparece com chave:
o link é o que funciona sempre. E o campo avisa que **o Google mostra a ida** —
para ida e volta, dobra.

🚨 **Um defeito meu, achado pelo teste:** `comoTexto` anexa `"Brasil"` sempre,
então com os campos em branco ela devolvia `"Brasil"` — texto não vazio — e o
link nascia válido, abrindo uma rota **de um país para ele mesmo**. A régua
passou a ser **conteúdo útil** (rua ou cidade nos dois lados), não "o texto não
está vazio".

⚠️ **O formato do link não foi conferido por mim num navegador** (`M5`): é o
esquema documentado do Google, e **um clique dele prova** — de graça.

---

## 26/10 — A pasta de coleta das gravações: diagnóstico e canal de volta (bloco D)

🔵 *"veja se da para atualizar do lado de ca para os computadores o local de
coleta das ligações gravadas, por exemplo, da claudia está em: REC da Claudia
diz sem comunicação · Caminho de busca dela é: user, lenovo, one drive,
backups, área de trabalho"*. E o desenho que ele mandou depois: *"primeiro a
correção do .exe e que permita inserir mais endereços por aqui ou buscar pelo
nome da pasta, pedindo permissão ao instalar"*.

### 🚨 O que estava errado, medido

1. **A pasta era 100% derivada do `MicroSIP.ini`** — e, com `recordingPath`
   vazio, o agente **chutava** `GetFolderPath('Desktop')\Recordings`. O próprio
   comentário do código dizia que era *"HIPOTESE a medir no PC da Claudia"*:
   **com OneDrive, a Área de Trabalho muda de lugar.**
2. **O batimento era só de ida.** Devolvia `{ok, ramal, servidor_em}` e o
   agente **descartava a resposta** (`[void](Batimento …)`). Não havia canal
   nenhum da VPS para o PC.
3. **O aviso não dizia ONDE procurou.** *"pasta de gravacoes ainda nao existe"*,
   sem o caminho — e é por isso que era impossível ver pelo painel que o
   caminho calculado estava errado.
4. **6 dos 7 PCs** com `gravacao automatica desligada`.

### Migração 078 — três colunas de diagnóstico e uma de instrução

`agente_ligacao.pasta` · `pasta_origem` (CHECK com lista fechada) ·
`auto_gravacao` · `pastas_extra text[]`.

🚨 **O diagnóstico vem ANTES do canal de volta, e a ordem é o desenho:** sem
saber onde o agente procurou, mandar um caminho novo é adivinhar duas vezes.

⚠️ **`pasta_origem` é COMO a pasta foi decidida**, não frase livre: `vps` ·
`escolhida` · `ini` · `relativa` · `busca` · `palpite`. Lista fechada porque a
tela explica cada caso em texto — frase livre viraria 7 variações do mesmo
recado.

### O backend

- `ligacoes.batimento` aceita os três campos de diagnóstico e **devolve
  `config.pastas`**.
- ⚠️ **Campo novo é OPCIONAL, e vai continuar:** os 7 PCs rodam o `0.4` e não
  sabem mandar nada disso. Exigi-los derrubaria a coleta inteira para ganhar um
  diagnóstico. E `COALESCE`: batimento sem os campos **não apaga** o que a
  passada boa gravou.
- ⚠️ `pasta_origem` fora da lista vira **nulo**, não erro: o CHECK recusaria, e
  um agente com versão nova demais não pode fazer o batimento falhar — perder a
  gravação é pior que perder o rótulo.
- `PUT /api/ligacoes/agentes/{agente_id}/pastas` — 🚨 **só owner**, e não é excesso:
  este campo manda um programa no computador de outra pessoa ler uma pasta e
  **subir o conteúdo**. A `LIG_1.1` é `atendimento` (aberta a todo atendente,
  decisão dele de 15/10), e *"todo atendente vê a aba"* não pode virar *"todo
  atendente aponta o agente do colega para onde quiser"*. Ver continua aberto;
  escrever, não.
- A resposta diz **`obedece`**: o `0.4` descarta a resposta do batimento, e
  gravar deixando a pessoa achar que resolveu seria a tela mentindo.

🚨 **E o REC passou a preferir o dado explícito.** Até hoje *"ligado"* era
deduzido da **ausência** de um aviso de texto — dedução que quebra de dois
jeitos: muda a frase do agente e ela inverte; chega aviso novo sobre outra
coisa e o REC "desliga" sozinho. Com `auto_gravacao` vindo do PC não há o que
deduzir. ⚠️ O terceiro estado fica: nulo em quem **já falou** é **agente
velho**, não "desligado".

### 🚨 Um defeito que estava lá antes de hoje, consertado de passagem

Existem **duas** `BatimentoEntrada` — uma em `app_ligacoes.py` (a porta 8010,
que o agente usa) e outra em `main.py` (o painel). **A do painel não tinha
`aviso`**, e a chamada descartava `aviso` e `ip`. Um PC que caísse nessa rota
perderia exatamente o campo que carrega *"gravacao automatica desligada"* e
*"pasta de gravacoes ainda nao existe"* — os dois avisos que o vigia das
08:10/18:10 lê, e que originaram este bloco. O alerta chegaria vazio e ninguém
saberia por quê.

⚠️ **A duplicação fica**, e é escolha: unificá-la pede importar o modelo de um
módulo no outro, e `app_ligacoes` existe justamente para **não** depender do
painel (tem de servir com o painel fora do ar — é a razão da porta 8010). Os
dois foram igualados campo a campo, e está escrito que são dois.

### A tela (`LIG_1.1`)

Na faixa de cobertura, por linha: o **caminho** observado e **como** foi
decidido, com a explicação de cada origem em texto. 🚨 Quando o agente não
informa, a tela escreve **"agente antigo"** — e **não "sem pasta"**: o PC pode
estar coletando perfeitamente e só não saber contar onde. É o estado dos 7 em
26/10. Origem `palpite` sai em vermelho, nomeando o OneDrive.

E, **só para o owner**, o campo dos caminhos — que **diz** que só vale a partir
do `0.7`.

### O agente `0.7`

**A ordem de precedência**, e o palpite **saiu**:

| # | fonte | origem |
|---|---|---|
| 1 | o que a **VPS** mandou | `vps` |
| 2 | a escolha confirmada na **instalação** | `escolhida` |
| 3 | `recordingPath` do `.ini` | `ini` / `relativa` |
| 4 | **busca pelo nome** da pasta | `busca` |
| — | ~~chute da Área de Trabalho~~ | **removido** |

🚨 **As travas moram NO PC, não na VPS** — e isto é o oposto do padrão da casa
(*"quem barra é o backend"*), de propósito: o backend do risco, aqui, é o
agente. Um agente que confia na VPS para dizer o que é seguro é um agente que
obedece a VPS invadida. Provado no PC dele, seis casos:

| caminho | resultado |
|---|---|
| `C:\Users\Lenovo\Desktop\Recordings` | aceita |
| `%USERPROFILE%\Recordings` | aceita |
| `C:\Windows\System32` | **recusa** |
| `C:\Users\Outra\Desktop` | **recusa** |
| `\\servidor\compartilhada\audio` | **recusa** (unidade de rede) |
| `C:\Users\Lenovo\..\Outra\x` | **recusa** (travessia) |

A busca por nome, rodada no PC dele, achou `C:\Users\Lenovo\Desktop\Recordings`
— e as raízes permitidas incluem o OneDrive dele, que é o que resolve o caso da
Claudia **sem ninguém descobrir o caminho dela antes**.

**O instalador pergunta** (🔵 *"pedindo permissão ao instalar"*): mostra o que
achou, aceita outro caminho, e grava a escolha no `config.json` — **no mesmo
`Set-Content` da chave**, porque dois momentos de escrita daquele arquivo são
dois jeitos de perder o alistamento. ⚠️ Sem ninguém na frente (instalação
silenciosa), **não inventa escolha**.

🚨 **E é consentimento de verdade**, não formalidade: a partir do `0.7` o agente
**procura** pastas dentro do perfil do usuário e **sobe** áudio. Quem usa o PC
tem de ver isso escrito e concordar — não descobrir depois.

### ⚠️ Duas armadilhas de codificação, uma delas minha

1. **O `.ps1` não tem BOM, e o PS 5.1 lê arquivo sem BOM como ANSI.** Emoji
   dentro de **string** virou bytes que quebraram o terminador — aconteceu no
   meu script de prova. Em **comentário** é inofensivo, e é por isso que o
   agente passou. 🚨 **E eu havia validado com o decodificador errado:** usei
   `ReadAllText` (que detecta UTF-8), não o leitor do PowerShell. A validação
   certa é `Parser::ParseFile`, que é o mesmo leitor do `powershell -File` — os
   dois arquivos passam por ele.
2. **O Python no Windows converteu o arquivo inteiro para CRLF** (1.097 linhas).
   O original era LF. Restaurado: um diff em que **toda** linha mudou esconde a
   mudança real de quem for revisar — e este arquivo vai para 7 PCs.

### O `.exe`

| | 0.6 (19/10, nunca circulou) | **0.7 (26/10)** |
|---|---|---|
| bytes | 81.408 | **93.184** |
| sha256 | `9a0b5899c3fbfc4c…` | **`775586093355c9ce…`** |
| versão no Windows | 0.6.0.0 | **0.7.0.0** |

⚠️ **O assembly tinha a versão cravada à parte**: a primeira compilação saiu
`v0.6.0.0` carregando scripts `0.7`, e o Windows (e o "Programas e Recursos")
afirmaria 0.6. Corrigido nos dois `.cs`.

### 🔴 Falta

1. 🔴 **Instalar, nas etapas que ele decidiu:** PC dele (controle) → **Claudia**
   (é onde a busca por nome se prova, com OneDrive) → os 4 que estão falando →
   e **Ludmila e Rodrigo só depois de descobrir por que estão mudos desde
   22/10** — mandar instalador para quem não responde é repetir o que matou o
   0.5 e o 0.6.
2. ⚠️ **O que este bloco NÃO conserta: a gravação desligada.** Pasta certa com
   `autoRecording=0` continua sem gravar, e são 6 dos 7. Escrever
   `autoRecording=1` no `.ini` **não é confiável com o MicroSIP aberto**
   (medido em 16/10: ele regrava o arquivo da memória). As três saídas seguem
   não decididas por ele desde então.

---

---

## 26/10 — AUDITORIA FINAL DA SPRINT: o que ficou, e o gêmeo que ela achou

🔵 Pedido dele no fim do dia: *"depois documente tudo nos .md corretos com o que
ja foi feito e veja o que faltou do plano"*.

🚨 **Medida, não relida.** A regra dele de 19/10 — *"tem demandas aqui que ja
foram passadas e ainda permanece, verifique antes de propor demandas"* — vale
para a própria auditoria: cada item foi conferido contra o **código, o banco ou
o binário**, nunca contra a lista de tarefas. O script está em
`/tmp/auditar_sprint_2610.py` (38 itens).

### 🔴 O que ela achou: eu havia consertado UM de DOIS

O `window.confirm` do rascunho — *"esta conversa já tem texto não enviado"* —
existia em **dois** arquivos: a `ATD_7.1` e o `ModalAgendar`. Consertei o da
`ATD_7.1`, rodei `grep` **no arquivo que estava olhando**, e escrevi no controle
da sprint que os diálogos do navegador tinham saído.

⚠️ **A lição não é "faltou atenção":** é que varredura por arquivo prova coisa
sobre **arquivo**. A mesma pergunta existia nos dois lugares porque o mecanismo
(o rascunho por conversa, do Bloco 7) é usado por **duas telas**. E o gêmeo
tinha o mesmo defeito do original: perguntava *"substituir?"* **sem mostrar o
texto** — quem decidia decidia às cegas sobre o que outra pessoa digitou.

**Corrigido**, e agora há um teste que varre as **quatro peças** do agendamento
por **lista nominal** (`M11`): `ModalAgendar`, `Agendamentos`, `CalendarioMes` e
`ModalKm`, nenhuma usando `confirm`, `prompt` ou `alert`. É essa lista que tem
de crescer quando nascer tela nova.

⚠️ **E não há teste de exercício do gêmeo**, por escolha: as fixtures vivem
dentro de outro `describe`, e o comportamento *"mostra o texto que seria
perdido"* já está provado em 4 testes do gêmeo da `ATD_7.1` — o mesmo caminho de
código. Duplicar mal o mesmo teste é pior que não duplicar: teste que precisa de
remendo para rodar é teste que alguém afrouxa na primeira vez que incomoda.

### ⚠️ Cinco falsos vermelhos, todos meus, todos do mesmo jeito

Ao longo do dia, **cinco** guarda-corpos e asserções minhas reprovaram código
**certo**, sempre por medir **menção** em vez de **uso**:

| onde | o padrão acusou | era |
|---|---|---|
| guarda do `window.prompt` | a palavra no comentário | o comentário que explica por que ele saiu |
| `calendario_2610` | `/marca\|ponto/` | a prop `marcarPassado` |
| `calendario_2610` | a palavra "agendamento" | o comentário que diz que ele não sabe de agendamento |
| `teste_pasta_agente` | `"sem pasta"` | o comentário que diz para **não** escrever isso |
| auditoria da sprint | o rótulo antigo | o comentário que explica o encurtamento |

🚨 **A regra que sai disso:** asserção sobre ausência mede a **chamada** ou o
**uso** (`window.confirm(`, o rótulo entre aspas), nunca a palavra. E, em
arquivo `.vue`, mede o `<template>` **sem comentários** — e cortado no
**último** `</template>`, porque `<template v-if>` existe dentro dele (isso
custou outro vermelho).

### O que FICOU no ar, por bloco

| bloco | estado |
|---|---|
| **A** — aba Orçamentos (`ORC_1.1`) | ✅ no ar, **validado por ele** (*"orçamento ja aparece"*) |
| **B** — layout e texto do agendamento | ✅ no ar: quadro monoespaçado, trava com nome, calendário único, zero diálogo do navegador |
| **C** — calculadora de KM | ✅ no ar, com o **link do Google** (sem API) como caminho principal |
| **D** — pasta de coleta | ✅ lado da VPS no ar + `.exe` **0.7** compilado |
| **E** — play da jornada e pausa Almoço | 🔴 **não começado** |
| **F** — ferramentas de grupo | 🔴 **não começado** |

**Suítes:** de **1746 Python · 440 JS** no começo do dia para **1833 · 502**.
**Migrações:** 076 → **078**.

### 🔴 O QUE FALTA, nomeado

**Dele, e só dele:**
1. **Validar no navegador** (`M9`) — ele pediu para deixar para depois da
   entrega: receber uma mensagem de agendamento **no celular** (o quadro
   monoespaçado só se prova ali), fechar o modal para ver *"Cancelar o
   agendamento / Continuar"*, clicar uma vez no **"Ver a rota no Google"**, e
   abrir a aba de Orçamentos.
2. **Criar a chave da Routes API** no projeto `movisat-movizap` — 🟡 **opcional
   agora**: com o link, o fluxo de KM está completo.
3. **Instalar o agente `0.7`** nas etapas que ele decidiu: PC dele → Claudia →
   os 4 que falam → **Ludmila e Rodrigo só depois de descobrir por que estão
   mudos desde 22/10**.
4. **A gravação desligada em 6 dos 7 PCs** — as três saídas seguem não
   decididas desde 16/10.

**Dos blocos não começados:**
5. **Bloco E (play da jornada)** — ✅ as decisões dele estão todas tomadas
   (*"sem play a régua não vale"*, quem não tem jornada escapa do portão), e
   duas pontas finas seguem com ele: play antes do turno e o teto de pausa.
   🚨 É o bloco de **maior risco**: mexe na régua de presença que 9 pessoas usam
   todo dia, e o curativo + a borda de início **têm de parar de agir** sem play.
6. **Bloco F (grupos)** — depende de **medir** se a Evolution dele expõe
   `leaveGroup`, e de **re-medir** o "22% dos participantes com nome", que não
   existe em arquivo nenhum do projeto (o banco diz 210 de 211).

**Meu, e não é dele:**
7. **`rotas._perguntar` está escrito e NÃO verificado ao vivo** — sem chave não
   dá para exercitar a API (`M5`). Isolado nessa função de propósito.
8. **A árvore do git tem 33 arquivos sem commit.**

---

## 28/10 — o AVISO DA NOTA INTERNA (`ATD_1.1` + `CFG_11.1`)

🔵 **Origem, duas frases dele:** *"verifique se as notas internas tbm estao gerando notificacoes
como mensagens novas no movizap, se nao tiver - proponha para que sejam tbm"* e, depois da proposta,
*"somente daqui para frente, pode ajustar notific para notas"*.

### O que foi medido ANTES de propor (e é por isso que a proposta existiu)

A nota interna **não avisava ninguém**, e não era "faltou ligar" — não existia o caminho:

1. O selo da conversa conta **só `direcao = 'entrada'`** (`conversas.py`, o LATERAL `nl`). Nota é
   `direcao = 'interna'` → **nunca entrava na conta**. Na base: `entrada` 23.233 · `interna` 840 ·
   `saida` 25.731.
2. O som e o balão saem do `decidirToque`, que lê `nao_lidas` de conversa **própria**. Como a nota não
   mexe em `nao_lidas`, **o som nunca tocou por nota**.
3. `nota_leitura` existe desde 15/10, mas é o **"visto por"**: recibo **depois** que a pessoa rolou a
   nota na tela (228 linhas). É o oposto de aviso.
4. O `@` da nota (21/10) avisa pelo chat interno e tem **ZERO uso** — 0 mensagens com o link
   `/atendimento/`.

**O tamanho do silêncio:** **310 notas internas** (fora os **530 eventos** do log de ações), em
**183 conversas**, por **7 pessoas**, a última no mesmo dia às 15:56 — uso diário. Delas, **65 em
conversa de outra pessoa** e **207 em conversa SEM DONO**. Avisos que saíram em toda a vida do
recurso: **zero**.

### O desenho, e as três decisões que ele carrega

| Decisão | Por quê |
|---|---|
| 🚨 **NÃO soma no selo do cliente.** Selo próprio, cor própria (âmbar × verde), ícone próprio, texto próprio no balão | Aquele número responde *"o cliente falou comigo"*. Somar nota ali faria a tela dizer que o cliente falou quando foi um colega — `M12` |
| 🚨 **Fila de toque SEPARADA** (`decidirToqueNota`), com teto de 4 **próprio** | O teto existe para *"não sumir a atenção"* do cliente (regra dele, 24/09). Nota de bastidor gastando o teto do cliente calaria justamente quem espera resposta. Travado por teste nos dois sentidos |
| 🚨 **Só daqui para frente** (`NOTIFICA_NOTA_DESDE = 2026-10-28 19:20 UTC`) | Ordem dele. Sem o corte, as 310 notas existentes virariam **135 avisos para 8 pessoas** no primeiro ciclo de 8 s depois do deploy — medido rodando a régua com o corte desligado |

### Quem é avisado — a régua, nesta ordem de `OR`

**o dono da conversa** · **quem é participante ativo** (convidado e não saiu) · **quem já escreveu
nota naquela conversa**. Nunca o autor da própria nota.

🚨 **O terceiro caso não é enfeite, e é ele que salva o recurso:** com a régua do dono sozinha, só
**97** avisos sairiam, porque **207 das 310 notas estão em conversa sem dono**. Com os três,
**136 de 212** notas com autor conhecido têm destinatário (**204 avisos**). As outras **76** são nota
em conversa onde o autor é o único que já anotou e não há dono nem convidado — **e aí não há a quem
avisar**, o que é resposta, não falha.

⚠️ **O evento não avisa.** Dos 840 registros `tipo='nota'`, **530 são o log de ações** (`evento IS
NOT NULL`): transferiu, entrou, saiu. Avisar isso encheria o selo com o que a própria pessoa acabou
de fazer. O filtro é `evento IS NULL`, o mesmo que a prévia da conversa já usa desde 15/10.

### Como entrou, e o que NÃO foi tocado

- **Zero migração.** "Não vi" é a **ausência de linha em `nota_leitura`**, tabela que a tela já
  preenche sozinha. Mesmo caminho do `@` interno de 21/10, que também entrou sem migração.
- 🚨 **A consulta da lista (`conversas.listar`) NÃO foi tocada.** Ela é a mais quente do painel e tem
  disciplina de **ordem posicional de parâmetro**, com aviso no próprio código de que errar ali *"não
  dá erro de sintaxe — dá resultado errado, que é pior"*. O contador saiu em **consulta própria**
  (`notas_novas_para`), servida pela rota que já bate em toda tela de 8 em 8 s. O selo da linha lê o
  estado que o `Notificador` preenche.
- **O interruptor é por pessoa**, na `CFG_11.1`, no molde do aviso de solicitação (*"controle de
  notificações no 'minha conta' de cada usuário, igual as demais"*, 22/10). **Nasce ligado**, porque
  ele pediu o recurso — o oposto do atalho de teclado, que nasceu desligado porque ninguém pediu.
  Desligado, a rota devolve `notas: []`: o selo desaparece, o som não sai, e a nota continua na
  conversa.
- **Não mexeu** no selo do cliente, no chat interno, no `@` da nota nem na régua de toque da mensagem.

### Onde está

| Camada | Arquivo |
|---|---|
| a régua e o contador | `movizap/conversas.py` — `NOTIFICA_NOTA_DESDE`, `notas_novas_para()` |
| o interruptor | `movizap/preferencia.py` — `CHAVE_AVISO_NOTA`, `aviso_nota()`, `definir_aviso_nota()` |
| a rota | `movizap/main.py` — `notas` em `GET /api/eu/notificacoes` · `GET /api/eu/avisos` · `PUT /api/eu/aviso-nota` |
| o toque, puro | `frontend/src/util/regraToque.js` — `decidirToqueNota()` |
| o balão | `frontend/src/util/balao.js` — `mostrarBalaoNota()` |
| o estado | `frontend/src/estado/notificacoes.js` — `notas`, `notasPorConversa`, `notasNovas` |
| quem decide e toca | `frontend/src/componentes/Notificador.vue` |
| o selo na lista | `frontend/src/telas/CaixaDeEntrada.vue` — `notasDaConversa()` + `.conversa__selo--nota` |
| o interruptor na tela | `frontend/src/telas/Notificacoes.vue` |
| as travas | `tests/teste_aviso_nota.py` (12) · `frontend/src/aviso_nota_2810.teste.js` (10) |

## 29/10 — 🔵 O FORMATO NOVO do formulário público, começando pelo SUPORTE

🔵 Pedido dele, depois de abrir `forms.movisat.com.br/f/suporte`: *"ele ainda
não passou por aqueles ajustes de UX/UI e customização, certo? igual outros,
ajuste ele no novo formato 'etapas, logo, cor, placas, etc'"*.

🚨 **"IGUAL OS OUTROS" NÃO EXISTIA.** O formato novo estava **desenhado e não
implementado** — o `Desktop\Formularios_Movisat_Design.md` (23/10) diz, na
terceira linha, *"nada aqui foi implementado"*, e o que havia no ar nos 15 era
a página de 22/10: um rolo único, tokens do painel, sem logo, sem máscara e
sem o `+`. O mockup dos quatro formulários é que existia. **Este é o
primeiro**, e com ele entra o motor que os outros 14 vão reusar — daí a demora
desta volta, e daí a próxima ser uma linha por formulário.

### O interruptor, e por que ele existe

`formulario.formato` (migração **079**) nasce **`classico` nos 15**, e só o
**SUPORTE** está em `novo`. Ligar o próximo é acrescentar o código a
`FORMATO_NOVO`, em `scripts/carregar_formularios.py`, e rodar a carga: **sem
migração e sem deploy**. 🚨 Nasce desligado porque o formato novo muda a tela
que *a internet* vê, e ele valida formulário por formulário no navegador —
tela nova em 15 lugares de uma vez é 15 lugares para descobrir um defeito.

### O que entrou, pelos blocos do plano de 23/10

| Bloco | O que está no ar |
|---|---|
| **1 — o `+`** | repetidor em campo `multiplo`: linha, `+ Adicionar outro` (com destaque, decisão dele), `×` **desabilitado na última linha**, e `multiple` no arquivo. 🚨 **Muda o formato do gravado:** um valor vira **lista**, e quem lê aceita os dois — a hora de fazer isso era agora, com **1 solicitação** na base |
| **3 — máscaras** | `formulario_campo.validacao`: CPF e CNPJ com **dígito verificador de verdade**, placa nos **dois padrões** (`ABC1234` e `ABC1D23`), telefone 10/11, e-mail, CEP. 🟡 O erro só aparece **depois de sair do campo** |
| **5 — etapas** | 4 etapas no Suporte, trilho rolável, `Voltar`/`Avançar`, e *"Etapa 2 de 4"* escrito |
| **6 — identidade** | **logo oficial, o arquivo dele**, publicada ao lado da página · base **`#021529`** · as 6 cores do catavento **só como código de etapa** · **tema claro único** · foco em **`#1B75BB`**, que não pode ser a base senão desaparece no botão escuro |

🚨 **O SUPORTE NÃO TEM NENHUMA `page`** — nos outros formulários as 15 `page`
do Bitrix *são* as etapas e nada se inventa. Aqui o agrupamento é **nosso**
(Contrato · Seus dados · A solicitação · Veículos e anexos), e por isso mora em
**dado** (`formulario.etapas`), onde ele revê sem mexer em código.

🚨 **A CARGA RECUSA ETAPA ERRADA DOS DOIS LADOS:** campo citado que não existe
**e pergunta que ficou fora de toda etapa**. O segundo é o perigoso — a
pergunta simplesmente não apareceria, e o formulário seguiria aceitando envio
com uma pergunta a menos. Tem teste próprio.

🚨 **O QUE VAI GRAVADO É A FORMA CANÔNICA**, sem pontuação e em maiúscula —
e quem manda nisso é a `validacao` do campo, não o `tipo`. **Esta frase mudou
de lado no fim do dia, e o motivo foi um achado dele** — ver o bloco do CNPJ
alfanumérico, no fim desta entrada.

### Os três pedidos dele na mesma tarde

1. 🔵 *"na primeira aba do formulário 'escolha...' não pode ser uma opção na
   caixa de seleção, apenas esmaecido no campo"* — o `option` virou
   `disabled hidden` e o campo fica esmaecido enquanto nada foi escolhido.
   ⚠️ **A opção continua existindo:** sem ela o navegador mostraria a primeira
   resposta real como se já estivesse escolhida, e a pessoa enviaria o que não
   leu. ⚠️ Vale para **os dois formatos** — é correção de leitura, não recurso
   do formato novo.
2. 🔵 *"ao colocar CPF CNPJ, ter botão de buscar pelo CNPJ para preenchimento
   automático da base do harmonit"* — botão **Buscar** no CNPJ, que preenche a
   **Empresa**.
   🚨 **A rota NÃO fala com o Harmonit**, e são duas razões: a página é
   **pública** (uma rota pública conversando com o ERP ao vivo é um caminho de
   fora para dentro dele) e a base **já está espelhada aqui** (`cliente`, 960
   linhas, pela `CFG_3.1`).
   🚨 **Devolve só o nome** — nem documento, nem id, nem e-mail. E mesmo assim
   é um oráculo (*"este CNPJ é cliente?"*): tem **teto de 20 consultas/hora por
   IP** e exige o **carimbo de abertura** da página.
   ⚠️ **8 dos 960 clientes têm 14 zeros no `documento`** — fachada da base, não
   CNPJ. Sem a guarda, quem digitasse zeros receberia o nome de uma empresa de
   verdade. ⚠️ E **10 pares compartilham documento**: a tela diz *"mais de um
   cadastro com este CNPJ"* em vez de escolher calada.
   ⚠️ **Só no CNPJ, não no CPF:** o CPF não tem para onde preencher — a ficha
   pede primeiro nome e sobrenome separados, e dividir o nome de alguém no
   palpite erra sobrenome composto.
3. 🔵 *"antes de enviar o formulário de suporte, caixa de diálogo para
   confirmação do operador se não tiver empresa vinculada"* — modal com
   **Continuar / Cancelar**.
   🚨 **Modal próprio, não `window.confirm`:** o `confirm` do navegador só tem
   *OK* e *Cancelar*, e em 21/10 ele pediu as palavras **cancelar/continuar**.
   Palavra no botão exige modal nosso. ⚠️ Pergunta **uma vez**: confirmado,
   envia.

### A régua que não mudou

🚨 **Quem recusa é o servidor.** Máscara, dígito verificador, aviso de etapa e
o modal são **mensagem que a pessoa lê** — `formularios.validar` continua sendo
a autoridade, e um POST cru sem etapa nenhuma é conferido igual. Segurar o
*Avançar* não é exceção a isso: é o que impede alguém de descobrir na última
etapa que faltou algo na primeira.

### Onde está

| Peça | Arquivo |
|---|---|
| a migração | `migracoes/079_formato_novo_do_formulario.sql` |
| o mapa (formato, etapas, máscaras) | `scripts/carregar_formularios.py` — `FORMATO_NOVO`, `ETAPAS`, `VALIDACOES` |
| a definição e a busca | `movizap/formularios.py` — `gravar_definicao`, `cliente_por_documento` |
| as rotas públicas | `movizap/main.py` — `_etapas_publicas`, `/api/publico/formulario/{slug}/cliente` |
| máscara e conferência | `frontend/src/util/validacao_campo.js` |
| o renderizador | `frontend/src/componentes/CamposDoFormulario.vue` |
| a página | `frontend/publico/FormularioPublico.vue` · `publico/identidade.css` · `publico/movisat_logo.png` |
| as travas | `tests/teste_formato_novo.py` (15) · `frontend/src/formulario_novo.teste.js` (23) |

**Suítes:** **1865 Python** · **540 JS**, as duas verdes.

### 🔴 O que falta — e é dele

1. **Validar no navegador e no celular** — `forms.movisat.com.br/f/suporte`.
   🚨 `M9`: em 21/10 ele tirou **sete apontamentos** com 1572 testes verdes.
2. **Mandar ligar os outros 14** (um a um ou de uma vez) — e, onde houver
   `page`, revisar se as etapas do Bitrix servem como estão.
3. **A Etapa 2 não existe ainda** — o botão na conversa do MoviZap, que traz o
   cliente vinculado já preenchido. O renderizador **já aceita** campo travado
   (`travados`, com o rótulo *"Veio do cadastro desta conversa"*), e é esse
   caminho que vai reusar o modal de "sem empresa vinculada". O que não existe
   é o botão.
4. **Decidir o `problemaId`** — sem ele o botão de criar OS não nasce, e sem OS
   o card não sai da coluna "Sem OS" do `PNL_1.1`.

### 🚨 O CNPJ ALFANUMÉRICO — achado dele, colando na tela

🔵 *"tentei colar WQ0P6GLD000108, deve permitir todos os formatos para CNPJ bem
como alfanuméricos, como os novos formatos"* · *"podem colar somente numero ou
. e - e / tbm"*.

🚨 **O defeito era meu, e era de suposição: eu tratei CNPJ como número.** Desde
2026 o CNPJ tem **12 posições alfanuméricas + 2 dígitos**, e o valor de cada
caractere na conta do DV é o **ASCII menos 48** — `0`–`9` dão o próprio número
e `A` dá 17, então o CNPJ antigo passa pela **mesma** conta. Fiz a verificação
à mão antes de mexer: **`WQ0P6GLD000108` tem DV `08` e a conta devolve `08`**.
É CNPJ **válido**, está na nossa base (Pastelaria Velasco) — e as **duas**
pontas o recusavam:

| Onde | Como recusava |
|---|---|
| a tela | regex de `\d` na máscara e no DV → o botão **Buscar ficava travado** |
| 🚨 **o servidor** | o campo CNPJ é `double` no Bitrix, e `float("WQ0P6GLD000108")` estoura → o envio responderia *"informe um número"* **num CNPJ correto** |

**O conserto, nos dois lados:**
- a **`validacao` do campo passou a valer mais que o `tipo`** — quando o campo
  diz qual documento é, é o documento que manda, não o tipo herdado do Bitrix;
- máscara **posicional** (`WQ.0P6.GLD/0001-08`), não "de número";
- DV pela regra nova, com a repetição total (`00000000000000`) ainda fora —
  ela passaria no módulo 11;
- **todos os formatos de colagem** dão o mesmo valor gravado: só dígitos, com
  ponto, com barra, com traço, com espaço, maiúsculo ou minúsculo;
- o **casamento da busca é canônico dos dois lados** — na base há documento com
  letra e a pontuação varia, então comparar texto cru perderia o cliente por
  causa de um ponto.

⚠️ **E um defeito meu que veio no mesmo pacote: a placa.** Eu canonizava o
campo *"Veículo e Placa — um por linha"*, então `SAVEIRO ABC1234` virava
`SAVEIROABC1234`. Agora a placa **não é reescrita**: a conferência **procura**
uma placa dentro do texto, e `SAVEIRO BRANCA` (sem placa) é que recebe o aviso.

⚠️ **Um teste mudou de lado**, e isso está escrito dentro dele: a primeira
versão provava que o servidor **recusava** documento mascarado. Agora prova que
ele **canoniza**. O servidor segue garantindo o **formato** (quantos
caracteres); o **dígito verificador** é frase na tela, e passar a recusar por DV
no servidor é mudança de régua — 🔴 decisão dele.

### 🔵 Os seis ajustes dele no Suporte, e a frota do cliente (29/10, 2ª volta)

Palavras dele, item por item:

| # | Pedido | Como ficou |
|---|---|---|
| 1 | *"na aba 2, somente 1 caixa para o nome já serve"* | **sai `sobrenome`**; `primeiro-nome` passa a *"Nome completo"* |
| 2 | *"no campo do telefone, deixar em fantasma o modelo de preenchimento `(00) 123456789`"* | `fantasma` no campo; o espaço e o traço a tela põe sozinha ao digitar |
| 3 | *"vamos mudar as opções do 'Tipo de solicitação', pois são do bitrix e não nos satisfazem mais"* | **4 opções, em ordem alfabética** |
| 4 | *"o assunto já é o próprio tipo de solicitação"* | **sai o campo `assunto`** |
| 5 | *"o campo detalhe a ocorrência pode ser um pouco mais alto"* | `linhas = 6` (o campo é `string` no Bitrix, era uma linha) |
| 6 | *"já podemos trazer no campo de veículo placa os veículos que ele tem ativo na Weso"* + *"ter um botão de 'meu veículo não está na lista'"* | frota marcável + o botão, com as palavras dele |

**As 4 opções novas** (`valor` nosso, não o id do Bitrix):
`backup` Acesso ao Backup de dados · `veiculo` Problemas com o veículo ·
`rastreamento` Problemas com rastreamento · `sugestao` Sugestão de melhoria.

🚨 **SAÍRAM 8 OPÇÕES DO BITRIX, e com elas morre uma pendência:** os **dois
"Backup"** (ativação e desativação) não tinham candidato em nenhum dos 24
problemas do Harmonit — era a pendência nº 2 da ponte. Viraram **uma**, "Acesso
ao Backup de dados". O sub-mapa do Suporte que estava em aberto passa a ser de
**4 linhas**, não de 12.

🚨 **TROCAR A LISTA É TROCAR O QUE O SERVIDOR ACEITA:** `1348` ("Problema de
software") deixou de existir, e um link antigo ou um POST guardado é **recusado**
em vez de gravar valor morto. Tem teste.

🚨 **O `nosso_nome` SAI DO RÓTULO, e essa é a armadilha silenciosa desta
volta.** Trocar o rótulo antes do cálculo renomearia o campo — *"Primeiro
Nome"* viraria `nome-completo` — e as tabelas `ETAPAS` e `VALIDACOES`, que
citam `primeiro-nome`, apontariam para um campo que não existe. O ajuste de
rótulo entra **depois**, e há teste para que não volte.

#### A frota: duas bases, e nenhuma responde sozinha

Ele lembrou certo — *"se não me engano temos uma rotina que roda isso"*. Mas a
WESO sozinha não serve, e isso estava medido desde 23/10:

| Base | Tem placa | Tem cliente | Tem apelido |
|---|---|---|---|
| **Harmonit** (`harmonit_veiculos`) | **9.114** | ✅ `clienteId` | ⚠️ só o modelo |
| **WESO** (`weso_equipamentos`) | **1.998** | 🚨 **não tem** | ✅ "SAVEIRO / BRUNO" |

O Harmonit diz **de quem** é a placa; estar na WESO é o que significa
**ativa** (é quem tem rastreador instalado); a WESO dá o **apelido**. A lista é
o **cruzamento**, e por isso nasceu no **FPSL** — é lá que as duas bases vivem.

- **FPSL:** `GET /api/os/placas-ativas?cliente_id=` (em `os_ponte.py`).
- **MoviZap:** `fpsl_ponte.placas_ativas()`, e as placas voltam **junto com a
  busca do CNPJ** — uma ida ao servidor, não duas.
- Medido ao vivo: cliente **886302** (MOTO HELP) → **77 placas** com apelido.
- ⚠️ A chave de placa é normalizada dos dois lados (maiúscula, sem espaço e sem
  traço): em 23/10 o cruzamento deu **95%**, e parte do que faltava era espaço
  no meio da placa.

🚨 **LISTA VAZIA E PONTE FORA DO AR SÃO COISAS DIFERENTES**, e a tela diz qual
é: *"não consegui consultar seus veículos agora"* ≠ *"não encontrei veículo
ativo neste cadastro"*. Nos dois casos sobra o campo de digitar — mas o que se
digita é **conferido**, ver a regra da placa no fim desta entrada.

⚠️ **Marcar e desmarcar não embaralha o que foi digitado à mão** — a conta é
por posição dentro das digitadas, e tem teste, porque esse é o tipo de defeito
que só aparece com o cliente preenchendo.

⚠️ **O que a resposta pública passou a conter:** o nome do cliente **e as
placas ativas dele**. Quem souber o CNPJ (que é público) vê a frota ativa. O
`harmonit_id` continua fora. 🔴 **Se isso não estiver bom, é uma linha para
restringir ao caminho autenticado** — ele pediu os dois caminhos
explicitamente (*"se for pelo movizap, já tem como trazer e se for manual, tbm
já tem a esse ponto"*), e fica registrado aqui para ele poder rever.

### 🚨 A REGRA DA PLACA — e um erro meu de método

🔵 **Ele, em uma linha:** *"só é possível abrir chamados para placas ativas na
weso. o match é basicamente de 100% mesmo. essa é a regra"*.
🚨 **E, logo depois:** *"a regra sempre foi essa, voce quem decidiu algo sem
perguntar e acabou fazendo trabalho atoa"*.

**Ele está certo, e o erro não foi de código, foi de método:** eu escrevi, em
três arquivos, que *"a lista sugere, nunca restringe"* e que *"lista nossa
incompleta não pode barrar chamado"*. **Ninguém me disse isso.** Eu inferi de
uma medição minha (95% de casamento) e tratei a inferência como decisão — numa
frente em que ele já havia dito *"primeiro proposta, depois ação"*. A regra do
negócio é dele; medição não vira regra sozinha.

⚠️ **E a medição que eu usei para me convencer estava grosseira.** Refeita em
29/10, normalizando a placa dos dois lados, nas 1.998 linhas da WESO:

| | quantas | o que são |
|---|---|---|
| casam com o Harmonit | **1.918** | frota com dono conhecido |
| **não são placa** | **50** | a coluna `placa` da WESO tem **chassi e número de série** (`9BM951104TB416686`, `292054068`) |
| placa que o Harmonit não tem | **30** | placa de verdade, sem `clienteId` para cruzar |

Entre as que **são** placa: **1.918 de 1.948 = 98,5%**. Os 80 restantes são
**dado sujo de um lado**, não cliente de fora — e é isso que torna verdadeira a
frase dele sobre "basicamente 100%". O meu *"1 em 20 vai digitar"* não batia com
o dado.

**Como a regra ficou implementada:**
- a rota de envio **recusa** placa que não está ativa na WESO, com frase que diz
  o que fazer: *"Só conseguimos abrir chamado para veículo com rastreador ativo
  [...] Confira a placa ou fale com a Movisat pelo WhatsApp"*. ⚠️ *"Placa não
  permitida"* deixaria a pessoa sem saída — ela não sabe o que é a WESO;
- a tela **avisa ao sair do campo**, para ninguém preencher tudo e tomar a
  recusa no fim — mas quem recusa continua sendo o servidor;
- quem responde *"ativa?"* é a **WESO sozinha** (`POST
  /api/os/placas-ativas/conferir`), **sem o Harmonit**: a outra rota cruza as
  duas para saber **de quem** é a placa, e exigir isso aqui recusaria as 30
  órfãs — que, pela regra dele, podem abrir chamado;
- 🚨 **ponte fora do ar DEIXA PASSAR, marcado** (`placas_conferidas = false`,
  migração **081**). Recusar o chamado por indisponibilidade nossa transformaria
  o nosso problema no problema do cliente, e ele não tem como consertar;
- ⚠️ **o botão *"Meu veículo não está na lista"* continua**, com papel novo: é
  o caminho das 30 órfãs e de quem não foi identificado pelo CNPJ. O que se
  digita ali é **conferido**, não aceito.

🔴 **O que fica para ele decidir:** os **50 registros cujo campo `placa` tem
chassi**. Se o veículo de um desses clientes precisar de chamado, a placa não
vai constar como ativa e a rota vai recusar — a saída é limpar a WESO ou abrir
uma exceção. **Não inventei a exceção**; está aqui como pergunta.

#### 🔵 A pergunta dele sobre a Etapa 2, respondida

*"Se já tiver sido pego do Movizap, pela conversa que vamos criar o botão
ainda, essas 2 já virão preenchidas com os dados do cliente vinculado — só
valide rapidamente se satisfaz"*.

**Satisfaz, e as peças existem:** o renderizador já aceita `travados` (campo
preenchido e não editável, com o rótulo *"Veio do cadastro desta conversa"*),
e a conversa já tem `cliente_id`/`contato_id` — é o mesmo vínculo que
`formularios.registrar` grava na solicitação. O que **falta é o botão na
conversa**, que é a Etapa 2 e não existe ainda.
⚠️ **Um detalhe a decidir quando ela nascer:** o contato da conversa tem
**nome e telefone**, mas **e-mail é do cliente, não do contato** — então o
e-mail pode vir vazio mesmo com cliente vinculado, e aí o campo não pode
nascer travado. 🔴 Decisão dele na hora.

**Suítes depois desta volta:** **1874 Python** · **550 JS** · **46** na ponte
do FPSL.

### 🔵 AS 17 SITUAÇÕES DA OS, e o painel ajustado a elas (29/10, 3ª volta)

🔵 Ele mandou a lista e disse *"as situações já estão na Ordem"* — e a ordem é o
**fluxo da operação**, que passou a ser a ordem das colunas.

**O catálogo do Harmonit foi ajustado para as 17**
(`fpsl_weso/ajustar_situacoes_os.py`): **11 renomeadas, 6 criadas, nenhuma
excluída, nenhuma sobrando**.

| # | id | Situação | o que foi |
|---|---|---|---|
| 1 | **38** | Novo Solicitação 1ª | era *Nova sollicitação* (280 OS) |
| 2 | **16487** | Pendente de ação da Movisat | 🆕 |
| 3 | **251** | Configurar equipamentos e Sistemas | era *Configuração* |
| 4 | **16488** | Entrega de materiais prontos | 🆕 |
| 5 | **677** | Enviar por correio/transportadora | era *Envio dos Equipamentos* (4 OS) |
| 6 | **15747** | Aguardando recebimento via correio/transportadora | era *Aguardando Chegada do Fornecedor* |
| 7 | **15797** | Rescisão Aguardando Aviso Prévio | era *Aguardando aviso prévio* |
| 8 | **890** | Agendar serviço | era *Agendamento* (5 OS) |
| 9 | **16489** | Confirmação agendamento | 🆕 |
| 10 | **1316** | Serviço Agendado | igual (17 OS) |
| 11 | **15696** | Aguardando devolução de equipamento | era *Aguardando Devolução do Equipamento* |
| 12 | **16490** | Analise de Equipamentos Retornados | 🆕 |
| 13 | **15694** | Atendimento finalizado | era *Serviço Realizado* (19 OS) |
| 14 | **16491** | Não atendido | 🆕 |
| 15 | **15746** | Financeiro | igual (99 OS) |
| 16 | **15695** | Pós venda | era *Pós Venda* |
| 17 | **16492** | Contratual | 🆕 |

🚨 **RENOMEAR NÃO MEXE EM OS NENHUMA:** a OS guarda o `situacaoId` (número),
nunca o nome. As 424 OS que estão nessas situações seguem onde estavam.
🚨 **E NADA FOI EXCLUÍDO**, de propósito: excluir uma situação com OS pendurada
deixaria OS apontando para id inexistente. O que ficar fora das 17 apenas deixa
de ser coluna.

🔵 **As duas escolhas que eram dele, e que eu perguntei em vez de supor:**
- a **677** (4 OS) é *"Enviar por correio/transportadora"*, e *"Entrega de
  materiais prontos"* nasceu nova;
- a **15694** (19 OS) virou *"Atendimento finalizado"*. 🚨 **Ela é a porta do
  Painel Financeiro do FPSL** — a rotina de conferência dispara nesse id. O
  **id não mudou**, então o FPSL segue funcionando; o que mudou é o nome que a
  operação lê. ⚠️ O `docs/fpsl/30_Painel_Financeiro.md` ainda cita *"15694
  Serviço Realizado"*: fica como pendência de texto, não de código.

#### O painel: 17 colunas e mais nada

🔵 *"qualquer aba fora dessas não deve estar no painel"* — **saíram "Sem OS" e
"Sem situação"**, e o motivo de cada uma caiu no mesmo dia:
- **"Sem OS"** existia porque a OS nascia **por botão** (decisão de 23/10). Ele
  mudou: *"todo chamado de suporte abrirá uma OS"*, **automático no envio**;
- **"Sem situação"** existia pelas 164 OS com `situacao_id` 0 ou nulo. ⚠️ Aquelas
  são OS de **outras origens**, não solicitações deste painel.

🔵 *"os comentários tbm devem sumir dali"* — saíram os três textos: o aviso de
que mover não existe, a lista de formulários com a contagem de campos, e o
cartão de *"nenhuma solicitação chegou ainda"*. ⚠️ **O comportamento não
mudou:** `pode_mover` segue falso e não há gesto de arrastar.

🚨 **MAS NADA SOME DA TELA EM SILÊNCIO** (`M12`). Solicitação sem OS (a escrita
no Harmonit falhou) ou com situação fora das 17 não cabe em coluna nenhuma —
então o quadro devolve `fora_do_quadro` e a tela escreve **uma linha**, com o
número cru da situação desconhecida. **Com zero, não escreve nada** — hoje o
painel fica limpo, que é o que ele pediu.

⚠️ **E nenhuma coluna é fixa agora:** as duas que nunca colapsavam eram
justamente as que saíram. Vazia nasce colapsada, com o contador à vista.

⚠️ **Correção de um número meu:** eu disse nesta sessão que a única solicitação
da base (a **39**, de teste) era do **Suporte**. Ela é do **CES** — portanto de
*Pós venda*, e nunca apareceu neste painel. O painel da Operação está em zero
desde que nasceu.

#### 🔴 O que falta — a OS que o chamado abre

Ele definiu tudo, e **nada disso está implementado ainda**:

| Campo | Valor |
|---|---|
| `tipoId` | **1783** Solicitação de Cliente (de dentro do MoviZap) · **1782** Demanda Interna (link público) |
| `problemaId` | **12760 ANÁLISE OPERACIONAL** ✅ já existe no catálogo — não precisa criar |
| `situacaoId` | **38** Novo Solicitação 1ª |
| `produtoServicoId` | **670990** ABERTURA DE OS |
| `descricaoDetalhada` | a observação do formulário |
| quantas OS | 🚨 **uma por placa, por cliente** |

🚨 **DUAS DECISÕES DELE MUDARAM AS DE 23/10, e ele confirmou as duas quando eu
perguntei:**
1. **uma OS por placa**, não mais *"somente 1 OS para análise"* por envio;
2. **criação automática no envio**, não mais por botão.

⚠️ **O que a mudança 2 traz, e está registrado porque não é hipótese:** o
formulário é **público**. A isca invisível, o tempo mínimo de abertura, o teto
de 5 envios/hora por IP e a conta de somar continuam sendo as únicas camadas
entre a internet e a criação de OS no ERP — antes elas protegiam uma linha no
banco; agora protegem o ERP.

🔴 **Falta construir:** a rota de **criar OS** na ponte do FPSL
(`SalvarOrdemServico` com `id: 0`, pelo caminho provado do
`os_ponte._corpo_de_escrita`), a chamada dela no envio do formulário, e o
desenho do **card** — que ele pediu que fosse *"um resumo de consulta super
rápido para a OS que foi aberta junto com o chamado"*, e aceita mockup.

### 📘 O PLANO desta frente vive em `docs/16_Pipeline_da_Operacao.md`

🔵 Pedido dele no fim do dia: *"proponha o plano e documente ele certinho com o
que avançamos e com o que falta para continuar depois"*.

O arquivo novo tem: o que avançou em 29/10 (com as medições), as **12 decisões
dele** desta volta, os **6 blocos** na ordem de dependência (criar a OS · montar
os cards das OS que já existem · o tempo por etapa · mover o card · o card
aberto · o espelho da OS) e as **9 pendências dele**.

🚨 **Não duplicar a lista aqui nem no `Proximos_Passos`**: este arquivo é diário
(entrada datada não se reescreve) e o `Proximos_Passos` aponta para lá. O plano é
o único lugar onde o estado desta frente se mantém atualizado.

Três coisas que o plano registra e que não estavam escritas em lugar nenhum:

1. 🚨 **o Harmonit não registra a situação na linha do tempo**, só o `status` —
   medido em três OS (17043, 17045, 17046), 2 a 3 eventos cada. O tempo por
   etapa é nosso, carimbado na passagem;
2. 🚨 **não existe link por OS** no Harmonit web: `/Manager/OrdemServico`
   responde 200 e redireciona para `/Account/Login`, e a OS abre por postback —
   a URL não muda, como ele mesmo notou. É isso que justifica o espelho no card;
3. ⚠️ **`dataPrevisao` É a data de criação** (12 de 12 conferidas contra a linha
   do tempo, mesmo minuto) — **mas** a frente do aviso prévio, que ele desenhou
   em 23/10, vai movê-la em +90 dias. Então ela serve de data de criação **hoje**
   e deixa de servir no dia em que aquela frente entrar.

---

## 03/11 — O CARD DA LISTA: o selo e a hora foram para a COLUNA DA DIREITA

🔵 **Pedido dele, com a seta desenhada numa imagem do próprio card:** *"consegue puxar essas
informações mais pra direita e aumentar os caracteres do nome do contato"*. E antes de mexer:
*"valide certamente antes do ajuste"*.

### O que estava errado, medido antes de tocar em nada

O nome, o selo de não lidas e a hora dividiam **a mesma linha** dentro de `.conversa__topo`. A conta
de caixa por caixa, com a coluna da lista em **348 px**:

```
348  coluna da lista
−12  padding-right do item      −8  gap até o botão
−84  botão "Entrar"             −4  borda esquerda do card
−24  padding do card            −44 avatar      −12 gap do avatar
=160  .conversa__corpo
−8 gap  −22 selo  −8 gap  −33 hora   →  ~89 px para o NOME  ≈ 12 caracteres
```

🚨 **E a conta bate com o dado:** na imagem que ele mandou, *"Vitória Oliv…"* tem exatamente **12**
caracteres. **O nome nunca teve teto** — ele era espremido pelos vizinhos de linha.

| Medido na base em 03/11 (1.014 conversas) | |
|---|---|
| nomes que **cabem** hoje (≤12) | **323 · 31,9 %** |
| 🚨 nomes **cortados** hoje | **691 · 68,1 %** |
| mediana / média / p90 do tamanho | **14 / 15,8 / 26** |

⚠️ **E havia um agravante que a imagem não mostra:** a largura do botão varia — *"Entrar"*,
*"Assumir"*, *"Reabrir"* e **"Ir para a aberta"**, este último em **166 linhas (16,4 %)**. Como a
coluna do botão era elástica, **o nome mudava de tamanho a cada linha**, sobrando ~5 caracteres nas
linhas do botão comprido. Abaixo de 1.100 px (coluna de 300 px) isso vale para todas.

### O que entrou

**Uma coluna à direita do card** (`.conversas__direita`), com o selo de não lidas, o selo de nota e a
hora **empilhados acima do botão** — que é exatamente o espaço vazio que a seta dele apontava: o
botão é centralizado na vertical e o nome fica no topo, então aquela faixa não era usada por nada.

🚨 **A largura da coluna é FIXA (`flex: 0 0 100px`), e é ela que cumpre o pedido inteiro.** Com a
coluna travada, **toda** linha dá ao nome a mesma largura — **~144 px, cerca de 18-19 caracteres**.
O rótulo comprido quebra em duas linhas (`white-space: normal`) em vez de alargar a coluna.

| | antes | depois |
|---|---|---|
| largura do nome | ~89 px (e ~33 px nas 166 do botão comprido) | **~144 px, igual em toda linha** |
| caracteres | ~12 | **~18-19** |
| nomes inteiros na tela | 323 · **31,9 %** | **~748-773 · 73,8-76,2 %** |

🔵 **E a bolinha voltou à convenção:** na borda direita é onde o WhatsApp a põe. Não foi invenção
nova.

### O que se perde, dito

⚠️ **O selo e a hora deixam de ser área de clique da conversa.** Eles estavam dentro do
`<button class="conversa">` e agora estão fora — **botão dentro de botão é HTML inválido**, e o
próprio arquivo já avisava disso (o navegador desfaz o aninhamento e o clique de dentro passa a
abrir a conversa). O resto do card — avatar, nome, prévia, etiquetas — continua abrindo.

### O que a mudança não podia quebrar, e não quebrou

- 🚨 **A regra de reticências continua presa à LISTA** (`.conversa__topo .conversa__quem,`). Solta,
  ela recortava o botão "Ficha" do cabeçalho da conversa — o defeito de 14/10.
- 🚨 **O selo da nota viaja junto com o verde.** Separados na tela, a distinção de cor criada em
  28/10 (um é o cliente, outro é colega) fica ilegível.
- ⚠️ **O comentário do Notificador voltou.** Ele explica por que o número da nota **não** sai da
  consulta da lista — que é a mais quente do painel e tem ordem posicional de parâmetro. Eu o perdi
  ao mover o bloco; o teste agora prende o texto para não se perder de novo.

### Provas

**`frontend/src/card_direita_0311.teste.js` — 11 verificações.** Suíte JS inteira: **631 passaram,
0 falhas** (eram 620). Suíte Python inteira: **1.972 passaram, 1 pulado, 0 falhas** (rodada como `claude`, não root). Build feito (`M16`), e o bundle no ar traz
`.conversas__direita{flex:0 0 100px;…}`.

🚨 **O que nenhuma das 631 vê é a tela.** O jsdom não calcula largura nem recorte — é literalmente o
que falhou aqui antes. 🔴 **Falta dele: abrir a Caixa no computador e no celular.** Abaixo de 860 px
a lista ocupa a tela toda e a coluna nova não foi exercitada em aparelho nenhum.

## 04/11 — TÉCNICOS: a ficha, a tabela de preço e o credenciamento (`TEC_1.1`)

🔵 Pedido dele, inteiro: *"no Movizap, abaixo de 'orçamentos' vamos propor uma
tela CRUD dos tecnicos. Sabemos que o acesso de fato deles ao harmonit é feito
como usuario do sistema, então esses dados só vamos trazer mesmo. mas vamos,
nessa aba ter uma ficha de cada 1. como no formulario de credenciamento, veja
se ainda tem acesso ao link dele e proponha. Também ali que iremos colocar o
endereço fixo que aparecerá na tela de calculo de KM para cobrar dele ao fazer o
orçamento. Dentro vamos colocar uma tabela de preço por serviços que ele
oferece, padrão a todos (...) com campo de valor por serviço que será
atualizado na ficha de cada 1 manualmente. Dai o cadastro do tecnico e
validação dele passará por essa tela. Na ficha dele, quando o tipo for tecnico,
vamos poder vincular o cad do tecnico no cadastro dele igual fazemos das
empresas."*

### O formulário de credenciamento existe, e o link é este

`https://forms.movisat.com.br/f/credenciamento-tecnico` — código
`CREDENCIAMENTO`, procedência Bitrix **164**, **34 campos** (4 são página, logo
**30 perguntas**), em 5 blocos: Empresa · Responsável · Banco · Tabela de
serviços · Deslocamento. Medido em 04/11: **ativo**, com **0 solicitações
recebidas** — ninguém se credenciou ainda.

A ficha espelha esses blocos, com uma diferença medida e duas decisões dele.

### As cinco decisões dele (04/11)

| # | decisão |
|---|---|
| D1 | a lista de serviços é a **dele**, com `Substituição R.` = **Substituição Retirada** e `Substituição I.` = **Substituição Instalação**. São **10** |
| D2 | o valor por serviço é **CUSTO**: *"o que ele nos cobra"* |
| D3 | o formulário alimenta a tela, *"mas não de forma exclusiva. Ainda é permitido fazer a mão"* |
| D4 | *"Ler todo atendente, escrever owner e admin"* |
| D5 | *"o cadastro alimenta a memória, pode tirá-la. Caso mudem na hora só servirá para aquele orçamento. Os demais ja vem com o do cad"* |

### Os dez serviços, iguais para todos

Instalação · Retirada · Manutenção Local · Manutenção Troca · Substituição
Retirada · Substituição Instalação · Socorro · Laudo Técnico · Treinamento ·
Acompanhamento.

🚨 **O CATÁLOGO É DADO, NÃO CONSTANTE** (`servico_tecnico`): serviço novo entra
sem deploy, e desativar nunca apaga preço — o preço antigo continua explicando
os orçamentos antigos.

🚨 **VALOR NULO = NÃO OFERECE, E A FICHA ESCREVE ISSO.** `—` não pode parecer
zero, e **zero continua diferente de ausente**: serviço de cortesia é um fato.

🚨 **AS SEIS PERGUNTAS DE PREÇO DO FORMULÁRIO NÃO SÃO ESTES DEZ.** Ele pergunta
Instalação simples · Instalação com bloqueio · Manutenção/Correção ·
Substituição no mesmo veículo · Substituição entre veículos · Remoção. Ele
decidiu que os dez mandam, então o que chega **não vira preço sozinho**:
aparece na ficha como *"o que ele respondeu"*, para quem credencia digitar.
Reescrever o formulário para os dez é etapa à parte.

### O endereço fixo, e o que mudou no KM

🔵 D5. Até 04/11 a origem do cálculo era `tecnico_origem` (migração 077) —
**memória escrita pelo uso da calculadora**, e a própria migração avisava que
*"NÃO É CADASTRO"*. Agora:

- a origem vem da **ficha** (`tecnico_ficha.origem_do_tecnico`);
- editar no modal vale **só para aquele cálculo** — o cálculo **não grava** mais
  nada de volta;
- o retrato do que foi cobrado continua em `agendamento.origem_endereco` e
  `agendamento.km`, que existem desde a mesma 077;
- `rotas.origem_do_tecnico` e `rotas.lembrar_origem` **saíram**; a tabela
  `tecnico_origem` fica no banco, vazia e sem leitor, até a migração que a
  derruba — **com o OK dele**.

⚠️ `GET /api/rotas/origem` passou a devolver `tem_ficha` e `estado`: *"não tem
endereço cadastrado"* e *"a ficha está em branco"* são frases diferentes, e sem
isso a tela só saberia dizer a segunda.

### O vínculo com o Harmonit: nada novo foi escrito

*"esses dados só vamos trazer mesmo"* — e já existia desde 21/10. A ficha chama
`GET/PUT /api/contatos/{id}/tecnico-harmonit` e `GET /api/tecnicos-harmonit`,
as mesmas da gaveta da conversa. O que entra ali vira `manual`, e a varredura
diária nunca mais encosta. **Nenhuma rota desta tela escreve no Harmonit.**

### A validação

Três estados: `candidato` → `credenciado` ou `recusado`, com autor
(`estado_por`) e nota.

🚨 **CREDENCIAR EXIGE O MÍNIMO PARA SER USADO DEPOIS:** rua, cidade e pelo menos
um preço. Sem endereço não há cálculo de KM; sem preço não há orçamento — e
marcado como pronto assim, o técnico apareceria em dia numa tela e falharia na
outra. Não é régua sobre o negócio dele: é a recusa de dizer "pronto" sobre o
que as outras duas telas não conseguem usar.

⚠️ **RECUSAR NÃO APAGA A FICHA.** Mesmo CNPJ volta amanhã, e sem o registro
ninguém lembra por que saiu.

### A tela

Lista no molde da `Orcamentos.vue`, e a ficha é formulário **inline** (o padrão
da `Classificacoes.vue`), em oito blocos: Empresa · Responsável · Endereço fixo
· Banco · **Tabela de preço (os dez)** · Deslocamento · Técnico no Harmonit ·
Observação. No topo, os **credenciamentos recebidos** — e abrir um deles **não
grava nada**: preenche a ficha para conferir, e quem credencia salva.

⚠️ **TÉCNICO SEM FICHA APARECE NA LISTA.** Eram **303** contatos de técnico e
**0** fichas em 04/11: listar só os fichados abriria a tela vazia e pareceria
quebrada. Quem não tem ficha vem marcado, e é assim que se vê o trabalho que
falta.

### Onde está

| arquivo | o que |
|---|---|
| `migracoes/085_ficha_do_tecnico.sql` | `servico_tecnico` (os 10), `tecnico_ficha`, `tecnico_preco` |
| `movizap/tecnico_ficha.py` | a ficha, o catálogo, os preços, a validação e o de-para do formulário |
| `movizap/main.py` | as 9 rotas: ler sob `TEC_1.1`, escrever sob `TEC_1.2` |
| `movizap/telas.py` | a `TEC_1.1` e a `TEC_1.2` + o fallback `TEC` em `GRUPO_PELO_PREFIXO` |
| `movizap/rotas.py` | a memória da origem **saiu** daqui |
| `frontend/src/telas/Tecnicos.vue` | a tela |
| `tests/teste_tecnico_ficha.py` | 56 testes |

### O que falta — e é dele

1. **Abrir `/tecnicos` no navegador** e conferir os oito blocos da ficha.
2. **Credenciar o primeiro técnico de verdade** (hoje são 303 contatos e 0
   fichas) — é o uso que valida, não a suíte.
3. **Decidir se o custo entra no orçamento**: a linha `PAGAMENTO DE TECNICO`
   (`harmonit_id` 653939) já existe e poderia nascer com o valor da ficha,
   editável. É mudança numa tela que ele validou em 26/10, então vai separada.
4. **Decidir o `DROP TABLE tecnico_origem`** (migração seguinte).
5. **Decidir se o formulário de credenciamento passa a perguntar os dez
   serviços** em vez das seis perguntas atuais.

## 04/11, segunda volta — TÉCNICOS: a ficha saiu de dentro da lista

🔵 Os seis apontamentos dele, depois de ver a primeira versão:

1. *"não gosto desse modelo de quando clico em 'abrir ficha', ele cria uma
   pagina em cima da atual. fica feio, por isso indico o uso de modais para
   abrir um novo quadro, ou ir para outra tela objetiva só para isso. Com seta
   de voltar."*
2. *"o botão pode chamar 'Ficha' pois as vezes é só uma consulta aos dados dele"*
3. *"endereço puxando pelo CEP"*
4. *"Banco ajuste para dados de pagamento, pode ser TED, PIX, ou boleto, oopção
   por lista e campo com os dados"*
5. *"o campo de deslocamento ficou legal, mas layout está quebrado, da para
   aprimorar"*
6. *"o campo 'tecnico no hamronit não tem uso dentro da ficha do tecnico...' no
   lugar, exiba o usuario e a senha criada (...) de forma esttica, pois não ha
   edição, mas é bom saber"*

### 1 e 2 — a ficha é outra tela

`frontend/src/telas/FichaDoTecnico.vue`, rota **`/tecnicos/ficha/:contatoId`**,
com **seta de voltar** no topo. O botão da lista chama **Ficha** em todas as
linhas, com ficha ou sem.

**Escolhida a tela própria, não o modal:** a ficha tem oito blocos, e num modal
ela rolaria dentro de uma caixa, com duas barras de rolagem. A tela própria
também dá link direto para uma ficha.

⚠️ **A seta usa `router.back()` quando há história**, e cai em `/tecnicos` para
quem chegou por link direto: voltar para a primeira página de uma lista filtrada
seria perder o lugar de quem estava trabalhando.

🚨 **O CAMINHO TEM O SEGMENTO `ficha` de propósito.** `/tecnicos/:id` casaria a
palavra *"credenciar"* (a rota da `TEC_1.2`) como se fosse um id — o roteador
aceita, não reclama e escolhe sozinho.

⚠️ **A rota NÃO tem código de tela próprio:** `meta.codigo` é a própria
`TEC_1.1`, porque é a mesma tela em outro caminho. Código novo faria o
`teste_router` cobrar uma entrada em `telas.py` para algo que não é tela.

### 3 — o CEP, com as três respostas separadas

O campo de CEP preenche **rua, bairro, cidade e UF** no `blur` e também por um
botão **Buscar**. 🚨 E a tela distingue as **três** respostas que o backend já
dava: achou · *"este CEP não existe"* · *"não deu para conferir agora — preencha
à mão"*. Tratar as duas últimas como uma só faria a tela acusar de errado um CEP
certo que ela não conseguiu conferir.

⚠️ **O número nunca é preenchido** — o ViaCEP não sabe o número. É a mesma régua
do `ModalAgendar`.

### 4 — dados de pagamento, nos dois lados

Na ficha: **lista** (PIX · TED/depósito em conta · Boleto) e um **campo de
dados**. No banco, migração **086** (ver `docs/02`).

🚨 **E O FORMULÁRIO DE CREDENCIAMENTO MUDOU JUNTO** — *"ai amarra eles"*. Pelos
`AJUSTES` de `scripts/carregar_formularios.py`:

| campo | antes | agora |
|---|---|---|
| a página | `BANCO` | `DADOS DE PAGAMENTO` |
| a lista | "Titular da conta é pessoa Física ou Jurídica?", opções 5846/5848 | **"Forma de pagamento"**, opções `pix`/`ted`/`boleto` |
| o texto | "Banco" | **"Dados para pagamento (chave PIX, ou banco, agência e conta)"** |
| `agencia`, `conta` | perguntados | **fora** |

O formulário foi de **34 para 32 campos**. ⚠️ **O que isso custa, dito:** a
pergunta do titular PF/PJ deixou de existir e agência/conta saíram — quem paga
por TED escreve banco, agência e conta no campo de dados. Aceitável porque CNPJ
e CPF já são perguntados antes, e porque **nenhuma solicitação havia sido
recebida** (0 em 04/11): não há resposta antiga sem lugar.

🚨 **UM DEFEITO LATENTE ACHADO AO TROPEÇAR NELE.** O laço dos ajustes
(`movizap/formularios.py`) derivava o nome do campo com acumulador **vazio**,
enquanto a gravação deriva com o acumulador de verdade. Resultado: o campo que o
registro grava como `banco-2` só podia ser citado num ajuste como `banco` — que
é o nome da **página** "BANCO". Um ajuste de rótulo caía nos dois campos, e
citar o nome verdadeiro (o que `conferir_formularios.py --nomes` imprime) parava
a carga com *"ajuste citando campo que nao existe"*. Agora o ajuste casa pelos
**dois** nomes, o curto e o final, e o mais específico ganha. A trava que
acusou continua: ajuste que não casa para a carga.

### 5 — o deslocamento, consertado

⚠️ **A causa do layout quebrado, medida:** as três perguntas de sim/não eram
`label.linha` dentro da **mesma `.grade`** dos campos de texto, com
`align-items: end`. A caixa de seleção assentava na linha de base de um campo
que tem rótulo em cima, e cada uma parava numa altura diferente. Agora as
perguntas têm lista própria (`.perguntas`) e os campos têm a sua, com
`align-items: start` — campo com texto de ajuda embaixo deixou de empurrar o
vizinho.

### 6 — o acesso, no lugar do bloco do Harmonit

O bloco "Técnico no Harmonit" **saiu**: a busca e o vínculo continuam onde
sempre estiveram, na ficha da conversa. No lugar, um bloco **estático**
(`<dl>`, sem campo de edição) com **e-mail de acesso**, nome e código no
Harmonit.

🚨 **A SENHA NÃO É EXIBIDA PORQUE NÃO EXISTE EM LUGAR NENHUM QUE EU ALCANCE.**
Varri scripts, módulos e docs dos dois projetos, os docs do Harmonit, os planos
de sessões anteriores, o `Proximos_Passos`, as duas bases e os arquivos locais:
o único gerador de senha do projeto é o do **alistamento de ligações**, e ele
deriva do **ramal**. A API do Harmonit não devolve senha — e não deveria.
🔵 Decisão dele: *"é para estar na documentação que cadastrou eles no harmonit
(...) se não encontrar algo objetivamente, deixe só o e-mail de acesso mesmo"*.
A tela diz, em texto, que a senha não fica guardada aqui.

⚠️ **O e-mail vem da ponte do FPSL, e falha da ponte NÃO é "sem acesso".** A
rota devolve `email: null` com `email_motivo`, e a tela escreve *"não quer dizer
que ele esteja sem acesso"* — juntar os dois faria a ficha afirmar que um
técnico cadastrado lá não tem acesso.

### O que está no ar depois desta volta

| arquivo | o que |
|---|---|
| `migracoes/086_pagamento_do_tecnico.sql` | forma + dados, no lugar dos 4 bancários |
| `frontend/src/telas/Tecnicos.vue` | só a lista, os candidatos e o cadastro à mão |
| `frontend/src/telas/FichaDoTecnico.vue` | a ficha, 8 blocos, seta de voltar |
| `movizap/formularios.py` | o ajuste passa a casar pelo nome com sufixo |
| `scripts/carregar_formularios.py` | os `AJUSTES` do `CREDENCIAMENTO` |
| `movizap/main.py` | o e-mail de acesso junto do vínculo |
| `tests/teste_tecnico_ficha.py` | 60 testes |
| `frontend/src/tecnicos_0411.teste.js` | 20 testes |

### 04/11, fechamento — o que ele decidiu sobre as quatro propostas

🔵 *"1 ok; 2 o formulario é nosso e o que precisar fazer deve ser feito para
ajustar o uso para o Movizap, por isso que ja temos ele replicado -- apenas
proponha pois é demanda de formulario e não de tenicos; 3 apague entao; 4
preencha e mantenha o nome"*.

| # | o quê | desfecho |
|---|---|---|
| P1 | `DROP TABLE tecnico_origem` | ✅ migração **087** |
| P2 | os 10 serviços no formulário | 🔵 **só proposta** — é demanda da frente de Formulários; `Desktop\Formularios_Campos_Proprios_P2.md` |
| P3 | a frase que mente na `Classificacoes.vue` | ✅ apagada |
| P4 | cidade/UF pelo nome | ✅ **287 fichas**, nome mantido |

E mais um pedido, no mesmo fechamento: *"crie um campo de flag, junto com os do
deslocamento chamado 'Preenche OS'"* → ✅ migração **088**, quarta pergunta do
bloco Deslocamento.

🔵 **P2, o princípio que ele fixou:** *"o formulario é nosso e o que precisar
fazer deve ser feito para ajustar o uso para o Movizap, por isso que ja temos
ele replicado"*. Então o limite que eu encontrei — `AJUSTES` sabe trocar
rótulo/opções/obrigatório e **tirar** campo, mas **não acrescentar** campo que
não exista no mapa do Bitrix — **não é para ser contornado, é para ser
removido**. A proposta está escrita à parte porque mexe no carregador dos **15**
formulários, e isso não é entrega da tela de técnicos.

### O que a `Classificacoes.vue` deixou de dizer

🚨 Ela terminava com *"A última ativa não pode ser desativada"*, e **essa regra
saiu em 11/08** — o `operacao.py` registra o motivo (*"guardar o sistema contra
um problema que não existe mais só impede o usuário de limpar a própria base"*).
`M12` na forma mais comum: o texto era verdadeiro quando escrito e a entrega
seguinte não voltou para matá-lo. Achado por mim ao usar a tela como molde, e
apagado com a palavra dele. **Nada entrou no lugar:** o que precisava ser dito
já está no bloco vazio da própria tela (*"Sem nenhuma ativa, o atendente não
consegue encerrar conversa"*), e esse continua verdadeiro.

### A ficha, depois do fechamento

O bloco **Deslocamento** tem agora **quatro** perguntas de sim/não — ponto fixo,
vai ao cliente, cobra deslocamento à parte e **Preenche OS** — mais área de
cobertura e valor do km. As quatro vivem na mesma lista, fora da grade dos
campos de texto: foi a mistura das duas coisas que quebrou o layout na primeira
versão.

⚠️ **E as 287 fichas mudam o que a tela mostra ao abrir:** a lista deixa de ter
303 técnicos "sem ficha" e passa a ter 287 **candidatos** com cidade, 16 sem
ficha. Nenhum credenciado — credenciar exige rua e um preço, e é ato dele.

## 04/11 — O PREÇO DA FICHA ENTRA NA LINHA DO ORÇAMENTO

🔵 Pergunta dele: *"os campos de orçamento ja trazem os dados dos produtos do
tecnico?"* — **não traziam**, e a medição mostrou o tamanho da desconexão:
`grep` por `tecnico_preco`/`servico_tecnico` em `movizap/` e `frontend/src/` não
achava nada fora da própria ficha; nos 3 orçamentos emitidos o valor do técnico
foi **digitado** (R$ 180 · R$ 120 · R$ 80).

🔵 **A premissa que destravou o desenho é dele:** *"o orçamento não vai ao
cliente, somente ao técnico."* Confirmado no dado — os 3 orçamentos estão na
conversa 12845, de contato `relacao = 'tecnico'`, e o PDF é enviado nessa mesma
conversa. **O papel é o acerto do que será pago**, então preencher a linha com o
custo cadastrado não expõe margem a ninguém.

🚨 **E ISSO DERRUBOU UMA OBJEÇÃO MINHA**, feita no mesmo dia: eu disse que
preencher a linha com o custo "expõe o custo ao cliente" e propus um campo à
parte só para conferência. Com o papel indo só ao técnico, o campo à parte não
precisa existir. Registrado porque a objeção estava escrita.

🚨 **E UMA CORREÇÃO DE FATO:** eu afirmei que faltava levantar o `harmonit_id` de
cada serviço. **Não faltava nada disso — o `harmonit_id` é morto.** Medido: ele
viaja do backend até o `<select>` e é **descartado** por `linhaNova()` (que copia
só `servico` e `unidade`); `ItemDeOrcamento` não tem o campo; `orcamento_item`
não tem coluna para ele; o PDF não o imprime. **O MoviZap nunca lança item em OS
no Harmonit** (`fpsl_ponte` é só leitura). Aqueles dois ids são usados pelo
**FPSL**, na direção inversa: `services/fechamento.py` lê os materiais que uma
pessoa já lançou na OS e os reconhece por `idProduto`.

### As duas decisões dele

| # | decisão |
|---|---|
| E1 | o `<select>` oferece **os serviços com preço da ficha + as duas de sempre** |
| E2 | **preço R$ 0,00 pode ir ao orçamento** — na ficha, zero é cortesia e é diferente de ausente |

🚨 **E1 NÃO É CONSERVADORISMO, É O QUE EVITA UM APAGÃO.** Havia **287 fichas e 0
preços**: catálogo só-da-ficha abriria o modal **sem nenhuma opção** para todos
os técnicos, e ninguém emitiria orçamento.

### O que mudou

| peça | o quê |
|---|---|
| `movizap/orcamento.py` | `CATALOGO` → **`CATALOGO_FIXO`**; `catalogo(tecnico_contato_id=None)` junta as duas fixas com os da ficha |
| `movizap/tecnico_ficha.py` | `precos_para_orcamento()` — só o que tem preço, no formato do catálogo, **sem `harmonit_id`** |
| `movizap/main.py` | `GET /api/orcamento/catalogo?conversa_id=` |
| `ModalAgendar.vue` | preço nasce preenchido e editável, rótulo **"da ficha"**, `podeEmitir` aceita zero |
| migração **089** | `servico_tecnico.unidade` |

🚨 **DE QUEM É O PREÇO NÃO VEM DO NAVEGADOR.** A rota recebe `conversa_id` e o
**servidor** descobre o técnico (`_tecnico_da_conversa`) — a mesma régua da
calculadora de KM, onde aceitar o id no corpo deixava qualquer um sobrescrever a
origem de outro técnico. Aqui o risco seria ler a tabela de preço de um técnico
pela tela de outro. Há teste provando que o parâmetro `tecnico_contato_id` é
**ignorado**.

⚠️ **Renomear `CATALOGO` foi deliberado:** um `CATALOGO` que não é o catálogo
todo seria a próxima pessoa lendo errado.

⚠️ **O NOME IGUAL NÃO DUPLICA A OPÇÃO.** O `<select>` casa por **nome**; duas
opções iguais fariam a escolha depender da ordem. A fixa ganha, porque é a que
tem procedência — e o teste disso dubla a **fonte**, não a regra, para não criar
no catálogo de produção um serviço chamado `PAGAMENTO DE TECNICO`.

⚠️ **TROCAR DE SERVIÇO NÃO APAGA VALOR DIGITADO.** A sugestão só preenche campo
vazio: quem digitou à mão e trocou o serviço não perde o número.

⚠️ **PERDER O ATALHO É ACEITÁVEL; NÃO PODER EMITIR NÃO É.** Se a leitura dos
preços estourar, `catalogo()` registra no log e devolve as duas fixas.

### O que NÃO mudou, de propósito

- **`orcamento_item.servico` continua `text` retrato**, sem FK para
  `servico_tecnico`: mudar o preço na ficha amanhã **não pode** reescrever
  orçamento já emitido — e há teste provando.
- **a conta continua sendo do backend** (`calcular()`), o PDF, a numeração
  (`FOR UPDATE`, o número só se gasta com PDF pronto), o envio e o reenvio.
- **o `km_valor_centavos` da ficha** ainda **não** vira o preço unitário da
  linha de KM, que segue R$ 1,00 fixo — proposta à parte.

## 04/11 — O CHECKLIST DA ETAPA no painel da Operação (áreas A, B e C)

📘 **O plano das 8 áreas desta frente vive em
`C:\Users\Lenovo\Desktop\Painel_Operacao_Checklists_PLANO.md`**, e o estado de
cada uma é mantido lá, num bloco no topo.

🔵 Pedido dele, com print: *"são itens que vão ficar em um botão dentro do card,
como mapa para o operador saber o que fazer"*.

### O que está no ar

| área | o quê |
|---|---|
| **A** | o checklist no card: selo *"2 de 3"* fechado, lista aberta, marcar, item avulso |
| **B** | o aviso ao entrar na etapa, com Ok e silêncio de 10 minutos |
| **C** | ao sair, o checklist vira **observação do card** |

🚨 **NADA DISSO ESCREVE NO HARMONIT**, e é decisão dele. Quando mostrei que
gravar na `solucaoTecnica` exigiria reescrever a **OS inteira**
(`SalvarOrdemServico`, a mesma armadilha do endereço de 21/10), ele respondeu
*"Só no MoviZap, como observação"*. Isso derrubou sozinho o maior risco do
pedido, e a tela continua dizendo em texto que não vai para a OS.

### O aviso ao entrar (área B)

🔵 Palavras dele: *"ao mover 1 ticket para etapa, ele da o aviso e clica 'Ok',
se mover outro card, não há necessidade de avisar por 10min"*. Então o silêncio
é **por etapa**, não por card.

- 🚨 **o aviso vem DEPOIS do mover, nunca antes** — não pode atrasar nem
  bloquear a escrita no ERP;
- ⚠️ o silêncio vive no `localStorage`, e **ele pode falhar** (janela anônima,
  dados limpos): tudo em `try/catch`, e sem ele o aviso só reaparece — nunca
  quebra o mover. Há teste que derruba o `localStorage` e prova isso.

### A saída (área C)

Ao mover **com sucesso** para outra etapa, o checklist da etapa de origem vira
uma observação como esta:

```
[checklist] Configurar equipamentos e Sistemas — 2 de 4
✓ Informação do contrato sobre os equipamentos (Iago, 04/11 15:02)
✓ Cadastrar cliente e veículos (Iago, 04/11 15:10)
✗ Registrar posicionamento e dados
✗ Conferir com o cliente (avulso)
```

- 🚨 **só quando a mudança aconteceu de verdade**: escrita recusada pelo ERP não
  é saída de etapa, e registrar o checklist como encerrado afirmaria um fato que
  não houve;
- ⚠️ **a falha ao gravar o recado não derruba o mover** — o card já mudou no
  ERP, e devolver erro a quem moveu com sucesso seria pior;
- ⚠️ **etapa sem item não gera linha** — a mesma régua do conflito, que não vira
  passagem.

### Quem pode o quê

Ler e marcar é de quem opera (`PNL_1.1`). 🚨 **Mexer no MODELO da etapa é
configuração (`CFG_7.1`)**: a lista muda o card de todo mundo, e isso não é
decisão de quem está movendo um card.

### Três defeitos meus, todos achados por teste

1. **Import circular** — `paineis` passou a ler `checklist`, que lia `paineis`.
   Quebrado com import tardio nas duas funções que usam `SITUACOES`.
2. **`numero_ordem` nem sempre é inteiro** — o card de solicitação pode trazer o
   texto do legado, e a lista mista fez o Postgres recusar a consulta do selo
   (`cannot dump lists of mixed types`). Agora o que não é número fica **sem
   selo**, em vez de derrubar o quadro inteiro.
3. 🚨 **Duas vezes usei como marca de "já aplicado" um texto que o próprio patch
   insere em outro lugar** (`carregarChecklist(card)` e `modal__caixa--curta`).
   Os passos foram dados como prontos **sem terem acontecido**, e só o `grep`
   depois mostrou. A marca tem de ser um pedaço do texto novo **daquele** passo.

### O que falta, e é dele

**Os itens das 6 etapas que ele citou sem lista**: 15747 · 15797 · 890 · 16489 ·
1316 (escreveu só *"Dados cadastrais"*) · 15696. Etapa sem modelo não mostra
botão — nada quebra, o mapa fica pela metade.

### 04/11 — a observação virou MODAL, com bolhas e anexo (área D)

A observação era uma seção espremida dentro do card aberto. Agora:

- no card aberto ficou a **porta**: *"Observações (N)"* e o botão **Abrir**;
- o **modal** mostra os recados em **bolhas**, do mais antigo ao mais novo,
  com um campo para escrever e um para anexar;
- o recado do **sistema** (`[checklist] …`, `[sistema] prioridade: …`) é
  desenhado **diferente** — barra na lateral **e** a frase *"registrado pelo
  sistema"* no pé. 🚨 Mostrá-lo igual a um recado humano faria parecer que
  alguém digitou aquilo.

🚨 **O componente de bolha NÃO foi extraído da `CaixaDeEntrada.vue`**, e a
escolha é declarada: o markup das bolhas vive numa tela de ~4 mil linhas, a
mais usada do sistema, com modificadores próprios (mídia, citada, áudio,
realce). Mexer nela para reaproveitar bolha de recado seria risco
desproporcional. ⚠️ **O custo está dito: agora são TRÊS desenhos de bolha** no
projeto (Caixa, Chat interno e este). Unificar é frente própria.

⚠️ **O upload não passa pelo `api.post`**, que serializa JSON: vai por `fetch`
com `FormData` e **sem** `Content-Type` na mão — o navegador precisa montar o
boundary, e pôr o cabeçalho quebra o upload em silêncio, com o servidor
recebendo corpo vazio. É a régua que a Caixa já documenta.

⚠️ **O anexo pende de um recado**, então o recado vem primeiro. Sem texto, um é
inventado com o nome do arquivo — anexo solto não se explica sozinho daqui a
três meses.

🚨 **A `salvarObservacao` foi REMOVIDA**: ficou sem chamador quando o modal
entrou, e função sem chamador é código morto que **parece** vivo. No lugar dela
ficou o comentário com as três regras que ela guardava.

⚠️ **Um teste de 29/10 mudou de texto, não de regra:** a seção deixou de ser
*"Observação do painel"* (uma) e virou *"Observações"* (a lista), então
*"Não **vai** para a OS"* virou *"Não **vão**"*. O teste passou a aceitar as
duas formas — a regra medida (a tela diz que não vai para a OS) continua
inteira.

## 05/11 — O TERMO no card e a busca por termo (área E do painel da Operação)

🔵 Pedido dele, área **E** do plano de 04/11: *"termo no card e busca"*.
📘 O plano das 8 áreas vive em `C:\Users\Lenovo\Desktop\Painel_Operacao_Checklists_PLANO.md`.

### 🚨 O obstáculo, e por que ele decidiu o desenho

**O termo não é campo da OS no Harmonit.** Ele existe **dentro do texto** da
`descricao`, e a `descricao` **não está no cache** do FPSL — vem ao vivo, uma
chamada por OS. Buscar por termo lendo ficha a ficha custaria **uma leitura do
ERP por card**, e o quadro tem até 600.

Então o termo passou a ser **extraído na varredura** e guardado no cache:
coluna `os_historico.termo` no FPSL, extração em `fpsl_weso/termo_da_os.py`,
e a rota `GET /api/os/por-situacao` devolvendo `termo` em cada OS. A varredura
**já lia a OS inteira** — tinha a `descricao` na mão e não gravava nada dela.
É a mesma porta por onde a `prioridade` entrou em 29/10.

⚠️ **Nenhuma migração do MoviZap.** O dado vive no cache do FPSL; deste lado é
mais um campo que a ponte devolve. 📘 Detalhe em `docs/fpsl/34_Ponte_MoviZap.md`,
seção 5-B.

### 📏 A medição que desenhou a extração (200 OS lidas ao vivo em 05/11)

**173 com termo · 27 sem · 0 descrições com mais de um termo distinto · 0 com a
palavra `TERMO` sem número ao lado.** Os quatro formatos reais:

```
FINANCEIRO — TERMO 8937 | placas: DMD 0324, ...
Retirada: BUS 0168 | ... | TERMO 8937 | O.S: 17081
SUBSTITUIÇÃO INSTALAÇÃO: A_DEFINIR_2_8927 | TERMO:8927 | ... | TERMO 8927
RESSARCIMENTO: TERMO 8924 | placas: TKZ 6A06 | O.S: 17025
```

🚨 **O `TERMO:8927` e o `TERMO 8927` na mesma descrição são o MESMO termo**, e
tratá-los como ambiguidade deixaria um padrão inteiro de OS (a substituição)
sem termo. O que devolve nulo é termo **diferente**.

### ⚠️ OS SEM TERMO É O CASO NORMAL EM 1 DE CADA 7, e a tela não diz nada

Venda, compra de cartão RFID, entrega de chaveiro e manutenção não nascem de
termo. **O card escreve só o número da OS.** Não existe *"sem termo"* escrito
em lugar nenhum — seria uma linha repetida em 85 cards para dizer o que não tem
o que dizer.

### O que ficou na tela

- **No card fechado:** `OS 17081` e, ao lado, `TERMO 8937`. Os dois no mesmo
  grupo à esquerda; o *"há N dias"* continua na direita, pelo `space-between`.
  ⚠️ O termo é **mais fraco** que o número da OS de propósito: a OS é a
  identidade com que se **age** (é o botão que abre o card) e o termo é a
  referência de papel. Com o mesmo peso, o operador hesitaria sobre qual é
  qual — e há teste provando que o termo **não** é um `<button>`.
- **No card aberto:** o termo entra na linha de subtítulo, antes das placas.
- **Na busca:** quarto campo, na mesma caixa única (`cliente, OS, placa ou
  termo`). 🚨 **E é o campo que mais precisa do *"casou por"***: termo e número
  de OS são os dois números de 4-5 dígitos do card, e sem dizer qual casou quem
  procura `8937` não sabe se achou a OS 8937 ou as 6 OS do termo 8937. Quando
  casa nos dois, a tela diz *"casou por OS, termo"* em vez de escolher.

### ✅ A prova ao vivo (05/11, pelo quadro de verdade, não pela suíte)

| medida | resultado |
|---|---|
| a rota da ponte, por HTTP | 45 OS, **41 com termo**, 4 sem — campo presente em todas |
| o quadro do MoviZap | 43 cards, **41 com termo** |
| busca por `8913` | **8 cards**, `casou_por = ['termo']` — as 8 OS do mesmo termo juntas |
| busca sem resultado | 0 cards, `casou_por = None` |

🔵 **É para isto que a busca por termo serve:** um termo gera a OS financeira
mais uma OS por placa. O termo **8802** tem **71 OS**.

### A carga inicial, que é à mão e uma vez

`fpsl_weso/scripts/termo_das_os.py` — por padrão **só relata**; `--um` grava
uma; `--aplicar` o lote. **Só toca linha com `termo IS NULL`**, então a segunda
rodada não muda nada. Validei 1 (a OS 17084, termo 8941) antes do lote, que é a
régua da casa.

**Resultado medido:** das **603** OS do cache, **493 com termo** · **109 sem
termo nenhum** (o caso normal) · **1** que o ERP já não encontra.

🚨 **A OS 16576 é um achado de dado, e NÃO foi tocada:** o Harmonit responde
*"Ordem de Serviço não encontrada"*, mas ela está no cache como **não
excluída**. O `resync` não a alcança porque a janela dele é recente. 🔴 Marcar
exclusão a partir de um script de carga seria escrita que ninguém pediu —
**fica para ele decidir**.

### As travas

| onde | o que mede | quantas |
|---|---|---|
| `fpsl_weso/tests/teste_termo_da_os.py` | a extração (os 4 formatos reais, os 3 sem termo, os 2 termos distintos) e a coluna no cache | **17** |
| `fpsl_weso/tests/teste_ponte_rotas_http.py` | o `termo` vindo pela rota, e OS sem termo devolvendo nulo sem sair do quadro | **+2** |
| `tests/teste_paineis.py` | o campo no card, nulo no card de solicitação, e as 5 regras da busca | **+8** |
| `frontend/src/painel_checklist_0411.teste.js` | o card, o card aberto, a caixa de busca, o *"casou por termo"*, e o termo **não** ser botão | **+6** |

🚨 **UM DEFEITO MEU, ACHADO PELA PRÓPRIA SUÍTE:** o teste *"card sem termo não
escreve 'sem termo'"* nasceu asseverando sobre a **tela inteira**, e reprovou —
porque a **caixa de busca** diz *"ou termo"*, de propósito. O teste estava
errado, não a tela; a asserção passou a ser no elemento `.card`. ⚠️ Varredura
de texto em tela inteira acha o texto certo no lugar errado.

🚨 **E UM SEGUNDO, do mesmo tipo:** o `teste_termo_da_os.py` nasceu apontando
`storage.DB_PATH` **no import do módulo** — e isso derrubou **10 testes do
`teste_ponte_rotas_http`**, que passavam sozinhos. O `pytest` importa todos os
arquivos antes de rodar qualquer um, e o último import ganha. O conserto é
trocar o caminho **na fixture**, com `monkeypatch`, e devolvê-lo depois. A casa
já tem um `teste_colisao_de_globais` por esta mesma razão, e eu repeti o erro
que ele nomeia.

### 🔴 O achado que é do INSTRUMENTO de medida, e é dele decidir

O critério oficial de verde do FPSL (`docs/fpsl/18_Testes.md`) é rodar cada
arquivo **como script**:

```bash
for t in tests/teste_*.py; do venv/bin/python "$t"; ... done
```

🚨 **Arquivo só-de-pytest executado assim não roda NADA e sai com 0** — o laço
o conta como verde sem ter verificado uma linha. Medido em 05/11:
`teste_ponte_rotas_http.py` e `teste_criar_os_ponte.py` estão nesse estado
**desde 29/10**, embora a doc afirme que *"os dois da ponte rodam nos dois
modos"*. São **60 verificações** que o placar conta e ninguém executa.

⚠️ O `teste_termo_da_os.py` já nasce com `__main__` e roda nos dois modos.
🔴 **Consertar os outros dois é decisão dele**, porque mexe no placar do
projeto — e é defeito de `M12`: a doc diz uma coisa e o comando faz outra.

## 05/11, segunda volta — O CARD, O MODAL, O MENU LATERAL E O ESPAÇO

🔵 Pedidos dele em sequência, olhando a tela e os mockups:
*"pode aumentar um pouco mais as fontes e realinhas, mais 2 está ok, vamos de C"* ·
*"card aberto modal, mesma coisa (…) vamos de A, pode dar uma elaborada para evidências as
limitações das caixas tbm, talvez espessura ou sombreamento"* ·
*"vamos ajustar a cor para: #04034D e o texto deixe um pouco mais escuro e com destaque
para não sumir na cor"* · *"no topo alinha melhor o MOVIZAP"* ·
*"em algumas abas, como operação, existe uma margem entre o grid dos cards e o menu, isso é
perca de espaço"* · *"o layout dos cards com a fonte maior não ficou bom, pode deixar um
pouco mais retangular horizontal do que vertical, vendo 3 colunas por scroll esta ok"*.

📘 O desenho, a medição e as alternativas descartadas estão em
`C:\Users\Lenovo\Desktop\Painel_Operacao_Card_e_Modal_DESIGN.md` e
`C:\Users\Lenovo\Desktop\Menu_Lateral_e_Espaco_PROPOSTA.md`.
🖼️ Os mockups que ele validou: https://claude.ai/artifact/1tCkWmnqDwu9TKw6JKyQq9

---

### 🚨 O DEFEITO QUE ABRIU ESTA SEÇÃO, e ele é meu

Para pôr a escala +2 em token eu abri um bloco novo no `tokens.css` **fechando o `:root` um
`}` antes do lugar** — ancorei na última linha que eu tinha *impresso na tela*, não na
última linha do bloco. As **doze declarações seguintes** caíram dentro do
`.escala-operacao`, que vive na raiz do Painel da Operação. Fora dele, deixaram de existir:

| token | o que pinta | arquivos |
|---|---|---|
| `--sombra-1` / `--sombra-2` | sombra de card, painel, dropdown, modal | **42 / 40** |
| `--foco` | **o anel de foco do teclado** | **24** |
| `--conversa-raio` · `--conversa-bico` · `--conversa-lida` · `--conversa-nota-texto` | o balão, o bico, o 2º tique, a nota interna | **19** |
| `--menu-fundo` · `--menu-texto` · `--menu-texto-forte` · `--menu-hover` · `--menu-borda` | **o menu lateral inteiro** | 4 |

**O efeito:** o menu perdeu o fundo escuro, o sistema perdeu as sombras e o anel de foco, e
os balões da Caixa de Entrada e do Chat interno ficaram **de canto quadrado e sem bico**.

🚨 **E NADA PEGOU.** CSS com um `}` no lugar errado continua CSS válido: o bloco fecha, o
próximo abre, o `npm run build` passa em 1,6s. Nenhum dos 710 testes de tela lê valor
computado de token. E a **única** tela que continuou certa foi a que eu estava olhando,
porque a classe que engoliu os tokens está na raiz dela. Quem achou foi **ele**, abrindo o
menu — *"você mudou o design total do movizap porque?"*.

⚠️ **A regra do bloco 8 do `Proximos_Passos` — *"validar ANTES de gravar"* — vale para a
ESTRUTURA do que o script produz, não só para a sintaxe do script.** Eu validei o patch com
`py_compile` e não validei o CSS resultante. 🚨 E o comentário que eu mesmo escrevi nesse
bloco afirmava *"SÓ O PAINEL DA OPERAÇÃO. A escala global não mudou"* — o texto dizia o
oposto do que o arquivo fazia. `M12` no pior lugar: o comentário que devia me proteger foi o
que me convenceu.

✅ **Consertado**, com validação antes de gravar: contagem de chaves **ignorando
comentários** (a minha própria prosa escreve `}`), os doze tokens conferidos um a um dentro
do `:root` e fora da escala. 🚨 E a medida é por **delta** contra o arquivo original, porque
o absoluto dá falso alarme — o `MenuLateral.vue` já tinha um `{` solto num comentário de
linha antes de eu chegar.

---

### O MENU LATERAL

| token | antes | agora | contraste sobre `#04034D` |
|---|---|---|---|
| `--menu-fundo` | `#0F172A` | **`#04034D`** | — |
| `--menu-texto` | `#94A3B8` | **`#CBD5E1`** | 7,3:1 → **12,6:1** |
| `--menu-texto-forte` | `#FFFFFF` | igual | **18,7:1** |
| `--menu-hover` | `rgba(255,255,255,.06)` | **`.10`** | — |
| `--menu-borda` | `rgba(255,255,255,.10)` | **`.16`** | — |
| `--menu-rotulo` | *não existia* | **`#A8B2D8`** | **8,9:1** |
| `--menu-ativo-barra` | *não existia* | **`#FFFFFF`** | — |

🚨 **O TEXTO FOI PARA O MAIS CLARO, E NÃO PARA O MAIS ESCURO QUE ELE PEDIU**, e a razão é
medida: o que ele via sumindo era `#94A3B8` sobre o **fundo claro que o defeito deixou** —
**2,6:1**. Sobre `#04034D` o mesmo cinza dá **7,3:1** e já passa a norma; escurecê-lo é que
o faria desaparecer. O *"destaque"* que ele pediu se consegue subindo o contraste, e isso
está dito no comentário do token para quem ler depois não achar que eu ignorei o pedido.

⚠️ **`#04034D` é 28% mais escuro que o `#0F172A` e é um azul SATURADO**, não um
quase-preto — por isso o `hover` e a borda sobem de opacidade: 6% de branco sobre azul
saturado quase não se vê.

🚨 **O RECURSO QUE SUMIA POR CONFLITO DE COR — ele previu, e existia.** O item **ativo** do
menu usa `--acento` (`#2563EB`) de fundo, e o fundo do menu passou a ser **também azul**:
entre os dois há **3,6:1**. ⚠️ Trocar o azul do ativo por um mais claro **não resolve**: com
`#3B82F6` a separação sobe para 5,1:1 mas o **texto branco em cima cai para 3,7:1** e falha
a norma em 16px. O conserto é uma **barra branca de 3px à esquerda** do item ativo — resolve
sem depender de cor, que é a régua da casa (*"a cor nunca é o único portador"*).

✅ **Três cores escritas à mão no menu viraram `--menu-rotulo`**, e as duas falhavam sobre o
fundo novo: `.menu__grupo-nome` e `.menu__vazio` davam **3,3:1** e `.menu__sub-nome` dava
**2,6:1**, em texto de 13px.

✅ **A logo voltou a aparecer sozinha.** `.menu__logo` tem `filter: brightness(0) invert(1)`
— ela é pintada de **branco** para viver no fundo escuro, e com o fundo claro era branco
sobre claro.

#### O MOVIZAP no topo

**O que estava desalinhado:** `.menu__marca` era uma **coluna** (logo de 34px em cima, o
nome embaixo) e o botão de recolher é **irmão** dela no `.menu__topo` — o botão se alinhava
pela logo e o `MOVIZAP` sobrava pendurado uma linha abaixo, sem alinhar com nada.

✅ Agora a marca é uma **linha**: logo de **24px** e o nome ao lado, os dois na mesma linha
de base do botão, e o nome em `--menu-texto-forte` (a marca não é um item do menu). O topo
perdeu ~20px de altura morta.
⚠️ **O modo compacto e o celular voltaram a ser `column` explicitamente** — numa faixa de
62px a logo em linha ficaria deslocada, e o `.menu__nome` já está escondido nos dois. Era a
quebra mais provável desta mudança.

---

### O ESPAÇO ENTRE O GRID E O MENU

**Medido:** `App.vue` → `.painel__conteudo { padding: var(--e-6) var(--e-7) }` = 30px em
cima/baixo e **40px de cada lado**, em todas as telas. Na Operação eram **80px
horizontais** — cerca de **um terço de uma coluna**.

✅ Entrou um `meta.largo` novo → `.painel__conteudo--largo { padding-left/right: var(--e-3) }`,
e a rota `PNL_1.1` passou a usá-lo. **80px → 24px.**

⚠️ **NÃO usei o `cheio: true` da Caixa**, de propósito: ele zera o padding **e o
`overflow`**, e a Operação depende da rolagem vertical do casco. O `largo` mexe só no lado e
não toca comportamento de ninguém. O respiro vertical ficou: cabeçalho colado no topo é pior
que 40px perdidos.
⚠️ No celular o `largo` devolve `var(--e-4)` em vez de `var(--e-3)`: lá não há menu ao lado,
e o padding já era 16px — zerar deixaria o card colado na beira.

---

### A COLUNA E O CARD

✅ **A coluna foi de 248px para 360px** (colapsada: 210px → 280px).
**A conta dos 3 por scroll**, em 1366px: `1366 − 240 (menu) − 24 (o `largo`) = 1102`, menos
dois vãos de 12px = `1078 / 3 ≈ 359px`.

O conteúdo útil do card vai de **222px para 334px** — metade a mais. A mediana dos nomes de
cliente do quadro é **28 caracteres**, e passa a caber em **uma linha**.
⚠️ **Os maiores continuam quebrando:** há nomes de 42, 46, 52, 53 e 56 caracteres na base, e
o corte em 2 linhas com o `title` continua necessário. **Quantos exatamente passam a caber
numa linha só sai medindo no navegador** — depende da largura real do glifo da Inter, e eu
não vou afirmar um número que não medi.

✅ **O card desceu de CINCO faixas para QUATRO:**

```
Pastelaria Velasco                                    há 3h
OS 17085  TERMO 8941                    Instalação · OQJ8A17
nesta etapa 3h · total 3h
[4 de 4]                                      previsão 05/11
```

⚠️ **PAREI EM QUATRO, E NÃO EM TRÊS, e a conta é a razão:** com 334px úteis,
*"nesta etapa 3h · total 3h"* já ocupa ~170px e os selos mais a previsão pedem ~160px.
Juntos transbordam, e **card que transborda é pior que card com uma faixa a mais**. O que
encostou foi o tipo e a placa, que subiram para a linha da OS, na borda direita.
⚠️ Essa borda direita **pode cortar com reticências** (o *"Instalação rastreador"* com 7
placas é comprido): o dado inteiro está no card aberto, e o que não pode é empurrar o número
da OS para fora.

---

### As travas

| arquivo | o que mede | quantas |
|---|---|---|
| `frontend/src/painel_card_modal_0511.teste.js` | o card C, o modal A, o teclado, e agora as quatro faixas | **31** |
| `painel_2210.teste.js` | 4 travas **retargetadas** (o card não repete a situação; `card__tempos` virou `card__etapa`; `pilula--forte` virou `pilula--alerta`) + 1 nova | 78 |
| `painel_checklist_0411.teste.js` | 1 retargetada (`modal__sub` virou `modal__ident`) | 27 |

🚨 **Nenhum teste lê cor computada de token** — é o buraco que deixou os doze tokens
passarem, e ele continua aberto. Prender isso exigiria um teste que monte a tela com o CSS
real, e o jsdom não aplica `<style scoped>`. 🔴 **Fica dito aqui como limite conhecido**, e
o que o cobre hoje é ele abrir a tela.

### 🚨 Quatro defeitos meus nesta sessão, e como cada um apareceu

1. **Os doze tokens** — achado por ele, olhando o menu.
2. **Encurtei a frase do aviso de escrita** ao movê-la para o pé do modal (*"Os dois
   escrevem na OS do Harmonit"*) e perdi que mover grava **a situação** e que a prioridade
   **reescreve a OS inteira**. Um teste prendia a frase antiga e pegou.
3. **O resolvedor de escapes do meu patch estava errado** e o modal foi gravado com 30
   sequências literais no lugar dos caracteres. Pego por asserção, num segundo passe.
4. **Escrevi `#B45309` nove vezes e `#15803D` duas à mão**, quebrando a regra que está no
   topo do próprio `tokens.css`. Viraram `--aviso-texto` e `--ok-texto`.

⚠️ **Três dos quatro foram de montar texto por script sem validar a estrutura antes de
gravar.** É o mesmo defeito em três formas.

### 05/11, terceira volta — o painel do modal estava errado, e a causa era a CASCATA

🔵 Ele, olhando a tela: *"o layout do card apos o clique esta errado"* · *"pode reduzir a
fonte da tela em 1, card fechado e aberto"*.

🚨 **A CAUSA, medida:** eu escrevi as regras do `.modal__painel` **antes** das regras
antigas de `.modal__recados`, `.modal__log` e `.modal__temas`, que já viviam mais abaixo
na folha. **Mesma especificidade** (`.modal__painel h3` e `.modal__recados h3` são as duas
`0,1,1`), e **a que vem depois ganha**. Resultado:

| o que eu declarei | o que a tela aplicava |
|---|---|
| `.modal__painel h3 { font-size: var(--txt-md) }` | `--txt-sm` — o cabeçalho do painel ficava pequeno |
| `.modal__painel { gap: var(--e-3) }` | `var(--e-2)` — o miolo apertado |

⚠️ **E o painel nunca ganhou as faixas do mockup.** Eu havia posto `padding: var(--e-4)` na
seção inteira, então ele era uma caixa com um padding só — não o painel de **três faixas**
(cabeçalho com fundo, miolo, pé) que ele validou no artboard. É isso que ele viu de errado.

✅ **Consertado, e a ordem agora é parte da entrega:** o bloco do `.modal__painel` foi para
o **fim** da folha, depois das três regras antigas, com o motivo escrito no lugar onde
alguém vai mexer. No CSS publicado: `.modal__recados h3` no byte 197.311 e `.modal__painel`
no 199.428.

✅ **As três faixas, como no mockup:**
- **cabeçalho** — o `<h3>` já envolvia o título e a pílula no markup, então **ele é a
  faixa**: `display: flex; justify-content: space-between`, fundo `--superficie-2` e borda
  embaixo. Não precisou de `<div>` novo.
- **miolo** — `padding: 0` no painel e respiro lateral nos filhos, pela mesma régua da
  `.modal__caixa`: cada faixa tem o seu, e é isso que faz o cabeçalho e o pé terem fundo
  próprio sem buraco branco nas beiradas.
- **pé** — a frase de regra, que **era a abertura do bloco** e empurrava o assunto para
  baixo. 🔵 No mockup ela está embaixo; agora está. ⚠️ E **não usa `.nota`**: o texto que
  diz *"não vai para a OS do Harmonit"* é o que impede alguém de escrever pensando que o
  técnico vai ler.

⚠️ **Um refino meu no caminho:** a primeira versão do respiro usava `:first-of-type`, que
casa **o primeiro de cada TIPO de elemento** — num painel com `<p>`, `<ul>` e `<div>` isso
dava respiro de topo em três filhos ou em nenhum, dependendo de quais `v-if` estivessem
ligados naquele card. Trocado por vizinhança (`h3 + *` e `* + *`), que não depende do tipo.

✅ **A escala caiu de +2 para +1**, por medida dele na tela: **12 / 13,5 / 15 / 17 / 21**
(era 13 / 14,5 / 16 / 18 / 22). O +2 ficou grande demais depois que a coluna foi a 360px.
⚠️ A base global continua 11 / 12,5 / 14 / 16 / 20.

### ⚠️ Uma trava que reprovou por GRAFIA, não por regra

A frase de regra virou o pé do painel e passou a **abrir a sentença** — *"**N**ão vai para a
OS do Harmonit"*, com N maiúsculo. O teste usava `toContain('não vai para a OS')`, exato, e
reprovou com a regra inteira de pé. Virou `toMatch(/não vai para a OS/i)`.
🚨 É a lição que esta casa chama de **varredura de rótulo ignora caixa**: comparar texto de
tela sem `i` prende a **grafia**, não a regra.

### As travas novas

**+5** em `painel_card_modal_0511.teste.js` (**36** no arquivo, **141** nas três suítes do
painel, rodadas 3×; **721** na suíte JS inteira):
o checklist e as observações são painéis · **o `<h3>` é filho DIRETO do painel** (se o markup
o envolver num `<div>`, a faixa deixa de pintar e ninguém percebe) · a frase de regra é o
**último** filho, e não o segundo · ela **não** usa a classe que falha contraste · as
observações também têm pé.

🚨 **E o limite continua dito:** o **jsdom não aplica `<style scoped>`**, então nenhuma
dessas travas mede cor ou tamanho computado. O que elas prendem é a **estrutura** que as
faixas precisam para existir — a ordem da cascata, que é o que quebrou aqui, **nenhum teste
desta suíte pega**. O que pegou foi ele abrir a tela.

### 05/11, quarta volta — o modal tinha 420px, e a causa estava noutro arquivo

🔵 Ele, pela terceira vez na mesma tela: *"quando abro o card, ainda está errado a dimensão.
aparece só uma coluna"*. E depois, com razão: *"já era para estar corrigido, conforme a
metodologia"*.

## 🚨 A CAUSA

**Existe uma `.modal__caixa` GLOBAL em `estilo/componentes.css` (linha 112), e eu nunca a
abri.** Ela é a modal da casa — um aviso:

```css
.modal__caixa {
  width: 100%;
  max-width: 420px;        /* ← o modal do card tinha 420px */
  max-height: 85vh;
  overflow-y: auto;        /* ← a segunda rolagem */
  padding: var(--e-5);     /* ← os 22px que impediam as faixas de encostar */
  …
}
```

A regra escopada do painel **ganha por especificidade** — o `scoped` a publica como
`.modal__caixa[data-v-ff478dab]`, que é `(0,2,0)` contra `(0,1,0)`. **Mas só ganha no que
declara.** Eu declarava `width: min(1000px, 100%)` e **nunca `max-width`**.

🚨 **`max-width` é um TETO aplicado depois de `width`, qualquer que seja a especificidade de
quem definiu a largura.** O modal tinha **420px**: as duas colunas pedem `320px + 280px` de
base, não cabiam, e o `flex-wrap: wrap` fazia exatamente o que eu mandei — **empilhava**.
Uma coluna. E as outras duas propriedades explicavam o resto do que ele via.

## Por que me escapou três vezes

1. **Li só o `<style scoped>` da tela.** A regra que mandava estava noutro arquivo.
2. 🚨 **Acreditei no meu próprio comentário**, que jura em caixa alta que *"a caixa não tem
   `padding`, e é o que dá a hierarquia"*. Ele descrevia a intenção, e eu o li como se
   descrevesse o arquivo. **Terceira vez nesta sessão** que um comentário meu afirma o
   contrário do que o código faz.
3. **Nenhum teste alcançava isto** — e esse é o assunto da segunda metade desta seção.

## ✅ A CORREÇÃO

O diálogo do card ganhou classe própria, **`painel__dialogo`**, que declara **as quatro
propriedades de forma** — inclusive as que "parecem" o padrão:

```css
.painel__dialogo {
  width: min(1000px, 100%);
  max-width: min(1000px, 100%);   /* explícito: não existe teto de outro lugar */
  max-height: min(900px, 92vh);
  padding: 0;                     /* explícito: as faixas encostam na borda */
  overflow: hidden;               /* explícito: quem rola é o corpo */
  display: flex; flex-direction: column;
  …
}
```

⚠️ **A `modal__caixa` fica no elemento só pelo `user-select: text`** (copiar o número da
OS). Toda a **forma** vem da classe nova.
⚠️ **Os outros dois diálogos da tela continuam na classe da casa** — os recados e o aviso
de etapa são avisos, e a forma de 420px serve para eles; o `--curta` (26rem) do aviso já é
da mesma família.

🚨 **A lição que vale além deste caso:** quando uma tela reaproveita uma classe global e
quer outra forma, **tem de declarar todas as propriedades de forma**. O que fica em branco
vem da folha global, e vem calado.

---

## ✅ A TRAVA QUE FALTAVA — `frontend/scripts/conferir_css_publicado.mjs`

🚨 **Três defeitos nesta sessão, uma única causa: nada nesta casa lê CSS.** O jsdom não
aplica `<style scoped>` nem a folha global, então o vitest mede estrutura e texto e **nunca
o resultado visual**. Nas três vezes quem achou foi ele, abrindo a tela.

O script lê o **CSS que o navegador recebe** (`dist/assets/*.css`) e confere exatamente os
três defeitos de 05/11:

| # | o que confere | o defeito que pegaria |
|---|---|---|
| 1 | `.painel__dialogo` declara `max-width` com 1000px, `padding: 0` e `overflow: hidden` | o teto de **420px** herdado da modal da casa |
| 2 | `.modal__painel` vem **depois** de `.modal__recados h3` | a **ordem de cascata** que derrubou o cabeçalho do painel |
| 3 | os **doze** tokens de sistema estão num `:root`, e a `.escala-operacao` declara **só** `--txt-*` | o `}` fora de lugar que tirou `--menu-*`, `--sombra-*`, `--foco` e os `--conversa-*` do `:root` |

⚠️ **Entrou no `npm run build`**, depois dos dois `vite build`: quem publica não consegue
publicar um bundle com um dos três defeitos. É a única mudança no rito.

🚨 **E o script NÃO "pula" quando não acha o `dist`: ele FALHA.** Teste que se declara verde
sem ter medido nada é a pior espécie — esta casa já tem dois arquivos nesse estado no FPSL,
contados no placar sem rodar uma linha.
⚠️ **Lê TODOS os `.css` da pasta**, não só o `index-*`: medir um arquivo quando o Vite
dividiu em dois seria falso verde pela porta de trás.

### ✅ E a trava foi provada reprovando

Conferência que só passa não vale nada. Forjei os dois defeitos no CSS construído e rodei:

| forjadura | resultado |
|---|---|
| `max-width: 420px` no diálogo | ❌ **exit 1** — *"herda os 420px da .modal__caixa da casa e o modal aparece com UMA coluna"* |
| `--sombra-1` dentro da `.escala-operacao` e fora do `:root` | ❌ **exit 1**, com **duas** queixas — o token ausente do `:root` e a escala declarando o que não é escala |
| `.modal__painel` movido para antes das regras antigas | ❌ **exit 1** — *"a de baixo ganha, e o cabeçalho volta a cair para --txt-sm"* |
| o CSS correto | ✅ exit 0 |

⚠️ **A primeira forjadura que eu tentei não forjou nada:** renomeei `.escala-operacao[` com
`sed`, supondo que ela fosse escopada — ela é **global**, vem do `tokens.css` e não leva
`[data-v-]`. O `sed` não casou, o script passou, e eu quase registrei isso como prova.
🚨 **Prova que não falha quando devia não é prova** — é a mesma família do falso verde que o
script existe para pegar.

### 05/11, quinta volta — saíram os textos explicativos do card aberto

🔵 Ele, tela por tela: *"veja esses comentários (…) não precisam mantê-los no card"* ·
*"esse tbm"* · *"isso"* · *"pode deixar do mesmo tamanho da informação da OS; Ex: OS 123456
- TERMO 8899 - Instalação rastreador todos no mesmo tamanho"*.

🚨 **É a terceira vez que ele tira texto explicativo desta tela** — 29/10 (três textos),
05/11 de manhã (o resumo do cabeçalho e a linha de `fora_do_quadro`) e agora. A régua é
dele e é a mesma: *"atrapalha o profissionalismo"*.

### O que saiu

| texto | onde estava |
|---|---|
| *"O Harmonit não guarda a situação na linha do tempo — este log é nosso e começou em 29/10, então OS movida antes disso não aparece aqui"* | estado vazio das **Passagens** |
| *"Mover de etapa escreve a situação na OS do Harmonit. Mudar a prioridade reescreve a OS inteira"* | **pé do modal**, ao lado dos dois controles |
| *"Ao mover o card, isto vira uma observação aqui. Não vai para a OS do Harmonit"* | **pé do painel do checklist** |
| *"Com autor e hora, e não se apagam. Não vão para a OS do Harmonit"* | **pé do painel das observações** |

⚠️ **O quarto ele não nomeou** — tirei porque é o **mesmo construto** (`modal__painel-pe`),
nasceu junto com o outro hoje, e deixar um dos dois painéis explicado e o outro não seria
pior que os dois jeitos. 🔴 Se ele quiser de volta, é uma linha.

✅ **Ficou o ESTADO, sem a lição:** *"Nenhuma passagem registrada."* Painel com cabeçalho e
nada embaixo parece defeito, e essa frase é fato, não comentário.

⚠️ **O que PERMANECE, e não foi tocado porque ele não apontou:** a frase do **modal de
observações** (*"Ficam no MoviZap, com autor e hora. Não vão para a OS do Harmonit, e não se
apagam"*) — é outro diálogo. E o aviso de que **anexo não tem backup**, que é risco de perda
de dado, não explicação.

### 🚨 O que a remoção custa, dito onde alguém lê

**O aviso de escrita era o único aviso prévio da tela.** Mover card **não tem confirmação**:
o arrasto e o `select` escrevem no ERP na hora, e a tela só fala **depois**, quando a escrita
falha (`erroDeMover`). O comportamento não mudou — o aviso prévio deixou de existir.
⚠️ **E as regras continuam todas no código:** `gravar_situacao_da_os` grava a situação,
`gravar_prioridade_da_os` reescreve a OS inteira (`SalvarOrdemServico`), o checklist vira
observação ao mover, e nada disso chega ao Harmonit — a decisão **O4** dele de 04/11 segue
valendo. O que saiu foi a tela **dizê-las**.

⚠️ **E quem abrir uma OS antiga vai ver zero passagens** e pode concluir que ela nunca se
moveu. A `os_passagem` começou em 29/10, e isso continua verdade; deixou de estar escrito.

### A linha de identificadores, toda no mesmo corpo

🔵 *"todos no mesmo tamanho"*. A OS era `--txt-md` e o resto da linha `--txt-sm`; agora o
tamanho vem do pai (`--txt-md`) e **nenhum filho o muda**.
⚠️ **O que distingue a OS passa a ser só a cor e o peso** — ela continua sendo o
identificador com que se age, e o `--acento` dá essa leitura sem quebrar o alinhamento.
⚠️ A risca que separa passou de `13px` para `1em`: com a linha toda em `--txt-md`, 13px
pairava acima da base do texto.

### As travas

**Oito saíram e uma foi REESCRITA.** Nenhuma por estar errada — todas prendiam a **redação**
dos textos que ele tirou:

| arquivo | o que saiu |
|---|---|
| `painel_2210.teste.js` | 2 (a observação e o pé do modal) |
| `painel_checklist_0411.teste.js` | 1 (*"diz que NÃO vai para a OS"*) |
| `painel_card_modal_0511.teste.js` | 3 do pé do painel + 1 do texto do modal |

🚨 **A reescrita é a que importa:** *"o aviso de escrita está no MESMO bloco que eles"*
prendia **duas** coisas — a **posição** dos dois controles juntos no pé (a regra de separar
ler de agir, que é o que a entrega de 05/11 fez) e a **frase** ao lado. A frase saiu; a
posição continua sendo o ponto, e a trava passou a afirmar só isso, mais que a faixa de
medidas não tem `<select>` nenhum.
⚠️ **Jogar a trava inteira fora seria perder a prova do que a entrega fez.**

### ⚠️ Quatro vezes, o mesmo tropeço meu: a minha prosa derrubando a minha asserção

Em quatro patches desta sessão a asserção de "o texto saiu" reprovou porque **o comentário
que eu escrevia no lugar citava o texto removido** — `}`, `:first-of-type`, `<style>` e
agora *"Ao mover o card, isto vira"*.
🚨 **A asserção tem de olhar o código, não o arquivo**: `re.sub(r"/\*.*?\*/", "", texto)`
antes de contar. E num caso eu quase o contrário — asseverei largo demais e a asserção pegou
a frase de **outro diálogo**, que ele não pediu para tirar.

## Painel da Operação — a coluna `Chamados` (05/11)

🔵 *"vamos criar uma coluna nova antes de 'Nova solicitação', chamada
'Chamados' (...) nessa coluna não são OS ainda, somente o CARD mesmo, com OBS,
etc"*. E a razão: *"O chamado é o cliente dizendo algo, como: 'rastreador parou
de pegar'. O chamado é para analisar e decidir se realmente será aberta OS."*

**O quadro passou a ter 18 colunas**: a `Chamados` e as 17 situações.

| o que a coluna tem | o que ela NÃO tem |
|---|---|
| o nome do formulário onde o card de OS escreve `OS 17081` | número de OS — ele não existe ainda |
| o cliente, o resumo do chamado e quando abriu | situação, placa, termo, checklist |
| a barra vertical no acento, para dizer que é outro bicho | a linha *"situação N no Harmonit"* |

🚨 **A coluna não diz *"situação N no Harmonit"*** porque a etapa é nossa — e as
17 continuam dizendo, então a informação não saiu da tela.

### O card aberto do chamado

Diálogo **próprio**, de 900px e duas colunas:

- **o que o cliente disse** — as respostas do formulário **por rótulo**
  (🚨 nunca a chave do Bitrix, que é coisa como `COMPANY_UF_CRM_1646332310941`);
- **as observações**, nas mesmas bolhas da OS, com anexo pelo mesmo caminho;
- **o histórico de etapas**, lendo o retrato — o título **de então**.

Três botões no pé:

1. **Finalizar Chamado** → a pergunta **Resolvido / Gerar OS / Não atendido**
   aparece **no lugar do botão**, e não num terceiro diálogo empilhado. ⚠️ O
   primeiro clique **não grava nada**. 🆕 10/12 (F14), dele: *"ao invés de
   perguntar se virou OS, trazer [...] 'Gerar OS'"* — na **Operação** o antigo
   "Não resolvido" (que só marcava `virou_os`) virou **Gerar OS**: abre o modal
   `GerarOsDoChamado.vue` com as 4 etapas da tela Operações do FPSL (Tipo ·
   Cliente pelo documento · Placas da base, com o recipiente de bancada nos
   perfis que o pedem · Prévia e Gerar), só para **Manutenção com Upgrade de
   tecnologia, com troca e no local**. O que o chamado sabe entra sozinho
   (documento, placas citadas, contato e descrição na observação). As rotas
   são as **mesmas do FPSL**, pela lista fechada de `chamado_gera_os.py`
   (`/api/paineis/operacao/chamado/{id}/gerar-os[/gerar|/fpsl/...]`,
   `rotas_chamado_os_1012.py`); a regra e a validação são as do FPSL. Nascida
   a OS, o servidor finaliza o chamado como **Virou OS** e grava o número num
   recado do chamado; sem OS nascida, o chamado fica aberto. Nas outras abas o
   "Não resolvido" continua.
2. **Abrir conversa** — empurra `/atendimento?numero=`, e a Caixa resolve o
   resto. ⚠️ **Sem telefone o botão não aparece**, em vez de oferecer um gesto
   que falha.
3. **Reabrir chamado**, no lugar do Finalizar, quando o card já está arquivado.

### O card arquivado

🔵 *"Resolvido encerra o card e ele esmaece e fica no fim da fila arquivado com
status de concluído"* / *"o status de 'Virou OS'"*.

**Esmaece, vai para o fim da própria coluna, e tem o selo com o nome do
desfecho.** 🚨 O selo não é enfeite: `opacity` não carrega informação, e
esmaecer sozinho não distingue Resolvido de Virou OS.

🚨 **Os dois SÓ MARCAM** — *"só marca; a OS é pelo Operação"*. Nenhuma rota de
chamado fala com o Harmonit, e é por isso que **Reabrir** é seguro.

### O arrasto entre os dois mundos

Card de OS não entra na `Chamados`; card de chamado não entra numa das 17. A
tela **recusa e diz por quê**, em vez de deixar a rota devolver 422 sem
explicação.

## Pós-venda — as abas de pipeline `PNL_1.2` e `PNL_1.3` (05/11)

🔵 Ele: *"a aba 'Operação' do Movizap é a mesma lógica para os demais: Pós-venda
- Abas - Permissão por abas"*, com as colunas de cada uma escritas por ele. E a
correção do menu, no mesmo dia: *"Aba no Menu Pós-venda = abas de pipeline:
Treinamento / Pós venda"* · *"só aba principal no menu. As demais são dentro
dela já."*

**No menu há UM item, "Pós-venda".** Dentro da tela, duas abas:

| aba | código | as colunas, na ordem dele |
|---|---|---|
| **Treinamentos** | `PNL_1.2` | Solicitação · Treinamento 1 · Treinamento 2 · **Entregue** |
| **Pós-venda** | `PNL_1.3` | Solicitação · Testes · Realizar Pós-venda · **Pós-venda Realizado** |

⚠️ **O `Agenda*` da primeira coluna é LIGAÇÃO, não nome**: ele respondeu *"Liga
na Agenda do MoviZap"*. As tabelas `agendamento` e `agendamento_os` já existem
(migrações 072/073), e o elo é frente própria. O título da coluna é só
*"Solicitação"*.

🚨 **NENHUMA DESTAS COLUNAS EXISTE NO HARMONIT**, e é a diferença inteira em
relação ao painel da Operação: lá as 17 colunas são situações da OS e **mover
escreve no ERP**; aqui mover escreve **só no nosso banco**. É o mesmo motor da
coluna `Chamados` (`movizap/pipeline.py`), que **não importa a ponte** — e há
trava provando.

### O que a tela tem

- **as abas**, só as que a pessoa pode abrir — a lista sai da permissão da
  sessão, a mesma fonte da guarda de rota. ⚠️ Com **uma** aba visível a barra
  **não aparece**: uma aba sozinha não é escolha.
- **as colunas**, com contagem, colapsáveis, 360px (3 por scroll em 1366px — a
  medida que ele aprovou na Operação).
- **o card**, arrastável entre as colunas. ⚠️ Card **finalizado não se move**:
  reabrir primeiro é o gesto, e oferecer os dois ao mesmo tempo deixaria o
  estado ambíguo.
- **o card aberto**, no mesmo diálogo da coluna `Chamados`
  (`DialogoDeChamado.vue`): as respostas do formulário por rótulo, as
  observações em bolhas com anexo, o histórico de etapas lendo o retrato, o
  seletor de etapa, **Finalizar**, **Abrir conversa** e **Reabrir**.

🚨 **O DIÁLOGO É COMPONENTE, e não uma segunda cópia:** duplicar o markup faria
a correção seguinte ter de ser lembrada em dois lugares — e é assim que uma das
duas apodrece. A extração está provada pelas **22 travas** da coluna
`Chamados`, que o exercitam pela tela da Operação.

### 🔴 As abas nascem vazias, e isso é estado — não defeito

A **origem dos cards** ficou em aberto por decisão dele (*"deixe em aberto,
depois veremos"*). Hoje `pos_venda` só recebe NPS e CES, e **nenhum formulário
alimenta Treinamentos**. A tela **diz** que não há card — quadro vazio que não
explica por que está vazio é `M12`. Quando ele disser de onde vêm, é
**configuração**, não código.

## 06/11 — `CFG_15.1` Permissão dos painéis

🔵 **Pedido dele:** *"em configuração, crie uma aba de permissão para os
paineis, ali vou definir quem pode ver o que e por aba tbm, como notará que o
pós venda ja possui abas"*.

**Uma grade.** Linhas = atendentes **ativos**; colunas = as telas do grupo
"Painéis", na ordem do registro. Uma caixa por cruzamento.

| coluna | de onde vem o nome |
|---|---|
| Operação | `PNL_1.1` |
| Treinamentos | `PNL_1.2` — **do banco** (`painel_aba.titulo`) |
| Pós-venda | `PNL_1.3` — **do banco**, e a coluna entra **recuada** (`aba_de`) |

🚨 **AS DUAS COLUNAS DO PÓS-VENDA TERIAM O MESMO NOME SEM O BANCO.** No
registro, `PNL_1.2` e `PNL_1.3` se chamam as duas "Pós-venda" (correção dele de
05/11: o item de menu é o do painel). O nome que as distingue mora em
`painel_aba.titulo` — e sem ele marcar uma das duas seria chute. É o detalhe
que ele antecipou: *"como notará que o pós venda ja possui abas"*.

🚨 **MARCAR NÃO GRAVA.** Marcar é dar acesso a dado de cliente; gravar no clique
transformaria um toque errado em concessão silenciosa. A linha alterada fica
destacada, com **Gravar** e **desfazer**, e o rodapé conta quantas linhas estão
pendentes.

⚠️ **A TELA REDESENHA DO QUE O SERVIDOR DEVOLVEU.** O `PUT` responde com a grade
**relida**, e não com um `ok`. Tela que confia no próprio palpite é como `M12`
começa.

⚠️ **SEM PARÁGRAFO DIDÁTICO** (decisão dele, 30/10: *"atrapalha o
profissionalismo"*). O que a tela escreve é ESTADO: o perfil de cada pessoa, o
código de cada coluna, **quem concedeu e em que dia** cada marca, e quantas
linhas faltam gravar.

🔴 **O que esta aba NÃO faz:** não cria conta, não muda perfil, não concede
nenhuma tela fora dos painéis, e não concede a si mesma.

## 06/11 — `PNL_1.4` Financeiro

🔵 **As dez colunas, na ordem dele** (*"do 1"*, e a lista sob o cabeçalho
"Colunas"):

`Nova solicitação` · `Contratos assinados` · `Contrato vinculado no financeiro`
· `Aguardando prazo` · `Aguardando Datascope` · `Em tratativa` · `Aguardando
terceiros` · `INADIMPLENTES` · **`Atendimento feito`** · **`Não atendido`**

🚨 **UMA ABA, E NÃO QUATRO.** O Pós-venda tem duas porque ele escreveu **duas**
listas de colunas. Aqui a lista é **uma**. ⚠️ O que havia antes sobre "abas do
financeiro" era o exemplo de permissão que ele mesmo marcou como *"Apenas
exemplo"*, e a lista do §2.1 do `MoviZap_Formularios_PLANO.md` (`Financeiro ·
Pagamento técnicos · Administrativo · Fornecedores`), que é de **formulários**,
não de etapas. Repartir dez colunas entre quatro abas inventadas seria escopo
meu. Aba nova é uma linha na migração e uma no `telas.py`.

🚨 **"INADIMPLENTES" ENTROU SEM A AUTOMAÇÃO.** Ele escreveu *"INADIMPLENTES
(Automação move para pipeline Cobrança)"* — o parêntese é **comportamento
futuro**, não parte do nome. E não dá para construí-lo hoje: o painel "Cobrança"
**não existe**, nem como tela nem no vocabulário (`painel_aba_painel_conhecido`
aceita só `operacao`, `pos_venda`, `contratual`, `financeiro`). Automação que
move card para pipeline inexistente não é automação, é perda de card. 🔴 Fica
como decisão dele. ⚠️ Há trava provando que **não há `Cobrança` em painel
nenhum**, para o dia em que alguém "lembrar" de ligar isso.

🚨 **DOIS FINS, e não um.** "Atendimento feito" e "Não atendido" são os dois;
marcar só a última diria que chegar em "Atendimento feito" não é terminar.
⚠️ `final` segue sendo só o fato no banco — nada na tela depende dele ainda.

## 06/11 — `PNL_1.5` Contratual

🔵 **As seis colunas, na ordem dele** (*"gere a mesmta tela do 'Financeiro' para
o 'Contratual' - seguindo o seguindo modelo para colunas"*):

`Elaborar contrato` · `Aguardando pendencias` · `Aguardando assinatura` ·
**`Assinado`** · **`Não assinado`** · **`Desistiu de cancelar`**

🚨 **DUAS LINHAS DA LISTA DELE NÃO ENTRARAM, E ISSO É LEITURA MINHA.** A lista
colada começava com *"Regras de automação e gatilhos"* e *"pesquisar"*. Li as
duas como a **moldura da tela de onde ele copiou** — o link de automação do CRM e
a caixa de busca —, por três razões: na lista do Financeiro, meia hora antes, a
linha equivalente era o cabeçalho literal **"Colunas"**; *"pesquisar"* vem em
minúscula no meio de títulos capitalizados; e as seis restantes formam um fluxo
fechado de contrato. 🔴 **Se eu errei, o conserto é uma linha da migração 097** —
e está nos Próximos Passos como **pergunta aberta**, não como fato. Há trava
provando que nenhuma coluna se chama "pesquisar" nem contém "gatilho", e é ela
que fica vermelha quando alguém corrigir a leitura.

🚨 **TRÊS FINS:** Assinado, Não assinado e Desistiu de cancelar.

⚠️ **A GRAFIA É A DELE:** "pendencias" sem acento, e "Desistiu de cancelar"
inteiro. Corrigir ortografia de rótulo ditado é renomear a coluna dele sem pedir
— e o rótulo é o que o operador procura com os olhos. Há trava para isso.

🔴 **OS TRÊS NASCEM VAZIOS, e é decisão dele:** *"as regras de criação de cards em
'financeiro', 'pós-venda' e 'Contratual' ainda ficam em branco mesmo"*. A
`PainelAba` escreve **"Nenhum card nesta aba ainda."** — quadro vazio que não diz
por que está vazio é `M12`.

### 🚨 06/11, achado POR ELE: as colunas não apareciam — o `meta.aba` QUE FALTAVA

🔵 Ele: *"não estão aparecendo as colunas de 'financeiro' e ' contratual'"*.

**A causa.** O `PainelAba.vue` descobre qual aba carregar em
`rota.meta?.aba || ''` — **não** em `meta.codigo`. As duas rotas que eu escrevi
levavam só `codigo` e `titulo`, porque copiei a forma do `meta` das rotas de
`/config`, que não têm `aba`, em vez das duas do Pós-venda, que têm. Com o campo
ausente, o código ficava **vazio** e a tela pedia `/api/paineis/aba/` sem código
nenhum: nenhuma coluna, e nenhum erro visível.

🚨 **TUDO O MAIS ESTAVA CERTO, e é isso que faz o defeito.** Entrada no registro,
item de menu, rota, permissão, **200** na API quando chamada com o código, as 10
e as 6 colunas no banco, e **2227 testes verdes**. O elo que faltava era o
**quarto**: quem devolve → quem grava → quem lê → **quem diz à tela o que ler**.
A casa já tinha catalogado os três primeiros (`campo novo não entra sozinho`);
este acrescenta o quarto.

**O conserto:** `aba: 'PNL_1.4'` e `aba: 'PNL_1.5'` no `meta`, mais
`largo: true` — que não é enfeite: o Financeiro tem **dez** colunas e sem ele o
quadro ficaria apertado na coluna de conteúdo.

🚨 **A TRAVA NOVA É ESTRUTURAL, e tinha de ser** (`rotas_painel_0611.teste.js`,
6 travas): ela **não cita** `PNL_1.4` nem `PNL_1.5`. Varre o roteador e cobra de
**toda** rota que monta a `PainelAba` quatro coisas — ter `meta.aba`, ter
`meta.aba == meta.codigo` (apontar para outra tela seria pior que tela vazia:
mostraria o conteúdo de um painel na permissão de outro), ter `largo: true`, e
ter `name == meta.codigo`. Assim o próximo painel não pode repetir o
esquecimento. ⚠️ Uma trava que citasse os dois códigos ficaria verde no dia
seguinte e seria inútil. **Reverter o `meta.aba` de uma das duas deixa 3
vermelhas** — forjado e pego.

⚠️ **E a prova não foi o teste:** foi `grep` no **bundle publicado**
(`frontend/dist/assets/index-*.js`), que agora contém `aba:"PNL_1.4"` e
`aba:"PNL_1.5"`. Suíte verde não prova tela (`M9`) — e aqui ela estava verde
enquanto a tela estava vazia.

---

## 11/11 — o painel da Operação depois do teste dele no navegador

🔵 Origem: o bloco que ele colou em 11/11, depois de exercitar o painel em
09/11. 🚨 **O teste dele no navegador achou o que a suíte não via** — de novo:
o card de chamado estava **inerte na tela com 22 travas verdes**.

### 1. 🚨 O card de chamado nascia esmaecido e sem aceitar clique

🔵 *"Card já nasceu esmaecido e portanto sem permitir interação *erro*. Precisa
nascer aberto para tratativa."*

**A causa era `null === null`.** `movendo` nasce nulo e **todo card de chamado
tem `numero_ordem` nulo** (o backend manda assim, de propósito), então
`movendo === card.numero_ordem` era verdadeiro **desde a montagem da tela** — e
a classe `.card--movendo` é `opacity: .55` **mais `pointer-events: none`**.

⚠️ **Por que as 22 travas de 05/11 não viram:** o jsdom não faz layout e
`pointer-events: none` **não impede `dispatchEvent`**. Um teste que clica passa
com o card morto na tela. As travas novas olham a **classe**, não o clique.

O mesmo defeito estava em segundo lugar: o `<select>` *Mover para* do card
aberto nascia desabilitado para card sem OS.

### 2. O diálogo do aviso da etapa

🔵 *"Apagar comentário: 'Não aviso de novo nesta etapa pelos próximos 10
minutos.'"* · *"Reduzir o tamanho do modal e centralizar botão"*.

- a frase saiu da tela; ⚠️ **o silêncio de 10 minutos continua existindo** —
  saiu só o anúncio dele;
- `.modal__caixa--curta` foi de **26rem para 22rem**;
- 🚨 **o botão estava à esquerda por causa do `space-between` do rodapé da
  casa**: com um filho só, `space-between` encosta o único botão na borda. A
  correção é `justify-content: center` **só neste modal** — o rodapé geral
  serve modais de dois botões, onde o `space-between` está certo.

A **7ª conferência do CSS publicado** guarda as duas coisas: nenhum teste de
tela alcança largura nem posição, porque o jsdom não faz layout.

### 3. O placar do checklist ganhou cor na observação

🔵 *"os marcados ficam com em verde e os não marcados ficam em vermelho"*.

A observação do checklist já existia (`[checklist] etapa — 2 de 3`, com ✓/✗).
Agora cada linha ganha classe pelo próprio sinal: `--feito` em verde
(`--ok-texto`, que é o tom que passa a norma de contraste) e `--falta` em
vermelho.

🚨 **O ✓ e o ✗ continuam no texto.** Cor sozinha não é portador — a mesma régua
da pílula do card (âmbar **e** luminosidade) e do item riscado **e** esmaecido.
⚠️ E vale **só** no recado do checklist: recado de pessoa que comece com ✓ não
é placar de etapa.

### 4. A placa aceita hífen e espaço dentro do padrão

🔵 *"Formato de placas com hife, espaço, etc além do atual"*.

📏 **Medido:** o buraco era só no **Mercosul**. `ABC-1234` e `SAVEIRO ABC1234`
já passavam (o texto é quebrado por `[^A-Z0-9]+` e basta um pedaço casar), mas
**`ABC-1D23` não passava de jeito nenhum** — quebra em `ABC` + `1D23`, e nenhum
dos dois é placa. Agora os **pares vizinhos** também são testados colados.
⚠️ Colam-se pares, nunca o texto inteiro: `SAVEIRO ABC1234` viraria
`SAVEIROABC1234` e o que é resposta certa passaria a ser recusa.

### 5. O texto do veículo, e a placa SEGUE OPCIONAL

🔵 O texto é dele: *"Para abertura de chamado é necessário informar o veículo
que deseja suporte, por gentileza selecione na lista acima. Caso o veículo não
apareça na listagem, entrar em contato via whatsapp"*.

🚨 **Entra como AJUDA do campo, não como recusa de envio** — ele decidiu no
mesmo dia que *"pode nascer sem a placa neste momento mesmo"*. Se a frase
virasse erro de envio, a tela diria *"é necessário"* sobre algo que não é.

📏 **E o *"estava dando erro sem placa"* foi medido:** em 09/11 houve um **400
às 08:50:48** e um **201 às 08:50:56**, oito segundos depois — e o que passou
foi a solicitação **2660, com 8 campos e `placas_conferidas` nulo**, ou seja
**um envio sem placa**. Enviar sem placa funciona, e `obrigatorio = false` está
certo no banco. O 400 de oito segundos antes foi **outra recusa**.

🚨 **E aqui estava o defeito de verdade: a frase da recusa não era registrada em
lugar nenhum.** O log tinha `POST … -> 400 em 36ms` e **nada sobre o motivo**.
Agora o handler do `DadoInvalido` escreve a frase em `warning`.
⚠️ **Vai a frase, nunca os valores enviados** — o corpo tem CNPJ, telefone e
e-mail, e log não é lugar de dado de cliente.

### 6. O contador de etapa do chamado acendeu

🔵 *"controle de atraso o contador de tempo de etapa"*.

🚨 **O contador estava na tela desde o Bloco C e nunca teve o que mostrar:** o
`paineis._card_do_chamado` mandava **`etapa_desde: None` fixo**, e todo card de
chamado dizia literalmente **`não medido`**. O dado sempre existiu na
`pipeline_passagem` (linha na criação, linha em cada movimento); faltava a
consulta.

⚠️ É **subconsulta**, e não `JOIN`: o `JOIN` multiplicaria as linhas e a
contagem de observações ao lado passaria a contar errado. Há trava guardando a
forma.
⚠️ **Card sem passagem continua dizendo "não medido"**, e não um zero — zero
diria que o card acabou de chegar.

### 7. O prazo de 24 horas úteis, janela fixa 08:30-17:00

🔵 *"Abrirá com prazo de 24hrs uteis (08:00 - 18:00) para conclusão, apenas
informativo do card e controle de atraso"*, e no mesmo dia: *"use 08:30 - 17:00
para calculo, será fixo"*.

A conta é do servidor (`movizap/horas_uteis.py`); a tela só desenha. Dois
motivos: fazer a conta nos dois lugares as faria divergir na primeira mexida, e
o navegador tem o fuso da máquina de quem olha, não o da operação.

🚨 **A jornada dos atendentes NÃO entra**, e é decisão dele. A jornada é **por
pessoa**, então dois cards iguais venceriam em horas diferentes e o card
mudaria de prazo ao ser transferido.

⚠️ **Feriado não entra:** não existe tabela de feriado no sistema, e um
calendário inventado erraria justamente nos feriados municipais, que são os que
fecham a operação. Só sábado e domingo saem da conta.

⚠️ **24 horas úteis não são um dia:** a janela tem **8,5 h**, então o prazo é de
**2 dias e 7 horas**. Um chamado aberto na segunda às 09:00 vence na **quarta às
16:00** — conferido em trava. Se o que ele quis dizer foi "um dia útil", o valor
é 8,5 e se troca em uma linha (`PRAZO_CHAMADO_HORAS`).

O card escreve **"vence em 7h 30min úteis"** ou **"atrasado há 1h 30min
úteis"**. 🚨 **A palavra "úteis" fica escrita**: 7h30 de prazo numa sexta às 16h
não são 7h30 de relógio, e sem ela o número parece errado.
⚠️ **Informativo:** não esmaece, não bloqueia, não muda a ordem da coluna.

### 8. Os campos Rastreamento e Devolução

🔵 *"Abaixo de 'Observações', criar um campo de texto chamado 'Rastreamento'"*
(etapa 677) · *"um campo de texto chamado 'Devolução' (...) Apenas para consulta
interna da operadora"* (etapa 15696).

📘 O modelo está no `docs/02` (`os_campo_da_etapa`, migração 099). Na tela:

- a seção fica **abaixo de Observações**, como ele desenhou, e **só existe**
  quando a etapa pede o campo ou quando já há valor escrito;
- 🚨 **quem diz qual etapa pede qual campo é o servidor** — a tela não tem a
  lista escrita. Duas listas divergiriam na primeira etapa nova, e a de cá
  desenharia caixa onde o servidor recusaria gravar;
- ⚠️ **o valor continua visível em outras etapas:** o rastreio escrito na 677 é
  justamente o que alguém quer ler depois, na 15747, quando o cliente pergunta
  onde está o item;
- a ajuda de cada campo **diz se ele vai ao cliente** — é a única diferença
  visível entre os dois, e sem ela a operadora não tem como saber;
- a tela **diz** que o código não vai para a OS do Harmonit, pela mesma razão da
  observação.

### 🔴 O que esta volta devolve para ele

1. **Exercitar no navegador** (`M9`): clicar no card de chamado (era o defeito)
   · ver o prazo e o contador · mover para etapa com checklist e ver o diálogo
   novo · marcar 2 de 3, mover, e ver a observação **colorida** · escrever um
   código em Rastreamento e achar a observação do sistema.
2. **As quatro decisões que ficaram abertas**, e nenhuma trava o que subiu:
   quem pode apagar observação e se o anexo segue visível para todos · subir o
   teto de 4 s da ficha (é limite, e é dele) · para quem vai o aviso de abertura
   de chamado · e os dois conflitos do mapa de etapa inicial por tipo de termo
   (as duas OS de ressarcimento, que **hoje nascem no Financeiro de propósito**,
   e a substituição, que gera **duas** OS).
3. 🔴 **O vermelho conhecido continua sendo DADO:** o `teste_cadastro`, pelo
   número de teste dele com dois cadastros.

---

## 11/11, segunda volta — as 23 respostas dele, e as 6 que já estão no ar

🔵 Ele respondeu as 23 dúvidas numeradas. O que subiu nesta volta:

### 1. ✅ O teto da leitura da ficha: 4 s → 20 s (resposta 4: *"sim, pode fazer"*)

🚨 Os 4 s estavam **errados para o caso que acontece**. A régua original
(*"melhor dizer 'não deu' em 4 s do que pendurar a tela"*) vale quando a demora é
anômala; medido em 09/11, sob exaustão do pool do Harmonit **cada leitura leva
~15,5 s**. Com 4 s, abrir o card **nunca** chegava à mensagem de erro do ERP.

**E a frase deixou de culpar a peça errada:** era *"o FPSL não respondeu no
tempo"*; agora é *"não veio resposta no tempo (20s). Quando isso acontece,
costuma ser o Harmonit sem conexão livre — pode tentar de novo"*.
⚠️ **Não afirma a causa** — diz *"costuma ser"*, porque o que se mede é só a
ausência de resposta.
⚠️ 20 s fica **abaixo do teto da escrita (25 s)**, que é o que de fato não pode
ser ultrapassado: a leitura é o primeiro passo dela.

### 2. ✅ Apagar observação (respostas 1, 2 e 3)

📘 O modelo está no `docs/02` (migração 101). Na tela:

- **qualquer pessoa com o painel apaga** (*"todos que tem acesso a visualização
  do painel"*), **sem janela de tempo** (*"pode ser apagada conforme disponivel
  mesmo"*) — as duas coisas **diferentes do chat interno**, onde só o autor
  apaga e só por 48 h;
- o balão vira **"Observação excluída"**, e o **owner** tem o botão
  **"ver o que dizia"** (molde exato do chat);
- 🔵 **a autoria fica visível para todos**: *"excluída por Iago em 11/11 10:00"*,
  ao lado de quem escreveu — *"é um dos objetivos, rastreabilidade"*;
- ⚠️ **o anexo some junto**, e a rota de download barra também: deixar
  `comprovante-pix.pdf` ao lado de "Observação excluída" devolveria pela legenda
  o que o apagar tirou;
- 🚨 **o recado do SISTEMA não tem o botão** — aquele texto é o log (checklist,
  prioridade, rastreio), e apagar log é apagar a prova;
- 🚨 **a frase da tela que dizia *"e não se apagam"* morreu** (`M12`): era
  verdadeira quando escrita, e é por isso que a entrega seguinte tem de voltar
  para matá-la. Agora diz *"Excluir mantém o registro de quem escreveu e de quem
  excluiu."*

### 3. ✅ A Solicitações passou a ser exclusiva do owner (respostas 20 e 21)

🔵 *"pode ser, mas deixe esclusiva ao owner mesmo assim"*. A `FRM_1.1` era
`equipe` desde 22/10.

✅ **E isso conserta o desencontro medido em 11/11:** a `FRM_1.1` era `equipe` e
a `PNL_1.1` — o painel que **aponta** para ela, com o link *"Ver o chamado em
Solicitações"* — é `owner`. O admin via a solicitação e **não** via o card.
⚠️ **Efeito:** o selo de solicitações novas no menu e o interruptor de aviso da
`CFG_11.1` deixam de existir para o admin. É consequência da decisão.

### 4. ✅ "Solicitação" → "Nova solicitação" (migração 100)

🔵 *"já tem na aba 1 'Solicitação' ajustar par 'Nova solicitação' para
padronizar"*. Vale para as duas abas do Pós-venda; o Financeiro já nascera
assim.
⚠️ **Renomear não reescreve o histórico**, e isso é a 093 funcionando: a
`pipeline_passagem` guarda o título como **retrato**. Passagem gravada antes
continua dizendo "Solicitação", que é o nome que a coluna tinha quando o card
passou por ela.

### 5. ✅ O número de teste voltou a ter um dono só (resposta 22)

🔵 *"pode deixar só o velasco o outro pode ocultar da base"*.
📏 **Medido antes de tocar:** o contato **91041** é o que tem a **ficha de
técnico com os 6 preços** de 04/11 — ficou. O **198394** (*"Iago Do Ó"*,
`origem: movizap`, mesmo cliente Velasco, sem ficha, sem preço) saiu.

🚨 **O que resolve é tirar o TELEFONE, não o `ativo`:** o
`cadastro.por_telefone` **não filtra por `ativo`** — inativar sozinho deixaria o
número ambíguo para quem atende, que é o problema de verdade. O contato **não
foi apagado**: saiu a associação do telefone e ele ficou `ativo = false`, com a
linha de volta impressa no log da operação.

⚠️ **Consequência dita:** a conversa que aponta para o 198394 continua lá;
mensagem **nova** daquele número passa a resolver para o 91041. Juntar as duas é
gesto dele.

✅ **Com isso a suíte do MoviZap ficou 100% verde: 2303 Python, nenhum vermelho**
— o `teste_cadastro` era o único, e era **dado**.

### 🚨 Os três defeitos meus desta volta, todos pegos pela própria suíte

1. **Quebrei um bloco de comentário** ao reescrever o cabeçalho do
   `passagem.py`: troquei texto dentro de um bloco `#` por linhas **sem** o `#`,
   e o Python leu duas delas como código indentado. Pego pelo `py_compile`.
2. **Importar a sessão derrubou 4 suítes inteiras na coleta.** O
   `PainelOperacao` passou a ler quem está logado, e o `estado/sessao.js`
   importa `quandoPerderSessao`/`definirToken`/`temToken` do `api/cliente.js` —
   que os mocks daqueles 4 arquivos não declaravam. ⚠️ **Consertei a fixture, e
   o molde já existia** no `abas_do_painel_0611.teste.js` desde 06/11: eu não vi
   e repeti o buraco em quatro arquivos.
3. 🚨 **`atendente.owner` é coluna GERADA** (`perfil = 'owner'`, migração 025), e
   minha fixture tentava `SET owner = true` — o banco recusa com
   `GeneratedAlways`, e as 15 travas novas caíram no setup. **Quem faz alguém
   owner é o PERFIL.**


---

## `CFG_17.1` Checklist de Cards — 11/11

🔵 Sugestão minha que ele aceitou: *"boa sugestão, pode fazer uma outra aba só
para isso de 'Checklist de Cards' vamos centralizar os fixos ali"* ·
*"sim, toda tela nova nasce somente owner"*.

🚨 **A TELA NASCEU PARA ROTAS QUE JÁ ESTAVAM NO AR SEM PORTA.** As três de modelo
do checklist existem desde 04/11 com permissão da Geral, e **ninguém nunca pôde
usá-las**: não havia tela, e `grep checklist/modelo tests/` dava **zero**.
Acrescentar item na lista de uma etapa só era possível escrevendo migração.
⚠️ **Código no ar sem porta e sem trava é pior que código ausente: parece
pronto.**

### O que a tela mostra

- **as 17 etapas, inclusive as vazias** — tela que só mostra etapa com lista não
  deixa acrescentar na que está vazia, e são as vazias que ele precisa
  preencher. ⚠️ A coluna `Chamados` **não entra**: não é situação do ERP.
- uma etapa aberta por vez, com selo contando **só os itens ativos**;
- a etapa sem lista **diz o que a falta causa**: *"o card não mostra o botão do
  checklist, e mover para cá não dá aviso"*;
- o item **desativado aparece, riscado**, com *"fora da lista — segue nos cards
  que já o tinham"*. 🚨 Esconder faria a tela mentir sobre o que existe;
- a ação se chama **"Desativar"** / **"Reativar"**, por extenso. ⚠️ Um ✕
  pareceria apagar, e **apagar é o que esta tela não faz**;
- **um campo de acrescentar POR ETAPA**, e não um compartilhado: com um só,
  escrever e trocar de etapa levaria o texto para a etapa errada.

### O que ela NÃO faz, e diz

A linha de estado é **uma só**: *"N de 17 etapas com lista · vale para os
próximos cards"*.
🔵 **E é uma linha de propósito:** ele já tirou texto explicativo de tela **três
vezes** (*"atrapalha o profissionalismo"*), e a régua da casa é que a tela diga
o **estado**, não ensine a regra. O que o item desativado faz nos cards antigos
está escrito **na linha dele**, onde é estado.

⚠️ **Mudar o texto não reescreve card já aberto** (o item do card é cópia,
migração 090), e **acrescentar é aditivo**: o item novo entra na próxima abertura
daquela etapa, inclusive em card que já estava aberto, sem tocar no que está
marcado.

### A permissão

A escrita passou de `CFG_7.1` (Geral) para **`CFG_17.1`**; ler continua
`PNL_1.1`, porque o card precisa saber onde há checklist.
🚨 **E o docstring da rota continuava dizendo "a permissão é a da Geral"** —
mentira que a trava nova pegou (`M12`), porque ela afirma que `CFG_7.1` **não
aparece** mais na fonte daquelas rotas.


---

### 🔵 03/12 — o escopo do checklist, na `CFG_17.1` e no card

| texto | onde |
|---|---|
| *"só Ressarcimento"* (selo âmbar) | `ChecklistDeCards.vue`, na linha de cada item escopado |
| *"Toda OS desta etapa"* / *"Só Ressarcimento"* | o `<select>` do campo de acrescentar, na `CFG_17.1` |
| *"[ressarcimento] O.S. N movida automaticamente do Financeiro para Pendente de ação da Movisat."* | observação do card, nos **dois** painéis |

🚨 **O selo do escopo tem de aparecer.** Sem ele a etapa 16487 mostraria 4 itens
que, na operação, só surgem no ressarcimento — e quem editasse concluiria que
toda OS daquela coluna os recebe.

🚨 **O TEXTO DA OBSERVAÇÃO MUDOU PORQUE O GESTO MUDOU** (`M12`). Ele dizia
*"Card aberto a partir da O.S. N, que nasceu no Financeiro"*, e a rotina deixou
de abrir card nenhum em 03/12. ⚠️ E ele fala do **movimento**, não de um dos
lados, de propósito: `os_observacao` é chaveada por `numero_os`, então a mesma
frase é lida no card do Financeiro e no da Operação — e assim é verdadeira nos
dois.

⚠️ **O escopo é declarado no servidor** (`ESCOPOS_DO_CHECKLIST` em `main.py`), e
não no frontend: um id de problema do Harmonit escrito na tela seria uma segunda
fonte para a mesma lista. Escopo sem nome cadastrado aparece como
*"problema N"* — id cru, nunca em branco, que é a régua do grid do FPSL para
estado desconhecido.

⚠️ **A `.pilula--escopo` é declarada no próprio componente**: a `.pilula` é
scoped por componente nesta casa, e herdar deixaria o selo sem estilo — e
nenhuma trava pegaria, porque o jsdom não faz layout. A regra do `<select>`
precisa do `.etapa__novo` na frente, senão a vizinha
`.etapa__novo .campo__entrada { flex: 1 1 14rem }` ganha por especificidade e
empurra o botão para a linha de baixo.

## `CFG_16.1` Disparos Operação — 11/11

📘 O modelo está no `docs/02` (`etapa_mensagem`, migração 102).

🚨 **É A ÚLTIMA CONFERÊNCIA QUE EXISTE ANTES DE O CLIENTE RECEBER.** Com o
interruptor ligado, mover um card para a etapa **envia**, sem outra confirmação.

### O que a tela mostra

- a linha de estado: **N de 17 etapas ligadas · canal whatsapp · vai para o
  cliente** (os três vêm do servidor, para a tela não os afirmar por conta
  própria);
- 🔵 **a nota que ele pediu**: *"Nenhuma destas mensagens vai ao técnico."*;
- o selo de cada etapa diz **"Ligado" / "Desligado" por extenso** — a diferença
  aqui é *fala com o cliente* ou *não fala*, e cor sozinha não carrega isso;
- os **botões de variável**, com a grafia dele, que inserem no texto;
- 🚨 **o texto RESOLVIDO com valores de exemplo** ("João", "17105",
  "AA123456789BR"): ler `{{Nome}}` não diz nada sobre o que o cliente vê;
- **Salvar texto** só habilita quando o texto **mudou** — gravar aqui é mexer no
  que o cliente vai receber, e um `v-model` direto gravaria a cada tecla;
- 🚨 **Ligar fica desabilitado sem texto**, e o servidor recusa com frase, e o
  banco recusa de novo.

⚠️ **Nenhuma etapa tem texto hoje**, e nenhuma está ligada: é o tempo 1 que ele
pediu. O texto do rastreio que ele passou em 04/11 não sobreviveu em documento
nenhum, e ele disse *"depois colo"*.

---

## 🆕 17/11 — O AVISO AO CLIENTE PASSA A SER PERGUNTADO (`PNL_1.1` + `CFG_16.1`)

🔵 Dele: *"quando o card for movido e houver disparo de mensagens perguntar em
caixa de diálogo (se tiver ligado o interruptor) 'Deseja enviar aviso ao
cliente?' Se Sim = abre a mensagem que será enviada e permite edição rápida dela
e o botão enviar envia para o numero que estiver como contato na OS e depois do
cliente. Se clicar não, não envia nada."*

🚨 **O INTERRUPTOR PASSA A SIGNIFICAR "PERGUNTA", NÃO "MANDA".** Isto **inverte,
com autorização, a decisão de 11/11** (*"ao ligar o interruptor, sairá
automaticamente como na regra"*) e **restaura a régua da Área F de 04/11**:
confirmar antes de cada envio. Está escrito no `disparo_etapa.py`, no
`passagem.py`, na migração 111 e nos testes, para ninguém "consertar" de volta
achando que é engano.

**O fluxo:** mover (arrastar ou pelo modal) → o ERP aceita → se a etapa de
destino tem disparo **ligado e com texto**, a resposta traz
`disparo: {pergunta, texto, telefone, destinatario}` e o `passagem_id` → a caixa
abre → **"Sim, ver a mensagem"** mostra o texto editável, o destinatário e o
contador → **Enviar** manda. **"Não enviar"** registra no card que ninguém foi
avisado.

🚨 **MOVER NÃO AVISA MAIS NINGUÉM.** O `passagem.mover` só chama o
`preparar_da_etapa`, que **não fala com o cliente** — há trava no fonte provando
que o mover não cita `enviar_preparado`, `enviar_da_etapa` nem
`iniciar_conversa`, e a função que enviava **deixou de existir**.

🚨 **A CAIXA VEM DEPOIS DO MOVER, NUNCA ANTES** — a mesma régua do aviso de
etapa de 04/11. O card já mudou de situação no ERP quando ela abre; pedir
confirmação antes faria o arrasto parecer travado.

🚨 **DOIS PASSOS, porque ele pediu dois:** o primeiro **não mostra a mensagem**.
Quem vai clicar "Não" não precisa ler nada.

⚠️ **FECHAR SEM RESPONDER (Escape) NÃO ENVIA E NÃO REGISTRA.** O servidor só
decide no POST: sem clique, a passagem fica sem decisão — e "sem decisão" é
exatamente "ninguém foi avisado". O que **não** acontece é o card afirmar que
alguém escolheu.

⚠️ **O NÚMERO NÃO VIAJA DA TELA.** Só `passagem_id`, `enviar` e o texto: o
destinatário é rederivado da OS no servidor. É o que garante o *"por enquanto
somente cliente"* sem depender desta tela — e tem trava no teste.

🚨 **A caixa é a de cima** (`.modal--disparo`, `+30` sobre o `--z-modal`), e a
conferência de CSS publicado guarda essa soma: é a única caixa desta tela que
manda mensagem irreversível, e caixa invisível atrás de outra já foi defeito
aqui em 05/11.

### As chaves das mensagens

| chave | de onde vem |
|---|---|
| `{{Contato: Primeiro nome}}` | primeiro nome do contato; sem nome cai em *"tudo bem"* |
| `{{Nome}}` | **o número da OS** (parece nome de pessoa e não é) |
| `{{Código de envio/acompanhamento transporte}}` | o campo da etapa 677 |
| `{{Termo}}` | 🆕 o `TERMO nnnn` da **descrição da OS** |
| `{{Serviço Técnico}}` | 🆕 o texto **antes do primeiro `:`** da descrição |
| `{{Veículo e Placa}}` | 🆕 `veículo - placa`, do 2º e do 1º segmento da descrição |

📏 **Por que a descrição, e não a ficha:** medido em 6 OS reais em 17/11,
`ficha.placas` veio **vazia em 6 de 6** (a placa vem da oficina, e só 236 de 572
OS têm oficina) e `ficha.problema` veio como **número** (7502), não como nome. A
descrição trazia tudo em texto, e o formato não é adivinhação — são os
`descricao_template` do FPSL que o escrevem.

⚠️ **MANUTENÇÃO NÃO TEM TERMO** (não vem de contrato): `{{Termo}}` sair vazio
nela é certo, não defeito. Medido: 1 das 6 OS da amostra tinha TERMO.
⚠️ **Risco medido:** o nome do veículo pode conter ` | ` (`M. BENZ | 314 CDIS
TREET C`) e aí o segundo segmento perde a cauda. A placa, que é o primeiro, foi
consistente em 3 de 3 descrições legíveis.
⚠️ **A guarda do serviço é ESTRUTURAL:** o prefixo só vale se houver `|` depois
dos dois pontos. Sem isso, *"Cliente pediu análise: fazer o que der"* viraria
"Cliente pediu análise" como serviço na mensagem ao cliente.

### Para quem vai

Um envio, com reserva (decisão dele): **o contato da OS** manda e, faltando, **o
telefone do cliente cadastrado**. 📏 Medido: **819 dos 960** clientes têm
telefone por esse caminho.

### Quando a caixa NÃO aparece

`pergunta: false` não é erro — é "não há o que perguntar", e o motivo vai para a
observação do card (menos "desligado", que é o estado normal de 17 das 17 etapas
e só faria ruído). 📏 O motivo mais comum depois de "desligado" é a ficha da OS
não responder: **3 de 6 leituras falharam** na medição de 17/11 (pool do
Harmonit).

### A ficha do técnico

A tabela de preço passou a ter **15 serviços** com os nomes dele (migração 110,
ver `02_Modelo_Dados.md`). O texto de ajuda da tela não mudou e continua certo:
*"Campo em branco significa que ele **não oferece** o serviço — diferente de
cobrar zero."*

⚠️ **Nenhuma etapa tem texto hoje, e nenhuma está ligada.** Ligar é dele, depois
de validar as mensagens em tela.

## `PNL_1.6` — Serviço dos técnicos

🔵 18/11, dele: *"Nova aba2 no painel do Financeiro Movizap: 'Serviço dos
técnicos'"*. Cinco colunas, e a unidade que atravessa todas é o **artefato de
pagamento**: um serviço pago a um técnico numa OS, com **Orçamento · OS ·
TERMO · valor** — a ordem que ele escreveu.

**1. Movimentação.** 🔵 *"Rotina automatizada visita todas as OS das ultimas
24hrs e vai agrupando os dados. Cards são gerados por técnico
automaticamente."* Um card por técnico, **permanente**, acumulando o histórico.
Dentro dele, 🔵 *"o filtro de datas (...) só quero fechar de 16-18/11/26 filtro
isso e flego"* — a data é a do **serviço**. Caixas de seleção e o botão
**Preparar os marcados**.

📏 No primeiro dia, medido contra o cache de 633 OS: **79 artefatos** em **9
cards**. Franck com 40 (R$ 3.430,00 + R$ 933,10), e um card *"sem técnico
identificado"* com **21** somando **R$ 2.581,90** sem destinatário. 🚨 Esses 21
são o funil que ele mandou consertar em 11/11 (70 → 16 → 8 OS): aqui eles
aparecem em vez de serem descartados, e o card **não** tem botão de preparar —
sem técnico não há a quem pagar.

**2. Preparação.** Um lote por técnico. A conferência é da situação da OS, com
**porta dupla**: a etapa NOSSA 2322 (*Serviço Realizado*) **ou** uma das três do
Harmonit — 15696, 16490, 15694. 🚨 O Fechamento antigo exigia **só** a 15694, e
foi isso que derrubou 70 OS para 16. 🔵 *"confirmar 1 a 1 na tela modal"*, com
**ciente** ou **remover** (que pede justificativa e devolve à coluna 1 em
laranja). O botão é **Auditar**, e 🔵 *"move o card somente com os cientes"*.

**3. Validação.** Traz a situação do DataScope e o campo de comprovante: 🔵
*"Após o envio do anexo, abre o campo que pede o valor inserido no documento"*.
O semáforo dos valores, com as três regras dele: **verde** = conformidade,
**amarelo** = divergência ou ausência, **vermelho** = *"valor a pagar maior que
recibo"*. 🔵 Remover aqui volta para a **coluna 1**, não para a 2. Botão
**Montar Arquivo**, e **Atualizar** em todo card.

**4. Procfy.** O `.xlsx` com as 14 colunas do modelo dele, um por técnico.
🔵 *"pode gerar com elas em branco nesse momento, pois podem preencher a mão por
informação confidencial ou depois nos passar"* — as quatro colunas do cadastro
do Procfy (`Categoria`, `Contas bancárias`, `Modo de pagamento`, `Centro de
Custo`) saem vazias e a tela **diz quais**.

**5. Pagamento enviado.** O card retém os artefatos; reabrir gera um arquivo
novo sem os removidos, e os removidos voltam à coluna 1.

🚨 **Todo gesto grava evento** (`pagamento_evento`): este fluxo move dinheiro e
avisa gente de fora (a correção no DataScope dispara os webhooks deles e manda
push ao técnico). 🔵 *"deve ter o log de quem faz o que SEMPRE"*.

### ✅ 19/11 — A rota do quadro estava ENGOLIDA pelo curinga (NO AR)

🔵 Ele, olhando a tela: *"a tela não aparece no movizap. a aba aparece mas o
conteúdo não"*.

📏 Medido no log de produção:

```
19/11 08:12:14  GET /paineis/servico-dos-tecnicos       -> 200   (a tela abre)
19/11 08:12:14  GET /api/paineis/servico-dos-tecnicos   -> 400   "Painel desconhecido."
```

🚨 **O FastAPI casa na ORDEM DE REGISTRO.** `@app.get("/api/paineis/{painel}")`
estava declarada na linha **5481** e `quadro_do_servico` na **6810**: o curinga
comia `servico-dos-tecnicos` como se fosse o nome de um painel, e o
`paineis_mod.quadro` recusava. A tela trata o 400 como erro e não desenha —
quadro vazio nunca.

⚠️ **Só o GET do quadro estava preso.** As outras 13 rotas da aba são POST ou
têm dois segmentos, e o curinga é GET de um segmento só.

**O conserto:** `quadro_do_servico` foi movida para **antes** do curinga, com a
razão escrita no código. Nada do corpo mudou.

⚠️ **Por que as conferências de 18/11 não pegaram:** elas olharam sintaxe,
import de verdade, **contagem** de rotas (14+14), registro × roteador, tabelas,
migrações, resíduo e serviços. **Contar rota registrada não é pedir uma rota**,
e a ordem é invisível na leitura do arquivo. A trava que nasceu disso é a
**varredura de sombra** — está no `00_Metodologia.md`.

**Travas que entraram:** `tests/teste_rota_servico_dos_tecnicos.py` compara os
índices em `app.routes` **e** faz o GET proibindo a frase do erro.

---

### 📏 19/11 — O ALCANCE da varredura da aba 2: não há corte de data

🔵 Pergunta dele: *"a aba nova do financeiro precisa de uma data início para
exibir os dados - qual está usando atualmente?"*

**Nenhuma.** A varredura não tem corte de data. Ela lê o cache `os_historico` e
filtra por três coisas: OS não excluída, com `materiais_json`, e pagamento + km
maior que zero. O parâmetro é `horas`:

| chamada | `horas` | alcance |
|---|---|---|
| o botão *"Buscar serviços"* | `None` | **o cache inteiro** |
| a varredura da madrugada | `24` | filtra por `atualizado_em` (quando a OS mudou), **não** pela data da OS |

🚨 **A da madrugada nunca rodou**: não existe linha no `crontab` (conferido em
19/11, 53 linhas, nenhuma delas). Hoje só o botão alimenta a coluna 1.

📏 O que isso produziu, medido em 19/11 14:15:

| | |
|---|---|
| artefatos | **79** — 78 em *movimentação*, 1 em *validação* |
| lotes · eventos | **2 · 7** |
| data da OS | **05/08/2026 a 17/11/2026** |
| universo varrido | 633 OS com materiais, de 08/2022 a 18/11/2026 |

Os filtros *"de / até"* da tela nascem vazios e peneiram **só o que já está na
tela**.

⚠️ **Comparação:** a Operação tem data matriz própria,
`config.painel_operacao_desde` (hoje `2026-11-10`), e só o owner muda. **A aba 2
não tem equivalente**, e se vai ter — e se o corte é na varredura ou só na tela
— é decisão dele, em aberto.

---

### ✅ 19/11 — "A OS no Harmonit" no card aberto das abas (NO AR)

🔵 Ele: *"nos cards do financeiro, aba1, faltam trazer os dados das OS para os
cards, no menu da direita do card aberto"* · *"igual os cards que são de OS do
operacional"*.

🚨 **Defeito de OMISSÃO:** o card do Financeiro **tem** OS (`numero_os`), a
Operação lia a ficha dela no ERP desde 29/10, e o diálogo das abas nunca pediu
essa leitura — a coluna da direita tinha só as passagens de etapa.

| camada | o que mudou |
|---|---|
| `movizap/main.py` | o corpo de `ficha_do_card` virou `_ficha_da_os`; nasceu `GET /api/paineis/operacao/chamado/{card_id}/os` |
| `componentes/DialogoDeChamado.vue` | a caixa **"A OS no Harmonit"** com os 4 temas da Operação, e as classes `temas__*` **redeclaradas** |

**O contrato da rota, e cada cláusula é uma trava:**

1. 🚨 **O número da OS sai do CARD, não da consulta.** Aceitar `numero_os` de
   fora deixaria quem alcança uma aba qualquer ler qualquer OS do ERP. Mandar
   `?numero_os=99999` é ignorado.
2. ⚠️ **A permissão é a do CARD** (`_exigir_aba`), não `PNL_1.1` — a régua de
   05/11. A `/api/paineis/operacao/ficha` **não foi afrouxada**, e é por isso
   que a rota nova precisou existir.
3. 🚨 **Card sem OS é 404 com a frase**, e a tela simplesmente não desenha a
   caixa. Falha do Harmonit vira **erro escrito**, nunca caixa vazia — e não
   derruba o card, que é lido do nosso banco.
4. ⚠️ **As classes `temas__*` foram redeclaradas no componente**: as da Operação
   vivem no `<style scoped>` daquela tela e não alcançam este diálogo. É a lição
   de 05/11 com o `max-width` e a de 12/11 com a `.pilula`.

**Travas:** `tests/teste_ficha_da_os_do_card.py` (o número sai do card, consulta
de fora é ignorada, card sem OS é 404, sem login é 401) e
`src/os_no_card_da_aba_1911.teste.js` (7 testes de tela: os quatro temas, o
vazio dito, o Agendamento apagado com a razão, erro do Harmonit escrito, e o
chamado de verdade sem a caixa).

📏 Provado ao vivo em 19/11: `GET /api/paineis/operacao/chamado/1301/os` → `200`
às 08:29:26 e às 11:26:13, com descrição real do ERP (*"RESSARCIMENTO: placas:
RVF 5G49 | 007933929 (Suntech ST310)"*), solução técnica presente e 1
observação.

---

### ✅ 19/11 15:00:37 — A aba 2 no padrão da aba 1 (NO AR)

🔵 Ele: *"corrija o layout definitivo da aba 2"*, depois de
*"nem o cabeçalho aparece isso é absurdo pela documentação que tem!"*.

📏 A tela foi de **534 para 1.556 linhas**. O que entrou: tira de abas, busca
com *"casou por"*, dois ordenadores, casco de 360px recolhível com contagem,
dados da OS no artefato, comprovante, prévia do Procfy e a caixa da OS.

🚨 **Por que o cabeçalho parecia não existir, medido:** a tela antiga **tinha**
`<header>` e `<h1>`. O que faltava era o campo **`abas`** no retorno do
`quadro()` — sem ele não há tira, e a `PNL_1.6` era um beco sem volta para a
aba 1 (ela não está no menu, por desenho: `aba_de: PNL_1.4`). O `h1` passou a
ser **"Financeiro"**, o nome do painel, com a aba atual marcada **por borda**,
nunca por cor sozinha.

**As quatro variáveis de CSS que não existiam saíram.** 📏 Eram **0 definições e
11 usos**; no CSS publicado agora há **zero** ocorrência de `var(--sucesso)`,
`var(--perigo)`, `var(--r-2)` e `var(--r-3)`. Isso devolve o **verde** do
checklist completo, o **vermelho** do *"atrasado"* e o **raio** do canto —
**também na aba 1 e na Operação**, porque o `CorpoDoCard.vue` desenha as três.

⚠️ **O que ficou faltando no padrão, e é divergência da ABA 1, não da aba 2:**

| tela | header | `h1` | AjudaDaTela |
|---|---|---|---|
| **Operação** (a referência) | `tela__cabecalho`, com identidade × controles | `--txt-xl` = 20px | **sim** |
| aba 1 (`PainelAba.vue`) | `painel__topo` | `--txt-lg` = 16px | não |
| aba 2 | `painel__topo` | `--txt-lg` = 16px | não |

O token `--txt-xl` tem escrito nele *"título de tela"*. Das 41 telas, **25 têm
`AjudaDaTela`**; as duas de painel de aba estão entre as 16 que não têm.
🔵 **Decisão dele em 19/11: alinhar em TODAS, e o padrão da Operação passa a ser
o padrão.** Não feito ainda.

🚨 **E a lição de método que custou isto:** a auditoria que eu fiz comparou a
aba 2 **com a aba 1**, tomando a aba 1 como padrão. Por construção, ela não vê
divergência que a aba 1 tenha — os 8 achados eram todos *"aba 2 ≠ aba 1"* e
**nenhum** era *"aba 1 ≠ Operação"*. **Varredura de padrão se faz contra a
Operação, por lista nominal escrita antes do código** (`M11`).

---

### ✅ 19/11 15:14:33 — O filtro de data fazia os cards sumirem (NO AR)

🔵 Ele, usando a tela **depois** de eu publicar: *"ao usa o filtro de data na
aba2 os cards somem - precisa fazer um audit decente dessa aba"*.

🚨 **A causa não era a comparação de datas — era o CAMPO.**
`<input type="date">` dispara `input` **a cada dígito do ano**: digitar 2026
produz `0002-11-19`, `0020-…`, `0202-…` antes de `2026-…`. Com
`até = 0002-11-19`, **todo** artefato é maior que o limite e cai fora. O card
esvazia na cara de quem está digitando.

⚠️ **Eu li a lógica do filtro antes de publicar e ela estava correta.** Estava
mesmo: `isoDaData` converte `dd/mm/aaaa` certinho e a comparação é ISO com ISO.
**O defeito estava no gesto, e ler a fonte não alcança gesto.**

**Duas travas, independentes de propósito:**

1. o campo passou a escutar **`change`** (só valor commitado);
2. **limite com ano antes de 1900 é limite que NÃO EXISTE** (`limiteValido`) —
   sem isto, colar uma data torta ou um teclado que comita cedo repete o
   sintoma.

**Seis travas de TELA**, em `src/aba2_padrao_e_servicos_1911.teste.js`: a
sequência do ano parcial não filtra nada · ano implausível commitado não esvazia
· data plausível filtra de verdade · **o card continua na coluna sem nenhum
artefato à vista e DIZ** *"Nenhum artefato à vista com este filtro"* (card vazio
é informação; card ausente é a tela mentindo) · o contador acompanha · limpar
devolve tudo.

📏 **Provado na ordem certa:** rodei os testes novos **contra a produção antes
do conserto** e dois ficaram vermelhos com a queixa dele
(`expected '…' to contain 'OS 16689'`). Depois do conserto: **25 verdes** no
arquivo, **946 em 53 arquivos** na suíte inteira, as 9 conferências de CSS.

---

## 25/11/2026 — os 19 botões da aba 2 (`PNL_1.6`) e a trava que impede o terceiro

🚨 **A CAUSA NÃO ERA GOSTO: `botao--fraco` NÃO EXISTE EM CSS NENHUM.** Medido em
25/11 — não está no `tokens.css`, no `base.css`, no `componentes.css`, no
`<style scoped>` da tela nem no CSS publicado. Os **19** usos renderizavam como
`.botao` base, com cara de **primário**: uma tela com 19 primários não diz qual
é a ação principal de cada bloco. Isso passou por 3.898 testes verdes e pelas 10
conferências de CSS, porque **classe inexistente não dá erro** — o navegador
ignora e o `jsdom` não faz layout.

**A regra aplicada, uma só:**

| intenção | classe |
|---|---|
| ação que FAZ algo (atualizar, ver prévia, marcar, ciente, anexar, remover) | `botao--contorno` (13 usos) |
| desistir, fechar, limpar | `botao--fantasma` (8 usos) |
| **a** ação principal do bloco | `botao` puro (Preparar, Salvar, Baixar o arquivo, o Remover já confirmado) |

E **`botao--mini` saiu** (2 usos + a regra scoped): na aba 1 há **um** tamanho.
Ícone `bi` antes do texto nos botões de ação dos cards, **com o texto mantido** —
ícone sozinho exigiria `title` + `aria-label`, e rótulo que some é regressão
(`M10`).

### A 11ª conferência do `conferir_css_publicado.mjs`

`todaVarianteDeBotaoUsadaTemRegra` — **falha o build** quando um `botao--*` usado
em `class=`/`:class=` de qualquer `.vue` não tem regra no CSS publicado. É a
forma da conferência do `var()`: mede a **cadeia**, não uma regra que já quebrou.

⚠️ Ela varre só o que está em `class=`, de propósito: o arquivo inteiro pegaria o
nome escrito em **comentário** (este projeto documenta o defeito no comentário,
inclusive o `botao--fraco` que acabou de sair) e reprovaria por causa de texto.

📏 **No primeiro dia ela achou um segundo caso, fora da aba 2:**
`botao--acento`, 3 usos no `Email.vue` (*Nova mensagem*, *Salvar assinatura*,
*Mandar*), declarada em lugar nenhum. A classe **saiu** — os três já renderizavam
como `.botao` base, que é o visual de ação principal desta casa, então tirar o
nome morto **não muda um pixel**. Se ele quiser um acento próprio ali, é uma
variante que exista, por botão — decisão dele.

### O que NÃO foi feito, e por quê

🔴 **A toolbar do card aberto continua em duas faixas** (as ações e, abaixo, o
`Fechar`). O molde citado — `.modal__rodape` + `.modal__agir` — é **`scoped` no
`PainelOperacao.vue` e no `DialogoDeChamado.vue`**: copiar os nomes para cá daria
marcação **sem estilo nenhum**, que é a armadilha da `.pilula`. E juntar tudo numa
faixa exige mover o `Fechar` para **dentro dos dois braços** do diálogo
(`movimentacao` e o `v-else`) — duas cópias do mesmo botão, e no dia em que
nascer um terceiro braço o diálogo fica **sem porta de saída**. Fica para quando
ele olhar a tela e disser se o arranjo atual incomoda.

---

## 25/11/2026, parte 2 — a UX aprovada no mockup: topo, card e quadros de ação

🔵 Ele, depois de ver o `Desktop\Mockup_PNL16_2511.html`: *"Todo proposto está
ótimo - pode seguir"*, com o retorno bloco por bloco: *"1b igual para ambas"* ·
*"o nome do tecnico pode ter o mesmo destaque que os cards do OP com o Termo"* ·
*"os cards fechados na aba1 do financeiro ja tem o modelo ideal"* · *"faltam
recursos no topo da aba1 tbm"* · sobre as ações do card aberto, *"está terrivel
kk deixe os botões alinhados, talvez um menu mais bonito ou até com informações
sobre cada, separado por quadros"*.

🚨 **ISTO SUBSTITUI o "o que NÃO foi feito" da parte 1 deste mesmo dia**, onde eu
escrevi que a toolbar ficaria em duas faixas. Ela não ficou — o arranjo novo
está no ar, com a trava que o risco dele pedia.

### O topo (G2) — e ele mudou os QUATRO painéis de aba

| recurso | Operação | aba 1 (antes → agora) | aba 2 (antes → agora) |
|---|---|---|---|
| balão de ajuda | tinha | **faltava → tem** | **faltava → tem** |
| busca | tinha | **faltava → tem** | tinha (linha de baixo) → **no topo** |
| ordenador | tinha | **faltava → tem** | tinha (linha de baixo) → **no topo** |
| contagem | por coluna | pílula → **"x de y" quando filtra** | selo + valor |

O arranjo é o que ele aprovou na Operação em 05/11 (*"o cabeçalho esta porco,
organize de forma profissional"*): `painel__identidade` (título + `AjudaDaTela`)
à esquerda e `painel__medidas` (busca, ordenador, contagem, Atualizar) à direita.

🚨 **O TEXTO DA AJUDA DA `PainelAba.vue` NÃO CITA PAINEL NENHUM**, e há trava
cobrando isso (`aba1_topo_recursos_2511.teste.js`): a tela serve `PNL_1.2` a
`PNL_1.5`, então escrever "Financeiro" ali faria o Pós-venda dizer Financeiro —
o mesmo defeito do `h1` literal que ele achou em 06/11.

🚨 **A BUSCA PENEIRA NO CLIENTE**, de propósito: o quadro já vem inteiro do
servidor, então filtrar na tela não esconde nada que não esteja nela e não cobra
uma segunda volta do banco. Varre os campos **que o card mostra** (cliente, OS,
termo, placa, formulário, tipo) — buscar no que a tela não mostra faria o card
casar sem a pessoa ver por quê.

🟡 **Decisão minha, declarada: a ordem padrão é "a ordem do servidor".** Pôr
"mais recentes" como padrão mudaria a ordem dos cards nos quatro painéis sem
ninguém pedir, e ordem/filtro/limite são decisão dele. As outras três opções
("mais recentes", "parado há mais tempo", "cliente A–Z") ficam à mão, e em
"parado" o card **sem passagem registrada vai para o fim** — "não medido" não é
"parado há mais tempo", a régua da Operação.

⚠️ **`M12` em duas contagens:** com a busca ativa a pílula diz **"1 de 3"** e a
coluna diz **"1/3"**; e coluna que ficou sem card por causa do filtro diz
*"3 cards, nenhum casa com a busca"* em vez de **"Vazia."** — dizer "Vazia"
quando a peneira escondeu tudo é a tela mentindo por omissão.

### O card fechado da aba 2 — `card__tecnico`

🔵 *"o mesmo destaque que os cards do OP com o Termo"*. No card do técnico o
nome **é o identificador** (é por ele que se cruza com a planilha do Procfy),
então ele ganhou o tratamento que a OS e o TERMO têm nos cards do OP: **cor de
acento** e peso forte, no mesmo `--txt-sm`, herdando a quebra em 2 linhas.

📏 **O resto do card já estava no modelo ideal**, e isto vale registrar: a aba 2
já usava `card__cliente`/`card__direita`/`card__dado`, as mesmas classes do
`CorpoDoCard.vue` da aba 1. O que parecia "fonte ruim" era **erro do meu
mockup**, que usava `card__nome`/`card__valor` — duas classes que não existem em
CSS nenhum. O mesmo defeito que a 11ª conferência pega no build, cometido por mim
num arquivo que nenhuma trava olhava; o gerador do mockup passou a ter a sua.

### As ações do card aberto — quadros, e não cinco botões soltos

Cinco botões de larguras diferentes, sem dizer o que fazem, com *"Excluir o
card"* vizinho de *"Atualizar"*: foi o que ele chamou de *"terrível"*.

Agora `.acoes` → `.acoes__grupo` → `.acoes__grade` com `.acao` (nome + nota):

| grupo | o que entra |
|---|---|
| **Escolher o que vai pagar** (coluna 1) | Marcar todos · Limpar a marcação |
| **Conferir — nada se move** | Atualizar · Ler DataScope · Ver prévia |
| **Fechar o pagamento** | Conferir e auditar · Montar arquivo · Baixar o arquivo · Marcar como enviado · Reabrir |
| **Desfazer** | Excluir o card (`acao--perigo`) |

🚨 **O agrupamento não é enfeite:** "Excluir o card" e "Atualizar" lado a lado,
do mesmo tamanho e da mesma cor, é como se clica no errado. E a **grade** dá
largura igual com quebra previsível — era o *"deixe os botões alinhados"*.
⚠️ `.acao:disabled` **diz** que está desabilitado (opacidade e cursor): sem isso
o quadro cinza continua com cara de clicável e a pessoa clica três vezes achando
que travou. Há trava medindo que o "Preparar" nasce desabilitado.
⚠️ Cada coluna tem **uma** `.acao--principal`, e há trava contando isso.

### O rodapé numa faixa só — e a trava do risco que ele cria

`.card__rodape`: a regra do lote à esquerda (*"o arquivo do Procfy só sai com
comprovante ou dispensa"*), `Fechar` em `botao--fantasma` à direita. Sair de um
card não é ação principal de nada.

🚨 **O `Fechar` MORA DENTRO DOS DOIS BRAÇOS** do diálogo (o da Movimentação e o
dos lotes), porque a faixa única exige isso — e são **duas cópias do mesmo
botão**. O risco é claro: um terceiro braço nascendo sem ele deixaria o diálogo
**sem porta de saída**. Por isso a trava `aba2_ux_aprovada_2511.teste.js` abre o
card em **cada uma das cinco colunas**, acha o `Fechar` no rodapé, **clica** e
exige que o diálogo desapareça. `Escape` continua fechando.

### O comprovante, no mesmo padrão

O anexo virou **quadro** com o arquivo dentro (nome, tamanho e o link de baixar
fora do quadro, para o clique no link não abrir o seletor de arquivo), os passos
ficaram **numerados** (1. O documento · 2. Valor que está no documento) e o
rodapé seguiu o arranjo do card.

### O que isto custou em travas antigas, e a lição

🚨 **Quatro travas de 19 e 23/11 ficaram vermelhas num comportamento CERTO**,
porque achavam o botão por **texto exato** (`b.text() === 'Ver prévia'`) e o
quadro passou a trazer nome **e** nota. É a mesma lição do seletor por posição
que o `<input type="file">` derrubou hoje de manhã: **igualdade de texto inteiro
é aposta sobre a forma**, não sobre o gesto. Passaram a medir o começo
(`startsWith`) ou a presença (`includes`) do nome, e continuam reprovando se o
botão sumir. ⚠️ O botão de **confirmar** dentro do diálogo de justificativa
segue com `===`: ele não é quadro, e afrouxar ali esconderia o dia em que virasse.

---

## 25/11/2026, parte 3 — a FONTE ÚNICA do CSS dos painéis, e o que ela consertou

🔵 Ele, olhando as telas: *"as fontes ainda estão erradas entre as abas, tamanho,
proporção"* · *"a proporção e posição dos cabeçalhos tbm está divergindo"* · *"os
cards fechados não estão como nos mockups"* · *"O card aberto na aba2, coluna
movimentação permanece feia"* · e, direto: *"porque não está fazendo
corretamente?"*

### A causa, medida — e ela era minha

| classe | estava declarada em | no CSS global |
|---|---|---|
| `card__abrir` | **4** arquivos, com **3 corpos diferentes** | nenhuma |
| `pilula` | **7** arquivos | nenhuma |
| `coluna` | **5** arquivos | nenhuma |
| `tela__cabecalho` | **6 corpos** no CSS publicado | nenhuma |

Eu vinha **copiando valores para dentro de cada tela** em vez de criar uma casa
comum — e fiz o mesmo com as classes novas de hoje. Cópia diverge: `gap` e-1
contra e-2, borda `--borda` contra `--borda-forte`, sombra só numa, pílula com e
sem borda, cabeçalho centrado numa e `flex-end` na outra.

🚨 **E foi isso que fez o mockup "mentir" a favor:** no HTML do mockup as duas
folhas ficaram empilhadas sem escopo, então o card pegou o corpo do
`CorpoDoCard` — o modelo ideal. Na tela real, quem vencia era a cópia da aba 2.
O mockup mostrava o card certo e a tela, outro.

### `estilo/painel.css` — a única casa

Importado no `main.js` **depois** do `componentes.css`. Toda regra vive sob o
ancestral **`.escala-operacao`**.

🚨 **O ancestral foi medido, não escolhido por gosto:** exatamente as três telas
de painel o carregam (`PainelAba`, `PainelServicoDosTecnicos`,
`PainelOperacao`), e o `ChatInterno` e a `CaixaDeEntrada` — que também têm
`.coluna`, significando outra coisa — **não o carregam**. Sem ele, um `.coluna`
global invadiria as duas.

⚠️ **A Operação não foi renomeada:** os nomes dela (`tela__cabecalho`,
`cabecalho__identidade`, `cabecalho__controles`) e os das abas (`painel__topo`,
`painel__identidade`, `painel__medidas`) são declarados **no mesmo corpo**.

📏 **Os valores canônicos, declarados:** o **card** é o do `CorpoDoCard` (🔵 *"os
cards fechados na aba1 do financeiro ja tem o modelo ideal"*) — sai a sombra,
entra a borda fina; o **cabeçalho** é um arranjo para as três, com a identidade
**em linha** (título e ajuda lado a lado), que é o que ele aprovou no mockup; a
**pílula** fica com a forma do card (com borda) e o **selo** passa a ter a
**mesma forma da pílula**, porque eram a mesma ideia com dois nomes e duas
formas. O título das três telas no mesmo tamanho — a Operação usa `<h1>` cru e
as abas usam `.painel__titulo`, e sem essa linha uma herdava o `base.css` e a
outra o token.

⚠️ **Variante de uma tela só ficou onde estava** (`card__abrir--chamado`,
`coluna--alvo`, `pilula--valor`, `artefato*`…): mover o que não é compartilhado
só engordaria o arquivo comum.

### A 12ª conferência — o que impede a próxima cópia

`aFamiliaDoPainelTemUmaCasaSO` **falha o build** quando um arquivo de painel
declara regra da família.

🚨 **Ela mede no FONTE, e só dos arquivos de painel** — e a primeira versão dela,
que contava corpos no CSS publicado, **não servia**: `.tela__cabecalho` existe em
**16 outras telas** (Histórico, Solicitações, Atendentes, Canais, …), `.painel`
no `App.vue`, `.coluna` na Caixa e no Chat interno. São nomes da casa, não do
painel: contar tudo junto reprovava 9 classes por um defeito que não existia.
⚠️ Comentário e conteúdo de `@media` saem antes da varredura: o override de
`prefers-reduced-motion` da Operação declara `.card__abrir, .coluna { transition:
none }`, que é **legítimo**.

📏 **Provada reprovando:** contra o estado anterior ela acusou **19 classes com
mais de um corpo** — `tela__cabecalho` com 6, `card__abrir` com 5, `pilula` com
5, `coluna` com 4.

🚨 **E a 8ª conferência teve a premissa vencida por esta mudança.** Ela exigia que
*"cada tela que usa a `.pilula` declare a sua base"* — regra certa quando a base
era scoped, errada agora que a base é global. Ela passa a aceitar a base global
sob `.escala-operacao`; o risco que guardava (*"selo com cor e sem forma"*)
continua guardado pela base global e pela 12ª.

### O card aberto da Movimentação

| antes | agora |
|---|---|
| o resumo era uma **frase corrida** (*"a pagar X · serviço Y · km Z"*) | **quatro medidas** (a pagar · serviço · km · artefatos), rótulo em cima e valor em baixo, no padrão das pílulas do topo |
| o filtro eram dois `<input type="date">` **crus numa linha solta** | **quadro com título** *"Filtrar pela data do serviço"*, no vocabulário dos `.acoes__grupo`, com o rótulo ao lado do campo |
| o "limpar" era um botão minúsculo sem contexto | **`Limpar o filtro`** com ícone, dentro do quadro |

### A validação que ele pediu: as abas

| o que foi medido | resultado |
|---|---|
| marcação da tira de abas nas duas telas | **idêntica** — mesmas classes, mesmo `v-if` de "uma aba só não é escolha", mesma ordem |
| regras no CSS publicado | **uma** para `.abas`, **uma** para `.abas__item`, **uma** para `.abas__item--atual` |
| suítes | **387** (FPSL) · **2.672** (MoviZap) · **1.036** (JS) · **12** conferências de CSS |

### O que isto custou em travas antigas (a terceira vez no mesmo dia)

Uma trava de 19/11 achava o botão por `b.text() === 'limpar'`. **Igualdade de
texto inteiro é aposta sobre a forma:** o botão virou "Limpar o filtro" com
ícone, e ela ficou vermelha num comportamento certo. Passou a medir o começo do
texto. Hoje isso aconteceu três vezes — com o `<input type="file">` (seletor por
posição), com os quadros de ação (texto exato) e agora com o filtro.

---

## 25/11/2026, parte 4 — a regressão que eu causei, o Procfy pela ficha e o artefato

### 🔴 EU QUEBREI OS DOIS PAINÉIS DE ABA — e a causa é de uma linha

🔵 Ele, em dois minutos: *"os paineis ainda estão tortos exceto o op"* · *"aba2 do
fin nem aparece mais"* · *"voce quebrou tudo"*.

🚨 **A CAUSA:** no `painel.css` eu escrevi a regra da raiz como **descendente** —
`.escala-operacao .painel` — mas os dois nomes estão no **MESMO elemento**
(`<section class="painel escala-operacao">`). Seletor descendente **não alcança o
próprio elemento**: a raiz das duas abas perdeu `display: flex`,
`flex-direction: column` e o `gap`, e a tela desabou. A Operação não quebrou
porque a raiz dela é `.tela escala-operacao` — e foi exatamente o *"exceto o op"*
que ele descreveu.

✅ **Conserto:** `.painel.escala-operacao` (mesmo elemento).

🚨 **A AUDITORIA que o conserto exigiu, e o que ela mediu:**

| pergunta | resposta |
|---|---|
| há outra regra mirando a RAIZ? | **não** — era a única; todo o resto da família são descendentes (coluna, card, abas, controles, pílula, selo, quadros) |
| algum diálogo sai do escopo por `Teleport`? | **nenhum** `Teleport` nas três telas nem no `DialogoDeChamado` — todos os modais são descendentes da raiz, então as regras os alcançam |
| a tira de abas do Financeiro está certa no banco? | **sim**: `PNL_1.4` e `PNL_1.6`, as duas `ativo`, e o registro da 1.6 com `rota` e `aba_de: PNL_1.4` |
| o bundle publicado tem a tela? | **sim** (`servico-dos-tecnicos`, `Serviço dos técnicos`, `Anexar comprovante`) |

**A lição, e é de CSS:** `.a .b` e `.a.b` são coisas diferentes, e a diferença é
invisível no diff. Quando a regra sai de um `<style scoped>` (onde ela era só
`.painel`) para um arquivo global com ancestral, **o alvo que estava no mesmo
elemento do ancestral muda de forma** — e nenhuma das 12 conferências via, porque
todas mediam a regra, não a cadeia até o elemento.

### O Procfy pega o que a ficha do técnico sabe

🔵 Ele: *"do procfy da para pegar esses dados da ficha do tecnico se tiver, se não
sai em branco mesmo"*.

📏 **Medido antes de escrever:** o elo é **`contato.harmonit_tecnico_id`** (liga o
`tecnico_id` do artefato, que é o `usuarioId` do Harmonit, ao contato do
MoviZap); a `tecnico_ficha` (**289 linhas**) tem `pagamento_forma` e
`pagamento_dados`; e **0 das 289** estão preenchidas hoje.

| coluna do Procfy | de onde vem agora |
|---|---|
| Modo de pagamento | `tecnico_ficha.pagamento_forma` |
| Contas bancárias | `tecnico_ficha.pagamento_dados` |
| Categoria · Centro de Custo | **não existem na ficha** — saem em branco, e a resposta diz quais saíram |

🚨 **A FICHA GANHA DO `/config` GLOBAL**, declarado: ela é por técnico, e dado por
técnico é mais específico que um valor único para todos. ⚠️ **Campo vazio não
entra**: se entrasse como `""`, apagaria um valor do `/config` — "não sei" não
sobrescreve "sei". ⚠️ A **prévia** usa a mesma config do arquivo: prévia que
mostra coluna vazia e arquivo que sai preenchido seria a tela mentindo sobre o
que vai acontecer.
⚠️ **O que isto entrega hoje é o CAMINHO**: com as fichas vazias, o arquivo
continua saindo em branco nessas duas colunas — e no dia em que alguém preencher
a ficha, ele sai preenchido **sem ninguém tocar em código**. 7 travas, com o
dublê na borda (a consulta), não em cima da regra.

### O artefato virou card interno (A23)

| linha | o que tem |
|---|---|
| 1 | Orç — OS — TERMO à esquerda, **valor à direita** |
| 2 | cliente · tipo · data do serviço, em peso fraco |
| 3 | selos: situação do ERP, *casou por*, *devolvido* — só quando há |

⚠️ A `<label>` em volta do `checkbox` **fica**: é ela que faz clicar no texto
marcar o item. 🚨 E o **marcado se vê** (borda e fundo de acento): numa lista de
39 itens, um checkbox marcado sozinho se perde.

### O custo em travas, pela 4ª vez no mesmo dia

Três travas apontavam para `.artefato__os`, e o botão passou a usar `.card__os` —
o nome do vocabulário compartilhado. Hoje isso aconteceu com **seletor por
posição**, **texto exato** (duas vezes) e agora **nome de classe**: a trava tem de
apontar para o PAPEL do elemento, e quando aponta para o nome, ela acompanha o
rename em vez de reprovar.

📏 **Depois de tudo:** **387** (FPSL) · **2.679** (MoviZap) · **1.036** (JS) ·
**12** conferências de CSS, backend reiniciado antes do build.

---

## 25/11/2026, parte 5 — a fonte única de CSS foi REVERTIDA, e por quê

🔵 Ele, olhando as telas: *"contratual ainda está desalinhado"* · *"financeiro
não exibe aba2"* · *"pós venda tbm está assim e não sei o pq mexeu nas outras
abas"* · *"a metodologia já orienta a SEMPRE validar na tela como realizado e
não opinião ou registro"*.

### A resposta da terceira pergunta é a causa das três

📏 **A `PainelAba.vue` serve QUATRO telas** — `PNL_1.2` (Treinamentos),
`PNL_1.3` (Pós-venda), `PNL_1.4` (Financeiro) e `PNL_1.5` (Contratual) — e o
**`CorpoDoCard.vue`**, que desenha o card fechado, serve as quatro **mais** a
Operação e a aba 2. A fonte única tirou as declarações do `<style scoped>`
desses arquivos e as substituiu por corpos que **eu escrevi à mão** no
`estilo/painel.css`. Medido no conserto:

| arquivo | classes que o `<style>` dele perdeu |
|---|---|
| `componentes/CorpoDoCard.vue` | **12** — `card__abrir`, `card__os`, `card__termo`, `card__ident`, `card__linha`, `card__resumo`, `card__cliente*`, `card__dado`, `card__direita*`, `pilula` |
| `telas/PainelAba.vue` | **22** — a raiz, o casco, o quadro, a coluna inteira, as abas, a pílula |
| `telas/PainelOperacao.vue` | **18** |
| `telas/PainelServicoDosTecnicos.vue` | **38** |

🚨 **Eu mexi em quatro telas que ele não pediu, e não disse.** O pedido era o
alinhamento entre as abas do Financeiro; a troca atingiu Contratual, Pós-venda e
as duas do Financeiro de uma vez, porque elas são **o mesmo arquivo**.

### E eu não tinha como validar o que mudei

🔵 A exigência dele é a 6ª linha do `M17` e ele a cobrou com razão. 📏 **Medido:
não há navegador headless nesta VPS** (`chromium`, `google-chrome`, `puppeteer`
e `playwright` — nenhum instalado). Então **layout não se mede aqui**: as três
suítes rodam em `jsdom`, que não faz layout, e as conferências de CSS leem
**regra**, não pixel. Trocar os corpos de 90 regras de forma por corpos escritos
à mão, sem nada que meça forma, foi a decisão errada.

### A reversão, e o que ela assume

✅ Por arquivo: o bloco `<style>` volta do backup **pré-refatoração**
(`.bak_2026-11-25_093902_fonte_unica`) e **todo o template atual fica** — as
entregas de marcação do dia (A23, as medidas, os quadros de ação, o topo)
são de template e não se perderam. As regras que **nasceram depois** da
refatoração voltam no fim do bloco (regra igual mais abaixo ganha).
✅ `import './estilo/painel.css'` sai do `main.js`; a folha fica no disco como
`painel.css.revertido_<marca>`, para o dia em que ele aprovar o caminho.
✅ A **12ª conferência antiga** (nenhum arquivo de painel declara a família) sai,
porque a casa comum que ela guardava saiu — e **o motivo fica escrito no lugar
dela**, não apagado. A **8ª** volta ao corpo original (a base global da pílula
que ela passou a aceitar deixou de existir).
⚠️ **A dívida que a reversão assume, declarada:** a cópia de CSS entre telas
volta a não ter trava. `card__abrir` tem **5** corpos no CSS publicado outra vez,
e a divergência de fonte entre as abas que ele vê **continua lá**. Ela não era
"quebrado": era divergente. A casa comum só volta com a palavra dele **e** com
uma forma de medir forma antes de publicar.

### O custo escondido da reversão: 5 classes órfãs

🚨 O template do artefato (A23) usa o vocabulário compartilhado — `card__os`,
`card__termo`, `card__ident`, `card__cliente--sem`, `card__direita--dado` — que
**só morava na folha comum**. Tirar a folha deixou os cinco **sem regra
nenhuma**, e isso é o defeito dos 19 `botao--fraco` de manhã: classe que não
existe **não dá erro**. Os cinco foram declarados no `<style>` da aba 2, com os
corpos da `PainelOperacao.vue` (o modelo que ele validou), não inventados.

### ✅ A 12ª conferência, agora na forma certa

`todaClasseCompostaUsadaTemRegra` — **toda** classe composta
(`bloco__elemento` / `bloco--variante`) escrita em `class=`/`:class=` de um
template tem de ter regra no CSS publicado, senão o **build falha**. É a 11ª
(que só olhava `botao--*`) estendida a tudo.

🚨 **Provada reprovando:** com um `artefato__forjado--xyz` no template ela
devolveu **exit 1**, e voltou a passar quando o nome saiu.

⚠️ **Três armadilhas que ela só mostrou rodando**, e as três eram da trava, não
do código:
1. **Prefixo dinâmico.** `:class="'selo--' + a.semaforo"` escreve `selo--` no
   atributo. Nome que **termina em `-`** nunca é classe. 6 falsos positivos.
2. **São DOIS aplicativos.** `CamposDoFormulario.vue` e 12 classes dele não
   estão no CSS do painel porque ele é do **formulário público**
   (`publico/` → `dist_publico`), outro build. Esta conferência lê **as duas**
   folhas; as outras 11 medem o painel e leem só a dele. É a mesma armadilha da
   12ª antiga, que media `tela__cabecalho` de 16 telas que não eram donas dele.
3. **Linha de base declarada.** 📏 Medido antes de escrever: **1.589** classes
   compostas em uso e **21 sem regra** — dívida anterior a hoje, com
   `.chip--pequeno` em **11 telas**. A trava reprova o que é **novo**; a lista
   antiga fica à vista e datada em `ORFAS_CONHECIDAS`, para ele decidir.

🚨 **E um medidor meu mediu frouxo:** o meu primeiro contador, em Python,
comparava por **substring** — `.menu__sub` casa dentro de `.menu__sub-nome` — e
por isso **não viu** a órfã `menu__sub` do menu lateral. A conferência em
JavaScript compara **o nome inteiro** e achou.

### A aba 2 do Financeiro, medida no backend

| pergunta | resposta |
|---|---|
| `pipeline.abas('financeiro')` | **duas**: `PNL_1.4` (ordem 1) e `PNL_1.6` "Serviço dos técnicos" (ordem 2), as duas `ativo` |
| a `PNL_1.6` no catálogo | `rota: /paineis/servico-dos-tecnicos`, `aba_de: PNL_1.4` |
| quem a tem concedida | **três** atendentes (28684, 123, 122), concedidas em 19/11 por 121 |
| a raiz das duas abas no CSS publicado | `display:flex; flex-direction:column; gap:var(--e-4)` nos **dois** escopos |

Ou seja: o backend e o registro estão certos, e o que impedia a tira de abas de
aparecer era a raiz sem `display` — o defeito de CSS acima.

### 📏 Depois de tudo

**1.036** travas de JavaScript (61 arquivos) · **12** conferências de CSS ·
**0** classes compostas sem regra nas três telas de painel · folha publicada
`index-CvE07IV6.css` (278.864 bytes). O backend não mudou nesta rodada, então
não houve reinício a fazer.

---

## 25/11/2026, parte 6 — os dois cards fixos do sem-técnico (aba 2)

🔵 Ele: *"vamos montar cards fixos para esses casos? 'SEM IDENTIFICAÇÃO' como já
tem e 'NÃO CADASTRADOS NO HARMONIT' para os sem cadastro — o que não impede em
juntar as demais informações corretamente, pois em caso de correção e
atualização, o card já direciona"*.
🔵 Sobre quem tem vínculo mas a OS não: *"iria para o tipo sem técnico que
coloquei, é como se fosse um provisório que satisfaz mas que não frequenta OS
harmonit"*.
🔵 Sobre pagar: *"não conhecidos não paga isso, e nem sem identificação"*.

### Os dois cards

| card | quem cai nele | paga? |
|---|---|---|
| `sem técnico identificado` (o que já existia, texto intocado) | nem o Harmonit nem o **nosso** agendamento sabem quem atendeu | **não** |
| `não cadastrados no Harmonit` | o nosso agendamento sabe quem foi | **não** |

🚨 **O FPSL NÃO MUDA.** O `tecnico_id` do artefato segue **nulo**, que é a
verdade: o Harmonit não sabe. A divisão é de **apresentação** e vive no MoviZap,
porque é aqui que o agendamento mora — `agendamento_os.numero_os` →
`agendamento.tecnico_contato_id` → `contato`.

🚨 **E A CORREÇÃO JÁ TEM CAMINHO SOZINHA:** quando a OS do Harmonit ganhar o
técnico, a **varredura adota** o artefato órfão (a mesma adoção que consertou a
OS 17131) e ele troca de card **sem ninguém mexer**. É o *"o card já direciona"*
dele, sem estado novo em lugar nenhum.

### As decisões de desenho, declaradas

⚠️ **A divisão é por ARTEFATO, não por card.** Um card de sem-técnico pode ter
OS de origens diferentes; dividir por card deixaria as duas situações juntas, que
é justamente o que escondia o caso.
⚠️ **O nome provisório fica no ARTEFATO, e o título do card é FIXO.** O card
junta vários provisórios, e nome no título mentiria a partir do segundo. No card
**fechado** a lista aparece numa linha própria (`provisório: A, B`), sem repetir
— *"direciona"* só funciona se der para ver **sem abrir**.
⚠️ **Card que fica sem artefato nenhum sai** da coluna: card vazio é tela dizendo
que há algo ali.
⚠️ **Os totais são recalculados, não subtraídos:** subtrair arrasta erro de ponto
flutuante e depende de o total de entrada estar certo.
🚨 **Banco mudo não derruba o quadro:** se a consulta do agendamento falhar, o
card antigo fica **inteiro** e a tela segue. Quadro vazio nunca — é a razão de a
coluna 1 existir.
⚠️ **Uma consulta para todas as OS**, não uma por artefato — o mesmo motivo do
`_anexar_comprovantes_no_quadro` e do `_orcamento_por_os`.

### O estado, conferido no quadro de produção

```
coluna movimentacao -> 2 cards
   'Franck'                      | 9 OS | paga True  | R$ 570,00
   'não cadastrados no Harmonit' | 1 OS | paga False | R$  60,00
        provisório: Jonas Claudio dos Santos | Curitiba - PR
```

📏 O card `sem técnico identificado` **desapareceu da tela**, e isso é correto: o
único artefato que ele tinha era a OS 17133, e o nosso agendamento sabe quem foi.
⚠️ O nome sai com a cidade (`| Curitiba - PR`) porque é assim que o **contato**
está cadastrado. Não apara: aparar seria eu reescrever o cadastro dele na tela.

**Travas:** `tests/teste_cards_fixos_sem_tecnico.py` (9, com o dublê na borda — a
consulta — e a regra rodando de verdade) e
`src/aba2_cards_fixos_2511.teste.js` (5, que prendem o **direcionar**: o card tem
de dizer quem foi, e nenhum dos dois pode oferecer preparar). As 14 vermelhas
antes do código.

📏 **Depois dos dois passos:** **393** (FPSL) · **2.688** (MoviZap) · **1.041**
(JS) · **12** conferências de CSS. Backend do FPSL e do MoviZap reiniciados antes
do build; folha e bundle publicados conferidos; as rotas respondem 401.

---

## 25/11/2026, parte 7 — o TERMO no card do Contratual (passo 3)

🔵 Ele: *"os cards fechados na aba contratual devem ter o numero do termo antes
do nome do cliente: TERMO: '12345 - PASTELARIA VELASCO'"* · *"o operador coloca
a mão no card, pois só depois de assinado que ele será gerado oficialmente"*.

### Por que precisou de coluna nova

📏 O quadro do Contratual tem **6 cards e nenhum com termo**: os seis são
**solicitações sem OS** (Aditivo contratual, Substituição de veículos). O termo
**não é campo da OS** — é extraído de dentro do corpo dela. Abri as respostas dos
formulários uma por uma: CNPJ, placas, endereço, responsável, e **nenhum campo de
termo**. Entre assinar e gerar a OS, o número não existe em lugar nenhum.

### O que a tela faz agora

| onde | o quê |
|---|---|
| card fechado do **Contratual** | linha 1 abre com `TERMO 12345` e o cliente vem depois |
| as **outras três abas** e a Operação | **nada muda** — o cliente continua abrindo a linha 1 |
| diálogo do card, só **sem OS** | quadro *"Número do termo"* com campo, botão e a frase que diz por que ele existe |
| `title` do identificador | diz a origem: *"número posto à mão por Iago"* ou *"número do termo na OS"* |

🚨 **A PROP, e não regra fixa.** O `CorpoDoCard` é instanciado em **dois** lugares
e um deles (`PainelAba`) serve as **quatro** abas. Mudar a linha 1 sem condição
mudaria Pós-venda e Financeiro junto — o erro exato que custou as quatro telas
hoje de manhã. Há trava para o Contratual **mostrar** e trava para as outras
**não mostrarem**.
🚨 **O termo da OS GANHA**, e o campo de digitar **só aparece em card sem OS**:
deixá-lo editável com OS no card faria a tela prometer uma escrita que o servidor
ignora (`M12`).
🚨 **O campo entrou no MESMO passo da coluna.** Medido no mesmo dia: as quatro
chaves `procfy_*` vivem no `/config` e **nenhuma rota as escreve** — ninguém
consegue preenchê-las, nem o owner. Coluna sem tela é dado inalcançável, e esse
defeito já existe nesta casa.

### Dois defeitos que só apareceram exercitando

🚨 **1. `could not determine data type of parameter $3`.** As 11 travas passavam e
a **primeira escrita de verdade falhou**: o Postgres não infere o tipo de um
parâmetro que aparece só dentro de `CASE WHEN %s IS NULL`. Faltava `::text`. E o
**dublê de banco não podia pegar** — com o `banco.executar` trocado, o Postgres
nunca vê a consulta. O limite está escrito dentro do próprio arquivo de travas.

🚨 **2. A 12ª conferência de CSS achou uma órfã minha no dia em que nasceu.** O
build falhou: `campo--termo` estava no template e não existia em CSS nenhum — a 5ª
forma do mesmo defeito, cinco horas depois de eu escrever a trava que a pega. O
conserto que não muda pixel foi declarar a regra **na classe** em vez do
descendente, e a classe diz o papel, que é o que a trava de tela seleciona
(`M13`).

### O estado, conferido escrevendo de verdade

```
grava  -> {'termo': '12345'}
banco  -> termo='12345', termo_por=121, termo_em preenchido
quadro -> termo='12345', termo_a_mao=True, termo_por_nome='Iago'
teto   -> recusou 40 dígitos: "no máximo 20 caracteres"
limpa  -> termo, termo_por e termo_em todos NULOS (o CHECK satisfeito)
```

⚠️ **Isso foi escrito e apagado no card 4360 em produção**, de propósito, para
provar a cadeia inteira — e o card ficou como estava, com os três campos nulos.

📏 **Depois do passo 3:** **2.700** (MoviZap) · **1.047** (JS) · **12**
conferências de CSS · migração **120** aplicada e documentada no `02_Modelo_Dados`
(a trava da casa exige, e reprovou até eu escrever). Backend reiniciado antes do
build; a rota responde **401** sem login.

---

## 25/11/2026, parte 8 — o arquivo do Procfy pela regra, as cinco chaves e o DataScope

🔵 Ele: *"siga com todos - o arquivo precisa ser gerado corretamente - como na
regra"*.

### O arquivo do Procfy: três defeitos contra a regra

📏 **A regra, que já estava no código:** o modelo
`modelo_importacao_procfy.xlsx` tem **14 colunas e zero linhas de exemplo**, e a
ordem foi lida do arquivo (`PROCFY_COLUNAS`). Quem escreve o binário é o
**MoviZap**, no download — o FPSL fala JSON e nada mais.

| defeito | o que acontecia | conserto |
|---|---|---|
| **a ordem vinha do DADO** | o cabeçalho saía de `list(linhas[0].keys())`, a ordem de inserção do primeiro dicionário. Funcionava por coincidência: reordenar o dicionário no FPSL mudaria o arquivo **em silêncio** e o Procfy recusaria a importação | a regra **atravessa a ponte como dado** (`colunas`), e o escritor obedece |
| **linha que não casa saía torta** | coluna faltando virava célula vazia, coluna sobrando era descartada — e o erro aparecia **no Procfy**, longe daqui | **500 com a frase**, dizendo o que falta ou sobra |
| **sem linha, arquivo sem cabeçalho** | `linhas` vazia dava `colunas = []` e saía uma planilha sem cabeçalho nenhum | **400** antes de montar |
| **o nome do arquivo saía cru** | o contato se chama `Franck \| Campinas - SP`, e `\|` é **proibido** em nome de arquivo no Windows; aspas ou quebra de linha quebrariam o próprio `Content-Disposition` | `_nome_de_arquivo` troca o proibido por `_`, apara e limita a 60 — e **mantém o nome**, porque o arquivo é de um técnico |

⚠️ **Copiei a tupla das 14 colunas dentro da trava, de propósito:** trava que
importa a constante do código medido não mede nada — é ela que reprova se
alguém mudar a ordem de um lado só.
🟡 **E uma coisa que eu NÃO mudei, e é decisão dele:** a coluna `Valor` sai como
**texto com vírgula** (`570,00`). Num `.xlsx` isso vira célula de texto, não
número. A regra atual diz vírgula (*"o arquivo é lido por uma planilha em
pt-BR"*), e trocar para número mudaria o que ele importa — fica anotado, não
alterado.

### As cinco chaves do Procfy ganharam tela (passo 4b)

📏 **O defeito, medido:** as cinco chaves (`procfy_categoria`,
`procfy_conta_bancaria`, `procfy_modo_pagamento`, `procfy_centro_de_custo`,
`procfy_tags`) eram **lidas** pelo gerador e **nenhuma rota as escrevia** —
ninguém conseguia preenchê-las, nem o owner. 🚨 É o mesmo defeito do
`pipeline_card.termo` do passo 3: **coluna sem tela é dado inalcançável**.

`GET`/`PUT .../config-procfy`, permissão da **própria aba** (quem prepara o
pagamento é quem sabe esses valores; exigir `CFG_7.1` daria a chave do sistema a
quem precisa de cinco campos), e um quadro recolhível na tela com os cinco
campos e a contagem de quantas estão em branco.
🚨 **Não é gravador genérico de `config`:** só as cinco entram (`extra:
forbid`), senão uma rota de painel escreveria qualquer chave do sistema.
⚠️ **Ausente ≠ vazio:** campo que não vem fica como estava; campo que vem vazio
limpa. 🔵 E preencher continua **opcional** — o arquivo sai mesmo em branco, e a
tela diz isso.

### O orçamento demonstrado (passo 4a)

🔵 *"orçamento não é impedimento é apenas vínculo demonstrado para operador
auditar em tela"*. Auditar é **comparar**: o card agora mostra
`Orç 3 (R$ 175,00)` ao lado do valor a pagar. ⚠️ O total **só acompanha o número
que a tela mostra** — se o número veio persistido do FPSL e o cruzamento de hoje
aponta para outro orçamento, mostrar o total do outro seria comparar com o valor
errado. 🚨 E *"sem orçamento"* **perdeu o ícone de alerta**: alarme para algo que
não impede faz procurar problema onde não há.

### A correção da situação no DataScope (passo 5)

🔵 *"sim, aprovado - que tem como base as etapas de validação que permitem o
card do pagamento técnico avançar"*.

📏 **Medido antes de escrever, e desenhou tudo:** `74341` = *"Aprovado análise
técnica"*; e 🚨 **o nosso cache não tem o `form_code`** (guarda
`form_answer_id`, `numero_os`, `form_state`, `updated_at`), sem o qual não há
escrita possível. Li **uma resposta real** do `/v5/answers`: ela traz `code` e
`form_name`. Então a escrita **lê a resposta antes, e lê fresco** — `code`
guardado envelheceria e mudaria o estado de uma resposta que não é mais a atual.

🚨 **A chamada dispara os webhooks deles e manda PUSH para o técnico.** Por isso,
tudo o que foi construído em volta:
1. **interruptor próprio, que nasce desligado** — na própria tela, não no
   `/config` global, que é a convenção desta frente;
2. a tela **não oferece corrigir** com ele desligado: oferece **ligar**;
3. **modal antes de escrever**, dizendo em texto o que vai acontecer do outro
   lado;
4. **idempotente**: já aprovado não escreve de novo — seria notificar sem fato
   novo;
5. **só na Validação**, ao lado do comprovante, que tem a mesma razão;
6. erro deles **não grava** estado nem trilha de sucesso: `ok` nosso não é prova.

✅ `datascope_post` é a **primeira escrita** deste cliente, que era GET-only por
decisão de projeto. Passa pelo **mesmo disjuntor** do GET, e manda
`application/x-www-form-urlencoded`, como o doc deles mostra — JSON daria 400 com
corpo vazio, a recusa que não explica.

### Três defeitos meus que só apareceram rodando

🚨 **1. `import re` faltando no `main.py`.** `py_compile` passou e a **coleta do
pytest** parou com `NameError`. Compilar confere sintaxe, não nomes.
🚨 **2. O botão do DataScope no RAMO ERRADO.** O card aberto tem **dois** ramos
(Movimentação × as outras quatro colunas), cada um com a sua lista de artefatos.
Pus o botão no ramo da Movimentação com a condição `colunaAberta ===
'validacao'` — que naquele ramo **nunca é verdadeira**. O botão não aparecia em
lugar nenhum, e **nada daria erro**: botão ausente é silencioso. Quem achou foi
a trava de gesto.
🚨 **3. A 12ª conferência pegou DUAS órfãs minhas no dia em que nasceu:**
`campo--termo` (passo 3) e `modal__caixa--estreita` (passo 5). Nas duas o
conserto certo foi **não inventar nome**: declarar a regra na classe, e usar
`modal__caixa--curta`, que existe com 6 usos.

### 📏 Depois de tudo

**402** (FPSL) · **2.712** (MoviZap, 3 pulados, nenhum meu) · **1.057** (JS) ·
**12** conferências de CSS. Migração **120** aplicada e documentada. Os dois
backends reiniciados antes do build. O interruptor do DataScope: **desligado**,
e a chave nem existe no `config` ainda. Rotas novas respondem **401**.

---

## 26/11 — O orçamento recusava a vírgula com um 500 (e a tela dizia "Erro interno")

🔵 Achado por ELE, no mesmo dia: *"erro no movizap, evolution thiago e aline já
apontaram"* e depois *"'Erro interno' a tentativa da Aline de agendar no movizap,
ela chegou na tela das OS e km do técnico"*.

### O que aconteceu, medido no log

```
POST /api/conversas/32613/orcamento → 500   (09:34:04 e 09:34:14, IP da Aline)
movizap/orcamento.py:177  preco = centavos(item.get("preco_unit") ...)
movizap/orcamento.py:141  Decimal(str(valor))
decimal.InvalidOperation: ConversionSyntax
```

Ela tentou **duas vezes**, desistiu às 09:34:36 e foi ao chat interno. Não
emitiu nada.

### A causa: o campo aceita a vírgula que todo brasileiro digita, e o servidor não

A cadeia inteira, em três passos:

1. A tela validava com `Number(texto.replace(',', '.'))` — `"60,00"` passa, e o
   botão **Gerar e anexar** acende.
2. O POST mandava a linha **CRUA**: `itens: linhas.value.map((l) => ({ ...l }))`.
   O modelo aceita (`ItemDeOrcamento.preco_unit: str`).
3. `Decimal("60,00")` estoura.

🚨 **E O 500 É UM DETALHE DE HERANÇA.** A rota de emitir já tem
`except ValueError → 400` com a frase que o operador lê. Mas
`decimal.InvalidOperation` herda de **`ArithmeticError`**, não de `ValueError` —
então passava reto pelo `except`, subia até o middleware e chegava como *"Erro
interno"*. O defeito não estava na conta: estava no tipo da exceção.

### 🚨 A conversão certa já existia no projeto — em dois lugares, e nenhum era este

- `FichaDoTecnico.vue:67` tinha `paraCentavos`, com o comentário exato
  (*"`Number('199,90')` é NaN e `parseFloat('199,90')` devolve 199"*) e o
  arredondamento no inteiro para 199,90 não virar 19989.
- **O próprio `ModalAgendar`** já normalizava o `km` que vai para o compromisso
  (`kmDoOrcamento`), e por isso o POST do **agendamento** nunca sofreu disto.

Só o payload do **orçamento** ficou de fora. É o mesmo defeito que a
`util/mensagem_agendamento.js` veio corrigir em 21/10: a mesma regra escrita em
dois lugares divergiu no primeiro ajuste.

### O conserto: a vírgula é da pessoa, o ponto é do protocolo

🔵 Decisão dele: *"util compartilhada, e a ficha passa a usá-la"*.

| onde | o quê |
|---|---|
| `util/dinheiro.js` (**novo**) | `paraCentavos`, `paraReais`, `comoNumero` e `paraCanonico` — a fonte única |
| `FichaDoTecnico.vue` | passa a importar; as duas cópias locais saíram, comportamento idêntico |
| `ModalAgendar.vue` | as **seis** conversões inline (que tinham **três** formas diferentes) passam a chamar o util, e `emitirOrcamento` **normaliza antes do POST** |
| `ModalKm.vue` | o km digitado à mão usa o util |
| `orcamento.py` | `_em_decimal` novo: converte ou levanta **`ValueError`** dizendo o campo **e a linha** |

⚠️ **O CAMPO CONTINUA COM VÍRGULA**, e a calculadora de km continua escrevendo
`"77,7"` nele. Quem converte é a **saída** — converter enquanto se digita
tiraria a vírgula da mão da pessoa no meio do número.

⚠️ **E NADA ADIVINHA O FORMATO.** `"1.000"` é mil reais para quem digita e
**1** para o `Decimal`. Os dois lados **recusam**: a tela não acende o botão, o
servidor responde 400 com frase. Aceitar o palpite trocaria um 500 por um
orçamento com valor errado em silêncio, que é pior que o 500.

### 🚨 Dois achados de brinde

**1. A conta da linha existia duas vezes, com ordens de arredondamento
diferentes.** O rodapé somava `arredonda(preço) × quantidade`; a célula da linha
fazia `arredonda(preço × quantidade)`. O papel sai do `orcamento.calcular`, que
arredonda o **preço primeiro** — então a que divergia era a da tela. Agora há
`centavosDaLinha()`, uma só, na mesma ordem do servidor.

**2. O preço pré-preenchido da ficha vem com vírgula** (`orcamento.py:110`
devolve `reais()` → `"1,00"`). Com o POST cru, **técnico com preço cadastrado
daria 500 sem ninguém digitar nada**. ⚠️ Não foi o caso da Aline — medido: o
técnico da conversa 32613 (Felipe Aguilar) não tem preço na ficha, ela digitou à
mão. Mas estava armado, e a normalização na saída desarma os dois caminhos.

### ⚠️ Por que a suíte estava verde

Todos os casos de `tests/teste_orcamento.py` usavam **ponto** (`"1.00"`,
`"33.33"`). E o pior: o helper `emitir()` do `agendar_2110.teste.js` **já
digitava `'1,00'` e `'77,7'` desde 21/10** — e passava, porque **nenhum teste
lia o corpo do POST**, só o que a tela desenhava depois da resposta. Teste que
não olha o que atravessa a ponte não vê a ponte quebrar.

Entraram: **11 casos** em `TestOFormatoBrasileiroNaoVIRA500` (Python),
**8** no describe do corpo do POST, e o arquivo `dinheiro_2611.teste.js` com a
função medida direto.

### 🚨 O que isto diz, e é maior que o defeito

**A Aline foi a primeira pessoa além dele a emitir um orçamento de verdade** — os
4 que existem são todos da conversa 12845, de 21/10 a 04/11 — e bateu no erro na
primeira tentativa. Caminho escrito e nunca exercitado é caminho sem prova
(`M5`). O resto da cadeia foi auditado na mesma passagem e está limpo: os 7
campos de endereço batem exatamente entre tela e modelo, o `inicio` é ISO, a
confirmação é texto puro com escrita idempotente no Harmonit, e o km do
`rotas.py` vem da API do Google e nunca da tela.

---

## 26/11 — Anexo de rota protegida não baixava: 401 em todo clique

🔵 Ele, no mesmo dia da vírgula: *"os formulários que têm anexo, na página das
'Solicitações' quando clico neles, não baixam direto"*.

### Medido no log, não suposto

```
GET /api/solicitacoes/6254/arquivo/14  →  401   (3 ×)
GET /api/solicitacoes/6253/arquivo/13  →  401   (1 ×)
```

E a varredura da mesma causa achou um segundo, que ninguém havia reportado:

```
GET /api/paineis/servico-dos-tecnicos/anexo/N  →  401   (2 ×)
```

### A causa: navegação de link não manda cabeçalho

As rotas são protegidas por `Bearer` e **nada mais** — `requer_tela("FRM_1.1")`
e `requer_tela("PNL_1.6")`. O token vive no `localStorage` e vai no cabeçalho
`Authorization`, que o `api/cliente.js` põe em cada chamada.

🚨 **Mas `<a href="/api/...">` e `window.open('/api/...')` são NAVEGAÇÃO, e
navegação não carrega cabeçalho.** Então o pedido chega sem token, volta 401, e
o navegador não baixa nada: some, ou abre uma aba com o JSON do erro. Quem opera
lê isso como *"o arquivo não abre"*, nunca como *"não estou autenticado"* — e é
por isso que o defeito fica em pé por semanas.

⚠️ **O `FileResponse(filename=...)` estava certo o tempo todo.** O
`Content-Disposition: attachment` saía como devia; só nunca chegou, porque a
resposta era 401. O defeito estava três camadas antes do que o sintoma sugeria.

### 🚨 Esta é a QUARTA vez que a mesma causa aparece

| quando | onde | como se soube |
|---|---|---|
| 27/08 | `<img src>` da mídia na Caixa | *"o atendente veria um ícone quebrado sem explicação"* — nasceu a `pedirBlob` |
| — | anexo do recado do painel | 401 em todo clique, e **ninguém notou porque `os_observacao_arquivo` tinha ZERO linhas** |
| 26/11 | anexo da **`FRM_1.1`** | 🔵 ele clicou; 4 × 401 no log |
| 26/11 | comprovante da **`PNL_1.6`** | achado na varredura; 2 × 401 no log |

⚠️ **E o padrão de como se descobre é sempre o mesmo:** o caminho de volta nunca
foi percorrido. O que estava escrito era a subida do arquivo; a descida só
acontece quando alguém de fora clica.

### O conserto, e por que é uma TRAVA e não quatro consertos

| onde | o quê |
|---|---|
| `util/baixar.js` (**novo**) | `baixarArquivo(rota, nome)` — `pedirBlob` com o token, `<a download>` com o nome original, e o `blob:` revogado 10 s depois do clique |
| `Solicitacoes.vue` | o `href` **fica** (para "abrir em nova aba" do menu do navegador não virar link morto) e quem baixa é o `@click.prevent` — o desenho que o `ChatInterno` já usava |
| `PainelServicoDosTecnicos.vue` | o comprovante passa pelo util, e o comentário antigo — que dizia *"o navegador é quem salva, e o `Content-Disposition` é o que dá o nome"* — foi corrigido: era verdade para rota aberta, e esta não é |
| `BalaoDeRecado.vue` | a implementação que vivia ali virou o util; uma só, não duas |
| `baixar_protegido_2611.teste.js` (**novo**) | a trava: nenhum `<a href="/api/…">` sem `@click.prevent` e nenhum `window.open` para a API |

🚨 **Quatro ocorrências da mesma causa dizem que consertar caso a caso não para
a quinta.** A trava lê o **template**, não a função: o defeito é a marcação, e
seletor é suposição minha sobre a marcação (`M13`).

### ⚠️ A trava aprendeu reprovando — e o primeiro vermelho dela era falso

Na primeira execução ela acusou `ChatInterno.vue` e `Email.vue`. **Os dois
estavam certos:** o que ela leu foi o *comentário* que explica *"não dá para
usar `<a href="/api/...">`: o token vive no cabeçalho"*. Ela passou a limpar
comentário de template e de bloco antes de medir — trava que acusa quem
documentou o conserto é trava que todo mundo aprende a ignorar.

E a prova de que ela reprova de verdade: rodada contra o
`Solicitacoes.vue.bak_2026-11-26_baixar`, acusa **1**; contra o arquivo no ar,
**0**.

### 🔴 Um caso FICA quebrado, de propósito, e espera decisão dele

O **`.xlsx` do Procfy** (`PainelServicoDosTecnicos.baixar`) tem a mesma causa —
lido na definição da rota, `requer_tela("PNL_1.6")` — e **nunca foi clicado**,
então não há 401 no log: a falta de evidência aqui é de **uso**, não de defeito.

⚠️ **Por que não consertei junto:** o nome do arquivo é `procfy_<técnico>.xlsx`
e **o saneamento dele é regra do servidor** (25/11). Baixar por blob obriga a
tela a dizer o nome, e recriar essa regra no navegador seria a mesma divergência
que este dia inteiro veio corrigir. Duas saídas, e a escolha é dele:

1. uma `pedirArquivo` nova no `api/cliente.js`, que lê o nome do
   `Content-Disposition` e o devolve junto do blob — **o nome continua vindo do
   servidor**;
2. a tela nomeia — e aí o nome do arquivo deixa de ser o que o Procfy recebe
   hoje.

Enquanto não decidir, fica **quebrado e DITO**, com o nome na linha de base da
trava (`CONHECIDOS`) e o porquê escrito na própria função. Tirar um nome dessa
lista é consertar o defeito dele; acrescentar é assumir dívida nova.

⚠️ **E a `FRM_1.1` não tem arquivo de teste nenhum** — o que prova o anexo dela
hoje é a trava de marcação, não um exercício da tela.

---

## 26/11 — A `ATD_7.1` em cartões, o selo "Visto" e o "Ir para o card"

🔵 Pedido dele: *"proponha os próximos passos de ajuste de UX/UI decente para a
página, pode fazer mockup — tbm insira um botão 'Ir para o card' junto dos
botões do agendamento, abrindo em outra aba mesmo com a coluna que de 'Serviço
Agendado' em foco"*, com a ressalva que governou o plano inteiro: *"proponha com
calma para que não tenhamos atropelamento ou redundância com quebra no código,
pois outros recursos avançaram sobre essa tela já"*.

### Por que a tabela tinha de sair

A tela nasceu em 19/10 com uma tabela de **10 colunas** e **4 botões** numa
célula de ações. O 5º botão não caberia: em monitor de 1366 a tabela já
escapava, e em celular era inutilizável.

🚨 **E dois recursos avançaram por cima dela sem que o layout acompanhasse:**

| quando | o quê |
|---|---|
| **18/11** | `reagendar` e `cancelar` passaram a **escrever no Harmonit** (migração 112) e a tela ganhou o selo *"Não foi para a OS no Harmonit"* — 6 dos 10 ativos estavam assim e **nada dizia** |
| **25/11** | a **`PNL_1.6`** passou a **ler o agendamento desta tela** (`main.py:5587`) para dividir os dois cards do sem-técnico |

Ou seja: a tela virou elo de operação **e** de fechamento financeiro.

### O desenho, escolhido por ele entre três mockups

- **Cartão fechado = o que decide**: hora, cliente, estado, o selo do Harmonit e
  `NOVO`/`Visto HH:MM`.
- **Aberto = o detalhe e as 5 ações.** O cabeçalho inteiro é o botão de abrir
  (alvo de 44 px) — ícone de 12 px no canto é o defeito mais comum de lista que
  abre.
- 🚨 **O painel de reenvio passou a abrir DENTRO do cartão.** Até aqui ele
  nascia no **pé da tabela**, longe da linha clicada: em dia cheio a pessoa
  clicava e não via nada acontecer.
- ⚠️ **Abrir um não fecha o irmão**: dois compromissos da mesma hora são
  irmãos, e quem confere um confere o outro.
- 🚨 **Nenhuma regra de negócio mudou.** Cancelar continua exigindo motivo,
  reagendar continua mandando ISO, reenviar continua não enviando, e o
  agrupamento dos irmãos é o mesmo. Mudou a forma.

### O cabeçalho entrou no padrão (`G2`)

`tela__cabecalho` + `<h1>` + `AjudaDaTela` + `chip chip--codigo chip--acento`,
como a `CAD_1.2`. Esta tela era uma das 14 sem ajuda nenhuma; agora são **28 de
41**.

⚠️ **E a faixa de cobertura virou a ajuda — o texto não se perdeu.** Ela era um
`aviso--info` ocupando uma linha todo dia para dizer uma coisa que se aprende
uma vez. A frase é a MESMA, e há teste que prende que ela continua no DOM.

### O selo "Visto" (migração 121)

🔵 *"pode ter um flag de 'Visto' para que o usuário saiba o que já viu e o que
não, pois podem aparecer agendamentos no dia mesmo"*. Detalhe do modelo em
`docs/02`, seção `agendamento_visto`.

- 🔵 **No banco, por pessoa** — escolha dele. `localStorage` seria por máquina:
  quem abre no PC e depois no celular veria tudo como não visto outra vez.
- 🚨 **`NOVO` é a ausência de `visto_em`**, não "criado hoje".
- 🔵 **Os dois caminhos de marcar:** o botão *"Marcar como visto"* no cartão
  fechado, e a marca automática ao abrir — *"já confirma e avisa que confirmou
  também"*. O aviso é desta visita: recarregar não o repete, porque ele é sobre
  o gesto e não sobre o compromisso.
- 🚨 **Pedido que falha não marca nada na tela, e a frase aparece.** Selo que
  mente é pior que selo que falta.
- ⚠️ **O contador do dia** (*"3 serviços · 2 não vistos"*) é por pessoa, como o
  selo: diz o que falta a quem está olhando, não o que a equipe deixou de ver.

### "Ir para o card" — a âncora, e a permissão dele

```
/paineis/operacao?situacao=1316&os=17140,17141
```

- 🚨 **ÂNCORA, nunca `window.open`** — *"bloqueador de pop-up come `window.open`
  sem aviso, e aí o clique não faria nada e pareceria defeito"* (lição do
  `ModalKm`), com `rel="noopener"`.
- 🚨 **Segue a regra da `CFG_15.1`, não uma minha.** 🔵 Ele: *"PNL_1.1 tem tela
  de permissões nas configurações já pronta, deve seguir a regra dela mesmo"*.
  O botão só é desenhado quando `codigosPermitidos` tem `PNL_1.1` — medido em
  26/11: **8 dos 9 ativos** (só a Ludmila fora).
  ⚠️ **E eu havia dito errado nesta mesma sessão:** afirmei que o quadro era
  `owner` e que só 1 de 9 abriria. O `permissao: "owner"` é o **padrão do
  registro**; a concessão real vive em `tela_concedida`, lida a cada
  requisição. Ele corrigiu, e a medição confirmou.
- ⚠️ **TODAS as OS do compromisso vão na URL**, não só a primeira: um
  compromisso cobre várias OS, e o card de lá é por OS. É o que deixa o quadro
  dizer qual delas não está na coluna esperada.
- ⚠️ Compromisso **sem OS** não desenha o botão: não há card para onde ir.

### O outro lado: o foco de coluna na `PNL_1.1`

- 🚨 **Age UMA vez só.** O `carregar()` roda a cada filtro; refocar em cada um
  puxaria a rolagem de volta no meio do trabalho de quem opera.
- 🚨 **Sem query, nada muda** — e isto era o requisito mais duro: **10 arquivos
  de teste** pisam nessa tela e o arrasto dela **escreve no ERP**.
- 🚨 **Classe nova `coluna--apontada`, e NÃO a `coluna--alvo`:** aquela
  significa *"destino do arrasto"*, e emprestá-la faria o quadro mentir sobre
  onde o card vai cair.
- A rolagem acha a coluna por **`data-situacao` no DOM**, não por um `ref` por
  coluna — 17 `ref` para um gesto que acontece uma vez.
- 🔵 **OS fora da coluna:** diálogo *"O card do agendamento não está na coluna
  correta"* dizendo **onde ela está**; no Ok, foca essa coluna e põe a OS na
  busca. Levar calado faria o operador achar que o compromisso está em *Serviço
  Agendado* quando não está.
- ⚠️ **OS que não está em coluna nenhuma é outro caso**, com outra saída: o
  filtro *"só abertas"* nasce ligado, então OS fechada simplesmente não está no
  quadro — e o diálogo oferece desligá-lo.

### ⚠️ Os quatro ajustes que a revalidação pediu ANTES do código

Medidos antes de escrever, e é o que evitou a entrega pela metade:

1. **`agendar_2110.teste.js` monta esta tela 9 vezes.** Um teste lia
   `tbody tr`, e o helper `abrirReenvio` procurava *"Reenviar confirmação"*
   **solto na tela** — com cartão fechado o botão não existe, e caíam os 10
   testes da ponta 2. Uma linha no helper consertou os dez, **mantendo a
   intenção** de cada um.
2. 🚨 **Um teste da ponta 2 afirmava *"nenhum POST: a ação é de leitura"*** — e
   agora abrir o cartão marca o visto, que É um POST. A intenção dele era
   *"nada foi enviado ao cliente"*, então a medida passou a ser **precisa** em
   vez de ampla: nenhum POST **fora** do `/visto`. Medir "zero pedidos" era
   medir o acidente de a tela não ter nenhum outro.
3. **A 12ª conferência de CSS** reprova classe composta sem regra, e
   `npm run build` **é publicação**: as 17 classes `agd__` novas nasceram com
   regra, e nenhum `var()` novo entrou.
4. **O visto não entrou no `_CAMPOS`/`_DE`** de `agendamento.py`: os dois são
   compartilhados por `do_dia`, `por_id` e `aguardando_do_cliente`, e a última
   serve a aba **Confirmar**, que não tem atendente no contexto.

### ⚠️ E um teste meu que não media nada

A primeira versão de `painel_link_do_card_2611.teste.js` tinha um caso com
`expect(true).toBe(true)` e um comentário bonito no lugar da asserção — placar
verde comprado. Virou a medida de verdade: as três colunas têm de sair com
`data-situacao` igual ao `situacao_id`. Se esse atributo sair do template, o
foco para de funcionar **em silêncio**: a coluna abre, a classe entra, e a tela
simplesmente não rola.

### 🔴 O que falta, e é dele (`M17` linha 6)

Abrir a `ATD_7.1`, ver `NOVO` nos de hoje, marcar um **sem abrir**, abrir outro
e ler o aviso de que foi marcado, desfazer, e clicar **"Ir para o card"** em
dois casos: uma OS em *Serviço Agendado* e uma fora dela.

---

## `PNL_1.7` — Compras

> 🆕 **18/12/2026 (migração 163), dele:** *"Compras vira aba do Financeiro, mantendo funcionamento e amarrações"*. Compras deixou de ser item próprio do menu: é a terceira aba da tira do Financeiro (Financeiro · Serviço dos técnicos · Compras), com `aba_de: PNL_1.4` no registro e `painel_aba.painel = financeiro`. Rota, código, permissão, colunas, formulário e o "Registrar compra" não mudaram. Quem tem Compras e não tem o Financeiro continua com o item "Compras" no menu. O texto abaixo é o de 27/11 e descreve o painel próprio.

🔵 Ele, 27/11: *"proponha um novo de compras, sem vinculo de OS somente por
formularios"*, *"nao precisa propor colunas alem da primeira: nova
solicitacoes"*, *"sera somente interno"*. E, ao perguntar para que serviria o
campo Setor: *"não precisa de setor, só de um campo de justificativa e um campo
com anexo para Sugestão de compras - por enquanto"*.

**Uma coluna: `Nova solicitação`.** Grafia dele, singular e com acento. Card em
coluna única não tem para onde ir — o `<select>` de mover não tem destino. Não é
defeito: é o painel no primeiro dia, como Contratual e Financeiro nasceram em
06/11.

🚨 **NENHUM `.vue` DE PAINEL NASCEU POR CAUSA DESTA TELA.** Compras é a
`PainelAba.vue` com outro `meta.aba` — ela lê `rota.meta.aba` e busca
`/api/paineis/aba/PNL_1.7`. É daí que vêm, inteiros e sem uma linha copiada, o
cabeçalho (dialeto `painel__*` / `controles__*`), a coluna, o card fechado
(`CorpoDoCard.vue`), o card aberto (`DialogoDeChamado.vue`) e o CSS. Em 25/11
editar aquele arquivo mexeu em quatro painéis dele sem pedir (*"não sei o pq
mexeu nas outras abas"*); aqui ele não é editado.

⚠️ **Compras nasce com a divergência de cabeçalho que já existe:** `h1` de
16px, como as outras quatro de painel, contra os 20px da Operação. É o `G2` dos
Próximos Passos, e consertá-lo mudaria quatro painéis dele de uma vez — fora
deste pedido.

**O card não tem OS, e isso não é exceção construída.**
`paineis._card_do_chamado` devolve `os_id`, `numero_ordem`, `situacao_id` e
`situacao_em` **fixos em nulo** para card de solicitação — e são exatamente
esses quatro campos que a tela lê para não oferecer arrastar para o ERP nem o
`<select>` de mover situação. O *"sem vínculo de OS"* dele é o estado natural
deste caminho.

🚨 **O título do card fechado é o SOLICITANTE.** `_nome_do_chamado` lê só
`COMPANY_TITLE` e `CONTACT_NAME`; Compras não tem cliente, tem quem pediu. Com
os dois vazios o card escreveria literalmente `cliente ?, fora do nosso
cadastro`, que é `M12` — tela que mente. O campo se chama `CONTACT_NAME` por
isso, e **nenhuma linha de `paineis.py` ou `CorpoDoCard.vue` mudou**.

⚠️ **E o solicitante não é pergunta:** a rota interna injeta o nome de quem está
logado em `valores` **antes** do `validar()`, e a tela o mostra travado pela
prop `travados` do `CamposDoFormulario`. Se ela confiasse no que o navegador
manda, bastaria abrir o inspetor para registrar outra pessoa como quem pediu.

**O formulário tem três campos para preencher**: justificativa (texto,
obrigatório), **valor estimado** (texto, opcional) e anexo (arquivo, opcional).

🔵 **O valor entrou em 27/11, depois do mockup** — *"só o campo"*: o painel
**não soma nem ordena** por ele, e isso é decisão dele. Quem quiser o total
soma à mão, e a tela não promete o contrário.
⚠️ **Não é obrigatório**, de propósito: quem pede nem sempre sabe o preço, e
campo obrigatório que ninguém consegue preencher vira número inventado — pior
que vazio, porque tem cara de dado.
⚠️ Item, quantidade e prazo seguem **fora, por enquanto** — a palavra é dele.

🚨 **E aqui eu me corrijo.** Esta seção dizia que *"acrescentar campo depois é
linha em tabela, não migração nem deploy"*. 📏 Medido em 27/11: **não existe**
rota, tela nem script que acrescente campo a formulário que não vem do Bitrix —
o `gravar_definicao()` monta campos do bruto do loader e o `COMPRAS` tem
`bitrix_id NULL`. Para este formulário, *"é dado"* significaria **SQL sem
rastro**. O campo entrou na **migração 123**, e é lá que alguém o acha.

**Os dois vazios da coluna continuam distintos** (`M12`): `Vazia.` quando não há
card, e `N cards, nenhum casa com a busca.` quando a busca filtrou tudo. No
primeiro dia a coluna diz `Vazia.`, e é o certo — não parecer quebrada.

### Quem vê, e quem pede — o desencontro é de propósito

O painel nasce **`owner`**, como toda aba nova. O botão **Solicitar**, no
compositor do chat interno, é **`ATD_6.1`** (atendimento). Quem pede compra não
precisa ver o painel de compras — e é isso que se quer: com os dois em `owner`,
nove de dez não poderiam pedir. Conceder a `PNL_1.7` a alguém é gesto dele na
`CFG_15.1`, onde ela aparece sozinha porque aquela tela deriva de
`grupo_da(t) == "Painéis"`.

### 🔴 O que falta, e é dele (`M17` linha 6)

Ligar o formulário na `FRM_1.1` (ele nasce `ativo = false`), abrir o chat
interno, clicar em **Solicitar**, enviar, abrir `/paineis/compras`, ver o card e
abri-lo. **Placar verde e build limpo não são esta linha.**

---

## 27/11 — o OBS do card nos quatro painéis: permissão, anexo e o anexo do formulário

🔵 Ele, 27/11, sobre Compras: *"ja pode colocar o campo de OBS nas mesmas
regras dos demais paineis - com anexo, historico"*; e depois, decidindo a
permissão: *"permissões dessa tela devem ficar com as mesmas das demais --
**quem ve usa tudo**. E as permissões ficam com a das demais em `CFG_15.1`"*.

🚨 **MEDIR O PEDIDO MOSTROU QUE *"as mesmas regras dos demais painéis"* NÃO
INCLUÍA ANEXO.** Três achados, e nenhum era de Compras — eram dos quatro
painéis que compartilham o `DialogoDeChamado.vue`.

### Achado 1 — anexar observação existia só na Operação

O controle de subir arquivo estava escrito **só** em `PainelOperacao.vue`. O
diálogo compartilhado — Compras, Contratual, Financeiro e Pós-venda — **baixava**
anexo que já existisse e não tinha como anexar. A rota existia desde 25/11; o
que faltava era a tela.

**Entrou:** o `Anexar` no rodapé das Observações, com rótulo visível, a pílula
do arquivo escolhido e o `✕` para desistir. Sem texto, o texto é inventado com
o nome do arquivo (*"(anexo) orcamento.pdf"*) — a rota recusa texto vazio, e
anexo solto não se explica daqui a três meses. É a mesma frase da Operação.

🚨 **E UMA REGRESSÃO MINHA, PEGA POR TRAVA ANTIGA.** Eu troquei a atualização
local da lista por uma releitura da ficha, e o
`painel_chamados_0511.teste.js` reprovou: *"a observação salva aparece **sem
recarregar a ficha**"* é garantia desta tela desde 05/11. Agora a lista vem da
resposta da rota (garantia preservada) e a releitura acontece **só quando houve
anexo** — porque os anexos de cada observação não vêm na resposta, só na ficha.

### Achado 2 — porta trancada: três rotas exigiam a tela da Operação

Em 05/11 as rotas de card passaram a conferir **a aba do próprio card** em vez
de `PNL_1.1` fixo. O conserto pegou as de escrever e deixou **três** para trás:
anexar na observação, apagar a observação e baixar o anexo.

📏 As observações **1718** e **1912** são de cards do Contratual: quem tivesse
aquele painel **escrevia** observação e tomava **403** nos outros três gestos.
Ficava invisível porque owner passa por tudo — e apareceria no instante em que
ele concedesse um painel a alguém.

**Entrou:** `_aba_da_observacao`, que resolve a aba pela solicitação ou pela OS
do card, e `_exigir_aba_da_observacao` nas três rotas.

🚨 **O RECUO PARA `PNL_1.1` NÃO É PREGUIÇA, É MEDIÇÃO.** As observações
recentes de OS (**90990**, **90996**, **17151**) **não têm linha em
`pipeline_card`** — a OS existe no Harmonit e o card nunca foi semeado. Sem
esse recuo elas virariam 403 **para o owner também**, e anexar na Operação
pararia de funcionar.

⚠️ **O CHECKLIST FICOU DE FORA, e é medição:** aquelas rotas são chaveadas por
`numero_os` + `situacao_id`, e card de solicitação não tem OS. Checklist é
recurso de OS; passá-lo à aba do card não daria checklist a Compras, daria uma
rota que não resolve nada.

### Achado 3 — o anexo do formulário nunca chegava ao card

`paineis._card_do_chamado` devolvia **`"anexos": 0` fixo**, enquanto os dois
construtores de card mais antigos já contavam de `formulario_arquivo`.

📏 O card **4360** (Contratual) tem **1** anexo e o card dizia **0**; o
**4134** tem **2**. Depois do conserto, medido em produção: **8 dos 12** cards
do Contratual passaram a mostrar a pílula *"N anexo(s)"* — oito documentos que
o cliente anexou e que estavam invisíveis no quadro. Financeiro: 1 de 19.

**Entrou:** a contagem em `pipeline.cards_da_aba`, o `c.get("anexos")` no card,
e a seção **Anexos do formulário** no card aberto, com o nome, o tamanho e o
botão de baixar — pelo `util/baixar.js`, nunca por `<a href>` cru, que não leva
o cabeçalho de sessão e abre aba em branco no 401.

🚨 **E A ROTA DO ARQUIVO GANHOU A SEGUNDA PORTA.**
`GET /api/solicitacoes/{id}/arquivo/{id}` exigia `FRM_1.1`, que é **owner** —
mostrar o anexo no card com aquele link daria 403 a quem tem o painel. Agora
vale `FRM_1.1` **ou** a tela da aba do card daquela solicitação.
⚠️ **Nenhuma porta fechou:** quem entrava pela `FRM_1.1` continua entrando, e
solicitação que nunca virou card não tem aba — aí a `FRM_1.1` segue sendo a
única porta, e *"não achei aba"* **não** vira *"deixa passar"*.

### As travas

`tests/teste_obs_permissao_por_aba.py` (10),
`tests/teste_anexo_do_formulario_no_card.py` (6 + 1 pulada),
`src/obs_anexo_no_dialogo_2711.teste.js` (10) e
`src/anexo_do_formulario_no_card_2711.teste.js` (6).

⚠️ Em cada um dos quatro há trava para o caminho **novo** e trava para o
caminho **antigo** — porque este diálogo serve quatro telas dele, e foi o erro
de 25/11 (mexer no arquivo compartilhado mudou quatro painéis sem ele pedir)
que põe essa exigência aqui.

---

## 27/11 — Compras ganha três colunas, e a ajuda da tela deixa de mentir

🔵 Ele, depois de ver o mockup: as colunas são *"Em cotação + Aprovado +
Comprado"*, o valor estimado entra como *"só o campo"*, e sobre a ajuda:
*"Sim, texto por painel"*.

### As quatro colunas, e o que elas mudam no gesto

| ordem | coluna | `final` |
|---|---|---|
| 1 | Nova solicitação | não — é onde o card nasce |
| 2 | Em cotação | não |
| 3 | Aprovado | não |
| 4 | **Comprado** | **sim** |

🚨 **`final` só na última, e é o que dá desfecho ao card.** Sem ele o Finalizar
não tem para onde levar e o contador de *"parado nesta etapa desde"* nunca
fecha. Marcar `Em cotação` como final faria o quadro tratar o meio do caminho
como conclusão.

🚨 **E ISTO MUDA O GESTO, não só o dado.** A tela só desenha o `<select>` de
mover com mais de uma etapa (`etapas.length > 1`). Com uma coluna ele não
aparecia — e o arrasto não tinha destino. Agora os dois existem.

⚠️ `depois_da_situacao` e `recebe_situacao` ficam **nulas** nas quatro:
preencher qualquer uma ligaria o semeador de OS a este painel, e o painel é
*"sem vínculo de OS"*.

### 🚨 `M12` — a ajuda prometia o que Compras não podia fazer

O balão `?` é desenhado pela **mesma** `PainelAba.vue` nas cinco telas, e dizia
*"Clique nele para abrir a ficha, os recados e o **checklist**"*.

📏 **Checklist é recurso de OS**: as rotas são chaveadas por `numero_os` +
`situacao_id`, e card de solicitação não tem OS. Em Compras a promessa era
impossível, não apenas imprecisa.

📏 **E nenhum teste prendia esse texto** — 0 ocorrências de *"Arraste o card"*
em `tests/` e nos `*.teste.js`. Texto sem trava não acusa quando a entrega
seguinte o deixa mentindo, e foi assim que ele ficou.

**O que mudou:** dois blocos de marcação no mesmo lugar — `v-if` para a
`PNL_1.7`, `v-else` para as outras quatro.

🚨 **E o recado dos quatro painéis antigos é o MESMO NÓ, palavra por palavra.**
Um mapa de strings perderia os `<strong>` ou pediria `v-html`; trocar o texto
deles por uma variável é o tipo de mexida que em 25/11 mudou quatro painéis sem
ele pedir. A trava é nominal: uma asserção por painel, as quatro antigas medidas
contra o texto de hoje (`ajuda_por_painel_2711.teste.js`).

⚠️ **O que eu NÃO mudei, e fica dito:** nos outros quatro painéis a frase do
checklist continua como está. Lá ela é **às vezes verdadeira** — card que veio
de OS reendereçada tem checklist —, e ele pediu os quatro **verbatim**. Deixar
a frase mais exata (*"nos cards que vieram de OS"*) é uma linha, e é decisão
dele.

### A trava

`ajuda_por_painel_2711.teste.js` (10): cinco painéis por nome, as quatro
antigas verbatim, a `PNL_1.7` sem a palavra *checklist*, e uma tela
desconhecida caindo no texto de sempre — degrada com recado genérico, nunca com
balão vazio.

---

## 27/11 — o Salvar da observação não salvava em card de OS (reportado pela Karla)

🔵 Ele: *"verifique o pq o OBS dos cards do financeiro nao esta salvando ao
clicar em salvar - reportado por Karla"*.

🚨 **DUAS CAMADAS, E A DE CIMA ERA SILENCIOSA.**

### Camada 1 — a tela retornava sem fazer nada

`salvarRecado`, no `DialogoDeChamado.vue`, lia **só**
`ficha.chamado.solicitacao_id`. Num card de **OS** o servidor **não monta
`chamado`** — ele só o faz quando o card tem `solicitacao_id` —, então o `sid`
vinha vazio e a função caía no `return`. **Nenhum pedido, nenhuma mensagem,
nenhum erro no console.** O botão parecia morto.

📏 **O dado que explica por que apareceu no Financeiro e não no Contratual:**

| aba | cards só de OS | de solicitação |
|---|---|---|
| `PNL_1.4` Financeiro | **13** | 6 |
| `PNL_1.5` Contratual | **0** | 13 |
| `PNL_1.1` Operação | 2 | 12 |

O Contratual tem **zero** card só de OS. O defeito estava lá o tempo todo e não
havia como vê-lo naquele painel.

⚠️ **É anterior à entrega de hoje**, e eu conferi contra o arquivo de antes: o
mesmo `if (!texto || !sid) return`.

**O conserto:** a função passou a escolher a rota pelo card — `solicitacao_id`
vai para `/chamado/observacao`, `numero_os` vai para `/observacao`. 🚨 E card
**sem os dois** não manda pedido nenhum: o CHECK `os_observacao_tem_um_dono`
recusaria, e tela que manda o que o banco recusa troca um silêncio por um erro.

### Camada 2 — a quarta rota da família da porta trancada

`POST /api/paineis/operacao/observacao` exigia `requer_tela("PNL_1.1")`, e quem
relatou tem o **Financeiro**. É a quarta rota que 05/11 deixou para trás, junto
com anexar, apagar e baixar.

🚨 **Consertar só a tela trocaria o silêncio por um 403.** As duas camadas
foram na mesma passagem, por isso.

### 🚨 E a medição derrubou o meu próprio modelo: uma OS pode estar em DUAS abas

Eu havia escrito o resolvedor no singular, com `ORDER BY c.id LIMIT 1`. A minha
própria trava caiu: 📏 as OS **17120** e **17141** têm card na **Operação e no
Financeiro ao mesmo tempo** — são reendereçadas da migração 106. O `LIMIT 1`
escolhia a mais antiga, e quem tinha a outra aba tomava **403 num card que está
no painel dele**.

Virou `_abas_da_os` (lista) e `_exigir_qualquer_aba`: **a observação pertence à
OS, não a um dos cards dela**, então qualquer aba onde ela apareça autoriza.
📏 E solicitação **não** atravessa aba — 0 casos medidos —, então ali a lista
tem no máximo um item.

⚠️ O recuo para `PNL_1.1` continua, pelo mesmo motivo medido: há OS com recado
e **sem linha em `pipeline_card`**. Lista vazia é 403 — *"não achei aba"* nunca
vira *"deixa passar"*.

### E uma correção num comentário meu do mesmo dia

Eu havia escrito que as observações vinham *"da mais antiga para a mais nova"*.
📏 Erradas as duas consultas: `passagem.observacoes` e
`observacoes_da_solicitacao` ordenam `o.em DESC, o.id DESC` — **da mais nova
para a mais velha**. Quem inverte é o **template**, na hora de desenhar. O
`[0]` é o recado novo, e é por ele que o anexo sobe quando a rota não devolve
`id` (a da OS não devolve).

### As travas

`tests/teste_obs_do_card_de_os.py` (5) · `src/obs_do_card_de_os_2711.teste.js`
(5) · e `tests/teste_anexo_do_envio_interno.py` (8), que fechou o caminho do
**anexo no envio interno** — ele estava no ar sem trava, e é o segundo gesto do
MVP: as duas listas paralelas (`campos` e `arquivos`), a recusa de arquivo em
campo que não aceita, e o obrigatório cobrado pelo servidor.

⚠️ Em cada arquivo há trava para o caminho **novo** e para o **antigo** — este
diálogo serve quatro painéis dele.


---

# 🆕 09/12/2026 — telas migradas do FPSL

O conteúdo de cada uma é o da tela de origem no FPSL (mesmas rotas, mesmos
dados, mesmas ações), redesenhado no padrão do MoviZap (`tela__cabecalho`,
`AjudaDaTela`, `tabela`, tokens). Ver `docs/03` para a passagem.

## REC_1.1 — Resumo (Financeiro)

Rota `/financeiro/resumo`. Fala com o FPSL em `receita/*`.

## CAR_1.1 — Contas a Receber

Rota `/financeiro/contas-a-receber`. Fala com o FPSL em `car/*`.

## CAR_1.2 — Gerar Contas a Receber

Rota `/financeiro/contas-a-receber/gerar`. Fala com o FPSL em `car/gerar*, car/os, car/termo`.

## COB_1.1 — Cobrança

Rota `/financeiro/cobranca`. Fala com o FPSL em `cobranca/macros, car/gerar*`.

## FIN_1.1 — Conferência de Fechamento

Rota `/financeiro/conferencia`. Fala com o FPSL em `conferencia-fechamento*`.

## CTR_2.1 — Resumo (Contratual)

Rota `/contratual/resumo`. Fala com o FPSL em `contratos/visao, contratos/carteira`.

## CTR_1.1 — Gestão de Contratos

Rota `/contratual/gestao`. Fala com o FPSL em `contratos/*`.

## CTR_2.2 — Movimentação

Rota `/contratual/movimentacao`. Fala com o FPSL em `contratos/conferir, contratos/gravar`.

## CTR_2.3 — Auditoria de Contratos

Rota `/contratual/auditoria`. Fala com o FPSL em `contratos/auditoria`.

## CAD_3.1 — Resumo (Cadastro)

Rota `/cadastro/resumo`. Fala com o FPSL em `cadastros/resumo`.

## CAD_3.2 — Empresas e Pessoas

Rota `/cadastro/empresas`. Fala com o FPSL em `cadastros/empresas, espelho, interruptor`.

## CAD_3.3 — Parceiros

Rota `/cadastro/parceiros`. Fala com o FPSL em `cadastros/parceiros`.

## CAD_3.4 — Interno

Rota `/cadastro/interno`. Fala com o FPSL em `cadastros/interno`.

## COB_2.1 — Regras de Cobrança (09/12, nova)

Rota `/financeiro/regras-de-cobranca`. Fala com o FPSL em `cobranca/regras*`.
Cada regra: quando (dias em relação ao vencimento), canal (WhatsApp ou
e-mail), ação (lembrete, aviso, inadimplência, bloqueio sugerido) e o modelo
da mensagem com chaves. 🚨 Nascem desligadas e a tela não envia nada.

## FIN_3.1 — Gastos (09/12, nova)

Rota `/financeiro/gastos`. Fala com o FPSL em `gastos*`. Lançamento livre com
data, competência, descrição, valor (centavos), categoria, centro de custo e
fornecedor; anular com motivo (nunca apagar); grade com filtros e CSV.


## EST_1.1 — Resumo (Estoque, 09/12)

Rota `/estoque/resumo`. O estoque lido do Harmonit: grupos de produto, rastreadores e chips. Fala com o FPSL em `estoque/*`.

## EST_1.2 — Compras (Estoque, 09/12)

Rota `/estoque/compras`. Compras de aparelhos, chips e acessórios; recebidas entram no saldo. Fala com o FPSL em `estoque/*`.

## EST_1.3 — Inventário (Estoque, 09/12)

Rota `/estoque/inventario`. Contagem física por estado do aparelho; grava o saldo com motivo. Fala com o FPSL em `estoque/*`.

## EST_1.4 — Base tecnológica (Estoque, 09/12)

Rota `/estoque/base`. Rastreadores e chips como estão no Harmonit. Fala com o FPSL em `estoque/*`.

## EST_1.5 — Relatórios (Estoque, 09/12)

Rota `/estoque/relatorios`. Fora de veículo e instalados por modelo, saldo por estado, chips. Fala com o FPSL em `estoque/*`.



## EML_1.1 — 09/12/2026: aderência ao Gmail e caixas penduradas (E1 a E5)

🔵 Dele: *"e-mail faltando recursos, deve ser 100% aderente ao Gmail e permitir
por abas logar mais contas de google também, que ficarão fixas e não precisarão
de recall, pois ficarão penduradas pelo usuário - essa info também deve ir à
ficha interna de contas logadas"*. Levantamento: `Desktop\email_gmail_091226.md`.
Decisões: **D1** owner e admin penduram caixa em qualquer pessoa · **D2** só
`@movisat.com.br` · **D3** escopos novos, todos reconectam **uma vez** · **D4** sem
resposta: desfazer = 10 s (`MOVIZAP_EMAIL_DESFAZER_S`) · **D5** push instantâneo
(E7) depois dos recursos.

**E1 — abas fixas e estado.** `email_conta` ganhou `via` (`oauth` | `delegacao`),
`escopos`, `estado` (`ok` | `reconectar` | `delegacao_recusada` | `removida`),
`estado_motivo`, quem pendurou/tirou e quando (migração **138**). A caixa que o
Google recusa **não some**: `/api/email/caixas` devolve `precisam_reconectar` e a
aba oferece "Reconectar". Pendurar = `POST /api/email/contas/pendurar` (só
owner/admin; prova a delegação ANTES de gravar); tirar =
`/api/email/contas/{id}/despendurar` (linha fica, `estado = removida`). A caixa
pela delegação **nunca pede recall**. O refresh token passa a ser **cifrado**
(Fernet, `MOVIZAP_EMAIL_CIFRA`, `movizap/cifra.py`, prefixo `enc1:`); o código lê
os dois formatos e `scripts/cifrar_tokens_email.py` cifra os antigos **depois do
restart** (guarda cópia `email_conta_token_copia_0912`, que se apaga depois de
conferir a leitura). 🚨 Perder a chave = toda caixa OAuth reconecta.

**E2 — ficha Interno (CAD_3.4), aba "Contas Google".**
`GET /api/atendentes/{id}/contas-google` (nunca devolve token): endereço, via,
estado, desde, quem pendurou, último uso, permissões, o que falta reconectar e a
agenda. Owner/admin pendura e tira dali.

**E3/E4 — recursos do Gmail** (`movizap/gmail_extra.py`): busca com os operadores
do Gmail (`/api/email/busca-gmail`; o que não está no espelho vem em "fora do
painel"), paginação sem o teto de 60 ("Carregar mais", `deslocamento`), responder
a todos (Cc = os outros, sem a minha caixa), criar/aplicar/tirar marcador,
rascunhos **no Gmail** (aba Rascunhos; salvar, reabrir, descartar), imagem no
corpo (`cid:`, parte relacionada), HTML do compositor passa pelo
`email_html.seguro` (sem script, evento nem `javascript:`), ver imagem/PDF sem
baixar. Com o escopo novo (D3): autocompletar destinatário pelos contatos do
Google (sem o escopo, só o que o painel já sabe), filtros e resposta automática
(férias) em "Configurar caixa".
🚨 Escopo novo nunca quebra o que funciona: caixa OAuth sem ele recebe 409
("Reconecte...") antes de chamar o Google; na **delegação** o escopo novo vai só
no pedido do recurso — pedir no token de sempre um escopo que o Admin Console não
autorizou derruba a delegação inteira (`unauthorized_client`).

**E5 — desfazer e agendar** (`movizap/email_agendado.py`, migração **139**). Os
dois são a mesma fila (`email_envio_agendado`): Enviar sai em 10 s com
"Desfazer" à vista; Agendar guarda para a hora escolhida (aba Agendados: muda a
hora, cancela). Dispara o timer do serviço (10 s) e o cron de minuto
`scripts/enviar_agendados.py` (agendados e o desfazer que um restart
interrompeu). 🚨 Nada sai em dobro: `_tomar` passa `pendente → enviando` num
UPDATE só. Falha fica escrita na linha (`estado = falhou`, `motivo`).

**E0 — gesto dele no Google Cloud Console (falta):** conferir a tela de
consentimento OAuth — *User type* (Interno/Externo) e *status* (Teste/Produção);
Externo em Teste = tokens de 7 dias, o que impede o "sem recall" das caixas
OAuth. E, para a delegação ganhar os recursos novos, autorizar no Admin Console
(Segurança › Controles de API › Delegação em todo o domínio) os escopos
`contacts.readonly`, `contacts.other.readonly` e `gmail.settings.basic` para o
cliente da conta de serviço.

**Falta (E6/E7):** push instantâneo (`users.watch` + Pub/Sub, D5 depois).

---

## 🆕 09/12/2026 (noite) — Aparência por pessoa, atalho no nome, Sair com confirmação, divisor de dia

```
Objetivo:     dele (mockup aprovado, canvas FN2t8bYfwhS8BWMj3tEdBA, linha
              "Minha conta — aparência personalizada"): cada pessoa escolhe o
              fundo do menu nas cores da logo, a letra "preto ou branco", a
              fonte (Inter funcionando, Arial, Roboto) e o tamanho; "o topo do
              menu tbm precisa acompanhar a cor ... todo ele"; o nome no rodapé
              abre a Minha conta; o Sair pede confirmação
Hoje:         = o objetivo. No ar 19:48 (`index-DQNLta3z.js`)
Por quê:      o cinza #CBD5E1 do menu "não ajuda a visibilidade" (dele) e a
              Inter era pedida no CSS sem nunca ser carregada (Segoe UI na prática)
Reavaliar se: a marca mandar os códigos oficiais das cores (os 6 da logo foram
              medidos a olho na imagem)
```

- **Minha conta (`CFG_10.1`)**: o cartão "Tamanho da letra" virou **"Aparência"**:
  fundo (8: Azul Movisat, Preto, Vermelho, Vinho, Laranja, Amarelo, Verde, Azul
  claro), letra (Branco/Preto — a sem contraste fica **bloqueada**, com o motivo),
  fonte (Inter, Arial, Roboto), tamanho (Normal a +3), "Voltar ao padrão" e
  "Salvar". A escolha aparece NA HORA no menu de verdade; **só o Salvar grava**;
  sair da tela sem salvar devolve o gravado.
- 🚨 **Cada fundo tem UMA letra com 4,5:1** (medido e preso no
  `tests/teste_aparencia_0912.py`): Azul Movisat, Preto, Vermelho e Vinho → branca;
  Laranja, Amarelo, Verde e Azul claro → preta. O servidor recusa a outra (422).
- **Onde mora:** preferência `aparencia` em `preferencia_atendente`
  (`movizap/preferencia.py`, sem migração); `PUT /api/eu/aparencia`; a sessão
  (`/api/sessao/eu`) devolve `aparencia`; `util/fonte.js` marca a raiz com
  `data-menu-fundo`, `data-menu-letra`, `data-fonte-familia`; as cores e a fonte
  saem do bloco "A APARÊNCIA DA PESSOA" de `estilo/tokens.css`.
- **O topo do menu acompanha inteiro**: fundo do topo = fundo escolhido, logo
  BRANCA com letra branca e PRETA com letra preta (`--menu-logo-inverte`).
  Fora do azul de sempre, o item ativo deixa o acento azul e vira véu da letra +
  a barra; os selos seguem a letra.
- ⚠️ **Padrão mudou para todo mundo:** letra BRANCA (o "Cinza claro" saiu das
  opções) e a fonte **Inter de verdade** (`@fontsource-variable/inter`, servida
  pelo painel; Roboto por `@fontsource/roboto` 400/500/700). Quem não escolher
  nada vê o menu azul com letra branca e a tela em Inter.
- **Menu**: o nome no rodapé é link para `/config/minha-conta` ("Minha conta"
  embaixo do nome); **Sair** abre "Sair do MoviZap?" com **Cancelar** como botão
  principal e com foco (Enter sem pensar não sai), Esc e fundo fecham.
- **Divisor de dia** (Caixa e Chat interno), dele: *"ainda vejo a faixa das
  conversas disputando campo com elas"* — saiu o fio de ponta a ponta e a margem
  alta; fica a pílula no centro (`divisor_sem_faixa_0912.teste.js`).
- **Download de anexo de formulário com acento no nome** (ex.: "ã") quebrava o
  cabeçalho: agora `filename` ASCII + `filename*=UTF-8''` (achado pela suíte).

## 🆕 09/12/2026 (20:00–20:20) — a varredura das pendências (entregues)

- **Lista da Caixa: o rótulo "HOJE"** (dele: *"permanece disputando o card da
  conversa"*). Desde 13/11 o rótulo de período morava DENTRO do
  `.conversas__item`, que é linha flex: ocupava largura ao lado do card e
  espremia o nome. Agora é `<li>` próprio acima do card
  (`periodo_fora_do_item_0912.teste.js`; âncora do `card_direita_0311` atualizada).
- **Sair do grupo conclui a conversa** (dele: *"sai do grupo EC33/J16 mas ele
  permanece aparecendo"*). A saída marcava e registrava, mas deixava a conversa
  em `nova`. `conversas.sair_do_grupo` agora chama `encerrar` (não envia nada);
  a 158097 (EC33/J16/DK19) foi concluída às 20:16
  (`tests/teste_grupo_saida_conclui_0912.py`).
- **E-mail (E3 que faltava): categorias do Gmail** como abas da Entrada
  (Principal, Promoções, Social, Atualizações, Fóruns — os `CATEGORY_*` já
  vinham no espelho) e, na barra de seleção, **marcar/tirar importante** e
  **marcar como spam** (sai da Entrada, com **Desfazer**). Pela rota de
  marcadores que já existia. ⚠️ "Silenciar fio" não existe na API do Gmail
  (`email_categorias_0912.teste.js`).
- **Agendamentos: "Tentar de novo"** (§3.8): `POST
  /api/agendamentos/{id}/harmonit/tentar-de-novo` → `agendamento.
  tentar_de_novo_no_harmonit`. 🚨 Repete **só as OS sem compromisso** no
  Harmonit (a que já foi nunca ganha um segundo — o defeito dos compromissos em
  dobro); cancelado não volta; desligado não vai
  (`tests/teste_agendamento_tentar_de_novo_0912.py`, 3 rodadas).
- **Contas a Receber › Gerar:** bloco "Conferir antes de fechar" com o que a
  planilha cobra e o contrato não sustenta — ver FPSL `docs/fpsl/32`, 09/12 noite.
- **Conversas `@lid` da importação:** reparo aplicado (`reparar_lid_0912.py
  --todos`, validado 1 antes): 4 mensagens movidas para a conversa certa e 4
  telefones corrigidos; ficam 9 sem número achado, que só se resolvem quando o
  cliente escrever de novo.

## CAD_3.5 — Catálogo (Cadastro, 10/12)

🔵 Dele, 10/12: *"uma base de produtos e serviços para relacionar aos contratos
como vínculo de inventário ... como a do Harmonit, só que aqui no MoviZap"*.
Mockup 4 aprovado no mesmo dia. **Fase 1**: o catálogo, a tela e a semente.

- **Cabeçalho:** "Catálogo de produtos e serviços" e o botão **Novo item**.
- **Filtros:** Tipo (produto, serviço, adicional), Cobrança (mensal, única,
  por unidade, a definir), Buscar (nome, código ou código do Harmonit) e
  **Ocultar inativos** (nasce marcado).
- **Grade:** Código · Nome · Tipo · Cobrança · Preço padrão · Harmonit ·
  Abrir. Preço vazio aparece "—"; produto sem preço e com valor do aparelho
  mostra o valor com a etiqueta "patrimonial". Paginação 10/25/50/100/Todos,
  nascendo em 10.
- **Abrir / Novo item:** nome, tipo (só na criação: o código depende dele),
  cobrança, unidade (na cobrança por unidade), preço padrão, valor
  patrimonial (só produto), código no Harmonit e, na edição, a caixa **Ativo**
  e quem criou e quem alterou por último.
- Rotas: `GET/POST /api/catalogo`, `PUT /api/catalogo/{id}` (`rotas_catalogo_1012.py`).
- **Fase 2** (depois): a linha do contrato aponta para o item (o inventário) e
  a exceção de preço por cliente ou termo.

## 🆕 10/12/2026 (noite) — Painel OP, chamado, técnicos (o que entrou e as regras)

### PNL_1.1 — o card NASCE na etapa do mapa (D21 dele)
- O FPSL, nos DOIS `_criar_uma_os`, lê `GET /api/ponte-fpsl/etapa-inicial` (tabela `etapa_inicial`, migração 145) e avisa `POST /api/ponte-fpsl/nascimento`. Tipo fora do mapa ou MoviZap mudo → nasce em 16487, sem parar a geração.
- O nascimento é uma passagem sem etapa de origem (`os_passagem.nascimento`, uma por OS). Se a etapa tem disparo ligado, o aviso sai 5 s depois, no código (`movizap/nascimento_card.py`), sem confirmação; teto de 10 nascimentos com aviso por minuto (acima: "Não enviei", é do operador).
- Semente: Contrato novo e Aditivo → 251; Substituição → 890; o resto → 16487 (a Manutenção inclusive: a 251 exige termo). Editável em Configurações › Disparos Operação ("Etapa em que o card nasce").
- Validado de verdade em 10/12: OS 17105 (Pastelaria Velasco), etapa 1316 — aviso em 5,6 s; o segundo nascimento da mesma OS é recusado.

### PNL_1.1 — Mover em grupo
- Botão "Mover em grupo" no cabeçalho (só para quem pode mover). Filtro por número do TERMO (igual) ou CLIENTE (sem acento/caixa); cards marcados; etapa de destino; "Conferir" mostra a prévia do servidor; "Mover e avisar" ou "Mover sem avisar". Teto de 30 cards por vez (escritas em série no Harmonit). Etapas nossas não são destino. O Esc fecha (escuta no documento; a raiz não recebe foco).
- Cada card passa pelo `passagem.mover` (trava de 60 s por OS, coluna, conflito com o ERP...); recusado fica fora com o motivo, os outros seguem.
- UMA mensagem por cliente (agrupada pelo telefone de destino), só com as OS que andaram, pelo mesmo `enviar_preparado`; cada passagem do grupo é reservada antes e guarda o texto — nenhum card do grupo avisa sozinho depois. Variável `{{Grupo: OS e placas}}` (uma linha por OS).
- Rotas: `POST /api/paineis/operacao/grupo/previa` e `/grupo/mover` (`rotas_grupo_1012.py`, `movizap/mover_grupo.py`). Validado de verdade em 10/12 com as OS 17105 e 16991 da Velasco.

### Chamado — Finalizar com "Gerar OS"
- Na Operação, o Finalizar oferece **Resolvido · Gerar OS · Não atendido** (o "Não atendido" fica: sem ele a coluna Não atendido, pedido dele de 02/12, é inalcançável). Nas outras abas nada muda.
- "Gerar OS" abre o modal das 4 etapas do FPSL (Tipo · Cliente pelo documento · Placas · Prévia e Gerar) só para os 3 perfis de manutenção (com troca de tecnologia, com troca, no local), REAPROVEITANDO as rotas `/painel/api/operacoes/...` pela ponte — as regras e validações são as do FPSL. Com OS nascida, o chamado fecha como Virou OS e guarda os números num recado. `movizap/chamado_gera_os.py`, `componentes/GerarOsDoChamado.vue`.

### PNL_1.6 — "Recibo", não "comprovante"
- Dele: o documento que o técnico envia *"não é comprovante, deve ser: 'Recibo'"*. Só o TEXTO VISÍVEL mudou (selo, botões, título do diálogo, rótulos, avisos, nome do arquivo baixado); rota `/comprovante`, colunas `comprovante_*` e nomes internos ficam (são dado gravado).

## 🆕 10/12/2026 (noite) — Pagamento técnicos (PNL_1.4, Financeiro) e o cabeçalho padrão dos painéis

### Pagamento técnicos — as regras DELE (mockup aprovado; as 9 respostas)
- **Coluna "Pagamento técnicos"** é a primeira do Financeiro (migração 146: etapa de ordem 0, `config.pagamento_tecnicos_etapa_id`; tabelas `pagamento_pedido` e `pagamento_pedido_log`). Recebe SÓ o formulário de pagamento dos técnicos (`formularios.destino_padrao`). Os 10 pedidos abertos de 10/12 foram levados (`scripts/pagamento_tecnicos_levar_1012.py`).
- **Grupo = técnico (CPF/CNPJ → ficha) × SEXTA de pagamento.** Fechamento SEMANAL, pago toda sexta (ou último dia útil — não há calendário de feriados no sistema: hoje é sempre a sexta). Pedido de semana passada entra no próximo pagamento com selo "da semana de dd/mm". **"Sem técnico identificado"**: só visual, sem ação, não gera pagamento. Usuário interno e pedido de teste vão para "À parte" (usuário interno não pode ser técnico pago).
- **Elo:** o nº do orçamento (15 de 18 pedidos medidos); orçamento da numeração antiga vale se as OS estão no Serviço dos técnicos e o valor bate com o ERP.
- **Divergência:** sem regra de quem ganha — o grupo aberto mostra campo a campo o que diverge (pedido × orçamento × ERP) para a operadora arrumar. Ações: Aprovar, Devolver/Descartar (pedem motivo), Substituir o #N (o anterior fica no log), "Aprovar os N conferidos".
- **Serviço dos técnicos (PNL_1.6):** o card mostra "pedido R$ X · N de M OS pedidas" e a barra de OS pedidas; o **Preparar** mostra antes o que o lote leva sem acordo — a operadora concorda ou desmarca (nunca barra calado).
- **Formulário público** (`/f/pagamento-tecnicos`): OS já pedida → 409 ANTES de gravar anexo; modal "Esta OS já foi pedida" com o log e "Substituir o anterior" (só se o anterior está em conferência/devolvido; aprovado/pago oferece "Enviar assim mesmo"). Página pública: número/data/log só se o anterior é do MESMO CPF/CNPJ. Os outros 14 formulários não passam pela regra (teste). O formulário NÃO virou "só orçamento" (a conferência é a razão).
- Rotas `/api/pagamento-tecnicos/*` (`rotas_pagamento_tecnicos_1012.py`, `movizap/pagamento_tecnicos.py`); a coluna pede `PNL_1.4`, o Serviço dos técnicos `PNL_1.6`.
- Futuro (dele, não construído): painel de acesso dos técnicos para marcarem o que querem receber na semana.

### O cabeçalho padrão dos painéis (`componentes/CabecalhoDoPainel.vue`)
- Linha 1: o nome com o "?" COLADO a ele (antes o "?" caía uma linha abaixo na Operação) e as ações à direita ("Atualizar" só ícone, `aria-label`/`title`). Linha 2: filtros e contadores (só quando há). O código da tela NÃO entra no cabeçalho (fica na barra de status).
- Em uso na Operação, nas abas (`PainelAba`) e no Serviço dos técnicos (título "Financeiro": ele é a aba 2 do Financeiro).
- Cards: selos neutro / âmbar (parado, perto do prazo) / vermelho (atrasado, alerta — vermelho sobre branco, 4,8:1); sombra `--sombra-card`; a primeira coluna (a fila de trabalho) em azul claro (`.coluna--fila`) em TODOS os painéis. **Painéis não abrem no celular** (no celular: conversas, e-mail e agendamento).
- Aberto: o token `--erro-texto` (#B91C1C) e tirar do `CorpoDoCard` o tipo e o cliente repetidos.

## 🆕 10/12/2026 (fim da noite) — Solicitações em abas, imagens do chat interno, convite do formulário

### FRM_1.1 — Solicitações em duas abas
- Dele: *"os flags de ativo em uma aba e o relatório dos formulários em outra ... ver o ajuste e dimensionamento"*. **Relatório** abre primeiro (uso do dia a dia; o link `?solicitacao=` do painel abre nele) e **Formulários** tem os interruptores de ativo; cada aba com contador ("N nova(s)", "N de M no ar"). Mesmas rotas e permissões (`PUT /api/formularios/{codigo}/ativo`, só owner).
- Dimensionamento: a lista ocupa a largura toda; com uma solicitação aberta divide 3/2 com a ficha (ficha ≥ 320 px; abaixo de 980 px vira uma coluna); as tabelas rolam dentro do cartão. Medido no Chromium depois do build: a página não vaza a 1440 nem a 390 px (antes: 228 px escondidos na rolagem lateral a 1440).

### Chat interno — imagens sob demanda (a regra do WhatsApp)
- A sala abre com as 60 mensagens mais recentes; as anteriores atrás de "Carregar N anteriores" (de 200 em 200), a MESMA regra e o mesmo markup (`.anteriores`) da Caixa de Entrada. Só as mensagens na janela buscam mídia; imagem chegando reserva 220×160 (a rolagem não pula); citação/busca mais antiga abre a janela até ela; a verificação de 5 s não busca mídia das ocultas. Medido: sala 875 de 39 pedidos/1,4 MB para 1/0,1 MB; sala 6786 de 60 para 8.

### Formulário público — CNPJ na base = sem aviso
- Regra dele: *"a última tela que valida deve ler a validação da primeira — se há CNPJ importado na base, por definição não há aviso"*. O convite busca a empresa ao preencher o CNPJ, e o Enviar busca o CNPJ antes de perguntar "Sem empresa vinculada" (antes, quem vinha por convite — FIRST S/A, 10/12 — ouvia o aviso com a empresa na base). Teste `src/convite_busca_empresa_1012.teste.js`.

## 🆕 10/12/2026 (fechamento) — PNL_1.6: cards fechados e abertos por etapa (mockup aprovado)
- **Causa do "feio" (medida):** o card aberto ficava em 420 px com 3.271 px de rolagem interna — a regra global `.modal__caixa { max-width: 420px }` (`estilo/componentes.css`) vencia o `min(760px, 92vw)` da tela. Agora `.modal__caixa--tecnicos` (até 1180 px) SÓ nesta aba; os outros diálogos continuam em 420.
- **Card fechado:** técnico em preto + "X de Y artefatos"; duas caixas lado a lado "A pagar (ERP)" e "Pedido" (âmbar + selo "pedido difere do ERP" quando difere nas OS pedidas); selos neutro/âmbar/vermelho/verde; rodapé "serviços desde dd/mm · paga sexta dd/mm". "Sem técnico identificado": os nomes do ERP numa linha pequena no card fechado (regra dele de 25/11: "o card já direciona").
- **Card aberto (todas as etapas):** tabela uma OS por linha (≥ 900 px; `display: contents` + grade, DOM igual), na ordem da data do serviço; rodapé de ação FIXO "N marcada(s) · R$ soma". Validação: "recibo em X de Y · Z fica(m) para trás" e "Montar arquivo com X"; o Recibo é botão na linha que abre o diálogo de sempre.
- **`CorpoDoCard` (também na Operação):** sem cliente/tipo repetidos; tempo na etapa e prazo viram selos (vermelho sobre branco quando atrasado). Token novo `--erro-texto: #B91C1C`.
- **Medido no Chromium (1440 px):** card aberto 1180 px, rolagem 1.832 px (34 OS em tabela), rodapé visível sem rolar; Operação sem linha repetida em 30 cards, sem vazar.
- ⚠️ **"paga sexta" sumia com o dado real:** o servidor manda `dia_de_pagamento` já em dd/mm ("11/12") e a tela passava por `diaMes()` (espera ISO); o dublê do teste usava ISO — irreal. Consertado (aceita dd/mm) e o teste usa o formato real.

## 🆕 10/12/2026 (último bloco do dia) — Orçamento editável, Agendar do técnico, mensagem do agendamento
- **Editar orçamento** (`componentes/EditarOrcamento.vue`, na aba Orçamentos e no modal): mesmo NÚMERO, versão +1, PDF "Versão N - substitui a anterior" reenviado na conversa do técnico, motivo obrigatório. `PUT /api/orcamentos/{id}` e `GET /api/orcamentos/{id}/edicao` (`rotas_orcamento_1012.py`), quem pode emitir (`ATD_1.2`). **Trava do servidor:** OS fora da etapa 1 (`movimentacao`) da aba 2 do Financeiro, em lote, orçamento cancelado ou FPSL sem resposta → não edita (daria conflito com o fechamento). **Log interno sempre** (`orcamento_log`, migração 147): criado, editado, reenviado (com quem reenviou), cancelado — antes, depois e motivo. Preço com PONTO decimal (regra de sempre do orçamento).
- **Agendar (tipo técnico):** campo próprio de KM (com a calculadora) e a lista já com os serviços da FICHA do técnico (mesmo os de valor zero) em quantidade 0 — linha com quantidade 0 não vai ao PDF; serviço sem preço na ficha segue fora (regra de 04/11). **Resumo do dia** ao escolher a data (`GET /api/agenda/do-dia` — ⚠️ não `/api/agendamentos/do-dia`, que o `/api/agendamentos/{id}` engolia): mesmo técnico a menos de 1 h fica em vermelho; só avisa.
- **Aba "Últimos orçamentos" do técnico:** os 5 mais recentes, com editar (ou "travado" e o motivo) e "Ver todos" → Orçamentos filtrado pelo técnico.
- **"Concluir"** depois do "Agendado para…": fecha sem parecer cancelamento.
- **A mensagem do agendamento:** a bolha do painel desenha o bloco entre crases como o WhatsApp (monoespaçado, sem as crases à vista — vale para qualquer mensagem); continuações alinhadas na coluna do valor. A DUPLICADA de 10/12 17:24 era o "Enviar ao cliente" + o "Escrever no compositor" ainda ativo: depois de enviar, o compositor trava.
- Validado no Chromium: 31 "editar" na aba, o diálogo abre com KM + serviços da ficha; a bolha da mensagem de teste em monoespaçado sem crases.

## OPE_1.1 — Ordem de serviço (FPSL interno, 14/12)

`frontend/src/telas/operacional/OrdemDeServico.vue` (casca) e, na mesma pasta,
`OsLista.vue`, `OsFicha.vue`, `OsImpressa.vue`, `OsGerarDoTermo.vue`,
`OsRelatorio.vue`, `CadastroDaOS.vue`, `osUtil.js` e `os.css`. Dado e regra no
FPSL interno (`~/fpsl_interno`: `fpsl_interno/ordem.py`, `bases.py`,
`dominios.py`, `operacoes/rotas.py`, `app.py`). Só owner.

🔵 Forma: a raspagem do hControl (`Raspagem_hControl_Ordem_de_Servico.md`) e o
mockup aprovado por ele em 14/12 (`C:\code\fpsl_interno\mockup\`). Fora da
tela por decisão dele: o Quadro (o painel segue no Harmonit), Obra/Imóvel,
retenções, Vendedor, Zona/Partição, peso, Locação, Local do serviço e veículo
na linha do técnico. A numeração SEGUE a do Harmonit (`meta.os_numero_base`,
17236 em 14/12): a próxima OS é a 17237.

- **Aba Lista** (a Lista e a Consulta de lá, juntas): filtros à vista —
  abertura de/até (nasce no mês atual), fechamento de/até, cód. cliente,
  nome/razão social, contato; **Filtros avançados** — nº da OS, tipo, problema,
  prioridade, situação, status, produto/serviço, material/serviço, técnico,
  status do técnico, agendamento de/até, placa, placa (oficina), cidade,
  estado. Seletor **Todas / No prazo / Em atraso / Finalizadas** (pelo SLA da
  prioridade), **Limpar**, **Colunas** (guarda a escolha), **Exportar** (CSV) e
  **Buscar**. Visões: geral, por produto/serviço, por material/serviço, por
  técnico e por hora, com as colunas da Consulta.
- **Aba A OS:** seções que recolhem, cada uma com a sua cor e o resumo na
  linha — Cabeçalho, Cliente (contato e local de prestação gravados na OS),
  Veículo, Itens (**Comodato** e **Cobrar** são caixas de marcar), Técnicos
  (agendar, reagendar, status, finalizar técnico), Equipamentos (adicionar,
  instalado, trocar, desinstalar), Checklist do técnico, Anexos, Solução
  técnica e Histórico. Cliente, veículo e item vêm das bases clonadas no FPSL
  interno. Barra: **Salvar**, **Finalizar** (caixa de ciência "depois de
  finalizada, a OS não pode mais ser alterada", com a flag **Enviar OS ao
  Cliente**; Ok / Cancelar), **Reabrir** e **Excluir** (pedem a palavra
  digitada e o motivo), **Imprimir** (a OS enxuta: logo, o serviço, o cliente e
  o veículo, sem itens), **Enviar por WhatsApp** e **Enviar por e-mail** (para
  o contato gravado na OS; rota `POST /api/operacional/os/<n>/enviar`,
  `movizap/os_envio.py`).
- **Aba Gerar do termo:** a aba Operações do FPSL atual, trazida para cá — as
  etapas Documento, Cliente, Placas e Ordens de serviço, com a mesma trava de
  ordem, o círculo numerado pela cor do estado e o rodapé Voltar / "Etapa N de
  5" / o que falta / Avançar — mais a etapa nova **Itens por placa** (uma linha
  por placa, os itens já marcados pela quantidade do termo, ajuste à mão; a
  conta tem de bater para avançar). O cliente é conferido na base interna pelo
  documento; a OS nasce interna; a escrita na WESO tem interruptor e está
  desligada.
- **Aba Relatório:** nome/razão social, período de abertura (atalhos), seletor
  de prazo, a grade e o detalhe "Material/Serviço" por OS; Imprimir e Exportar.
- **Aba Cadastros:** Prioridade, Problema, Tipo, Situação e Status, juntos.

### Ajustes de 14/12 (tarde), depois de ele usar a tela

- **Nova OS:** a OS em branco já traz Itens, **Técnicos e agendamento** (técnico, data inicial e
  responsável, com o formulário aberto) e Equipamentos. Dele: *"não há campo de técnico na OS"*
  -- a tela só os mostrava depois de salvar. O Salvar cria a OS e grava cada um; o topo da OS
  mostra "agendada para dd/mm hh:mm · técnico".
- **Gerar do termo:** nasce com o 1º tipo de operação escolhido e o campo do PDF à vista (aceita
  arrastar), como no FPSL. Dele: *"onde foi parar o campo para anexar?"*.

- **Gerar do termo → inventário:** ao **Gerar as OS**, o termo entra no inventário do cliente
  (veículo que entra, sai ou troca; item mensal, comodato ou teste por placa; cobrança única na
  variável do mês), com a marcação da etapa "Itens por placa". A tela mostra o resultado logo
  abaixo das OS: "Inventário do cliente atualizado pelo termo N: ..." ou o motivo de não ter
  mudado (operação que não muda inventário, termo já aplicado, placas da rodada diferentes das
  lidas do termo), e cada pendência. É o que alimenta a aba Inventário da `CTR_1.1`.

### Checklist do técnico pelo link da OS (14/12, tarde)

🔵 Dele: *"cada técnico vai receber o link para preencher a OS no navegador"*, link *"específico
para aquela OS"* que *"depois expirará"*; *"o operador clica em gerar link ... e em enviar ao
técnico, ao fazer isso abre a conversa dele do movizap já com o link no corpo de texto"*;
*"vários campos já podem ser preenchidos com dados da OS e não precisam aparecer nas etapas,
precisa ser objetivo"*; as etapas *"nascem fechadas"* e o técnico preenche na ordem que quiser.

- **Dentro da OS, seção "Checklist do técnico":** **Gerar link** (um por OS; pede técnico
  agendado; vale 24 horas e morre ao enviar), **Copiar link**, **Enviar ao técnico** (abre
  `/atendimento?numero=<telefone da ficha do técnico>&texto=<texto pronto>`: a Caixa de entrada
  só põe o texto no campo, quem envia é a pessoa), **Preencher aqui** (o operador, na `OPE_3.1`)
  e **Cancelar link**. Recebido o checklist, a seção mostra os DADOS: as respostas por etapa, as
  fotos e as duas assinaturas, com **Aprovar** e **Devolver ao técnico** (pede motivo; devolvido,
  gera-se outro link).
- **Página do técnico:** `forms.movisat.com.br/f/checklist?c=<token>`, sem login, no bundle
  público (`frontend/publico/ChecklistPublico.vue`). O que a OS já sabe (serviço, cliente, placa,
  técnico, agendamento) vem no topo e NÃO é campo. Etapas: O serviço · O veículo antes · O serviço
  feito · Quem acompanhou (nome, documento, assinatura na tela) · Técnico (assinatura dele). Cada
  foto tem **Tirar foto** e **Escolher da galeria**; as fotos são reduzidas no aparelho. O rodapé
  diz quantos itens faltam e leva até eles. Link inválido, vencido, usado ou cancelado mostra a
  mesma frase ("Este link não vale mais.").
- **Rotas:** públicas `GET` e `POST /api/publico/checklist/<token>` (o token é o segredo; o envio
  é repassado ao FPSL interno como chegou, teto de 28 MB) e, com a tela `OPE_1.1`,
  `POST /api/operacional/os/<n>/checklist/para-o-tecnico` (link, validade, telefone e texto).
  Regras em `movizap/checklist_link.py`; quem guarda o link e a resposta é
  `~/fpsl_interno/fpsl_interno/checklist.py`.
- **No envio da OS ao cliente:** quando a OS tem checklist que não foi devolvido, o PDF dele
  (respostas, fotos e assinaturas) segue junto do PDF da OS (`movizap/os_envio.py`).
- O link vale 24 horas (decisão dele, 14/12; no ar em 16/12). Escolhas minhas, que ele pode trocar: depois de enviado o técnico não (16/12, decisão dele: o técnico não edita, mas o operador gera link novo sobre o mesmo atendimento e ele reabre a resposta já enviada — ver `03_Registro_Telas.md`, 16/12.)
  edita; quando é o operador que preenche, as duas assinaturas deixam de ser obrigatórias e a
  resposta guarda quem preencheu.

## OPE_2.1 — Hub Técnicos (FPSL interno, 14/12)

`telas/operacional/HubTecnicos.vue`. Aba **OS do técnico** (dado do FPSL
interno: técnico, abertas, finalizadas, total, próxima; Abrir lista as OS dele)
e o caminho para as telas que já existem e não mudam: Técnicos, Agenda,
Orçamentos e Serviços e pagamento.

## OPE_3.1 — Checklist interno (FPSL interno, 14/12)

`telas/operacional/ChecklistInterno.vue` (`fpsl_interno/checklist.py`).
- **Respostas:** grade com filtro de estado; Abrir mostra valores e fotos;
  **Aprovar** ou **Devolver** (com motivo).
- **Checklist técnico:** é o "Preencher aqui" da OS — o operador preenche com as fotos que o
  técnico mandou. O número da OS carrega veículo, cliente e técnico; as fotos são escolhidas do
  computador; as duas assinaturas (quem acompanhou e o técnico) são opcionais aqui e a resposta
  guarda quem preencheu. O técnico não usa esta tela: ele preenche pelo link da OS (ver `OPE_1.1`).
- **Perguntas** (aba **Perguntas**, `ChecklistPerguntas.vue`; dele, 14/12: *"editar as perguntas do
  checklist do técnico, adicionar, remover, editar, se tiver imagem para pedir ou não, etc -- e daí
  salvar por tipo de OS"*): escolhe-se o **tipo de OS** (Padrão, Instalação, Retirada, Entrega de
  item, Substituição, Manutenção; **Novo tipo** cria outro, com as perguntas do padrão) e edita-se,
  etapa por etapa: o texto da pergunta, a **resposta** (Texto, Texto longo, Número, Escolha única,
  Múltipla escolha, **Foto**), as opções, se é **obrigatória**, se aceita várias fotos, a ordem
  (↑ ↓), **Remover** e **Adicionar pergunta**. **Salvar perguntas** grava o tipo; **Desfazer** volta
  ao salvo; "Ativo" tira o tipo das escolhas sem apagar. Quatro perguntas são do sistema e não saem
  nem mudam de tipo: nome e documento de quem acompanhou, a assinatura dele e a do técnico. O
  "Padrão" vale para a OS cujo tipo não tem checklist próprio. Editar um tipo não muda a leitura dos
  checklists já recebidos (a resposta guarda o retrato das perguntas do dia).
- **Perguntas, 2º desenho (14/12, aprovado por ele em mockup:** *"pode ter um grid com os checklists
  internos e daí botão de editar ou excluir, daí botão de novo tipo e abre tela para criar ou duplicar
  a partir de 1 -- tela inicial mais limpa"***).** A aba tem três vistas, uma por vez: (1) a **grade**
  "Checklists por tipo de OS" (Tipo de OS, Perguntas, Fotos, Obrigatórias, Situação, Alterado) com
  **Editar** e **Excluir** por linha e o botão **Novo tipo**; (2) **Novo tipo de checklist**: nome e
  "Começar com" **Em branco** (só as 4 perguntas do sistema) ou **Duplicar de um checklist**; (3) a
  **edição** do tipo: cabeçalho de uma linha (nome, Ativo, Desfazer, Salvar), lista de LEITURA por
  etapa (que recolhe) e a edição de UMA pergunta por vez no painel ao lado (texto, resposta, opções
  como etiquetas, obrigatória, várias fotos, etapa, Remover). "Voltar aos checklists" avisa se há
  alteração não salva. **Excluir** pede confirmação na própria linha; o Padrão não se exclui; no
  servidor é marca (`excluido_em`), não apagamento: as OS do tipo passam a usar o Padrão e os
  checklists já recebidos continuam legíveis. Vale este desenho; a descrição acima (lista suspensa de
  tipos e tabela de campos editáveis) é a 1ª versão, que saiu.
- **Qual tipo vale para a OS:** o tipo ativo cujo nome aparece no serviço, no problema ou no tipo da
  OS; senão o padrão. Na OS, ao lado de **Gerar link**, o operador vê o tipo escolhido e pode trocar;
  no preenchimento do operador há o mesmo seletor ("Tipo de checklist").
- 🚨 Esta tela é SÓ do checklist do técnico. O **Checklist de Cards** (`CFG_17.1`) é o checklist das
  ETAPAS do Painel de Operação, mora em Configurações e é outra coisa: a aba "Por etapa" que
  apontava para lá saiu em 14/12 (dele: *"acho que confundiu o Checklist das etapas do painel
  operacional com o checklist do técnico"*). A `CFG_17.1` não mudou.

## CTR_1.1 — aba Inventário na ficha do cliente (14/12)

Na gaveta do cliente da Gestão de Contratos, a terceira aba **Inventário** lê
`cliente/<documento>/inventario` do FPSL interno: os veículos do cliente, cada
um com rastreador, chip e os itens vigentes (mensal, comodato, teste, com o
termo de entrada), o número de ativos e o total mensal. Carrega só ao abrir a
aba; quem não tem tela do grupo Operacional recebe a recusa da passagem.

Testes: `tests/teste_ponte_fpsl_interno_1412.py`, `tests/teste_os_envio_1412.py`,
`tests/teste_checklist_link_1412.py` e `frontend/src/operacional_1412.teste.js` (MoviZap);
`~/fpsl_interno/tests/` (inclui `teste_os.py`, `teste_gerar_do_termo.py` e `teste_checklist_link.py`).

## A barra de ações e os botões da conversa — "ação → único lugar" (15/12/2026, noite)

🔵 Dele: *"ja existe regra para que eles existam, verifique e proponha e evite nova duplicações"* · *"botões em excesso não são bons"*. Esta tabela substitui o que a seção antiga da barra de ações dizia sobre onde mora cada botão.

| Ação | Único lugar | Quando aparece |
|---|---|---|
| Entrar (acompanhar) | linha da lista **e** cabeçalho da conversa aberta (exceção 1) | conversa em andamento com dono, para quem está de fora; nunca em "Minhas", nunca para quem é o dono ou já acompanha |
| Assumir | linha da lista **e** cabeçalho (exceção 1) | conversa sem dono |
| Reabrir (lista) / Reabrir e assumir (cabeçalho) | linha da lista **e** cabeçalho (exceção 1) | conversa encerrada sem outra aberta do mesmo número |
| Ir para a aberta | linha da lista | encerrada que já tem conversa aberta do mesmo número/grupo |
| Ações | cabeçalho | só quando a barra tem botão: quem está na conversa, ou quem está de fora na aba Time |
| Sair | barra de ações | quem acompanha |
| Tirar alguém ("×" no nome) | linha "acompanhando" | só o dono, e só no nome dos outros |
| Encerrar para todos / Concluir atendimento | barra de ações | as duas fileiras são alternativas (aba Time × demais), não duplicação |
| Transferir, Convidar, Devolver, Bloquear, Buscar | barra de ações | quem está na conversa |

Exceção 1 (única): pegar pela lista sem abrir × pegar depois de ler. Na conversa aberta o cabeçalho tem **sempre uma** ação de entrada, a um clique.

O que saiu em 15/12: o "Entrar" de dentro da barra (foi para o cabeçalho); o "Entrar" da linha para quem já acompanha; o "Reabrir e assumir" do fim do fio (o aviso "Atendimento concluído" ficou); o "×" no próprio nome; o botão "Ações" que abria faixa vazia.

Trava: `frontend/src/ux_bloco_c_1512.teste.js`, bloco "botões da conversa" — nenhum rótulo de ação aparece duas vezes na conversa aberta, nos quatro estados (minha, de fora com dono, de fora sem dono, encerrada), com a barra fechada e aberta. Botão novo na conversa entra nesta tabela e na lista `ACOES` daquele teste.

Não visto no navegador: a conversa aberta (a sonda não abre conversa de verdade); só a lista foi fotografada (92 "Entrar", 8 "Assumir" na aba Todas de um usuário novo).


## 17/12/2026 — textos novos nas telas (detalhe em `05_Frontend.md` e `07_Canais.md`)

| Tela | Texto | Quando aparece |
|---|---|---|
| Serviço dos técnicos (`PNL_1.6`), card da Movimentação | "Técnico do pedido sem cadastro no Harmonit: <nome>." | card sem técnico do Harmonit que tem pedido; sem pedido continua "Sem técnico identificado: não há a quem pagar." |
| Pagamento técnicos, grupo aberto | "Técnico sem cadastro no Harmonit: cadastre o técnico para poder aprovar." | grupo de técnico sem cadastro; os três botões de aprovar ficam travados |
| Pagamento técnicos, depois de aprovar | "#N aprovado com justificativa. Valor do pedido gravado na OS N." | aprovação que gravou o valor do pedido na OS |
| Pagamento técnicos, recusa do servidor | "<técnico> não tem cadastro de técnico no Harmonit. Cadastre o técnico antes de aprovar o pedido." · "O pedido vale R$ X e a OS está com R$ Y no ERP. ..." · "Não consegui gravar o valor aprovado na OS N: ... O pedido não foi aprovado." | aprovação recusada |
| Configurações (`CFG_0.1`) | grupos "Geral", "Atendimento", "Operação e painéis", "Sistema" · campo "buscar configuração" · "Nada com esse nome." | sempre; a última só com busca sem resultado |
| Formulário público "Compra de equipamento" | etapas "Contrato", "Seus dados", "O pedido" · "Quantidade. Deixe em branco se não precisar." · botão "Solicitar pedido" | formulário desligado até ele ligar |


## CFG_18.1 — Caixas de e-mail (29/12/2026)

```
Objetivo:     uma caixa do domínio (o sac@, por exemplo) aparecer como aba na
              tela de E-mail de várias pessoas, sem cada uma conectar a sua cópia
Hoje:         aba das Configurações, dele e do Rodrigo. Conecta a caixa pelo
              domínio e marca, numa grade pessoa × caixa, quem vê cada uma.
              Cada pessoa tem a própria (entra sozinha) + até 3 compartilhadas
Por quê:      dele, 29/12: "o Rodrigo logará em um painel e definirá neste quem
              verá qual e-mail nas abas"; antes, a mesma caixa em duas pessoas
              eram duas cópias sincronizadas
Reavaliar se: o teto de 3 apertar (é um valor em config) ou alguém precisar só
              ler sem responder (hoje quem vê também responde)
```

- **Blocos:** caixas compartilhadas (estado, última leitura, Reconectar, Remover, Conectar caixa) · grade "quem vê cada caixa" com contador "n de 3" e barra de Salvar que lista as mudanças · prévia das abas de uma pessoa · quem administra.
- **Regras do servidor** (`email_contas.py`): só `@movisat.com.br`; a delegação é provada antes de gravar; caixa própria de alguém não vira compartilhada; o teto é conferido no servidor; remover tira a aba de todos e guarda a linha e as mensagens; quem conecta não vê a caixa por ter conectado.
- **Lida, estrela, arquivada e lixeira são da caixa**, não da pessoa: o que um faz aparece para todos que veem aquela caixa.
- **Rotas:** `GET/POST /api/email/compartilhadas`, `PUT /api/email/compartilhadas/acessos`, `POST /api/email/compartilhadas/{id}/reconectar`, `DELETE /api/email/compartilhadas/{id}` — todas `CFG_18.1`.
- **Pendurar pela ficha Interno** deixou de ser do perfil admin: só quem tem a `CFG_18.1`.
- Plano, decisões e o que foi ao ar: `22_Email_Caixas_Compartilhadas.md`.


## 29/12/2026 — OPE_3.1 Checklist interno: aba Lista e o histórico do DataScope

- Abas: **Lista** (primeira, a que abre) · Respostas · Checklist técnico · Perguntas. Cabeçalho com "Novo checklist" à direita (leva à aba Checklist técnico).
- Lista: filtros Enviado de/até, Nº da OS, Placa, Nome / Razão social, Técnico, Tipo, Estado; recortes Todos · Com OS · Sem OS · Interno · DataScope, com a contagem; Limpar, Colunas, Exportar (CSV do que está na tela), Buscar. Colunas: Nº, Origem, Tipo, OS, Placa, Cliente, Técnico, Enviado, Arquivos, Estado. Até 300 linhas.
- "Abrir": resposta interna abre na aba Respostas (onde se aprova ou devolve); resposta do DataScope abre embaixo da lista, com os campos e as fotos, só para consulta.
- Dado: FPSL interno, `checklist/lista`, `checklist/datascope/{id}` e `.../arquivo/{codigo}`. O DataScope mora em banco próprio de leitura (`~/fpsl_interno/dados/historico_datascope/datascope.db`).
- OPE_1.1, aba A OS: a seção "Checklist do técnico" passou a se chamar **Checklist interno** e lista também os checklists do DataScope daquela OS (selo DataScope, sem ações).
- Dele, 29/12: "o checklist interno precisa de uma aba 'lista' como a de OS, adaptado da aba 'Respostas'", "não esqueça do cabeçalho também padrão"; mockup aprovado: "esta otimo - pode seguir com isso".

- **Ajustes do mesmo dia (17:51 e 18:11):** a Lista nasce como a de OS — "Enviado de/até" em hoje, sem tabela e sem contagem até o primeiro Buscar ou recorte; Técnico, Tipo e Estado ficam em "Filtros avançados"; Limpar volta a esse estado. No checklist do DataScope aberto (na Lista e dentro da OS) há o botão **PDF**, que busca no DataScope na hora do clique o PDF daquela resposta e o guarda no FPSL interno (`checklist/datascope/{id}/pdf`); só aparece quando a resposta tem PDF.
- OPE_1.1, aba Lista: a OS de origem "histórico" (2017 a 2024, importadas do retrato do Harmonit) mostra o selo de prazo **histórico** e não conta em "No prazo" nem em "Em atraso" (`osUtil.js`, `prazo`).


## FIN_4.1 — Notas fiscais (29/12, nova)

- Tela de consulta das notas fiscais de serviço emitidas. Só a aba **Lista**. Nasce só para o owner.
- Nasce como a Lista de OS: Emissão de/até em hoje, sem tabela e sem contagem até o primeiro Buscar ou recorte.
- Filtros: Emissão de/até, Nº da nota, CNPJ / CPF, Nome / Razão social. Filtros avançados: Competência, Série, Situação, Descrição do serviço, Valor de/até.
- Recortes com contagem: Todas · Com cliente · Sem cliente · Canceladas. Botões Limpar, Colunas, Exportar (CSV do que está na tela) e Buscar.
- Colunas: Nº, Emissão, Competência, Tomador (selo "sem cliente" quando o CNPJ/CPF não está no cadastro), CNPJ / CPF, Serviço, Valor do serviço, Valor líquido, Situação. Até 300 linhas. Rodapé com a quantidade e a soma do serviço e do líquido, sem as canceladas.
- Abrir: os dados da nota embaixo da lista e o botão XML, que baixa o arquivo original. Nada é emitido, alterado ou cancelado por aqui.
- Dado: FPSL interno, `notas/lista`, `notas/{chave}` e `notas/{chave}/xml`; banco próprio de leitura em `~/fpsl_interno/dados/notas_fiscais/notas.db`, montado dos XML raspados (`deploy/montar_base_notas.py`).
- Dele, 29/12: "ja pode propor a aba notas fiscais ... apenas a aba 'lista' para consulta, no padrao das demais"; "mockup aprovado - go".
