<script setup>
/* ============================================================================
   CTR_1.1 — Gestão de Contratos (migrada do FPSL `contratos.html`, 09/12/2026).

   🔵 Dele, 08/12: a Gestão é *"onde o operador vai entrar no contrato para
   consultar"* -- grade Nome fantasia · Razão social · CNPJ/CPF · Responsável
   · Abrir; os filtros (situação, contrato × uso na WESO, empresa, pendência)
   são a MESMA regra do servidor (`contratos_grid._passa`); a ficha abre em
   abas (Contrato e Auditoria).

   🚨 Escrita pela ponte (decisão dele, 09/12: *"escrita já"*): corrigir o
   nome, marcar revisado, confirmar quem sai na troca e salvar a ficha
   contratual gravam no FPSL com o nome de quem age. A tela redesenha do que
   o servidor RELEU.
   🔵 *"todos os botões de subir termo direcionam para a Movimentação"*: aqui
   o "Subir termo" e o "Anexar assinado" levam para a CTR_2.2 com o cliente.

   ⚠️ Diferente do HTML de origem: os achados da auditoria do cliente são
   lidos ao abrir a aba Auditoria (lá, só quando se vinha pela ação "Ver
   achados" -- abrir a aba à mão mostrava a aba sem os achados).
   ============================================================================ */
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import { fpsl } from '../../api/fpsl.js'
import { interno } from '../../api/fpslInterno.js'
import { codigosPermitidos } from '../../estado/sessao.js'

const roteador = useRouter()

const TAG = {
  ATIVA: ['chip--ok', 'Ativa'],
  EM_AVISO_PREVIO: ['chip--aviso', 'Em aviso prévio'],
  SUBSTITUIDA: ['chip--acento', 'Substituída'],
  RESCINDIDA: ['chip--erro', 'Rescindida'],
}
const ADERENCIA_TAG = {
  ADERENTE: ['chip--ok', 'bate'],
  CONTRATO_MAIOR_QUE_USO: ['chip--aviso', 'contrato maior'],
  USO_MAIOR_QUE_CONTRATO: ['chip--erro', 'uso maior'],
  SEM_DADO_DA_WESO: ['chip--acento', 'sem dado'],
}
const ESTADO_TAG = {
  EM_DIA: ['chip--ok', 'Em dia'],
  ATIVA_SEM_ASSINATURA: ['chip--erro', 'Ativa sem assinatura'],
  A_REVISAR: ['chip--aviso', 'A revisar'],
  SEM_PLACA_ATIVA: ['chip--acento', 'Sem placa ativa'],
}
const MOTIVO_WESO = {
  'em uso': ['chip--ok', 'em uso'],
  'fora da WESO, com rescisao na linha do tempo': ['chip--erro', 'saiu (rescindida)'],
  'fora da WESO, sem rescisao: nada a fechar': ['chip--aviso', 'nunca instalada'],
}
const PENDENCIAS = {
  achados: ['Com achado da auditoria', (i) => !!i.achados],
  fila: ['Documento na fila', (i) => !!i.na_fila],
  troca: ['Troca pendente', (i) => !!i.troca_pendente],
  sem_nome: ['Sem nome', (i) => !i.nome],
  sem_assinatura: ['Placa ativa sem assinatura', (i) => !!i.so_nao_assinado],
}
const ADERENCIAS = [['ADERENTE', 'Contrato bate com o uso'], ['CONTRATO_MAIOR_QUE_USO', 'Contrato maior que o uso'],
  ['USO_MAIOR_QUE_CONTRATO', 'Uso maior que o contrato'], ['SEM_DADO_DA_WESO', 'Sem dado da WESO']]
const PAGINA = 100

const porNome = (a, b) => String(a || '').trim().localeCompare(String(b || '').trim(), 'pt-BR', { sensitivity: 'base', numeric: true })
const nomeF = (i) => i.fantasia || i.razao || i.nome || ''
function docFmt(d) {
  const s = String(d || '')
  if (s.length === 14) return s.replace(/(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})/, '$1.$2.$3/$4-$5')
  if (s.length === 11) return s.replace(/(\d{3})(\d{3})(\d{3})(\d{2})/, '$1.$2.$3-$4')
  return s
}
const selo = (s) => ({ 'cobrável': 'chip--ok', 'calada': 'chip--erro' }[s] || '')

/* ── a grade ──────────────────────────────────────────────────────────── */
const itens = ref([])
const carregando = ref(true)
const erro = ref('')
const recado = ref('')
const recadoErro = ref(false)
const busca = ref('')
const fEstado = ref('')
const fAderencia = ref('')
const fEmpresa = ref('')
const fPendencia = ref('')
const ordem = ref('fantasia')
const limite = ref(PAGINA)
const achadosNoServidor = ref([])
const porPlaca = ref(false)

async function carregarGrid() {
  carregando.value = itens.value.length === 0
  erro.value = ''
  try {
    itens.value = (await fpsl.get('contratos/clientes')).itens || []
  } catch (e) {
    erro.value = 'Não deu para carregar: ' + (e?.message || e)
  } finally {
    carregando.value = false
  }
}

const ORDENS = {
  fantasia: (a, b) => porNome(nomeF(a), nomeF(b)),
  fantasia_za: (a, b) => porNome(nomeF(b), nomeF(a)),
  razao: (a, b) => porNome(a.razao || a.nome, b.razao || b.nome),
  ativas: (a, b) => (b.ativas || 0) - (a.ativas || 0),
  assinatura: (a, b) => String(b.ultima_assinatura || '').localeCompare(String(a.ultima_assinatura || '')),
}
const filtradas = computed(() => {
  const q = busca.value.trim().toLowerCase()
  const ls = itens.value.filter((i) => {
    if (fEstado.value && i.estado !== fEstado.value) return false
    if (fAderencia.value && i.aderencia !== fAderencia.value) return false
    if (fEmpresa.value && !(i.empresas || []).includes(fEmpresa.value)) return false
    if (fPendencia.value && !PENDENCIAS[fPendencia.value][1](i)) return false
    if (q && ![i.fantasia, i.razao, i.nome, i.cnpj, docFmt(i.cnpj), i.email, i.telefone].join(' ').toLowerCase().includes(q)) return false
    return true
  })
  return [...ls].sort(ORDENS[ordem.value])
})
const visiveis = computed(() => filtradas.value.slice(0, limite.value))

/* A placa não está na lista: quem a acha é o servidor (`?q=`). */
let ultimaProcura = ''
watch([busca, filtradas], async () => {
  const q = busca.value.trim()
  if (!q || filtradas.value.length) { achadosNoServidor.value = []; ultimaProcura = ''; return }
  if (q === ultimaProcura) return
  ultimaProcura = q
  try {
    const d = await fpsl.get('contratos/clientes?q=' + encodeURIComponent(q))
    if (busca.value.trim() !== q) return
    achadosNoServidor.value = (d.itens || []).slice(0, 10)
    porPlaca.value = !!(d.achou_por_placa && d.achou_por_placa.length)
  } catch { /* a busca local já disse "Nenhum resultado" */ }
})

/* O CSV do servidor, com TODAS as colunas de indicadores, no recorte aplicado. */
async function exportar() {
  const p = new URLSearchParams()
  if (busca.value.trim()) p.set('q', busca.value.trim())
  if (fEstado.value) p.set('estado', fEstado.value)
  if (fEmpresa.value) p.set('empresa', fEmpresa.value)
  if (fAderencia.value) p.set('aderencia', fAderencia.value)
  const qs = p.toString()
  try {
    await fpsl.baixar('contratos/clientes.csv' + (qs ? '?' + qs : ''), 'contratos.csv')
  } catch (e) {
    avisar('Não deu para exportar: ' + (e?.message || e), true)
  }
}

function avisar(t, ehErro) { recado.value = t; recadoErro.value = !!ehErro }

/* 🔵 "todos os botões de subir termo direcionam para a Movimentação" */
function subirTermo(c = {}) {
  const query = { subir: '1' }
  if (c.cnpj) query.cnpj = c.cnpj
  if (c.nome) query.nome = c.nome
  if (c.termoId) { query.termo = String(c.termoId); query.numero = c.numero || '' }
  roteador.push({ path: '/contratual/movimentacao', query })
}

/* ── a gaveta: a ficha do cliente ─────────────────────────────────────── */
const aberto = ref(null)          // cnpj
const nomeAberto = ref('')
const ficha = ref(null)
const erroFicha = ref('')
/* 🆕 14/12: o INVENTÁRIO DO CLIENTE (dele: "esses dados é para o contratual,
   para o inventário do cliente lá dentro"). Vem do FPSL interno, pelo documento
   do cliente; carrega só quando a aba é aberta. */
const inventario = ref(null)
/* 15/12 (noite): as pendências do inventário em dois grupos, pelo `tipo` que o FPSL interno devolve. Grupo vazio não
   desenha; o que vier sem tipo (ou com tipo que esta tela não conhece) fica com as pendências, nunca de fora. */
const gruposDePendencia = computed(() => {
  const todas = inventario.value?.pendencias || []
  const limite = todas.filter((p) => p.tipo === 'limite_do_cruzamento')
  const resto = todas.filter((p) => p.tipo !== 'limite_do_cruzamento')
  return [
    { tipo: 'divergencia', titulo: 'Pendências', itens: resto },
    { tipo: 'limite_do_cruzamento', titulo: 'Limite do cruzamento', itens: limite },
  ].filter((g) => g.itens.length)
})
/* Só quem alcança o FPSL interno (tela do grupo Operacional) vê a aba: para os demais ela não existe. */
const veInventario = computed(() => ['OPE_1.1', 'OPE_2.1', 'OPE_3.1'].some((c) => codigosPermitidos.value.has(c)))
const erroInventario = ref('')
const dinCent = (c) => (c == null ? '—' : 'R$ ' + (c / 100).toFixed(2).replace('.', ','))
// 15/12: a base do cliente nasce de um termo de BASE, de número negativo (-8711 = o 8711 lido da Planilha Lei;
// abaixo de -1.000.000.000 = veio só da WESO, sem termo). O termo de verdade continua positivo.
function rotuloDoTermo(n) {
  if (n == null) return 'sem termo'
  if (n <= -1000000000) return 'sem termo · WESO'
  if (n < 0) return 'termo ' + (-n) + ' · planilha'
  return 'termo ' + n
}

async function abrirInventario() {
  aba.value = 'inventario'
  if (inventario.value) return
  erroInventario.value = ''
  try {
    inventario.value = await interno.get('cliente/' + encodeURIComponent(aberto.value) + '/inventario')
  } catch (e) { erroInventario.value = (e && e.message) || String(e) }
}
const msgFicha = ref('')
const msgFichaErro = ref(false)
/* o recado do cache da WESO fica à parte: a releitura depois de uma ação
   o reescrevia e o resultado da ação sumia (defeito também do HTML de origem). */
const msgCache = ref('')
const msgCacheErro = ref(false)
const aba = ref('contrato')
const carteira = ref(null)
const erroCarteira = ref(false)
const aderencia = ref({})
const fila = ref(null)
const achados = ref(null)
const erroAchados = ref('')

const linhaAberta = computed(() => itens.value.find((i) => i.cnpj === aberto.value) || {})
const acoesDaLinha = computed(() => (linhaAberta.value.acoes || []).filter((a) => a.id !== 'ficha'))

async function abrirGaveta(cnpj, foco) {
  aberto.value = cnpj
  nomeAberto.value = (itens.value.find((i) => i.cnpj === cnpj) || {}).nome || ''
  ficha.value = null
  inventario.value = null
  erroInventario.value = ''
  carteira.value = null
  aderencia.value = {}
  fila.value = null
  achados.value = null
  fichaContrato.value = null
  msgFicha.value = ''
  msgCache.value = ''
  aba.value = ['achados', 'fila', 'revisar', 'troca'].includes(foco) ? 'auditoria' : 'contrato'
  await verFicha()
}

function fecharGaveta() { aberto.value = null }

async function verFicha() {
  const cnpj = aberto.value
  erroFicha.value = ''
  try {
    const d = await fpsl.get(`contratos/cliente/${cnpj}`)
    ficha.value = d
    if (d.nome) nomeAberto.value = d.nome
    if (aba.value === 'auditoria') await achadosDoCliente(cnpj)
    await carteiraDoCliente(cnpj)
    await filaDoCliente(cnpj)
    await aderenciaDoCliente(cnpj)
  } catch (e) {
    erroFicha.value = 'Erro: ' + (e?.message || e)
  }
}

watch(aba, (v) => { if (v === 'auditoria' && aberto.value && achados.value === null) achadosDoCliente(aberto.value) })

async function carteiraDoCliente(cnpj) {
  erroCarteira.value = false
  try {
    carteira.value = await fpsl.get(`contratos/cliente/${cnpj}/carteira`)
  } catch {
    erroCarteira.value = true
  }
}

async function aderenciaDoCliente(cnpj) {
  try {
    const d = await fpsl.get(`contratos/cliente/${cnpj}/aderencia`)
    if (!d.tem_cache) {
      msgCache.value = 'Sem o cache da WESO não dá para dizer o que está em uso.'
      msgCacheErro.value = true
      return
    }
    const m = {}
    for (const i of d.itens || []) m[i.chave] = i
    aderencia.value = m
    if (d.cache_velho) {
      msgCache.value = `O cache da WESO está com ${Math.round(d.idade_h)}h (teto ${d.teto_h}h): a coluna "Na WESO" pode estar desatualizada.`
      msgCacheErro.value = true
    } else if (d.idade_h != null) {
      msgCache.value = `"Na WESO" comparado com o cache de ${Math.round(d.idade_h)}h atrás (${d.veiculos_weso} veículos).`
      msgCacheErro.value = false
    }
  } catch { /* a coluna fica em "—": a ficha não depende dela */ }
}

async function filaDoCliente(cnpj) {
  try {
    fila.value = await fpsl.get(`contratos/carga/fila?cnpj=${cnpj}`)
  } catch {
    fila.value = null
  }
}

async function achadosDoCliente(cnpj) {
  erroAchados.value = ''
  try {
    const d = await fpsl.get('contratos/auditoria/achados?limite=2000')
    achados.value = { rodada: d.rodada_em, itens: (d.achados || []).filter((a) => a.cnpj === cnpj) }
  } catch (e) {
    erroAchados.value = 'Não deu para ler os achados: ' + (e?.message || e)
    achados.value = { rodada: null, itens: [] }
  }
}

function wesoDa(p) {
  const i = aderencia.value[p.chave || '']
  if (!i) return null
  const [cls, rot] = MOTIVO_WESO[i.destino] || ['chip--acento', i.destino]
  return { cls, rot, falta: i.falta_assinar }
}

function acaoDaLinha(id) {
  const cnpj = aberto.value
  if (id === 'subir_termo') return subirTermo({ cnpj, nome: nomeAberto.value })
  if (id === 'nome') return corrigirNome()
  aba.value = 'auditoria'
  if (id === 'achados' && achados.value === null) achadosDoCliente(cnpj)
}

const podeQuemSai = (t) => t.troca_registrada && /confirma..o de qual placa sai/i.test(t.revisar_motivo || '')

function avisarFicha(t, ehErro) { msgFicha.value = t; msgFichaErro.value = !!ehErro }

async function pedirSaida(termo) {
  const candidatas = (termo.eventos || []).filter((e) => e.acao === 'ENTRA').map((e) => e.placa)
  const placa = window.prompt('Qual placa SAI nesta troca?\n\nNo termo: ' + candidatas.join(', ')
    + '\n\nA anotação do Harmonit nomeia só a placa que ENTRA; o sistema não adivinha qual sai.')
  if (!placa) return
  try {
    const d = await fpsl.post(`contratos/termo/${termo.id}/saida`, { placa })
    avisarFicha(`Saída de ${d.saiu} gravada no termo ${d.numero}. O contrato sustenta ${d.sustentadas.length} placa(s).`, false)
    await verFicha()
    await carregarGrid()
  } catch (e) { avisarFicha('Erro: ' + (e?.message || e), true) }
}

async function revisar(termo) {
  const nota = window.prompt('O que você conferiu? (fica gravado com o seu nome)\n\n'
    + 'O motivo original NÃO é apagado — ele continua dizendo por que o termo entrou duvidoso.')
  if (nota === null) return
  try {
    const d = await fpsl.post(`contratos/termo/${termo.id}/revisado`, { nota })
    avisarFicha(`Termo ${d.numero} marcado como revisado.`, false)
    await verFicha()
    await carregarGrid()
  } catch (e) { avisarFicha('Erro: ' + (e?.message || e), true) }
}

async function corrigirNome() {
  const nome = window.prompt('Nome do cliente:\n\nOs nomes da carga vieram do índice do Harmonit e chegam abreviados.\n'
    + 'A correção feita aqui não é desfeita por carga nenhuma.', nomeAberto.value || '')
  if (!nome) return
  try {
    const d = await fpsl.put(`contratos/cliente/${aberto.value}/nome`, { nome })
    nomeAberto.value = d.nome
    await carregarGrid()
  } catch (e) { avisarFicha('Erro: ' + (e?.message || e), true) }
}

async function abrirPdf(termo) {
  try {
    await fpsl.baixar(`contratos/termo/${termo.id}/pdf`, `termo_${termo.numero || termo.id}.pdf`)
  } catch (e) {
    avisarFicha(e?.message || 'Não foi possível abrir o PDF.', true)
  }
}

/* ── a ficha contratual (03/12, decisão 4 dele: "o campo dele manda, o
   medido fica à vista") ──────────────────────────────────────────────── */
const fichaContrato = ref(null)
const fichaContratoNumero = ref(null)
const erroFichaContrato = ref('')
const form = ref({})
const msgForm = ref('')
const msgFormErro = ref(false)

function semearForm(d) {
  const f = d.ficha
  form.value = {
    pro_rata: f.pro_rata ? '1' : '0',
    pro_rata_base: f.pro_rata_base || Object.keys(d.bases || {})[0] || '',
    aviso_previo_dias: f.aviso_previo_dias == null ? '' : String(f.aviso_previo_dias),
    forma_pagamento: f.forma_pagamento || '',
    dia_pagamento: f.dia_pagamento == null ? '' : String(f.dia_pagamento),
    observacao: f.observacao || '',
  }
}

async function abrirFichaContrato(numero) {
  if (fichaContratoNumero.value === numero) { fichaContrato.value = null; fichaContratoNumero.value = null; return }
  fichaContratoNumero.value = numero
  fichaContrato.value = null
  erroFichaContrato.value = ''
  msgForm.value = ''
  try {
    const d = await fpsl.get(`contratos/ficha/${aberto.value}/${encodeURIComponent(numero)}`)
    fichaContrato.value = d
    semearForm(d)
  } catch (e) {
    erroFichaContrato.value = 'Não deu para ler a ficha: ' + (e?.message || e)
  }
}

const naoUsado = (k) => !((fichaContrato.value && fichaContrato.value.em_uso) || {})[k]

async function salvarFicha() {
  const d = fichaContrato.value
  msgForm.value = 'salvando…'
  msgFormErro.value = false
  const corpo = {
    pro_rata: form.value.pro_rata === '1',
    pro_rata_base: form.value.pro_rata_base,
    /* ⚠️ Texto, como o HTML mandava: o `v-model` de campo numérico entrega
       número, e vazio tem de chegar vazio ("usa o padrão"), não 0. */
    aviso_previo_dias: form.value.aviso_previo_dias == null ? '' : String(form.value.aviso_previo_dias),
    forma_pagamento: form.value.forma_pagamento,
    dia_pagamento: form.value.dia_pagamento == null ? '' : String(form.value.dia_pagamento),
    observacao: form.value.observacao,
  }
  try {
    const r = await fpsl.put(`contratos/ficha/${d.cnpj}/${encodeURIComponent(d.numero)}`, corpo)
    fichaContrato.value = r
    semearForm(r)
    msgForm.value = 'salvo'
  } catch (e) {
    msgForm.value = e?.message || String(e)
    msgFormErro.value = true
  }
}

/* A série da carteira: a barra mais alta é o maior mês, e a escala é essa. */
const serie = computed(() => {
  const s = (carteira.value && carteira.value.serie) || []
  const cent = s.map((x) => {
    const n = parseFloat(String(x.total || '0').replace(/\./g, '').replace(',', '.'))
    return isNaN(n) ? 0 : n
  })
  const teto = Math.max(...cent, 0.01)
  return s.map((x, i) => ({ ...x, altura: Math.round(100 * cent[i] / teto) }))
})

const indicadores = computed(() => {
  const l = linhaAberta.value
  return [
    ['Ativas', l.ativas], ['Em aviso', l.aviso], ['Sem assinatura', l.so_nao_assinado || 0],
    ['Encerradas', l.encerradas], ['Termos', l.termos], ['A revisar', l.a_revisar || 0],
    ['Na fila', l.na_fila || 0], ['Achados', l.achados || 0], ['Última assinatura', l.ultima_assinatura || '—'],
  ]
})

onMounted(carregarGrid)
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Gestão de Contratos</h1>
      <AjudaDaTela>
        Os contratos por cliente: a ficha abre com as placas, a linha do tempo
        dos termos, a carteira e a ficha contratual de cada contrato.
      </AjudaDaTela>
      <button type="button" class="botao botao--contorno botao--pequeno" @click="exportar">
        <i class="bi bi-download" aria-hidden="true"></i> Exportar
      </button>
      <button type="button" class="botao botao--primario botao--pequeno" @click="subirTermo({})">
        <i class="bi bi-upload" aria-hidden="true"></i> Subir termo
      </button>
    </header>

    <p v-if="recado" class="aviso" :class="recadoErro ? 'aviso--erro' : 'aviso--ok'" role="status">{{ recado }}</p>
    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <section class="cartao bloco">
      <div class="cartao__corpo">
        <div class="filtros">
          <input v-model="busca" class="campo__entrada filtros__busca" type="search"
                 placeholder="Nome fantasia, razão social, CNPJ/CPF ou placa" aria-label="Buscar" @input="limite = PAGINA">
          <select v-model="fEstado" class="campo__entrada" aria-label="Situação">
            <option value="">Situação</option>
            <option v-for="(v, k) in ESTADO_TAG" :key="k" :value="k">{{ v[1] }}</option>
          </select>
          <select v-model="fAderencia" class="campo__entrada" aria-label="Contrato × uso na WESO">
            <option value="">Contrato × uso na WESO</option>
            <option v-for="[k, r] in ADERENCIAS" :key="k" :value="k">{{ r }}</option>
          </select>
          <select v-model="fEmpresa" class="campo__entrada" aria-label="Empresa">
            <option value="">Empresa</option>
            <option value="MOVISAT">Movisat</option>
            <option value="INSTITUTO">Instituto</option>
          </select>
          <select v-model="fPendencia" class="campo__entrada" aria-label="Pendência">
            <option value="">Pendência</option>
            <option v-for="(v, k) in PENDENCIAS" :key="k" :value="k">{{ v[0] }}</option>
          </select>
          <select v-model="ordem" class="campo__entrada" aria-label="Ordem">
            <option value="fantasia">Nome fantasia (A→Z)</option>
            <option value="fantasia_za">Nome fantasia (Z→A)</option>
            <option value="razao">Razão social (A→Z)</option>
            <option value="ativas">Mais placas ativas</option>
            <option value="assinatura">Assinatura mais recente</option>
          </select>
          <span class="nota total">{{ filtradas.length }} clientes</span>
        </div>

        <p v-if="achadosNoServidor.length" class="aviso aviso--ok procura">
          <span>{{ porPlaca ? 'Placa ' + busca.trim() + ':' : '' }}</span>
          <button v-for="i in achadosNoServidor" :key="i.cnpj" type="button" class="botao botao--pequeno botao--contorno"
                  @click="abrirGaveta(i.cnpj)">{{ nomeF(i) || i.cnpj }}</button>
        </p>

        <div v-if="carregando" class="vazio">Carregando…</div>
        <div v-else-if="!filtradas.length" class="vazio">Nenhum resultado.</div>
        <div v-else class="rolo">
          <table class="tabela">
            <thead><tr><th>Nome fantasia</th><th>Razão social</th><th>CNPJ/CPF</th><th>Responsável</th><th></th></tr></thead>
            <tbody>
              <tr v-for="i in visiveis" :key="i.cnpj" class="grade__linha" @click="abrirGaveta(i.cnpj)">
                <td><strong>{{ nomeF(i) }}</strong></td>
                <td>{{ i.razao || i.nome || '' }}</td>
                <td class="mono">{{ docFmt(i.cnpj) }}</td>
                <td class="nota-celula">{{ [i.telefone, i.email].filter(Boolean).join(' · ') }}</td>
                <td><button type="button" class="botao botao--pequeno botao--fantasma" @click.stop="abrirGaveta(i.cnpj)">Abrir</button></td>
              </tr>
            </tbody>
          </table>
          <button v-if="filtradas.length > limite" type="button" class="botao botao--contorno mais" @click="limite += PAGINA">
            Mostrar mais ({{ filtradas.length - limite }})
          </button>
        </div>
      </div>
    </section>

    <div v-if="aberto" class="fundo" @click="fecharGaveta"></div>
    <aside v-if="aberto" class="gaveta" role="dialog" :aria-label="nomeAberto || aberto" @keydown.esc="fecharGaveta">
      <div class="gaveta__topo">
        <div>
          <h2>{{ nomeAberto || '(sem nome)' }}</h2>
          <span class="nota mono">{{ aberto }}</span>
        </div>
        <div class="gaveta__acoes">
          <button type="button" class="botao botao--pequeno botao--contorno" @click="corrigirNome">
            <i class="bi bi-pencil" aria-hidden="true"></i> Nome</button>
          <button type="button" class="botao botao--pequeno botao--contorno" @click="subirTermo({ cnpj: aberto, nome: nomeAberto })">
            <i class="bi bi-upload" aria-hidden="true"></i> Subir termo</button>
          <button type="button" class="botao botao--icone botao--fantasma" aria-label="Fechar" @click="fecharGaveta">
            <i class="bi bi-x-lg" aria-hidden="true"></i></button>
        </div>
      </div>

      <div class="gaveta__corpo">
        <p v-if="msgFicha" class="aviso" :class="msgFichaErro ? 'aviso--erro' : 'aviso--ok'" role="status">{{ msgFicha }}</p>
        <p v-if="msgCache" class="aviso" :class="msgCacheErro ? 'aviso--atencao' : 'aviso--info'">{{ msgCache }}</p>
        <p v-if="erroFicha" class="aviso aviso--erro">{{ erroFicha }}</p>
        <div v-if="!ficha && !erroFicha" class="vazio">Carregando a ficha…</div>

        <template v-if="ficha">
          <div v-if="acoesDaLinha.length" class="acoes">
            <button v-for="a in acoesDaLinha" :key="a.id" type="button" class="botao botao--pequeno botao--contorno"
                    :disabled="!a.ativa" :title="a.motivo || a.label" @click="acaoDaLinha(a.id)">{{ a.label }}</button>
          </div>

          <div class="abas" role="tablist">
            <button type="button" class="aba" role="tab" :aria-selected="aba === 'contrato'" @click="aba = 'contrato'">Contrato</button>
            <button type="button" class="aba" role="tab" :aria-selected="aba === 'auditoria'" @click="aba = 'auditoria'">Auditoria</button>
            <button v-if="veInventario" type="button" class="aba" role="tab" :aria-selected="aba === 'inventario'" @click="abrirInventario">Inventário</button>
          </div>

          <!-- ── Inventário do cliente (FPSL interno, 14/12) ── -->
          <div v-show="aba === 'inventario'">
            <p v-if="erroInventario" class="aviso aviso--erro" role="alert">{{ erroInventario }}</p>
            <p v-else-if="!inventario" class="apagado">Carregando o inventário…</p>
            <template v-else>
              <section class="cartao bloco">
                <div class="cartao__cabecalho"><span>Veículos · {{ inventario.ativos }} ativo(s) · mensal {{ dinCent(inventario.mensal_cent) }}</span></div>
                <div class="cartao__corpo rolo">
                  <p v-if="!inventario.veiculos.length" class="apagado">Nenhum veículo.</p>
                  <table v-else class="tabela">
                    <thead><tr><th>Veículo</th><th>Situação</th><th>Rastreador</th><th>Chip</th><th>Itens</th><th>Mensal</th></tr></thead>
                    <tbody>
                      <template v-for="v in inventario.veiculos" :key="v.id">
                        <tr>
                          <td><strong>{{ v.ident }}</strong><div class="apagado">{{ v.descricao }}</div></td>
                          <td>{{ v.situacao === 'ATIVO' ? 'Ativo' : 'Encerrado' }}</td>
                          <td><span class="mono inv-codigo">{{ v.rastreador_codigo || 'a definir' }}</span> {{ v.rastreador_serie || '' }}<div class="apagado">{{ v.rastreador_modelo }}</div></td>
                          <td><span class="mono inv-codigo">{{ v.chip_codigo || 'a definir' }}</span> {{ v.chip_numero || '' }}<div class="apagado">{{ v.chip_operadora }}</div></td>
                          <td>{{ v.itens.filter((i) => i.situacao === 'VIGENTE').length }}</td>
                          <td>{{ dinCent(v.itens.filter((i) => i.natureza === 'MENSAL' && i.situacao === 'VIGENTE').reduce((s, i) => s + (i.valor_mensal_cent || 0), 0)) }}</td>
                        </tr>
                        <tr v-for="i in v.itens.filter((x) => x.situacao === 'VIGENTE')" :key="'i' + i.id">
                          <td></td>
                          <td colspan="3"><span class="mono inv-codigo">{{ i.codigo || 'a definir' }}</span> {{ i.item }}</td>
                          <td>{{ i.natureza === 'MENSAL' ? 'Mensal' : (i.natureza === 'TESTE' ? 'Teste' : 'Comodato') }} · {{ rotuloDoTermo(i.termo_entrada) }}</td>
                          <td>{{ i.natureza === 'MENSAL' ? dinCent(i.valor_mensal_cent) : '—' }}</td>
                        </tr>
                      </template>
                    </tbody>
                  </table>
                </div>
              </section>
              <!-- 15/12 (noite): a pendência tem TIPO. As duas listas ficam SEPARADAS e nenhuma some: a divergência é o
                   que as fontes dizem diferente; o limite do cruzamento é o que não dava para casar (identificador que
                   não é placa, cliente sem placa nos termos). Pendência sem tipo (servidor antigo) cai em Pendências. -->
              <section v-for="g in gruposDePendencia" :key="g.tipo" class="cartao bloco" :data-pendencia="g.tipo">
                <div class="cartao__cabecalho"><span>{{ g.titulo }} · {{ g.itens.length }}</span></div>
                <div class="cartao__corpo rolo">
                  <table class="tabela">
                    <thead><tr><th>Origem</th><th>Pendência</th></tr></thead>
                    <tbody><tr v-for="p in g.itens" :key="'p' + p.id"><td class="inv-origem">{{ rotuloDoTermo(p.termo) }}</td><td>{{ p.motivo }}</td></tr></tbody>
                  </table>
                </div>
              </section>
            </template>
          </div>

          <!-- ── Contrato ── -->
          <div v-show="aba === 'contrato'">
            <section class="cartao bloco">
              <div class="cartao__cabecalho"><span>Placas · {{ (ficha.sustentadas || []).length }} sustentada(s)</span></div>
              <div class="cartao__corpo rolo">
                <table v-if="(ficha.placas || []).length" class="tabela tabela-placas">
                  <thead><tr><th>Placa</th><th>Situação</th><th>Na WESO</th><th>Termo</th><th>Base</th><th>Aviso até</th><th>Observação</th></tr></thead>
                  <tbody>
                    <tr v-for="p in ficha.placas" :key="p.chave || p.placa">
                      <td class="mono"><strong>{{ p.placa }}</strong></td>
                      <td><span class="chip" :class="(TAG[p.situacao] || ['chip--acento'])[0]">{{ (TAG[p.situacao] || [null, p.situacao])[1] }}</span></td>
                      <td>
                        <template v-if="wesoDa(p)">
                          <span class="chip" :class="wesoDa(p).cls">{{ wesoDa(p).rot }}</span>
                          <span v-if="wesoDa(p).falta" class="nota-celula"> falta assinar</span>
                        </template>
                        <span v-else class="nota-celula">—</span>
                      </td>
                      <td class="mono">{{ p.termo_vigente || '—' }}</td>
                      <td>{{ p.base || '—' }}</td>
                      <td>{{ p.aviso_ate || '—' }}</td>
                      <td class="nota-celula">{{ p.obs || '' }}</td>
                    </tr>
                  </tbody>
                </table>
                <div v-else class="vazio">Nenhum termo gravado para este cliente.</div>
              </div>
            </section>

            <section class="cartao bloco">
              <div class="cartao__cabecalho"><span>Linha do tempo dos termos</span></div>
              <div class="cartao__corpo rolo">
                <table v-if="(ficha.termos || []).length" class="tabela tabela-termos">
                  <thead><tr><th>Termo</th><th>Tipo</th><th>Empresa</th><th>Assinatura</th><th>Assinado em</th><th class="num">Eventos</th><th>Troca registrada</th><th>Ações</th></tr></thead>
                  <tbody>
                    <tr v-for="t in ficha.termos" :key="t.id">
                      <td class="mono"><strong>{{ t.numero }}</strong></td>
                      <td>{{ t.tipo || '—' }}</td>
                      <td>{{ t.empresa || '—' }}</td>
                      <td>
                        <span v-if="t.assinado" class="chip chip--ok">Assinado</span>
                        <span v-else class="chip chip--erro">Sem assinatura</span>
                        <div v-if="!t.assinado && t.harmonit_assinado === 'sim'" class="nota-celula"
                             title="marca do índice do Harmonit — não é assinatura verificável">Harmonit diz “sim”</div>
                      </td>
                      <td>{{ t.assinado_em || '—' }}</td>
                      <td class="num">{{ (t.eventos || []).length }}</td>
                      <td class="nota-celula">{{ t.troca_registrada || '' }}</td>
                      <td class="acoes-termo">
                        <button v-if="podeQuemSai(t)" type="button" class="botao botao--pequeno botao--contorno" @click="pedirSaida(t)">Quem sai?</button>
                        <button v-if="t.revisar" type="button" class="botao botao--pequeno botao--contorno" @click="revisar(t)">Marcar revisado</button>
                        <button v-if="!t.assinado" type="button" class="botao botao--pequeno botao--contorno"
                                @click="subirTermo({ cnpj: ficha.cnpj, nome: nomeAberto, termoId: t.id, numero: t.numero })">Anexar assinado</button>
                        <button v-if="t.arquivo" type="button" class="botao botao--pequeno botao--contorno" @click="abrirPdf(t)">PDF</button>
                        <span v-if="!podeQuemSai(t) && !t.revisar && t.assinado && !t.arquivo">—</span>
                      </td>
                    </tr>
                  </tbody>
                </table>
                <div v-else class="vazio">Nenhum termo gravado.</div>
              </div>
            </section>

            <section class="cartao bloco">
              <div class="cartao__cabecalho"><span>Carteira</span></div>
              <div class="cartao__corpo">
                <div v-if="erroCarteira" class="vazio">Não deu para carregar.</div>
                <div v-else-if="carteira && (!carteira.existe || !(carteira.placas || []).length)" class="vazio">Este cliente não está na carteira.</div>
                <template v-else-if="carteira">
                  <div class="rolo">
                    <table class="tabela">
                      <thead><tr><th>Contrato</th><th>Situação</th><th class="num">Dia</th><th class="num">Dias distintos</th><th>Vigente desde</th><th>Termo</th><th></th></tr></thead>
                      <tbody>
                        <tr v-for="c in carteira.contratos || []" :key="c.numero">
                          <td class="mono"><strong>{{ c.numero }}</strong></td>
                          <td>{{ c.situacao }}</td>
                          <td class="num">{{ c.dia_vencimento == null ? '—' : c.dia_vencimento }}</td>
                          <td class="num">{{ c.dias_distintos == null ? '—' : c.dias_distintos }}</td>
                          <td>{{ c.vigente_desde || '—' }}</td>
                          <td><span class="chip" :class="c.sem_termo ? 'chip--erro' : 'chip--ok'">{{ c.sem_termo ? 'fora da CTR' : 'na CTR' }}</span></td>
                          <td><button type="button" class="botao botao--pequeno botao--contorno" @click="abrirFichaContrato(c.numero)">
                            <i class="bi bi-sliders" aria-hidden="true"></i> Ficha</button></td>
                        </tr>
                      </tbody>
                    </table>
                  </div>

                  <p v-if="erroFichaContrato" class="aviso aviso--erro">{{ erroFichaContrato }}</p>
                  <form v-if="fichaContrato" class="ficha-contrato" @submit.prevent="salvarFicha">
                    <div class="ficha-contrato__topo">
                      <h3>Ficha do contrato {{ fichaContrato.numero }}</h3>
                      <span class="nota">{{ fichaContrato.ficha.gravada
                        ? 'alterada em ' + (fichaContrato.ficha.atualizado_em || '') + ' por ' + (fichaContrato.ficha.atualizado_por || '?')
                        : 'nunca preenchida' }}</span>
                    </div>
                    <div class="ficha-contrato__campos">
                      <label class="campo">
                        <span class="campo__rotulo">Cobrar proporcional na entrada <span v-if="naoUsado('pro_rata')" class="chip chip--aviso" title="grava, mas nenhum cálculo lê ainda">não usado</span></span>
                        <select v-model="form.pro_rata" class="campo__entrada">
                          <option value="0">Não — mês cheio</option>
                          <option value="1">Sim — pelos dias</option>
                        </select>
                        <small class="campo__ajuda">{{ fichaContrato.medido.placas_cobraveis }} placa(s) cobrável(is){{ fichaContrato.medido.placas_sem_data_de_inicio ? ', ' + fichaContrato.medido.placas_sem_data_de_inicio + ' sem data de início' : '' }}</small>
                      </label>
                      <label class="campo">
                        <span class="campo__rotulo">Base do rateio</span>
                        <select v-model="form.pro_rata_base" class="campo__entrada">
                          <option v-for="(rot, k) in fichaContrato.bases || {}" :key="k" :value="k">{{ rot }}</option>
                        </select>
                        <small class="campo__ajuda">o dia da entrada conta</small>
                      </label>
                      <label class="campo">
                        <span class="campo__rotulo">Aviso prévio, em dias <span v-if="naoUsado('aviso_previo_dias')" class="chip chip--aviso" title="grava, mas nenhum cálculo lê ainda">não usado</span></span>
                        <input v-model="form.aviso_previo_dias" class="campo__entrada" type="number" min="1" max="365" :placeholder="String(fichaContrato.medido.aviso_previo_padrao)">
                        <small class="campo__ajuda">vazio = {{ fichaContrato.medido.aviso_previo_padrao }}, o padrão do sistema</small>
                      </label>
                      <label class="campo">
                        <span class="campo__rotulo">Forma de pagamento <span v-if="naoUsado('forma_pagamento')" class="chip chip--aviso" title="grava, mas nenhum cálculo lê ainda">não usado</span></span>
                        <input v-model="form.forma_pagamento" class="campo__entrada" type="text" placeholder="boleto, pix, débito…">
                      </label>
                      <label class="campo">
                        <span class="campo__rotulo">Dia de pagamento <span v-if="naoUsado('dia_pagamento')" class="chip chip--aviso" title="grava, mas nenhum cálculo lê ainda">não usado</span></span>
                        <input v-model="form.dia_pagamento" class="campo__entrada" type="number" min="1" max="31">
                        <small class="campo__ajuda">na planilha: dia {{ fichaContrato.medido.dia_vencimento == null ? '—' : fichaContrato.medido.dia_vencimento }}{{ fichaContrato.medido.dias_distintos > 1 ? ' — mas há ' + fichaContrato.medido.dias_distintos + ' dias distintos neste contrato' : '' }}</small>
                      </label>
                      <label class="campo ficha-contrato__inteiro">
                        <span class="campo__rotulo">Observação <span v-if="naoUsado('observacao')" class="chip chip--aviso" title="grava, mas nenhum cálculo lê ainda">não usado</span></span>
                        <input v-model="form.observacao" class="campo__entrada" type="text">
                      </label>
                    </div>
                    <div class="ficha-contrato__rodape">
                      <button type="submit" class="botao botao--primario">Salvar a ficha</button>
                      <button type="button" class="botao botao--fantasma" @click="abrirFichaContrato(fichaContrato.numero)">Fechar</button>
                      <span class="nota" :class="{ 'cor-erro': msgFormErro }">{{ msgForm }}</span>
                    </div>
                  </form>

                  <h3 class="subtitulo">Placas</h3>
                  <div class="rolo">
                    <table class="tabela">
                      <thead><tr><th>Placa</th><th>Chave</th><th class="num">Vigente</th><th>Desde</th><th class="num">Parcela</th><th>Situação</th><th>Reserva</th></tr></thead>
                      <tbody>
                        <tr v-for="(p, k) in carteira.placas" :key="k">
                          <td class="mono">{{ p.placa }}</td>
                          <td class="mono nota-celula">{{ p.placa_chave }}</td>
                          <td class="num">{{ p.valor || '—' }}</td>
                          <td>{{ p.desde || '—' }}</td>
                          <td class="num">{{ p.parcela == null ? '—' : p.parcela }}</td>
                          <td><span class="chip" :class="selo(p.situacao)">{{ p.situacao }}</span></td>
                          <td><span v-if="p.reserva" class="chip chip--erro">{{ p.reserva }}</span><span v-else>—</span></td>
                        </tr>
                      </tbody>
                    </table>
                  </div>

                  <template v-if="serie.length">
                    <h3 class="subtitulo">Por competência</h3>
                    <div class="serie">
                      <div v-for="x in serie" :key="x.competencia" class="serie__coluna"
                           :title="x.competencia + ' — R$ ' + (x.total || '—') + (x.agendado ? ' (agendado)' : '')">
                        <div class="serie__barra" :class="{ 'serie__barra--agendada': x.agendado }" :style="{ height: x.altura + '%' }"></div>
                      </div>
                    </div>
                    <div class="serie__eixo nota-celula">
                      <div v-for="x in serie" :key="x.competencia">{{ x.competencia.slice(5) }}</div>
                    </div>
                  </template>

                  <h3 class="subtitulo">Movimentação</h3>
                  <div class="rolo">
                    <table class="tabela">
                      <thead><tr><th>Competência</th><th>Ação</th><th>Placa</th><th class="num">De</th><th class="num">Para</th><th>Motivo</th></tr></thead>
                      <tbody>
                        <tr v-for="(m, k) in carteira.movimento || []" :key="k">
                          <td class="mono">{{ m.competencia }}</td>
                          <td><strong>{{ m.acao }}</strong></td>
                          <td class="mono">{{ m.placa || '—' }}</td>
                          <td class="num">{{ m.de || '—' }}</td>
                          <td class="num">{{ m.para || '—' }}</td>
                          <td class="nota-celula">{{ m.motivo || '' }}</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </template>
                <div v-else class="vazio">Carregando…</div>
              </div>
            </section>
          </div>

          <!-- ── Auditoria ── -->
          <div v-show="aba === 'auditoria'">
            <section class="cartao bloco">
              <div class="cartao__corpo indicadores">
                <div>
                  <div class="nota-celula">Situação</div>
                  <span class="chip" :class="(ESTADO_TAG[linhaAberta.estado] || ['chip--acento'])[0]">{{ (ESTADO_TAG[linhaAberta.estado] || [null, linhaAberta.estado || '—'])[1] }}</span>
                </div>
                <div v-for="[rot, v] in indicadores" :key="rot">
                  <div class="nota-celula">{{ rot }}</div>
                  <div class="forte">{{ v === '' || v == null ? '—' : v }}</div>
                </div>
                <div>
                  <div class="nota-celula">Na WESO</div>
                  <div class="forte">
                    <template v-if="linhaAberta.em_uso === null || linhaAberta.em_uso === undefined">—</template>
                    <template v-else>{{ linhaAberta.em_uso }}
                      <span class="chip" :class="(ADERENCIA_TAG[linhaAberta.aderencia] || ['chip--acento'])[0]">{{ (ADERENCIA_TAG[linhaAberta.aderencia] || [null, linhaAberta.aderencia])[1] }}</span>
                    </template>
                  </div>
                </div>
              </div>
            </section>

            <section v-if="(ficha.a_revisar || []).length" class="cartao bloco decidir">
              <div class="cartao__cabecalho"><span>Termos a revisar</span></div>
              <div class="cartao__corpo">
                <p v-for="t in ficha.a_revisar" :key="t.numero" class="aviso aviso--atencao">Termo <strong>{{ t.numero }}</strong>: {{ t.motivo || '' }}</p>
              </div>
            </section>

            <section class="cartao bloco">
              <div class="cartao__cabecalho">
                <span>Achados da auditoria<template v-if="achados && achados.itens.length"> · rodada de {{ achados.rodada || '—' }}</template></span>
              </div>
              <div class="cartao__corpo rolo">
                <p v-if="erroAchados" class="nota-celula">{{ erroAchados }}</p>
                <div v-else-if="achados === null" class="vazio">Carregando…</div>
                <div v-else-if="!achados.itens.length" class="vazio">Nenhum achado na última rodada.</div>
                <table v-else class="tabela">
                  <thead><tr><th>Tipo</th><th>Placa</th><th>Detalhe</th></tr></thead>
                  <tbody>
                    <tr v-for="(a, k) in achados.itens" :key="k">
                      <td class="nota-celula">{{ a.tipo }}</td><td class="mono">{{ a.placa || '' }}</td><td class="nota-celula">{{ a.detalhe || '' }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </section>

            <section v-if="fila && (fila.itens || []).length" class="cartao bloco decidir">
              <div class="cartao__cabecalho"><span>Documento assinado esperando decisão · {{ fila.total }}</span></div>
              <div class="cartao__corpo rolo">
                <table class="tabela">
                  <thead><tr><th>Termo</th><th>Arquivo</th><th>Estado</th><th>Por que parou</th></tr></thead>
                  <tbody>
                    <tr v-for="(x, k) in fila.itens" :key="k">
                      <td class="mono"><strong>{{ x.numero_no_pdf || x.numero_no_nome || '—' }}</strong></td>
                      <td class="nota-celula">{{ x.arquivo || '' }}</td>
                      <td>
                        <span class="chip" :class="x.status === 'rejeitado' ? 'chip--erro' : 'chip--aviso'">{{ x.status === 'rejeitado' ? 'rejeitado' : 'na fila' }}</span>
                        <div class="nota-celula">{{ x.estado_origem || '' }}</div>
                      </td>
                      <td class="nota-celula">{{ x.motivo || '' }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        </template>
      </div>
    </aside>
  </div>
</template>

<style scoped>
.tela__cabecalho { display: flex; align-items: center; gap: var(--e-2) var(--e-3); margin-bottom: var(--e-5); flex-wrap: wrap; }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.nota { font-size: var(--txt-sm); color: var(--texto-fraco); }
.bloco { margin-bottom: var(--e-4); }
.filtros { display: flex; gap: var(--e-2); flex-wrap: wrap; align-items: center; margin-bottom: var(--e-3); }
.filtros .campo__entrada { width: auto; }
.filtros__busca { flex: 1; min-width: 260px; }
.total { margin-left: auto; }
.procura { flex-wrap: wrap; gap: var(--e-2); align-items: center; }
.rolo { overflow-x: auto; }
.num { text-align: right; font-variant-numeric: tabular-nums; }
.mono { font-family: var(--fonte-mono); }
/* 15/12: o código do item do inventário, à frente do rastreador, do chip e da linha de contrato */
.inv-codigo { font-size: var(--txt-sm); color: var(--texto-fraco); margin-right: var(--e-1); }
.inv-origem { white-space: nowrap; color: var(--texto-fraco); }
.forte { font-weight: var(--peso-forte); }
.nota-celula { font-size: var(--txt-sm); color: var(--texto-fraco); }
.cor-erro { color: var(--erro); }
.grade__linha { cursor: pointer; }
.mais { margin-top: var(--e-3); }
.acoes { display: flex; gap: var(--e-2); flex-wrap: wrap; margin-bottom: var(--e-3); }
.acoes-termo { white-space: nowrap; }
.acoes-termo .botao { margin-right: var(--e-1); }
.abas { display: flex; gap: var(--e-1); border-bottom: var(--borda-fina) solid var(--borda); margin-bottom: var(--e-4); }
.aba {
  border: 0; background: none; padding: var(--e-2) var(--e-4); cursor: pointer;
  font-size: var(--txt-md); color: var(--texto-fraco); border-bottom: 2px solid transparent; margin-bottom: -1px;
}
.aba[aria-selected='true'] { color: var(--acento); border-bottom-color: var(--acento); font-weight: var(--peso-forte); }
.decidir { border-color: var(--aviso-borda); }
.indicadores { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: var(--e-3); }
.subtitulo { margin: var(--e-5) 0 var(--e-2); font-size: var(--txt-md); }
.ficha-contrato {
  margin-top: var(--e-4); padding: var(--e-4); border: var(--borda-fina) solid var(--acento-borda);
  border-radius: var(--r-md); background: var(--superficie);
}
.ficha-contrato__topo { display: flex; justify-content: space-between; align-items: baseline; gap: var(--e-3); flex-wrap: wrap; }
.ficha-contrato__topo h3 { margin: 0; font-size: var(--txt-md); }
.ficha-contrato__campos { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 0 var(--e-4); margin-top: var(--e-3); }
.ficha-contrato__inteiro { grid-column: 1 / -1; }
.ficha-contrato__rodape { display: flex; gap: var(--e-3); align-items: center; flex-wrap: wrap; }
.serie { display: flex; align-items: flex-end; gap: 5px; height: 120px; border-bottom: var(--borda-fina) solid var(--borda-forte); }
.serie__coluna { flex: 1; display: flex; flex-direction: column; justify-content: flex-end; height: 100%; }
.serie__barra { border-radius: var(--r-sm) var(--r-sm) 0 0; background: var(--acento); }
.serie__barra--agendada { background: repeating-linear-gradient(45deg, var(--acento-borda) 0 3px, var(--acento-suave) 3px 6px); }
.serie__eixo { display: flex; gap: 5px; margin-top: var(--e-1); }
.serie__eixo > div { flex: 1; text-align: center; }
.fundo { position: fixed; inset: 0; background: rgba(15, 23, 42, .45); z-index: var(--z-modal); }
.gaveta {
  position: fixed; top: 0; right: 0; bottom: 0; width: min(980px, 100%);
  background: var(--fundo); border-left: var(--borda-fina) solid var(--borda);
  box-shadow: var(--sombra-2); z-index: var(--z-modal);
  display: flex; flex-direction: column;
}
.gaveta__topo {
  display: flex; justify-content: space-between; align-items: center; gap: var(--e-3);
  padding: var(--e-4) var(--e-5); background: var(--superficie); border-bottom: var(--borda-fina) solid var(--borda);
}
.gaveta__topo h2 { margin: 0; font-size: var(--txt-lg); }
.gaveta__acoes { display: flex; gap: var(--e-2); align-items: center; }
.gaveta__corpo { padding: var(--e-5); overflow-y: auto; flex: 1; }
</style>
