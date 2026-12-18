<script setup>
/* ============================================================================
   O DESENHO DE UM TEMA (17/12/2026): o ícone pequeno, o enfeite em volta da
   foto ou o fio de luzes do menu.

   🚨 `v-html` AQUI É SEGURO PORQUE O TEXTO É FIXO: vem de `util/tema.js`, pelo
   id do tema, e um id que não existe devolve vazio. Nada de usuário entra.
   ============================================================================ */
import { computed } from 'vue'

import { svgEnfeite, svgFio, svgIcone, svgProprio, svgWink } from '../util/tema.js'

const props = defineProps({
  tema: { type: String, default: null },
  tipo: { type: String, default: 'icone' },   // icone | enfeite | fio | wink | pe | canto | cantoBaixo | botao
  wink: { type: Number, default: 0 },         // qual dos 4 winks, quando `tipo` é wink
  tam: { type: Number, default: 24 },
})
const html = computed(() => {
  if (props.tipo === 'enfeite') return svgEnfeite(props.tema)
  if (props.tipo === 'fio') return svgFio(props.tema)
  if (props.tipo === 'wink') return svgWink(props.tema, props.wink, props.tam)
  if (['pe', 'canto', 'cantoBaixo', 'botao'].includes(props.tipo)) return svgProprio(props.tema, props.tipo)
  return svgIcone(props.tema, props.tam)
})
</script>

<template>
  <span v-if="html" class="tema-desenho" :class="`tema-desenho--${tipo}`" aria-hidden="true" v-html="html"></span>
</template>

<style scoped>
.tema-desenho { display: inline-flex; line-height: 0; pointer-events: none; }
.tema-desenho--enfeite { position: absolute; inset: -5px; }
.tema-desenho--enfeite :deep(svg) { width: 100%; height: 100%; overflow: visible; }
.tema-desenho--fio { display: block; width: 100%; height: 18px; }
.tema-desenho--fio :deep(svg) { width: 100%; height: 100%; }
</style>
