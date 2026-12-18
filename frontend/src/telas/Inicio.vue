<script setup>
/* ============================================================================
   INI_1.1 — Tela inicial
   ----------------------------------------------------------------------------
   É a primeira tela do registro, e por isso o destino de TODO login: a rota
   `/` manda para `sessao.telas[0].rota`. Vale igual para a entrada por senha
   e pela do Google.

   🆕 09/12 — A VARIANTE APROVADA. Dele: *"mockup 'Início — variante: uma
   lista única de pendências' aprovado"*. A tela, de cima para baixo:
     1. cabeçalho: "Início", a data e o canal Atendimento (conectado ou
        "Desconectado — acione Iago");
     2. a barra "Você": avatar com o ponto de status, o status (troca), o
        recado "Como você está hoje?" (139, até trocar) e o play/pausa;
     3. a agenda em faixa: o próximo compromisso em destaque ("em N min",
        "Entrar no Meet") e os seguintes em pílulas que abrem o evento;
     4. a lista única "Para fazer" com os filtros Tudo / Conversas / Menções /
        Agenda -- o único número da tela é o contador do filtro;
     5. só owner: a faixa "Sistema" (canais e fila técnica), numa linha.
   Saíram os cartões numéricos ("O seu dia", desfecho) e o "Como você está
   configurado": a variante aprovada não tem cartão de número. O JSON da rota
   continua trazendo esses campos (a rota é aditiva); a tela é que não os usa.

   🚨 Sem turno ou em pausa, o resto fica esmaecido até o play -- a trava de
   navegação (`estado/jornada.js` + guarda do roteador) é a mesma de antes.
   ============================================================================ */
import { jornada, lerJornada as lerJornadaEstado, iniciarTurno as iniciarTurnoEstado,
         pausar as pausarEstado, voltar as voltarEstado, precisaDoPlay } from '../estado/jornada.js'
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'

import { api } from '../api/cliente.js'
import { sessao } from '../estado/sessao.js'
import AvisoDistribuicao from '../componentes/AvisoDistribuicao.vue'
import AjudaDaTela from '../componentes/AjudaDaTela.vue'
import SeletorEmoji from '../componentes/SeletorEmoji.vue'
import { repetirVisivel } from '../util/visivel.js'

const router = useRouter()
const dados = ref(null)
const agenda = ref(null)
const erro = ref('')
let relogio = null

/* O "agora" da tela: relido a cada carga, para o "em N min" e a espera das
   conversas andarem junto com a releitura de 60 s. */
const agoraMs = ref(Date.now())

const dataDeHoje = computed(() => {
  void agoraMs.value
  return new Date().toLocaleDateString('pt-BR', { weekday: 'long', day: 'numeric', month: 'long' })
})

async function carregar() {
  agoraMs.value = Date.now()
  try {
    dados.value = await api.get('/api/inicio')
    erro.value = ''
    semearEu()
  } catch {
    erro.value = 'Não consegui ler o estado do painel.'
  }
  /* 🚨 A agenda é buscada à parte e NUNCA derruba a tela: é complemento.
     `/api/agenda` é a agenda DE QUEM ESTÁ LOGADO (hoje + 7 dias), do cache
     que a sincronização do login preenche. */
  try {
    agenda.value = await api.get('/api/agenda')
  } catch {
    agenda.value = null
  }
}

/* ── o canal Atendimento, para todo mundo ──────────────────────────────────
   🔵 Dele: *"informar se o canal Atendimento está logado ou deslogado - em
   caso de deslogado informar 'Acione iago'"*. */
const canal = computed(() => dados.value?.canal_atendimento || null)

/* ── a barra "Você": status e recado ──────────────────────────────────────
   🔵 Dele: *"um atalho para ajuste do status uma mensagem de 'como se sente
   hoje?' igual tem no whatsapp e tinha no MSN - mesma regra do whatsapp"*.
   O status usa o MESMO `PUT /api/eu/estado` da Minha Conta, e os estados
   oferecidos vêm do backend (`estados_possiveis`), como lá. */
const ESTADOS = [
  { valor: 'disponivel', rotulo: 'Disponível', cor: 'ok' },
  { valor: 'ausente', rotulo: 'Em pausa', cor: 'aviso' },
  { valor: 'offline', rotulo: 'Fora do expediente', cor: '' },
]
const RECADO_MAX = 139
const perfil = ref(null)
const eu = computed(() => dados.value?.eu || null)
const meuEstado = ref('')
const estadosOferecidos = computed(() => {
  const aceitos = perfil.value?.estados_possiveis
  if (!Array.isArray(aceitos) || !aceitos.length) return ESTADOS
  return ESTADOS.filter((e) => aceitos.includes(e.valor))
})
const estadoAtual = computed(() => ESTADOS.find((e) => e.valor === meuEstado.value) || null)
const menuStatus = ref(false)
const recadoTexto = ref('')
const recadoEditado = ref(false)
/* 🆕 17/12, dele: *"no status, tem botão para emoji tbm"*. O emoji entra no fim
   do texto, respeita o teto e marca o campo como editado (aparece o Salvar). */
const emojiRecado = ref(false)
const botaoEmojiRecado = ref(null)
function porEmojiNoRecado(e) {
  emojiRecado.value = false
  if ((recadoTexto.value + e).length > RECADO_MAX) return
  recadoTexto.value += e
  recadoEditado.value = true
}
const salvandoEu = ref(false)
const erroEu = ref('')

const iniciais = computed(() => {
  const partes = String(sessao.usuario?.nome || '').trim().split(/\s+/).filter(Boolean)
  return ((partes[0]?.[0] || '') + (partes.length > 1 ? partes[partes.length - 1][0] : '')).toUpperCase()
})

/* A foto da Minha conta, como no avatar do menu: vem com o token
   (`pedirBlob`), porque `<img src>` não manda o cabeçalho e voltaria 401.
   Import dinâmico dentro do `try`: os testes duplicam o cliente sem ela. */
const minhaFoto = ref('')
watch(() => [sessao.usuario?.atendenteId, sessao.usuario?.temFoto], async ([id, tem]) => {
  if (minhaFoto.value) URL.revokeObjectURL(minhaFoto.value)
  minhaFoto.value = ''
  if (!id || !tem) return
  try {
    const { pedirBlob } = await import('../api/cliente.js')
    minhaFoto.value = URL.createObjectURL(await pedirBlob(`/api/atendentes/${id}/foto`))
  } catch {
    minhaFoto.value = ''
  }
}, { immediate: true })

/* O recado do servidor só entra no campo enquanto a pessoa não está editando:
   a releitura de 60 s não pode apagar o que ela digita. */
function semearEu() {
  if (!eu.value) return
  if (!salvandoEu.value) meuEstado.value = eu.value.estado || ''
  if (!recadoEditado.value) recadoTexto.value = eu.value.recado?.texto || ''
}

/* ── a JORNADA ─────────────────────────────────────────────────────────────
   Dele: ninguém recebe da fila antes de "Iniciar turno"; a pausa impede
   novas conversas, muda o status para Ausente e dura até o play (sem
   limite). A jornada é a COMPARTILHADA (`estado/jornada.js`), a mesma que a
   guarda do roteador lê. Sem a migração 142 a rota diz `disponivel: false`
   e o play não aparece. */
const mexendoJornada = ref(false)
const travada = computed(() => precisaDoPlay(jornada))

async function lerJornada() {
  await lerJornadaEstado()
}

async function acaoJornada(fazer) {
  erroEu.value = ''
  mexendoJornada.value = true
  try {
    await fazer()
    meuEstado.value = jornada.em_pausa ? 'ausente' : 'disponivel'
  } catch (e) {
    erroEu.value = e?.message || 'Não consegui mudar a jornada.'
  } finally {
    mexendoJornada.value = false
  }
}
const iniciarTurno = () => acaoJornada(iniciarTurnoEstado)
const pausar = () => acaoJornada(pausarEstado)
const voltar = () => acaoJornada(voltarEstado)

/* O botão grande da barra: um só, que muda de papel com o estado. */
const botaoTurno = computed(() => {
  if (!jornada.turno_iniciado) return { rotulo: 'Iniciar turno', acao: iniciarTurno, play: true }
  if (jornada.em_pausa) return { rotulo: 'Voltar da pausa', acao: voltar, play: true }
  return { rotulo: 'Pausa', acao: pausar, play: false }
})

const estadoDaJornada = computed(() => {
  if (!jornada.turno_iniciado) return 'Turno não iniciado'
  if (jornada.em_pausa) return `Em pausa há ${jornada.minutos_em_pausa} min`
  return 'Turno iniciado'
})

const faixaParado = computed(() => {
  if (jornada.em_pausa && jornada.pausa_desde) {
    const h = new Date(jornada.pausa_desde).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
    return `Em pausa desde ${h}. Dê o play para continuar.`
  }
  if (jornada.em_pausa) return 'Em pausa. Dê o play para continuar.'
  return 'Turno não iniciado. Dê o play para continuar.'
})

async function trocarEstado(valor) {
  menuStatus.value = false
  // No Início, "Em pausa" É a Pausa (tira da fila) e sair dela é o "Voltar"
  // -- dois caminhos para o mesmo `ausente`, um que tira da fila e outro que
  // não, confundiriam.
  if (jornada.disponivel && valor === 'ausente') return pausar()
  if (jornada.disponivel && jornada.em_pausa && valor === 'disponivel') return voltar()
  erroEu.value = ''
  salvandoEu.value = true
  try {
    await api.put('/api/eu/estado', { estado: valor })
    meuEstado.value = valor
  } catch (e) {
    erroEu.value = e?.message || 'Não consegui trocar o status.'
  } finally {
    salvandoEu.value = false
  }
}

/* 🔵 09/12, decisão dele: o recado fica *"até ela trocar, igual whatsapp"*.
   Na variante aprovada não há seletor de validade: grava sempre "sempre". */
async function salvarRecado() {
  if (!recadoEditado.value) return
  erroEu.value = ''
  try {
    const r = await api.put('/api/eu/recado', { texto: recadoTexto.value, validade: 'sempre' })
    recadoTexto.value = r?.recado?.texto || ''
    recadoEditado.value = false
  } catch (e) {
    erroEu.value = e?.message || 'Não consegui gravar o recado.'
  }
}

/* ── a AGENDA em faixa ─────────────────────────────────────────────────────
   🔵 Dele: *"agenda deve trazer os itens do meet tbm em resumo para abrir em
   outra aba com clique, como na aba inicial do chrome"*. O próximo
   compromisso (o primeiro que ainda não terminou) vai em destaque; os
   seguintes viram pílulas que abrem o evento no Google Agenda. */
function chaveDoDia(d) {
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`
}
function rotuloDoDia(iso) {
  const d = new Date(iso)
  const hoje = new Date()
  const amanha = new Date(hoje.getFullYear(), hoje.getMonth(), hoje.getDate() + 1)
  if (chaveDoDia(d) === chaveDoDia(hoje)) return 'Hoje'
  if (chaveDoDia(d) === chaveDoDia(amanha)) return 'Amanhã'
  return d.toLocaleDateString('pt-BR', { weekday: 'short', day: '2-digit', month: '2-digit' })
}
function hora(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
}

const eventos = computed(() => (agenda.value?.eventos || []).filter((e) => e.quando))
const proximo = computed(() => eventos.value.find((e) => {
  const fim = e.fim ? new Date(e.fim).getTime() : new Date(e.quando).getTime() + 3600000
  return fim >= agoraMs.value
}) || null)
const seguintes = computed(() => {
  const i = eventos.value.indexOf(proximo.value)
  return i < 0 ? [] : eventos.value.slice(i + 1)
})

/* "EM 25 MIN", "AGORA", "EM 2 H" -- ou o dia, quando não é hoje. */
const quandoProximo = computed(() => {
  const e = proximo.value
  if (!e) return ''
  if (e.dia_inteiro) return rotuloDoDia(e.quando) + ' · dia todo'
  const min = Math.round((new Date(e.quando).getTime() - agoraMs.value) / 60000)
  if (min <= 0) return 'agora'
  if (rotuloDoDia(e.quando) !== 'Hoje') return rotuloDoDia(e.quando)
  if (min < 60) return `em ${min} min`
  return `em ${Math.round(min / 60)} h`
})

function rotuloPilula(e) {
  const dia = rotuloDoDia(e.quando)
  const h = e.dia_inteiro ? 'dia todo' : hora(e.quando)
  return dia === 'Hoje' ? h : `${dia} ${h}`
}

/* ── a lista "Para fazer" ──────────────────────────────────────────────────
   Três origens, uma lista: minhas conversas aguardando (Abrir), menções no
   chat interno (Responder), agendamentos de hoje (Ver). O servidor manda só
   o que a pessoa pode abrir (`inicio._para_fazer`). */
const FILTROS = ['Tudo', 'Conversas', 'Menções', 'Agenda']
const filtro = ref('Tudo')

const TIPOS_DE_MIDIA = {
  imagem: 'Imagem', audio: 'Áudio', video: 'Vídeo', documento: 'Documento',
  figurinha: 'Figurinha', sticker: 'Figurinha', localizacao: 'Localização', contato: 'Contato',
}

function espera(iso) {
  if (!iso) return ''
  const min = Math.max(0, Math.round((agoraMs.value - new Date(iso).getTime()) / 60000))
  if (min < 1) return 'agora'
  if (min < 60) return `há ${min} min`
  if (min < 1440) return `há ${Math.round(min / 60)} h`
  return `há ${Math.round(min / 1440)} d`
}

const itens = computed(() => {
  const pf = dados.value?.para_fazer || {}
  const conversas = (pf.conversas || []).map((c) => ({
    chave: `c${c.id}`, grupo: 'Conversas', sigla: c.tipo === 'grupo' ? 'GR' : 'WA',
    tipo: c.tipo === 'grupo' ? 'Grupo aguardando' : 'Conversa aguardando',
    titulo: c.titulo || 'Sem nome',
    detalhe: c.detalhe || TIPOS_DE_MIDIA[c.detalhe_tipo] || '',
    quando: espera(c.desde),
    atrasada: c.desde && agoraMs.value - new Date(c.desde).getTime() >= 30 * 60000,
    acao: 'Abrir', primaria: true, ir: () => router.push(`/atendimento/${c.id}`),
  }))
  const mencoes = (pf.mencoes || []).map((m) => ({
    chave: `m${m.sala_id}`, grupo: 'Menções', sigla: '@',
    tipo: m.sala_tipo === 'direta' || !m.sala_nome ? 'Menção' : `Menção · ${m.sala_nome}`,
    titulo: m.autor || '', detalhe: m.detalhe || '', quando: espera(m.desde),
    acao: 'Responder', primaria: false, ir: () => router.push(`/chat?sala=${m.sala_id}`),
  }))
  const agendamentos = (pf.agendamentos || []).map((a) => {
    const partes = []
    if (a.veiculos) partes.push(`${a.veiculos} ${a.veiculos === 1 ? 'veículo' : 'veículos'}`)
    if (a.tecnico_nome) partes.push(`técnico ${a.tecnico_nome}`)
    return {
      chave: `a${a.id}`, grupo: 'Agenda', sigla: hora(a.inicio),
      confirmado: a.estado === 'confirmado',
      tipo: a.estado === 'confirmado' ? 'Agendamento de hoje · confirmado'
        : 'Agendamento de hoje · aguardando confirmação',
      titulo: a.cliente_nome || 'Sem cliente', detalhe: partes.join(' · '), quando: 'hoje',
      acao: 'Ver', primaria: false, ir: () => router.push('/agendamentos'),
    }
  })
  return [...conversas, ...mencoes, ...agendamentos]
})

const contagem = computed(() => {
  const n = { Conversas: 0, 'Menções': 0, Agenda: 0 }
  for (const i of itens.value) n[i.grupo] += 1
  return n
})
const itensVisiveis = computed(() =>
  filtro.value === 'Tudo' ? itens.value : itens.value.filter((i) => i.grupo === filtro.value))

function rotuloFiltro(f) {
  return f === 'Tudo' ? 'Tudo' : `${f} ${contagem.value[f]}`
}

function quandoCanal(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
}

function fecharMenuStatus(ev) {
  if (!ev.target.closest?.('.inicio__status')) menuStatus.value = false
}

onMounted(async () => {
  document.addEventListener('click', fecharMenuStatus)
  carregar()
  try {
    perfil.value = await api.get('/api/eu/perfil')
  } catch {
    perfil.value = null
  }
  // 60s: a tela fica aberta o dia inteiro e precisa parecer viva, mas não é
  // a caixa de entrada. Aba oculta não consulta (ver `util/visivel.js`).
  lerJornada()
  relogio = repetirVisivel(() => { carregar(); lerJornada() }, 60000)
})
onUnmounted(() => {
  document.removeEventListener('click', fecharMenuStatus)
  if (relogio) relogio()
  if (minhaFoto.value) URL.revokeObjectURL(minhaFoto.value)
})
</script>

<template>
  <div class="tela inicio">
    <header class="tela__cabecalho inicio__cabecalho">
      <div class="inicio__titulo-linha">
        <h1 class="tela__titulo">Início</h1>
        <span class="apagado inicio__data">{{ dataDeHoje }}</span>
        <AjudaDaTela>
          O que espera <b>você</b> agora: as suas conversas em que o cliente
          escreveu por último, as menções no chat interno que você ainda não
          leu e os agendamentos de hoje. Os filtros mostram quantos há de
          cada. O turno começa sozinho no seu primeiro login do dia. Em
          pausa, você não recebe conversa da fila e o painel só abre esta
          tela até o play.
        </AjudaDaTela>
      </div>
      <!-- O canal Atendimento, para todo mundo (dele). -->
      <p v-if="canal" class="inicio__canal-atendimento"
         :class="canal.conectado ? 'inicio__canal-atendimento--ok' : 'inicio__canal-atendimento--fora'">
        <span class="inicio__ponto" :class="canal.conectado ? 'inicio__ponto--ok' : 'inicio__ponto--erro'"
              aria-hidden="true"></span>
        <span v-if="canal.conectado">Canal Atendimento conectado</span>
        <span v-else>Canal Atendimento: <strong>Desconectado — acione Iago</strong></span>
      </p>
    </header>

    <AvisoDistribuicao />

    <!-- 🚨 SEM VÍNCULO DE ATENDIMENTO, A TELA PARA AQUI. A conta entra no
         painel, mas não tem linha em `atendente` com e-mail -- e sem isso
         tudo que a pessoa escrever é gravado com autor NULL. -->
    <div v-if="sessao.usuario && !sessao.usuario.vinculoAtendimento" class="vazio">
      <i class="bi bi-person-slash vazio__icone" aria-hidden="true"></i>
      <p class="vazio__titulo">Não possui vínculo de atendimento</p>
      <p>Procure o administrador do sistema.</p>
      <p class="apagado pequeno">
        Sua conta entra no painel, mas não está ligada a um atendente com
        e-mail — então nada do que você escrever teria autor registrado.
      </p>
    </div>

    <template v-else>
      <p v-if="erro" class="aviso aviso--erro">{{ erro }}</p>
      <p v-else-if="!dados" class="apagado">carregando…</p>

      <template v-else>
        <!-- ═══ a barra "Você" ═══════════════════════════════════════════ -->
        <section v-if="eu" class="cartao inicio__eu" aria-label="Você">
          <span class="inicio__avatar" aria-hidden="true">
            <img v-if="minhaFoto" :src="minhaFoto" alt="" class="inicio__avatar-foto" />
            <template v-else>{{ iniciais }}</template>
            <span class="inicio__avatar-ponto"
                  :class="`inicio__avatar-ponto--${estadoAtual?.cor || 'nenhum'}`"></span>
          </span>
          <div class="inicio__eu-meio">
            <div class="inicio__eu-nome">
              <strong>{{ sessao.usuario?.nome || '' }}</strong>
              <div class="inicio__status">
                <button type="button" class="inicio__status-botao" aria-haspopup="true"
                        :aria-expanded="menuStatus" aria-label="Trocar status"
                        :disabled="salvandoEu" @click="menuStatus = !menuStatus">
                  {{ estadoAtual?.rotulo || 'Status' }}
                  <i class="bi bi-chevron-down" aria-hidden="true"></i>
                </button>
                <div v-show="menuStatus" class="inicio__status-menu" role="group" aria-label="Seu status">
                  <button v-for="e in estadosOferecidos" :key="e.valor" type="button"
                          class="inicio__status-opcao"
                          :class="{ 'inicio__status-opcao--atual': meuEstado === e.valor }"
                          :aria-pressed="meuEstado === e.valor"
                          @click="trocarEstado(e.valor)">{{ e.rotulo }}</button>
                </div>
              </div>
            </div>
            <div class="inicio__eu-recado">
              <input
                v-model="recadoTexto"
                class="inicio__recado"
                type="text"
                :maxlength="RECADO_MAX"
                placeholder="Como você está hoje?"
                aria-label="Como você está hoje?"
                @input="recadoEditado = true"
                @keydown.enter.prevent="salvarRecado"
              />
              <button ref="botaoEmojiRecado" type="button" class="botao botao--contorno botao--icone"
                      title="Emoji" aria-label="Emoji no status" :aria-expanded="emojiRecado"
                      @click.prevent="emojiRecado = !emojiRecado">
                <i class="bi bi-emoji-smile" aria-hidden="true"></i>
              </button>
              <SeletorEmoji v-if="emojiRecado" :ancora="botaoEmojiRecado" @escolher="porEmojiNoRecado" />
              <span class="apagado pequeno inicio__recado-conta">{{ recadoTexto.length }}/{{ RECADO_MAX }}</span>
              <button v-if="recadoEditado" type="button"
                      class="botao botao--pequeno inicio__recado-salvar" @click="salvarRecado">Salvar</button>
            </div>
          </div>
          <!-- O play/pausa. Sem a migração 142 (`disponivel: false`) não aparece. -->
          <div v-if="jornada && jornada.disponivel" class="inicio__jornada">
            <button type="button" class="inicio__turno"
                    :class="botaoTurno.play ? 'inicio__turno--play' : 'inicio__turno--pausa'"
                    :disabled="mexendoJornada" @click="botaoTurno.acao">
              <i class="bi" :class="botaoTurno.play ? 'bi-play-fill' : 'bi-pause'" aria-hidden="true"></i>
              {{ botaoTurno.rotulo }}
            </button>
            <span class="apagado pequeno inicio__jornada-estado">{{ estadoDaJornada }}</span>
          </div>
          <p v-if="erroEu" class="aviso aviso--erro pequeno inicio__eu-erro">{{ erroEu }}</p>
        </section>

        <!-- Dele: sem o play não se troca de aba. -->
        <p v-if="travada" class="aviso aviso--atencao inicio__play" role="status">{{ faixaParado }}</p>

        <div class="inicio__resto" :class="{ 'inicio__resto--esmaecido': travada }">
          <!-- ═══ a agenda em faixa ═══════════════════════════════════════ -->
          <section v-if="agenda" class="cartao inicio__agenda-cartao" aria-label="Agenda">
            <h2 class="sr-only">Agenda</h2>
            <template v-if="agenda.estado === 'nao_conectada'">
              <p class="apagado pequeno inicio__agenda-vazia">
                <i class="bi bi-calendar3" aria-hidden="true"></i> Agenda do Google não conectada
              </p>
              <a v-if="agenda.conectar_url" :href="agenda.conectar_url" class="botao botao--pequeno">Conectar</a>
            </template>
            <template v-else>
              <p v-if="agenda.erro" class="aviso aviso--atencao pequeno inicio__agenda-erro">
                {{ agenda.erro }}
                <a v-if="agenda.conectar_url" :href="agenda.conectar_url">Reconectar</a>
              </p>
              <p v-if="!proximo" class="apagado pequeno inicio__agenda-vazia">
                <i class="bi bi-calendar3" aria-hidden="true"></i> Nenhum compromisso nos próximos 7 dias
              </p>
              <ul v-else class="inicio__agenda">
                <li class="inicio__agenda-item inicio__agenda-item--proximo">
                  <div class="inicio__agenda-quando">
                    <span class="inicio__agenda-em">{{ quandoProximo }}</span>
                    <strong class="inicio__agenda-hora">{{ proximo.dia_inteiro ? 'dia todo' : hora(proximo.quando) }}</strong>
                  </div>
                  <div class="inicio__agenda-texto">
                    <a v-if="proximo.url" :href="proximo.url" target="_blank" rel="noopener noreferrer"
                       class="inicio__evento"><strong>{{ proximo.titulo }}</strong></a>
                    <strong v-else>{{ proximo.titulo }}</strong>
                    <span class="apagado pequeno">
                      {{ rotuloDoDia(proximo.quando) }}<template v-if="proximo.fim && !proximo.dia_inteiro">, até {{ hora(proximo.fim) }}</template>
                      <template v-if="proximo.local"> · {{ proximo.local }}</template>
                      · Google Agenda
                    </span>
                  </div>
                  <a v-if="proximo.link" :href="proximo.link" target="_blank" rel="noopener noreferrer"
                     class="botao botao--primario inicio__meet">
                    <i class="bi bi-camera-video" aria-hidden="true"></i> Entrar no Meet
                  </a>
                </li>
                <li v-for="(e, i) in seguintes" :key="i" class="inicio__agenda-item inicio__agenda-pilula">
                  <a v-if="e.url" :href="e.url" target="_blank" rel="noopener noreferrer" class="inicio__evento">
                    <strong>{{ rotuloPilula(e) }}</strong> {{ e.titulo }}
                  </a>
                  <span v-else><strong>{{ rotuloPilula(e) }}</strong> {{ e.titulo }}</span>
                  <span v-if="e.local" class="apagado">· {{ e.local }}</span>
                  <a v-if="e.link" :href="e.link" target="_blank" rel="noopener noreferrer"
                     class="inicio__meet inicio__meet--pilula" :aria-label="`Entrar no Meet: ${e.titulo}`">
                    <i class="bi bi-camera-video" aria-hidden="true"></i> Meet
                  </a>
                </li>
              </ul>
            </template>
          </section>

          <!-- ═══ a lista única "Para fazer" ══════════════════════════════ -->
          <section class="inicio__para-fazer" aria-label="Para fazer">
            <div class="inicio__filtros">
              <h2 class="inicio__subtitulo">Para fazer</h2>
              <button v-for="f in FILTROS" :key="f" type="button" class="inicio__filtro"
                      :class="{ 'inicio__filtro--ativo': filtro === f }"
                      :aria-pressed="filtro === f" @click="filtro = f">{{ rotuloFiltro(f) }}</button>
            </div>
            <div class="cartao inicio__lista">
              <p v-if="!itensVisiveis.length" class="apagado pequeno inicio__lista-vazia">Nada esperando por você.</p>
              <div v-for="i in itensVisiveis" :key="i.chave" class="inicio__item"
                   :class="`inicio__item--${i.grupo === 'Conversas' ? 'conversa' : i.grupo === 'Menções' ? 'mencao' : 'agenda'}`">
                <span class="inicio__marca"
                      :class="{ 'inicio__marca--confirmado': i.confirmado }" aria-hidden="true">{{ i.sigla }}</span>
                <div class="inicio__item-texto">
                  <span class="inicio__item-tipo">{{ i.tipo }}</span>
                  <strong class="inicio__item-titulo">{{ i.titulo }}</strong>
                  <span v-if="i.detalhe" class="inicio__item-detalhe">{{ i.detalhe }}</span>
                </div>
                <span class="inicio__item-quando" :class="{ 'inicio__item-quando--atrasada': i.atrasada }">{{ i.quando }}</span>
                <button type="button" class="botao botao--pequeno inicio__item-acao"
                        :class="i.primaria ? 'botao--primario' : 'botao--contorno'" @click="i.ir()">{{ i.acao }}</button>
              </div>
            </div>
          </section>

          <!-- ═══ só owner: a faixa "Sistema" ═════════════════════════════
               🚨 A TRAVA É NO SERVIDOR: `canais` e `saude` só existem no JSON
               quando quem pede é owner; o `v-if` é a segunda camada. -->
          <footer v-if="dados.owner && (dados.canais || dados.saude)" class="inicio__sistema">
            <strong>Sistema</strong>
            <span v-for="c in dados.canais || []" :key="c.id" class="inicio__sistema-item">
              <span class="inicio__ponto"
                    :class="c.estado === 'conectado' ? 'inicio__ponto--ok' : 'inicio__ponto--erro'"
                    aria-hidden="true"></span>
              {{ c.nome }} {{ c.estado || 'sem registro' }}<template v-if="c.desde"> desde {{ quandoCanal(c.desde) }}</template>
            </span>
            <span v-if="dados.saude" class="inicio__sistema-item">
              <span class="inicio__ponto"
                    :class="dados.saude.pendentes || dados.saude.com_erro ? 'inicio__ponto--erro' : 'inicio__ponto--ok'"
                    aria-hidden="true"></span>
              fila técnica: {{ dados.saude.pendentes }} pendente(s), {{ dados.saude.com_erro }} com erro
            </span>
          </footer>
        </div>
      </template>
    </template>
  </div>
</template>

<style scoped>
.inicio__cabecalho { flex-wrap: wrap; gap: var(--e-3); align-items: center; }
.inicio__titulo-linha { display: flex; align-items: center; flex-wrap: wrap; gap: var(--e-3); }
.inicio__titulo-linha .tela__titulo { margin: 0; }
.inicio__data { font-size: var(--txt-sm); }

/* O canal Atendimento: pílula à direita do cabeçalho. */
.inicio__canal-atendimento {
  display: inline-flex; align-items: center; gap: var(--e-2);
  margin: 0 0 0 auto; padding: var(--e-1) var(--e-3);
  border-radius: var(--r-full); font-size: var(--txt-sm);
  border: var(--borda-fina) solid transparent;
}
.inicio__canal-atendimento--ok { background: var(--ok-suave); color: var(--ok-texto); border-color: var(--ok-borda); }
.inicio__canal-atendimento--fora { background: var(--erro-suave); color: var(--erro); border-color: var(--erro); }

.inicio__ponto { width: 8px; height: 8px; border-radius: var(--r-full); flex: none; display: inline-block; }
.inicio__ponto--ok { background: var(--ok); }
.inicio__ponto--erro { background: var(--erro); }

/* ── a barra "Você" ─────────────────────────────────────────────────────── */
.inicio__eu {
  display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-3);
  padding: var(--e-4); margin-bottom: var(--e-3);
}
.inicio__avatar {
  position: relative; flex: none;
  width: 52px; height: 52px; border-radius: var(--r-full);
  display: inline-flex; align-items: center; justify-content: center;
  background: var(--acento-suave); color: var(--acento);
  font-weight: var(--peso-forte); font-size: var(--txt-md);
}
.inicio__avatar-foto { width: 100%; height: 100%; border-radius: var(--r-full); object-fit: cover; }
.inicio__avatar-ponto {
  position: absolute; right: 0; bottom: 0;
  width: 14px; height: 14px; border-radius: var(--r-full);
  border: 2px solid var(--superficie); background: var(--texto-apagado);
}
.inicio__avatar-ponto--ok { background: var(--ok); }
.inicio__avatar-ponto--aviso { background: var(--aviso); }

.inicio__eu-meio { display: flex; flex-direction: column; gap: var(--e-1); flex: 1 1 360px; min-width: 0; }
.inicio__eu-nome { display: flex; align-items: center; flex-wrap: wrap; gap: var(--e-2); font-size: var(--txt-md); }

.inicio__status { position: relative; }
.inicio__status-botao {
  display: inline-flex; align-items: center; gap: var(--e-1);
  height: 32px; padding: 0 var(--e-3);
  border: var(--borda-fina) solid var(--borda); border-radius: var(--r-full);
  background: var(--superficie); color: var(--texto);
  font-family: var(--fonte); font-size: var(--txt-sm); cursor: pointer;
}
.inicio__status-botao:focus-visible { outline: none; box-shadow: var(--foco); }
.inicio__status-menu {
  position: absolute; z-index: 5; top: calc(100% + 4px); left: 0;
  display: flex; flex-direction: column; min-width: 190px; padding: var(--e-1);
  background: var(--superficie); border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md); box-shadow: var(--sombra-2);
}
.inicio__status-opcao {
  text-align: left; padding: var(--e-2) var(--e-3); border: 0; border-radius: var(--r-sm);
  background: transparent; color: var(--texto); font-family: var(--fonte); font-size: var(--txt-sm); cursor: pointer;
}
.inicio__status-opcao:hover { background: var(--superficie-2); }
.inicio__status-opcao--atual { font-weight: var(--peso-forte); color: var(--acento); }

.inicio__eu-recado { display: flex; align-items: center; gap: var(--e-2); }
.inicio__recado {
  flex: 1 1 auto; min-width: 0; height: 36px; padding: 0 2px;
  border: 0; border-bottom: var(--borda-fina) solid var(--borda);
  background: transparent; color: var(--texto);
  font-family: var(--fonte); font-size: var(--txt-sm);
}
.inicio__recado:focus { outline: none; border-bottom-color: var(--acento); }
.inicio__recado-conta { font-variant-numeric: tabular-nums; min-width: 52px; text-align: right; }
.inicio__recado-salvar { flex: none; }

.inicio__jornada { display: flex; flex-direction: column; align-items: center; gap: var(--e-1); flex: none; }
.inicio__turno {
  display: inline-flex; align-items: center; gap: var(--e-2);
  height: 48px; padding: 0 var(--e-5, 20px); border-radius: var(--r-full);
  font-family: var(--fonte); font-size: var(--txt-md); font-weight: var(--peso-forte); cursor: pointer;
}
.inicio__turno--play { border: 0; background: var(--acento); color: var(--superficie); }
.inicio__turno--pausa { border: var(--borda-fina) solid var(--borda); background: var(--superficie); color: var(--texto); }
.inicio__turno:focus-visible { outline: none; box-shadow: var(--foco); }
.inicio__turno:disabled { opacity: .6; cursor: default; }
.inicio__eu-erro { flex-basis: 100%; margin: 0; }
.inicio__jornada-estado { white-space: nowrap; }

.inicio__play { margin: 0 0 var(--e-3); font-weight: var(--peso-forte); }

/* Sem turno ou em pausa: o resto esmaecido até o play. */
.inicio__resto { display: flex; flex-direction: column; gap: var(--e-3); }
.inicio__resto--esmaecido { opacity: .45; }

/* ── a agenda em faixa ──────────────────────────────────────────────────── */
.inicio__agenda-cartao { padding: var(--e-4); }
.inicio__agenda-vazia { margin: 0; display: flex; align-items: center; gap: var(--e-2); }
.inicio__agenda-erro { margin: 0 0 var(--e-2); }
.inicio__agenda { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: var(--e-2); }
.inicio__agenda-item { min-width: 0; }
.inicio__agenda-item--proximo {
  flex-basis: 100%; display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-4);
  padding-bottom: var(--e-3); border-bottom: var(--borda-fina) solid var(--borda);
}
.inicio__agenda-quando { display: flex; flex-direction: column; gap: 2px; width: 96px; flex: none; }
.inicio__agenda-em {
  font-size: var(--txt-xs); font-weight: var(--peso-forte); color: var(--acento);
  text-transform: uppercase; letter-spacing: .03em;
}
.inicio__agenda-hora { font-size: var(--txt-xl); font-variant-numeric: tabular-nums; }
.inicio__agenda-texto { display: flex; flex-direction: column; gap: 2px; flex: 1 1 240px; min-width: 0; }
.inicio__evento { color: inherit; text-decoration: none; }
.inicio__evento:hover { text-decoration: underline; }
.inicio__meet { flex: none; display: inline-flex; align-items: center; gap: var(--e-2); }
.inicio__agenda-pilula {
  display: inline-flex; align-items: center; gap: var(--e-2);
  min-height: 36px; padding: 0 var(--e-3);
  border: var(--borda-fina) solid var(--borda); border-radius: var(--r-full);
  font-size: var(--txt-sm);
}
.inicio__meet--pilula { color: var(--acento); text-decoration: none; font-size: var(--txt-xs); }

/* ── a lista "Para fazer" ───────────────────────────────────────────────── */
.inicio__para-fazer { display: flex; flex-direction: column; gap: var(--e-2); }
.inicio__filtros { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); }
.inicio__subtitulo { margin: 0 var(--e-2) 0 0; font-size: var(--txt-md); font-weight: var(--peso-forte); }
.inicio__filtro {
  height: 34px; padding: 0 var(--e-3); border-radius: var(--r-full);
  border: var(--borda-fina) solid var(--borda); background: var(--superficie); color: var(--texto);
  font-family: var(--fonte); font-size: var(--txt-sm); cursor: pointer;
}
.inicio__filtro--ativo {
  border-color: var(--acento); background: var(--acento-suave); color: var(--acento);
  font-weight: var(--peso-forte);
}
.inicio__filtro:focus-visible { outline: none; box-shadow: var(--foco); }

.inicio__lista { padding: 0; overflow: hidden; }
.inicio__lista-vazia { margin: 0; padding: var(--e-4); }
.inicio__item {
  display: flex; align-items: center; gap: var(--e-3);
  padding: var(--e-3) var(--e-4); border-bottom: var(--borda-fina) solid var(--borda);
}
.inicio__item:last-child { border-bottom: 0; }
.inicio__marca {
  width: 40px; height: 40px; border-radius: var(--r-md); flex: none;
  display: inline-flex; align-items: center; justify-content: center;
  font-size: var(--txt-xs); font-weight: var(--peso-forte);
  background: var(--acento-suave); color: var(--acento);
}
.inicio__item--mencao .inicio__marca { background: var(--superficie-2); color: var(--texto); }
.inicio__item--agenda .inicio__marca { background: var(--aviso-suave); color: var(--aviso); }
.inicio__item--agenda .inicio__marca--confirmado { background: var(--ok-suave); color: var(--ok-texto); }
.inicio__item-texto { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }
.inicio__item-tipo { font-size: var(--txt-xs); color: var(--texto-fraco); }
.inicio__item-titulo { font-size: var(--txt-sm); }
.inicio__item-detalhe {
  font-size: var(--txt-sm); color: var(--texto-fraco);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.inicio__item-quando { font-size: var(--txt-xs); color: var(--texto-fraco); white-space: nowrap; }
/* Espera de 30 min ou mais em vermelho (proposta aprovada junto da variante). */
.inicio__item-quando--atrasada { color: var(--erro); font-weight: var(--peso-forte); }
.inicio__item-acao { flex: none; }

/* ── só owner: a faixa "Sistema" ────────────────────────────────────────── */
.inicio__sistema {
  display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-4);
  padding: var(--e-1) 2px; font-size: var(--txt-sm); color: var(--texto-fraco);
}
.inicio__sistema strong { color: var(--texto); }
.inicio__sistema-item { display: inline-flex; align-items: center; gap: var(--e-2); }

.sr-only {
  position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap;
}
</style>
