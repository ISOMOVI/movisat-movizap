<script setup>
/* ============================================================================
   OPE_2.1 — Hub Técnicos. 14/12/2026.

   🔵 Dele: um lugar só para o que é do técnico. As telas que já existem
   (Técnicos, Agenda, Orçamentos, Serviços e pagamento) continuam onde estão e
   são alcançadas daqui; a aba nova é "OS do técnico", com dado do FPSL
   INTERNO: o técnico da OS é o de verdade, não um usuário genérico.
   ============================================================================ */
import { onMounted, ref } from 'vue'

import { interno } from '../../api/fpslInterno.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'

const erro = ref('')
const tecnicos = ref([])
const aberto = ref('')
const oss = ref({ itens: [], tipos: {} })
const txt = (e) => (e && e.message) || String(e)
const quando = (iso) => (iso || '').replace('T', ' ').slice(0, 16)

async function carregar() {
  erro.value = ''
  try { tecnicos.value = (await interno.get('os/por-tecnico')).itens } catch (e) { erro.value = txt(e) }
}
async function abrir(t) {
  erro.value = ''; aberto.value = t.tecnico
  try {
    const nome = t.tecnico
    const d = await interno.get('os?limite=300&tecnico=' + encodeURIComponent(nome))
    oss.value = { itens: d.itens }
  } catch (e) { erro.value = txt(e) }
}
onMounted(carregar)
</script>

<template>
  <div class="tela ope">
    <header class="tela__cabecalho">
      <div>
        <h1>Hub Técnicos</h1>
        <AjudaDaTela>
          As ordens de serviço de cada técnico, e o caminho para <strong>Técnicos, Agenda, Orçamentos e Serviços e pagamento</strong>.
        </AjudaDaTela>
      </div>
    </header>

    <nav class="ope__abas" aria-label="Abas do Hub Técnicos">
      <span class="ope__aba ope__aba--ativa" aria-current="page">OS do técnico</span>
      <RouterLink class="ope__aba" to="/tecnicos">Técnicos</RouterLink>
      <RouterLink class="ope__aba" to="/agendamentos">Agenda</RouterLink>
      <RouterLink class="ope__aba" to="/orcamentos">Orçamentos</RouterLink>
      <RouterLink class="ope__aba" to="/paineis/financeiro">Serviços e pagamento</RouterLink>
    </nav>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <section :class="{ 'ope__duas': !!aberto }">
      <div class="cartao ope__bloco">
        <table class="tabela">
          <thead><tr><th>Técnico</th><th>Abertas</th><th>Finalizadas</th><th>Total</th><th>Próxima</th><th></th></tr></thead>
          <tbody>
            <tr v-for="t in tecnicos" :key="t.tecnico" :class="{ 'ope__linha--aberta': aberto === t.tecnico }">
              <td><strong>{{ t.tecnico }}</strong></td><td>{{ t.abertas }}</td><td>{{ t.finalizadas }}</td><td>{{ t.total }}</td>
              <td>{{ quando(t.proxima) || '—' }}</td>
              <td><button type="button" class="botao botao--contorno botao--pequeno" @click="abrir(t)">Abrir</button></td>
            </tr>
            <tr v-if="!tecnicos.length"><td colspan="6" class="apagado">Nenhuma OS.</td></tr>
          </tbody>
        </table>
      </div>

      <aside v-if="aberto" class="cartao ope__bloco ope__ficha">
        <div class="ope__ficha-topo">
          <h2>{{ aberto }}</h2>
          <button type="button" class="botao botao--contorno botao--pequeno" @click="aberto = ''">Fechar</button>
        </div>
        <table class="tabela">
          <thead><tr><th>Nº</th><th>Tipo</th><th>Cliente</th><th>Placa</th><th>Abertura</th><th>Status</th></tr></thead>
          <tbody>
            <tr v-for="o in oss.itens" :key="o.numero">
              <td><strong>{{ o.numero }}</strong></td><td>{{ o.tipo }}</td><td>{{ o.cliente_nome }}</td>
              <td>{{ o.placa || '—' }}</td><td>{{ quando(o.solicitado_em) || '—' }}</td><td>{{ o.status }}</td>
            </tr>
            <tr v-if="!oss.itens.length"><td colspan="6" class="apagado">Nenhuma OS.</td></tr>
          </tbody>
        </table>
      </aside>
    </section>
  </div>
</template>

<style scoped src="./operacional.css"></style>
