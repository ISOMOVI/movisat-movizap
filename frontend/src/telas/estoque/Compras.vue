<script setup>
/* ============================================================================
   EST_1.2 — Estoque › Compras (09/12/2026). Dados no FPSL, pela ponte.

   🔵 Dele: compras ficam no FPSL e vão ao Harmonit também -- "nasce desligada
   o do harmonit, mas deixe pronto". O interruptor mora no Resumo; aqui a
   ficha mostra o que aconteceu com o envio.
   🚨 A TELA NÃO CONVERTE DINHEIRO: o valor vai como digitado e o FPSL guarda
   em centavos inteiros. Compra errada se anula com motivo; recebida não se
   anula (o saldo já entrou -- ajuste pelo Inventário).
   Padrão dele: cabeçalho + grade + ficha na gaveta, sem cartões no topo.
   ============================================================================ */
import { computed, onMounted, reactive, ref, watch } from 'vue'

import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GavetaFin from '../financeiro/GavetaFin.vue'
import GradeFin from '../financeiro/GradeFin.vue'
import { dataBr, deCentavos, porNome, quando, textoDoErro } from '../financeiro/formatos.js'

const dados = ref({ compras: [], total_centavos: 0 })
const opcoes = ref({ estados: [], locais: [], itens: [], fornecedores: [] })
const incluirAnulados = ref(false)
const carregando = ref(true)
const erro = ref('')
const gaveta = ref(null)          // { modo: 'nova' | 'ficha', compra }
const campos = reactive({})
const series = ref('')
const motivo = ref('')
const erroGaveta = ref('')
const salvando = ref(false)

const rotuloEstado = (e) => (opcoes.value.estados.find((x) => x.estado === e) || {}).rotulo || e
const nomeLocal = (id) => (opcoes.value.locais.find((x) => x.harmonit_id === id) || {}).descricao || ''

async function carregar() {
  carregando.value = true
  try {
    dados.value = await fpsl.get('estoque/compras' + (incluirAnulados.value ? '?incluir_anulados=1' : ''))
    erro.value = ''
  } catch (e) {
    erro.value = 'Não deu para carregar as compras: ' + textoDoErro(e)
  } finally {
    carregando.value = false
  }
}
watch(incluirAnulados, carregar)

function situacao(c) {
  if (c.anulado_em) return 'Anulada'
  if (c.recebida_em) return 'Recebida'
  return 'Pedida'
}

const COLUNAS = [
  { rotulo: 'Data', largura: '10%', valor: (c) => dataBr(c.data) },
  { rotulo: 'Fornecedor', largura: '16%', valor: (c) => c.fornecedor },
  { rotulo: 'Item', valor: (c) => c.descricao, forte: true },
  { rotulo: 'Qtd.', largura: '7%', num: true, valor: (c) => String(c.quantidade) },
  { rotulo: 'Unitário', largura: '10%', num: true, valor: (c) => 'R$ ' + deCentavos(c.valor_unitario_centavos) },
  { rotulo: 'Total', largura: '11%', num: true, valor: (c) => 'R$ ' + deCentavos(c.valor_total_centavos) },
  { rotulo: 'Estado', largura: '10%', valor: (c) => rotuloEstado(c.estado) },
  { rotulo: 'Situação', largura: '9%', valor: (c) => situacao(c) },
]
const FILTROS = computed(() => [
  { chave: 'situacao', rotulo: 'Situação', tipo: 'select',
    opcoes: [['Pedida', 'Pedida'], ['Recebida', 'Recebida'], ['Anulada', 'Anulada']], testar: (c, v) => situacao(c) === v },
  { chave: 'estado', rotulo: 'Estado', tipo: 'select',
    opcoes: opcoes.value.estados.map((e) => [e.estado, e.rotulo]), testar: (c, v) => c.estado === v },
  { chave: 'fornecedor', rotulo: 'Fornecedor', tipo: 'select',
    opcoes: (ls) => [...new Set(ls.map((c) => c.fornecedor))].sort().map((f) => [f, f]), testar: (c, v) => c.fornecedor === v },
])
const ORDENS = [
  { rotulo: 'Mais recentes', comparar: (a, b) => String(b.data).localeCompare(String(a.data)) || b.id - a.id },
  { rotulo: 'Maior total', comparar: (a, b) => b.valor_total_centavos - a.valor_total_centavos },
  { rotulo: 'Fornecedor (A–Z)', comparar: (a, b) => porNome(a.fornecedor, b.fornecedor) },
]
const textoDe = (c) => [c.fornecedor, c.descricao, c.nota, c.observacao].join(' ')

function hoje() {
  const d = new Date()
  const z = (x) => String(x).padStart(2, '0')
  return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}`
}

function abrirNova() {
  for (const k of Object.keys(campos)) delete campos[k]
  Object.assign(campos, { data: hoje(), fornecedor: '', item: '', quantidade: '', valor_unitario: '',
    estado: 'novo', local_id: '', nota: '', observacao: '' })
  erroGaveta.value = ''
  gaveta.value = { modo: 'nova', compra: null }
}

function abrir(c) {
  series.value = ''
  motivo.value = ''
  erroGaveta.value = ''
  gaveta.value = { modo: 'ficha', compra: c }
}

async function salvar() {
  const [tipo, ref_] = String(campos.item || '').split('|')
  const item = opcoes.value.itens.find((i) => i.item_tipo === tipo && i.item_ref === ref_)
  const corpo = {
    data: campos.data, fornecedor: campos.fornecedor, item_tipo: tipo || '', item_ref: ref_ || '',
    descricao: item ? item.descricao : '', quantidade: parseInt(campos.quantidade, 10) || 0,
    valor_unitario: campos.valor_unitario, estado: campos.estado,
    local_id: campos.local_id ? Number(campos.local_id) : null, nota: campos.nota || null,
    observacao: campos.observacao || null,
  }
  salvando.value = true
  erroGaveta.value = ''
  try {
    await fpsl.post('estoque/compras', corpo)
    gaveta.value = null
    await carregar()
  } catch (e) {
    erroGaveta.value = textoDoErro(e)
  } finally {
    salvando.value = false
  }
}

/* Uma série por linha: "número de série" para rastreador, "ICCID;linha" para chip. */
function lerSeries(c) {
  const modelo = c.item_tipo === 'modelo' ? Number(c.item_ref) : null
  return series.value.split('\n').map((s) => s.trim()).filter(Boolean).map((s) => {
    if (s.includes(';')) {
      const [chip, linha] = s.split(';').map((x) => x.trim())
      return { numero_chip: chip, numero_linha: linha || '' }
    }
    return modelo ? { equipamento: s, modelo_id: modelo } : { equipamento: s }
  })
}

async function receber() {
  const c = gaveta.value.compra
  salvando.value = true
  erroGaveta.value = ''
  try {
    const r = await fpsl.post('estoque/compras/' + c.id + '/receber', { series: lerSeries(c) })
    gaveta.value = { modo: 'ficha', compra: r }
    await carregar()
  } catch (e) {
    erroGaveta.value = textoDoErro(e)
  } finally {
    salvando.value = false
  }
}

async function anular() {
  if (!motivo.value.trim()) {
    erroGaveta.value = 'Escreva o motivo para anular.'
    return
  }
  salvando.value = true
  try {
    await fpsl.post('estoque/compras/' + gaveta.value.compra.id + '/anular', { motivo: motivo.value.trim() })
    gaveta.value = null
    await carregar()
  } catch (e) {
    erroGaveta.value = textoDoErro(e)
  } finally {
    salvando.value = false
  }
}

const envio = computed(() => {
  const c = gaveta.value && gaveta.value.compra
  const h = c && (c.harmonit || c.harmonit_resultado)
  if (!h) return ''
  return h.enviado ? `Enviada ao Harmonit: ${h.feitos} feito(s), ${(h.falhas || []).length} falha(s)` : (h.motivo || '')
})

onMounted(async () => {
  try { opcoes.value = await fpsl.get('estoque/opcoes') } catch (e) { erro.value = textoDoErro(e) }
  await carregar()
})
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Compras</h1>
      <AjudaDaTela>
        Compras de aparelhos, chips e acessórios. Ao receber, a quantidade entra no
        saldo do estado escolhido. Compra errada se anula com o motivo.
      </AjudaDaTela>
      <div class="est__topo">
        <label class="est__chave">
          <input v-model="incluirAnulados" type="checkbox" name="incluir_anulados" /> Anuladas
        </label>
        <button type="button" class="botao botao--primario est__novo" @click="abrirNova">
          <i class="bi bi-plus-lg" aria-hidden="true"></i> Nova compra
        </button>
      </div>
    </header>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <GradeFin
      :colunas="COLUNAS"
      :linhas="dados.compras || []"
      :filtros="FILTROS"
      :ordens="ORDENS"
      :texto="textoDe"
      placeholder="Fornecedor, item ou nota"
      rotulo-total="compras"
      :carregando="carregando"
      @abrir="abrir"
    />
    <p class="est__linha">Total das compras listadas: <strong>R$ {{ deCentavos(dados.total_centavos || 0) }}</strong></p>

    <GavetaFin :aberta="!!gaveta" :titulo="gaveta && gaveta.modo === 'nova' ? 'Nova compra' : (gaveta && gaveta.compra ? gaveta.compra.descricao : '')"
               :sub="gaveta && gaveta.compra ? situacao(gaveta.compra) + ' · ' + gaveta.compra.fornecedor : ''"
               @fechar="gaveta = null">
      <div v-if="gaveta && gaveta.modo === 'nova'" class="est__form">
        <div class="est__par">
          <label class="campo"><span class="campo__rotulo">Data</span>
            <input v-model="campos.data" class="campo__entrada" name="data" type="date" /></label>
          <label class="campo"><span class="campo__rotulo">Fornecedor</span>
            <input v-model="campos.fornecedor" class="campo__entrada" name="fornecedor" type="text" maxlength="200"
                   list="est_fornecedores" /></label>
          <datalist id="est_fornecedores"><option v-for="f in opcoes.fornecedores" :key="f" :value="f" /></datalist>
        </div>
        <label class="campo"><span class="campo__rotulo">Item</span>
          <select v-model="campos.item" class="campo__entrada" name="item">
            <option value="" disabled>Escolha</option>
            <option v-for="i in opcoes.itens" :key="i.item_tipo + i.item_ref" :value="i.item_tipo + '|' + i.item_ref">
              {{ i.descricao }}{{ i.item_tipo === 'modelo' ? ' (rastreador)' : '' }}
            </option>
          </select></label>
        <div class="est__par">
          <label class="campo"><span class="campo__rotulo">Quantidade</span>
            <input v-model="campos.quantidade" class="campo__entrada" name="quantidade" type="number" min="1" /></label>
          <label class="campo"><span class="campo__rotulo">Valor unitário (R$)</span>
            <input v-model="campos.valor_unitario" class="campo__entrada" name="valor_unitario" type="text"
                   inputmode="decimal" placeholder="1.234,56" /></label>
        </div>
        <div class="est__par">
          <label class="campo"><span class="campo__rotulo">Estado ao chegar</span>
            <select v-model="campos.estado" class="campo__entrada" name="estado">
              <option v-for="e in opcoes.estados" :key="e.estado" :value="e.estado">{{ e.rotulo }}</option>
            </select></label>
          <label class="campo"><span class="campo__rotulo">Local (opcional)</span>
            <select v-model="campos.local_id" class="campo__entrada" name="local_id">
              <option value="">—</option>
              <option v-for="l in opcoes.locais" :key="l.harmonit_id" :value="l.harmonit_id">{{ l.descricao }}</option>
            </select></label>
        </div>
        <label class="campo"><span class="campo__rotulo">Nota fiscal</span>
          <input v-model="campos.nota" class="campo__entrada" name="nota" type="text" maxlength="100" /></label>
        <label class="campo"><span class="campo__rotulo">Observação</span>
          <textarea v-model="campos.observacao" class="campo__entrada" name="observacao" rows="2" maxlength="1000"></textarea></label>
        <p v-if="erroGaveta" class="aviso aviso--erro" role="alert">{{ erroGaveta }}</p>
        <div class="est__acoes">
          <button type="button" class="botao botao--fantasma" @click="gaveta = null">Cancelar</button>
          <button type="button" class="botao botao--primario est__salvar" :disabled="salvando" @click="salvar">
            {{ salvando ? 'Salvando…' : 'Salvar' }}
          </button>
        </div>
      </div>

      <div v-else-if="gaveta" class="est__form">
        <dl class="est__dados">
          <div><dt>Data</dt><dd>{{ dataBr(gaveta.compra.data) }}</dd></div>
          <div><dt>Quantidade</dt><dd>{{ gaveta.compra.quantidade }}</dd></div>
          <div><dt>Unitário</dt><dd>R$ {{ deCentavos(gaveta.compra.valor_unitario_centavos) }}</dd></div>
          <div><dt>Total</dt><dd>R$ {{ deCentavos(gaveta.compra.valor_total_centavos) }}</dd></div>
          <div><dt>Estado</dt><dd>{{ rotuloEstado(gaveta.compra.estado) }}</dd></div>
          <div><dt>Local</dt><dd>{{ nomeLocal(gaveta.compra.local_id) || '—' }}</dd></div>
          <div><dt>Nota</dt><dd>{{ gaveta.compra.nota || '—' }}</dd></div>
          <div><dt>Lançada por</dt><dd>{{ gaveta.compra.por || '—' }}</dd></div>
          <div v-if="gaveta.compra.recebida_em"><dt>Recebida</dt>
            <dd>{{ quando(gaveta.compra.recebida_em) }} · {{ gaveta.compra.recebida_por }}</dd></div>
          <div v-if="gaveta.compra.anulado_em"><dt>Anulada</dt>
            <dd>{{ quando(gaveta.compra.anulado_em) }} · {{ gaveta.compra.motivo_anulacao }}</dd></div>
        </dl>
        <p v-if="envio" class="est__linha">{{ envio }}</p>

        <template v-if="!gaveta.compra.recebida_em && !gaveta.compra.anulado_em">
          <label class="campo"><span class="campo__rotulo">Séries recebidas (uma por linha; chip: ICCID;linha)</span>
            <textarea v-model="series" class="campo__entrada" name="series" rows="4"></textarea></label>
          <p v-if="erroGaveta" class="aviso aviso--erro" role="alert">{{ erroGaveta }}</p>
          <div class="est__acoes">
            <button type="button" class="botao botao--primario est__receber" :disabled="salvando" @click="receber">
              {{ salvando ? 'Recebendo…' : 'Marcar como recebida' }}
            </button>
          </div>
          <div class="est__anulacao">
            <label class="campo"><span class="campo__rotulo">Motivo da anulação</span>
              <input v-model="motivo" class="campo__entrada" name="motivo" type="text" maxlength="300" /></label>
            <button type="button" class="botao botao--perigo est__anular" :disabled="salvando" @click="anular">Anular</button>
          </div>
        </template>
      </div>
    </GavetaFin>
  </div>
</template>

<style scoped>
.tela { display: flex; flex-direction: column; gap: var(--e-4); }
.tela__cabecalho { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.est__topo { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-3); margin-left: auto; }
.est__chave { display: inline-flex; align-items: center; gap: var(--e-1); font-size: var(--txt-sm); cursor: pointer; }
.est__novo { white-space: nowrap; }
.est__linha { margin: 0; color: var(--texto-fraco); font-size: var(--txt-sm); text-align: right; }
.est__form { display: flex; flex-direction: column; gap: var(--e-3); }
.est__par { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: var(--e-3); }
.est__acoes { display: flex; justify-content: flex-end; gap: var(--e-2); }
.est__salvar { min-width: 110px; }
.est__receber { min-width: 160px; }
.est__dados { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: var(--e-2); margin: 0; }
.est__dados dt { color: var(--texto-fraco); font-size: var(--txt-sm); }
.est__dados dd { margin: 0; }
.est__anulacao { display: flex; flex-direction: column; gap: var(--e-2); margin-top: var(--e-4); padding-top: var(--e-3); border-top: 1px solid var(--borda); }
.est__anular { align-self: flex-start; }
</style>
