<script setup>
/* ============================================================================
   OPE_1.1 — Ordem de serviço. 14/12/2026, versão do mockup aprovado por ele.
   Dado e regra no FPSL INTERNO (o novo), pela passagem `/api/fpsl-interno`.
   O FPSL atual não participa.

   Abas: Lista (com a Consulta dentro) · A OS · Gerar do termo · Relatório ·
   Cadastros (Prioridade, Problema, Tipo, Situação e Status, juntos).
   A OS impressa NÃO é aba: abre pelo botão Imprimir da ficha.
   Fora desta tela, por decisão dele: o Quadro (o painel segue no Harmonit).
   🚨 A tela mostra o dado e age; não comenta o dado. O inventário do cliente
   NÃO mora aqui: é do Contratual (ficha do cliente).
   ============================================================================ */
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import CadastroDaOS from './CadastroDaOS.vue'
import OsFicha from './OsFicha.vue'
import OsGerarDoTermo from './OsGerarDoTermo.vue'
import OsLista from './OsLista.vue'
import OsRelatorio from './OsRelatorio.vue'

const ABAS = [['lista', 'Lista'], ['os', 'A OS'], ['termo', 'Gerar do termo'], ['relatorio', 'Relatório'], ['cadastros', 'Cadastros']]
const CADASTROS = [['prioridade', 'Prioridade'], ['problema', 'Problema'], ['tipo', 'Tipo'], ['situacao', 'Situação'], ['status', 'Status']]
const aba = ref('lista')
const numero = ref('nova')          // a OS aberta na aba "A OS"; 'nova' = formulário em branco
const cadastro = ref('prioridade')

function abrir(n) { numero.value = n; aba.value = 'os' }
function novaOS() { numero.value = 'nova'; aba.value = 'os' }
/* 30/12 (dele: "linkar os itens de OS interno e checklist interno"): `/operacional/os?os=17165` abre aquela OS direto na
   aba "A OS". É por onde o Checklist interno chega aqui. Só dígitos entram. */
const rota = useRoute()
function abrirDaRota(v) { if (/^\d{1,7}$/.test(String(v || ''))) abrir(Number(v)) }
abrirDaRota(rota.query.os)
watch(() => rota.query.os, abrirDaRota)
</script>

<template>
  <div class="tela ope">
    <!-- Cabeçalho no padrão das telas do painel (ex.: Técnicos): título + "?" à esquerda, ação principal à direita. -->
    <header class="tela__cabecalho">
      <div>
        <h1>Ordem de serviço</h1>
        <AjudaDaTela>
          As ordens de serviço: a <strong>Lista</strong> com os filtros e as visões, <strong>A OS</strong> com as seções que recolhem,
          <strong>Gerar do termo</strong> em cinco etapas, o <strong>Relatório</strong> e os <strong>Cadastros</strong> que regulam a OS.
        </AjudaDaTela>
      </div>
      <div class="linha">
        <button type="button" class="botao botao--primario" @click="novaOS"><i class="bi bi-plus-lg" aria-hidden="true"></i> Nova OS</button>
      </div>
    </header>

    <nav class="ope__abas" role="tablist" aria-label="Abas da Ordem de serviço">
      <button v-for="a in ABAS" :key="a[0]" type="button" role="tab" class="ope__aba" :class="{ 'ope__aba--ativa': aba === a[0] }" :aria-selected="aba === a[0]" @click="aba = a[0]">{{ a[1] }}</button>
    </nav>

    <OsLista v-if="aba === 'lista'" @abrir="abrir" />
    <OsFicha v-else-if="aba === 'os'" :numero="numero" @aberta="abrir" />
    <OsGerarDoTermo v-else-if="aba === 'termo'" @abrir="abrir" />
    <OsRelatorio v-else-if="aba === 'relatorio'" />
    <section v-else>
      <div class="ope__seg" role="group" aria-label="Cadastro">
        <button v-for="c in CADASTROS" :key="c[0]" type="button" :aria-pressed="cadastro === c[0]" @click="cadastro = c[0]">{{ c[1] }}</button>
      </div>
      <CadastroDaOS :key="cadastro" :qual="cadastro" />
    </section>
  </div>
</template>

<style scoped src="./operacional.css"></style>
