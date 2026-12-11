<script setup>
/* ============================================================================
   CAD_3.5 — Catálogo de produtos e serviços (fase 1, 10/12/2026).
   ----------------------------------------------------------------------------
   🔵 Dele, 10/12: *"uma base de produtos e serviços para relacionar aos
   contratos como vínculo de inventário ... como a do Harmonit, só que aqui no
   MoviZap, pois em breve o Harmonit não existirá mais"*. Mockup 4 aprovado.

   · O código (P-/S-/A- + número) nasce no servidor e não muda; por isso o
     TIPO só se escolhe na criação.
   · Cobrança vazia = "a definir"; preço vazio = "—". Nada se adivinha.
   · Valor patrimonial (aparelho) NÃO é preço: aparece com a etiqueta
     "patrimonial" só quando o produto não tem preço padrão.
   · Desativa-se, não se apaga. "Ocultar inativos" nasce marcado.
   · Fase 2 (depois): a linha do contrato aponta para o item.
   ============================================================================ */
import { ref, computed, onMounted } from 'vue'

import { api, ErroDeApi } from '../api/cliente.js'
import AjudaDaTela from '../componentes/AjudaDaTela.vue'
import { paraCentavos, paraReais } from '../util/dinheiro.js'

const TIPOS = [
  { valor: 'produto', rotulo: 'Produto' },
  { valor: 'servico', rotulo: 'Serviço' },
  { valor: 'adicional', rotulo: 'Adicional' },
]
const COBRANCAS = [
  { valor: 'mensal', rotulo: 'Mensal' },
  { valor: 'unica', rotulo: 'Única' },
  { valor: 'por_unidade', rotulo: 'Por unidade' },
]
const POR_PAGINA = [10, 25, 50, 100, 0]   // 0 = todos

const itens = ref([])
const carregando = ref(true)
const erro = ref('')
const salvando = ref(false)

const filtroTipo = ref('')
const filtroCobranca = ref('')
const busca = ref('')
const ocultarInativos = ref(true)
const porPagina = ref(10)
const pagina = ref(1)

const editando = ref(null)
const form = ref({})
const erroForm = ref('')

const rotuloTipo = (t) => TIPOS.find((x) => x.valor === t)?.rotulo || t
function rotuloCobranca(item) {
  if (item.cobranca === 'por_unidade') return `Por ${item.unidade || 'unidade'}`
  return COBRANCAS.find((x) => x.valor === item.cobranca)?.rotulo || '—'
}
const reais = (c) => (c / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })

const total = computed(() => itens.value.length)
const totalPaginas = computed(() =>
  porPagina.value ? Math.max(1, Math.ceil(total.value / porPagina.value)) : 1)
const visiveis = computed(() => {
  if (!porPagina.value) return itens.value
  const ini = (pagina.value - 1) * porPagina.value
  return itens.value.slice(ini, ini + porPagina.value)
})
const faixa = computed(() => {
  if (!total.value) return '0 itens'
  const ini = porPagina.value ? (pagina.value - 1) * porPagina.value + 1 : 1
  const fim = porPagina.value ? Math.min(total.value, ini + porPagina.value - 1) : total.value
  return `${ini}–${fim} de ${total.value} ${total.value === 1 ? 'item' : 'itens'}`
})

async function carregar() {
  carregando.value = true
  erro.value = ''
  const q = new URLSearchParams()
  if (filtroTipo.value) q.set('tipo', filtroTipo.value)
  if (filtroCobranca.value) q.set('cobranca', filtroCobranca.value)
  if (busca.value.trim()) q.set('busca', busca.value.trim())
  if (!ocultarInativos.value) q.set('incluir_inativos', 'true')
  const sufixo = q.toString() ? `?${q}` : ''
  try {
    const r = await api.get(`/api/catalogo${sufixo}`)
    itens.value = r?.itens || []
    pagina.value = 1
  } catch (e) {
    erro.value = e instanceof ErroDeApi || e?.message ? e.message : 'Falha ao ler o catálogo.'
  } finally {
    carregando.value = false
  }
}

onMounted(carregar)

function mudarPorPagina(n) {
  porPagina.value = n
  pagina.value = 1
}

function abrirNovo() {
  editando.value = {}
  form.value = { tipo: 'servico', nome: '', cobranca: '', unidade: 'un', preco: '',
                 patrimonial: '', harmonit_id: '', ativo: true }
  erroForm.value = ''
}

function abrir(item) {
  editando.value = item
  form.value = {
    tipo: item.tipo, nome: item.nome, cobranca: item.cobranca || '',
    unidade: item.unidade || 'un', preco: paraReais(item.preco_centavos),
    patrimonial: paraReais(item.valor_patrimonial_centavos),
    harmonit_id: item.harmonit_id ?? '', ativo: item.ativo,
  }
  erroForm.value = ''
}

function fechar() {
  editando.value = null
  erroForm.value = ''
}

async function salvar() {
  const preco = paraCentavos(form.value.preco)
  const patrimonial = paraCentavos(form.value.patrimonial)
  if (preco === undefined) { erroForm.value = 'Preço padrão: escreva só o número, ex. 79,90.'; return }
  if (patrimonial === undefined) { erroForm.value = 'Valor patrimonial: escreva só o número, ex. 1100,00.'; return }
  const harmonit = String(form.value.harmonit_id ?? '').trim()
  if (harmonit && !/^\d+$/.test(harmonit)) { erroForm.value = 'Código no Harmonit: só números.'; return }
  const corpo = {
    tipo: form.value.tipo,
    nome: form.value.nome,
    cobranca: form.value.cobranca || null,
    unidade: form.value.cobranca === 'por_unidade' ? (form.value.unidade || 'un') : 'un',
    preco_centavos: preco,
    valor_patrimonial_centavos: form.value.tipo === 'produto' ? patrimonial : null,
    harmonit_id: harmonit ? Number(harmonit) : null,
  }
  salvando.value = true
  erroForm.value = ''
  try {
    if (editando.value?.id) {
      await api.put(`/api/catalogo/${editando.value.id}`, { ...corpo, ativo: !!form.value.ativo })
    } else {
      await api.post('/api/catalogo', corpo)
    }
    fechar()
    await carregar()
  } catch (e) {
    erroForm.value = e?.message || 'Não consegui salvar.'
  } finally {
    salvando.value = false
  }
}

function quando(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
}
</script>

<template>
  <div class="tela cat">
    <header class="cat__cabecalho">
      <div>
        <h1>Catálogo de produtos e serviços</h1>
        <AjudaDaTela>Os produtos, serviços e adicionais que a Movisat vende, com o preço padrão de cada um. O código nasce aqui e não muda.</AjudaDaTela>
      </div>
      <button class="botao botao--primario" type="button" @click="abrirNovo">
        <i class="bi bi-plus-lg" aria-hidden="true"></i> Novo item
      </button>
    </header>

    <section v-if="editando" class="cartao cat__bloco" aria-label="Item do catálogo">
      <header class="cartao__cabecalho">
        <span>{{ editando.id ? `${editando.codigo} · ${editando.nome}` : 'Novo item' }}</span>
      </header>
      <div class="cartao__corpo pilha">
        <div class="cat__campos">
          <label class="campo cat__campo--largo">
            <span class="campo__rotulo">Nome</span>
            <input v-model="form.nome" class="campo__entrada" maxlength="160" name="nome" />
          </label>
          <label class="campo">
            <span class="campo__rotulo">Tipo</span>
            <select v-model="form.tipo" class="campo__entrada" name="tipo" :disabled="!!editando.id">
              <option v-for="t in TIPOS" :key="t.valor" :value="t.valor">{{ t.rotulo }}</option>
            </select>
          </label>
          <label class="campo">
            <span class="campo__rotulo">Cobrança</span>
            <select v-model="form.cobranca" class="campo__entrada" name="cobranca">
              <option value="">A definir</option>
              <option v-for="c in COBRANCAS" :key="c.valor" :value="c.valor">{{ c.rotulo }}</option>
            </select>
          </label>
          <label v-if="form.cobranca === 'por_unidade'" class="campo">
            <span class="campo__rotulo">Unidade</span>
            <input v-model="form.unidade" class="campo__entrada" maxlength="12" name="unidade" placeholder="km" />
          </label>
          <label class="campo">
            <span class="campo__rotulo">Preço padrão (R$)</span>
            <input v-model="form.preco" class="campo__entrada" inputmode="decimal" name="preco" placeholder="79,90" />
          </label>
          <label v-if="form.tipo === 'produto'" class="campo">
            <span class="campo__rotulo">Valor patrimonial (R$)</span>
            <input v-model="form.patrimonial" class="campo__entrada" inputmode="decimal" name="patrimonial" />
          </label>
          <label class="campo">
            <span class="campo__rotulo">Código no Harmonit</span>
            <input v-model="form.harmonit_id" class="campo__entrada" inputmode="numeric" name="harmonit" />
          </label>
        </div>

        <label v-if="editando.id" class="linha">
          <input v-model="form.ativo" type="checkbox" name="ativo" />
          <span>Ativo</span>
        </label>
        <p v-if="editando.id" class="pequeno fraco cat__autoria">
          Criado {{ editando.criado_por_nome ? `por ${editando.criado_por_nome} ` : '' }}em {{ quando(editando.criado_em) }}<template v-if="editando.atualizado_em"> · alterado {{ editando.atualizado_por_nome ? `por ${editando.atualizado_por_nome} ` : '' }}em {{ quando(editando.atualizado_em) }}</template>
        </p>

        <p v-if="erroForm" class="aviso aviso--erro" role="alert">
          <i class="bi bi-exclamation-octagon aviso__icone" aria-hidden="true"></i>
          <span>{{ erroForm }}</span>
        </p>

        <div class="linha cat__acoes">
          <button class="botao botao--primario" type="button" :disabled="salvando" @click="salvar">
            <span v-if="salvando" class="girando"></span>
            {{ salvando ? 'Salvando…' : 'Salvar' }}
          </button>
          <button class="botao botao--fantasma" type="button" @click="fechar">Voltar</button>
        </div>
      </div>
    </section>

    <div class="cat__filtros">
      <label class="campo">
        <span class="campo__rotulo">Tipo</span>
        <select v-model="filtroTipo" class="campo__entrada" name="filtro-tipo" @change="carregar">
          <option value="">Todos</option>
          <option v-for="t in TIPOS" :key="t.valor" :value="t.valor">{{ t.rotulo }}</option>
        </select>
      </label>
      <label class="campo">
        <span class="campo__rotulo">Cobrança</span>
        <select v-model="filtroCobranca" class="campo__entrada" name="filtro-cobranca" @change="carregar">
          <option value="">Todas</option>
          <option v-for="c in COBRANCAS" :key="c.valor" :value="c.valor">{{ c.rotulo }}</option>
          <option value="a_definir">A definir</option>
        </select>
      </label>
      <label class="campo cat__busca">
        <span class="campo__rotulo">Buscar</span>
        <input v-model="busca" class="campo__entrada" name="busca" placeholder="Nome ou código"
               @keydown.enter="carregar" @change="carregar" />
      </label>
      <label class="linha cat__ocultar">
        <input v-model="ocultarInativos" type="checkbox" name="ocultar-inativos" @change="carregar" />
        <span>Ocultar inativos</span>
      </label>
    </div>

    <p v-if="erro" class="aviso aviso--erro" role="alert">
      <i class="bi bi-exclamation-octagon aviso__icone" aria-hidden="true"></i>
      <span>{{ erro }}</span>
    </p>

    <p v-if="carregando" class="linha fraco">
      <span class="girando"></span> Lendo…
    </p>

    <div v-else-if="!itens.length && !erro" class="vazio">
      <i class="bi bi-collection vazio__icone" aria-hidden="true"></i>
      <p class="vazio__titulo">Nenhum item</p>
    </div>

    <template v-else-if="itens.length">
      <section class="cartao cat__bloco">
        <div class="tabela--rolavel">
          <table class="tabela cat__grade">
            <thead>
              <tr>
                <th scope="col">Código</th>
                <th scope="col">Nome</th>
                <th scope="col">Tipo</th>
                <th scope="col">Cobrança</th>
                <th scope="col">Preço padrão</th>
                <th scope="col">Harmonit</th>
                <th scope="col" aria-label="Abrir"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="i in visiveis" :key="i.id" class="cat__linha" :class="{ 'cat__linha--inativa': !i.ativo }">
                <td class="mono">{{ i.codigo }}</td>
                <th scope="row" class="cat__nome">
                  {{ i.nome }}
                  <span v-if="!i.ativo" class="chip">inativo</span>
                </th>
                <td>{{ rotuloTipo(i.tipo) }}</td>
                <td>{{ rotuloCobranca(i) }}</td>
                <td class="cat__preco">
                  <template v-if="i.preco_centavos != null">{{ reais(i.preco_centavos) }}<span v-if="i.cobranca === 'por_unidade'"> / {{ i.unidade }}</span></template>
                  <template v-else-if="i.valor_patrimonial_centavos != null">{{ reais(i.valor_patrimonial_centavos) }} <span class="fraco pequeno">patrimonial</span></template>
                  <template v-else>—</template>
                </td>
                <td class="mono">{{ i.harmonit_id ?? '—' }}</td>
                <td>
                  <button class="botao botao--pequeno botao--contorno" type="button" @click="abrir(i)">Abrir</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <nav class="cat__paginacao" aria-label="Paginação">
        <span class="cat__faixa">{{ faixa }}</span>
        <div class="linha cat__paginas">
          <button v-if="porPagina && totalPaginas > 1" class="botao botao--pequeno botao--contorno" type="button"
                  :disabled="pagina <= 1" aria-label="Página anterior" @click="pagina--">
            <i class="bi bi-chevron-left" aria-hidden="true"></i>
          </button>
          <button v-if="porPagina && totalPaginas > 1" class="botao botao--pequeno botao--contorno" type="button"
                  :disabled="pagina >= totalPaginas" aria-label="Próxima página" @click="pagina++">
            <i class="bi bi-chevron-right" aria-hidden="true"></i>
          </button>
          <span class="pequeno fraco">Por página</span>
          <button v-for="n in POR_PAGINA" :key="n" type="button"
                  class="botao botao--pequeno botao--contorno cat__pagina"
                  :class="{ 'cat__pagina--ativa': porPagina === n }"
                  :aria-pressed="porPagina === n ? 'true' : 'false'"
                  @click="mudarPorPagina(n)">{{ n || 'Todos' }}</button>
        </div>
      </nav>
    </template>
  </div>
</template>

<style scoped>
.cat { max-width: 1360px; }
.cat__cabecalho {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--e-4);
  flex-wrap: wrap;
  margin-bottom: var(--e-4);
}
.cat__bloco { margin-bottom: var(--e-4); overflow: hidden; }
.cat__campos { display: flex; flex-wrap: wrap; gap: var(--e-3); }
.cat__campos .campo { flex: 1 1 180px; min-width: 0; }
.cat__campo--largo { flex: 2 1 280px; }
.cat__autoria { margin: 0; }
.cat__acoes { flex-wrap: wrap; }
.cat__filtros {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: var(--e-3);
  margin-bottom: var(--e-4);
}
.cat__filtros .campo { flex: 0 1 180px; min-width: 0; }
.cat__busca { flex: 1 1 240px; }
.cat__ocultar { min-height: 40px; }
.cat__grade { min-width: 760px; }
.cat__nome { font-weight: var(--peso-forte); text-align: left; }
.cat__preco { white-space: nowrap; }
.cat__linha--inativa td, .cat__linha--inativa th { opacity: .6; }
.cat__linha { vertical-align: middle; }
.cat__paginacao {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--e-2);
}
.cat__faixa { color: var(--texto-fraco); }
.cat__paginas { flex-wrap: wrap; gap: var(--e-1); }
.cat__pagina { min-width: 40px; }
.cat__pagina--ativa {
  border-color: var(--acento);
  background: var(--acento-suave);
  color: var(--acento);
}
</style>
