<script setup>
/* ============================================================================
   AVISOS DE EVENTO -- o cartão no canto superior direito (11/12/2026).
   ----------------------------------------------------------------------------
   🔵 Dele (11/12): *"notificações de eventos que aparecem na tela inicial para
   cada colaborador, inicialmente o que está na agenda do google 30min antes e
   depois 5min antes ... no canto superior, ele aparece e fica 10seg ou até
   clicar em Ok"*. Aprovado no mockup: cartão, em TODA tela, sem som.

   🚨 MORA NA CASCA (App.vue), como o Notificador: quem está na Caixa ou no
   E-mail também tem reunião. A regra de quando aparecer é `util/avisos.js`.

   COMO UMA FONTE NOVA ENTRA (doc dono: `docs/20_Avisos_de_Evento.md`): o
   servidor passa a devolver avisos com outro `tipo`; aqui entra UM bloco de
   cor (`.aviso-ev--<tipo>`) e uma linha em `TIPOS` (o ícone). A `origem` já é
   escrita na linha de apoio de qualquer aviso.

   ⚠️ OS 10 s SÃO CONTADOS POR RELÓGIO, NÃO POR ANIMAÇÃO CSS: o `base.css`
   reduz toda animação a 0,01 ms para quem pediu menos movimento, e o aviso
   sumiria no mesmo instante. E só correm com o painel DIANTE da pessoa (aba à
   vista, janela em foco) e sem o mouse em cima.

   ⚠️ Aba oculta não ganha cartão (e não gasta o "já avisei"): sai o balão do
   Windows, se permitido, e o cartão aparece quando a pessoa volta -- se o
   evento ainda não começou.
   ============================================================================ */
import { onMounted, onUnmounted, ref } from 'vue'

import { api } from '../api/cliente.js'
import { sessao } from '../estado/sessao.js'
import {
  DURACAO_MS, PERTO, devidos, iconeDe, lerVistos, linhaDe, marcarVisto, rotuloDe,
} from '../util/avisos.js'
import { foraDeFoco, mostrarBalaoAviso } from '../util/balao.js'
import { repetirVisivel } from '../util/visivel.js'

// o servidor é lido a cada 5 min (300000) e ao voltar para a aba
const CONFERIR_MS = 15000  // o relógio local: sem requisição
const PASSO_MS = 250       // a barra dos 10 s

const fila = ref([])       // [{chave, aviso, momento, inicio, restante, parado}]
const agora = ref(Date.now())
let avisos = []
let desvio = 0             // relógio do servidor - relógio deste computador
let pararLeitura = null
let relogio = null
let passo = null
const balaoDado = new Set()

function dono() { return sessao.usuario?.login || '' }
function horaCerta() { return Date.now() + desvio }

async function ler() {
  try {
    const r = await api.get('/api/avisos')
    avisos = r.avisos || []
    const servidor = Date.parse(r.agora)
    if (Number.isFinite(servidor)) desvio = servidor - Date.now()
    conferir()
  } catch {
    // sem rede agora: o que já veio continua valendo até a próxima leitura
  }
}

function conferir() {
  const t = horaCerta()
  agora.value = t
  // o que já começou sai da tela: avisar "em 1 minuto" de reunião em curso mente
  fila.value = fila.value.filter((i) => i.inicio > t)
  const vistos = lerVistos(dono())
  const naFila = new Set(fila.value.map((i) => i.chave))
  for (const d of devidos(avisos, t, (c) => c in vistos || naFila.has(c))) {
    if (document.hidden) {
      if (!balaoDado.has(d.chave)) {
        balaoDado.add(d.chave)
        mostrarBalaoAviso(`${rotuloDe(d.inicio - t)} · ${d.aviso.titulo}`, linhaDe(d.aviso), d.chave)
      }
      continue
    }
    if (foraDeFoco() && !balaoDado.has(d.chave)) {
      balaoDado.add(d.chave)
      mostrarBalaoAviso(`${rotuloDe(d.inicio - t)} · ${d.aviso.titulo}`, linhaDe(d.aviso), d.chave)
    }
    marcarVisto(dono(), d.chave, d.inicio, t)
    // o aviso de 5 min SUBSTITUI o de 30 do mesmo evento, se ainda estiver ali
    fila.value = fila.value.filter((i) => i.aviso.id !== d.aviso.id)
    fila.value.push({ ...d, restante: DURACAO_MS, parado: false })
  }
  if (fila.value.length && !passo) passo = setInterval(andar, PASSO_MS)
}

function andar() {
  if (!foraDeFoco()) {
    for (const i of fila.value) if (!i.parado) i.restante -= PASSO_MS
    fila.value = fila.value.filter((i) => i.restante > 0)
  }
  if (!fila.value.length && passo) { clearInterval(passo); passo = null }
}

function fechar(chave) {
  fila.value = fila.value.filter((i) => i.chave !== chave)
}

function largura(i) { return `${Math.max(0, (i.restante / DURACAO_MS) * 100)}%` }
function acaoDe(i) { return i.momento === PERTO && i.aviso.acao?.url ? i.aviso.acao : null }

onMounted(() => {
  ler()
  pararLeitura = repetirVisivel(ler, 300000)
  relogio = setInterval(conferir, CONFERIR_MS)
  document.addEventListener('visibilitychange', conferir)
})
onUnmounted(() => {
  if (pararLeitura) pararLeitura()
  clearInterval(relogio)
  clearInterval(passo)
  document.removeEventListener('visibilitychange', conferir)
})
</script>

<template>
  <div v-if="fila.length" class="avisos-ev" aria-live="polite">
    <div v-for="i in fila" :key="i.chave" class="aviso-ev" role="status"
         :class="[`aviso-ev--${i.aviso.tipo}`, { 'aviso-ev--perto': i.momento === PERTO }]"
         @mouseenter="i.parado = true" @mouseleave="i.parado = false">
      <div class="aviso-ev__corpo">
        <span class="aviso-ev__icone">
          <i class="bi" :class="iconeDe(i.aviso.tipo, i.momento)" aria-hidden="true"></i>
        </span>
        <div class="aviso-ev__texto">
          <span class="aviso-ev__quando">{{ rotuloDe(i.inicio - agora) }}</span>
          <strong class="aviso-ev__titulo">{{ i.aviso.titulo }}</strong>
          <span class="aviso-ev__linha">{{ linhaDe(i.aviso) }}</span>
          <div v-if="acaoDe(i)" class="aviso-ev__acoes">
            <a class="aviso-ev__entrar" :href="acaoDe(i).url" target="_blank" rel="noopener noreferrer">{{ acaoDe(i).rotulo }}</a>
            <button type="button" class="aviso-ev__ok" @click="fechar(i.chave)">Ok</button>
          </div>
        </div>
        <button v-if="!acaoDe(i)" type="button" class="aviso-ev__ok aviso-ev__ok--lado"
                @click="fechar(i.chave)">Ok</button>
      </div>
      <div class="aviso-ev__tempo" :style="{ width: largura(i) }"></div>
    </div>
  </div>
</template>

<style scoped>
.avisos-ev {
  position: fixed;
  top: var(--e-4);
  right: var(--e-4);
  z-index: var(--z-flutuante);
  width: min(360px, calc(100vw - 2 * var(--e-4)));
  display: flex;
  flex-direction: column;
  gap: var(--e-2);
}

/* A COR É DA FAMÍLIA: quatro variáveis, um bloco por `tipo`. O padrão (família
   ainda sem bloco) é neutro, para aviso novo nunca nascer sem estilo. */
.aviso-ev {
  --ev-cor: var(--texto-fraco);
  --ev-suave: var(--superficie-2);
  --ev-borda: var(--borda-forte);
  --ev-texto: var(--texto);
  overflow: hidden;
  background: var(--superficie);
  border: var(--borda-fina) solid var(--ev-borda);
  border-radius: var(--r-md);
  box-shadow: var(--sombra-2);
  color: var(--texto);
  font-size: var(--txt-md);
}
/* agenda do Google: azul */
.aviso-ev--agenda {
  --ev-cor: var(--info);
  --ev-suave: var(--info-suave);
  --ev-borda: var(--info-borda);
  --ev-texto: var(--acento-hover);
}
/* O aviso PERTO (5 min) é âmbar em qualquer família -- fica DEPOIS dos blocos
   de família, para valer sobre eles. */
.aviso-ev--perto {
  --ev-cor: var(--aviso);
  --ev-suave: var(--superficie);
  --ev-borda: var(--aviso-borda);
  --ev-texto: var(--aviso-texto);
  background: var(--aviso-suave);
}

.aviso-ev__corpo { display: flex; gap: var(--e-3); padding: var(--e-3); }
.aviso-ev__icone {
  flex: none;
  width: 34px;
  height: 34px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: var(--r-sm);
  background: var(--ev-suave);
  color: var(--ev-texto);
  font-size: var(--txt-lg);
}
.aviso-ev--perto .aviso-ev__icone { border: var(--borda-fina) solid var(--ev-borda); }
.aviso-ev__texto { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.aviso-ev__quando { font-size: var(--txt-sm); font-weight: var(--peso-forte); color: var(--ev-texto); }
.aviso-ev__titulo {
  font-weight: var(--peso-forte);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  overflow-wrap: anywhere;
}
.aviso-ev__linha { font-size: var(--txt-sm); color: var(--texto-fraco); overflow-wrap: anywhere; }
.aviso-ev__acoes { display: flex; flex-wrap: wrap; gap: var(--e-2); margin-top: var(--e-2); }

.aviso-ev__ok,
.aviso-ev__entrar {
  display: inline-flex;
  align-items: center;
  min-height: 34px;
  padding: 0 var(--e-4);
  border-radius: var(--r-sm);
  font: inherit;
  font-weight: var(--peso-forte);
  cursor: pointer;
}
.aviso-ev__ok {
  border: var(--borda-fina) solid var(--borda-forte);
  background: var(--superficie);
  color: var(--texto);
}
.aviso-ev__ok--lado { flex: none; align-self: center; }
.aviso-ev__entrar {
  border: var(--borda-fina) solid var(--acento);
  background: var(--acento);
  color: var(--acento-texto);
  text-decoration: none;
}
.aviso-ev__entrar:hover { background: var(--acento-hover); }

.aviso-ev__tempo { height: 3px; background: var(--ev-cor); transition: width 250ms linear; }

@media (max-width: 860px) {
  .avisos-ev { top: var(--e-3); right: var(--e-3); width: calc(100vw - 2 * var(--e-3)); }
}
</style>
