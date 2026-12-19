<!-- =============================================================================
  CHECKLIST DO CARD DO FINANCEIRO (18/12) — por TIPO de card.
  🔵 Dele (lista de 17/12): *checklist por TIPO de card do Financeiro
  (Checklist de processos.docx, 4 tipos), editável nas Configurações*.
  O tipo vem deduzido do título/tipo da OS (ou das OS do mesmo termo); quem
  opera pode escolher à mão, e a escolha vale sobre a dedução.
  ⚠️ Cada mudança grava na hora (marca por card, no nosso banco). Nada vai ao
  Harmonit.
============================================================================= -->
<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { api, ErroDeApi } from '../api/cliente.js'

const props = defineProps({
  cardId: { type: Number, required: true },
})
const emit = defineEmits(['mudou'])

const dados = ref(null)
const erro = ref('')
const gravando = ref(null)
const rascunho = ref({})
const BASE = computed(() => `/api/paineis/financeiro/card/${props.cardId}/checklist`)

async function carregar() {
  erro.value = ''
  try {
    const r = await api.get(BASE.value)
    /* ⚠️ Resposta fora do formato (rota ausente, corpo vazio) não pode derrubar o card aberto. */
    dados.value = r && typeof r === 'object'
      ? { ...r, itens: Array.isArray(r.itens) ? r.itens : [], tipos: Array.isArray(r.tipos) ? r.tipos : [] }
      : null
    rascunho.value = Object.fromEntries(
      (dados.value?.itens || []).filter((i) => i.forma === 'texto').map((i) => [i.id, i.valor || '']))
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui ler o checklist deste card.'
  }
}
onMounted(carregar)
watch(() => props.cardId, carregar)

const travado = computed(() => !!dados.value?.finalizado)

async function gravar(item, corpo) {
  if (travado.value || gravando.value) return
  gravando.value = item.id
  erro.value = ''
  try {
    await api.post(`${BASE.value}/item/${item.id}`, corpo)
    await carregar()
    emit('mudou')
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui gravar este item.'
  } finally {
    gravando.value = null
  }
}

async function trocarTipo(chave) {
  if (travado.value) return
  erro.value = ''
  try {
    await api.post(`${BASE.value}/tipo`, { tipo_chave: chave || null })
    await carregar()
    emit('mudou')
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui trocar o tipo.'
  }
}

function quando(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? '' : d.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
}
</script>

<template>
  <section class="ckf" aria-label="Checklist do Financeiro">
    <div class="ckf__topo">
      <h3 class="ckf__titulo">Checklist</h3>
      <span v-if="dados && dados.total" class="ckf__conta" data-e="ckf-conta">
        {{ dados.feitos }} de {{ dados.total }}
      </span>
    </div>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <template v-if="dados">
      <label class="ckf__tipo">
        <span class="ckf__rotulo">Tipo do card</span>
        <select class="campo__entrada" name="ckf-tipo" :disabled="travado"
                :value="dados.tipo ? dados.tipo.chave : ''"
                @change="trocarTipo($event.target.value)">
          <option value="">Sem tipo</option>
          <option v-for="t in dados.tipos" :key="t.chave" :value="t.chave">{{ t.titulo }}</option>
        </select>
        <span class="ckf__origem">{{ dados.a_mao ? 'escolhido à mão' : (dados.tipo ? 'pelo título da OS' : '') }}</span>
      </label>

      <p v-if="dados.tipo && dados.tipo.nota" class="ckf__nota">{{ dados.tipo.nota }}</p>

      <ul v-if="dados.itens.length" class="ckf__itens">
        <li v-for="i in dados.itens" :key="i.id" class="ckf__item" :data-item="i.id">
          <label v-if="i.forma === 'marcar'" class="ckf__marcar">
            <input type="checkbox" :checked="i.feito" :disabled="travado || gravando === i.id"
                   @change="gravar(i, { feito: $event.target.checked })">
            <span>{{ i.texto }}</span>
          </label>
          <label v-else-if="i.forma === 'escolha'" class="ckf__campo">
            <span>{{ i.texto }}</span>
            <select class="campo__entrada" :value="i.valor || ''" :disabled="travado || gravando === i.id"
                    @change="gravar(i, { valor: $event.target.value })">
              <option value="">—</option>
              <option v-for="o in (i.opcoes || [])" :key="o" :value="o">{{ o }}</option>
            </select>
          </label>
          <label v-else class="ckf__campo">
            <span>{{ i.texto }}</span>
            <textarea v-model="rascunho[i.id]" class="campo__entrada" rows="2" maxlength="2000"
                      :disabled="travado || gravando === i.id"
                      @change="gravar(i, { valor: rascunho[i.id] })"></textarea>
          </label>
          <span v-if="i.feito && i.por_nome" class="ckf__quem">{{ i.por_nome }} · {{ quando(i.em) }}</span>
        </li>
      </ul>
      <p v-else-if="!dados.tipo" class="ckf__nota">Sem tipo, sem checklist.</p>
    </template>
  </section>
</template>

<style scoped>
.ckf { display: flex; flex-direction: column; gap: var(--e-2); }
.ckf__topo { display: flex; align-items: center; gap: var(--e-2); }
.ckf__titulo { margin: 0; font-size: var(--txt-md); font-weight: var(--peso-forte); }
.ckf__conta { font-size: var(--txt-xs); font-weight: var(--peso-forte); color: var(--texto-fraco); }
.ckf__tipo { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); }
.ckf__tipo .campo__entrada { flex: 1 1 14rem; min-width: 0; }
.ckf__rotulo, .ckf__origem, .ckf__quem { font-size: var(--txt-xs); color: var(--texto-fraco); }
.ckf__nota { margin: 0; font-size: var(--txt-sm); color: var(--texto-fraco); }
.ckf__itens { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--e-2); }
.ckf__item { display: flex; flex-direction: column; gap: var(--e-1); }
.ckf__marcar { display: flex; align-items: flex-start; gap: var(--e-2); min-height: var(--altura-toque); cursor: pointer; }
.ckf__marcar input { margin-top: 3px; }
.ckf__campo { display: flex; flex-direction: column; gap: var(--e-1); font-size: var(--txt-sm); }
</style>
