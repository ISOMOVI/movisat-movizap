<script setup>
/* ============================================================================
   As abas do Hub Técnicos (OPE_2.1), num componente só. 28/12/2026.

   🔵 Dele, 28/12: *"a aba 'Técnicos' já pode vir para dentro da aba dele em
   'Hub técnicos'; bem como agendas e orçamentos; 'Serviços e pagamentos' ainda
   não, pois é financeiro"*.

   Técnicos, Agenda e Orçamentos continuam sendo as MESMAS telas, com a mesma
   rota e a mesma permissão; para quem alcança o Hub elas passam a mostrar esta
   faixa no alto, e o Hub leva a elas como abas. Quem não alcança o Hub não vê
   a faixa.

   ⚠️ OS TRÊS ITENS CONTINUAM NO MENU. Tirá-los pede `aba_de: OPE_2.1` no
   registro, e a trava da porta trancada (`teste_telas.py`,
   `test_nenhuma_aba_visivel_tem_a_mae_invisivel`) recusa: as três são
   `atendimento` e o Hub é só owner -- o perfil admin ficaria com a aba e sem a
   mãe. Abrir o Hub a mais perfis é decisão dele.
   ============================================================================ */
import { computed } from 'vue'

import { sessao } from '../../estado/sessao.js'

defineProps({ atual: { type: String, required: true } })

const ABAS = [['os', 'OS do técnico', '/operacional/tecnicos'], ['tecnicos', 'Técnicos', '/tecnicos'],
  ['agenda', 'Agenda', '/agendamentos'], ['orcamentos', 'Orçamentos', '/orcamentos']]
const noHub = computed(() => (sessao.telas || []).some((t) => t.codigo === 'OPE_2.1'))
</script>

<template>
  <nav v-if="noHub" class="ope__abas" aria-label="Abas do Hub Técnicos">
    <template v-for="a in ABAS" :key="a[0]">
      <span v-if="a[0] === atual" class="ope__aba ope__aba--ativa" aria-current="page">{{ a[1] }}</span>
      <RouterLink v-else class="ope__aba" :to="a[2]">{{ a[1] }}</RouterLink>
    </template>
    <RouterLink class="ope__aba" to="/paineis/financeiro">Serviços e pagamento</RouterLink>
  </nav>
</template>

<style scoped src="./operacional.css"></style>
