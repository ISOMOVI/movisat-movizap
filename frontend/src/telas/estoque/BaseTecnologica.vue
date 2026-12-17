<script setup>
/* ============================================================================
   EST_1.4 — Estoque › Base tecnológica. 16/12/2026: passou para a BASE NOVA
   (`/api/estoque/base`). Até 15/12 lia o espelho do Harmonit no FPSL, vazio.

   Rastreadores (série, modelo, código do inventário, placa, chip) e chips
   (ICCID, linha, operadora, código, rastreador, placa) QUE ESTÃO NOS VEÍCULOS
   dos clientes -- a base que nasce da planilha da WESO, no FPSL interno.
   O que está fora de veículo é saldo do Inventário, por item (não por série).
   Padrão dele: cabeçalho + grade + ficha na gaveta, sem cartões no topo.
   🚨 A tela mostra o dado como veio, sem corrigir e sem comentar.
   ============================================================================ */
import { computed, onMounted, ref, watch } from 'vue'

import { api, ErroDeApi } from '../../api/cliente.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GavetaFin from '../financeiro/GavetaFin.vue'
import GradeFin from '../financeiro/GradeFin.vue'
import { porNome } from '../financeiro/formatos.js'

const tipo = ref('rastreador')
const dados = ref({ itens: [] })
const carregando = ref(true)
const erro = ref('')
const ficha = ref(null)

async function carregar() {
  carregando.value = true
  try {
    dados.value = await api.get('/api/estoque/base?tipo=' + tipo.value)
    erro.value = ''
  } catch (e) {
    erro.value = 'Não deu para carregar a base' + (e instanceof ErroDeApi ? ': ' + e.message : '.')
  } finally {
    carregando.value = false
  }
}
watch(tipo, () => { ficha.value = null; carregar() })

const COL_R = [
  { rotulo: 'Série', largura: '17%', valor: (r) => r.equipamento, forte: true },
  { rotulo: 'Modelo', valor: (r) => r.modelo || '' },
  { rotulo: 'Código', largura: '9%', valor: (r) => r.codigo || '' },
  { rotulo: 'Placa', largura: '13%', valor: (r) => r.placa || '' },
  { rotulo: 'Chip (ICCID)', largura: '22%', valor: (r) => r.numero_chip || '' },
]
const COL_C = [
  { rotulo: 'ICCID', largura: '22%', valor: (c) => c.numero_chip || '', forte: true },
  { rotulo: 'Linha', largura: '16%', valor: (c) => c.numero_linha || '' },
  { rotulo: 'Operadora', largura: '12%', valor: (c) => c.operadora || '' },
  { rotulo: 'Código', largura: '9%', valor: (c) => c.codigo || '' },
  { rotulo: 'Rastreador', valor: (c) => c.rastreador || '' },
  { rotulo: 'Placa', largura: '13%', valor: (c) => c.placa || '' },
]
const opcoesDe = (campo) => (ls) => [...new Set(ls.map((l) => l[campo]).filter(Boolean))].sort().map((m) => [m, m])
const colunas = computed(() => (tipo.value === 'chip' ? COL_C : COL_R))
const filtros = computed(() => (tipo.value === 'chip'
  ? [{ chave: 'operadora', rotulo: 'Operadora', tipo: 'select', opcoes: opcoesDe('operadora'), testar: (c, v) => c.operadora === v },
     { chave: 'iccid', rotulo: 'ICCID', tipo: 'select', opcoes: [['sem', 'Sem ICCID'], ['duplic', 'Marcado DUPLIC']],
      testar: (c, v) => (v === 'sem' ? !c.numero_chip : /DUPLIC/i.test(c.numero_chip || '')) },
     { chave: 'codigo', rotulo: 'Código', tipo: 'select', opcoes: [['sem', 'Sem código']], testar: (c) => !c.codigo }]
  : [{ chave: 'modelo', rotulo: 'Modelo', tipo: 'select', opcoes: opcoesDe('modelo'), testar: (r, v) => r.modelo === v },
     { chave: 'chip', rotulo: 'Chip', tipo: 'select', opcoes: [['sem', 'Sem chip']], testar: (r) => !r.numero_chip },
     { chave: 'codigo', rotulo: 'Código', tipo: 'select', opcoes: [['sem', 'Sem código']], testar: (r) => !r.codigo }]))
const ordens = computed(() => (tipo.value === 'chip'
  ? [{ rotulo: 'ICCID', comparar: (a, b) => porNome(a.numero_chip, b.numero_chip) },
     { rotulo: 'Placa', comparar: (a, b) => porNome(a.placa, b.placa) }]
  : [{ rotulo: 'Modelo', comparar: (a, b) => porNome(a.modelo, b.modelo) || porNome(a.equipamento, b.equipamento) },
     { rotulo: 'Série', comparar: (a, b) => porNome(a.equipamento, b.equipamento) },
     { rotulo: 'Placa', comparar: (a, b) => porNome(a.placa, b.placa) }]))
const textoDe = (l) => [l.equipamento, l.modelo, l.codigo, l.placa, l.numero_chip, l.numero_linha, l.rastreador, l.operadora].join(' ')

onMounted(carregar)
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Base tecnológica</h1>
      <AjudaDaTela>
        Os rastreadores e chips que estão nos veículos dos clientes, com o código do item no Inventário.
        Busque por série, ICCID, linha ou placa.
      </AjudaDaTela>
      <div class="est__topo">
        <label class="est__chave">
          Mostrar
          <select v-model="tipo" name="tipo" class="campo__entrada">
            <option value="rastreador">Rastreadores</option>
            <option value="chip">Chips</option>
          </select>
        </label>
      </div>
    </header>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <GradeFin
      :colunas="colunas"
      :linhas="dados.itens || []"
      :filtros="filtros"
      :ordens="ordens"
      :texto="textoDe"
      :placeholder="tipo === 'chip' ? 'ICCID, linha ou placa' : 'Série, placa ou chip'"
      :rotulo-total="tipo === 'chip' ? 'chips' : 'rastreadores'"
      :carregando="carregando"
      @abrir="(l) => (ficha = l)"
    />

    <GavetaFin :aberta="!!ficha" :titulo="ficha ? (tipo === 'chip' ? (ficha.numero_chip || 'Chip sem ICCID') : ficha.equipamento) : ''"
               :sub="ficha ? (tipo === 'chip' ? (ficha.operadora || '') : (ficha.modelo || '')) : ''"
               @fechar="ficha = null">
      <dl v-if="ficha && tipo !== 'chip'" class="est__dados">
        <div><dt>Série</dt><dd>{{ ficha.equipamento }}</dd></div>
        <div><dt>Modelo</dt><dd>{{ ficha.modelo || '—' }}</dd></div>
        <div><dt>Código no Inventário</dt><dd>{{ ficha.codigo || '—' }}</dd></div>
        <div><dt>Placa</dt><dd>{{ ficha.placa || '—' }}</dd></div>
        <div><dt>Chip (ICCID)</dt><dd>{{ ficha.numero_chip || '—' }}</dd></div>
      </dl>
      <dl v-else-if="ficha" class="est__dados">
        <div><dt>ICCID</dt><dd>{{ ficha.numero_chip || '—' }}</dd></div>
        <div><dt>Linha</dt><dd>{{ ficha.numero_linha || '—' }}</dd></div>
        <div><dt>Operadora</dt><dd>{{ ficha.operadora || '—' }}</dd></div>
        <div><dt>Código no Inventário</dt><dd>{{ ficha.codigo || '—' }}</dd></div>
        <div><dt>Rastreador</dt><dd>{{ ficha.rastreador || '—' }}</dd></div>
        <div><dt>Placa</dt><dd>{{ ficha.placa || '—' }}</dd></div>
      </dl>
    </GavetaFin>
  </div>
</template>

<style scoped>
.tela { display: flex; flex-direction: column; gap: var(--e-4); }
.tela__cabecalho { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.est__topo { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-3); margin-left: auto; }
.est__chave { display: inline-flex; align-items: center; gap: var(--e-2); font-size: var(--txt-sm); }
.est__dados { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: var(--e-2); margin: 0; }
.est__dados dt { color: var(--texto-fraco); font-size: var(--txt-sm); }
.est__dados dd { margin: 0; word-break: break-all; }
</style>
