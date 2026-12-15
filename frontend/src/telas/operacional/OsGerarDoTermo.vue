<script setup>
/* ============================================================================
   OPE_1.1 › Gerar do termo. 14/12/2026. É a aba OPERAÇÕES do FPSL atual
   (`frontend/operacoes.html`), trazida para cá: as mesmas etapas, a mesma
   trava de ordem (seção trancada não abre), o círculo numerado com a cor do
   ESTADO (cinza trancada, azul aqui, verde pronta), cada etapa resolvida
   recolhida numa linha com o valor, e o rodapé Voltar · "Etapa N de 5" · o que
   falta · Avançar.

   🔵 Dele, 14/12: "igual é hoje no FPSL, mesma lógica de etapas, avanços de
   tela, sem tirar nem pôr"; a etapa NOVA é a 4, "Itens por placa": cada placa
   numa linha com os acessórios já marcados pela quantidade do termo (4 placas
   e 3 bloqueios = as 3 primeiras), com ajuste à mão -- "é só bater a conta".
   O cliente é conferido na base interna; a OS nasce interna; a escrita na WESO
   tem interruptor e está desligada.
   🚨 Regra nenhuma mora aqui: quem lê o termo, aloca e monta as OS é o FPSL
   interno (`operacoes/rotas.py`, cópia das regras da Operações).
   ============================================================================ */
import { computed, onMounted, reactive, ref } from 'vue'

import { interno } from '../../api/fpslInterno.js'
import { txt } from './osUtil.js'

const emit = defineEmits(['gerou', 'abrir'])
const TOTAL = 5
const NOMES = ['Documento', 'Cliente', 'Placas', 'Itens por placa', 'Ordens de serviço']
const TIPOS_VEICULO = [['carro', 'Carro'], ['moto', 'Moto'], ['caminhao', 'Caminhão'], ['outro', 'Outro']]
const ROTULO_PLACA = { criado: ['criada', 'verde'], ja_existia: ['já existia', 'azul'], nao_encontrada: ['não encontrada', 'vermelho'], falhou: ['falhou', 'vermelho'] }

const perfis = ref([]); const escritaWeso = ref(false)
const perfilId = ref('')
const etapa = ref(1)
const msg = reactive({ 1: '', 2: '', 3: '', 4: '', 5: '' })
const ocupado = ref(false)

const extraido = ref(null); const nomeArquivo = ref('')
const relacionado = ref('')
const docDigitado = ref('')
const cliente = ref(null)             // resposta de /cliente, ou o cliente escolhido na busca
const linhas = ref([])                // as placas da etapa 3
const placaNova = ref(''); const placasDoCliente = ref([])
const aloc = ref(null); const marcas = reactive({})      // etapa 4: indice do item -> [índices de placa]
const os5 = reactive({ servico: null, prioridade: 382, problema: '', observacao: '', valorRess: '0,01', motivoZero: '', confirmaDup: false, soOperacionais: false })
const listas = reactive({ prioridades: [], problemas: [], modelos: [] })
const previa = ref(null); const resultado = ref(null)
const modal = reactive({ qual: '', q: '', itens: [] })

const perfil = computed(() => perfis.value.find((p) => p.id === perfilId.value) || {})
const semPlacas = computed(() => !!perfil.value.venda)
const doc = computed(() => (cliente.value && cliente.value.documento) || '')
const linhasReais = computed(() => linhas.value.filter((l) => !l.entrada))

function zerar(manterPerfil = false) {
  if (!manterPerfil) perfilId.value = (perfis.value[0] || {}).id || ''      // como na Operações: o 1º tipo já vem escolhido, e o campo do PDF aparece de cara
  Object.assign(msg, { 1: '', 2: '', 3: '', 4: '', 5: '' })
  extraido.value = null; nomeArquivo.value = ''; relacionado.value = ''; docDigitado.value = ''; cliente.value = null; linhas.value = []
  placaNova.value = ''; placasDoCliente.value = []; aloc.value = null; for (const k of Object.keys(marcas)) delete marcas[k]
  Object.assign(os5, { servico: null, prioridade: 382, problema: '', observacao: '', valorRess: '0,01', motivoZero: '', confirmaDup: false, soOperacionais: false })
  previa.value = null; resultado.value = null; etapa.value = 1
}
function aoTrocarPerfil() { const id = perfilId.value; zerar(true); perfilId.value = id }

/* ------------------------- as travas de cada etapa ------------------------- */
const placaFalhou = (s) => s === 'nao_encontrada' || s === 'falhou'
const contaDe = (i) => (marcas[i.indice] || []).length
function falta(n) {
  const p = perfil.value
  if (n === 1) {
    if (!perfilId.value) return 'escolha o tipo'
    if (p.sem_termo) return ''
    if (!extraido.value) return 'suba o PDF do termo'
    if (!semPlacas.value && !(extraido.value.itens || []).length) return 'o termo não trouxe placa'
    return ''
  }
  if (n === 2) {
    if (!cliente.value) return 'confira o cliente'
    if (cliente.value.situacao !== 'ok') return 'cliente não está na base interna'
    return ''
  }
  if (n === 3) {
    if (semPlacas.value) return ''
    if (!linhas.value.length) return 'informe ao menos uma placa'
    const sem = linhas.value.filter((l) => !l.situacao).length
    if (sem) return `${sem} placa(s) pendentes`
    const ruins = linhas.value.filter((l) => placaFalhou(l.situacao)).length
    if (ruins) return `${ruins} placa(s) com falha`
    return ''
  }
  if (n === 4) {
    if (semPlacas.value) return ''
    if (!aloc.value) return 'confira os itens por placa'
    const f = aloc.value.itens.find((i) => !i.todas && contaDe(i) !== i.esperado)
    return f ? `${f.descricao}: ${contaDe(f)} de ${f.esperado}` : ''
  }
  if (n === 5) return resultado.value ? '' : 'gerar as OS'
  return ''
}
function resumoDa(n) {
  const p = perfil.value
  if (n === 1) return p.label ? p.label + (extraido.value && extraido.value.termo ? ` · termo ${extraido.value.termo}` : '') : ''
  if (n === 2) return cliente.value && cliente.value.interno ? `${cliente.value.interno.nome} · cód. ${cliente.value.interno.codigo}` : ''
  if (n === 3) {
    if (!linhas.value.length) return ''
    const feitas = linhas.value.filter((l) => l.situacao && !placaFalhou(l.situacao)).length
    const ruins = linhas.value.filter((l) => placaFalhou(l.situacao)).length
    return `${feitas} de ${linhas.value.length}` + (ruins ? ` · ${ruins} com falha` : '')
  }
  if (n === 4) return aloc.value ? (falta(4) ? 'falta bater a conta' : `${aloc.value.itens.length} item(ns) em ${aloc.value.placas.length} placa(s)`) : ''
  if (n === 5) return previa.value ? `${(previa.value.operacoes || []).length} OS` : ''
  return ''
}
const alcancavel = (n) => Array.from({ length: n - 1 }, (_, k) => k + 1).every((k) => !falta(k))
const estado = (n) => ({ 'op__secao--aberta': n === etapa.value, 'op__secao--pronta': !falta(n) && n !== etapa.value, 'op__secao--trancada': !alcancavel(n) && n !== etapa.value })
const glifo = (n) => (!falta(n) && n !== etapa.value ? '✓' : String(n))

async function irPara(n) {
  if (n < 1 || n > TOTAL || n === etapa.value) return
  if (n > etapa.value && !alcancavel(n)) return
  etapa.value = n
  if (n === 2 && !cliente.value) await conferirCliente()
  if (n === 3 && perfil.value.sem_termo && cliente.value && !placasDoCliente.value.length) await carregarPlacasDoCliente()
  if (n === 4 && !semPlacas.value) await carregarAlocacao()
  if (n === 5) await prepararEtapa5()
}

/* ----------------------------- etapa 1: documento ----------------------------- */
async function aoEscolher(ev) {
  const arq = ev.target.files && ev.target.files[0]
  ev.target.value = ''
  if (!arq) return
  msg[1] = ''; ocupado.value = true
  const fd = new FormData(); fd.append('arquivo', arq)
  try {
    const d = await interno.enviar('operacoes/extrair?perfil=' + encodeURIComponent(perfilId.value), fd)
    const id = perfilId.value; zerar(true); perfilId.value = id
    extraido.value = d; nomeArquivo.value = arq.name
    linhas.value = []
    for (const [n, it] of (d.itens || []).entries()) {
      linhas.value.push({ id: n, veiculo: it.veiculo, placa: it.placa_gravada || it.placa, tipo_veiculo: 'carro', situacao: '', novo_contrato: it.novo_contrato || null, modelo_escolhido: null })
      if (it.placa_entrada) linhas.value.push({ id: `${n}e`, entrada: true, origem: n, veiculo: it.veiculo_entrada, placa: it.placa_entrada_gravada || it.placa_entrada, tipo_veiculo: 'carro', situacao: '' })
    }
    if (d.produto) os5.servico = { id: d.produto.id, descricao: `${d.produto.codigo} · ${d.produto.descricao}` }
  } catch (e) { msg[1] = txt(e) } finally { ocupado.value = false }
}
function aoSoltar(ev) { const arq = ev.dataTransfer && ev.dataTransfer.files[0]; if (arq) aoEscolher({ target: { files: [arq], value: '' } }) }
const leitura = computed(() => {
  const d = extraido.value
  if (!d) return ''
  if (d.sem_placas) return [`venda ${d.termo || '—'}`, d.data, d.cliente_documento ? `doc ${d.cliente_documento}` : '', d.item ? `${d.item.quantidade || ''} ${d.item.descricao || ''}`.trim() : ''].filter(Boolean).join(' · ')
  const r = d.resumo || {}
  const partes = [`termo ${d.termo || '—'}`, `${r.veiculos} veículo(s)`]
  if (r.nao_convencionais) partes.push(`${r.nao_convencionais} sem placa convencional`)
  if (r.sem_descricao) partes.push(`${r.sem_descricao} sem descrição`)
  partes.push(`${(d.itens_contrato || []).length} itens de contrato`)
  if (d.termo_relacionado) partes.push(`contrato do outro lado ${d.termo_relacionado}`)
  if (d.taxa_local_diferente || d.taxa_mesmo_local) partes.push(`taxa: mesmo local ${d.taxa_mesmo_local || '—'} · local diferente ${d.taxa_local_diferente || '—'}`)
  return partes.join(' · ')
})

/* ------------------------------ etapa 2: cliente ------------------------------ */
async function conferirCliente(documento) {
  const d = documento || (extraido.value && (extraido.value.documento || extraido.value.cliente_documento)) || ''
  if (!d) return
  msg[2] = ''; ocupado.value = true
  try { cliente.value = await interno.get('operacoes/cliente?documento=' + encodeURIComponent(d)) } catch (e) { msg[2] = txt(e) } finally { ocupado.value = false }
}
function usarDocDigitado() { if (docDigitado.value.trim()) conferirCliente(docDigitado.value.trim()) }
function abrirModal(qual) { Object.assign(modal, { qual, q: '', itens: [] }); if (qual === 'servico') buscarNoModal() }
async function buscarNoModal() {
  try {
    if (modal.qual === 'cliente') { if (modal.q.trim().length >= 3) modal.itens = (await interno.get('operacoes/clientes/buscar?q=' + encodeURIComponent(modal.q.trim()))).clientes }
    else modal.itens = (await interno.get('operacoes/servicos/buscar?q=' + encodeURIComponent(modal.q.trim()))).servicos
  } catch (e) { msg[etapa.value] = txt(e) }
}
async function escolherNoModal(x) {
  if (modal.qual === 'cliente') { modal.qual = ''; await conferirCliente(x.documento); placasDoCliente.value = []; aloc.value = null; previa.value = null }
  else { os5.servico = { id: x.id, descricao: `${x.codigo} · ${x.descricao}` }; modal.qual = ''; previa.value = null }
}

/* ------------------------------- etapa 3: placas ------------------------------- */
const cria = computed(() => perfil.value.etapa_placas === 'cria')
const gravada = (l) => !!l.situacao && !placaFalhou(l.situacao)
async function carregarPlacasDoCliente() {
  try { placasDoCliente.value = (await interno.get('operacoes/placas/do-cliente?documento=' + encodeURIComponent(doc.value))).placas } catch (e) { msg[3] = txt(e) }
}
function adicionarPlaca() {
  const p = placasDoCliente.value.find((x) => x.placa === placaNova.value)
  if (!p || linhas.value.some((l) => l.placa === p.placa)) return
  linhas.value.push({ id: Date.now(), veiculo: p.veiculo, placa: p.placa, tipo_veiculo: 'carro', situacao: '', modelo_escolhido: null }); placaNova.value = ''
}
function removerPlaca(l) { linhas.value = linhas.value.filter((x) => x !== l) }
function inverter(l) { [l.veiculo, l.placa] = [l.placa, l.veiculo] }
async function processarPlacas() {
  msg[3] = ''; ocupado.value = true; aloc.value = null; previa.value = null
  try {
    for (const l of linhas.value) {
      if (gravada(l)) continue
      try {
        const r = await interno.post('operacoes/placas/uma', { perfil: perfilId.value, documento: doc.value, termo: extraido.value ? extraido.value.termo : null,
          lote: extraido.value ? extraido.value.lote : null, placa: l.placa, veiculo: l.veiculo, tipo_veiculo: l.tipo_veiculo, entrada: !!l.entrada })
        l.situacao = r.situacao; l.placa = r.placa_gravada; l.outro = r.em_outro_cliente
      } catch (e) { l.situacao = 'falhou'; l.erro = txt(e) }
    }
  } finally { ocupado.value = false }
}
const progresso = computed(() => linhas.value.length ? `${linhas.value.filter(gravada).length} de ${linhas.value.length}` : '')

/* --------------------------- etapa 4: itens por placa --------------------------- */
function corpo(confirmar = false) {
  const d = extraido.value
  const base = {
    perfil: perfilId.value, cliente_id: cliente.value && cliente.value.interno ? cliente.value.interno.id : 0, lote: d ? d.lote : null, termo: d && d.termo ? String(d.termo) : '',
    termo_relacionado: String((d && d.termo_relacionado) || relacionado.value || '').replace(/\D/g, ''), observacao: os5.observacao,
    valor_ressarcimento: perfil.value.ressarcimento ? Number(String(os5.valorRess).replace(/\./g, '').replace(',', '.')) || 0 : null, motivo_financeira_zero: os5.motivoZero,
    problema_id: os5.problema ? Number(os5.problema) : null, produto_servico_id: (os5.servico && os5.servico.id) || 0, prioridade_id: Number(os5.prioridade) || 382,
    placas: linhasReais.value.map((l) => {
      const par = linhas.value.find((x) => x.entrada && x.origem === l.id)
      return { placa: l.placa, veiculo: l.veiculo, placa_entrada: par ? par.placa : null, veiculo_entrada: par ? par.veiculo : '', modelo_escolhido: l.modelo_escolhido || null,
        novo_contrato: l.novo_contrato || null, tipo_veiculo: cria.value ? (l.tipo_veiculo || null) : null }
    }),
    itens: ((d && d.itens_contrato) || []).map((i) => ({ descricao: i.descricao, quantidade: i.quantidade, valor_unitario: i.valor_unitario, comodato_ou_aquisicao: i.comodato_ou_aquisicao })),
  }
  if (aloc.value && aloc.value.itens.length) base.alocacao = Object.fromEntries(aloc.value.itens.filter((i) => !i.todas).map((i) => [String(i.indice), (marcas[i.indice] || []).slice().sort((a, b) => a - b)]))
  if (confirmar) Object.assign(base, { confirmar: true, confirmar_duplicado: os5.confirmaDup, so_operacionais: os5.soOperacionais })
  return base
}
async function carregarAlocacao() {
  if (aloc.value) return
  msg[4] = ''; ocupado.value = true
  try {
    const c = corpo(); delete c.alocacao
    if (!c.produto_servico_id) c.produto_servico_id = ((perfil.value.servicos || [])[0] || {}).id || 1      // a distribuição não depende do serviço do cabeçalho
    const r = await interno.post('operacoes/alocacao', c)
    for (const k of Object.keys(marcas)) delete marcas[k]
    for (const i of r.itens) marcas[i.indice] = i.marcadas.slice()
    aloc.value = r
  } catch (e) { msg[4] = txt(e) } finally { ocupado.value = false }
}
function marcar(i, placaIdx, ligado) {
  const atual = marcas[i.indice] || []
  marcas[i.indice] = ligado ? [...new Set([...atual, placaIdx])] : atual.filter((x) => x !== placaIdx)
  previa.value = null
}
const DESTINO = { financeira: 'OS financeira do termo', nao_contratado: 'Fica no termo (não contratado)', oculto: 'Fora das OS (vínculo oculto)' }

/* ------------------------- etapa 5: ordens de serviço ------------------------- */
async function prepararEtapa5() {
  msg[5] = ''
  try {
    if (!listas.prioridades.length) { const r = await interno.get('operacoes/prioridades'); listas.prioridades = r.prioridades; os5.prioridade = r.padrao }
    if (perfil.value.sem_termo && !listas.problemas.length) listas.problemas = (await interno.get('operacoes/problemas')).problemas
    if (!listas.modelos.length) listas.modelos = (await interno.get('operacoes/modelos')).modelos
    if (!os5.servico && (perfil.value.servicos || []).length) os5.servico = { ...perfil.value.servicos[0] }
    if (!previa.value && os5.servico) await verPrevia()
  } catch (e) { msg[5] = txt(e) }
}
function escolherServicoDaLista(ev) { const s = perfil.value.servicos.find((x) => String(x.id) === ev.target.value); if (s) { os5.servico = { ...s }; previa.value = null } }
async function verPrevia() {
  msg[5] = ''; ocupado.value = true
  try { previa.value = await interno.post('operacoes/os/previa', corpo()); os5.confirmaDup = false } catch (e) { msg[5] = txt(e); previa.value = null } finally { ocupado.value = false }
}
const precisamModelo = computed(() => (previa.value && previa.value.placas ? previa.value.placas.filter((p) => !p.modelo_na_weso) : []))
function escolherModelo(p, modelo) { const l = linhas.value.find((x) => x.placa === p.placa); if (l) { l.modelo_escolhido = modelo || null; verPrevia() } }
const avisosGerais = computed(() => (previa.value ? previa.value.avisos.filter((a) => typeof a === 'string' || !a.placa).map((a) => (typeof a === 'string' ? a : a.texto)) : []))
const avisosDe = (placa) => (previa.value ? previa.value.avisos.filter((a) => a && a.placa && a.placa === placa).map((a) => a.texto) : [])
const podeGerar = computed(() => !!previa.value && previa.value.pode_gerar && !resultado.value && (!(previa.value.ja_gerado && previa.value.ja_gerado.trava) || os5.confirmaDup))
async function gerar() {
  msg[5] = ''; ocupado.value = true
  try { resultado.value = await interno.post('operacoes/os/gerar', corpo(true)); emit('gerou') } catch (e) { msg[5] = txt(e) } finally { ocupado.value = false }
}
const reais = (v) => Number(v || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })

onMounted(async () => {
  try { const r = await interno.get('operacoes/perfis'); perfis.value = r.perfis; escritaWeso.value = !!r.escrita_weso; if (!perfilId.value && r.perfis.length) perfilId.value = r.perfis[0].id } catch (e) { msg[1] = txt(e) }
})
</script>

<template>
  <section class="op">
    <!-- ETAPA 1 — documento -->
    <div class="op__secao" :class="estado(1)">
      <button type="button" class="op__cab" @click="irPara(1)"><span class="op__marca">{{ glifo(1) }}</span><span class="op__nome">{{ NOMES[0] }}</span><span class="op__valor">{{ etapa === 1 ? '' : resumoDa(1) }}</span></button>
      <div v-if="etapa === 1" class="op__painel">
        <div><label class="op__rotulo" for="opPerfil">Tipo de operação</label>
          <select id="opPerfil" v-model="perfilId" @change="aoTrocarPerfil"><option v-for="p in perfis" :key="p.id" :value="p.id">{{ p.label }}</option></select></div>
        <div v-if="perfilId && !perfil.sem_termo"><span class="op__rotulo">Termo (PDF)</span>
          <label class="op__drop" @dragover.prevent @drop.prevent="aoSoltar">{{ nomeArquivo || 'Clique ou arraste o PDF do termo aqui' }}<input type="file" accept="application/pdf" @change="aoEscolher"></label></div>
        <div v-if="msg[1]" class="op__msg-erro" role="alert">{{ msg[1] }}</div>
        <template v-if="extraido">
          <div class="op__info">{{ leitura }}</div>
          <div v-for="(a, i) in extraido.avisos_extracao || []" :key="'a' + i" class="op__aviso">{{ a }}</div>
          <div v-if="(extraido.sem_placa || []).length" class="op__aviso">Linhas de veículo sem placa reconhecida: {{ extraido.sem_placa.join(' · ') }}</div>
          <div v-if="perfil.pede_relacionado && !extraido.termo_relacionado">
            <div class="op__aviso"><strong>Este termo não traz o contrato do outro lado da transferência.</strong> Se souber, digite: ele vai na descrição da OS. Em branco, a OS sai sem ele.</div>
            <input v-model="relacionado" type="text" inputmode="numeric" placeholder="Nº do contrato do outro lado (opcional)" style="margin-top:8px">
          </div>
        </template>
      </div>
    </div>

    <!-- ETAPA 2 — cliente -->
    <div class="op__secao" :class="estado(2)">
      <button type="button" class="op__cab" @click="irPara(2)"><span class="op__marca">{{ glifo(2) }}</span><span class="op__nome">{{ NOMES[1] }}</span><span class="op__valor">{{ etapa === 2 ? '' : resumoDa(2) }}</span></button>
      <div v-if="etapa === 2" class="op__painel">
        <div v-if="extraido && !perfil.sem_termo && !extraido.documento_no_termo && !extraido.cliente_documento">
          <div class="op__aviso"><strong>Este termo não traz o CNPJ/CPF.</strong> No termo: <strong>{{ extraido.nome_no_termo || '—' }}</strong></div>
          <div class="op__com-botao" style="margin-top:8px"><input v-model="docDigitado" type="text" placeholder="CNPJ ou CPF do cliente do termo" @keydown.enter.prevent="usarDocDigitado">
            <button type="button" class="botao botao--primario" :disabled="ocupado" @click="usarDocDigitado">Usar este documento</button></div>
        </div>
        <div v-if="msg[2]" class="op__msg-erro" role="alert">{{ msg[2] }}</div>
        <div><label class="op__rotulo" for="opCliente">Cliente da operação</label>
          <div class="op__com-botao"><input id="opCliente" type="text" readonly :value="cliente && cliente.interno ? cliente.interno.nome : ''" placeholder="Nenhum cliente confirmado">
            <button type="button" class="botao botao--contorno" @click="abrirModal('cliente')">Buscar</button></div></div>
        <template v-if="cliente">
          <table class="op__tabela"><thead><tr><th style="width:130px">Sistema</th><th>Nome</th><th style="width:110px">Id</th></tr></thead><tbody>
            <tr><td><strong>Base interna</strong></td><td><template v-if="cliente.interno">{{ cliente.interno.nome }}</template><span v-else class="op__badge op__badge--vermelho">não existe</span></td><td>{{ cliente.interno ? cliente.interno.codigo : '—' }}</td></tr>
            <tr><td><strong>WESO</strong></td><td><template v-if="cliente.weso">{{ cliente.weso.nome }}</template><span v-else class="op__badge op__badge--ambar">sem veículo na planilha</span></td><td>{{ cliente.weso ? cliente.weso.veiculos_ativos + ' veíc.' : '—' }}</td></tr>
            <tr v-if="extraido && extraido.nome_no_termo"><td><strong>No termo</strong></td><td>{{ extraido.nome_no_termo }}</td><td>—</td></tr>
          </tbody></table>
          <div v-if="cliente.recado" class="op__msg-erro">{{ cliente.recado }}</div>
          <div v-else class="op__msg-ok">Cliente confirmado pelo documento.</div>
        </template>
      </div>
    </div>

    <!-- ETAPA 3 — placas -->
    <div class="op__secao" :class="estado(3)">
      <button type="button" class="op__cab" @click="irPara(3)"><span class="op__marca">{{ glifo(3) }}</span><span class="op__nome">{{ NOMES[2] }}</span><span class="op__valor">{{ etapa === 3 ? '' : resumoDa(3) }}</span></button>
      <div v-if="etapa === 3" class="op__painel">
        <div v-if="msg[3]" class="op__msg-erro" role="alert">{{ msg[3] }}</div>
        <div v-if="semPlacas" class="op__info">A venda não tem veículo: esta etapa não se aplica.</div>
        <template v-else>
          <div v-if="perfil.sem_termo" class="op__com-botao">
            <select v-model="placaNova" aria-label="Placa do cliente"><option value="" disabled>placa do cliente</option><option v-for="p in placasDoCliente" :key="p.placa" :value="p.placa">{{ p.placa }} · {{ p.veiculo }}</option></select>
            <button type="button" class="botao botao--contorno" @click="adicionarPlaca">Adicionar</button>
          </div>
          <table class="op__tabela">
            <thead><tr><th style="width:34px">#</th><th v-if="cria" style="width:120px">Tipo</th><th>Veículo</th><th>Placa</th><th style="width:76px">⇄</th><th style="width:220px">Situação</th></tr></thead>
            <tbody>
              <tr v-for="(l, n) in linhas" :key="l.id">
                <td>{{ n + 1 }} <span v-if="l.entrada" class="op__badge op__badge--ambar">entra</span></td>
                <td v-if="cria"><template v-if="gravada(l)">{{ (TIPOS_VEICULO.find((t) => t[0] === l.tipo_veiculo) || [])[1] }}</template>
                  <select v-else v-model="l.tipo_veiculo" :aria-label="'Tipo do veículo ' + (n + 1)"><option v-for="t in TIPOS_VEICULO" :key="t[0]" :value="t[0]">{{ t[1] }}</option></select></td>
                <template v-if="gravada(l)"><td>{{ l.veiculo }}</td><td><code>{{ l.placa }}</code></td></template>
                <template v-else><td><input v-model="l.veiculo" type="text" :aria-label="'Veículo ' + (n + 1)"></td><td><input v-model="l.placa" type="text" :aria-label="'Placa ' + (n + 1)"></td></template>
                <td><template v-if="!gravada(l)"><button type="button" class="botao botao--contorno botao--pequeno" title="Inverter veículo e placa" @click="inverter(l)">⇄</button>
                  <button v-if="perfil.sem_termo" type="button" class="botao botao--contorno botao--pequeno" title="Tirar a placa" @click="removerPlaca(l)">✕</button></template></td>
                <td><span v-if="l.situacao" class="op__badge" :class="'op__badge--' + (ROTULO_PLACA[l.situacao] || ['', 'vermelho'])[1]">{{ (ROTULO_PLACA[l.situacao] || [l.situacao])[0] }}</span>
                  <span v-if="l.outro" class="op__badge op__badge--ambar">ativa em outro cliente</span><div v-if="l.erro" class="op__dim">{{ l.erro }}</div></td>
              </tr>
            </tbody>
          </table>
          <div class="op__acoes">
            <button type="button" class="botao botao--primario" :disabled="ocupado || !linhas.length || linhas.every(gravada)" @click="processarPlacas">{{ cria ? 'Cadastrar' : 'Conferir' }}</button>
            <span class="op__dim">{{ progresso }}<template v-if="!escritaWeso"> · escrita na WESO desligada: as placas ficam só na base interna</template></span>
          </div>
        </template>
      </div>
    </div>

    <!-- ETAPA 4 (nova) — itens por placa -->
    <div class="op__secao" :class="estado(4)">
      <button type="button" class="op__cab" @click="irPara(4)"><span class="op__marca">{{ glifo(4) }}</span><span class="op__nome">{{ NOMES[3] }}</span><span class="op__valor">{{ etapa === 4 ? '' : resumoDa(4) }}</span></button>
      <div v-if="etapa === 4" class="op__painel">
        <div v-if="msg[4]" class="op__msg-erro" role="alert">{{ msg[4] }}</div>
        <div v-if="semPlacas" class="op__info">A venda não tem veículo: esta etapa não se aplica.</div>
        <template v-else-if="aloc">
          <div class="op__info">Cada linha é uma placa do termo. Os itens já vêm marcados pela quantidade do termo, das primeiras placas para as últimas; mude a marcação se o item for de outra placa.</div>
          <table v-if="aloc.itens.length" class="op__tabela">
            <thead><tr><th style="width:34px">#</th><th>Placa</th><th>Veículo</th>
              <th v-for="i in aloc.itens" :key="i.indice" class="op__conta" :class="i.todas || contaDe(i) === i.esperado ? 'op__conta--bate' : 'op__conta--falta'">{{ i.descricao }}<small>{{ i.todas ? 'todas' : contaDe(i) + ' de ' + i.esperado }}</small></th></tr></thead>
            <tbody>
              <tr v-for="(p, n) in aloc.placas" :key="p.placa"><td>{{ n + 1 }}</td><td><code>{{ p.placa }}</code></td><td>{{ p.veiculo }}</td>
                <td v-for="i in aloc.itens" :key="i.indice" class="op__marcar">
                  <input type="checkbox" class="os__caixa" :checked="i.todas || (marcas[i.indice] || []).includes(n)" :disabled="i.todas || !i.elegiveis.includes(n)" :aria-label="i.descricao + ' na placa ' + p.placa" @change="marcar(i, n, $event.target.checked)"></td></tr>
            </tbody>
          </table>
          <div v-else class="op__info">Este termo não traz item para distribuir pelas placas.</div>
          <div v-if="aloc.fora.length || aloc.pendentes.length">
            <div class="op__bloco-rotulo">Itens do termo que não são de uma placa</div>
            <table class="op__tabela"><thead><tr><th>Item</th><th style="width:70px">Qtd</th><th style="width:130px">Valor</th><th>Vai para</th></tr></thead><tbody>
              <tr v-for="(x, k) in aloc.fora" :key="'f' + k"><td>{{ x.descricao }}</td><td>{{ x.quantidade ?? '—' }}</td><td>{{ x.valor_unitario == null ? '—' : reais(x.valor_unitario) }}</td><td>{{ DESTINO[x.destino] }}</td></tr>
              <tr v-for="(x, k) in aloc.pendentes" :key="'p' + k"><td>{{ x }} <span class="op__badge op__badge--vermelho">sem vínculo</span></td><td>—</td><td>—</td><td>Trava a geração até o item ter vínculo no catálogo</td></tr>
            </tbody></table>
          </div>
        </template>
      </div>
    </div>

    <!-- ETAPA 5 — ordens de serviço -->
    <div class="op__secao" :class="estado(5)">
      <button type="button" class="op__cab" @click="irPara(5)"><span class="op__marca">{{ glifo(5) }}</span><span class="op__nome">{{ NOMES[4] }}</span><span class="op__valor">{{ etapa === 5 ? '' : resumoDa(5) }}</span></button>
      <div v-if="etapa === 5" class="op__painel">
        <div v-if="msg[5]" class="op__msg-erro" role="alert">{{ msg[5] }}</div>
        <div class="op__linha-campos">
          <div class="op__c op__c--largo"><label for="opServico">Produto/Serviço do cabeçalho</label>
            <div class="op__com-botao">
              <select v-if="(perfil.servicos || []).length" id="opServico" :value="os5.servico ? os5.servico.id : ''" @change="escolherServicoDaLista"><option v-for="s in perfil.servicos" :key="s.id" :value="s.id">{{ s.descricao }}</option></select>
              <template v-else><input id="opServico" type="text" readonly :value="os5.servico ? os5.servico.descricao : ''" placeholder="Nenhum serviço selecionado">
                <button type="button" class="botao botao--contorno" @click="abrirModal('servico')">Buscar</button></template>
            </div></div>
          <div class="op__c"><label for="opPrioridade">Prioridade</label><select id="opPrioridade" v-model="os5.prioridade" @change="previa = null"><option v-for="p in listas.prioridades" :key="p.id" :value="p.id">{{ p.descricao }}</option></select></div>
          <div v-if="perfil.sem_termo" class="op__c"><label for="opProblema">Problema</label><select id="opProblema" v-model="os5.problema" @change="previa = null"><option value="">(o do tipo de operação)</option><option v-for="p in listas.problemas" :key="p.id" :value="p.id">{{ p.descricao }}</option></select></div>
        </div>
        <div v-if="perfil.ressarcimento" class="op__linha-campos">
          <div class="op__c"><label for="opRess">Valor do ressarcimento</label><input id="opRess" v-model="os5.valorRess" type="text" @change="previa = null"></div>
          <div class="op__c op__c--largo"><label for="opMotivo">Motivo, se o valor for zero</label><input id="opMotivo" v-model="os5.motivoZero" type="text" placeholder="mudança de gestão, acordo interno…"></div>
        </div>
        <div class="op__c"><label for="opObs">Observação (vai para a OBS da OS)</label><input id="opObs" v-model="os5.observacao" type="text" @change="previa = null"></div>

        <div v-if="precisamModelo.length">
          <div class="op__bloco-rotulo">Equipamento por placa</div>
          <table class="op__tabela"><thead><tr><th>Placa</th><th>Situação</th><th style="width:280px">Modelo</th></tr></thead><tbody>
            <tr v-for="p in precisamModelo" :key="p.placa"><td><strong>{{ p.placa }}</strong></td><td><span class="op__badge op__badge--azul">{{ p.motivo }}</span><div class="op__dim">{{ p.recado }}</div></td>
              <td><select :value="p.modelo_escolhido || ''" :aria-label="'Modelo da placa ' + p.placa" @change="escolherModelo(p, $event.target.value)"><option value="">(deixar em branco)</option>
                <option v-for="m in listas.modelos" :key="m.modelo" :value="m.modelo">{{ m.modelo }}{{ m.tem_produto ? '' : ' — sem produto no de-para' }}</option></select></td></tr>
          </tbody></table>
        </div>

        <template v-if="previa && !resultado">
          <div v-if="previa.pendentes.length" class="op__msg-erro"><strong>{{ previa.pendentes.length }} item(ns) do termo sem vínculo no catálogo</strong> — a OS sairia sem eles, e ninguém veria. Vincule antes de gerar: {{ previa.pendentes.join('; ') }}</div>
          <div v-for="(a, i) in avisosGerais" :key="'g' + i" class="op__info">{{ a }}</div>
          <div class="op__previa">
            <div class="op__previa-titulo">{{ previa.operacoes.length }} OS {{ previa.operacoes.length > 1 ? 'serão gravadas' : 'será gravada' }} na base interna</div>
            <div v-for="(op, i) in previa.operacoes" :key="i" class="op__cartao-previa">
              <div class="op__entre"><strong>{{ op.rotulo }}<template v-if="!op.eh_financeira"> · {{ op.placa }}</template></strong><span class="op__badge" :class="op.eh_financeira ? 'op__badge--azul' : 'op__badge--verde'">{{ op.eh_financeira ? 'financeira' : 'operacional' }}</span></div>
              <div class="op__sub">{{ op.tipo }} · {{ op.problema }} · {{ op.situacao }}</div>
              <div class="op__sub">{{ op.descricao }}</div>
              <div v-for="(a, k) in avisosDe(op.placa)" :key="k" class="op__aviso-os">{{ a }}</div>
              <table class="op__tabela"><thead><tr><th style="width:90px">Código</th><th>Material</th><th style="width:70px">Qtd</th><th style="width:110px">Valor</th><th style="width:150px">Flags</th></tr></thead><tbody>
                <tr v-for="(m, k) in op.materiais" :key="k"><td class="os__mono">{{ m.codigo }}</td><td>{{ m.descricao }}</td><td>{{ m.quantidade }}</td><td>{{ reais(m.valor_unitario) }}</td>
                  <td><span v-if="m.comodato" class="op__badge op__badge--azul">comodato</span> <span v-if="m.cobrar" class="op__badge op__badge--verde">cobrar</span></td></tr>
              </tbody></table>
            </div>
          </div>
          <div v-if="previa.ja_gerado && previa.ja_gerado.trava">
            <div class="op__msg-erro">O termo {{ previa.ja_gerado.termo }} já gerou {{ previa.ja_gerado.existentes.length }} OS que ainda existem: {{ previa.ja_gerado.existentes.map((e) => e.numero).join(', ') }}.</div>
            <label class="op__check"><input v-model="os5.confirmaDup" type="checkbox" class="os__caixa"> Sei que já existe e quero gerar de novo</label>
            <label class="op__check"><input v-model="os5.soOperacionais" type="checkbox" class="os__caixa"> Gerar só as OS operacionais (a financeira deste termo já existe)</label>
          </div>
        </template>

        <template v-if="resultado">
          <div class="op__msg-ok">{{ resultado.total - resultado.com_erro }} de {{ resultado.total }} OS gravadas.</div>
          <!-- 🆕 14/12: o termo entra no inventário do cliente junto com as OS; quando não entra, a tela diz por quê. -->
          <template v-if="resultado.inventario">
            <div v-if="resultado.inventario.aplicado" class="op__msg-ok">Inventário do cliente atualizado pelo termo {{ resultado.inventario.termo }}: {{ resultado.inventario.veiculos }} veículo(s), {{ resultado.inventario.itens }} item(ns) por placa, {{ resultado.inventario.cobrancas_do_mes }} cobrança(s) do mês<template v-if="resultado.inventario.encerrados">, {{ resultado.inventario.encerrados }} veículo(s) encerrado(s)</template>.</div>
            <div v-else class="op__aviso">Inventário do cliente: {{ resultado.inventario.motivo }}</div>
            <div v-for="(x, k) in resultado.inventario.pendencias" :key="'iv' + k" class="op__aviso">Pendência no inventário: {{ x }}</div>
          </template>
          <table class="op__tabela"><thead><tr><th>OS</th><th>Placa</th><th>Nº</th><th>Resultado</th><th></th></tr></thead><tbody>
            <tr v-for="(r, i) in resultado.criadas" :key="i"><td>{{ r.rotulo }}</td><td>{{ r.placa }}</td><td><strong>{{ r.numero_ordem || '—' }}</strong></td>
              <td><span class="op__badge" :class="r.ok ? 'op__badge--verde' : 'op__badge--vermelho'">{{ r.ok ? 'ok' : 'falhou' }}</span> <span v-if="r.erro" class="op__dim">{{ r.erro }}</span></td>
              <td><button v-if="r.ok" type="button" class="botao botao--contorno botao--pequeno" @click="emit('abrir', r.numero_ordem)">Abrir</button></td></tr>
          </tbody></table>
        </template>

        <div class="op__acoes">
          <button type="button" class="botao botao--contorno" :disabled="ocupado || !!resultado" @click="verPrevia">Ver prévia</button>
          <button type="button" class="botao botao--perigo" :disabled="ocupado || !podeGerar" @click="gerar">Gerar as OS</button>
          <button v-if="resultado" type="button" class="botao botao--primario op__fim" @click="modal.qual = 'concluir'">Concluir</button>
        </div>
      </div>
    </div>

    <div class="op__rodape">
      <button type="button" class="botao botao--contorno" :style="{ visibility: etapa === 1 ? 'hidden' : 'visible' }" @click="irPara(etapa - 1)">← Voltar</button>
      <span class="op__contador">Etapa {{ etapa }} de {{ TOTAL }}</span>
      <span class="op__dica">{{ etapa === TOTAL ? '' : falta(etapa) }}</span>
      <button type="button" class="botao botao--primario" :style="{ visibility: etapa === TOTAL ? 'hidden' : 'visible' }" :disabled="!!falta(etapa) || ocupado" @click="irPara(etapa + 1)">Avançar →</button>
    </div>

    <!-- buscar cliente / serviço -->
    <div v-if="modal.qual === 'cliente' || modal.qual === 'servico'" class="os__fundo" role="dialog" aria-modal="true" @click.self="modal.qual = ''">
      <div class="os__dialogo">
        <h2>{{ modal.qual === 'cliente' ? 'Buscar cliente na base interna' : 'Buscar serviço na base de itens' }}</h2>
        <div class="os__dialogo-corpo">
          <input v-model="modal.q" type="text" class="campo__entrada" :placeholder="modal.qual === 'cliente' ? 'nome, código ou documento (3 letras ou mais)' : 'nome ou código'" @input="buscarNoModal">
          <div class="op__lista-modal">
            <button v-for="x in modal.itens" :key="x.id + '-' + x.codigo" type="button" class="op__item-modal" @click="escolherNoModal(x)"><span>{{ modal.qual === 'cliente' ? x.nome : x.descricao }}</span><span class="op__dim">{{ x.codigo }}</span></button>
          </div>
        </div>
        <div class="os__dialogo-rodape"><button type="button" class="botao botao--contorno" @click="modal.qual = ''">Fechar</button></div>
      </div>
    </div>

    <!-- rodada concluída -->
    <div v-if="modal.qual === 'concluir' && resultado" class="os__fundo" role="dialog" aria-modal="true">
      <div class="os__dialogo">
        <h2>Rodada concluída</h2>
        <div class="os__dialogo-corpo">
          <div class="op__resumo"><span>Tipo de operação</span><strong>{{ perfil.label }}</strong></div>
          <div v-if="extraido && extraido.termo" class="op__resumo"><span>Termo</span><strong>{{ extraido.termo }}</strong></div>
          <div class="op__resumo"><span>Cliente</span><strong>{{ cliente && cliente.interno ? cliente.interno.nome : '—' }}</strong></div>
          <div class="op__resumo"><span>OS gravadas</span><strong>{{ resultado.criadas.filter((r) => r.ok).map((r) => r.numero_ordem).join(', ') || 'nenhuma' }}</strong></div>
          <div v-if="resultado.com_erro" class="op__resumo"><span>Com falha</span><strong>{{ resultado.com_erro }}</strong></div>
        </div>
        <div class="os__dialogo-rodape"><button type="button" class="botao botao--primario" @click="modal.qual = ''; zerar()">Ok, começar outra</button></div>
      </div>
    </div>
  </section>
</template>

<style scoped src="./os.css"></style>
