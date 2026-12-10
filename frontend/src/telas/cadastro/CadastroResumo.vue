<script setup>
/* ============================================================================
   CAD_3.1 — Resumo do Cadastro (migrada do FPSL `cadastros.html`, 09/12/2026).

   🔵 08/12, dele: *"Resumo deve trazer 3 grupos de dados, 1 de cada tela.
   Resumo de quantidade já serve"*. Cada cartão abre a sua tela.
   O número vem pronto do FPSL (`/painel/api/cadastros/resumo`), pela ponte.
   ============================================================================ */
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'

const d = ref(null)
const erro = ref('')

async function carregar() {
  erro.value = ''
  try {
    d.value = await fpsl.get('cadastros/resumo')
  } catch (e) {
    erro.value = 'Não deu para ler o resumo: ' + (e?.message || 'erro')
  }
}

onMounted(carregar)
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <div>
        <h1>Resumo</h1>
        <AjudaDaTela>Quantos cadastros há em cada tela do grupo. O cartão abre a tela.</AjudaDaTela>
      </div>
      <span class="chip chip--codigo chip--acento">CAD_3.1</span>
    </header>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <div v-if="d" class="cadres__cartoes">
      <RouterLink class="cartao cadres__cartao" to="/cadastro/empresas">
        <span class="cadres__rotulo">Empresas e Pessoas</span>
        <span class="cadres__valor">{{ d.empresas.total }}</span>
        <span class="pequeno fraco">{{ d.empresas.ativas }} ativas</span>
      </RouterLink>
      <RouterLink class="cartao cadres__cartao" to="/cadastro/parceiros">
        <span class="cadres__rotulo">Parceiros</span>
        <span class="cadres__valor">{{ d.parceiros.total }}</span>
        <span class="pequeno fraco">{{ d.parceiros.ativos }} ativos</span>
      </RouterLink>
      <RouterLink class="cartao cadres__cartao" to="/cadastro/interno">
        <span class="cadres__rotulo">Interno</span>
        <span class="cadres__valor">{{ d.interno.total }}</span>
        <span class="pequeno fraco">{{ d.interno.ativos }} ativos</span>
      </RouterLink>
    </div>
  </div>
</template>

<style scoped>
.tela__cabecalho { display: flex; align-items: center; justify-content: space-between; gap: var(--e-2); margin-bottom: var(--e-5); }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.cadres__cartoes { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: var(--e-4); }
.cadres__cartao {
  display: flex; flex-direction: column; gap: var(--e-1);
  padding: var(--e-4); color: inherit; text-decoration: none;
}
.cadres__cartao:hover { border-color: var(--acento-borda); }
.cadres__rotulo { font-size: var(--txt-xs); font-weight: var(--peso-forte); color: var(--texto-fraco); text-transform: uppercase; letter-spacing: .04em; }
.cadres__valor { font-size: var(--txt-xl); font-weight: var(--peso-forte); font-variant-numeric: tabular-nums; }
</style>
