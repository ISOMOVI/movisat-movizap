<script setup>
/* ============================================================================
   OPE_1.1 › Relatório. 14/12/2026. Raspagem do hControl, seção 5: filtro por
   Nome/Razão social e período de abertura (atalhos), seletor No prazo / Em
   atraso / Finalizadas, a grade e, por OS, o detalhe "Material/Serviço".
   ============================================================================ */
import { onMounted, reactive, ref } from 'vue'

import { interno } from '../../api/fpslInterno.js'
import { baixarCsv, dataCurta, txt } from './osUtil.js'

const p2 = (n) => String(n).padStart(2, '0')
const dia = (d) => `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`
const ha = (n) => { const d = new Date(); d.setDate(d.getDate() - n); return dia(d) }
function periodo(qual) {
  const h = new Date()
  if (qual === 'hoje') return [dia(h), dia(h)]
  if (qual === 'ano') return [`${h.getFullYear()}-01-01`, `${h.getFullYear()}-12-31`]
  if (qual.startsWith('d')) return [ha(Number(qual.slice(1))), dia(h)]
  return [`${h.getFullYear()}-${p2(h.getMonth() + 1)}-01`, dia(new Date(h.getFullYear(), h.getMonth() + 1, 0))]
}
const PERIODOS = [['mes', 'Este mês'], ['hoje', 'Hoje'], ['d7', 'Últimos 7 dias'], ['d30', 'Últimos 30 dias'], ['d60', 'Últimos 60 dias'], ['d90', 'Últimos 90 dias'], ['ano', 'Este ano']]
const PRAZOS = [['abertas', 'No prazo e em atraso'], ['no_prazo', 'No prazo'], ['em_atraso', 'Em atraso'], ['finalizadas', 'Finalizadas']]
const f = reactive({ cliente: '', periodo: 'mes', prazo: 'abertas' })
const itens = ref([]); const erro = ref(''); const carregando = ref(false)

async function buscar() {
  erro.value = ''; carregando.value = true
  try {
    const [de, ate] = periodo(f.periodo)
    const base = new URLSearchParams({ abertura_de: de, abertura_ate: ate, com_itens: '1', limite: '1000' })
    if (f.cliente.trim()) base.set('cliente', f.cliente.trim())
    const pedir = async (prazo) => { const q = new URLSearchParams(base); q.set('prazo', prazo); return (await interno.get('os?' + q.toString())).itens }
    itens.value = f.prazo === 'abertas' ? [...await pedir('no_prazo'), ...await pedir('em_atraso')].sort((a, b) => b.numero - a.numero) : await pedir(f.prazo)
  } catch (e) { erro.value = txt(e) } finally { carregando.value = false }
}
function exportar() {
  const linhas = []
  for (const o of itens.value) {
    linhas.push([o.numero, o.tipo, dataCurta(o.solicitado_em), o.cliente_nome, o.status, o.problema, o.produto_descricao, o.descricao || '', '', '', '', ''])
    for (const i of o.itens || []) linhas.push([o.numero, '', '', '', '', '', '', '', i.tipo, i.codigo, i.descricao, i.quantidade])
  }
  baixarCsv('relatorio_os.csv', ['Nº da OS', 'Tipo', 'Data', 'Cliente', 'Status', 'Problema', 'Produto/Serviço', 'Descrição detalhada', 'Item: tipo', 'Item: código', 'Item: descrição', 'Item: quantidade'], linhas)
}
const imprimir = () => window.print()
onMounted(buscar)
</script>

<template>
  <section>
    <p v-if="erro" class="aviso aviso--erro os__erro" role="alert">{{ erro }}</p>
    <form class="cartao os__bloco" @submit.prevent="buscar">
      <div class="os__grupo" style="align-items:flex-end">
        <label class="os__campo" style="flex:1 1 240px">Nome / Razão social<input v-model="f.cliente" type="text"></label>
        <label class="os__campo">Abertura<select v-model="f.periodo" @change="buscar"><option v-for="p in PERIODOS" :key="p[0]" :value="p[0]">{{ p[1] }}</option></select></label>
        <div class="os__seg" role="group" aria-label="Prazo"><button v-for="p in PRAZOS" :key="p[0]" type="button" :aria-pressed="f.prazo === p[0]" @click="f.prazo = p[0]; buscar()">{{ p[1] }}</button></div>
        <button type="submit" class="botao botao--primario botao--pequeno">Buscar</button>
        <button type="button" class="botao botao--contorno botao--pequeno" @click="imprimir">Imprimir</button>
        <button type="button" class="botao botao--contorno botao--pequeno" @click="exportar">Exportar</button>
      </div>
    </form>

    <p v-if="carregando" class="apagado">Carregando…</p>
    <div v-else class="cartao os__rolavel">
      <table class="tabela">
        <thead><tr><th>Nº da OS</th><th>Tipo</th><th>Data</th><th>Cliente</th><th>Status</th><th>Problema</th><th>Produto/Serviço</th><th>Descrição detalhada</th></tr></thead>
        <tbody>
          <template v-for="o in itens" :key="o.numero">
            <tr><td><strong>{{ o.numero }}</strong></td><td>{{ o.tipo }}</td><td class="os__nq">{{ dataCurta(o.solicitado_em) }}</td><td>{{ o.cliente_nome }}</td><td>{{ o.status }}</td><td>{{ o.problema }}</td><td>{{ o.produto_descricao }}</td><td>{{ o.descricao }}</td></tr>
            <tr v-if="(o.itens || []).length" class="os__grupo-linha"><td colspan="8">OS Nº {{ o.numero }} — Material/Serviço
              <table class="tabela os__sub"><thead><tr><th>Tipo</th><th>Código</th><th>Descrição</th><th>Quantidade</th></tr></thead>
                <tbody><tr v-for="(i, n) in o.itens" :key="n"><td>{{ i.tipo }}</td><td class="os__mono">{{ i.codigo }}</td><td>{{ i.descricao }}</td><td>{{ i.quantidade }}</td></tr></tbody></table></td></tr>
          </template>
          <tr v-if="!itens.length"><td colspan="8" class="os__fraco">Nenhuma OS neste período.</td></tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped src="./os.css"></style>
