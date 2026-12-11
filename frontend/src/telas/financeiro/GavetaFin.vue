<script setup>
/* ============================================================================
   A gaveta da ficha das telas do Financeiro (09/12/2026) -- o `criarGaveta` do
   `grade.js` do FPSL em Vue: abre ao lado, fecha no fundo, no × e no Esc.
   Abas opcionais (`abas` + `v-model:aba`), como o `criarAbas` de lá.

   🆕 10/12, dele: *"ao clicar em abrir não dá pra voltar, só se fechar"*. Com
   `voltar` (o rótulo de onde se veio), o topo ganha "Voltar" e a gaveta emite
   `voltar`; quem sabe para onde volta é a tela.
   🚨 10/12: a aba ativa usava `--acento-texto`, que é BRANCO (texto POR CIMA do
   acento) -- sobre o fundo claro, o nome da aba de entrada sumia.
   ============================================================================ */
import { onMounted, onUnmounted } from 'vue'

const props = defineProps({
  aberta: { type: Boolean, default: false },
  titulo: { type: String, default: '' },
  sub: { type: String, default: '' },
  /* [{ id, rotulo }] */
  abas: { type: Array, default: () => [] },
  aba: { type: String, default: '' },
  /* rótulo de onde se veio; vazio = sem "Voltar" */
  voltar: { type: String, default: '' },
})
const emit = defineEmits(['fechar', 'update:aba', 'voltar'])

function tecla(e) { if (e.key === 'Escape' && props.aberta) emit('fechar') }
onMounted(() => document.addEventListener('keydown', tecla))
onUnmounted(() => document.removeEventListener('keydown', tecla))
</script>

<template>
  <div v-if="aberta" class="gaveta-fin__fundo" @click="emit('fechar')"></div>
  <aside v-if="aberta" class="gaveta-fin" aria-label="Ficha">
    <header class="gaveta-fin__topo">
      <button v-if="voltar" type="button" class="botao botao--contorno botao--pequeno gaveta-fin__voltar"
              :aria-label="'Voltar para ' + voltar" @click="emit('voltar')">
        <i class="bi bi-arrow-left" aria-hidden="true"></i> Voltar
      </button>
      <div class="gaveta-fin__nome">
        <h2 class="gaveta-fin__titulo">{{ titulo }}</h2>
        <div v-if="sub" class="gaveta-fin__sub">{{ sub }}</div>
      </div>
      <button type="button" class="botao botao--icone botao--pequeno" aria-label="Fechar" @click="emit('fechar')">×</button>
    </header>
    <nav v-if="abas.length" class="gaveta-fin__abas" role="tablist">
      <button
        v-for="a in abas"
        :key="a.id"
        type="button"
        role="tab"
        class="gaveta-fin__aba"
        :class="{ 'gaveta-fin__aba--ativa': a.id === aba }"
        :aria-selected="a.id === aba"
        @click="emit('update:aba', a.id)"
      >{{ a.rotulo }}</button>
    </nav>
    <div class="gaveta-fin__corpo"><slot /></div>
  </aside>
</template>

<style scoped>
.gaveta-fin__fundo {
  position: fixed;
  inset: 0;
  z-index: var(--z-modal);
  background: rgba(15, 23, 42, .45);
}
.gaveta-fin {
  position: fixed;
  top: 0;
  right: 0;
  z-index: var(--z-modal);
  display: flex;
  flex-direction: column;
  width: min(880px, 96vw);
  height: 100vh;
  background: var(--fundo);
  border-left: var(--borda-fina) solid var(--borda);
  box-shadow: var(--sombra-2);
}
.gaveta-fin__topo {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--e-3);
  padding: var(--e-4) var(--e-5);
  background: var(--superficie);
  border-bottom: var(--borda-fina) solid var(--borda);
}
.gaveta-fin__nome { flex: 1; min-width: 0; }
.gaveta-fin__voltar { flex: none; }
.gaveta-fin__titulo { margin: 0; font-size: var(--txt-lg); }
.gaveta-fin__sub { color: var(--texto-fraco); font-size: var(--txt-sm); }
.gaveta-fin__abas {
  display: flex;
  gap: var(--e-1);
  padding: 0 var(--e-5);
  background: var(--superficie);
  border-bottom: var(--borda-fina) solid var(--borda);
}
.gaveta-fin__aba {
  padding: var(--e-3) var(--e-4);
  border: 0;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--texto-fraco);
  font-size: var(--txt-sm);
  font-weight: var(--peso-medio);
  cursor: pointer;
}
.gaveta-fin__aba--ativa { border-bottom-color: var(--acento); color: var(--acento); }
.gaveta-fin__corpo {
  flex: 1;
  overflow-y: auto;
  padding: var(--e-5);
  display: flex;
  flex-direction: column;
  gap: var(--e-4);
}
</style>
