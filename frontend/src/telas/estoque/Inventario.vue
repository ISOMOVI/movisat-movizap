<script setup>
/* ============================================================================
   EST_1.3 — Estoque › Inventário (09/12/2026). Dados no FPSL, pela ponte.

   🔵 Dele: o saldo "pode nascer zerado" (as planilhas vêm depois); "Rotativo"
   e "Reutilizáveis" são ESTADOS do aparelho. A contagem física grava o saldo
   do item naquele estado (e local, se houver), com motivo; o histórico é
   imutável e aparece na ficha do item.
   Padrão dele: cabeçalho + grade + ficha na gaveta, sem cartões no topo.
   ============================================================================ */
import { computed, onMounted, reactive, ref, watch } from 'vue'

import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GavetaFin from '../financeiro/GavetaFin.vue'
import GradeFin from '../financeiro/GradeFin.vue'
import { porNome, quando, textoDoErro } from '../financeiro/formatos.js'

const vista = ref('saldos')       // 'saldos' | 'contagens'
const saldos = ref({ saldos: [], total: 0 })
const contagens = ref({ inventarios: [] })
const opcoes = ref({ estados: [], locais: [], itens: [] })
const carregando = ref(true)
const erro = ref('')
const ficha = ref(null)           // { tipo: 'saldo' | 'contagem' | 'nova', linha }
const movs = ref([])
const nova = reactive({ estado: '', local_id: '', motivo: '', linhas: [] })
const erroGaveta = ref('')
const salvando = ref(false)

const rotuloEstado = (e) => (opcoes.value.estados.find((x) => x.estado === e) || {}).rotulo || e
const nomeLocal = (id) => (opcoes.value.locais.find((x) => x.harmonit_id === id) || {}).descricao || ''

async function carregar() {
  carregando.value = true
  try {
    if (vista.value === 'saldos') saldos.value = await fpsl.get('estoque/saldos')
    else contagens.value = await fpsl.get('estoque/inventarios')
    erro.value = ''
  } catch (e) {
    erro.value = 'Não deu para carregar: ' + textoDoErro(e)
  } finally {
    carregando.value = false
  }
}
watch(vista, carregar)

const COL_SALDO = [
  { rotulo: 'Item', valor: (s) => s.descricao || s.item_ref, forte: true },
  { rotulo: 'Tipo', largura: '12%', valor: (s) => (s.item_tipo === 'modelo' ? 'Rastreador' : 'Produto') },
  { rotulo: 'Estado', largura: '13%', valor: (s) => rotuloEstado(s.estado) },
  { rotulo: 'Local', largura: '18%', valor: (s) => nomeLocal(s.local_id) },
  { rotulo: 'Quantidade', largura: '11%', num: true, valor: (s) => String(s.quantidade) },
  { rotulo: 'Atualizado', largura: '15%', valor: (s) => quando(s.atualizado_em) },
]
const COL_CONTAGEM = [
  { rotulo: 'Quando', largura: '16%', valor: (c) => quando(c.criado_em) },
  { rotulo: 'Estado', largura: '13%', valor: (c) => rotuloEstado(c.estado) },
  { rotulo: 'Local', largura: '18%', valor: (c) => nomeLocal(c.local_id) },
  { rotulo: 'Motivo', valor: (c) => c.motivo, forte: true },
  { rotulo: 'Itens', largura: '8%', num: true, valor: (c) => String(c.itens) },
  { rotulo: 'Por', largura: '16%', valor: (c) => c.por || '' },
]
const colunas = computed(() => (vista.value === 'saldos' ? COL_SALDO : COL_CONTAGEM))
const linhas = computed(() => (vista.value === 'saldos' ? saldos.value.saldos : contagens.value.inventarios) || [])
const filtros = computed(() => [
  { chave: 'estado', rotulo: 'Estado', tipo: 'select',
    opcoes: opcoes.value.estados.map((e) => [e.estado, e.rotulo]), testar: (l, v) => l.estado === v },
])
const ordens = computed(() => (vista.value === 'saldos'
  ? [{ rotulo: 'Item (A–Z)', comparar: (a, b) => porNome(a.descricao, b.descricao) },
     { rotulo: 'Maior quantidade', comparar: (a, b) => b.quantidade - a.quantidade }]
  : [{ rotulo: 'Mais recentes', comparar: (a, b) => b.id - a.id }]))
const textoDe = (l) => [l.descricao, l.item_ref, l.motivo, l.por].join(' ')

async function abrir(l) {
  erroGaveta.value = ''
  if (vista.value === 'contagens') {
    ficha.value = { tipo: 'contagem', linha: l }
    return
  }
  ficha.value = { tipo: 'saldo', linha: l }
  movs.value = []
  try {
    movs.value = (await fpsl.get('estoque/movimentos?item_ref=' + encodeURIComponent(l.item_ref))).movimentos || []
  } catch (e) {
    erroGaveta.value = textoDoErro(e)
  }
}

function abrirContagem() {
  Object.assign(nova, { estado: '', local_id: '', motivo: '', linhas: [{ item: '', contado: '' }] })
  erroGaveta.value = ''
  ficha.value = { tipo: 'nova', linha: null }
}

async function gravar() {
  const itens = nova.linhas.filter((l) => l.item && l.contado !== '').map((l) => {
    const [tipo, ref_] = l.item.split('|')
    const it = opcoes.value.itens.find((i) => i.item_tipo === tipo && i.item_ref === ref_)
    return { item_tipo: tipo, item_ref: ref_, descricao: it ? it.descricao : null, contado: parseInt(l.contado, 10) }
  })
  salvando.value = true
  erroGaveta.value = ''
  try {
    await fpsl.post('estoque/inventarios', { estado: nova.estado, motivo: nova.motivo,
      local_id: nova.local_id ? Number(nova.local_id) : null, itens })
    ficha.value = null
    await carregar()
  } catch (e) {
    erroGaveta.value = textoDoErro(e)
  } finally {
    salvando.value = false
  }
}

const tituloFicha = computed(() => {
  if (!ficha.value) return ''
  if (ficha.value.tipo === 'nova') return 'Nova contagem'
  if (ficha.value.tipo === 'contagem') return 'Contagem: ' + ficha.value.linha.motivo
  return ficha.value.linha.descricao || ficha.value.linha.item_ref
})

onMounted(async () => {
  try { opcoes.value = await fpsl.get('estoque/opcoes') } catch (e) { erro.value = textoDoErro(e) }
  await carregar()
})
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Inventário</h1>
      <AjudaDaTela>
        O saldo contado por item e estado do aparelho. A contagem física grava o
        saldo com o motivo; cada mudança fica no histórico do item.
      </AjudaDaTela>
      <div class="est__topo">
        <label class="est__chave">
          Mostrar
          <select v-model="vista" name="vista" class="campo__entrada">
            <option value="saldos">Saldos</option>
            <option value="contagens">Contagens</option>
          </select>
        </label>
        <button type="button" class="botao botao--primario est__contagem" @click="abrirContagem">
          <i class="bi bi-clipboard-check" aria-hidden="true"></i> Nova contagem
        </button>
      </div>
    </header>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <GradeFin
      :colunas="colunas"
      :linhas="linhas"
      :filtros="filtros"
      :ordens="ordens"
      :texto="textoDe"
      :placeholder="vista === 'saldos' ? 'Item' : 'Motivo ou quem contou'"
      :rotulo-total="vista === 'saldos' ? 'itens com saldo' : 'contagens'"
      :carregando="carregando"
      @abrir="abrir"
    />
    <p v-if="vista === 'saldos'" class="est__linha">Saldo total contado: <strong>{{ saldos.total }}</strong></p>

    <GavetaFin :aberta="!!ficha" :titulo="tituloFicha" @fechar="ficha = null">
      <div v-if="ficha && ficha.tipo === 'nova'" class="est__form">
        <div class="est__par">
          <label class="campo"><span class="campo__rotulo">Estado</span>
            <select v-model="nova.estado" class="campo__entrada" name="estado">
              <option value="" disabled>Escolha</option>
              <option v-for="e in opcoes.estados" :key="e.estado" :value="e.estado">{{ e.rotulo }}</option>
            </select></label>
          <label class="campo"><span class="campo__rotulo">Local (opcional)</span>
            <select v-model="nova.local_id" class="campo__entrada" name="local_id">
              <option value="">—</option>
              <option v-for="l in opcoes.locais" :key="l.harmonit_id" :value="l.harmonit_id">{{ l.descricao }}</option>
            </select></label>
        </div>
        <label class="campo"><span class="campo__rotulo">Motivo</span>
          <input v-model="nova.motivo" class="campo__entrada" name="motivo" type="text" maxlength="300" /></label>
        <div v-for="(l, i) in nova.linhas" :key="i" class="est__par">
          <label class="campo"><span class="campo__rotulo">Item</span>
            <select v-model="l.item" class="campo__entrada" :name="'item_' + i">
              <option value="" disabled>Escolha</option>
              <option v-for="it in opcoes.itens" :key="it.item_tipo + it.item_ref" :value="it.item_tipo + '|' + it.item_ref">
                {{ it.descricao }}{{ it.item_tipo === 'modelo' ? ' (rastreador)' : '' }}
              </option>
            </select></label>
          <label class="campo"><span class="campo__rotulo">Contado</span>
            <input v-model="l.contado" class="campo__entrada" :name="'contado_' + i" type="number" min="0" /></label>
        </div>
        <button type="button" class="botao botao--fantasma est__mais" @click="nova.linhas.push({ item: '', contado: '' })">
          + item
        </button>
        <p v-if="erroGaveta" class="aviso aviso--erro" role="alert">{{ erroGaveta }}</p>
        <div class="est__acoes">
          <button type="button" class="botao botao--fantasma" @click="ficha = null">Cancelar</button>
          <button type="button" class="botao botao--primario est__gravar" :disabled="salvando" @click="gravar">
            {{ salvando ? 'Gravando…' : 'Gravar contagem' }}
          </button>
        </div>
      </div>

      <div v-else-if="ficha && ficha.tipo === 'contagem'" class="est__form">
        <dl class="est__dados">
          <div><dt>Quando</dt><dd>{{ quando(ficha.linha.criado_em) }}</dd></div>
          <div><dt>Estado</dt><dd>{{ rotuloEstado(ficha.linha.estado) }}</dd></div>
          <div><dt>Local</dt><dd>{{ nomeLocal(ficha.linha.local_id) || '—' }}</dd></div>
          <div><dt>Itens</dt><dd>{{ ficha.linha.itens }}</dd></div>
          <div><dt>Por</dt><dd>{{ ficha.linha.por || '—' }}</dd></div>
        </dl>
      </div>

      <div v-else-if="ficha" class="est__form">
        <dl class="est__dados">
          <div><dt>Estado</dt><dd>{{ rotuloEstado(ficha.linha.estado) }}</dd></div>
          <div><dt>Local</dt><dd>{{ nomeLocal(ficha.linha.local_id) || '—' }}</dd></div>
          <div><dt>Quantidade</dt><dd>{{ ficha.linha.quantidade }}</dd></div>
        </dl>
        <p v-if="erroGaveta" class="aviso aviso--erro" role="alert">{{ erroGaveta }}</p>
        <table class="tabela">
          <thead><tr><th>Quando</th><th>Origem</th><th class="est__num">Mudança</th><th class="est__num">Saldo</th><th>Motivo</th></tr></thead>
          <tbody>
            <tr v-for="m in movs" :key="m.id">
              <td>{{ quando(m.criado_em) }}</td><td>{{ m.origem }}</td>
              <td class="est__num">{{ m.delta > 0 ? '+' + m.delta : m.delta }}</td>
              <td class="est__num">{{ m.saldo_depois }}</td><td>{{ m.motivo || '' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </GavetaFin>
  </div>
</template>

<style scoped>
.tela { display: flex; flex-direction: column; gap: var(--e-4); }
.tela__cabecalho { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.est__topo { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-3); margin-left: auto; }
.est__chave { display: inline-flex; align-items: center; gap: var(--e-2); font-size: var(--txt-sm); }
.est__contagem { white-space: nowrap; }
.est__linha { margin: 0; color: var(--texto-fraco); font-size: var(--txt-sm); text-align: right; }
.est__form { display: flex; flex-direction: column; gap: var(--e-3); }
.est__par { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: var(--e-3); }
.est__mais { align-self: flex-start; }
.est__acoes { display: flex; justify-content: flex-end; gap: var(--e-2); }
.est__gravar { min-width: 150px; }
.est__dados { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: var(--e-2); margin: 0; }
.est__dados dt { color: var(--texto-fraco); font-size: var(--txt-sm); }
.est__dados dd { margin: 0; }
.est__num { text-align: right; }
</style>
