/* ============================================================================
   Ponto de entrada do painel.
   ----------------------------------------------------------------------------
   A ordem importa: tema antes de tudo (evita piscar), sessão restaurada antes
   de montar (evita o painel aparecer vazio e só depois preencher), e o mount
   só depois do router estar pronto.
   ============================================================================ */
import { createApp } from 'vue'

import './estilo/tokens.css'
import './estilo/base.css'
import './estilo/componentes.css'
/* 🚨 A FONTE ÚNICA DO CSS DOS PAINÉIS (25/11). Vem DEPOIS do
   componentes.css de propósito: ela é a casa das regras de painel, e
   o que estava copiado em quatro `<style scoped>` mora aqui agora. */
import 'bootstrap-icons/font/bootstrap-icons.css'
/* 🆕 09/12 (noite): as fontes SERVIDAS PELO PAINEL (sem Google). Dele: *"a
   inter mesmo, mas funcionando"* -- até aqui o CSS pedia "Inter" e nada a
   carregava. A Roboto é opção da Minha conta. O `@font-face` de cada uma só
   baixa o arquivo quando a fonte é usada. */
import '@fontsource-variable/inter'
import '@fontsource/roboto/400.css'
import '@fontsource/roboto/500.css'
import '@fontsource/roboto/700.css'

import App from './App.vue'
import { router } from './router/index.js'
import { restaurar } from './estado/sessao.js'

async function subir() {

  // Token guardado de uma sessão anterior: descobrir quem é ANTES da primeira
  // navegação. Sem isso, a guarda manda para o login quem já estava logado.
  await restaurar()

  const app = createApp(App)
  app.use(router)
  await router.isReady()
  app.mount('#app')
}

subir()
