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
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'

import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GavetaFin from './GavetaFin.vue'
import GradeFin from './GradeFin.vue'
import { competenciaAnterior, deCentavos, din, isoCurto, n, porNome, textoDoErro } from './formatos.js'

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

/* ── selos e cartões ── */
const selos = computed(() => {
  const l = lote.value
  if (!l) return []
  const li = l.limites || {}, w = l.weso || {}, f = l.faturado || {}
  const s = [
    ['bi-ban', 'não emite boleto'],
    ['bi-ban', 'não escreve no Harmonit'],
    ['bi-broadcast', w.lido ? ('WESO de ' + (w.idade_h == null ? '?' : w.idade_h.toFixed(1)) + ' h') : 'WESO não consultada'],
    ['bi-arrow-repeat', f.lido ? ('espelho lido ' + (f.lido_em || '').slice(0, 10)) : 'espelho vazio'],
  ]
  if (li.harmonit_continua_faturando) s.push(['bi-exclamation-triangle', 'Harmonit ainda fatura'])
  return s
})

const cartoes = computed(() => {
  const l = lote.value
  if (!l) return []
  const t = l.totais, v = (l.variavel && l.variavel.totais) || {}
  return [
    ['Fixo de contrato', din(t.fixo), ((l.prefatura_totais || {}).clientes || 0) + ' clientes na competência' +
      (t.fixo == null ? ' · nenhum preço lançado na CAR' : '')],
    ['Variável de OS', din(t.variavel), v.os_a_gerar + ' OS em “Financeiro”, finalizadas, com item a cobrar'],
    ['Total a gerar', din(t.total), t.a_gerar + ' documentos · ' + t.lancamentos + ' linhas' +
      (l.vencimento ? ' · vence ' + l.vencimento : ' · sem vencimento escolhido')],
    ['Cobrado hoje no Harmonit', din(t.cobrado_hoje), 'a carteira que este lote substitui'],
  ]
})
/* 🚨 O CONTADOR É `com_achado`, NÃO `com_pendencia` (03/11: 481 de 481 acusam
   "sem preço na CAR" -- afogaria o achado de verdade). */
const alerta = computed(() => {
  const l = lote.value
  if (!l) return null
  const t = l.totais
  return {
    valor: t.com_achado,
    pe: (l.fora || []).filter((f) => f.motivo !== 'sem preço lançado na CAR').slice(0, 3)
      .map((f) => f.clientes + ' ' + f.motivo).join(' · ') || '—',
    semPreco: t.sem_preco,
  }
})

/* ── a grade dos documentos ── */
const documentos = computed(() => (lote.value && lote.value.documentos) || [])
const COLUNAS_DOCS = [
  { rotulo: 'Cliente', largura: '30%', forte: true, valor: (d) => String(d.nome || '').trim() },
  { rotulo: 'CNPJ/CPF', largura: '16%', num: true, valor: (d) => d.cnpj },
  { rotulo: 'Fixo', largura: '12%', num: true, valor: (d) => din(d.fixo) },
  { rotulo: 'Variável', largura: '12%', num: true, valor: (d) => din(d.variavel) },
  { rotulo: 'Total', largura: '12%', num: true, valor: (d) => din(d.total) },
  { rotulo: 'No lote', largura: '8%', valor: (d) => (marcados.value.has(d.cnpj) ? 'Sim' : (d.geravel ? 'Não' : '—')) },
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
  return { n: sel.length, soma: din(deCentavos(soma) || '0,00'), linhas: linhasSelecionadas.value.length,
           semValor: sel.length - comValor.length }
})
const podeFechar = computed(() => !!(linhasSelecionadas.value.length && lote.value && lote.value.vencimento))

function alternarMarca(cnpj) {
  const m = new Set(marcados.value)
  if (m.has(cnpj)) m.delete(cnpj); else m.add(cnpj)
  marcados.value = m
}
function marcarTodos(valor) {
  marcados.value = valor ? new Set(documentos.value.filter((d) => d.geravel).map((d) => d.cnpj)) : new Set()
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

/* ── a gaveta: documento, contrato, OS ou fechamento ── */
function abrirDocumento(d) {
  gaveta.value = { tipo: 'documento', titulo: String(d.nome || d.cnpj).trim(), sub: d.cnpj + ' · ' + (d.situacao || ''), d }
}
async function abrirContrato(termoId) {
  gaveta.value = { tipo: 'carregando', titulo: 'Contrato', sub: 'carregando…' }
  try {
    const d = await fpsl.get('car/termo/' + termoId + '?competencia=' + competencia.value)
    // 🚨 `contrato` VEM NULO quando o termo não tem placa cobrável no mês, e a
    // rota manda o porquê -- não desenhar um contrato vazio.
    if (!d.contrato) { gaveta.value = { tipo: 'porque', titulo: 'Contrato ' + termoId, sub: '', texto: d.porque_sem_linhas || '' }; return }
    const ct = d.contrato
    gaveta.value = { tipo: 'contrato', titulo: 'Contrato ' + (ct.numero || termoId),
                     sub: (ct.cliente && ct.cliente.nome) || d.cnpj || '', ct }
  } catch (e) {
    gaveta.value = { tipo: 'erro', titulo: 'Contrato', sub: '', texto: 'Não deu para abrir: ' + textoDoErro(e) }
  }
}
async function abrirOS(numero) {
  gaveta.value = { tipo: 'carregando', titulo: 'OS ' + numero, sub: 'carregando…' }
  try {
    const d = await fpsl.get('car/os/' + numero)
    gaveta.value = { tipo: 'os', titulo: 'OS ' + numero, sub: d.cliente || ('contatoId ' + n(d.cliente_id)), d }
  } catch (e) {
    gaveta.value = { tipo: 'erro', titulo: 'OS ' + numero, sub: '', texto: 'Não deu para abrir: ' + textoDoErro(e) }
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
  const t = l.totais
  const texto = 'Fechar a competência ' + l.competencia_extenso + '?\n\n' +
    t.a_gerar + ' documento(s) · ' + t.lancamentos + ' linha(s) · R$ ' + (t.total || '0,00') +
    '\nVencimento: ' + (l.vencimento || '(nenhum)') +
    '\n\nIsto NÃO emite boleto e NÃO escreve no Harmonit: grava a assinatura do lote.'
  if (!window.confirm(texto)) return
  fechando.value = true
  try {
    const d = await fpsl.post('car/gerar/fechar', { competencia: competencia.value, vencimento: vencimento.value,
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
    <header class="tela__cabecalho">
      <h1>Gerar contas a receber</h1>
      <AjudaDaTela>
        O lote da competência: o fixo dos contratos e o variável das OS em
        "Financeiro", por cliente. Fechar grava a assinatura do lote; não emite
        boleto e não escreve no Harmonit.
      </AjudaDaTela>
      <span class="ger__selos">
        <span v-for="s in selos" :key="s[1]" class="chip"><i class="bi" :class="s[0]" aria-hidden="true"></i>{{ s[1] }}</span>
      </span>
      <span class="ger__espaco"></span>
      <label class="ger__campo">Competência
        <input v-model="competencia" type="month" name="competencia" @change="carregar()" /></label>
      <label class="ger__campo">Vencimento
        <input v-model="vencimento" type="date" name="vencimento" @change="mudouVencimento" /></label>
      <button type="button" class="botao botao--contorno botao--pequeno" @click="exportar">
        <i class="bi bi-download" aria-hidden="true"></i> Exportar
      </button>
      <RouterLink class="botao botao--contorno botao--pequeno" to="/financeiro/contas-a-receber">Contas a Receber</RouterLink>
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
      @abrir="abrirDocumento"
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

    <div class="cartao ger__rodape">
      <div class="ger__conta">
        <template v-if="lote">
          <b>{{ rodape.n }}</b> selecionados · <b>{{ rodape.soma }}</b> · {{ rodape.linhas }} linha(s) de lançamento
          <span v-if="rodape.semValor" class="apagado"> · {{ rodape.semValor }} sem valor conhecido</span>
          <span v-if="!lote.vencimento" class="ger__falta"> · sem vencimento</span>
        </template>
        <template v-else>—</template>
        <div v-if="lote" class="ger__lote">
          <span v-for="c in cartoes" :key="c[0]">{{ c[0] }}: <b>{{ c[1] }}</b> ({{ c[2] }})</span>
          <span v-if="alerta" class="ger__lote-alerta">
            Exigem conferência: <b>{{ alerta.valor }}</b> ({{ alerta.pe }}<template v-if="alerta.semPreco">; {{ alerta.semPreco }} sem preço lançado na CAR</template>)
          </span>
        </div>
      </div>
      <div class="ger__acoes">
        <button type="button" class="botao botao--contorno" :disabled="!lote" @click="marcarSemPendencia">Marcar sem pendência</button>
        <button type="button" class="botao botao--contorno" :disabled="!lote" @click="marcarTodos(false)">Limpar seleção</button>
        <button type="button" class="botao botao--primario" :disabled="!podeFechar || fechando" @click="fecharLote">
          <i class="bi bi-lock" aria-hidden="true"></i> {{ fechando ? 'Fechando…' : 'Fechar competência' }}
        </button>
      </div>
    </div>

    <GavetaFin :aberta="!!gaveta" :titulo="gaveta ? gaveta.titulo : ''" :sub="gaveta ? gaveta.sub : ''" @fechar="gaveta = null">
      <template v-if="gaveta">
        <p v-if="gaveta.tipo === 'carregando'" class="apagado">Carregando…</p>
        <p v-else-if="gaveta.tipo === 'erro'" class="aviso aviso--erro">{{ gaveta.texto }}</p>
        <p v-else-if="gaveta.tipo === 'porque'" class="aviso aviso--atencao">{{ gaveta.texto }}</p>

        <!-- o documento do cliente: fixo e variável LADO A LADO, nunca somados -->
        <template v-else-if="gaveta.tipo === 'documento'">
          <div v-if="gaveta.d.geravel">
            <button type="button" class="botao" :class="marcados.has(gaveta.d.cnpj) ? 'botao--contorno' : 'botao--primario'"
                    @click="alternarMarca(gaveta.d.cnpj)">
              {{ marcados.has(gaveta.d.cnpj) ? 'Tirar do lote' : 'Incluir no lote' }}
            </button>
          </div>
          <p v-for="p in gaveta.d.pendencias" :key="p" class="aviso aviso--atencao">{{ p }}</p>
          <div class="ger__lado">
            <section class="cartao ger__rolo">
              <div class="ger__bloco-topo"><h3 class="ger__titulo">Fixo · mensalidade por contrato</h3><b class="ger__num">{{ din(gaveta.d.fixo) }}</b></div>
              <table v-if="(gaveta.d.fixo_linhas || []).length" class="tabela">
                <thead>
                  <tr><th>Contrato</th><th class="ger__num">Placas</th><th class="ger__num">Em uso</th><th>Preço</th>
                      <th class="ger__num">Valor</th><th class="ger__num">Cobrado hoje</th></tr>
                </thead>
                <tbody>
                  <tr v-for="c in gaveta.d.fixo_linhas" :key="c.termo_id">
                    <td>
                      <button type="button" class="ger__link" @click="abrirContrato(c.termo_id)">Contrato {{ c.numero || c.termo_id }}</button>
                      <div class="apagado pequeno">{{ c.assinado ? 'assinado' : 'sem assinatura' }}<template v-if="c.divergencia"> · {{ c.divergencia }}</template></div>
                    </td>
                    <td class="ger__num">{{ n(c.placas) }}</td>
                    <td class="ger__num">{{ n(c.em_uso) }}</td>
                    <td class="apagado">{{ c.fonte_do_valor || 'sem preço lançado' }}</td>
                    <td class="ger__num"><b>{{ din(c.valor) }}</b></td>
                    <td class="ger__num apagado">{{ din(c.cobrado_hoje) }}</td>
                  </tr>
                </tbody>
              </table>
              <p v-else class="apagado ger__nota">Nenhum contrato com placa cobrável nesta competência.</p>
            </section>
            <section class="cartao ger__rolo">
              <div class="ger__bloco-topo"><h3 class="ger__titulo">Variável · serviços de OS</h3><b class="ger__num">{{ din(gaveta.d.variavel) }}</b></div>
              <table v-if="(gaveta.d.variavel_linhas || []).length" class="tabela">
                <thead><tr><th>OS</th><th>Itens marcados para cobrar</th><th class="ger__num">Valor</th></tr></thead>
                <tbody>
                  <tr v-for="o in gaveta.d.variavel_linhas" :key="o.numero_os">
                    <td>
                      <button type="button" class="ger__link" @click="abrirOS(o.numero_os)">OS {{ o.numero_os }}</button>
                      <div class="apagado pequeno">{{ o.data_previsao || '—' }} · {{ o.status || '—' }}</div>
                    </td>
                    <td class="apagado">{{ (o.itens || []).map((i) => i.descricao).join(' · ') }}</td>
                    <td class="ger__num"><b>{{ din(o.total) }}</b></td>
                  </tr>
                </tbody>
              </table>
              <p v-else class="apagado ger__nota">Sem OS em “Financeiro” com item a cobrar nesta competência.</p>
            </section>
          </div>
        </template>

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
.ger__selos { display: flex; flex-wrap: wrap; gap: var(--e-1); }
.ger__selos .chip { gap: var(--e-1); }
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
.ger__nota { padding: var(--e-4); margin: 0; }
.ger__lado { display: grid; grid-template-columns: repeat(auto-fit, minmax(330px, 1fr)); gap: var(--e-3); }
.ger__bloco-topo { display: flex; justify-content: space-between; align-items: baseline; gap: var(--e-2); padding: var(--e-3) var(--e-4) 0; }
.ger__bloco-topo .ger__titulo { font-size: var(--txt-md); }
.ger__link {
  padding: 0;
  border: 0;
  background: none;
  color: var(--acento-texto);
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
.ger__falta { color: var(--aviso); }
/* 09/12: os números do lote, em texto no rodapé (saíram os cartões do topo). */
.ger__lote { display: flex; flex-wrap: wrap; gap: var(--e-1) var(--e-3); margin-top: var(--e-1); color: var(--texto-fraco); font-size: var(--txt-xs); }
.ger__lote-alerta { color: var(--aviso); }
.ger__acoes { display: flex; flex-wrap: wrap; gap: var(--e-2); }
</style>
