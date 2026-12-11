<script setup>
/* ============================================================================
   CAR_1.1 — Contas a Receber. Migrada do FPSL (`contas_receber.html`) em
   09/12/2026: mesmas rotas (`car/*`), pela passagem `/api/fpsl`, com TODAS as
   ações de lá (preço, exceção, renovar, cancelar, anular, lote, espelho do
   faturado, exportações). O FPSL continua dono do dado e da regra.

   🔵 08/12, dele: *"contas a receber por cliente, resumo dentro da ficha por
   periodo, abrindo no atual, limite de 90 dias no filtro, exportar permite
   periodo completo"*; *"grid deve seguir a logica de abrir em 10"*. Os
   CONTRATOS (onde mora a ação) estão dentro da ficha do cliente.
   🚨 O topo traz NÚMERO, não comentário (*"limpe-as"*, 08/12).
   🚨 CANCELAR CONFIRMA e diz o efeito: para o FATURAMENTO, as placas ficam.
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'

import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GavetaFin from './GavetaFin.vue'
import GradeFin from './GradeFin.vue'
import { baixarCsv, competenciaAtual, dataBr, din, isoCurto, num, porNome, quando, reais, textoDoErro } from './formatos.js'

const SIT_TAG = { ATIVO: ['chip--ok', 'ATIVO'], INATIVO: ['chip--erro', 'INATIVO'] }
const PLACA_TAG = {
  ATIVA: ['chip--ok', 'Ativa'],
  EM_AVISO_PREVIO: ['chip--aviso', 'Em aviso prévio'],
  SUBSTITUIDA: ['chip--acento', 'Substituída'],
  RESCINDIDA: ['chip--erro', 'Rescindida'],
}
const COLUNAS_RESUMO = [['contratos', 'Contratos'], ['placas', 'Placas'], ['entraram_no_mes', 'Entraram'],
  ['sairam_no_mes', 'Saíram'], ['com_valor', 'Com preço'], ['sem_valor', 'Sem preço'], ['total', 'Valor']]

const competencia = ref(competenciaAtual())
const msg = ref('')
const msgErro = ref(false)
const achados = ref(null)            // a busca ampla do servidor
const contratos = ref([])
/* 🔵 10/12, dele: "abre só com os ativos ... flag ocultar inativos". Ligada, o
   servidor manda só os contratos ATIVOS (menos dado e menos tempo). */
const ocultarInativos = ref(true)
const carregandoGrade = ref(true)
const erroGrade = ref('')
const fila = ref([])
const grade = ref(null)
const maisAberto = ref(false)

/* ── ficha (gaveta): cliente OU contrato, uma por vez ── */
const gaveta = ref(null)             // { tipo: 'cliente'|'contrato', ... }
const abaCliente = ref('resumo')
const resDe = ref('')
const resAte = ref('')
const resumo = ref(null)             // [{ mes, t }]
const msgResumo = ref('')
const contrato = ref(null)           // resposta de car/termo
const erroContrato = ref('')
const acValor = ref('')
const acMotivo = ref('')
const acPlaca = ref('')
const msgAcao = ref('')
const msgAcaoErro = ref(false)

/* ── espelho do faturado ── */
const espelhoAberto = ref(false)
const espelho = ref(null)
const erroEspelho = ref('')
const msgEspelho = ref('')
const msgEspelhoErro = ref(false)
const atualizando = ref(false)

/* ── lote ── */
const loteAberto = ref(false)
const loteValor = ref('')
const loteMotivo = ref('')
const loteQuantos = ref('0')
const msgLote = ref('')
const msgLoteErro = ref(false)
const resultadoLote = ref(null)

function qs(extra = {}) {
  const p = new URLSearchParams()
  if (competencia.value) p.set('competencia', competencia.value)
  for (const [k, v] of Object.entries(extra)) if (v) p.set(k, v)
  return p.toString()
}
function aviso(texto, erro) { msg.value = texto; msgErro.value = !!erro }

/* 🔵 10/12, dele: saiu o bloco de totais do topo ("Mensalidade do contrato ·
   Cobrado no Harmonit · Recebido · Em aberto"). A tela é a carteira por cliente. */

/* ── a grade: por CLIENTE ── */
function agruparPorCliente(lista) {
  const m = new Map()
  for (const c of lista || []) {
    if (!m.has(c.cnpj)) {
      m.set(c.cnpj, { cnpj: c.cnpj, nome: c.nome || c.cnpj, fantasia: c.fantasia || '', contratos: [], ativos: 0,
        placas_ativas: 0, placas_sem_valor: 0, valor: 0, divergencias: 0, empresas: new Set() })
    }
    const g = m.get(c.cnpj)
    g.contratos.push(c)
    if (c.situacao === 'ATIVO') g.ativos++
    g.placas_ativas += c.placas_ativas || 0
    g.placas_sem_valor += c.placas_sem_valor || 0
    g.valor += num(c.valor_mensal_total)
    if (c.divergencia) g.divergencias++
    if (c.empresa) g.empresas.add(c.empresa)
  }
  return [...m.values()]
}
const clientes = computed(() => agruparPorCliente(contratos.value))

const COLUNAS = [
  { rotulo: 'Cliente', largura: '34%', forte: true, valor: (g) => String(g.nome || '').trim() },
  { rotulo: 'CNPJ/CPF', largura: '18%', num: true, valor: (g) => g.cnpj },
  { rotulo: 'Contratos', largura: '10%', num: true, valor: (g) => g.contratos.length },
  { rotulo: 'Ativos', largura: '12%', num: true, valor: (g) => g.placas_ativas },
  { rotulo: 'Valor mensal', largura: '16%', num: true, valor: (g) => reais(g.valor) },
]
const FILTROS = [
  { chave: 'sem_valor', rotulo: 'Placa sem preço', tipo: 'select', opcoes: [['sim', 'Com placa sem preço']],
    testar: (g) => g.placas_sem_valor > 0 },
  { chave: 'divergencia', rotulo: 'Divergência', tipo: 'select', opcoes: [['sim', 'Com divergência']],
    testar: (g) => g.divergencias > 0 },
  { chave: 'empresa', rotulo: 'Empresa', tipo: 'select',
    opcoes: (ls) => [...new Set(ls.flatMap((g) => [...g.empresas]))].sort().map((e) => [e, e]),
    testar: (g, v) => g.empresas.has(v) },
]
const ORDENS = [
  { rotulo: 'Mais placas sem preço', comparar: (a, b) => (b.placas_sem_valor - a.placas_sem_valor) || (b.placas_ativas - a.placas_ativas) },
  { rotulo: 'Maior valor mensal', comparar: (a, b) => b.valor - a.valor },
  { rotulo: 'Cliente (A→Z)', comparar: (a, b) => porNome(a.nome, b.nome) },
]
/* 🔵 10/12: o nome FANTASIA entra na busca (o servidor manda `fantasia`). */
const textoDe = (g) => [g.nome, g.fantasia, g.cnpj, g.contratos.map((c) => c.numero).join(' ')].join(' ')

async function carregarGrid() {
  carregandoGrade.value = true
  try {
    const d = await fpsl.get('car/clientes?' + qs(ocultarInativos.value ? { situacao: 'ATIVO' } : {}))
    contratos.value = d.contratos || []
    erroGrade.value = ''
  } catch (e) {
    erroGrade.value = 'Não deu para carregar: ' + textoDoErro(e)
  } finally {
    carregandoGrade.value = false
  }
}

/* placa, série ou ID em uso: quem acha é a busca ampla do servidor */
let ultimaProcura = ''
async function procurarNoServidor(q) {
  if (q === ultimaProcura) return
  ultimaProcura = q
  try {
    const d = await fpsl.get('car/busca?q=' + encodeURIComponent(q))
    if (!grade.value || grade.value.busca() !== q) return
    const cnpjs = (d.cnpjs || []).slice(0, 10)
    const termos = (d.termos || []).slice(0, 10)
    achados.value = cnpjs.length || termos.length ? { por: d.achou_por, cnpjs, termos } : null
  } catch { /* a lista já disse "Nenhum resultado" */ }
}
function verCliente(cnpj) {
  const g = clientes.value.find((x) => x.cnpj === cnpj)
  if (g) abrirCliente(g)
}

async function carregarFila() {
  try {
    const d = await fpsl.get('car/fila-sem-valor?' + qs())
    fila.value = d.fila || []
  } catch { fila.value = [] }
}

/* ── a ficha financeira do cliente ── */
function mesesEntre(de, ate) {
  const r = []
  let [a, m] = de.split('-').map(Number)
  const [a2, m2] = ate.split('-').map(Number)
  while (a < a2 || (a === a2 && m <= m2)) { r.push(a + '-' + String(m).padStart(2, '0')); m++; if (m > 12) { m = 1; a++ } }
  return r
}
async function lerMeses(cnpj, meses) {
  return Promise.all(meses.map((mes) => fpsl.get(`car/cliente/${encodeURIComponent(cnpj)}?competencia=${mes}`)
    .then((d) => ({ mes, t: (d && d.totais) || null }), () => ({ mes, t: null }))))
}
/* 🔵 10/12 (C1, mockup 1 aprovado): a ficha abre na aba Competência. O Resumo
   por período continua, como a última aba, e só lê quando é aberto. */
function abrirCliente(g) {
  achados.value = null
  inventario.value = null
  resumo.value = null
  c1.value = null
  termosC1.value = null
  termoAberto.value = null
  gaveta.value = { tipo: 'cliente', g, titulo: String(g.nome || '').trim(), sub: g.cnpj }
  resDe.value = competencia.value
  resAte.value = competencia.value
  compCliente.value = competencia.value
  c1Pagina.value = 1
  trocarAbaCliente('competencia')
}
/* 🔵 "limite de 90 dias no filtro": três competências, no máximo, na tela */
async function verResumo() {
  const g = gaveta.value && gaveta.value.g
  if (!g) return
  msgResumo.value = ''
  if (!resDe.value || !resAte.value || resDe.value > resAte.value) { msgResumo.value = 'Período inválido.'; return }
  const meses = mesesEntre(resDe.value, resAte.value)
  if (meses.length > 3) { msgResumo.value = 'Na tela, até 3 competências (90 dias). Para o período inteiro, use Exportar período.'; return }
  resumo.value = null
  resumo.value = await lerMeses(g.cnpj, meses)
}
/* 🔵 "exportar permite periodo completo": sem o teto de 3 competências */
async function exportarCliente() {
  const g = gaveta.value && gaveta.value.g
  if (!g || !resDe.value || !resAte.value || resDe.value > resAte.value) return
  const linhas = await lerMeses(g.cnpj, mesesEntre(resDe.value, resAte.value))
  baixarCsv('contas_receber_' + g.cnpj + '_' + resDe.value + '_a_' + resAte.value,
    [['Cliente', 'CNPJ/CPF', 'Competência'].concat(COLUNAS_RESUMO.map(([, r]) => r))].concat(
      linhas.map(({ mes, t }) => [String(g.nome || '').trim(), g.cnpj, mes]
        .concat(COLUNAS_RESUMO.map(([k]) => (t ? (t[k] ?? '') : ''))))))
}
function celulaResumo(t, k) { return t ? (k === 'total' ? reais(t[k]) : (t[k] ?? '—')) : '—' }

/* ── a ficha do contrato: as linhas do mês E a linha do tempo do preço ── */
/* 🔵 10/12, dele: "ao clicar em abrir não dá pra voltar, só se fechar". O
   contrato aberto da ficha do cliente guarda de onde veio (`de`), e o "Voltar"
   da gaveta devolve a ficha na mesma aba. */
async function abrirContrato(termoId) {
  const g = gaveta.value
  const de = g && g.tipo === 'cliente' ? { ...g, aba: abaCliente.value } : (g && g.de) || null
  gaveta.value = { tipo: 'contrato', termoId, titulo: 'Contrato', sub: '', de }
  contrato.value = null
  erroContrato.value = ''
  msgAcao.value = ''
  acValor.value = ''; acMotivo.value = ''; acPlaca.value = ''
  await lerContrato(termoId)
}
async function lerContrato(termoId) {
  try {
    const d = await fpsl.get(`car/termo/${termoId}?` + qs())
    contrato.value = d
    const ct = d.contrato
    gaveta.value = { tipo: 'contrato', termoId, de: (gaveta.value && gaveta.value.de) || null,
      titulo: 'Termo ' + ((ct && ct.numero) || d.termo_id),
      sub: (ct && ct.cliente ? (ct.cliente.nome || ct.cliente.cnpj) : d.cnpj) + ' · competência ' + d.competencia }
  } catch (e) {
    erroContrato.value = 'Não deu para abrir: ' + textoDoErro(e)
  }
}
function voltarGaveta() {
  const de = gaveta.value && gaveta.value.de
  if (!de) return
  const { aba, ...ficha } = de
  gaveta.value = ficha
  trocarAbaCliente(aba || 'resumo')
}
function tagDaSituacao(s) { return SIT_TAG[s] || ['chip--acento', s] }
function tagDaPlaca(s) { return PLACA_TAG[s] || ['chip--acento', s || '—'] }

async function acao(qual) {
  const termoId = gaveta.value && gaveta.value.termoId
  if (!termoId) return
  const corpo = {
    competencia: competencia.value || undefined,
    valor: acValor.value.trim() || undefined,
    motivo: acMotivo.value.trim() || undefined,
    placa_chave: acPlaca.value.trim() || undefined,
  }
  if (qual === 'cancelar' && !window.confirm(
    'Cancelar a cobrança deste contrato a partir de ' + (competencia.value || 'agora') +
    '?\n\nAs placas NÃO são mexidas.')) return
  msgAcao.value = 'Gravando…'; msgAcaoErro.value = false
  try {
    const d = await fpsl.post(`car/termo/${termoId}/${qual}`, corpo)
    await lerContrato(termoId)
    msgAcao.value = 'Gravado como evento ' + d.evento_id + ' por ' + d.por + '.'
    msgAcaoErro.value = false
    carregarFila()
  } catch (e) { msgAcao.value = 'Erro: ' + textoDoErro(e); msgAcaoErro.value = true }
}
async function anular(eventoId) {
  const motivo = window.prompt('Por que este evento está sendo anulado?\n\n' +
    'O evento NÃO é apagado: fica marcado como anulado.')
  if (motivo === null) return
  const termoId = gaveta.value && gaveta.value.termoId
  try {
    const d = await fpsl.post(`car/evento/${eventoId}/anular`, { motivo })
    await lerContrato(termoId)
    msgAcao.value = 'Anulado pelo evento ' + d.evento_id + '.'
    msgAcaoErro.value = false
    carregarFila()
  } catch (e) { msgAcao.value = 'Erro: ' + textoDoErro(e); msgAcaoErro.value = true }
}

/* ── F1: o espelho do faturado — interruptor, botão e o que ele trouxe ── */
async function carregarEspelho() {
  try {
    espelho.value = await fpsl.get('car/faturado/interruptor')
    erroEspelho.value = ''
  } catch (e) {
    erroEspelho.value = 'Não deu para ler o espelho: ' + textoDoErro(e)
  }
}
function verEspelho() { maisAberto.value = false; espelhoAberto.value = true }
async function mudarEspelho(ativa) {
  try {
    const d = await fpsl.put('car/faturado/interruptor', { ativa })
    espelho.value = { ...d, espelho: (espelho.value && espelho.value.espelho) || d.espelho || {} }
    carregarEspelho()
  } catch (e) { msgEspelho.value = 'Não deu para mudar: ' + textoDoErro(e); msgEspelhoErro.value = true }
}
/* ⚠️ A leitura são 20 chamadas ao Harmonit (~1,5 min medido): o botão DIZ isso. */
async function atualizarEspelho() {
  atualizando.value = true
  msgEspelho.value = 'Lendo 10 meses de vencimento no Harmonit…'; msgEspelhoErro.value = false
  try {
    const d = await fpsl.post('car/faturado/atualizar', {})
    msgEspelho.value = `${d.lidos} lançamentos lidos, ${d.gravadas} gravados` +
      (d.falhas && d.falhas.length ? ` · ${d.falhas.length} falha(s) de leitura` : '')
    await carregarEspelho()
  } catch (e) {
    msgEspelho.value = 'Não deu para atualizar: ' + textoDoErro(e); msgEspelhoErro.value = true
    await carregarEspelho()
  } finally { atualizando.value = false }
}
const tiposDoEspelho = computed(() => {
  const e = (espelho.value && espelho.value.espelho) || {}
  return Object.entries(e.por_tipo || {}).map(([k, v]) => `${v} ${k}`).join(' · ')
})

/* ── o lote: é o que tira a carteira de zero ── */
function abrirLote() {
  maisAberto.value = false
  loteAberto.value = true
  loteValor.value = ''; loteMotivo.value = ''
  loteQuantos.value = String(Math.min(20, fila.value.length))
  msgLote.value = ''; resultadoLote.value = null
}
async function rodarLote() {
  const quantos = parseInt(loteQuantos.value, 10) || 0
  const termos = fila.value.slice(0, quantos).map((f) => f.termo_id)
  if (!termos.length) { msgLote.value = 'Nenhum contrato selecionado.'; msgLoteErro.value = true; return }
  if (!window.confirm(`Lançar R$ ${loteValor.value.trim()} em ${termos.length} contrato(s)?\n\n` +
    'Cada um recebe um preço que vale para todas as placas dele.')) return
  msgLote.value = 'Lançando…'; msgLoteErro.value = false; resultadoLote.value = null
  try {
    const d = await fpsl.post('car/lote/preco', { termos, valor: loteValor.value.trim(), motivo: loteMotivo.value.trim(),
      competencia: competencia.value || undefined })
    msgLote.value = ''
    resultadoLote.value = d
    recarregarTudo()
  } catch (e) { msgLote.value = 'Erro: ' + textoDoErro(e); msgLoteErro.value = true }
}

/* ── exportações (passam pela sessão, via ponte) ── */
async function exportarGrid() {
  const extra = {}
  if (grade.value && grade.value.busca()) extra.q = grade.value.busca()
  if (grade.value && grade.value.filtrosAplicados().divergencia) extra.divergencia = 'true'
  try { await fpsl.baixar('car/clientes.csv?' + qs(extra), 'car_contratos.csv') } catch (e) { aviso('Não deu para exportar: ' + textoDoErro(e), true) }
}
async function exportarPrefatura() {
  maisAberto.value = false
  try { await fpsl.baixar('car/prefatura.csv?' + qs(), 'prefatura.csv') } catch (e) { aviso('Não deu para exportar: ' + textoDoErro(e), true) }
}

function recarregarTudo() {
  carregarGrid(); carregarFila(); carregarEspelho()
}

/* ── 🆕 09/12: o INVENTÁRIO de cobrança do cliente (pend. 5) ──────────────────
   🔵 Dele: *"os valores que serão cobrados deverão estar gerados na ficha de
   cada cliente e daí disponíveis conforme a movimentação"*. A aba lê o que o
   FPSL guarda (`car/inventario/{cnpj}`): placa × item × valor × desde × fonte,
   e o histórico. Gravar termo na Movimentação escreve ali sozinho. */
const inventario = ref(null)
const erroInv = ref('')
const msgInv = ref('')
const SITUACAO_INV = { COBRAVEL: ['chip--ok', 'Cobrável'], ENCERRADA: ['chip--erro', 'Encerrada'] }
const ACAO_INV = { ENTRA: 'Entrou', SAI: 'Saiu', VALOR: 'Valor', RESERVA: 'Reserva', FIM_CARNE: 'Fim do carnê', ANULA: 'Desfeito' }
const mesBr = (c) => (c ? String(c).split('-').reverse().join('/') : '—')

async function lerInventario() {
  const g = gaveta.value && gaveta.value.g
  if (!g) return
  erroInv.value = ''
  try {
    inventario.value = await fpsl.get(`car/inventario/${encodeURIComponent(g.cnpj)}`)
  } catch (e) {
    erroInv.value = textoDoErro(e)
  }
}
function trocarAbaCliente(a) {
  abaCliente.value = a
  if (a === 'inventario') { inventario.value = null; lerInventario() }
  if (a === 'resumo' && !resumo.value) verResumo()
  if (a === 'competencia' && !c1.value) lerCompetencia()
  if (a === 'contratos' && !termosC1.value) lerTermos()
}

/* ── 🆕 10/12 (C1): o CLIENTE do Financeiro, mockups 1 e 2 aprovados ─────────
   🔵 Dele: *"mockups aprovados ... é para hoje"* (pontos 4 e 5 do texto do
   Financeiro). A regra mora no FPSL (`painel/c1_cliente_1012.py`): o valor é
   o da planilha, o "cobrar" padrão é o da pré-fatura e a marcação à mão vale da
   competência em diante, com quem e quando. A tela só mostra e marca. */
const c1 = ref(null)
const erroC1 = ref('')
const msgC1 = ref('')
const compCliente = ref('')
const c1Contrato = ref('')
const c1Placa = ref('')
const c1OcultarInativas = ref(true)
const c1PorPagina = ref(10)
const c1Pagina = ref(1)
const POR_PAGINA = [[10, '10'], [25, '25'], [50, '50'], [100, '100'], [0, 'Todos']]
const TOM = { ok: 'chip--ok', aviso: 'chip--aviso' }

function cnpjDaFicha() { return gaveta.value && gaveta.value.g ? gaveta.value.g.cnpj : '' }
async function lerCompetencia() {
  const cnpj = cnpjDaFicha()
  if (!cnpj) return
  erroC1.value = ''
  msgC1.value = ''
  try {
    c1.value = await fpsl.get(`car/cliente-1012/${encodeURIComponent(cnpj)}?competencia=${compCliente.value}`)
  } catch (e) {
    erroC1.value = 'Não deu para carregar: ' + textoDoErro(e)
  }
}
function mudarCompetenciaCliente() {
  c1Pagina.value = 1
  lerCompetencia()
  if (termoAberto.value) abrirTermo(termoAberto.value.linha, true)
}
const c1Filtradas = computed(() => {
  const ls = (c1.value && c1.value.placas) || []
  const q = c1Placa.value.trim().toLowerCase().replace(/[^a-z0-9]/g, '')
  return ls.filter((l) => (!c1OcultarInativas.value || l.dentro)
    && (!c1Contrato.value || String(l.termo || '') === c1Contrato.value)
    && (!q || String(l.placa || '').toLowerCase().replace(/[^a-z0-9]/g, '').includes(q)))
})
const c1DaPagina = computed(() => {
  const n = c1PorPagina.value
  if (!n) return c1Filtradas.value
  const i = (c1Pagina.value - 1) * n
  return c1Filtradas.value.slice(i, i + n)
})
const c1Faixa = computed(() => {
  const t = c1Filtradas.value.length
  if (!t) return '0 placas'
  const n = c1PorPagina.value || t
  const de = (c1Pagina.value - 1) * n + 1
  return `${de}–${Math.min(de + n - 1, t)} de ${t} placas`
})
const c1Paginas = computed(() => (c1PorPagina.value ? Math.max(1, Math.ceil(c1Filtradas.value.length / c1PorPagina.value)) : 1))
function filtrarC1() { c1Pagina.value = 1 }
function porPaginaC1(n) { c1PorPagina.value = n; c1Pagina.value = 1 }
function sinal(n, s) { return n ? s + n : '0' }
function textoMarcacao(l) {
  const estadoTxt = l.cobrar ? 'ligado' : 'desligado'
  const m = l.marcacao
  return m ? `${estadoTxt} · ${m.por} · ${quando(m.em)}` : `${estadoTxt} · ${l.fonte}`
}
const mesOuTraco = (c) => (c ? (String(c).startsWith('termo') ? c : mesBr(c)) : '—')

async function marcarCobrar(l, ligado, alvo) {
  const cnpj = cnpjDaFicha()
  msgC1.value = ''
  try {
    const d = await fpsl.post(`car/cliente-1012/${encodeURIComponent(cnpj)}/cobrar`, {
      numero: l.numero, placa_chave: l.placa_chave, item: l.item, cobrar: ligado,
      competencia: compCliente.value })
    const novo = d.linha || {}
    for (const lista of [c1.value && c1.value.placas, termoAberto.value && termoAberto.value.dados && termoAberto.value.dados.placas]) {
      for (const x of lista || []) {
        if (x.numero === l.numero && x.placa_chave === l.placa_chave && x.item === l.item) {
          Object.assign(x, { cobrar: novo.cobrar, marcacao: novo.marcacao, dentro: novo.dentro ?? x.dentro })
        }
      }
    }
    if (c1.value && d.resumo) c1.value.resumo = d.resumo
  } catch (e) {
    if (alvo) alvo.checked = !ligado
    msgC1.value = 'Não deu para marcar ' + l.placa + ': ' + textoDoErro(e)
  }
}

/* a aba Termos (mockup 2): a lista do FPSL (tipo, par MOVISAT/INSTITUTO,
   placas contadas uma vez); sem ela, os contratos que a grade já trouxe. */
const termosC1 = ref(null)
const termoAberto = ref(null)        // { linha, dados, erro }
async function lerTermos() {
  const cnpj = cnpjDaFicha()
  if (!cnpj) return
  try {
    termosC1.value = await fpsl.get(`car/cliente-1012/${encodeURIComponent(cnpj)}/termos`)
  } catch { termosC1.value = { termos: null } }
}
const linhasTermos = computed(() => {
  const doFpsl = termosC1.value && termosC1.value.termos
  if (doFpsl) return doFpsl
  const g = gaveta.value && gaveta.value.g
  return ((g && g.contratos) || []).map((c) => ({ termo_id: c.termo_id, numero: c.numero, empresa: c.empresa,
    tipo: null, situacao: c.situacao, divergencia: c.divergencia, placas: c.placas_ativas || 0,
    par_de: null, par_numero: null }))
})
const SIT_TERMO = { ATIVO: 'Ativo', INATIVO: 'Inativo' }
async function abrirTermo(t, reler = false) {
  if (!reler && termoAberto.value && termoAberto.value.linha.termo_id === t.termo_id && termoAberto.value.dados) {
    termoAberto.value = null
    return
  }
  termoAberto.value = { linha: t, dados: null, erro: '' }
  try {
    const d = await fpsl.get(`car/cliente-1012/${encodeURIComponent(cnpjDaFicha())}/termos/${t.termo_id}?competencia=${compCliente.value}`)
    termoAberto.value = { linha: t, dados: d, erro: '' }
  } catch (e) {
    termoAberto.value = { linha: t, dados: null, erro: 'Não deu para abrir: ' + textoDoErro(e) }
  }
}
function juntar(ls) {
  const a = (ls || []).map(String)
  return a.length > 1 ? a.slice(0, -1).join(', ') + ' e ' + a[a.length - 1] : (a[0] || '')
}
function tituloDoTermo(ta) {
  const d = ta.dados || ta.linha
  return ['Termo ' + d.numero, d.empresa, d.tipo].filter(Boolean).join(' · ')
}
async function desfazerPareamento(cnpj, placa) {
  msgInv.value = ''
  msgPar.value = ''
  try {
    await fpsl.post('car/pareamento/desfazer', { cnpj, placa_contrato: placa })
  } catch (e) {
    msgInv.value = textoDoErro(e)
    msgPar.value = textoDoErro(e)
    return
  }
  // redesenha do que o servidor devolveu
  if (gaveta.value && gaveta.value.tipo === 'cliente' && abaCliente.value === 'inventario') await lerInventario()
  if (pareamentoAberto.value) await lerPareamento()
}

/* ── 🆕 09/12: PAREAMENTO com a planilha (pend. 14) ──────────────────────────
   🔵 Ele aprovou a tela: placa ATIVA do contrato sem valor × linha da planilha
   sem placa ativa, por cliente. A sugestão (substituição registrada, placa ou
   chassi igual) vem MARCADA; quem casa é a pessoa. */
const pareamentoAberto = ref(false)
const pareamento = ref(null)
const erroPar = ref('')
const msgPar = ref('')
const escolha = ref({})
const REGRA = { substituicao: 'substituição registrada', placa_igual: 'mesma placa', chassi: 'mesmo chassi' }

async function lerPareamento() {
  erroPar.value = ''
  try {
    const d = await fpsl.get('car/pareamento')
    const e = {}
    for (const c of d.clientes || []) {
      for (const p of c.contrato_sem_par || []) {
        e[c.cnpj + '|' + p.placa_chave] = p.sugestao ? String(p.sugestao.carteira_placa_id) : ''
      }
    }
    escolha.value = e
    pareamento.value = d
  } catch (err) {
    erroPar.value = textoDoErro(err)
  }
}
function abrirPareamento() {
  maisAberto.value = false
  pareamentoAberto.value = true
  pareamento.value = null
  msgPar.value = ''
  lerPareamento()
}
async function casarPlaca(c, p) {
  const id = escolha.value[c.cnpj + '|' + p.placa_chave]
  if (!id) { msgPar.value = 'Escolha a linha da planilha para ' + p.placa_texto + '.'; return }
  msgPar.value = ''
  try {
    await fpsl.post('car/pareamento', { cnpj: c.cnpj, placa_contrato: p.placa_chave, carteira_placa_id: Number(id) })
  } catch (err) {
    msgPar.value = textoDoErro(err)
    return
  }
  await lerPareamento()
}

onMounted(recarregarTudo)
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Contas a Receber</h1>
      <AjudaDaTela>
        Consultar e levantar as contas a receber por cliente na competência.
        Os contratos, as ações de preço e o inventário ficam na ficha do cliente.
      </AjudaDaTela>
      <span class="car__espaco"></span>
      <label class="car__campo car__campo--linha">
        Competência
        <input v-model="competencia" type="month" name="competencia" @change="recarregarTudo" />
      </label>
      <button type="button" class="botao botao--contorno botao--pequeno" @click="exportarGrid">
        <i class="bi bi-download" aria-hidden="true"></i> Exportar
      </button>
      <div class="car__mais">
        <button type="button" class="botao botao--contorno botao--pequeno" :aria-expanded="maisAberto" @click="maisAberto = !maisAberto">
          Mais ações <i class="bi bi-chevron-down" aria-hidden="true"></i>
        </button>
        <div v-show="maisAberto" class="car__menu" role="menu">
          <button type="button" role="menuitem" @click="exportarPrefatura">Exportar pré-fatura</button>
          <button type="button" role="menuitem" @click="abrirLote">Lançar preço em lote</button>
          <button type="button" role="menuitem" @click="verEspelho">Espelho do faturado no Harmonit</button>
          <button type="button" role="menuitem" @click="abrirPareamento">Pareamento com a planilha</button>
        </div>
      </div>
      <RouterLink class="botao botao--primario botao--pequeno" to="/financeiro/contas-a-receber/gerar">Gerar contas a receber</RouterLink>
    </header>

    <p v-if="msg" class="aviso" :class="msgErro ? 'aviso--erro' : 'aviso--ok'">{{ msg }}</p>
    <p v-if="achados" class="aviso aviso--info car__achados">
      <span v-if="achados.por">{{ achados.por }}:</span>
      <button v-for="c in achados.cnpjs" :key="c" type="button" class="botao botao--contorno botao--pequeno" @click="verCliente(c)">{{ c }}</button>
      <button v-for="t in achados.termos" :key="t.id || t.termo_id" type="button" class="botao botao--contorno botao--pequeno"
              @click="abrirContrato(t.id || t.termo_id)">Termo {{ t.numero || t.id }}</button>
    </p>

    <GradeFin
      ref="grade"
      :colunas="COLUNAS"
      :linhas="clientes"
      :filtros="FILTROS"
      :ordens="ORDENS"
      :texto="textoDe"
      placeholder="Cliente, nome fantasia, CNPJ, placa, número do termo ou ID em uso"
      rotulo-total="clientes"
      :carregando="carregandoGrade"
      :erro="erroGrade"
      @abrir="abrirCliente"
      @sem-resultado="procurarNoServidor"
    >
      <template #cabecalho-acao>
        <label class="car__ocultar">
          <input v-model="ocultarInativos" type="checkbox" name="ocultarInativos" @change="carregarGrid" />
          Ocultar inativos
        </label>
      </template>
    </GradeFin>

    <!-- a ficha: cliente (Resumo | Contratos) ou contrato -->
    <GavetaFin
      :aberta="!!gaveta"
      :titulo="gaveta ? gaveta.titulo : ''"
      :sub="gaveta ? gaveta.sub : ''"
      :voltar="gaveta && gaveta.de ? gaveta.de.titulo : ''"
      @voltar="voltarGaveta"
      :abas="gaveta && gaveta.tipo === 'cliente' ? [{ id: 'competencia', rotulo: 'Competência' }, { id: 'contratos', rotulo: 'Termos' }, { id: 'inventario', rotulo: 'Inventário' }, { id: 'resumo', rotulo: 'Resumo' }] : []"
      :aba="abaCliente"
      @update:aba="trocarAbaCliente"
      @fechar="gaveta = null"
    >
      <template v-if="gaveta && gaveta.tipo === 'cliente'">
        <section v-if="abaCliente === 'resumo'" class="cartao">
          <div class="cartao__corpo">
            <div class="car__form">
              <label class="car__campo">De<input v-model="resDe" type="month" name="resDe" /></label>
              <label class="car__campo">Até<input v-model="resAte" type="month" name="resAte" /></label>
              <button type="button" class="botao botao--primario botao--pequeno" @click="verResumo">Ver</button>
              <button type="button" class="botao botao--contorno botao--pequeno" @click="exportarCliente">
                <i class="bi bi-download" aria-hidden="true"></i> Exportar período
              </button>
            </div>
            <p v-if="msgResumo" class="aviso aviso--erro">{{ msgResumo }}</p>
            <p v-else-if="!resumo" class="apagado">Carregando…</p>
            <div v-else class="car__rolo">
              <table class="tabela">
                <thead>
                  <tr><th>Competência</th><th v-for="[k, r] in COLUNAS_RESUMO" :key="k" class="car__num">{{ r }}</th></tr>
                </thead>
                <tbody>
                  <tr v-for="l in resumo" :key="l.mes">
                    <td class="car__forte">{{ l.mes.split('-').reverse().join('/') }}</td>
                    <td v-for="[k] in COLUNAS_RESUMO" :key="k" class="car__num">{{ celulaResumo(l.t, k) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </section>
        <!-- 🆕 10/12 (C1, mockup 1): a competência do cliente -->
        <section v-else-if="abaCliente === 'competencia'" class="cartao">
          <div class="cartao__corpo">
            <div class="car__c1-controles">
              <label class="car__campo">Competência
                <input v-model="compCliente" type="month" name="c1Competencia" @change="mudarCompetenciaCliente" /></label>
              <label class="car__campo">Contrato
                <select v-model="c1Contrato" class="car__select" name="c1Contrato" @change="filtrarC1">
                  <option value="">Todos</option>
                  <option v-for="n in (c1 && c1.contratos) || []" :key="n" :value="n">{{ n }}</option>
                </select></label>
              <label class="car__campo">Placa
                <input v-model="c1Placa" type="search" name="c1Placa" placeholder="Buscar placa" @input="filtrarC1" /></label>
              <label class="car__ocultar">
                <input v-model="c1OcultarInativas" type="checkbox" name="c1OcultarInativas" @change="filtrarC1" />
                Ocultar inativos
              </label>
            </div>
            <p v-if="erroC1" class="aviso aviso--erro">{{ erroC1 }}</p>
            <p v-else-if="!c1" class="apagado">Carregando…</p>
            <template v-else>
              <p v-if="msgC1" class="aviso aviso--erro">{{ msgC1 }}</p>
              <div class="car__rolo">
                <table class="tabela car__c1-resumo">
                  <thead>
                    <tr>
                      <th>Saldo líquido de placas (termos)</th>
                      <th>Entraram em {{ mesBr(c1.competencia) }}</th>
                      <th>Saíram em {{ mesBr(c1.competencia) }}</th>
                      <th>Com "cobrar" ligado</th>
                      <th>Valor mensal</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td class="car__c1-num">{{ c1.resumo.saldo_liquido }}</td>
                      <td class="car__c1-num car__c1-mais">{{ sinal(c1.resumo.entraram, '+') }}</td>
                      <td class="car__c1-num car__c1-menos">{{ sinal(c1.resumo.sairam, '−') }}</td>
                      <td class="car__c1-num">{{ c1.resumo.com_cobrar }}</td>
                      <td class="car__c1-num">{{ din(c1.resumo.valor) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <h3 class="car__titulo">Placas da competência</h3>
              <div class="car__rolo">
                <table class="tabela" data-grade="placas-c1">
                  <thead>
                    <tr>
                      <th>Placa</th><th>Termo</th><th>Situação</th><th>Entrou</th><th>Saiu</th>
                      <th>Cobrar</th><th>Flag</th><th class="car__num">Valor mensal</th><th></th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="l in c1DaPagina" :key="l.origem + '|' + l.numero + '|' + l.placa_chave + '|' + l.item + '|' + l.id">
                      <td class="mono"><strong>{{ l.placa }}</strong></td>
                      <td>{{ l.termo || '—' }}</td>
                      <td><span class="chip" :class="TOM[l.tom]">{{ l.situacao }}</span></td>
                      <td>{{ mesOuTraco(l.entrou) }}</td>
                      <td>{{ mesOuTraco(l.saiu) }}</td>
                      <td>
                        <input type="checkbox" class="car__c1-cobrar" :checked="l.cobrar" :disabled="!c1.marcacao_disponivel"
                               :aria-label="'Cobrar ' + l.placa" @change="marcarCobrar(l, $event.target.checked, $event.target)" />
                      </td>
                      <td class="car__c1-flag">{{ textoMarcacao(l) }}</td>
                      <td class="car__num">{{ din(l.valor) }}</td>
                      <td>
                        <button v-if="l.termo_id" type="button" class="botao botao--contorno botao--pequeno"
                                @click="abrirContrato(l.termo_id)">Abrir</button>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div class="car__c1-paginas">
                <span>{{ c1Faixa }}</span>
                <span v-if="c1Paginas > 1" class="car__c1-nav">
                  <button type="button" class="botao botao--contorno botao--pequeno" aria-label="Página anterior"
                          :disabled="c1Pagina <= 1" @click="c1Pagina--">‹</button>
                  {{ c1Pagina }} / {{ c1Paginas }}
                  <button type="button" class="botao botao--contorno botao--pequeno" aria-label="Próxima página"
                          :disabled="c1Pagina >= c1Paginas" @click="c1Pagina++">›</button>
                </span>
                <span class="car__c1-por">
                  Por página
                  <button v-for="[n, r] in POR_PAGINA" :key="n" type="button" class="car__c1-pagina"
                          :class="{ 'car__c1-pagina--ativa': c1PorPagina === n }" @click="porPaginaC1(n)">{{ r }}</button>
                </span>
              </div>
            </template>
          </div>
        </section>
        <section v-else-if="abaCliente === 'inventario'" class="cartao">
          <div class="cartao__corpo">
            <p v-if="erroInv" class="aviso aviso--erro">{{ erroInv }}</p>
            <p v-else-if="!inventario" class="apagado">Carregando…</p>
            <template v-else>
              <p v-if="msgInv" class="aviso aviso--erro">{{ msgInv }}</p>
              <p v-for="f in inventario.falhas" :key="f.termo_id + '-' + f.criado_em" class="aviso aviso--erro">
                Termo {{ f.termo_id }}: o inventário não foi atualizado ({{ f.erro }}).
              </p>
              <!-- 09/12, dele: "cards no topo com resumo não devem permanecer em
                   nenhuma aba". Os três números foram para uma linha abaixo da tabela. -->
              <div class="car__rolo">
                <table class="tabela">
                  <thead>
                    <tr>
                      <th>Placa</th><th>Contrato</th><th>Item</th><th class="car__num">Valor</th>
                      <th>Desde</th><th>Situação</th><th>Fonte</th><th></th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="p in inventario.placas" :key="p.id" :class="{ car__anulado: p.situacao !== 'COBRAVEL' }">
                      <td class="mono"><strong>{{ p.placa_texto }}</strong></td>
                      <td>{{ p.numero }}</td>
                      <td>{{ p.item || '—' }}</td>
                      <td class="car__num">
                        <template v-if="p.valor_vigente">R$ {{ p.valor_vigente }}</template>
                        <span v-else class="apagado">sem valor</span>
                      </td>
                      <td>{{ mesBr(p.vigente_desde) }}</td>
                      <td>
                        <span class="chip" :class="(SITUACAO_INV[p.situacao] || ['chip--acento'])[0]">{{ (SITUACAO_INV[p.situacao] || [null, p.situacao])[1] }}</span>
                        <div v-if="p.encerra_em" class="apagado pequeno">até {{ dataBr(p.encerra_em) }}</div>
                      </td>
                      <td class="apagado pequeno">{{ p.fonte }}<template v-if="p.valor_motivo"><br />{{ p.valor_motivo }}</template></td>
                      <td>
                        <button v-if="p.fonte === 'pareamento' && p.situacao === 'COBRAVEL'" type="button"
                                class="botao botao--contorno botao--pequeno"
                                @click="desfazerPareamento(inventario.cnpj, p.placa_chave)">Desfazer</button>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <p class="car__inv-conta">
                {{ inventario.contrato_ativas }} placas ativas no contrato
                · {{ inventario.placas.filter((p) => p.situacao === 'COBRAVEL').length }} cobráveis no inventário
                · {{ inventario.ativas_sem_valor.length }} ativas sem valor
              </p>
              <h3 class="car__titulo car__inv-historico">Histórico</h3>
              <div v-if="inventario.ficha.length" class="car__rolo">
                <table class="tabela">
                  <thead><tr><th>Competência</th><th>Ação</th><th>Placa</th><th class="car__num">De</th><th class="car__num">Para</th><th>Motivo</th><th>Por</th></tr></thead>
                  <tbody>
                    <tr v-for="f in inventario.ficha" :key="f.id">
                      <td>{{ mesBr(f.competencia) }}</td>
                      <td>{{ ACAO_INV[f.acao] || f.acao }}</td>
                      <td class="mono">{{ f.placa_chave || '—' }}</td>
                      <td class="car__num">{{ f.valor_de ? 'R$ ' + f.valor_de : '—' }}</td>
                      <td class="car__num">{{ f.valor_para ? 'R$ ' + f.valor_para : '—' }}</td>
                      <td class="apagado pequeno">{{ f.motivo || '' }}<div>fonte: {{ f.fonte }}</div></td>
                      <td>{{ f.por }}<div class="apagado pequeno">{{ isoCurto(f.criado_em) }}</div></td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <p v-else class="apagado">Nenhuma movimentação no inventário deste cliente.</p>
            </template>
          </div>
        </section>
        <!-- 🆕 10/12 (C1, mockup 2): os termos do cliente; o termo abre AQUI,
             com "Voltar aos termos", e "Preço e ações" leva às ações de preço -->
        <section v-else class="cartao">
          <div class="car__rolo">
            <table class="tabela" data-grade="termos-c1">
              <thead>
                <tr>
                  <th>Termo</th><th>Empresa</th><th>Tipo</th><th>Situação</th><th class="car__num">Placas</th>
                  <th>Divergência</th><th></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="c in linhasTermos" :key="c.termo_id"
                    :class="{ 'car__termo-aberto': termoAberto && termoAberto.linha.termo_id === c.termo_id }">
                  <td class="car__forte">{{ c.numero || '—' }}</td>
                  <td>{{ c.empresa || '' }}</td>
                  <td>{{ c.tipo || '—' }}</td>
                  <td>{{ SIT_TERMO[c.situacao] || c.situacao || '—' }}</td>
                  <td class="car__num">{{ c.placas }}</td>
                  <!-- 🔵 10/12, dele: dizer QUAIS divergências na própria linha -->
                  <td>
                    <span v-if="c.par_de" class="apagado">Par do {{ c.par_numero }} MOVISAT: as mesmas placas, contadas uma vez</span>
                    <span v-else-if="c.divergencia" class="car__termo-div">{{ c.divergencia }}</span>
                    <span v-else class="apagado">—</span>
                  </td>
                  <td>
                    <button type="button" class="botao botao--contorno botao--pequeno" @click="abrirTermo(c)">
                      {{ termoAberto && termoAberto.linha.termo_id === c.termo_id && termoAberto.dados ? 'Fechar' : 'Abrir' }}
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <section v-if="termoAberto" class="car__termo-detalhe" aria-label="Termo aberto">
            <div class="car__termo-topo">
              <h3 class="car__titulo">{{ tituloDoTermo(termoAberto) }}</h3>
              <div class="car__acoes">
                <button type="button" class="botao botao--contorno botao--pequeno"
                        @click="abrirContrato(termoAberto.linha.termo_id)">Preço e ações</button>
                <button type="button" class="botao botao--contorno botao--pequeno" @click="termoAberto = null">
                  <i class="bi bi-arrow-left" aria-hidden="true"></i> Voltar aos termos
                </button>
              </div>
            </div>
            <p v-if="termoAberto.erro" class="aviso aviso--erro">{{ termoAberto.erro }}</p>
            <p v-else-if="!termoAberto.dados" class="apagado">Carregando…</p>
            <template v-else>
              <p v-if="termoAberto.dados.par_de" class="apagado pequeno">
                Par do {{ termoAberto.dados.par_numero }} MOVISAT: as mesmas placas, contadas uma vez
              </p>
              <div class="car__rolo">
                <table class="tabela car__c1-resumo">
                  <thead>
                    <tr>
                      <th>Entraram por este termo</th><th>Saíram por termos seguintes</th>
                      <th>Saldo líquido</th><th>Valor mensal</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td class="car__c1-num">{{ termoAberto.dados.entraram }}</td>
                      <td class="car__c1-num">
                        {{ termoAberto.dados.sairam }}<span v-if="termoAberto.dados.sairam_por.length" class="car__c1-por-termo">
                          ({{ juntar(termoAberto.dados.sairam_por) }})</span>
                      </td>
                      <td class="car__c1-num">{{ termoAberto.dados.saldo }}</td>
                      <td class="car__c1-num">{{ din(termoAberto.dados.valor) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div class="car__rolo">
                <table class="tabela" data-grade="placas-termo">
                  <thead>
                    <tr>
                      <th>Placa</th><th>Situação</th><th>Entrou</th><th>Saiu (termo)</th>
                      <th>Cobrar</th><th>Flag</th><th class="car__num">Valor mensal</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(l, i) in termoAberto.dados.placas" :key="i">
                      <td class="mono"><strong>{{ l.placa }}</strong></td>
                      <td><span class="chip" :class="TOM[l.tom]">{{ l.situacao }}</span></td>
                      <td>{{ mesOuTraco(l.entrou) }}</td>
                      <td>{{ l.saiu_termo || '—' }}</td>
                      <td>
                        <input type="checkbox" class="car__c1-cobrar" :checked="l.cobrar"
                               :disabled="!(c1 && c1.marcacao_disponivel)" :aria-label="'Cobrar ' + l.placa"
                               @change="marcarCobrar(l, $event.target.checked, $event.target)" />
                      </td>
                      <td class="car__c1-flag">{{ textoMarcacao(l) }}</td>
                      <td class="car__num">{{ din(l.valor) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </template>
          </section>
        </section>
      </template>

      <template v-else-if="gaveta && gaveta.tipo === 'contrato'">
        <p v-if="erroContrato" class="aviso aviso--erro">{{ erroContrato }}</p>
        <p v-else-if="!contrato" class="apagado">Carregando…</p>
        <template v-else>
          <!-- 🚨 `M12`: contrato que não entra na pré-fatura do mês DIZ por quê -->
          <p v-if="!contrato.contrato" class="aviso aviso--atencao">{{ contrato.porque_sem_linhas }}</p>
          <template v-else>
            <section class="cartao">
              <div class="cartao__corpo car__linha">
                <div>
                  <div class="car__rotulo">Situação na competência</div>
                  <span class="chip" :class="tagDaSituacao(contrato.contrato.situacao)[0]">{{ tagDaSituacao(contrato.contrato.situacao)[1] }}</span>
                  <div class="apagado pequeno">{{ contrato.contrato.motivo || '' }}</div>
                </div>
                <div>
                  <div class="car__rotulo">Documento</div>
                  <span v-if="contrato.contrato.assinado" class="chip chip--ok">assinado</span>
                  <span v-else class="chip chip--erro">sem assinatura</span>
                </div>
                <div>
                  <div class="car__rotulo">Placas cobráveis</div>
                  <strong>{{ contrato.contrato.placas }}</strong>
                  <div class="apagado pequeno">{{ contrato.contrato.com_valor }} com preço · {{ contrato.contrato.sem_valor }} sem</div>
                </div>
              </div>
              <p v-if="contrato.contrato.divergencia" class="aviso aviso--atencao car__divergencia">
                <strong>Divergência:</strong> {{ contrato.contrato.divergencia }}
              </p>
            </section>
            <section class="cartao car__rolo">
              <table class="tabela">
                <thead><tr><th>Placa</th><th>Situação</th><th class="car__num">Valor no mês</th><th>De onde vem</th></tr></thead>
                <tbody>
                  <tr v-for="(l, i) in contrato.contrato.linhas" :key="i">
                    <td class="mono"><strong>{{ l.placa }}</strong></td>
                    <td>
                      <span class="chip" :class="tagDaPlaca(l.situacao)[0]">{{ tagDaPlaca(l.situacao)[1] }}</span>
                      <div v-if="l.entrou_no_mes" class="apagado pequeno">entrou no meio do mês</div>
                      <div v-if="l.saiu_no_mes" class="apagado pequeno">saiu no meio do mês</div>
                    </td>
                    <td class="car__num">
                      <template v-if="l.valor">R$ {{ l.valor }}</template>
                      <span v-else class="apagado">sem preço</span>
                    </td>
                    <td class="apagado pequeno">{{ l.fonte_do_valor || '' }}<template v-if="l.motivo"><br />{{ l.motivo }}</template></td>
                  </tr>
                </tbody>
              </table>
            </section>
          </template>

          <!-- as ações: cada uma exige motivo, e o motivo vai para o evento -->
          <section class="cartao">
            <div class="cartao__corpo">
              <h3 class="car__titulo">Mudar o que este contrato cobra</h3>
              <div class="car__form">
                <label class="car__campo car__campo--curto">Valor mensal
                  <input v-model="acValor" type="text" name="acValor" placeholder="199,90" /></label>
                <label class="car__campo car__campo--largo">Motivo (obrigatório)
                  <input v-model="acMotivo" type="text" name="acMotivo" placeholder="por que este valor muda" /></label>
                <label class="car__campo car__campo--curto">Só uma placa (opcional)
                  <input v-model="acPlaca" type="text" name="acPlaca" placeholder="em branco = todas" /></label>
              </div>
              <div class="car__acoes">
                <button type="button" class="botao botao--primario" @click="acao('preco')"><i class="bi bi-tag" aria-hidden="true"></i> Lançar preço</button>
                <button type="button" class="botao botao--contorno" @click="acao('excecao')"><i class="bi bi-percent" aria-hidden="true"></i> Exceção só deste mês</button>
                <button type="button" class="botao botao--contorno" @click="acao('renovar')"><i class="bi bi-arrow-repeat" aria-hidden="true"></i> Renovar vigência</button>
                <button type="button" class="botao botao--perigo" @click="acao('cancelar')"><i class="bi bi-x-octagon" aria-hidden="true"></i> Cancelar cobrança</button>
              </div>
              <p class="apagado pequeno"><strong>Cancelar não mexe em placa</strong> — interrompe o faturamento.</p>
              <p v-if="msgAcao" class="aviso" :class="msgAcaoErro ? 'aviso--erro' : 'aviso--ok'">{{ msgAcao }}</p>
            </div>
          </section>

          <section class="cartao">
            <div class="cartao__corpo">
              <h3 class="car__titulo">Linha do tempo do preço</h3>
              <div v-if="(contrato.historico_preco || []).length" class="car__rolo">
                <table class="tabela">
                  <thead>
                    <tr><th>Competência</th><th>Ação</th><th class="car__num">Valor</th><th>Placa</th><th>Quem / quando</th><th>Motivo</th><th></th></tr>
                  </thead>
                  <tbody>
                    <tr v-for="e in contrato.historico_preco" :key="e.id" :class="{ 'car__anulado': e.anulado }">
                      <td class="mono">{{ e.competencia }}</td>
                      <td>{{ e.acao }} <span v-if="e.anulado" class="chip chip--erro">anulado</span></td>
                      <td class="car__num">
                        <template v-if="e.valor_mensal">R$ {{ e.valor_mensal }}</template>
                        <span v-else class="apagado">—</span>
                      </td>
                      <td class="mono">
                        <template v-if="e.placa_chave">{{ e.placa_chave }}</template>
                        <span v-else class="apagado">todas</span>
                      </td>
                      <td>{{ e.por || '' }}<div class="apagado pequeno">{{ isoCurto(e.criado_em) }}</div></td>
                      <td class="apagado pequeno">{{ e.motivo || '' }}<div v-if="e.fonte">fonte: {{ e.fonte }}</div></td>
                      <td>
                        <button v-if="!e.anulado" type="button" class="botao botao--contorno botao--pequeno" @click="anular(e.id)">Anular</button>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <p v-else class="apagado">Nenhum preço lançado neste contrato ainda.</p>
            </div>
          </section>
        </template>
      </template>
    </GavetaFin>

    <!-- 🆕 09/12: o pareamento com a planilha (pend. 14) -->
    <div v-if="pareamentoAberto" class="car__fundo" @click.self="pareamentoAberto = false">
      <section class="car__dialogo car__dialogo--largo" role="dialog" aria-label="Pareamento com a planilha">
        <header class="car__dialogo-topo">
          <h2 class="car__titulo">Pareamento com a planilha</h2>
          <button type="button" class="botao botao--icone botao--pequeno" aria-label="Fechar" @click="pareamentoAberto = false">×</button>
        </header>
        <div class="car__dialogo-corpo">
          <p v-if="erroPar" class="aviso aviso--erro">{{ erroPar }}</p>
          <p v-else-if="!pareamento" class="apagado">Carregando…</p>
          <template v-else>
            <p v-if="msgPar" class="aviso aviso--erro">{{ msgPar }}</p>
            <p class="apagado pequeno">{{ pareamento.placas }} placa(s) do contrato sem valor em {{ pareamento.clientes.length }} cliente(s)</p>
            <section v-for="c in pareamento.clientes" :key="c.cnpj" class="car__par">
              <h3 class="car__titulo">{{ c.nome || c.cnpj }} <span class="apagado pequeno mono">{{ c.cnpj }}</span></h3>
              <div class="car__rolo">
                <table class="tabela">
                  <thead><tr><th>Placa do contrato</th><th>Linha da planilha</th><th></th></tr></thead>
                  <tbody>
                    <tr v-for="p in c.contrato_sem_par" :key="p.placa_chave">
                      <td class="mono">
                        <strong>{{ p.placa_texto }}</strong>
                        <div v-if="p.sugestao" class="apagado pequeno">sugestão: {{ REGRA[p.sugestao.regra] || p.sugestao.regra }}</div>
                      </td>
                      <td>
                        <select v-model="escolha[c.cnpj + '|' + p.placa_chave]" class="car__select"
                                :name="'par-' + c.cnpj + '-' + p.placa_chave" :aria-label="'Linha da planilha para ' + p.placa_texto">
                          <option value="">—</option>
                          <option v-for="l in c.carteira_sem_contrato" :key="l.id" :value="String(l.id)">
                            {{ l.placa_texto || '(em branco)' }} · contrato {{ l.numero }} · R$ {{ l.valor }}
                          </option>
                        </select>
                      </td>
                      <td><button type="button" class="botao botao--primario botao--pequeno" @click="casarPlaca(c, p)">Casar</button></td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </section>
            <template v-if="pareamento.casadas && pareamento.casadas.length">
              <h3 class="car__titulo">Casadas</h3>
              <div class="car__rolo">
                <table class="tabela">
                  <thead><tr><th>Cliente</th><th>Placa</th><th class="car__num">Valor</th><th>Por</th><th></th></tr></thead>
                  <tbody>
                    <tr v-for="x in pareamento.casadas" :key="x.id">
                      <td class="mono">{{ x.cnpj }}</td>
                      <td class="mono"><strong>{{ x.placa_texto }}</strong></td>
                      <td class="car__num">R$ {{ x.valor }}</td>
                      <td>{{ x.por }}<div class="apagado pequeno">{{ isoCurto(x.criado_em) }}</div></td>
                      <td>
                        <button type="button" class="botao botao--contorno botao--pequeno"
                                @click="desfazerPareamento(x.cnpj, x.placa_chave)">Desfazer</button>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </template>
          </template>
        </div>
      </section>
    </div>

    <!-- o espelho do faturado no Harmonit -->
    <div v-if="espelhoAberto" class="car__fundo" @click.self="espelhoAberto = false">
      <section class="car__dialogo" role="dialog" aria-label="Espelho do faturado no Harmonit">
        <header class="car__dialogo-topo">
          <h2 class="car__titulo">Espelho do faturado no Harmonit</h2>
          <button type="button" class="botao botao--icone botao--pequeno" aria-label="Fechar" @click="espelhoAberto = false">×</button>
        </header>
        <div class="car__dialogo-corpo">
          <p v-if="erroEspelho" class="apagado">{{ erroEspelho }}</p>
          <p v-else-if="!espelho" class="apagado">Carregando…</p>
          <template v-else>
            <div class="car__linha">
              <div>
                <div class="car__rotulo">Rotina diária</div>
                <span class="chip" :class="espelho.ativa ? 'chip--ok' : 'chip--erro'">{{ espelho.ativa ? 'ligada' : 'desligada' }}</span>
                <span class="apagado pequeno">
                  {{ espelho.sem_registro ? 'nunca passou'
                     : 'última passada: ' + isoCurto(espelho.ultima_em) + ' UTC — ' + (espelho.ultimo_resultado || '') }}
                  <strong v-if="espelho.atrasada"> · atrasada</strong>
                </span>
              </div>
              <button type="button" class="botao botao--contorno" @click="mudarEspelho(!espelho.ativa)">
                <i class="bi" :class="espelho.ativa ? 'bi-toggle-on' : 'bi-toggle-off'" aria-hidden="true"></i>
                {{ espelho.ativa ? 'Desligar' : 'Ligar' }} a rotina
              </button>
              <div>
                <!-- 🚨 botão esmaecido DIZ por quê (lição do `M12`) -->
                <button v-if="espelho.botao && espelho.botao.pode" type="button" class="botao botao--primario"
                        :disabled="atualizando" @click="atualizarEspelho">
                  <i class="bi bi-arrow-repeat" aria-hidden="true"></i>
                  {{ atualizando ? 'Lendo o Harmonit… (até ~2 min)' : 'Atualizar agora' }}
                </button>
                <template v-else>
                  <button type="button" class="botao botao--contorno" disabled :title="espelho.botao && espelho.botao.motivo">
                    <i class="bi bi-hourglass" aria-hidden="true"></i> Atualizar agora
                  </button>
                  <div class="apagado pequeno">{{ espelho.botao && espelho.botao.motivo }}</div>
                </template>
              </div>
            </div>
            <p v-if="msgEspelho" class="aviso" :class="msgEspelhoErro ? 'aviso--erro' : 'aviso--ok'">{{ msgEspelho }}</p>
            <p class="apagado pequeno">
              <template v-if="espelho.espelho && espelho.espelho.lancamentos">
                {{ espelho.espelho.lancamentos }} lançamento(s) · {{ espelho.espelho.competencia_de || '?' }} a
                {{ espelho.espelho.competencia_ate || '?' }} · lido em {{ isoCurto(espelho.espelho.lido_em) }} UTC
                <template v-if="tiposDoEspelho"> · {{ tiposDoEspelho }}</template>
              </template>
              <template v-else>Espelho vazio</template>
            </p>
          </template>
        </div>
      </section>
    </div>

    <!-- o lote de preço -->
    <div v-if="loteAberto" class="car__fundo" @click.self="loteAberto = false">
      <section class="car__dialogo" role="dialog" aria-label="Lançar preço em lote">
        <header class="car__dialogo-topo">
          <h2 class="car__titulo">Lançar preço em lote</h2>
          <button type="button" class="botao botao--icone botao--pequeno" aria-label="Fechar" @click="loteAberto = false">×</button>
        </header>
        <div class="car__dialogo-corpo">
          <div class="car__form">
            <label class="car__campo car__campo--curto">Valor mensal
              <input v-model="loteValor" type="text" name="loteValor" placeholder="199,90" /></label>
            <label class="car__campo car__campo--largo">Motivo (obrigatório)
              <input v-model="loteMotivo" type="text" name="loteMotivo" placeholder="ex.: carga inicial do preço conforme termo" /></label>
            <label class="car__campo car__campo--curto">Quantos da fila
              <input v-model="loteQuantos" type="text" name="loteQuantos" /></label>
          </div>
          <p class="apagado pequeno">Na fila: <strong>{{ fila.length }}</strong> contrato(s) sem preço</p>
          <div class="car__acoes">
            <button type="button" class="botao botao--primario" @click="rodarLote"><i class="bi bi-tags" aria-hidden="true"></i> Lançar</button>
            <button type="button" class="botao botao--contorno" @click="loteAberto = false">Cancelar</button>
          </div>
          <p v-if="msgLote" class="aviso" :class="msgLoteErro ? 'aviso--erro' : 'aviso--ok'">{{ msgLote }}</p>
          <div v-if="resultadoLote" class="aviso aviso--ok">
            <div>
              <strong>{{ resultadoLote.lancados }} lançado(s)</strong>, {{ resultadoLote.repetidos }} já tinham este mesmo preço,
              {{ (resultadoLote.recusados || []).length }} recusado(s).
              <div v-for="x in (resultadoLote.recusados || []).slice(0, 10)" :key="x.termo_id">termo {{ x.termo_id }}: {{ x.motivo }}</div>
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.tela { display: flex; flex-direction: column; gap: var(--e-4); }
.tela__cabecalho { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.car__espaco { flex: 1; }
.car__campo { display: flex; flex-direction: column; gap: var(--e-1); font-size: var(--txt-sm); color: var(--texto-fraco); }
.car__campo--linha { flex-direction: row; align-items: center; }
.car__campo--curto { width: 170px; }
.car__campo--largo { flex: 1; min-width: 220px; }
.car__campo input {
  min-height: var(--altura-toque);
  padding: var(--e-1) var(--e-2);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md);
  background: var(--superficie);
  color: var(--texto);
  font-size: var(--txt-campo);
}
.car__mais { position: relative; }
.car__menu {
  position: absolute;
  right: 0;
  top: calc(100% + var(--e-1));
  z-index: var(--z-flutuante);
  display: flex;
  flex-direction: column;
  min-width: 260px;
  padding: var(--e-1);
  background: var(--superficie);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md);
  box-shadow: var(--sombra-2);
}
.car__menu button {
  padding: var(--e-2) var(--e-3);
  border: 0;
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--texto);
  text-align: left;
  font-size: var(--txt-sm);
  cursor: pointer;
}
.car__menu button:hover { background: var(--superficie-2); }
.car__achados { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); }
.car__rotulo { font-size: var(--txt-xs); font-weight: var(--peso-forte); text-transform: uppercase; letter-spacing: .03em; color: var(--texto-fraco); }
/* 10/12: a flag "Ocultar inativos" no cabeçalho, ao lado de "Valor mensal" */
.car__ocultar { display: inline-flex; align-items: center; gap: var(--e-1); font-size: var(--txt-xs); font-weight: var(--peso-medio); white-space: nowrap; text-transform: none; letter-spacing: 0; cursor: pointer; }
.car__divergencia { color: var(--aviso-texto); font-size: var(--txt-xs); }
.car__num { text-align: right; font-variant-numeric: tabular-nums; }
.car__forte { font-weight: var(--peso-forte); }
.car__rolo { overflow-x: auto; }
.car__titulo { margin: 0 0 var(--e-3); font-size: var(--txt-md); }
.car__form { display: flex; flex-wrap: wrap; align-items: flex-end; gap: var(--e-3); margin-bottom: var(--e-3); }
.car__acoes { display: flex; flex-wrap: wrap; gap: var(--e-2); margin-bottom: var(--e-2); }
.car__linha { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end; gap: var(--e-4); }
.car__divergencia { margin: 0 var(--e-4) var(--e-4); }
.car__anulado { opacity: .55; }
/* 🆕 10/12 (C1): a competência e os termos do cliente */
.car__c1-controles { display: flex; flex-wrap: wrap; align-items: flex-end; gap: var(--e-3); margin-bottom: var(--e-3); }
.car__c1-controles .car__select { min-height: var(--altura-toque); }
.car__c1-controles .car__ocultar { min-height: var(--altura-toque); font-size: var(--txt-sm); }
.car__c1-resumo { margin-bottom: var(--e-3); }
.car__c1-resumo th { white-space: nowrap; }
.car__c1-num { font-size: var(--txt-lg); font-weight: var(--peso-forte); font-variant-numeric: tabular-nums; }
.car__c1-mais { color: var(--ok-texto); }
.car__c1-menos { color: var(--erro); }
.car__c1-cobrar { width: 18px; height: 18px; cursor: pointer; }
.car__c1-flag { color: var(--texto-fraco); font-size: var(--txt-xs); white-space: nowrap; }
.car__c1-paginas { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: var(--e-2); margin-top: var(--e-2); color: var(--texto-fraco); font-size: var(--txt-sm); }
.car__c1-nav { display: inline-flex; align-items: center; gap: var(--e-2); }
.car__c1-por { display: inline-flex; align-items: center; gap: var(--e-1); }
.car__c1-pagina {
  min-width: 40px;
  min-height: 32px;
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-sm);
  background: var(--superficie);
  color: var(--texto);
  font-size: var(--txt-sm);
  cursor: pointer;
}
.car__c1-pagina--ativa { border-color: var(--acento); background: var(--acento-suave); color: var(--acento); }
.car__c1-por-termo { font-size: var(--txt-sm); font-weight: var(--peso-medio); color: var(--texto-fraco); }
.car__termo-aberto { background: var(--acento-suave); }
.car__termo-div { color: var(--aviso-texto); font-size: var(--txt-xs); }
.car__termo-detalhe {
  margin: var(--e-4);
  padding: var(--e-4);
  border: var(--borda-fina) solid var(--acento-borda);
  border-radius: var(--r-md);
  background: var(--superficie);
  display: flex;
  flex-direction: column;
  gap: var(--e-3);
}
.car__termo-topo { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--e-3); }
.car__termo-topo .car__titulo { margin: 0; }
.car__termo-topo .car__acoes { margin-bottom: 0; }
/* 🆕 09/12: inventário e pareamento */
.car__inv-conta { margin: var(--e-2) 0 0; color: var(--texto-fraco); font-size: var(--txt-sm); text-align: right; }
.car__inv-historico { margin-top: var(--e-4); }
.car__dialogo--largo { width: min(1080px, 100%); max-height: 90vh; overflow-y: auto; }
.car__par { border-top: var(--borda-fina) solid var(--borda); padding-top: var(--e-3); }
.car__select {
  max-width: 420px;
  padding: var(--e-1) var(--e-2);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-sm);
  background: var(--superficie);
  color: var(--texto);
  font-size: var(--txt-sm);
}
.car__fundo {
  position: fixed;
  inset: 0;
  z-index: var(--z-modal);
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding: var(--e-6) var(--e-4);
  overflow-y: auto;
  background: rgba(15, 23, 42, .45);
}
.car__dialogo {
  width: min(860px, 100%);
  background: var(--fundo);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-lg);
  box-shadow: var(--sombra-2);
}
.car__dialogo-topo {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--e-3);
  padding: var(--e-4) var(--e-5);
  background: var(--superficie);
  border-bottom: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-lg) var(--r-lg) 0 0;
}
.car__dialogo-topo .car__titulo { margin: 0; }
.car__dialogo-corpo { padding: var(--e-5); display: flex; flex-direction: column; gap: var(--e-3); }
</style>
