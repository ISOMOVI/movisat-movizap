<script setup>
/* ============================================================================
   Barra de baixo do CELULAR (🔵 25/09; ampliada em 10/12).
   ----------------------------------------------------------------------------
   *"verifique a compatibilidade do movizap somente para chat interno e externo
   via navegador mobile, os mesmos recursos, porém somente os chats"*.

   Abaixo de 860 px o menu lateral some (ele comia 62 dos 390 px) e esta barra
   ocupa o rodapé.

   🆕 10/12, dele: *"sim, por favor"* — a barra ganha INÍCIO (onde ficam o play
   e a pausa do turno), AGENDAMENTOS e E-MAIL, que desde 09/12 só abriam no
   celular digitando o endereço. Cada item só aparece para quem PODE abrir a
   tela (o mesmo teste por código que os chats já faziam).

   ⚠️ RÓTULOS CURTOS ("Chat", "Agenda"): seis itens a 360 px dão ~57 px cada;
   "Chat interno" e "Agendamentos" quebrariam a linha ou empurrariam o vizinho
   (o adendo dele de 10/12: *"posição de novos botões às vezes quebram pelo
   dimensionamento"*). O nome inteiro vai no `aria-label`/`title`.

   ⚠️ Os selos repetem os do menu lateral: Caixa = minhas não lidas (o mesmo
   número da aba Minhas, que o Notificador já mantém); Chat = não lidas do chat
   interno; E-mail = `notificacoes.email_nao_lidos` (o mesmo do menu). O chat
   só é consultado quando a barra está À VISTA -- no computador o menu lateral
   já faz essa consulta, e duas seria desperdício.
   ============================================================================ */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api } from '../api/cliente.js'
import { notificacoes } from '../estado/notificacoes.js'
import { sessao, sair } from '../estado/sessao.js'
import { repetirVisivel } from '../util/visivel.js'

const rota = useRoute()
const router = useRouter()

const pode = (codigo) => sessao.telas.some((t) => t.codigo === codigo)
const temInicio = computed(() => pode('INI_1.1'))
const temCaixa = computed(() => pode('ATD_1.1'))
const temChat = computed(() => pode('ATD_6.1'))
const temAgenda = computed(() => pode('ATD_7.1'))
const temEmail = computed(() => pode('EML_1.1'))
const naCaixa = computed(() => rota.path.startsWith('/atendimento'))
const noChat = computed(() => rota.path.startsWith('/chat'))
const noInicio = computed(() => rota.path.startsWith('/inicio'))
const naAgenda = computed(() => rota.path.startsWith('/agendamentos'))
const noEmail = computed(() => rota.path.startsWith('/email'))

const naoLidasChat = ref(0)
const mencoes = ref(0)
const celular = window.matchMedia ? window.matchMedia('(max-width: 860px)') : { matches: false }
let relogio = null

/* 🔵 15/12 (UX, item 4): UM pedido (`/api/chat/pendentes`) no lugar do par
   `nao-lidas` + `mencoes`, que saía sempre junto. Se a resposta não vier no formato
   novo (servidor ainda sem a rota), cai no par antigo -- o selo não some. */
async function pendentesDoChat() {
  let r = null
  try { r = await api.get('/api/chat/pendentes') } catch { r = null }
  if (r && typeof r.nao_lidas === 'number' && Array.isArray(r.mencoes)) return r
  const [n, m] = await Promise.all([api.get('/api/chat/nao-lidas'), api.get('/api/chat/mencoes')])
  return { nao_lidas: (n && n.nao_lidas) || 0, mencoes: Array.isArray(m) ? m : [] }
}

async function atualizar() {
  if (!celular.matches || !temChat.value) return
  try {
    const r = await pendentesDoChat()
    naoLidasChat.value = r.nao_lidas || 0
    mencoes.value = r.mencoes.reduce((soma, s) => soma + Number(s.quantas || 0), 0)
  } catch {
    // selo é conveniência: falha aqui não pode virar erro na tela
  }
}
// 🆕 09/12: aba oculta não consulta (ver `util/visivel.js`).
onMounted(() => { atualizar(); relogio = repetirVisivel(atualizar, 15000) })
onUnmounted(() => relogio && relogio())

function selo(n) { return n > 99 ? '99+' : String(n) }

function encerrar() {
  // Um toque errado no rodapé não pode derrubar a sessão sem perguntar.
  if (!window.confirm('Sair do MoviZap neste aparelho?')) return
  sair()
  router.push({ name: 'login' })
}
</script>

<template>
  <nav class="barra-celular so-celular" aria-label="Navegação do celular">
    <RouterLink v-if="temInicio" to="/inicio" class="barra-celular__item"
                :class="{ 'barra-celular__item--aqui': noInicio }"
                aria-label="Início" title="Início">
      <span class="barra-celular__icone"><i class="bi bi-house" aria-hidden="true"></i></span>
      <span class="barra-celular__rotulo">Início</span>
    </RouterLink>
    <RouterLink v-if="temCaixa" to="/atendimento" class="barra-celular__item"
                :class="{ 'barra-celular__item--aqui': naCaixa }"
                aria-label="WhatsApp" title="WhatsApp">
      <span class="barra-celular__icone">
        <i class="bi bi-chat-dots" aria-hidden="true"></i>
        <span v-if="notificacoes.abas.minhas" class="barra-celular__selo">
          {{ selo(notificacoes.abas.minhas) }}
        </span>
      </span>
      <span class="barra-celular__rotulo">WhatsApp</span>
    </RouterLink>
    <RouterLink v-if="temChat" to="/chat" class="barra-celular__item"
                :class="{ 'barra-celular__item--aqui': noChat }"
                aria-label="Chat interno" title="Chat interno">
      <span class="barra-celular__icone">
        <i class="bi bi-chat-square-text" aria-hidden="true"></i>
        <span v-if="naoLidasChat" class="barra-celular__selo"
              :class="{ 'barra-celular__selo--mencao': mencoes }">
          {{ selo(naoLidasChat) }}
        </span>
      </span>
      <span class="barra-celular__rotulo">Chat</span>
    </RouterLink>
    <RouterLink v-if="temAgenda" to="/agendamentos" class="barra-celular__item"
                :class="{ 'barra-celular__item--aqui': naAgenda }"
                aria-label="Agendamentos" title="Agendamentos">
      <span class="barra-celular__icone"><i class="bi bi-calendar-check" aria-hidden="true"></i></span>
      <span class="barra-celular__rotulo">Agenda</span>
    </RouterLink>
    <RouterLink v-if="temEmail" to="/email" class="barra-celular__item"
                :class="{ 'barra-celular__item--aqui': noEmail }"
                aria-label="E-mail" title="E-mail">
      <span class="barra-celular__icone">
        <i class="bi bi-envelope" aria-hidden="true"></i>
        <span v-if="notificacoes.email_nao_lidos" class="barra-celular__selo">
          {{ selo(notificacoes.email_nao_lidos) }}
        </span>
      </span>
      <span class="barra-celular__rotulo">E-mail</span>
    </RouterLink>
    <button class="barra-celular__item" type="button" aria-label="Sair" title="Sair"
            @click="encerrar">
      <span class="barra-celular__icone"><i class="bi bi-box-arrow-left" aria-hidden="true"></i></span>
      <span class="barra-celular__rotulo">Sair</span>
    </button>
  </nav>
</template>

<style scoped>
.barra-celular {
  grid-area: barra;
  justify-content: space-around;
  align-items: stretch;
  gap: 2px;
  padding: var(--e-1) var(--e-1);
  /* O traço da tela sem botão do iPhone não pode cobrir os ícones. */
  padding-bottom: calc(var(--e-1) + env(safe-area-inset-bottom, 0px));
  background: var(--superficie);
  border-top: var(--borda-fina) solid var(--borda);
}
.barra-celular__item {
  flex: 1 1 0;
  /* 🆕 10/12: seis itens a 360 px -- `min-width: 0` deixa cada um encolher
     por igual em vez de o rótulo mais largo empurrar os vizinhos. */
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  min-height: 52px;
  border: 0;
  border-radius: var(--r-md);
  background: none;
  color: var(--texto-fraco);
  font-family: inherit;
  font-size: var(--txt-xs);
  white-space: nowrap;
  text-decoration: none;
  cursor: pointer;
}
/* ⚠️ `--acento`, NÃO `--acento-texto`: este é o branco de texto POR CIMA do
   acento, e sobre o `--acento-suave` o item ativo ficaria invisível. */
.barra-celular__item--aqui { color: var(--acento); background: var(--acento-suave); }
.barra-celular__icone { position: relative; font-size: 22px; line-height: 1; }
/* 🆕 10/12: MEDIDO num Chromium a 360 px — cada item tem 57 px e "WhatsApp"
   ocupa 57 px na fonte padrão (11,88 px): cabe sem folga nenhuma, e a fonte
   +1/+2/+3 da Minha conta quebraria a linha. Por isso o rótulo NÃO cresce com
   a escala na tela estreita (3,1vw = 11,2 px a 360) e, se ainda assim faltar
   espaço, corta com reticências em vez de empurrar o vizinho. O ícone é o que
   identifica; o nome inteiro está no `aria-label`. */
.barra-celular__rotulo {
  display: block;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: min(var(--txt-xs), 3.1vw);
}
.barra-celular__selo {
  position: absolute;
  top: -6px;
  right: -14px;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: var(--r-full);
  background: var(--acento);
  color: #fff;
  font-size: 11px;
  font-weight: var(--peso-forte);
  line-height: 18px;
  text-align: center;
}
.barra-celular__selo--mencao { background: var(--aviso); }
</style>
