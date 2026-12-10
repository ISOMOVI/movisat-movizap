<script setup>
/* ============================================================================
   FIN_1.1 — Conferência de Fechamento. Migrada do FPSL
   (`conferencia_fechamento.html`) em 09/12/2026: mesmas rotas
   (`conferencia-fechamento`, `/interruptor`, `/rodar-agora`), pela passagem
   `/api/fpsl`.

   🚨 O ESTADO DO INTERRUPTOR VEM DO SERVIDOR, SEMPRE, e a tela pinta com o que
   ele DEVOLVEU, não com o que foi clicado. LIGAR NÃO RODA NA HORA: o laço relê
   a flag a cada `intervalo_min`, e o texto diz isso.
   🚨 "LIGADA" NUNCA FOI "RODOU" (16/10): a nota carrega a ÚLTIMA PASSADA.
   ⚠️ Quem liga: no FPSL era o owner de lá (`/painel/api/me`); aqui a tela é
   só do owner do MoviZap, então vale a sessão daqui.
   ⚠️ `null` no DataScope é "ainda não" (amarelo); `null` nos vereditos da
   oficina é "não dá para afirmar" (cinza). O motivo está no Detalhe.
   ============================================================================ */
import { computed, onMounted, onUnmounted, ref } from 'vue'

import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import { sessao } from '../../estado/sessao.js'
import { repetirVisivel } from '../../util/visivel.js'
import GavetaFin from './GavetaFin.vue'
import GradeFin from './GradeFin.vue'
import { quando, textoDoErro } from './formatos.js'

const itens = ref([])
const carregando = ref(true)
const erroGrade = ref('')
const chave = ref(null)          // o que o servidor disse do interruptor
const erroChave = ref('')
const mudando = ref(false)
const rodando = ref(false)
const msg = ref('')
const msgErro = ref(false)
const ficha = ref(null)
let parar = null

const ehDono = computed(() => !!(sessao.usuario && sessao.usuario.owner))

async function carregar() {
  try {
    const d = await fpsl.get('conferencia-fechamento?limit=500')
    itens.value = d.itens || []
    erroGrade.value = ''
  } catch (e) {
    erroGrade.value = 'Não deu para carregar: ' + textoDoErro(e)
  } finally {
    carregando.value = false
  }
}

async function carregarChave() {
  try {
    chave.value = await fpsl.get('conferencia-fechamento/interruptor')
    erroChave.value = ''
  } catch (e) {
    chave.value = null
    erroChave.value = 'estado desconhecido — ' + textoDoErro(e)
  }
}

function passadaEmTexto(d) {
  if (d.sem_registro) return 'Última passada: sem registro ainda.'
  const q = new Date(d.ultima_em)
  const qd = isNaN(q) ? d.ultima_em
    : q.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
  const resultado = d.ultimo_resultado ? ` — ${d.ultimo_resultado}` : ''
  return (d.atrasada ? 'Última passada (ATRASADA): ' : 'Última passada: ') + qd + resultado + '.'
}

const notaDaChave = computed(() => {
  const d = chave.value
  if (!d) return erroChave.value
  return (d.ativa
    ? `Roda sozinha a cada ${d.intervalo_min} min — ligar não roda na hora.`
    : (ehDono.value ? 'Nada roda sozinho enquanto estiver assim.'
                    : 'Nada roda sozinho enquanto estiver assim. Só o proprietário liga.'))
    + ' ' + passadaEmTexto(d)
})

async function mudarChave(e) {
  const querida = e.target.checked
  mudando.value = true
  try {
    chave.value = await fpsl.put('conferencia-fechamento/interruptor', { ativa: querida })
    msg.value = chave.value.ativa ? 'Rotina ligada.' : 'Rotina desligada.'
    msgErro.value = false
  } catch (err) {
    msg.value = 'Erro ao mudar o interruptor: ' + textoDoErro(err)
    msgErro.value = true
    await carregarChave()   // volta a mostrar a verdade do servidor
  } finally {
    mudando.value = false
  }
}

async function rodarAgora() {
  rodando.value = true
  try {
    const r = await fpsl.post('conferencia-fechamento/rodar-agora', {})
    msg.value = `${r.conferidas} OS conferidas · ${r.em_servico_realizado} em "Serviço Realizado" na janela de ${r.janela_dias} dias · ${r.datascope_sincronizadas} respostas do DataScope sincronizadas · ${r.datas_preenchidas} datas de finalização preenchidas.`
    msgErro.value = false
    await carregar()
  } catch (e) {
    msg.value = 'Erro: ' + textoDoErro(e)
    msgErro.value = true
  } finally {
    rodando.value = false
  }
}

const txtV = (ok) => (ok === true ? 'bate' : ok === false ? 'diverge' : '')
const txtS = (ok) => (ok === true ? 'bate' : ok === false ? 'não bate' : 'ainda não')
const algumaDiverge = (c) => [c.acao_ok, c.weso_ok, c.modelo_ok].includes(false) || c.datascope_ok === false
const tudoBate = (c) => c.acao_ok === true && c.weso_ok === true && c.modelo_ok === true && c.datascope_ok === true

/* `tipo` diz à célula como desenhar o selo: veredito (oficina) ou sinal (DataScope). */
const COLUNAS = [
  { rotulo: 'OS', largura: '10%', forte: true, valor: (c) => c.numero_os },
  { rotulo: 'Finalizada em', largura: '16%', valor: (c) => (c.finalizado_em ? quando(c.finalizado_em) : '') },
  { rotulo: 'Ação × problema', largura: '13%', tipo: 'veredito', campo: 'acao_ok', valor: (c) => txtV(c.acao_ok) },
  { rotulo: 'Vínculo na WESO', largura: '13%', tipo: 'veredito', campo: 'weso_ok', valor: (c) => txtV(c.weso_ok) },
  { rotulo: 'Modelo', largura: '12%', tipo: 'veredito', campo: 'modelo_ok', valor: (c) => txtV(c.modelo_ok) },
  { rotulo: 'DataScope', largura: '13%', tipo: 'sinal', campo: 'datascope_ok', valor: (c) => txtS(c.datascope_ok) },
  { rotulo: 'Conferido em', largura: '15%', valor: (c) => quando(c.conferido_em) },
]
const FILTROS = [
  { chave: 'resultado', rotulo: 'Resultado', tipo: 'select',
    opcoes: [['diverge', 'Alguma divergência'], ['bate', 'Tudo bate'], ['outra', 'Sem veredito completo']],
    testar: (c, v) => (v === 'diverge' ? algumaDiverge(c) : v === 'bate' ? tudoBate(c) : (!algumaDiverge(c) && !tudoBate(c))) },
  { chave: 'datascope', rotulo: 'DataScope', tipo: 'select',
    opcoes: [['bate', 'Bate'], ['nao', 'Não bate'], ['ainda', 'Ainda não']],
    testar: (c, v) => (v === 'bate' ? c.datascope_ok === true : v === 'nao' ? c.datascope_ok === false : c.datascope_ok == null) },
]
const ORDENS = [
  { rotulo: 'Finalizadas mais recentes', comparar: (a, b) => String(b.finalizado_em || '').localeCompare(String(a.finalizado_em || '')) },
  { rotulo: 'OS (maior primeiro)', comparar: (a, b) => (+b.numero_os || 0) - (+a.numero_os || 0) },
]
const textoDe = (c) => [c.numero_os, c.finalizado_por, c.detalhe, c.status_str].join(' ')

onMounted(() => {
  carregar()
  carregarChave()
  parar = repetirVisivel(carregar, 60000)
})
onUnmounted(() => { if (parar) parar() })
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Conferência de Fechamento</h1>
      <AjudaDaTela>
        Cada OS finalizada, conferida contra o problema, o vínculo na WESO, o
        modelo do equipamento e o formulário do DataScope, antes do fechamento.
      </AjudaDaTela>
    </header>

    <section class="cartao">
      <div class="cartao__corpo conf__ctrl">
        <label class="conf__chave" :class="{ 'conf__chave--travada': !ehDono }">
          <input type="checkbox" :checked="!!(chave && chave.ativa)" :disabled="!ehDono || mudando || !chave"
                 @change="mudarChave" />
          <span>{{ chave ? (chave.ativa ? 'Rotina ligada' : 'Rotina desligada') : '—' }}</span>
        </label>
        <span class="apagado pequeno conf__nota">{{ notaDaChave }}</span>
        <button type="button" class="botao botao--primario" :disabled="rodando" @click="rodarAgora">
          <i class="bi bi-play-fill" aria-hidden="true"></i> {{ rodando ? 'Rodando…' : 'Rodar agora' }}
        </button>
      </div>
    </section>

    <p v-if="msg" class="aviso" :class="msgErro ? 'aviso--erro' : 'aviso--ok'" role="status">{{ msg }}</p>

    <GradeFin
      :colunas="COLUNAS"
      :linhas="itens"
      :filtros="FILTROS"
      :ordens="ORDENS"
      :texto="textoDe"
      placeholder="OS, quem finalizou ou detalhe"
      rotulo-total="OS"
      :carregando="carregando"
      :erro="erroGrade"
      @abrir="ficha = $event"
    >
      <template #celula="{ coluna, linha }">
        <template v-if="coluna.tipo === 'veredito'">
          <span v-if="linha[coluna.campo] === true" class="chip chip--ok">bate</span>
          <span v-else-if="linha[coluna.campo] === false" class="chip chip--erro">diverge</span>
          <span v-else class="chip">—</span>
        </template>
        <template v-else-if="coluna.tipo === 'sinal'">
          <span v-if="linha[coluna.campo] === true" class="chip chip--ok">bate</span>
          <span v-else-if="linha[coluna.campo] === false" class="chip chip--erro">não bate</span>
          <span v-else class="chip chip--aviso">ainda não</span>
        </template>
        <template v-else>
          <template v-if="coluna.valor(linha) !== '' && coluna.valor(linha) != null">{{ coluna.valor(linha) }}</template>
          <span v-else class="apagado">—</span>
        </template>
      </template>
    </GradeFin>

    <GavetaFin :aberta="!!ficha" :titulo="ficha ? 'OS ' + ficha.numero_os : ''" :sub="ficha ? ficha.status_str || '' : ''"
               @fechar="ficha = null">
      <dl v-if="ficha" class="conf__ficha">
        <dt>Situação no ERP</dt><dd>{{ ficha.status_str || '—' }}</dd>
        <dt>Finalizada em</dt>
        <dd>
          <template v-if="ficha.finalizado_em">{{ quando(ficha.finalizado_em) }}</template>
          <span v-else class="chip">sem data</span>
        </dd>
        <dt>Finalizada por</dt><dd>{{ ficha.finalizado_por || '—' }}</dd>
        <template v-for="c in COLUNAS.filter((x) => x.tipo)" :key="c.rotulo">
          <dt>{{ c.rotulo }}</dt>
          <dd>
            <span v-if="ficha[c.campo] === true" class="chip chip--ok">bate</span>
            <span v-else-if="ficha[c.campo] === false" class="chip chip--erro">{{ c.tipo === 'sinal' ? 'não bate' : 'diverge' }}</span>
            <span v-else class="chip" :class="{ 'chip--aviso': c.tipo === 'sinal' }">{{ c.tipo === 'sinal' ? 'ainda não' : '—' }}</span>
            <template v-if="c.tipo === 'sinal' && ficha.datascope_form_state"> ({{ ficha.datascope_form_state }})</template>
          </dd>
        </template>
        <dt>Detalhe</dt><dd class="conf__detalhe">{{ ficha.detalhe || '—' }}</dd>
        <dt>Conferido em</dt><dd>{{ quando(ficha.conferido_em) }}</dd>
      </dl>
    </GavetaFin>
  </div>
</template>

<style scoped>
.tela { display: flex; flex-direction: column; gap: var(--e-4); }
.tela__cabecalho { display: flex; align-items: center; gap: var(--e-2); }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.conf__ctrl { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-3); }
.conf__chave { display: inline-flex; align-items: center; gap: var(--e-2); font-weight: var(--peso-forte); cursor: pointer; }
.conf__chave input { width: 20px; height: 20px; accent-color: var(--acento); }
.conf__chave--travada { cursor: not-allowed; opacity: .7; }
.conf__nota { flex: 1; min-width: 220px; }
.conf__ficha { display: grid; grid-template-columns: 150px 1fr; gap: var(--e-2) var(--e-4); margin: 0; }
.conf__ficha dt { color: var(--texto-fraco); }
.conf__ficha dd { margin: 0; }
.conf__detalhe { white-space: pre-wrap; }
</style>
