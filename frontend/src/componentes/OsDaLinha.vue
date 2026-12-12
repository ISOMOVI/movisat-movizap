<!-- ===========================================================================
  De qual OS é a linha do orçamento — 🆕 11/12 (migração 149).
  🔵 Dele: *"no ato de salvá-lo já dispara alteração do valor para a OS"*. O
  orçamento guardava um total para várias OS; para gravar o valor em cada uma, a
  linha diz a OS dela. Aparece só quando o orçamento tem mais de uma OS.
  Sem nada marcado, vale a regra do servidor (`orcamento.valores_por_os`).
=========================================================================== -->
<script setup>
const props = defineProps({
  ordens: { type: Array, required: true },
  modelValue: { type: Array, default: () => [] },
  rotulo: { type: String, default: 'OS da linha' },
})
const emit = defineEmits(['update:modelValue'])

function marcada(n) { return (props.modelValue || []).includes(n) }
function alternar(n) {
  const atual = (props.modelValue || []).filter((o) => props.ordens.includes(o))
  emit('update:modelValue', marcada(n) ? atual.filter((o) => o !== n) : [...atual, n].sort((a, b) => a - b))
}
</script>

<template>
  <span class="osl" role="group" :aria-label="rotulo">
    <label v-for="n in ordens" :key="n" class="osl__os" :class="{ 'osl__os--marcada': marcada(n) }">
      <input type="checkbox" :checked="marcada(n)" @change="alternar(n)">
      <span class="mono">{{ n }}</span>
    </label>
  </span>
</template>

<style scoped>
.osl { display: inline-flex; flex-wrap: wrap; gap: var(--e-1); }
.osl__os {
  display: inline-flex; align-items: center; gap: var(--e-1);
  border: 1px solid var(--borda); border-radius: var(--r-full);
  padding: 1px var(--e-2); font-size: var(--txt-sm); cursor: pointer;
  background: var(--superficie);
}
.osl__os--marcada { border-color: var(--acento); background: var(--acento-suave); }
.osl__os input { margin: 0; }
</style>
