<!-- ===========================================================================
  O que aconteceu com a OS quando o orçamento foi salvo — 🆕 11/12.
  🔵 Dele: *"no ato de salvá-lo já dispara alteração do valor para a OS"*.
  Recebe o que o servidor guardou (`orcamento.os_gravacao`): por OS, gravou, já
  estava igual, ou NÃO atualizou e por quê. "Gravar de novo" repete a gravação
  (mesma regra do salvar). Com o interruptor desligado, não desenha nada.
=========================================================================== -->
<script setup>
import { computed, ref } from 'vue'
import { api, ErroDeApi } from '../api/cliente.js'

const props = defineProps({
  resultado: { type: Object, default: null },
  orcamentoId: { type: Number, default: null },
})
const emit = defineEmits(['gravado'])

const ocupado = ref(false)
const erro = ref('')

const linhas = computed(() => (props.resultado && props.resultado.os) || [])
const faltou = computed(() => Boolean(props.resultado && props.resultado.ligado
  && (props.resultado.motivo || linhas.value.some((l) => !l.ok))))

function reais(c) { return (Number(c || 0) / 100).toLocaleString('pt-BR', { minimumFractionDigits: 2 }) }
function valores(l) {
  const partes = [`R$ ${reais(l.pagamento_centavos)}`]
  if (Number(l.km_centavos)) partes.push(`km R$ ${reais(l.km_centavos)}`)
  return partes.join(' + ')
}

async function gravarDeNovo() {
  if (!props.orcamentoId || ocupado.value) return
  ocupado.value = true
  erro.value = ''
  try {
    emit('gravado', await api.post(`/api/orcamentos/${props.orcamentoId}/gravar-na-os`, {}))
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui gravar na OS agora.'
  } finally {
    ocupado.value = false
  }
}
</script>

<template>
  <div v-if="resultado && resultado.ligado" class="rno" :class="{ 'rno--faltou': faltou }">
    <p v-if="resultado.motivo" class="rno__linha rno__linha--nao">
      <i class="bi bi-exclamation-triangle" aria-hidden="true"></i>
      OS não atualizada: {{ resultado.motivo }}.
    </p>
    <p v-for="l in linhas" :key="l.numero_os" class="rno__linha" :class="{ 'rno__linha--nao': !l.ok }">
      <template v-if="l.ok">
        <i class="bi bi-check2-circle" aria-hidden="true"></i>
        OS <span class="mono">{{ l.numero_os }}</span>:
        {{ l.mudou ? 'valor gravado' : 'já estava com o valor' }} ({{ valores(l) }}).
      </template>
      <template v-else>
        <i class="bi bi-exclamation-triangle" aria-hidden="true"></i>
        OS <span class="mono">{{ l.numero_os }}</span> não atualizada ({{ valores(l) }}): {{ l.motivo }}.
      </template>
    </p>
    <div v-if="faltou && orcamentoId" class="rno__acoes">
      <button class="botao botao--pequeno botao--contorno" type="button" :disabled="ocupado"
              @click="gravarDeNovo">
        {{ ocupado ? 'Gravando…' : 'Gravar de novo na OS' }}
      </button>
    </div>
    <p v-if="erro" class="rno__linha rno__linha--nao">{{ erro }}</p>
  </div>
</template>

<style scoped>
.rno {
  display: flex; flex-direction: column; gap: var(--e-1);
  border: 1px solid var(--borda); border-radius: var(--r-md);
  padding: var(--e-2) var(--e-3); font-size: var(--txt-sm);
}
.rno--faltou { border-color: var(--aviso-borda); background: var(--aviso-suave); }
.rno__linha { margin: 0; display: flex; align-items: baseline; gap: var(--e-1); flex-wrap: wrap; }
.rno__linha--nao { color: var(--aviso-texto); }
.rno__acoes { display: flex; justify-content: flex-start; margin-top: var(--e-1); }
</style>
