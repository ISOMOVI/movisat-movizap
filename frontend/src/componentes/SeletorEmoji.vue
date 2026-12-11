<script setup>
/* ============================================================================
   O seletor de emoji maior (09/12/2026).

   🔵 Dele: *"verifique de pacotes de emoji maior no chat interno"*. Troca a
   grade própria de 68 emojis pelo `emoji-mart` 5.6.0 (MIT), com busca,
   categorias e o conjunto Google/Noto (folha de imagens Apache 2.0).

   🚨 SERVIDO DA CASA, SEM CDN: a folha `public/emoji/google-32-v15.png` é a do
   `emoji-datasource-google@15.0.1` -- a MESMA versão dos dados
   (`@emoji-mart/data` sets/15); versão diferente desalinha a folha.
   🚨 CARREGADO SÓ QUANDO ABRE (import dinâmico): o componente, o JSON de
   ~480 KB e a folha de 1,4 MB não pesam em quem nunca abre o seletor.
   ⚠️ O emoji-mart é um web component com CSS no próprio shadow DOM: nada dele
   entra no CSS publicado (a conferência do build não o vê nem precisa).
   ============================================================================ */
import { onMounted, ref } from 'vue'

import { posicaoFlutuante } from '../util/flutuante.js'

/* 🆕 10/12: com `ancora` (o botão que abriu), o seletor SAI do contêiner
   (Teleport) e é posto pela tela -- *"atenção as caixas aparecendo atrás de
   abas ou páginas"*. Sem `ancora`, é como sempre foi (o Chat interno, medido
   inteiro: 5 de 5 pontos visíveis). */
const props = defineProps({ ancora: { type: Object, default: null } })
const emit = defineEmits(['escolher'])
const estilo = ref(null)
if (props.ancora && typeof props.ancora.getBoundingClientRect === 'function') {
  estilo.value = posicaoFlutuante(props.ancora.getBoundingClientRect(),
                                  { largura: 352, alturaMax: 440 })
}
const caixa = ref(null)
const erro = ref('')

const FOLHA = '/emoji/google-32-v15.png'

onMounted(async () => {
  try {
    const [{ Picker }, dados, pt] = await Promise.all([
      import('emoji-mart'),
      import('@emoji-mart/data/sets/15/google.json'),
      import('@emoji-mart/data/i18n/pt.json'),
    ])
    const el = new Picker({
      data: dados.default || dados,
      i18n: pt.default || pt,
      locale: 'pt',
      set: 'google',
      getSpritesheetURL: () => FOLHA,
      theme: 'light',
      previewPosition: 'none',
      skinTonePosition: 'search',
      emojiSize: 28,
      emojiButtonSize: 40,
      perLine: 8,
      maxFrequentRows: 2,
      onEmojiSelect: (e) => emit('escolher', e.native),
    })
    if (caixa.value) caixa.value.appendChild(el)
  } catch {
    erro.value = 'Não deu para abrir os emojis.'
  }
})
</script>

<template>
  <Teleport to="body" :disabled="!estilo">
    <div ref="caixa" class="seletor-emoji" :class="{ 'seletor-emoji--solto': estilo }"
         :style="estilo">
      <p v-if="erro" class="seletor-emoji__erro">{{ erro }}</p>
    </div>
  </Teleport>
</template>

<style scoped>
.seletor-emoji {
  position: absolute;
  bottom: calc(100% + var(--e-2));
  left: 0;
  z-index: var(--z-flutuante);
  box-shadow: var(--sombra-2);
  border-radius: var(--r-md);
}
/* 🆕 10/12: solto, a posição vem do `posicaoFlutuante` (inline). O emoji-mart
   tem altura própria; o que sobra da tela rola. */
.seletor-emoji--solto { bottom: auto; overflow: auto; }
.seletor-emoji__erro {
  margin: 0;
  padding: var(--e-3);
  background: var(--superficie);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md);
  color: var(--texto-fraco);
  font-size: var(--txt-sm);
}
</style>
