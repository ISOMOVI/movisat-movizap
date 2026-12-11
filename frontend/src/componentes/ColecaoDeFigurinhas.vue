<script setup>
/* ============================================================================
   COLEÇÃO DE FIGURINHAS (09/12/2026), no campo de resposta do WhatsApp.

   🔵 Dele: "salvar figurinha recebida na minha coleção" + reenviar. A coleção
   é da PESSOA (o que ela salvou) mais um pacote "da casa" quando houver arte.
   O clique só ESCOLHE: quem envia é a Caixa, pela rota que passa na trava de
   ritmo como qualquer envio.
   ============================================================================ */
import { computed, onUnmounted, reactive, ref } from 'vue'

import { api, pedirBlob, ErroDeApi } from '../api/cliente.js'
import { posicaoFlutuante } from '../util/flutuante.js'

const props = defineProps({ desabilitado: { type: Boolean, default: false } })
const emit = defineEmits(['escolher'])

const aberta = ref(false)
const lista = ref([])
const erro = ref('')
const urls = reactive({})

const minhas = computed(() => lista.value.filter((f) => !f.da_casa))
const daCasa = computed(() => lista.value.filter((f) => f.da_casa))

/* 🆕 10/12, dele: *"texto do botão da figurinha está cortado"* e *"atenção as
   caixas aparecendo atrás de abas ou páginas"*. Medido: o painel abria preso à
   DIREITA do botão e crescia para a esquerda -- no computador ficava por baixo
   da coluna da lista (e o cartão da conversa o cortava), no celular saía pela
   esquerda. Agora ele sai do contêiner (Teleport) e é posto pela TELA. */
const botao = ref(null)
const painel = ref(null)
const estilo = ref({})

function fecharSeFora(evento) {
  const alvo = evento.target
  if (painel.value?.contains(alvo) || botao.value?.contains(alvo)) return
  fechar()
}
function fechar() {
  aberta.value = false
  document.removeEventListener('pointerdown', fecharSeFora)
  window.removeEventListener('resize', fechar)
}

async function abrir() {
  if (props.desabilitado) return
  if (aberta.value) { fechar(); return }
  estilo.value = botao.value
    ? posicaoFlutuante(botao.value.getBoundingClientRect(), { largura: 300, alturaMax: 320 })
    : {}
  aberta.value = true
  document.addEventListener('pointerdown', fecharSeFora)
  window.addEventListener('resize', fechar)
  erro.value = ''
  try {
    lista.value = (await api.get('/api/figurinhas')).figurinhas || []
    for (const f of lista.value) carregar(f)
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui ler as figurinhas.'
  }
}
async function carregar(f) {
  if (urls[f.midia_id] !== undefined) return
  urls[f.midia_id] = ''
  try { urls[f.midia_id] = URL.createObjectURL(await pedirBlob(`/api/midia/${f.midia_id}/ver`)) }
  catch { urls[f.midia_id] = null }
}
function escolher(f) {
  fechar()
  emit('escolher', f)
}
async function remover(f) {
  try {
    await api.del(`/api/figurinhas/${f.id}`)
    lista.value = lista.value.filter((x) => x.id !== f.id)
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui remover.'
  }
}
onUnmounted(() => {
  fechar()
  for (const u of Object.values(urls)) if (u) URL.revokeObjectURL(u)
})
</script>

<template>
  <span class="fig">
    <button ref="botao" type="button" class="botao botao--contorno botao--icone fig__botao"
            title="Figurinhas" aria-label="Figurinhas" :aria-expanded="aberta"
            :disabled="desabilitado" @click="abrir">
      <i class="bi bi-sticky" aria-hidden="true"></i>
    </button>
    <Teleport to="body">
    <div v-if="aberta" ref="painel" class="fig__painel" :style="estilo"
         role="dialog" aria-label="Figurinhas">
      <p v-if="erro" class="fig__nada">{{ erro }}</p>
      <p v-else-if="!lista.length" class="fig__nada">
        Nenhuma figurinha ainda. Salve uma recebida pelo balão dela.
      </p>
      <template v-for="grupo in [{ t: 'Minhas', itens: minhas }, { t: 'Da casa', itens: daCasa }]" :key="grupo.t">
        <p v-if="grupo.itens.length" class="fig__titulo">{{ grupo.t }}</p>
        <div v-if="grupo.itens.length" class="fig__grade">
          <span v-for="f in grupo.itens" :key="f.id" class="fig__celula">
            <button type="button" class="fig__item" :aria-label="`Enviar figurinha ${f.id}`"
                    @click="escolher(f)">
              <img v-if="urls[f.midia_id]" :src="urls[f.midia_id]" alt="" />
            </button>
            <button v-if="!f.da_casa" type="button" class="fig__tirar" aria-label="Tirar da coleção"
                    @click.stop="remover(f)">×</button>
          </span>
        </div>
      </template>
    </div>
    </Teleport>
  </span>
</template>

<style scoped>
.fig { position: relative; display: inline-flex; }
/* O botão da coleção no campo de resposta: mesmo tamanho dos vizinhos. */
.fig__botao { flex-shrink: 0; }
/* 🆕 10/12: posição, largura e altura vêm do `posicaoFlutuante` (inline,
   `position: fixed`, pela tela). Aqui só o que não depende de onde está. */
.fig__painel {
  position: fixed; z-index: var(--z-flutuante); box-sizing: border-box;
  overflow-y: auto;
  background: var(--superficie); border: 1px solid var(--borda); border-radius: var(--r-md);
  box-shadow: var(--sombra-2); padding: var(--e-3); display: flex; flex-direction: column; gap: var(--e-2);
}
.fig__titulo { margin: 0; font-size: var(--txt-xs); color: var(--texto-fraco); font-weight: var(--peso-forte); }
.fig__nada { margin: 0; font-size: var(--txt-sm); color: var(--texto-fraco); }
.fig__grade { display: grid; grid-template-columns: repeat(4, 1fr); gap: var(--e-2); }
.fig__celula { position: relative; }
.fig__item {
  width: 100%; aspect-ratio: 1; border: 1px solid transparent; border-radius: var(--r-sm);
  background: var(--fundo); padding: var(--e-1); cursor: pointer;
}
.fig__item:hover { border-color: var(--acento-borda); }
.fig__item img { width: 100%; height: 100%; object-fit: contain; }
.fig__tirar {
  position: absolute; top: -6px; right: -6px; width: 20px; height: 20px; border-radius: var(--r-full);
  border: 1px solid var(--borda); background: var(--superficie); color: var(--texto-fraco);
  font-size: var(--txt-xs); line-height: 1; cursor: pointer; padding: 0;
}
</style>
