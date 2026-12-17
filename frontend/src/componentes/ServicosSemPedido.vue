<script setup>
/* ============================================================================
   SERVIÇOS SEM PEDIDO APROVADO — o ícone discreto ao lado da conta (16/12/2026).

   🔵 Dele, 16/12: *"pode ter um ícone para visualizar isso, mas de toda forma, para
   não perder eles, mas a regra é eles pedirem ... [não] deve ser o foco ou atrapalhar
   o fato de que só as aprovadas seguem"*.

   A Movimentação só traz serviço de pedido aprovado. O que ficou fora é CONTADO na
   linha do corte, e este ícone abre a lista -- SÓ PARA CONSULTA: daqui não se
   prepara, não se aprova e não se move nada. Quem põe o serviço na Movimentação é
   o pedido do técnico, aprovado na coluna Pagamento técnicos.
   ============================================================================ */
import { computed, ref } from 'vue'

const props = defineProps({ lista: { type: Array, default: () => [] } })
const aberto = ref(false)
const moeda = (v) => (Number(v) || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
const linhas = computed(() => [...props.lista].sort((a, b) =>
  String(a.tecnico || '').localeCompare(String(b.tecnico || ''), 'pt-BR') || (a.numero_os || 0) - (b.numero_os || 0)))
const total = computed(() => props.lista.reduce((s, a) => s + (Number(a.valor_pagamento) || 0) + (Number(a.valor_km) || 0), 0))
</script>

<template>
  <button class="botao botao--fantasma botao--icone botao--pequeno" type="button" data-e="ver-sem-pedido"
          aria-label="Ver os serviços sem pedido aprovado" title="Ver os serviços sem pedido aprovado" @click="aberto = true">
    <i class="bi bi-eye" aria-hidden="true"></i>
  </button>
  <Teleport to="body">
    <div v-if="aberto" class="modal ssp" role="dialog" aria-modal="true" aria-label="Serviços sem pedido aprovado"
         @click.self="aberto = false" @keydown.esc="aberto = false">
      <div class="modal__caixa ssp__caixa" tabindex="-1">
        <header class="ssp__topo">
          <h2 class="modal__titulo">Serviços sem pedido aprovado</h2>
          <p class="ssp__nota">Só para consulta. O serviço entra na Movimentação quando o pedido do técnico é aprovado na coluna Pagamento técnicos.</p>
        </header>
        <div class="ssp__corpo">
          <p v-if="!linhas.length" class="apagado">Nenhum serviço fora da Movimentação.</p>
          <table v-else class="tabela ssp__tabela">
            <thead><tr><th>Técnico</th><th>OS</th><th>Cliente</th><th>Serviço em</th><th class="ssp__num">Pagamento</th><th class="ssp__num">KM</th></tr></thead>
            <tbody>
              <tr v-for="a in linhas" :key="a.numero_os">
                <td>{{ a.tecnico || '—' }}</td><td>{{ a.numero_os }}</td><td>{{ a.cliente || '—' }}</td>
                <td class="ssp__data">{{ String(a.data_os || '').slice(0, 10) || '—' }}</td>
                <td class="ssp__num">{{ moeda(a.valor_pagamento) }}</td><td class="ssp__num">{{ moeda(a.valor_km) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <footer class="ssp__rodape">
          <span class="ssp__nota" data-e="total">{{ linhas.length }} {{ linhas.length === 1 ? 'serviço' : 'serviços' }} · {{ moeda(total) }}</span>
          <button type="button" class="botao botao--primario" @click="aberto = false">Fechar</button>
        </footer>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.ssp { z-index: calc(var(--z-modal) + 5); }
.ssp__caixa { width: min(980px, 94vw); max-width: none; max-height: 86vh; display: flex; flex-direction: column; padding: 0; }
.ssp__topo { padding: var(--e-4) var(--e-4) var(--e-3); border-bottom: var(--borda-fina) solid var(--borda); }
.ssp__corpo { padding: var(--e-3) var(--e-4); overflow: auto; flex: 1 1 auto; }
.ssp__rodape { padding: var(--e-3) var(--e-4); border-top: var(--borda-fina) solid var(--borda); display: flex; justify-content: space-between; align-items: center; gap: var(--e-3); }
.ssp__tabela { width: 100%; font-size: var(--txt-sm); }
.ssp__num { text-align: right; white-space: nowrap; }
.ssp__data { white-space: nowrap; color: var(--texto-fraco); }
.ssp__nota { margin: var(--e-1) 0 0; color: var(--texto-fraco); font-size: var(--txt-sm); }
</style>
