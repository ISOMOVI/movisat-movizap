<script setup>
/* ============================================================================
   O modal do botão Agendar — três abas. 🔵 Pedido dele de 19/10.
   ----------------------------------------------------------------------------
   🔵 Fluxo real, nas palavras dele: *"o operador pede dados ao cliente via
   chat, confirma com o tecnico e dai envia o orçamento para ele; ele
   validando, vai clicar no agendamento tecnico e depois no do cliente para
   confirmar"*. Por isso a ordem é **Orçamento → Agendar → Confirmar**.

   🚨 A ABA QUE ABRE DEPENDE DO CONTATO. Conversa de técnico vê Orçamento e
   Agendar; conversa de cliente vê Confirmar. Conversa sem contato não some
   com o botão: ela **explica por que não dá**, que é a diferença entre uma
   tela que ensina e uma que esconde.

   🚨 AS DUAS CONFIRMAÇÕES SAEM PRÉ-ESCRITAS, E QUEM ENVIA É O ATENDENTE
   (decisão 6 dele). Este modal escreve no compositor e sai da frente -- não
   manda nada sozinho.
   ============================================================================ */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { api } from '../api/cliente.js'
import { agrupar, dataBr, horaBr, textosDoGrupo } from '../util/mensagem_agendamento.js'
import CalendarioMes from './CalendarioMes.vue'
import ModalKm from './ModalKm.vue'
import EditarOrcamento from './EditarOrcamento.vue'
import OsDaLinha from './OsDaLinha.vue'
import ResultadoNaOs from './ResultadoNaOs.vue'
/* 🚨 26/11: a conversão de pt-BR saiu de dentro deste arquivo (estava inline,
   em seis lugares, com três formas diferentes) e virou `util/dinheiro.js`, a
   mesma que a ficha do técnico já usava. O defeito que isso corrige: emitir
   com `60,00` respondia *"Erro interno"* — a tela validava a vírgula e o POST
   mandava a vírgula, que o `Decimal` do servidor não lê. */
import { comoNumero, paraCanonico, paraCentavos } from '../util/dinheiro.js'

const props = defineProps({
  conversaId: { type: Number, required: true },
  relacao: { type: String, default: '' },
  contatoNome: { type: String, default: '' },
  // Só existe em conversa de CLIENTE: em conversa de técnico o
  // `contato.cliente_id` é NULL por desenho (decisão dele de 07/10).
  clienteHarmonitId: { type: String, default: '' },
  clienteNome: { type: String, default: '' },
})
const emit = defineEmits(['fechar', 'inserir'])

const router = useRouter()

/* ---- A TRAVA DO MODAL (🔵 pedido dele, 21/10) ------------------------------
   *"coloque trava nesse modal, se clicar fora dele no movizap ele aparece
   aviso de 'cancelar' ou 'continuar'"*.

   🚨 O MOTIVO E O TRABALHO PERDIDO. Este modal guarda orcamento em
   digitacao, OS marcadas, data, endereco -- e um clique no fundo apagava tudo
   sem perguntar. Era o unico caminho de saida acidental: o X e o Enter sao
   deliberados.

   ⚠️ "Continuar" NAO E "salvar": e voltar ao modal. Quem fecha perde o que
   nao gravou, e o aviso diz isso -- botao que promete o que nao cumpre e o
   defeito do "Nao perturbe".

   🚨 26/10: SAIU O `window.confirm`. Ele pediu os botões "cancelar" e
   "continuar", e o `confirm` do navegador só tem OK/Cancelar -- o texto antigo
   precisava EXPLICAR a inversão ("OK cancela o agendamento. Cancelar continua
   aqui"), que é a tela pedindo desculpa pela ferramenta. Agora a pergunta mora
   dentro da caixa, e cada botão diz o que faz.

   ⚠️ A pergunta fica DENTRO da caixa, não num segundo modal: o fundo
   escurecido de outro modal esconderia justamente o trabalho que está em jogo.
   Mesmo desenho do `ModalEdicao.vue` (24/09).

   ⚠️ "CLIQUE FORA" É APERTAR E SOLTAR NO FUNDO -- quem seleciona texto num
   campo e solta o mouse além da borda dispara `click` no fundo. Sem conferir
   onde o botão desceu, arrastar uma seleção pediria para cancelar o
   agendamento. Também do `ModalEdicao`. */
const perguntandoSair = ref(false)
let desceuNoFundo = false

function tentarFechar() {
  perguntandoSair.value = true
}

function aoDescerNoFundo(e) { desceuNoFundo = e.target === e.currentTarget }

function aoClicarNoFundo(e) {
  if (desceuNoFundo && e.target === e.currentTarget) tentarFechar()
  desceuNoFundo = false
}

/* Esc em dois níveis: fecha a pergunta antes de falar do modal. */
function aoTeclarNoModal(e) {
  if (e.key !== 'Escape') return
  e.preventDefault()
  if (perguntandoSair.value) perguntandoSair.value = false
  else tentarFechar()
}

const ehTecnico = computed(() => props.relacao === 'tecnico')
const ehCliente = computed(() => props.relacao === 'cliente')

const abas = computed(() => {
  if (ehTecnico.value) return [
    { id: 'orcamento', rotulo: 'Orçamento' },
    { id: 'agendar', rotulo: 'Agendar' },
    // 🆕 10/12, dele: "outra aba para o técnico contendo os últimos 5 orçamentos dele".
    { id: 'ultimos', rotulo: 'Últimos orçamentos' },
  ]
  if (ehCliente.value) return [{ id: 'confirmar', rotulo: 'Confirmar' }]
  return []
})
const aba = ref('')
watch(abas, (lista) => { if (!aba.value && lista.length) aba.value = lista[0].id },
      { immediate: true })

const erro = ref('')
const ocupado = ref(false)

/* ---------------------------------------------------------------- Orçamento */
const catalogo = ref([])
const proximoNumero = ref(null)
const linhas = ref([])
const osDoOrcamento = ref('')
const orcamentoEmitido = ref(null)

function linhaNova() {
  const padrao = catalogo.value[0] || { servico: '', unidade: 'un' }
  return { servico: padrao.servico, preco_unit: padrao.preco_unit || '',
           quantidade: '1', unidade: padrao.unidade,
           daFicha: padrao.da_ficha === true, os: [] }
}

/* 🔵 04/11: o preço do serviço escolhido vem da FICHA do técnico, quando ele o
   tem cadastrado. A premissa é dele: *"o orçamento não vai ao cliente, somente
   ao técnico"* — então o papel é o acerto do que será pago, e o custo
   cadastrado pode preencher a linha.

   ⚠️ PREENCHE, NÃO PRENDE. O campo continua editável: quem monta corrige sem
   pedir licença, e é o valor enviado que vale.

   🚨 E A CONTA CONTINUA SENDO DO BACKEND. Isto só põe texto num input; quem
   multiplica preço por quantidade é `orcamento.calcular()`, porque conta que
   chega pronta do navegador é conta que alguém pode ter editado. */

/* ---- A calculadora de KM (26/10) ------------------------------------------
   🔵 *"proponha no deslocamento uma calculadora km técnico que pode abrir
   outro modal para calcular"*.

   ⚠️ `kmDaLinha` guarda QUAL linha está calculando, não um booleano: o
   orçamento pode ter mais de uma linha por km, e um booleano devolveria o
   número para a linha errada.

   ⚠️ `origemDoKm` é o RETRATO que vai ao compromisso (migração 077). A
   memória de quem é essa origem já foi gravada pelo backend no momento do
   cálculo -- aqui fica só o que este agendamento vai registrar. */
const kmDaLinha = ref(null)
const origemDoKm = ref(null)

/* A origem vira a linha de texto que o compromisso guarda. ⚠️ É o mesmo
   formato do endereço de destino (`linha_do_endereco` do backend), para os
   dois lados do deslocamento se lerem igual. */
function linhaDaOrigem(o) {
  const primeiro = [o.logradouro, o.numero].filter(Boolean).join(', ')
  const local = [o.cidade, o.uf].filter(Boolean).join(' - ')
  const partes = [primeiro, o.bairro, o.complemento, local]
  if (o.cep) partes.push(`CEP ${o.cep}`)
  return partes.filter(Boolean).join(' · ') || null
}

/* O km que o compromisso registra: o da linha de deslocamento do orçamento.
   ⚠️ Sai das LINHAS, não de uma variável à parte: o atendente pode corrigir a
   quantidade à mão depois de calcular, e o compromisso tem de registrar o que
   foi cobrado -- não o que a API disse. */
const kmDoOrcamento = computed(() => {
  const linha = linhas.value.find((l) => l.unidade === 'km')
  if (!linha) return null
  const n = comoNumero(linha.quantidade)
  return Number.isFinite(n) && n > 0 ? n : null
})

function abrirCalculadoraDeKm(linha) {
  kmDaLinha.value = linha
}

function aplicarKm({ km, origem }) {
  if (kmDaLinha.value) {
    /* Vírgula, porque é o que o resto do modal usa nos campos numéricos. */
    kmDaLinha.value.quantidade = String(km).replace('.', ',')
  }
  origemDoKm.value = origem
  kmDaLinha.value = null
}

function trocarServico(linha) {
  const achado = catalogo.value.find((c) => c.servico === linha.servico)
  // A unidade acompanha o serviço: deslocamento é km, e é isso que faz o PDF
  // imprimir "77,7 km" em vez de "77.7 un".
  if (!achado) return
  linha.unidade = achado.unidade
  linha.daFicha = achado.da_ficha === true
  /* ⚠️ SÓ PREENCHE O QUE ESTÁ VAZIO ou o que veio da ficha antes: trocar de
     serviço não pode apagar um valor que a pessoa digitou à mão. Quem limpa o
     campo e escolhe de novo recebe a sugestão outra vez. */
  if (achado.preco_unit && !String(linha.preco_unit || '').trim()) {
    linha.preco_unit = achado.preco_unit
  }
}

/* 🚨 A CONTA DA LINHA, NUM LUGAR SÓ E NA MESMA ORDEM DO SERVIDOR. Até 26/11
   ela existia duas vezes com ordens diferentes: o total somava
   `arredonda(preço) × quantidade` e a célula da linha fazia
   `arredonda(preço × quantidade)` — e o papel sai do `orcamento.calcular`, que
   arredonda o preço PRIMEIRO. Duas ordens de arredondamento no mesmo documento
   é uma delas errada, e a que mente é a da tela. */
function centavosDaLinha(l) {
  const preco = paraCentavos(l.preco_unit)
  const qtd = comoNumero(l.quantidade)
  if (preco === null || preco === undefined || !Number.isFinite(qtd)) return 0
  return Math.round(preco * qtd)
}

const totalCentavos = computed(
  () => linhas.value.reduce((soma, l) => soma + centavosDaLinha(l), 0))

function emReais(centavos) {
  return (centavos / 100).toLocaleString('pt-BR', { minimumFractionDigits: 2 })
}

/* 🔵 04/11, decisão dele: **preço zero pode ir ao orçamento**. Na ficha do
   técnico, branco é *"não oferece"* e **zero é cobrar zero** (cortesia) — e essa
   distinção foi deliberada. Recusar a linha de zero aqui faria a cortesia
   cadastrada ficar impossível de pôr no papel.

   ⚠️ A QUANTIDADE CONTINUA `> 0`, que é outra coisa: quantidade zero é linha sem
   sentido, não um fato sobre o preço.

   ⚠️ `Number('')` é 0, então o campo VAZIO passaria — daí o teste de vazio ser
   explícito, antes da conversão. */
function precoValido(valor) {
  /* ⚠️ `null` do `paraCentavos` é VAZIO e `undefined` é NÃO É NÚMERO — os dois
     recusam aqui, e por motivos diferentes. Zero passa, que é a cortesia. */
  const c = paraCentavos(valor)
  return c !== null && c !== undefined
}

/* 🆕 10/12, dele: "para as demais linhas, na lista, os serviços que vêm da ficha
   deles, mesmo que com valor zerado". A lista NASCE com o KM e todos os serviços
   da ficha, quantidade 0; o operador põe a quantidade no que vai fazer.
   🚨 QUANTIDADE 0 = LINHA QUE NÃO VAI: não entra no PDF nem na conta (o servidor
   recusa quantidade 0, e com razão). As outras continuam com a mesma régua. */
function linhasIniciais() {
  const km = catalogo.value.find((c) => c.unidade === 'km') || catalogo.value[0]
  const daFicha = catalogo.value.filter((c) => c.da_ficha === true)
  const base = km ? [{ servico: km.servico, preco_unit: km.preco_unit || '',
                       quantidade: '0', unidade: km.unidade, daFicha: km.da_ficha === true, os: [] }] : []
  return base.concat(daFicha.map((c) => ({ servico: c.servico, preco_unit: c.preco_unit || '',
                                            quantidade: '0', unidade: c.unidade, daFicha: true, os: [] })))
}
const ehZero = (l) => comoNumero(l.quantidade) === 0
const linhasQueVao = computed(() => linhas.value.filter((l) => !ehZero(l)))
/* O KM tem CAMPO PRÓPRIO no topo: é a primeira linha por km. As outras por km
   (raras) continuam na tabela. */
const linhaDoKm = computed(() => linhas.value.find((l) => l.unidade === 'km') || null)

/* 🆕 11/12, dele: salvar o orçamento grava o valor na OS. Com mais de uma OS
   no orçamento, cada linha diz a OS dela (`OsDaLinha`). */
const ordensDoOrcamento = computed(() => osDoOrcamento.value
  .split(/[\s,;]+/).map((n) => Number(n)).filter((n) => Number.isInteger(n) && n > 0))

const podeEmitir = computed(() =>
  linhasQueVao.value.length > 0 &&
  linhasQueVao.value.every((l) => l.servico && precoValido(l.preco_unit)
                                  && comoNumero(l.quantidade) > 0))

async function emitirOrcamento() {
  ocupado.value = true
  erro.value = ''
  try {
    const ordens = osDoOrcamento.value
      .split(/[\s,;]+/).map((n) => Number(n)).filter((n) => Number.isInteger(n) && n > 0)
    /* 🚨 AQUI ESTAVA O DEFEITO DE 26/11: ia `linhas.value.map((l) => ({...l}))`,
       ou seja, a linha CRUA, com o `60,00` que a pessoa digitou. O servidor lê
       preço e quantidade com `Decimal`, que não conhece vírgula, e respondia
       500 — *"Erro interno"* na tela da Aline, duas vezes.

       ⚠️ O CAMPO CONTINUA COM VÍRGULA: quem converte é a saída. E a recusa é
       dita por linha ANTES do POST, porque a frase do servidor chegaria depois
       de uma ida e volta para dizer a mesma coisa.

       ⚠️ E vão só os quatro campos que o `ItemDeOrcamento` declara. Os outros
       (`daFicha`, `preco_unit_centavos`, `harmonit_id`) o Pydantic já
       descartava — mandá-los dava a impressão falsa de que contavam. */
    const itens = []
    for (const [i, l] of linhas.value.entries()) {
      if (ehZero(l)) continue   // 🆕 10/12: quantidade 0 = não vai
      const preco_unit = paraCanonico(l.preco_unit)
      const quantidade = paraCanonico(l.quantidade)
      if (preco_unit === undefined) {
        erro.value = `O preço da linha ${i + 1} não é um número. `
          + 'Use vírgula só para os centavos, como 60,00.'
        return
      }
      if (quantidade === undefined || comoNumero(l.quantidade) <= 0) {
        erro.value = `A quantidade da linha ${i + 1} tem de ser um número `
          + 'maior que zero.'
        return
      }
      itens.push({ servico: l.servico, unidade: l.unidade, preco_unit,
                   quantidade, os: (l.os || []).filter((o) => ordens.includes(o)) })
    }
    orcamentoEmitido.value = await api.post(
      `/api/conversas/${props.conversaId}/orcamento`, { ordens, itens })
    proximoNumero.value = orcamentoEmitido.value.numero + 1
  } catch (e) {
    erro.value = e?.message || 'Não deu para emitir o orçamento.'
  } finally {
    ocupado.value = false
  }
}

async function reenviarOrcamento() {
  if (!orcamentoEmitido.value) return
  ocupado.value = true
  erro.value = ''
  try {
    const r = await api.post(
      `/api/conversas/${props.conversaId}/orcamento/${orcamentoEmitido.value.id}/reenviar`)
    // Relê o resultado do envio em vez de assumir que foi: a confirmação é o
    // estado, nunca o fato de o botão ter sido clicado.
    orcamentoEmitido.value = { ...orcamentoEmitido.value, enviado: r.enviado }
  } catch (e) {
    erro.value = e?.message || 'Não deu para reenviar.'
  } finally {
    ocupado.value = false
  }
}

/* ------------------------------------------------------------------ Agendar */
const passo = ref(1)
const quando = ref('')

/* ---- O CALENDARIO SEMPRE ABERTO (🔵 pedido dele, 21/10) -------------------
   *"o botao do calendario pode ficar um pouco mais perto ou ja aparecer em
   aberto mesmo, ficar sempre aberto"*.

   🚨 POR QUE NAO FOI O `showPicker()` DO NAVEGADOR: ele depende de cada
   navegador e **fecha sozinho** ao clicar fora -- "sempre aberto" nao se
   sustentaria. Este calendario e desenhado aqui, entao esta sempre visivel
   porque e parte da tela, e nao um popup emprestado.

   O `input datetime-local` fica, escondido do olho mas presente: e ele que
   carrega o `quando`, e e por ele que teste e teclado continuam funcionando.

   ⚠️ PASSO DE 30 MINUTOS, das 7h as 19h -- escolha minha, declarada: ele
   nao vetou quando propus. Horario fora disso ainda entra, pelo campo. */
const HORA_DE = 7
const HORA_ATE = 19
const PASSO_MIN = 30

function _iso(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const hojeIso = _iso(new Date())

const diaEscolhido = computed(() => (quando.value || '').slice(0, 10))
const horaEscolhida = computed(() => (quando.value || '').slice(11, 16))

/* 🚨 26/10: a grade do mês saiu daqui para `componentes/CalendarioMes.vue`.
   Ela estava escrita igual na `telas/Agendamentos.vue` -- e a cópia foi o que
   fez o toque de 44px entrar num lugar só. O que ficou aqui é o que é DESTE
   modal: a hora, e o que escolher um dia significa (preencher o `quando` sem
   apagar a hora já escolhida). */

const horarios = computed(() => {
  const lista = []
  for (let h = HORA_DE; h <= HORA_ATE; h += 1) {
    for (let m = 0; m < 60; m += PASSO_MIN) {
      if (h === HORA_ATE && m > 0) break
      lista.push(`${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`)
    }
  }
  return lista
})

/* ⚠️ Dia e hora se escolhem SEPARADO, e por isso cada um preserva o outro:
   trocar o dia depois de escolher a hora nao pode apagar a hora. Sem hora
   ainda, o dia nasce com a primeira do expediente -- e `quando` nunca fica
   meio preenchido, que e o que o `Continuar` mede. */
function escolherDia(diaIso) {
  quando.value = `${diaIso}T${horaEscolhida.value || String(HORA_DE).padStart(2, '0') + ':00'}`
}

function escolherHora(h) {
  quando.value = `${diaEscolhido.value || hojeIso}T${h}`
}
const clientes = ref([])
const buscaCliente = ref('')
const clienteEscolhido = ref(null)
const osDoCliente = ref([])
const jaAgendadas = ref([])
const osEscolhidas = ref([])
const endereco = ref('')
const agendado = ref(null)

/* 🆕 10/12, dele: "a aba agendar, aparece um breve resumo dos agendamentos no
   período escolhido daquele dia, para o operador ver o que tem a fazer e não
   colidir". O dia inteiro, de todos os técnicos; o do MESMO técnico a menos de
   1 h do horário escolhido fica marcado. 🚨 AVISA, NÃO IMPEDE: quem decide é o
   operador. O técnico é descoberto pelo SERVIDOR a partir da conversa. */
const doDia = ref({ carregando: false, lista: [], erro: '' })
watch(diaEscolhido, async (dia) => {
  if (!dia) { doDia.value = { carregando: false, lista: [], erro: '' }; return }
  doDia.value = { ...doDia.value, carregando: true, erro: '' }
  try {
    const r = await api.get(`/api/agenda/do-dia?data=${dia}&conversa_id=${props.conversaId}`)
    doDia.value = { carregando: false, lista: r.agendamentos || [], erro: '' }
  } catch (e) {
    doDia.value = { carregando: false, lista: [],
                    erro: e?.message || 'Não consegui ler os agendamentos do dia.' }
  }
})
function minutosDe(iso) { const d = new Date(iso); return d.getHours() * 60 + d.getMinutes() }
function choca(a) {
  if (!a.mesmo_tecnico || !horaEscolhida.value) return false
  const [h, m] = horaEscolhida.value.split(':').map(Number)
  return Math.abs(minutosDe(a.inicio) - (h * 60 + m)) < 60
}

/* 🆕 10/12, dele: "outra aba para o técnico contendo os últimos 5 orçamentos dele
   apenas, para ver mais link para aba de orçamento, botão editar pode ter link
   daqui também e já abre a função nova de editar". A MESMA edição da tela de
   Orçamentos (`EditarOrcamento`), com a mesma trava do servidor. */
const ultimos = ref({ carregado: false, lista: [], tecnico: null, erro: '' })
async function carregarUltimos() {
  try {
    const r = await api.get(`/api/orcamento/ultimos?conversa_id=${props.conversaId}`)
    ultimos.value = { carregado: true, lista: r.orcamentos || [], tecnico: r.tecnico_contato_id, erro: '' }
  } catch (e) {
    ultimos.value = { carregado: true, lista: [], tecnico: null,
                      erro: e?.message || 'Não consegui ler os orçamentos deste técnico.' }
  }
}
watch(aba, (a) => { if (a === 'ultimos' && !ultimos.value.carregado) carregarUltimos() })
const editandoOrcamento = ref(null)
function aoEditarOrcamento() { ultimos.value.carregado = false; carregarUltimos() }
function verTodosOsOrcamentos() {
  emit('fechar')
  router.push(ultimos.value.tecnico
    ? `/orcamentos?tecnico_contato_id=${ultimos.value.tecnico}` : '/orcamentos')
}

/* 🆕 10/12, dele: "ter um botão de concluir, pois a única saída é fechar e dá
   errada impressão de cancelamento de orçamento". Concluir só FECHA -- nada se
   desfaz; o agendamento e o orçamento ficam como estão. */
function concluirAgendamento() { emit('fechar') }

/* ---- O ENDERECO EM CAMPOS SEPARADOS (🔵 pedido dele, 21/10) --------------
   *"a tela 3 precisa ter o campo com os dados de endereço separados, para
   enviar sem erros no harmonit... sem os campos, podem inserir de qqer jeito"*.

   🚨 OS SETE CAMPOS SAO OS DO HARMONIT, um a um -- a OS guarda `cep`,
   `endereco`(rua), `numero`, `bairro`, `cidade`, `uf` e `complemento`. O unico
   nome diferente e `logradouro`, que la e `endereco`: aqui esse nome ja era da
   linha montada que sai na mensagem.

   🚨 PRE-PREENCHE COM O ENDERECO DA PROPRIA OS. Endereco vindo da fonte e
   melhor que endereco digitado -- e foi medido que ele existe: das 30 OS
   amostradas em 21/10, 23 tem rua. ⚠️ As outras 7 nao tem nada, e e para
   essas que existe o caminho do CEP.

   ⚠️ TUDO CONTINUA EDITAVEL depois do preenchimento (*"ela ainda edita se
   precisar"*): endereco de servico tem excecao -- condominio, zona rural, rua
   renomeada -- e quem decide e quem atende. */
const LIMITES = { cep: 8, logradouro: 80, numero: 10, bairro: 60, cidade: 50,
                  uf: 2, complemento: 40 }

function enderecoVazio() {
  return { cep: '', logradouro: '', numero: '', bairro: '', cidade: '', uf: '',
           complemento: '' }
}

const campos = ref(enderecoVazio())
/* 🆕 17/11: o que a OS trouxe MAIOR que o campo. A D&C Refrigeração (OS 17029
   e 17028) tem complemento de 60 caracteres no Harmonit, o campo cabe 40, e o
   `maxlength` só barra DIGITAÇÃO -- valor posto por código passa, e o servidor
   devolvia 422 ("Erro 422.", sem dizer o campo).
   🔵 DECISÃO DELE: o limite de 40 FICA, e a tela avisa o tanto de caracteres,
   de forma sutil, na caixa do campo. ⚠️ Corta no limite E DIZ: cortar calado
   pode tirar a instrução que leva o técnico ao lugar. O aviso some quando
   quem atende mexe no campo -- ele já viu e decidiu. */
const cortados = ref({})   // { complemento: 60 } = quantos tinha a OS
const enderecoDaOs = ref(null)
const cepEstado = ref('')   // '', 'buscando', 'achado', 'nao-existe', 'caiu'

const temRua = computed(() => !!campos.value.logradouro.trim())

/* A linha como ela vai sair na mensagem -- a mesma regra do backend.
   🚨 Mostrada na tela de proposito: o operador ve o que o CLIENTE vai ler,
   antes de gravar. */
const linhaDoEndereco = computed(() => {
  const e = campos.value
  const primeiro = [e.logradouro.trim(), e.numero.trim()].filter(Boolean).join(', ')
  const local = [e.cidade.trim(), e.uf.trim()].filter(Boolean).join(' - ')
  return [primeiro, e.bairro.trim(), e.complemento.trim(), local,
          e.cep.trim() ? `CEP ${e.cep.trim()}` : ''].filter(Boolean).join(' · ')
})

async function carregarEnderecoDaOs() {
  const primeira = osEscolhidas.value[0]
  if (!primeira) return
  try {
    const r = await api.get(
      `/api/agendamento/os/${primeira.numero_os}/endereco`)
    enderecoDaOs.value = r
    if (!r.tem_endereco) return
    // ⚠️ So preenche o que esta VAZIO: se o operador ja digitou, o cadastro
    // da OS nao passa por cima -- ele veio depois na tela, nao antes.
    const vindo = r.endereco || {}
    const mapa = { cep: vindo.cep, logradouro: vindo.endereco,
                   numero: vindo.numero, bairro: vindo.bairro,
                   cidade: vindo.cidade, uf: vindo.uf,
                   complemento: vindo.complemento }
    const novosCortes = {}
    for (const [k, v] of Object.entries(mapa)) {
      if (v && !campos.value[k]) {
        let texto = String(v)
        const limite = LIMITES[k]
        if (limite && texto.length > limite) {
          novosCortes[k] = texto.length
          texto = texto.slice(0, limite)
        }
        campos.value[k] = texto
      }
    }
    cortados.value = { ...cortados.value, ...novosCortes }
  } catch (e) {
    // 🚨 Nao e erro de tela: o compromisso pode ser agendado com endereco
    // digitado. A tela diz que nao conseguiu ler o da OS.
    enderecoDaOs.value = { erro: e?.message || 'não deu para ler o endereço da OS' }
  }
}

async function buscarCep() {
  const limpo = campos.value.cep.replace(/\D/g, '')
  if (limpo.length !== 8) { cepEstado.value = 'curto'; return }
  cepEstado.value = 'buscando'
  try {
    const r = await api.get(`/api/cep/${limpo}`)
    if (!r.achado) { cepEstado.value = 'nao-existe'; return }
    campos.value.cep = r.cep
    // ⚠️ O CEP preenche rua, bairro, cidade e UF -- e NUNCA o numero, que
    // ele nao sabe. Numero vem do operador, sempre.
    campos.value.logradouro = r.logradouro || campos.value.logradouro
    campos.value.bairro = r.bairro || campos.value.bairro
    campos.value.cidade = r.cidade || campos.value.cidade
    campos.value.uf = r.uf || campos.value.uf
    cepEstado.value = 'achado'
  } catch (e) {
    // 🚨 "Nao deu para consultar" NAO e "CEP errado", e a tela diz qual dos
    // dois foi: o contrario faria o operador apagar um CEP certo.
    cepEstado.value = 'caiu'
    erro.value = e?.message || 'Não deu para consultar o CEP agora.'
  }
}

const clientesFiltrados = computed(() => {
  const termo = buscaCliente.value.trim().toUpperCase()
  const lista = clientes.value.filter((c) => !c.sem_cadastro)
  if (!termo) return lista.slice(0, 40)
  return lista.filter((c) => (c.nome || '').toUpperCase().includes(termo)).slice(0, 40)
})

async function carregarClientes() {
  ocupado.value = true
  erro.value = ''
  try {
    const r = await api.get('/api/agendamento/clientes')
    clientes.value = r.clientes || []
  } catch (e) {
    // 🚨 Lista vazia e ponte fora do ar são coisas diferentes, e a tela diz
    // qual é o caso: o contrário faria agendar por cima de serviço existente.
    erro.value = e?.message || 'Não deu para consultar as OS no FPSL.'
    clientes.value = []
  } finally {
    ocupado.value = false
  }
}

async function escolherCliente(c) {
  clienteEscolhido.value = c
  osEscolhidas.value = []
  ocupado.value = true
  erro.value = ''
  try {
    const r = await api.get(`/api/agendamento/clientes/${c.harmonit_id}/os`)
    osDoCliente.value = r.os || []
    jaAgendadas.value = r.ja_agendadas || []
    const sugestao = await api.get(
      `/api/agendamento/endereco-sugerido/${c.harmonit_id}`)
    // Sugestão, não preenchimento automático: 🔵 decisão 11 dele é que o
    // operador DIGITA. Endereço herdado em silêncio manda técnico ao lugar
    // errado.
    if (sugestao.endereco && !endereco.value) endereco.value = sugestao.endereco
  } catch (e) {
    erro.value = e?.message || 'Não deu para consultar as OS deste cliente.'
    osDoCliente.value = []
  } finally {
    ocupado.value = false
  }
}

/* A cor do selo do tipo. ⚠️ Mapa FECHADO, com os 5 nomes que o Harmonit
   devolve (medidos em 21/10): tipo que nao estiver aqui cai no neutro, em vez
   de a tela inventar cor para um nome que ela nao conhece. */
const CLASSE_DO_TIPO = {
  'Contrato': 'agm__tipo--contrato',
  'Solicitação de Cliente': 'agm__tipo--solicitacao',
  'Ordem de Serviço': 'agm__tipo--ordem',
  'Demanda Interna': 'agm__tipo--interna',
  'Teste ou Treinamento': 'agm__tipo--teste',
}

function seloDoTipo(nome) {
  return CLASSE_DO_TIPO[nome] || 'agm__tipo--sem-nome'
}

function placasDaOs(os) {
  if (!os.veiculos || !os.veiculos.length) return 'sem placa registrada'
  return os.veiculos.map((v) => v.placa).join(', ')
}

function alternarOs(os) {
  if (jaAgendadas.value.includes(os.numero_os)) return
  const i = osEscolhidas.value.findIndex((o) => o.numero_os === os.numero_os)
  if (i >= 0) osEscolhidas.value.splice(i, 1)
  else osEscolhidas.value.push({
    numero_os: os.numero_os,
    placa: (os.veiculos && os.veiculos[0] && os.veiculos[0].placa) || null,
    // Ponta 1: o nome do tipo vai GRAVADO no compromisso (retrato, como a
    // placa), para o cabeçalho da mensagem. ⚠️ Nulo é o caso comum -- 173 das
    // 547 OS têm tipo fora da lista do Harmonit -- e o cabeçalho omite o
    // segmento nesse caso, em vez de imprimir número ou rótulo inventado.
    tipo_nome: os.tipo_nome || null,
  })
}

const osMarcada = (os) => osEscolhidas.value.some((o) => o.numero_os === os.numero_os)

const podeAgendar = computed(() =>
  !!quando.value && !!clienteEscolhido.value && osEscolhidas.value.length > 0)

async function gravarAgendamento() {
  ocupado.value = true
  erro.value = ''
  try {
    agendado.value = await api.post('/api/agendamentos', {
      conversa_id: props.conversaId,
      cliente_harmonit_id: clienteEscolhido.value.harmonit_id,
      cliente_nome: clienteEscolhido.value.nome,
      inicio: new Date(quando.value).toISOString(),
      endereco: linhaDoEndereco.value || endereco.value.trim() || null,
      endereco_campos: { ...campos.value },
      ordens: osEscolhidas.value,
      orcamento_id: orcamentoEmitido.value ? orcamentoEmitido.value.id : null,
      // 🆕 O retrato do deslocamento (migração 077): de onde saiu e quanto se
      // cobrou NESTE compromisso. ⚠️ Nulos quando a calculadora não foi usada,
      // que é o caso de todo dia.
      origem_endereco: origemDoKm.value ? linhaDaOrigem(origemDoKm.value) : null,
      km: kmDoOrcamento.value,
    })
    passo.value = 4
  } catch (e) {
    erro.value = e?.message || 'Não deu para gravar o agendamento.'
  } finally {
    ocupado.value = false
  }
}

/* ---------------------------------------------------------------- Confirmar */
const aguardando = ref([])
const marcados = ref([])
const responsavel = ref('')

async function carregarAguardando() {
  if (!props.clienteHarmonitId) return
  ocupado.value = true
  erro.value = ''
  try {
    const r = await api.get(`/api/agendamento/aguardando/${props.clienteHarmonitId}`)
    aguardando.value = r.agendamentos || []
  } catch (e) {
    erro.value = e?.message || 'Não deu para ler o que espera confirmação.'
  } finally {
    ocupado.value = false
  }
}

function alternarMarcado(a) {
  const i = marcados.value.indexOf(a.id)
  if (i >= 0) marcados.value.splice(i, 1)
  else marcados.value.push(a.id)
}

/* 🚨 A MONTAGEM DAS DUAS MENSAGENS MORA EM `util/mensagem_agendamento.js`, e
   não aqui: desde 21/10 a `ATD_7.1` também as monta ("Reenviar confirmação",
   ponta 2 do plano), e a mesma mensagem escrita em dois lugares viraria duas
   mensagens diferentes no primeiro ajuste de campo. A do cliente é a única que
   sai para fora da casa. */
function textos(grupo) {
  return textosDoGrupo(grupo, { responsavelPadrao: responsavel.value })
}

const mensagens = ref([])

/* ---- F5: ENVIAR AO CLIENTE, E ABRIR NO TECNICO (🔵 21/10) ----------------
   *"os botões de cada texto podem ser: 'Enviar ao cliente' e do outro 'Abrir
   na conversa do tecnico', então envia o primeiro e o modal persiste, como
   orçamento faz, dai operador decide clicar no outro ou não, não sendo
   obrigatório"*.

   🚨 O MODAL PERSISTE DEPOIS DE ENVIAR, como o orcamento: fechar sozinho
   levaria embora o texto do tecnico, que e o segundo passo opcional.

   ⚠️ A DECISAO 6 DELE CONTINUA VALENDO -- *"quem envia e o atendente"*: o
   botao e um clique dele, e o que desapareceu foi o desvio pelo compositor.

   🚨 ENVIAR E A CONVERSA ABERTA, e so ela: a rota `/responder` exige estar
   na conversa, e a do tecnico e outra. Por isso o segundo botao ABRE em vez de
   enviar -- prometer envio ali seria botao que nao cumpre. */
async function enviarAoCliente(m) {
  m.enviando = true
  m.erroEnvio = ''
  try {
    await api.post(`/api/conversas/${props.conversaId}/responder`,
                   { texto: m.doCliente })
    m.enviado = true
  } catch (e) {
    m.erroEnvio = e?.message || 'Não deu para enviar.'
  } finally {
    m.enviando = false
  }
}

/* O rascunho que seria perdido ao abrir a conversa do técnico.
   🚨 26/10: ERA UM `window.confirm`, e ele perguntava *"substituir?"* SEM
   MOSTRAR o texto -- quem decidia decidia às cegas sobre o que outra pessoa
   digitou. Mesmo defeito, mesma correção da `ATD_7.1`. ⚠️ Este era o GÊMEO
   que a auditoria final pegou: eu havia consertado um de dois, porque o
   mecanismo do rascunho (Bloco 7) é usado por duas telas. */
const rascunhoEmRisco = ref(null)   // { mensagem, chave, havia }

function abrirNoTecnico(m) {
  if (!m.conversaDoTecnico) return
  /* 🚨 O caminho e o RASCUNHO POR CONVERSA (Bloco 7, 15/10): a Caixa semeia
     o compositor com `movizap.rascunho.<id>` ao abrir a conversa. ⚠️ Nao
     sobrescreve texto nao enviado de ninguem sem perguntar. */
  const chave = `movizap.rascunho.${m.conversaDoTecnico}`
  try {
    const havia = localStorage.getItem(chave)
    if (havia && havia.trim() && havia !== m.doTecnico) {
      rascunhoEmRisco.value = { mensagem: m, chave, havia }
      return
    }
    localStorage.setItem(chave, m.doTecnico)
  } catch { /* sem storage: abre de todo jeito, o texto esta na tela */ }
  emit('fechar')
  router.push(`/atendimento/${m.conversaDoTecnico}`)
}

/* A segunda metade: a pessoa viu o que seria perdido e disse para substituir.
   ⚠️ A gravação continua dentro de `try`: o motivo do `catch` (janela privada,
   storage bloqueado) não desaparece porque a pergunta mudou de forma. */
function substituirRascunhoDoTecnico() {
  const { mensagem, chave } = rascunhoEmRisco.value
  try {
    localStorage.setItem(chave, mensagem.doTecnico)
  } catch { /* sem storage: abre de todo jeito, o texto esta na tela */ }
  rascunhoEmRisco.value = null
  emit('fechar')
  router.push(`/atendimento/${mensagem.conversaDoTecnico}`)
}

async function confirmar() {
  if (!responsavel.value.trim()) {
    erro.value = 'Diga quem acompanha o técnico — é campo das duas mensagens.'
    return
  }
  ocupado.value = true
  erro.value = ''
  try {
    const confirmados = []
    for (const id of marcados.value) {
      confirmados.push(await api.post(`/api/agendamentos/${id}/confirmar`,
                                      { responsavel_cliente: responsavel.value.trim() }))
    }
    /* ⚠️ Cada mensagem ganha estado PROPRIO de envio: sao varias quando ha
       horarios diferentes, e um estado compartilhado marcaria todas como
       enviadas no primeiro clique. E `conversaDoTecnico` sai do compromisso --
       a conversa de ORIGEM e a do tecnico (decisao dele de 07/10). */
    mensagens.value = agrupar(confirmados).map((grupo) => ({
      ...textos(grupo),
      conversaDoTecnico: grupo[0]?.conversa_id || null,
      enviando: false,
      enviado: false,
      erroEnvio: '',
    }))
  } catch (e) {
    erro.value = e?.message || 'Não deu para confirmar.'
  } finally {
    ocupado.value = false
  }
}

function usar(texto) {
  emit('inserir', texto)
  emit('fechar')
}

onBeforeUnmount(() => document.removeEventListener('keydown', aoTeclarNoModal))

onMounted(() => {
  document.addEventListener('keydown', aoTeclarNoModal)
  if (ehTecnico.value) {
    /* 🚨 A CONVERSA VAI NO PARÂMETRO, e o servidor descobre o técnico dela —
       é a régua da calculadora de KM: de quem é o preço não vem do navegador.
       Mandar o id do contato daqui deixaria qualquer um com a tela ler a tabela
       de preço de outro técnico. */
    api.get(`/api/orcamento/catalogo?conversa_id=${props.conversaId}`).then((r) => {
      catalogo.value = r.catalogo || []
      proximoNumero.value = r.proximo_numero
      if (!linhas.value.length) linhas.value = linhasIniciais()
    }).catch((e) => { erro.value = e?.message || 'Não deu para ler o catálogo.' })
    carregarClientes()
  }
  if (ehCliente.value) carregarAguardando()
})
</script>

<template>
  <div class="modal agm__fundo" @mousedown="aoDescerNoFundo" @click="aoClicarNoFundo">
    <section class="agm" role="dialog" aria-label="Agendar serviço">
      <header class="agm__topo">
        <h2 class="agm__titulo">Agendar serviço</h2>
        <button class="botao botao--fantasma botao--icone" type="button"
                aria-label="Fechar" @click="tentarFechar">
          <i class="bi bi-x-lg" aria-hidden="true"></i>
        </button>
      </header>

      <!-- A calculadora de KM, por cima deste modal (26/10).
           ⚠️ O destino nasce de `campos` (os sete do passo 3), NÃO de
           `endereco` -- aquele é a LINHA de texto montada, e o modal precisa
           dos campos para consultar CEP e para o serviço de rotas. Eu ia
           passar a linha: o `grep` nas refs pegou antes.
           ⚠️ E vai `conversa-id`, não o id do contato: quem descobre de quem é
           a origem é o servidor (ver `KmEntrada`). -->
      <ModalKm
        v-if="kmDaLinha"
        :conversa-id="conversaId"
        :destino-inicial="campos"
        @usar="aplicarKm"
        @fechar="kmDaLinha = null"
      />

      <!-- 🆕 10/12: a MESMA edição da tela de Orçamentos, aberta daqui. -->
      <EditarOrcamento v-if="editandoOrcamento" :orcamento-id="editandoOrcamento"
                       @fechar="editandoOrcamento = null" @salvo="aoEditarOrcamento" />

      <!-- O rascunho do colega que seria substituído ao abrir a conversa do
           técnico (26/10). 🚨 MOSTRA O QUE SERIA PERDIDO: o `window.confirm`
           daqui perguntava sem mostrar nada. Fica DENTRO da caixa, no mesmo
           lugar da trava de sair -- um segundo modal por cima esconderia o
           texto de que ele fala. -->
      <div v-if="rascunhoEmRisco" class="agm__pergunta" role="alertdialog"
           aria-label="Substituir o texto do compositor?">
        <div class="agm__pergunta-caixa">
          <p class="modal__titulo">Substituir o texto do compositor?</p>
          <p class="modal__texto">
            A conversa do técnico já tem texto não enviado. Substituir apaga o
            que está lá.
          </p>
          <pre class="agm__rascunho">{{ rascunhoEmRisco.havia.slice(0, 400) }}</pre>
          <div class="agm__pergunta-acoes">
            <button class="botao botao--perigo" type="button"
                    @click="substituirRascunhoDoTecnico">
              Substituir e abrir
            </button>
            <button class="botao botao--primario" type="button"
                    @click="rascunhoEmRisco = null">
              Voltar
            </button>
          </div>
        </div>
      </div>

      <!-- 🔵 A trava que ele pediu em 21/10, com os botões NOMEADOS (26/10).
           Dentro da caixa de propósito: um segundo modal escureceria o
           trabalho que está em jogo. -->
      <div v-if="perguntandoSair" class="agm__pergunta" role="alertdialog"
           aria-label="Cancelar o agendamento?">
        <div class="agm__pergunta-caixa">
          <p class="modal__titulo">Cancelar o agendamento?</p>
          <p class="modal__texto">
            O que não foi gravado se perde: orçamento em digitação, OS
            marcadas, data e endereço.
          </p>
          <div class="agm__pergunta-acoes">
            <button class="botao botao--perigo" type="button" @click="emit('fechar')">
              Cancelar o agendamento
            </button>
            <button class="botao botao--primario" type="button"
                    @click="perguntandoSair = false">
              Continuar
            </button>
          </div>
        </div>
      </div>

      <!-- 🚨 Sem contato o botão EXPLICA, em vez de sumir. -->
      <p v-if="!abas.length" class="aviso aviso--info">
        Esta conversa não tem contato marcado como <b>técnico</b> nem como
        <b>cliente</b>. Marque o tipo do contato na ficha ao lado: o orçamento
        sai no nome do técnico, e a confirmação é do cliente.
      </p>

      <template v-else>
        <nav class="agm__abas">
          <button v-for="a in abas" :key="a.id" type="button"
                  class="agm__aba" :class="{ 'agm__aba--ativa': aba === a.id }"
                  @click="aba = a.id">{{ a.rotulo }}</button>
        </nav>

        <p v-if="erro" class="aviso aviso--erro">{{ erro }}</p>

        <!-- ------------------------------------------------- aba Orçamento -->
        <div v-if="aba === 'orcamento'" class="agm__corpo">
          <!-- 🚨 EMITIDO E NÃO ENVIADO É UM TERCEIRO CASO, e precisa de
               nome próprio: o documento existe, o número já foi gasto, e só o
               envio falhou. Em 21/10 isso apareceu como "erro ao gerar PDF",
               que era falso nas três palavras. -->
          <template v-if="orcamentoEmitido">
            <!-- 🚨 A CADEIA v-if/v-else NÃO PODE SER CORTADA AO MEIO. Pôr um
                 <p> entre o `v-if` e o `v-else` fez os dois avisos saírem
                 juntos: "o PDF foi" e "o PDF não chegou", na mesma tela.
                 Achado por teste. -->
            <p v-if="orcamentoEmitido.enviado && orcamentoEmitido.enviado.ok"
               class="aviso aviso--ok">
              Orçamento <b>nº {{ orcamentoEmitido.numero }}</b> emitido —
              R$ {{ emReais(orcamentoEmitido.total_centavos) }}. O PDF foi para
              a conversa.
            </p>
            <p v-else class="aviso aviso--atencao">
              Orçamento <b>nº {{ orcamentoEmitido.numero }}</b> foi gerado —
              R$ {{ emReais(orcamentoEmitido.total_centavos) }} —, mas
              <b>o PDF não chegou à conversa</b>:
              {{ (orcamentoEmitido.enviado && orcamentoEmitido.enviado.motivo)
                 || 'o envio não respondeu' }}.
              O número já foi usado, então reenvie este mesmo documento em vez
              de emitir outro.
            </p>

            <!-- 🔵 21/10, decisão dele: o documento leva o nome do CADASTRO DO
                 HARMONIT, achado pelo telefone do contato. A tela diz qual
                 nome saiu — descobrir isso abrindo o PDF seria tarde. -->
            <p v-if="orcamentoEmitido.tecnico_do_harmonit
                     && orcamentoEmitido.tecnico_do_harmonit.achado"
               class="agm__dica">
              Saiu em nome de <b>{{ orcamentoEmitido.tecnico_nome }}</b>, como
              está no cadastro do Harmonit.
            </p>
            <p v-else-if="orcamentoEmitido.tecnico_nome" class="aviso aviso--atencao">
              Não achei este técnico no cadastro do Harmonit pelo telefone do
              contato, então o documento saiu com o nome daqui:
              <b>{{ orcamentoEmitido.tecnico_nome }}</b>.
            </p>

            <!-- 🆕 11/12: o que foi gravado na OS (ou por que não foi). -->
            <ResultadoNaOs :resultado="orcamentoEmitido.os" :orcamento-id="orcamentoEmitido.id"
                           @gravado="(r) => { orcamentoEmitido = { ...orcamentoEmitido, os: r } }" />
            <div v-if="!(orcamentoEmitido.enviado && orcamentoEmitido.enviado.ok)"
                 class="agm__acoes">
              <button class="botao botao--primario" type="button"
                      :disabled="ocupado" @click="reenviarOrcamento">
                {{ ocupado ? 'Reenviando…' : 'Reenviar o PDF' }}
              </button>
            </div>
          </template>

          <template v-else>
            <p class="agm__dica">
              Próximo número: <b>{{ proximoNumero ?? '—' }}</b>. O número só é
              gasto quando o PDF é gerado.
            </p>

            <label class="agm__campo">
              <span>OS deste orçamento (números, separados por vírgula)</span>
              <input v-model="osDoOrcamento" class="campo__entrada"
                     placeholder="17015, 17016" />
            </label>

            <!-- 🆕 10/12, dele: "um campo para o KM". A primeira linha por km
                 ganha campo próprio, com a calculadora de sempre. -->
            <div v-if="linhaDoKm" class="agm__km">
              <label class="agm__campo agm__km-campo">
                <span>KM do deslocamento</span>
                <input v-model="linhaDoKm.quantidade" class="campo__entrada agm__num"
                       inputmode="decimal" aria-label="KM do deslocamento" />
              </label>
              <label class="agm__campo agm__km-campo">
                <span>R$ por km</span>
                <input v-model="linhaDoKm.preco_unit" class="campo__entrada agm__num"
                       inputmode="decimal" placeholder="0,00" aria-label="Preço por km" />
              </label>
              <button type="button" class="botao botao--pequeno botao--contorno"
                      title="Calcular o KM do deslocamento"
                      @click="abrirCalculadoraDeKm(linhaDoKm)">
                <i class="bi bi-signpost-2" aria-hidden="true"></i> calcular
              </button>
              <b class="agm__km-valor">R$ {{ emReais(centavosDaLinha(linhaDoKm)) }}</b>
            </div>
            <p class="agm__dica">Os serviços da ficha do técnico já estão na lista:
              ponha a quantidade no que vai fazer. Quantidade 0 não vai no PDF.</p>

            <table class="tabela agm__itens">
              <thead>
                <tr><th>Serviço</th><th>Preço unit.</th><th>Qtde.</th><th>Un.</th><th>Valor</th><th></th></tr>
              </thead>
              <tbody>
                <template v-for="(l, i) in linhas" :key="i">
                <tr v-if="l !== linhaDoKm" :class="{ 'agm__linha--zero': ehZero(l) }">
                  <td>
                    <select v-model="l.servico" class="campo__entrada"
                            @change="trocarServico(l)">
                      <option v-for="c in catalogo" :key="c.servico" :value="c.servico">
                        {{ c.servico }}
                      </option>
                    </select>
                  </td>
                  <td>
                    <input v-model="l.preco_unit" class="campo__entrada agm__num"
                           inputmode="decimal" placeholder="0,00" />
                    <!-- 🔵 04/11: quem monta precisa saber que o valor é
                         CADASTRO, não digitação de alguém — e que pode mudá-lo.
                         Sem isto, um número que aparece sozinho no campo é um
                         número de origem desconhecida. -->
                    <span v-if="l.daFicha" class="agm__daficha"
                          title="Veio da tabela de preço da ficha deste técnico. Pode ser alterado.">
                      da ficha
                    </span>
                  </td>
                  <td>
                    <div class="agm__qtd">
                      <input v-model="l.quantidade" class="campo__entrada agm__num"
                             inputmode="decimal" />
                      <!-- 🚨 Só na linha cuja UNIDADE é km: calcular distância
                           para "PAGAMENTO DE TECNICO" não quer dizer nada. Pela
                           unidade e não pelo nome, para um serviço novo por km
                           ganhar a calculadora sozinho. -->
                      <button v-if="l.unidade === 'km'" type="button"
                              class="botao botao--pequeno botao--contorno"
                              title="Calcular o KM do deslocamento"
                              @click="abrirCalculadoraDeKm(l)">
                        <i class="bi bi-signpost-2" aria-hidden="true"></i> km
                      </button>
                    </div>
                  </td>
                  <td>{{ l.unidade }}</td>
                  <td>
                    R$ {{ emReais(centavosDaLinha(l)) }}
                  </td>
                  <td>
                    <button class="botao botao--fantasma botao--icone" type="button"
                            aria-label="Tirar linha" @click="linhas.splice(i, 1)">
                      <i class="bi bi-trash" aria-hidden="true"></i>
                    </button>
                  </td>
                </tr>
                </template>
              </tbody>
            </table>

            <!-- 🆕 11/12: com mais de uma OS, cada linha que vai diz a OS dela. -->
            <div v-if="ordensDoOrcamento.length > 1 && linhasQueVao.length" class="agm__os-das-linhas">
              <p class="agm__dica">De qual OS é cada linha. Linha em mais de uma OS reparte o valor por igual.</p>
              <p v-for="(l, i) in linhasQueVao" :key="'os' + i" class="agm__os-da-linha">
                <span>{{ l.servico }}</span>
                <OsDaLinha v-model="l.os" :ordens="ordensDoOrcamento" :rotulo="`OS de ${l.servico}`" />
              </p>
            </div>

            <div class="agm__linha">
              <button class="botao botao--contorno" type="button"
                      @click="linhas.push(linhaNova())">Mais uma linha</button>
              <b class="agm__total">Total: R$ {{ emReais(totalCentavos) }}</b>
            </div>

            <div class="agm__acoes">
              <button class="botao botao--primario" type="button"
                      :disabled="ocupado || !podeEmitir" @click="emitirOrcamento">
                {{ ocupado ? 'Gerando…' : 'Gerar e anexar o PDF' }}
              </button>
            </div>
          </template>
        </div>

        <!-- ------------------------------------- aba Últimos orçamentos (🆕 10/12) -->
        <div v-else-if="aba === 'ultimos'" class="agm__corpo">
          <p v-if="!ultimos.carregado" class="agm__dica">Lendo os orçamentos deste técnico…</p>
          <p v-else-if="ultimos.erro" class="aviso aviso--erro">{{ ultimos.erro }}</p>
          <p v-else-if="!ultimos.lista.length" class="agm__dica">Nenhum orçamento deste técnico ainda.</p>
          <table v-else class="tabela agm__ultimos">
            <thead><tr><th>Nº</th><th>Data</th><th>OS</th><th>Total</th><th></th></tr></thead>
            <tbody>
              <tr v-for="o in ultimos.lista" :key="o.id" :class="{ 'agm__ultimo--cancelado': o.cancelado_em }">
                <td>{{ o.numero }}<span v-if="o.versao > 1" class="agm__versao"> v{{ o.versao }}</span></td>
                <td>{{ dataBr(o.criado_em) }}</td>
                <td>{{ (o.ordens_os || []).join(', ') || '—' }}</td>
                <td>R$ {{ emReais(o.total_centavos) }}</td>
                <td>
                  <button v-if="o.editavel" class="botao botao--pequeno botao--contorno" type="button"
                          @click="editandoOrcamento = o.id">Editar</button>
                  <span v-else class="agm__travado" :title="o.trava">
                    <i class="bi bi-lock" aria-hidden="true"></i> travado
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
          <div class="agm__linha">
            <button class="botao botao--fantasma" type="button" @click="verTodosOsOrcamentos">
              Ver todos em Orçamentos <i class="bi bi-arrow-right" aria-hidden="true"></i>
            </button>
          </div>
        </div>

        <!-- --------------------------------------------------- aba Agendar -->
        <div v-else-if="aba === 'agendar'" class="agm__corpo">
          <template v-if="agendado">
            <p class="aviso aviso--ok">
              Agendado para <b>{{ dataBr(agendado.inicio) }} às {{ horaBr(agendado.inicio) }}</b>,
              esperando a confirmação do cliente. Abra a conversa do cliente para
              confirmar e enviar os avisos.
            </p>
            <!-- 🚨 A ESCRITA NO HARMONIT TEM VOZ PRÓPRIA. Ela pode falhar sem
                 derrubar o compromisso (o dono é o MoviZap), e calar a recusa
                 faria o operador achar que a OS foi agendada lá também. -->
            <p v-if="agendado.harmonit && agendado.harmonit.ligado
                     && agendado.harmonit.quantas_foram"
               class="aviso aviso--ok">
              A OS também foi agendada no Harmonit.
            </p>
            <p v-else-if="agendado.harmonit && agendado.harmonit.erro"
               class="aviso aviso--atencao">
              O compromisso vale aqui, mas <b>não foi agendado no Harmonit</b>:
              {{ agendado.harmonit.erro }}
            </p>
            <!-- 🆕 10/12, dele: Concluir, porque o × dava a impressão de cancelar. -->
            <div class="agm__acoes">
              <button class="botao botao--primario" type="button"
                      @click="concluirAgendamento">Concluir</button>
            </div>
          </template>

          <template v-else>
            <ol class="agm__passos">
              <li :class="{ 'agm__passo--ativo': passo === 1 }">1. Data e hora</li>
              <li :class="{ 'agm__passo--ativo': passo === 2 }">2. Cliente e OS</li>
              <li :class="{ 'agm__passo--ativo': passo === 3 }">3. Resumo e endereço</li>
            </ol>

            <div v-if="passo === 1">
              <!-- 🔵 Sempre aberto: e parte da tela, nao um popup. -->
              <div class="agm__quando">
                <div class="agm__cal">
                  <CalendarioMes :selecionado="diaEscolhido" marcar-passado
                                 @escolher="escolherDia">
                    <!-- ⚠️ Dia passado NAO e proibido: remarcar servico que ja
                         aconteceu e caso real. A tela avisa, nao barra. -->
                    <template #nota>
                      <p v-if="diaEscolhido && diaEscolhido < hojeIso"
                         class="aviso aviso--atencao agm__cal-nota">
                        Este dia já passou. Dá para agendar, mas confira.
                      </p>
                    </template>
                  </CalendarioMes>
                </div>
                <div class="agm__horas">
                  <span class="agm__horas-rotulo">Horário</span>
                  <div class="agm__horas-grade">
                    <button v-for="h in horarios" :key="h" type="button"
                            class="agm__hora"
                            :class="{ 'agm__hora--ativo': h === horaEscolhida }"
                            @click="escolherHora(h)">{{ h }}</button>
                  </div>
                </div>
              </div>
              <label class="agm__campo">
                <span>Ou digite dia e hora (aceita fora do expediente)</span>
                <input v-model="quando" type="datetime-local" class="campo__entrada" />
              </label>
              <!-- 🆕 10/12, dele: o resumo do dia escolhido, para não colidir. -->
              <div v-if="diaEscolhido" class="agm__dodia">
                <b class="agm__dodia-titulo">Neste dia, {{ dataBr(diaEscolhido + 'T12:00') }}</b>
                <p v-if="doDia.carregando" class="agm__dica">Lendo…</p>
                <p v-else-if="doDia.erro" class="aviso aviso--erro">{{ doDia.erro }}</p>
                <p v-else-if="!doDia.lista.length" class="agm__dica">Nenhum agendamento neste dia.</p>
                <ul v-else class="agm__dodia-lista">
                  <li v-for="a in doDia.lista" :key="a.id"
                      :class="{ 'agm__dodia--choque': choca(a), 'agm__dodia--meu': a.mesmo_tecnico }">
                    <b>{{ horaBr(a.inicio) }}</b>
                    <span>{{ a.tecnico_nome || '—' }} · {{ a.cliente_nome || '—' }}<template v-if="a.ordens && a.ordens.length"> · OS {{ a.ordens.join(', ') }}</template></span>
                    <span v-if="choca(a)" class="agm__dodia-selo">mesmo técnico, perto deste horário</span>
                    <span v-else class="agm__dodia-estado">{{ a.estado }}</span>
                  </li>
                </ul>
              </div>
              <div class="agm__acoes">
                <button class="botao botao--primario" type="button"
                        :disabled="!quando" @click="passo = 2">Continuar</button>
              </div>
            </div>

            <div v-else-if="passo === 2">
              <p class="agm__dica">
                Só clientes com <b>OS em aberto nos últimos 6 meses</b>.
              </p>
              <label class="agm__campo">
                <span>Cliente</span>
                <input v-model="buscaCliente" class="campo__entrada"
                       placeholder="Buscar pelo nome" />
              </label>

              <ul v-if="!clienteEscolhido" class="agm__lista">
                <li v-for="c in clientesFiltrados" :key="c.harmonit_id">
                  <button type="button" class="agm__item" @click="escolherCliente(c)">
                    <span>{{ c.nome }}</span>
                    <small>{{ c.quantas_os }} OS</small>
                  </button>
                </li>
                <li v-if="!clientesFiltrados.length && !ocupado" class="agm__vazio">
                  Nenhum cliente com OS em aberto bate com esta busca.
                </li>
              </ul>

              <template v-else>
                <p class="agm__dica">
                  <b>{{ clienteEscolhido.nome }}</b>
                  <button class="botao botao--fantasma" type="button"
                          @click="clienteEscolhido = null">trocar</button>
                </p>
                <ul class="agm__lista">
                  <li v-for="os in osDoCliente" :key="os.numero_os">
                    <button type="button" class="agm__item"
                            :class="{ 'agm__item--marcado': osMarcada(os),
                                      'agm__item--preso': jaAgendadas.includes(os.numero_os) }"
                            :disabled="jaAgendadas.includes(os.numero_os)"
                            @click="alternarOs(os)">
                      <span class="agm__item-linha">
                        <!-- 🔵 21/10: *"o tipo da OS pode ter mais destaque"*. O
                             tipo e o que o CLIENTE le no cabecalho da mensagem,
                             entao ganha o mesmo peso do numero da OS -- selo
                             com cor por tipo, e nao linha miuda cinza.
                             ⚠️ Sem nome, o selo fica neutro e DIZ que nao ha
                             nome, em vez de desaparecer. -->
                        <span class="agm__tipo" :class="seloDoTipo(os.tipo_nome)">
                          {{ os.tipo_nome || 'tipo sem nome no Harmonit' }}
                        </span>
                        <b>OS {{ os.numero_os }}</b>
                        <span class="agm__fraco">{{ placasDaOs(os) }}</span>
                      </span>
                      <small>
                        {{ os.sem_situacao ? 'sem situação' : os.status_str }}
                        <template v-if="jaAgendadas.includes(os.numero_os)">
                          · já agendada
                        </template>
                      </small>
                    </button>
                  </li>
                  <li v-if="!osDoCliente.length && !ocupado" class="agm__vazio">
                    Este cliente não tem OS em aberto no período.
                  </li>
                </ul>
              </template>

              <div class="agm__acoes">
                <button class="botao botao--contorno" type="button" @click="passo = 1">Voltar</button>
                <button class="botao botao--primario" type="button"
                        :disabled="!osEscolhidas.length"
                        @click="passo = 3; carregarEnderecoDaOs()">Continuar</button>
              </div>
            </div>

            <div v-else-if="passo === 3">
              <p class="agm__dica">
                <b>{{ clienteEscolhido?.nome }}</b> ·
                {{ osEscolhidas.length }} OS ·
                {{ quando ? `${dataBr(quando)} às ${horaBr(quando)}` : '' }} ·
                técnico {{ contatoNome || '—' }}
              </p>
              <!-- 🔵 Campos separados, com os nomes do Harmonit. -->
              <div class="agm__endereco">
                <label class="agm__campo agm__campo--cep">
                  <span>CEP</span>
                  <span class="agm__cep-linha">
                    <input v-model="campos.cep" class="campo__entrada"
                           :maxlength="LIMITES.cep" inputmode="numeric"
                           placeholder="19013180" @keyup.enter="buscarCep" />
                    <button class="botao botao--contorno" type="button"
                            :disabled="cepEstado === 'buscando'" @click="buscarCep">
                      {{ cepEstado === 'buscando' ? 'Buscando…' : 'Buscar' }}
                    </button>
                  </span>
                </label>
                <label class="agm__campo agm__campo--rua">
                  <span>Rua <small>{{ campos.logradouro.length }}/{{ LIMITES.logradouro }}</small></span>
                  <input v-model="campos.logradouro" class="campo__entrada"
                         :maxlength="LIMITES.logradouro" @input="delete cortados.logradouro" />
                  <small v-if="cortados.logradouro" class="agm__corte">A OS tem {{ cortados.logradouro }} caracteres; aqui cabem {{ LIMITES.logradouro }}.</small>
                </label>
                <label class="agm__campo agm__campo--num">
                  <span>Número</span>
                  <input v-model="campos.numero" class="campo__entrada"
                         :maxlength="LIMITES.numero" @input="delete cortados.numero" />
                  <small v-if="cortados.numero" class="agm__corte">A OS tem {{ cortados.numero }} caracteres; aqui cabem {{ LIMITES.numero }}.</small>
                </label>
                <label class="agm__campo">
                  <span>Bairro <small>{{ campos.bairro.length }}/{{ LIMITES.bairro }}</small></span>
                  <input v-model="campos.bairro" class="campo__entrada"
                         :maxlength="LIMITES.bairro" @input="delete cortados.bairro" />
                  <small v-if="cortados.bairro" class="agm__corte">A OS tem {{ cortados.bairro }} caracteres; aqui cabem {{ LIMITES.bairro }}.</small>
                </label>
                <label class="agm__campo">
                  <span>Cidade <small>{{ campos.cidade.length }}/{{ LIMITES.cidade }}</small></span>
                  <input v-model="campos.cidade" class="campo__entrada"
                         :maxlength="LIMITES.cidade" @input="delete cortados.cidade" />
                  <small v-if="cortados.cidade" class="agm__corte">A OS tem {{ cortados.cidade }} caracteres; aqui cabem {{ LIMITES.cidade }}.</small>
                </label>
                <label class="agm__campo agm__campo--uf">
                  <span>UF</span>
                  <input v-model="campos.uf" class="campo__entrada"
                         :maxlength="LIMITES.uf" />
                </label>
                <label class="agm__campo">
                  <span>Complemento <small>{{ campos.complemento.length }}/{{ LIMITES.complemento }}</small></span>
                  <input v-model="campos.complemento" class="campo__entrada"
                         :maxlength="LIMITES.complemento" @input="delete cortados.complemento" />
                  <small v-if="cortados.complemento" class="agm__corte">A OS tem {{ cortados.complemento }} caracteres; aqui cabem {{ LIMITES.complemento }}.</small>
                </label>
              </div>

              <!-- 🚨 Os tres estados da consulta de CEP, separados: "nao
                   existe" e "nao deu para perguntar" nao sao a mesma coisa. -->
              <p v-if="cepEstado === 'curto'" class="aviso aviso--atencao">
                O CEP tem 8 dígitos.
              </p>
              <p v-else-if="cepEstado === 'nao-existe'" class="aviso aviso--atencao">
                Este CEP não existe na base dos Correios. Confira, ou preencha os
                campos à mão.
              </p>
              <p v-else-if="cepEstado === 'caiu'" class="aviso aviso--erro">
                Não deu para consultar o CEP agora — isto <b>não</b> quer dizer que
                ele está errado. Preencha à mão, ou tente de novo.
              </p>

              <p v-if="enderecoDaOs && enderecoDaOs.tem_endereco === false"
                 class="aviso aviso--info">
                Esta OS <b>não tem endereço</b> no Harmonit. O que você preencher
                aqui vai gravado nela.
              </p>
              <p v-else-if="enderecoDaOs && enderecoDaOs.erro" class="aviso aviso--atencao">
                Não deu para ler o endereço desta OS ({{ enderecoDaOs.erro }}). Dá
                para agendar: o endereço daqui é que vale.
              </p>

              <p v-if="!temRua" class="aviso aviso--atencao">
                Sem a rua, o endereço <b>não</b> vai para a OS do Harmonit — o
                compromisso vale aqui, mas lá fica como está.
              </p>
              <p v-if="linhaDoEndereco" class="agm__dica">
                O cliente vai ler: <b>{{ linhaDoEndereco }}</b>
              </p>
              <p v-if="orcamentoEmitido" class="agm__dica">
                Orçamento nº {{ orcamentoEmitido.numero }} vai junto.
              </p>
              <div class="agm__acoes">
                <button class="botao botao--contorno" type="button" @click="passo = 2">Voltar</button>
                <button class="botao botao--primario" type="button"
                        :disabled="ocupado || !podeAgendar" @click="gravarAgendamento">
                  {{ ocupado ? 'Gravando…' : 'Agendar' }}
                </button>
              </div>
            </div>
          </template>
        </div>

        <!-- ------------------------------------------------- aba Confirmar -->
        <div v-else-if="aba === 'confirmar'" class="agm__corpo">
          <p v-if="!clienteHarmonitId" class="aviso aviso--info">
            Esta conversa não está ligada a um cliente com cadastro no Harmonit,
            então não há agendamento para confirmar aqui.
          </p>

          <template v-else-if="!mensagens.length">
            <p class="agm__dica">Marque o que o cliente confirmou:</p>
            <ul class="agm__lista">
              <li v-for="a in aguardando" :key="a.id">
                <button type="button" class="agm__item"
                        :class="{ 'agm__item--marcado': marcados.includes(a.id) }"
                        @click="alternarMarcado(a)">
                  <span>
                    {{ dataBr(a.inicio) }} às {{ horaBr(a.inicio) }} —
                    OS {{ (a.ordens || []).map((o) => o.numero_os).join(', ') }}
                  </span>
                  <small>{{ a.tecnico_nome || 'sem técnico' }}</small>
                </button>
              </li>
              <li v-if="!aguardando.length && !ocupado" class="agm__vazio">
                Nada esperando confirmação para este cliente.
              </li>
            </ul>

            <label class="agm__campo">
              <span>Quem acompanha o técnico</span>
              <input v-model="responsavel" class="campo__entrada"
                     placeholder="Nome de quem recebe o técnico" />
            </label>

            <div class="agm__acoes">
              <button class="botao botao--primario" type="button"
                      :disabled="ocupado || !marcados.length" @click="confirmar">
                {{ ocupado ? 'Confirmando…' : 'Confirmar e escrever os avisos' }}
              </button>
            </div>
          </template>

          <template v-else>
            <p class="aviso aviso--ok">
              Confirmado. Os avisos abaixo ficam <b>prontos para você revisar e
              enviar</b> — nada sai daqui sozinho.
            </p>
            <div v-for="(m, i) in mensagens" :key="i" class="agm__mensagem">
              <h3>Para o cliente</h3>
              <!-- 🔵 21/10: *"ao invés de editar na caixa de mensagem, pode
                   editar ali no modal mesmo"*. -->
              <textarea v-model="m.doCliente" class="campo__entrada agm__texto"
                        rows="8"></textarea>
              <div class="agm__acoes">
                <button class="botao botao--primario" type="button"
                        :disabled="m.enviando || m.enviado"
                        @click="enviarAoCliente(m)">
                  {{ m.enviado ? 'Enviado' : (m.enviando ? 'Enviando…' : 'Enviar ao cliente') }}
                </button>
                <!-- 🆕 10/12: enviado um, o outro trava -- em 10/12 o mesmo
                     texto saiu duas vezes (17:24:13 pelo botão, 17:24:17 pelo
                     compositor), na mesma conversa. -->
                <button class="botao botao--contorno" type="button"
                        :disabled="m.enviado || m.enviando"
                        @click="usar(m.doCliente)">Escrever no compositor</button>
              </div>
              <p v-if="m.enviado" class="agm__dica">
                Foi para esta conversa. 🔵 O do técnico é opcional: clique ao
                lado só se quiser.
              </p>
              <p v-if="m.erroEnvio" class="aviso aviso--erro">{{ m.erroEnvio }}</p>

              <h3>Para o técnico</h3>
              <textarea v-model="m.doTecnico" class="campo__entrada agm__texto"
                        rows="9"></textarea>
              <div class="agm__acoes">
                <!-- 🚨 ABRE, NAO ENVIA: a conversa do tecnico e outra, e a rota
                     de envio exige estar nela. O texto vai no compositor. -->
                <button class="botao botao--contorno" type="button"
                        :disabled="!m.conversaDoTecnico"
                        @click="abrirNoTecnico(m)">Abrir na conversa do técnico</button>
                <span v-if="!m.conversaDoTecnico" class="agm__fraco">
                  este compromisso não guarda a conversa de origem
                </span>
              </div>
            </div>
          </template>
        </div>
      </template>
    </section>
  </div>
</template>

<style scoped>
/* 🚨 26/10: A CASCA PASSOU A SER A `.modal` GLOBAL (`componentes.css`), que
   já traz `position: fixed`, `inset: 0`, `z-index: var(--z-modal)`, a
   centralização e o fundo escurecido. Até aqui este bloco copiava as seis
   propriedades à mão -- com `z-index: 60` (o token é **200**) e a cor cravada
   em `rgba(15,23,42,.55)`. Com 60, qualquer coisa em `--z-flutuante` (100)
   passava POR CIMA do modal. Sobra só o que difere do padrão: o respiro, que
   aqui é menor porque a caixa é grande. */
.agm__fundo { padding: var(--e-3); }
.agm {
  position: relative;   /* a pergunta da trava se ancora aqui */
  display: flex;
  flex-direction: column;
  gap: var(--e-3);
  width: min(760px, 100%);
  max-height: 90vh;
  overflow-y: auto;
  padding: var(--e-4);
  border-radius: var(--r-lg);
  background: var(--superficie);
  color: var(--texto);
}

/* A pergunta da trava, dentro da caixa (molde do `ModalEdicao.vue`). */
.agm__pergunta {
  position: absolute;
  inset: 0;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: var(--e-4);
  background: rgba(15, 23, 42, .45);
}
.agm__pergunta-caixa {
  width: 100%;
  max-width: 380px;
  padding: var(--e-5);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-lg);
  background: var(--superficie);
}
.agm__pergunta-acoes { display: flex; flex-wrap: wrap; gap: var(--e-2); }

/* O trecho do rascunho que seria perdido: teto de altura, porque pode ser
   texto longo e a pergunta não é um leitor. */
.agm__rascunho {
  max-height: 22vh;
  overflow: auto;
  margin: 0 0 var(--e-4);
  padding: var(--e-3);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-sm);
  background: var(--superficie-2);
  font-size: var(--txt-sm);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.agm__topo { display: flex; align-items: center; justify-content: space-between; }

/* O calendario sempre aberto (F3) */
.agm__quando { display: flex; gap: var(--e-3); flex-wrap: wrap; align-items: flex-start; }
/* 🚨 26/10: o CSS da grade mudou de casa junto com ela, para
   `CalendarioMes.vue`. Aqui fica só o que é do modal: a coluna que embrulha o
   calendário e a nota do dia passado. */
.agm__cal { display: flex; flex-direction: column; gap: var(--e-2); min-width: 15rem; }

/* A quantidade e o botão de calcular, na mesma célula. */
.agm__qtd { display: flex; align-items: center; gap: var(--e-1); }
.agm__cal-nota { margin: 0; max-width: 30ch; }
.agm__horas { display: flex; flex-direction: column; gap: var(--e-1); }
.agm__horas-rotulo { font-size: var(--txt-xs); text-transform: uppercase; color: var(--texto-fraco); }
.agm__horas-grade {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 3px;
  max-height: 232px;
  overflow-y: auto;
}
.agm__hora {
  min-height: var(--altura-toque);
  padding: var(--e-2) var(--e-3);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-sm);
  background: var(--superficie-2);
  color: inherit;
  font-size: var(--txt-sm);
  cursor: pointer;
}
.agm__hora--ativo { background: var(--acento); color: #fff; border-color: var(--acento); }

/* O selo do tipo da OS (F2) */
.agm__item-linha { display: flex; align-items: center; gap: var(--e-2); flex-wrap: wrap; }
.agm__fraco { color: var(--texto-fraco); }
.agm__tipo {
  padding: 1px 8px;
  border-radius: 999px;
  font-size: var(--txt-xs);
  font-weight: var(--peso-forte);
  text-transform: uppercase;
  letter-spacing: .02em;
  color: #fff;
  white-space: nowrap;
}
.agm__tipo--contrato { background: #2563eb; }
.agm__tipo--solicitacao { background: #7c3aed; }
.agm__tipo--ordem { background: #0f766e; }
.agm__tipo--interna { background: #b45309; }
.agm__tipo--teste { background: #be123c; }
/* ⚠️ Sem nome: cinza e com borda, para nao parecer um tipo a mais. */
.agm__tipo--sem-nome {
  background: transparent;
  border: var(--borda-fina) solid var(--borda);
  color: var(--texto-fraco);
  text-transform: none;
}
.agm__titulo { margin: 0; font-size: var(--txt-lg); }
.agm__abas { display: flex; gap: var(--e-2); border-bottom: var(--borda-fina) solid var(--borda); }
.agm__aba {
  padding: var(--e-2) var(--e-3);
  border: 0;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--texto-fraco);
  font-size: var(--txt-sm);
  font-weight: var(--peso-forte);
  cursor: pointer;
}
.agm__aba--ativa { color: var(--acento); border-bottom-color: var(--acento); }
.agm__corpo { display: flex; flex-direction: column; gap: var(--e-3); }
.agm__campo { display: flex; flex-direction: column; gap: var(--e-1); font-size: var(--txt-sm); }
/* 16px: abaixo disso o iOS dá zoom ao focar (padrão dos quatro painéis). */
.agm__campo .campo__entrada { font-size: var(--txt-campo); }
.agm__daficha {
  display: block;
  font-size: .7rem;
  opacity: .65;
  margin-top: 2px;
}

.agm__num { width: 110px; font-size: var(--txt-campo); }
.agm__dica { margin: 0; color: var(--texto-fraco); font-size: var(--txt-sm); }
.agm__linha { display: flex; align-items: center; justify-content: space-between; gap: var(--e-3); }
/* 🆕 11/12: de qual OS é cada linha do orçamento (mais de uma OS). */
.agm__os-das-linhas { display: flex; flex-direction: column; gap: var(--e-1); }
.agm__os-da-linha { margin: 0; display: flex; align-items: center; gap: var(--e-2); flex-wrap: wrap; font-size: var(--txt-sm); }
.agm__total { font-size: var(--txt-md); }
.agm__acoes { display: flex; gap: var(--e-2); justify-content: flex-end; flex-wrap: wrap; }
/* 🆕 10/12 — KM com campo próprio, linhas da ficha, resumo do dia, últimos orçamentos */
.agm__km { display: flex; align-items: flex-end; gap: var(--e-2); flex-wrap: wrap;
  padding: var(--e-2) var(--e-3); border: 1px solid var(--borda); border-radius: var(--r-md);
  background: var(--superficie-2); }
.agm__km-campo { flex: 0 0 auto; }
.agm__km-valor { margin-left: auto; white-space: nowrap; }
.agm__linha--zero td { color: var(--texto-apagado); }
.agm__ultimos td { vertical-align: middle; }
.agm__ultimo--cancelado td { color: var(--texto-apagado); text-decoration: line-through; }
.agm__versao { font-size: var(--txt-xs); color: var(--texto-fraco); }
.agm__travado { font-size: var(--txt-xs); color: var(--texto-fraco); white-space: nowrap; }
.agm__dodia { margin-top: var(--e-3); border-top: 1px solid var(--borda); padding-top: var(--e-2); }
.agm__dodia-titulo { font-size: var(--txt-sm); }
.agm__dodia-lista { list-style: none; margin: var(--e-1) 0 0; padding: 0; display: flex; flex-direction: column; gap: var(--e-1); }
.agm__dodia-lista li { display: grid; grid-template-columns: 4em minmax(0, 1fr) auto; gap: var(--e-2);
  align-items: center; font-size: var(--txt-sm); padding: var(--e-1) var(--e-2);
  border-left: 3px solid var(--borda); }
.agm__dodia--meu { background: var(--superficie-2); }
.agm__dodia--choque { border-left-color: var(--erro); background: var(--erro-suave); }
.agm__dodia-selo { font-size: var(--txt-xs); font-weight: var(--peso-forte); color: var(--erro-texto);
  background: var(--superficie); border: 1px solid var(--erro-borda); border-radius: var(--r-full);
  padding: 1px var(--e-2); white-space: nowrap; }
.agm__dodia-estado { font-size: var(--txt-xs); color: var(--texto-fraco); white-space: nowrap; }
.agm__passos { display: flex; gap: var(--e-3); margin: 0; padding: 0; list-style: none; font-size: var(--txt-sm); color: var(--texto-fraco); }
.agm__passo--ativo { color: var(--acento); font-weight: var(--peso-forte); }
.agm__lista { list-style: none; margin: 0; padding: 0; max-height: 280px; overflow-y: auto; display: flex; flex-direction: column; gap: 4px; }
.agm__item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--e-2);
  width: 100%;
  padding: var(--e-2) var(--e-3);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-sm);
  background: var(--superficie-2);
  color: inherit;
  text-align: left;
  cursor: pointer;
}
.agm__item--marcado { border-color: var(--acento); background: var(--acento-suave, var(--superficie-3)); }
.agm__item--preso { opacity: .55; cursor: not-allowed; }
.agm__item small { color: var(--texto-fraco); }
.agm__vazio { padding: var(--e-3); color: var(--texto-fraco); font-size: var(--txt-sm); }
.agm__endereco { display: grid; grid-template-columns: repeat(2, minmax(160px, 1fr)); gap: var(--e-2); }
.agm__endereco .agm__campo span small { color: var(--texto-fraco); font-weight: 400; }
.agm__campo--rua { grid-column: span 2; }
/* Aviso de corte: sutil de propósito (decisão dele, 17/11). */
.agm__corte { color: var(--texto-fraco); font-size: var(--txt-xs); font-weight: 400; }
.agm__cep-linha { display: flex; gap: var(--e-1); }
.agm__texto { width: 100%; font-family: inherit; font-size: var(--txt-sm); }
.agm__mensagem { display: flex; flex-direction: column; gap: var(--e-2); }
.agm__mensagem h3 { margin: 0; font-size: var(--txt-sm); }
.agm__mensagem pre {
  margin: 0;
  padding: var(--e-3);
  border-radius: var(--r-sm);
  background: var(--superficie-2);
  font-family: inherit;
  font-size: var(--txt-sm);
  white-space: pre-wrap;
}
</style>
