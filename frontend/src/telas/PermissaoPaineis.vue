<script setup>
/* ============================================================================
   CFG_15.1 — a permissão dos painéis, por pessoa e por aba.
   ----------------------------------------------------------------------------
   🔵 06/11, pedido dele: *"em configuração, crie uma aba de permissão para os
   paineis, ali vou definir quem pode ver o que e por aba tbm, como notará que o
   pós venda ja possui abas"*.

   🚨 A COLUNA É A TELA, e a tela é quem carrega permissão no MoviZap. A aba de
   dentro (`PNL_1.3`) é uma coluna própria, aninhada na principal — é o *"por
   aba tbm"*, e é por isso que a grade traz `aba_titulo`: no registro as duas
   colunas do Pós-venda se chamam "Pós-venda", e o nome que as distingue mora no
   banco (`painel_aba.titulo`).

   🚨 GRAVA COM BOTÃO, e não no clique da caixa. Marcar é dar acesso a dado de
   cliente; salvar no clique transforma um toque errado em concessão
   silenciosa. A linha alterada fica marcada como pendente.

   🆕 09/12 (Fase 1), dele: *"botão de salvar por PÁGINA e não por linha"*. Uma
   página por grupo concedível (16/12: também Atendimento e Operacional; Painéis, Financeiro, Contratual, Cadastro --
   só aparecem as que têm tela) e UM botão Salvar que manda a página inteira
   num envio só; o servidor grava tudo ou nada.

   ⚠️ A TELA REDESENHA DO QUE O SERVIDOR DEVOLVEU, nunca do que ela mandou: a
   rota responde com a grade relida. Confiar no próprio palpite é como `M12`
   começa.

   ⚠️ SEM PARÁGRAFO DIDÁTICO (decisão dele, 30/10: *"atrapalha o
   profissionalismo"*). O que a tela escreve é ESTADO: quem é owner, quem
   concedeu cada marca e quando, e quais linhas estão pendentes de gravar.
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'

import { api } from '../api/cliente.js'
import AjudaDaTela from '../componentes/AjudaDaTela.vue'

const todasAsTelas = ref([])
const paginas = ref([])
const pagina = ref('Painéis')
const pessoas = ref([])
const carregando = ref(true)
const erro = ref('')
const salvando = ref(false)

/* As colunas da página aberta. ⚠️ Resposta antiga (sem `grupos`): tudo é
   "Painéis", como sempre foi. */
const telas = computed(() =>
  todasAsTelas.value.filter((t) => (t.grupo || 'Painéis') === pagina.value))

function aplicar(r) {
  todasAsTelas.value = r.telas || []
  paginas.value = r.grupos?.length
    ? r.grupos.map((g) => g.nome)
    : [r.grupo || 'Painéis']
  if (!paginas.value.includes(pagina.value)) pagina.value = paginas.value[0]
  pessoas.value = r.pessoas || []
  semearRascunho()
}

/* O rascunho por pessoa: `Set` de códigos. 🚨 Separado do que veio do
   servidor, para a linha saber dizer se está pendente -- e para "desfazer"
   ser só reler. */
const rascunho = ref(new Map())

function semearRascunho() {
  const m = new Map()
  for (const p of pessoas.value) m.set(p.atendente_id, new Set(p.concedidas))
  rascunho.value = m
}

async function carregar() {
  carregando.value = true
  erro.value = ''
  try {
    aplicar(await api.get('/api/config/permissao-paineis'))
  } catch (e) {
    erro.value = e?.message || 'Não deu para ler a permissão dos painéis.'
  } finally {
    carregando.value = false
  }
}

function marcada(pessoa, codigo) {
  return rascunho.value.get(pessoa.atendente_id)?.has(codigo) || false
}

function alternar(pessoa, codigo) {
  if (!pessoa.editavel) return
  const atual = rascunho.value.get(pessoa.atendente_id)
  if (!atual) return
  if (atual.has(codigo)) atual.delete(codigo)
  else atual.add(codigo)
  // `Map` não é reativo por mutação de valor: troca a referência.
  rascunho.value = new Map(rascunho.value)
}

/* 🆕 10/12, dele: *"coloque um flag de 'Todos' por linha"*. Vale para as
   colunas da PÁGINA aberta e, como toda caixa desta tela, NÃO grava: a linha
   fica pendente até o Salvar. Parte marcada = caixa no meio (indeterminada);
   o clique, aí, completa a linha. */
function todasMarcadas(pessoa) {
  return telas.value.length > 0 && telas.value.every((t) => marcada(pessoa, t.codigo))
}

function algumaMarcada(pessoa) {
  return telas.value.some((t) => marcada(pessoa, t.codigo))
}

function alternarTodos(pessoa) {
  if (!pessoa.editavel) return
  const atual = rascunho.value.get(pessoa.atendente_id)
  if (!atual) return
  const marcar = !todasMarcadas(pessoa)
  for (const t of telas.value) {
    if (marcar) atual.add(t.codigo)
    else atual.delete(t.codigo)
  }
  rascunho.value = new Map(rascunho.value)
}

/* Os códigos da PÁGINA aberta, nesta pessoa (rascunho ou gravado). */
function daPagina(conjunto) {
  const cods = new Set(telas.value.map((t) => t.codigo))
  return [...conjunto].filter((c) => cods.has(c)).sort()
}

/* A linha está pendente NESTA página? Compara conjuntos, não a ordem. */
function pendente(pessoa) {
  if (!pessoa.editavel) return false
  const r = daPagina(rascunho.value.get(pessoa.atendente_id) || new Set())
  const g = daPagina(new Set(pessoa.concedidas))
  return r.join('|') !== g.join('|')
}

const pendentes = computed(() => pessoas.value.filter((p) => pendente(p)).length)

/* 🆕 09/12: UM envio com as linhas alteradas da página. 🚨 Manda o estado
   COMPLETO de cada linha na página (é o que faz desmarcar revogar); o owner
   nunca entra (não é editável, nunca fica pendente). */
async function salvarPagina() {
  const linhas = pessoas.value.filter((p) => pendente(p)).map((p) => ({
    atendente_id: p.atendente_id,
    codigos: daPagina(rascunho.value.get(p.atendente_id) || new Set()),
  }))
  if (!linhas.length) return
  salvando.value = true
  erro.value = ''
  try {
    aplicar(await api.put('/api/config/permissao-paineis/pagina', {
      grupo: pagina.value,
      linhas,
    }))
  } catch (e) {
    erro.value = e?.message || 'Não deu para gravar.'
  } finally {
    salvando.value = false
  }
}

/* Desfazer volta a PÁGINA ao gravado, sem chamar a rota. */
function desfazer() {
  semearRascunho()
}

function abrirPagina(nome) {
  // ⚠️ Trocar de página com alteração pendente descartaria em silêncio: o
  // rascunho fica, e a troca só muda as colunas (a pendência é por página).
  pagina.value = nome
}

/* O rótulo da coluna: o título da ABA quando existe, senão o do registro.
   🚨 Sem isto, duas colunas do Pós-venda ficariam com o mesmo nome. */
function rotulo(tela) {
  return tela.aba_titulo || tela.titulo
}

/* A marca de quem concedeu, como ESTADO e não como explicação. */
function origem(pessoa, codigo) {
  const d = pessoa.detalhe?.[codigo]
  if (!d) return ''
  const quando = d.concedida_em ? new Date(d.concedida_em) : null
  const data = quando
    ? `${String(quando.getDate()).padStart(2, '0')}/${String(quando.getMonth() + 1).padStart(2, '0')}`
    : ''
  return d.concedida_por_nome ? `${d.concedida_por_nome} · ${data}` : data
}

onMounted(carregar)
</script>

<template>
  <section class="perm">
    <header class="tela__cabecalho">
      <div>
        <h1>Permissão dos painéis</h1>
        <AjudaDaTela>
          Quem vê cada página e cada aba, pessoa por pessoa. A caixa Todos marca ou desmarca a linha inteira desta página. Marcar não grava: o botão Salvar manda a página inteira de uma vez, e o servidor grava tudo ou nada.
        </AjudaDaTela>
      </div>
    </header>

    <nav v-if="paginas.length > 1" class="perm__paginas" aria-label="Páginas">
      <button
        v-for="nome in paginas"
        :key="nome"
        type="button"
        class="perm__pagina"
        :class="{ 'perm__pagina--ativa': nome === pagina }"
        :aria-pressed="nome === pagina"
        @click="abrirPagina(nome)"
      >{{ nome }}</button>
    </nav>

    <p v-if="carregando" class="perm__nota">Lendo…</p>
    <p v-else-if="!telas.length" class="perm__nota">
      Nenhum painel no registro ainda.
    </p>

    <div v-else class="perm__rolo">
      <table class="perm__grade">
        <thead>
          <tr>
            <th class="perm__pessoa" scope="col">Pessoa</th>
            <th class="perm__col-todos" scope="col">Todos</th>
            <th
              v-for="t in telas"
              :key="t.codigo"
              scope="col"
              class="perm__col"
              :class="{ 'perm__col--aba': t.aba_de }"
            >
              <span class="perm__col-nome">{{ rotulo(t) }}</span>
              <span class="perm__col-codigo">{{ t.codigo }}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="p in pessoas"
            :key="p.atendente_id"
            :class="{ 'perm__linha--pendente': pendente(p) }"
          >
            <th class="perm__pessoa" scope="row">
              <span class="perm__nome">{{ p.nome }}</span>
              <span class="perm__perfil">{{ p.owner ? 'owner' : p.perfil }}</span>
            </th>
            <td class="perm__col-todos">
              <label class="perm__caixa">
                <input
                  class="perm__todos"
                  type="checkbox"
                  :checked="todasMarcadas(p)"
                  :indeterminate="algumaMarcada(p) && !todasMarcadas(p)"
                  :disabled="!p.editavel || salvando"
                  :aria-label="`${p.nome} — todas as colunas de ${pagina}`"
                  @change="alternarTodos(p)"
                />
              </label>
            </td>
            <td v-for="t in telas" :key="t.codigo" class="perm__celula">
              <label class="perm__caixa">
                <input
                  type="checkbox"
                  :checked="marcada(p, t.codigo)"
                  :disabled="!p.editavel || salvando"
                  :aria-label="`${p.nome} — ${rotulo(t)}`"
                  @change="alternar(p, t.codigo)"
                />
                <span v-if="origem(p, t.codigo)" class="perm__origem">
                  {{ origem(p, t.codigo) }}
                </span>
              </label>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="telas.length" class="perm__rodape">
      <button
        class="botao perm__salvar"
        type="button"
        :disabled="!pendentes || salvando"
        @click="salvarPagina"
      >
        {{ salvando ? 'Salvando…' : `Salvar ${pagina}` }}
      </button>
      <button v-if="pendentes" class="perm__desfazer" type="button" @click="desfazer">
        desfazer
      </button>
    </div>

    <p v-if="erro" class="aviso aviso--erro">{{ erro }}</p>
    <p v-else-if="pendentes" class="aviso aviso--atencao">
      {{ pendentes === 1 ? '1 linha alterada e não gravada' : `${pendentes} linhas alteradas e não gravadas` }}.
    </p>
  </section>
</template>

<style scoped>
.perm { display: flex; flex-direction: column; gap: var(--e-3); }
.perm__titulo { margin: 0; font-size: var(--txt-lg); }
.perm__nota { margin: 0; color: var(--texto-fraco); font-size: var(--txt-sm); }
/* A grade cresce com os painéis: rola na horizontal em vez de encolher a
   coluna da pessoa, que é a que dá sentido à linha. */
.perm__rolo { overflow-x: auto; }
.perm__grade { border-collapse: collapse; font-size: var(--txt-sm); }
.perm__grade th,
.perm__grade td {
  border-bottom: 1px solid var(--borda);
  padding: var(--e-2);
  text-align: left;
  vertical-align: top;
}
.perm__pessoa { position: sticky; left: 0; background: var(--fundo); min-width: 180px; }
.perm__nome { display: block; font-weight: var(--peso-forte); }
.perm__perfil { display: block; color: var(--texto-fraco); font-size: var(--txt-xs); }
.perm__col { min-width: 132px; }
/* 🆕 10/12: a coluna "Todos", estreita e separada das telas por uma borda. */
.perm__col-todos { min-width: 64px; border-right: 1px solid var(--borda); }
.perm__todos { cursor: pointer; }
/* A aba de dentro entra recuada: a hierarquia é dado (`aba_de`), e aqui ela
   vira forma. */
.perm__col--aba { padding-left: var(--e-4); }
.perm__col-nome { display: block; }
.perm__col-codigo { display: block; color: var(--texto-fraco); font-size: var(--txt-xs); }
/* 44px de toque, padrão dos quatro painéis. */
.perm__caixa {
  display: flex;
  flex-direction: column;
  gap: var(--e-1);
  min-height: 44px;
  cursor: pointer;
}
.perm__caixa input { width: 20px; height: 20px; }
.perm__origem { color: var(--texto-fraco); font-size: var(--txt-xs); }
/* `--aviso-suave` é o token que existe (conferido no `tokens.css`): inventar
   nome de token é o defeito que a 5ª conferência do CSS publicado caça. */
.perm__linha--pendente { background: var(--aviso-suave); }
.perm__linha--pendente .perm__pessoa { background: var(--aviso-suave); }
.perm__paginas { display: flex; gap: var(--e-2); flex-wrap: wrap; }
.perm__pagina {
  border: 1px solid var(--borda);
  background: var(--superficie);
  color: var(--texto);
  border-radius: var(--r-sm);
  padding: var(--e-1) var(--e-3);
  font-size: var(--txt-sm);
  cursor: pointer;
}
.perm__pagina--ativa { border-color: var(--acento-borda); background: var(--acento-suave); color: var(--acento); font-weight: var(--peso-forte); }
.perm__rodape { display: flex; align-items: center; gap: var(--e-3); }
/* O Salvar da página não encolhe quando o rótulo vira "Salvando…". */
.perm__salvar { min-width: 140px; }
.perm__desfazer {
  background: none;
  border: 0;
  padding: var(--e-1);
  color: var(--texto-fraco);
  font-size: var(--txt-xs);
  cursor: pointer;
  text-decoration: underline;
}
.perm__oculto {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}
</style>
