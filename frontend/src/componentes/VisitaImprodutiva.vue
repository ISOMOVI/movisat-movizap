<!-- =============================================================================
  VISITA IMPRODUTIVA (18/12) — o Painel operacional abre um card no Financeiro.
  🔵 Dele (lista de 17/12): *botão "Visita improdutiva" ao lado de "Mover em
  grupo", que pede uma ou mais OS e abre card "Visita Improdutiva" na "Nova
  solicitação" do Financeiro*.
  🚨 UM card por envio, com todas as OS dentro. Não mexe na OS nem no Harmonit:
  a regra mora no servidor (`movizap/visita_improdutiva.py`).
  ⚠️ A tela mostra o que o QUADRO sabe de cada OS digitada (cliente e placas).
  OS que não está no quadro entra do mesmo jeito, e a tela diz que não achou.
============================================================================= -->
<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { api, ErroDeApi } from '../api/cliente.js'

const props = defineProps({
  cards: { type: Array, default: () => [] },
})
const emit = defineEmits(['fechar'])

const TETO = 30
const texto = ref('')
const observacao = ref('')
const erro = ref('')
const ocupado = ref(false)
const resultado = ref(null)

function aoTeclar(e) {
  if (e.key !== 'Escape' || ocupado.value) return
  e.preventDefault()
  emit('fechar')
}
onMounted(() => document.addEventListener('keydown', aoTeclar))
onBeforeUnmount(() => document.removeEventListener('keydown', aoTeclar))

/* O que foi digitado, pedaço a pedaço: vírgula, ponto e vírgula, espaço ou linha. */
const pedacos = computed(() => texto.value.split(/[\s,;]+/).map((p) => p.trim()).filter(Boolean))
const invalidos = computed(() => pedacos.value.filter((p) => !/^\d{1,9}$/.test(p) || Number(p) <= 0))
const numeros = computed(() => {
  const vistos = []
  for (const p of pedacos.value) {
    if (!/^\d{1,9}$/.test(p)) continue
    const n = Number(p)
    if (n > 0 && !vistos.includes(n)) vistos.push(n)
  }
  return vistos
})

const porNumero = computed(() => {
  const mapa = new Map()
  for (const c of props.cards) if (c.numero_ordem) mapa.set(Number(c.numero_ordem), c)
  return mapa
})
function placasDe(c) {
  return (c.placas || []).map((p) => p.placa || p).filter(Boolean).join(', ')
}
const linhas = computed(() => numeros.value.map((n) => {
  const c = porNumero.value.get(n)
  return { numero: n, noQuadro: !!c, cliente: c?.cliente || '', placas: c ? placasDe(c) : '' }
}))
const clientes = computed(() => [...new Set(linhas.value.map((l) => l.cliente).filter(Boolean))])
const passouDoTeto = computed(() => numeros.value.length > TETO)
const podeAbrir = computed(() => numeros.value.length > 0 && !invalidos.value.length
  && !passouDoTeto.value && !ocupado.value)

async function abrir() {
  if (!podeAbrir.value) return
  erro.value = ''
  ocupado.value = true
  try {
    resultado.value = await api.post('/api/paineis/operacao/visita-improdutiva', {
      numeros: numeros.value,
      observacao: observacao.value.trim(),
      cliente: clientes.value.join(' / '),
    })
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui abrir o card.'
  } finally {
    ocupado.value = false
  }
}
</script>

<template>
  <div class="modal" role="dialog" aria-modal="true" aria-labelledby="vim-titulo"
       @click.self="ocupado || emit('fechar')">
    <div class="modal__caixa vim__caixa">
      <h2 id="vim-titulo" class="modal__titulo">Visita improdutiva</h2>

      <template v-if="!resultado">
        <label class="campo">
          <span class="campo__rotulo">OS</span>
          <input v-model="texto" class="campo__entrada" name="vim-os" autocomplete="off"
                 inputmode="numeric" placeholder="ex.: 17120, 17133">
          <span class="campo__ajuda">Uma ou mais, separadas por vírgula ou espaço.</span>
        </label>

        <p v-if="invalidos.length" class="aviso aviso--erro" role="alert">
          Não é número de OS: {{ invalidos.join(', ') }}
        </p>
        <p v-if="passouDoTeto" class="aviso aviso--erro" role="alert">
          São {{ numeros.length }} OS; um card leva até {{ TETO }}.
        </p>

        <ul v-if="linhas.length" class="vim__lista">
          <li v-for="l in linhas" :key="l.numero" class="vim__item">
            <span class="vim__os">OS {{ l.numero }}</span>
            <span v-if="l.noQuadro" class="vim__info">
              {{ l.cliente || 'cliente não informado' }}<template v-if="l.placas"> · {{ l.placas }}</template>
            </span>
            <span v-else class="vim__info vim__info--fora">não está no quadro</span>
          </li>
        </ul>

        <label class="campo">
          <span class="campo__rotulo">Observação</span>
          <textarea v-model="observacao" class="campo__entrada" name="vim-observacao" rows="3"
                    maxlength="2000"></textarea>
        </label>

        <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

        <div class="modal__acoes">
          <button class="botao botao--contorno" type="button" :disabled="ocupado"
                  @click="emit('fechar')">Cancelar</button>
          <button class="botao botao--primario" type="button" data-e="vim-abrir"
                  :disabled="!podeAbrir" @click="abrir">
            {{ ocupado ? 'Abrindo…' : 'Abrir card no Financeiro' }}
          </button>
        </div>
      </template>

      <template v-else>
        <p class="vim__feito" role="status">
          Card <strong>Visita Improdutiva</strong> aberto em
          <strong>{{ resultado.etapa }}</strong>, no Financeiro, com
          {{ resultado.numeros.length === 1 ? 'a OS' : 'as OS' }}
          {{ resultado.numeros.join(', ') }}.
        </p>
        <div class="modal__acoes">
          <button class="botao botao--primario" type="button" @click="emit('fechar')">Fechar</button>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.vim__caixa { max-width: 560px; }
.vim__lista { list-style: none; margin: 0 0 var(--e-3); padding: 0; display: flex;
              flex-direction: column; gap: var(--e-1); max-height: 30vh; overflow-y: auto; }
.vim__item { display: flex; gap: var(--e-2); align-items: baseline;
             padding: var(--e-1) var(--e-2); border: var(--borda-fina) solid var(--borda);
             border-radius: var(--r-sm); }
.vim__os { font-weight: var(--peso-forte); white-space: nowrap; }
.vim__info { color: var(--texto-fraco); min-width: 0; overflow-wrap: anywhere; }
.vim__info--fora { color: var(--aviso-texto); }
.vim__feito { margin: 0 0 var(--e-3); }
</style>
