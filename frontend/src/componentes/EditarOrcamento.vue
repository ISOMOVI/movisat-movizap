<!-- ===========================================================================
  Editar o orçamento — 🆕 10/12, dele: *"editar os orçamentos pela tela de
  orçamentos e reenviar ao técnico e fixar a alteração mesmo - contudo, se já
  tiver saído da etapa 1 do serviço de fechamento dos técnicos - aba 2
  financeiro - não poderá editar, pois irá dar conflito - alterações e criações
  geram logs internos sempre"*.

  Uma função só, usada em dois lugares: a tela de Orçamentos (`ORC_1.1`) e a aba
  "Últimos orçamentos" do modal do técnico. 🚨 A TRAVA É DO SERVIDOR: a tela só
  mostra a frase que ele devolve; o PUT confere de novo. Mesmo número, versão + 1,
  o PDF novo vai na conversa do técnico.
=========================================================================== -->
<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { api, ErroDeApi } from '../api/cliente.js'
import OsDaLinha from './OsDaLinha.vue'
import ResultadoNaOs from './ResultadoNaOs.vue'

const props = defineProps({ orcamentoId: { type: Number, required: true } })
const emit = defineEmits(['fechar', 'salvo'])

const carregando = ref(true)
const erro = ref('')
const dados = ref(null)
const linhas = ref([])
const ordens = ref('')
const motivo = ref('')
const salvando = ref(false)
const resultado = ref(null)

const catalogo = computed(() => dados.value?.catalogo || [])

function linhaDe(i) {
  return { servico: i.servico, unidade: i.unidade || 'un',
           preco_unit: i.preco_unit || '', quantidade: i.quantidade || '1',
           /* 🆕 11/12: de qual OS é a linha (migração 149). */
           os: (i.ordens_os || []).map(Number) }
}

async function carregar() {
  carregando.value = true
  erro.value = ''
  try {
    dados.value = await api.get(`/api/orcamentos/${props.orcamentoId}/edicao`)
    linhas.value = (dados.value.orcamento.itens || []).map(linhaDe)
    ordens.value = (dados.value.orcamento.ordens_os || []).join(', ')
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui abrir este orçamento.'
  } finally {
    carregando.value = false
  }
}

function trocarServico(l) {
  const achado = catalogo.value.find((c) => c.servico === l.servico)
  if (!achado) return
  l.unidade = achado.unidade
  if (achado.preco_unit && !String(l.preco_unit || '').trim()) l.preco_unit = achado.preco_unit
}

function adicionar() {
  const p = catalogo.value[0] || { servico: '', unidade: 'un' }
  linhas.value.push({ servico: p.servico, unidade: p.unidade, preco_unit: p.preco_unit || '', quantidade: '1', os: [] })
}

function tirar(i) { linhas.value.splice(i, 1) }

const ordensLista = computed(() => ordens.value.split(/[\s,;]+/).map((s) => s.trim())
  .filter(Boolean).map(Number).filter((n) => Number.isInteger(n) && n > 0))

const podeSalvar = computed(() => dados.value?.editavel && linhas.value.length
  && motivo.value.trim() && !salvando.value)

async function salvar() {
  if (!podeSalvar.value) return
  salvando.value = true
  erro.value = ''
  try {
    resultado.value = await api.put(`/api/orcamentos/${props.orcamentoId}`, {
      itens: linhas.value.map((l) => ({ servico: l.servico, unidade: l.unidade,
                                       preco_unit: l.preco_unit, quantidade: l.quantidade,
                                       os: (l.os || []).filter((o) => ordensLista.value.includes(o)) })),
      ordens: ordensLista.value,
      motivo: motivo.value.trim(),
    })
    emit('salvo', resultado.value)
    await carregar()
    motivo.value = ''
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não deu para salvar a alteração.'
  } finally {
    salvando.value = false
  }
}

function aoGravarNaOs(r) {
  dados.value = { ...dados.value, orcamento: { ...dados.value.orcamento, os_gravacao: r } }
}

const NOME_DA_ACAO = { criado: 'criado', editado: 'alterado', reenviado: 'reenviado', cancelado: 'cancelado' }
function quando(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return `${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')} `
    + `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}
function reais(c) { return (Number(c || 0) / 100).toLocaleString('pt-BR', { minimumFractionDigits: 2 }) }

function aoTeclar(e) {
  if (e.key === 'Escape' && !salvando.value) { e.preventDefault(); emit('fechar') }
}
onMounted(() => { document.addEventListener('keydown', aoTeclar); carregar() })
onBeforeUnmount(() => document.removeEventListener('keydown', aoTeclar))
</script>

<template>
  <div class="edo__fundo" @click.self="emit('fechar')">
    <section class="edo" role="dialog" aria-modal="true" aria-label="Editar orçamento">
      <header class="edo__topo">
        <strong v-if="dados">
          Orçamento nº {{ dados.orcamento.numero }}
          <span class="edo__selo">versão {{ dados.orcamento.versao || 1 }}</span>
        </strong>
        <button class="botao botao--icone botao--fantasma" type="button" aria-label="Fechar"
                title="Fechar" @click="emit('fechar')"><i class="bi bi-x-lg" aria-hidden="true"></i></button>
      </header>

      <p v-if="carregando" class="apagado">Abrindo…</p>
      <template v-else-if="dados">
        <p v-if="!dados.editavel" class="aviso aviso--erro edo__trava">
          <i class="bi bi-lock" aria-hidden="true"></i> Não dá para editar: {{ dados.trava }}.
        </p>

        <template v-else>
          <table class="edo__tabela">
            <thead><tr><th>Serviço</th><th>Preço</th><th>Qtd</th><th v-if="ordensLista.length > 1">OS da linha</th><th></th></tr></thead>
            <tbody>
              <tr v-for="(l, i) in linhas" :key="i">
                <td>
                  <select v-model="l.servico" class="campo__entrada" :aria-label="`Serviço da linha ${i + 1}`"
                          @change="trocarServico(l)">
                    <option v-for="c in catalogo" :key="c.servico" :value="c.servico">{{ c.servico }}</option>
                    <option v-if="!catalogo.some((c) => c.servico === l.servico)" :value="l.servico">{{ l.servico }}</option>
                  </select>
                </td>
                <td><input v-model="l.preco_unit" class="campo__entrada edo__num" inputmode="decimal"
                           :aria-label="`Preço da linha ${i + 1}`"></td>
                <td><input v-model="l.quantidade" class="campo__entrada edo__num" inputmode="decimal"
                           :aria-label="`Quantidade da linha ${i + 1}`"> <span class="apagado">{{ l.unidade }}</span></td>
                <td v-if="ordensLista.length > 1">
                  <OsDaLinha v-model="l.os" :ordens="ordensLista" :rotulo="`OS da linha ${i + 1}`" />
                </td>
                <td><button class="botao botao--icone botao--fantasma" type="button" aria-label="Tirar a linha"
                            title="Tirar a linha" @click="tirar(i)"><i class="bi bi-trash" aria-hidden="true"></i></button></td>
              </tr>
            </tbody>
          </table>
          <button class="botao botao--pequeno botao--contorno edo__mais" type="button" @click="adicionar">+ linha</button>

          <label class="edo__campo">OS (separadas por vírgula)
            <input v-model="ordens" class="campo__entrada" inputmode="numeric">
          </label>
          <p v-if="dados.escreve_os && ordensLista.length > 1" class="apagado pequeno edo__dica">
            Ao salvar, o valor de cada linha é gravado na OS marcada nela. Linha em mais de uma OS reparte o valor por igual.
          </p>
          <label class="edo__campo">Motivo da alteração
            <textarea v-model="motivo" class="campo__entrada" rows="2" maxlength="500"></textarea>
          </label>
        </template>

        <p v-if="resultado" class="aviso aviso--ok">
          Versão {{ resultado.versao }} salva<template v-if="resultado.enviado && resultado.enviado.ok"> e enviada ao técnico</template>.
          <template v-if="resultado.enviado && !resultado.enviado.ok"> O envio não foi: {{ resultado.enviado.motivo }}</template>
        </p>
        <p v-if="erro" class="aviso aviso--erro">{{ erro }}</p>

        <!-- 🆕 11/12: o que aconteceu com a OS na última gravação, e o
             "gravar de novo". Vem do que o servidor guardou. -->
        <ResultadoNaOs :resultado="dados.orcamento.os_gravacao" :orcamento-id="orcamentoId"
                       @gravado="aoGravarNaOs" />

        <div class="edo__acoes">
          <button class="botao botao--contorno" type="button" @click="emit('fechar')">Fechar</button>
          <button v-if="dados.editavel" class="botao botao--primario" type="button"
                  :disabled="!podeSalvar" @click="salvar">
            {{ salvando ? 'Salvando…' : 'Salvar e reenviar ao técnico' }}
          </button>
        </div>

        <div v-if="dados.historico && dados.historico.length" class="edo__historico">
          <strong class="pequeno">Histórico</strong>
          <ul>
            <li v-for="(h, i) in dados.historico" :key="i">
              {{ quando(h.em) }} · {{ NOME_DA_ACAO[h.acao] || h.acao }}<template v-if="h.versao"> (versão {{ h.versao }})</template>
              <template v-if="h.atendente_nome"> por {{ h.atendente_nome }}</template>
              <template v-if="h.antes && h.depois"> — total R$ {{ reais(h.antes.total_centavos) }} → R$ {{ reais(h.depois.total_centavos) }}</template>
              <template v-if="h.motivo"> — "{{ h.motivo }}"</template>
            </li>
          </ul>
        </div>
      </template>
      <p v-else-if="erro" class="aviso aviso--erro">{{ erro }}</p>
    </section>
  </div>
</template>

<style scoped>
.edo__fundo {
  position: fixed; inset: 0; z-index: var(--z-modal);
  background: rgba(15, 23, 42, .35);
  display: flex; align-items: center; justify-content: center; padding: var(--e-3);
}
.edo {
  background: var(--superficie); border: 1px solid var(--borda); border-radius: var(--r-md);
  box-shadow: var(--sombra-2); padding: var(--e-4); width: min(760px, 96vw);
  max-height: 92vh; overflow-y: auto; display: flex; flex-direction: column; gap: var(--e-3);
}
.edo__topo { display: flex; align-items: center; justify-content: space-between; gap: var(--e-2); }
.edo__selo {
  margin-left: var(--e-2); font-size: var(--txt-xs); font-weight: var(--peso-medio);
  border: 1px solid var(--borda); border-radius: var(--r-full); padding: 1px var(--e-2);
}
.edo__trava { margin: 0; }
.edo__tabela { width: 100%; border-collapse: collapse; }
.edo__tabela th { text-align: left; font-size: var(--txt-xs); color: var(--texto-fraco); padding: var(--e-1); }
.edo__tabela td { padding: var(--e-1); vertical-align: middle; }
.edo__num { width: 7em; text-align: right; }
.edo__mais { align-self: flex-start; }
.edo__dica { margin: 0; }
.edo__campo { display: flex; flex-direction: column; gap: var(--e-1); font-size: var(--txt-sm); color: var(--texto-fraco); }
.edo__acoes { display: flex; justify-content: flex-end; gap: var(--e-2); }
.edo__historico { border-top: 1px solid var(--borda); padding-top: var(--e-2); }
.edo__historico ul { margin: var(--e-1) 0 0; padding-left: var(--e-4); font-size: var(--txt-sm); color: var(--texto-fraco); }
</style>
