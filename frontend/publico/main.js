/* ============================================================================
   Ponto de entrada da PAGINA PUBLICA do formulario.
   ----------------------------------------------------------------------------
   🚨 BUNDLE SEPARADO DO PAINEL, e e a razao de este arquivo existir: o bundle
   do painel publica sourcemap, e uma rota publica dentro dele entregaria o
   codigo-fonte do painel a qualquer anonimo. Aqui entra o renderizador de
   campos e mais nada -- sem router, sem sessao, sem estado do painel.

   ⚠️ Os tokens de estilo sao OS MESMOS do painel (`src/estilo`): o formulario
   e a cara da casa para quem esta fora dela, e "quase a mesma cor le como
   defeito, nao como escolha".
   ============================================================================ */
import { createApp } from 'vue'

import '../src/estilo/tokens.css'
import '../src/estilo/base.css'
import '../src/estilo/componentes.css'

import FormularioPublico from './FormularioPublico.vue'
import ChecklistPublico from './ChecklistPublico.vue'

/* 🆕 14/12: `/f/checklist?c=<token>` é o checklist do técnico pelo link da OS; todo o resto segue sendo formulário. */
const pagina = (window.location.pathname.split('/f/')[1] || '').split(/[?#/]/)[0]
createApp(pagina === 'checklist' ? ChecklistPublico : FormularioPublico).mount('#app')
