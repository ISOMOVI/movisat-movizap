<script setup>
/* ============================================================================
   FIN_3.1 — Gastos (09/12/2026, E7).

   🔵 Dele: *"Hoje, com padrão meu"*: lançamento livre de gasto, com categoria
   e centro de custo. Os dados moram no FPSL (`/painel/api/gastos`), pela
   passagem `/api/fpsl`.

   🚨 A TELA NÃO CONVERTE DINHEIRO. O valor vai COMO DIGITADO ("1.234,56") e o
   servidor o guarda em centavos inteiros (`cobranca_gastos.centavos_de`); a
   tela mostra o `valor`/`total` que ele devolve. Conversão em dois lugares já
   fez R$ 200,53 virar R$ 20.053,00 (30/10).
   ⚠️ Gasto errado não se apaga: anula, com motivo. Anulado sai do total.
   ============================================================================ */
import { computed, onMounted, reactive, ref, watch } from 'vue'

import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GavetaFin from './GavetaFin.vue'
import GradeFin from './GradeFin.vue'
import { competenciaAtual, dataBr, porNome, quando, textoDoErro } from './formatos.js'

const competencia = ref(competenciaAtual())
const incluirAnulados = ref(false)
const dados = ref({ gastos: [], total: '0,00', total_centavos: 0, por_categoria: [] })
const opcoes = ref({ categorias: [], centros_custo: [], formas_pagamento: [] })
const carregando = ref(true)
const erro = ref('')

const gaveta = ref(null)        // { modo: 'novo' | 'editar', gasto }
const campos = reactive({})
const motivo = ref('')
const erroGaveta = ref('')
const salvando = ref(false)

function hoje() {
  const d = new Date()
  const z = (x) => String(x).padStart(2, '0')
  return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}`
}

async function carregarOpcoes() {
  try { opcoes.value = await fpsl.get('gastos/categorias') } catch (e) { erro.value = textoDoErro(e) }
}

async function carregar() {
  carregando.value = true
  try {
    let c = 'gastos?competencia=' + competencia.value
    if (incluirAnulados.value) c += '&incluir_anulados=1'
    dados.value = await fpsl.get(c)
    erro.value = ''
  } catch (e) {
    erro.value = 'Não deu para carregar os gastos: ' + textoDoErro(e)
  } finally {
    carregando.value = false
  }
}
watch([competencia, incluirAnulados], carregar)

const validos = computed(() => (dados.value.gastos || []).filter((g) => !g.anulado))

const COLUNAS = [
  { rotulo: 'Data', largura: '11%', valor: (g) => dataBr(g.data) },
  { rotulo: 'Descrição', valor: (g) => g.descricao, forte: true },
  { rotulo: 'Categoria', largura: '17%', valor: (g) => g.categoria },
  { rotulo: 'Centro de custo', largura: '14%', valor: (g) => g.centro_custo },
  { rotulo: 'Fornecedor', largura: '14%', valor: (g) => g.fornecedor || '' },
  { rotulo: 'Valor', largura: '12%', num: true, valor: (g) => 'R$ ' + g.valor },
]
const FILTROS = computed(() => [
  { chave: 'categoria', rotulo: 'Categoria', tipo: 'select',
    opcoes: opcoes.value.categorias.map((c) => [c, c]), testar: (g, v) => g.categoria === v },
  { chave: 'centro', rotulo: 'Centro de custo', tipo: 'select',
    opcoes: opcoes.value.centros_custo.map((c) => [c, c]), testar: (g, v) => g.centro_custo === v },
  { chave: 'situacao', rotulo: 'Situação', tipo: 'select',
    opcoes: [['valido', 'Válidos'], ['anulado', 'Anulados']],
    testar: (g, v) => (v === 'anulado' ? g.anulado : !g.anulado) },
])
const ORDENS = [
  { rotulo: 'Mais recentes', comparar: (a, b) => String(b.data).localeCompare(String(a.data)) || b.id - a.id },
  { rotulo: 'Maior valor', comparar: (a, b) => b.valor_centavos - a.valor_centavos },
  { rotulo: 'Descrição (A–Z)', comparar: (a, b) => porNome(a.descricao, b.descricao) },
]
const textoDe = (g) => [g.descricao, g.categoria, g.centro_custo, g.fornecedor, g.observacao, g.valor].join(' ')

function abrirNovo() {
  for (const k of Object.keys(campos)) delete campos[k]
  Object.assign(campos, { data: hoje(), competencia: '', descricao: '', valor: '', categoria: '',
    centro_custo: '', fornecedor: '', forma_pagamento: '', observacao: '' })
  motivo.value = ''
  erroGaveta.value = ''
  gaveta.value = { modo: 'novo', gasto: null }
}

function abrir(g) {
  for (const k of Object.keys(campos)) delete campos[k]
  Object.assign(campos, { data: g.data, competencia: g.competencia, descricao: g.descricao, valor: g.valor,
    categoria: g.categoria, centro_custo: g.centro_custo, fornecedor: g.fornecedor || '',
    forma_pagamento: g.forma_pagamento || '', observacao: g.observacao || '' })
  motivo.value = ''
  erroGaveta.value = ''
  gaveta.value = { modo: 'editar', gasto: g }
}

async function salvar() {
  salvando.value = true
  erroGaveta.value = ''
  const corpo = { ...campos }
  if (!corpo.competencia) delete corpo.competencia
  try {
    if (gaveta.value.modo === 'novo') await fpsl.post('gastos', corpo)
    else await fpsl.put('gastos/' + gaveta.value.gasto.id, corpo)
    gaveta.value = null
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
  erroGaveta.value = ''
  try {
    await fpsl.post('gastos/' + gaveta.value.gasto.id + '/anular', { motivo: motivo.value.trim() })
    gaveta.value = null
    await carregar()
  } catch (e) {
    erroGaveta.value = textoDoErro(e)
  } finally {
    salvando.value = false
  }
}

function exportar() {
  fpsl.baixar('gastos/csv?competencia=' + competencia.value, 'gastos_' + competencia.value + '.csv')
    .catch((e) => { erro.value = 'Não deu para exportar: ' + textoDoErro(e) })
}

const anulado = computed(() => !!(gaveta.value && gaveta.value.gasto && gaveta.value.gasto.anulado))

onMounted(() => { carregarOpcoes(); carregar() })
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Gastos</h1>
      <AjudaDaTela>
        Os gastos da empresa por competência, com categoria e centro de custo.
        Gasto errado se anula com o motivo; ele sai do total e fica no histórico.
      </AjudaDaTela>
      <div class="gastos__topo">
        <label class="gastos__comp">
          Competência
          <input v-model="competencia" type="month" name="competencia" class="campo__entrada" />
        </label>
        <label class="gastos__anulados">
          <input v-model="incluirAnulados" type="checkbox" name="incluir_anulados" /> Anulados
        </label>
        <button type="button" class="botao botao--contorno gastos__exportar" @click="exportar">
          <i class="bi bi-download" aria-hidden="true"></i> Exportar
        </button>
        <button type="button" class="botao botao--primario gastos__novo" @click="abrirNovo">
          <i class="bi bi-plus-lg" aria-hidden="true"></i> Novo gasto
        </button>
      </div>
    </header>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <!-- 09/12, dele: "cards no topo com resumo não devem permanecer em nenhuma
         aba - o padrão é o cabeçalho e o grid". O total da competência ficou
         como uma linha discreta abaixo da grade. -->
    <GradeFin
      :colunas="COLUNAS"
      :linhas="dados.gastos || []"
      :filtros="FILTROS"
      :ordens="ORDENS"
      :texto="textoDe"
      placeholder="Descrição, fornecedor ou categoria"
      rotulo-total="gastos"
      :carregando="carregando"
      @abrir="abrir"
    >
      <template #celula="{ coluna, linha }">
        <template v-if="coluna.rotulo === 'Descrição' && linha.anulado">
          <s>{{ linha.descricao }}</s> <span class="chip chip--erro">anulado</span>
        </template>
        <template v-else-if="coluna.valor(linha) !== '' && coluna.valor(linha) != null">{{ coluna.valor(linha) }}</template>
        <span v-else class="apagado">—</span>
      </template>
    </GradeFin>
    <p class="gastos__total">
      Total da competência: <strong>R$ {{ dados.total }}</strong>
      · {{ validos.length }} {{ validos.length === 1 ? 'lançamento' : 'lançamentos' }}
    </p>

    <GavetaFin :aberta="!!gaveta" :titulo="gaveta && gaveta.modo === 'novo' ? 'Novo gasto' : (campos.descricao || 'Gasto')"
               :sub="gaveta && gaveta.gasto ? 'Lançado por ' + (gaveta.gasto.por || '—') : ''" @fechar="gaveta = null">
      <div v-if="gaveta" class="gastos__form">
        <p v-if="anulado" class="aviso aviso--atencao">
          Anulado em {{ quando(gaveta.gasto.anulado_em) }} por {{ gaveta.gasto.anulado_por || '—' }}: {{ gaveta.gasto.motivo_anulacao }}
        </p>
        <div class="gastos__par">
          <label class="campo">
            <span class="campo__rotulo">Data</span>
            <input v-model="campos.data" class="campo__entrada" name="data" type="date" :disabled="anulado" />
          </label>
          <label class="campo">
            <span class="campo__rotulo">Valor (R$)</span>
            <input v-model="campos.valor" class="campo__entrada" name="valor" type="text" inputmode="decimal"
                   placeholder="1.234,56" :disabled="anulado" />
          </label>
        </div>
        <label class="campo">
          <span class="campo__rotulo">Descrição</span>
          <input v-model="campos.descricao" class="campo__entrada" name="descricao" type="text" maxlength="300" :disabled="anulado" />
        </label>
        <div class="gastos__par">
          <label class="campo">
            <span class="campo__rotulo">Categoria</span>
            <select v-model="campos.categoria" class="campo__entrada" name="categoria" :disabled="anulado">
              <option value="" disabled>Escolha</option>
              <option v-for="c in opcoes.categorias" :key="c" :value="c">{{ c }}</option>
            </select>
          </label>
          <label class="campo">
            <span class="campo__rotulo">Centro de custo</span>
            <select v-model="campos.centro_custo" class="campo__entrada" name="centro_custo" :disabled="anulado">
              <option value="" disabled>Escolha</option>
              <option v-for="c in opcoes.centros_custo" :key="c" :value="c">{{ c }}</option>
            </select>
          </label>
        </div>
        <div class="gastos__par">
          <label class="campo">
            <span class="campo__rotulo">Fornecedor</span>
            <input v-model="campos.fornecedor" class="campo__entrada" name="fornecedor" type="text" maxlength="200" :disabled="anulado" />
          </label>
          <label class="campo">
            <span class="campo__rotulo">Forma de pagamento</span>
            <select v-model="campos.forma_pagamento" class="campo__entrada" name="forma_pagamento" :disabled="anulado">
              <option value="">—</option>
              <option v-for="f in opcoes.formas_pagamento" :key="f" :value="f">{{ f }}</option>
            </select>
          </label>
        </div>
        <label class="campo">
          <span class="campo__rotulo">Competência (vazio = a da data)</span>
          <input v-model="campos.competencia" class="campo__entrada" name="competencia_gasto" type="month" :disabled="anulado" />
        </label>
        <label class="campo">
          <span class="campo__rotulo">Observação</span>
          <textarea v-model="campos.observacao" class="campo__entrada" name="observacao" rows="3" maxlength="1000" :disabled="anulado"></textarea>
        </label>

        <p v-if="erroGaveta" class="aviso aviso--erro" role="alert">{{ erroGaveta }}</p>

        <div v-if="!anulado" class="gastos__acoes">
          <button type="button" class="botao botao--fantasma" @click="gaveta = null">Cancelar</button>
          <button type="button" class="botao botao--primario gastos__salvar" :disabled="salvando" @click="salvar">
            {{ salvando ? 'Salvando…' : 'Salvar' }}
          </button>
        </div>

        <div v-if="gaveta.modo === 'editar' && !anulado" class="gastos__anulacao">
          <label class="campo">
            <span class="campo__rotulo">Motivo da anulação</span>
            <input v-model="motivo" class="campo__entrada" name="motivo" type="text" maxlength="300" />
          </label>
          <button type="button" class="botao botao--perigo gastos__anular" :disabled="salvando" @click="anular">Anular</button>
        </div>
      </div>
    </GavetaFin>
  </div>
</template>

<style scoped>
.tela { display: flex; flex-direction: column; gap: var(--e-4); }
.tela__cabecalho { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.gastos__topo { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); margin-left: auto; }
.gastos__comp { display: inline-flex; align-items: center; gap: var(--e-2); font-size: var(--txt-sm); }
.gastos__comp input { width: auto; }
.gastos__anulados { display: inline-flex; align-items: center; gap: var(--e-1); font-size: var(--txt-sm); cursor: pointer; }
.gastos__exportar { white-space: nowrap; }
.gastos__novo { white-space: nowrap; }
.gastos__total { margin: var(--e-2) 0 0; color: var(--texto-fraco); font-size: var(--txt-sm); text-align: right; }
.gastos__form { display: flex; flex-direction: column; }
.gastos__par { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: var(--e-3); }
.gastos__acoes { display: flex; justify-content: flex-end; gap: var(--e-2); }
.gastos__salvar { min-width: 110px; }
.gastos__anulacao { display: flex; flex-direction: column; margin-top: var(--e-5); padding-top: var(--e-4); border-top: 1px solid var(--borda); }
.gastos__anular { align-self: flex-start; }
</style>
