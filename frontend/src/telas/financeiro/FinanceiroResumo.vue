<script setup>
/* ============================================================================
   REC_1.1 — Resumo do Financeiro. Migrada do FPSL (`financeiro.html`) em
   09/12/2026: `receita/cartoes` (10/12) e `receita/serie`, pela passagem
   `/api/fpsl`. O FPSL continua dono do dado e da regra.

   🚨 `null` vira TRAVESSÃO, nunca R$ 0,00: zero afirmaria que ninguém pagou.
   ⚠️ O pé de cada cartão carrega CONTAGEM ou COMPETÊNCIA -- fato medido --,
   nunca juízo sobre o dado (dele, 03/12).

   🔵 10/12, dele: *"Do financeiro deve ter o faturado mês anterior | Entradas
   (as OS dos termos que geraram acréscimos fixos ou variáveis) e saídas (mesmo
   conceito - somente OS de termos) | Expectativa do próximo mês"*. Os quatro
   cartões vêm prontos de `receita/cartoes` (a fonte de cada número está no
   `receita_leitura.cartoes` do FPSL). Entradas e saídas mostram "—" no valor:
   a operação não grava o valor do termo.
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'

import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import { baixarCsv, cent, dinOuNada, isoCurto, textoDoErro } from './formatos.js'

const dados = ref(null)
const serie = ref([])
const carregando = ref(true)
const erro = ref('')

async function carregar() {
  carregando.value = true
  erro.value = ''
  try {
    const [t, s] = await Promise.all([fpsl.get('receita/cartoes'), fpsl.get('receita/serie')])
    dados.value = t
    serie.value = (s && s.serie) || []
  } catch (e) {
    erro.value = 'Erro: ' + textoDoErro(e)
  } finally {
    carregando.value = false
  }
}

const cartoes = computed(() => {
  const t = dados.value
  if (!t) return []
  const f = t.faturado || {}, en = t.entradas || {}, sa = t.saidas || {}, ex = t.expectativa || {}
  const termos = (o) => (o.termos || 0) + ' termos · ' + (o.placas || 0) + ' placas'
  return [
    ['Faturado · ' + (f.competencia || '—'), dinOuNada(f.total), (f.linhas || 0) + ' linhas'],
    ['Entradas · ' + (en.competencia || '—'), dinOuNada(en.valor), termos(en)],
    ['Saídas · ' + (sa.competencia || '—'), dinOuNada(sa.valor), termos(sa)],
    ['Expectativa · ' + (ex.competencia || '—'), dinOuNada(ex.total),
     'fixo ' + dinOuNada(ex.fixo) + ' · variável ' + dinOuNada(ex.variavel)],
  ]
})


const teto = computed(() => Math.max(...serie.value.map((x) => cent(x.total)), 0.01))
function altura(x) { return Math.round(100 * cent(x.total) / teto.value) + '%' }

function baixar() {
  baixarCsv('financeiro_serie', [['Competência', 'Procedência', 'Linhas', 'Total']].concat(
    serie.value.map((x) => [x.competencia, x.agendado ? 'agendado' : 'executado', x.linhas, x.total || ''])))
}

onMounted(carregar)
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Resumo</h1>
      <AjudaDaTela>
        O faturado do mês anterior, as entradas e saídas por termo, a expectativa
        do mês corrente e a receita do contrato por competência: o executado
        (meses fechados) e o agendado (o que a carteira já prevê).
      </AjudaDaTela>
    </header>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <div class="resumo__cartoes">
      <div v-for="c in cartoes" :key="c[0]" class="cartao resumo__cartao">
        <div class="resumo__rotulo">{{ c[0] }}</div>
        <div class="resumo__valor">{{ c[1] }}</div>
        <div class="apagado pequeno">{{ c[2] }}</div>
      </div>
    </div>

    <!-- 10/12, dele (de novo -- já pedido em 03/12 e 08/12): o cartão de bastidor
         'Sem dado de recebido / Espelho do ERP / Sincronizado em / Rotina / Última
         passada' SAIU. A tela mostra o dado; o motivo de faltar não é papel dela. -->

    <section class="cartao">
      <div class="cartao__corpo">
        <h2 class="resumo__titulo">Receita por competência</h2>
        <div class="resumo__legenda">
          <span><i class="resumo__amostra resumo__amostra--executado"></i>executado</span>
          <span><i class="resumo__amostra resumo__amostra--agendado"></i>agendado</span>
        </div>
        <div class="resumo__barras">
          <div v-for="x in serie" :key="x.competencia" data-barra class="resumo__coluna"
               :title="`${x.competencia} — R$ ${x.total || '—'}${x.agendado ? ' (agendado)' : ''}`">
            <div class="resumo__barra" :class="{ 'resumo__barra--agendado': x.agendado }" :style="{ height: altura(x) }"></div>
          </div>
        </div>
        <div class="resumo__eixo">
          <div v-for="x in serie" :key="x.competencia">{{ x.competencia.slice(5) }}</div>
        </div>
      </div>
    </section>

    <div class="resumo__barra-lista">
      <button type="button" class="botao botao--contorno botao--pequeno" @click="baixar">
        <i class="bi bi-download" aria-hidden="true"></i> Baixar
      </button>
    </div>
    <section class="cartao">
      <p v-if="carregando" class="apagado resumo__nota">Carregando…</p>
      <p v-else-if="!serie.length" class="apagado resumo__nota">A carteira não foi carregada.</p>
      <table v-else class="tabela">
        <thead>
          <tr><th>Competência</th><th>Procedência</th><th class="resumo__num">Linhas</th><th class="resumo__num">Total</th></tr>
        </thead>
        <tbody>
          <tr v-for="x in serie" :key="x.competencia">
            <td class="mono">{{ x.competencia }}</td>
            <td>
              <span v-if="x.agendado" class="chip chip--aviso">agendado</span>
              <span v-else class="chip chip--ok">executado</span>
            </td>
            <td class="resumo__num">{{ x.linhas }}</td>
            <td class="resumo__num">{{ x.total || '—' }}</td>
          </tr>
        </tbody>
      </table>
    </section>
  </div>
</template>

<style scoped>
.tela { display: flex; flex-direction: column; gap: var(--e-4); }
.tela__cabecalho { display: flex; align-items: center; gap: var(--e-2); }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.resumo__cartoes { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: var(--e-3); }
.resumo__cartao { padding: var(--e-4); display: flex; flex-direction: column; gap: var(--e-1); }
.resumo__rotulo {
  font-size: var(--txt-xs);
  font-weight: var(--peso-forte);
  text-transform: uppercase;
  letter-spacing: .03em;
  color: var(--texto-fraco);
}
.resumo__valor { font-size: var(--txt-2xl); font-weight: var(--peso-forte); font-variant-numeric: tabular-nums; }
.resumo__titulo { margin: 0 0 var(--e-3); font-size: var(--txt-lg); }
.resumo__num { text-align: right; font-variant-numeric: tabular-nums; }
.resumo__nota { padding: var(--e-4); margin: 0; }
.resumo__legenda { display: flex; flex-wrap: wrap; gap: var(--e-4); margin-bottom: var(--e-3); font-size: var(--txt-sm); color: var(--texto-fraco); }
.resumo__legenda span { display: inline-flex; align-items: center; gap: var(--e-2); }
.resumo__amostra { display: inline-block; width: 12px; height: 12px; border-radius: var(--r-sm); }
.resumo__amostra--executado, .resumo__barra { background: var(--acento); }
.resumo__amostra--agendado, .resumo__barra--agendado {
  background: repeating-linear-gradient(45deg, var(--acento-borda) 0 3px, var(--acento-suave) 3px 6px);
}
.resumo__barras {
  display: flex;
  align-items: flex-end;
  gap: 5px;
  height: 210px;
  border-bottom: 1.5px solid var(--borda);
}
.resumo__coluna { flex: 1; height: 100%; display: flex; flex-direction: column; justify-content: flex-end; }
.resumo__barra { border-radius: var(--r-sm) var(--r-sm) 0 0; }
.resumo__eixo { display: flex; gap: 5px; margin-top: var(--e-1); font-size: var(--txt-xs); color: var(--texto-fraco); }
.resumo__eixo div { flex: 1; text-align: center; }
.resumo__barra-lista { display: flex; justify-content: flex-end; }
</style>
