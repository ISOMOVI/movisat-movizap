<script setup>
/**
 * O CAMPO DE DIGITAR da Caixa de entrada, e só ele. 2026-12-04.
 *
 * 🔵 Dele, 04/12: *"as abas demorando para carregar conversa e gerando lentidão
 * ao responder e digitar"*.
 *
 * 🚨 POR QUE ISTO VIROU COMPONENTE. A `CaixaDeEntrada.vue` tem 7.027 linhas num
 * componente só. O `textarea` morava lá dentro com `v-model="resposta"`, e em
 * Vue o template que LÊ um ref re-executa o render do componente inteiro quando
 * esse ref muda. Resultado: cada tecla reprocessava a lista de 100 conversas e
 * os 60 balões abertos.
 *
 * 📏 MEDIDO em 04/12 (`caixa_desempenho_0412.teste.js`), mediana por tecla:
 *     caixa vazia (1 conversa, 1 balão) .....  4,0 ms
 *     100 conversas, 1 balão ................ 31,9 ms
 *     1 conversa, 60 balões ................. 24,1 ms
 *     caixa cheia ........................... 56,3 ms
 * Ou seja: 52 dos 56 ms eram redesenho do que a tecla não mudou.
 *
 * 🚨 O TEXTO CONTINUA SENDO DO PAI, de propósito. Doze pontos do script da
 * Caixa leem e escrevem `resposta.value` -- rascunho, envio, anexo, mensagem
 * rápida, menção com `@`. Mudar o dono do texto mexeria nos doze e poria em
 * risco o que o atendente usa para trabalhar. Aqui o dono não muda: o pai passa
 * o PRÓPRIO REF, e quem o lê passa a ser este componente pequeno.
 *
 * 🚨 E É POR ISSO QUE O REF VEM DENTRO DE UM OBJETO COMUM (`alvo`). Em
 * `<script setup>` o template desembrulha ref de primeiro nível: escrever
 * `:alvo="resposta"` passaria o TEXTO e recriaria a dependência que estamos
 * tirando. Dentro de um objeto não reativo, o template do pai lê só o objeto --
 * que nunca muda -- e não o texto.
 *
 * ⚠️ `inheritAttrs` fica LIGADO (o padrão): `placeholder`, `rows`,
 * `maxlength`, os `keydown` e o `paste` que o pai declara caem no `textarea`
 * por herança de atributo, e o `onInput` do pai (a lista do `@`) é MESCLADO com
 * o daqui -- os dois rodam. É o que mantém o comportamento do campo intacto.
 */
import { computed, ref } from 'vue'

const props = defineProps({
  /** Objeto COMUM com o ref do texto dentro: `{ texto: respostaRef }`. */
  alvo: { type: Object, required: true },
})

const campo = ref(null)

/* A ponte com o ref do pai. Ler e escrever aqui é ler e escrever `resposta`
   lá -- é o mesmo ref, não uma cópia. */
const texto = computed({
  get: () => props.alvo.texto.value ?? '',
  set: (v) => { props.alvo.texto.value = v },
})

/* 🚨 O ELEMENTO SAI DAQUI PARA O PAI. O pai mexe no cursor em três lugares
   (`inserirNoCampo`, `escolherArroba`, e o foco ao citar): `selectionStart`,
   `setSelectionRange`, `focus`. Sem expor o `textarea` de verdade, aquelas três
   funções passariam a receber a instância do componente e o cursor pararia de
   funcionar -- calado, porque `undefined` em `selectionStart` não estoura. */
defineExpose({ el: campo })
</script>

<template>
  <textarea v-model="texto" ref="campo" class="campo__entrada"></textarea>
</template>
