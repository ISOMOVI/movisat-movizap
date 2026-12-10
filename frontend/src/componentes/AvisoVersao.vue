<script setup>
/* ============================================================================
   O AVISO DE VERSÃO NOVA (09/12/2026, Fase 0 do menu).

   📏 O PORQUÊ, medido: o FastAPI serve o `dist` do disco, então um build vale
   para quem ABRE o painel depois -- a aba aberta desde cedo segue com o código
   velho até alguém recarregar. Em 09/12 a mudança da "aba oculta" (10:37) não
   derrubou as requisições (9.065/h às 9h, ~10.000/h às 11h) por isso.

   O que faz: a cada 5 min (e ao voltar para a aba) lê o `index.html` do
   servidor sem cache e compara o pacote dele com o que ESTA aba carregou. Se
   mudou, mostra uma faixa com "Recarregar".

   🚨 NÃO RECARREGA SOZINHO: a pessoa pode estar no meio de uma mensagem. A
   Caixa já guarda o rascunho no `beforeunload`, mas a decisão é de quem digita.
   ============================================================================ */
import { onMounted, onUnmounted, ref } from 'vue'
import { repetirVisivel } from '../util/visivel.js'

const PADRAO = /\/assets\/index-[^"'\s]+\.js/
const nova = ref(false)
let parar = null

function pacoteDestaAba() {
  for (const s of document.querySelectorAll('script[src]')) {
    const src = s.getAttribute('src') || ''
    const m = src.match(PADRAO)
    if (m) return m[0]
  }
  return null
}
const meu = pacoteDestaAba()

async function conferir() {
  if (!meu || nova.value) return
  try {
    const r = await fetch('/', { cache: 'no-store' })
    const m = (await r.text()).match(PADRAO)
    if (m && m[0] !== meu) nova.value = true
  } catch {
    // sem rede agora: tenta na próxima volta, sem barulho
  }
}

function recarregar() { window.location.reload() }

onMounted(() => { conferir(); parar = repetirVisivel(conferir, 300000) })
onUnmounted(() => { if (parar) parar() })
</script>

<template>
  <div v-if="nova" class="versao" role="status">
    <span>Há uma versão nova do painel.</span>
    <button type="button" class="versao__botao" @click="recarregar">Recarregar</button>
  </div>
</template>

<style scoped>
.versao {
  position: fixed;
  right: var(--e-5);
  bottom: var(--e-5);
  z-index: var(--z-flutuante);
  display: flex;
  align-items: center;
  gap: var(--e-3);
  padding: var(--e-3) var(--e-4);
  background: var(--aviso-suave);
  border: var(--borda-fina) solid var(--aviso-borda);
  border-radius: var(--r-md);
  color: var(--aviso-texto);
  font-size: var(--txt-sm);
  box-shadow: var(--sombra-2);
}
.versao__botao {
  border: var(--borda-fina) solid var(--aviso-borda);
  background: var(--superficie);
  color: var(--aviso-texto);
  border-radius: var(--r-sm);
  padding: var(--e-1) var(--e-3);
  font-weight: var(--peso-forte);
  cursor: pointer;
}
</style>
