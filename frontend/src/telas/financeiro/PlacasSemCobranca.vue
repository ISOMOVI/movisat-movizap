<!-- ===========================================================================
  Placas ativas sem cobrança -> "Incluir na cobrança" (10/12/2026, F12).

  🔵 Dele: "6+187 acho que sim". A tela é a FERRAMENTA: quem senta decide a
  competência de início, o valor de cada placa e o lote. Nada grava sem o
  resumo confirmado (N placas · R$ soma/mês), e o servidor recusa se o resumo
  não bater com o lote.

  Rotas: FPSL `/painel/api/car/entrar-cobranca-1012/*`, pela ponte (`car`).
  Regra inteira em `fpsl_weso/painel/c6_entrar_cobranca_1012.py`.
  🚨 Dinheiro é TEXTO brasileiro; a soma local é em inteiros (1/10.000) e o
  número que vale é o do servidor, mostrado no resumo antes de gravar.
=========================================================================== -->
<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { fpsl } from '../../api/fpsl.js'
import { deCentavos, din, isoCurto, textoDoErro } from './formatos.js'

const BASE = 'car/entrar-cobranca-1012/'

const carregando = ref(true)
const erro = ref('')
const feito = ref('')
const dados = ref({ competencia_padrao: '', placas: [], separadas: [], entraram: [] })
const competencia = ref('')
const busca = ref('')
const marcadas = reactive({})     // chave -> true
const valores = reactive({})      // chave -> texto digitado
const resumo = ref(null)          // o que o servidor conferiu (abre a confirmação)
const enviando = ref(false)

const chave = (p) => p.cnpj + '|' + p.placa_chave

/* "1.234,5678" / "89.90" -> inteiro em 1/10.000; inválido ou <= 0 -> null */
function dezMil(txt) {
  let s = String(txt == null ? '' : txt).trim().replace(/R\$|\s/g, '')
  if (!s) return null
  s = s.includes(',') ? s.replace(/\./g, '').replace(',', '.') : s
  if (!/^\d+(\.\d{1,4})?$/.test(s)) return null
  const n = Math.round(Number(s) * 10000)
  return n > 0 ? n : null
}

const ROTULO_GRUPO = { planilha_parou: 'planilha parou', sem_linha: 'sem linha na planilha' }

function competencias() {
  const base = dados.value.competencia_padrao
  if (!base) return []
  let [a, m] = base.split('-').map(Number)
  const lista = []
  for (let i = 0; i < 12; i++) {
    lista.push(`${a}-${String(m).padStart(2, '0')}`)
    m += 1
    if (m > 12) { m = 1; a += 1 }
  }
  return lista
}
const opcoesCompetencia = computed(competencias)
const mesAno = (c) => (c ? c.slice(5) + '/' + c.slice(0, 4) : '')

async function carregar() {
  carregando.value = true
  erro.value = ''
  try {
    const d = await fpsl.get(BASE + 'lista')
    dados.value = d
    if (!competencia.value || competencia.value < d.competencia_padrao) {
      competencia.value = d.competencia_padrao
    }
    for (const k of Object.keys(marcadas)) delete marcadas[k]
    for (const p of d.placas) {
      valores[chave(p)] = p.valor_proposto || ''
      if (p.valor_proposto) marcadas[chave(p)] = true
    }
    for (const p of d.separadas) valores[chave(p)] = p.valor_proposto || ''
  } catch (e) {
    erro.value = textoDoErro(e)
  } finally {
    carregando.value = false
  }
}

const filtro = (lista) => {
  const q = busca.value.trim().toLowerCase()
  if (!q) return lista
  return lista.filter((p) => (p.cliente || '').toLowerCase().includes(q)
    || (p.placa || '').toLowerCase().includes(q) || (p.cnpj || '').includes(q.replace(/\D/g, '') || '@'))
}

function porCliente(lista) {
  const grupos = new Map()
  for (const p of filtro(lista)) {
    if (!grupos.has(p.cnpj)) grupos.set(p.cnpj, { cnpj: p.cnpj, cliente: p.cliente, placas: [] })
    grupos.get(p.cnpj).placas.push(p)
  }
  return [...grupos.values()]
}
const clientes = computed(() => porCliente(dados.value.placas))

/* 🔵 15/12 (UX, item 8): 📏 este bloco desenhava os 91 clientes e as 323 placas de uma
   vez -- 31.919 px no desktop e 51.650 px no celular, dentro do Gerar. Agora os
   CLIENTES vêm em páginas, no padrão da grade do Financeiro (10, 25, 50, 100, Todos,
   nascendo em 10). 🚨 SÓ O DESENHO é paginado: o que está marcado, a soma do rodapé e
   o que vai no "Incluir na cobrança" continuam saindo da lista INTEIRA (`escolhidas`
   lê `dados`, não a página nem a busca). */
const POR_PAGINA = [10, 25, 50, 100, 0]   // 0 = todos
const porPagina = ref(10)
const pagina = ref(1)
const paginas = computed(() => Math.max(1, Math.ceil(clientes.value.length / (porPagina.value || clientes.value.length || 1))))
const inicio = computed(() => (porPagina.value ? (Math.min(pagina.value, paginas.value) - 1) * porPagina.value : 0))
const clientesDaPagina = computed(() => (porPagina.value
  ? clientes.value.slice(inicio.value, inicio.value + porPagina.value) : clientes.value))
const faixa = computed(() => (clientes.value.length
  ? `${inicio.value + 1}–${inicio.value + clientesDaPagina.value.length} de ${clientes.value.length} clientes` : '0 de 0'))
watch(busca, () => { pagina.value = 1 })
const clientesSeparados = computed(() => porCliente(dados.value.separadas))

const podeMarcar = (p) => dezMil(valores[chave(p)]) != null
function alternar(p) {
  const k = chave(p)
  if (marcadas[k]) delete marcadas[k]
  else if (podeMarcar(p)) marcadas[k] = true
}
function digitou(p) {
  if (!podeMarcar(p)) delete marcadas[chave(p)]
}
function todosDoCliente(g) {
  const aptas = g.placas.filter(podeMarcar)
  const todas = aptas.length && aptas.every((p) => marcadas[chave(p)])
  for (const p of aptas) {
    if (todas) delete marcadas[chave(p)]
    else marcadas[chave(p)] = true
  }
}
const clienteTodo = (g) => {
  const aptas = g.placas.filter(podeMarcar)
  return aptas.length > 0 && aptas.every((p) => marcadas[chave(p)])
}

const escolhidas = computed(() => [...dados.value.placas, ...dados.value.separadas]
  .filter((p) => marcadas[chave(p)] && podeMarcar(p)))
const somaLocal = computed(() => {
  const t = escolhidas.value.reduce((s, p) => s + dezMil(valores[chave(p)]), 0)
  return din(deCentavos(Math.round(t / 100)))
})

const itens = () => escolhidas.value.map((p) => ({
  cnpj: p.cnpj, placa_chave: p.placa_chave, valor: valores[chave(p)],
  competencia_inicio: competencia.value,
}))

async function conferir() {
  erro.value = ''
  feito.value = ''
  enviando.value = true
  try {
    resumo.value = await fpsl.post(BASE + 'conferir', { itens: itens() })
  } catch (e) {
    erro.value = textoDoErro(e)
  } finally {
    enviando.value = false
  }
}

async function confirmar() {
  const r = resumo.value
  enviando.value = true
  try {
    const feitoAgora = await fpsl.post(BASE + 'entrar', { itens: itens(), resumo: r.resumo, confirmado: true })
    resumo.value = null
    feito.value = `${feitoAgora.resumo.placas} placa(s) incluída(s) na cobrança · R$ ${feitoAgora.resumo.soma}/mês`
    await carregar()
  } catch (e) {
    resumo.value = null
    erro.value = textoDoErro(e)
  } finally {
    enviando.value = false
  }
}

async function desfazer(e) {
  if (!window.confirm(`Tirar ${e.placa} da cobrança?`)) return
  erro.value = ''
  feito.value = ''
  try {
    await fpsl.post(BASE + 'desfazer', { id: e.id })
    feito.value = `${e.placa} saiu da cobrança`
    await carregar()
  } catch (x) {
    erro.value = textoDoErro(x)
  }
}

onMounted(carregar)
</script>

<template>
  <section class="psc">
    <header class="psc__topo">
      <h2 class="psc__titulo">Placas ativas sem cobrança</h2>
      <label class="campo psc__campo">
        <span class="campo__rotulo">Cobrar a partir de</span>
        <select v-model="competencia" class="campo__entrada psc__competencia" aria-label="Competência de início">
          <option v-for="c in opcoesCompetencia" :key="c" :value="c">{{ mesAno(c) }}</option>
        </select>
      </label>
      <label class="campo psc__campo psc__campo--busca">
        <span class="campo__rotulo">Buscar</span>
        <input v-model="busca" class="campo__entrada" type="search" placeholder="cliente, placa ou CNPJ" aria-label="Buscar placa ou cliente">
      </label>
    </header>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
    <p v-if="feito" class="aviso aviso--ok" role="status">{{ feito }}</p>
    <p v-if="carregando" class="apagado">Carregando…</p>

    <template v-else>
      <p v-if="!clientes.length && !clientesSeparados.length" class="apagado psc__vazio">Nenhuma placa para incluir.</p>

      <div v-for="g in clientesDaPagina" :key="g.cnpj" class="psc__cliente">
        <div class="psc__cliente-topo">
          <label class="psc__marca">
            <input type="checkbox" :checked="clienteTodo(g)" :aria-label="'Todas de ' + g.cliente" @change="todosDoCliente(g)">
            <strong>{{ g.cliente }}</strong>
          </label>
          <span class="apagado pequeno">{{ g.placas.length }} placa(s)</span>
        </div>
        <table class="tabela psc__tabela">
          <thead>
            <tr><th class="psc__col-marca"><span class="so-leitor">Incluir</span></th><th>Placa</th><th>Situação</th><th>Termo</th><th>Planilha</th><th class="psc__col-valor">Valor mensal</th><th>De onde</th></tr>
          </thead>
          <tbody>
            <tr v-for="p in g.placas" :key="chave(p)" :class="{ 'psc__linha--marcada': marcadas[chave(p)] }">
              <td class="psc__col-marca">
                <input type="checkbox" :checked="!!marcadas[chave(p)]" :disabled="!podeMarcar(p)" :aria-label="'Incluir ' + p.placa" @change="alternar(p)">
              </td>
              <td class="psc__placa">{{ p.placa }}</td>
              <td>{{ ROTULO_GRUPO[p.grupo] || p.grupo }}</td>
              <td>{{ p.termo || '—' }}<span v-if="p.tipo_termo" class="apagado pequeno"> · {{ p.tipo_termo }}</span></td>
              <td class="pequeno">{{ p.planilha || '—' }}</td>
              <td class="psc__col-valor">
                <input v-model="valores[chave(p)]" class="campo__entrada psc__valor" inputmode="decimal" :placeholder="p.valor_proposto ? '' : 'digite o valor'" :aria-label="'Valor de ' + p.placa" @input="digitou(p)">
              </td>
              <td class="pequeno">
                <span v-if="p.fonte === 'sem_preco'" class="chip chip--aviso">sem preço</span>
                <span v-else>{{ p.fonte_texto }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-if="clientes.length" class="psc__paginas" data-e="psc-paginas">
        <label>
          Exibir
          <select v-model.number="porPagina" name="pscPorPagina" @change="pagina = 1">
            <option v-for="n in POR_PAGINA" :key="n" :value="n">{{ n || 'Todos' }}</option>
          </select>
        </label>
        <span class="psc__faixa" data-e="psc-faixa">{{ faixa }}</span>
        <button type="button" class="botao botao--icone botao--pequeno" aria-label="Página anterior"
                :disabled="!porPagina || pagina <= 1" @click="pagina = Math.min(pagina, paginas) - 1">‹</button>
        <button type="button" class="botao botao--icone botao--pequeno" aria-label="Próxima página"
                :disabled="!porPagina || pagina >= paginas" @click="pagina++">›</button>
      </div>

      <section v-if="clientesSeparados.length" class="psc__parte">
        <h3 class="psc__subtitulo">À parte</h3>
        <div v-for="g in clientesSeparados" :key="'s' + g.cnpj" class="psc__cliente">
          <div class="psc__cliente-topo"><strong>{{ g.cliente }}</strong></div>
          <table class="tabela psc__tabela">
            <tbody>
              <tr v-for="p in g.placas" :key="chave(p)">
                <td class="psc__col-marca">
                  <input type="checkbox" :checked="!!marcadas[chave(p)]" :disabled="!podeMarcar(p)" :aria-label="'Incluir ' + p.placa" @change="alternar(p)">
                </td>
                <td class="psc__placa">{{ p.placa }}</td>
                <td class="pequeno">{{ p.motivo_separada }}</td>
                <td class="psc__col-valor">
                  <input v-model="valores[chave(p)]" class="campo__entrada psc__valor" inputmode="decimal" :aria-label="'Valor de ' + p.placa" @input="digitou(p)">
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section v-if="dados.entraram.length" class="psc__parte">
        <h3 class="psc__subtitulo">Já incluídas</h3>
        <table class="tabela psc__tabela">
          <thead><tr><th>Cliente</th><th>Placa</th><th class="psc__col-valor">Valor</th><th>Desde</th><th>Quem</th><th><span class="so-leitor">Ação</span></th></tr></thead>
          <tbody>
            <tr v-for="e in dados.entraram" :key="e.id">
              <td>{{ e.cliente }}</td>
              <td class="psc__placa">{{ e.placa }}</td>
              <td class="psc__col-valor">{{ din(e.valor) }}</td>
              <td>{{ mesAno(e.competencia_inicio) }}</td>
              <td class="pequeno">{{ e.por }} · {{ isoCurto(e.criado_em) }}</td>
              <td><button type="button" class="botao botao--contorno botao--pequeno" @click="desfazer(e)">Desfazer</button></td>
            </tr>
          </tbody>
        </table>
      </section>

      <footer class="psc__rodape">
        <span><strong>{{ escolhidas.length }}</strong> selecionada(s) · <strong>{{ somaLocal }}</strong>/mês · a partir de {{ mesAno(competencia) }}</span>
        <button type="button" class="botao botao--primario" :disabled="!escolhidas.length || enviando" @click="conferir">Incluir na cobrança</button>
      </footer>
    </template>

    <div v-if="resumo" class="modal" role="dialog" aria-modal="true" aria-labelledby="psc-confirma">
      <div class="modal__caixa">
        <h3 id="psc-confirma" class="modal__titulo">Incluir na cobrança?</h3>
        <p class="modal__texto">
          <strong>{{ resumo.resumo.placas }}</strong> placa(s) de {{ resumo.resumo.clientes }} cliente(s) ·
          <strong>R$ {{ resumo.resumo.soma }}</strong>/mês, a partir de {{ mesAno(competencia) }}.
        </p>
        <div class="modal__acoes">
          <button type="button" class="botao botao--fantasma" :disabled="enviando" @click="resumo = null">Voltar</button>
          <button type="button" class="botao botao--primario" :disabled="enviando" @click="confirmar">Confirmar</button>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.psc { display: flex; flex-direction: column; gap: var(--e-3); }
.psc__topo { display: flex; flex-wrap: wrap; align-items: flex-end; gap: var(--e-3); }
.psc__titulo { margin: 0; flex: 1 1 100%; font-size: var(--txt-lg); }
.psc__subtitulo { margin: var(--e-3) 0 var(--e-2); font-size: var(--txt-md); }
.psc__campo { margin-bottom: 0; }
.psc__campo--busca { flex: 1 1 220px; }
.psc__competencia { min-width: 130px; }
.psc__vazio { margin: var(--e-3) 0; }
.psc__cliente { border: 1px solid var(--borda); border-radius: var(--r-md); padding: var(--e-2) var(--e-3); overflow-x: auto; }
.psc__cliente-topo { display: flex; align-items: center; justify-content: space-between; gap: var(--e-2); margin-bottom: var(--e-2); }
.psc__marca { display: inline-flex; align-items: center; gap: var(--e-2); cursor: pointer; }
.psc__tabela { min-width: 640px; }
.psc__col-marca { width: 32px; }
.psc__col-valor { width: 130px; text-align: right; }
.psc__valor { width: 110px; text-align: right; padding: 4px var(--e-2); }
.psc__placa { font-family: var(--fonte-mono); white-space: nowrap; }
.psc__linha--marcada { background: var(--acento-suave); }
.psc__parte { display: flex; flex-direction: column; gap: var(--e-2); }
.psc__paginas { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: var(--e-3); font-size: var(--txt-sm); }
.psc__faixa { color: var(--texto-fraco); font-variant-numeric: tabular-nums; }
.psc__rodape {
  position: sticky; bottom: 0; z-index: 1;
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--e-3);
  padding: var(--e-3); border-top: 1px solid var(--borda); background: var(--superficie);
}
</style>
