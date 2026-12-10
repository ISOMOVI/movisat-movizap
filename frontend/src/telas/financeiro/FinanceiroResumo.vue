<script setup>
/* ============================================================================
   REC_1.1 — Resumo do Financeiro. Migrada do FPSL (`financeiro.html`) em
   09/12/2026: mesmas rotas (`receita/topo`, `receita/serie`), pela passagem
   `/api/fpsl`. O FPSL continua dono do dado e da regra.

   🚨 `null` vira TRAVESSÃO, nunca R$ 0,00: zero afirmaria que ninguém pagou.
   ⚠️ O pé de cada cartão carrega CONTAGEM ou COMPETÊNCIA -- fato medido --,
   nunca juízo sobre o dado (dele, 03/12).
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'

import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import { baixarCsv, cent, dinOuNada, isoCurto, textoDoErro } from './formatos.js'

const topo = ref(null)
const serie = ref([])
const carregando = ref(true)
const erro = ref('')

async function carregar() {
  carregando.value = true
  erro.value = ''
  try {
    const [t, s] = await Promise.all([fpsl.get('receita/topo'), fpsl.get('receita/serie')])
    topo.value = t
    serie.value = (s && s.serie) || []
  } catch (e) {
    erro.value = 'Erro: ' + textoDoErro(e)
  } finally {
    carregando.value = false
  }
}

const cartoes = computed(() => {
  const t = topo.value
  if (!t) return []
  const e = t.espelho || {}, ex = t.executado || {}, ag = t.agendado || {}
  return [
    ['Executado · ' + (ex.competencia || '—'), dinOuNada(ex.total), (ex.linhas || 0) + ' linhas'],
    ['Agendado · ' + (ag.competencia || '—'), dinOuNada(ag.total), (ag.linhas || 0) + ' linhas'],
    ['Recebido', dinOuNada(e.recebido), e.linhas == null ? '' : e.linhas + ' linhas'],
    ['Cobertura de preço', t.cobertura == null ? '—' : t.cobertura + '%',
     t.placas_cobraveis + ' de ' + (t.placas_ativas_na_ctr || 0) + ' ativas na CTR'],
  ]
})

/* O cartão do espelho só aparece quando falta o recebido (rotina desligada ou
   espelho não lido) -- como no HTML de origem. */
const espelho = computed(() => {
  const e = topo.value && topo.value.espelho
  return e && (!e.rotina_ativa || !e.lido) ? e : null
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
        A receita do contrato por competência: o executado (meses fechados) e o
        agendado (o que a carteira já prevê), com a cobertura de preço das placas.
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

    <section v-if="espelho" class="cartao resumo__espelho">
      <div class="cartao__corpo">
        <h2 class="resumo__titulo resumo__titulo--erro">Sem dado de recebido</h2>
        <table class="tabela">
          <tbody>
            <tr><td>Espelho do ERP</td><td class="resumo__num">{{ espelho.linhas == null ? '—' : espelho.linhas }} linhas</td></tr>
            <tr><td>Sincronizado em</td><td class="resumo__num">{{ isoCurto(espelho.sincronizado_em) || '—' }}</td></tr>
            <tr><td>Rotina</td><td class="resumo__num">{{ espelho.rotina_ativa ? 'ligada' : 'desligada' }}</td></tr>
            <tr><td>Última passada</td><td class="resumo__num">{{ isoCurto(espelho.rotina_ultima_em) || '—' }} · {{ espelho.rotina_resultado || '—' }}</td></tr>
          </tbody>
        </table>
      </div>
    </section>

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
.resumo__espelho { border-color: var(--erro-borda); }
.resumo__titulo { margin: 0 0 var(--e-3); font-size: var(--txt-lg); }
.resumo__titulo--erro { color: var(--erro); }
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
