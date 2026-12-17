<script setup>
/* ============================================================================
   HISTÓRICO DE ALTERAÇÕES DA ABA — o ícone discreto do cabeçalho (16/12/2026).

   🔵 Dele, 16/12: *"nas abas financeiro, em ambas, botão para ver o histórico de
   logs de alteração, botão sutil, pode ser um ícone"*.

   Só nas duas abas do painel Financeiro (`PNL_1.4` e `PNL_1.6`). O ícone abre a
   lista do que o MoviZap registra: chegada, mudança de coluna e finalização de
   card; na aba Serviço dos técnicos, também cada mudança de estado de pedido de
   pagamento, com o motivo. Só leitura. O que o servidor diz que fica de fora
   (`fora`) aparece escrito: a lista não finge que é tudo.
   ⚠️ O nome do botão fica no `aria-label` e no `title` (padrão do "Atualizar").
   ============================================================================ */
import { ref } from 'vue'

import { api, ErroDeApi } from '../api/cliente.js'

/* 🆕 16/12, dele: *"não encontrei o ícone para verificar os logs de alteração nos cards das etapas do
   fechamento técnico"*. Com `artefatos` ou `pedidos`, o ícone é o DO CARD: lê só o registro daqueles
   serviços (e do lote deles) ou daqueles pedidos. Sem nenhum dos dois, é o da aba inteira. */
const props = defineProps({
  codigo: { type: String, required: true },
  artefatos: { type: Array, default: null },
  pedidos: { type: Array, default: null },
  nome: { type: String, default: '' },
})
const doCard = () => !!((props.artefatos && props.artefatos.length) || (props.pedidos && props.pedidos.length))
const rotulo = () => (props.artefatos || props.pedidos ? 'Histórico de alterações deste card' : 'Histórico de alterações')
function rota() {
  if (!doCard()) return '/api/historico-do-painel/' + props.codigo
  const q = [props.artefatos && props.artefatos.length && 'artefatos=' + props.artefatos.join(','),
             props.pedidos && props.pedidos.length && 'pedidos=' + props.pedidos.join(',')].filter(Boolean).join('&')
  return `/api/historico-do-painel/${props.codigo}/card?${q}`
}
const aberto = ref(false)
const dados = ref(null)
const carregando = ref(false)
const erro = ref('')

const quando = (iso) => {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? String(iso || '') : d.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}
function oQue(e) {
  if (e.acao === 'chegou') return `${e.alvo} chegou em ${e.para || '—'}`
  if (e.acao === 'moveu') return `${e.alvo}: de ${e.de || '—'} para ${e.para || '—'}`
  if (e.acao === 'finalizou') return `${e.alvo} finalizado como ${e.para}`
  if (e.acao === 'pedido') return `${e.alvo}: ${e.para}` + (e.detalhe ? ` (${e.detalhe})` : '')
  /* O registro do serviço (FPSL): a OS ou o lote, o que foi feito e, quando há, de onde para onde. */
  if (e.acao === 'servico') {
    const extra = e.de ? `de ${e.de}` + (e.detalhe ? ` para ${e.detalhe}` : '') : (e.detalhe || '')
    return `${e.alvo}: ${e.para}` + (extra ? ` (${extra})` : '')
  }
  return `${e.alvo}: ${e.acao}`
}
async function abrir() {
  aberto.value = true
  carregando.value = true
  erro.value = ''
  try {
    dados.value = await api.get(rota())
  } catch (e) {
    dados.value = null
    erro.value = 'Não deu para ler o histórico' + (e instanceof ErroDeApi ? ': ' + e.message : '.')
  } finally { carregando.value = false }
}
function fechar() { aberto.value = false }
</script>

<template>
  <button class="botao botao--fantasma botao--icone" type="button" data-e="historico"
          :aria-label="rotulo()" :title="rotulo()" @click="abrir">
    <i class="bi bi-clock-history" aria-hidden="true"></i>
  </button>
  <Teleport to="body">
    <div v-if="aberto" class="modal hp" role="dialog" aria-modal="true" aria-label="Histórico de alterações"
         @click.self="fechar" @keydown.esc="fechar">
      <div class="modal__caixa hp__caixa" tabindex="-1">
        <header class="hp__topo">
          <h2 class="modal__titulo">Histórico de alterações<template v-if="nome || (dados && dados.titulo)"> · {{ nome || dados.titulo }}</template></h2>
        </header>
        <div class="hp__corpo">
          <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
          <p v-else-if="carregando" class="apagado">Lendo…</p>
          <template v-else-if="dados">
            <p v-if="dados.fora" class="hp__nota" data-e="fora">{{ dados.fora }}</p>
            <p v-if="!dados.eventos.length" class="apagado">Nenhuma alteração registrada.</p>
            <table v-else class="tabela hp__tabela">
              <thead><tr><th>Quando</th><th>Quem</th><th>O que mudou</th></tr></thead>
              <tbody>
                <tr v-for="(e, i) in dados.eventos" :key="i">
                  <td class="hp__quando">{{ quando(e.quando) }}</td>
                  <td>{{ e.quem || 'sistema' }}</td>
                  <td>{{ oQue(e) }}</td>
                </tr>
              </tbody>
            </table>
            <p v-if="dados.tem_mais" class="hp__nota" data-e="tem-mais">A lista mostra as {{ dados.limite }} alterações mais recentes.</p>
          </template>
        </div>
        <footer class="hp__rodape">
          <button type="button" class="botao botao--primario" @click="fechar">Fechar</button>
        </footer>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
/* Por cima do quadro e do card aberto; abaixo do aviso do disparo (+30). */
.hp { z-index: calc(var(--z-modal) + 25); }   /* por cima do card aberto de onde ele é chamado */
.hp__caixa { width: min(880px, 94vw); max-width: none; max-height: 86vh; display: flex; flex-direction: column; padding: 0; }
.hp__topo { padding: var(--e-4) var(--e-4) var(--e-3); border-bottom: var(--borda-fina) solid var(--borda); }
.hp__corpo { padding: var(--e-3) var(--e-4); overflow: auto; flex: 1 1 auto; }
.hp__rodape { padding: var(--e-3) var(--e-4); border-top: var(--borda-fina) solid var(--borda); display: flex; justify-content: flex-end; }
.hp__tabela { width: 100%; font-size: var(--txt-sm); }
.hp__quando { white-space: nowrap; color: var(--texto-fraco); }
.hp__nota { margin: 0 0 var(--e-3); color: var(--texto-fraco); font-size: var(--txt-sm); }
</style>
