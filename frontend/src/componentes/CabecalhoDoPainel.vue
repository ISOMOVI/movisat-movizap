<!-- ===========================================================================
  O CABEÇALHO PADRÃO DOS PAINÉIS — 10/12 (F18).
  🔵 Ele: *"ajuste o cabeçalho padrão dos painéis ... o nome fica feio e o '?'
  fica flutuando, o cabeçalho pode ser melhorzinho sim"*.
  📏 Medido no ar (Chromium, 1440 e 390 px): na Operação o "?" caía uma linha
  ABAIXO do título (y 64 × y 30) porque a identidade era uma coluna; o nome tinha
  26 px num painel e 21 px nos outros; no celular a Operação gastava 276 px.

  A regra (mockup de 10/12):
    · linha 1 — o nome (igual em todos) com o "?" COLADO nele; ações à direita;
    · linha 2 — filtros, ordenação, interruptores e o contador (só se houver);
    · o código da tela NÃO entra aqui: mora na barra de status.
  ⚠️ `tela__cabecalho`, `painel__identidade`, `painel__titulo` e
  `painel__medidas` ficam nos elementos equivalentes: são os nomes que as travas
  das abas já leem (`aba1_topo_recursos_2511`, `abas_do_painel_0611`...).
=========================================================================== -->
<script setup>
import AjudaDaTela from './AjudaDaTela.vue'

defineProps({
  titulo: { type: String, required: true },
})
</script>

<template>
  <header class="tela__cabecalho cab-painel">
    <div class="cab-painel__l1">
      <div class="cab-painel__id painel__identidade">
        <h1 class="cab-painel__titulo painel__titulo">{{ titulo }}</h1>
        <AjudaDaTela v-if="$slots.ajuda"><slot name="ajuda" /></AjudaDaTela>
      </div>
      <div v-if="$slots.acoes" class="cab-painel__acoes">
        <slot name="acoes" />
      </div>
    </div>
    <div v-if="$slots.filtros" class="cab-painel__filtros painel__medidas">
      <slot name="filtros" />
    </div>
  </header>
</template>

<style scoped>
.cab-painel {
  display: flex; flex-direction: column; gap: var(--e-2);
  margin-bottom: var(--e-3);
}
.cab-painel__l1 {
  display: flex; flex-wrap: wrap; align-items: center;
  justify-content: space-between; gap: var(--e-3);
}
/* 🚨 LINHA, e não coluna: é a coluna que derrubava o "?" para baixo do nome. */
.cab-painel__id {
  display: flex; align-items: center; gap: var(--e-2); min-width: 0;
}
.cab-painel__titulo {
  margin: 0; font-size: var(--txt-xl); font-weight: 700;
  line-height: 1.2; letter-spacing: -0.01em;
}
.cab-painel__acoes {
  display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2);
}
.cab-painel__filtros {
  display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2);
  padding-top: var(--e-2);
  border-top: var(--borda-fina) solid var(--borda);
}
/* No celular: a busca ocupa a largura toda e o resto quebra abaixo dela.
   ⚠️ A largura do `<input>` em si é da tela que o põe aqui (o estilo dele é
   `scoped` lá): este componente só abre a linha. */
@media (max-width: 600px) {
  .cab-painel__l1 { gap: var(--e-2); }
  .cab-painel__filtros :slotted(label:has(input[type="search"])) { flex: 1 1 100%; }
}
</style>
