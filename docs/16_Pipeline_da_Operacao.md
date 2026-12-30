# Pipeline da Operação — o painel, a OS e o chamado

> **Escrito em 29/10/2026**, a pedido dele: *"proponha o plano e documente ele
> certinho com o que avançamos e com o que falta para continuar depois"*.
>
> 🚨 **Este arquivo é o plano DESTA frente.** O diário do dia continua em
> `06_Conteudo_das_Telas.md` (três entradas de 29/10), o modelo de dados em
> `02_Modelo_Dados.md` (migrações 079, 080 e 081) e o registro de telas em
> `03_Registro_Telas.md`. O `Proximos_Passos.md` aponta para cá e **não
> duplica** a lista.
>
> **Mockup:** `https://claude.ai/artifact/GXx2aBj4Tei8t51KR4HZSC` — dois
> quadros: o painel com as 11 OS reais desde 24/10, e o card fechado e aberto.

---

## 0. O que esta frente é, em três frases

O **chamado** entra por formulário (link público ou, depois, botão na conversa
do MoviZap). Ele **abre uma OS de análise no Harmonit**, uma por placa. O
**painel da Operação** é o pipeline dessas OS — 17 colunas, que são as 17
situações do ERP —, e cada card é o resumo de consulta rápida da OS, com o que
falta na etapa em que ela está.

🔵 **O motivo, nas palavras dele (22/10):** *"hoje ainda não usamos a situação
da OS, por isso o painel e consulta para atualizar a situação no painel"*.

---

## 1. O que avançou em 29/10 — e está no ar

### 1.1 O formulário de Suporte no formato novo (`forms.movisat.com.br/f/suporte`)

🚨 **"Igual os outros" não existia:** o formato novo estava **desenhado e não
implementado** (o arquivo de design de 23/10 diz *"nada aqui foi
implementado"*). O que havia no ar nos 15 era a página de 22/10 — rolo único,
sem logo, sem máscara, sem o `+`. Este é o primeiro, e com ele entrou o motor
que os outros 14 vão reusar.

| Peça | Estado |
|---|---|
| 4 etapas, trilho rolável, Voltar/Avançar | ✅ no ar |
| logo oficial (arquivo dele) + base `#021529` + catavento como código de etapa | ✅ |
| repetidor `+` nos campos múltiplos, `×` desabilitado na última linha | ✅ |
| máscaras com dígito verificador real (CPF, CNPJ), placa nos dois padrões, telefone, e-mail, CEP | ✅ |
| **CNPJ alfanumérico** (12 alfanuméricas + 2 dígitos, DV por ASCII−48) | ✅ |
| "Escolha…" esmaecido no campo, fora da lista | ✅ |
| botão **Buscar** no CNPJ, preenchendo a Empresa | ✅ |
| modal **"Sem empresa vinculada"** (Continuar / Cancelar) antes de enviar | ✅ |
| **frota ativa** do cliente marcável + *"Meu veículo não está na lista"* | ✅ |
| **regra da placa**: chamado só para placa ativa na WESO | ✅ |
| 6 ajustes dele (nome numa caixa, fantasma do telefone, 4 opções novas, sai o Assunto, campo mais alto, fonte da placa) | ✅ |

**Interruptor:** `formulario.formato` nasce `classico` nos 15 e **só o SUPORTE
está em `novo`**. Ligar o próximo é uma linha em `FORMATO_NOVO`, no
`scripts/carregar_formularios.py`, e rodar a carga — sem migração e sem deploy.

### 1.2 As 17 situações da OS, no Harmonit e no painel

**O catálogo do ERP foi ajustado** (`fpsl_weso/ajustar_situacoes_os.py`): **11
renomeadas, 6 criadas, nenhuma excluída, nenhuma sobrando.** Ids e ordem (a
ordem é o fluxo, e é dele) na entrada de 29/10 do `06_Conteudo_das_Telas.md` e
na tupla `SITUACOES` do `movizap/paineis.py` — **um lugar só**.

**O painel** passou a ter exatamente essas 17 colunas, saíram "Sem OS" e "Sem
situação", e saíram os três textos que ele mandou sumir. O que não tem coluna é
**contado** (`fora_do_quadro`), nunca escondido.

### 1.3 O que foi medido e passou a ser fato

| Medição | Número |
|---|---|
| `dataPrevisao` **é** a data de criação da OS | **12 de 12** OS conferidas contra a linha do tempo, mesmo minuto |
| a linha do tempo da OS **não registra situação**, só `status` | 2 a 3 eventos por OS (17043, 17045, 17046) |
| OS não excluídas com data ≥ 24/10 | **11** (6 não finalizadas) |
| placas com dono conhecido (Harmonit) | **9.114** |
| placas ativas (WESO = tem rastreador) | **1.998** |
| casamento, normalizando os dois lados | **1.918**; dos 80 restantes, **50 não são placa** (chassi/série na coluna `placa`) e **30** são placa que o Harmonit não tem → **98,5 %** entre as que são placa |
| conversas por cliente | média **2,2**, máximo **16** — mais de uma é o normal |
| contatos já casados com técnico do Harmonit | **187** |
| `ANÁLISE OPERACIONAL` no catálogo de problemas | **já existe: 12760** |

**Suítes no fim do dia:** **1885 Python** · **559 JS** · **46** na ponte do
FPSL.

---

## 2. As decisões dele desta volta (e as duas que mudaram de lado)

| # | Decisão | Palavras dele |
|---|---|---|
| D1 | Chamado **só para placa ativa na WESO** | *"essa é a regra"* |
| D2 | CNPJ **alfanumérico**, e todos os formatos de colagem | *"podem colar somente numero ou . e - e / tbm"* |
| D3 | **Uma OS por placa** (muda a de 23/10, que era 1 por envio) | confirmado na pergunta |
| D4 | OS **automática no envio** (muda a de 23/10, que era por botão) | *"todo chamado de suporte abrirá uma OS"* |
| D5 | As **17 situações**, nesta ordem | *"as situações já estão na Ordem"* |
| D6 | **677** = "Enviar por correio/transportadora"; "Entrega de materiais prontos" nasce nova | confirmado na pergunta |
| D7 | **15694** renomeada para "Atendimento finalizado" | confirmado na pergunta |
| D8 | Cards = **OS abertas**, de qualquer origem (painel, FPSL, formulário, à mão) | *"seja pelo painel, seja pelo FPSL, seja pelo formulario, seja a mão"* |
| D9 | **Data inicial 24/10**, e **só o owner** muda | *"a data inicial é somente do Owner"* · *"não vamos retroagir mais do que o dia que pedi"* |
| D10 | O fluxo em texto dentro da `solucaoTecnica` **vai ser apagado** — este pipeline o substitui | *"vamos apagar mais para frente"* |
| D11 | **Espelho da OS no card**, para alterar daqui também | *"pode ser"* |
| D12 | O R$ 0,01 do `ABERTURA DE OS` é **por OS**, simbólico | *"cada placa com OS de 0,01"* |

⚠️ **E um erro meu de método, registrado porque é o que não deve repetir:** eu
havia escrito em três arquivos que a lista da frota *"sugere, nunca
restringe"*. **Ninguém me disse isso** — eu inferi de uma medição minha (95 %,
e grosseira) e tratei a inferência como decisão. Resposta dele: *"a regra sempre
foi essa, voce quem decidiu algo sem perguntar e acabou fazendo trabalho atoa"*.
**Medição não vira regra sozinha.**

---

## 3. O PLANO — 6 blocos, na ordem de dependência

> Régua de pronto, igual para os seis: (a) as **duas suítes** passam; (b) o
> estado é **relido** e conferido, nunca o retorno da escrita; (c) **ele validou
> no navegador**. 🚨 `M9`: placar verde não vê tela quebrada.

### Bloco A — Criar a OS do chamado

```
Objetivo:     o chamado de Suporte vira OS de análise no Harmonit, automático
Hoje:         nada cria OS. `grep SalvarOrdemServico` no MoviZap = zero
Por quê:      é o que faz o card existir; sem OS o painel é uma tela vazia
Reavaliar se: ele voltar a querer criação por botão
```

- rota nova na ponte do FPSL: **criar OS** (`SalvarOrdemServico` com `id: 0`),
  pelo caminho provado do `os_ponte._corpo_de_escrita`;
- **uma OS por placa** informada; sem placa, uma OS só;
- campos: `tipoId` **1783** (MoviZap) / **1782** (link público) ·
  `problemaId` **12760** ANÁLISE OPERACIONAL · `situacaoId` **38** ·
  `prioridadeId` **382** Normal · `produtoServicoId` **670990** ABERTURA DE OS
  (**R$ 0,01 por OS**) · `descricaoDetalhada` = a observação do formulário ·
  **sem técnico**;
- `formulario_solicitacao` passa a guardar **N** OS, não uma: tabela de ligação
  (solicitação ↔ placa ↔ `os_id`);
- 🚨 **a falha tem de ser visível:** chamado gravado e OS não criada é o pior
  caso — o cliente recebe "recebemos" e ninguém abre OS. O envio **grava
  primeiro** e a OS entra em seguida; falhando, a solicitação fica marcada e
  aparece na linha de aviso do painel.

⚠️ **O que a decisão D4 traz:** o formulário é **público**. A isca, o tempo
mínimo de abertura, o teto de 5 envios/hora por IP e a conta de somar passam a
ser as únicas camadas entre a internet e a criação de OS **no ERP**.

### Bloco B — O painel monta os cards das OS que já existem

```
Objetivo:     as OS abertas desde 24/10 aparecem na coluna da situação delas
Hoje:         o painel só lê `formulario_solicitacao`, e há 1 (de CES)
Por quê:      decisão D8: o card é a OS, de qualquer origem
Reavaliar se: a data matriz dele mudar (é parâmetro, não código)
```

- rota nova na ponte: **OS por situação desde uma data**, lendo o cache
  `os_historico` que a rotina de varredura já mantém;
- a data vive em `/config › Geral`, **24/10/2026** inicial, **editável só pelo
  owner** (D9) — e a tela **diz desde quando** está montando;
- o card junta: OS (ERP) + cliente (nosso `cliente.harmonit_id`) + a
  solicitação, quando houver;
- **"aberta"** = não excluída e não finalizada. ⚠️ Medido: isso **não** esvazia
  as colunas finais (as 11 OS em "Atendimento finalizado" estão com status
  *Iniciada* — situação e status são eixos independentes), mas **zera o
  Financeiro** (as financeiras nascem `Finalizado`). Por isso o filtro "só
  abertas" é interruptor na tela, ligado por padrão.

### Bloco C — O tempo por etapa

```
Objetivo:     saber quanto tempo cada OS ficou em cada etapa
Hoje:         não existe em lugar nenhum
Por quê:      pedido dele, e é o que faz o painel responder "o que está parado"
Reavaliar se: o Harmonit passar a registrar situação na linha do tempo
```

🚨 **O Harmonit não guarda isso.** A linha do tempo registra só o `status`
(*Nova*, *Agendado*, *Fechamento Parcial*) — conferido em três OS. Então:

- tabela nossa de **passagem de etapa**: OS, de qual situação, para qual, quem,
  quando;
- o card mostra **dois tempos**: nesta etapa e total da OS;
- ⚠️ **para as 11 OS que já existem, a contagem começa no dia em que o card
  nascer** — e o card **diz isso**, em vez de inventar um número (D-resposta 2
  dele: *"pode colocar como data de criação do card"*);
- o que a linha do tempo **dá** e entra no card: **quem abriu e quando** (a
  17045 foi a Erika, 28/10 08:56:19) e **quem agendou** (*"Técnico Franck foi
  agendado"*, pela Aline).

### Bloco D — Mover o card (escrever a situação)

```
Objetivo:     arrastar o card muda a situação da OS no Harmonit
Hoje:         `pode_mover` é falso e não há gesto de arrastar
Por quê:      é o motivo que ele deu para o painel existir
Reavaliar se: nunca
```

✅ **A escrita está provada** (29/10, OS 16991): `SalvarOrdemServico` troca
`situacaoId` e a releitura dos 40 campos/listas acusa **só** o `situacaoId`.
- lê a OS, remonta as 25 chaves, troca a situação, grava, **relê e compara**;
- deu diferença fora da situação → o card **volta** para a coluna de origem e a
  tela diz o que foi tocado;
- carimba a passagem (Bloco C).

⚠️ **Ordem livre ou com regra?** O Harmonit aceita pular de qualquer situação
para qualquer outra — fui de "Serviço Realizado" para "Agendamento" e ele
aceitou. Se existe caminho proibido, a regra é dele. 🔵 Ele já disse: *"depois
vou montar as regras entre eles"*.

### Bloco E — O card aberto: os resumos, a prioridade, a observação e a conversa

```
Objetivo:     o card é consulta rápida e, aberto, é onde se age
Hoje:         o card leva para a FRM_1.1 e nada mais
Por quê:      pedidos dele de 29/10
Reavaliar se: ele achar que o modal fica melhor como tela
```

- **quatro resumos**, cada um num painel lateral: **Descrição da OS** ·
  **Solução técnica** · **Dados do chamado** (as respostas do formulário) ·
  **Agendamento** — este nasce desabilitado e **acende em "Serviço Agendado"**,
  dizendo por quê, e é o elo com a `ATD_7.1` (o compromisso já existe lá com
  `agendamentoId`);
- **prioridade** escrita no card fechado (nasce *Normal*; mudar é exceção, e
  exceção precisa ser visível sem abrir) e editável no aberto. ⚠️ Mudar
  prioridade **escreve a OS inteira**;
- **observação do painel**, com autor e hora, **no MoviZap**. Não vai para a
  `solucaoTecnica` — aquele campo é da operação, e o fluxo que está lá vai ser
  apagado (D10);
- **falar com o cliente**: 🚨 **mais de uma conversa é o normal** (média 2,2,
  máximo 16; a TGS tem 6). Com mais de uma, abre a lista com a última mensagem
  de cada;
- **falar com o técnico**: aparece quando o agendamento tem técnico — 187
  contatos já estão casados com o cadastro de técnico.

### Bloco F — O espelho da OS

```
Objetivo:     alterar a OS daqui, sem abrir o Harmonit
Hoje:         só a situação (Bloco D) e o endereço (21/10) são escritos
Por quê:      decisão D11 -- não existe link por OS no Harmonit
Reavaliar se: o Harmonit ganhar deep link por OS
```

🚨 **Não existe link por OS.** Medido: `https://hc.harmonit.com.br/Manager/OrdemServico`
responde 200 e **redireciona para `/Account/Login`**; é ASP.NET MVC e a OS abre
por postback/ajax — a URL não muda, como ele mesmo notou. Então o espelho é o
caminho.

**O que o espelho edita** (o `SalvarOrdemServico` é a OS inteira, e a doc deles
lista exatamente as 25 chaves que a ponte já remonta): situação · prioridade ·
previsão · descrição · solução técnica · endereço (7) · tipo · problema ·
produto/serviço · cliente · vendedor · local do serviço · as 3 retenções.

**O que tem rota própria** e não entra nesse save (medido: eles **sobrevivem** a
um save da OS): **materiais** · **técnicos/agendamento** · **checklist** ·
**oficina**.

🚨 **A trava de concorrência:** quem grava por último ganha, e o corpo é a OS
inteira. Então **reler imediatamente antes de gravar** e comparar com o retrato
que a modal carregou; mudou algo no meio → **recusa** e mostra o que mudou.
⚠️ Ele considerou o risco pequeno (*"cada 1 atua em uma área especifica do
fluxo"*) **e pediu a trava mesmo assim** (*"mas pode ter sim"*).

**Em duas fases, por decisão de superfície:** fase 1 = espelho de **leitura** +
escrever **situação, prioridade e observação**; fase 2 = descrição, solução
técnica, previsão e endereço editáveis.

---

## 4. 🔴 O que falta DELE

| # | Pergunta | Por que trava |
|---|---|---|
| 1 | **Validar no navegador**: `forms.movisat.com.br/f/suporte` e `/paineis/operacao` | `M9` — em 21/10 ele tirou sete apontamentos com 1572 testes verdes |
| 2 | As **2 OS com situação `0`**: a **17050** (DCBM, aberta hoje) vai para "Novo Solicitação 1ª" e a **17042** (DOCA, finalizada) para "Atendimento finalizado"? E a regra geral: `0` + *Nova* → primeira etapa; `0` + *Finalizado* → finalizado | sem isso, 2 das 11 ficam fora de coluna |
| 3 | Os **tipos 76 e 57**, que não existem no catálogo de 5 tipos (5 das 11 OS). Mostrar o número cru, ou **reescrever** para `2` Contrato? | reescrever é mexer em OS existente no ERP |
| 4 | O que a aba **Network** do navegador mostra ao abrir uma OS — se for `GET` com id, existe link; se for `POST`, não existe | decide se o Bloco F é o único caminho |
| 5 | **Ordem das etapas**: livre ou com caminho proibido? | ele já disse que monta as regras depois |
| 6 | Ligar o formato novo nos **outros 14 formulários** | é uma linha por formulário |
| 7 | O **texto dos termos de aceite** (teste gratuito, ficha cadastral, fornecedores) | aberto desde 22/10 |
| 8 | Os **50 registros da WESO com chassi no campo `placa`** — limpar a base ou abrir exceção na regra da placa? | hoje a regra recusaria o chamado desses clientes |
| 9 | Apagar a solicitação de teste **39** (é do **CES**, não do Suporte) | sobra de teste |

---

## 5. Onde está cada peça

| Peça | Arquivo |
|---|---|
| migrações | `migracoes/079_formato_novo_do_formulario.sql` · `080_ajustes_do_campo.sql` · `081_regra_da_placa.sql` |
| o mapa (formato, etapas, máscaras, ajustes) | `scripts/carregar_formularios.py` — `FORMATO_NOVO`, `ETAPAS`, `VALIDACOES`, `AJUSTES` |
| definição, validação, busca de cliente, regra da placa | `movizap/formularios.py` |
| rotas públicas | `movizap/main.py` — `_etapas_publicas`, `/cliente`, `/placa` |
| as 17 colunas | `movizap/paineis.py` — `SITUACOES` |
| máscara e conferência | `frontend/src/util/validacao_campo.js` |
| o renderizador dos campos | `frontend/src/componentes/CamposDoFormulario.vue` |
| a página pública | `frontend/publico/FormularioPublico.vue` · `identidade.css` · `movisat_logo.png` |
| o painel | `frontend/src/telas/PainelOperacao.vue` |
| ponte: placas, conferência de placa | `movizap/fpsl_ponte.py` + `fpsl_weso/fpsl_weso/routers/os_ponte.py` |
| o catálogo de situações | `fpsl_weso/ajustar_situacoes_os.py` |
| medições de hoje | `fpsl_weso/medir_situacao_os.py` · `medir_catalogo_situacao.py` |
| travas | `tests/teste_formato_novo.py` (31) · `tests/teste_paineis.py` (20) · `frontend/src/formulario_novo.teste.js` (38) · `painel_2210.teste.js` (16) |

---

# 6. 29/10, SEGUNDA VOLTA — BLOCOS A e B NO AR

> Pedido dele: *"depois de subir o painel, verifique: 1 sem OS (a escrita no
> Harmonit falhou) — abra em Solicitações"*, e antes disso *"continuar com os
> ajustes do painel operação + form + situação das OS"*.

## 6.1 O que entrou

| Bloco | Estado | Prova |
|---|---|---|
| **A — criar a OS do chamado** | ✅ **no ar** | OS **17056** criada e removida no ERP |
| **B — o painel monta as OS** | ✅ **no ar** | **10 cards reais** no quadro, com nome de cliente e de tipo |
| C — tempo por etapa | ❌ não começou | — |
| D — mover o card | ❌ não começou | `pode_mover` segue falso |
| E — card aberto | ❌ não começou | — |
| F — espelho da OS | ❌ não começou | — |

**Migração 082** (`solicitacao_os`) · **1 rota nova no MoviZap**
(`PUT /api/paineis/operacao/desde`) · **2 na ponte** (`POST /api/os/criar`,
`GET /api/os/por-situacao`) · módulo novo `movizap/chamado_os.py`.

## 6.2 O Bloco A, e o que a escrita real ensinou

🚨 **`SalvarOrdemServico` com `id: 0` DEVOLVE o número.** Era a única coisa que
nenhum teste podia responder — a doc do Harmonit documenta o retorno da rota
**básica**, não o da completa. Medido com uma OS de verdade (autorizada por ele:
*"criar uma e apagar"*): a resposta traz `numeroOrdem` **17056** e
`ordemServicoId` **927648**, e a releitura devolveu os **8 campos idênticos ao
pedido** — `tipo` 1782 · `problema` 12760 · `situacaoId` **38** · `prioridade`
382 · `parceiro` 68546 · `produtoId` 670990 · `status` 2 *Nova* ·
`dataPrevisao` no minuto do envio. A OS foi removida
(`RemoverOrdemServico`) e a leitura dela passou a recusar.

⚠️ **O número 17056 foi consumido e não volta** — remover a OS não devolve o
número à sequência. É o custo da prova, e foi uma vez.

**Os cinco ids de catálogo foram LIDOS do ERP antes de qualquer escrita**, não
copiados de memória: `1782` Demanda Interna · `1783` Solicitação de Cliente ·
`12760` ANÁLISE OPERACIONAL · `38` Novo Solicitação 1ª · `382` Normal. Id de
catálogo errado não dá erro de escrita — dá OS torta e muda no ERP.

⚠️ **`status = 2`, não o `1` do exemplo da doc.** Medido: `2` é "Nova" em 302
OS do cache, e a 17050 (aberta por eles em 29/10) nasceu com `2`.

### 🚨 O caso que o código trata e a doc deles não menciona

`criada` tem **três** valores, e o terceiro é o que importa: `True` nasceu ·
`False` não nasceu · **`None` = não se sabe** (o Harmonit aceitou a escrita e
não disse o número). No caso `None` a linha é marcada e **a retentativa não
acontece** — tentar de novo abriria a **segunda** OS.

⚠️ **Timeout da ponte cai em `None`, e foi um erro que quase ficou no código:**
*"não respondeu no tempo"* **não** quer dizer *"não gravou"* — a escrita pode
ter chegado ao Harmonit e a resposta ter se perdido na volta. O `_postar` da
ponte agora marca `incerto` no timeout, e só nele.

### A ordem é chamado primeiro, OS depois

O pior caso da frente é o cliente ler *"recebemos sua solicitação"* e ninguém
abrir OS. Então o envio **grava**, as linhas de `solicitacao_os` nascem com
`os_id` nulo, e cada falha fica **escrita na linha** e contada no painel. Criar
a OS antes perderia o chamado inteiro quando o ERP estivesse fora do ar — que é
justamente quando o cliente mais precisa ser ouvido.

🔴 **A pendência que isto deixou, e é dele:** o `SalvarOrdemServico` **exige
`clienteId`**, o formulário é público e o modal *"Sem empresa vinculada"* deixa
enviar sem empresa. Hoje o chamado de quem não é cliente fica gravado,
**marcado**, e aparece na linha de aviso do painel — em vez de virar OS de um
cliente inventado. Se ele quiser um "cliente avulso" no ERP para esses casos, é
uma linha.

## 6.3 O Bloco B, e dois números do plano que estavam errados

🚨 **"Só abertas" NÃO zera o Financeiro.** O plano da manhã dizia que zerava.
Medido: o Financeiro (15746) vai de **6 para 2** cards, não para 0 — há OS
financeira que não está `Finalizado`. O interruptor continua valendo (ele muda
o quadro), mas a razão escrita estava mais forte que o dado.

✅ **Os 9 clientes das OS estão TODOS no nosso cadastro** — nenhum card sem
nome. Era um risco nomeado e não se materializou.

**O quadro agora é a união de duas fontes**, deduplicada pelo `numero_ordem`:
as OS do ERP desde a data matriz (via ponte) **mais** as nossas solicitações que
já têm OS. Isso é o que faz a tela sobreviver à ponte caída.

⚠️ **Ponte caída não esvazia o painel**, e a tela DIZ: sem o FPSL o quadro cai
de 10 para 2 cards, e um quadro pequeno sem explicação faria o operador concluir
que não há trabalho — justo na hora em que há.

**A data matriz** vive em `config.painel_operacao_desde`, nasce
**2026-10-24** (D9) e **só o owner muda** (`PUT /api/paineis/operacao/desde`
recusa com 403). ⚠️ A permissão da tela não bastava: `PNL_1.1` abre o painel
para a operação inteira, e mover a data muda o que **todos** veem.

## 6.4 🚨 Uma pendência DELE morreu por medição

A pergunta nº 3 (*"os tipos 76 e 57 não existem no catálogo de 5 tipos —
mostrar o número cru ou **reescrever** para `2` Contrato?"*) **era uma pergunta
errada, e a minha.** São **duas rotas diferentes**:

| rota | devolve |
|---|---|
| `ObterListaTipoOrdemServico` | **5** — os selecionáveis em tela |
| `ObterTiposOrdemServico` | **28** — o catálogo inteiro |

Os tipos existem todos: **`76` Instalação rastreador · `57` Retirada · `77`
Upgrade** (este terceiro nem estava na pergunta, e aparece em 2 OS). **Nada a
reescrever no ERP** — a opção arriscada saiu de pauta.

🚨 **E isso era a causa de um defeito que vinha desde 21/10:** a rotina
`sync_tipos_os` lia a rota curta, então o dicionário tinha 5 nomes e a mensagem
do agendamento **omitia o tipo em uma de cada três OS**. Corrigido na origem, e
medido:

| | antes | depois |
|---|---|---|
| nomes no dicionário | 5 | **28** |
| OS com nome de tipo | 385 de 574 | **574 de 574** |
| ids "desconhecidos" | 9 | **nenhum** |

⚠️ **Isso muda o que o cliente lê:** a mensagem do agendamento passa a trazer o
tipo nas OS que antes o omitiam. A regra *"nulo omite o segmento"* não mudou —
nulo é que ficou raro.

⚠️ **E o comentário que eu havia escrito no código estava errado:** dizia que os
nove ids eram *"tipos que o Harmonit removeu ou renomeou"*. Eu inferi
"removido" de uma ausência que era só da rota curta. **Ausência numa lista não
prova ausência no cadastro** — é o mesmo erro de método que ele apontou de
manhã.

## 6.5 🚨 O defeito que ELE achou na tela, minutos depois de ela subir

> *"1 sem OS (a escrita no Harmonit falhou) — abra em Solicitações."*

**Nada havia falhado.** A solicitação é a **544**, um Suporte enviado hoje
**13:06** — duas horas e meia **antes** de o Bloco A existir. `solicitacao_os`
tinha zero linha para ela: **ninguém tentou escrever**.

`M9` outra vez: **1.908 verificações verdes** e nenhuma viu a frase errada,
porque nenhuma delas olha a tela com o dado de hoje dentro.

E `M12` na forma mais exata: **o texto era verdadeiro quando foi escrito.** Em
22/10 a OS nascia por botão e "sem OS" só podia ser espera; em 29/10 a D4 tornou
a abertura automática e eu reescrevi a frase para *"a escrita falhou"*,
assumindo que todo chamado dali em diante teria tentativa. **Os de antes não
têm, e para eles a frase nova mente.**

A correção é a distinção que a `solicitacao_os` já carregava e o painel não
lia — e são **três** casos, não dois:

| na linha | significa | a tela diz |
|---|---|---|
| nenhuma linha | **nunca se tentou** (chamado anterior ao Bloco A, ou formulário que não abre OS) | *"N chamados sem OS, de antes de a abertura ser automática"* |
| linha com `erro` | tentou e **falhou** | *"N OS não abriram em M chamados (última tentativa …)"* |
| a sobra das duas contas | linha preparada e nunca tentada | *"N sem OS e sem motivo registrado"* |

🚨 **A terceira frase existe de propósito:** sem ela, uma linha preparada e
nunca tentada desapareceria **entre** as duas outras — o mesmo defeito, mais
fundo. Tem trava própria.

⚠️ **E um teste estava GUARDANDO o defeito:** ele exigia a palavra `"Harmonit"`
na frase, isto é, exigia que a tela acusasse o ERP por toda solicitação sem OS.
Trocado, com o motivo escrito no próprio teste.

## 6.6 Um erro meu em produção, de 13 segundos

🚨 **Derrubei o MoviZap das 15:46:10 às 15:46:23.** Acrescentei o parâmetro
`so_abertas = Query(...)` na rota do painel e **`Query` não estava importado no
`main.py`** — o uvicorn entrou em loop de reinício. Pego pela minha própria
verificação do serviço (`systemctl is-active` devolveu `activating`), consertado
em cerca de um minuto, serviço estável desde 15:46:23.

⚠️ **O `py_compile` que eu rodo antes de gravar NÃO pega isto**: nome não
importado é erro de execução, não de sintaxe. A régua que faltou foi conferir o
`import` antes de usar o nome — e é barata: um `grep` na linha do `from
fastapi import`.

## 6.7 As travas

| arquivo | quantas |
|---|---|
| `fpsl_weso/tests/teste_criar_os_ponte.py` | **35** (25 do Bloco A + 10 do B) |
| `movizap_painel/tests/teste_chamado_os.py` | **27** |
| `movizap_painel/tests/teste_paineis.py` | **29** |
| `frontend/src/painel_2210.teste.js` | **29** |

⚠️ **E um defeito da minha própria suíte, achado na primeira rodada:** o fixture
criava o formulário de teste **sem `validacoes` e sem `ajustes`**, então nenhum
campo tinha `validacao` nem `fonte` — e **12 das 23 travas pulavam**, com o
placar parecendo saudável (*"29 passaram"*). Teste que pula é teste que não
existe. O fixture agora lê as duas tabelas **do próprio
`scripts/carregar_formularios.py`**, porque copiá-las criaria a terceira
verdade.

## 6.8 🔴 O que falta dele

| # | o que | por que trava |
|---|---|---|
| 1 | **Validar no navegador**: `/paineis/operacao` com os 10 cards, o interruptor "só as abertas" e o "desde 24/10/2026" | `M9` — ele já achou um defeito hoje que 1.908 testes não viram |
| 2 | As **OS com situação `0`** — hoje **1** no quadro aberto e **2** no total. A proposta segue: `0` + *Nova* → primeira etapa · `0` + *Finalizado* → finalizado | sem isso elas ficam contadas em `fora_do_quadro`, sem coluna |
| 3 | ~~Os tipos 76 e 57~~ | ✅ **morreu em 29/10**: existem no catálogo de 28 (ver §6.4) |
| 4 | O que a aba **Network** mostra ao abrir uma OS no Harmonit | decide se o Bloco F é o único caminho |
| 5 | **Ordem das etapas**: livre ou com caminho proibido? | é o Bloco D, o próximo |
| 6 | Ligar o formato novo nos **outros 14 formulários** | uma linha por formulário |
| 7 | O **texto dos termos de aceite** | aberto desde 22/10 |
| 8 | Os **50 registros da WESO com chassi no campo `placa`** | hoje a regra recusaria o chamado desses clientes |
| 9 | Apagar a solicitação **39** (CES) **e a 544** (Suporte, teste dele de hoje: nome *"Teste"*, telefone dele, CNPJ da Velasco) | sobras de teste. ⚠️ A 544 é a que faz a linha de aviso aparecer no painel |
| 10 | 🆕 **Um "cliente avulso" no ERP?** — para o chamado de quem não está no cadastro virar OS em vez de ficar marcado | ver §6.2 |

## 6.10 Os efeitos do mockup, na tela de verdade

> 🔵 Pedido dele: *"depois não esqueça de subir tbm com os efeitos, pois o
> mockup ficou muito bom"* — o mockup é
> `claude.ai/artifact/GXx2aBj4Tei8t51KR4HZSC`.

🚨 **O QUE NÃO VEIO DO MOCKUP: OS HEXES.** O mockup escreve `#D8E0E9`,
`#4A5A6B`, `#021529`, `#F1F5F9` à mão — e **cada um desses é um token desta
casa** (`--borda`, `--texto-fraco`, `--acento`, `--superficie-2`). Trazer os
hexes criaria uma segunda paleta dentro do painel e quebraria a tela no dia em
que o tema mudar. Veio a **estrutura** e vieram os **efeitos**, sobre os
tokens.

| do mockup | na tela |
|---|---|
| borda de cima da coluna na cor da etapa | ✅ 6 cores do catavento, ciclando pelas 17 colunas |
| borda esquerda do card na mesma cor | ✅ |
| contador **cheio** com card, **vazado** sem | ✅ `--texto` de fundo × contorno apagado |
| a **OS na frente** do card, não o formulário | ✅ |
| "há 2 dias" / "hoje" no canto | ✅ |
| cliente em negrito, tipo em cinza, pílulas de 999px | ✅ |
| sombra e levantada na passagem | ✅ `--sombra-1` + `translateY(-1px)` |
| coluna vazia mais apagada | ✅ `--superficie-2` |

🚨 **A COR É CÓDIGO DE ETAPA E NUNCA O ÚNICO PORTADOR** — regra desta casa, e
tem trava própria: o **nome da etapa** fica escrito na coluna e o **número da
situação** no card. Quem não distingue as cores perde a decoração, nunca a
informação.

⚠️ **`prefers-reduced-motion` desliga o movimento e MANTÉM a sombra:** quem
pediu menos movimento no sistema continua vendo que o card responde ao
ponteiro.

### Três coisas que o mockup não tinha e a tela de verdade precisava

1. **Cliente fora do nosso cadastro é DITO**, em itálico, com o `harmonit_id` —
   o mockup sempre tem nome. Hoje os 9 clientes das OS estão todos no cadastro,
   então esta linha não aparece; basta uma OS de cliente novo.
2. **"Finalizada" é aviso, não decoração.** Ela só aparece com o interruptor
   desligado, e sem a marca ficaria indistinguível de uma OS viva na mesma
   coluna — são **14 cards** com ele desligado contra **10** ligado.
3. **"Lido do Harmonit às HH:MM"** no pé do card. A varredura roda a cada
   5 min, e a tela não pode deixar supor que o dado é de agora.

### 🔴 O que do mockup NÃO entrou, e por quê

| peça do mockup | por que não |
|---|---|
| **os dois tempos** ("nesta etapa 1d 4h", "total 1d 4h"), e o laranja do limite | é o **Bloco C**, e o tempo por etapa **não existe no Harmonit** — a linha do tempo registra só o `status`. O card mostra o tempo desde a abertura, e **não** o chama de "nesta etapa": seria a tela afirmando o que ninguém mediu |
| **o card aberto** (modal com os 4 resumos, prioridade, observação, "falar com") | é o **Bloco E** |
| **"Avançar etapa"** no rodapé do modal | é o **Bloco D** — `pode_mover` segue falso, e não há gesto de arrastar |
| o campo de data **editável** no cabeçalho | a data matriz é do **owner** (a rota recusa com 403), então na tela ela é texto. 🚨 Botão que o servidor recusa é pior que botão nenhum |

## 6.9 Onde está cada peça nova

| peça | arquivo |
|---|---|
| migração | `migracoes/082_a_os_do_chamado.sql` |
| as regras do chamado (ids, mapa, descrição, cliente) | `movizap/chamado_os.py` |
| o quadro, a data matriz e a junção | `movizap/paineis.py` |
| o cliente da ponte | `movizap/fpsl_ponte.py` — `criar_os`, `os_por_situacao` |
| as rotas do painel | `movizap/main.py` — `ver_painel`, `definir_desde_do_painel` |
| a escrita e a leitura no ERP | `fpsl_weso/fpsl_weso/routers/os_ponte.py` — `criar_os`, `os_por_situacao` |
| o conserto do catálogo de tipos | `fpsl_weso/fpsl_weso/services/sync_tipos_os.py` |
| a tela | `frontend/src/telas/PainelOperacao.vue` |
| a prova no ERP (cria e apaga) | `fpsl_weso/provar_criacao_os.py` |

---

# 7. A AUDITORIA DO ENTREGUE (29/10, pedido dele)

> 🔵 Pergunta dele, no mesmo dia da entrega: *"ja subiu tudo do plano? auditou e
> validou o entregue? as rotas? — depois disso documente tudo"*.

## 7.1 🔴 "Subiu tudo do plano?" — NÃO

**Dos 6 blocos, 2 entraram.** A resposta honesta primeiro:

| Bloco | Estado | O que falta |
|---|---|---|
| **A — criar a OS do chamado** | ✅ **no ar e provado** | só a decisão do "cliente avulso" |
| **B — o painel monta as OS** | ✅ **no ar e provado** | a tradução da situação `0` (decisão dele) |
| **C — tempo por etapa** | ❌ **não começou** | a tabela de passagem de etapa é nossa, do zero |
| **D — mover o card** | ❌ **não começou** | `pode_mover` segue falso; espera a regra de ordem dele |
| **E — o card aberto** | ❌ **não começou** | os 4 resumos, prioridade, observação, "falar com" |
| **F — o espelho da OS** | ❌ **não começou** | espera a resposta dele sobre a aba Network |

⚠️ **E o que do mockup não entrou está na §6.10**, item por item — os dois
tempos, o card aberto, o "Avançar etapa" e a data editável.

## 7.2 A auditoria: 7 achados, 5 eram defeitos meus

🚨 **Nenhum destes apareceu nas 1.922 verificações verdes.** A varredura foi
feita arquivo por arquivo, contra o dado de hoje.

### 🚨 A1 — as 4 rotas novas e o teste HTTP: 3 de 4 tinham ZERO

| rota | tinha teste HTTP? |
|---|---|
| `PUT /api/paineis/operacao/desde` | ❌ **nenhum** |
| `GET /api/paineis/{painel}?so_abertas` | parcial (uma chamada em outra suíte) |
| `POST /api/os/criar` | ❌ **nenhum** |
| `GET /api/os/por-situacao` | ❌ **nenhum** |

⚠️ **É O MESMO ACHADO DA AUDITORIA DE 22/10**, sete dias depois: *"as 10 rotas
novas sem teste HTTP"* — e nesta casa **58 arquivos** da suíte do MoviZap usam
`TestClient`. Testar a função não é testar a rota: **a permissão, o código de
estado, a validação do parâmetro e a serialização só existem no caminho HTTP.**

**Fechado com dois arquivos novos:**
- `movizap_painel/tests/teste_rotas_pipeline.py` — **18** travas;
- `fpsl_weso/tests/teste_ponte_rotas_http.py` — **25** travas.

🚨 **E duas coisas só o teste HTTP pegou:**
1. **O formulário nasce DESLIGADO** (é o desenho — o interruptor é dele), e a
   rota pública usa `definicao(slug)` com `so_ativo=True`. O envio respondia
   **404 "Formulário não encontrado"**, e nenhum teste de função veria isso.
2. **`storage.DB_PATH` tem de ser `Path`, não texto** — `_connect()` faz
   `DB_PATH.parent.mkdir(...)`.

### 🚨 A2 — `falhas_em_aberto()` não filtrava por painel

A função ao lado dela (`sem_tentativa(painel)`) filtrava. Então a linha de
aviso da **Operação** somava falha de chamado do **Financeiro** e do
**Contratual**. ⚠️ **Latente:** hoje não há falha nenhuma na base, então nada
se via — o primeiro chamado recusado de outro setor mostraria. Corrigido com
trava própria.

### 🚨 A3 — o cache `_MAPA_PAINEL` mentia, e o preço não era o que eu escrevi

Eu documentei o cache dizendo que ficar velho era *"aceitável porque mover
formulário de painel é cadastro, não operação"*. **Medi, e o preço é outro:**
com o mapa velho, `_e_do_painel` devolve `False` para um formulário criado
depois do primeiro acesso — e o `quadro` então **DESCARTA o card** daquela OS,
não o rotula errado.

**Card que desaparece da tela é `M12`**, e nenhuma suíte reclamaria. ⚠️ E na
suíte isso tornava o resultado **dependente da ordem** dos testes.

**O cache saiu.** São 15 linhas, uma consulta por abertura de painel. Eu
otimizei o que não precisava e paguei com um caminho de silêncio.

### 🚨 A4 — o "há 2 dias" do mockup NÃO aparecia em nenhum card

O card da OS carregava a data como o Harmonit a dá — `dd/mm/aaaa HH:MM:SS` — e
**o JavaScript não sabe ler esse formato** (`new Date("27/10/2026 08:31:00")` =
`Invalid Date`). O `ha()` guardava com `isNaN` e devolvia vazio: **o efeito que
ele aprovou no mockup não aparecia em nenhum dos 10 cards reais.**

⚠️ **Eu conhecia a armadilha**: o corte por data do outro lado usa o
`_PREVISAO_ISO` exatamente por isso. Conheci de um lado e mandei o texto cru
para o navegador do outro.

### ⚠️ A5 — o `quadro` devolvia a data em dois formatos

ISO para o card de solicitação (`timestamptz` do Postgres) e brasileiro para o
card de OS (texto do Harmonit) — **dois formatos no mesmo campo**, e o
navegador calado no segundo. O contrato com a tela passa a ser **um**: ISO,
sempre, com `_iso_da_previsao` na junção.

### 🔴 A6 — a rota da data matriz não tem quem a chame

`PUT /api/paineis/operacao/desde` existe, está testada e **nenhuma tela a
chama** — a data aparece como texto, porque mudá-la é do owner.

⚠️ **E isto é a repetição de um achado meu de ONTEM**, na auditoria da
`CAR_1.1`: *"`POST /prefatura/fechar` não tem botão — `car_leitura` continua sem
escritor pelo uso"*. Escrevi o achado em 28/10 e refiz o padrão em 29/10.
🔴 **Decisão dele:** dar à tela um campo de data visível só para o owner, ou
deixar a rota como caminho de ajuste pontual.

### ⚠️ A7 — a documentação de rota do FPSL não existia

A ponte com o MoviZap **não tem seção de rotas em `docs/fpsl/`** — nem as 8 de
antes, nem as 2 de hoje. E o `docs/fpsl/18_Testes.md`, que a auditoria de 28/10
acabou de corrigir, não conhecia os arquivos de teste novos. ✅ Fechado nesta
volta.

⚠️ **Observação sobre o teste de ontem (não é meu, e passa):**
`tests/teste_car_router.py` **não é coletável por pytest** — ele chama
`sys.exit` e derruba a coleta com `INTERNALERROR`. Roda como script
(`venv/bin/python tests/teste_car_router.py` → **100 OK**). Quem contar "73
arquivos de teste" com pytest não conta esse.

## 7.3 A validação do entregue — o que foi medido, não afirmado

| o que | como foi provado |
|---|---|
| a OS nasce no ERP | OS **17056** criada, 8 campos relidos idênticos, **removida** |
| o envio abre a OS | teste HTTP: `201` + linha em `solicitacao_os` com o número |
| ERP fora do ar **não** derruba o envio | teste HTTP: a ponte estoura, o envio devolve **201** e o chamado está no banco |
| a data matriz é do owner | não-owner leva **403** e **não grava** |
| o quadro monta as OS | **10 cards** (14 com o interruptor desligado), 9 clientes casados |
| a situação `0` é contada, não escondida | `fora_do_quadro.situacoes = [0]` |
| a chave da ponte protege a escrita | chave errada → **401** nas duas rotas |
| o teto é dito | `no_teto: true` com `teto=2` |
| a aba Operações do FPSL | `sha256` do `operacoes_rotina.py` conferido |

## 7.4 O placar depois da auditoria

| suíte | antes | depois |
|---|---|---|
| MoviZap Python | 1.922 | **1.940** |
| MoviZap JS | 579 | 579 |
| ponte do FPSL (por nome) | 81 | **106** |

⚠️ **E zero pulados nos arquivos novos**, de propósito: os dois testes mais
importantes do Bloco A (o envio ponta a ponta) **começaram pulando** porque eu
enchi os campos com `"x"` e a validação recusou. **Teste que pula é teste que
não existe** — e foi o segundo pulo silencioso que esta frente me custou no
mesmo dia.

---

# 8. BLOCO D — MOVER O CARD: A PROPOSTA

> 🔵 Pedido dele, 29/10: *"proponha melhor caminho para bloco D"*, com dois
> limites ditos por ele no mesmo momento:
> *"ainda não desenhamos o pipeline do financeiro, não se prenda a regras
> imaginárias"* · *"foco agora é o painel OP"*.
>
> 🚨 **NADA AQUI FOI IMPLEMENTADO.** *"Primeiro proposta, depois ação."*

---

## 8.1 O que já está provado, e o que não existe

| peça | estado |
|---|---|
| trocar `situacaoId` de uma OS existente | ✅ **provado** em 29/10 na OS **16991** (`medir_situacao_os.py`): a releitura dos 40 campos/listas acusa **só** o `situacaoId`. ⚠️ A situação dela foi **restaurada** (está em 15694, a original) |
| o corpo da escrita | ✅ `os_ponte._corpo_de_escrita`, o mesmo caminho do endereço (21/10) |
| rota de "alterar situação" no ERP | 🚨 **não existe.** A única escrita é `SalvarOrdemServico`, a OS **inteira** |
| o Harmonit recusa transição? | ❌ **não recusa nenhuma** — medido: de "Serviço Realizado" para "Agendamento" e ele aceitou |
| a linha do tempo da OS registra a situação? | 🚨 **NÃO.** Só o `status`. Conferido em 3 OS |
| gesto de arrastar na tela | ❌ não existe, e **há trava que garante a ausência** |
| `pode_mover` | `false`, e é a verdade disso |

🚨 **A CONSEQUÊNCIA MAIS IMPORTANTE DESSA TABELA:** como o ERP **não registra a
situação na linha do tempo**, uma vez movido o card **não há como saber quem
moveu, de onde, nem quando** — nem aqui, nem lá. Mover sem registrar é uma
escrita anônima e irreversível no ERP.

---

## 8.2 🟡 A proposta, em 5 peças

### Peça 1 — o gesto: **menu no card, não arrastar**

🟡 **Sugestão minha, e é a única peça onde eu discordo do mockup.** O mockup
desenha um kanban, e kanban sugere arrastar. Proponho **não** começar por aí:

| | arrastar | menu "Mover para…" no card |
|---|---|---|
| teclado | ❌ não alcança | ✅ `<select>` ou botão + lista |
| toque | difícil com 17 colunas e rolagem horizontal | ✅ |
| erro acidental | **alto** — o dedo escorrega e escreve no ERP | baixo, exige escolher |
| implementação | biblioteca ou 200 linhas de evento | ~20 linhas |

⚠️ **E há um detalhe desta casa:** existe uma trava que **procura a palavra do
atributo de arrastar** no HTML renderizado para garantir que o gesto não existe.
Ligar o arrastar exige trocar essa trava — o que é certo quando for decisão
dele, e é mais uma razão para não fazer as duas coisas na mesma volta.

🔵 **O mockup já tem o lugar certo para isso:** o botão **"Avançar etapa"** no
rodapé do card aberto. ⚠️ Mas o card aberto é o **Bloco E**, que não existe —
então nesta volta o controle fica no **card fechado**.

🟡 **Proponho:** um controle no card fechado, rótulo **"Mover para…"**, que abre
as 17 situações na ordem dele. Arrastar entra depois, como **adição** ao menu e
nunca como substituto.

### Peça 2 — a ordem: **livre, e registrada**

🔵 **Ele já disse:** *"depois vou montar as regras entre eles"*.

🟡 **Proponho LIVRE nesta volta**, por três razões medidas:
1. **o ERP não recusa nada** — uma regra nossa seria a única barreira, e barreira
   nossa que ninguém pediu já derrubou recurso meu antes;
2. **as 17 situações nasceram ontem** no catálogo; o fluxo real ainda não foi
   percorrido uma vez por ninguém, e regra escrita antes do primeiro uso é regra
   imaginária;
3. **movimento livre + registro é reversível**; regra errada **bloqueia trabalho
   real** e aparece como "o sistema não deixa".

⚠️ O que a tela faz em vez de barrar: **mostra de onde para onde** antes de
gravar, e deixa a pessoa cancelar.

### Peça 3 — a escrita: reler e comparar, como as outras duas

Reusa o caminho provado, e **não** se escreve um segundo montador de corpo:

1. **relê a OS agora**, imediatamente antes de gravar;
2. 🚨 **compara com o retrato que a tela carregou** — mudou a situação no meio,
   **recusa** e diz o que mudou. 🔵 Ele pediu a trava mesmo achando o risco
   pequeno (*"cada 1 atua em uma área especifica do fluxo"* · *"mas pode ter
   sim"*);
3. monta o corpo com `_corpo_de_escrita`, trocando **só** o `situacaoId`;
4. grava;
5. **relê e compara os 40 campos/listas**. Qualquer diferença fora do
   `situacaoId` → `ok: false`, a tela diz **quais** campos, e o card **volta
   para a coluna de origem**.

⚠️ **Sem ensaio a seco na tela**, diferente da rota de criar: ali o seco serviu
para provar o corpo antes da primeira OS existir. Aqui o corpo é o mesmo já
provado, e um botão "conferir" que não grava seria mais um passo sem resposta
nova.

### Peça 4 — 🚨 o carimbo, que é o que torna o Bloco D honesto

**Sem isto eu proponho não ligar o Bloco D.** Como o ERP não registra a
situação, o carimbo **nosso** é o único registro de que alguém moveu:

| coluna | o que |
|---|---|
| `numero_os` | a OS |
| `de_situacao` / `para_situacao` | de onde, para onde |
| `atendente_id` | **quem** |
| `em` | quando |
| `erro` | o motivo, quando a escrita foi recusada |

🟡 **É uma tabela pequena e NÃO é o Bloco C.** O Bloco C quer *"quanto tempo em
cada etapa"*, com os dois tempos no card e o tratamento das OS que já existem.
Esta tabela é só **o registro da passagem** — e é ela que faz o Bloco C sair
barato depois, porque o dado passa a ser coletado desde já.

⚠️ **A tentativa RECUSADA também é carimbada.** Escrita que o ERP negou e não
deixou rastro é a mesma família do `criada: null` da criação de OS: ninguém
descobre depois.

### Peça 5 — ⚠️ a armadilha dos 5 minutos

O card vem do cache `os_historico`, varrido a cada 5 min. **Movido o card, a
próxima abertura do painel o traz de volta para a coluna antiga** por até 5
minutos — e a pessoa conclui que não gravou, e move de novo.

🟡 **Proponho:** depois da releitura que confirma, **a ponte atualiza a linha do
cache** daquela OS (`salvar_os_historico`, que a varredura já usa). O dado
passa a ser o mesmo que o ERP acabou de confirmar, e o `visto_em` do card diz a
hora nova.

---

## 8.3 🚨 O fato que eu NÃO vou transformar em regra

**Mover um card para `15694` "Atendimento finalizado" é lido pelo FPSL**, e isso
é **código medido hoje**, não desenho:

- `services/fechamento.py` monta o **pagamento dos técnicos** (`FIN_2.1`) com as
  OS do período **em situação 15694**, agrupadas por técnico;
- `services/conferencia_fechamento.py` roda **a cada 1 h**, atrás do flag
  `conferencia_fechamento_ativa` — que está **`true`** e rodou hoje às **19:43**
  (*"8 conferidas, 0 datas preenchidas"*) —, e a porta dela é a OS **em 15694
  com oficina, nos últimos 30 dias**.

🔵 **E ele disse, nesta mesma conversa:** *"ainda não desenhamos o pipeline do
financeiro, não se prenda a regras imaginárias"*.

🟡 **Então o que eu proponho é o mínimo honesto e nada além:** a tela **diz**, no
momento da escolha, que aquela situação é lida pelo fechamento do FPSL — uma
linha de texto, sem porta, sem confirmação extra, sem aprovação. **Nenhuma
regra, nenhum impedimento.** Quem decide o que o financeiro faz com isso é ele,
quando o pipeline do financeiro for desenhado.

🚨 **O que eu NÃO proponho, e registro para não voltar como "boa ideia":** porta
de aprovação, confirmação dupla, trava por perfil, ou qualquer passo a mais por
causa do financeiro. Seria regra imaginária em cima de um pipeline que não
existe.

---

## 8.4 🔴 AS 6 PERGUNTAS, COM AS ALTERNATIVAS E O IMPACTO DE CADA UMA

> 🔵 Formato pedido por ele: *"proponha em perguntas com respostas então e com
> o impacto nas alternativas"*.
>
> 🚨 **Os números abaixo foram medidos em 29/10**, não estimados. O que não foi
> medido está dito como não medido.

**O retrato de hoje, que é o chão de todas as respostas:**

| medida | número |
|---|---|
| cards no quadro | **10** abertos · **14** com as finalizadas |
| colunas que têm card | **5 de 17** |
| maior coluna | **3 cards** |
| das 17 situações, quantas **já foram usadas** por alguma OS | **7** (38 · 15746 · 1316 · 15694 · 15696 · 890 · 677) — **10 nunca receberam uma OS** |
| atendentes ativos | **9** · owners: **1** (ele) |
| OS hoje em `15694` | **19**, das quais **16 com oficina** e **18 com técnico** |

---

### D-a — Como se move o card?

| | **1. Menu "Mover para…"** 🟡 *recomendo* | **2. Arrastar** | **3. Os dois** |
|---|---|---|---|
| **teclado** | ✅ alcança | ❌ **não alcança** | ✅ |
| **toque** | ✅ | ⚠️ 17 colunas com rolagem horizontal e colunas de **3 cards**: o alvo é pequeno e a rolagem disputa com o arrasto | ✅ |
| **erro acidental** | baixo — exige abrir e escolher | 🚨 **alto**: o dedo escorrega e a escrita vai **direto ao ERP**, sem desfazer | baixo pelo menu, alto pelo arrasto |
| **custo** | ~20 linhas, sem biblioteca | biblioteca ou ~200 linhas de evento | a soma dos dois |
| **a trava que já existe** | não mexe nela | 🚨 **tem de ser trocada**: há teste que **procura a palavra do atributo de arrastar** no HTML para garantir que o gesto não existe | tem de ser trocada |
| **quando compensa** | sempre que há poucos cards por coluna — que é hoje | quando houver **dezenas** de cards e mover em série for o trabalho | depois, nunca junto |

🟡 **Recomendo a 1.** O argumento decisivo não é custo, é que **o arrasto é a
única forma de escrever no ERP sem querer**, e esta tela escreve no ERP. Com
colunas de 3 cards, arrastar não economiza nada hoje.
⚠️ **A 2 não é "melhor depois", é outra coisa:** quando entrar, entra **somada**
ao menu, nunca no lugar dele — senão o painel perde o teclado.

---

### D-b — A ordem das etapas é livre?

| | **1. Livre** 🟡 *recomendo* | **2. Mapa de caminhos permitidos** | **3. Livre, com aviso quando pular etapas** |
|---|---|---|---|
| **o ERP concorda?** | ✅ é o que ele faz — **não recusa transição nenhuma** (medido) | ⚠️ a regra seria **só nossa**: o ERP continua aceitando tudo por outros caminhos (FPSL, à mão) | ✅ |
| **em quantas situações o mapa seria chute** | — | 🚨 **10 das 17 nunca receberam uma OS**: o mapa seria desenhado para etapas que ninguém percorreu | — |
| **quantos caminhos haveria para decidir** | 0 | **272** pares (17×16), um a um | 0 |
| **erro de quem move** | corrige movendo de novo | ⚠️ aparece como *"o sistema não deixa"*, e **bloqueia trabalho real** | corrige movendo de novo |
| **custo de mudar de ideia** | nenhum | alto: mapa errado vira pedido de exceção | nenhum |
| **o que se perde** | nada hoje; se houver caminho proibido de verdade, ele passa | — | ⚠️ **um aviso que ninguém pediu** é ruído, e ruído treina a ignorar aviso |

🟡 **Recomendo a 1**, e ela é coerente com o que ele já disse (*"depois vou
montar as regras entre eles"*). 🚨 **O ponto é o momento:** regra escrita antes
de o fluxo ser percorrido uma vez é regra imaginária — e com **10 colunas
virgens** ela seria imaginária em 10 dos casos.
⚠️ **E a 1 não é "sem registro":** o carimbo da peça 4 grava **de onde para
onde**, então os caminhos reais aparecem no dado — e **é dali** que o mapa dele
sai, quando ele quiser, medido em vez de suposto.

---

### D-c — Quem pode mover?

| | **1. Quem tem a aba** 🟡 *recomendo* | **2. Permissão nova (`mover_os`)** | **3. Só o owner** |
|---|---|---|---|
| **quem alcança hoje** | **1 pessoa** (ele) — a `PNL_1.1` é de permissão `owner` | **1 pessoa**, até ele conceder | **1 pessoa** |
| **o que muda quando ele abrir a aba** | quem recebe a aba **já move** | ⚠️ ele concede **duas** coisas e pode errar a segunda | quem recebe a aba **vê e não move** |
| **custo** | zero | permissão nova: migração, tela de perfil, lista de concedíveis | zero |
| **o risco** | ⚠️ quem ganhar a aba ganha escrita no ERP **sem passo a mais** | nenhum novo | 🚨 **painel que a operação lê e não usa** — e ele disse que o painel existe *para* atualizar a situação |
| **reversível?** | ✅ virar permissão depois é barato | — | ✅ |

🟡 **Recomendo a 1**, porque hoje as três dão exatamente o **mesmo alcance: ele**
— então o único efeito real é o custo. ⚠️ **A reavaliação tem data:** no dia em
que ele conceder a `PNL_1.1` a alguém, esta pergunta volta, e aí a 2 passa a ter
conteúdo. 🚨 A 3 contradiz o motivo que ele deu para o painel existir.

---

### D-d — A tela diz que a `15694` é lida pelo fechamento do FPSL?

🚨 **O fato, medido hoje:** `fechamento.py` monta o **pagamento dos técnicos**
(`FIN_2.1`) com as OS do período **em 15694**, e a rotina de conferência roda a
cada 1 h, está **ligada** e rodou às **19:43**. Das 19 OS em 15694, **16 têm
oficina** e **18 têm técnico** — são elas que as duas portas pegam.

🔵 **E o limite dele:** *"ainda não desenhamos o pipeline do financeiro, não se
prenda a regras imaginárias"*.

| | **1. Uma linha de texto** 🟡 *recomendo* | **2. Nada** | **3. Confirmação própria ("tem certeza?")** |
|---|---|---|---|
| **o que a pessoa sabe** | que aquela situação alimenta o fechamento | nada — **descobre pelo efeito**, no pagamento | sabe, e é interrompida |
| **cria regra nova?** | ❌ não: é texto, não porta | ❌ | 🚨 **sim** — um passo que ninguém pediu, em cima de um pipeline **não desenhado** |
| **custo** | 1 linha | 0 | modal + decisão de quando aparece |
| **o risco** | ⚠️ o texto pode envelhecer se o financeiro mudar (`M12`) | 🚨 mover um card vira um **evento de pagamento** invisível | treina a clicar "sim" |
| **reversível** | ✅ | ✅ | ⚠️ tirar confirmação depois parece perda de controle |

🟡 **Recomendo a 1 e nada além.** 🚨 **Registro o que eu NÃO proponho**, para não
voltar como boa ideia: porta de aprovação, confirmação dupla, trava por perfil,
ou qualquer passo a mais por causa do financeiro.

---

### D-e — Dá para mover um card que está em situação `0`?

⚠️ **Esta pergunta não existia antes do Bloco D.** Com o painel só lendo, a OS
em `0` era contada em `fora_do_quadro` e pronto. Movendo, ela é **o caso que
mais precisa ser movido** — e não tem coluna de onde sair.

**Hoje: 129 OS com `situacao_id = 0`** na base; no quadro aberto, **1**.

| | **1. `0` + *Nova* → primeira etapa · `0` + *Finalizado* → finalizado** 🟡 *recomendo* | **2. Uma coluna "sem situação"** | **3. Deixar fora, sem mover** |
|---|---|---|---|
| **o que ele já tinha proposto** | é exatamente a proposta aberta na pendência nº 2 dele | ⚠️ **existia e ELE a tirou** em 29/10: *"qualquer aba fora dessas não deve estar no painel"* | — |
| **quantas OS entram no quadro** | as 129 ganham coluna | as 129, numa coluna a mais | **nenhuma** |
| **escreve no ERP?** | ❌ não: é **leitura** — `0` é mostrado como se fosse a etapa, e só muda quando alguém mover | ❌ | ❌ |
| **o risco** | ⚠️ a tela mostra uma etapa que o ERP **não** tem gravada | 🚨 contradiz uma decisão dele de ontem | 🚨 a OS que mais precisa de atenção é a que **não aparece** |
| **reversível** | ✅ é regra de leitura, uma linha | ✅ | ✅ |

🟡 **Recomendo a 1**, **com a ressalva escrita no card**: que aquela OS está em
`0` no ERP e a coluna é interpretação nossa. Assim ela entra no fluxo sem a tela
afirmar o que o ERP não diz.

---

### D-f — Existe "mover de volta"?

⚠️ **O ERP não tem desfazer**, e a escrita é imediata. Mas o **carimbo** (peça 4)
sabe de onde o card veio — então "voltar" é possível **como nova escrita**.

| | **1. Sem botão de voltar** | **2. "Voltar para \<etapa\>" enquanto for a última passagem** 🟡 *recomendo* | **3. Desfazer com janela de tempo** |
|---|---|---|---|
| **como se corrige um erro** | movendo pelo menu, escolhendo a etapa na lista | **um clique**, e o card diz para onde volta | um clique, até expirar |
| **o que grava no ERP** | 1 escrita | 1 escrita | 1 escrita |
| **honestidade** | ✅ | ✅ é uma **nova passagem**, carimbada como as outras — não apaga a primeira | 🚨 **"desfazer" mente**: dá a entender que a primeira escrita não aconteceu, e ela aconteceu no ERP |
| **custo** | zero | pequeno: o carimbo já tem o dado | relógio, expiração, estado |
| **o que depende da D-b** | — | com ordem **livre** funciona sempre; com **mapa**, o caminho de volta pode ser proibido pelo próprio mapa | idem |

🟡 **Recomendo a 2**, e com a palavra **"Voltar"** — nunca "desfazer". 🚨 É a
diferença entre *"houve duas passagens e a segunda corrigiu"* e *"a primeira
nunca existiu"*; a segunda frase seria falsa no ERP e no carimbo.

---

### O resumo das 6, para ele marcar

| # | pergunta | 🟡 recomendação | o que muda se ele escolher outra |
|---|---|---|---|
| **D-a** | o gesto | **menu "Mover para…"** | arrastar: +1 biblioteca, troca a trava existente, e o painel **perde o teclado** |
| **D-b** | a ordem | **livre e registrada** | mapa: **272** pares para decidir, **10 colunas** sem nenhum uso real |
| **D-c** | quem move | **quem tem a aba** | permissão nova: migração + tela, e **o alcance de hoje é o mesmo (ele)** |
| **D-d** | aviso da 15694 | **uma linha, e nada além** | confirmação: cria regra sobre um pipeline **não desenhado** |
| **D-e** | a situação `0` | **traduzir na leitura, com ressalva no card** | deixar fora: **129 OS** sem coluna, e no quadro aberto a que mais precisa de atenção |
| **D-f** | voltar | **"Voltar para \<etapa\>"**, nova passagem | "desfazer": a tela diz que a escrita no ERP não aconteceu, e ela aconteceu |

---

## 8.5 A ordem de execução que eu proponho, se ele aprovar

1. a tabela do carimbo (migração) — **sem ela o resto não entra**;
2. a rota na ponte: `POST /api/os/situacao`, com releitura, comparação dos 40 e
   atualização do cache;
3. o `chamado_os`/`paineis` do lado do MoviZap, com `pode_mover` passando a ser
   **verdade** e não mais uma constante;
4. o controle no card e a frase da §8.3;
5. as travas: **a recusa por concorrência**, **a diferença fora do `situacaoId`**
   que devolve o card, **o carimbo da tentativa recusada**, e as **rotas por
   HTTP** — este último porque foi exatamente o buraco da auditoria de hoje.

**Régua de pronto, igual à dos outros blocos:** as duas suítes passam · o estado
é **relido** e conferido, nunca o retorno da escrita · **ele validou no
navegador**.

---

# 9. BLOCO D — NO AR (29/10, à noite)

> 🔵 **As quatro decisões dele, que fecharam a §8.4 em uma frase cada:**
> *"O card pode ser por arrastar"* · *"deve ter o log de quem faz o que
> SEMPRE"* · *"que tal de caminho proibido é esse??"* · *"pode mover que tiver
> acesso a tela, por enquanto somente owner"*.
>
> ⚠️ **Três das minhas seis perguntas eram minhas, não dele**, e ele cortou as
> duas que mais custariam: o caminho proibido **não existe** (D-b) e o gesto é
> o arrastar (D-a). A §8.4 fica como está, com as recomendações que ele não
> seguiu à vista — o registro vale mais que a minha razão.

## 9.1 O que entrou

| peça | onde |
|---|---|
| migração **083** `os_passagem` | `migracoes/083_passagem_de_etapa.sql` |
| a escrita no ERP | `fpsl_weso/routers/os_ponte.py` — `POST /api/os/situacao` |
| o log e o "voltar" | `movizap/passagem.py` |
| as rotas | `POST /api/paineis/operacao/mover` · `GET /api/paineis/operacao/passagens` |
| o arrastar e o `select` | `frontend/src/telas/PainelOperacao.vue` |
| `pode_mover` | passou de constante `False` para **`True`** |

✅ **PROVADO PONTA A PONTA na OS 16991** (a sandbox da Velasco), pelo caminho
real MoviZap → ponte → Harmonit:

```
1. a trava de concorrência, com a situação errada de propósito → RECUSOU
2. 15694 → 890 ........................ ok, gravou, fora_da_situacao: nenhum
3. o cache já sabia, sem esperar os 5 min da varredura → situação 890
4. 890 → 15694 (a volta) .............. ok
5. o log: 4 passagens, as 2 recusadas incluídas, com quem e quando
6. o log do teste, apagado. A OS está em 15694, a original.
```

## 9.2 🚨 Dois defeitos meus que só a prova de ponta a ponta pegou

### 9.2.1 As duas leituras da rota estavam SEM GUARDA

A prova falhou **duas vezes** com `o FPSL respondeu 502` — e o 502 vinha de uma
leitura do Harmonit sem `try`. A chamada direta da mesma função, no mesmo
minuto, moveu a OS e devolveu `ok: True`.

🚨 **A releitura DEPOIS da escrita é o caso perigoso, e é o irmão exato do
`criada: null` da criação de OS:** a escrita já foi enviada e aceita; se a
releitura falhar, **`gravou: False` é tão mentira quanto `gravou: True`**.
⚠️ Nas duas vezes de hoje a OS **não** moveu (conferido no ERP) — o
`gravou: False` foi honesto **por sorte, não por desenho**.

Agora: a leitura de **antes** devolve *"nada foi escrito, pode tentar de novo"*;
a releitura de **depois** devolve **`gravou: None`** e *"NÃO SE SABE se a OS
mudou. Confira a mão e NÃO tente de novo às cegas"*.

### 9.2.2 O card dizia "lido do Harmonit" com a data errada

Movi a OS, o cache atualizou na hora, e o card seguiu dizendo *"lido do Harmonit
01/10"*. Medido no `storage.salvar_os_historico`: **`visto_em` é a primeira vez
que a OS foi vista** e é **preservado** em toda atualização (`visto = anterior[0]
if existe`); quem guarda a última leitura é **`atualizado_em`**.

⚠️ **Eu li o nome do campo e supus o significado.** O rótulo existia justamente
para a pessoa saber se o dado é fresco — e dizia que tinha 28 dias quando
acabara de ser confirmado. Rótulo que mente sobre frescor é pior que rótulo
nenhum.

## 9.3 As decisões dele, como ficaram no código

### 🔵 "O card pode ser por arrastar"

O card é `draggable`, a coluna aceita o solto, e o movimento na tela é
**otimista** — mas o quadro **recarrega sempre**, deu certo ou não: a verdade é
o que o ERP confirmou.

⚠️ **E o painel não perdeu o teclado.** Arrastar não é alcançável por teclado,
então **cada card tem também um `select` das 17 etapas**, com rótulo para
leitor de tela. 🚨 Não é a minha recomendação por baixo: é o que faz a ação
existir para quem não usa mouse, e custa 6 linhas. O gesto principal é o dele.

🚨 **A trava que garantia a AUSÊNCIA do arrastar foi invertida**, e isso é parte
de ligar o recurso: ela afirmava `not.toContain('draggable')` e era verdadeira
até hoje. **Foi a terceira trava minha do dia a guardar a verdade antiga** — as
outras duas exigiam a palavra "Harmonit" numa frase errada e `pode_mover` falso.

### 🔵 "deve ter o log de quem faz o que SEMPRE"

`os_passagem`: OS, de onde, para onde, **quem**, quando, `ok`, o erro e o
`fora_da_situacao`.

🚨 **A tentativa RECUSADA também é gravada** — foi o que apareceu na prova:
duas linhas com `ok=False` e o motivo, antes das duas que deram certo. Escrita
negada sem rastro é o que ninguém descobre depois.

⚠️ **O conflito de concorrência NÃO vira passagem:** nada foi tentado no ERP, e
registrar uma passagem que não aconteceu encheria a linha do tempo de ruído.

⚠️ **E o log é LEGÍVEL na mesma volta** (`GET .../passagens`, por OS ou por
dia): um log que ninguém consegue ler não cumpre o *"SEMPRE"*.

### 🔵 "que tal de caminho proibido é esse??"

**Não existe.** Nada valida transição — nem o módulo, nem a ponte, nem o
Harmonit. O único recusado é id **fora das 17**, e não por ser proibido: é que o
card ficaria **sem coluna** e desapareceria da tela.

⚠️ **E isso corrigiu a minha pergunta, não o código:** eu inventei a hipótese do
caminho proibido a partir de um *"depois vou montar as regras entre eles"*. Fica
registrado: era pergunta minha.

🟡 **O mapa dele, se um dia existir, sai do dado:** o carimbo grava **de onde
para onde**, então os caminhos reais aparecem medidos em vez de supostos.

### 🔵 "pode mover que tiver acesso a tela, por enquanto somente owner"

A rota usa `requer_tela("PNL_1.1")` e **nada além**. Hoje a `PNL_1.1` é de
permissão `owner`, então o alcance é ele — e no dia em que a aba for concedida,
quem a receber **já move**, sem segunda concessão.

🚨 **Não foi criada permissão nova**, e a medição é o argumento: as três opções
davam **o mesmo alcance de hoje (1 pessoa)**, então a única diferença era o
custo.

## 9.4 Onde continua não existindo nada

| | |
|---|---|
| **Bloco C** — os dois tempos no card | ❌ a `os_passagem` colhe o dado desde agora, mas o cálculo e a tela não existem |
| **Bloco E** — o card aberto | ❌ o `GET /passagens` por OS já serve a linha do tempo dele |
| **Bloco F** — o espelho da OS | ❌ |
| **"Voltar para \\<etapa\\>"** | ⚠️ `passagem.ultima_passagem()` existe e responde de onde o card veio; **o botão não existe** |

## 9.5 🔴 O que falta dele

1. **Validar no navegador:** arrastar um card e ver a OS mudar no Harmonit. 🚨 É
   escrita real no ERP — recomendo começar pela **OS 16991**, a sandbox.
2. **A situação `0`** (D-e, ainda aberta): a OS 17050 não tem coluna, então
   **não pode ser arrastada**. É a OS que mais precisa ser movida.
3. **A solicitação 544** — apagar, ou eu abro a OS dela agora que o Bloco A
   existe.
4. O **"Voltar"** como botão: a função já responde; falta ele querer.

---

# 10. AUDITORIA FUNCIONAL — painel + forms + os recursos (29/10, noite)

> 🔵 Pedido dele: *"audite o painel + forms + recursos desse plano depois,
> precisa funcionar"*.
>
> 🚨 **ESTA AUDITORIA EXERCITA, NÃO LÊ CÓDIGO.** Toda verificação chama o
> caminho real (rota HTTP, com sessão de owner) e compara com o dado de hoje.
> O script é `movizap_painel/auditar_funcional.py` e **repete quando se
> quiser** — é o que a frase *"precisa funcionar"* pede.

**Resultado: 38 OK · 0 falhas · 2 não exercitados.**

## 10.1 Os dois defeitos que ELE achou no navegador, e tinham a mesma causa

### 🚨 "não está permitindo mover ainda"

**O arrasto era impossível, e o HTML parecia certo.** O `<article
draggable="true">` era preenchido **inteiro por um `<button>`** — e o navegador
**não inicia o arrasto do pai a partir de um elemento interativo**: o
`mousedown` morre no botão e o `dragstart` nunca dispara.

⚠️ **E a minha trava afirmava `attributes('draggable') === 'true'`** — que era
**verdade** enquanto o gesto era impossível. **Trava de atributo não é trava de
gesto.** Agora há trava do `dragstart`, do `drop` na coluna e do soltar na
própria coluna (que não escreve nada).

### 🚨 "ao clicar no card não está abrindo o proposto no mockup, está direcionando para outra aba"

O clique empurrava `/solicitacoes?solicitacao=<card.id>`, e **desde a D8 a
maioria dos cards vem do ERP e não tem solicitação** — `card.id` é nulo. Ele
clicava e caía noutra tela, com uma consulta vazia.

🚨 **E uma trava minha guardava esse defeito:** ela exigia o `router.push`. Foi
a **quinta** trava do dia a guardar a verdade antiga.

**O conserto é um só para os dois:** o conteúdo do card deixou de ser `<button>`
(o arrasto passou a funcionar em todo o card) e o clique **abre o card**.
⚠️ O teclado continua alcançando: **o número da OS é o botão**, e o resto do
card arrasta.

### O card aberto, com o que já existe

| mostra | de onde vem |
|---|---|
| OS, cliente, etapa, tipo, status, aberta em | o quadro já trazia |
| placas e técnico | a ponte já trazia |
| **mover de dentro do modal** | a rota do Bloco D |
| **as passagens de etapa**, com quem e quando | `GET .../passagens` |
| "Ver o chamado em Solicitações" | **só aparece quando o card veio de formulário** |

🚨 **E o que NÃO existe está DITO no modal:** a descrição, a solução técnica, os
dados do chamado e o agendamento — os quatro resumos do mockup — exigem ler a
OS ao vivo no ERP, e são o **Bloco E**. Caixa vazia sem explicação pareceria
defeito.

## 10.2 O que a auditoria mediu, e passou

**O painel:** 17 colunas na ordem dele · a ponte respondeu · **11 cards** (15 com
as finalizadas) · data matriz 24/10 · interruptor ligado · `pode_mover` verdade
· **todo card com nome de cliente e de tipo** · **a data em ISO** (sem isso o
*"há X dias"* não aparece) · todo card diz quando foi lido do ERP · a sobra vem
com **o número** do chamado.

**Mover:** situação fora das 17 recusada (**400**) · data matriz torta recusada
(**400**) · o log legível pela rota.

**Os 15 formulários:** todos cadastrados, **todos ligados**, e **as 15 páginas
públicas abrem com campos**. Só o Suporte está no formato novo (4 etapas); os
outros 14 em clássico — é a pendência **nº 6** dele.

**A busca de cliente por CNPJ**, pelo caminho público real:

| documento | resultado |
|---|---|
| `18392222000162` (só dígitos) | DCBM DATA CENTER BRASIL — **9 placas ativas** |
| `18.392.222/0001-62` (mascarado) | o mesmo cliente |
| `WQ0P6GLD000108` (**alfanumérico**) | Velasco Leite Pastelaria — **a sandbox** |
| `11222333000181` | `achou: false` — e não é erro |

⚠️ **A DCBM aparece aqui como medição de LEITURA, e só.** A busca por CNPJ não
cria nada; o que não se pode é **abrir OS** em cliente que não seja a sandbox —
ver o item 2 da §10.4. A auditoria passou a usar o CNPJ da Velasco justamente
para o exemplo não ensinar o número errado.

**A regra da placa:** `ABC1D23` → `conferiu: true, ativa: false` — recusada,
como ele mandou.

## 10.3 🚨 O defeito que a auditoria achou em mim

**Um teste meu gravava em `os_passagem` de PRODUÇÃO e não limpava.** O log tinha
**5 passagens da OS fictícia 90999**, uma por rodada da suíte: os três testes
vizinhos da classe limpam, e eu esqueci nesse.

⚠️ **É a família do incidente de 19/10**, quando um teste meu apagou a config da
distribuição: a suíte escreve em tabela de produção **de propósito** nesta casa
— o que não pode é deixar sujeira.

🚨 **E o lixo não era inofensivo:** a OS 90999 não existe no ERP, então a rota
`/passagens?dias=` mostrava cinco passagens de uma OS inexistente — e era
exatamente essa rota que a auditoria estava lendo. Corrigido, as 5 linhas
apagadas, e conferido: **0 passagens depois da suíte**.

## 10.4 Dois fatos novos do dado de hoje

1. ✅ **A OS 17050 saiu da situação `0`**: alguém a moveu no Harmonit para
   **677**, então ela entrou numa coluna e o painel não tem mais OS fora do
   quadro. ⚠️ **A decisão D-e continua valendo** para as outras **128** OS com
   situação `0` na base — só deixou de ser urgente no quadro aberto.
2. ⚠️ **A Velasco (a sandbox, cliente 998063) tem ZERO placas ativas.** Um
   chamado de teste por ela **não consegue informar placa**, porque a regra
   recusa placa sem rastreador ativo.

   🚨 **E AQUI EU DEI UM CONSELHO PERIGOSO, que fica registrado e corrigido.**
   Eu escrevi: *"para exercitar o fluxo com placa, o CNPJ da DCBM
   (`18392222000162`, 9 placas) é o caminho"*. **Está errado**, e a regra é
   dele: *"não pode usar outro CNPJ além da VELASCO para teste, pois os tickets
   nascem e têm ligações. OS com outros clientes podem ser mal interpretadas
   pela OP"*.

   ⚠️ **Eu já havia feito o erro antes de escrevê-lo:** a OS **17056** nasceu
   no cliente **68546 (DCBM)** para provar a criação. Foi apagada no mesmo
   minuto, mas o número foi consumido e, entre a criação e o delete, **ela
   existiu na fila que a Operação lê** — e ninguém ali sabia que era teste.
   Medi a conveniência (9 placas × 0) e ignorei a consequência.

   **O remédio foi na causa, não no texto:** `provar_criacao_os.py` agora
   **recusa** qualquer cliente que não seja `998063`, com a razão dele por
   extenso, antes de qualquer chamada ao ERP. E o `68546` saiu dos quatro
   arquivos de teste e da auditoria — ⚠️ lá ele vivia em dublê e não escrevia
   nada, **mas é de um teste que se copia o número para um script que
   escreve**, e foi exatamente o que aconteceu.

   🔴 **E a consequência fica aberta, para ele:** o caminho da placa
   **não pode ser exercitado** hoje — a única sandbox não tem placa ativa. As
   opções são **ativar um rastreador para a Velasco na WESO** ou **aceitar que a
   placa só será provada pelo primeiro chamado real**. 🚨 **Não vou escolher por
   ele**, e nenhuma outra sandbox é alternativa.

## 10.5 Os 2 não exercitados, e por quê

| o que | por que não |
|---|---|
| mover de verdade pela rota HTTP | escreve no ERP. **Já provado** na OS 16991 pelo `provar_mover.py`, com a volta e o log |
| um envio real que abre OS | criaria OS no ERP. **Já provado** por teste HTTP (`teste_rotas_pipeline`) e pela OS **17056**, criada e apagada |

🚨 **E continua valendo o que nenhuma auditoria minha alcança (`M9`):** nada
aqui clica num card com o mouse. Os dois defeitos desta volta foram achados
**por ele, no navegador**, com a suíte verde.

---

# 11. O FLUXO INTEIRO, E O QUE FALTA PARA ELE FUNCIONAR

> 🔵 Pedido dele: *"proponha para colocar os recursos para funcionar — Tem o
> plano objetivo e fluxo — proponha"*.

## 11.1 O fluxo, de ponta a ponta

```
  CLIENTE                       MOVISAT                        HARMONIT
  ───────                       ───────                        ────────
  abre /f/suporte
  digita o CNPJ ──────────────► acha o cliente
                                e traz a frota ativa ◄──────── WESO
  escolhe a placa
  descreve a ocorrência
  ENVIA ──────────────────────► grava o chamado          ✅ A
                                abre 1 OS por placa ────► OS de análise,
                                                          situação 38
                                                          (R$ 0,01)
                                            ▼
  OPERAÇÃO abre /paineis/operacao
                                17 colunas = as 17 situações  ✅ B
                                o card é a OS, de qualquer origem
                                            ▼
  clica no card ──────────────► o card aberto:                ✅ (hoje)
                                OS, cliente, etapa, placas,
                                técnico, as passagens
                                            ▼
  arrasta para outra coluna ──► escreve a situação ─────────► SalvarOrdemServico
                                relê e compara os 40         ✅ D
                                carimba quem moveu
                                atualiza o cache
                                            ▼
                                ⬛ C  quanto tempo em cada etapa
                                ⬛ E  os 4 resumos do card aberto
                                ⬛ F  alterar a OS daqui
```

**Hoje o fluxo fecha** do formulário até mover o card. ⬛ são os três blocos que
faltam.

## 11.2 O que cada bloco que falta precisa — e o que ele decide

### ⬛ C — quanto tempo em cada etapa

| | |
|---|---|
| **o dado já é colhido** | ✅ desde 29/10, em `os_passagem` |
| **o que falta** | o cálculo e os dois tempos no card (nesta etapa · total) |
| 🚨 **o problema real** | as OS **anteriores** a 29/10 não têm passagem: o tempo delas **não existe em lugar nenhum** |
| 🟡 **proposta** | contar a partir da **primeira passagem registrada**, e o card **dizer** *"medido desde 29/10"* em vez de inventar um número. É o que ele já havia respondido: *"pode colocar como data de criação do card"* |
| 🔴 **decisão dele** | **o limite**: a partir de quantas horas o tempo da etapa fica laranja? O mockup mostra laranja em `1d 4h`, mas o número nunca foi dito |

### ⬛ E — os quatro resumos do card aberto

| | |
|---|---|
| **o que falta** | descrição · solução técnica · dados do chamado · agendamento |
| 🚨 **por que não entrou hoje** | os três primeiros exigem **ler a OS ao vivo no ERP** — o cache não guarda `descricao` nem `solucaoTecnica`. É **1 chamada ao Harmonit por card aberto** |
| 🟡 **proposta** | uma rota `GET /api/os/ficha?numero_os=` na ponte, chamada **só quando o card abre** (não na montagem do quadro — seriam 11 chamadas por abertura de tela). O modal já mostra o que tem e **diz** o que falta |
| ⚠️ **o agendamento** | nasce desabilitado e **acende em "Serviço Agendado"**; o compromisso já existe na `ATD_7.1` com `agendamentoId` |
| 🔴 **decisão dele** | **"Dados do chamado" mostra as respostas do formulário dentro do modal, ou o botão para a `FRM_1.1` basta?** Hoje o botão existe e leva à ficha completa |

### ⬛ F — alterar a OS daqui (o espelho)

| | |
|---|---|
| **o que já escreve** | situação (D) e endereço (21/10) |
| 🚨 **o que o Harmonit permite** | a OS **inteira**, e só: situação · prioridade · previsão · descrição · solução técnica · endereço (7) · tipo · problema · produto · cliente · vendedor · local · as 3 retenções |
| ⚠️ **o que NÃO entra nesse save** | materiais · técnicos/agendamento · checklist · oficina — cada um tem rota própria e **sobrevive** ao save |
| 🟡 **proposta, em duas fases** | **fase 1**: prioridade + observação do painel (a observação é **nossa**, não vai para a `solucaoTecnica`) · **fase 2**: descrição, solução técnica e previsão |
| 🔴 **decisão dele** | a **pergunta 4** que segue aberta: o que a aba **Network** mostra ao abrir uma OS no Harmonit? Se for `GET` com id, existe link e o espelho encolhe |

## 11.3 🟡 A ordem que eu proponho, e por quê

| ordem | o quê | por que primeiro |
|---|---|---|
| **1** | **ligar o formato novo nos outros 14** | é **uma linha por formulário** no `FORMATO_NOVO`, sem migração e sem deploy. É o maior ganho por esforço do plano inteiro, e são 14 páginas que o cliente já abre no formato velho |
| **2** | **o mapa `problemaId` dos outros formulários** | hoje **só o Suporte abre OS**. Os outros 8 que deveriam abrir estão prontos no resto — falta o mapa, que é decisão dele (§4.2 do 06) |
| **3** | **⬛ E, fase 1** (a ficha ao vivo no card aberto) | é o que transforma o card em "consulta rápida", que foi o motivo que ele deu. Uma rota só |
| **4** | **⬛ C** (os dois tempos) | depende só do limite dele, e o dado já está sendo colhido |
| **5** | **⬛ F, fase 1** (prioridade + observação) | depende da resposta da aba Network para não construir o que o ERP já dá |

🚨 **Por que o 1 e o 2 vêm antes dos blocos:** o pipeline está **completo e
funcionando para um formulário de quinze**. Ampliar a base dá mais valor que
aprofundar o painel — e os dois são decisão dele, não trabalho meu.

## 11.4 🔴 O que trava, por ordem de quanto trava

| trava | o que para | o que é |
|---|---|---|
| **1. o mapa `problemaId`** | 8 formulários não abrem OS | decisão dele (§4.2/4.3 do `06`) |
| **2. o texto dos termos** | 3 formulários sem a caixa de aceite | texto dele |
| **3. o limite do tempo de etapa** | o ⬛ C | um número |
| **4. a aba Network do Harmonit** | o tamanho do ⬛ F | uma olhada no navegador |
| **5. a situação `0`** | **128 OS** sem coluna (a 17050 saiu sozinha) | decisão dele (D-e) |
| **6. "cliente avulso" no ERP** | chamado de quem não é cliente fica marcado, sem OS | decisão dele |

⚠️ **Nenhuma delas é trabalho meu parado:** as seis são frases dele. O que eu
posso fazer sem esperar nada é o item **1** da §11.3 — ligar o formato novo nos
14 — e ele é uma linha por formulário.

---

# 12. VALIDAÇÃO DO FEITO CONTRA O PLANO (29/10, noite)

> 🔵 Pedido dele: *"valide os feitos contra a documentação do plano do painel OP
> e o .md dele, veja se tem algo faltando"*.
>
> Duas fontes conferidas item a item: **este documento** (o pipeline do painel
> OP) e **`C:\Users\Lenovo\Desktop\Formularios_Movisat_Design.md`** (o plano de
> 6 blocos dos formulários, escrito a pedido dele em 23/10).

## 12.1 O plano do painel OP — este documento

| bloco | estado | prova |
|---|---|---|
| **A** criar a OS do chamado | ✅ no ar | OS 17056 criada e apagada |
| **B** o painel monta as OS | ✅ no ar | 11 cards reais |
| **C** tempo por etapa | ❌ **não começou** | o dado é colhido desde 29/10 |
| **D** mover o card | ✅ no ar | OS 16991 movida e devolvida |
| **E** o card aberto | ⚠️ **parcial** | abre, mostra o que existe e **diz** o que falta; os 4 resumos não |
| **F** o espelho da OS | ❌ **não começou** | só situação e endereço são escritos |

**As 12 decisões dele (D1–D12):** todas honradas, com duas observações:

- **D10** (*"o fluxo em texto dentro da `solucaoTecnica` vai ser apagado"*) —
  🔴 **é dele**, e não foi feito. Nenhuma OS teve a `solucaoTecnica` tocada.
- **D11** (o espelho) — é o **Bloco F**, não começou.

**As 9 pendências da §4, hoje:**

| # | estado |
|---|---|
| 1 validar no navegador | 🔴 dele — e ele já achou **4 defeitos** assim |
| 2 as OS com situação `0` | 🔴 dele — a 17050 saiu sozinha, **128 OS** seguem |
| 3 os tipos 76 e 57 | ✅ **morreu**: existem no catálogo de 28 |
| 4 a aba Network | 🔴 dele |
| 5 ordem das etapas | ✅ **respondida**: *"que tal de caminho proibido é esse??"* — livre |
| 6 ligar o formato novo nos 14 | 🔵 **ele mandou ligar** — ver §12.3 |
| 7 o texto dos termos | 🔴 dele |
| 8 os 50 chassis na coluna `placa` | 🔴 dele |
| 9 apagar a solicitação 39 | 🔴 dele — **e a 544** |

## 12.2 🚨 O PLANO DOS FORMULÁRIOS — entregue para **1 de 15**

Aqui está o que faltava, e é bem maior do que eu vinha dizendo. Os 6 blocos do
`.md` dele estão de pé **só no SUPORTE**:

| bloco do `.md` dele | no SUPORTE | nos outros 14 |
|---|---|---|
| **1** o `+` (repetidor) | ✅ | ❌ **28 dos 30 campos múltiplos** seguem perdendo dado em silêncio |
| **2** lista múltipla → caixas de marcar | ❌ | ❌ os 2 campos são do **ADMINISTRATIVO** e da **FICHA_CADASTRAL**, ambos clássicos |
| **3** máscaras e dígito verificador | ✅ | 🚨 **56 campos em 13 formulários** sem validação |
| **4** endereço em 7 campos, com CEP | ❌ | ❌ são **6 caixas de texto livre** em 4 formulários |
| **5** etapas | ✅ (4 etapas) | ❌ |
| **6** identidade visual | ✅ | ❌ |

### 🚨 O número que mais importa: 56 campos sem validação

Medido nos 15, campo a campo: **56 campos pedem CPF, CNPJ, telefone, e-mail ou
CEP e não têm `validacao` nenhuma.** E isso **não é só máscara no navegador**:
sem `validacao`, o `_um_valor` do servidor **não cobra dígito verificador nem
tamanho** — então hoje qualquer texto passa nesses 56 campos.

| formulário | campos sem validação |
|---|---|
| rescisao | **8** |
| credenciamento-tecnico | **7** |
| aditivo · ficha-cadastral · fornecedores | 5 cada |
| administrativo · financeiro · substituicao-veiculos · teste-gratuito | 4 cada |
| contato · demonstracao | 3 cada |
| nps · pagamento-tecnicos | 2 cada |

⚠️ **É defeito de coleta, em produção, nos 14 que o cliente já abre** — não uma
melhoria de tela.

### 🚨 E o meu "é uma linha por formulário" estava ERRADO

Eu disse na §11.3 que ligar o formato novo nos 14 é *"uma linha por formulário
no `FORMATO_NOVO`, sem migração e sem deploy"*. **Medi e não é.** As três
tabelas do carregador — `ETAPAS`, `VALIDACOES` e `AJUSTES` — existem **só para
o SUPORTE**. Ligar o formato sem elas dá:

- a **pele** nova e o **`+`** ✅ (vêm do renderizador, não da tabela);
- **nenhuma etapa** (rolo único na pele nova);
- **nenhuma máscara** — os 56 campos seguem sem validação.

### ⚠️ E o Bloco 5 do `.md` dele também precisa de correção

O `.md` diz *"as **15 `page`** já existentes viram as etapas. Nada se
inventa"*. **Medido no mapa bruto do Bitrix: os 15 `page` estão em 4
formulários**, não nos 15:

| formulário | `page` |
|---|---|
| ficha-cadastral | **7** |
| credenciamento-tecnico | **4** |
| fornecedores | **3** |
| demonstracao | **1** |
| **os outros 11** | **zero** |

🚨 Então para **11 formulários as etapas têm de ser PROPOSTAS**, como foi no
SUPORTE — e lá o próprio `.md` registra que *"o agrupamento é NOSSO, proposto
por mim, e está em dado exatamente para ele poder rever"*. ⚠️ E `ETAPAS` que
cita campo inexistente **para a carga**, então escrever 11 à mão é caro e
quebradiço.

## 12.3 🟡 O que eu proponho, agora que o tamanho está medido

🔵 Ele mandou **ligar os 14**. Com a medição, o caminho honesto muda de "14
linhas" para **derivar em vez de escrever à mão**:

| peça | como |
|---|---|
| **as máscaras (Bloco 3)** | 🟡 **derivar do nome do campo**, não de tabela por formulário. Foi assim que eu achei os 56 — a regra sai de `nosso_nome`/rótulo, e vale para os 15 de uma vez. ⚠️ `VALIDACOES` continua existindo para **exceção** |
| **as etapas (Bloco 5)** | 🟡 usar o **`page` do Bitrix** nos 4 que têm; nos 11 sem `page`, **uma etapa só** (a pele nova, sem trilho) até ele revisar um agrupamento proposto |
| **o `+` e a identidade (1 e 6)** | ✅ já vêm do renderizador — é o que o `FORMATO_NOVO` liga de fato |
| **lista múltipla (Bloco 2)** | 🟡 2 campos, derivável de `list` + `multiplo` |
| **endereço (Bloco 4)** | 🔴 **não é derivável**: trocar 1 caixa de texto por 7 campos **muda o que é gravado** em 4 formulários no ar. Precisa de decisão dele |

🚨 **Por que derivar e não escrever 14 tabelas:** a tabela à mão é a terceira
verdade (já me custou o fixture que pulava 12 travas hoje), e `ETAPAS` errada
**para a carga dos 15**. A derivação é uma regra, testável uma vez.

## 12.4 🔴 O que falta, em uma lista

**Dele:**
1. validar no navegador (ele já achou 4 defeitos assim)
2. o **mapa `problemaId`** — 8 formulários não abrem OS
3. o **texto dos termos** — 3 formulários
4. a **situação `0`** — 128 OS
5. a **aba Network** do Harmonit
6. **"cliente avulso"** no ERP
7. **o endereço em 7 campos** (Bloco 4) — muda o que é gravado em 4 formulários
8. o **limite do tempo de etapa** (um número, para o Bloco C)
9. apagar a solicitação **544**
10. 🆕 **a placa de teste**: ele decidiu *"aceitar sem testar a placa"* — fica
    registrado como **risco conhecido**: a regra *"chamado só para placa ativa
    na WESO"* só será provada pelo primeiro chamado real

**Meu, desbloqueado:**
- derivar as máscaras (fecha o Bloco 3 nos 15 e **conserta 56 campos em
  produção**)
- as etapas pelo `page` nos 4 + uma etapa nos 11
- ligar o formato novo nos 14 (depois das duas acima, senão ligo uma pele sem
  validação)
- os blocos **E**, **C** e **F**, na ordem que ele pediu

⚠️ **A ordem muda por causa da medição:** eu ia ligar os 14 primeiro. Ligar
antes de derivar as máscaras poria 14 formulários na pele nova **com os 56
campos ainda sem validação** — pele nova não conserta coleta.

---

# 13. O PLANO ENTREGUE — C, E, F, filtros e o acabamento (29/10, noite)

> 🔵 Ele: *"deveria ter feito"* · *"vamos!! voce consegue!! vamos entregar esse
> plano!"* · *"ja proponha filtros para os cards, por cliente, OS, placa //
> ordenadores tbm"* · *"depois audite tudo e documente"*.

## 13.1 Os 6 blocos, fechados

| bloco | estado |
|---|---|
| **A** criar a OS do chamado | ✅ no ar · OS 17056 criada e apagada |
| **B** o painel monta as OS | ✅ no ar · 11 cards reais |
| **C** o tempo por etapa | ✅ **no ar** |
| **D** mover o card | ✅ no ar · OS 16991 movida e devolvida |
| **E** o card aberto | ✅ **no ar** · os quatro temas |
| **F** o espelho da OS | ✅ **fase 1 no ar** (prioridade + observação) |

**Mais o que ele pediu fora do plano:** o **filtro** por cliente/OS/placa e os
**5 ordenadores**.

## 13.2 Bloco C — os dois tempos

**Migração nenhuma:** o dado já era colhido pela `os_passagem` desde o Bloco D.

| tempo | de onde sai |
|---|---|
| **total da OS** | a `dataPrevisao`, que **é** a data de criação (medido em 12 de 12) |
| **nesta etapa** | a **última passagem confirmada** da `os_passagem` |

🚨 **SEM PASSAGEM, O CARD DIZ "não medido"** — e não "0h". A `os_passagem`
começou em 29/10, e a OS pode estar na etapa desde setembro. Mostrar zero seria
a tela afirmando o que ninguém mediu.

🚨 **Tentativa RECUSADA não conta como etapa:** ela não moveu a OS, e contar o
tempo a partir dela seria medir desde um evento que não aconteceu. Tem trava.

⚠️ **E NÃO HÁ COR POR TEMPO.** O mockup mostra laranja *"depois do limite"*, e o
limite **nunca foi dito** — 🔴 é um número dele. Escolher um aqui seria regra
imaginária.

🚨 **UMA consulta para todos os cards** (`passagem.etapa_desde`): o quadro tem
11, e uma por card seriam 11 idas ao banco por abertura de tela.

## 13.3 Bloco E — os quatro temas do card aberto

🔵 Ele: *"onde estão os temas do card, após clicar?"* — e eu os havia deixado
para depois, com um texto no modal dizendo que faltavam. **Dizer o que falta é
melhor que caixa vazia, e não substitui o recurso.**

`GET /api/os/ficha` (ponte) + `GET /api/paineis/operacao/ficha` (MoviZap).

🚨 **POR QUE É UMA ROTA PRÓPRIA:** `descricao` e `solucaoTecnica` **não estão no
cache** — então vêm **ao vivo do ERP**, **uma chamada por card aberto**. Na
montagem do quadro seriam 11.

| tema | o que mostra |
|---|---|
| Descrição da OS | o texto do ERP |
| Solução técnica | o texto, ou *"sem solução técnica escrita"* |
| Dados do chamado | as respostas do formulário, **com rótulo** — nunca a chave do Bitrix |
| Agendamento | 🔵 **nasce apagado e acende em "Serviço Agendado"**, dizendo por quê |

🚨 **Falha de leitura vira ERRO, não ficha vazia:** ficha vazia é
indistinguível de OS sem dados, e o operador concluiria que não há o que ver.

✅ **Provado na OS 16991:** descrição, **17** itens de checklist, 3 materiais,
3 técnicos com agendamento e 2 placas.

## 13.4 Bloco F fase 1 — prioridade e observação

**Migração 084** (`os_observacao`).

**A prioridade** escreve no ERP (`POST /api/os/prioridade`), pelo mesmo caminho
provado: lê, remonta, grava, **relê e compara os 40**. ⚠️ Escreve **a OS
inteira**, e o plano dele já avisava. 🚨 **Id fora das quatro é recusado**: a
lista não tem rota de leitura confiável, então um id inventado entraria no ERP
sem ninguém poder conferir depois o que significa.

🚨 **E a prioridade entrou no CACHE DE OS** (coluna nova em `os_historico`): o
plano dele pede ela *"visível sem abrir"*, e a varredura **já lia a OS inteira
e não gravava esse campo**. Sem isso, mostrá-la no card fechado custaria 11
idas ao ERP por abertura de tela. ⚠️ Nula nas OS que a varredura ainda não
releu — e **nulo não aparece**, em vez de fingir "Normal".

**A observação** é nossa, com autor e hora. 🚨 **Não vai para a
`solucaoTecnica`**: aquele campo é da operação técnica, o cliente pode lê-lo num
relatório, e escrever nele gravaria a OS inteira a cada recado. ⚠️ **Não se
apaga e não se edita** — reescrever recado é reescrever a história que a
operação leu.

⚠️ **A troca de prioridade entra como linha do sistema** na mesma tabela
(`[sistema] prioridade: Normal → Alta`), com autor: 🔵 *"o log de quem faz o que
SEMPRE"* vale para a prioridade como vale para a etapa. **E recusa do ERP não
registra troca** — dizer que mudou quando não mudou seria pior que não dizer.

## 13.5 O filtro e os ordenadores

🔵 *"filtros para os cards, por cliente, OS, placa // ordenadores tbm"*.

🚨 **QUEM FILTRA É O SERVIDOR**, e a razão é medida: o teto por coluna é **50** e
o do quadro é **600**. Filtrar no navegador esconderia o que o teto já cortou, e
a pessoa procuraria uma OS que o servidor nem mandou.

⚠️ **UMA caixa para os três campos**, não três: quem procura tem um número ou um
nome na mão e não quer decidir em qual caixa ele vai. **A tela diz ONDE casou**
(*"casou por cliente"*) — sem isso, quem procura um número e acha um card não
sabe se achou a OS ou o cliente.

**As 5 ordens, e cada uma responde a uma pergunta real:**

| ordem | pergunta |
|---|---|
| `os_desc` (padrão) | o que entrou por último |
| `os_asc` | o que entrou primeiro |
| **`parado`** | 🔵 o que está parado há mais tempo **nesta etapa** (usa o Bloco C) |
| `cliente` | por nome |
| `antiga` | aberta há mais tempo — ⚠️ **não é o mesmo que "parado"**: a OS pode ser velha e ter mudado de etapa hoje |

⚠️ **Nulo vai para o FIM em toda ordem por data:** card sem a medida não é "o
mais antigo do mundo", é card **sem a medida**.

🚨 **E a tela DIZ que está filtrada**, com um botão de limpar: quadro filtrado
que não diz que está filtrado é a mesma família do `M12` — alguém abre o painel,
vê 1 card e conclui que a operação está vazia.

**A busca ignora acento e caixa** nos dois lados: quem procura *"veiculo"* acha
*"veículo"*, e *"ABC-1D23"* acha *"abc1d23"*.

## 13.6 O acabamento que ele pediu

### 🔵 *"o cabeçalho esta porco, organize de forma profissional"*

🚨 **O que estava porco era estrutura:** título, botão e quatro controles eram
**irmãos** num `space-between`, então o navegador espalhava tudo numa linha sem
grupo nenhum. Agora são **dois blocos** — a identidade à esquerda (título + uma
linha de resumo com o número medido e desde quando) e os controles à direita,
numa fileira própria que quebra junto no celular.

### 🔵 *"ao abrir o card, está feio ainda tbm"*

🚨 **Também era estrutura:** seis seções empilhadas com o mesmo peso visual, e
sem hierarquia tudo grita junto. Refeito nas **quatro faixas do mockup**:

1. **o topo** branco — quem é esta OS, e o fechar;
2. **uma faixa com fundo** — etapa, os dois tempos, previsão, e as duas ações
   de estado (mover e prioridade). É a única com fundo no meio da caixa, **de
   propósito**;
3. **o corpo** branco — os temas e o que se escreve;
4. **o pé com fundo** — os botões à direita.

⚠️ A caixa perdeu o `padding` e cada faixa ganhou o seu: é isso que faz o topo e
o pé terem fundo próprio **sem buraco branco nas beiradas**.

### 🔵 *"os cards tem informação da data dos prazos da OS, não?"* → *"'Previsão de entrega' - na OS"*

🚨 **MEDIDO: a OS do Harmonit tem UM campo de data, e não existe campo de
prazo.** Na OS 17055, criada em 29/10, a previsão é `29/10/2026 11:40:19` — **o
mesmo minuto**. É o que o plano já registrava: *"`dataPrevisao` É a data de
criação da OS (12 de 12 conferidas)"*.

⚠️ Então a data entra com **o nome que o ERP lhe dá** — 🔵 *"Previsão de
entrega"*, que é o nome do campo de escrita (`dataPrevisaoEntrega`) — e o card
aberto **diz** que hoje ela coincide com a abertura. Chamá-la de "prazo" seria a
tela afirmando o que o ERP não diz.
🔵 **E isso muda** quando a frente do aviso prévio entrar: ela vai mover a
previsão em **+90 dias**, e aí o nome passa a valer como prazo.

### 🔵 *"o card está aparecendo como 'situação n'"*

🚨 **Eu havia invertido a régua da casa.** O valor cru é a **exceção** — para
situação fora das 17 — e eu o pus como padrão, com o nome em lugar nenhum. E a
tela **já tinha os 17 nomes**: são os títulos das colunas.

## 13.7 🚨 UM ERRO MEU EM PRODUÇÃO: eu quebrei a `os_por_cliente`

**Ao acrescentar a prioridade na resposta do `por-situacao`, eu substituí a
PRIMEIRA ocorrência de `"tipo": tipo,` no arquivo** — e a primeira está na
`os_por_cliente`, **outra função, 1.100 linhas antes**. Lá a variável
`prioridade` não existe: a rota passou a estourar `NameError` e responder
**500**.

⚠️ **E não é uma rota qualquer:** é a que o agendamento (`ATD_7.1`) usa para
listar as OS de um cliente. Medido: `os_do_cliente("998063")` → **500**.
Consertada, responde **18 OS**.

🚨 **A lição:** substituir *"a primeira ocorrência"* num arquivo de 1.700 linhas
é aposta, não edição. O trecho tem de ser ancorado em algo **único** — o nome da
função, ou uma linha vizinha que só exista ali.

⚠️ **E quem o pegou foi a suíte, não eu:** o
`teste_agendamento::TestPonteAoVivo` reprovou porque bate na ponte **ao vivo**.
Sem ele, a rota ficaria 500 até alguém abrir o agendamento.

## 13.8 A auditoria funcional: **59 OK · 0 falhas · 3 não exercitados**

`movizap_painel/auditar_funcional.py` — **exercita, não lê código**, e repete
quando se quiser.

**Cobre agora:** o painel (17 colunas, a ponte, os 11 cards, a data matriz, o
interruptor, todo card com cliente/tipo/data ISO) · mover (recusa fora das 17,
recusa data torta, o log legível) · os 15 formulários (**as 15 páginas públicas
abrem**) · a busca por CNPJ nas três formas · a regra da placa · **o Bloco C** ·
**o Bloco F** · **os filtros e as 5 ordens** · e **quantos dos 15 formulários
estão no formato novo**.

🚨 **E a auditoria achou dois números errados meus:**
1. ela dizia *"no formato novo: 0 de 15"* com o SUPORTE em `novo` — porque
   **`lista_para_o_painel` não devolvia o campo `formato`**. ⚠️ E a consequência
   é pior que a minha conta: **a tela da `FRM_1.1` não tinha como mostrar quais
   formulários estão no formato novo**, que é exatamente a informação de que ele
   precisa para decidir ligar os outros 14. Corrigido;
2. ela dizia *"cards com prioridade: 0 de 11"* — era o serviço do FPSL **não
   reiniciado** depois da mudança no SQL da ponte. É o irmão do erro de 29/10
   de manhã: **mudança que não foi reiniciada é mudança que não existe**.

## 13.9 🔴 O que falta — e as 7 são frases dele

| # | o quê |
|---|---|
| 1 | **validar no navegador** — ele achou **6** defeitos assim hoje, todos com a suíte verde |
| 2 | o **mapa `problemaId`** — 8 formulários não abrem OS |
| 3 | o **texto dos termos** — 3 formulários |
| 4 | o **limite do laranja** do tempo de etapa (um número) |
| 5 | a **situação `0`** — 128 OS |
| 6 | a **aba Network** do Harmonit (decide o tamanho da fase 2 do F) |
| 7 | **"cliente avulso"** no ERP |
| 8 | o **endereço em 7 campos** (Bloco 4 do `.md` dele) — muda o que é gravado |
| 9 | apagar a solicitação **544** |

**Meu, e desbloqueado:** derivar as máscaras (fecha o Bloco 3 do `.md` dele nos
15 e **conserta 56 campos sem validação em produção**) e então ligar o formato
novo nos 14 — ⚠️ **nessa ordem**, porque pele nova não conserta coleta.

---

# 14. O ARRASTO, O PRAZO, E OS PRÓXIMOS PASSOS

## 14.1 🚨 O arrasto: três voltas, três causas diferentes

🔵 Ele, na terceira: *"arrastar card ainda não funciona tbm — ja esta cansativo
tratar disso"*. **Tem razão**, e o motivo de ter levado três voltas é que eram
**três impedimentos empilhados** — cada conserto revelava o seguinte.

| volta | a causa | por que o meu teste não pegou |
|---|---|---|
| **1ª** | o conteúdo do card era um **`<button>`**, e elemento interativo **engole o `mousedown`** do pai | a trava afirmava `draggable === 'true'`, que era **verdade** com o gesto impossível |
| **2ª** | faltava **`user-select: none`**: arrastar sobre **texto selecionável** inicia uma **seleção de texto**, não o arrasto do elemento | `trigger('dragstart')` é **sintético** — prova o handler, não a decisão do navegador |
| **3ª** | o **`@click` competia com o arrasto**: todo arrasto começa curto, o navegador entrega o início como **clique**, o card **abria no meio do gesto** e cobria a tela | `dragstart` e `click` são eventos **separados** nos testes; a competição entre eles **só existe no navegador** |

**O conserto da 3ª volta, em duas peças:**
1. **guarda de tempo** — o `@click` desiste se um arrasto aconteceu nos últimos
   400 ms, e a marca é renovada no `dragend` e no `drop`, porque o clique
   sintético chega **depois**;
2. 🚨 **a coluna ACENDE** quando o card passa por cima (`dragenter`/`dragleave`,
   borda tracejada + fundo). ⚠️ **Sem retorno visual não havia como saber se o
   alvo aceita o solto** — e era justamente a informação que faltava para ele
   poder dizer *onde* o gesto quebrava.

🚨 **A lição que eu levo das três:** *"trava de atributo não é trava de gesto"*
virou *"trava de evento sintético não é trava de gesto"*. **O único juiz de um
gesto é o navegador de quem usa.** O que as travas guardam agora é o
**mecanismo** do conserto (a guarda de tempo, o alvo aceso), e isso elas fazem.

## 14.2 🔵 O prazo de entrega

Duas correções dele, em sequência: *"'Previsão de entrega' - na OS"* e depois
*"o ordenador padrão deve ser por 'Prazo de entrega'"*.

🚨 **MEDIDO: a OS do Harmonit tem UM campo de data, e não existe campo de
prazo.** Na OS **17055**, criada em 29/10, a previsão é `29/10/2026 11:40:19` —
**o mesmo minuto**. É o que o plano já registrava.

⚠️ **E a ordem `prazo` SUBSTITUIU a "aberta há mais tempo"**: as duas ordenavam
**o mesmo campo**, e duas opções com nomes diferentes para a mesma ordem fariam
quem escolhe achar que são coisas distintas. 🔵 **Quando a frente do aviso
prévio entrar** — ela move a previsão em **+90 dias** — as duas deixam de
coincidir, e **aí** faz sentido ter as duas.

| ordem | pergunta que responde |
|---|---|
| **`prazo`** (padrão) | o prazo mais **próximo** primeiro |
| `os_desc` · `os_asc` | o que entrou por último / primeiro |
| `parado` | o que está parado há mais tempo **nesta etapa** (usa o Bloco C) |
| `cliente` | por nome |

## 14.3 🚨 Dois defeitos que a suíte pegou, e seriam crash

1. **A ordem por data comparava `datetime` com `str`.** O card de solicitação
   traz `criada_em` como `datetime` (do `timestamptz`) e o do ERP como **texto
   ISO** — `sorted` não compara os dois. ⚠️ **E com o prazo como ordem PADRÃO
   isso derrubaria o painel em toda abertura que tivesse os dois tipos de
   card.** Antes o padrão era o número da OS, e o defeito ficava escondido atrás
   de uma ordem que ninguém escolhia.
   🚨 **A lição é irmã da data em ISO:** o contrato de **tipo** também tem de
   ser um só.
2. **O banco temporário do teste da ponte não tinha a coluna nova** — 8
   vermelhos. ⚠️ **E isso é um sinal bom:** o teste monta o schema à mão
   justamente para a mudança de schema aparecer ali, e não em produção.

## 14.4 O estado de chegada

| | |
|---|---|
| **suítes** | **1971 Python** · **618 JS** · **106 na ponte do FPSL** |
| **auditoria funcional** | **59 OK · 0 falhas** (`auditar_funcional.py`, repetível) |
| **migrações** | 082 (a OS do chamado) · 083 (a passagem) · 084 (a observação) |
| **rotas novas no MoviZap** | mover · passagens · ficha · observação · prioridade · desde |
| **rotas novas na ponte** | criar · por-situacao · situacao · prioridade · ficha |
| **provado no ERP** | OS **17056** criada e apagada · OS **16991** movida e devolvida |

---

# 15. 🔴 OS PRÓXIMOS PASSOS

## 15.1 O primeiro é dele, e é o único que nenhuma suíte faz

**Validar no navegador.** 🚨 Hoje ele achou **7 defeitos** assim, todos com a
suíte verde: o arrasto (três causas), o clique indo para outra aba, os temas que
faltavam, a situação mostrada como número, o cabeçalho e o card aberto.

**O que olhar, na ordem:**
1. **arrastar um card** de coluna — 🚨 é **escrita real no ERP**; recomendo
   começar pela **OS 16991**, a sandbox da Velasco;
2. a **coluna acende** quando o card passa por cima? (é o retorno visual novo);
3. **clicar** no card abre o card aberto, com os **quatro temas**;
4. a **busca** por cliente, OS e placa, e o **ordenador** nascendo no prazo;
5. a **observação** salvando com o seu nome.

## 15.2 As decisões que travam o resto

| # | o quê | o que destrava |
|---|---|---|
| 1 | o **mapa `problemaId`** | **8 formulários** passam a abrir OS (hoje só o Suporte) |
| 2 | o **limite do laranja** no tempo de etapa (um número) | a cor do Bloco C |
| 3 | a **situação `0`** — **128 OS** | elas ganham coluna e podem ser arrastadas |
| 4 | o **texto dos termos** | 3 formulários com aceite |
| 5 | a **aba Network** do Harmonit | decide o tamanho da **fase 2 do F** |
| 6 | **"cliente avulso"** no ERP | o chamado de quem não é cliente vira OS |
| 7 | o **endereço em 7 campos** (Bloco 4 do `.md` dele) | ⚠️ muda o que é gravado em 4 formulários no ar |
| 8 | apagar a solicitação **544** | a linha de aviso do painel some |

## 15.3 O meu, desbloqueado — e nesta ordem

1. 🚨 **Derivar as máscaras** — fecha o Bloco 3 do `.md` dele nos 15 e
   **conserta 56 campos sem validação em produção**, nos 14 que o cliente já
   abre. A regra sai do nome do campo, e vale para todos de uma vez.
2. **Ligar o formato novo nos 14** — ⚠️ **depois do item 1**: pele nova não
   conserta coleta, e ligar antes poria 14 formulários no formato novo com os 56
   campos ainda abertos.
3. **As etapas dos 14** — o `page` do Bitrix nos **4** que têm (ficha 7,
   credenciamento 4, fornecedores 3, demonstração 1); nos outros **11** é uma
   etapa só até ele revisar um agrupamento proposto.
4. **Bloco 1 e 2 do `.md` dele** — o `+` nos **28 campos múltiplos** que ainda
   perdem dado, e a lista múltipla virando caixas de marcar (2 campos).
5. **Fase 2 do F** — descrição, solução técnica e previsão editáveis, depois da
   resposta sobre a aba Network.

## 15.4 ⚠️ O que fica como risco conhecido, por decisão dele

🔵 *"aceitar sem testar a placa"* — a Velasco, **a única sandbox**, tem **zero
placas ativas**, e a regra *"chamado só para placa ativa na WESO"* **só será
provada pelo primeiro chamado real de cliente**.

🚨 **E a sandbox é só a Velasco** (`998063`): *"não pode usar outro CNPJ além da
VELASCO para teste, pois os tickets nascem e têm ligações. OS com outros
clientes podem ser mal interpretadas pela OP"*. A trava está no código
(`provar_criacao_os.py` recusa qualquer outro).

---

# 16. 🚨 POR QUE O ARRASTO NÃO EXISTIA — a causa, achada por ele

> 🔵 Ele, depois de três consertos meus: *"arrastar o card ainda não existe,
> quero saber o porque antes de voce mexer em algo que nao vai resultar em
> nada"*. **Certo em exigir o diagnóstico antes do conserto.**
>
> E foi ele quem achou: *"Eu acho que é pq não fez as colunas dos demais, pois
> não é necessario ter card para que elas existam... Sem as colunas, arrastar o
> card por exemplo do 17054, não vai para lugar algum. E eu quero ele na
> configuração"*.

## 16.1 O diagnóstico, sem mexer em nada

Quatro verificações, nesta ordem:

| o que | resultado |
|---|---|
| a pasta servida é a que eu construí? | ✅ `FRONTEND = frontend/dist`, e o `index.html` aponta para o bundle do disco |
| o código do arrasto está no bundle servido? | ✅ `onDragstart`, `onDragend`, `onDragenter`, `onDragover`, `onDrop` — **um de cada** |
| o `draggable` está compilado? | ✅ `draggable: s.value.pode_mover && !!Z.numero_ordem` |
| o CSS tem o `user-select`? | ✅ `card[draggable=true]{cursor:grab;user-select:none}` |
| o DOM do card traz o atributo? | ✅ `{"class":"card","draggable":"true"}` |

🚨 **Tudo certo — e o gesto ainda não existia.** Então o problema não era o
card: **era o destino.**

## 16.2 🚨 A causa: a coluna vazia nascia COLAPSADA, e colapsada não tem corpo

**A prova, no DOM renderizado:**

```
class="coluna coluna--fechada coluna--vazia"
```

E `coluna--fechada` quer dizer que o **`coluna__corpo` não existe** — ele está
atrás de `v-if="abertas[coluna.chave]"`. Então a **única área** daquela coluna
era a tira do título: **~44 px de altura**.

**O efeito, nas palavras dele:** para mover a OS **17054** para *"Configurar
equipamentos e Sistemas"* era preciso acertar uma tira de 44 px no topo — e,
visualmente, **não parece haver coluna ali**. Arrastar não ia a lugar algum.

🚨 **E A CAUSA RAIZ É MINHA, de 22/10:**
`abertas[coluna.chave] = coluna.total > 0`. Eu fiz a coluna vazia nascer
colapsada *"para as 17 caberem na tela"*.

⚠️ **Era aceitável enquanto o painel SÓ LIA.** Quando mover entrou (Bloco D, hoje
de tarde), a mesma linha deixou de ser um detalhe de espaço e passou a ser **um
destino que não existe**. ⚠️ **E eu não voltei a ela** ao ligar o arrasto — é o
`M12` na forma de comportamento: a decisão era verdadeira quando foi tomada, e a
entrega seguinte não voltou para matá-la.

## 16.3 Foi a QUARTA causa do mesmo defeito

| volta | causa | onde estava |
|---|---|---|
| 1ª | o conteúdo era um **`<button>`** | no card |
| 2ª | faltava **`user-select: none`** | no CSS do card |
| 3ª | o **`@click` competia** com o arrasto | no card |
| **4ª** | **a coluna vazia não tinha corpo** | 🚨 **no destino**, e numa decisão de 22/10 |

🚨 **As três primeiras eu procurei no lugar errado.** Eu olhei o card em todas
as voltas, porque era o que eu tinha acabado de escrever. **O destino nunca
entrou na minha conta** — e era lá.

⚠️ **Nenhuma trava minha podia pegar:** elas montavam o quadro com **uma**
coluna, ou disparavam `drop` **direto** na coluna alvo pelo índice. Um `drop`
sintético **não precisa de área**; só o ponteiro de verdade precisa.

## 16.4 O conserto, nas palavras dele

🔵 *"não é necessário ter card para que elas existam"*.

1. **Toda coluna nasce ABERTA**, com card ou sem — e `abertas` só é preenchido
   quando está `undefined`, para a escolha de quem usa **sobreviver** ao
   `carregar()`;
2. **a coluna vazia ganhou um ALVO com altura** (72 px, tracejado) e com texto:
   *"solte um card aqui para mover para esta etapa"*. ⚠️ **Altura é o que faz o
   alvo existir** — um `"Vazia."` de uma linha não dá onde soltar;
3. ⚠️ **Colapsar continua existindo, como escolha de quem usa** (o clique no
   título). O que saiu foi o **automático por estar vazia**.
4. ⚠️ E quando não se pode mover, o texto é outro: *"sem OS nesta etapa"* — não
   se convida para um gesto que não existe.

🚨 **Duas travas minhas afirmavam a causa.** Elas exigiam `coluna--fechada` na
coluna vazia — eram legítimas em 22/10, com o painel só lendo, e **defendiam o
defeito** desde que mover entrou. Trocadas, com o motivo escrito, mais duas
novas do alvo.

---

# 17. 🔴 O QUE FALTA — a lista inteira, em um lugar

> 🔵 Ele: *"Depois documente tudo com o que falta"*. Esta seção **substitui** a
> §15.2 e a §15.3 como fonte: o que estiver aqui é o que falta.

## 17.1 O primeiro passo é dele, e é o único que nenhuma suíte faz

**Validar no navegador.** 🚨 Em 29/10 ele achou **8 defeitos** assim, todos com
a suíte verde — e um deles (a coluna sem corpo) era a **causa** de três
consertos meus terem sido no lugar errado.

**O que olhar, na ordem:**

| # | o quê | o que prova |
|---|---|---|
| 1 | **arrastar a OS 16991** para outra coluna | 🚨 escrita real no ERP — comece pela **sandbox** |
| 2 | arrastar para uma coluna **vazia** (ex. *Configurar equipamentos*) | o conserto da §16 |
| 3 | a coluna **acende** quando o card passa por cima | o retorno visual |
| 4 | **clicar** no card abre, com os **quatro temas** | o Bloco E |
| 5 | a **busca** (cliente, OS, placa) e o ordenador em **prazo** | o filtro |
| 6 | a **observação** salvando com o seu nome | o Bloco F |

## 17.2 As 8 decisões dele que travam o resto

| # | o quê | o que destrava | onde está |
|---|---|---|---|
| 1 | o **mapa `problemaId`** | **8 formulários** passam a abrir OS (hoje só o Suporte) | `docs/06`, §4.2 e 4.3 |
| 2 | o **limite do laranja** no tempo de etapa (um número) | a cor do Bloco C | §13.2 |
| 3 | a **situação `0`** — **128 OS** | elas ganham coluna e podem ser arrastadas | §8.4, D-e |
| 4 | o **texto dos termos** | 3 formulários com aceite | §12.1, pendência 7 |
| 5 | a **aba Network** do Harmonit | decide o tamanho da **fase 2 do F** | §8.4, pergunta 4 |
| 6 | **"cliente avulso"** no ERP | o chamado de quem não é cliente vira OS | §6.2 |
| 7 | o **endereço em 7 campos** | ⚠️ muda o que é gravado em 4 formulários no ar | Bloco 4 do `.md` dele |
| 8 | apagar a solicitação **544** | a linha de aviso do painel some | §10.4 |

## 17.3 O que falta de código — meu, e nesta ordem

### Desbloqueado, e por ordem de dano que conserta

| # | o quê | por que primeiro |
|---|---|---|
| **1** | 🚨 **derivar as máscaras** nos 15 formulários | **conserta 56 campos sem validação em produção**, nos 14 que o cliente já abre — CPF, CNPJ, telefone e CEP passam **qualquer texto** hoje |
| **2** | ligar o **formato novo nos 14** | ⚠️ **depois do 1**: pele nova não conserta coleta |
| **3** | as **etapas dos 14** | o `page` do Bitrix nos **4** que têm (ficha 7 · credenciamento 4 · fornecedores 3 · demonstração 1); nos outros **11** uma etapa só até ele revisar |
| **4** | **Bloco 1 e 2 do `.md` dele** | o `+` nos **28 campos múltiplos** que ainda perdem dado, e a lista múltipla virando caixas (2 campos) |
| **5** | **fase 2 do F** | descrição, solução técnica e previsão editáveis — depende da decisão 5 |

### Bloqueado por decisão dele

| o quê | espera |
|---|---|
| a cor do tempo de etapa | o número (decisão 2) |
| traduzir a situação `0` | a decisão 3 |
| o endereço em 7 campos | a decisão 7 |
| os 8 formulários abrirem OS | o mapa (decisão 1) |

## 17.4 ⚠️ O que fica em aberto, com o risco escrito

| o quê | o risco |
|---|---|
| 🔵 **a placa não será testada** (*"aceitar sem testar a placa"*) | a Velasco, **a única sandbox**, tem **zero placas ativas**; a regra *"chamado só para placa ativa na WESO"* só será provada pelo **primeiro chamado real** |
| **os 50 chassis na coluna `placa` da WESO** | hoje a regra **recusaria** o chamado desses clientes |
| **o "Voltar para \<etapa\>"** | a função existe (`passagem.ultima_passagem`), **o botão não** |
| **`POST /api/os/criar` não tem chamador manual** | a OS nasce só pelo envio do formulário; abrir uma OS "à mão" pelo painel não existe |
| 🔵 **a D10** — apagar o fluxo em texto da `solucaoTecnica` | é dele, e **nenhuma OS foi tocada** |
| **128 OS com situação `0`** | sem coluna, contadas em `fora_do_quadro` |
| **559 OS sem prioridade no cache** | a varredura preenche sozinha; o card não mostra o que não leu |

## 17.5 🚨 O que a minha suíte NÃO alcança — e vale saber

| |
|---|
| **o gesto num navegador de verdade** — `trigger('dragstart')` é sintético, e `drop` sintético **não precisa de área**. Foi isso que deixou quatro causas passarem |
| **o layout** — nenhuma trava mede altura, largura ou se a coluna é alcançável |
| **a escrita real no ERP** — provada por script na sandbox, nunca na suíte |
| **o que o cliente vê no celular** — os 15 formulários nunca foram abertos num telefone |

🚨 **A conclusão honesta de 29/10:** com **1971 Python + 620 JS verdes**, ele
achou **8 defeitos** abrindo a tela. O placar prende regressão; **não** prende
tela quebrada. É o `M9`, e hoje ele se provou oito vezes.

---

## 🚨 03/12 — O CARD QUE EXISTIA E A TELA NÃO DESENHAVA (21 dias)

🔵 Ele: *"preciso saber se esta gerando o card no OP - parece que não"*.
📏 **Gerava.** Os 5 cards de ressarcimento tinham linha em `pipeline_card`, na
coluna `Chamados` da Operação, e **nenhuma coluna da tela os mostrava** —
desde 12/11.

### A causa, em quatro passos

1. a coluna `Chamados` é montada com a chave **`"chamados"`** (`CHAVE_CHAMADOS`,
   `paineis.py`), que é a chave histórica usada pelo arrasto e pelas travas;
2. o `_colocar` procurava a coluna **remontando** a chave: `f"e{etapa_id}"` =
   `"e1"`. Nunca existia no `por_chave`;
3. não achando, ele caía no teste seguinte — e **15746 está em
   `SITUACOES_REENDERECADAS`** —, somava `noutro_painel` e **retornava sem
   desenhar**;
4. o laço dos cards de chamado pulava o card (`if c.get("numero_os")`), porque
   confiava que o `_colocar` já o tinha colocado.

🚨 **E `fora_do_quadro` não o contava**: ele conta OS **sem coluna**, e esta
tinha coluna — só não era alcançada. A tela dizia *"está noutro painel"*, que
era falso.

⚠️ **A `Serviço Realizado` escapou por acidente:** a chave dela continuou
`e2322`, igual ao que o `_colocar` remontava. O defeito só alcançava a
`Chamados`, e as únicas OS que pousavam ali eram os ressarcimentos.

### A lição, que é maior que o conserto

**Quem CRIA a chave e quem a PROCURA eram dois lugares do mesmo arquivo, e nada
os prendia juntos.** O conserto não foi um `if`: as colunas nossas passaram a
ser indexadas por **`etapa_id`** (`por_etapa_nossa`), que é o dado e não o
rótulo. Rótulo divergente é defeito silencioso; id não divide.

🚨 **E A SUÍTE FICAVA VERDE.** `teste_destino_do_card.py` só checava
`assert "noutro_painel" in q["fora_do_quadro"]` — que a **chave existe**.
Nenhuma trava verificava que o card **aparece**. É o `M5` outra vez: placar
verde não vê card sumido. As travas novas estão no `teste_paineis.py`, bloco K.

### O card órfão, que é caso geral

A OS **17120** foi finalizada no Harmonit e saiu da lista da ponte. O card dela
seguia **aberto** e invisível: o `_colocar` nunca era chamado (a OS não vinha),
o laço dos chamados a pulava pelo `numero_os`, e nada a contava.

🔵 Decisão dele, 03/12: *"desenhar com o que o banco tem"*. O card aparece com
cliente, termo e observações guardados, e o campo **`os_fora_da_ponte`** diz
por que o resto está nulo. ⚠️ Vale para qualquer card com OS em etapa nossa,
inclusive na `Serviço Realizado`.

## 🔵 03/12 — O RESSARCIMENTO PASSA A ANDAR, E NÃO A VIRAR CARD

Ele, olhando o desenho de 12/11: *"mas ele não vem de OS? não deveria estar na
pendente ação movisat?"*. Vem de OS. Então:

| antes (12/11) | depois (03/12) |
|---|---|
| `scripts/card_de_ressarcimento.py` **criava** card na `Chamados` | ele **move a OS**: 15746 → **16487 "Pendente de ação da Movisat"** |
| a marca de "já tratei" era card nosso | a marca é **a situação no ERP** — quem saiu de 15746 não é mais candidata |
| não escrevia no Harmonit | 🚨 **escreve**, pela `passagem.mover` de sempre (trava de 1 min, passagem gravada, fila da mig. 115) |
| a `Chamados` tinha card com OS | a `Chamados` volta a ser só de chamado **sem** OS, que é o que a tela diz dela |

**O que não mudou:** a triagem barata (`problema 7524`, que vem de graça na
leitura do quadro), o portão dos 2 min pelo card do Financeiro, o teto por
rodada, e o *não manda mensagem nenhuma para ninguém*.

⚠️ **O card do Financeiro fica onde está** — é materializado, e passa a mostrar
a situação nova.

🚨 **E os 5 cards velhos tiveram de sair da `Chamados`**
(`scripts/soltar_cards_velhos_do_ressarcimento.py`, `soltar_os`, que finaliza
e **preserva** `pipeline_passagem`). Sem isso, `cards_por_os` continuaria
capturando a OS e ela não apareceria na 16487: seria trocar um card invisível
por outro.

## 09/12/2026 — `card_de_ressarcimento.py` DESLIGADO e apagado

🔵 Dele, 09/12: *"do ressarcimento eu já falei que não é em chamados é para nascer em 'Pendente ação Movisat' - revise de forma definitiva"*.

- Desde 04/12 o ressarcimento já nasce em **16487** (coluna "Pendente de ação da Movisat" da Operação) e ganha o card do Financeiro pela `pipeline_destino` (16487 + problema 7524). O cron de 12/11 (`*/2`, só 15746 + 7524) continuava ligado: qualquer OS de ressarcimento que passasse pela 15746 ganharia um card em **Chamados** de novo.
- Saíram: a linha do crontab (cópia em `~/crontab_copia_2026-12-09_antes_ressarcimento.txt`), `scripts/card_de_ressarcimento.py` e `tests/teste_card_de_ressarcimento.py` (o histórico está no git).
- Os 5 cards antigos em Chamados (OS 17120, 17141, 17165, 17170, 17184) ficam como histórico — todos já resolvidos.


## 09/12/2026 — a coluna 38 saiu; a avaliação voltou; a auditoria fecha

- 🔵 *"o 'Nova solicitação' se não for usado para nada deve sumir, pois dos
  forms vão para Chamados"*. 📏 0 de 74 OS abertas na 38; 0 de 71 chamados com
  OS. `paineis.SITUACOES` tem **13** colunas do ERP (+ Chamados + Serviço
  Realizado = 15); a primeira é a **16487**, onde toda OS nasce agora (FPSL e
  `chamado_os.SITUACAO_INICIAL`). OS que ainda caia na 38 é CONTADA em "fora do
  quadro", nunca escondida. A cópia do FPSL (`os_ponte._SITUACOES_DO_PAINEL`)
  mudou junto. O recado "não é uma das 17" virou "não é coluna do painel".
- **Avaliação de "Atendimento finalizado" (etapa 13):** o texto usava `{{ID}}` e
  `{{Tipo de Solicitação}}`, desconhecidas → 14 barradas desde 02/12. Agora
  `{{Nome}}` no texto; `{{Tipo de Solicitação}}` existe (= serviço do cabeçalho
  da OS); `{{Termo}}` opcional SÓ nesta etapa (a linha some). 📏 11 de 12 OS que
  foram a 15694 desde 02/12 passariam; a 17141 segue barrada (sem nome do
  contato). As antigas não são reenviadas.
- **`auditoria_os`:** as linhas de 17054/17114 (18/11) nunca fechavam — o
  `_ja_aceito` achava a própria linha aberta e pulava o fechamento. Corrigido
  (fecha como `ainda_diferente`) e as 2 fechadas: 0 abertas.
- **Teste que podia apagar card de gente:** `teste_servico_realizado` pousava
  uma OS real e, na limpeza, apagava TODOS os cards daquela OS (e o `pousar_os`
  MOVE o card existente). Agora só escolhe OS sem card e apaga só o que criou,
  pelo id. (Achado porque a 17153 entrou em "Serviço Realizado" às 10:40.)
- **Aba oculta não consulta** (`util/visivel.js`, 7 laços; o Notificador segue
  a 8 s, porque avisa e carimba a presença). **Chat interno** não reatribui a
  sala sem mudança (`util/mesclar.js`). Mídia com `Cache-Control: private,
  max-age=86400`.

## 17/12/2026 — textos das 8 etapas que estavam vazias

Dele, 17/12: *"faça o 14"*. Gravados pelo `disparo_etapa.definir`, TODOS DESLIGADOS (nada é enviado até ele ligar em Configurações › Disparos Operação): 16487 Pendente de ação da Movisat · 677 Enviar por correio/transportadora · 15747 Aguardando recebimento (leva o código de acompanhamento) · 15797 Rescisão Aguardando Aviso Prévio · 16489 Confirmação agendamento · 15696 Aguardando devolução de equipamento · 16490 Análise de Equipamentos Retornados · 16491 Não atendido. Só usam variáveis que não dependem da descrição da OS (`{{Nome}}`, `{{Tipo de Solicitação}}`, o primeiro nome e, na 15747, o código de envio). As 5 etapas que já estavam ligadas não foram tocadas.


## 29/12/2026 — Espelho na hora (a OS interna acompanha cada escrita da ponte)

```
Objetivo:     os leitores da OS poderem passar para a OS interna (FPSL interno)
              sem o card "voltar" por até 30 min depois de o operador mexer
Hoje:         depois de cada escrita que DEU CERTO pela ponte, o MoviZap manda
              reler só aquela OS no Harmonit e a OS interna se atualiza (~2 s)
Por quê:      gravar nos dois lados marcaria a OS interna como "tocada" e o
              importador pararia de atualizá-la. O Harmonit segue a única fonte
Reavaliar se: os leitores já estiverem na OS interna e a escrita for cortada
              do Harmonit (passo 4 do plano) -- aí a escrita vai direto nela
```

- **Onde:** `movizap/fpsl_ponte.py` — `espelhar_na_hora(numero_os)` e `_depois_de_gravar(resposta, numero_os)`. Chama, destacado, `~/fpsl_interno/deploy/espelhar_os_harmonit.py uma <numero>` com o Python do `~/fpsl_weso/venv`; saída em `~/logs/os_espelho.log` (linha `uma [n]`).
- **As 8 escritas ligadas:** situação, prioridade, endereço, agendar, reagendar, cancelar agenda, criar OS (o número vem de `resposta["numero_os"]`) e valores de serviço.
- **Travas:** falha do espelho nunca derruba a escrita; ensaio (`conferir=True`) não espelha; com `PYTEST_CURRENT_TEST` no ambiente o interruptor fica desligado (os testes da ponte devolvem `ok` com OS inventada).
- **Interruptor:** `config.os_espelho_na_hora` (migração 170).
- **Ritmo:** 2 leituras por OS; o modo `uma` espera a rodada em andamento (trava `/dev/shm/espelho_os_harmonit.trava`) por até 150 s. O Harmonit bloqueia o IP a 10 leituras/s.
- **Testes:** `tests/teste_espelho_na_hora_2912.py` (7).
- **Não cobre:** mudança feita direto no hControl (chega pela rodada de 30 min).
- **Cópia do arquivo anterior:** `movizap/fpsl_ponte.py.bak_2026-12-29_espelho`.


## 29/12/2026 — O quadro lê a OS interna (`config.os_quadro_fonte`)

```
Objetivo:     o quadro da Operação parar de depender do espelho do FPSL atual
              (passo 3 da saída do Harmonit)
Hoje:         fpsl_ponte.os_por_situacao lê GET /api/os/por-situacao do FPSL
              interno (127.0.0.1:8016), na mesma forma; a interna falhando,
              cai sozinha para o FPSL atual e avisa no log
Por quê:      dele, 29/12: "siga para o passo 3, o quadro da Operação"
Reavaliar se: o operador notar OS mexida no hControl demorando (o espelho roda
              aos 07 e 37 de cada hora, 7h-19h, seg-sáb)
```

- **Chamadores (os 4):** `paineis.quadro`, `paineis.quadro_da_aba` (2) e `checklist_financeiro`.
- **Interruptor:** migração 173. Voltar sem publicar: `UPDATE config SET valor='atual' WHERE chave='os_quadro_fonte'`.
- **Medição e provas:** `~/fpsl_interno/deploy/comparar_quadro.py` e `comparar_quadro_inteiro.py` (rodar com o venv do MoviZap); resultado de 29/12 e o resto do detalhe em `C:\code\fpsl_interno\docs\Plano_Cadastros_e_Saida_do_Harmonit.md`, seção 7.3.
- **Testes:** `tests/teste_quadro_fonte_2912.py` (4). Cópia do arquivo anterior: `movizap/fpsl_ponte.py.bak_2026-12-29_quadro`.


## 29/12/2026 — As outras leituras da OS vêm da OS interna (`config.os_leituras_fonte`)

```
Objetivo:     aba Agendar, endereço e card aberto pararem de depender do
              FPSL atual (fim do passo 3 da saída do Harmonit)
Hoje:         fpsl_ponte.os_do_cliente, clientes_com_os, endereco_da_os e
              ficha_da_os_da_tela leem o FPSL interno (127.0.0.1:8016), na
              mesma forma; a interna falhando, caem para o FPSL atual
Por quê:      dele, 29/12: "siga pelos que faltam e não precisa parar"
Reavaliar se: no passo 4 (corte das escritas), quando ficha_da_os (disparo de
              mensagem e auditoria) também deve vir da OS interna
```

- **Não mudou:** `fpsl_ponte.ficha_da_os` segue ao vivo no Harmonit. Chamadores: `disparo_etapa` (3) e `auditoria_os` (1). Mensagem a cliente não sai de dado com até 30 min.
- **Ficha da tela:** `main._ficha_da_os` chama `ficha_da_os_da_tela`. Por 90 s depois de uma escrita pela ponte naquela OS ela lê ao vivo (`JANELA_AO_VIVO_S`; quem marca é `espelhar_na_hora`).
- **Interruptor:** migração 174. Voltar sem publicar: `UPDATE config SET valor='atual' WHERE chave='os_leituras_fonte'`. Sob pytest fica desligado.
- **Rotas do FPSL interno:** `/api/os/por-cliente`, `/api/os/clientes-com-os`, `/api/os/endereco`, `/api/os/ficha` (`fpsl_interno/leituras.py`).
- **Medição:** `~/fpsl_interno/deploy/comparar_leituras.py listas|fichas [n]` (venv do MoviZap; `fichas` lê o Harmonit, 1 leitura por OS). Resultado de 29/12 no plano, seção 7.4.
- **Testes:** `tests/teste_leituras_fonte_2912.py` (7). Cópias: `movizap/fpsl_ponte.py.bak_2026-12-29_leituras`, `movizap/main.py.bak_2026-12-29_leituras`.
