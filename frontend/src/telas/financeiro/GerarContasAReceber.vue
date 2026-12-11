<script setup>
/* ============================================================================
   CAR_1.2 — Gerar Contas a Receber. Migrada do FPSL
   (`contas_receber_gerar.html`) em 09/12/2026: mesmas rotas (`car/gerar*`,
   `car/termo`, `car/os`), pela passagem `/api/fpsl`, com as ações de lá
   (fechar competência, Recebido/Desfazer, exportar).

   🆕 09/12, decisão do dia: "Lançamentos do lote" e "Fechamentos desta
   competência" viraram GRADE (ordenar, filtrar, CSV), e os lançamentos NÃO
   param mais em 200 linhas ("mostrando 200 de N" saiu). "Ficaram fora" é um
   resumo curto e fica tabela simples.

   🚨 FECHAR É ESCRITA E PERGUNTA ANTES, com os números na pergunta. Não emite
   boleto e não escreve no Harmonit: grava a assinatura do lote.
   🚨 A TELA NÃO CONVERTE DINHEIRO: soma CENTAVOS INTEIROS (`total_centavos`,
   que o servidor manda) e formata. Sem separador de milhar no texto da casa.
   🚨 O VENCIMENTO MUDA AS LINHAS (é campo de cada lançamento) e quem as monta
   é o servidor: trocar a data recarrega, mantendo a seleção.
   🚨 O MÊS PADRÃO É O ANTERIOR: a competência do Harmonit não é o mês de
   vencimento (das 261 mensalidades baixadas em outubro, 233 eram de 09/2026).

   🆕 10/12 (C2, mockup 3 aprovado): "Abrir" leva ao CLIENTE ABERTO -- a
   mensalidade placa a placa e os serviços OS a OS, cada um com seleção e
   "todas", "faturar junto/separado", o lançamento novo na hora e a barra fixa
   (selecionar tudo · N de M · total · Salvar seleção · Fechar competência).
   O que fica desmarcado e o lançamento novo valem NO LOTE (o servidor aplica
   a mesma seleção no `/gerar`, no CSV e no fechamento).
   ============================================================================ */
import { computed, onMounted, reactive, ref } from 'vue'

import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GavetaFin from './GavetaFin.vue'
import GradeFin from './GradeFin.vue'
import PlacasSemCobranca from './PlacasSemCobranca.vue'
import { competenciaAnterior, dataBr, deCentavos, din, isoCurto, n, porNome, textoDoErro } from './formatos.js'

const competencia = ref(competenciaAnterior())
const vencimento = ref('')
const lote = ref(null)
const marcados = ref(new Set())
const carregando = ref(true)
const erroLote = ref('')
const fechamentos = ref([])
const carregandoFech = ref(true)
const msg = ref('')
const msgErro = ref(false)
const fechando = ref(false)
const gaveta = ref(null)             // { titulo, sub, tipo, ... }
const gradeLanc = ref(null)
const gradeFech = ref(null)

function aviso(texto, erro) { msg.value = texto; msgErro.value = !!erro }

async function carregar(manterSelecao) {
  carregando.value = true
  erroLote.value = ''
  const guardados = manterSelecao && marcados.value ? new Set(marcados.value) : null
  try {
    const p = new URLSearchParams({ competencia: competencia.value })
    if (vencimento.value) p.set('vencimento', vencimento.value)
    lote.value = await fpsl.get('car/gerar?' + p.toString())
    // A seleção nasce com os geráveis marcados. ⚠️ Não sobrevive à troca de
    // competência (lote errado em silêncio); à troca de vencimento, sim.
    marcados.value = guardados || new Set(lote.value.documentos.filter((d) => d.geravel).map((d) => d.cnpj))
  } catch (e) {
    erroLote.value = 'Não deu para carregar: ' + textoDoErro(e)
  } finally {
    carregando.value = false
  }
  // 08/12: os fechamentos (e o "Recebido") não dependem do lote do mês.
  carregarFechamentos()
}

async function carregarFechamentos() {
  carregandoFech.value = true
  try {
    const d = await fpsl.get('car/gerar/fechamentos?competencia=' + competencia.value)
    fechamentos.value = d.fechamentos || []
  } catch { /* o histórico é acessório: a tela não cai por ele */ } finally {
    carregandoFech.value = false
  }
}

function mudouVencimento() {
  if (lote.value && vencimento.value !== (lote.value.vencimento || '')) carregar(true)
}

/* 🔵 10/12, dele: sem os avisos de bastidor ("não emite boleto", "não escreve
   no Harmonit", "WESO de N h", "espelho lido", "Harmonit ainda fatura") e sem
   os comentários de totais do rodapé. O rodapé diz a seleção e a soma. */

/* ── a grade dos documentos ── */
const documentos = computed(() => (lote.value && lote.value.documentos) || [])
const COLUNAS_DOCS = [
  { rotulo: 'Cliente', largura: '30%', forte: true, valor: (d) => String(d.nome || '').trim() },
  { rotulo: 'CNPJ/CPF', largura: '16%', num: true, valor: (d) => d.cnpj },
  { rotulo: 'Fixo', largura: '12%', num: true, valor: (d) => din(d.fixo) },
  { rotulo: 'Variável', largura: '12%', num: true, valor: (d) => din(d.variavel) },
  { rotulo: 'Total', largura: '12%', num: true, valor: (d) => din(d.total) },
]
const FILTROS_DOCS = [
  { chave: 'situacao', rotulo: 'Situação', tipo: 'select',
    opcoes: (ls) => [...new Set(ls.map((d) => d.situacao).filter(Boolean))].sort().map((s) => [s, s]),
    testar: (d, v) => d.situacao === v },
  { chave: 'lote', rotulo: 'Lote', tipo: 'select', opcoes: [['sim', 'No lote'], ['nao', 'Fora do lote'], ['geravel', 'Geráveis']],
    testar: (d, v) => (v === 'geravel' ? !!d.geravel : (v === 'sim') === marcados.value.has(d.cnpj)) },
  { chave: 'variavel', rotulo: 'Variável', tipo: 'select', opcoes: [['sim', 'Com variável']], testar: (d) => !!d.variavel },
]
const ORDENS_DOCS = [
  { rotulo: 'Maior total', comparar: (a, b) => (b.total_centavos || 0) - (a.total_centavos || 0) },
  { rotulo: 'Cliente (A→Z)', comparar: (a, b) => porNome(a.nome, b.nome) },
]
const textoDoc = (d) => [d.nome, d.cnpj, ...(d.fixo_linhas || []).map((c) => c.numero),
  ...(d.variavel_linhas || []).map((o) => o.numero_os)].join(' ')

/* ── seleção e rodapé ── */
const selecionados = computed(() => documentos.value.filter((d) => marcados.value.has(d.cnpj) && d.geravel))
/* Só as linhas dos clientes selecionados: é a prévia do que o CSV e o
   fechamento vão levar. */
const linhasSelecionadas = computed(() => ((lote.value && lote.value.lancamentos) || [])
  .filter((l) => marcados.value.has(l.cnpj)))
const rodape = computed(() => {
  const sel = selecionados.value
  const comValor = sel.filter((d) => d.total_centavos != null)
  const soma = comValor.reduce((s, d) => s + d.total_centavos, 0)
  return { n: sel.length, soma: din(deCentavos(soma) || '0,00') }
})
/* 🚨 10/12: o "Fechar competência" estava MORTO -- o botão só habilitava com
   vencimento escolhido, e sem ele ficava cinza e calado (nenhum POST da tela
   chegou ao FPSL até hoje; o caminho pela ponte responde, medido). Agora ele
   habilita com a seleção, e sem vencimento PEDE o vencimento. */
const podeFechar = computed(() => !!(linhasSelecionadas.value.length && lote.value))
const campoVencimento = ref(null)

/* a seleção unitária e a de "todos" (das linhas filtradas) vêm da grade */
function marcarDoc(d, valor) {
  const m = new Set(marcados.value)
  if (valor) m.add(d.cnpj); else m.delete(d.cnpj)
  marcados.value = m
}
function marcarVarios(lista, valor) {
  const m = new Set(marcados.value)
  for (const d of lista) { if (valor) m.add(d.cnpj); else m.delete(d.cnpj) }
  marcados.value = m
}
function marcarSemPendencia() {
  marcados.value = new Set(documentos.value.filter((d) => d.geravel && !d.pendencias.length).map((d) => d.cnpj))
}

/* ── lançamentos do lote (grade, sem corte) ── */
const COLUNAS_LANC = [
  { rotulo: 'Cliente', largura: '24%', valor: (x) => x.cliente || x.cnpj },
  { rotulo: 'Descrição', largura: '32%', valor: (x) => x.descricao },
  { rotulo: 'Centro de custo', largura: '13%', valor: (x) => x.centro_custo },
  { rotulo: 'Categoria', largura: '11%', valor: (x) => x.categoria },
  { rotulo: 'Vencimento', largura: '10%', valor: (x) => x.vencimento || '' },
  { rotulo: 'Valor', largura: '10%', num: true, valor: (x) => din(x.valor) },
]
const FILTROS_LANC = [
  { chave: 'centro', rotulo: 'Centro de custo', tipo: 'select',
    opcoes: (ls) => [...new Set(ls.map((x) => x.centro_custo).filter(Boolean))].sort().map((s) => [s, s]),
    testar: (x, v) => x.centro_custo === v },
  { chave: 'categoria', rotulo: 'Categoria', tipo: 'select',
    opcoes: (ls) => [...new Set(ls.map((x) => x.categoria).filter(Boolean))].sort().map((s) => [s, s]),
    testar: (x, v) => x.categoria === v },
]
const ORDENS_LANC = [
  { rotulo: 'Cliente (A→Z)', comparar: (a, b) => porNome(a.cliente || a.cnpj, b.cliente || b.cnpj) },
  { rotulo: 'Maior valor', comparar: (a, b) => valorNum(b.valor) - valorNum(a.valor) },
]
/* só para ORDENAR (não soma nem mostra): o texto da casa "1080,00" */
function valorNum(v) { return typeof v === 'number' ? v : Number(String(v || '0').replace(/\./g, '').replace(',', '.')) || 0 }
const textoLanc = (x) => [x.cliente, x.cnpj, x.descricao, x.centro_custo, x.categoria].join(' ')

/* ── fechamentos desta competência (grade) ── */
const COLUNAS_FECH = [
  { rotulo: 'Quando', largura: '16%', valor: (x) => isoCurto(x.gerada_em) },
  { rotulo: 'Por', largura: '16%', valor: (x) => x.por },
  { rotulo: 'Clientes', largura: '9%', num: true, valor: (x) => n(x.clientes) },
  { rotulo: 'Linhas', largura: '9%', num: true, valor: (x) => n(x.lancamentos) },
  { rotulo: 'Total', largura: '13%', num: true, valor: (x) => din(x.total) },
  { rotulo: 'Vencimento', largura: '12%', valor: (x) => x.vencimento || '—' },
  { rotulo: 'Assinatura', largura: '14%', valor: (x) => (x.assinatura || '').slice(0, 12) + '…' },
]
const ORDENS_FECH = [
  { rotulo: 'Mais recente', comparar: (a, b) => String(b.gerada_em || '').localeCompare(String(a.gerada_em || '')) },
]
const textoFech = (x) => [x.por, x.vencimento, x.assinatura].join(' ')

/* ── 🆕 10/12 (C2): o cliente aberto ── */
const cliente = ref(null)            // a resposta de car/gerar-1012/cliente
const docAberto = ref(null)          // a linha da grade (pendências)
const abrindo = ref(false)
const desm = ref(new Set())          // chaves que NÃO faturam (estado da tela)
const modo = ref('junto')
const salvando = ref(false)
const lancando = ref(false)
const campoVencimentoCliente = ref(null)
const novo = reactive({ item: '', placa: '', quantidade: 1, valor: '', recorrencia: 'unica' })

function receberCliente(d, manterLocal) {
  cliente.value = d
  if (!manterLocal) {
    desm.value = new Set(itensDoCliente(d).filter((x) => x.faturavel && !x.faturar).map((x) => x.chave))
    modo.value = d.modo || 'junto'
  }
}
function itensDoCliente(d) {
  return d ? [...(d.mensalidade || []), ...(d.servicos || []), ...(d.lancamentos || [])] : []
}
async function abrirCliente(d) {
  docAberto.value = d
  abrindo.value = true
  cliente.value = null
  msg.value = ''
  try {
    const p = new URLSearchParams({ competencia: competencia.value, cnpj: d.cnpj })
    receberCliente(await fpsl.get('car/gerar-1012/cliente?' + p.toString()))
  } catch (e) {
    aviso('Não deu para abrir o cliente: ' + textoDoErro(e), true)
    docAberto.value = null
  } finally {
    abrindo.value = false
  }
}
/* os dois lados do mockup: mensalidade (+ lançamento mensal) e serviços (+ único) */
const ladoMensalidade = computed(() => cliente.value ? [
  ...cliente.value.mensalidade,
  ...cliente.value.lancamentos.filter((l) => l.recorrencia === 'mensal')] : [])
const ladoServicos = computed(() => cliente.value ? [
  ...cliente.value.servicos,
  ...cliente.value.lancamentos.filter((l) => l.recorrencia !== 'mensal')] : [])
const faturaveis = computed(() => itensDoCliente(cliente.value).filter((x) => x.faturavel))
const marcadosCliente = computed(() => faturaveis.value.filter((x) => !desm.value.has(x.chave)))
const somaCliente = computed(() => din(deCentavos(marcadosCliente.value.reduce((s, x) => s + (x.valor_centavos || 0), 0))))
const sujo = computed(() => {
  if (!cliente.value) return false
  const salvo = new Set(faturaveis.value.filter((x) => !x.faturar).map((x) => x.chave))
  return modo.value !== (cliente.value.modo || 'junto') || salvo.size !== desm.value.size ||
    [...salvo].some((k) => !desm.value.has(k))
})
const fatura = (x) => x.faturavel && !desm.value.has(x.chave)
function marcarItem(x, v) {
  const s = new Set(desm.value)
  if (v) s.delete(x.chave); else s.add(x.chave)
  desm.value = s
}
function marcarLista(lista, v) {
  const s = new Set(desm.value)
  for (const x of lista) if (x.faturavel) { if (v) s.delete(x.chave); else s.add(x.chave) }
  desm.value = s
}
const todosDe = (lista) => lista.some((x) => x.faturavel) && lista.filter((x) => x.faturavel).every(fatura)

async function salvarSelecao(calado) {
  salvando.value = true
  try {
    receberCliente(await fpsl.post('car/gerar-1012/selecao', {
      competencia: competencia.value, cnpj: cliente.value.cnpj, desmarcar: [...desm.value], modo: modo.value }))
    if (!calado) aviso('Seleção salva.', false)
    return true
  } catch (e) {
    aviso('Não deu para salvar a seleção: ' + textoDoErro(e), true)
    return false
  } finally {
    salvando.value = false
  }
}
async function adicionarLancamento() {
  if (!novo.item.trim() || !String(novo.valor).trim()) {
    aviso('Informe o item e o valor do lançamento.', true)
    return
  }
  lancando.value = true
  try {
    receberCliente(await fpsl.post('car/gerar-1012/lancamento', {
      competencia: competencia.value, cnpj: cliente.value.cnpj, item: novo.item, placa: novo.placa,
      quantidade: novo.quantidade, valor: novo.valor, recorrencia: novo.recorrencia }), true)
    Object.assign(novo, { item: '', placa: '', quantidade: 1, valor: '' })
    aviso('Lançamento adicionado.', false)
  } catch (e) {
    aviso('Não deu para adicionar: ' + textoDoErro(e), true)
  } finally {
    lancando.value = false
  }
}
async function removerLancamento(l) {
  if (!window.confirm('Tirar o lançamento "' + l.descricao + '" (' + din(l.valor) + ')?')) return
  try {
    receberCliente(await fpsl.post('car/gerar-1012/lancamento/' + l.id + '/anular',
      { competencia: competencia.value }), true)
    const s = new Set(desm.value); s.delete(l.chave); desm.value = s
  } catch (e) {
    aviso('Não deu para tirar: ' + textoDoErro(e), true)
  }
}
function voltarGeracao() {
  if (sujo.value && !window.confirm('A seleção deste cliente não foi salva. Voltar mesmo assim?')) return
  cliente.value = null
  docAberto.value = null
  gaveta.value = null
  msg.value = ''
  carregar(true)
}
/* Fechar a partir do cliente: salva o que mudou, refaz o lote e fecha. */
async function fecharDoCliente() {
  if (sujo.value && !(await salvarSelecao(true))) return
  await carregar(true)
  await fecharLote()
}

/* ── a gaveta: contrato, OS ou fechamento ── */
/* 🔵 10/12: contrato ou OS aberto do cliente guarda de onde veio (`de`): a
   gaveta mostra "Voltar" e devolve o cliente aberto. */
function origem() {
  const g = gaveta.value
  if (g && g.de) return g.de
  return cliente.value ? { tipo: 'cliente', titulo: String(cliente.value.nome || cliente.value.cnpj).trim() } : null
}
function voltarGaveta() {
  const de = gaveta.value && gaveta.value.de
  gaveta.value = de && de.tipo !== 'cliente' ? de : null
}
async function abrirContrato(termoId) {
  const de = origem()
  gaveta.value = { tipo: 'carregando', titulo: 'Contrato', sub: 'carregando…', de }
  try {
    const d = await fpsl.get('car/termo/' + termoId + '?competencia=' + competencia.value)
    // 🚨 `contrato` VEM NULO quando o termo não tem placa cobrável no mês, e a
    // rota manda o porquê -- não desenhar um contrato vazio.
    if (!d.contrato) { gaveta.value = { tipo: 'porque', titulo: 'Contrato ' + termoId, sub: '', texto: d.porque_sem_linhas || '', de }; return }
    const ct = d.contrato
    gaveta.value = { tipo: 'contrato', titulo: 'Contrato ' + (ct.numero || termoId),
                     sub: (ct.cliente && ct.cliente.nome) || d.cnpj || '', ct, de }
  } catch (e) {
    gaveta.value = { tipo: 'erro', titulo: 'Contrato', sub: '', texto: 'Não deu para abrir: ' + textoDoErro(e), de }
  }
}
async function abrirOS(numero) {
  const de = origem()
  gaveta.value = { tipo: 'carregando', titulo: 'OS ' + numero, sub: 'carregando…', de }
  try {
    const d = await fpsl.get('car/os/' + numero)
    gaveta.value = { tipo: 'os', titulo: 'OS ' + numero, sub: d.cliente || ('contatoId ' + n(d.cliente_id)), d, de }
  } catch (e) {
    gaveta.value = { tipo: 'erro', titulo: 'OS ' + numero, sub: '', texto: 'Não deu para abrir: ' + textoDoErro(e), de }
  }
}
/* 🆕 08/12, dele: o fechamento gerado permite marcar "Recebido" por cliente.
   Fechamento anterior a 08/12 não guardava os clientes: abre sem linhas. */
async function abrirFechamento(x) {
  try {
    mostrarFechamento(await fpsl.get('car/gerar/fechamento/' + x.id))
  } catch (e) { aviso('Não deu para abrir o fechamento: ' + textoDoErro(e), true) }
}
function mostrarFechamento(d) {
  gaveta.value = { tipo: 'fechamento', titulo: 'Fechamento de ' + d.competencia,
    sub: `${d.recebidos} recebido(s) · ${d.em_aberto} em aberto · total ${din(d.total)} · vencimento ${d.vencimento || '—'}`, d }
}
async function marcarRecebido(id, cnpj, recebido) {
  try {
    mostrarFechamento(await fpsl.post('car/gerar/fechamento/' + id + '/recebido', { cnpj, recebido }))
  } catch (e) { aviso('Não deu para marcar: ' + textoDoErro(e), true) }
}

/* ── exportar e fechar ── */
async function exportar() {
  const p = new URLSearchParams({ competencia: competencia.value })
  if (vencimento.value) p.set('vencimento', vencimento.value)
  if (marcados.value.size) p.set('cnpjs', [...marcados.value].join(','))
  try { await fpsl.baixar('car/gerar.csv?' + p.toString(), 'contas_a_receber_' + competencia.value + '.csv') } catch (e) {
    aviso('Não deu para exportar: ' + textoDoErro(e), true)
  }
}

async function fecharLote() {
  const l = lote.value
  const venc = vencimento.value || l.vencimento || ''
  if (!venc) {
    aviso('Escolha o vencimento para fechar a competência.', true)
    const campo = campoVencimentoCliente.value || campoVencimento.value
    if (campo) campo.focus()
    return
  }
  const texto = 'Fechar a competência ' + l.competencia_extenso + '?\n\n' +
    rodape.value.n + ' cliente(s) · ' + linhasSelecionadas.value.length + ' linha(s) · ' + rodape.value.soma +
    '\nVencimento: ' + venc
  if (!window.confirm(texto)) return
  fechando.value = true
  try {
    const d = await fpsl.post('car/gerar/fechar', { competencia: competencia.value, vencimento: venc,
                                                   cnpjs: [...marcados.value] })
    aviso('Competência fechada: ' + d.totais.lancamentos + ' linha(s), R$ ' + (d.totais.total || '0,00') +
          ' · assinatura ' + d.assinatura.slice(0, 12) + '…', false)
    carregarFechamentos()
  } catch (e) {
    aviso('Não deu para fechar: ' + textoDoErro(e), true)
  } finally {
    fechando.value = false
  }
}

onMounted(() => carregar())
</script>

<template>
  <div class="tela">
    <template v-if="!docAberto">
    <header class="tela__cabecalho">
      <h1>Gerar contas a receber</h1>
      <AjudaDaTela>
        O lote da competência: o fixo dos contratos e o variável das OS em
        "Financeiro", por cliente. Fechar grava a assinatura do lote.
      </AjudaDaTela>
      <span class="ger__espaco"></span>
      <label class="ger__campo">Competência
        <input v-model="competencia" type="month" name="competencia" @change="carregar()" /></label>
      <label class="ger__campo">Vencimento
        <input ref="campoVencimento" v-model="vencimento" type="date" name="vencimento" @change="mudouVencimento" /></label>
      <button type="button" class="botao botao--contorno botao--pequeno" @click="exportar">
        <i class="bi bi-download" aria-hidden="true"></i> Exportar
      </button>
      <RouterLink class="botao botao--contorno botao--pequeno" to="/financeiro/contas-a-receber">
        <i class="bi bi-arrow-left" aria-hidden="true"></i> Voltar para Contas a Receber
      </RouterLink>
    </header>

    <p v-if="msg" class="aviso" :class="msgErro ? 'aviso--erro' : 'aviso--ok'" role="status">{{ msg }}</p>

    <!-- 09/12, dele: "cards no topo com resumo não devem permanecer em nenhuma
         aba - o padrão é o cabeçalho e o grid". Os números do lote foram para
         o rodapé, junto do "Fechar competência", em texto. -->

    <GradeFin
      data-grade="documentos"
      :colunas="COLUNAS_DOCS"
      :linhas="documentos"
      :filtros="FILTROS_DOCS"
      :ordens="ORDENS_DOCS"
      :texto="textoDoc"
      placeholder="Cliente, CNPJ, contrato ou nº da OS"
      rotulo-total="clientes"
      :carregando="carregando"
      :erro="erroLote"
      selecionavel
      :marcado="(d) => marcados.has(d.cnpj)"
      :pode-marcar="(d) => !!d.geravel"
      @marcar="marcarDoc"
      @marcar-todos="marcarVarios"
      @abrir="abrirCliente"
    />

    <section class="cartao">
      <div class="cartao__corpo">
        <h2 class="ger__titulo">Ficaram fora</h2>
        <p v-if="!lote" class="apagado">Carregando…</p>
        <p v-else-if="!(lote.fora || []).length" class="apagado">Nada ficou fora deste lote.</p>
        <table v-else class="tabela">
          <thead><tr><th>Motivo</th><th class="ger__num">Quantos</th><th>Onde resolver</th></tr></thead>
          <tbody>
            <tr v-for="x in lote.fora" :key="x.motivo">
              <td>{{ x.motivo }} <span v-if="x.valor" class="apagado">(R$ {{ x.valor }})</span></td>
              <td class="ger__num">{{ x.clientes }}</td>
              <td class="apagado">{{ x.onde }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="ger__bloco">
      <h2 class="ger__titulo">Lançamentos do lote</h2>
      <GradeFin
        ref="gradeLanc"
        data-grade="lancamentos"
        sem-abrir
        :colunas="COLUNAS_LANC"
        :linhas="linhasSelecionadas"
        :filtros="FILTROS_LANC"
        :ordens="ORDENS_LANC"
        :texto="textoLanc"
        placeholder="Cliente, descrição, centro de custo"
        rotulo-total="linhas"
        :carregando="carregando"
      >
        <template #acoes>
          <button type="button" class="botao botao--contorno botao--pequeno"
                  @click="gradeLanc.exportar('lancamentos_do_lote_' + competencia)">
            <i class="bi bi-download" aria-hidden="true"></i> CSV
          </button>
        </template>
      </GradeFin>
    </section>

    <section class="ger__bloco">
      <h2 class="ger__titulo">Fechamentos desta competência</h2>
      <GradeFin
        ref="gradeFech"
        data-grade="fechamentos"
        :colunas="COLUNAS_FECH"
        :linhas="fechamentos"
        :ordens="ORDENS_FECH"
        :texto="textoFech"
        placeholder="Quem fechou, vencimento ou assinatura"
        rotulo-total="fechamentos"
        :carregando="carregandoFech"
        @abrir="abrirFechamento"
      >
        <template #acoes>
          <button type="button" class="botao botao--contorno botao--pequeno"
                  @click="gradeFech.exportar('fechamentos_' + competencia)">
            <i class="bi bi-download" aria-hidden="true"></i> CSV
          </button>
        </template>
      </GradeFin>
    </section>

    <!-- 🆕 09/12 (noite), a planilha é a lei (D25): o que ela cobra e o
         contrato não sustenta entra na cobrança e aparece AQUI, para conferir
         antes do "Fechar competência" -- sem barrar. -->
    <section v-if="lote && lote.so_na_planilha && lote.so_na_planilha.linhas"
             class="cartao ger__planilha" aria-label="Só na planilha: conferir antes de fechar">
      <p class="ger__planilha-titulo">
        <i class="bi bi-clipboard-check" aria-hidden="true"></i>
        Conferir antes de fechar: a planilha cobra <b>{{ lote.so_na_planilha.linhas }}</b> linha(s)
        (<b>R$ {{ lote.so_na_planilha.valor }}</b>, {{ lote.so_na_planilha.clientes }} cliente(s))
        que o contrato não sustenta.
      </p>
      <ul class="ger__planilha-motivos">
        <li v-for="(n, motivo) in lote.so_na_planilha.por_motivo" :key="motivo">{{ motivo }}: <b>{{ n }}</b></li>
      </ul>
    </section>

    <!-- 🆕 10/12: placas ativas sem cobrança (C6). -->
    <PlacasSemCobranca />

    <div class="cartao ger__rodape">
      <div class="ger__conta">
        <template v-if="lote"><b>{{ rodape.n }}</b> selecionados · <b>{{ rodape.soma }}</b></template>
        <template v-else>—</template>
      </div>
      <div class="ger__acoes">
        <button type="button" class="botao botao--contorno" :disabled="!lote" @click="marcarSemPendencia">Marcar sem pendência</button>
        <button type="button" class="botao botao--primario" :disabled="!podeFechar || fechando" @click="fecharLote">
          <i class="bi bi-lock" aria-hidden="true"></i> {{ fechando ? 'Fechando…' : 'Fechar competência' }}
        </button>
      </div>
    </div>
    </template>

    <!-- 🆕 10/12 (C2): o CLIENTE ABERTO (mockup 3) -->
    <template v-else>
      <div class="gcli__trilha">
        <button type="button" class="botao botao--contorno botao--pequeno" @click="voltarGeracao">
          <i class="bi bi-arrow-left" aria-hidden="true"></i> Voltar à geração
        </button>
        <span class="apagado">Gerar contas a receber › competência {{ dataBr(competencia) }}</span>
      </div>
      <p v-if="msg" class="aviso" :class="msgErro ? 'aviso--erro' : 'aviso--ok'" role="status">{{ msg }}</p>
      <p v-if="abrindo" class="apagado">Carregando…</p>
      <template v-if="cliente">
        <div class="gcli__topo">
          <div>
            <h1 class="gcli__nome">{{ String(cliente.nome || cliente.cnpj).trim() }}</h1>
            <span class="apagado mono">{{ cliente.cnpj }}</span>
            <span v-for="p in (docAberto.pendencias || [])" :key="p" class="chip chip--aviso gcli__pend">{{ p }}</span>
          </div>
          <fieldset class="gcli__modo">
            <legend class="gcli__modo-rotulo">Faturar</legend>
            <label class="gcli__opcao" :class="{ 'gcli__opcao--ativa': modo === 'junto' }">
              <input v-model="modo" type="radio" name="modo" value="junto" /> Junto (1 documento)</label>
            <label class="gcli__opcao" :class="{ 'gcli__opcao--ativa': modo === 'separado' }">
              <input v-model="modo" type="radio" name="modo" value="separado" /> Separado</label>
          </fieldset>
        </div>

        <div class="gcli__lados">
          <section class="cartao gcli__lado" data-lado="mensalidade" aria-label="Mensalidade">
            <div class="gcli__lado-topo">
              <h2 class="gcli__titulo">Mensalidade</h2>
              <label class="gcli__todas"><input type="checkbox" name="todasMensalidade" :checked="todosDe(ladoMensalidade)"
                     :disabled="!ladoMensalidade.some((x) => x.faturavel)"
                     @change="marcarLista(ladoMensalidade, $event.target.checked)" /> Todas</label>
            </div>
            <div class="gcli__rolo">
              <table class="tabela">
                <thead><tr><th>Faturar</th><th>Placa</th><th>Item</th><th>Contrato</th><th>Período</th><th class="ger__num">Valor</th></tr></thead>
                <tbody>
                  <tr v-for="x in ladoMensalidade" :key="x.chave">
                    <td>
                      <input v-if="x.faturavel" type="checkbox" name="faturar" :checked="fatura(x)"
                             :aria-label="'Faturar ' + (x.placa || x.descricao)" @change="marcarItem(x, $event.target.checked)" />
                    </td>
                    <th scope="row" class="mono">{{ x.placa || '—' }}</th>
                    <td>{{ x.id ? x.descricao : x.item }}</td>
                    <td>
                      <button v-if="x.termo_id" type="button" class="ger__link" @click="abrirContrato(x.termo_id)">{{ x.contrato }}</button>
                      <span v-else>{{ x.contrato || '—' }}</span>
                    </td>
                    <td>{{ dataBr(x.periodo || x.competencia || competencia) }}</td>
                    <td class="ger__num">
                      {{ din(x.valor) }}
                      <button v-if="x.id" type="button" class="botao botao--contorno botao--pequeno gcli__tirar"
                              :aria-label="'Tirar o lançamento ' + x.descricao" @click="removerLancamento(x)">Tirar</button>
                    </td>
                  </tr>
                  <tr v-if="!ladoMensalidade.length"><td colspan="6" class="apagado">Nenhuma placa nesta competência.</td></tr>
                </tbody>
              </table>
            </div>
          </section>

          <section class="cartao gcli__lado" data-lado="servicos" aria-label="Serviços">
            <div class="gcli__lado-topo">
              <h2 class="gcli__titulo">Serviços · OS finalizadas</h2>
              <label class="gcli__todas"><input type="checkbox" name="todosServicos" :checked="todosDe(ladoServicos)"
                     :disabled="!ladoServicos.some((x) => x.faturavel)"
                     @change="marcarLista(ladoServicos, $event.target.checked)" /> Todos</label>
            </div>
            <div class="gcli__rolo">
              <table class="tabela">
                <thead><tr><th>Faturar</th><th>OS</th><th>Item</th><th class="ger__num">Valor</th></tr></thead>
                <tbody>
                  <tr v-for="x in ladoServicos" :key="x.chave">
                    <td>
                      <input v-if="x.faturavel" type="checkbox" name="faturar" :checked="fatura(x)"
                             :aria-label="'Faturar ' + (x.numero_os ? 'OS ' + x.numero_os : x.descricao)"
                             @change="marcarItem(x, $event.target.checked)" />
                    </td>
                    <th scope="row">
                      <button v-if="x.numero_os" type="button" class="ger__link" @click="abrirOS(x.numero_os)">{{ x.numero_os }}</button>
                      <span v-else>—</span>
                    </th>
                    <td>{{ x.id ? x.descricao : (x.item || '—') }}</td>
                    <td class="ger__num">
                      {{ din(x.valor) }}
                      <button v-if="x.id" type="button" class="botao botao--contorno botao--pequeno gcli__tirar"
                              :aria-label="'Tirar o lançamento ' + x.descricao" @click="removerLancamento(x)">Tirar</button>
                    </td>
                  </tr>
                  <tr v-if="!ladoServicos.length"><td colspan="4" class="apagado">Nenhuma OS nesta competência.</td></tr>
                </tbody>
              </table>
            </div>
          </section>
        </div>

        <form class="cartao gcli__novo" @submit.prevent="adicionarLancamento">
          <strong class="gcli__novo-titulo">Novo lançamento</strong>
          <label class="gcli__campo gcli__campo--largo">Item
            <input v-model="novo.item" name="item" list="gcli-itens" maxlength="120" required /></label>
          <datalist id="gcli-itens">
            <option v-for="i in cliente.itens_sugeridos || []" :key="i" :value="i" />
          </datalist>
          <label class="gcli__campo">Placa
            <input v-model="novo.placa" name="placa" placeholder="opcional" maxlength="12" list="gcli-placas" /></label>
          <datalist id="gcli-placas">
            <option v-for="x in cliente.mensalidade.filter((m) => m.placa && m.placa !== '(em branco)')" :key="x.chave" :value="x.placa" />
          </datalist>
          <label class="gcli__campo gcli__campo--curto">Qtd.
            <input v-model.number="novo.quantidade" name="quantidade" type="number" min="1" max="9999" required /></label>
          <label class="gcli__campo">Valor
            <input v-model="novo.valor" name="valor" inputmode="decimal" placeholder="0,00" required /></label>
          <label class="gcli__campo">Recorrência
            <select v-model="novo.recorrencia" name="recorrencia">
              <option value="unica">Única</option>
              <option value="mensal">Mensal</option>
            </select></label>
          <button type="submit" class="botao botao--contorno" :disabled="lancando">{{ lancando ? 'Adicionando…' : 'Adicionar' }}</button>
        </form>

        <div class="cartao ger__rodape gcli__rodape">
          <label class="gcli__todas"><input type="checkbox" name="selecionarTudo" :checked="todosDe(faturaveis)"
                 :disabled="!faturaveis.length" @change="marcarLista(faturaveis, $event.target.checked)" /> Selecionar tudo</label>
          <span class="gcli__conta">{{ marcadosCliente.length }} de {{ faturaveis.length }} selecionados</span>
          <strong class="gcli__soma">{{ somaCliente }}</strong>
          <label class="ger__campo">Vencimento
            <input ref="campoVencimentoCliente" v-model="vencimento" type="date" name="vencimentoCliente" /></label>
          <div class="ger__acoes">
            <button type="button" class="botao botao--contorno" :disabled="salvando || !sujo" @click="salvarSelecao()">
              {{ salvando ? 'Salvando…' : 'Salvar seleção' }}</button>
            <button type="button" class="botao botao--primario" :disabled="fechando || salvando" @click="fecharDoCliente">
              <i class="bi bi-lock" aria-hidden="true"></i> {{ fechando ? 'Fechando…' : 'Fechar competência' }}
            </button>
          </div>
        </div>
      </template>
    </template>

    <GavetaFin :aberta="!!gaveta" :titulo="gaveta ? gaveta.titulo : ''" :sub="gaveta ? gaveta.sub : ''"
               :voltar="gaveta && gaveta.de ? gaveta.de.titulo : ''" @voltar="voltarGaveta" @fechar="gaveta = null">
      <template v-if="gaveta">
        <p v-if="gaveta.tipo === 'carregando'" class="apagado">Carregando…</p>
        <p v-else-if="gaveta.tipo === 'erro'" class="aviso aviso--erro">{{ gaveta.texto }}</p>
        <p v-else-if="gaveta.tipo === 'porque'" class="aviso aviso--atencao">{{ gaveta.texto }}</p>

        <template v-else-if="gaveta.tipo === 'contrato'">
          <div class="ger__cartoes">
            <div class="cartao ger__cartao"><div class="ger__rotulo">Placas no contrato</div><div class="ger__valor">{{ n(gaveta.ct.placas) }}</div></div>
            <div class="cartao ger__cartao"><div class="ger__rotulo">Em uso na WESO</div><div class="ger__valor">{{ n(gaveta.ct.em_uso) }}</div></div>
            <div class="cartao ger__cartao"><div class="ger__rotulo">Contratadas sem uso</div><div class="ger__valor">{{ n(gaveta.ct.contratadas_sem_uso) }}</div></div>
            <div class="cartao ger__cartao">
              <div class="ger__rotulo">Situação</div><div class="ger__medio">{{ gaveta.ct.situacao || '—' }}</div>
              <div class="apagado pequeno">{{ gaveta.ct.motivo || '' }}</div>
            </div>
          </div>
          <section v-if="(gaveta.ct.linhas || []).length" class="cartao ger__rolo">
            <table class="tabela">
              <thead><tr><th>Placa</th><th>No contrato</th><th>Na WESO</th><th class="ger__num">Valor</th><th>Preço</th></tr></thead>
              <tbody>
                <tr v-for="(l, i) in gaveta.ct.linhas" :key="i">
                  <td class="mono">{{ l.placa }}</td>
                  <td><span class="chip" :class="l.situacao === 'ATIVA' ? 'chip--ok' : 'chip--aviso'">{{ l.situacao || '—' }}</span></td>
                  <td class="apagado">{{ l.situacao_weso || (l.em_uso_weso === null ? 'não consultada' : 'fora da WESO') }}</td>
                  <td class="ger__num">{{ din(l.valor) }}</td>
                  <td class="apagado">{{ l.fonte_do_valor || l.motivo || '—' }}</td>
                </tr>
              </tbody>
            </table>
          </section>
          <p v-else class="apagado">Nenhuma placa cobrável nesta competência.</p>
        </template>

        <template v-else-if="gaveta.tipo === 'os'">
          <div class="ger__cartoes">
            <div class="cartao ger__cartao"><div class="ger__rotulo">Status</div><div class="ger__medio">{{ gaveta.d.status || '—' }}</div></div>
            <div class="cartao ger__cartao"><div class="ger__rotulo">Data de previsão</div><div class="ger__medio">{{ gaveta.d.data_previsao || '—' }}</div></div>
            <div class="cartao ger__cartao"><div class="ger__rotulo">Competência</div><div class="ger__medio">{{ gaveta.d.competencia || '—' }}</div></div>
            <div class="cartao ger__cartao">
              <div class="ger__rotulo">Entra no documento</div><div class="ger__valor">{{ din(gaveta.d.total) }}</div>
              <div class="apagado pequeno">{{ gaveta.d.porque }}</div>
            </div>
          </div>
          <h3 class="ger__titulo">Itens da OS</h3>
          <section class="cartao ger__rolo">
            <table class="tabela">
              <thead><tr><th>Item</th><th class="ger__num">Qtd.</th><th>Cobrar</th><th class="ger__num">Valor</th></tr></thead>
              <tbody>
                <tr v-for="(i, k) in gaveta.d.itens_todos || []" :key="k" :class="{ 'ger__sem-cobrar': !i.cobrar }">
                  <td>{{ i.descricao || '—' }} <span v-if="i.comodato" class="chip chip--acento">comodato</span></td>
                  <td class="ger__num">{{ n(i.quantidade) }}</td>
                  <td><span class="chip" :class="i.cobrar ? 'chip--ok' : 'chip--erro'">{{ i.cobrar ? 'sim' : 'não' }}</span></td>
                  <td class="ger__num">{{ din(i.valor_total) }}</td>
                </tr>
              </tbody>
            </table>
          </section>
          <template v-if="(gaveta.d.lancamentos_no_harmonit || []).length">
            <h3 class="ger__titulo">Já lançada no Harmonit</h3>
            <section class="cartao ger__rolo">
              <table class="tabela">
                <thead><tr><th>Lançamento</th><th>Estado</th><th>Vencimento</th><th class="ger__num">Valor</th></tr></thead>
                <tbody>
                  <tr v-for="(l, k) in gaveta.d.lancamentos_no_harmonit" :key="k">
                    <td class="mono">{{ n(l.lancamento_id) }}</td><td>{{ l.estado }}</td>
                    <td class="apagado">{{ l.vencimento || '—' }}</td><td class="ger__num">{{ din(l.valor) }}</td>
                  </tr>
                </tbody>
              </table>
            </section>
          </template>
        </template>

        <template v-else-if="gaveta.tipo === 'fechamento'">
          <section v-if="(gaveta.d.clientes || []).length" class="cartao ger__rolo">
            <table class="tabela">
              <thead><tr><th>Cliente</th><th class="ger__num">Linhas</th><th class="ger__num">Total</th><th>Situação</th><th></th></tr></thead>
              <tbody>
                <tr v-for="c in gaveta.d.clientes" :key="c.cnpj">
                  <td><strong>{{ c.cliente || '—' }}</strong><div class="apagado pequeno mono">{{ c.cnpj }}</div></td>
                  <td class="ger__num">{{ n(c.lancamentos) }}</td>
                  <td class="ger__num">{{ din(c.total) }}</td>
                  <td>
                    <template v-if="c.recebido_em">
                      <span class="chip chip--ok">Recebido</span>
                      <div class="apagado pequeno">{{ isoCurto(c.recebido_em) }} · {{ c.recebido_por || '' }}</div>
                    </template>
                    <span v-else class="chip chip--aviso">Em aberto</span>
                  </td>
                  <td>
                    <button type="button" class="botao botao--contorno botao--pequeno"
                            @click="marcarRecebido(gaveta.d.id, c.cnpj, !c.recebido_em)">{{ c.recebido_em ? 'Desfazer' : 'Recebido' }}</button>
                  </td>
                </tr>
              </tbody>
            </table>
          </section>
          <p v-else class="apagado">Este fechamento não guardou os clientes.</p>
        </template>
      </template>
    </GavetaFin>
  </div>
</template>

<style scoped>
.tela { display: flex; flex-direction: column; gap: var(--e-4); padding-bottom: var(--e-8); }
.tela__cabecalho { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.ger__espaco { flex: 1; }
.ger__campo { display: flex; align-items: center; gap: var(--e-2); font-size: var(--txt-sm); color: var(--texto-fraco); }
.ger__campo input {
  min-height: var(--altura-toque);
  padding: var(--e-1) var(--e-2);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md);
  background: var(--superficie);
  color: var(--texto);
  font-size: var(--txt-campo);
}
.ger__cartoes { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: var(--e-3); }
.ger__cartao { padding: var(--e-4); display: flex; flex-direction: column; gap: var(--e-1); }
.ger__rotulo { font-size: var(--txt-xs); font-weight: var(--peso-forte); text-transform: uppercase; letter-spacing: .03em; color: var(--texto-fraco); }
.ger__valor { font-size: var(--txt-2xl); font-weight: var(--peso-forte); font-variant-numeric: tabular-nums; }
.ger__medio { font-size: var(--txt-md); font-weight: var(--peso-forte); }
.ger__titulo { margin: 0 0 var(--e-3); font-size: var(--txt-lg); }
.ger__bloco { display: flex; flex-direction: column; }
.ger__num { text-align: right; font-variant-numeric: tabular-nums; }
.ger__rolo { overflow-x: auto; }
.ger__link {
  padding: 0;
  border: 0;
  background: none;
  color: var(--acento);
  font-weight: var(--peso-forte);
  text-decoration: underline;
  cursor: pointer;
}
.ger__sem-cobrar td { color: var(--texto-fraco); }
/* 🆕 09/12 (noite): o bloco "só na planilha" (conferir antes de fechar). */
.ger__planilha {
  padding: var(--e-3) var(--e-4); margin-bottom: var(--e-3);
  border-color: var(--aviso-borda); background: var(--aviso-suave);
}
.ger__planilha-titulo { margin: 0 0 var(--e-2); display: flex; flex-wrap: wrap; gap: var(--e-1); align-items: baseline; }
.ger__planilha-motivos {
  margin: 0; padding-left: var(--e-5); display: flex; flex-wrap: wrap; gap: var(--e-1) var(--e-5);
  font-size: var(--txt-sm);
}

.ger__rodape {
  position: sticky;
  bottom: 0;
  z-index: var(--z-flutuante);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--e-3);
  padding: var(--e-3) var(--e-4);
  box-shadow: var(--sombra-2);
}
.ger__conta { font-size: var(--txt-sm); }
.ger__acoes { display: flex; flex-wrap: wrap; gap: var(--e-2); }

/* 🆕 10/12 (C2): o cliente aberto (mockup 3) */
.gcli__trilha { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-3); font-size: var(--txt-sm); }
.gcli__topo { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: var(--e-3); }
.gcli__nome { margin: 0 0 var(--e-1); font-size: var(--txt-xl); overflow-wrap: anywhere; }
.gcli__pend { margin-left: var(--e-2); }
.gcli__modo { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); margin: 0; padding: 0; border: 0; }
.gcli__modo-rotulo { float: left; margin-right: var(--e-2); padding: 0; color: var(--texto-fraco); font-size: var(--txt-sm); }
.gcli__opcao {
  display: flex; align-items: center; gap: var(--e-2);
  min-height: var(--altura-toque); padding: 0 var(--e-3);
  border: var(--borda-fina) solid var(--borda); border-radius: var(--r-md);
  background: var(--superficie); cursor: pointer;
}
.gcli__opcao--ativa { border-color: var(--acento); background: var(--acento-suave); color: var(--acento); font-weight: var(--peso-forte); }
.gcli__lados { display: flex; flex-wrap: wrap; align-items: flex-start; gap: var(--e-4); }
.gcli__lado { flex: 3 1 520px; min-width: 0; overflow: clip; }
.gcli__lado[data-lado="servicos"] { flex: 2 1 360px; }
.gcli__lado-topo {
  display: flex; justify-content: space-between; align-items: center; gap: var(--e-2);
  padding: var(--e-3) var(--e-4); border-bottom: var(--borda-fina) solid var(--borda);
}
.gcli__titulo { margin: 0; font-size: var(--txt-md); }
.gcli__todas { display: flex; align-items: center; gap: var(--e-2); font-size: var(--txt-sm); cursor: pointer; }
.gcli__rolo { max-height: 420px; overflow: auto; }
.gcli__tirar { margin-left: var(--e-2); }
.gcli__novo {
  display: flex; flex-wrap: wrap; align-items: flex-end; gap: var(--e-3);
  padding: var(--e-4); border-style: dashed; border-color: var(--acento-borda);
}
.gcli__novo-titulo { width: 100%; font-size: var(--txt-md); }
.gcli__campo {
  display: flex; flex-direction: column; gap: var(--e-1); flex: 1 1 130px;
  font-size: var(--txt-xs); color: var(--texto-fraco);
}
.gcli__campo--largo { flex: 2 1 240px; }
.gcli__campo--curto { flex: 0 1 90px; }
.gcli__campo input, .gcli__campo select {
  min-height: var(--altura-toque); padding: 0 var(--e-2);
  border: var(--borda-fina) solid var(--borda); border-radius: var(--r-md);
  background: var(--superficie); color: var(--texto); font-size: var(--txt-campo);
}
.gcli__rodape { justify-content: flex-start; }
.gcli__conta { font-size: var(--txt-sm); color: var(--texto-fraco); }
.gcli__soma { margin-left: auto; font-size: var(--txt-lg); font-variant-numeric: tabular-nums; }
</style>
