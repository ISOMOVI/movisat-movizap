<script setup>
/* ============================================================================
   PNL_1.1 — Painel da Operação (opção A: kanban pelas situações da OS)
   ----------------------------------------------------------------------------
   🔵 Escolha dele em 22/10, entre três mockups lado a lado: *"vamos de A
   somente para a Operação por enquanto, mas bem documentado para as demais
   futuramente"*. A opção A é a única em que **mover o card É a ação** — e foi
   esse o motivo que ele deu para o painel existir: *"hoje ainda não usamos a
   situação da OS, por isso o painel e consulta para atualizar a situação no
   painel"*.

   🚨 MOVER AINDA NÃO EXISTE. A rota que escreve `situacaoId` no Harmonit é da
   volta seguinte; enquanto não existir, não há `draggable` nenhum, porque
   oferecer o gesto e não gravar é pior que não ter o gesto. ⚠️ Em 29/10 ele
   mandou TIRAR a frase que explicava isso na tela (*"os comentários tbm devem
   sumir dali"*) -- o comportamento não mudou, só o texto saiu.

   🚨 SÃO 17 COLUNAS, E A ORDEM É A DELE (29/10): *"as situações já estão na
   Ordem"*. A ordem é o fluxo da operação, não alfabética nem por id, e ela
   vive numa tupla só, em `movizap/paineis.py`.

   🚨 COLUNA VAZIA NASCE COLAPSADA, com o contador à vista — são 17 colunas, e
   nenhuma tela mostra 17 sem rolar. É o que o kanban do FPSL já faz com a
   coluna "Pago". ⚠️ Nenhuma é fixa agora: as duas que nunca colapsavam ("Sem
   OS" e "Sem situação") SAÍRAM em 29/10 -- *"qualquer aba fora dessas não deve
   estar no painel"*.

   🚨 A COR NUNCA É O ÚNICO PORTADOR: o estado da solicitação vem escrito na
   etiqueta, e a situação vem escrita no card. É a regra do quadro de demandas
   do FPSL -- *"o estado continua legível pela etiqueta"*.
   ============================================================================ */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api, ErroDeApi } from '../api/cliente.js'
import CabecalhoDoPainel from '../componentes/CabecalhoDoPainel.vue'
import BalaoDeRecado from '../componentes/BalaoDeRecado.vue'
import { sessao } from '../estado/sessao.js'
import DialogoDeChamado from '../componentes/DialogoDeChamado.vue'
import BarraDeRolagem from '../componentes/BarraDeRolagem.vue'
import CorpoDoCard from '../componentes/CorpoDoCard.vue'
import RolagemDaBorda from '../componentes/RolagemDaBorda.vue'
import MoverEmGrupo from '../componentes/MoverEmGrupo.vue'
import VisitaImprodutiva from '../componentes/VisitaImprodutiva.vue'

const router = useRouter()
const route = useRoute()
const quadro = ref(null)
/* 🆕 10/12, dele: "Mover em grupo" (filtro por termo ou cliente, UM aviso). */
const grupoAberto = ref(false)
/* 🆕 18/12, dele (lista de 17/12): "Visita improdutiva", ao lado do "Mover em grupo". */
const visitaAberta = ref(false)
const todosOsCards = computed(() =>
  (quadro.value?.colunas || []).flatMap(c => c.cards || []))
const carregando = ref(true)
const erro = ref('')
const abertas = ref({})
/* 🔵 15/12 (UX, itens 1, 6 e 14 de `docs/ux_apuracao_151226.md`), aprovados por ele.
   📏 O quadro da Operação media 5.763 px para 2 cards abertos, e mover passou de 1 s
   em 75 ocasiões numa semana.

   A COLUNA VAZIA É UMA FAIXA ESTREITA (nome na vertical e o zero). ⚠️ NÃO é a coluna
   fechada de antes: ela CONTINUA com corpo e com o alvo de soltar -- a regra dele de
   "sem as colunas, arrastar o card não vai para lugar algum" segue valendo. Ela alarga
   ao clicar no título e quando um card passa por cima; o que alargou no arrasto só
   volta quando o arrasto termina (voltar no meio faria o quadro pular sob o cursor). */
const alargadas = ref({})
const abertasNoArrasto = ref({})
function vazia(coluna) {
  return !coluna.total && !(coluna.cards || []).length
}
function estreita(coluna) {
  /* ⚠️ A PRIMEIRA coluna é a fila de trabalho (a azul): nunca vira faixa. Painel de uma
     coluna só, vazio no primeiro dia, ficaria reduzido a uma tira de 52 px. */
  if ((quadro.value?.colunas || [])[0] === coluna) return false
  return vazia(coluna) && !alargadas.value[coluna.chave] && !abertasNoArrasto.value[coluna.chave]
}

/* 🔵 15/12 (item 1): O CARD ANDA NA HORA. Devolve a função que o põe de volta, para a
   recusa e para a falha. 🚨 A verdade continua sendo o `carregar()` do fim: isto só tira
   a espera da frente de quem arrastou. Se o quadro já tiver sido recarregado, o "voltar"
   não acha o card e não faz nada -- vale o que o servidor mandou. */
function andarNaTela(card, paraColuna) {
  const colunas = quadro.value?.colunas || []
  const de = colunas.find((c) => (c.cards || []).includes(card))
  if (!de || !paraColuna || de === paraColuna) return () => {}
  const posicao = de.cards.indexOf(card)
  de.cards.splice(posicao, 1)
  de.total = Math.max(0, (de.total || 0) - 1)
  paraColuna.cards.unshift(card)
  paraColuna.total = (paraColuna.total || 0) + 1
  return () => {
    const i = paraColuna.cards.indexOf(card)
    if (i < 0) return
    paraColuna.cards.splice(i, 1)
    paraColuna.total = Math.max(0, (paraColuna.total || 0) - 1)
    de.cards.splice(Math.min(posicao, de.cards.length), 0, card)
    de.total = (de.total || 0) + 1
  }
}


/* 🔵 D9: o interruptor nasce LIGADO -- ver o comentário no `template`. */
const soAbertas = ref(true)
/* 🔵 30/11: as OUTRAS OS do compromisso, quando o link traz várias.
   A busca casa UM termo, então a tela nomeia as que ficaram de fora do
   filtro -- esconder que existem seria a tela mentir por omissão. */
const outrasDoLink = ref([])

/* Só o dia, sem hora: a data matriz é um corte de calendário. */
/* Só o dia e o mês, para caber no card. ⚠️ O ano entra quando for outro:
   "29/10" num card de 2025 seria ambíguo. */
function dataCurta(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  const mesmoAno = d.getFullYear() === new Date().getFullYear()
  return d.toLocaleDateString('pt-BR', mesmoAno
    ? { day: '2-digit', month: '2-digit' }
    : { day: '2-digit', month: '2-digit', year: 'numeric' })
}

function dia(iso) {
  if (!iso) return '—'
  const [a, m, d] = String(iso).split('-')
  return (d && m && a) ? `${d}/${m}/${a}` : iso
}

async function carregar() {
  carregando.value = true
  erro.value = ''
  try {
    const q = new URLSearchParams({
      so_abertas: soAbertas.value ? '1' : '0',
      ordem: ordem.value,
    })
    if (busca.value.trim()) q.set('busca', busca.value.trim())
    quadro.value = await api.get(`/api/paineis/operacao?${q}`)
    for (const coluna of quadro.value.colunas) {
      /* 🚨 TODA COLUNA NASCE ABERTA, e isto consertou o arrasto -- foi ELE
         quem achou: *"não é necessário ter card para que elas existam... Sem
         as colunas, arrastar o card do 17054 não vai para lugar algum"*.

         A coluna fechada **não tem corpo** (ver o `v-if` do `coluna__corpo`),
         então a única área dela era a tira do título, ~44 px. Com mover no ar,
         uma coluna sem corpo não é um detalhe de espaço: é **um destino que
         não existe**.

         ⚠️ Antes do Bloco D isto era aceitável -- o painel só lia, e colapsar
         a coluna vazia fazia as 17 caberem na tela. Quando mover entrou, a
         mesma linha virou defeito.

         ⚠️ E colapsar CONTINUA existindo, como escolha de quem usa: é o clique
         no título. O que saiu foi o automático por estar vazia.
         🚨 `!== false` para a escolha dela sobreviver ao `carregar()` -- senão
         toda atualização reabriria o que a pessoa fechou. */
      if (abertas.value[coluna.chave] === undefined) {
        abertas.value[coluna.chave] = true
      }
    }
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui ler o painel.'
  } finally {
    carregando.value = false
  }
}

function alternar(coluna) {
  /* 15/12: na coluna vazia o clique alarga e estreita a faixa; o corpo (o alvo de
     soltar) não some. Na que tem card, fecha e abre como sempre. */
  if (vazia(coluna)) {
    alargadas.value[coluna.chave] = !alargadas.value[coluna.chave]
    abertas.value[coluna.chave] = true
    return
  }
  abertas.value[coluna.chave] = !abertas.value[coluna.chave]
}

/* ============================================================================
   O CARD ABERTO — 🔵 *"ao clicar no card nao esta abrindo o proposto no mockup,
   esta direcionando para outra aba"*.
   ----------------------------------------------------------------------------
   🚨 ERA DEFEITO: o clique empurrava `/solicitacoes?solicitacao=<id>`, e desde
   a D8 a maioria dos cards vem do ERP e **nao tem solicitacao** -- `card.id` e
   nulo. Ele clicava e caia noutra tela, com uma consulta vazia.

   ⚠️ O QUE ESTE MODAL MOSTRA E SO O QUE JA EXISTE: a OS que o quadro ja trouxe
   e o log de passagens (`GET .../passagens`, do Bloco D). Os quatro resumos do
   mockup -- descricao, solucao tecnica, dados do chamado e agendamento -- sao
   o **Bloco E** e dependem de ler a OS ao vivo no ERP; o modal DIZ isso em vez
   de mostrar caixa vazia.
   ============================================================================ */
const cardAberto = ref(null)
const passagens = ref([])
const lendoPassagens = ref(false)

/* 🔵 OS QUATRO TEMAS DO MOCKUP — Descrição da OS, Solução técnica, Dados do
   chamado e Agendamento. Ele perguntou *"onde estão os temas do card, após
   clicar?"* e eu os havia deixado para depois, com um texto no modal dizendo
   que faltavam. Dizer o que falta é melhor que caixa vazia -- e não substitui
   o recurso.

   🚨 UMA CHAMADA POR CARD ABERTO: `descricao` e `solucaoTecnica` NÃO estão no
   cache, vêm ao vivo do ERP. Na montagem do quadro seriam 11 chamadas. */
const ficha = ref(null)
const lendoFicha = ref(false)
const erroDaFicha = ref('')

/* 🆕 10/12 (preventivo 5, dele): o aviso ao cliente vai falhar? — conferido
   ao abrir o card, ANTES de mover, contra a ficha que esta tela JÁ leu (a rota
   não vai ao Harmonit). Falha da conferência não aparece: ela só AJUDA, e não
   pode atrapalhar o card. E o "sem termo" do quadro, só se alguma etapa ligada
   EXIGE o termo. */
const avisoPrevisto = ref(null)
const verPorqueAviso = ref(false)
const etapasComTermo = ref([])
const porqueTermo = ref('')
async function conferirAviso(card, f) {
  avisoPrevisto.value = null
  verPorqueAviso.value = false
  try {
    /* GET: é LEITURA (os testes do mover contam os POSTs). */
    const q = new URLSearchParams({ numero_os: String(card.numero_ordem) })
    const teto = { cliente_telefone: 60, cliente_id: 40, cliente: 300, descricao: 5000, produto_descricao: 300 }
    for (const k of Object.keys(teto)) {
      if (f[k] != null && f[k] !== '') q.set(k, String(f[k]).slice(0, teto[k]))
    }
    const r = await api.get(`/api/paineis/operacao/aviso-previsto?${q}`)
    if (cardAberto.value && cardAberto.value.numero_ordem === card.numero_ordem) {
      avisoPrevisto.value = r && r.vai_falhar ? r : null
    }
  } catch { /* só ajuda; calado */ }
}
async function carregarEtapasComTermo() {
  try {
    const r = await api.get('/api/paineis/operacao/etapas-com-termo')
    etapasComTermo.value = r.etapas || []
    porqueTermo.value = r.porque || ''
  } catch { etapasComTermo.value = [] }
}
function semTermo(card) {
  return etapasComTermo.value.length > 0 && card.numero_ordem && !card.termo
}
const temaAberto = ref('descricao')

async function abrirCard(card) {
  /* 🔵 De onde o foco veio -- para ele voltar exatamente ali ao fechar. */
  guardarFoco()
  cardAberto.value = card
  focarCaixa(caixaDoCard)
  passagens.value = []
  ficha.value = null
  avisoPrevisto.value = null
  erroDaFicha.value = ''
  temaAberto.value = 'descricao'
  recado.value = ''
  erroDoRecado.value = ''
  if (!card.numero_ordem) return

  /* O checklist da etapa em que o card ESTÁ. ⚠️ Sem `await`: ele é do nosso
     banco e não pode fazer o card esperar as duas leituras que vão ao ERP. */
  carregarChecklist(card)

  lendoPassagens.value = true
  lendoFicha.value = true
  /* ⚠️ As duas leituras em paralelo: o log é nosso (rápido) e a ficha vai ao
     ERP. Em série, o log esperaria o Harmonit por nada. */
  const log = api.get(
    `/api/paineis/operacao/passagens?numero_os=${card.numero_ordem}`)
    .then((r) => { passagens.value = r.passagens || [] })
    /* ⚠️ Falha ao ler o log NÃO fecha o modal: o resto do card continua
       valendo, e a ausência é dita no próprio modal. */
    .catch(() => { passagens.value = [] })
    .finally(() => { lendoPassagens.value = false })

  const f = api.get(
    `/api/paineis/operacao/ficha?numero_os=${card.numero_ordem}`)
    .then((r) => { ficha.value = r; conferirAviso(card, r || {}) })
    .catch(async (e) => {
      /* 🚨 FICHA VAZIA SERIA PIOR QUE ERRO: ela é indistinguível de uma OS sem
         dados, e o operador concluiria que não há o que ver. */
      erroDaFicha.value = e instanceof ErroDeApi
        ? e.message : 'Não deu para ler a OS no Harmonit agora.'
      /* 🚨 MAS AS OBSERVACOES SAO NOSSAS, e nao podem sumir junto. Elas vinham
         de carona nesta ficha, que vai ao ERP -- entao uma falha do Harmonit
         fazia a tela dizer *"Nenhuma observacao ainda"* sobre recados que
         estao no nosso banco. A rota `/observacoes` existe para isto e nao
         depende da ponte. */
      try {
        const r = await api.get(
          `/api/paineis/operacao/observacoes?numero_os=${card.numero_ordem}`)
        ficha.value = { observacoes: r.observacoes || [], soNosso: true }
      } catch {
        /* ⚠️ Se nem o nosso banco responder, a ficha fica nula e o modal diz o
           erro da ponte -- que e a verdade disponivel. */
      }
    })
    .finally(() => { lendoFicha.value = false })

  await Promise.all([log, f])
}

/* ============================================================================
   BLOCO F, FASE 1 — prioridade (no ERP) e observacao (nossa)
   ----------------------------------------------------------------------------
   🚨 MUDAR A PRIORIDADE ESCREVE A OS INTEIRA no Harmonit, e o plano dele já
   avisava. Por isso a troca pede confirmação do servidor e o card recarrega.

   🚨 A OBSERVAÇÃO NÃO VAI PARA O ERP: 🔵 *"com autor e hora, no MoviZap. Não
   vai para a `solucaoTecnica`"* — aquele campo é da operação técnica, o cliente
   pode lê-lo num relatório, e escrever nele gravaria a OS inteira a cada
   recado. ⚠️ E NÃO SE EDITA: reescrever recado é reescrever a história que a
   operação leu.

   🔵 11/11: APAGAR passou a existir, por decisão dele -- *"Permitir excluir
   OBS's, porém manter os logs e somente owner pode visualizar o exlcuido"*.
   ⚠️ Apagar **não destrói o texto**: quem esconde é a leitura, no servidor, e a
   autoria dos dois lados (quem escreveu, quem apagou) fica visível para todos,
   que é o objetivo que ele nomeou -- *"rastreabilidade"*.
   ============================================================================ */
const recado = ref('')
const salvando = ref(false)
const erroDoRecado = ref('')

/* 🚨 A `salvarObservacao` VIVIA AQUI e saiu em 04/11, quando os recados
   ganharam modal próprio (área D). Quem salva agora é a
   `salvarRecadoComAnexo`, que faz o mesmo e ainda sobe o anexo. Deixá-la sem
   chamador seria código morto que parece vivo — a próxima pessoa mexeria nela
   sem efeito nenhum.
   ⚠️ As três regras dela continuam valendo, e estão lá: a lista volta DO
   SERVIDOR (autor e hora são dele), o recado não vai para a OS, e o contador
   do card fechado é recarregado depois. */

async function mudarPrioridade(novaId) {
  const c = cardAberto.value
  if (!c?.numero_ordem) return
  erroDoRecado.value = ''
  salvando.value = true
  try {
    const r = await api.post('/api/paineis/operacao/prioridade', {
      numero_os: c.numero_ordem,
      prioridade_id: novaId,
      /* 🚨 A trava de concorrência, como no mover. */
      prioridade_esperada: ficha.value?.prioridade ?? null,
    })
    if (!r.ok) {
      erroDoRecado.value = r.motivo || 'Não consegui mudar a prioridade.'
    } else if (ficha.value) {
      ficha.value.prioridade = r.para
      /* 🔵 A troca entra como observação do sistema, com autor. */
      ficha.value.observacoes = await api
        .get(`/api/paineis/operacao/ficha?numero_os=${c.numero_ordem}`)
        .then((f) => f.observacoes || [])
        .catch(() => ficha.value.observacoes)
    }
    await carregar()
  } catch (e) {
    erroDoRecado.value = e instanceof ErroDeApi
      ? e.message : 'Não consegui mudar a prioridade.'
  } finally {
    salvando.value = false
  }
}

/* 🔵 O Agendamento *"nasce desabilitado e acende em Serviço Agendado"*. */
const SITUACAO_AGENDADO = 1316

const temas = computed(() => {
  const f = ficha.value
  const c = cardAberto.value
  if (!c) return []
  return [
    {
      chave: 'descricao',
      titulo: 'Descrição da OS',
      resumo: f ? (f.descricao || 'sem descrição escrita') : '…',
      texto: f?.descricao || null,
      vazio: !!f && !f.descricao,
      ligado: true,
    },
    {
      chave: 'solucao',
      titulo: 'Solução técnica',
      resumo: f ? (f.solucao_tecnica || 'sem solução técnica escrita') : '…',
      texto: f?.solucao_tecnica || null,
      vazio: !!f && !f.solucao_tecnica,
      ligado: true,
    },
    {
      chave: 'chamado',
      titulo: 'Dados do chamado',
      resumo: f
        ? (f.chamado
            ? `${f.chamado.formulario} · ${f.chamado.respostas.length} campos`
              + (f.chamado.anexos ? ` · ${f.chamado.anexos} anexo(s)` : '')
            : 'esta OS não veio de formulário')
        : '…',
      respostas: f?.chamado?.respostas || [],
      vazio: !!f && !f.chamado,
      ligado: true,
    },
    {
      chave: 'agendamento',
      titulo: 'Agendamento',
      /* 🔵 Acende em "Serviço Agendado", e DIZ por que está apagado. */
      ligado: c.situacao_id === SITUACAO_AGENDADO || !!f?.tem_agendamento,
      resumo: f
        ? (f.tem_agendamento
            ? `${f.agendamentos.length} compromisso(s)`
            : 'só a partir de "Serviço Agendado"')
        : '…',
      agendamentos: f?.agendamentos || [],
      vazio: !!f && !f.tem_agendamento,
    },
  ]
})

function fecharCard() {
  cardAberto.value = null
  passagens.value = []
  devolverFoco()
}

function nomeDaSituacao(sid) {
  const c = (quadro.value?.colunas || []).find((x) => x.situacao_id === sid)
  /* 🚨 Situacao fora das 17 mostra o NUMERO CRU, nunca um rotulo inventado --
     e a regua do grid do FPSL. */
  /* ⚠️ "situação nunca lida" e não só "nunca lida": a pílula do card aparece
     sozinha, e fora de contexto "nunca lida" não diz nunca lida O QUE. A trava
     pegou isto. */
  return c ? c.titulo
           : (sid === null ? 'situação nunca lida' : `situação ${sid}`)
}

function verNaFRM(card) {
  /* A ficha completa do chamado é da `FRM_1.1`. ⚠️ Só existe quando o card
     veio de formulário -- o botão nem aparece nos outros. */
  router.push({ path: '/solicitacoes', query: { solicitacao: card.id } })
}


function quando(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
}

/* ============================================================================
   MOVER O CARD — Bloco D. 🔵 Dele: *"O card pode ser por arrastar"*.
   ----------------------------------------------------------------------------
   🚨 A ORDEM É LIVRE: *"que tal de caminho proibido é esse??"*. Não há mapa de
   transições aqui, nem no servidor, nem no Harmonit.

   🚨 A TRAVA DE CONCORRÊNCIA VAI NO PEDIDO: `situacao_esperada` é a situação
   que ESTE card carregava. Se o ERP já estiver em outra, o servidor recusa e a
   tela recarrega -- em vez de escrever por cima do que outra pessoa fez.

   ⚠️ E O CARD VOLTA SOZINHO quando a escrita falha: o movimento na tela é
   otimista (o card pula de coluna na hora), e o `catch` recarrega o quadro.
   Card que fica na coluna nova com a OS na antiga é a tela mentindo.
   ============================================================================ */
/* ---- O checklist da etapa (04/11) ---------------------------------------
   🔵 *"são itens que vão ficar em um botão dentro do card, como mapa para o
   operador saber o que fazer"*, com **modelo fixo + o operador pode
   acrescentar**.

   🚨 NADA DAQUI VAI PARA A OS. Ao sair da etapa, o servidor transforma o
   checklist em OBSERVAÇÃO do card -- decisão dele, porque gravar na
   `solucaoTecnica` exigiria reescrever a OS inteira no Harmonit. */
/* ---- O aviso ao ENTRAR na etapa (Área B, 04/11) -------------------------
   🔵 Palavras dele: *"ao mover 1 ticket para etapa, ele da o aviso e clica
   'Ok', se mover outro card, não há necessidade de avisar por 10min"*.

   Então o aviso é por ETAPA, não por card: confirmado uma vez, aquela etapa
   fica em silêncio por 10 minutos.

   🚨 O AVISO É DEPOIS DO MOVER, NUNCA ANTES. Ele não pode atrasar nem
   bloquear a escrita no ERP -- o arrasto já grava a situação, e um diálogo no
   meio faria o card parecer travado.

   ⚠️ O silêncio vive no `localStorage`, como os grupos do menu. Ele pode vir
   vazio (janela anônima, dados limpos) ou estourar: tudo em `try/catch`, e sem
   ele o aviso só aparece de novo -- nunca quebra o mover. */
/* ---- Os recados em MODAL (área D, 04/11) --------------------------------
   🔵 *"Card OBS anexos, texto, format conve -- exibir em modal"*. A observação
   era uma seção espremida dentro do card aberto; agora tem modal próprio, em
   bolhas, e aceita arquivo. */
const recadosAbertos = ref(false)
const anexoEscolhido = ref(null)
const enviandoRecado = ref(false)

function abrirRecados() {
  guardarFoco()
  recadosAbertos.value = true
  focarCaixa(caixaDosRecados)
}
function fecharRecados() {
  recadosAbertos.value = false
  anexoEscolhido.value = null
  devolverFoco()
}

function escolherAnexo(evento) {
  anexoEscolhido.value = evento.target.files?.[0] || null
}

/* 🔵 13/11, DELE: *"Arrastar arquivos como Anexo"*.

   ⚠️ AQUI É UM ARQUIVO SÓ, e não uma fila como na conversa: a observação sobe
   um anexo por recado (`subirAnexo`). Arrastar dois substitui pelo primeiro e
   a tela diz qual ficou -- inventar fila aqui mudaria a regra do recado, que é
   dele.
   🚨 SOLTAR NÃO ENVIA: o arquivo só fica ESCOLHIDO, com o nome à vista, e o
   recado continua indo pelo botão. */
const arrastandoAnexo = ref(0)

function temArquivoNoArraste(evento) {
  return Array.from(evento.dataTransfer?.types || []).includes('Files')
}

function aoArrastarEntrarAnexo(evento) {
  if (!temArquivoNoArraste(evento)) return
  evento.preventDefault()
  arrastandoAnexo.value += 1
}

function aoArrastarSobreAnexo(evento) {
  if (!temArquivoNoArraste(evento)) return
  /* Sem isto o navegador abre o arquivo na aba e o painel some. */
  evento.preventDefault()
  if (evento.dataTransfer) evento.dataTransfer.dropEffect = 'copy'
}

function aoArrastarSairAnexo() {
  if (arrastandoAnexo.value > 0) arrastandoAnexo.value -= 1
}

function aoSoltarAnexo(evento) {
  evento.preventDefault()
  arrastandoAnexo.value = 0
  const arquivo = evento.dataTransfer?.files?.[0]
  if (arquivo) anexoEscolhido.value = arquivo
}

async function subirAnexo(observacaoId, arquivo) {
  /* ⚠️ `fetch` cru, não `api.post`: arquivo vai por `FormData`, e o navegador
     precisa montar o `Content-Type` com o boundary. Definir o cabeçalho aqui
     quebraria o upload em silêncio — a Caixa já documenta isso. */
  const forma = new FormData()
  forma.append('arquivo', arquivo)
  const r = await fetch(
    `/api/paineis/operacao/observacao/${observacaoId}/anexo`,
    { method: 'POST',
      headers: { Authorization: `Bearer ${localStorage.getItem('movizap.token')}` },
      body: forma })
  const texto = await r.text()
  let corpo = null
  try { corpo = JSON.parse(texto) } catch { corpo = null }
  if (!r.ok) throw new Error((corpo && corpo.detail) || `Falha no anexo (${r.status}).`)
  return corpo
}

async function salvarRecadoComAnexo() {
  if (!cardAberto.value) return
  const texto = recado.value.trim()
  const arquivo = anexoEscolhido.value
  if (!texto && !arquivo) return
  enviandoRecado.value = true
  erroDoRecado.value = ''
  try {
    /* ⚠️ O anexo pende de um recado, então o recado vem primeiro. Sem texto,
       um é inventado com o nome do arquivo: anexo solto não se explica sozinho
       daqui a três meses. */
    const r = await api.post('/api/paineis/operacao/observacao', {
      numero_os: cardAberto.value.numero_ordem,
      texto: texto || `(anexo) ${arquivo.name}`,
    })
    const nova = (r.observacoes || [])[0]
    if (arquivo && nova) await subirAnexo(nova.id, arquivo)
    recado.value = ''
    anexoEscolhido.value = null
    /* 🚨 Relê do servidor — a lista com anexos vem da ficha, nunca remendada
       aqui. */
    await abrirCard(cardAberto.value)
    await carregar()
  } catch (e) {
    erroDoRecado.value = e?.message || 'Não consegui salvar o recado.'
  } finally {
    enviandoRecado.value = false
  }
}

const SILENCIO_MS = 10 * 60 * 1000
const avisoDaEtapa = ref(null)

function chaveDoAviso(situacaoId) {
  return `painel_aviso_etapa_${situacaoId}`
}

function avisoEstaSilenciado(situacaoId) {
  try {
    const quando = Number(localStorage.getItem(chaveDoAviso(situacaoId)) || 0)
    return Number.isFinite(quando) && (Date.now() - quando) < SILENCIO_MS
  } catch {
    return false      // sem localStorage, avisa — é o lado seguro
  }
}

function talvezAvisarDaEtapa(situacaoId) {
  const coluna = (quadro.value?.colunas || []).find(
    (c) => c.situacao_id === situacaoId)
  /* Só avisa onde HÁ checklist: `tem_checklist` vem do servidor por card, e
     aqui basta um card da coluna para saber que a etapa tem lista. */
  const temLista = (coluna?.cards || []).some((c) => c.tem_checklist)
  if (!temLista || avisoEstaSilenciado(situacaoId)) return
  guardarFoco()
  avisoDaEtapa.value = { situacao_id: situacaoId, titulo: coluna?.titulo || '' }
  focarCaixa(caixaDoAviso)
}

function fecharAvisoDaEtapa() {
  const id = avisoDaEtapa.value?.situacao_id
  avisoDaEtapa.value = null
  devolverFoco()
  if (!id) return
  try {
    localStorage.setItem(chaveDoAviso(id), String(Date.now()))
  } catch { /* sem localStorage o aviso volta na próxima — e tudo bem */ }
}

/* ---- A CAIXA DO AVISO AO CLIENTE (17/11) ---------------------------------
   🔵 Dele: *"quando o card for movido e houver disparo de mensagens perguntar
   em caixa de diálogo (se tiver ligado o interruptor) 'Deseja enviar aviso ao
   cliente?' Se Sim = abre a mensagem que será enviada e permite edição rápida
   dela e o botão enviar envia (...) Se clicar não, não envia nada."*

   🚨 ISTO INVERTE, COM AUTORIZAÇÃO, O *"sairá automaticamente"* DE 11/11. O
   interruptor da `CFG_16.1` passa a significar **"pergunta"**, não **"manda"**,
   e com isso volta a régua da Área F de 04/11: confirmar antes de cada envio.

   🚨 A CAIXA VEM DEPOIS DO MOVER, NUNCA ANTES -- a mesma régua do aviso de
   etapa logo acima. O card já mudou de situação no ERP quando ela abre; pedir
   confirmação antes faria o arrasto parecer travado, e ofereceria avisar de um
   fato que ainda não aconteceu.

   🚨 DOIS PASSOS, porque ele pediu dois: primeiro a pergunta, e só quem
   responde "Sim" vê a mensagem. Mostrar o texto já na pergunta tiraria o
   sentido do "Não" -- quem só quer fechar não precisa ler nada.

   ⚠️ FECHAR SEM RESPONDER NÃO ENVIA E NÃO REGISTRA. O servidor só decide no
   POST: sem clique, a passagem fica sem decisão, e "sem decisão" é
   exatamente "ninguém foi avisado". O que NÃO acontece é o card afirmar que
   alguém escolheu -- porque não escolheu. */
const disparoAberto = ref(null)       // { passagem_id, texto, telefone, ... }
/* ---- D2: O MOTIVO DE NÃO TER ENVIADO, NA TELA (04/12) ----------------
   🔵 Dele: *"se der erro, avisar no painel para operador o motivo em caiax de
   dialogo e informar que não foi enviado seria o ideal"* e *"se faltar o + ou
   ddi ou ddd ou digitos, informar na caixa para que o operador possa corrigilo
   ou enviar a mao"*.

   🚨 O SERVIDOR JÁ DIZIA O MOTIVO E A TELA NUNCA LIA. São sete casos --
   desligado, sem canal, não li a OS, sem telefone, número ilegível, mensagem
   vazia, chave sem valor -- e em todos o operador movia o card e não via nada.
   `M12` em silêncio: nem o aviso saía, nem ele ficava sabendo. */
const naoEnviei = ref(null)   // { motivo, numero_bruto, chaves, os }
const textoDoDisparo = ref('')
const enviandoDisparo = ref(false)
const erroDoDisparo = ref('')
const caixaDoDisparo = ref(null)

const TETO_DO_DISPARO = 2000          // o mesmo do servidor (`disparo_etapa`)

function abrirDisparo(disparo) {
  guardarFoco()
  disparoAberto.value = disparo
  textoDoDisparo.value = disparo.texto || ''
  erroDoDisparo.value = ''
  focarCaixa(caixaDoDisparo)
}

const caixaDoNaoEnviei = ref(null)

function fecharNaoEnviei() {
  if (contagemTentar) { clearInterval(contagemTentar); contagemTentar = null }
  naoEnviei.value = null
  devolverFoco()
}

/* 🆕 10/12 (preventivo 2, dele): *"respeitando tempos e com limites seguros de
   tentativas, e então avisar-me"*. O servidor conta as tentativas e a espera
   POR MOVIMENTO; aqui só se mostra a contagem e se obedece. Se o FPSL voltou,
   a caixa vira a PERGUNTA de sempre (o operador decide enviar). */
let contagemTentar = null
function contarEspera(segundos) {
  if (contagemTentar) clearInterval(contagemTentar)
  if (!naoEnviei.value) return
  naoEnviei.value.espera_s = segundos
  if (segundos <= 0) return
  contagemTentar = setInterval(() => {
    if (!naoEnviei.value || naoEnviei.value.espera_s <= 1) {
      if (naoEnviei.value) naoEnviei.value.espera_s = 0
      clearInterval(contagemTentar); contagemTentar = null
      return
    }
    naoEnviei.value.espera_s -= 1
  }, 1000)
}

async function tentarDeNovo() {
  const n = naoEnviei.value
  if (!n || !n.passagem_id || n.tentando || n.espera_s > 0 || n.restam <= 0) return
  n.tentando = true
  try {
    const r = await api.post('/api/paineis/operacao/disparo/tentar-de-novo',
                             { passagem_id: n.passagem_id })
    if (r.pergunta) {
      const titulo = n.titulo
      fecharNaoEnviei()
      abrirDisparo({ passagem_id: r.passagem_id, texto: r.texto || '',
                     telefone: r.telefone || '', destinatario: r.destinatario || '',
                     titulo, avisos: r.avisos || [] })
      return
    }
    if (!naoEnviei.value) return
    Object.assign(naoEnviei.value, {
      motivo: r.motivo || n.motivo, como: r.como || n.como,
      quem: r.quem_resolve || n.quem, causa: r.causa || n.causa,
      porque: r.porque || n.porque, restam: r.restam ?? n.restam,
      iago_avisado: Boolean(r.iago_avisado) || n.iago_avisado,
    })
    contarEspera(r.espera_s || 0)
  } catch (e) {
    if (naoEnviei.value) {
      naoEnviei.value.como = e instanceof ErroDeApi ? e.message : 'Não consegui tentar de novo.'
    }
  } finally {
    if (naoEnviei.value) naoEnviei.value.tentando = false
  }
}

function fecharDisparo() {
  disparoAberto.value = null
  textoDoDisparo.value = ''
  erroDoDisparo.value = ''
  devolverFoco()
}

/* 🚨 O NÚMERO NÃO VIAJA DAQUI. Só `passagem_id`, `enviar` e o texto: quem
   decide para quem a mensagem vai é o servidor, derivando da OS. É o que
   garante o *"por enquanto somente cliente"* sem depender desta tela. */
async function responderDisparo(enviar) {
  if (!disparoAberto.value) return
  enviandoDisparo.value = true
  erroDoDisparo.value = ''
  try {
    const r = await api.post('/api/paineis/operacao/disparo', {
      passagem_id: disparoAberto.value.passagem_id,
      enviar,
      texto: enviar ? textoDoDisparo.value : '',
    })
    /* ⚠️ `enviou: false` com motivo NÃO é erro de tela: o servidor soltou a
       reserva e o operador pode tentar de novo. Fechar aqui esconderia o
       motivo justo de quem precisa decidir se tenta. */
    if (enviar && !r.enviou) {
      /* 🆕 10/12: o motivo, quem resolve e se o Iago já foi avisado. */
      erroDoDisparo.value = [
        r.motivo || 'Não consegui enviar.',
        r.como ? `${r.quem_resolve === 'iago' ? 'Precisa do Iago.' : 'Você pode resolver.'} ${r.como}` : '',
        r.iago_avisado ? 'O Iago já recebeu este aviso pelo WhatsApp.' : '',
      ].filter(Boolean).join(' — ')
      return
    }
    fecharDisparo()
    await carregar()
  } catch (e) {
    erroDoDisparo.value = e instanceof ErroDeApi
      ? e.message : 'Não consegui registrar esta decisão.'
  } finally {
    enviandoDisparo.value = false
  }
}

const checklist = ref([])
const carregandoCheck = ref(false)
const erroDoCheck = ref('')
const itemNovo = ref('')

const feitosDoCheck = computed(
  () => checklist.value.filter((i) => i.feito).length)

async function carregarChecklist(card) {
  checklist.value = []
  erroDoCheck.value = ''
  if (!card?.numero_ordem || !card?.situacao_id) return
  carregandoCheck.value = true
  try {
    /* 🔵 03/12: o PROBLEMA vai junto — é o escopo do checklist (migração 128).
       🚨 Sem ele o card do ressarcimento abriria SEM os 4 itens dele, porque o
       servidor só manda os itens sem escopo quando não sabe o problema. E o
       campo `problema` chega no card desde a mesma data: ele já vinha da ponte
       e era descartado. ⚠️ Nulo é legítimo (OS sem problema cadastrado), e aí
       o parâmetro não vai — o servidor trata a ausência, não um `undefined`
       dentro da URL. */
    const escopo = card.problema ? `&problema_id=${card.problema}` : ''
    const r = await api.get('/api/paineis/operacao/checklist'
      + `?numero_os=${card.numero_ordem}&situacao_id=${card.situacao_id}`
      + escopo)
    checklist.value = r.itens || []
  } catch (e) {
    erroDoCheck.value = e?.message || 'Não deu para ler o checklist.'
  } finally {
    carregandoCheck.value = false
  }
}

async function marcarItem(item) {
  erroDoCheck.value = ''
  try {
    /* ⚠️ A lista vem DO SERVIDOR depois de marcar -- nunca se remenda a tela
       com o que ela achava que ia acontecer. É a régua da observação. */
    const r = await api.put(`/api/paineis/operacao/checklist/item/${item.id}`,
                            { feito: !item.feito })
    checklist.value = r.itens || []
    await carregar()          // o selo do card fechado muda junto
  } catch (e) {
    erroDoCheck.value = e?.message || 'Não consegui marcar.'
  }
}

async function acrescentarItem() {
  const texto = itemNovo.value.trim()
  if (!texto || !cardAberto.value) return
  erroDoCheck.value = ''
  try {
    const r = await api.post('/api/paineis/operacao/checklist/item', {
      numero_os: cardAberto.value.numero_ordem,
      situacao_id: cardAberto.value.situacao_id,
      texto,
    })
    checklist.value = r.itens || []
    itemNovo.value = ''
    await carregar()
  } catch (e) {
    erroDoCheck.value = e?.message || 'Não consegui acrescentar.'
  }
}

async function removerItem(item) {
  erroDoCheck.value = ''
  try {
    const r = await api.del(`/api/paineis/operacao/checklist/item/${item.id}`)
    checklist.value = r.itens || []
    await carregar()
  } catch (e) {
    erroDoCheck.value = e?.message || 'Não consegui remover.'
  }
}

/* 🔵 06/11: o elemento do quadro, que os dois controles de rolagem
   precisam. ⚠️ Vem por `ref` do template e NAO por `querySelector`: o
   quadro nasce dentro de um `v-if`, e um seletor rodaria antes de ele
   existir. */
const rolo = ref(null)
const arrastando = ref(null)
/* 🚨 NULO É "NINGUÉM ESTÁ SENDO MOVIDO", E NÃO UM CARD.
   Todo card de chamado tem `numero_ordem` nulo (o backend manda assim, de
   propósito), então comparar `movendo === card.numero_ordem` sem conferir o
   nulo dava `null === null` -- e a coluna `Chamados` inteira nascia com
   `.card--movendo`, que é `opacity: .55` MAIS `pointer-events: none`: o card
   parecia arquivado e não aceitava clique nenhum.
   ⚠️ Quem compara com isto confere o nulo primeiro, sempre. */
const movendo = ref(null)
const erroDeMover = ref('')
/* 🔵 O mover otimista (18/11): o card andou e a OS ainda não confirmou. ⚠️ NÃO
   é erro, e por isso não entra no `erroDeMover`: o operador fez a coisa certa,
   o card está onde ele pôs, e a fila insiste sozinha. Chamar de erro faria ele
   tentar de novo -- o *"só cansa a req"* dele. */
const avisoDeMover = ref('')

/* 🔵 A TRAVA DE 1 MINUTO (18/11). ⚠️ A guarda de verdade está no servidor
   (`passagem.mover`); isto aqui é a contagem que a tela mostra, porque botão
   que para de funcionar sem dizer nada é tela que mente (`M12`).

   🚨 `agora` É UM TIQUE DE 1 SEGUNDO, e sem ele a contagem ficaria congelada
   no valor do último `carregar()`: Vue só recalcula um `computed` quando uma
   dependência REATIVA muda, e `Date.now()` não é reativo. Um contador parado
   em "espere 43s" por minutos seria pior que nenhum. */
const SEGUNDOS_ENTRE_PASSAGENS = 60
const agora = ref(Date.now())
let relogio = null

function segundosDeEspera(card) {
  /* `etapa_desde` é a última passagem desta OS -- o mesmo dado que o card já
     usava para o tempo na etapa. ⚠️ Nulo quer dizer "nunca movida por aqui",
     e aí não há nada assentando. */
  if (!card || !card.etapa_desde) return 0
  const desde = new Date(card.etapa_desde).getTime()
  if (!Number.isFinite(desde)) return 0
  const passou = Math.floor((agora.value - desde) / 1000)
  if (passou < 0 || passou >= SEGUNDOS_ENTRE_PASSAGENS) return 0
  return SEGUNDOS_ENTRE_PASSAGENS - passou
}

function tituloDaPendencia(card) {
  /* 🚨 O MOTIVO POR EXTENSO no `title`, que é a pendência 4 dele: *"os motivos
     de recusa deve aparecer descritos ao inves de erro generico, para que me
     tragam o problema ja cientes"*. */
  const partes = ['O card já está nesta coluna, e a OS no Harmonit ainda não '
                  + 'confirmou. A escrita está na fila e insiste sozinha.']
  if (card.situacao_do_erp) {
    partes.push('A OS ainda diz: ' + card.situacao_do_erp + '.')
  }
  if (card.pendente_erro) partes.push('Último retorno: ' + card.pendente_erro)
  return partes.join(' ')
}

/* 🚨 A MARCA DE TEMPO QUE SEPARA CLIQUE DE ARRASTO, e era A causa de o
   arrasto "não funcionar": o `.card__abrir` tem `@click`, e todo arrasto
   começa curto -- o navegador entrega o início como CLIQUE. O modal abria no
   meio do gesto, cobria a tela, e o arrasto morria. Quem arrastava via o card
   abrir e concluía que arrastar não funciona.

   ⚠️ Nenhum teste meu podia pegar: `trigger('dragstart')` e `trigger('click')`
   são eventos separados e sintéticos; a competição entre os dois só existe no
   navegador de verdade. */
let arrastouAgora = 0

const colunaAlvo = ref(null)

function comecarArrasto(card, evento) {
  if (!quadro.value?.pode_mover) return
  arrastando.value = card
  arrastouAgora = Date.now()
  /* ⚠️ `move` e não `copy`: o cursor tem de dizer que isto MOVE. */
  if (evento.dataTransfer) {
    evento.dataTransfer.effectAllowed = 'move'
    /* Alguns navegadores exigem algum dado para iniciar o arrasto. */
    evento.dataTransfer.setData('text/plain', String(card.numero_ordem || ''))
  }
}

function terminarArrasto() {
  arrastando.value = null
  colunaAlvo.value = null
  abertasNoArrasto.value = {}
  /* ⚠️ A marca sobrevive ao `dragend` por um instante, porque o clique que o
     navegador gera chega DEPOIS. */
  arrastouAgora = Date.now()
}

/* O clique desiste se um arrasto acabou de acontecer. */
function cliqueNoCard(card) {
  if (Date.now() - arrastouAgora < 400) return
  /* 🔵 05/11: o card de CHAMADO abre outra ficha -- ele nao tem OS, entao
     nao ha o que ler no ERP.
     🚨 A PERGUNTA PASSOU A SER `numero_ordem`, E NAO `origem`, EM 18/11. O
     `origem` deixou de dizer "chamado" para card de OS em etapa nossa (ele
     achou que a tela afirmava que os cards do Financeiro nao eram OS, e
     estava certo), mas QUEM ABRE QUAL FICHA nao muda com o rotulo: quem
     decide e `numero_ordem`, que e nulo em toda etapa NOSSA.
     ⚠️ E ele e nulo de proposito: e a mesma guarda que mantem o card sem
     arrasto para o ERP. Trocar o rotulo sem trocar a guarda era a regra
     deste conserto -- se eu tivesse deixado isto em `origem`, o card de
     *Servico Realizado* (etapa 2322, que TEM OS) passaria a abrir a ficha
     do ERP e perderia os campos do chamado. */
  if (!card.numero_ordem) return abrirChamado(card)
  abrirCard(card)
}

/* ============================================================================
   O CARD DE CHAMADO ABERTO (05/11)
   ----------------------------------------------------------------------------
   🚨 O DIALOGO INTEIRO MORA NO `DialogoDeChamado.vue`, e aqui fica so o
   que e da TELA: qual card esta aberto, e o foco. As abas de Pos-venda abrem
   o mesmo componente, e por isso ele nao podia ficar aqui dentro.
   ============================================================================ */
const chamadoAberto = ref(null)

function abrirChamado(card) {
  guardarFoco()
  chamadoAberto.value = card
}

function fecharChamado() {
  chamadoAberto.value = null
  devolverFoco()
}

/* 🚨 O RETORNO VISUAL: a coluna acende quando o card passa por cima. Sem isto
   não há como saber se o alvo aceita o solto -- e era justamente a informação
   que faltava para dizer ONDE o gesto quebrava. */
function sobreAColuna(coluna) {
  if (!arrastando.value) return
  colunaAlvo.value = coluna.chave
  if (vazia(coluna)) abertasNoArrasto.value[coluna.chave] = true
}

function saiuDaColuna(coluna) {
  if (colunaAlvo.value === coluna.chave) colunaAlvo.value = null
}

async function soltarNaColuna(coluna) {
  const card = arrastando.value
  arrastando.value = null
  colunaAlvo.value = null
  abertasNoArrasto.value = {}
  /* ⚠️ Marca o arrasto também no solto: o clique sintético que alguns
     navegadores geram depois do `drop` abriria o card por cima. */
  arrastouAgora = Date.now()
  if (!card || !quadro.value?.pode_mover) return
  /* 🚨 A GUARDA DOS DOIS MUNDOS, e ela nasce com a coluna `Chamados`: as 17
     colunas sao situacoes da OS no Harmonit, e a `Chamados` e etapa NOSSA.
     Sem isto, soltar um card de OS na `Chamados` chamaria
     `mover(card, null)` -- a rota recusa com 422, entao falharia no lado
     seguro, mas com erro feio e sem dizer por que. */
  /* 🔵 11/11: A EXCEÇÃO É NOMEADA, e não um afrouxamento da guarda. A
     `Serviço Realizado` é etapa NOSSA que aceita card COM OS -- é o único
     lugar do sistema que atravessa os dois mundos, e ele a pediu justamente
     para auditar o card antes de finalizar.
     🚨 A guarda continua recusando a `Chamados`, que é de chamado SEM OS. */
  if (!coluna.situacao_id && card.numero_ordem) {
    if (!coluna.etapa_id) return
    if (coluna.titulo === 'Chamados') {
      erroDeMover.value = 'Esta OS não entra em Chamados: a coluna é de '
        + 'chamados que ainda não viraram OS.'
      return
    }
    await pousarNaEtapaNossa(card, coluna)
    return
  }
  if (!coluna.situacao_id && !card.solicitacao_id) {
    erroDeMover.value = 'Esta OS não entra em Chamados: a coluna é de '
      + 'chamados que ainda não viraram OS.'
    return
  }
  if (coluna.situacao_id && card.solicitacao_id && !card.numero_ordem) {
    erroDeMover.value = 'Este chamado ainda não é uma OS. Use o Finalizar '
      + 'Chamado para marcar que ele virou OS.'
    return
  }
  /* Soltar na própria coluna não é movimento. */
  if (card.situacao_id === coluna.situacao_id) return
  await mover(card, coluna.situacao_id)
}

/* 🔵 11/11: pousar a OS numa etapa NOSSA. 🚨 ROTA SEPARADA da `/mover`, de
   propósito: a `/mover` grava `situacaoId` no ERP, e esta **não escreve no
   Harmonit** -- a OS fica em 1316 e o card passa a morar aqui. Duas rotas é o
   que impede o caminho errado. */
async function pousarNaEtapaNossa(card, coluna) {
  erroDeMover.value = ''
  movendo.value = card.numero_ordem
  const voltar = andarNaTela(card, coluna)
  try {
    const r = await api.post('/api/paineis/operacao/etapa-nossa', {
      numero_os: card.numero_ordem,
      etapa_id: coluna.etapa_id,
    })
    /* 🚨 Recusa que chega SEM erro (o caso do `ok` de 10/12) também desfaz. */
    if (r && r.ok === false) {
      voltar()
      erroDeMover.value = r.motivo || 'Não consegui pôr esta OS nesta etapa.'
    }
  } catch (e) {
    voltar()
    erroDeMover.value = e instanceof ErroDeApi
      ? e.message : 'Não consegui pôr esta OS nesta etapa.'
  } finally {
    movendo.value = null
    await carregar()
  }
}

/* 🚨 08/12: A LISTA DO CARD ABERTO PASSA PELA MESMA GUARDA DO ARRASTO. Ela
   oferecia as colunas que sao etapas NOSSAS (`situacao_id` nulo) como se
   fossem situacoes do ERP: a opcao sem `value` devolvia o TITULO, o
   `Number(...)` virava `NaN`, o JSON levava `null` e a `/mover` recusava com
   422 -- os tres 422 de 07 e 08/12, em 9-14 ms, sem nunca falar com o
   Harmonit. Agora a etapa nossa vem como `etapa:<id>` e vai pela rota dela,
   como no `soltarNaColuna`; e a `Chamados` nem aparece para card de OS. */
function opcoesDeMover() {
  return (quadro.value?.colunas || [])
    .filter(c => c.situacao_id || (c.etapa_id && c.titulo !== 'Chamados'))
    .map(c => ({ chave: c.chave, titulo: c.titulo,
                 valor: c.situacao_id ? String(c.situacao_id) : `etapa:${c.etapa_id}` }))
}

async function moverDoModal(escolha) {
  const card = cardAberto.value
  if (!card) return
  const bruto = String(escolha ?? '')
  if (bruto.startsWith('etapa:')) {
    const etapaId = Number(bruto.slice('etapa:'.length))
    const coluna = (quadro.value?.colunas || []).find(c => c.etapa_id === etapaId)
    if (!coluna) return
    await pousarNaEtapaNossa(card, coluna)
    fecharCard()
    return
  }
  const paraSituacao = Number(bruto)
  /* Valor que nao e situacao nao vai para a rota: seria o 422 de volta. */
  if (!Number.isInteger(paraSituacao) || paraSituacao <= 0) return
  await mover(card, paraSituacao)
  /* 🚨 FECHA O MODAL depois de mover: o `carregar()` reconstroi os cards, e o
     `cardAberto` ficaria apontando para um retrato velho -- com a situacao
     antiga escrita na tela. */
  fecharCard()
}

async function mover(card, paraSituacao) {
  erroDeMover.value = ''
  avisoDeMover.value = ''
  movendo.value = card.numero_ordem
  /* 🔵 17/11: o que o servidor preparou para perguntar, se preparou. Fica numa
     variável porque a caixa só abre no fim, depois do `carregar()`: aberta
     antes, ela ficaria na frente de um quadro que ainda vai se redesenhar. */
  let aPerguntar = null
  /* 🔵 15/12 (item 1): o card já aparece na coluna nova, com a marca "gravando".
     ⚠️ `situacao_esperada` continua sendo a de ANTES: o `card.situacao_id` não é
     mexido aqui, só a coluna em que o card está desenhado. */
  const voltar = andarNaTela(card, (quadro.value?.colunas || []).find(
    (c) => c.situacao_id != null && c.situacao_id === paraSituacao))
  try {
    const r = await api.post('/api/paineis/operacao/mover', {
      numero_os: card.numero_ordem,
      para_situacao: paraSituacao,
      /* 🚨 A trava de concorrência -- ver o comentário do bloco. */
      situacao_esperada: card.situacao_id,
    })
    if (!r.ok) {
      /* 🚨 NUNCA fica como movido o que o servidor recusou: volta ANTES do aviso. */
      voltar()
      erroDeMover.value = r.motivo || 'Não consegui mover este card.'
    } else {
    if (r.pendente) {
      /* 🚨 O CARD ANDOU E A OS NÃO MUDOU — e isso TEM de aparecer. 🔵 É o
         mover otimista que ele pediu em 18/11, e o selo no card é o que
         impede a tela de mentir (`M12`).

         ⚠️ `avisoDeMover`, NÃO `erroDeMover`: não é erro. O operador fez a
         coisa certa, o card está onde ele pôs, e a escrita está na fila -- ela
         insiste sozinha. Chamar isso de erro faria ele tentar de novo, que é o
         *"só cansa a req"* dele. */
      avisoDeMover.value = r.motivo
        || 'O card andou. A escrita na OS ficou na fila.'
    }
    /* ---- D3: O BURACO QUE A ERIKA RELATOU ------------------------------
       🚨 ERA `else if` DEPOIS DO `pendente`, E ISSO ENGOLIA O DISPARO.
       Quando a escrita no ERP ia para a fila (o mover otimista de 18/11),
       `r.disparo` NUNCA era olhado: nenhuma caixa, nenhum envio, nenhum
       motivo. É exatamente o *"disparo agendamento ao entrar em agendar não
       funciona"* dela -- e o relato estava certo.

       ⚠️ SÃO DOIS FATOS INDEPENDENTES: "a escrita ficou na fila" e "há um
       aviso para o cliente". Um não anula o outro, e `else if` fazia o
       primeiro apagar o segundo. Agora o selo da fila aparece E a caixa do
       disparo abre. */
    if (r.disparo && r.disparo.pergunta && r.passagem_id) {
      /* 🚨 `passagem_id` É A IDENTIDADE DA DECISÃO (migração 111): é por ele
         que o mesmo aviso não sai duas vezes. Sem ele, não pergunta. */
      aPerguntar = {
        passagem_id: r.passagem_id,
        texto: r.disparo.texto || '',
        telefone: r.disparo.telefone || '',
        destinatario: r.disparo.destinatario || '',
        titulo: ((quadro.value?.colunas || []).find(
          (c) => c.situacao_id === paraSituacao)?.titulo) || '',
        avisos: r.disparo.avisos || [],
      }
    } else if (r.disparo && r.disparo.pergunta === false) {
      /* ---- D2: A CAIXA QUE DIZ O MOTIVO --------------------------------
         🔵 Dele, 04/12: *"se der erro, avisar no painel para operador o
         motivo em caiax de dialogo e informar que não foi enviado seria o
         ideal"* e *"se faltar o + ou ddi ou ddd ou digitos, informar na caixa
         para que o operador possa corrigilo ou enviar a mao"*.

         🚨 O SERVIDOR JÁ DIZIA O MOTIVO EM SETE CASOS -- desligado, sem
         canal, não li a OS, sem telefone, número ilegível, mensagem vazia,
         chave sem valor -- E A TELA NUNCA LIA. O operador movia o card e não
         via nada: nem o aviso saía, nem ele sabia. Era o `M12` em silêncio.

         ⚠️ `naoEnviei`, E NÃO `erroDeMover`: o card ANDOU. Misturar os dois
         faria o operador desfazer um movimento que deu certo. */
      naoEnviei.value = {
        motivo: r.disparo.motivo || 'não consegui preparar o aviso.',
        numero_bruto: r.disparo.numero_bruto || '',
        chaves: r.disparo.chaves_sem_valor || [],
        os: card.numero_ordem,
        /* 🆕 10/12: quem resolve e como, do servidor (a classificação mora
           no `disparo_etapa`). */
        quem: r.disparo.quem_resolve || '',
        como: r.disparo.como || '',
        iago_avisado: Boolean(r.disparo.iago_avisado),
        /* 🆕 10/12 (preventivos 2 e 6): o porquê (o "?") e o "Tentar de novo"
           quando o FPSL não respondeu -- por MOVIMENTO, com limite e espera
           que o SERVIDOR controla. */
        causa: r.disparo.causa || '',
        porque: r.disparo.porque || '',
        verPorque: false,
        passagem_id: r.passagem_id || null,
        titulo: ((quadro.value?.colunas || []).find(
          (c) => c.situacao_id === paraSituacao)?.titulo) || '',
        restam: 3,
        espera_s: 0,
        tentando: false,
      }
    }
    }
  } catch (e) {
    voltar()
    erroDeMover.value = e instanceof ErroDeApi
      ? e.message : 'Não consegui mover este card.'
  } finally {
    movendo.value = null
    /* Área B: o aviso vem DEPOIS, e só quando a etapa tem checklist. */
    talvezAvisarDaEtapa(paraSituacao)
    /* 🚨 RECARREGA SEMPRE, deu certo ou não: a verdade é o que o ERP
       confirmou, nunca o que a tela achou que ia acontecer. */
    await carregar()
    if (aPerguntar) abrirDisparo(aPerguntar)
  }
}

/* ============================================================================
   BLOCO C — OS DOIS TEMPOS
   ----------------------------------------------------------------------------
   🔵 *"o card mostra dois tempos: nesta etapa e total da OS"*.

   🚨 O HARMONIT NÃO GUARDA O TEMPO POR ETAPA: a linha do tempo registra só o
   `status`, nunca a situação. Então **o total** sai da data de criação (que é a
   `dataPrevisao`, medido em 12 de 12 OS) e **o tempo nesta etapa** sai da
   última passagem da nossa `os_passagem`, que começou em 29/10.

   ⚠️ SEM PASSAGEM, O CARD DIZ "não medido" — a OS pode estar na etapa desde
   setembro e ninguém sabe. Mostrar "0h" seria afirmar o que ninguém mediu.

   ⚠️ E NÃO HÁ COR POR TEMPO: o mockup mostra laranja "depois do limite", e o
   limite **nunca foi dito**. Escolher um número aqui seria regra imaginária.
   ============================================================================ */
/* ============================================================================
   APAGAR OBSERVAÇÃO — 11/11
   ----------------------------------------------------------------------------
   🔵 Dele: *"Permitir excluir OBS's, porém manter os logs e somente owner pode
   visualizar o exlcuido, com botão, como no chat interno"*, e as três respostas
   do mesmo dia: apaga *"todos que tem acesso a visualização do painel"*, **sem
   janela de tempo**, e a **autoria fica visível** (*"é um dos objetivos,
   rastreabilidade"*).

   🚨 `podeApagar` É `true` PORQUE A PERMISSÃO JÁ É A PORTA. Quem está vendo
   este modal tem a `PNL_1.1` -- é literalmente o que ele definiu como "quem
   pode apagar". A prop existe para o componente não decidir sozinho: ele é
   usado em dois lugares, e o dia em que um deles for só-leitura a diferença
   mora aqui, não dentro do balão.
   ⚠️ **Quem esconde o conteúdo é o SERVIDOR**, não esta tela: para quem não é
   owner o `texto` já chega nulo. O `souOwner` daqui só decide se o botão "ver o
   que dizia" aparece -- e sem conteúdo ele não teria o que revelar.
   ============================================================================ */
const souOwner = computed(() => Boolean(sessao.usuario?.owner))
const apagandoRecado = ref(0)

async function apagarRecado(recado) {
  if (!recado || apagandoRecado.value) return
  apagandoRecado.value = recado.id
  try {
    const r = await api.post(
      `/api/paineis/operacao/observacao/${recado.id}/apagar`, {})
    /* A resposta já vem escondida para quem pediu -- a tela não precisa de uma
       segunda leitura, e nunca recebe conteúdo que não pode mostrar. */
    if (ficha.value && r.observacoes) ficha.value.observacoes = r.observacoes
  } catch (e) {
    erroDoRecado.value = e instanceof ErroDeApi
      ? e.message : 'Não consegui excluir esta observação.'
  } finally {
    apagandoRecado.value = 0
  }
}

/* ============================================================================
   O CAMPO DE TEXTO DA ETAPA — Rastreamento e Devolução (11/11)
   ----------------------------------------------------------------------------
   🔵 *"Abaixo de 'Observações', criar um campo de texto chamado
   'Rastreamento'"* (etapa 677) e *"um campo de texto chamado 'Devolução' (...)
   Apenas para consulta interna da operadora"* (etapa 15696).

   🚨 QUEM DIZ QUAL CAMPO A ETAPA PEDE É O SERVIDOR (`movizap/campo_etapa.py`,
   que a ficha devolve em `campos`). A tela não tem a lista de etapa→campo
   escrita: duas listas divergiriam na primeira etapa nova, e a de cá
   desenharia caixa onde o servidor recusaria gravar.

   ⚠️ O VALOR DE OUTRAS ETAPAS CONTINUA VISÍVEL quando existe: o rastreio
   escrito na 677 é justamente o que alguém quer ler depois, na 15747, quando o
   cliente pergunta onde está o item.
   ============================================================================ */
const campoNovo = ref('')
const salvandoCampo = ref(false)
const erroDoCampo = ref('')

/* O campo que a etapa ABERTA pede, ou nada. */
const campoDaEtapa = computed(() => {
  const defs = (ficha.value && ficha.value.campos) || {}
  const sid = cardAberto.value && cardAberto.value.situacao_id
  if (!sid) return null
  for (const [chave, d] of Object.entries(defs)) {
    if (Number(d.situacao_id) === Number(sid)) return { ...d, chave }
  }
  return null
})

/* Os valores já escritos nesta OS, de qualquer etapa. */
const camposJaEscritos = computed(() => {
  const vals = (ficha.value && ficha.value.campos_da_etapa) || {}
  const defs = (ficha.value && ficha.value.campos) || {}
  return Object.entries(vals).map(([chave, v]) => ({
    chave, ...v, rotulo: (defs[chave] && defs[chave].rotulo) || chave,
  }))
})

async function salvarCampoDaEtapa() {
  const def = campoDaEtapa.value
  const valor = campoNovo.value.trim()
  if (!def || !valor || salvandoCampo.value) return
  salvandoCampo.value = true
  erroDoCampo.value = ''
  try {
    const r = await api.post('/api/paineis/operacao/campo-da-etapa', {
      numero_os: cardAberto.value.numero_ordem,
      chave: def.chave,
      valor,
    })
    /* 🚨 A FICHA É ATUALIZADA DA RESPOSTA, e não de uma segunda leitura: a
       rota já devolve o campo E as observações (gravar gera uma), e reler
       seria ida ao ERP por nada. */
    if (ficha.value) {
      ficha.value.campos_da_etapa = r.campos_da_etapa || {}
      if (r.observacoes) ficha.value.observacoes = r.observacoes
    }
    campoNovo.value = ''
  } catch (e) {
    erroDoCampo.value = e instanceof ErroDeApi
      ? e.message : 'Não consegui gravar este campo.'
  } finally {
    salvandoCampo.value = false
  }
}

/* ============================================================================
   O PRAZO DE 24 HORAS ÚTEIS — 11/11
   ----------------------------------------------------------------------------
   🔵 *"Abrirá com prazo de 24hrs uteis (08:00 - 18:00) para conclusão, apenas
   informativo do card e controle de atraso o contador de tempo de etapa"*, com
   a janela que ele fixou no mesmo dia: **08:30-17:00, fixa**.

   🚨 A CONTA É DO SERVIDOR (`movizap/horas_uteis.py`), e a tela só desenha. Dois
   motivos: fazer a conta aqui a duplicaria (e as duas divergiriam na primeira
   mexida, que é a lição do `WHERE` copiado de 22/10), e o navegador tem o fuso
   da máquina de quem olha, não o da operação.

   ⚠️ INFORMATIVO. Não esmaece, não bloqueia, não muda a ordem da coluna.
   ============================================================================ */
function prazoCurto(prazo) {
  if (!prazo || !prazo.vence_em) return null
  const seg = Math.abs(Math.floor(Number(prazo.segundos_uteis) || 0))
  const h = Math.floor(seg / 3600)
  const m = Math.floor((seg % 3600) / 60)
  const quanto = h ? `${h}h ${m}min` : `${m}min`
  /* ⚠️ "úteis" fica escrito: 7h de prazo numa sexta às 16h não são 7h de
     relógio, e sem a palavra o número parece errado para quem olha o reloginho. */
  return prazo.atrasado
    ? `atrasado há ${quanto} úteis`
    : `vence em ${quanto} úteis`
}

function duracao(iso) {
  if (!iso) return null
  const t = new Date(iso).getTime()
  if (Number.isNaN(t)) return null
  let seg = Math.max(0, Math.floor((Date.now() - t) / 1000))
  const d = Math.floor(seg / 86400); seg -= d * 86400
  const h = Math.floor(seg / 3600); seg -= h * 3600
  const m = Math.floor(seg / 60)
  if (d) return `${d}d ${h}h`
  if (h) return `${h}h ${m}min`
  return `${m}min`
}

/* ============================================================================
   O FILTRO E A ORDEM — 🔵 *"filtros para os cards, por cliente, OS, placa //
   ordenadores tbm"*.
   ----------------------------------------------------------------------------
   🚨 QUEM FILTRA É O SERVIDOR, e a razão é medida: o teto por coluna é 50 e o
   do quadro é 600. Filtrar no navegador esconderia o que o teto já cortou, e a
   pessoa procuraria uma OS que o servidor nem mandou.

   ⚠️ UMA CAIXA SÓ para os QUATRO campos (o termo entrou em 05/11, área E):
   quem procura tem um número ou um nome na mão e não quer decidir em qual
   caixa ele vai. A tela diz ONDE casou.
   ============================================================================ */
const busca = ref('')
/* 🔵 O PADRAO, por decisao dele: *"o ordenador padrão deve ser por 'Prazo de
   entrega'"*. ⚠️ A ordem desta lista e a ordem do seletor, e o primeiro e o
   padrao -- nao e alfabetica. */
const ordem = ref('prazo')
const ROTULO_ORDEM = {
  prazo: 'prazo de entrega (mais próximo)',
  os_desc: 'OS, da mais nova',
  os_asc: 'OS, da mais antiga',
  parado: 'parado há mais tempo nesta etapa',
  cliente: 'cliente (A-Z)',
}

let relogioDaBusca = null
function buscarComCalma() {
  /* ⚠️ Espera a pessoa parar de digitar: cada tecla seria uma ida ao servidor
     e uma leitura do ERP. */
  clearTimeout(relogioDaBusca)
  relogioDaBusca = setTimeout(carregar, 350)
}

/* 🔵 AS 6 CORES DO CATAVENTO, como código de etapa — do mockup que ele
   aprovou. Ciclam pelas 17 colunas, na ordem do fluxo.

   🚨 A COR NUNCA É O ÚNICO PORTADOR, e é regra desta casa: o nome da etapa e
   o número da situação no Harmonit continuam escritos em cada coluna. Quem não
   distingue as cores perde a decoração, nunca a informação. */
const CORES_DA_ETAPA = [
  '#8CC63F', '#FFC20E', '#F07F13', '#C4203F', '#1B75BB', '#41BFE8',
]

/* ============================================================================
   A EXCECAO DO CARD -- variante C, escolhida por ele em 05/11
   ----------------------------------------------------------------------------
   🔵 *"vamos de C"*, olhando o mockup em que a cor do card fica reservada ao
   que muda o comportamento de quem olha a coluna.

   🚨 O CARD NORMAL NAO TEM COR NENHUMA. Ate 05/11 todo card tinha uma borda
   esquerda de 3px com a cor da etapa -- tirada de `corDaEtapa(indice)`, o
   indice da COLUNA. Mas o card ja esta naquela coluna: dentro dela todos os
   cards tinham a mesma cor, e o acento mais forte do card codificava a unica
   coisa que a posicao ja dizia. A cor da etapa ficou na COLUNA, onde nao se
   repete.

   Sao excecao duas coisas, e as duas mudam o que a pessoa faz:
     1. prioridade diferente de Normal (382) -- dado que ja existe;
     2. parado na etapa alem do limite.

   ⚠️ O LIMITE DE 3 DIAS E SUGESTAO MINHA, NAO NUMERO DELE. Esta escrito em
   `Painel_Operacao_Card_e_Modal_DESIGN.md` como decisao 5, aberta, e ele
   mandou seguir sem responde-la. Trocar o limite e trocar ESTA constante.
   🚨 Teto e regra, e regra e dele: se o numero estiver errado, o erro e meu
   por ter escolhido um.
   ============================================================================ */
const PARADO_DEMAIS_DIAS = 3
const PRIORIDADE_NORMAL = 382

function diasNaEtapa(card) {
  /* ⚠️ `etapa_desde` NULO quer dizer "nao medido" (a `os_passagem` comecou em
     29/10), e nao-medido NUNCA acende alerta: seria afirmar um atraso que
     ninguem mediu. */
  if (!card || !card.etapa_desde) return null
  const t = new Date(card.etapa_desde).getTime()
  if (Number.isNaN(t)) return null
  return (Date.now() - t) / 86400000
}

function paradoDemais(card) {
  const d = diasNaEtapa(card)
  return d !== null && d >= PARADO_DEMAIS_DIAS
}

function prioridadeDeExcecao(card) {
  /* ⚠️ Prioridade NULA = a varredura ainda nao releu esta OS. Nulo nao e
     excecao, e ausencia de medida. */
  return !!(card && card.prioridade) && card.prioridade !== PRIORIDADE_NORMAL
}

function cardEhExcecao(card) {
  return paradoDemais(card) || prioridadeDeExcecao(card)
}

function corDaEtapa(i) {
  return CORES_DA_ETAPA[i % CORES_DA_ETAPA.length]
}

/* "há 2 dias", "hoje" — o que o card do mockup mostra no canto.
   ⚠️ É O TEMPO DESDE A ABERTURA, não o tempo na etapa: o tempo por etapa não
   existe no Harmonit (a linha do tempo registra só o `status`) e é o Bloco C
   desta frente. Escrever "nesta etapa" aqui seria a tela afirmando o que
   ninguém mediu. */
function ha(iso) {
  if (!iso) return ''
  const quandoFoi = new Date(iso)
  if (Number.isNaN(quandoFoi.getTime())) return ''
  const dias = Math.floor((Date.now() - quandoFoi.getTime()) / 86400000)
  if (dias <= 0) return 'hoje'
  if (dias === 1) return 'há 1 dia'
  return `há ${dias} dias`
}

const ROTULO_ESTADO = {
  nova: 'Nova', em_andamento: 'Em andamento', concluida: 'Concluída',
}

/* ============================================================================
   ESC, FOCO E DEVOLUCAO DO FOCO -- o que o `aria-modal` ja prometia
   ----------------------------------------------------------------------------
   🚨 ACHADO EM 05/11, medindo a propria tela: os tres dialogos declaram
   `role="dialog" aria-modal="true"` e nao havia **nenhum** tratamento de
   teclado. `aria-modal="true"` diz ao leitor de tela que o resto da pagina
   esta inerte -- e nao estava: `Escape` nao fechava, o foco nao entrava no
   dialogo, e ao fechar ele ia para o inicio da pagina em vez de voltar ao card.

   ⚠️ A ORDEM DO `Escape` E DELIBERADA: o aviso de etapa primeiro (e o mais
   raso), depois os recados, depois o card. Fechar o card por baixo de um modal
   aberto em cima dele deixaria o de cima orfao.

   ⚠️ E NAO HA TRAVA DE FOCO CIRCULAR: o `Tab` no ultimo elemento sai do
   dialogo. Prender o ciclo exige varrer os focaveis a cada `Tab`, e com tres
   dialogos aninhados e um `<select>` que escreve no ERP o risco de prender o
   foco num dialogo que falhou e maior que o ganho. O que esta resolvido e o
   que se media: entrar, sair pelo teclado, e voltar.
   ============================================================================ */
const caixaDoCard = ref(null)
const caixaDosRecados = ref(null)
const caixaDoAviso = ref(null)

/* 🚨 UMA PILHA, NAO UM SLOT, e a razao e a tela: os recados abrem DE DENTRO
   do card aberto, e o aviso de etapa abre por cima dos dois. Com um slot so,
   abrir os recados sobrescreveria a origem do card -- e fechar o card depois
   devolveria o foco a um botao que ja nao existe no DOM. */
const pilhaDeFoco = []

function aoTeclar(evento) {
  if (evento.key !== 'Escape') return
  /* 🆕 17/11: a caixa do aviso ao cliente é a primeira, porque é a que está por
     cima (`.modal--disparo`, +30). ⚠️ Fechar por aqui NÃO envia e NÃO
     registra -- ver o comentário do bloco. */
  if (disparoAberto.value) { fecharDisparo(); return }
  if (avisoDaEtapa.value) { fecharAvisoDaEtapa(); return }
  if (recadosAbertos.value) { fecharRecados(); return }
  if (chamadoAberto.value) { fecharChamado(); return }
  if (cardAberto.value) { fecharCard() }
}

/* 🚨 `requestAnimationFrame` e nao `nextTick`: o `nextTick` do Vue resolve
   antes de o navegador pintar, e `focus()` num elemento ainda nao pintado nao
   move o foco. */
function focarCaixa(alvoRef) {
  requestAnimationFrame(() => {
    const el = alvoRef && alvoRef.value
    if (el && typeof el.focus === 'function') el.focus()
  })
}

function guardarFoco() {
  pilhaDeFoco.push(document.activeElement)
}

function devolverFoco() {
  const alvo = pilhaDeFoco.pop()
  if (!alvo || typeof alvo.focus !== 'function') return
  /* ⚠️ Se o card saiu do DOM (foi movido de coluna), nao ha onde devolver --
     e ai nao se faz nada, em vez de jogar o foco no `body`. */
  if (!document.body.contains(alvo)) return
  requestAnimationFrame(() => alvo.focus())
}

/* ============================================================================
   O FOCO QUE VEM DA URL — 26/11
   ----------------------------------------------------------------------------
   🔵 Pedido dele na `ATD_7.1`: *"o botão no card do agendamento leva para a
   coluna do clicado em outra aba, só isso, bem simples mesmo, já atende"*. A
   âncora de lá abre `/paineis/operacao?situacao=1316&os=17140,17141`.

   🚨 AGE UMA VEZ SÓ, e isto não é detalhe: o `carregar()` roda a cada filtro e
   a cada atualização, e refocar em cada um puxaria a rolagem de volta no meio
   do trabalho de quem opera. A consulta é consumida na primeira leitura.

   ⚠️ SEM QUERY, NADA MUDA. Quem abre o quadro pelo menu não vê diferença
   nenhuma -- 10 arquivos de teste pisam nesta tela, e o arrasto daqui escreve
   no ERP.

   🚨 E A CLASSE É NOVA (`coluna--apontada`), NÃO a `coluna--alvo`: aquela
   significa *"destino do arrasto"*, e emprestá-la faria o quadro mentir sobre
   onde o card vai cair.
   ============================================================================ */
const colunaApontada = ref('')
const apontado = ref(null)   // o diálogo de "não está na coluna correta"
let jaFocou = false

function focarColuna(coluna) {
  if (!coluna) return
  colunaApontada.value = coluna.chave
  /* Coluna fechada não tem corpo (ver o `v-if` do `coluna__corpo`), então
     abrir vem antes de rolar. ⚠️ `abertas` só é escrito quando `undefined`
     no `carregar()`, então isto sobrevive à atualização seguinte. */
  abertas.value[coluna.chave] = true
  alargadas.value[coluna.chave] = true   // 15/12: a apontada pelo link não fica em faixa
  /* ⚠️ `nextTick` não basta aqui: a coluna pode ter acabado de ganhar corpo, e
     o `scrollIntoView` precisa do elemento já medido. O `requestAnimationFrame`
     entrega isso sem número mágico de milissegundos. */
  requestAnimationFrame(() => {
    const alvo = rolo.value?.querySelector(
      `[data-situacao="${coluna.situacao_id}"]`)
    /* ⚠️ `scrollIntoView` CONFERIDO ANTES DE CHAMAR: o jsdom não o implementa,
       e sem esta guarda a trava de gesto estouraria por um método do
       navegador em vez de medir o foco. A coluna já está aberta e com a
       classe -- rolar é o acabamento, não o conserto. */
    if (alvo?.scrollIntoView) {
      alvo.scrollIntoView({ inline: 'center', block: 'nearest' })
    }
  })
}

function ondeCadaOsEsta() {
  const mapa = new Map()
  for (const coluna of quadro.value?.colunas || []) {
    for (const card of coluna.cards || []) {
      if (card.numero_ordem) mapa.set(Number(card.numero_ordem), coluna)
    }
  }
  return mapa
}

/* 🚨 O FILTRO DA OS, E ELE ENTRA ANTES DO PRIMEIRO CARREGAMENTO — o defeito
   que a Erika achou em 30/11.

   🔵 Ela: *"o botão ir para o card abriu a fila apenas"*. Medido: a OS 17163
   do compromisso de 02/12 **está** na situação 1316, a coluna que o link pede.
   Então não havia `fora` nem `ausentes`, não havia diálogo, e o `focarColuna`
   só rola até a coluna -- ela caía diante dos **55 cards** daquela coluna para
   achar um com o olho. O ramo de ERRO filtrava (`busca = primeiro.os`); o ramo
   NORMAL, não. O botão chamava-se "Ir para o card" e ia para a COLUNA.

   🔵 Ele: *"o foco é o filtro já com o número da OS para que ela veja o card
   apenas da OS do agendamento"*.

   ⚠️ ANTES do `carregar()`, não depois: preencher a busca e recarregar faria
   duas idas ao servidor e um piscar do quadro inteiro. `busca` não tem
   watcher -- quem recarrega é o `carregar()`, e aqui ele ainda não rodou.

   ⚠️ SÓ DÍGITOS ENTRAM. `?os=abc` não vira busca: filtrar por lixo esvaziaria
   o quadro e pareceria defeito do clique. */
function filtroDoLink() {
  const pedidas = String(route.query.os || '')
    .split(',').map((n) => n.trim()).filter((n) => /^[0-9]+$/.test(n))
  if (!pedidas.length) return
  /* 🚨 A BUSCA CASA UM TERMO: o `_onde_casa` compara a string inteira contra o
     `numero_ordem`, então "17133,17140" não casaria card nenhum -- e filtro
     que esconde tudo é pior que filtro nenhum. Medido em 30/11: 25 de 30
     compromissos têm uma OS só; os 5 com várias levam a primeira, e as outras
     vão para o aviso. */
  busca.value = pedidas[0]
  if (pedidas.length > 1) outrasDoLink.value = pedidas.slice(1)
}

function focarDoLink() {
  if (jaFocou) return
  jaFocou = true
  const pedida = Number(route.query.situacao)
  if (!pedida) return

  const colunas = quadro.value?.colunas || []
  const coluna = colunas.find((c) => c.situacao_id === pedida)
  if (!coluna) {
    /* 🚨 DIZ, em vez de rolar para lugar nenhum: situação que não é coluna
       deste quadro é link velho ou errado, e silêncio aqui pareceria defeito
       do clique. */
    erro.value = `Não achei a coluna da situação ${pedida} neste quadro.`
    return
  }
  focarColuna(coluna)

  const pedidas = String(route.query.os || '')
    .split(',').map((n) => Number(n)).filter((n) => Number.isInteger(n) && n > 0)
  if (!pedidas.length) return

  const onde = ondeCadaOsEsta()
  const fora = pedidas
    .filter((n) => onde.has(n) && onde.get(n).situacao_id !== pedida)
    .map((n) => ({ os: n, coluna: onde.get(n) }))
  const ausentes = pedidas.filter((n) => !onde.has(n))
  if (fora.length || ausentes.length) {
    /* 🔵 Ele: *"pode aparecer caixa de diálogo, 'O card do agendamento não está
       na coluna correta' e depois do 'OK' abrir com a coluna que ele estiver em
       foco - ou até já com o filtro da OS"*. As duas coisas: foca onde está E
       põe a OS na busca. */
    apontado.value = { fora, ausentes, pedida }
  }
}

function fecharApontado() {
  const dados = apontado.value
  apontado.value = null
  if (!dados) return
  if (dados.fora.length) {
    const primeiro = dados.fora[0]
    focarColuna(primeiro.coluna)
    /* ⚠️ A BUSCA ENTRA DEPOIS DO FOCO, e recarrega: com o quadro filtrado por
       uma OS só, as outras colunas mostram 0 -- e é justamente isso que faz o
       card saltar à vista. Quem quiser o quadro inteiro limpa a busca. */
    busca.value = String(primeiro.os)
    carregar()
  }
}

function desligarSoAbertas() {
  apontado.value = null
  soAbertas.value = false
  carregar()
}

onMounted(async () => {
  /* 🚨 A ORDEM É A CORREÇÃO: o filtro ANTES do carregamento, o foco depois.
     Invertido, o quadro viria inteiro e só então filtraria -- duas idas e um
     piscar. */
  filtroDoLink()
  carregarEtapasComTermo()
  await carregar()
  focarDoLink()
  window.addEventListener('keydown', aoTeclar)
  /* 🔵 O tique da trava de 1 minuto. ⚠️ 1 segundo e só isso: não recarrega o
     quadro, não fala com a rede -- só move o relógio para a contagem do selo
     não congelar. */
  relogio = setInterval(() => { agora.value = Date.now() }, 1000)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', aoTeclar)
  clearTimeout(relogioDaBusca)
  /* 🚨 Limpar é obrigatório: `setInterval` sobrevive ao componente e seguiria
     acordando a cada segundo depois de a tela sair. */
  if (relogio) clearInterval(relogio)
})
</script>

<template>
  <!-- 🔵 `escala-operacao` sobe as fontes desta tela em +2px, por decisao dele
       em 05/11. A escala vive em `estilo/tokens.css`; aqui nao ha pixel. -->
  <div class="tela escala-operacao">
    <!-- 🔵 *"o cabeçalho esta porco, organize de forma profissional"*.
         🚨 O QUE ESTAVA PORCO: título, botão e quatro controles eram IRMÃOS num
         `space-between`, então o navegador espalhava tudo numa linha sem grupo
         nenhum. Agora são DOIS blocos: a identidade à esquerda e os controles
         à direita, numa fileira própria que quebra junto no celular. -->
    <!-- 🆕 10/12 (F18): o CABEÇALHO PADRÃO dos painéis
         (`componentes/CabecalhoDoPainel.vue`). 📏 Medido no ar antes: o "?"
         caía UMA LINHA ABAIXO do título (y 64 × y 30), porque a identidade era
         uma coluna; e no celular este topo gastava 276 px. Agora: nome e "?" na
         mesma linha, ações à direita, busca/ordem/interruptor na 2ª linha. -->
    <CabecalhoDoPainel titulo="Operação">
      <template #ajuda>
        <!-- 🔵 05/11, ele: *"tire esses comentarios da tela"*. Saiu a linha de
             resumo (*"40 OS nas 17 situacoes do Harmonit, desde 24/10/2026"*).
             ⚠️ O DADO NAO SUMIU: `quadro.total` e `quadro.desde` continuam vindo
             do servidor, e o numero por etapa continua escrito no cabecalho de
             CADA coluna -- que e onde ele serve para decidir alguma coisa.
             🚨 E e a segunda vez que ele tira texto explicativo desta tela: em
             29/10 sairam outros tres. A regua e a dele --
             *"atrapalha o profissionalismo"*. -->
        O card é a <strong>OS</strong>, de qualquer origem — formulário, FPSL,
        painel ou aberta à mão —, em colunas nas
        <strong>17 situações da OS no Harmonit</strong>, na ordem do fluxo da
        operação. Arraste o card para mudar a etapa: isso
        <strong>escreve a situação no Harmonit</strong> e registra quem fez.
      </template>

      <template #filtros>
        <!-- 🔵 *"filtros para os cards, por cliente, OS, placa"* — UMA caixa
             para os três: quem procura tem um número ou um nome na mão e não
             quer decidir em qual caixa ele vai.
             🔵 ÁREA E (05/11): e por TERMO, que é o quarto campo. 🚨 Ele é o
             que mais precisa do *"casou por"* logo abaixo: termo e número de
             OS são os dois números de 4-5 dígitos do card, e sem dizer qual
             casou quem procura `8937` não sabe se achou a OS 8937 ou as 6 OS
             do termo 8937. -->
        <label class="painel__busca">
          <span class="so-leitor">Procurar por cliente, número da OS, placa ou termo</span>
          <input type="search" v-model="busca" @input="buscarComCalma"
                 placeholder="cliente, OS, placa ou termo">
        </label>

        <!-- 🔵 *"ordenadores tbm"*. ⚠️ "parado há mais tempo" usa o Bloco C, e
             card sem passagem registrada vai para o fim — "não medido" não é
             "parado há mais tempo". -->
        <label class="painel__ordem">
          <span class="so-leitor">Ordenar os cards</span>
          <select v-model="ordem" @change="carregar">
            <option v-for="(rot, chave) in ROTULO_ORDEM" :key="chave"
                    :value="chave">{{ rot }}</option>
          </select>
        </label>

        <!-- 🚨 O INTERRUPTOR DAS FINALIZADAS: com ele ligado o Financeiro cai
             de 6 para 2 cards, porque OS financeira nasce `Finalizado`. Sem
             ele, quem procura uma OS finalizada concluiria que ela não
             existe. -->
        <label class="painel__interruptor">
          <input type="checkbox" v-model="soAbertas" @change="carregar">
          <span>só as abertas</span>
        </label>
      </template>

      <template #acoes>
        <button v-if="quadro?.pode_mover" class="botao botao--contorno" type="button"
                @click="grupoAberto = true">
          Mover em grupo
        </button>
        <button v-if="quadro?.pode_mover" class="botao botao--contorno" type="button"
                data-e="visita-improdutiva" @click="visitaAberta = true">
          Visita improdutiva
        </button>
        <!-- 🆕 10/12, dele: "Atualizar" vira só o ícone; o nome fica no
             `aria-label` (leitor de tela) e no `title` (mouse). -->
        <button class="botao botao--contorno botao--icone" type="button"
                aria-label="Atualizar" title="Atualizar" @click="carregar">
          <i class="bi bi-arrow-clockwise" aria-hidden="true"></i>
        </button>
      </template>
    </CabecalhoDoPainel>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
    <!-- 🔵 30/11: quando o compromisso tem várias OS, o filtro leva uma e
         esta linha NOMEIA as outras, com o caminho para vê-las. -->
    <p v-if="outrasDoLink.length" class="aviso" role="status">
      Este agendamento tem mais de uma OS. O filtro mostra a
      <strong>{{ busca }}</strong>; as outras são
      <strong>{{ outrasDoLink.join(', ') }}</strong> — troque o número na
      busca para ver cada uma.
    </p>
    <!-- 🚨 A RECUSA DE MOVER É DITA, e com `alert`: a escrita no ERP não
         aconteceu, e o card já voltou para o lugar. Falha silenciosa aqui
         faria a pessoa pensar que gravou. -->
    <!-- 🔵 O aviso do mover otimista (18/11). ⚠️ `role="status"`, nao
         `alert`: e informacao, nao erro -- e leitor de tela nao deve
         interromper quem esta trabalhando para dizer que deu tudo certo. -->
    <p v-if="avisoDeMover" class="aviso aviso--pendente" role="status">
      <i class="bi bi-hourglass-split" aria-hidden="true"></i>
      {{ avisoDeMover }}
    </p>
    <p v-if="erroDeMover" class="aviso aviso--erro" role="alert">
      {{ erroDeMover }}
    </p>
    <p v-if="carregando" class="nota">Lendo…</p>

    <template v-if="quadro">
      <!-- 🚨 A PONTE CAÍDA É O PRIMEIRO AVISO, acima de todos os outros, e
           com cara de erro: sem ela o quadro mostra só o que o nosso banco
           sabe, e hoje isso são 2 cards em vez de 10. Quadro pequeno sem
           explicação faria o operador concluir que não há trabalho -- e é
           justo nessa hora que há. -->
      <p v-if="quadro && !quadro.ponte_respondeu" class="aviso aviso--erro"
         role="alert">
        <i class="bi bi-plug aviso__icone" aria-hidden="true"></i>
        <span>
          O FPSL não respondeu, então este quadro mostra <strong>só os
          chamados que já têm OS registrada aqui</strong> — as OS abertas
          direto no Harmonit não aparecem agora.
        </span>
      </p>

      <!-- 🚨 CARA DE ATENÇÃO SÓ QUANDO ALGO FALHOU DE VERDADE. Ele leu esta
           linha em 29/10 e perguntou *"pq deu erro?"* -- e nada havia
           falhado: era um chamado aguardando e uma OS que o ERP tem em
           situação 0. O triângulo e o estilo de atenção diziam "problema", e
           a pessoa vai procurar um erro que não existe. Falha de abertura de
           OS é problema; o resto é nota. -->
      <!-- 🚨 QUADRO FILTRADO QUE NÃO DIZ QUE ESTÁ FILTRADO é a mesma família
           do `M12`: alguém abre o painel, vê 1 card e conclui que a operação
           está vazia. -->
      <p v-if="quadro.busca" class="aviso aviso--nota" role="status">
        <i class="bi bi-funnel aviso__icone" aria-hidden="true"></i>
        <span>
          Mostrando só o que casa com <strong>{{ quadro.busca }}</strong>
          <template v-if="quadro.filtro_casou_por">
            (casou por {{ quadro.filtro_casou_por.join(', ') }})
          </template>
          <template v-else>— <strong>nenhum card casou</strong></template>.
          <button class="painel__limpar" type="button"
                  @click="busca = ''; carregar()">limpar</button>
        </span>
      </p>

      <!-- 🔵 05/11, ele: *"tire esses comentarios da tela"*. Saiu a linha de
           `fora_do_quadro` -- *"o chamado 544 ainda nao tem OS... a OS 17089
           esta em situacao 0 no Harmonit... - abra em Solicitacoes"*.
           🚨 O DADO CONTINUA NA ROTA: `quadro.fora_do_quadro` traz `sem_os`,
           `situacao_fora`, `os_falhou`, `sem_tentativa`, `sem_tentativa_quais`
           e `fora_quais`. Quem quiser a informacao de volta nao precisa de rota
           nova -- precisa de um lugar que nao seja uma frase comprida no alto
           do quadro.
           ⚠️ Sairam junto o `fora` (computed, ficou sem chamador) e NOVE travas
           do `painel_2210.teste.js`, que prendiam a REDACAO dessa frase.
           Estao no git, no commit anterior. -->

      <!-- 🔵 29/10, ele: *"os comentários tbm devem sumir dali"*. Saíram os
           três textos que ficavam aqui -- o aviso de que mover não existe, a
           lista dos formulários com a contagem de campos, e o cartão de
           "nenhuma solicitação chegou ainda".
           ⚠️ O que saiu é o TEXTO: mover continua não existindo
           (`quadro.pode_mover` segue falso e não há gesto de arrastar), e
           coluna vazia continua colapsada com o contador à vista.
           🚨 E a palavra do atributo de arrastar NÃO SE ESCREVE neste
           comentário: comentário de HTML entra no `html()` renderizado, e a
           trava que garante a ausência do gesto procura exatamente essa
           palavra -- escrevê-la aqui fazia o teste reprovar com a tela
           correta. -->

      <!-- 🔵 06/11, ele: *"precisamos disso nos paineis, pois o scroll ficou
           la embaixo"* · *"Ok go"* · *"pode ligar a rolagem horizontal via
           mouse sobreposto"*.

           🚨 O CASCO existe para as faixas terem onde se pendurar: elas sao
           `position: absolute` sobre a area visivel, e sem um ancestral
           `relative` se penduraim no casco do painel inteiro.

           ⚠️ A BARRA FICA FORA DO CASCO, e e de proposito: ela e `sticky` em
           relacao ao `.painel__conteudo` (que tem `overflow: auto`), e um
           ancestral `relative` com altura do quadro nao muda isso -- mas
           deixa-la DENTRO do casco a poria por baixo das faixas na mesma
           camada. Fora, a ordem fica explicita. -->
      <BarraDeRolagem :rolo="rolo" rotulo="quadro da Operação" />

      <div class="quadro__casco">
        <RolagemDaBorda :rolo="rolo" rotulo="quadro" />
        <div ref="rolo" class="quadro">
        <section
          v-for="(coluna, indice) in quadro.colunas"
          :key="coluna.chave"
          class="coluna"
          :class="{ 'coluna--fechada': !abertas[coluna.chave],
                    'coluna--estreita': estreita(coluna),
                    'coluna--fila': indice === 0,
                    'coluna--vazia': !coluna.total,
                    'coluna--alvo': colunaAlvo === coluna.chave,
                    'coluna--apontada': colunaApontada === coluna.chave }"
          :data-situacao="coluna.situacao_id"
          :style="{ borderTopColor: corDaEtapa(indice) }"
          :aria-label="coluna.titulo"
          @dragover.prevent="sobreAColuna(coluna)"
          @dragenter.prevent="sobreAColuna(coluna)"
          @dragleave="saiuDaColuna(coluna)"
          @drop.prevent="soltarNaColuna(coluna)"
        >
          <h2 class="coluna__titulo">
            <!-- ⚠️ Toda coluna colapsa desde 29/10: as duas que eram fixas
                 ("Sem OS" e "Sem situacao") sairam do painel. -->
            <button
              class="coluna__botao"
              type="button"
              :aria-expanded="(vazia(coluna) ? !estreita(coluna) : abertas[coluna.chave]) ? 'true' : 'false'"
              :title="estreita(coluna) ? coluna.titulo : null"
              @click="alternar(coluna)"
            >
              <span class="coluna__nome">{{ coluna.titulo }}</span>
              <!-- 🚨 CHEIO quando tem card, vazado quando não tem: o quadro
                   tem 17 colunas, e a diferença entre "0" e "3" precisa se ver
                   de longe, sem contar casa por casa. -->
              <span class="coluna__conta"
                    :class="{ 'coluna__conta--zero': !coluna.total }">
                {{ coluna.total }}
              </span>
            </button>
          </h2>

          <div v-if="abertas[coluna.chave]" class="coluna__corpo">
            <p v-if="coluna.nota" class="nota pequeno">{{ coluna.nota }}</p>
            <!-- 🔵 11/11: SAIU a linha *"situação N no Harmonit"*. Ele:
                 *"voltou a aparecr generico"* -- e é a quarta vez que ele tira
                 texto didático da tela. O número da situação é informação de
                 depuração; a coluna já tem o NOME, que é o que quem opera usa.
                 ⚠️ O dado NÃO se perde: `coluna.situacao_id` continua vindo na
                 rota, e é ele que o arrasto usa para saber onde soltar. -->

            <!-- 🚨 A OS VEM NA FRENTE, e isto mudou com a D8: até 29/10 o card
                 começava pelo nome do formulário, e desde que o card é a OS
                 "de qualquer origem" a maioria não tem formulário nenhum --
                 10 de 10 medidos hoje vêm do ERP. O card começava com um
                 campo vazio. -->
            <article v-for="card in coluna.cards"
                     :key="card.numero_ordem || card.id" class="card"
                     :class="{ 'card--movendo': movendo !== null
                                && movendo === card.numero_ordem }"
                     :draggable="quadro.pode_mover && !!card.numero_ordem
                                 && !segundosDeEspera(card)"
                     @dragstart="comecarArrasto(card, $event)"
                     @dragend="terminarArrasto">
              <!-- 🚨 ERA UM `<button>` E ISSO IMPEDIA O ARRASTO: navegador
                   não inicia o arrasto do pai a partir de um elemento
                   interativo -- o `mousedown` morre no botão e o `dragstart`
                   nunca dispara. O `draggable` estava no HTML e o gesto era
                   impossível.
                   ⚠️ O teclado continua alcançando: o NÚMERO DA OS é o botão
                   (alvo pequeno), e o resto do card arrasta. -->
              <!-- 🚨 O CORPO DO CARD VEM DO COMPONENTE ÚNICO desde 18/11.
                   Ele nasceu de uma pergunta dele -- *"Então pq os cards
                   informam que não vem de OS no painel?"* -- e a causa medida
                   foi haver DOIS desenhos para a mesma caixa: este, com mais
                   de 20 campos, e o das abas, com 6. Os campos que entraram no
                   servidor em 12/11 a pedido dele (*"igual da OP"*) nunca
                   apareceram lá, e nenhuma suíte reclamou.
                   ⚠️ Os dois selos da Operação (pendência e trava de 60s) vêm
                   por `prop`: só aqui o mover escreve no ERP. -->
              <CorpoDoCard :card="card" mostrar-pendencia
                           :segundos-de-espera="segundosDeEspera(card)"
                           @abrir="cliqueNoCard" />
              <!-- 🔵 15/12 (item 1): o card já está na coluna nova e a gravação
                   ainda não voltou. Recusou ou falhou, ele volta para onde estava. -->
              <span v-if="movendo !== null && movendo === card.numero_ordem"
                    class="card__gravando" role="status">gravando…</span>
              <!-- 🆕 10/12 (preventivo 5): só quando alguma etapa ligada EXIGE o
                   termo e a OS não tem. O porquê vai no `title` aqui; no card
                   aberto, no "?". -->
              <span v-if="semTermo(card)" class="card__sem-termo" :title="porqueTermo">
                <i class="bi bi-exclamation-triangle" aria-hidden="true"></i> sem termo
              </span>

              <!-- 🔵 A CAIXA DE SELEÇÃO SAIU DAQUI, a pedido dele: *"pq ela foi
                   substituida por uma caixa de selecao?"*. Ele decidiu
                   arrastar, e enquanto o arrasto estava quebrado a caixa era o
                   único jeito de mover — então ela parecia a substituição.
                   ⚠️ O teclado continua alcançando por outro caminho: o número
                   da OS abre o card (Enter), e o `select` de etapa vive DENTRO
                   do card aberto. -->
            </article>

            <!-- 🚨 O ALVO DA COLUNA VAZIA: é ao mesmo tempo a área de
                 soltar e o convite. Um "Vazia." de uma linha não dava altura
                 para acertar o solto, e era parte do arrasto "não ir a lugar
                 algum". -->
            <!-- 🔵 15/12 (item 14): saiu a frase "solte um card aqui...". A tela não
                 comenta o dado; o tracejado e a coluna que acende dizem onde soltar. -->
            <p v-if="!coluna.cards.length" class="coluna__alvo-vazio">
              <template v-if="!quadro.pode_mover && !estreita(coluna)">sem OS nesta etapa</template>
            </p>
          </div>
        </section>
        </div>
      </div>

      <!-- ============ O CHAMADO ABERTO (05/11) ============
           🔵 *"nessa coluna nao sao OS ainda, somente o CARD mesmo, com
           OBS, etc"*.
           🚨 O DIALOGO E COMPONENTE desde 05/11, porque as abas de
           Pos-venda abrem o MESMO: duplicar o markup faria a correcao
           seguinte ter de ser lembrada em dois lugares. -->
      <DialogoDeChamado v-if="chamadoAberto" :card="chamadoAberto"
                        @fechar="fecharChamado" @mudou="carregar" />

      <!-- ============ OS RECADOS, EM MODAL (Área D) ============ -->
      <div v-if="recadosAbertos && cardAberto"
           class="modal modal--recados" role="dialog"
           aria-modal="true" aria-label="Observações do card"
           @click.self="fecharRecados">
        <div ref="caixaDosRecados" tabindex="-1"
             class="modal__caixa painel__dialogo painel__dialogo--recados">
          <header class="modal__topo">
            <strong>Observações — OS {{ cardAberto.numero_ordem }}</strong>
            <button class="modal__fechar" type="button" aria-label="Fechar"
                    @click="fecharRecados">✕</button>
          </header>

          <div class="modal__corpo">
            <!-- 🚨 ESTA FRASE DIZIA "e não se apagam", E PASSOU A SER
                 MENTIRA em 11/11 (`M12`): ele pediu o excluir no mesmo dia. O
                 texto era verdadeiro quando escrito, e é justamente isso que
                 faz o defeito -- a entrega seguinte precisa voltar para
                 matá-lo. -->
            <p class="nota pequeno">
              Ficam no MoviZap, com autor e hora. <strong>Não vão para a OS</strong>
              do Harmonit. Excluir mantém o registro de quem escreveu e de quem
              excluiu.
            </p>

            <ul v-if="ficha && ficha.observacoes && ficha.observacoes.length"
                class="recados">
              <BalaoDeRecado v-for="o in [...ficha.observacoes].reverse()"
                             :key="o.id" :recado="o" :quando="quando"
                             :sou-owner="souOwner" :pode-apagar="true"
                             @apagar="apagarRecado" />
            </ul>
            <p v-else class="nota pequeno">Nenhuma observação ainda.</p>
          </div>

          <!-- 🔵 13/11: a área de escrever recebe o arrasto. ⚠️ `.prevent` no
               `dragover` é obrigatório: sem ele o navegador abre o arquivo numa
               aba e o painel desaparece. -->
          <div
            class="modal__rodape modal__rodape--escrever"
            :class="{ 'escrever--arrastando': arrastandoAnexo > 0 }"
            @dragenter="aoArrastarEntrarAnexo"
            @dragover="aoArrastarSobreAnexo"
            @dragleave="aoArrastarSairAnexo"
            @drop="aoSoltarAnexo"
          >
            <p v-if="arrastandoAnexo > 0" class="nota pequeno">
              Solte para anexar — o recado continua indo pelo botão.
            </p>
            <textarea v-model="recado" rows="2" :disabled="enviandoRecado"
                      placeholder="o que a operação precisa saber sobre esta OS"
                      aria-label="Escrever observação"></textarea>
            <div class="linha">
              <!-- 🔵 05/11, ele: *"botao de anexo feio, coloca mais bonito"*.
                   🚨 O `<input type="file">` NAO SE ESTILIZA de verdade -- cada
                   navegador desenha o proprio botao e o proprio texto
                   ("Nenhum arquivo selecionado"), e nada de CSS alcanca isso.
                   O padrao e esconder o campo e usar um `<label>` como botao:
                   o clique no rotulo abre o seletor nativo, sem JavaScript.
                   ⚠️ ESCONDER COM `display: none` TIRARIA O CAMPO DO TECLADO.
                   Ele fica na tela, de 1px e transparente, e o `:focus` do
                   campo acende o rotulo -- quem navega por Tab continua vendo
                   onde esta.
                   ⚠️ A lista branca continua no `accept`: recusar depois de
                   subir desperdica o tempo de quem opera. -->
              <input id="anexo-do-recado" class="campo-de-arquivo" type="file"
                     accept=".pdf,.jpg,.jpeg,.png,.webp,.heic,.doc,.docx,.xls,.xlsx,.csv,.txt"
                     @change="escolherAnexo" />
              <label class="botao botao--contorno anexo__rotulo"
                     for="anexo-do-recado">
                <i class="bi bi-paperclip" aria-hidden="true"></i>
                <span>{{ anexoEscolhido ? 'Trocar arquivo' : 'Anexar' }}</span>
              </label>
              <!-- ⚠️ O nome do escolhido fica A VISTA: o seletor nativo fecha e
                   quem escolheu nao tem outra confirmacao de que o arquivo
                   entrou. -->
              <span v-if="anexoEscolhido" class="anexo__escolhido"
                    :title="anexoEscolhido.name">
                {{ anexoEscolhido.name }}
                <button class="anexo__tirar" type="button"
                        aria-label="Tirar o arquivo escolhido"
                        @click="anexoEscolhido = null">✕</button>
              </span>
              <button class="botao botao--primario" type="button"
                      :disabled="enviandoRecado || (!recado.trim() && !anexoEscolhido)"
                      @click="salvarRecadoComAnexo">
                {{ enviandoRecado ? 'Salvando…' : 'Salvar' }}
              </button>
            </div>
            <!-- 🔵 05/11, ele: *"esses comentarios pode apagar, nao
                 precisamos deles"*. Saiu o aviso de que o anexo nao tem backup.
                 🚨 O FATO CONTINUA VERDADE: a pasta dos anexos vive fora do
                 `movizap_painel` e o backup leva o BANCO -- a linha com o
                 caminho sobrevive, o arquivo nao. O que saiu foi a tela dizer
                 isso; esta escrito na migracao 091 e no doc.
                 ⚠️ E O CAMINHO DE DISCO NAO SE ESCREVE NESTE COMENTARIO: comentario
                 de HTML entra no `html()` renderizado, e a trava do anexo
                 procura exatamente por ele para provar que nao sai na tela.
                 O proprio arquivo ja avisava isso sobre outra palavra, e eu
                 repeti o erro. -->
            <p v-if="erroDoRecado" class="aviso aviso--erro" role="alert">
              {{ erroDoRecado }}
            </p>
          </div>
        </div>
      </div>

      <!-- ====== A CAIXA DO AVISO AO CLIENTE (17/11) ======
           🚨 POR CIMA DE TODOS (`.modal--disparo`, +30): é a única caixa desta
           tela que manda mensagem irreversível, e uma caixa invisível atrás de
           outra já foi defeito aqui em 05/11. -->
    <!-- ====== D2: "NÃO ENVIEI O AVISO", COM O MOTIVO ======
         ⚠️ CAIXA SEPARADA DA DO DISPARO, de propósito: aquela pergunta se
         envia; esta informa que NÃO foi enviado. Misturar as duas faria a
         mesma caixa às vezes perguntar e às vezes avisar.
         🚨 E O CARD ANDOU: o texto diz isso em primeiro lugar, senão o
         operador desfaz um movimento que deu certo. -->
    <div v-if="naoEnviei" class="modal modal--disparo" role="dialog"
         aria-modal="true" aria-label="O aviso ao cliente não foi enviado">
      <div ref="caixaDoNaoEnviei" tabindex="-1"
           class="modal__caixa painel__dialogo--disparo">
        <header class="modal__topo">
          <strong>Não enviei o aviso ao cliente</strong>
          <span class="pequeno fraco">OS {{ naoEnviei.os }}</span>
        </header>
        <div class="modal__corpo">
          <p>
            O card foi movido. O que <strong>não</strong> aconteceu foi o
            aviso ao cliente: {{ naoEnviei.motivo }}
          </p>
          <!-- 🔵 *"informar na caixa para que o operador possa corrigilo ou
               enviar a mao"*: sem o número como está na OS, quem vai corrigir
               tem de abrir o ERP para descobrir o que está escrito lá. -->
          <p v-if="naoEnviei.numero_bruto" class="pequeno">
            Na OS está escrito: <code>{{ naoEnviei.numero_bruto }}</code>
          </p>
          <ul v-if="naoEnviei.chaves.length" class="pequeno">
            <li v-for="c in naoEnviei.chaves" :key="c">{{ c }}</li>
          </ul>
          <!-- 🆕 10/12, dele: *"que o operador tenha informações se ele mesmo
               pode arrumar ou me chamar"*. A frase fixa "Corrija a OS" saiu:
               ela mentia quando a causa era canal, FPSL ou texto da etapa. -->
          <p v-if="naoEnviei.como" class="pequeno">
            <strong>{{ naoEnviei.quem === 'iago' ? 'Precisa do Iago.' : 'Você pode resolver.' }}</strong>
            {{ naoEnviei.como }}
            <!-- 🆕 10/12 (preventivo 6, dele): o "?" com o porquê, em uma ou
                 duas frases, vindo do servidor. -->
            <button v-if="naoEnviei.porque" type="button"
                    class="botao botao--fantasma botao--icone botao--pequeno painel__porque"
                    :aria-expanded="naoEnviei.verPorque"
                    aria-label="Por que isso acontece?" title="Por que isso acontece?"
                    @click="naoEnviei.verPorque = !naoEnviei.verPorque">
              <i class="bi bi-question-circle" aria-hidden="true"></i>
            </button>
          </p>
          <p v-if="naoEnviei.verPorque && naoEnviei.porque" class="pequeno fraco">
            {{ naoEnviei.porque }}
          </p>
          <!-- ⚠️ `v-if` PRÓPRIO, e não `v-else`: o parágrafo do porquê fica
               entre os dois, e um `v-else` grudaria nele (a frase mentirosa
               voltava com o "?" fechado -- o teste de 10/12 pegou). -->
          <p v-if="!naoEnviei.como" class="pequeno fraco">
            Corrija a OS e mova o card de novo, ou fale com o cliente pela
            conversa.
          </p>
          <p v-if="naoEnviei.iago_avisado" class="pequeno fraco">
            O Iago já recebeu este aviso pelo WhatsApp.
          </p>
        </div>
        <div class="modal__rodape">
          <!-- 🆕 10/12 (preventivo 2): só quando o FPSL não respondeu, e só
               enquanto restam tentativas. A espera aparece no próprio botão. -->
          <button v-if="naoEnviei.causa === 'ficha' && naoEnviei.passagem_id && naoEnviei.restam > 0"
                  class="botao botao--contorno" type="button"
                  :disabled="naoEnviei.tentando || naoEnviei.espera_s > 0"
                  @click="tentarDeNovo">
            <i class="bi bi-arrow-clockwise" aria-hidden="true"></i>
            {{ naoEnviei.tentando ? 'Tentando…'
               : naoEnviei.espera_s > 0 ? `Tentar de novo (${naoEnviei.espera_s} s)`
               : `Tentar de novo (${naoEnviei.restam})` }}
          </button>
          <button class="botao botao--primario" type="button"
                  @click="fecharNaoEnviei">Entendi</button>
        </div>
      </div>
    </div>

    <div v-if="disparoAberto" class="modal modal--disparo" role="dialog"
         aria-modal="true" aria-label="Aviso ao cliente">
      <div ref="caixaDoDisparo" tabindex="-1"
           class="modal__caixa painel__dialogo--disparo">
        <header class="modal__topo">
          <strong>Deseja enviar aviso ao cliente?</strong>
          <span v-if="disparoAberto.titulo" class="pequeno fraco">
            {{ disparoAberto.titulo }}
          </span>
        </header>

        <div class="modal__corpo">
          <!-- ====== D4: UM PASSO, NÃO DOIS (04/12) ======
               🔵 Dele: *"o item 3, ao clicar em Sim, deve enviar - foi feito
               para isso"*.

               🚨 ERAM DOIS CLIQUES E O PRIMEIRO NÃO ENVIAVA NADA: o botão
               dizia "Sim, ver a mensagem" e só trocava o passo. Quem lia
               "Sim" achava que tinha enviado -- e ninguém tinha sido avisado.

               ⚠️ A MENSAGEM CONTINUA À VISTA ANTES DE SAIR, que é a regra do
               servidor: o que se vê é o que o cliente recebe. O que mudou é
               que ela já está aqui no primeiro momento, em vez de atrás de um
               clique que parecia confirmação. -->
          <p>Esta etapa tem mensagem para o cliente. Nada foi enviado ainda.</p>

          <!-- ⚠️ PARA QUEM VAI, À VISTA: quem envia precisa ver o
               destinatário, e o número não é editável de propósito. -->
          <p class="pequeno fraco">
            Vai para <strong>{{ disparoAberto.telefone }}</strong>
            <span v-if="disparoAberto.destinatario">
              ({{ disparoAberto.destinatario }})
            </span>
          </p>
          <textarea v-model="textoDoDisparo" rows="6"
                    :maxlength="TETO_DO_DISPARO"
                    :disabled="enviandoDisparo"
                    aria-label="Mensagem que será enviada ao cliente"></textarea>
          <p class="pequeno fraco">
            {{ textoDoDisparo.length }}/{{ TETO_DO_DISPARO }}
          </p>

          <!-- 🚨 O QUE A MENSAGEM NÃO TEM, DITO AQUI. O servidor avisa quando
               a etapa usa o código de transporte e a OS está sem ele: a
               mensagem sai, e quem envia tem de saber que sai sem o código. -->
          <p v-for="a in (disparoAberto.avisos || [])" :key="a"
             class="aviso aviso--atencao">{{ a }}</p>

          <p v-if="erroDoDisparo" class="aviso aviso--erro">{{ erroDoDisparo }}</p>
        </div>

        <div class="modal__rodape">
          <!-- 🔵 *"Se clicar não, não envia nada"* -- e o card registra que
               ninguém foi avisado, por decisão dele. -->
          <button class="botao botao--contorno" type="button"
                  :disabled="enviandoDisparo"
                  @click="responderDisparo(false)">Não enviar</button>
          <!-- 🚨 UM CLIQUE, E ELE ENVIA. 🔵 *"o item 3, ao clicar em Sim, deve
               enviar - foi feito para isso"* (04/12). O botão de antes dizia
               "Sim, ver a mensagem" e só trocava de passo: quem lia "Sim"
               achava que havia enviado, e ninguém tinha sido avisado. -->
          <button class="botao botao--primario" type="button"
                  :disabled="enviandoDisparo || !textoDoDisparo.trim()"
                  @click="responderDisparo(true)">
            {{ enviandoDisparo ? 'Enviando…' : 'Enviar' }}
          </button>
        </div>
      </div>
    </div>

      <!-- ====== O CARD DO AGENDAMENTO NÃO ESTÁ NA COLUNA CORRETA (26/11) ======
           🔵 Ele, ao desenhar o "Ir para o card" da `ATD_7.1`: *"se tiver
           fora, ao clicar no botão, pode aparecer caixa de diálogo ... e depois
           do 'OK' abrir com a coluna que ele estiver em foco - ou até já com o
           filtro da OS"*.
           🚨 DIZER ONDE ESTÁ É O PONTO. Levar calado para outra coluna faria o
           operador achar que o agendamento está em "Serviço Agendado" quando
           não está -- e a `ATD_7.1` manda o link justamente porque é de lá que
           o compromisso saiu. -->
      <div v-if="apontado" class="modal modal--aviso" role="dialog"
           aria-modal="true" aria-label="O card não está na coluna esperada">
        <div class="modal__caixa modal__caixa--curta">
          <header class="modal__topo">
            <strong>O card do agendamento não está na coluna correta</strong>
          </header>
          <div class="modal__corpo">
            <p v-for="f in apontado.fora" :key="f.os">
              A <strong>OS {{ f.os }}</strong> está em
              <strong>{{ f.coluna.titulo }}</strong>.
            </p>
            <!-- ⚠️ OS que não está em coluna NENHUMA é outro caso, e tem outra
                 saída: o filtro "só abertas" nasce ligado, então OS fechada
                 simplesmente não está no quadro. -->
            <p v-if="apontado.ausentes.length">
              <span v-if="apontado.ausentes.length === 1">
                A <strong>OS {{ apontado.ausentes[0] }}</strong> não está neste
                quadro.
              </span>
              <span v-else>
                As OS <strong>{{ apontado.ausentes.join(', ') }}</strong> não
                estão neste quadro.
              </span>
              O filtro <strong>só abertas</strong> esconde OS já fechada.
            </p>
          </div>
          <div class="modal__rodape">
            <button v-if="apontado.ausentes.length" class="botao botao--contorno"
                    type="button" @click="desligarSoAbertas">
              Mostrar também as fechadas
            </button>
            <button class="botao botao--primario" type="button"
                    @click="fecharApontado">Ok</button>
          </div>
        </div>
      </div>

      <!-- ============ O AVISO AO ENTRAR NA ETAPA (Área B) ============ -->
    <div v-if="avisoDaEtapa" class="modal modal--aviso" role="dialog"
         aria-modal="true"
         aria-label="Aviso da etapa">
      <div ref="caixaDoAviso" tabindex="-1" class="modal__caixa modal__caixa--curta">
        <header class="modal__topo">
          <strong>{{ avisoDaEtapa.titulo }}</strong>
        </header>
        <div class="modal__corpo">
          <p>
            Esta etapa tem <strong>checklist</strong>. Ele fica
            <strong>dentro do card</strong> — abra o card para ver o que fazer.
          </p>
        </div>
        <div class="modal__rodape">
          <button class="botao botao--primario" type="button"
                  @click="fecharAvisoDaEtapa">Ok</button>
        </div>
      </div>
    </div>

      <!-- ================= O CARD ABERTO ================= -->
      <div v-if="cardAberto" class="modal" role="dialog" aria-modal="true"
           :aria-label="`OS ${cardAberto.numero_ordem}`"
           @click.self="fecharCard">
        <div ref="caixaDoCard" tabindex="-1"
             class="modal__caixa painel__dialogo">
          <!-- ============ 1. O TOPO: quem e esta OS, e o fechar ============
               🔵 05/11, proposta A: o CLIENTE e a primeira coisa, em corpo de
               titulo, e os identificadores descem para a linha de baixo. O
               modal tem 1000px, entao aqui o nome vem INTEIRO -- e e o lugar
               onde ele vem inteiro, porque no card de 248px ele corta em duas
               linhas (11 dos 15 nomes do quadro passam de 24 caracteres). -->
          <header class="modal__topo">
            <div class="modal__quem">
              <h2 class="modal__cliente">
                {{ cardAberto.cliente || `cliente ${cardAberto.cliente_id || '?'}, fora do nosso cadastro` }}
              </h2>
              <p class="modal__ident">
                <strong class="modal__os">OS {{ cardAberto.numero_ordem }}</strong>
                <!-- 🔵 AREA E: o termo tambem no aberto, onde quem vai agir
                     precisa dele para achar o papel. ⚠️ Nulo em 1 de cada 7, e
                     ai nao aparece nada. -->
                <span v-if="cardAberto.termo" class="modal__termo">TERMO {{ cardAberto.termo }}</span>
                <span class="modal__risco" aria-hidden="true"></span>
                <span>{{ cardAberto.tipo_nome || 'tipo não lido' }}</span>
                <template v-if="cardAberto.placas && cardAberto.placas.length">
                  <span class="modal__risco" aria-hidden="true"></span>
                  <span>{{ cardAberto.placas.map((p) => p.placa).join(' · ') }}</span>
                </template>
              </p>
            </div>
            <button class="modal__fechar" type="button"
                    aria-label="Fechar" @click="fecharCard">✕</button>
          </header>

          <!-- ============ 2. A FAIXA: SO LEITURA ============
               🚨 OS DOIS CONTROLES QUE ESCREVEM NO ERP SAIRAM DAQUI em 05/11, e
               foi o defeito de desenho que ele apontou: a faixa punha cinco
               medidas de leitura e dois `<select>` de ESCRITA com o mesmo
               rotulo em caixa-alta e o mesmo peso -- e a frase que avisa da
               escrita estava no PE, a uma tela de distancia dos controles que
               ela descreve. Agora a faixa so informa, e os dois descem para o
               pe, ao lado do aviso.

               ⚠️ E *"Previsao de entrega"* saiu da faixa: ela gastava um slot de
               medida para dizer, numa nota, que a medida nao vale (*"hoje igual
               a abertura"*). No lugar entrou *"Aberta"*, que e o que o dado e.
               🔵 A previsao volta quando a frente do aviso previo a mover em
               +90 dias -- e ai ela sera uma medida de verdade. -->
          <div class="modal__faixa">
            <div class="faixa__medida">
              <span class="faixa__rotulo">Etapa agora</span>
              <strong>{{ nomeDaSituacao(cardAberto.situacao_id) }}</strong>
            </div>
            <div class="faixa__medida">
              <span class="faixa__rotulo">Nesta etapa</span>
              <!-- 🔵 Bloco C. ⚠️ "nao medido" quando nao ha passagem: a
                   `os_passagem` comecou em 29/10. 🔵 E o ambar da variante C
                   aparece aqui tambem, pela mesma regua do card. -->
              <strong :class="{ 'faixa__parado': paradoDemais(cardAberto) }">
                {{ duracao(cardAberto.etapa_desde) || 'não medido' }}
              </strong>
            </div>
            <div class="faixa__medida">
              <span class="faixa__rotulo">Total da OS</span>
              <strong>{{ duracao(cardAberto.criada_em) || '—' }}</strong>
            </div>
            <div class="faixa__medida">
              <span class="faixa__rotulo">Status no ERP</span>
              <strong>{{ cardAberto.status_str || '—' }}</strong>
            </div>
            <div class="faixa__medida">
              <span class="faixa__rotulo">Prioridade</span>
              <!-- ⚠️ LEITURA: quem muda e o `<select>` do pe. O valor vem da
                   ficha lida ao vivo; antes dela chegar, vale o que o card
                   trouxe do cache. -->
              <strong :class="{ 'faixa__parado': prioridadeDeExcecao(cardAberto) }">
                {{ (ficha && ficha.prioridades && ficha.prioridades[ficha.prioridade])
                   || cardAberto.prioridade_nome || '—' }}
              </strong>
            </div>
            <div class="faixa__medida">
              <span class="faixa__rotulo">Aberta</span>
              <strong>{{ quando(cardAberto.criada_em) }}</strong>
            </div>
          </div>

          <!-- ============ 3. O CORPO: duas colunas, UMA rolagem ============
               🚨 TRES COISAS QUE ESTAVAM ERRADAS AQUI, as tres medidas em 05/11:

               1. O checklist, as observacoes e as passagens eram filhos DIRETOS
                  da `.modal__caixa`, que tem `padding: 0` de proposito -- e
                  nenhuma das tres definia padding. O miolo util do modal ficava
                  rente as bordas enquanto o topo, o pe e os temas respiravam.
               2. O teto de rolagem (`max-height: 60vh`) estava no
                  `.modal__corpo`, que continha SO os temas. As tres secoes que
                  crescem de verdade estavam fora dele, sem teto -- o comentario
                  dizia que o teto existia *"para o pe nao fugir da tela"*, e ele
                  guardava justo o bloco de tamanho previsivel.
               3. Duas rolagens empilhadas: a do `.modal` e a do `.modal__corpo`.

               Agora: a caixa tem altura fixa, topo e pe sao `flex: none`, e SO
               este corpo rola. ⚠️ `min-height: 0` e o que faz isso funcionar
               em flex -- sem ele o corpo se recusa a encolher e o pe sai da tela.

               🔵 E duas colunas: a ESQUERDA e o que se FAZ, a DIREITA e o que se
               LE. Empilhadas, as duas metades mais altas do modal somavam; lado
               a lado, a altura cai quase a metade. -->
          <div class="modal__corpo modal__corpo--duas">
            <div class="modal__coluna modal__coluna--fazer">
              <p class="modal__secao">O trabalho</p>
<section v-if="checklist.length || carregandoCheck"
                     class="modal__recados modal__painel">
              <h3>
                Checklist desta etapa
                <span class="pilula">{{ feitosDoCheck }} de {{ checklist.length }}</span>
              </h3>

              <p v-if="carregandoCheck" class="nota pequeno">lendo…</p>

              <ul v-else class="modal__passagens">
                <li v-for="i in checklist" :key="i.id">
                  <label class="check__linha">
                    <input type="checkbox" :checked="i.feito"
                           @change="marcarItem(i)" />
                    <span :class="{ 'check__feito': i.feito }">{{ i.texto }}</span>
                  </label>
                  <span v-if="i.feito" class="nota pequeno">
                    {{ i.feito_por || 'sem autor' }}<span v-if="i.feito_em">, {{ quando(i.feito_em) }}</span>
                  </span>
                  <!-- 🚨 Só o item AVULSO sai. O da lista da etapa se tira no
                       modelo, e a recusa do servidor diz isso por extenso. -->
                  <button v-if="i.avulso" class="botao botao--pequeno botao--fantasma"
                          type="button" title="Remover este item"
                          @click="removerItem(i)">✕</button>
                </li>
              </ul>

              <div class="modal__pe">
                <input v-model="itemNovo" class="campo__entrada"
                       placeholder="+ Adicionar item"
                       aria-label="Acrescentar item ao checklist deste card"
                       @keyup.enter="acrescentarItem" />
                <button class="botao" type="button" :disabled="!itemNovo.trim()"
                        @click="acrescentarItem">Adicionar</button>
              </div>

              <p v-if="erroDoCheck" class="aviso aviso--erro" role="alert">
                {{ erroDoCheck }}
              </p>

                          </section>
<section class="modal__recados modal__painel">
              <h3>
                Observações
                <span class="pilula">{{ ((ficha && ficha.observacoes) || []).length }}</span>
              </h3>
              <div class="modal__pe">
                <button class="botao" type="button" @click="abrirRecados">
                  Abrir observações
                </button>
              </div>
                          </section>

<!-- 🔵 ABAIXO DE OBSERVAÇÕES, como ele desenhou. A seção só existe quando a
     etapa pede o campo, ou quando já há valor escrito para mostrar. -->
<section v-if="campoDaEtapa || camposJaEscritos.length"
                     class="modal__recados modal__painel">
              <h3>{{ campoDaEtapa ? campoDaEtapa.rotulo : 'Códigos desta OS' }}</h3>

              <!-- O que já foi escrito, de qualquer etapa. -->
              <ul v-if="camposJaEscritos.length" class="modal__passagens">
                <li v-for="c in camposJaEscritos" :key="c.chave">
                  <strong>{{ c.rotulo }}:</strong> {{ c.valor }}
                  <span class="nota pequeno">
                    {{ c.quem || 'sem autor' }}<span v-if="c.em">, {{ quando(c.em) }}</span>
                  </span>
                </li>
              </ul>

              <template v-if="campoDaEtapa">
                <p class="nota pequeno">{{ campoDaEtapa.ajuda }}</p>
                <div class="modal__pe">
                  <input v-model="campoNovo" class="campo__entrada"
                         :placeholder="campoDaEtapa.rotulo"
                         :aria-label="campoDaEtapa.rotulo + ' desta OS'"
                         @keyup.enter="salvarCampoDaEtapa" />
                  <button class="botao" type="button"
                          :disabled="!campoNovo.trim() || salvandoCampo"
                          @click="salvarCampoDaEtapa">Gravar</button>
                </div>
                <!-- ⚠️ A TELA DIZ QUE NÃO VAI PARA O HARMONIT, pela mesma razão
                     da observação: quem escreve um código precisa saber se ele
                     chegou ao ERP, e ele não chega. -->
                <p class="nota pequeno">
                  Fica registrado aqui e vira observação no card.
                  Não vai para a OS do Harmonit.
                </p>
              </template>

              <p v-if="erroDoCampo" class="aviso aviso--erro" role="alert">
                {{ erroDoCampo }}
              </p>
                          </section>
            </div>

            <div class="modal__coluna modal__coluna--ler">
              <p class="modal__secao">A OS no Harmonit</p>
<section class="modal__temas modal__painel">
              <p v-if="lendoFicha" class="nota pequeno">Lendo a OS no Harmonit…</p>
              <!-- 🚨 ERRO, NÃO FICHA VAZIA: ficha vazia é indistinguível de OS
                   sem dados, e o operador concluiria que não há o que ver. -->
              <p v-else-if="erroDaFicha" class="aviso aviso--erro" role="alert">
                {{ erroDaFicha }}
              </p>
              <!-- 🆕 10/12 (preventivos 5 e 6, dele): o aviso ao cliente vai
                   falhar, dito ANTES de mover, com o "?" do porquê. -->
              <div v-if="avisoPrevisto" class="aviso aviso--atencao painel__aviso-previsto"
                   role="status">
                <span>
                  <strong>O aviso ao cliente não vai sair:</strong>
                  <template v-if="avisoPrevisto.telefone">
                    {{ avisoPrevisto.telefone.motivo }}.
                  </template>
                  <template v-for="e in avisoPrevisto.etapas" :key="e.situacao_id">
                    em “{{ e.nome }}”, falta {{ e.faltando.join(', ') }}.
                  </template>
                  <button type="button"
                          class="botao botao--fantasma botao--icone botao--pequeno painel__porque"
                          :aria-expanded="verPorqueAviso"
                          aria-label="Por que isso acontece?" title="Por que isso acontece?"
                          @click="verPorqueAviso = !verPorqueAviso">
                    <i class="bi bi-question-circle" aria-hidden="true"></i>
                  </button>
                </span>
                <span v-if="verPorqueAviso" class="pequeno">
                  {{ avisoPrevisto.telefone ? avisoPrevisto.telefone.porque : '' }}
                  {{ avisoPrevisto.etapas.length ? avisoPrevisto.porque_dado : '' }}
                </span>
              </div>

              <div class="temas__abas" role="tablist">
                <button v-for="t in temas" :key="t.chave" type="button"
                        role="tab" class="temas__aba"
                        :class="{ 'temas__aba--ativa': temaAberto === t.chave,
                                  'temas__aba--apagada': !t.ligado }"
                        :aria-selected="temaAberto === t.chave"
                        :disabled="!t.ligado"
                        @click="temaAberto = t.chave">
                  <strong>{{ t.titulo }}</strong>
                  <span class="temas__resumo">{{ t.resumo }}</span>
                </button>
              </div>

              <div v-for="t in temas" :key="`c-${t.chave}`" class="temas__corpo">
                <template v-if="temaAberto === t.chave">
                  <!-- ⚠️ VAZIO É DITO, não deixado em branco: a solução técnica é
                       nula na maioria das OS, e uma caixa branca parece defeito. -->
                  <p v-if="t.vazio" class="nota pequeno">{{ t.resumo }}</p>

                  <pre v-else-if="t.texto" class="temas__texto">{{ t.texto }}</pre>

                  <!-- os dados do chamado, com RÓTULO e nunca a chave do Bitrix -->
                  <dl v-else-if="t.respostas && t.respostas.length"
                      class="temas__respostas">
                    <template v-for="r in t.respostas" :key="r.nome">
                      <dt>{{ r.rotulo }}</dt>
                      <dd>{{ Array.isArray(r.valor) ? r.valor.join(' · ') : r.valor }}</dd>
                    </template>
                  </dl>

                  <ul v-else-if="t.agendamentos && t.agendamentos.length"
                      class="temas__respostas">
                    <li v-for="a in t.agendamentos" :key="a.agendamento_id">
                      {{ a.nome || `usuário ${a.usuario_id}` }} —
                      <template v-if="a.janela">{{ a.janela }} · </template>compromisso {{ a.agendamento_id }}
                    </li>
                  </ul>

                  <p v-else class="nota pequeno">{{ t.resumo }}</p>
                </template>
              </div>
            </section>
              <p class="modal__secao">O histórico</p>
<section class="modal__log modal__painel">
              <h3>Passagens de etapa</h3>
              <p v-if="lendoPassagens" class="nota pequeno">Lendo…</p>
              <!-- 🚨 O HARMONIT NÃO REGISTRA SITUAÇÃO na linha do tempo: este log
                   é nosso, e começou a existir em 29/10. Dizer isso é o que
                   impede a tela de parecer que a OS nunca se moveu. -->
              <!-- 🔵 05/11, ele: *"nao precisam mante-los no card"*. A explicacao
                 saiu -- *"O Harmonit nao guarda a situacao na linha do tempo,
                 este log e nosso e comecou em 29/10, entao OS movida antes
                 disso nao aparece aqui"*.
                 ⚠️ FICOU O ESTADO, sem a licao: painel com cabecalho e nada
                 embaixo parece defeito, e *"nenhuma passagem registrada"* e
                 fato, nao comentario. Se ele quiser o painel muda, e uma linha.
                 🚨 O QUE A EXPLICACAO SEGURAVA, e agora nao segura mais: quem
                 abrir uma OS antiga vai ver zero passagens e pode concluir que
                 a OS nunca se moveu. A `os_passagem` comecou em 29/10, e isso
                 continua verdade -- deixou de estar escrito. -->
              <p v-else-if="!passagens.length" class="nota pequeno">
                Nenhuma passagem registrada.
              </p>
              <ul v-else class="modal__passagens">
                <li v-for="p in passagens" :key="p.id">
                  <span class="nota pequeno">{{ quando(p.em) }}</span>
                  <span>
                    {{ nomeDaSituacao(p.de_situacao) }} →
                    <strong>{{ nomeDaSituacao(p.para_situacao) }}</strong>
                  </span>
                  <span class="pilula">{{ p.quem || 'sem autor' }}</span>
                  <span v-if="!p.ok" class="card__alerta">
                    recusada: {{ p.erro }}
                  </span>
                </li>
              </ul>
            </section>
            </div>
          </div>

          <!-- ============ 4. O PE: onde se AGE ============
               🚨 O AVISO FICA JUNTO DO GESTO QUE ELE DESCREVE. Antes a frase
               vivia aqui e os dois `<select>` viviam na faixa, no alto. E a
               frase estava em `.apagado` (#94A3B8, **2,56:1** sobre branco),
               que e justamente a classe que falha a norma -- o aviso de escrita
               no ERP era o texto menos legivel do modal. -->
          <footer class="modal__rodape">
            <div class="modal__agir">
              <label v-if="quadro.pode_mover && cardAberto.numero_ordem"
                     class="faixa__campo">
                <span class="faixa__rotulo">Mover para</span>
                <select :value="String(cardAberto.situacao_id)"
                        :disabled="movendo !== null
                                  && movendo === cardAberto.numero_ordem"
                        @change="moverDoModal($event.target.value)">
                  <option v-for="o in opcoesDeMover()" :key="o.chave"
                          :value="o.valor">{{ o.titulo }}</option>
                </select>
              </label>

              <!-- 🚨 Mudar a prioridade ESCREVE A OS INTEIRA no Harmonit. -->
              <label v-if="ficha && ficha.prioridades" class="faixa__campo">
                <span class="faixa__rotulo">Prioridade</span>
                <select :value="ficha.prioridade" :disabled="salvando"
                        @change="mudarPrioridade(Number($event.target.value))">
                  <option v-for="(rot, id) in ficha.prioridades" :key="id"
                          :value="Number(id)">{{ rot }}</option>
                </select>
              </label>

              <!-- 🔵 05/11, ele: *"esse tbm"*. Saiu o aviso
                   *"Mover de etapa escreve a situacao na OS do Harmonit. Mudar
                   a prioridade reescreve a OS inteira"*.
                   🚨 E O QUE SAIU ERA O UNICO AVISO NA TELA: mover card **nao tem
                   confirmacao** -- o arrasto e o `select` escrevem no ERP na
                   hora, e a tela so fala depois, quando a escrita FALHA
                   (`erroDeMover`). O comportamento nao mudou; o aviso previo
                   deixou de existir.
                   ⚠️ Os dois controles seguem aqui no pe, juntos, que foi o
                   motivo de trazer o aviso para ca -- e o motivo continua
                   valendo para a POSICAO deles, ainda que a frase tenha saido.
                   ⚠️ O que o ERP recebe nao mudou: `gravar_situacao_da_os`
                   grava a situacao, e `gravar_prioridade_da_os` reescreve a OS
                   inteira (`SalvarOrdemServico`). -->
            </div>

            <div class="modal__acoes">
              <button v-if="cardAberto.id" class="botao botao--contorno"
                      type="button" @click="verNaFRM(cardAberto)">
                Ver o chamado em Solicitações
              </button>
              <button class="botao" type="button" @click="fecharCard">Fechar</button>
            </div>
          </footer>
        </div>
      </div>
    </template>
    <MoverEmGrupo v-if="grupoAberto" :colunas="quadro?.colunas || []" :cards="todosOsCards"
                  @fechar="grupoAberto = false" @movido="carregar" />
    <VisitaImprodutiva v-if="visitaAberta" :cards="todosOsCards"
                       @fechar="visitaAberta = false" />
  </div>
</template>

<style scoped>
/* 🆕 10/12 (F18): o topo mora no `CabecalhoDoPainel`. 🚨 Saíram daqui as
   regras de `.tela__cabecalho` (flex em LINHA, `flex-end`) e a
   `.cabecalho__identidade` em COLUNA — esta última é que derrubava o "?" para
   baixo do nome. E não podem voltar: o `scoped` desta tela alcança a RAIZ do
   componente filho (o `<header class="tela__cabecalho">`), e uma linha aqui
   juntaria de novo as duas linhas do cabeçalho. */
.faixa__nota { font-size: var(--txt-xs); color: var(--texto-apagado); }
.card__data { font-size: var(--txt-xs); color: var(--texto-fraco); }
@media (max-width: 600px) {
  .painel__busca input { width: 100%; min-width: 0; }
}


/* 🔵 06/11: o casco das faixas de rolagem. `relative` e tudo o que ele
   faz -- as faixas se penduram nele, e o quadro continua sendo o unico
   com `overflow-x`. */
.quadro__casco { position: relative; }
.quadro { display: flex; gap: var(--e-3); overflow-x: auto; padding-bottom: var(--e-3); align-items: flex-start; }

/* 🔵 A BORDA DE CIMA É A COR DA ETAPA — do mockup. A cor vem do `:style`,
   porque são 17 colunas ciclando 6 cores e isso é dado, não folha de estilo. */
/* 🚨 A COLUNA TEM FUNDO, E O CARD E BRANCO -- e isto era um defeito medido
   em 05/11: a `.coluna` e o `.card__abrir` usavam os DOIS `var(--superficie)`,
   que e `#FFFFFF`. Card branco dentro de coluna branca, e a unica separacao
   era uma borda de 1px no tom mais claro da paleta. 🔵 Ele: *"pode dar uma
   elaborada para evidenciar as limitacoes das caixas, talvez espessura ou
   sombreamento"*. O conserto e nos dois lados: a coluna recua para o fundo da
   pagina, e o card ganha borda mais forte e sombra. */
.coluna {
  /* 🔵 05/11: *"o layout dos cards com a fonte maior nao ficou bom, pode
     deixar um pouco mais retangular horizontal do que vertical, vendo 3
     colunas por scroll esta ok"*.
     🚨 A CONTA DOS 3 POR SCROLL, em tela de 1366px: 1366 - 240 (menu) - 24
     (o padding do `meta.largo`) = 1102, menos dois vaos de 12px = 1078 / 3 =
     **359px**. Com 248px o conteudo util do card era 222px e a ~16px caberiam
     ~24 caracteres por linha -- era isso que o deixava alto e estreito.
     ⚠️ Com 360px o util vai a **334px**, e a mediana dos nomes de cliente do
     quadro (28 caracteres) passa a caber em UMA linha. Os de 42 a 56 ainda
     quebram, e por isso o corte em 2 linhas e o `title` continuam. */
  flex: 0 0 360px;
  background: var(--fundo);
  border: var(--borda-fina) solid var(--borda-forte);
  border-top: 3px solid var(--borda-forte);
  border-radius: var(--r-md);
  box-shadow: var(--sombra-1);
  transition: box-shadow .15s ease;
}
.coluna:hover { box-shadow: var(--sombra-1); }
/* ⚠️ Coluna sem card fica mais apagada, mas NUNCA escondida: o contador é a
   informação dela. */
.coluna--vazia { background: var(--superficie-2); box-shadow: none; }
/* 🆕 10/12, dele (mockup aprovado): *a coluna destacada em azul claro vale para
   a FILA DE TRABALHO de todos os painéis* — a 1ª coluna, onde o trabalho
   entra. ⚠️ Vem DEPOIS da `--vazia` (fila vazia continua azul) e ANTES da
   `--alvo`, que tem de ganhar durante o arrasto. */
.coluna--fila { background: var(--acento-suave); border-color: var(--acento-borda); }
/* 🚨 O ALVO ACESO: sem retorno visual não há como saber se a coluna aceita o
   solto. ⚠️ E não é só cor -- a borda engrossa, para quem não distingue cor
   também ver. */
.coluna--alvo {
  background: var(--acento-suave, var(--superficie-2));
  outline: 2px dashed var(--acento);
  outline-offset: -2px;
}

.coluna__nome { line-height: 1.3; }

.painel__desde { font-size: var(--txt-xs); color: var(--texto-fraco); }
/* Nota neutra: informa, nao alarma. Ver o comentario no `template`. */
.aviso--nota {
  background: var(--superficie-2);
  border: var(--borda-fina) solid var(--borda);
  color: var(--texto-fraco);
}
.painel__interruptor {
  display: flex; align-items: center; gap: var(--e-1);
  min-height: var(--altura-toque);
  font-size: var(--txt-xs); color: var(--texto-fraco);
  cursor: pointer;
}
/* 🚨 Colapsada fica ESTREITA, não invisível: o contador continua à vista. */
/* ⚠️ A fechada acompanha, mas nao proporcionalmente: ela so mostra o nome
   da etapa e o contador, e 280px ja sobra para o nome mais comprido das 17. */
.coluna--fechada { flex: 0 0 280px; }
/* 🔵 15/12 (item 6): a coluna SEM card é uma faixa estreita -- nome na vertical e o zero.
   ⚠️ Continua com corpo e com o alvo de soltar (altura mínima abaixo): é destino que
   existe. Vem DEPOIS da `--fechada`, porque a vazia nunca fica fechada. */
.coluna--estreita { flex: 0 0 52px; }
.coluna--estreita .coluna__botao {
  flex-direction: column-reverse; justify-content: flex-end; align-items: center;
  gap: var(--e-2); padding: var(--e-2) var(--e-1); min-height: 180px;
}
.coluna--estreita .coluna__nome {
  writing-mode: vertical-rl; white-space: nowrap;
  max-height: 240px; overflow: hidden; text-overflow: ellipsis;
  font-weight: var(--peso-normal); color: var(--texto-fraco);
}
.coluna--estreita .coluna__corpo { padding: var(--e-1); }
.coluna--estreita .coluna__alvo-vazio { min-height: 96px; padding: 0; }

.coluna__titulo { margin: 0; font-size: var(--txt-sm); }
.coluna__botao {
  width: 100%;
  min-height: var(--altura-toque);
  display: flex; align-items: center; justify-content: space-between; gap: var(--e-2);
  padding: var(--e-2) var(--e-3);
  border: 0; border-bottom: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md) var(--r-md) 0 0;
  background: var(--superficie-2);
  color: var(--texto);
  font-size: var(--txt-sm); font-weight: var(--peso-forte);
  text-align: left;
  cursor: pointer;
}
.coluna__botao--fixo { cursor: default; }
.coluna--sem-os .coluna__botao { background: var(--acento-suave); color: var(--acento); }
/* 🚨 A COLUNA APONTADA PELO LINK (26/11). Classe PRÓPRIA, e não a
   `coluna--alvo`: aquela quer dizer "destino do arrasto", e o quadro mentiria
   sobre onde o card vai cair. ⚠️ Só a borda: fundo diferente competiria com o
   realce do arrasto, que é o que importa quando há card na mão. */
.coluna--apontada { border-color: var(--acento); box-shadow: 0 0 0 2px var(--acento-suave); }
.coluna--sem-situacao .coluna__botao { background: var(--aviso-suave); color: var(--aviso); }
/* Cheio = tem card. Ver o comentário no `template`. */
.coluna__conta {
  background: var(--texto);
  color: var(--superficie);
  border: var(--borda-fina) solid var(--texto);
  border-radius: var(--r-full);
  min-width: 22px;
  padding: 0 var(--e-2);
  font-size: var(--txt-xs);
  font-weight: var(--peso-forte);
  text-align: center;
}
.coluna__conta--zero {
  background: var(--superficie);
  color: var(--texto-apagado);
  border-color: var(--borda-forte);
  font-weight: var(--peso-normal);
}
.coluna__corpo { padding: var(--e-3); display: flex; flex-direction: column; gap: var(--e-2); }

/* 🆕 10/12 (F18) — O PADRÃO DO CARD do mockup aprovado (Pagamento técnicos),
   o MESMO das abas (`PainelAba.vue`): o estado vira SELO, com cor de
   significado fixo — neutro = informação · âmbar = atenção (parado demais,
   prazo perto) · vermelho = passou do prazo / alerta. ⚠️ Só ESTILO, por
   `:deep`, e só nesta tela: o `CorpoDoCard` é compartilhado com o Serviço dos
   técnicos. 📏 `--erro` sobre `--erro-suave` dá 4,27:1 (reprova); sobre o
   branco, 4,8:1 — por isso o selo vermelho é branco com letra e borda
   vermelhas. */
.coluna__corpo :deep(.card__etapa),
.coluna__corpo :deep(.card__prazo),
.coluna__corpo :deep(.card__alerta) {
  display: inline-flex; align-items: center; gap: var(--e-1);
  padding: 1px var(--e-2); border-radius: var(--r-full);
  border: var(--borda-fina) solid var(--borda-forte);
  background: var(--superficie); color: var(--texto-fraco);
  font-size: var(--txt-xs); font-weight: var(--peso-forte);
}
.coluna__corpo :deep(.card__etapa--parado),
.coluna__corpo :deep(.card__prazo) {
  background: var(--aviso-suave); color: var(--aviso-texto);
  border-color: var(--aviso-borda);
}
.coluna__corpo :deep(.card__prazo--atrasado),
.coluna__corpo :deep(.card__alerta) {
  background: var(--superficie); color: var(--erro);
  border-color: var(--erro-borda);
}
/* 🚨 ALTURA É O QUE FAZ O ALVO EXISTIR. Uma linha de texto não dá onde soltar,
   e era parte de o arrasto "não ir a lugar algum". ⚠️ O tracejado diz, sem
   depender de cor, que ali se pode soltar. */
.coluna__alvo-vazio {
  margin: 0;
  min-height: 72px;
  display: flex; align-items: center; justify-content: center;
  text-align: center;
  padding: var(--e-2);
  border: var(--borda-fina) dashed var(--borda-forte);
  border-radius: var(--r-sm, 6px);
  font-size: var(--txt-xs);
  color: var(--texto-apagado);
}

.card { display: block; }
/* 🔵 O gesto dele. ⚠️ `grab` no card inteiro, e `grabbing` enquanto arrasta. */
.card[draggable="true"] {
  cursor: grab;
  /* 🚨 ESTA LINHA É O QUE FAZ O ARRASTO EXISTIR, e faltava: no Chrome, apertar
     o botão sobre TEXTO SELECIONÁVEL dentro de um `draggable` inicia uma
     SELEÇÃO DE TEXTO, não o arrasto do elemento. O card é todo texto, então
     qualquer ponto onde se tentasse arrastar selecionava palavras.
     ⚠️ E nenhum teste meu pegou: `trigger('dragstart')` é evento sintético --
     prova que o handler está ligado, não que o navegador começa o arrasto. */
  user-select: none;
  -webkit-user-select: none;
}
.card[draggable="true"]:active { cursor: grabbing; }
/* ⚠️ O texto do card volta a ser selecionável DENTRO do card aberto, que é
   onde alguém copia um número de OS. */
.modal__caixa { user-select: text; }
/* Enquanto a escrita no ERP não voltou, o card fica apagado e o select
   desabilitado -- dois cliques seguidos seriam duas escritas. */
/* O selo do prazo. ⚠️ `--erro` e não vermelho cru, e o texto já diz
   "atrasado": cor sozinha não é portador. */
.card__prazo { display: inline-flex; align-items: center; gap: 4px; }
.card__prazo--atrasado { color: var(--erro); font-weight: 600; }

/* 15/12 (item 1): o card em gravação já está na coluna nova; fica um pouco apagado e
   não aceita outro gesto até a resposta. */
.card--movendo { opacity: .8; pointer-events: none; }
.card__gravando {
  display: inline-flex; align-items: center; margin-top: var(--e-1);
  padding: 1px var(--e-2); border-radius: var(--r-full);
  border: var(--borda-fina) solid var(--acento-borda);
  background: var(--acento-suave); color: var(--acento);
  font-size: var(--txt-xs); font-weight: var(--peso-forte);
}
.card__mover { display: block; margin-top: var(--e-1); }
.card__mover select {
  width: 100%;
  min-height: var(--altura-toque);
  padding: var(--e-1) var(--e-2);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-sm, 6px);
  background: var(--superficie);
  color: var(--texto-fraco);
  font-size: var(--txt-xs);
}
/* 🚨 O CARD E UMA CAIXA, E AGORA SE VE QUE E. Antes: branco dentro de
   coluna branca, com borda no tom mais claro da paleta -- e por isso ele
   pediu *"evidenciar as limitacoes das caixas, talvez espessura ou
   sombreamento"*. Agora sao tres coisas juntas, e nenhuma delas e cor:
   a coluna recuou para `--fundo`, a borda subiu para `--borda-forte`, e
   entrou `--sombra-1`. ⚠️ A BORDA ESQUERDA DE 3px SAIU do card normal: ela
   trazia a cor da etapa, que e a cor da coluna em que o card ja esta. */
.card__abrir {
  width: 100%;
  min-height: var(--altura-toque);
  display: flex; flex-direction: column; gap: var(--e-2);
  padding: var(--e-3);
  text-align: left;
  background: var(--superficie);
  border: var(--borda-fina) solid var(--borda-forte);
  border-radius: var(--r-md);
  /* 🆕 10/12, dele: *"um pouco mais de sombra nas bordas do card"*. */
  box-shadow: var(--sombra-card);
  color: var(--texto);
  cursor: pointer;
}

/* 🔵 A EXCECAO, variante C: a unica cor do card, e ela nunca esta sozinha --
   o tempo da etapa fica ambar e o selo da prioridade vira solido. Quem nao
   distingue a cor le o numero. */
.card__abrir--excecao {
  border-left: 3px solid var(--aviso);
}

/* 🔵 O card de CHAMADO e visivelmente outro: ele nao e uma OS. */
.card__abrir--chamado { border-left: 3px solid var(--acento); }

/* 🔵 *"ele esmaece e fica no fim da fila arquivado"*.
   ⚠️ `opacity` NAO E O PORTADOR: o selo com o nome do desfecho esta no card,
   e e ele que diz se foi Resolvido ou Virou OS. */
.card__abrir--arquivado { opacity: .62; }
.card__abrir--arquivado:hover { opacity: 1; }
.card__arquivado {
  display: inline-flex; align-items: center; gap: var(--e-1);
  align-self: flex-start;
  padding: 1px var(--e-2);
  border: var(--borda-fina) solid var(--borda-forte);
  border-radius: var(--r-full);
  background: var(--superficie-2);
  font-size: var(--txt-xs); font-weight: var(--peso-forte);
  color: var(--texto-fraco);
}

/* 🚨 O SELO DA PENDÊNCIA E O DA TRAVA — migração 115 e a trava de 60s, 18/11.

   ⚠️ CLASSES PRÓPRIAS, e NUNCA `.pilula`: ela é `scoped` por componente e não
   existe em `estilo/*.css`. Reusar aquele nome aqui faria o selo nascer **sem
   estilo nenhum** -- e nenhum teste pegaria, porque o jsdom não faz layout.
   É a lição de 05–11/11 e ela custou uma tela.

   🚨 E NÃO É SÓ COR: os dois selos carregam ÍCONE E TEXTO. Cor e opacidade não
   são portadoras de informação -- quem não distingue as duas tem de conseguir
   ler qual é qual. */
.card__pendente,
.card__assentando {
  display: inline-flex; align-items: center; gap: var(--e-1);
  align-self: flex-start;
  padding: 1px var(--e-2);
  border: var(--borda-fina) solid var(--borda-forte);
  border-radius: var(--r-full);
  font-size: var(--txt-xs); font-weight: var(--peso-forte);
}
.card__pendente {
  background: var(--aviso-fundo, var(--superficie-2));
  color: var(--aviso-texto, var(--texto-fraco));
}
.card__assentando {
  background: var(--superficie-2);
  color: var(--texto-fraco);
}
.aviso--pendente {
  display: flex; align-items: center; gap: var(--e-2);
  background: var(--aviso-fundo, var(--superficie-2));
  color: var(--aviso-texto, var(--texto));
  border: var(--borda-fina) solid var(--borda-forte);
}

/* ⚠️ AS TRES MEDIDAS SECUNDARIAS CAEM NA MESMA BORDA DIREITA ("ha N", "total
   N", "previsao dd/mm"), e e o que ele chamou de realinhar: o olho desce UMA
   coluna em vez de varrer cinco linhas soltas. */
.card__linha {
  display: flex; align-items: baseline; justify-content: space-between;
  gap: var(--e-2); min-width: 0;
}
.card__direita {
  flex: none; white-space: nowrap;
  font-size: var(--txt-xs); color: var(--texto-fraco);
}
/* ⚠️ O tipo e a placa na borda direita podem ser compridos (*"Instalacao
   rastreador"* + 7 placas): aqui a linha PODE cortar, porque o dado inteiro
   esta no card aberto. O que nao pode e empurrar a OS para fora. */
.card__direita--dado {
  min-width: 0; overflow: hidden; text-overflow: ellipsis;
  font-size: var(--txt-sm);
}
.card__ident { display: flex; align-items: baseline; gap: var(--e-2); flex-wrap: wrap; min-width: 0; }
.card__etapa { min-width: 0; }
/* 🚨 `--aviso` (#D97706) da 3,18:1 sobre branco e NAO passa para texto
   pequeno; `--aviso-texto` (#B45309) da 5,02:1. O tom forte fica para a borda,
   texto. */
.card__etapa--parado { color: var(--aviso-texto); font-weight: var(--peso-forte); }

/* 🚨 DUAS LINHAS, e o nome inteiro no `title`: 11 dos 15 nomes do quadro
   passam de 24 caracteres (o maior tem 56). Sem o corte, a razao social comia
   quatro linhas de um card de 248px. */
/* 🔵 O EFEITO QUE ELE PEDIU: o card levanta e ganha sombra na passagem.
   ⚠️ `prefers-reduced-motion` desliga o movimento e mantém a sombra -- quem
   pediu menos movimento no sistema continua vendo que o card responde. */
.card__abrir { transition: box-shadow .15s ease, transform .15s ease, border-color .15s ease; }
.card__abrir:hover {
  background: var(--superficie-2);
  box-shadow: var(--sombra-2);
  transform: translateY(-1px);
}
.card__abrir:active { transform: translateY(0); }
@media (prefers-reduced-motion: reduce) {
  .card__abrir, .coluna { transition: none; }
  .card__abrir:hover { transform: none; }
}

.card__topo { display: flex; align-items: baseline; justify-content: space-between; gap: var(--e-2); }
/* 🚨 O NUMERO DA OS E O BOTAO -- ver o comentario no `template`. Tem cara de
   texto porque o card inteiro ja e clicavel; o que ele garante e o TECLADO. */
.card__os {
  font-size: var(--txt-md);
  font-weight: var(--peso-forte);
  background: none; border: 0; padding: 0;
  color: var(--texto); cursor: pointer; text-align: left;
}
.card__os:focus-visible { outline: 2px solid var(--acento); outline-offset: 2px; }
/* 🔵 ÁREA E — a OS e o termo no mesmo grupo, à esquerda; o "há N dias" fica
   na direita pelo `space-between` do `.card__topo`.
   ⚠️ `min-width: 0` e `flex-wrap`: termo de 5 dígitos em coluna estreita
   quebra para a linha de baixo em vez de empurrar o "há N dias" para fora. */
.card__ident {
  display: flex; align-items: baseline; gap: var(--e-1);
  min-width: 0; flex-wrap: wrap;
}
/* ⚠️ MAIS FRACO QUE O NÚMERO DA OS de propósito: a OS é a identidade com que
   se age (é o botão que abre o card), e o termo é a referência de papel. Os
   dois com o mesmo peso fariam o operador hesitar sobre qual é qual. */
.card__termo { font-size: var(--txt-xs); color: var(--texto-fraco); white-space: nowrap; }

/* 🚨 UMA ROLAGEM, NAO DUAS. Ate 05/11 o `.modal` rolava a pagina inteira
   (`align-items: flex-start` + `overflow-y: auto`) e o `.modal__corpo` rolava
   por dentro: com a roda do mouse sobre o corpo, qual das duas se movia
   dependia de onde o cursor estava. Agora o palco CENTRALIZA e nao rola; quem
   rola e so o corpo. */
/* 🚨 O EMPILHAMENTO E EXPLICITO, e isto era o defeito que ele via como
   *"as observacoes nao estao abrindo"*. Os tres dialogos sao IRMAOS no mesmo
   contexto de empilhamento e usavam o MESMO `z-index` -- e com `z-index`
   empatado o desempate e a ORDEM DO DOCUMENTO. O card aberto e o ultimo do
   template, entao pintava por cima: o modal das observacoes abria de verdade,
   ficava focado, recebia `Escape`, e era INVISIVEL atras do card.
   ⚠️ Por que nao bastou reordenar o template: a ordem resolveria hoje e
   voltaria a quebrar no dia em que alguem movesse um bloco. A ordem agora e
   DECLARADA, e ela e a mesma que o `Escape` ja segue -- card, recados, aviso.
   ⚠️ E nenhum teste de tela alcanca isto: o jsdom nao faz layout nem pintura,
   e um modal 100% coberto passa como "aberto". Quem confere e o
   `scripts/conferir_css_publicado.mjs`. */
.modal {
  position: fixed; inset: 0; z-index: var(--z-modal, 50);
  background: rgba(2, 21, 41, .45);
  display: flex; align-items: center; justify-content: center;
  padding: var(--e-4);
}
/* 🚨 A CAIXA NAO TEM `padding`, e e o que da a hierarquia: cada faixa tem o
   seu, e e isso que faz o topo e o pe terem fundo proprio sem buraco branco nas
   beiradas. Era o que estava feio -- seis secoes soltas com o mesmo peso. */
/* 🚨 ALTURA COM TETO, E O TETO E DA CAIXA -- nao de uma secao de dentro.
   O defeito anterior: `max-height: 60vh` estava no `.modal__corpo`, que
   continha SO a secao dos temas; o checklist, as observacoes e as passagens
   ficavam fora e cresciam sem limite. O comentario dizia que o teto existia
   *"para o pe nao fugir da tela num card com muita observacao"*, e ele
   guardava justo o bloco de tamanho previsivel.
   🔵 1000px (era 820) porque o corpo passou a ter duas colunas. ⚠️ E `100%`
   no `min()` segura a tela estreita. */
.painel__dialogo {
  /* 🚨 AS QUATRO PROPRIEDADES DE FORMA SAO DECLARADAS AQUI, inclusive as que
     "parecem" o padrao -- e e o conserto do defeito que me escapou TRES vezes
     em 05/11.

     A `.modal__caixa` da CASA (`estilo/componentes.css`, linha 112) impoe
     `max-width: 420px`, `padding: var(--e-5)` e `overflow-y: auto`. A regra
     desta tela ganha por especificidade (o `scoped` a publica como
     `.painel__dialogo[data-v-...]`, que e (0,2,0) contra (0,1,0)) -- mas **so
     ganha no que DECLARA**. Eu declarava `width` e nao `max-width`, e
     `max-width` e um TETO aplicado DEPOIS de `width`, qualquer que seja a
     especificidade de quem definiu a largura. O modal tinha **420px**: as duas
     colunas pedem 320+280 de base, nao cabiam, e o `flex-wrap: wrap` fazia o
     que eu mandei -- empilhava. Uma coluna.
     ⚠️ E as outras duas explicavam o resto: os 22px de padding faziam as faixas
     nao encostarem na borda (contra o que o comentario da caixa afirmava), e o
     `overflow-y: auto` era a SEGUNDA rolagem, justo a que eu dizia ter tirado.

     ⚠️ A classe `modal__caixa` fica no elemento so pelo `user-select: text`
     (copiar o numero da OS) -- toda a FORMA vem desta classe, e o que a
     protege de voltar a vazar e a trava que le o CSS publicado
     (`scripts/conferir_css_publicado.mjs`). */
  width: min(1000px, 100%);
  max-width: min(1000px, 100%);
  max-height: min(900px, 92vh);
  padding: 0;
  overflow: hidden;
  display: flex; flex-direction: column;
  background: var(--superficie);
  border: var(--borda-fina) solid var(--texto-apagado);
  border-radius: var(--r-md);
  box-shadow: var(--sombra-2);
}
/* ⚠️ O `tabindex="-1"` existe para o foco PODER entrar na caixa ao abrir; ele
   nao deve desenhar um anel quando o foco chega por programa. */
.painel__dialogo:focus { outline: none; }
.painel__dialogo:focus-visible { outline: 2px solid var(--acento); outline-offset: -2px; }

/* 1. o topo */
/* 🚨 AS TRES FAIXAS DA CAIXA (topo, faixa, pe) TEM BORDA DE 2px, e e o que
   as separa do miolo: com 1px no tom claro, as sete secoes do modal tinham
   todas o mesmo limite e a caixa parecia uma lista. */
.modal__topo {
  flex: none;
  display: flex; align-items: flex-start; justify-content: space-between;
  gap: var(--e-3);
  padding: var(--e-4) var(--e-5);
  border-bottom: 2px solid var(--borda-forte);
}
.modal__quem { min-width: 0; display: flex; flex-direction: column; gap: var(--e-1); }
/* 🔵 O CLIENTE E O TITULO DO MODAL, e vem INTEIRO: e o unico lugar com
   largura para os nomes de 56 caracteres que a base tem. */
.modal__cliente {
  margin: 0; font-size: var(--txt-xl); font-weight: var(--peso-forte);
  line-height: 1.25; letter-spacing: -0.01em;
}
/* 🔵 05/11, ele: *"pode deixar do mesmo tamanho da informacao da OS;
   Ex: OS 123456 - TERMO 8899 - Instalacao rastreador todos no mesmo tamanho"*.
   O tamanho vem do pai e nenhum filho o muda -- a OS era `--txt-md` e o resto
   da linha `--txt-sm`.
   ⚠️ O QUE DISTINGUE A OS PASSA A SER SO A COR E O PESO, e nao o corpo: ela
   continua sendo o identificador com que se age, e o `--acento` mais o negrito
   dao essa leitura sem quebrar o alinhamento da linha. */
.modal__ident {
  margin: 0; display: flex; align-items: baseline; flex-wrap: wrap;
  gap: var(--e-2);
  font-size: var(--txt-md); color: var(--texto-fraco);
}
.modal__os { color: var(--acento); }
.modal__termo { color: var(--texto-fraco); }
/* O risco vertical que separa os identificadores -- decoracao, e por isso
   `aria-hidden` no markup. */
.modal__risco {
  /* ⚠️ A altura acompanha a linha: com a fonte toda em `--txt-md`, 13px
     ficava curto e a risca pairava acima da base do texto. */
  width: 1px; height: 1em; background: var(--borda-forte); display: inline-block;
  align-self: center;
}
.modal__fechar {
  flex: none;
  min-width: var(--altura-toque); min-height: var(--altura-toque);
  border: var(--borda-fina) solid var(--borda); border-radius: var(--r-sm, 6px);
  background: var(--superficie); color: var(--texto); cursor: pointer;
}
.modal__fechar:hover { background: var(--superficie-2); }

/* 2. a faixa das medidas -- a unica com fundo no meio da caixa, de proposito */
.modal__faixa {
  flex: none;
  display: flex; flex-wrap: wrap; gap: var(--e-6);
  align-items: flex-end;
  padding: var(--e-3) var(--e-5);
  background: var(--superficie-2);
  border-bottom: 2px solid var(--borda-forte);
}
/* 🚨 `--aviso` (#D97706) da 3,18:1 sobre o fundo claro e nao passa em texto;
   #B45309 da 5,02:1. */
.faixa__parado { color: var(--aviso-texto); }
.faixa__medida, .faixa__campo { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.faixa__rotulo {
  font-size: var(--txt-xs); color: var(--texto-fraco);
  text-transform: uppercase; letter-spacing: .06em;
}
.faixa__medida strong { font-size: var(--txt-md); }
.faixa__campo select {
  min-height: var(--altura-toque);
  padding: var(--e-1) var(--e-2);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-sm, 6px);
  background: var(--superficie); color: var(--texto); font-size: var(--txt-sm);
}

/* 3. o corpo */
/* 🚨 O UNICO QUE ROLA, e o `min-height: 0` e o que faz isso funcionar:
   sem ele um filho de flex se recusa a encolher abaixo do conteudo, o corpo
   empurra a caixa, e o pe sai da tela -- que era o sintoma que o
   `max-height: 60vh` tentava remediar no lugar errado. */
.modal__corpo {
  flex-grow: 1; min-height: 0; overflow-y: auto;
  padding: var(--e-5);
  background: var(--fundo);
  display: flex; flex-direction: column; gap: var(--e-4);
}
/* 🔵 DUAS COLUNAS: a esquerda e o que se FAZ, a direita e o que se LE.
   ⚠️ `flex-wrap` com base de 320px: em tela estreita elas EMPILHAM, e o
   modal continua usavel -- nao ha largura minima que force rolagem lateral. */
.modal__corpo--duas {
  flex-direction: row; flex-wrap: wrap; align-items: flex-start;
  gap: var(--e-5);
}
.modal__coluna {
  min-width: 0; display: flex; flex-direction: column; gap: var(--e-3);
}
.modal__coluna--fazer { flex: 3 1 320px; }
.modal__coluna--ler { flex: 2 1 280px; }

/* O rotulo que agrupa os paineis de uma coluna. */
.modal__secao {
  margin: 0; font-size: var(--txt-xs); font-weight: var(--peso-forte);
  letter-spacing: .08em; text-transform: uppercase; color: var(--texto-fraco);
}

/* 🚨 CADA BLOCO E UM PAINEL COM BORDA, e isto conserta de uma vez os dois
   defeitos do miolo: o padding (as tres secoes eram filhas diretas da caixa,
   que tem `padding: 0`, e nenhuma definia o seu -- o miolo util ficava rente
   as bordas) e a hierarquia (o proprio CSS admitia por escrito que eram
   *"seis secoes soltas com o mesmo peso"*).
   🔵 *"espessura ou sombreamento"*: borda forte + sombra de 1px, e o
   cabecalho do painel com fundo. */
/* 🚨 AS REGRAS DO PAINEL VIVEM NO FIM DESTE BLOCO, e nao aqui, porque as
   regras antigas de `.modal__recados`/`.modal__log`/`.modal__temas` estao mais
   abaixo com a MESMA especificidade -- e a que vem depois ganha. Escritas aqui,
   o cabecalho do painel caia para `--txt-sm` e o `gap` voltava a `--e-2`.
   Procure por `.modal__painel` no fim da folha de estilo. */

/* 4. o pe */
.modal__rodape {
  flex: none;
  display: flex; flex-wrap: wrap; gap: var(--e-4);
  align-items: flex-end; justify-content: space-between;
  padding: var(--e-4) var(--e-5);
  background: var(--superficie-2);
  border-top: 2px solid var(--borda-forte);
}
/* 🔵 ONDE SE AGE: os dois controles que escrevem no ERP e o aviso que os
   descreve, no MESMO bloco. Antes a frase estava aqui e os controles la em
   cima, na faixa das medidas. */
.modal__agir {
  display: flex; flex-wrap: wrap; align-items: flex-end; gap: var(--e-4);
  min-width: 0;
}

.modal__acoes { display: flex; gap: var(--e-2); flex-wrap: wrap; }
.painel__busca input, .painel__ordem select {
  min-height: var(--altura-toque);
  padding: var(--e-1) var(--e-2);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-sm, 6px);
  background: var(--superficie); color: var(--texto);
  font-size: var(--txt-sm);
}
.painel__busca input { min-width: 180px; }
.painel__limpar {
  border: 0; background: none; padding: 0 0 0 var(--e-1);
  color: var(--acento); cursor: pointer; font: inherit;
  text-decoration: underline;
}
.card__tempos { font-size: var(--txt-xs); color: var(--texto-fraco); }
/* ⚠️ Prioridade diferente de Normal fica MARCADA: é exceção, e exceção precisa
   ser vista sem abrir. 🚨 E não só por cor -- o nome está escrito. */
.pilula--forte {
  border-color: var(--aviso, var(--borda-forte));
  color: var(--texto); font-weight: var(--peso-forte);
}
/* 🚨 OS TRES SELOS COM SIGNIFICADO, e cada um tem FUNDO alem da cor: num
   card de 248px com cinco selos possiveis, borda sozinha nao distingue nada a
   um metro de distancia.
   ⚠️ E os dois que alertam diferem em LUMINOSIDADE, nao so em matiz -- ambar
   e verde, nunca vermelho e verde. */
.pilula--alerta {
  color: var(--aviso-texto); background: var(--aviso-suave);
  border-color: var(--aviso); font-weight: var(--peso-forte);
}
.pilula--pronto {
  color: var(--ok-texto); background: var(--ok-suave);
  border-color: var(--ok); font-weight: var(--peso-forte);
}
.pilula--origem {
  color: var(--acento-hover); background: var(--acento-suave);
  border-color: var(--acento-borda);
}
.recados { list-style: none; margin: 0; padding: 0; }
.modal__rodape--escrever { display: grid; gap: var(--e-2); }

/* 13/11: o alvo do arrasto na observacao. Mesma forma da Caixa e do chat
   interno -- mesmo gesto, mesmo desenho, para a pessoa nao ter de aprender
   duas vezes. */
.escrever--arrastando {
  outline: 2px dashed var(--acento);
  outline-offset: -4px;
}

/* 🚨 O DIALOGO DOS RECADOS DECLARA A PROPRIA FORMA, e isto era o defeito
   que ele viu como *"o layout esta errado ainda, sobreposto e sem tabulacao"*:
   a caixa herdava a `.modal__caixa` da CASA (`estilo/componentes.css`), que e
   um AVISO -- `max-width: 420px`, `padding: var(--e-5)` e `overflow-y: auto`,
   e **sem** `display: flex`. Resultado: 420px para uma conversa de bolhas, o
   padding da caixa SOMANDO com o do corpo, e o `flex-grow` do corpo sem efeito
   nenhum (o pai nao era flex), entao nada rolava no lugar certo.
   ⚠️ 640px e nao 1000: aqui e conversa, e linha de leitura comprida demais
   e pior que estreita. */
.painel__dialogo--recados {
  width: min(640px, 100%);
  max-width: min(640px, 100%);
}
/* 🔵 O CORPO E A CONVERSA, e usa o papel que o sistema ja tem para isso. */
.painel__dialogo--recados .modal__corpo { background: var(--conversa-fundo); }

/* ---- o anexo, com cara de botao ---------------------------------------- */
/* 🚨 O CAMPO FICA NA TELA, de 1px e transparente, e NAO em `display: none`:
   escondido de verdade ele sai da ordem do teclado, e anexar deixaria de ser
   alcancavel por Tab. */
.campo-de-arquivo {
  position: absolute;
  width: 1px; height: 1px;
  opacity: 0;
  pointer-events: none;
}
.anexo__rotulo {
  display: inline-flex; align-items: center; gap: var(--e-2);
  min-height: var(--altura-toque);
  cursor: pointer;
}
/* ⚠️ O rotulo acende quando o CAMPO recebe foco -- e o que devolve ao
   teclado o retorno visual que o `<label>` sozinho nao daria. */
.campo-de-arquivo:focus-visible + .anexo__rotulo {
  outline: 2px solid var(--acento); outline-offset: 2px;
}
.anexo__escolhido {
  display: inline-flex; align-items: center; gap: var(--e-1);
  min-width: 0; max-width: 22ch;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  font-size: var(--txt-sm); color: var(--texto-fraco);
}
.anexo__tirar {
  flex: none;
  width: 24px; height: 24px;
  display: inline-flex; align-items: center; justify-content: center;
  border: var(--borda-fina) solid var(--borda); border-radius: var(--r-sm);
  background: var(--superficie); color: var(--texto-fraco);
  font-size: var(--txt-xs); cursor: pointer;
}

/* O diálogo do aviso de etapa é curto: uma frase e o Ok. */
/* 🔵 11/11, dele: *"Reduzir o tamanho do modal e centralizar botão"*.
   ⚠️ 22rem e não menos: a frase tem duas linhas em tela de celular, e caixa
   mais estreita a quebraria em quatro. */
.modal__caixa--curta { max-width: 22rem; }

.check__linha {
  display: flex;
  align-items: flex-start;
  gap: var(--e-2);
  cursor: pointer;
}
.check__linha input { margin: 0; flex: none; }
/* ⚠️ Riscado E esmaecido: cor sozinha não é portador de informação. */
.check__feito { text-decoration: line-through; opacity: .6; }

.modal__recados { display: flex; flex-direction: column; gap: var(--e-2); }
.modal__recados h3 { margin: 0; font-size: var(--txt-sm); }
.modal__recados textarea {
  width: 100%; box-sizing: border-box; padding: var(--e-2);
  border: var(--borda-fina) solid var(--borda); border-radius: var(--r-sm, 6px);
  font: inherit; font-size: var(--txt-sm); resize: vertical;
}
.modal__log h3 { margin: 0 0 var(--e-2); font-size: var(--txt-sm); }
.modal__passagens { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--e-2); }
.modal__passagens li { display: flex; flex-wrap: wrap; gap: var(--e-2); align-items: center; font-size: var(--txt-sm); }
.modal__temas { display: flex; flex-direction: column; gap: var(--e-2); }
.temas__abas { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: var(--e-2); }
.temas__aba {
  text-align: left; min-height: 56px; padding: var(--e-2) var(--e-3);
  border: var(--borda-fina) solid var(--borda); border-radius: var(--r-sm, 6px);
  background: var(--superficie); color: var(--texto); cursor: pointer;
  display: flex; flex-direction: column; gap: 2px;
  transition: border-color .15s ease, box-shadow .15s ease;
}
.temas__aba:hover:not(:disabled) { box-shadow: var(--sombra-1); }
.temas__aba--ativa { border-color: var(--acento); box-shadow: var(--sombra-1); }
/* 🔵 Apagada = "só a partir de Serviço Agendado", e o resumo diz isso. */
.temas__aba--apagada { border-style: dashed; opacity: .65; cursor: not-allowed; }
.temas__resumo { font-size: var(--txt-xs); color: var(--texto-fraco); }
.temas__corpo:empty { display: none; }
.temas__texto {
  margin: 0; white-space: pre-wrap; word-break: break-word;
  font-family: inherit; font-size: var(--txt-sm);
  background: var(--superficie-2); border-radius: var(--r-sm, 6px);
  padding: var(--e-3); max-height: 240px; overflow-y: auto;
}
.temas__respostas { margin: 0; font-size: var(--txt-sm); max-height: 240px; overflow-y: auto; }
.temas__respostas dt { font-size: var(--txt-xs); color: var(--texto-fraco); margin-top: var(--e-2); }
.temas__respostas dd { margin: 0; }
.modal__pe { display: flex; gap: var(--e-2); justify-content: flex-end; flex-wrap: wrap; }

/* ==========================================================================
   O PAINEL DO MODAL -- as tres faixas do mockup que ele validou
   --------------------------------------------------------------------------
   🚨 ESTE BLOCO TEM DE VIR DEPOIS de `.modal__recados`, `.modal__log` e
   `.modal__temas`: as tres tem a mesma especificidade que ele, e na primeira
   tentativa eu as escrevi DEPOIS das minhas -- o cabecalho do painel caiu para
   `--txt-sm`, o `gap` voltou a `--e-2`, e o painel ficou uma caixa de padding
   unico em vez das tres faixas. Foi o que ele viu: *"o layout do card apos o
   clique esta errado"*.

   🔵 *"espessura ou sombreamento"*: borda forte, sombra de 1px, e o cabecalho
   com fundo proprio -- e e a faixa que da a hierarquia, nao o tamanho da fonte.
   ========================================================================== */
.modal__painel {
  background: var(--superficie);
  border: var(--borda-fina) solid var(--borda-forte);
  border-radius: var(--r-md);
  box-shadow: var(--sombra-1);
  /* ⚠️ PADDING ZERO: cada faixa tem o seu, e e isso que faz o cabecalho e o pe
     terem fundo proprio sem buraco branco nas beiradas -- a mesma regua da
     `.modal__caixa`. */
  padding: 0;
  gap: 0;
  overflow: hidden;
}

/* A FAIXA DE CIMA. O `h3` ja envolve o titulo e a pilula no markup, entao ele
   e a faixa -- nao precisou de `<div>` novo. */
.modal__painel > h3 {
  display: flex; align-items: center; justify-content: space-between;
  gap: var(--e-2);
  margin: 0;
  padding: var(--e-3) var(--e-4);
  background: var(--superficie-2);
  border-bottom: var(--borda-fina) solid var(--borda-forte);
  font-size: var(--txt-md);
}

/* O MIOLO: tudo o que nao e faixa ganha o respiro lateral.
   🚨 O ESPACO VERTICAL VEM POR VIZINHANCA, E NAO POR TIPO. A primeira versao
   usava `:first-of-type`, que casa o primeiro de CADA tipo de elemento -- num
   painel com `<p>`, `<ul>` e `<div>` isso dava respiro de topo em tres filhos
   ou em nenhum, dependendo de quais `v-if` estivessem ligados naquele card.
   `h3 + *` e `* + *` nao dependem do tipo nem de quantos existem. */
.modal__painel > :not(h3) {
  margin-left: var(--e-4);
  margin-right: var(--e-4);
}
/* o que vem logo depois da faixa de cima */
.modal__painel > h3 + * { margin-top: var(--e-3); }
/* o espaco ENTRE os blocos do miolo */
.modal__painel > :not(h3) + :not(h3) { margin-top: var(--e-3); }
/* ⚠️ E o respiro de baixo so quando nao ha faixa de pe: com ela, o pe encosta
   na borda de proposito -- e faixa, nao conteudo. */
.modal__painel > :last-child { margin-bottom: var(--e-4); }

/* 🔵 05/11, ele: *"nao precisam mante-los no card"*. A FAIXA DE BAIXO
   saiu, e com ela as duas frases de regra (*"Ao mover o card, isto vira uma
   observacao aqui -- nao vai para a OS do Harmonit"* e a das observacoes).
   🚨 O QUE SAIU FOI O TEXTO, nao a regra: mover o card continua gravando o
   checklist como observacao (`passagem.registrar_observacao`), e nada disso
   continua chegando ao Harmonit. A decisao O4 dele de 04/11 -- *"So no
   MoviZap, como observacao"* -- segue valendo no codigo.
   ⚠️ Os `:not(.modal__painel-pe)` que o respiro do miolo carregava saem
   junto: seletor que nomeia classe que nao existe mais e referencia morta que
   parece viva. */
/* ⚠️ A caixa agora rola no `modal__corpo`, então o modal alinha ao topo e
   a sombra do mockup fica visível na beirada. */
/* 🚨 A REGRA QUE ALINHAVA O MODAL AO TOPO SAIU EM 05/11. Ela existia porque
   a caixa nao tinha teto de altura e precisava crescer para baixo, deixando a
   pagina rolar. Agora a caixa tem `max-height` e so o corpo rola, entao o
   dialogo e centralizado e o pe esta sempre visivel.
   ⚠️ O que fica e so o respiro lateral em tela estreita. */
.modal { padding: var(--e-4) var(--e-3); }
/* Os recados abrem DE DENTRO do card aberto, e o aviso de etapa por cima dos
   dois -- a mesma ordem da pilha de foco e do `Escape`. */
.modal--recados { z-index: calc(var(--z-modal, 50) + 10); }
.modal--aviso { z-index: calc(var(--z-modal, 50) + 20); }
/* 🚨 A CAIXA DO AVISO AO CLIENTE É A DE CIMA (17/11). Ela manda mensagem
   irreversível: aberta atrás de outra, alguém digitaria no escuro ou acharia
   que nada abriu -- que foi o defeito de 05/11. A conferência de CSS publicado
   guarda esta soma. */
.modal--disparo { z-index: calc(var(--z-modal, 50) + 30); }
/* 🚨 E DECLARA A PRÓPRIA LARGURA: a `.modal__caixa` da casa impõe 420px, e
   teto não se vence com especificidade -- só redeclarando. Com 420px a caixa
   de editar a mensagem fica estreita demais para ler o que vai ao cliente.
   ⚠️ `min()` segura a tela estreita, como no diálogo do chamado. */
.painel__dialogo--disparo { width: min(640px, 100%); max-width: 640px; }
/* 🆕 10/12: o "?" do porquê, na mesma linha do "quem resolve". */
.painel__porque { vertical-align: middle; margin-left: var(--e-1); }
/* 🆕 10/12 (preventivo 5): o selo do card aberto e o "sem termo" do quadro. */
.painel__aviso-previsto { flex-direction: column; gap: var(--e-1); }
.card__sem-termo {
  display: inline-flex; align-items: center; gap: var(--e-1);
  margin: 0 var(--e-2) var(--e-2); font-size: var(--txt-xs);
  color: var(--aviso); font-weight: var(--peso-forte); cursor: help;
}
.modal--disparo textarea { width: 100%; font: inherit; }
/* 🚨 O BOTÃO ESTAVA À ESQUERDA POR CAUSA DO `space-between` DO RODAPÉ DA CASA:
   com um filho só, `space-between` encosta o único botão na borda. Centralizar
   aqui, e NÃO no `.modal__rodape` geral -- os outros modais têm dois botões,
   e lá o `space-between` é o certo. */
.modal--aviso .modal__rodape { justify-content: center; }
.card__ha { font-size: var(--txt-xs); color: var(--texto-fraco); }
/* 🔵 O CLIENTE E A PRIMEIRA LINHA e o maior texto do card (variante C):
   e por ele que a operacao pensa, e os identificadores vem depois.
   🚨 CORTA EM DUAS LINHAS: medido em 05/11, **11 dos 15** nomes do quadro
   passam de 24 caracteres (mediana 28, o maior 56 -- *"TGS RIO ALUGUEL DE
   CACAMBAS E RECICLAGEM DE ENTULHO LTDA"*). O nome inteiro fica no `title` e
   no modal, que tem 1000px para ele. */
.card__cliente {
  font-size: var(--txt-md);
  font-weight: var(--peso-forte);
  line-height: 1.3;
  min-width: 0;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
  overflow: hidden;
}
.card__cliente--sem {
  font-size: var(--txt-sm);
  font-weight: var(--peso-normal);
  /* ⚠️ Isto nao e apoio, e uma falta de cadastro: fica em ambar legivel, nao
     em cinza de rodape. */
  color: var(--aviso-texto); font-style: italic;
  -webkit-line-clamp: 3;
}
.card__tipo { font-size: var(--txt-xs); color: var(--texto-fraco); }
/* ⚠️ ERA UMA CAIXINHA CINZA, e virou texto: com a caixa, as linhas do tipo
   e dos tempos competiam com os SELOS, que sao as caixinhas de verdade do
   card. Dois niveis de caixa num card de 248px nao tem como se distinguir. */
.card__dado {
  font-size: var(--txt-sm);
  color: var(--texto-fraco);
  min-width: 0;
}
.card__pistas { display: flex; flex-wrap: wrap; gap: var(--e-1); align-items: center; margin-top: var(--e-1); }
/* 🚨 SAIU DE `--texto-apagado`: #94A3B8 sobre branco da **2,56:1**, e a
   norma pede 4,5:1 para texto pequeno. `--texto-fraco` da 4,76:1. */
.card__visto { font-size: var(--txt-xs); color: var(--texto-fraco); }
/* 🚨 Aviso, não decoração: ver o comentário no `template`. */
.card__alerta { font-size: var(--txt-xs); color: var(--erro); font-weight: var(--peso-forte); }

/* 🚨 A `.nota` SUBSTITUI A `.apagado` NESTA TELA, e e conserto de norma, nao
   de gosto: a `.apagado` global usa `--texto-apagado` (#94A3B8), que sobre
   branco da **2,56:1** -- a norma pede 4,5:1 para texto pequeno, e a classe
   carregava justamente as frases de REGRA do modal (*"Nao vai para a OS do
   Harmonit"*, *"Mover de etapa escreve a situacao na OS"*), o autor e a hora
   de cada item marcado, e os *"sem solucao tecnica escrita"*. `--texto-fraco`
   (#64748B) da **4,76:1** e e o tom que a `.pilula` ja usava.
   ⚠️ O TOKEN GLOBAL NAO FOI TOCADO: mexer nele mudaria ~30 telas que
   ninguem auditou, e isso e decisao dele -- esta escrito como a decisao 7 do
   `Painel_Operacao_Card_e_Modal_DESIGN.md`. */
.nota { color: var(--texto-fraco); }

.pilula {
  font-size: var(--txt-xs);
  color: var(--texto-fraco);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-full);
  padding: 0 var(--e-2);
}

.etiqueta { padding: 0 var(--e-2); border-radius: var(--r-full); font-size: var(--txt-xs); border: var(--borda-fina) solid var(--borda); }
.etiqueta--nova { background: var(--acento-suave); border-color: var(--acento-borda); color: var(--acento); }
/* 🚨 OS DOIS TONS FORTES NAO PASSAVAM EM TEXTO PEQUENO: `--aviso` (#D97706)
   da 3,18:1 e `--ok` (#16A34A) da 2,78:1 sobre os respectivos fundos claros.
   Os tons escuros da mesma familia passam, e a cor de borda continua a de
   antes -- entao a aparencia muda pouco e a leitura muda muito. */
.etiqueta--em_andamento { background: var(--aviso-suave); border-color: var(--aviso); color: var(--aviso-texto); }
.etiqueta--concluida { background: var(--ok-suave); border-color: var(--ok-borda); color: var(--ok-texto); }
</style>
