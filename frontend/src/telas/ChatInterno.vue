<script setup>
/* ============================================================================
   ATD_6.1 — Chat interno, entre atendentes
   ----------------------------------------------------------------------------
   🚨 NADA DAQUI SAI PARA O CLIENTE. É outro módulo, outras tabelas, e o
   serviço nem conhece o `evolution`. A cor e o rótulo dizem isso o tempo todo:
   quem se confunde manda para a pessoa errada.

   ⚠️ NÃO SUBSTITUI A NOTA INTERNA. A nota responde "falar sobre ESTA
   conversa" e vive dentro dela; isto responde "falar sobre qualquer coisa".
   ============================================================================ */
import { ref, reactive, computed, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api, pedirBlob, ErroDeApi } from '../api/cliente.js'
import { corDaInicial, iniciais } from '../util/avatar.js'
import { fotoDe, abrirFoto } from '../util/fotos.js'
import { partesDoTexto } from '../util/mencao.js'
import { marcar } from '../util/destaque.js'
import { reagirOtimista, acertosForaDaTela } from '../util/reacao_chat.js'
import { repetirVisivel } from '../util/visivel.js'
import { mesclarPorId } from '../util/mesclar.js'
import { corDoEstado, rotuloDoEstado, tempoNoEstado } from '../util/estado.js'
import BotaoMensagensRapidas from '../componentes/BotaoMensagensRapidas.vue'
// 🔵 27/11, ele: *"talvez um botao de acao no chat interno? para forms
// internos igual no chat com clientes"*. 🚨 Componente NOVO, e nao uma
// mudanca no `BotaoFormulario.vue` da Caixa: aquele depende de
// `conversaId` e das rotas de conversa, e o chat interno tem SALA.
import BotaoFormularioInterno from '../componentes/BotaoFormularioInterno.vue'
import SeletorEmoji from '../componentes/SeletorEmoji.vue'
import ColecaoDeFigurinhas from '../componentes/ColecaoDeFigurinhas.vue'
import TemaDesenho from '../componentes/TemaDesenho.vue'
import { sessao } from '../estado/sessao.js'
import { TEMAS, temaValido, estiloDoTema, lerWink, semPrefixoWink, cenaDoWink,
         winksMudos, silenciarWinks } from '../util/tema.js'
import HubAnexos from '../componentes/HubAnexos.vue'
import AjudaDaTela from '../componentes/AjudaDaTela.vue'

const salas = ref([])

/* 🆕 09/12: a foto do colega vem COM o token (`pedirBlob` → object URL).
   🆕 18/12, dele: *"alterou, muda tudo"* -- a foto agora vem de `util/fotos.js`: o colega
   que troca a foto aparece com a nova aqui em até 60 s, sem F5; quem tira volta às iniciais. */
const contatos = ref([])
const sala = ref(null)
/* 🆕 09/12: o recado "Como você está hoje?" do colega da conversa direta --
   do item da lista quando a sala veio dela, senão dos membros. */
const recadoDoOutro = computed(() => {
  if (!sala.value || sala.value.tipo !== 'direta') return null
  return sala.value.com_recado
    || (membros.value || []).find((m) => !m.sou_eu)?.recado
    || null
})
/* 🆕 17/12, dele: a frase de "como se sente hoje" aparece dentro do chat
   aberto e *"fica passando em movimento, para quando for maior do que a
   dimensão do campo, mas não altere a dimensão, somente o sentimento"*. O
   campo mantém a largura; só o texto corre, e só quando não cabe. */
/* 🆕 17/12 (tarde), dele: *"o efeito de carrossel no status, tbm na conversa
   fechada na lista de chats"*. Na lista são várias frases, então a medida é
   uma diretiva (`v-corre`): cada item mede a si mesmo ao nascer e ao mudar. */
function medirCorre(el) {
  const texto = el.firstElementChild
  const sobra = texto ? texto.scrollWidth - el.clientWidth : 0
  const corre = sobra > 2
  el.classList.toggle('ci__recado--corre', corre)
  if (corre) {
    el.style.setProperty('--ci-sobra', sobra + 'px')
    el.style.setProperty('--ci-tempo', Math.max(6, Math.round(sobra / 20)) + 's')
  }
}
const vCorre = { mounted: medirCorre, updated: medirCorre }
const recadoCab = ref(null)
const recadoSobra = ref(0)
const recadoTempo = computed(() => Math.max(6, Math.round(recadoSobra.value / 20)))
function medirRecado() {
  const el = recadoCab.value
  const texto = el?.firstElementChild
  const sobra = el && texto ? texto.scrollWidth - el.clientWidth : 0
  recadoSobra.value = sobra > 2 ? sobra : 0
}
watch([recadoDoOutro, () => sala.value?.id], () => nextTick(medirRecado), { flush: 'post' })
if (typeof window !== 'undefined') {
  window.addEventListener('resize', medirRecado)
  onUnmounted(() => window.removeEventListener('resize', medirRecado))
}
const route = useRoute()
const router = useRouter()

/* 🔵 25/09, celular: sem a lista ao lado, o "Voltar" do cabeçalho (ou o do
   aparelho, que tira o `?sala=` da URL) fecha a sala e mostra a lista. */
function fecharSala() {
  sala.value = null
  mensagens.value = []
}
function voltarParaLista() {
  if (route.query.sala) router.push({ path: '/chat' })
  else fecharSala()
}
watch(() => route.query.sala, (s) => {
  if (s && String(sala.value?.id) !== String(s)) abrir(Number(s))
  if (!s && sala.value) fecharSala()
})
const mensagens = ref([])
const texto = ref('')
const carregando = ref(true)
const enviando = ref(false)
const erro = ref('')
const abrindo = ref(false)
const baloes = ref(null)

/* 🆕 10/12, dele: *"as imagens demoram para carregar na conversa interna ...
   o mesmo recurso de ocultar igual do WhatsApp e daí as mais recentes já ficam
   carregadas"*. A REGRA DA CAIXA (`CaixaDeEntrada.vue`, "Carregar N
   anteriores"): a sala abre com as 60 mais recentes e sobe de 200 em 200; só o
   que está na janela busca mídia. 📏 Antes: até 500 mensagens e a mídia de
   TODAS no `abrir` (medido: 39 e 60 pedidos ao abrir as salas 875 e 6786). */
const JANELA_INICIAL = 60
const PASSO_ANTERIORES = 200
const janela = ref(JANELA_INICIAL)
const visiveis = computed(() => mensagens.value.slice(-janela.value))
const ocultas = computed(() => Math.max(0, mensagens.value.length - janela.value))
const carregandoAnteriores = ref(false)

async function carregarAnteriores() {
  const el = baloes.value
  // ⚠️ Guarda a distância até o FIM: as anteriores entram em cima, e a tela
  // tem de continuar mostrando a mesma mensagem, sem pular.
  const doFim = el ? el.scrollHeight - el.scrollTop : 0
  carregandoAnteriores.value = true
  janela.value += PASSO_ANTERIORES
  for (const m of visiveis.value) carregarMidia(m)
  await nextTick()
  if (el) el.scrollTop = el.scrollHeight - doFim
  carregandoAnteriores.value = false
}

/* A citação ou o achado da busca mais antigos que a janela: abre a janela até
   eles, em vez de o clique não achar nada. */
function abrirJanelaAte(id) {
  const idx = mensagens.value.findIndex((m) => m.id === id)
  if (idx < 0) return
  const precisa = mensagens.value.length - idx
  if (precisa <= janela.value) return
  janela.value = precisa
  for (const m of visiveis.value) carregarMidia(m)
}
let timer = null

/* 🔵 25/09: editar (15 min) e apagar (48 h) a própria mensagem, como na Caixa. */
const JANELA_EDITAR_MIN = 15
const JANELA_APAGAR_MIN = 48 * 60
const editando = ref(null)   // { id, texto }
const salvandoEdicao = ref(false)

// Quais mensagens editadas estão com o texto ANTERIOR aberto. Mesmo padrão
// da Caixa: por id, só nesta sessão, sem guardar em lugar nenhum.
const originalAberto = ref(new Set())
function alternarOriginal(id) {
  const s = new Set(originalAberto.value)
  s.has(id) ? s.delete(id) : s.add(id)
  originalAberto.value = s
}

/* 🔵 25/09 (item G): tiques de envio/leitura, igual à Caixa. Só 2 estados --
   não há "entregue" aqui, é tudo local (sem gateway externo). Em grupo, por
   decisão dele, "lida" só quando TODOS os outros membros leram (o backend já
   calcula isso em `m.lida`, agregando o `lido_ate` de todo mundo). */
const TIQUE_CHAT = { enviada: '✓', lida: '✓✓' }

/* ---- responder citando (29/09) --------------------------------------------
   🔵 Pedido dele: "no chat interno também", igual ao gesto da Caixa. Aqui não
   existe `evolution` nem `stanzaId` -- citar é só um FK para outra
   `chat_mensagem` da MESMA sala, conferido no backend (`chat._conferir_citada`).
*/
const citando = ref(null)
function citar(m) {
  citando.value = m
  nextTick(() => campoTexto.value?.focus())
}

/* Clicar na citação dentro do balão rola até a mensagem original e a destaca
   por um instante. Sem paginação aqui (a sala já carrega até 500 mensagens
   de uma vez, ver `abrir`), então basta achar o elemento na tela -- se a
   citação for mais antiga que a janela carregada, o clique não acha nada e
   não faz nada, mesmo silêncio que a Caixa já tem para o caso equivalente. */
const balaoRealcado = ref(null)
async function irParaMensagem(id) {
  if (!id || !baloes.value) return
  abrirJanelaAte(id)
  await nextTick()
  const el = baloes.value.querySelector(`[data-mensagem="${id}"]`)
  if (!el) return
  el.scrollIntoView({ block: 'center', behavior: 'smooth' })
  balaoRealcado.value = id
  setTimeout(() => {
    if (balaoRealcado.value === id) balaoRealcado.value = null
  }, 2000)
}

/* Mesmo destaque, para abrir imagem/vídeo em tela cheia (como na Caixa). */
const emTelaCheia = ref(null)

/* ---- anexo (22/09) --------------------------------------------------------
   🔵 Pedido dele: *"sobre envio de anexos no chat interno, igual no aberto"*,
   com o áudio junto e teto de 25 MB, decididos por ele no mesmo dia.

   🚨 NADA DAQUI SAI PARA O CLIENTE, como o resto desta tela. A rota é
   `/api/chat/salas/{id}/arquivo`, que grava e serve -- o módulo `chat` do
   backend não importa o `evolution`.

   ⚠️ O TETO TAMBÉM MORA AQUI, e não é duplicação preguiçosa: subir 40 MB
   para levar 413 no fim é desperdício do tempo de quem está atendendo. O
   servidor continua sendo quem decide. */
const TETO_ARQUIVO_MB = 25
/* 🔵 25/09: até 10 anexos por envio, texto só na primeira mensagem -- igual
   à Caixa de entrada. */
const TETO_ANEXOS = 10
const arquivos = ref([])   // File[], até TETO_ANEXOS
const enviandoArquivo = ref(false)

/* 🚨 A IMAGEM NÃO PODE IR POR `<img src="/api/...">`: a tag não manda o
   cabeçalho `Authorization` e a rota exige sessão -- armadilha já registrada
   neste projeto. Busca com token, vira object URL, e as URLs são REVOGADAS ao
   sair da tela, senão cada visita vaza um pedaço de memória. */
const midias = reactive({})

const naoLidasTotal = computed(
  () => salas.value.reduce((s, x) => s + (x.nao_lidas || 0), 0),
)

/* ---- a lista, em duas seções (25/08) -------------------------------------
   🚨 PESSOAS E GRUPOS ESTAVAM MISTURADOS numa coluna só, e embaixo dela havia
   uma FILEIRA DE BOTÕES com o nome de cada atendente. Com 5 pessoas já ficava
   estranho; com 15 seria impraticável. Agora são duas seções e uma busca --
   que é como todo canal interno se organiza, e por isso ninguém precisa
   aprender. */
const filtro = ref('')

function _casa(texto) {
  const alvo = filtro.value.trim().toLowerCase()
  if (!alvo) return true
  return (texto || '').toLowerCase().includes(alvo)
}

const pessoas = computed(
  () => salas.value.filter((s) => s.tipo === 'direta' && _casa(s.com)),
)
const grupos = computed(
  () => salas.value.filter((s) => s.tipo === 'grupo' && _casa(s.nome)),
)

/* Quem ainda não tem conversa aberta comigo: entra na busca, não numa fileira
   permanente de botões. */
const semConversa = computed(() => {
  const jaTem = new Set(salas.value.filter((s) => s.tipo === 'direta')
                                   .map((s) => s.com))
  return contatos.value.filter((c) => !jaTem.has(c.nome) && _casa(c.nome))
})

/* 🚨 `atendente.estado` EXISTE DESDE A MIGRAÇÃO 001 E NENHUMA TELA O USAVA.
   Num canal interno é ele que responde a pergunta que se faz ANTES de
   escrever: adianta chamar agora? A régua (cores e rótulos) mora em
   `util/estado.js` desde 23/09 -- a Caixa de entrada usa a mesma. */

/* ---- separador de dia ----------------------------------------------------
   Sem ele o fio é um bloco só, e "14:32" não diz se foi hoje ou em julho. */
function _diaDe(iso) {
  return iso ? new Date(iso).toDateString() : ''
}

function comecaODia(m, i) {
  if (i === 0) return true
  return _diaDe(m.criada_em) !== _diaDe(visiveis.value[i - 1].criada_em)
}

function rotuloDoDia(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  const hoje = new Date()
  const ontem = new Date()
  ontem.setDate(hoje.getDate() - 1)
  if (d.toDateString() === hoje.toDateString()) return 'Hoje'
  if (d.toDateString() === ontem.toDateString()) return 'Ontem'
  const mesmoAno = d.getFullYear() === hoje.getFullYear()
  return d.toLocaleDateString('pt-BR', mesmoAno
    ? { day: '2-digit', month: 'long' }
    : { day: '2-digit', month: 'long', year: 'numeric' })
}

/* Mensagens seguidas da mesma pessoa viram um bloco: repetir o nome em cada
   balão é o que dá cara de log de sistema. */
function mesmoAutor(m, i) {
  if (i === 0) return false
  const anterior = visiveis.value[i - 1]
  return anterior.autor === m.autor
    && anterior.minha === m.minha
    && !comecaODia(m, i)
}

/* ---- emoji ---------------------------------------------------------------
   🆕 09/12 (dele: *"verifique de pacotes de emoji maior no chat interno"*):
   a grade própria de 68 emojis saiu para o `SeletorEmoji` (emoji-mart 5.6.0,
   conjunto Google/Noto servido da casa, com busca e categorias), carregado só
   quando abre. O emoji continua sendo caractere de texto no campo. */
const emojiAberto = ref(false)

function porEmoji(e) {
  texto.value = (texto.value || '') + e
}

/* ---- 09/12: Anotações, hub de anexos, emoji sozinho ------------------------
   🔵 Dele: *"possibilidade de ter uma conversa fixa interna chamada
   'Anotações'"* -- atalho FIXO no topo da lista; a sala nasce no servidor no
   primeiro clique (POST), nunca na leitura da lista. */
const hubAberto = ref(false)
const ehNotas = computed(() => !!sala.value && sala.value.tipo === 'anotacoes')
const salaNotas = computed(() => salas.value.find((s) => s.tipo === 'anotacoes') || null)
const previaNotas = computed(() => {
  const n = salaNotas.value
  if (n && n.ultima_mensagem) return n.ultima_mensagem
  return 'Só você vê'
})

async function abrirAnotacoes() {
  try {
    const r = await api.post('/api/chat/anotacoes', {})
    await abrir(r.sala_id)
    sala.value = salas.value.find((s) => s.id === r.sala_id)
      || { id: r.sala_id, tipo: 'anotacoes', nome: r.nome || 'Anotações' }
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não deu para abrir as Anotações.'
  }
}

/* Emoji SOZINHO na mensagem sai grande (como no Teams e no WhatsApp). Só
   texto feito apenas de emoji, até 3-4 deles; dígito e "#" sozinhos não. */
const SO_EMOJI = /^(?:\p{Extended_Pictographic}|\p{Emoji_Modifier}|\p{Emoji_Component}|\u200d|\ufe0f|\s)+$/u
function soEmoji(m) {
  const t = (m.texto || '').trim()
  if (!t || m.midia_id || m.apagada_em) return false
  if (!SO_EMOJI.test(t) || !/\p{Extended_Pictographic}/u.test(t)) return false
  return [...t.replace(/\s/g, '')].length <= 12
}

watch(() => sala.value && sala.value.id, () => { hubAberto.value = false })

function fecharEmojiSeForaDele(evento) {
  if (!emojiAberto.value) return
  if (!evento.target.closest('.emoji')) emojiAberto.value = false
}

async function carregar({ silencioso = false } = {}) {
  if (!silencioso) carregando.value = true
  try {
    const r = await api.get('/api/chat/salas')
    // 🆕 09/12: mescla por id; sem mudança, a lista nem é tocada (ver util/mesclar.js).
    const s = mesclarPorId(salas.value, r.salas || [])
    if (s.mudou) salas.value = s.lista
    contatos.value = r.contatos || []
    erro.value = ''
  } catch (e) {
    if (!silencioso) {
      erro.value = e instanceof ErroDeApi ? e.message : 'Falha ao ler as conversas.'
    }
  } finally {
    carregando.value = false
  }
}

async function abrir(salaId, { silencioso = false, recarregarLista = true } = {}) {
  try {
    // 🆕 17/12: quantas eu ainda não tinha lido, ANTES de a leitura zerar a conta.
    const naoLidasAntes = salas.value.find((s) => s.id === salaId)?.nao_lidas || 0
    const r = await api.get(`/api/chat/salas/${salaId}`)
    // 🆕 10/12: sala NOVA abre de novo com as 60 mais recentes; o laço de 5 s
    // (mesma sala) não mexe na janela que a pessoa abriu.
    if (!sala.value || sala.value.id !== salaId) janela.value = JANELA_INICIAL
    sala.value = salas.value.find((s) => s.id === salaId) || { id: salaId }
    /* 🆕 09/12, "trava ao digitar": o laço de 5 s reatribuía as até 500
       mensagens a cada volta, mesmo sem nada novo, e o Vue redesenhava a sala
       inteira ao lado do campo de digitação. Agora mescla por id: mensagem igual
       continua o MESMO objeto, e sem mudança nenhuma a lista nem é tocada. */
    const m = mesclarPorId(mensagens.value, r.mensagens || [])
    if (m.mudou) mensagens.value = m.lista
    tocarWinksNovos(salaId, r.mensagens || [], naoLidasAntes)
    // ⚠️ Cada anexo é buscado UMA vez: o `carregarMidia` marca "em andamento"
    // antes de ir, então o laço de 5 s não rebaixa o que já está na mão.
    // 🆕 10/12: só a JANELA busca mídia (as ocultas, quando aparecerem).
    for (const m of visiveis.value) carregarMidia(m)
    // 🚨 O `else` NÃO É ENFEITE (22/09). Sem ele, `membros` guardava o último
    // GRUPO aberto para sempre: quem saísse de um grupo para uma conversa de
    // dois e digitasse `@` recebia a lista do grupo -- gente que não está
    // nesta sala e que o backend recusa pelo nome. A régua da tela tem de ser
    // a mesma da rota, que é o que o comentário do `chamaveis` promete.
    if (sala.value.tipo === 'grupo') await carregarMembros(salaId)
    else membros.value = []
    if (!silencioso) {
      mostrandoMembros.value = false
      rolarParaOFim()
      /* 🔵 25/09, celular: a sala aberta vai para a URL (`/chat?sala=11`).
         Da lista para a sala é `push`, para o "voltar" do aparelho trazer a
         lista de volta; entre salas, `replace`. O ciclo de 5 s é silencioso
         e NÃO passa por aqui -- não mexe no histórico. */
      if (String(route.query.sala || '') !== String(salaId)) {
        const destino = { path: '/chat', query: { sala: String(salaId) } }
        if (route.query.sala) router.replace(destino)
        else router.push(destino)
      }
    }
    // Abrir zera o não lido desta sala: o servidor já marcou, a lista precisa
    // refletir sem esperar o próximo ciclo.
    // ⚠️ O CICLO DE 5 s PEDE `recarregarLista: false` (23/09): ele mesmo busca
    // a lista logo depois, e buscar aqui também fazia a lista ir DUAS vezes a
    // cada volta -- 3 requisições por ciclo numa conversa direta, 4 num grupo.
    if (recarregarLista) await carregar({ silencioso: true })
  } catch (e) {
    // 🚨 CICLO DE FUNDO NÃO PINTA ERRO (22/09). O `catch` escrevia na faixa
    // vermelha mesmo no ciclo silencioso: um soluço de rede de um segundo
    // deixava "Falha ao abrir a conversa" na tela de quem não clicou em nada.
    // É o mesmo critério que o `carregar()` aqui em cima já usa -- este foi o
    // que ficou de fora.
    if (!silencioso) {
      erro.value = e instanceof ErroDeApi ? e.message : 'Falha ao abrir a conversa.'
    }
  }
}

/* ---- grupo ---------------------------------------------------------------
   Sala com nome e vários membros. A sala direta continua sendo o caminho de
   "falar com uma pessoa" -- não vira grupo, porque conversa de dois que passa
   a ser de três é outra conversa. */
const criandoGrupo = ref(false)
const nomeGrupo = ref('')
const escolhidos = ref([])
const membros = ref([])
const mostrandoMembros = ref(false)

const ehGrupo = computed(() => sala.value && sala.value.tipo === 'grupo')
const foraDoGrupo = computed(() => {
  if (!ehGrupo.value) return []
  const dentro = new Set(membros.value.map((m) => m.atendente_id))
  return contatos.value.filter((c) => !dentro.has(c.id))
})

async function criarGrupo() {
  const nome = nomeGrupo.value.trim()
  if (!nome || !escolhidos.value.length || abrindo.value) return
  abrindo.value = true
  erro.value = ''
  try {
    const r = await api.post('/api/chat/grupo',
                             { nome, membros: escolhidos.value })
    recado.value = `Grupo "${r.nome}" criado com ${r.membros} pessoas.`
    criandoGrupo.value = false
    nomeGrupo.value = ''
    escolhidos.value = []
    await carregar({ silencioso: true })
    await abrir(r.sala_id)
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui criar.'
  } finally {
    abrindo.value = false
  }
}

async function carregarMembros(salaId) {
  try {
    const r = await api.get(`/api/chat/salas/${salaId}/membros`)
    membros.value = r.membros || []
  } catch {
    membros.value = []
  }
}

async function adicionar(atendenteId) {
  try {
    const r = await api.post(`/api/chat/salas/${sala.value.id}/membros`,
                             { atendente_id: atendenteId })
    recado.value = `${r.nome} entrou no grupo.`
    await carregarMembros(sala.value.id)
    await carregar({ silencioso: true })
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui adicionar.'
  }
}

async function sairDoGrupo() {
  if (!confirm('Sair deste grupo? Ele continua para os outros.')) return
  try {
    await api.post(`/api/chat/salas/${sala.value.id}/sair`)
    recado.value = 'Você saiu do grupo.'
    // A URL sai da sala junto: recarregar a página não pode reabrir o que saiu.
    if (route.query.sala) router.replace({ path: '/chat' })
    fecharSala()
    await carregar()
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui sair.'
  }
}

/* 🚨 "EXCLUIR CONVERSA" TIRA DA MINHA LISTA, e a confirmação diz as duas
   coisas que a pessoa precisa saber antes de clicar: o outro continua com
   tudo, e ela volta se alguém escrever. É o comportamento do WhatsApp, que é
   a referência que ele escolheu para esta tela.

   ⚠️ Apagar de verdade levaria junto o histórico de quem não pediu nada, e
   conversa interna é prova de combinado: quem disse o quê sobre um
   atendimento. */
async function esconderConversa() {
  const quem = sala.value?.com || sala.value?.nome || 'esta conversa'
  const aviso = `Tirar "${quem}" da sua lista?\n\n`
    + 'A conversa continua inteira para a outra pessoa — isto não apaga nada.\n\n'
    + 'Ela volta para a sua lista assim que alguém escrever de novo.'
  if (!confirm(aviso)) return
  try {
    await api.post(`/api/chat/salas/${sala.value.id}/esconder`)
    recado.value = 'Conversa fora da sua lista. Ela volta se alguém escrever.'
    // A URL sai da sala junto: recarregar a página não pode reabrir o que saiu.
    if (route.query.sala) router.replace({ path: '/chat' })
    fecharSala()
    await carregar()
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui esconder.'
  }
}

const recado = ref('')

async function falarCom(atendenteId) {
  if (abrindo.value) return
  abrindo.value = true
  erro.value = ''
  try {
    const r = await api.post('/api/chat/abrir', { atendente_id: atendenteId })
    await carregar({ silencioso: true })
    await abrir(r.sala_id)
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui abrir.'
  } finally {
    abrindo.value = false
  }
}

/* ---- chamar alguém com @ (27/08) -----------------------------------------
   🚨 QUEM RESOLVE O `@` É QUEM ESCREVE, na hora de escolher na lista — não um
   regex lendo o texto depois. Regex teria de adivinhar onde o nome termina
   ("Suporte Erika" tem espaço), casar apelido e desempatar homônimo, e erraria
   em silêncio nos três casos. A tela manda os IDS; o backend confere que cada
   um é membro da sala e recusa dizendo o nome de quem não está.

   ⚠️ O TEXTO NÃO GANHA MARCAÇÃO EMBUTIDA. Guardar `@[12:Erika]` tornaria o
   histórico ilegível fora desta tela — e o texto do chat é lido em log e em
   busca. O que se guarda é o texto como a pessoa escreveu, e a lista à parte. */
const campoTexto = ref(null)

/* 🔵 25/09 (Plano 3): no Chat interno, *"Minhas notas e Formulários"*. Entra
   no cursor; o que já estava escrito fica. */
function inserirNoTexto(trecho) {
  const el = campoTexto.value
  const atual = texto.value || ''
  const ini = el?.selectionStart ?? atual.length
  const fim = el?.selectionEnd ?? atual.length
  texto.value = atual.slice(0, ini) + trecho + atual.slice(fim)
  nextTick(() => {
    el?.focus()
    el?.setSelectionRange(ini + trecho.length, ini + trecho.length)
  })
}
const mencionados = ref([])      // [{id, nome}] já escolhidos
const listaArroba = ref([])      // o que a lista está oferecendo agora
const arrobaEscolhido = ref(0)
let inicioDaArroba = -1          // onde o `@` desta busca começou

/* Só quem está NESTA sala pode ser chamado — a mesma régua do backend, para a
   tela não oferecer o que a rota vai recusar.

   ⚠️ `sou_eu` VEM DO BACKEND, não de comparar ids aqui. Chamar a si mesmo não
   quebra nada (o backend já não conta como não lida), mas aparecer na própria
   lista é ruído. */
const chamaveis = computed(() =>
  (membros.value || []).filter((m) => !m.sou_eu)
    .map((m) => ({ id: m.atendente_id, nome: m.nome })))

function olharArroba(evento) {
  const campo = evento.target
  const ate = campo.value.slice(0, campo.selectionStart)
  const at = ate.lastIndexOf('@')
  // ⚠️ `@` colado em palavra não abre a lista: "email@movisat" não é menção.
  const antes = at > 0 ? ate[at - 1] : ' '
  if (at === -1 || !/\s/.test(antes)) {
    listaArroba.value = []
    return
  }
  const termo = ate.slice(at + 1)
  if (/\s{2,}|\n/.test(termo)) { listaArroba.value = []; return }
  inicioDaArroba = at
  const busca = termo.trim().toLowerCase()
  listaArroba.value = chamaveis.value
    .filter((p) => !mencionados.value.some((m) => m.id === p.id))
    .filter((p) => !busca || p.nome.toLowerCase().includes(busca))
    .slice(0, 8)
  arrobaEscolhido.value = 0
}

/* 🆕 09/12: a seta só é CANCELADA com a lista do `@` aberta. Antes o campo
   declarava `@keydown.down.prevent`/`.up.prevent`, e o `.prevent` cancelava
   a seta SEMPRE -- as setas não andavam nas linhas (relato dele). É a mesma
   regra que a Caixa já seguia. */
function andarNaLista(passo, evento) {
  if (!listaArroba.value.length) return
  evento?.preventDefault()
  const n = listaArroba.value.length
  arrobaEscolhido.value = (arrobaEscolhido.value + passo + n) % n
}

/* Enter escolhe da lista quando ela está aberta; senão envia. Sem isto, quem
   digitasse `@a` e apertasse Enter mandaria a mensagem pela metade. */
function enterNoCampo(evento) {
  if (listaArroba.value.length) {
    evento.preventDefault()
    escolherArroba(listaArroba.value[arrobaEscolhido.value])
    return
  }
  // 🟢 Agora obedece à preferência (22/09). O `.prevent` saiu do template e
  // veio para cá: desligado, Enter tem de QUEBRAR LINHA, e um `prevent` fixo
  // engolia a quebra sem enviar nada -- tecla que não faz nada é pior que
  // tecla que faz outra coisa. É a mesma forma do `enterNoCompositor` da
  // Caixa de entrada.
  if (enterEnvia.value) {
    evento.preventDefault()
    enviar()
  }
}

function escolherArroba(pessoa) {
  if (!pessoa) return
  const campo = campoTexto.value
  const fim = campo ? campo.selectionStart : texto.value.length
  const at = inicioDaArroba
  if (at >= 0) {
    texto.value = texto.value.slice(0, at) + '@' + pessoa.nome + ' '
      + texto.value.slice(fim)
  }
  if (!mencionados.value.some((m) => m.id === pessoa.id)) {
    mencionados.value.push(pessoa)
  }
  listaArroba.value = []
  inicioDaArroba = -1
  nextTick(() => campo && campo.focus())
}

function tirarMencionado(id) {
  mencionados.value = mencionados.value.filter((m) => m.id !== id)
}

/* `partesDoTexto` vem de `util/mencao.js` (23/09): a MESMA função que o
   `mencao.teste.js` testa. Antes o teste defendia uma cópia. */

const FAMILIA = { image: 'imagem', audio: 'audio', video: 'video' }

function tipoDaMidia(m) {
  return FAMILIA[(m.midia_mime || '').split('/')[0]] || 'documento'
}

function tamanhoLegivel(bytes) {
  if (!bytes) return ''
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

async function carregarMidia(m) {
  if (!m.midia_id || midias[m.midia_id] !== undefined) return
  midias[m.midia_id] = ''   // "em andamento": o laço de 5 s não busca de novo
  try {
    const blob = await pedirBlob(`/api/midia/${m.midia_id}/ver`)
    midias[m.midia_id] = URL.createObjectURL(blob)
  } catch {
    // Falhar aqui não derruba a conversa: sobra o botão de baixar e o texto.
    midias[m.midia_id] = null
  }
}

function soltarMidias() {
  for (const [id, url] of Object.entries(midias)) {
    if (url) URL.revokeObjectURL(url)
    delete midias[id]
  }
}

/* 🚨 BAIXAR TAMBÉM PASSA PELO TOKEN. Um `<a href="/api/midia/...">` comum
   não manda o cabeçalho `Authorization` e a rota responde 401 -- a pessoa
   veria "não autorizado" ao clicar em baixar, dentro de uma tela onde ela
   está autenticada. Busca com token e entrega o arquivo por um link
   temporário, que some em seguida. */
async function baixar(m) {
  try {
    const blob = await pedirBlob(`/api/midia/${m.midia_id}`)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = m.midia_nome || 'arquivo'
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  } catch {
    erro.value = 'Não consegui baixar o arquivo.'
  }
}

/* 🚨 O CAMINHO MAIS CURTO PARA MANDAR UM PRINT. Sem isto, quem tira print
   precisa salvar em arquivo, achar a pasta e anexar -- três passos para o que
   o WhatsApp resolve com um. É o mesmo atalho da Caixa de entrada. */
function colar(evento) {
  const itens = Array.from(evento.clipboardData?.items || [])
  const imagem = itens.find((i) => i.type.startsWith('image/'))
  if (!imagem) return          // colar texto continua sendo colar texto
  const arq = imagem.getAsFile()
  if (!arq) return
  if (arquivos.value.length >= TETO_ANEXOS) {
    erro.value = `Já tem ${TETO_ANEXOS} arquivos — o máximo por envio.`
    return
  }
  evento.preventDefault()
  const carimbo = new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-')
  arquivos.value = [...arquivos.value,
    new File([arq], `print-${carimbo}.png`, { type: arq.type })]
}

/* 🔵 25/09: até 10 anexos por envio -- mudança só de frontend, o backend já
   trata cada `POST .../arquivo` como independente. */
/* 🔵 13/11, DELE: *"Arrastar arquivos como Anexo"*. Mesma régua do clipe, em
   uma função só -- duas cópias divergiriam na primeira mudança de teto.
   🚨 SOLTAR NÃO ENVIA: o arquivo entra na prévia, e o envio continua sendo o
   botão. Aqui é chat interno, mas o gesto é o mesmo da conversa com cliente, e
   gesto que envia sozinho num lugar e não no outro é armadilha. */
function aceitarArquivos(novos) {
  erro.value = ''
  const cabem = TETO_ANEXOS - arquivos.value.length
  if (novos.length > cabem) {
    erro.value = cabem > 0
      ? `Dá para mandar no máximo ${TETO_ANEXOS} arquivos por envio — cabem mais ${cabem}.`
      : `Já tem ${TETO_ANEXOS} arquivos — o máximo por envio.`
  }
  const aceitos = []
  for (const f of novos.slice(0, Math.max(cabem, 0))) {
    if (f.size > TETO_ARQUIVO_MB * 1024 * 1024) {
      // 🚨 SEM O NOME DO ARQUIVO: ele não deve aparecer na tela para um
      // arquivo que foi recusado e não entrou.
      erro.value = `O arquivo tem ${(f.size / 1024 / 1024).toFixed(1)} MB e o `
        + `teto é ${TETO_ARQUIVO_MB} MB.`
      continue
    }
    aceitos.push(f)
  }
  arquivos.value = [...arquivos.value, ...aceitos]
}

function escolherArquivo(evento) {
  aceitarArquivos(Array.from(evento.target.files || []))
  evento.target.value = ''
}

/* ⚠️ CONTADO, não ligado/desligado: `dragleave` dispara ao passar de um filho
   para outro dentro da mesma área, e um booleano faria a camada piscar. */
const arrastando = ref(0)

function temArquivoNoArraste(evento) {
  return Array.from(evento.dataTransfer?.types || []).includes('Files')
}

function aoArrastarEntrar(evento) {
  if (!sala.value || !temArquivoNoArraste(evento)) return
  evento.preventDefault()
  arrastando.value += 1
}

function aoArrastarSobre(evento) {
  if (!sala.value || !temArquivoNoArraste(evento)) return
  /* Sem isto o navegador ABRE o arquivo na aba e o chat some da frente. */
  evento.preventDefault()
  if (evento.dataTransfer) evento.dataTransfer.dropEffect = 'copy'
}

function aoArrastarSair() {
  if (arrastando.value > 0) arrastando.value -= 1
}

function aoSoltarArquivos(evento) {
  if (!sala.value) return
  evento.preventDefault()
  arrastando.value = 0
  const soltos = Array.from(evento.dataTransfer?.files || [])
  if (!soltos.length) return
  aceitarArquivos(soltos)
  nextTick(() => campoTexto.value?.focus())
}

function limparArquivo(indice) {
  arquivos.value = arquivos.value.filter((_, i) => i !== indice)
}

function limparArquivos() {
  arquivos.value = []
  const campo = document.getElementById('chat-campo-arquivo')
  if (campo) campo.value = ''
}

/* ⚠️ NÃO passa pelo `api.post`, que serializa JSON. Arquivo vai por
   `FormData`, e aí o navegador monta o `Content-Type` com o boundary sozinho
   -- definir o cabeçalho na mão quebra o upload EM SILÊNCIO, com o servidor
   recebendo corpo vazio. */
async function subirArquivo(blob, nome, legenda, { comMencoes = true } = {}) {
  const dados = new FormData()
  dados.append('arquivo', blob, nome)
  dados.append('legenda', legenda)
  const vivos = comMencoes
    ? mencionados.value.filter((p) => texto.value.includes('@' + p.nome))
    : []
  dados.append('mencionados', vivos.map((p) => p.id).join(','))
  const r = await fetch(`/api/chat/salas/${sala.value.id}/arquivo`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${localStorage.getItem('movizap.token')}` },
    body: dados,
  })
  if (!r.ok) {
    let motivo = 'Não consegui enviar o arquivo.'
    try { motivo = (await r.json()).detail || motivo } catch { /* corpo não-JSON */ }
    throw new Error(motivo)
  }
}

async function enviarArquivo() {
  if (!arquivos.value.length || enviando.value || !sala.value) return
  enviandoArquivo.value = true
  erro.value = ''
  const total = arquivos.value.length
  let enviados = 0
  try {
    // Sequencial, texto só no primeiro -- mesmo padrão da Caixa de entrada.
    for (const arq of arquivos.value) {
      await subirArquivo(arq, arq.name, enviados === 0 ? texto.value.trim() : '')
      enviados++
    }
    texto.value = ''
    mencionados.value = []
    listaArroba.value = []
    limparArquivos()
    await abrir(sala.value.id)
  } catch (e) {
    // 🔵 28/09: se um do meio falhar, PARA e mostra quantos já foram --
    // mesma decisão da Caixa, documentada no plano.
    arquivos.value = arquivos.value.slice(enviados)
    erro.value = (enviados > 0
        ? `${enviados} de ${total} enviados; parei no que falhou: `
        : '') + (e.message || 'Não consegui enviar o arquivo.')
    if (enviados > 0) {
      texto.value = ''
      await abrir(sala.value.id)
    }
  } finally {
    enviandoArquivo.value = false
  }
}

/* 🆕 10/12, dele: *"emojis e figurinhas ... pode compartilhar a mesma base do
   interno"*. A coleção é a MESMA da Caixa (`/api/figurinhas`); a escolhida é
   baixada como o painel já faz para mostrá-la e vai como ARQUIVO pela rota
   que o chat já tem -- nenhuma rota nova, nada sai para o WhatsApp.
   🚨 A figurinha não consome o rascunho: o texto e as menções ficam no campo. */
/* ---- 🆕 17/12: TEMA DE ÉPOCA E WINKS (mockups aprovados por ele) -----------
   Na MINHA tela: a borda e o canto do quadro, o fio do cabeçalho e o Enviar.
   Os COLEGAS veem o enfeite em volta da foto (`sl.com_tema`) e os winks.
   Wink é uma mensagem de texto fixo ("[wink] Natal · Neve") gravada pela rota
   própria (um por minuto por conversa); a tela a mostra como nota e toca a
   cena de 3 s, uma vez, para quem recebe com a conversa aberta. */
const meuTema = computed(() => temaValido(sessao.tema))
const estiloTema = computed(() => estiloDoTema(meuTema.value))
const winksAbertos = ref(false)
const cenaWink = ref(null)
const winksMudo = ref(winksMudos())
let fimDaCena = null
function tocarWink(tema, indice) {
  if (!temaValido(tema)) return
  clearTimeout(fimDaCena)
  cenaWink.value = { tema, indice, pecas: cenaDoWink(tema, indice) }
  fimDaCena = setTimeout(() => { cenaWink.value = null }, 3200)
}
function winkDe(m) {
  return m && !m.apagada_em ? lerWink(m.texto) : null
}
async function enviarWink(indice) {
  if (!sala.value || !meuTema.value) return
  winksAbertos.value = false
  erro.value = ''
  try {
    await api.post(`/api/chat/salas/${sala.value.id}/wink`, { indice })
    tocarWink(meuTema.value, indice)
    await abrir(sala.value.id)
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui enviar o wink.'
  }
}
function alternarMudo() {
  winksMudo.value = !winksMudo.value
  silenciarWinks(winksMudo.value)
}
/* O wink RECEBIDO toca uma vez só. Com a conversa aberta: mensagem com id maior
   que o último visto. 🆕 17/12 (tarde), dele: *"ao receber fora do chat e
   entrar, ele roda mesmo? só rodar o último, se houver mais de 1"* -- ao ENTRAR
   na conversa, toca o ÚLTIMO wink entre as mensagens ainda não lidas (as
   `naoLidas` do item da lista); o que já foi lido não toca de novo. */
const winkVisto = { sala: null, id: 0 }
function tocarWinksNovos(salaId, lista, naoLidas = 0) {
  const maior = lista.reduce((n, m) => Math.max(n, m.id || 0), 0)
  if (winkVisto.sala !== salaId) {
    winkVisto.sala = salaId
    winkVisto.id = maior
    if (naoLidas > 0 && !winksMudo.value) {
      const w = lista.filter((m) => !m.minha).slice(-naoLidas).map(winkDe).filter(Boolean).pop()
      if (w) tocarWink(w.tema, w.indice)
    }
    return
  }
  const novos = lista.filter((m) => (m.id || 0) > winkVisto.id && !m.minha)
  winkVisto.id = Math.max(winkVisto.id, maior)
  if (winksMudo.value) return
  const w = novos.map(winkDe).filter(Boolean).pop()
  if (w) tocarWink(w.tema, w.indice)
}

/* 🆕 17/12, dele: *"diminua só um pouco o tamanho dela no chat interno"* e
   *"quando clica na figurinha para salvar, não tem essa função"*. A figurinha
   viaja como arquivo `figurinha.<ext>` (ver `enviarFigurinha`): é por esse nome
   que a tela a reconhece. Tocar nela abre a tela cheia COM o botão de salvar. */
function ehFigurinha(m) {
  return /^figurinha\./i.test(m?.midia_nome || '')
}
const figurinhaAberta = ref(null)
const salvandoFigurinha = ref(false)
function abrirImagem(m) {
  emTelaCheia.value = midias[m.midia_id]
  figurinhaAberta.value = ehFigurinha(m) ? m : null
}
function fecharCheia() {
  emTelaCheia.value = null
  figurinhaAberta.value = null
}
async function salvarFigurinhaAberta() {
  const m = figurinhaAberta.value
  if (!m || !sala.value || salvandoFigurinha.value) return
  salvandoFigurinha.value = true
  try {
    await api.post(`/api/chat/salas/${sala.value.id}/mensagens/${m.id}/salvar-figurinha`)
    recado.value = 'Figurinha salva na sua coleção.'
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui salvar a figurinha.'
  } finally {
    salvandoFigurinha.value = false
    fecharCheia()
  }
}

/* 🆕 17/12, dele: *"os botões do chat no mobile, podem ficar ocultos tbm, até
   que eu os abra, dando mais espaço de leitura em tela"*. No celular a fileira
   mostra só o "+" e o Enviar; o "+" abre o resto. No computador nada muda. */
const ferramentasAbertas = ref(false)

async function enviarFigurinha(f) {
  if (!sala.value || enviandoArquivo.value) return
  enviandoArquivo.value = true
  erro.value = ''
  try {
    const blob = await pedirBlob(`/api/midia/${f.midia_id}/ver`)
    const ext = (blob.type || '').split('/')[1] || 'webp'
    await subirArquivo(blob, `figurinha.${ext}`, '', { comMencoes: false })
    await abrir(sala.value.id)
  } catch (e) {
    erro.value = e.message || 'Não consegui enviar a figurinha.'
  } finally {
    enviandoArquivo.value = false
  }
}

/* ---- gravar voz ----------------------------------------------------------
   🚨 SOLTAR O MICROFONE É PARTE DA FUNÇÃO, não um detalhe. Na Caixa de
   entrada isso já foi defeito: a trilha ficava aberta e a luz de gravação
   acesa depois de sair da tela, com a pessoa achando que o painel continuava
   ouvindo. Aqui ele é solto no `onstop`, no cancelar E na saída da tela. */
const gravando = ref(false)
const segundosGravados = ref(0)
let gravador = null
let pedacosAudio = []
let relogioGravacao = null

async function comecarGravacao() {
  try {
    const trilha = await navigator.mediaDevices.getUserMedia({ audio: true })
    pedacosAudio = []
    gravador = new MediaRecorder(trilha)
    gravador.ondataavailable = (e) => { if (e.data.size) pedacosAudio.push(e.data) }
    gravador.onstop = () => trilha.getTracks().forEach((t) => t.stop())
    gravador.start()
    gravando.value = true
    segundosGravados.value = 0
    relogioGravacao = setInterval(() => { segundosGravados.value += 1 }, 1000)
  } catch {
    erro.value = 'Não consegui usar o microfone. Verifique a permissão do navegador.'
  }
}

function pararRelogio() {
  clearInterval(relogioGravacao)
  gravando.value = false
}

/* Cancelar existe porque gravar sem poder desistir faz a pessoa não gravar. */
function cancelarGravacao() {
  if (!gravador) return
  gravador.onstop = null
  gravador.stream?.getTracks().forEach((t) => t.stop())
  gravador.stop()
  gravador = null
  pedacosAudio = []
  pararRelogio()
}

async function enviarGravacao() {
  if (!gravador) return
  const pronto = new Promise((resolve) => {
    const antes = gravador.onstop
    gravador.onstop = (e) => { antes?.(e); resolve() }
  })
  gravador.stop()
  await pronto
  pararRelogio()

  /* 🔵 25/09, celular: o iPhone grava MP4/AAC. Com rótulo "ogg", quem abre
     no computador recebe um arquivo que diz ser uma coisa e é outra. Só o
     caso do iPhone muda; o resto continua como sempre foi. */
  const doIphone = (gravador.mimeType || '').includes('mp4')
  const blob = new Blob(pedacosAudio, { type: doIphone ? 'audio/mp4' : 'audio/ogg; codecs=opus' })
  gravador = null
  pedacosAudio = []
  if (!blob.size) return

  enviandoArquivo.value = true
  erro.value = ''
  try {
    const carimbo = new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-')
    await subirArquivo(blob, `voz-${carimbo}.${doIphone ? 'm4a' : 'ogg'}`, texto.value.trim())
    texto.value = ''
    mencionados.value = []
    await abrir(sala.value.id)
  } catch (e) {
    erro.value = e.message || 'Não consegui enviar o áudio.'
  } finally {
    enviandoArquivo.value = false
  }
}

function minutos(s) {
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
}

async function enviar() {
  // Com arquivo escolhido, Enter manda O ARQUIVO com o texto de legenda --
  // senão a legenda iria numa mensagem e o arquivo em outra.
  if (arquivos.value.length) return enviarArquivo()
  const t = texto.value.trim()
  if (!t || enviando.value || !sala.value) return
  enviando.value = true
  erro.value = ''
  try {
    // ⚠️ Só vai quem AINDA está escrito no texto: apagar o "@Fulano" à mão
    // tem de desfazer a menção, senão a pessoa é chamada sem aparecer nada.
    const vivos = mencionados.value.filter((p) => t.includes('@' + p.nome))
    await api.post(`/api/chat/salas/${sala.value.id}/escrever`,
                   { texto: t, mencionados: vivos.map((p) => p.id),
                     citando_id: citando.value?.id ?? null })
    texto.value = ''
    mencionados.value = []
    listaArroba.value = []
    citando.value = null
    // 🚨 Relê em vez de empurrar o balão na mão: o que vale é o que o banco
    // gravou, não o que a tela supõe ter acontecido.
    await abrir(sala.value.id)
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui enviar.'
  } finally {
    enviando.value = false
  }
}

/* ---- editar/apagar a própria mensagem (25/09, item B) --------------------
   🔵 Pedido dele: "editar (15 min) e apagar (48 h) a própria mensagem, como
   na Caixa". Mesma janela, mesmo padrão -- só que aqui é tudo local, sem
   chamada ao WhatsApp: a rota já cuida disso, a tela só confere de novo para
   não oferecer um botão que o servidor vai recusar. */
function idadeMin(m) {
  return (Date.now() - new Date(m.criada_em).getTime()) / 60000
}
function podeEditarChat(m) {
  return m.minha && !m.apagada_em && idadeMin(m) <= JANELA_EDITAR_MIN
}
function podeApagarChat(m) {
  return m.minha && !m.apagada_em && idadeMin(m) <= JANELA_APAGAR_MIN
}
function abrirEdicaoChat(m) {
  editando.value = { id: m.id, texto: m.texto || '' }
}
async function salvarEdicaoChat() {
  const e = editando.value
  if (!e || !e.texto.trim() || salvandoEdicao.value || !sala.value) return
  salvandoEdicao.value = true
  erro.value = ''
  try {
    await api.post(`/api/chat/salas/${sala.value.id}/mensagens/${e.id}/editar`,
                   { texto: e.texto })
    editando.value = null
    await abrir(sala.value.id)
  } catch (x) {
    erro.value = x instanceof ErroDeApi ? x.message : 'Não consegui editar.'
  } finally {
    salvandoEdicao.value = false
  }
}
async function apagarMensagemChat(m) {
  if (!confirm('Apagar esta mensagem? O conteúdo some para todos na sala.')) return
  try {
    await api.post(`/api/chat/salas/${sala.value.id}/mensagens/${m.id}/apagar`)
    await abrir(sala.value.id)
  } catch (x) {
    erro.value = x instanceof ErroDeApi ? x.message : 'Não consegui apagar.'
  }
}

/* ---- reagir com emoji (16/10) ---------------------------------------------
   🔵 Pedido dele: "reagir a mensagens internas, como do externo". OS MESMOS
   SEIS da Caixa -- há teste no backend que confere que as listas da Caixa, do
   Chat e do `chat.py` são iguais; uma divergindo, a tela ofereceria um emoji
   que a rota recusa.

   ⚠️ Aqui a reação mostra QUEM (ao passar o mouse), e a Caixa não: lá quem
   reage é o cliente e um "nós" coletivo; aqui são colegas, e num grupo "👍 4"
   sem nomes não responde a pergunta que a reação existe para responder. */
const REACOES = ['👍', '❤️', '😂', '😮', '😢', '🙏']
const reagindoEm = ref(null)

async function reagir(m, emoji) {
  reagindoEm.value = null
  /* Vira na tela antes da resposta: reação é clique de meio segundo. Se
     falhar, desfaz e diz. */
  const antes = { reacoes: m.reacoes || [], minha: m.minha_reacao || null }
  const { reacoes, novo } = reagirOtimista(antes.reacoes, antes.minha, emoji)
  m.reacoes = reacoes
  m.minha_reacao = novo || null
  try {
    await api.post(`/api/chat/salas/${sala.value.id}/mensagens/${m.id}/reagir`,
                   { emoji: novo })
  } catch (x) {
    m.reacoes = antes.reacoes
    m.minha_reacao = antes.minha
    erro.value = x instanceof ErroDeApi ? x.message : 'Não consegui reagir.'
  }
}

function quemReagiu(r) {
  return (r.nomes || []).join(', ')
}

/* ---- buscar dentro da sala (16/10) ----------------------------------------
   🔵 Pedido dele: "pesquisar conteúdo dentro das conversas também". Mesmo
   gesto da Caixa: abre por botão, conta "3/7", setas, Enter vai ao próximo,
   Esc fecha -- quem já busca lá não precisa aprender nada.

   🚨 A BUSCA RODA NO SERVIDOR (`/api/chat/salas/{id}/buscar`), não sobre
   `mensagens`: a tela carrega as 500 mais recentes, e procurar só no que está
   carregado responderia "nada" sobre mensagem que existe.

   ⚠️ E O QUE O SERVIDOR ACHA ANTES DAS 500 É DITO, não escondido: a sala não
   pagina, então não há para onde rolar. Ver `acertosForaDaTela`. */
const buscaAberta = ref(false)
const buscaNaSala = ref('')
const achadosNaSala = ref([])      // ids, na ordem da sala
const achadoAtual = ref(0)
const achadosLimitados = ref(false)
const buscandoNaSala = ref(false)
const campoBuscaSala = ref(null)

const achadosVisiveis = computed(
  () => achadosNaSala.value.filter((id) => mensagens.value.some((m) => m.id === id)))
const achadosAntigos = computed(
  () => acertosForaDaTela(achadosNaSala.value, mensagens.value))
const idAchado = computed(() => achadosVisiveis.value[achadoAtual.value] ?? null)

function alternarBusca() {
  if (buscaAberta.value) { fecharBusca(); return }
  buscaAberta.value = true
  // Abrir e ter de clicar no campo seria um clique a mais para nada.
  nextTick(() => campoBuscaSala.value && campoBuscaSala.value.focus())
}

/* ⚠️ FECHAR LIMPA O TERMO -- com ele guardado, os balões continuariam
   marcados sem o campo à vista: um filtro ativo que nada na tela explica. */
function fecharBusca() {
  buscaAberta.value = false
  buscaNaSala.value = ''
  achadosNaSala.value = []
  achadoAtual.value = 0
  achadosLimitados.value = false
}

async function buscarNaSala() {
  const alvo = buscaNaSala.value.trim()
  achadoAtual.value = 0
  if (!alvo || !sala.value) {
    achadosNaSala.value = []
    achadosLimitados.value = false
    return
  }
  buscandoNaSala.value = true
  try {
    const r = await api.get(
      `/api/chat/salas/${sala.value.id}/buscar?termo=${encodeURIComponent(alvo)}`)
    achadosNaSala.value = (r.achados || []).map((a) => a.id)
    achadosLimitados.value = Boolean(r.limitado)
    if (achadosVisiveis.value.length) irParaAchado(0)
  } catch {
    achadosNaSala.value = []
  } finally {
    buscandoNaSala.value = false
  }
}

function irParaAchado(passo) {
  const total = achadosVisiveis.value.length
  if (!total) return
  // Dá a volta nas duas direções: no último, "próximo" volta ao primeiro.
  achadoAtual.value = (achadoAtual.value + passo + total) % total
  irParaMensagem(idAchado.value)
}

/* Espera a digitação parar: uma ida ao banco por tecla seria desperdício. */
let esperaBusca = null
watch(buscaNaSala, () => {
  clearTimeout(esperaBusca)
  esperaBusca = setTimeout(buscarNaSala, 300)
})

/* O texto do balão com as menções E o termo da busca acesos. A menção
   continua vindo de `partesDoTexto` (o gravado, nunca o "@" do texto); o
   termo é marcado DENTRO de cada pedaço, para um não apagar o outro. */
function pedacosDoBalao(m) {
  const termo = buscaAberta.value ? buscaNaSala.value : ''
  return partesDoTexto(m).map((p) => ({ ...p, trechos: marcar(p.texto, termo) }))
}

/* ⚠️ Só rola sozinho se já estava no fim. Rolar à força enquanto a pessoa lê
   uma mensagem antiga arranca a tela da mão dela a cada 5 segundos. */
function estaNoFim() {
  const el = baloes.value
  if (!el) return true
  return el.scrollHeight - el.scrollTop - el.clientHeight < 80
}

async function rolarParaOFim() {
  await nextTick()
  if (baloes.value) baloes.value.scrollTop = baloes.value.scrollHeight
}

/* 🟢 A PREFERÊNCIA VALE AQUI TAMBÉM (22/09). A tecla estava FIXA no template:
   o chat mandava com Enter sempre, sem nunca ler `/api/eu/atalhos`. O
   checkbox de "Minha conta" diz *"como você envia"* -- e para esta tela ele
   era uma frase sem efeito.

   ⚠️ Falhou a leitura, fica DESLIGADO: `Ctrl+Enter` continua enviando e
   Enter quebra linha. Perder a tecla é chato; mandar sem querer, não. */
const enterEnvia = ref(false)

async function carregarPreferencia() {
  try {
    const r = await api.get('/api/eu/atalhos')
    enterEnvia.value = Boolean(r.enviar_com_enter)
  } catch {
    enterEnvia.value = false
  }
}

onMounted(async () => {
  document.addEventListener('click', fecharEmojiSeForaDele)
  await carregarPreferencia()
  await carregar()
  // Entrou direto por `/chat?sala=11` (ou recarregou a página com a sala aberta).
  if (route.query.sala) await abrir(Number(route.query.sala))
  /* 🚨 UMA BUSCA DA LISTA POR VOLTA (23/09). Antes: lista, sala, e a lista de
     NOVO no fim do `abrir`. Agora a sala vem PRIMEIRO -- é ela que marca a
     leitura -- e a lista depois, uma vez, já com o não lido zerado. A ordem
     importa: lista antes da sala mostraria por 5 s um não lido que já foi lido. */
  // 🆕 09/12: com a aba oculta, não consulta; ao voltar, lê na hora
  // (ver `util/visivel.js`).
  timer = repetirVisivel(async () => {
    const estava = estaNoFim()
    if (sala.value) {
      await abrir(sala.value.id, { silencioso: true, recarregarLista: false })
      if (estava) rolarParaOFim()
    }
    await carregar({ silencioso: true })
  }, 5000)
})

onUnmounted(() => {
  if (timer) timer()
  document.removeEventListener('click', fecharEmojiSeForaDele)
  // 🚨 A SAÍDA PELA PORTA TAMBÉM CONTA. Trocar de tela no meio de uma
  // gravação deixaria a trilha aberta e a luz vermelha do navegador acesa,
  // sem nem o botão de cancelar à vista — defeito que a Caixa de entrada já
  // teve, achado na auditoria de 25/08.
  cancelarGravacao()
  soltarMidias()
})

/* 🚨 COMPARA O `id`, NUNCA O OBJETO (22/09) -- e este é o defeito que chegou
   ao usuário: *"alguns usuários não conseguem escrever, fica apagando sozinho
   a mensagem antes de enviar"*.

   A intenção continua a mesma e é certa: trocou de conversa, limpa o
   rascunho, senão você manda para a Erika o que escreveu para o João. O que
   estava errado era o CRITÉRIO. `watch(sala, ...)` compara identidade de
   objeto, e o ciclo de 5 segundos reconstrói `salas` com objetos novos a cada
   resposta do servidor -- então `abrir()` reapontava `sala` para um objeto
   diferente da MESMA conversa, o watcher entendia "trocou" e apagava o que a
   pessoa estava escrevendo. A cada 5 segundos, para todo mundo. Quem não
   percebia era só quem terminava de escrever antes do próximo ciclo.

   ⚠️ `mencionados` e `listaArroba` entram junto: só `texto` era limpo, e os
   chips de menção da conversa anterior sobreviviam à troca real de sala. */
watch(() => sala.value?.id, (novo, velho) => {
  if (novo === velho) return
  texto.value = ''
  mencionados.value = []
  listaArroba.value = []
  // O anexo escolhido e ainda não enviado é rascunho como o texto: ele era
  // para AQUELA conversa. E a gravação em curso para junto.
  limparArquivos()
  cancelarGravacao()
  // A citação também era desta sala -- citar em outra citaria mensagem que
  // o backend recusa (`chat._conferir_citada`), e o balão ficaria pendurado
  // no compositor sem explicação.
  citando.value = null
  // 16/10: a busca e o seletor de reação também eram DESTA sala. O termo
  // guardado marcaria balões da outra conversa com acertos que não são dela.
  fecharBusca()
  reagindoEm.value = null
})

function hora(iso) {
  return new Date(iso).toLocaleString('pt-BR',
    { dateStyle: 'short', timeStyle: 'short' })
}

function quando(iso) {
  if (!iso) return ''
  const min = Math.round((new Date() - new Date(iso)) / 60000)
  if (min < 1) return 'agora'
  if (min < 60) return `${min} min`
  if (min < 60 * 24) return `${Math.round(min / 60)} h`
  return new Date(iso).toLocaleDateString('pt-BR')
}
</script>

<template>
  <div class="tela" :class="{ 'tela--com-sala': sala }">
    <!-- 🚨 A BARRA ALTA (27/08, pedido dele: *"design replicado de caixa de
         entrada do zap, porém com barra alta evidente para distinção"*).

         O pedido é de DESENHO e a razão é de RISCO: quanto mais esta tela se
         parecer com a caixa de entrada, mais fácil fica escrever para o
         colega achando que é o cliente -- ou o contrário. A semelhança é o
         que ele quer, e a barra é o que a torna segura.

         ⚠️ ELA É A PRIMEIRA COISA DA TELA, atravessa a largura toda e não
         rola junto: um aviso que sai de vista com a rolagem avisa só quem já
         sabia. E é a ÚNICA repetição permitida deste recado -- ele já esteve
         em três lugares ao mesmo tempo, e três avisos iguais viram
         decoração que o olho pula. -->
    <!-- 🔵 17/12, dele: *"pode remover essa mensagem finalmente"* -- a faixa
         "Conversa interna. Nada aqui chega ao cliente" saiu. O selo "interno"
         na barra da conversa continua dizendo onde a pessoa está. -->

    <header class="tela__cabecalho">
      <div>
        <h1>Chat interno</h1>
        <AjudaDaTela>
          Conversa entre a equipe: nada aqui chega ao cliente. Quem você chamar
          com @ vê a menção no Início, em "Para fazer", até ler.
        </AjudaDaTela>
      </div>
      <span v-if="naoLidasTotal" class="chip chip--acento">
        {{ naoLidasTotal }} não lida{{ naoLidasTotal > 1 ? 's' : '' }}
      </span>
    </header>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
    <p v-if="recado" class="aviso aviso--ok" role="status">{{ recado }}</p>

    <div class="colunas" :class="{ 'colunas--com-sala': sala }">
      <!-- ─────────────────────────────────────────── pessoas e grupos -->
      <section class="cartao coluna">
        <div class="cartao__corpo ci__topo">
          <!-- 🚨 UMA BUSCA NO LUGAR DA FILEIRA DE BOTÕES. Havia um botão por
               atendente embaixo da lista: com 5 já ficava estranho, com 15
               seria impraticável. Buscar serve para achar conversa E para
               começar uma nova, que é a mesma intenção. -->
          <label class="busca">
            <span class="so-leitor">Buscar pessoa ou grupo</span>
            <input
              v-model="filtro"
              class="campo__entrada"
              type="search"
              placeholder="Buscar pessoa ou grupo…"
            />
          </label>
          <!-- 🚨 O TEXTO VOLTOU (28/08). Ele perguntou *"o botão de + não tem
               opção para criar o grupo"* e depois *"não tínhamos uma demanda
               de criar o grupo que havia sido entregue?"* -- tínhamos: a
               demanda é dele (*"podemos criar grupos com os temas"*, 25/08) e
               a função foi entregue em 12/08, com o texto "Criar grupo" na
               tela. Em 25/08, refazendo o chat, EU tirei a palavra e deixei
               só o ícone: a função continuou inteira e ficou inachável.

               ⚠️ `title` não é rótulo. O balão do navegador demora cerca de
               um segundo e não existe em toque -- quem não passa o mouse
               nunca descobre o que o quadrado faz. -->
          <button
            class="botao botao--pequeno botao--contorno"
            type="button"
            title="Criar um grupo do chat interno"
            @click="criandoGrupo = !criandoGrupo"
          >
            <i class="bi bi-people" aria-hidden="true"></i>
            Criar grupo
          </button>
        </div>

        <div v-if="criandoGrupo" class="cartao__corpo pilha grupo__novo">
          <label class="campo">
            <span class="campo__rotulo">Nome do grupo</span>
            <input v-model="nomeGrupo" class="campo__entrada" maxlength="60"
                   placeholder="Plantão do fim de semana" />
          </label>
          <p class="campo__rotulo">Quem entra</p>
          <label v-for="c in contatos" :key="c.id" class="grupo__opcao">
            <input v-model="escolhidos" type="checkbox" :value="c.id" />
            <span>{{ c.nome }}</span>
          </label>
          <p class="apagado pequeno">Você entra automaticamente.</p>
          <div class="linha linha--quebra">
            <button class="botao botao--pequeno botao--contorno" type="button"
                    @click="criandoGrupo = false; escolhidos = []">
              Cancelar
            </button>
            <button
              class="botao botao--pequeno botao--primario"
              type="button"
              :disabled="!nomeGrupo.trim() || !escolhidos.length || abrindo"
              @click="criarGrupo"
            >
              Criar
            </button>
          </div>
        </div>

        <p v-if="carregando" class="linha fraco cartao__corpo">
          <span class="girando"></span> Lendo…
        </p>

        <div v-else class="ci__lista">
          <!-- 🆕 09/12: "Anotações", FIXA no topo (dele). Só a pessoa vê. -->
          <button
            class="ci__sala ci__sala--notas"
            :class="{ 'ci__sala--aberta': ehNotas }"
            type="button"
            @click="abrirAnotacoes"
          >
            <span class="ci__avatar ci__avatar--notas" aria-hidden="true">
              <i class="bi bi-journal-text"></i>
            </span>
            <span class="ci__corpo">
              <span class="ci__topo1">
                <strong class="ci__nome">Anotações</strong>
              </span>
              <span class="ci__previa pequeno apagado">{{ previaNotas }}</span>
            </span>
          </button>

          <template v-if="pessoas.length">
            <p class="ci__secao">Pessoas</p>
            <button
              v-for="sl in pessoas"
              :key="sl.id"
              class="ci__sala"
              :class="{ 'ci__sala--aberta': sala && sala.id === sl.id }"
              type="button"
              @click="abrir(sl.id)"
            >
              <span class="ci__avatar" :style="{ background: corDaInicial(sl.com) }"
                    aria-hidden="true">
                <!-- 🔵 05/10: a foto da Minha conta do colega, quando há;
                     senão, as iniciais de sempre. -->
                <TemaDesenho v-if="sl.com_tema" :tema="sl.com_tema" tipo="enfeite" />
                <img v-if="sl.com_id && fotoDe(sl.com_id, sl.com_tem_foto)" class="ci__avatar-foto"
                     :src="fotoDe(sl.com_id, sl.com_tem_foto)" :alt="sl.com || ''" />
                <template v-else>{{ iniciais(sl.com) }}</template>
                <span class="ci__estado"
                      :style="{ background: corDoEstado(sl.com_estado) }"
                      :title="`${rotuloDoEstado(sl.com_estado, { automatico: sl.com_estado_auto, emJornada: sl.com_em_jornada })} ${tempoNoEstado(sl.com_estado_minutos)}`.trim()"></span>
              </span>
              <span class="ci__corpo">
                <span class="ci__topo1">
                  <strong class="ci__nome">{{ sl.com }}</strong>
                  <span class="apagado pequeno">{{ quando(sl.ultima_em) }}</span>
                </span>
                <!-- 🆕 09/12: o recado do colega (como no WhatsApp). -->
                <span v-if="sl.com_recado" v-corre class="ci__recado pequeno apagado" :title="sl.com_recado"><span class="ci__recado-texto">{{ sl.com_recado }}</span></span>
                <span class="ci__previa pequeno apagado">
                  <span v-if="sl.ultimo_autor" class="fraco">{{ sl.ultimo_autor }}: </span>
                  {{ semPrefixoWink(sl.ultima_mensagem) || (sl.ultima_apagada_em ? 'mensagem excluída' : 'sem mensagem ainda') }}
                </span>
              </span>
              <span v-if="sl.nao_lidas" class="ci__badge">{{ sl.nao_lidas }}</span>
            </button>
          </template>

          <template v-if="grupos.length">
            <p class="ci__secao">Grupos</p>
            <button
              v-for="sl in grupos"
              :key="sl.id"
              class="ci__sala"
              :class="{ 'ci__sala--aberta': sala && sala.id === sl.id }"
              type="button"
              @click="abrir(sl.id)"
            >
              <span class="ci__avatar ci__avatar--grupo" aria-hidden="true">
                <i class="bi bi-people"></i>
              </span>
              <span class="ci__corpo">
                <span class="ci__topo1">
                  <strong class="ci__nome">{{ sl.nome }}</strong>
                  <span class="apagado pequeno">{{ quando(sl.ultima_em) }}</span>
                </span>
                <span class="ci__previa pequeno apagado">
                  <span v-if="sl.ultimo_autor" class="fraco">{{ sl.ultimo_autor }}: </span>
                  {{ semPrefixoWink(sl.ultima_mensagem) || (sl.ultima_apagada_em ? 'mensagem excluída' : `${sl.qtd_membros} pessoas`) }}
                </span>
              </span>
              <span v-if="sl.nao_lidas" class="ci__badge">{{ sl.nao_lidas }}</span>
            </button>
          </template>

          <!-- ⚠️ Quem ainda não tem conversa aparece SÓ quando se procura ou
               quando não há conversa nenhuma: lista permanente de "todos os
               atendentes" é o que enchia a coluna antes. -->
          <template v-if="semConversa.length && (filtro.trim() || !salas.length)">
            <p class="ci__secao">Começar conversa</p>
            <button
              v-for="c in semConversa"
              :key="c.id"
              class="ci__sala"
              type="button"
              :disabled="abrindo"
              @click="falarCom(c.id)"
            >
              <span class="ci__avatar" :style="{ background: corDaInicial(c.nome) }"
                    aria-hidden="true">
                <img v-if="fotoDe(c.id)" class="ci__avatar-foto" :src="fotoDe(c.id)" :alt="c.nome || ''" />
                <template v-else>{{ iniciais(c.nome) }}</template>
                <span class="ci__estado" :style="{ background: corDoEstado(c.estado) }"
                      :title="rotuloDoEstado(c.estado)"></span>
              </span>
              <span class="ci__corpo">
                <span class="ci__nome">{{ c.nome }}</span>
                <!-- 🔵 13/11: o estado E HA QUANTO TEMPO ele vale. A pergunta
                     que se faz antes de chamar alguem nao e so "qual o status",
                     e "adianta chamar AGORA" -- e "em pausa ha 3h" responde
                     isso, enquanto "em pausa" sozinho nao. -->
                <span class="ci__previa pequeno apagado">
                  {{ rotuloDoEstado(c.estado) }}
                  <span v-if="tempoNoEstado(c.estado_minutos)">
                    {{ tempoNoEstado(c.estado_minutos) }}
                  </span>
                </span>
              </span>
            </button>
          </template>

          <div v-if="!salas.length && !semConversa.length" class="vazio">
            <i class="bi bi-chat-left-dots vazio__icone" aria-hidden="true"></i>
            <p class="vazio__titulo">Nenhuma conversa ainda</p>
            <p>Não há outro atendente ativo com e-mail cadastrado.</p>
          </div>
        </div>
      </section>

      <!-- ─────────────────────────────────────────── a conversa -->
      <section class="cartao coluna coluna--larga" :class="{ 'ci__quadro--tema': !!meuTema }" :style="estiloTema">
        <TemaDesenho v-if="meuTema" :tema="meuTema" tipo="canto" class="ci__canto-tema" />
        <TemaDesenho v-if="meuTema" :tema="meuTema" tipo="cantoBaixo" class="ci__canto-baixo-tema" />
        <div v-if="cenaWink" class="ci__cena" aria-hidden="true">
          <span v-for="(p, i) in cenaWink.pecas" :key="i" class="ci__peca" :class="`ci__peca--${p.jeito}`" :style="p.estilo">
            <TemaDesenho v-if="p.parte" :tema="cenaWink.tema" :tipo="p.parte" />
            <TemaDesenho v-else :tema="cenaWink.tema" tipo="wink" :wink="cenaWink.indice" :tam="p.tam" />
          </span>
        </div>
        <div v-if="!sala" class="vazio">
          <i class="bi bi-chat-text vazio__icone" aria-hidden="true"></i>
          <p class="vazio__titulo">Escolha uma conversa</p>
        </div>

        <template v-else>
          <header class="cartao__cabecalho ci__cab" :class="{ 'ci__cab--com-recado': !!recadoDoOutro, 'ci__cab--tema': !!meuTema }">
            <!-- 🔵 25/09, celular: sem a lista ao lado, o caminho de volta é este
                 botão (e o "voltar" do aparelho). Some no computador. -->
            <button class="botao botao--fantasma botao--icone so-celular" type="button"
                    aria-label="Voltar para a lista de conversas" @click="voltarParaLista">
              <i class="bi bi-arrow-left" aria-hidden="true"></i>
            </button>
            <!-- 🆕 18/12, dele: *"no chat com outra pessoa, foto ao lado do nome no topo"*; e clicar
                 nela abre a foto grande (*"igual do WhatsApp"*). Grupo e Anotações: sem avatar. -->
            <span v-if="!ehGrupo && sala.com_id" class="ci__cab-avatar"
                  :style="{ background: corDaInicial(sala.com || '') }">
              <button v-if="fotoDe(sala.com_id, sala.com_tem_foto)" type="button" class="ci__cab-foto"
                      :title="`Ver a foto de ${sala.com || ''}`" :aria-label="`Ver a foto de ${sala.com || ''}`"
                      @click="abrirFoto(sala.com_id, sala.com, sala.com_tem_foto)">
                <img :src="fotoDe(sala.com_id, sala.com_tem_foto)" alt="" />
              </button>
              <template v-else>{{ iniciais(sala.com || '') }}</template>
            </span>
            <!-- 🆕 17/12: no celular o nome e a frase ficam um sobre o outro
                 (`ci__quem`); no computador o grupo não existe para o layout. -->
            <span class="ci__quem">
            <strong>
              <i v-if="ehGrupo" class="bi bi-people" aria-hidden="true"></i>
              {{ sala.com || sala.nome || 'Conversa' }}
            </strong>
            <span v-if="recadoDoOutro" ref="recadoCab" class="ci__recado-cab apagado pequeno"
                  :class="{ 'ci__recado-cab--corre': recadoSobra > 0 }"
                  :style="recadoSobra > 0 ? { '--ci-sobra': recadoSobra + 'px', '--ci-tempo': recadoTempo + 's' } : null"
                  :title="recadoDoOutro"><span class="ci__recado-texto">{{ recadoDoOutro }}</span></span>
            </span>
            <span class="chip chip--aviso">
              <i class="bi bi-lock" aria-hidden="true"></i> interno
            </span>
            <span class="espaco"></span>
            <!-- 16/10: buscar DENTRO desta conversa. Abre por botão, como na
                 Caixa: é ação eventual e não merece uma faixa fixa. -->
            <button class="botao botao--pequeno botao--fantasma botao--lupa" type="button"
                    title="Buscar nesta conversa"
                    aria-label="Buscar nesta conversa"
                    :aria-expanded="buscaAberta"
                    @click="alternarBusca">
              <i class="bi bi-search" aria-hidden="true"></i>
            </button>
            <!-- 🆕 09/12: áudio e vídeo à vista, DESABILITADOS -- a chamada é
                 só projeto (dele). O hub de anexos abre em MODAL. -->
            <template v-if="!ehNotas">
              <button class="botao botao--pequeno botao--fantasma" type="button" disabled
                      aria-label="Chamada de áudio (em breve)"
                      title="Chamada de áudio — em breve">
                <i class="bi bi-telephone" aria-hidden="true"></i>
              </button>
              <button class="botao botao--pequeno botao--fantasma" type="button" disabled
                      aria-label="Chamada de vídeo (em breve)"
                      title="Chamada de vídeo — em breve">
                <i class="bi bi-camera-video" aria-hidden="true"></i>
              </button>
            </template>
            <button class="botao botao--pequeno botao--fantasma" type="button"
                    aria-label="Anexos da conversa" @click="hubAberto = true">
              <i class="bi bi-paperclip" aria-hidden="true"></i>
              Anexos
            </button>
            <template v-if="ehGrupo">
              <button class="botao botao--pequeno botao--fantasma" type="button"
                      @click="mostrandoMembros = !mostrandoMembros">
                {{ membros.length }} pessoas
              </button>
              <button class="botao botao--pequeno botao--fantasma" type="button"
                      title="Sair do grupo" @click="sairDoGrupo">
                <i class="bi bi-box-arrow-left" aria-hidden="true"></i>
              </button>
            </template>
            <!-- 🚨 "EXCLUIR" AQUI TIRA DA MINHA LISTA, e o rótulo diz isso.
                 Chamar de "excluir conversa" sem mais nada faria parecer que
                 apaga para os dois -- e conversa interna é prova de
                 combinado: quem disse o quê sobre um atendimento. -->
            <button v-if="!ehNotas" class="botao botao--pequeno botao--fantasma" type="button"
                    title="Tirar esta conversa da minha lista"
                    aria-label="Tirar esta conversa da minha lista"
                    @click="esconderConversa">
              <i class="bi bi-trash3" aria-hidden="true"></i>
            </button>
          </header>

          <div v-if="buscaAberta" class="buscasala">
            <div class="buscasala__linha">
              <input
                ref="campoBuscaSala"
                v-model="buscaNaSala"
                class="campo__entrada"
                type="search"
                placeholder="Buscar nesta conversa"
                aria-label="Buscar nesta conversa"
                @keyup.enter="irParaAchado(1)"
                @keydown.esc="fecharBusca"
              />
              <template v-if="buscaNaSala.trim()">
                <span class="pequeno fraco buscasala__conta">
                  {{ achadosVisiveis.length
                     ? `${achadoAtual + 1}/${achadosVisiveis.length}`
                     : '0' }}
                </span>
                <button class="botao botao--pequeno botao--contorno botao--icone"
                        type="button" :disabled="!achadosVisiveis.length"
                        title="Ocorrência anterior" aria-label="Ocorrência anterior"
                        @click="irParaAchado(-1)">
                  <i class="bi bi-chevron-up" aria-hidden="true"></i>
                </button>
                <button class="botao botao--pequeno botao--contorno botao--icone"
                        type="button" :disabled="!achadosVisiveis.length"
                        title="Próxima ocorrência" aria-label="Próxima ocorrência"
                        @click="irParaAchado(1)">
                  <i class="bi bi-chevron-down" aria-hidden="true"></i>
                </button>
              </template>
              <button class="botao botao--pequeno botao--fantasma botao--icone"
                      type="button" title="Fechar a busca" aria-label="Fechar a busca"
                      @click="fecharBusca">
                <i class="bi bi-x-lg" aria-hidden="true"></i>
              </button>
            </div>
            <p v-if="buscandoNaSala" class="linha pequeno fraco">
              <span class="girando"></span> procurando…
            </p>
            <template v-else-if="buscaNaSala.trim()">
              <!-- 🚨 O QUE NÃO ESTÁ NA TELA É DITO. A conversa mostra as 500
                   mais recentes; acerto mais antigo existe, foi achado, e não
                   há para onde rolar. Calar faria o "0" parecer "não existe". -->
              <p v-if="achadosAntigos" class="chip chip--aviso pequeno buscasala__aviso">
                {{ achadosAntigos === 1
                   ? '1 acerto é mais antigo que as mensagens mostradas aqui.'
                   : `${achadosAntigos} acertos são mais antigos que as mensagens mostradas aqui.` }}
              </p>
              <p v-if="achadosLimitados" class="chip chip--aviso pequeno buscasala__aviso">
                Mostrando os primeiros {{ achadosNaSala.length }} acertos —
                use um termo mais específico.
              </p>
              <p v-if="!achadosNaSala.length" class="apagado pequeno">
                Nada com esse termo nesta conversa.
              </p>
            </template>
          </div>

          <div v-if="ehGrupo && mostrandoMembros" class="cartao__corpo pilha grupo__novo">
            <p class="campo__rotulo">No grupo</p>
            <div class="linha linha--quebra">
              <span v-for="m in membros" :key="m.atendente_id" class="chip">
                {{ m.nome }}
              </span>
            </div>
            <template v-if="foraDoGrupo.length">
              <p class="campo__rotulo">Chamar para o grupo</p>
              <div class="linha linha--quebra">
                <button
                  v-for="c in foraDoGrupo"
                  :key="c.id"
                  class="botao botao--pequeno botao--contorno"
                  type="button"
                  @click="adicionar(c.id)"
                >
                  <i class="bi bi-person-plus" aria-hidden="true"></i> {{ c.nome }}
                </button>
              </div>
            </template>
            <p v-else class="apagado pequeno">Todo mundo já está no grupo.</p>
          </div>

          <!-- 🔵 13/11: a sala inteira recebe o arrasto. ⚠️ `.prevent` no
               `dragover` é obrigatório: sem ele o navegador abre o arquivo numa
               aba e o chat desaparece. -->
          <div
            ref="baloes"
            class="baloes"
            :class="{ 'baloes--arrastando': arrastando > 0 }"
            @dragenter="aoArrastarEntrar"
            @dragover="aoArrastarSobre"
            @dragleave="aoArrastarSair"
            @drop="aoSoltarArquivos"
          >
            <div v-if="arrastando > 0" class="solte" aria-hidden="true">
              <i class="bi bi-paperclip"></i>
              <span>Solte para anexar — o envio continua sendo o botão</span>
            </div>
            <p v-if="!mensagens.length" class="apagado pequeno cartao__corpo">
              Nenhuma mensagem ainda. Escreva a primeira.
            </p>
            <!-- 🆕 10/12: o topo da sala, igual à Caixa (WhatsApp). -->
            <div v-if="ocultas" class="anteriores">
              <button
                class="botao botao--pequeno botao--contorno"
                type="button"
                :disabled="carregandoAnteriores"
                @click="carregarAnteriores"
              >
                <span v-if="carregandoAnteriores" class="girando"></span>
                <i v-else class="bi bi-arrow-up" aria-hidden="true"></i>
                Carregar {{ Math.min(ocultas, PASSO_ANTERIORES) }} anteriores
              </button>
            </div>
            <template v-for="(m, i) in visiveis" :key="m.id">
              <p v-if="comecaODia(m, i)" class="diario">
                <span class="diario__marca">{{ rotuloDoDia(m.criada_em) }}</span>
              </p>
              <!-- ⚠️ Mensagens seguidas da mesma pessoa viram um bloco:
                   repetir o nome em cada balão é o que dá cara de log. -->
              <div
                class="balao"
                :class="[m.minha ? 'balao--minha' : 'balao--dele',
                         { 'balao--seguida': mesmoAutor(m, i),
                           'balao--realcado': m.id === balaoRealcado,
                           'balao--casa': achadosNaSala.includes(m.id),
                           'balao--atual': m.id === idAchado,
                           'balao--com-reacao': (m.reacoes || []).length,
                           'balao--so-emoji': soEmoji(m) }]"
                :data-mensagem="m.id"
              >
                <p v-if="!m.minha && !mesmoAutor(m, i)" class="balao__autor pequeno">
                  {{ m.autor }}
                </p>
                <!-- A mensagem que esta está respondendo (29/09). Clicar rola
                     até ela e a destaca -- mesmo gesto da Caixa de entrada. -->
                <p v-if="m.citada_id" class="balao__citada pequeno"
                   @click="irParaMensagem(m.citada_id)">
                  <i class="bi bi-reply" aria-hidden="true"></i>
                  <span class="fraco">{{ m.citada_autor || '(apagada)' }}:</span>
                  <!-- 07/10: citada depois excluída chega sem conteúdo. -->
                  {{ m.citada_texto
                     || (m.citada_midia_mime
                         ? `(${tipoDaMidia({ midia_mime: m.citada_midia_mime })})`
                         : (m.citada_apagada_em ? 'mensagem excluída' : '(mensagem)')) }}
                </p>
                <!-- 🚨 O DESTAQUE VEM DE `mencionados`, NÃO DE PROCURAR "@" NO
                     TEXTO. Quem foi chamado está gravado; caçar arroba no texto
                     acenderia "@10h" e "email@movisat" como se fossem gente. -->
                <!-- 🚨 O ANEXO (22/09). Imagem e áudio aparecem DENTRO do
                     balão; o resto vira uma linha com nome, tamanho e o botão
                     de baixar. Quem decide o que é o arquivo é o MIME, nunca
                     a extensão do nome, que qualquer um renomeia. -->
                <!-- 🔵 25/09: apagada por quem escreveu -- mesmo padrão da
                     Caixa, atrás de um clique, nunca destruída. -->
                <template v-if="!m.apagada_em || originalAberto.has(m.id)">
                  <template v-if="m.midia_id">
                    <!-- 🚨 CLICAR ABRE EM TELA CHEIA (29/09), igual à Caixa:
                         imagem dentro do balão só "aparecia", sem jeito de
                         ampliar -- pedido dele. -->
                    <!-- 🆕 10/12: imagem ainda chegando RESERVA o lugar, para a
                         rolagem não pular quando ela aparece. -->
                    <div
                      v-if="tipoDaMidia(m) === 'imagem' && midias[m.midia_id] === ''"
                      class="balao__imagem balao__imagem--carregando"
                      aria-hidden="true"
                    ></div>
                    <img
                      v-else-if="tipoDaMidia(m) === 'imagem' && midias[m.midia_id]"
                      :src="midias[m.midia_id]"
                      class="balao__imagem balao__imagem--clicavel"
                      :class="{ 'balao__imagem--figurinha': ehFigurinha(m) }"
                      :alt="m.midia_nome || 'Imagem enviada'"
                      @click="abrirImagem(m)"
                    />
                    <audio
                      v-else-if="tipoDaMidia(m) === 'audio' && midias[m.midia_id]"
                      :src="midias[m.midia_id]" controls class="balao__audio"
                    ></audio>
                    <video
                      v-else-if="tipoDaMidia(m) === 'video' && midias[m.midia_id]"
                      :src="midias[m.midia_id]" controls class="balao__imagem"
                    ></video>
                    <!-- ⚠️ `midias[id] === ''` é "buscando"; `null` é "não deu".
                         Nos dois casos sobra esta linha, que é a que sempre
                         funciona -- anexo que não abre ainda pode ser baixado. -->
                    <a
                      v-if="tipoDaMidia(m) === 'documento' || midias[m.midia_id] === null"
                      class="balao__arquivo"
                      :href="`/api/midia/${m.midia_id}`"
                      @click.prevent="baixar(m)"
                    >
                      <i class="bi bi-paperclip" aria-hidden="true"></i>
                      <span>{{ m.midia_nome || 'arquivo' }}</span>
                      <span class="apagado pequeno">{{ tamanhoLegivel(m.midia_tamanho) }}</span>
                    </a>
                  </template>
                  <p v-if="winkDe(m)" class="ci__wink-nota">
                    <TemaDesenho :tema="winkDe(m).tema" tipo="wink" :wink="winkDe(m).indice" :tam="30" />
                    <span>Wink de {{ winkDe(m).temaNome }}: <strong>{{ winkDe(m).nome }}</strong></span>
                    <button type="button" class="botao botao--pequeno botao--contorno"
                            @click="tocarWink(winkDe(m).tema, winkDe(m).indice)">Ver</button>
                  </p>
                  <p v-else-if="m.texto" class="balao__texto">
                    <!-- 16/10: o termo da busca aceso DENTRO de cada pedaço,
                         para não apagar o destaque da menção (e vice-versa). -->
                    <template v-for="(p, k) in pedacosDoBalao(m)" :key="k">
                      <mark v-if="p.mencao" class="mencao"
                            :class="{ 'mencao--eu': p.eu }"><template
                        v-for="(q, j) in p.trechos" :key="j"><span v-if="q.casa"
                        class="achado">{{ q.texto }}</span><template
                        v-else>{{ q.texto }}</template></template></mark>
                      <!-- 21/10: o caminho da conversa vira um clique. É o que
                           faz o aviso de menção em nota servir para algo. -->
                      <router-link v-else-if="p.link" :to="p.link"
                                   class="balao__ir">
                        <i class="bi bi-box-arrow-up-right" aria-hidden="true"></i>
                        abrir a conversa
                      </router-link>
                      <template v-else>
                        <template v-for="(q, j) in p.trechos" :key="j">
                          <span v-if="q.casa" class="achado">{{ q.texto }}</span>
                          <template v-else>{{ q.texto }}</template>
                        </template>
                      </template>
                    </template>
                  </p>
                </template>
                <p v-if="m.apagada_em && !originalAberto.has(m.id)"
                   class="balao__texto balao__apagada">
                  <i class="bi bi-slash-circle" aria-hidden="true"></i>
                  mensagem excluída
                  <button v-if="m.texto || m.midia_id" type="button" class="balao__revelar"
                          @click="alternarOriginal(m.id)">ver o que dizia</button>
                </p>
                <p v-if="m.apagada_em && originalAberto.has(m.id)"
                   class="balao__marca pequeno">
                  <i class="bi bi-slash-circle" aria-hidden="true"></i>
                  excluída ·
                  <button type="button" class="balao__revelar"
                          @click="alternarOriginal(m.id)">esconder</button>
                </p>
                <p v-if="m.editada_em && m.conteudo_original && originalAberto.has(m.id)"
                   class="balao__original pequeno">
                  antes: {{ m.conteudo_original }}
                </p>
                <p class="balao__rodape apagado pequeno">
                  {{ hora(m.criada_em) }}
                  <button v-if="m.editada_em" type="button" class="balao__editada"
                          :aria-expanded="originalAberto.has(m.id)"
                          :title="m.conteudo_original ? 'ver o texto anterior' : ''"
                          @click="alternarOriginal(m.id)">
                    · editada
                  </button>
                  <span v-if="m.minha && !m.apagada_em && TIQUE_CHAT[m.lida ? 'lida' : 'enviada']"
                        class="balao__tique"
                        :class="{ 'balao__lida': m.lida }"
                        :title="m.lida ? 'lida' : 'enviada'">{{ TIQUE_CHAT[m.lida ? 'lida' : 'enviada'] }}</span>
                </p>

                <!-- 🔵 25/09: editar (15 min) / apagar (48 h) a própria
                     mensagem, só na minha e dentro da janela -- igual à
                     Caixa, sem chamar o WhatsApp (é tudo local).
                     🔵 29/09: citar vale em qualquer mensagem não apagada,
                     de qualquer autor -- não depende de editar/apagar. -->
                <div v-if="!m.apagada_em || podeEditarChat(m) || podeApagarChat(m)"
                     class="balao__acoes">
                  <button v-if="!m.apagada_em" class="balao__acao" type="button"
                          title="Responder citando"
                          aria-label="Responder citando" @click="citar(m)">
                    <i class="bi bi-reply" aria-hidden="true"></i>
                  </button>
                  <!-- 16/10: reagir, como na Caixa. Apagada não recebe. -->
                  <button v-if="!m.apagada_em" class="balao__acao" type="button"
                          title="Reagir" aria-label="Reagir"
                          :aria-expanded="reagindoEm === m.id"
                          @click="reagindoEm = reagindoEm === m.id ? null : m.id">
                    <i class="bi bi-emoji-smile" aria-hidden="true"></i>
                  </button>
                  <button v-if="podeEditarChat(m)" class="balao__acao" type="button"
                          title="Editar (até 15 minutos depois de enviar)"
                          aria-label="Editar mensagem" @click="abrirEdicaoChat(m)">
                    <i class="bi bi-pencil" aria-hidden="true"></i>
                  </button>
                  <button v-if="podeApagarChat(m)" class="balao__acao" type="button"
                          title="Apagar"
                          aria-label="Apagar mensagem" @click="apagarMensagemChat(m)">
                    <i class="bi bi-trash" aria-hidden="true"></i>
                  </button>
                </div>

                <!-- O seletor: os seis, com o MEU marcado -- clicar nele de
                     novo é o que tira, e sem a marca o gesto parece não fazer
                     nada. -->
                <div v-if="reagindoEm === m.id && !m.apagada_em" class="reacoes"
                     role="group" aria-label="Escolher reação">
                  <button v-for="e in REACOES" :key="e" class="reacoes__item"
                          :class="{ 'reacoes__item--minha': m.minha_reacao === e }"
                          type="button" :aria-pressed="m.minha_reacao === e"
                          @click="reagir(m, e)">{{ e }}</button>
                </div>

                <!-- A reação PENDURADA no canto do balão, como no WhatsApp e na
                     Caixa. Passar o mouse diz QUEM; a conta aparece de dois
                     para cima (numa conversa de dois, "1" em todo balão é
                     ruído). -->
                <span v-if="(m.reacoes || []).length" class="balao__reacao">
                  <span v-for="r in m.reacoes" :key="r.emoji"
                        class="balao__reacao-item"
                        :class="{ 'balao__reacao-item--minha': r.minha }"
                        :title="quemReagiu(r)">
                    {{ r.emoji }}<em v-if="r.n > 1">{{ r.n }}</em>
                  </span>
                </span>
              </div>
            </template>
          </div>

          <div class="cartao__corpo pilha">
            <!-- A mensagem que está sendo citada, com um X para desistir
                 (29/09, mesmo padrão da Caixa). -->
            <div v-if="citando" class="citando">
              <i class="bi bi-reply" aria-hidden="true"></i>
              <span class="citando__texto">
                {{ citando.texto || (citando.midia_id
                    ? `(${tipoDaMidia(citando)})` : '(mensagem)') }}
              </span>
              <button class="botao botao--pequeno botao--fantasma" type="button"
                      title="Não citar" @click="citando = null">×</button>
            </div>

            <!-- `position: relative` porque a lista do `@` se ancora aqui. -->
            <label class="campo campo--arroba">
              <span class="so-leitor">Mensagem</span>
              <!-- 🚨 QUEM DECIDE É A PREFERÊNCIA (22/09), não esta tela.
                   Ligada: Enter envia e Shift+Enter quebra linha. Desligada:
                   Enter quebra linha e `Ctrl+Enter` envia -- o mesmo par da
                   Caixa de entrada. Antes o Enter estava FIXO aqui, e o
                   checkbox de "Minha conta" não mandava em nada.

                   ⚠️ `Ctrl+Enter` vale nos DOIS casos: sem ele, quem
                   desligasse a preferência ficaria sem nenhuma tecla para
                   enviar.

                   ⚠️ O PLACEHOLDER SEGUE A PREFERÊNCIA. Ele dizia "aperte
                   Enter" para todo mundo; desligada, seria a tela prometendo
                   o que a tecla não faz. -->
              <textarea
                ref="campoTexto"
                v-model="texto"
                class="campo__entrada"
                rows="2"
                maxlength="4000"
                :placeholder="enterEnvia
                  ? 'Escreva e aperte Enter — @ chama alguém'
                  : 'Escreva e aperte Ctrl+Enter — @ chama alguém'"
                @input="olharArroba"
                @paste="colar"
                @keydown.ctrl.enter.prevent="enviar"
                @keydown.enter.exact="enterNoCampo"
                @keydown.down="andarNaLista(1, $event)"
                @keydown.up="andarNaLista(-1, $event)"
                @keydown.esc="listaArroba = []"
              ></textarea>

              <!-- ⚠️ A LISTA APARECE ACIMA DO CAMPO, não abaixo: abaixo ela
                   ficaria fora da tela quando o compositor está no rodapé. -->
              <ul v-if="listaArroba.length" class="arroba" role="listbox">
                <li v-for="(p, i) in listaArroba" :key="p.id">
                  <button type="button"
                          class="arroba__item"
                          :class="{ 'arroba__item--aqui': i === arrobaEscolhido }"
                          :aria-selected="i === arrobaEscolhido"
                          @mousedown.prevent="escolherArroba(p)">
                    {{ p.nome }}
                  </button>
                </li>
              </ul>
            </label>

            <!-- 🚨 QUEM VAI SER CHAMADO APARECE ANTES DE ENVIAR. Sem isto a
                 pessoa só descobre que chamou alguém depois de mandar. -->
            <p v-if="mencionados.length" class="linha pequeno fraco chamados">
              <i class="bi bi-at" aria-hidden="true"></i>
              <span>chamando</span>
              <button v-for="p in mencionados" :key="p.id"
                      class="chamados__chip" type="button"
                      :title="`não chamar ${p.nome}`"
                      @click="tirarMencionado(p.id)">
                {{ p.nome }} <i class="bi bi-x" aria-hidden="true"></i>
              </button>
            </p>
            <!-- 🚨 O ANEXO ESCOLHIDO APARECE ANTES DE IR (22/09). Sem esta
                 linha, quem cola um print não vê nada acontecer e cola de
                 novo — e manda dois.
                 🔵 25/09: até 10 por envio, cada um vira um balão. -->
            <p v-for="(a, i) in arquivos" :key="i" class="linha pequeno anexo-escolhido">
              <i class="bi bi-paperclip" aria-hidden="true"></i>
              <span>{{ a.name }}</span>
              <span class="apagado">{{ tamanhoLegivel(a.size) }}</span>
              <button class="botao botao--pequeno botao--contorno" type="button"
                      title="Tirar este anexo" @click="limparArquivo(i)">
                Tirar
              </button>
            </p>
            <p v-if="arquivos.length > 1" class="linha pequeno apagado">
              O texto vai só no primeiro.
              <button class="botao botao--pequeno botao--contorno" type="button"
                      @click="limparArquivos">Tirar todos</button>
            </p>

            <!-- 🚨 A GRAVAÇÃO TEM SAÍDA. Gravar sem poder desistir faz a
                 pessoa não gravar; o tempo à vista evita o áudio de 4
                 minutos que ninguém ouve. -->
            <p v-if="gravando" class="linha pequeno gravando">
              <span class="gravando__ponto" aria-hidden="true"></span>
              <span>Gravando {{ minutos(segundosGravados) }}</span>
              <button class="botao botao--pequeno botao--contorno" type="button"
                      @click="cancelarGravacao">Cancelar</button>
              <button class="botao botao--pequeno botao--primario" type="button"
                      :disabled="enviandoArquivo" @click="enviarGravacao">
                Enviar áudio
              </button>
            </p>

            <div class="linha ci__envio" :class="{ 'ci__envio--aberto': ferramentasAbertas }">
              <button class="botao botao--contorno botao--icone ci__mais" type="button"
                      :aria-expanded="ferramentasAbertas"
                      :aria-label="ferramentasAbertas ? 'Recolher os botões' : 'Mostrar os botões'"
                      @click="ferramentasAbertas = !ferramentasAbertas">
                <i class="bi" :class="ferramentasAbertas ? 'bi-x-lg' : 'bi-plus-lg'" aria-hidden="true"></i>
              </button>
              <!-- 🆕 17/12: o pacote de 4 winks do tema que EU tenho aplicado. -->
              <span v-if="meuTema && sala && !ehNotas" class="ci__winks">
                <button class="botao botao--contorno botao--icone" type="button"
                        :aria-expanded="winksAbertos" aria-label="Winks do tema" title="Winks do tema"
                        @click="winksAbertos = !winksAbertos">
                  <TemaDesenho :tema="meuTema" :tam="18" />
                </button>
                <div v-if="winksAbertos" class="ci__bandeja" role="dialog" aria-label="Winks do tema">
                  <p class="ci__bandeja-titulo">Winks de {{ TEMAS[meuTema].nome }}</p>
                  <div class="ci__bandeja-grade">
                    <button v-for="(w, i) in TEMAS[meuTema].winks" :key="w" type="button" class="ci__wink"
                            @click="enviarWink(i)">
                      <TemaDesenho :tema="meuTema" tipo="wink" :wink="i" :tam="38" />
                      <span>{{ w }}</span>
                    </button>
                  </div>
                  <p class="apagado pequeno ci__bandeja-nota">Dura 3 segundos, sem som. Um por minuto em cada conversa.</p>
                  <label class="pequeno ci__mudo">
                    <input type="checkbox" :checked="winksMudo" @change="alternarMudo" />
                    Não tocar os winks que eu receber
                  </label>
                </div>
              </span>
              <!-- Grade própria de emoji: ~4 KB e nenhuma dependência. -->
              <div class="emoji">
                <button
                  class="botao botao--contorno botao--icone"
                  type="button"
                  title="Emoji"
                  aria-label="Emoji"
                  :aria-expanded="emojiAberto"
                  @click.prevent="emojiAberto = !emojiAberto"
                >
                  <i class="bi bi-emoji-smile" aria-hidden="true"></i>
                </button>
                <SeletorEmoji v-if="emojiAberto" @escolher="porEmoji" />
              </div>

              <!-- 🆕 10/12: a mesma coleção da Caixa; o painel vai para o body. -->
              <ColecaoDeFigurinhas :desabilitado="enviandoArquivo || !sala"
                                   @escolher="enviarFigurinha" />

              <BotaoMensagensRapidas onde="interno" @inserir="inserirNoTexto" />

              <!-- 🔵 27/11: o botao Solicitar, ao lado dos vizinhos e com
                   RoTULO visivel, como eles. 🚨 Ele NAO manda mensagem:
                   depois do envio escreve a linha no campo, e quem manda
                   e a pessoa -- a mesma regra dos dois botoes ao lado. -->
              <BotaoFormularioInterno @inserir="inserirNoTexto" />

              <!-- 🚨 BOTÃO COM RÓTULO, não só ícone. `title` não é rótulo: o
                   balão do navegador demora cerca de um segundo e não existe
                   em toque. Foi esse o erro de 25/08 que escondeu o "Criar
                   grupo" desta mesma tela. -->
              <label class="botao botao--contorno" :class="{ 'botao--ocupado': enviandoArquivo }"
                     :title="`Anexar (até ${TETO_ANEXOS})`">
                <i class="bi bi-paperclip" aria-hidden="true"></i>
                Anexar
                <input
                  id="chat-campo-arquivo"
                  class="so-leitor"
                  type="file"
                  multiple
                  :disabled="enviandoArquivo || gravando"
                  @change="escolherArquivo"
                />
              </label>

              <button
                v-if="!gravando"
                class="botao botao--contorno"
                type="button"
                :disabled="enviandoArquivo"
                @click="comecarGravacao"
              >
                <i class="bi bi-mic" aria-hidden="true"></i>
                Gravar
              </button>

              <button
                class="botao botao--primario ci__sempre"
                :class="{ 'ci__enviar--tema': !!meuTema }"
                type="button"
                :disabled="enviando || enviandoArquivo || (!texto.trim() && !arquivos.length)"
                @click="enviar"
              >
                <span v-if="enviando || enviandoArquivo" class="girando"></span>
                {{ enviando || enviandoArquivo ? 'Enviando…' : 'Enviar' }}
                <TemaDesenho v-if="meuTema" :tema="meuTema" tipo="botao" />
              </button>
              <!-- ⚠️ A DICA SEGUE A PREFERÊNCIA (22/09). Ela dizia "Enter
                   envia" para todo mundo; com a preferência desligada, a tela
                   estaria prometendo o que a tecla não faz. -->
              <span class="apagado pequeno">
                {{ enterEnvia
                  ? 'Enter envia · Shift+Enter quebra linha'
                  : 'Ctrl+Enter envia · Enter quebra linha' }}
              </span>
            </div>
          </div>
        </template>
      </section>
    </div>

    <!-- 🔵 25/09: EDITAR A MINHA MENSAGEM (até 15 min). Classes `.modal`
         globais, definidas em `estilo/componentes.css` -- mesma UI da Caixa. -->
    <div v-if="editando" class="modal" @click.self="editando = null">
      <div class="modal__caixa" role="dialog" aria-modal="true" aria-label="Editar mensagem">
        <p class="modal__titulo">Editar mensagem</p>
        <p class="modal__texto pequeno">
          Dá para editar por {{ JANELA_EDITAR_MIN }} minutos depois de enviar.
        </p>
        <textarea v-model="editando.texto" class="campo__entrada" rows="4"
                  maxlength="4000"></textarea>
        <div class="modal__acoes">
          <button class="botao botao--contorno" type="button" @click="editando = null">
            Cancelar
          </button>
          <button class="botao botao--primario" type="button"
                  :disabled="!editando.texto.trim() || salvandoEdicao"
                  @click="salvarEdicaoChat">
            <span v-if="salvandoEdicao" class="girando"></span>
            Salvar
          </button>
        </div>
      </div>
    </div>

    <!-- TELA CHEIA (29/09) — clique em qualquer lugar fecha, mesmo padrão da
         Caixa de entrada. -->
    <!-- 🆕 09/12: o hub de anexos, EM MODAL (dele: "a tela fica espremida"). -->
    <HubAnexos v-if="hubAberto && sala" :sala-id="sala.id" @fechar="hubAberto = false" />

    <div v-if="emTelaCheia" class="cheia" @click="fecharCheia">
      <img :src="emTelaCheia" class="cheia__img" alt="imagem da conversa" />
      <button v-if="figurinhaAberta" class="botao botao--primario cheia__salvar" type="button"
              :disabled="salvandoFigurinha" @click.stop="salvarFigurinhaAberta">
        <i class="bi bi-bookmark-plus" aria-hidden="true"></i> Salvar figurinha
      </button>
      <button class="cheia__fechar" type="button" aria-label="Fechar">
        <i class="bi bi-x-lg" aria-hidden="true"></i>
      </button>
    </div>
  </div>
</template>

<style scoped>
/* ---- a barra alta de distinção (27/08) ----------------------------------
   🚨 O PEDIDO É DE DESENHO E A RAZÃO É DE RISCO. Ele mandou esta tela se
   parecer com a caixa de entrada do WhatsApp -- e quanto mais parecida, mais
   fácil escrever para o colega achando que é o cliente. A barra é o que torna
   a semelhança segura.

   ⚠️ ÂMBAR, NÃO VERMELHO. Vermelho é erro, e não há erro nenhum aqui: é
   contexto. Vermelho para o que é normal treina a equipe a ignorar vermelho.

   ⚠️ ALTA E LARGA de propósito: ela é a primeira coisa da tela, atravessa a
   largura toda e não rola junto -- aviso que sai de vista com a rolagem avisa
   só quem já sabia. */

/* ---- coluna de pessoas e grupos ----------------------------------------- */
/* ⚠️ `flex-wrap` desde 28/08: o botão de criar grupo voltou a ter texto, e
   sem quebra ele espremia a busca até o placeholder sumir na coluna estreita.
   Quebrar é o certo -- os dois continuam inteiros, um em cada linha. */
.ci__topo { display: flex; gap: var(--e-2); align-items: center; flex-wrap: wrap; }
.ci__topo .busca { flex: 1 1 12rem; }
.ci__lista { overflow-y: auto; min-height: 0; }

.ci__secao {
  margin: var(--e-3) 0 var(--e-1);
  padding: 0 var(--e-3);
  font-size: var(--txt-xs);
  text-transform: uppercase;
  letter-spacing: .06em;
  color: var(--texto-apagado);
}

.ci__sala {
  display: flex;
  align-items: center;
  gap: var(--e-3);
  width: 100%;
  padding: var(--e-2) var(--e-3);
  border: 0;
  background: none;
  text-align: left;
  cursor: pointer;
  font-family: var(--fonte);
}
.ci__sala:hover { background: var(--superficie-2); }
/* 🆕 09/12 (desenho aprovado, "lembra o Teams"): a sala aberta ganha a
   barra de acento à esquerda; a lista respira mais. */
.ci__sala--aberta { background: var(--acento-suave); box-shadow: inset 3px 0 0 var(--acento); }
.ci__sala--notas { border-bottom: var(--borda-fina) solid var(--borda); }

.ci__avatar {
  position: relative;
  flex: none;
  width: 44px;
  height: 44px;
  border-radius: var(--r-full);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: var(--txt-sm);
  font-weight: var(--peso-forte);
}
.ci__avatar--grupo { background: var(--superficie-3); color: var(--texto-fraco); }
.ci__avatar--notas { background: var(--acento-suave); color: var(--acento); border-radius: var(--r-md); }
/* 🆕 09/12: emoji SOZINHO sai grande, sem balão em volta. */
.balao--so-emoji { background: none; border-color: transparent; box-shadow: none; }
.balao--so-emoji .balao__texto { font-size: 44px; line-height: 1.1; }
/* 🔵 05/10: a foto preenche o círculo; a bolinha de estado vem depois no DOM
   e fica por cima. */
.ci__avatar-foto {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  border-radius: inherit;
}

/* O ponto de estado fica NO avatar, não numa coluna à parte: é sobre aquela
   pessoa, e ler os dois juntos é uma olhada só. */
.ci__estado {
  position: absolute;
  right: -1px;
  bottom: -1px;
  width: 11px;
  height: 11px;
  border-radius: var(--r-full);
  border: 2px solid var(--superficie);
}

.ci__corpo { flex: 1 1 auto; min-width: 0; display: flex; flex-direction: column; }
.ci__topo1 { display: flex; justify-content: space-between; gap: var(--e-2); }
/* 🆕 09/12: o recado do colega -- uma linha, cortada com reticências. */
.ci__recado, .ci__recado-cab {
  display: block;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-style: italic;
}
.ci__recado-cab { display: inline-block; max-width: 40ch; }
.ci__quem { display: contents; }
/* 🆕 17/12 (dele): o campo NÃO muda de tamanho; quando a frase não cabe, só
   ela corre, vai e volta, com pausa nas pontas para dar tempo de ler. */
.ci__recado-texto { display: inline-block; white-space: nowrap; }
.ci__recado-cab--corre, .ci__recado--corre { text-overflow: clip; }
.ci__recado-cab--corre .ci__recado-texto,
.ci__recado--corre .ci__recado-texto {
  animation: ci-recado-corre var(--ci-tempo, 8s) ease-in-out infinite alternate;
}
@keyframes ci-recado-corre {
  0%, 15% { transform: translateX(0); }
  85%, 100% { transform: translateX(calc(-1 * var(--ci-sobra, 0px))); }
}
@media (prefers-reduced-motion: reduce) {
  .ci__recado-cab--corre .ci__recado-texto,
  .ci__recado--corre .ci__recado-texto { animation: none; }
}
.ci__nome, .ci__previa {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ci__badge {
  flex: none;
  min-width: 20px;
  height: 20px;
  padding: 0 6px;
  border-radius: var(--r-full);
  background: var(--acento);
  color: var(--acento-texto);
  font-size: var(--txt-xs);
  line-height: 20px;
  text-align: center;
}

/* ---- separador de dia --------------------------------------------------- */
/* 🆕 09/12 (noite), dele: *"ainda vejo a faixa das conversas disputando campo
   com elas"* -- o fio de ponta a ponta e a margem alta saíram. Fica só a
   pílula, no centro, como no WhatsApp. */
.diario {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--e-3);
  margin: var(--e-2) 0;
  color: var(--texto-apagado);
  font-size: var(--txt-sm);
}
.diario__marca {
  /* 🆕 09/12, dele: a etiqueta "Hoje" disputava com a conversa -- agora é
     DIVISOR: fio dos dois lados e, no meio, o rótulo PREENCHIDO com o acento
     e letra branca. Menor que o balão, sem sombra, com respiro em volta. */
  flex: none;
  padding: 2px var(--e-3);
  border-radius: var(--r-full);
  background: var(--acento);
  color: var(--acento-texto);
  font-size: var(--txt-xs);
  font-weight: var(--peso-medio);
  letter-spacing: .02em;
}

/* Balão que continua o anterior: cola no de cima e perde o canto, como em
   qualquer mensageiro. */
.balao--seguida { margin-top: 2px; }

/* ---- emoji -------------------------------------------------------------- */
.emoji { position: relative; }
/* 09/12: a grade própria saiu; o `SeletorEmoji` posiciona a si mesmo a partir
   deste `.emoji` (por isso o `relative` fica). */

.colunas { display: flex; gap: var(--e-4); align-items: flex-start; }
.coluna { flex: 1 1 300px; min-width: 0; }
.coluna--larga { flex: 2 1 520px; }

/* ══ CELULAR (🔵 25/09) ═════════════════════════════════════════════════
   *"os mesmos recursos, porém somente os chats"*. A 390 px as duas colunas
   ficavam lado a lado com 103 e 177 px, sem nome nas conversas (medido na
   prévia de 25/09). Agora é UMA COISA POR VEZ: sem sala, a lista; com sala,
   só ela, ocupando a altura toda, e o "Voltar" (ou o do aparelho) traz a
   lista de volta.
   ⚠️ (17/12: a barra "Conversa interna." SAIU, a pedido dele.) Antes: ficava, também no celular: é ela que impede
   escrever para o colega achando que é o cliente (27/08). Só fica mais baixa.
   ⚠️ Nada daqui vale acima de 860 px: o computador fica como estava. */
@media (max-width: 860px) {
  .tela { display: flex; flex-direction: column; height: 100%; min-height: 0; }
  .tela > .colunas { flex: 1 1 auto; min-height: 0; }
  .colunas { flex-direction: column; align-items: stretch; gap: 0; }
  .colunas--com-sala > .coluna:not(.coluna--larga) { display: none; }
  .colunas:not(.colunas--com-sala) > .coluna--larga { display: none; }
  .coluna { flex: 1 1 auto; }
  .tela--com-sala .tela__cabecalho { display: none; }

  /* Com a sala aberta, as mensagens ficam com toda a altura que sobra e o
     campo de escrever fica sempre no rodapé. */
  .coluna--larga { display: flex; flex-direction: column; min-height: 0; }
  .coluna--larga > * { flex: none; }
  .coluna--larga > .baloes { flex: 1 1 auto; min-height: 0; max-height: none; }
  .salas { max-height: none; }
  /* A fileira de envio (emoji, rápidas, Anexar, Gravar, Enviar) quebra
     linha: numa só, o Enviar saía da tela (medido na prévia de 25/09). */
  .ci__envio { flex-wrap: wrap; }
  /* 🆕 17/12 (dele): a frase de "como se sente hoje" aparece no chat aberto
     também no celular. Medido em 390 px: na fileira do cabeçalho o campo dela
     ficava com largura ZERO. Aqui ela ganha uma linha própria, no pé do
     cabeçalho, sem mexer na fileira do nome e dos ícones. */
  .ci__cab--com-recado { position: relative; padding-bottom: calc(var(--e-3) + 1.4em); }
  .ci__cab--com-recado .ci__recado-cab {
    position: absolute; left: var(--e-4); right: var(--e-4); bottom: var(--e-2);
    display: block; max-width: none;
  }
  /* 🆕 17/12 (dele): no celular os botões ficam recolhidos até ele abrir. */
  .ci__envio > .ci__mais { display: inline-flex; }
  .ci__envio:not(.ci__envio--aberto) > *:not(.ci__mais):not(.ci__sempre) { display: none; }
  .ci__envio:not(.ci__envio--aberto) > .ci__sempre { margin-left: auto; }

  /* Alvos de toque: nada abaixo de 44 px. */
  .coluna .botao--icone,
  .coluna .botao--pequeno,
  .coluna :deep(.mr__botao) { min-height: 44px; min-width: 44px; }
  .coluna .botao { min-height: 44px; }
}

.salas { list-style: none; margin: 0; padding: 0; max-height: 45vh; overflow-y: auto; }
.sala {
  display: block;
  width: 100%;
  text-align: left;
  background: none;
  border: 0;
  border-top: 1px solid var(--borda, rgba(128, 128, 128, .25));
  padding: var(--e-3);
  cursor: pointer;
}
.sala:hover { background: rgba(128, 128, 128, .08); }
.sala--aberta { background: rgba(128, 128, 128, .14); }
.sala__topo { display: flex; justify-content: space-between; gap: var(--e-2); }
.sala__previa {
  margin: 2px 0 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.baloes {
  /* 13/11: a camada de arrastar e absoluta dentro desta area. */
  position: relative;
  display: flex;
  flex-direction: column;
  gap: var(--e-2);
  padding: var(--e-4);
  max-height: 52vh;
  overflow-y: auto;
}

/* 13/11: o alvo do arrasto -- a borda tracejada e o sinal de "solte aqui" que
   o navegador nao da sozinho. Mesma forma da Caixa de entrada, de proposito:
   mesmo gesto, mesmo desenho. */
.baloes--arrastando {
  outline: 2px dashed var(--acento);
  outline-offset: -4px;
}

.solte {
  position: absolute;
  inset: 0;
  z-index: 3;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--e-2);
  background: color-mix(in srgb, var(--superficie) 88%, transparent);
  color: var(--texto);
  font-weight: 600;
  text-align: center;
  padding: var(--e-4);
  pointer-events: none;
}

.solte .bi { font-size: 2rem; }
/* 🔵 25/09 (item G): visual igual ao da Caixa de entrada, pedido dele --
   "ajustar o painel interno visualmente igual ao do externo e as
   confirmações de envio e leitura tbm". Isto substitui a cor de acento
   genérica que havia antes (a nota de 22/09 dizia que verde era "cor do
   WhatsApp, e o chat interno não é WhatsApp" -- decisão anterior, revista
   agora por pedido dele, posterior e explícito). Mesmos tokens `--conversa-*`
   da Caixa, definidos em `estilo/tokens.css`. */
.balao {
  position: relative;
  max-width: min(72%, 520px);
  padding: 7px 11px 6px;
  border-radius: var(--conversa-raio);
  background: var(--conversa-balao);
  box-shadow: var(--sombra-1);
  line-height: 1.5;
}
.balao--dele {
  align-self: flex-start;
  border-top-left-radius: 0;
}
.balao--dele::before {
  content: "";
  position: absolute;
  left: calc(var(--conversa-bico) * -1);
  top: 0;
  border: var(--conversa-bico) solid transparent;
  border-left: 0;
  border-right-color: var(--conversa-balao);
  border-top-color: var(--conversa-balao);
}
.balao--minha {
  align-self: flex-end;
  background: var(--conversa-saida);
  border-top-right-radius: 0;
}
.balao--minha::before {
  content: "";
  position: absolute;
  right: calc(var(--conversa-bico) * -1);
  top: 0;
  border: var(--conversa-bico) solid transparent;
  border-right: 0;
  border-left-color: var(--conversa-saida);
  border-top-color: var(--conversa-saida);
}
.balao__rodape {
  margin: 2px 0 0;
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.balao__tique { margin-left: 3px; letter-spacing: -2px; }
.balao__lida { color: var(--conversa-lida); font-weight: var(--peso-forte); }
.balao__editada {
  background: none;
  border: 0;
  padding: 0;
  margin-left: 3px;
  font: inherit;
  color: inherit;
  cursor: pointer;
  text-decoration: underline dotted;
}
.balao__editada:hover { text-decoration: underline; }
.balao__apagada {
  color: var(--texto-apagado);
  font-style: italic;
  display: flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
}
.balao__revelar {
  background: none;
  border: 0;
  padding: 0;
  font: inherit;
  color: inherit;
  cursor: pointer;
  text-decoration: underline dotted;
  text-underline-offset: 2px;
}
.balao__revelar:hover { text-decoration: underline; }
.balao__marca { color: var(--texto-apagado); display: flex; gap: 4px; align-items: center; }
.balao__original {
  margin-top: var(--e-1);
  padding-left: var(--e-2);
  border-left: 2px solid var(--borda);
  color: var(--texto-apagado);
  white-space: pre-wrap;
}
.balao__acoes {
  position: absolute;
  top: -11px;
  right: var(--e-2);
  display: flex;
  gap: 2px;
  padding: 2px;
  background: var(--superficie);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-full);
  box-shadow: var(--sombra-2);
  opacity: 0;
  pointer-events: none;
  transform: translateY(3px);
  transition: opacity var(--tempo) var(--curva),
              transform var(--tempo) var(--curva);
}
.balao:hover .balao__acoes,
.balao:focus-within .balao__acoes {
  opacity: 1;
  pointer-events: auto;
  transform: none;
}
.balao__acao {
  border: 0;
  background: none;
  cursor: pointer;
  padding: 3px 6px;
  border-radius: var(--r-full);
  color: var(--texto-fraco);
  line-height: 1;
}
.balao__acao:hover { background: var(--superficie-2); color: var(--texto); }

/* ---- responder citando (29/09), mesmo padrão da Caixa de entrada -------- */
.balao__citada {
  border-left: 3px solid var(--acento-borda);
  padding: var(--e-1) var(--e-2);
  margin-bottom: var(--e-2);
  background: var(--superficie-2);
  border-radius: var(--r-sm);
  color: var(--texto-fraco);
  overflow-wrap: anywhere;
  cursor: pointer;
}
.balao--realcado { outline: 2px solid var(--acento); }

/* ---- buscar na conversa (16/10), mesmo desenho da Caixa de entrada ------ */
.botao--lupa[aria-expanded="true"] { color: var(--acento); }
.buscasala {
  display: flex;
  flex-direction: column;
  gap: var(--e-1);
  padding: var(--e-2) var(--e-4);
  border-bottom: var(--borda-fina) solid var(--borda);
}
.buscasala__linha { display: flex; align-items: center; gap: var(--e-2); }
.buscasala__linha .campo__entrada { flex: 1 1 auto; min-width: 0; }
.buscasala__conta { flex: none; min-width: 3.2em; text-align: right; }
.buscasala__aviso { align-self: flex-start; }
/* O mesmo amarelo do termo achado na Caixa: quem busca nas duas telas vê a
   mesma marca. */
.achado {
  background: rgba(255, 193, 7, .45);
  border-radius: 3px;
  font-weight: var(--peso-forte);
}
/* Todas as que casaram, e a que está "parada" agora, distinta das outras:
   sem isso, num fio longo, não se sabe qual das 7 é a "3". */
.balao--casa { outline: 1px solid var(--aviso-borda); }
.balao--atual { outline: 2px solid var(--acento); }

/* ---- reagir (16/10), mesmo desenho da Caixa de entrada ------------------ */
.reacoes {
  position: absolute;
  top: calc(100% + 4px);
  right: 0;
  display: flex;
  gap: 2px;
  padding: var(--e-1);
  background: var(--superficie);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-full);
  box-shadow: var(--sombra-2);
  z-index: var(--z-flutuante);
}
.reacoes__item {
  border: 0;
  background: none;
  cursor: pointer;
  font-size: 18px;
  line-height: 1;
  padding: 3px;
  border-radius: var(--r-full);
}
.reacoes__item:hover { background: var(--superficie-2); transform: scale(1.15); }
.reacoes__item--minha { background: var(--superficie-2); outline: 2px solid var(--acento); }
/* A reação pendurada no canto: dentro do balão viraria mais uma linha. O
   balão que a tem ganha a altura dela embaixo, senão ela cobre o próximo. */
.balao--com-reacao { margin-bottom: 12px; }
.balao__reacao {
  position: absolute;
  bottom: -10px;
  left: var(--e-3);
  display: flex;
  gap: 3px;
  line-height: 1.4;
}
.balao__reacao-item {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 1px 5px;
  background: var(--superficie);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-full);
  font-size: var(--txt-sm);
  cursor: default;
}
/* A minha fica marcada: num balão com três reações, sem isso ninguém sabe
   qual foi a sua -- e clicar de novo tiraria a de outra pessoa na cabeça de
   quem clica. */
.balao__reacao-item--minha { border-color: var(--acento); }
.balao__reacao-item em {
  font-style: normal;
  font-size: var(--txt-xs);
  color: var(--texto-apagado);
}

.citando {
  display: flex;
  align-items: center;
  gap: var(--e-2);
  padding: var(--e-2);
  border-left: 3px solid var(--acento);
  background: var(--acento-suave);
  border-radius: var(--r-sm);
}
.citando__texto {
  flex: 1 1 auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: var(--txt-sm);
  color: var(--texto-fraco);
}

/* ---- imagem em tela cheia (29/09), mesmo padrão da Caixa de entrada ----- */
.balao__imagem--clicavel { cursor: zoom-in; }
.cheia {
  position: fixed;
  inset: 0;
  z-index: var(--z-modal);
  background: rgba(0, 0, 0, .85);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: zoom-out;
}
.cheia__img { max-width: 92vw; max-height: 92vh; object-fit: contain; }
.cheia__salvar { position: absolute; bottom: var(--e-6, 32px); left: 50%; transform: translateX(-50%); min-height: 44px; }
/* O "+" da fileira de envio só existe no celular (regra no bloco de 860 px). */
.ci__mais { display: none; }
/* 🆕 17/12 (dele): figurinha um pouco menor que uma foto no balão. */
.balao__imagem.balao__imagem--figurinha { max-width: 150px; max-height: 150px; object-fit: contain; }
.cheia__fechar {
  position: absolute;
  top: var(--e-4);
  right: var(--e-4);
  border: 0;
  background: rgba(255, 255, 255, .15);
  color: #fff;
  width: 40px;
  height: 40px;
  border-radius: var(--r-full);
  cursor: pointer;
}

/* ---- chamar alguém com @ (27/08) ----------------------------------------
   ⚠️ Duas intensidades, e a diferença é de significado, não de gosto: a
   menção a OUTRA pessoa é informação ("chamaram a Erika"); a menção a MIM é
   chamado ("preciso responder"). Se as duas tivessem o mesmo peso, a segunda
   se perderia no meio da primeira. */
.mencao {
  background: none;
  color: var(--acento);
  font-weight: var(--peso-medio);
  border-radius: var(--r-sm);
  padding: 0 2px;
}
.mencao--eu {
  background: var(--acento-suave);
  color: var(--acento);
  font-weight: var(--peso-forte);
}

.campo--arroba { position: relative; }

/* A lista do `@` sobe acima do campo: abaixo ela sairia da tela, porque o
   compositor mora no rodapé. */
.arroba {
  position: absolute;
  bottom: calc(100% + var(--e-1));
  left: 0;
  z-index: var(--z-flutuante);
  min-width: 200px;
  max-height: 220px;
  overflow-y: auto;
  margin: 0;
  padding: var(--e-1);
  list-style: none;
  background: var(--superficie);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md);
  box-shadow: var(--sombra-2);
}
.arroba__item {
  display: block;
  width: 100%;
  min-height: var(--altura-toque);
  padding: 0 var(--e-3);
  border: 0;
  border-radius: var(--r-sm);
  background: none;
  color: var(--texto);
  font-family: inherit;
  font-size: var(--txt-md);
  text-align: left;
  cursor: pointer;
}
.arroba__item:hover,
.arroba__item--aqui { background: var(--acento-suave); color: var(--acento); }

.chamados { flex-wrap: wrap; gap: var(--e-1); margin: 0; }
.chamados__chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px var(--e-2);
  border: var(--borda-fina) solid var(--acento-borda);
  border-radius: var(--r-full);
  background: var(--acento-suave);
  color: var(--acento);
  font-family: inherit;
  font-size: var(--txt-sm);
  cursor: pointer;
}

.balao__autor { margin: 0 0 2px; color: var(--texto-fraco); font-weight: var(--peso-forte); }
.balao__texto { margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; }

/* ---- anexo (22/09) --------------------------------------------------------
   ⚠️ `max-width: 100%` e `height: auto` juntos: sem os dois, um print de
   3000 px de largura estoura o balão e empurra a conversa inteira para o
   lado. Os tokens são os mesmos do resto da tela -- token inventado cai no
   valor de emergência em silêncio, e isso já aconteceu aqui. */
.balao__imagem {
  display: block;
  max-width: 100%;
  height: auto;
  border-radius: var(--r-md);
  margin-bottom: var(--e-1);
}

.balao__audio { display: block; width: 100%; margin-bottom: var(--e-1); }
/* 🆕 10/12: o lugar da imagem que ainda está chegando, e o topo da sala. */
.balao__imagem--carregando { width: 220px; height: 160px; background: var(--superficie-2); }
.anteriores { display: flex; justify-content: center; padding: var(--e-2) 0; }

.balao__arquivo {
  display: flex;
  align-items: center;
  gap: var(--e-2);
  padding: var(--e-2);
  margin-bottom: var(--e-1);
  border: var(--borda-fina);
  border-radius: var(--r-sm);
  text-decoration: none;
  color: inherit;
  /* O nome longo encolhe em vez de esticar o balão. */
  overflow-wrap: anywhere;
}

.anexo-escolhido { align-items: center; gap: var(--e-2); margin: 0 0 var(--e-2); }

.gravando { align-items: center; gap: var(--e-2); margin: 0 0 var(--e-2); }

/* O ponto vermelho é o que diz "está ligado" sem depender de ler o texto. */
.gravando__ponto {
  width: 10px;
  height: 10px;
  border-radius: var(--r-full);
  background: var(--erro);
}

.botao--ocupado { opacity: 0.6; pointer-events: none; }

.chip--pequeno { font-size: var(--txt-xs); padding: 1px 6px; }

.grupo__novo {
  padding: var(--e-3);
  border: 1px dashed var(--borda-forte, var(--borda));
  border-radius: var(--r-sm);
  background: var(--superficie-2);
}
.grupo__opcao {
  display: flex;
  align-items: center;
  gap: var(--e-2);
  padding: 3px 0;
  cursor: pointer;
}
.grupo__opcao input { width: 17px; height: 17px; accent-color: var(--acento); }
.linha--quebra { flex-wrap: wrap; gap: var(--e-2); }
textarea.campo__entrada { resize: vertical; }

/* ---- 🆕 17/12 (dele): A BARRA DO CHAT NA COR DO MENU LATERAL ----------------
   *"na barra que fica do chat interno, que tem o nome, status e botões, a cor
   do menu lateral tbm - se for tema, o mesmo vale"*. As cores são as do menu
   da pessoa (`--menu-*`), então acompanham a Aparência dela. */
.ci__cab {
  position: relative;
  background: var(--menu-fundo);
  color: var(--menu-texto-forte);
  border-radius: var(--r-lg) var(--r-lg) 0 0;
}
.ci__cab strong { color: var(--menu-texto-forte); }
.ci__cab .ci__recado-cab { color: var(--menu-texto); }
.ci__cab .botao--fantasma { color: var(--menu-texto); }
.ci__cab .botao--fantasma:hover:not(:disabled) { background: var(--menu-hover); color: var(--menu-texto-forte); }
.ci__cab .botao--fantasma:disabled { opacity: .45; }
.ci__cab .chip--aviso { background: transparent; color: var(--menu-texto-forte); border-color: var(--menu-borda); }

/* ---- 🆕 17/12: TEMA DE ÉPOCA NA MINHA TELA (mockup aprovado) ---------------- */
.coluna--larga { position: relative; }
.ci__cab--tema::after {
  content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 3px;
  background: var(--tema-fio, none);
}
.ci__quadro--tema {
  overflow: visible;
  box-shadow: 0 0 0 1px color-mix(in srgb, var(--tema-1, transparent) 40%, transparent),
              0 0 0 3px var(--superficie),
              0 0 0 4px color-mix(in srgb, var(--tema-3, transparent) 50%, transparent);
}
.ci__canto-tema { position: absolute; top: -13px; right: -13px; z-index: var(--z-conteudo); }
.ci__avatar :deep(.tema-desenho--enfeite) { z-index: var(--z-conteudo); }
/* 🆕 18/12: o avatar do colega no TOPO da conversa direta (foto clicável ou iniciais). */
.ci__cab-avatar {
  flex: none; width: 36px; height: 36px; border-radius: var(--r-full); overflow: hidden;
  display: inline-flex; align-items: center; justify-content: center;
  color: #fff; font-size: var(--txt-xs); font-weight: var(--peso-forte); user-select: none;
}
.ci__cab-foto {
  display: block; width: 100%; height: 100%; padding: 0; border: 0;
  background: transparent; cursor: zoom-in;
}
.ci__cab-foto img { display: block; width: 100%; height: 100%; object-fit: cover; }
.ci__cab-foto:focus-visible { outline: 2px solid var(--menu-texto-forte); outline-offset: -2px; }
.ci__enviar--tema {
  display: inline-flex; align-items: center; gap: var(--e-2);
  background: var(--tema-botao, var(--acento));
  border-color: transparent;
  box-shadow: 0 0 0 1.5px var(--superficie), 0 0 0 3px var(--tema-3, transparent);
}
.ci__winks { position: relative; display: inline-flex; }
.ci__bandeja {
  position: absolute; left: 0; bottom: calc(100% + var(--e-2)); z-index: var(--z-flutuante);
  width: min(340px, 86vw); padding: var(--e-3);
  background: var(--superficie); border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md); box-shadow: var(--sombra-2);
}
.ci__bandeja-titulo { margin: 0 0 var(--e-2); font-weight: var(--peso-forte); font-size: var(--txt-sm); }
.ci__bandeja-grade { display: grid; grid-template-columns: repeat(4, 1fr); gap: var(--e-2); }
.ci__bandeja-nota { margin: var(--e-2) 0 var(--e-1); }
.ci__wink {
  display: flex; flex-direction: column; align-items: center; gap: var(--e-1);
  padding: var(--e-2) var(--e-1); font: inherit; font-size: var(--txt-xs); color: var(--texto);
  background: var(--fundo); border: var(--borda-fina) solid var(--borda); border-radius: var(--r-md); cursor: pointer;
}
.ci__wink:hover { border-color: var(--acento-borda); }
.ci__mudo { display: flex; align-items: center; gap: var(--e-2); color: var(--texto-fraco); }
.ci__wink-nota {
  margin: 0; display: flex; align-items: center; gap: var(--e-2); flex-wrap: wrap;
  font-size: var(--txt-sm);
}
.ci__cena { position: absolute; inset: 0; overflow: hidden; pointer-events: none; z-index: var(--z-rolagem); }
.ci__peca { position: absolute; display: inline-flex; }
.ci__peca--chuva { animation: ci-wink-chuva 2s linear both; }
.ci__peca--salto { animation: ci-wink-salto 3s ease-out both; }
.ci__peca--balanco { transform-origin: 50% 0; animation: ci-wink-balanco .7s ease-in-out 4, ci-wink-some 3s linear both; }
.ci__peca--risco { animation: ci-wink-risco 2.6s ease-in both; }
.ci__peca--sobe { animation: ci-wink-sobe 3s ease-out both; }
.ci__peca--explode { transform-origin: 50% 50%; animation: ci-wink-explode 1.6s ease-out both; }
.ci__peca--gira { animation: ci-wink-gira 3s linear both; }
.ci__peca--brilho { animation: ci-wink-brilho 3s ease-out both; }
@keyframes ci-wink-sobe { from { transform: translateY(40px); opacity: 0; } 15% { opacity: 1; } to { transform: translateY(-420px); opacity: 0; } }
@keyframes ci-wink-explode { 0% { transform: scale(.1); opacity: 0; } 30% { opacity: 1; } 70% { transform: scale(1.15); opacity: 1; } 100% { transform: scale(1.4); opacity: 0; } }
@keyframes ci-wink-gira { 0% { transform: rotate(0) scale(.5); opacity: 0; } 15% { opacity: 1; transform: rotate(60deg) scale(1); } 85% { opacity: 1; } 100% { transform: rotate(360deg) scale(1); opacity: 0; } }
@keyframes ci-wink-brilho { 0%, 40% { opacity: 0; transform: scale(.3); } 65% { opacity: 1; transform: scale(1.3); } 100% { opacity: 0; transform: scale(1.7) translateY(-20px); } }
/* os cantos e o fundo pontilhado do tema (mockup de Natal aprovado) */
.ci__canto-baixo-tema { position: absolute; bottom: -10px; left: -10px; z-index: var(--z-conteudo); }
.ci__quadro--tema .baloes {
  background-image: radial-gradient(circle, color-mix(in srgb, var(--tema-1, transparent) 14%, transparent) 1.2px, transparent 1.6px),
                    radial-gradient(circle, color-mix(in srgb, var(--tema-2, transparent) 12%, transparent) 1px, transparent 1.4px);
  background-size: 90px 110px, 130px 150px;
  background-position: 20px 30px, 70px 90px;
}
@keyframes ci-wink-chuva { from { transform: translateY(-24px) rotate(0); opacity: 0; } 12% { opacity: 1; } to { transform: translateY(420px) rotate(240deg); opacity: 0; } }
@keyframes ci-wink-salto { 0% { transform: translateY(160px) scale(.3); opacity: 0; } 35% { transform: translateY(0) scale(1.1); opacity: 1; } 50% { transform: scale(1); } 85% { opacity: 1; } 100% { opacity: 0; } }
@keyframes ci-wink-balanco { 0%, 100% { transform: rotate(-20deg); } 50% { transform: rotate(20deg); } }
@keyframes ci-wink-some { 0%, 80% { opacity: 1; } 100% { opacity: 0; } }
@keyframes ci-wink-risco { from { transform: translate(-60px, 40px); opacity: 0; } 15% { opacity: 1; } to { transform: translate(720px, -140px); opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .ci__peca { animation: none; } }
@media (max-width: 860px) {
  /* no celular o quadro vai de borda a borda: o canto fica para dentro, senão cria rolagem lateral */
  .ci__canto-tema { top: -8px; right: 4px; }
  .ci__canto-baixo-tema { display: none; }
  .ci__quadro--tema { box-shadow: none; }
}
</style>
