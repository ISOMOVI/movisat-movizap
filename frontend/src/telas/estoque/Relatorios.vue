<script setup>
/* ============================================================================
   EST_1.5 — Estoque › Relatórios. 16/12/2026: passou para a BASE NOVA
   (`/api/estoque/relatorios`). Até 15/12 lia o estoque do FPSL, vazio.

   Leituras prontas, uma por vez, na grade padrão: fora de veículo por item
   (o saldo do Inventário dos rastreadores), instalados por modelo (a base dos
   veículos), saldo por estado, danificados e chips. Na linha do modelo
   instalado a ficha lista os aparelhos por série; fora de veículo é quantidade
   por item (a base nova não guarda série de aparelho em estoque).
   Sem cartões de resumo no topo (padrão dele).
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'

import { api, ErroDeApi } from '../../api/cliente.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GavetaFin from '../financeiro/GavetaFin.vue'
import GradeFin from '../financeiro/GradeFin.vue'
import { porNome } from '../financeiro/formatos.js'

const RELATORIOS = [
  ['fora', 'Fora de veículo por item'],
  ['instalados', 'Instalados por modelo'],
  ['estado', 'Saldo por estado'],
  ['danificados', 'Danificados'],
  ['chips', 'Chips'],
]
const qual = ref('fora')
const dados = ref(null)
const carregando = ref(true)
const erro = ref('')
const ficha = ref(null)
const aparelhos = ref([])
const erroFicha = ref('')
const textoDoErro = (e) => (e instanceof ErroDeApi ? e.message : 'sem resposta do servidor')

async function carregar() {
  carregando.value = true
  try {
    dados.value = await api.get('/api/estoque/relatorios')
    erro.value = ''
  } catch (e) {
    erro.value = 'Não deu para carregar os relatórios: ' + textoDoErro(e)
  } finally {
    carregando.value = false
  }
}

const linhas = computed(() => {
  const d = dados.value
  if (!d) return []
  if (qual.value === 'fora') return d.fora_de_veiculo_por_modelo.map((x) => ({ nome: x.modelo, quantidade: x.quantidade }))
  if (qual.value === 'instalados') return d.instalados_por_modelo.map((x) => ({ nome: x.modelo, quantidade: x.quantidade }))
  if (qual.value === 'estado') return d.saldo_por_estado.map((x) => ({ nome: x.rotulo, quantidade: x.quantidade }))
  if (qual.value === 'danificados') return d.danificados.map((x) => ({ nome: x.descricao || x.item_ref, quantidade: x.quantidade }))
  return [{ nome: 'Em rastreador', quantidade: d.chips_em_rastreador }, { nome: 'Em estoque', quantidade: d.chips_em_estoque }]
})
const COLUNAS = [
  { rotulo: 'Descrição', valor: (l) => l.nome, forte: true },
  { rotulo: 'Quantidade', largura: '14%', num: true, valor: (l) => String(l.quantidade) },
]
const ORDENS = [
  { rotulo: 'Maior quantidade', comparar: (a, b) => b.quantidade - a.quantidade },
  { rotulo: 'Descrição (A–Z)', comparar: (a, b) => porNome(a.nome, b.nome) },
]
const abreFicha = computed(() => qual.value === 'instalados')

async function abrir(l) {
  ficha.value = l
  aparelhos.value = []
  erroFicha.value = ''
  try {
    const r = await api.get('/api/estoque/base?tipo=rastreador')
    aparelhos.value = (r.itens || []).filter((a) => (a.modelo || '(sem modelo)') === l.nome)
  } catch (e) {
    erroFicha.value = 'Não deu para listar os aparelhos: ' + textoDoErro(e)
  }
}

onMounted(carregar)
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Relatórios</h1>
      <AjudaDaTela>
        Leituras do estoque: rastreadores fora de veículo por item e instalados por modelo, saldo
        por estado, danificados e chips. Na linha do modelo instalado, a ficha lista os aparelhos.
      </AjudaDaTela>
      <div class="est__topo">
        <label class="est__chave">
          Relatório
          <select v-model="qual" name="relatorio" class="campo__entrada">
            <option v-for="[v, r] in RELATORIOS" :key="v" :value="v">{{ r }}</option>
          </select>
        </label>
      </div>
    </header>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <GradeFin
      :colunas="COLUNAS"
      :linhas="linhas"
      :ordens="ORDENS"
      :texto="(l) => l.nome"
      placeholder="Descrição"
      rotulo-total="linhas"
      :carregando="carregando"
      :sem-abrir="!abreFicha"
      @abrir="abrir"
    />

    <GavetaFin :aberta="!!ficha" :titulo="ficha ? ficha.nome : ''"
               :sub="ficha ? ficha.quantidade + ' instalados' : ''"
               @fechar="ficha = null">
      <p v-if="erroFicha" class="aviso aviso--erro" role="alert">{{ erroFicha }}</p>
      <table v-if="ficha" class="tabela">
        <thead><tr><th>Série</th><th>Placa</th><th>Chip (ICCID)</th></tr></thead>
        <tbody>
          <tr v-for="a in aparelhos" :key="a.equipamento">
            <td>{{ a.equipamento }}</td><td>{{ a.placa || '—' }}</td><td>{{ a.numero_chip || '—' }}</td>
          </tr>
        </tbody>
      </table>
    </GavetaFin>
  </div>
</template>

<style scoped>
.tela { display: flex; flex-direction: column; gap: var(--e-4); }
.tela__cabecalho { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.est__topo { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-3); margin-left: auto; }
.est__chave { display: inline-flex; align-items: center; gap: var(--e-2); font-size: var(--txt-sm); }
</style>
