<script setup>
/* ============================================================================
   CAD_3.1 — Resumo do Cadastro (migrada do FPSL `cadastros.html`, 09/12/2026).

   🔵 08/12, dele: *"Resumo deve trazer 3 grupos de dados, 1 de cada tela.
   Resumo de quantidade já serve"*. Cada cartão abre a sua tela.
   O número vem pronto do FPSL (`/painel/api/cadastros/resumo`), pela ponte.

   🔵 10/12, dele: *"Cadastro deve medir novos cadastros inseridos, número
   movizap vinculados com tipos e que ainda não tem tipo"*. Novos = fichas que
   entraram DEPOIS da carga de 09/12 (`novos` do mesmo resumo do FPSL); os
   números = telefones distintos de contato ativo, por tipo, do MoviZap
   (`/api/resumos/cadastro/numeros`). Sem a medida, "—".
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { api } from '../../api/cliente.js'
import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'

/* Os mesmos nomes da tela de Contatos (`NOME_RELACAO` de `Contatos.vue`). */
const NOME_RELACAO = {
  cliente: 'Cliente', fornecedor: 'Fornecedor', parceiro: 'Parceiro', tecnico: 'Técnico',
  lead: 'Lead', colaborador: 'Colaborador', teste: 'Teste',
}

const d = ref(null)
const numeros = ref(null)
const erro = ref('')

async function carregar() {
  erro.value = ''
  try {
    d.value = await fpsl.get('cadastros/resumo')
  } catch (e) {
    erro.value = 'Não deu para ler o resumo: ' + (e?.message || 'erro')
  }
}

async function carregarNumeros() {
  try {
    numeros.value = await api.get('/api/resumos/cadastro/numeros')
  } catch {
    numeros.value = null   // o cartão mostra "—"
  }
}

const n = (v) => (v == null ? '—' : v)
const medidas = computed(() => {
  const novos = d.value && d.value.novos
  const nu = numeros.value
  return [
    { t: 'Novos cadastros' + (novos && novos.competencia ? ' · ' + novos.competencia : ''),
      v: n(novos && novos.quantos), pe: '' },
    { t: 'Números com tipo', v: n(nu && nu.com_tipo),
      pe: ((nu && nu.por_tipo) || []).map((x) => (NOME_RELACAO[x.tipo] || x.tipo) + ' ' + x.numeros).join(' · ') },
    { t: 'Números sem tipo', v: n(nu && nu.sem_tipo), pe: '' },
  ]
})

onMounted(() => {
  carregar()
  carregarNumeros()
})
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <div>
        <h1>Resumo</h1>
        <AjudaDaTela>Quantos cadastros há em cada tela do grupo (o cartão abre a tela), os cadastros novos do mês e os números do MoviZap com e sem tipo.</AjudaDaTela>
      </div>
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

    <div v-if="d" class="cadres__cartoes cadres__fileira">
      <div v-for="m in medidas" :key="m.t" class="cartao cadres__medida">
        <span class="cadres__rotulo">{{ m.t }}</span>
        <span class="cadres__valor">{{ m.v }}</span>
        <span v-if="m.pe" class="pequeno fraco">{{ m.pe }}</span>
      </div>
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
.cadres__fileira { margin-top: var(--e-4); }
.cadres__medida { display: flex; flex-direction: column; gap: var(--e-1); padding: var(--e-4); }
.cadres__rotulo { font-size: var(--txt-xs); font-weight: var(--peso-forte); color: var(--texto-fraco); text-transform: uppercase; letter-spacing: .04em; }
.cadres__valor { font-size: var(--txt-xl); font-weight: var(--peso-forte); font-variant-numeric: tabular-nums; }
</style>
