<script setup>
/* ============================================================================
   EST_1.4 — Estoque › Base tecnológica (09/12/2026). Dados no FPSL (espelho
   de LEITURA do Harmonit), pela ponte.

   Rastreadores (série, modelo, instalado ou fora de veículo, placa, chip) e
   chips (ICCID, linha, em rastreador ou solto). 🔵 Dele: correções (chip sem
   ICCID, ICCID "DUPLIC") "nascem zeradas, depois conciliamos com as
   planilhas" -- a tela mostra o dado como veio, sem corrigir.
   Padrão dele: cabeçalho + grade + ficha na gaveta, sem cartões no topo.
   ============================================================================ */
import { computed, onMounted, ref, watch } from 'vue'

import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GavetaFin from '../financeiro/GavetaFin.vue'
import GradeFin from '../financeiro/GradeFin.vue'
import { porNome, textoDoErro } from '../financeiro/formatos.js'

const tipo = ref('rastreador')
const dados = ref({ itens: [] })
const carregando = ref(true)
const erro = ref('')
const ficha = ref(null)

async function carregar() {
  carregando.value = true
  try {
    dados.value = await fpsl.get('estoque/base?tipo=' + tipo.value)
    erro.value = ''
  } catch (e) {
    erro.value = 'Não deu para carregar a base: ' + textoDoErro(e)
  } finally {
    carregando.value = false
  }
}
watch(tipo, () => { ficha.value = null; carregar() })

const COL_R = [
  { rotulo: 'Série', largura: '16%', valor: (r) => r.equipamento, forte: true },
  { rotulo: 'Modelo', valor: (r) => r.modelo || '' },
  { rotulo: 'Situação', largura: '15%', valor: (r) => (r.instalado ? 'Instalado' : 'Fora de veículo') },
  { rotulo: 'Placa', largura: '12%', valor: (r) => r.placa || '' },
  { rotulo: 'Chip (ICCID)', largura: '22%', valor: (r) => r.numero_chip || '' },
]
const COL_C = [
  { rotulo: 'ICCID', largura: '26%', valor: (c) => c.numero_chip || '', forte: true },
  { rotulo: 'Linha', largura: '18%', valor: (c) => c.numero_linha || '' },
  { rotulo: 'Operadora', largura: '12%', valor: (c) => (c.operadora_id ? String(c.operadora_id) : '') },
  { rotulo: 'Situação', largura: '15%', valor: (c) => (c.rastreador ? 'Em rastreador' : 'Solto') },
  { rotulo: 'Rastreador', valor: (c) => c.rastreador || '' },
]
const colunas = computed(() => (tipo.value === 'chip' ? COL_C : COL_R))
const filtros = computed(() => (tipo.value === 'chip'
  ? [{ chave: 'sit', rotulo: 'Situação', tipo: 'select', opcoes: [['solto', 'Solto'], ['em', 'Em rastreador']],
      testar: (c, v) => (v === 'solto' ? !c.rastreador : !!c.rastreador) },
     { chave: 'iccid', rotulo: 'ICCID', tipo: 'select', opcoes: [['sem', 'Sem ICCID'], ['duplic', 'Marcado DUPLIC']],
      testar: (c, v) => (v === 'sem' ? !c.numero_chip : /DUPLIC/i.test(c.numero_chip || '')) }]
  : [{ chave: 'sit', rotulo: 'Situação', tipo: 'select', opcoes: [['fora', 'Fora de veículo'], ['inst', 'Instalado']],
      testar: (r, v) => (v === 'fora' ? !r.instalado : r.instalado) },
     { chave: 'modelo', rotulo: 'Modelo', tipo: 'select',
       opcoes: (ls) => [...new Set(ls.map((r) => r.modelo).filter(Boolean))].sort().map((m) => [m, m]),
       testar: (r, v) => r.modelo === v }]))
const ordens = computed(() => (tipo.value === 'chip'
  ? [{ rotulo: 'ICCID', comparar: (a, b) => porNome(a.numero_chip, b.numero_chip) }]
  : [{ rotulo: 'Modelo', comparar: (a, b) => porNome(a.modelo, b.modelo) || porNome(a.equipamento, b.equipamento) },
     { rotulo: 'Série', comparar: (a, b) => porNome(a.equipamento, b.equipamento) }]))
const textoDe = (l) => [l.equipamento, l.modelo, l.placa, l.numero_chip, l.numero_linha, l.rastreador].join(' ')

onMounted(carregar)
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Base tecnológica</h1>
      <AjudaDaTela>
        Os rastreadores e chips como estão no Harmonit, lidos pelo espelho do estoque.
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
      :placeholder="tipo === 'chip' ? 'ICCID ou linha' : 'Série, placa ou chip'"
      :rotulo-total="tipo === 'chip' ? 'chips' : 'rastreadores'"
      :carregando="carregando"
      @abrir="(l) => (ficha = l)"
    />

    <GavetaFin :aberta="!!ficha" :titulo="ficha ? (tipo === 'chip' ? (ficha.numero_chip || 'Chip sem ICCID') : ficha.equipamento) : ''"
               :sub="ficha ? (tipo === 'chip' ? (ficha.rastreador ? 'Em rastreador' : 'Solto') : (ficha.modelo || '')) : ''"
               @fechar="ficha = null">
      <dl v-if="ficha && tipo !== 'chip'" class="est__dados">
        <div><dt>Série</dt><dd>{{ ficha.equipamento }}</dd></div>
        <div><dt>Modelo</dt><dd>{{ ficha.modelo || '—' }}</dd></div>
        <div><dt>Situação</dt><dd>{{ ficha.instalado ? 'Instalado' : 'Fora de veículo' }}</dd></div>
        <div><dt>Placa</dt><dd>{{ ficha.placa || '—' }}</dd></div>
        <div><dt>Chip (ICCID)</dt><dd>{{ ficha.numero_chip || '—' }}</dd></div>
        <div><dt>Linha</dt><dd>{{ ficha.numero_linha || '—' }}</dd></div>
        <div><dt>Id no Harmonit</dt><dd>{{ ficha.harmonit_id }}</dd></div>
      </dl>
      <dl v-else-if="ficha" class="est__dados">
        <div><dt>ICCID</dt><dd>{{ ficha.numero_chip || '—' }}</dd></div>
        <div><dt>Linha</dt><dd>{{ ficha.numero_linha || '—' }}</dd></div>
        <div><dt>Operadora</dt><dd>{{ ficha.operadora_id || '—' }}</dd></div>
        <div><dt>Rastreador</dt><dd>{{ ficha.rastreador || '—' }}</dd></div>
        <div><dt>Id no Harmonit</dt><dd>{{ ficha.harmonit_id }}</dd></div>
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
