<script setup>
/* A gaveta da ficha das telas do CADASTRO migradas (09/12/2026): o mesmo
   gesto da `criarGaveta` do FPSL -- abre pela direita, fecha no fundo, no ×
   e no Esc. Roupa do MoviZap. */
import { onMounted, onUnmounted } from 'vue'

const props = defineProps({
  aberta: { type: Boolean, default: false },
  titulo: { type: String, default: '' },
  sub: { type: String, default: '' },
})
const emit = defineEmits(['fechar'])

function tecla(e) { if (e.key === 'Escape' && props.aberta) emit('fechar') }
onMounted(() => document.addEventListener('keydown', tecla))
onUnmounted(() => document.removeEventListener('keydown', tecla))
</script>

<template>
  <div v-if="aberta" class="gav__fundo" @click="emit('fechar')"></div>
  <aside v-if="aberta" class="gav" aria-label="Ficha">
    <header class="gav__topo">
      <div>
        <div class="gav__titulo">{{ titulo }}</div>
        <div v-if="sub" class="pequeno fraco mono">{{ sub }}</div>
      </div>
      <button type="button" class="botao botao--fantasma botao--pequeno" aria-label="Fechar" @click="emit('fechar')">×</button>
    </header>
    <div class="gav__corpo"><slot /></div>
  </aside>
</template>

<style scoped>
.gav__fundo { position: fixed; inset: 0; z-index: var(--z-modal); background: rgba(0, 0, 0, .45); }
.gav {
  position: fixed; top: 0; right: 0; z-index: calc(var(--z-modal) + 1);
  height: 100vh; width: min(820px, 96vw);
  display: flex; flex-direction: column;
  background: var(--fundo);
  border-left: var(--borda-fina) solid var(--borda);
  box-shadow: var(--sombra-2);
}
.gav__topo {
  display: flex; justify-content: space-between; align-items: center; gap: var(--e-3);
  padding: var(--e-4) var(--e-5);
  background: var(--superficie);
  border-bottom: var(--borda-fina) solid var(--borda);
}
.gav__titulo { font-weight: var(--peso-forte); font-size: var(--txt-lg); }
.gav__corpo { padding: var(--e-5); overflow-y: auto; flex: 1; display: flex; flex-direction: column; gap: var(--e-4); }
</style>
