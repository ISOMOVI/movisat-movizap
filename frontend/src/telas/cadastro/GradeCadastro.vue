<script setup>
/* ============================================================================
   A grade das telas do CADASTRO migradas do FPSL (09/12/2026).

   É o MESMO contrato da `criarGrade` do FPSL (`fpsl_weso/frontend/grade.js`),
   que ele aprovou em 08/12 como "o padrão": busca + Filtros + Ordenar no topo;
   o total e as etiquetas do que está aplicado; tabela com "Abrir"; paginação
   10/25/50/100/Todos NASCENDO EM 10; CSV da lista FILTRADA E ORDENADA inteira.
   O que muda é a roupa: classes e tokens do MoviZap.

   ⚠️ A busca casa todos os termos sem acento; com 3+ dígitos casa também só os
   dígitos (quem cola um CNPJ com ponto e barra acha a linha).
   ============================================================================ */
import { computed, ref, watch } from 'vue'

const props = defineProps({
  linhas: { type: Array, default: () => [] },
  colunas: { type: Array, required: true },      // [{ rotulo, valor(l), classe?, largura?, nota?(l) }]
  filtros: { type: Array, default: () => [] },   // [{ chave, rotulo, tipo, opcoes, testar(l,v), placeholder? }]
  ordens: { type: Array, default: () => [] },    // [{ rotulo, comparar(a,b) }]
  texto: { type: Function, required: true },     // l -> texto pesquisável
  placeholder: { type: String, default: 'Buscar' },
  rotuloTotal: { type: String, default: '' },
  carregando: { type: Boolean, default: false },
  erro: { type: String, default: '' },
})
const emit = defineEmits(['abrir'])

const POR_PAGINA = [10, 25, 50, 100, 0]   // 0 = todos

const semAcento = (s) => String(s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

const digitado = ref('')
const busca = ref('')
let espera = null
watch(digitado, (v) => {
  clearTimeout(espera)
  espera = setTimeout(() => { busca.value = v; pagina.value = 1 }, 150)
})

const painelAberto = ref(false)
const rascunho = ref({})        // o que está nos campos do painel
const aplicados = ref({})       // o que vale
const ordem = ref(0)
const porPagina = ref(10)
const pagina = ref(1)

function opcoesDo(f) {
  return typeof f.opcoes === 'function' ? f.opcoes(props.linhas) : (f.opcoes || [])
}

function aplicar() {
  const novos = {}
  for (const f of props.filtros) {
    const v = String(rascunho.value[f.chave] ?? '').trim()
    if (v) novos[f.chave] = v
  }
  aplicados.value = novos
  pagina.value = 1
}
function limpar() {
  rascunho.value = {}
  aplicar()
}
function tirar(chave) {
  const r = { ...rascunho.value }
  delete r[chave]
  rascunho.value = r
  aplicar()
}

function rotuloDoValor(f, v) {
  if (f.tipo === 'data') return v.split('-').reverse().join('/')
  if (f.tipo !== 'select') return v
  const o = opcoesDo(f).find((x) => String(x[0]) === v)
  return o ? o[1] : v
}

const visiveis = computed(() => {
  const termos = semAcento(busca.value).split(/\s+/).filter(Boolean)
  const digitos = busca.value.replace(/\D/g, '')
  const lista = props.linhas.filter((l) => {
    if (termos.length) {
      const alvo = semAcento(props.texto(l))
      let ok = termos.every((t) => alvo.includes(t))
      if (!ok && digitos.length >= 3) ok = alvo.replace(/\D/g, '').includes(digitos)
      if (!ok) return false
    }
    return props.filtros.every((f) => {
      const v = aplicados.value[f.chave]
      return v == null || v === '' || f.testar(l, v)
    })
  })
  const o = props.ordens[ordem.value]
  if (o) lista.sort(o.comparar)
  return lista
})

const filtrando = computed(() => Object.keys(aplicados.value).length > 0 || busca.value.trim() !== '')
const paginas = computed(() => Math.max(1, Math.ceil(visiveis.value.length / (porPagina.value || visiveis.value.length || 1))))
watch(paginas, (n) => { if (pagina.value > n) pagina.value = n })
const inicio = computed(() => (pagina.value - 1) * (porPagina.value || 0))
const daPagina = computed(() => (porPagina.value
  ? visiveis.value.slice(inicio.value, inicio.value + porPagina.value)
  : visiveis.value))
const faixa = computed(() => {
  const n = visiveis.value.length
  if (!n) return '0 de 0'
  const fim = porPagina.value ? Math.min(n, inicio.value + porPagina.value) : n
  return `${inicio.value + 1}–${fim} de ${n}`
})

function celula(c, l) {
  const v = c.valor(l)
  return v === '' || v == null ? '—' : v
}

/* O CSV sai da lista FILTRADA E ORDENADA inteira, não só da página à vista. */
function exportar(nome) {
  const linhas = [props.colunas.map((c) => c.rotulo)]
    .concat(visiveis.value.map((l) => props.colunas.map((c) => c.valor(l))))
  const csv = '﻿' + linhas
    .map((r) => r.map((v) => `"${String(v ?? '').replace(/"/g, '""')}"`).join(';'))
    .join('\r\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  a.download = `${nome || 'lista'}.csv`
  document.body.appendChild(a)
  a.click()
  a.remove()
}

defineExpose({ exportar })
</script>

<template>
  <section class="cartao gcad">
    <div class="cartao__corpo gcad__topo">
      <label class="gcad__busca">
        <i class="bi bi-search" aria-hidden="true"></i>
        <input v-model="digitado" class="campo__entrada" type="search"
               :placeholder="placeholder" :aria-label="placeholder" />
      </label>
      <button v-if="filtros.length" type="button" class="botao botao--contorno"
              :aria-expanded="painelAberto" @click="painelAberto = !painelAberto">
        <i class="bi bi-funnel" aria-hidden="true"></i> Filtros
        <span v-if="Object.keys(aplicados).length" class="chip chip--acento">{{ Object.keys(aplicados).length }}</span>
      </button>
      <label v-if="ordens.length" class="gcad__ordem">
        <span class="pequeno fraco">Ordenar</span>
        <select v-model.number="ordem" class="campo__entrada">
          <option v-for="(o, i) in ordens" :key="o.rotulo" :value="i">{{ o.rotulo }}</option>
        </select>
      </label>
    </div>

    <div v-if="painelAberto && filtros.length" class="cartao__corpo gcad__painel"
         @keydown.enter.prevent="aplicar">
      <label v-for="f in filtros" :key="f.chave" class="gcad__filtro">
        <span class="pequeno fraco">{{ f.rotulo }}</span>
        <select v-if="f.tipo === 'select'" v-model="rascunho[f.chave]" class="campo__entrada">
          <option value="">Todos</option>
          <option v-for="o in opcoesDo(f)" :key="o[0]" :value="String(o[0])">{{ o[1] }}</option>
        </select>
        <input v-else v-model="rascunho[f.chave]" class="campo__entrada"
               :type="f.tipo === 'data' ? 'date' : 'text'" :placeholder="f.placeholder || ''" />
      </label>
      <div class="linha gcad__acoes">
        <button type="button" class="botao botao--primario" @click="aplicar">Aplicar</button>
        <button type="button" class="botao botao--fantasma" @click="limpar">Limpar</button>
      </div>
    </div>

    <div class="cartao__corpo gcad__resumo">
      <strong>{{ filtrando ? `${visiveis.length} de ${linhas.length}` : linhas.length }} {{ rotuloTotal }}</strong>
      <span v-for="f in filtros.filter((x) => aplicados[x.chave] != null)" :key="f.chave" class="chip">
        {{ f.rotulo }}: {{ rotuloDoValor(f, aplicados[f.chave]) }}
        <button type="button" class="gcad__tira" :aria-label="`Remover filtro ${f.rotulo}`" @click="tirar(f.chave)">×</button>
      </span>
    </div>

    <div class="tabela--rolavel">
      <table class="tabela">
        <thead>
          <tr>
            <th v-for="c in colunas" :key="c.rotulo" scope="col" :style="c.largura ? { width: c.largura } : null">{{ c.rotulo }}</th>
            <th scope="col"><span class="gcad__oculto">Abrir</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="carregando"><td :colspan="colunas.length + 1" class="apagado">Lendo…</td></tr>
          <tr v-else-if="erro"><td :colspan="colunas.length + 1" class="gcad__erro">{{ erro }}</td></tr>
          <tr v-else-if="!daPagina.length"><td :colspan="colunas.length + 1" class="apagado">Nenhum resultado.</td></tr>
          <template v-else>
            <tr v-for="(l, i) in daPagina" :key="i">
              <td v-for="c in colunas" :key="c.rotulo" :class="c.classe">
                {{ celula(c, l) }}
                <span v-if="c.nota && c.nota(l)" class="gcad__nota">{{ c.nota(l) }}</span>
              </td>
              <td class="gcad__abrir">
                <button type="button" class="botao botao--contorno botao--pequeno" @click="emit('abrir', l)">Abrir</button>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>

    <div class="cartao__corpo gcad__rodape">
      <label class="linha pequeno">Exibir
        <select v-model.number="porPagina" class="campo__entrada gcad__por" @change="pagina = 1">
          <option v-for="n in POR_PAGINA" :key="n" :value="n">{{ n || 'Todos' }}</option>
        </select>
      </label>
      <span class="pequeno fraco">{{ faixa }}</span>
      <button type="button" class="botao botao--fantasma botao--pequeno" aria-label="Página anterior"
              :disabled="pagina <= 1 || !porPagina" @click="pagina -= 1">‹</button>
      <button type="button" class="botao botao--fantasma botao--pequeno" aria-label="Próxima página"
              :disabled="pagina >= paginas || !porPagina" @click="pagina += 1">›</button>
    </div>
  </section>
</template>

<style scoped>
.gcad { overflow: hidden; }
.gcad__topo { display: flex; flex-wrap: wrap; gap: var(--e-3); align-items: center; }
.gcad__busca { display: flex; align-items: center; gap: var(--e-2); flex: 1 1 18rem; }
.gcad__busca .campo__entrada { flex: 1; }
.gcad__ordem { display: flex; align-items: center; gap: var(--e-2); }
.gcad__painel {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: var(--e-3);
  border-top: var(--borda-fina) solid var(--borda);
  background: var(--superficie-2);
}
.gcad__filtro { display: flex; flex-direction: column; gap: var(--e-1); }
.gcad__acoes { grid-column: 1 / -1; }
.gcad__resumo {
  display: flex; flex-wrap: wrap; gap: var(--e-2); align-items: center;
  padding-top: 0; padding-bottom: var(--e-2);
}
.gcad__tira { border: 0; background: none; cursor: pointer; color: var(--texto-fraco); padding: 0 0 0 var(--e-1); }
.gcad__erro { color: var(--erro); }
/* A nota da célula é COMENTÁRIO SUTIL (dele, 09/12, sobre a origem da ficha):
   pequena e apagada, nunca selo colorido. */
.gcad__nota { display: block; font-size: var(--txt-xs); color: var(--texto-apagado); }
.gcad__abrir { width: 1%; white-space: nowrap; text-align: right; }
.gcad__rodape { display: flex; align-items: center; justify-content: flex-end; gap: var(--e-3); flex-wrap: wrap; }
.gcad__por { width: auto; min-height: 0; padding: var(--e-1) var(--e-2); }
.gcad__oculto { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
</style>
