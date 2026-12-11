<script setup>
/* ============================================================================
   A grade das telas do Financeiro migradas do FPSL (09/12/2026).

   🔵 É o `grade.js` do FPSL (o padrão que ele aprovou em 08/12, proposta 3)
   reescrito em Vue no estilo do MoviZap: busca + "Filtros" + "Ordenar"; abaixo
   o total e as etiquetas do que está aplicado; tabela com "Abrir"; paginação
   10, 25, 50, 100 e Todos, NASCENDO EM 10. Busca, filtro, ordem e página rodam
   no navegador sobre a lista inteira, como lá.

   🚨 NADA DE COMENTÁRIO NA TELA (dele: *"são inúteis e sujam tela"*): o que
   aparece é dado -- o total, o que está filtrado e as etiquetas.
   🚨 O CSV sai da lista FILTRADA E ORDENADA inteira, não só da página à vista.
   ============================================================================ */
import { computed, reactive, ref, watch } from 'vue'

import { baixarCsv } from './formatos.js'

const props = defineProps({
  /* [{ rotulo, largura?, valor(l), num?, forte? }] */
  colunas: { type: Array, required: true },
  linhas: { type: Array, default: () => [] },
  /* [{ chave, rotulo, tipo: 'select'|'texto', opcoes: [[v, r]] | fn(linhas), testar(l, v) }] */
  filtros: { type: Array, default: () => [] },
  /* [{ rotulo, comparar(a, b) }] */
  ordens: { type: Array, default: () => [] },
  texto: { type: Function, default: () => '' },
  placeholder: { type: String, default: 'Buscar' },
  rotuloTotal: { type: String, default: '' },
  carregando: { type: Boolean, default: false },
  erro: { type: String, default: '' },
  semAbrir: { type: Boolean, default: false },
  /* 🆕 10/12, dele: "seleção unitária e todos". Com `selecionavel`, cada linha
     ganha a caixa e o cabeçalho a de "todos" (das linhas FILTRADAS). Quem guarda
     a seleção é a tela: `marcado(l)` diz, `marcar`/`marcarTodos` pedem. */
  selecionavel: { type: Boolean, default: false },
  marcado: { type: Function, default: () => false },
  podeMarcar: { type: Function, default: () => true },
})
const emit = defineEmits(['abrir', 'semResultado', 'marcar', 'marcarTodos'])

const POR_PAGINA = [10, 25, 50, 100, 0]   // 0 = todos

const busca = ref('')
const ordem = ref(0)
const porPagina = ref(10)
const pagina = ref(1)
const painelAberto = ref(false)
const campos = reactive({})          // o que está digitado no painel
const aplicados = ref({})            // o que vale

function normal(s) {
  return String(s == null ? '' : s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
}

function opcoesDo(f) {
  return typeof f.opcoes === 'function' ? f.opcoes(props.linhas) : (f.opcoes || [])
}

const visiveis = computed(() => {
  const termos = normal(busca.value).split(/\s+/).filter(Boolean)
  const digitos = busca.value.replace(/\D/g, '')
  const lista = props.linhas.filter((l) => {
    if (termos.length) {
      const alvo = normal(props.texto(l))
      let ok = termos.every((t) => alvo.indexOf(t) >= 0)
      if (!ok && digitos.length >= 3) ok = alvo.replace(/\D/g, '').indexOf(digitos) >= 0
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

const filtrando = computed(() => Object.keys(aplicados.value).length || busca.value.trim())
const paginas = computed(() => {
  const por = porPagina.value || visiveis.value.length || 1
  return Math.max(1, Math.ceil(visiveis.value.length / por))
})
const inicio = computed(() => (porPagina.value ? (Math.min(pagina.value, paginas.value) - 1) * porPagina.value : 0))
const daPagina = computed(() => (porPagina.value
  ? visiveis.value.slice(inicio.value, inicio.value + porPagina.value)
  : visiveis.value))
const faixa = computed(() => {
  const n = visiveis.value.length
  if (!n) return '0 de 0'
  return `${inicio.value + 1}–${inicio.value + daPagina.value.length} de ${n}`
})
const etiquetas = computed(() => props.filtros
  .filter((f) => aplicados.value[f.chave] != null)
  .map((f) => {
    const v = aplicados.value[f.chave]
    const op = f.tipo === 'select' ? opcoesDo(f).find((o) => String(o[0]) === String(v)) : null
    return { chave: f.chave, texto: `${f.rotulo}: ${op ? op[1] : v}` }
  }))

let espera = null
function digitar(e) {
  clearTimeout(espera)
  const valor = e.target.value
  espera = setTimeout(() => { busca.value = valor; pagina.value = 1 }, 150)
}

/* 🆕 08/12 no FPSL: busca sem achado na lista pode ser coisa que só o servidor
   sabe achar (placa, série). A tela decide o que fazer. */
watch(visiveis, (lista) => {
  if (!lista.length && busca.value.trim().length >= 3) emit('semResultado', busca.value.trim())
})

function aplicar() {
  const a = {}
  for (const f of props.filtros) {
    const v = String(campos[f.chave] ?? '').trim()
    if (v) a[f.chave] = v
  }
  aplicados.value = a
  pagina.value = 1
}
function limpar() {
  for (const f of props.filtros) campos[f.chave] = ''
  aplicar()
}
function tirar(chave) {
  campos[chave] = ''
  const a = { ...aplicados.value }
  delete a[chave]
  aplicados.value = a
  pagina.value = 1
}

const marcaveis = computed(() => visiveis.value.filter((l) => props.podeMarcar(l)))
const todosMarcados = computed(() => marcaveis.value.length > 0 && marcaveis.value.every((l) => props.marcado(l)))
const colunasTotais = computed(() => props.colunas.length + 1 + (props.selecionavel ? 1 : 0))

function celula(c, l) {
  const v = c.valor(l)
  return v === '' || v == null ? null : v
}

function exportar(nome) {
  baixarCsv(nome || 'lista', [props.colunas.map((c) => c.rotulo)]
    .concat(visiveis.value.map((l) => props.colunas.map((c) => c.valor(l)))))
}

defineExpose({
  exportar,
  busca: () => busca.value.trim(),
  filtrosAplicados: () => ({ ...aplicados.value }),
  linhasVisiveis: () => visiveis.value.slice(),
})
</script>

<template>
  <div class="grade-fin">
    <section class="grade-fin__cab" aria-label="Busca e filtros">
      <div class="grade-fin__barra">
        <label class="grade-fin__busca">
          <i class="bi bi-search" aria-hidden="true"></i>
          <span class="so-leitor">Buscar</span>
          <input type="search" :placeholder="placeholder" @input="digitar" />
        </label>
        <button
          v-if="filtros.length"
          type="button"
          class="botao botao--contorno botao--pequeno"
          :aria-expanded="painelAberto"
          @click="painelAberto = !painelAberto"
        >
          <i class="bi bi-funnel" aria-hidden="true"></i> Filtros
          <span v-if="etiquetas.length" class="grade-fin__conta">{{ etiquetas.length }}</span>
        </button>
        <label v-if="ordens.length" class="grade-fin__ordem">
          Ordenar
          <select v-model.number="ordem" name="ordem">
            <option v-for="(o, i) in ordens" :key="o.rotulo" :value="i">{{ o.rotulo }}</option>
          </select>
        </label>
        <slot name="acoes" />
      </div>

      <div v-if="filtros.length && painelAberto" class="grade-fin__painel" @keydown.enter.prevent="aplicar">
        <label v-for="f in filtros" :key="f.chave" class="grade-fin__filtro">
          {{ f.rotulo }}
          <select v-if="f.tipo === 'select'" v-model="campos[f.chave]" :name="'f_' + f.chave">
            <option value="">Todos</option>
            <option v-for="o in opcoesDo(f)" :key="o[0]" :value="o[0]">{{ o[1] }}</option>
          </select>
          <input v-else v-model="campos[f.chave]" type="text" :name="'f_' + f.chave" />
        </label>
        <div class="grade-fin__painel-acoes">
          <button type="button" class="botao botao--fantasma botao--pequeno" @click="limpar">Limpar</button>
          <button type="button" class="botao botao--primario botao--pequeno" @click="aplicar">Aplicar</button>
        </div>
      </div>

      <div class="grade-fin__resumo">
        <strong>{{ filtrando ? `${visiveis.length} de ${linhas.length}` : linhas.length }} {{ rotuloTotal }}</strong>
        <span v-for="e in etiquetas" :key="e.chave" class="chip chip--acento">
          {{ e.texto }}
          <button type="button" class="grade-fin__tira" :aria-label="'Remover filtro ' + e.texto" @click="tirar(e.chave)">×</button>
        </span>
      </div>
    </section>

    <div class="cartao grade-fin__caixa">
      <div class="grade-fin__rolo">
        <table class="tabela">
          <thead>
            <tr>
              <th v-if="selecionavel" class="grade-fin__marca">
                <input type="checkbox" name="marcarTodos" aria-label="Marcar todos" :checked="todosMarcados"
                       :disabled="!marcaveis.length" @change="emit('marcarTodos', marcaveis, $event.target.checked)" />
              </th>
              <th v-for="c in colunas" :key="c.rotulo" :style="c.largura ? { width: c.largura } : null"
                  :class="{ 'grade-fin__num': c.num }">{{ c.rotulo }}</th>
              <th v-if="!semAbrir" class="grade-fin__acao">
                <slot name="cabecalho-acao"><span class="so-leitor">Ação</span></slot>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="carregando"><td :colspan="colunasTotais" class="apagado">Carregando…</td></tr>
            <tr v-else-if="erro"><td :colspan="colunasTotais" class="apagado">{{ erro }}</td></tr>
            <tr v-else-if="!daPagina.length"><td :colspan="colunasTotais" class="apagado">Nenhum resultado.</td></tr>
            <template v-else>
              <tr v-for="(l, i) in daPagina" :key="i">
                <td v-if="selecionavel" class="grade-fin__marca">
                  <input v-if="podeMarcar(l)" type="checkbox" name="marcar" aria-label="Marcar linha"
                         :checked="marcado(l)" @change="emit('marcar', l, $event.target.checked)" />
                  <span v-else class="apagado">—</span>
                </td>
                <td v-for="c in colunas" :key="c.rotulo"
                    :class="{ 'grade-fin__num': c.num, 'grade-fin__forte': c.forte }">
                  <slot name="celula" :coluna="c" :linha="l">
                    <template v-if="celula(c, l) !== null">{{ celula(c, l) }}</template>
                    <span v-else class="apagado">—</span>
                  </slot>
                </td>
                <td v-if="!semAbrir" class="grade-fin__acao">
                  <button type="button" class="botao botao--contorno botao--pequeno" @click="emit('abrir', l)">Abrir</button>
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
      <div class="grade-fin__rodape">
        <label>
          Exibir
          <select v-model.number="porPagina" name="porPagina" @change="pagina = 1">
            <option v-for="p in POR_PAGINA" :key="p" :value="p">{{ p || 'Todos' }}</option>
          </select>
        </label>
        <span class="grade-fin__faixa">{{ faixa }}</span>
        <button type="button" class="botao botao--icone botao--pequeno" aria-label="Página anterior"
                :disabled="!porPagina || pagina <= 1" @click="pagina--">‹</button>
        <button type="button" class="botao botao--icone botao--pequeno" aria-label="Próxima página"
                :disabled="!porPagina || pagina >= paginas" @click="pagina++">›</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* 🚨 10/12: `position: relative` SEGURA os `.so-leitor` (absolutos) dentro da
   grade. Sem pai posicionado eles caíam no documento, que passava a rolar além
   do <main>: a barra de status subia e sobrava espaço em branco (medido na
   Gerar: documento com 2.393 px numa janela de 900). */
.grade-fin { position: relative; display: flex; flex-direction: column; gap: var(--e-3); }
.grade-fin__marca { width: 1%; text-align: center; }
.grade-fin__marca input { width: 18px; height: 18px; cursor: pointer; }
.grade-fin__cab { display: flex; flex-direction: column; gap: var(--e-2); }
.grade-fin__barra { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); }
.grade-fin__busca {
  flex: 1;
  min-width: 240px;
  display: flex;
  align-items: center;
  gap: var(--e-2);
  padding: 0 var(--e-3);
  min-height: var(--altura-toque);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md);
  background: var(--superficie);
  color: var(--texto-fraco);
}
.grade-fin__busca input {
  flex: 1;
  border: 0;
  outline: 0;
  background: transparent;
  color: var(--texto);
  font-size: var(--txt-campo);
}
.grade-fin__ordem, .grade-fin__filtro, .grade-fin__rodape label {
  display: flex;
  align-items: center;
  gap: var(--e-2);
  font-size: var(--txt-sm);
  color: var(--texto-fraco);
}
.grade-fin__filtro { flex-direction: column; align-items: stretch; gap: var(--e-1); min-width: 180px; }
.grade-fin select, .grade-fin__filtro input {
  min-height: var(--altura-toque);
  padding: var(--e-1) var(--e-2);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md);
  background: var(--superficie);
  color: var(--texto);
  font-size: var(--txt-campo);
}
.grade-fin__conta {
  margin-left: var(--e-1);
  padding: 0 var(--e-2);
  border-radius: var(--r-full);
  background: var(--acento);
  color: var(--superficie);
  font-size: var(--txt-xs);
}
.grade-fin__painel {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: var(--e-3);
  padding: var(--e-3);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md);
  background: var(--superficie-2);
}
.grade-fin__painel-acoes { display: flex; gap: var(--e-2); margin-left: auto; }
.grade-fin__resumo { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); font-size: var(--txt-sm); }
.grade-fin__tira { border: 0; background: transparent; color: inherit; cursor: pointer; padding: 0 0 0 var(--e-1); }
.grade-fin__caixa { overflow: hidden; }
.grade-fin__rolo { overflow-x: auto; }
.grade-fin__num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.grade-fin__forte { font-weight: var(--peso-forte); }
.grade-fin__acao { width: 1%; white-space: nowrap; text-align: right; }
.grade-fin__rodape {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--e-3);
  padding: var(--e-2) var(--e-4);
  border-top: var(--borda-fina) solid var(--borda);
  font-size: var(--txt-sm);
}
.grade-fin__faixa { color: var(--texto-fraco); font-variant-numeric: tabular-nums; }
</style>
