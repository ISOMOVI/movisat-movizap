<!-- =============================================================================
  MOVER EM GRUPO (10/12) — vários cards do Painel OP para a mesma etapa.
  🔵 Dele: *"mover tickets em grupo a partir do filtro de número de termo ou
  cliente e a mensagem enviada ser somente referente ao grupo, mas informando as
  placas e OS envolvidas"* (a transferência de titularidade, que na WESO é uma
  ação só e aqui a Erika movia card a card).
  🚨 A tela só escolhe e mostra: as regras do mover e do aviso são as do card
  sozinho, no servidor (`movizap/mover_grupo.py`). Antes de mover, o servidor diz
  o que vai acontecer (a prévia: uma mensagem por cliente, e as OS sem aviso).
============================================================================= -->
<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { api, ErroDeApi } from '../api/cliente.js'

const props = defineProps({
  colunas: { type: Array, default: () => [] },
  cards: { type: Array, default: () => [] },
})
const emit = defineEmits(['fechar', 'movido'])

const TETO = 30
const por = ref('termo')
const valor = ref('')
const marcados = ref([])
const destino = ref('')
const previa = ref(null)
const resultado = ref(null)
const erro = ref('')
const ocupado = ref(false)

/* 🆕 10/12: o Esc fecha (padrão de ModalEdicao/HubAnexos). A raiz não recebe
   foco, então o `@keydown.esc` dela nunca disparava. Movendo, não fecha. */
function aoTeclar(e) {
  if (e.key !== 'Escape' || ocupado.value) return
  e.preventDefault()
  emit('fechar')
}
onMounted(() => document.addEventListener('keydown', aoTeclar))
onBeforeUnmount(() => document.removeEventListener('keydown', aoTeclar))

function normal(s) {
  return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '')
    .toLowerCase().trim()
}

const colunasDeDestino = computed(() => props.colunas.filter(c => c.situacao_id))
const tituloDa = (sid) => (props.colunas.find(c => c.situacao_id === sid) || {}).titulo || ''

/* Só cards que SÃO OS: chamado sem OS não muda de situação no Harmonit. */
const achados = computed(() => {
  const v = valor.value.trim()
  if (!v) return []
  const os = props.cards.filter(c => c.numero_ordem)
  if (por.value === 'termo') {
    return os.filter(c => String(c.termo || '').trim() === v)
  }
  if (v.length < 2) return []
  const alvo = normal(v)
  return os.filter(c => normal(c.cliente).includes(alvo))
})

watch(achados, (lista) => {
  marcados.value = lista.map(c => c.numero_ordem)
  previa.value = null
})

const selecionados = computed(() => achados.value.filter(
  c => marcados.value.includes(c.numero_ordem)
    && c.situacao_id !== Number(destino.value)))
const jaNoDestino = computed(() => achados.value.filter(
  c => marcados.value.includes(c.numero_ordem) && c.situacao_id === Number(destino.value)).length)
const clientes = computed(() => new Set(selecionados.value.map(c => c.cliente || '')).size)
const passouDoTeto = computed(() => selecionados.value.length > TETO)
const podeConferir = computed(() => Boolean(destino.value) && selecionados.value.length > 0
  && !passouDoTeto.value && !ocupado.value)
const comAviso = computed(() => (previa.value?.grupos || []).filter(g => g.pergunta))

function placasDe(c) {
  return (c.placas || []).map(p => p.placa || p).filter(Boolean).join(', ')
}

function limparPrevia() { previa.value = null; erro.value = '' }

async function conferir() {
  erro.value = ''
  ocupado.value = true
  try {
    previa.value = await api.post('/api/paineis/operacao/grupo/previa', {
      numeros: selecionados.value.map(c => c.numero_ordem),
      para_situacao: Number(destino.value),
    })
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui conferir este grupo.'
  } finally {
    ocupado.value = false
  }
}

async function mover(avisar) {
  erro.value = ''
  ocupado.value = true
  try {
    resultado.value = await api.post('/api/paineis/operacao/grupo/mover', {
      cards: selecionados.value.map(c => ({ numero_os: c.numero_ordem,
                                             situacao_esperada: c.situacao_id ?? null })),
      para_situacao: Number(destino.value),
      avisar: Boolean(avisar),
    })
    emit('movido')
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui mover este grupo.'
  } finally {
    ocupado.value = false
  }
}

const recusados = computed(() => (resultado.value?.resultados || []).filter(r => !r.ok))
function quem(a) {
  return a.quem_resolve === 'operador' ? 'Você pode resolver.' : 'Precisa do Iago.'
}
</script>

<template>
  <div class="modal" role="dialog" aria-modal="true" aria-labelledby="meg-titulo"
       @click.self="emit('fechar')" @keydown.esc="emit('fechar')">
    <div class="modal__caixa meg__caixa">
      <h2 id="meg-titulo" class="modal__titulo">Mover em grupo</h2>

      <template v-if="!resultado">
        <div class="meg__filtro">
          <label class="campo meg__campo">
            <span class="campo__rotulo">Filtrar por</span>
            <select v-model="por" class="campo__entrada" name="meg-por" @change="limparPrevia">
              <option value="termo">Número do termo</option>
              <option value="cliente">Cliente</option>
            </select>
          </label>
          <label class="campo meg__campo meg__campo--largo">
            <span class="campo__rotulo">{{ por === 'termo' ? 'Termo' : 'Cliente' }}</span>
            <input v-model="valor" class="campo__entrada" name="meg-valor" autocomplete="off"
                   :placeholder="por === 'termo' ? 'ex.: 8952' : 'nome do cliente'">
          </label>
        </div>

        <p v-if="valor.trim() && !achados.length" class="apagado">
          Nenhum card de OS com {{ por === 'termo' ? 'este termo' : 'este cliente' }}.
        </p>

        <div v-if="achados.length" class="modal__opcoes meg__lista">
          <label v-for="c in achados" :key="c.numero_ordem" class="modal__opcao meg__item">
            <input v-model="marcados" type="checkbox" :value="c.numero_ordem" @change="limparPrevia">
            <span class="meg__os">OS {{ c.numero_ordem }}</span>
            <span class="meg__info">
              {{ c.cliente || '—' }}<template v-if="c.termo"> · termo {{ c.termo }}</template>
              <template v-if="placasDe(c)"> · {{ placasDe(c) }}</template>
              · {{ tituloDa(c.situacao_id) || '—' }}
            </span>
          </label>
        </div>

        <label class="campo">
          <span class="campo__rotulo">Etapa de destino</span>
          <select v-model="destino" class="campo__entrada" name="meg-destino" @change="limparPrevia">
            <option value="" disabled>Escolha a etapa</option>
            <option v-for="c in colunasDeDestino" :key="c.situacao_id" :value="String(c.situacao_id)">
              {{ c.titulo }}
            </option>
          </select>
        </label>

        <p v-if="jaNoDestino" class="apagado">{{ jaNoDestino }} já está(ão) nesta etapa e fica(m) de fora.</p>
        <p v-if="passouDoTeto" class="aviso aviso--erro" role="alert">
          São {{ selecionados.length }} cards; o grupo vai até {{ TETO }} por vez.
        </p>

        <div v-if="previa" class="meg__previa">
          <p class="meg__resumo">
            <strong>{{ selecionados.length }}</strong> card(s) de
            <strong>{{ clientes }}</strong> cliente(s) vão para
            <strong>{{ tituloDa(Number(destino)) }}</strong>.
          </p>
          <p v-if="previa.motivo === 'desligado'" class="apagado">Esta etapa não envia aviso ao cliente.</p>
          <p v-if="comAviso.length > 1" class="meg__nota">
            Uma mensagem por cliente: {{ comAviso.length }} envios.
          </p>
          <div v-for="g in previa.grupos" :key="g.telefone || g.numeros.join()" class="meg__grupo">
            <p class="meg__para">
              Para <strong>{{ g.telefone || '—' }}</strong> · OS {{ g.numeros.join(', ') }}
            </p>
            <pre v-if="g.pergunta" class="meg__texto">{{ g.texto }}</pre>
            <p v-else class="aviso aviso--atencao">
              Não vai sair: {{ g.motivo }} <span v-if="g.como">{{ g.como }}</span>
            </p>
          </div>
          <div v-if="(previa.fora || []).length" class="aviso aviso--atencao">
            <p class="meg__fora-titulo">Sem aviso ao cliente:</p>
            <ul class="meg__lista-simples">
              <li v-for="f in previa.fora" :key="f.numero_os">OS {{ f.numero_os }}: {{ f.motivo }}</li>
            </ul>
          </div>
        </div>

        <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

        <div class="modal__acoes">
          <button class="botao botao--contorno" type="button" @click="emit('fechar')">Cancelar</button>
          <button v-if="!previa" class="botao botao--primario" type="button"
                  :disabled="!podeConferir" @click="conferir">Conferir</button>
          <template v-else>
            <button v-if="comAviso.length" class="botao botao--contorno" type="button"
                    :disabled="ocupado" @click="mover(false)">Mover sem avisar</button>
            <button class="botao botao--primario" type="button" :disabled="ocupado"
                    @click="mover(comAviso.length > 0)">
              {{ comAviso.length ? 'Mover e avisar' : `Mover ${selecionados.length} card(s)` }}
            </button>
          </template>
        </div>
      </template>

      <template v-else>
        <p class="meg__resumo" role="status">
          <strong>{{ resultado.andaram }}</strong> de
          {{ resultado.andaram + resultado.recusados }} card(s) foram para
          <strong>{{ tituloDa(resultado.para) }}</strong>.
        </p>
        <div v-if="recusados.length" class="aviso aviso--erro">
          <p class="meg__fora-titulo">Não andaram:</p>
          <ul class="meg__lista-simples">
            <li v-for="r in recusados" :key="r.numero_os">OS {{ r.numero_os }}: {{ r.motivo }}</li>
          </ul>
        </div>
        <ul v-if="(resultado.avisos || []).length" class="meg__lista-simples meg__avisos">
          <li v-for="(a, i) in resultado.avisos" :key="i">
            <template v-if="a.enviou">
              <i class="bi bi-check2" aria-hidden="true"></i>
              Mensagem enviada para {{ a.telefone }} (OS {{ (a.numeros || []).join(', ') }}).
            </template>
            <template v-else-if="a.recusado">
              Sem aviso ao cliente (OS {{ (a.numeros || []).join(', ') }}).
            </template>
            <template v-else>
              <strong>Não enviei</strong> (OS {{ (a.numeros || []).join(', ') }}): {{ a.motivo }}
              {{ quem(a) }} <span v-if="a.como">{{ a.como }}</span>
            </template>
          </li>
        </ul>
        <div class="modal__acoes">
          <button class="botao botao--primario" type="button" @click="emit('fechar')">Fechar</button>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.meg__caixa { max-width: 720px; }
.meg__filtro { display: flex; flex-wrap: wrap; gap: var(--e-3); }
.meg__campo { flex: 1 1 160px; margin-bottom: var(--e-3); }
.meg__campo--largo { flex: 2 1 220px; }
.meg__lista { max-height: 32vh; }
.meg__item { align-items: flex-start; }
.meg__os { font-weight: var(--peso-forte); white-space: nowrap; }
.meg__info { color: var(--texto-fraco); min-width: 0; overflow-wrap: anywhere; }
.meg__previa { display: flex; flex-direction: column; gap: var(--e-2); margin-top: var(--e-2); }
.meg__resumo { margin: 0; }
.meg__nota { margin: 0; color: var(--texto-fraco); }
.meg__grupo { border: 1px solid var(--borda); border-radius: var(--r-sm); padding: var(--e-2) var(--e-3); }
.meg__para { margin: 0 0 var(--e-1); overflow-wrap: anywhere; }
.meg__texto { margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; font-family: inherit;
              max-height: 24vh; overflow-y: auto; color: var(--texto); }
.meg__fora-titulo { margin: 0 0 var(--e-1); font-weight: var(--peso-forte); }
.meg__lista-simples { margin: 0; padding-left: var(--e-4); }
.meg__avisos { display: flex; flex-direction: column; gap: var(--e-1); margin: var(--e-2) 0; }
</style>
