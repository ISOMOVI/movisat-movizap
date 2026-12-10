<script setup>
/* ============================================================================
   EML_1.1 — E-mail
   ----------------------------------------------------------------------------
   🚨 NUNCA SE MISTURA COM O WHATSAPP (decisão do usuário em 10/08). Caixa
   própria, marcadores próprios, tela própria. Nada aqui entra na caixa de
   entrada de conversas, e vice-versa.

   Ela mora no MoviZap por dois motivos: atender, e SOMAR CADASTRO -- o
   remetente identifica a empresa, e 788 dos 944 clientes ativos já têm e-mail
   no cadastro. 442 deles não têm WhatsApp alcançável: é aqui que se fala com
   quem o WhatsApp não alcança.

   ⚠️ ELA LÊ E RESPONDE (atualizado em 28/08). O `gmail.send` já está em
   `google_auth.ESCOPO_CAIXA`, e a tela tem Responder, Encaminhar e o atalho
   `r`. Este comentário dizia "em construção... responder exige o escopo
   gmail.send" muito depois de o escopo ter entrado -- e a tela repetia isso
   para o usuário, em texto fixo no cabeçalho.
   ============================================================================ */
import { ref, computed, nextTick, onMounted, onUnmounted } from 'vue'

import { api, pedirBlob, ErroDeApi } from '../api/cliente.js'
import { corDaInicial as corDe, iniciais as iniciaisDe } from '../util/avatar.js'
import AjudaDaTela from '../componentes/AjudaDaTela.vue'
import { codigosPermitidos } from '../estado/sessao.js'

const marcadores = ref([])
const mensagens = ref([])
const aberta = ref(null)
/* 🚨 VAZIO, não 'INBOX'. Quem diz em que LUGAR estou é `caixaAtual`; o
   marcador é etiqueta, e começar numa etiqueta filtrava a caixa toda por ela.
   Vazio = "sem filtro de etiqueta", e o backend pula o `EXISTS` quando vem
   assim. */
const marcadorAtual = ref('')

/* O nome do LUGAR onde estou, mais a etiqueta se houver uma escolhida. */
const NOMES_DE_CAIXA = {
  entrada: 'Entrada', enviados: 'Enviados',
  arquivadas: 'Arquivadas', lixeira: 'Lixeira',
  // 🆕 09/12: rascunhos vêm do Gmail; agendados são a fila do MoviZap (E5).
  rascunhos: 'Rascunhos', agendados: 'Agendados',
}
// 🔵 17/09: as duas abas que faltavam -- "arquivada" existia desde sempre
// sem tela nenhuma para ver de novo, e "sumiu do Gmail" não era detectado.
const caixaAtual = ref('entrada')
const busca = ref('')
const carregando = ref(false)

/* O menu de pastas recolhe, como no Gmail. Fica guardado porque quem recolhe
   quer que continue recolhido amanhã -- e não é preferência que valha uma
   coluna no banco. */
const menuAberto = ref(localStorage.getItem('movizap.email.menu') !== 'fechado')
/* ⚠️ SÓ LEITURA HOJE. O escopo concedido é `gmail.readonly`: escrever exige
   outro consentimento. Os botões aparecem para a tela ser a tela final, e
   dizem por que não funcionam -- em vez de sumirem e a pessoa procurar. */
/* ---- escrever -------------------------------------------------------------
   🚨 UMA MENSAGEM POR VEZ, de propósito. Não existe campo de lista nem rota
   que receba vários destinatários: e-mail enviado não volta, e disparo é
   outro produto -- a mesma regra que já vale no WhatsApp. */
const escrevendo = ref(false)
const rascunho = ref({ para: '', cc: '', cco: '', assunto: '', corpo: '', responder_a: null })
/* Cc e Cco começam escondidos, como no Gmail: a maioria dos e-mails não usa,
   e dois campos vazios a mais atrapalham quem só quer responder. */
const mostrarCopias = ref(false)
const editor = ref(null)
const anexos = ref([])
const subindo = ref(false)

async function anexar(evento) {
  const arquivos = Array.from(evento.target.files || [])
  subindo.value = true
  for (const f of arquivos) {
    const dados = new FormData()
    dados.append('arquivo', f)
    try {
      /* Sobe direto por fetch: `api.post` manda JSON, e FormData precisa que
         o navegador monte o `boundary` sozinho -- definir Content-Type à mão
         quebra o upload de um jeito que só aparece no servidor. */
      const r = await fetch('/api/email/anexo', {
        method: 'POST',
        headers: { Authorization: `Bearer ${localStorage.getItem('movizap.token')}` },
        body: dados,
      })
      if (!r.ok) throw new Error()
      anexos.value.push(await r.json())
    } catch {
      erro.value = `Não consegui subir ${f.name}.`
    }
  }
  subindo.value = false
  evento.target.value = ''
}

function tirarAnexo(id) {
  anexos.value = anexos.value.filter((a) => a.id !== id)
}

function tamanho(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1048576) return `${Math.round(bytes / 1024)} KB`
  return `${(bytes / 1048576).toFixed(1)} MB`
}

/* ⚠️ `execCommand` está marcado como obsoleto há anos, mas funciona em todos
   os navegadores atuais e não tem substituto padronizado -- o `Editing API`
   nunca saiu do papel. A alternativa seria uma biblioteca de editor, que
   sozinha pesa mais que todo o nosso bundle. Quando quebrar, troca-se. */
function formatar(comando, valor = null) {
  document.execCommand(comando, false, valor)
  editor.value?.focus()
}

function inserirLink() {
  const url = prompt('Endereço do link:')
  if (url) formatar('createLink', url)
}

/* O que vai no envio: HTML do editor + versão em texto, na mesma mensagem.
   Quem lê sem HTML recebe o texto; ninguém recebe tag crua. */
function corpoDoEditor() {
  const el = editor.value
  if (!el) return { html: '', texto: rascunho.value.corpo || '', inline: [] }
  /* 🆕 09/12 (E4): a imagem colada no corpo aparece por um endereço local;
     no envio ela vira `cid:` e segue como parte relacionada. Só vai a que
     ainda está no texto -- apagou do editor, não vai. */
  const copia = document.createElement('div')
  copia.innerHTML = el.innerHTML
  const usados = []
  copia.querySelectorAll('img[data-cid]').forEach((img) => {
    usados.push(img.dataset.cid)
    img.setAttribute('src', `cid:${img.dataset.cid}`)
    img.removeAttribute('data-cid')
  })
  return { html: copia.innerHTML, texto: el.innerText,
           inline: inlines.value.filter((i) => usados.includes(i.cid)).map((i) => ({ id: i.id, cid: i.cid })) }
}

const FERRAMENTAS = [
  { i: 'bi-type-bold', c: 'bold', t: 'Negrito' },
  { i: 'bi-type-italic', c: 'italic', t: 'Itálico' },
  { i: 'bi-type-underline', c: 'underline', t: 'Sublinhado' },
  { sep: true },
  { i: 'bi-list-ul', c: 'insertUnorderedList', t: 'Lista' },
  { i: 'bi-list-ol', c: 'insertOrderedList', t: 'Lista numerada' },
  { sep: true },
  { i: 'bi-text-left', c: 'justifyLeft', t: 'Alinhar à esquerda' },
  { i: 'bi-text-center', c: 'justifyCenter', t: 'Centralizar' },
  { i: 'bi-text-right', c: 'justifyRight', t: 'Alinhar à direita' },
  { sep: true },
  { i: 'bi-quote', c: 'formatBlock', v: 'blockquote', t: 'Citação' },
  { i: 'bi-eraser', c: 'removeFormat', t: 'Limpar formatação' },
]
const enviando = ref(false)

function novaMensagem() {
  rascunho.value = { id: null, para: '', cc: '', cco: '', assunto: '', corpo: '', responder_a: null }
  inlines.value = []
  agendando.value = false
  mostrarCopias.value = false
  escrevendo.value = true
}

function responder(encaminhar = false) {
  if (!aberta.value) return
  const a = aberta.value
  mostrarCopias.value = false
  agendando.value = false
  rascunho.value = {
    id: null, cc: '', cco: '',
    para: encaminhar ? '' : (a.remetente || ''),
    assunto: (encaminhar ? 'Enc: ' : 'Re: ') + (a.assunto || '').replace(/^(Re|Enc):\s*/i, ''),
    corpo: `\n\n--- Em ${new Date(a.enviado_em).toLocaleString('pt-BR')}, ${a.remetente} escreveu:\n${a.texto || ''}`,
    // Só a resposta encaixa na conversa existente; encaminhar abre fio novo.
    responder_a: encaminhar ? null : a.id,
  }
  escrevendo.value = true
}

async function mandar(agendarPara = null) {
  enviando.value = true
  erro.value = ''
  try {
    const c = corpoDoEditor()
    /* 🆕 09/12 (E5): sai pela fila -- `desfazer` (10 s, com o botão à vista)
       ou `agendar_para`. O rascunho do Gmail, se havia, é descartado. */
    const { id: rascunhoId, ...campos } = rascunho.value
    ultimoEnvio = { rascunho: { ...rascunho.value, id: null }, html: editor.value ? editor.value.innerHTML : '' }
    const r = await api.post('/api/email/enviar',
                             { ...campos, corpo: c.texto, html: c.html, inline: c.inline,
                               conta_id: contaAtual.value,
                               anexos: anexos.value.map((a) => a.id),
                               desfazer: !agendarPara, agendar_para: agendarPara })
    anexos.value = []
    escrevendo.value = false
    agendando.value = false
    if (rascunhoId) {
      api.del(`/api/email/rascunhos/${encodeURIComponent(rascunhoId)}?conta_id=${contaAtual.value}`).catch(() => {})
    }
    if (r && r.tipo === 'desfazer') {
      comecarDesfazer(r)
    } else if (r && r.tipo === 'agendado') {
      recado.value = `Agendado para ${new Date(r.enviar_em).toLocaleString('pt-BR')}.`
    } else {
      recado.value = 'Enviado.'
      await carregar()
    }
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui enviar.'
  } finally {
    enviando.value = false
  }
}

/* ---- vincular ao cadastro -------------------------------------------------
   🚨 É O OBJETIVO: o e-mail existir aqui para SOMAR CADASTRO. Sem isto o
   painel identifica só quem casa sozinho e o resto morre como mensagem. */
const buscaEmpresa = ref('')
const achados = ref([])

async function procurarEmpresa() {
  if (buscaEmpresa.value.trim().length < 2) { achados.value = []; return }
  try {
    const r = await api.get(
      `/api/conversas/buscar-empresa?termo=${encodeURIComponent(buscaEmpresa.value)}`)
    achados.value = r.itens || []
  } catch { achados.value = [] }
}

async function vincular(clienteId) {
  try {
    const r = await api.post(`/api/email/mensagens/${aberta.value.id}/vincular`,
                             { cliente_id: clienteId })
    recado.value = `Vinculado a ${r.cliente} — ${r.mensagens} mensagem(ns) deste remetente.`
    buscaEmpresa.value = ''
    achados.value = []
    await abrir(aberta.value.id)
    await carregar()
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui vincular.'
  }
}

/* ---- assinatura ----------------------------------------------------------
   🚨 A IMAGEM VOLTOU PARA A TELA EM 27/08. Ele perguntou onde ela tinha ido
   parar; o backend estava inteiro desde a migração 017 -- a rota de subir, a
   de tirar, a pasta por atendente e o `enviar._assinatura()` que embute o
   arquivo por CID. **Faltava só o controle aqui**, e sem ele o recurso existia
   e ninguém podia usar.

   ⚠️ A IMAGEM NÃO SUBSTITUI O HTML: o e-mail sai com os dois. O HTML é o texto
   (nome, cargo, telefone); a imagem é o logo. */
const assinatura = ref('')
const editandoAssinatura = ref(false)
const temImagem = ref(false)
const imagemNome = ref('')

async function carregarAssinatura() {
  try {
    const r = await api.get('/api/eu/assinatura')
    assinatura.value = r.html || ''
    temImagem.value = Boolean(r.tem_imagem)
    imagemNome.value = r.imagem_nome || ''
  } catch {}
}
async function salvarAssinatura() {
  await api.put('/api/eu/assinatura', { html: assinatura.value })
  editandoAssinatura.value = false
  recado.value = 'Assinatura salva.'
}

/* ⚠️ NÃO passa pelo `api.post`, que serializa JSON. Arquivo vai por `FormData`,
   e aí o navegador monta o `Content-Type` com o boundary sozinho -- definir o
   cabeçalho na mão quebra o upload em silêncio, com o servidor recebendo corpo
   vazio. Mesma armadilha do anexo da conversa. */
async function subirImagem(evento) {
  const arquivo = evento.target.files && evento.target.files[0]
  evento.target.value = ''            // deixa reenviar o mesmo arquivo
  if (!arquivo) return
  erro.value = ''
  const corpo = new FormData()
  corpo.append('arquivo', arquivo)
  try {
    /* Mesmo caminho do anexo, logo acima: `fetch` direto para o navegador
       montar o `boundary`. */
    const r = await fetch('/api/eu/assinatura/imagem', {
      method: 'POST',
      headers: { Authorization: `Bearer ${localStorage.getItem('movizap.token')}` },
      body: corpo,
    })
    if (!r.ok) {
      /* O backend recusa com motivo (não é imagem, passa de 2 MB, conta sem
         linha em `atendente`) -- mostrar "não consegui" perderia o porquê. */
      const detalhe = await r.json().catch(() => ({}))
      throw new ErroDeApi(detalhe.detail || 'O servidor recusou a imagem.', r.status, '')
    }
    /* 🚨 RELÊ EM VEZ DE CONFIAR NO 200. O backend confere o disco antes de
       dizer que a imagem existe -- é ele quem sabe se ela vale. */
    await carregarAssinatura()
    recado.value = 'Imagem da assinatura salva.'
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui subir a imagem.'
  }
}

async function tirarImagem() {
  if (!confirm('Tirar a imagem da assinatura?\n\nO texto continua como está.')) return
  try {
    await api.del('/api/eu/assinatura/imagem')
    await carregarAssinatura()
    recado.value = 'Imagem removida.'
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui tirar a imagem.'
  }
}

function alternarMenu() {
  menuAberto.value = !menuAberto.value
  localStorage.setItem('movizap.email.menu', menuAberto.value ? 'aberto' : 'fechado')
}
const erro = ref('')
const recado = ref('')

/* ---- anexo recebido ------------------------------------------------------
   Os bytes ficam no Google e são buscados no clique. Ver `gmail.anexo`.

   ⚠️ NÃO DÁ PARA USAR <a href="/api/...">: o token vive no cabeçalho
   Authorization e o navegador não manda cabeçalho em navegação -- o download
   voltaria 401 e o atendente veria uma página de erro sem explicação. Por isso
   o binário vem por `pedirBlob` e vira object URL. É a mesma razão pela qual a
   mídia do WhatsApp não usa <img src>. */
const baixando = ref(null)

// `tamanho()` já existe acima, usada pelo anexo de RASCUNHO. Reaproveitada.

async function baixarAnexo(indice, anexo) {
  if (baixando.value !== null) return
  baixando.value = indice
  erro.value = ''
  try {
    const blob = await pedirBlob(
      `/api/email/mensagens/${aberta.value.id}/anexo/${indice}`)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = anexo.nome || `anexo-${indice}`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui baixar.'
  } finally {
    baixando.value = null
  }
}

/* 🚨 A API do Gmail devolve identificador interno: `INBOX`, `CATEGORY_UPDATES`,
   `UNREAD`. Ninguém que abre uma caixa de e-mail deveria descobrir que existe
   uma API por trás -- aqui eles viram nome de gente. */
/* 🚨 22/10: a mensagem que sumiu do Gmail não aceita NENHUMA escrita lá --
   `modify` devolve 404 e o painel mostra 503. Antes de hoje ela ficava presa
   na aba Entrada; agora está na Lixeira, ao lado do botão "Restaurar", e esse
   botão ficava colado num aviso dizendo que restaurar não dá. Um `computed` só
   governa as quatro ações, para não haver quatro condições divergindo. */
const semEscritaNoGmail = computed(() => Boolean(aberta.value?.sumida_do_gmail_em))

const NOMES = {
  INBOX: 'Caixa de entrada',
  SENT: 'Enviados',
  STARRED: 'Com estrela',
  IMPORTANT: 'Importantes',
  UNREAD: 'Não lidas',
}

/* Lixo, rascunho e as CATEGORIAS internas do Gmail não aparecem: são
   classificação automática dele, não organização de quem atende.

   🚨 AS ESTRELAS COLORIDAS TAMBÉM SAEM (27/08). O Gmail tem 12 marcadores de
   estrela — `YELLOW_STAR`, `RED_STAR`, `BLUE_INFO`… — e todos significam a
   MESMA lista que o `STARRED` já mostra como "Com estrela". Ele viu o
   `YELLOW_STAR` cru na tela e pediu o nome legível; mas dois itens chamados
   "Com estrela" seriam pior que um id feio. Fica o `STARRED`, que é o que o
   Gmail chama de "Com estrela" na barra lateral dele. */
const ESTRELAS_DO_GMAIL = [
  'YELLOW_STAR', 'ORANGE_STAR', 'RED_STAR', 'PURPLE_STAR', 'BLUE_STAR',
  'GREEN_STAR', 'YELLOW_BANG', 'ORANGE_GUILLEMET', 'RED_BANG',
  'PURPLE_QUESTION', 'BLUE_INFO', 'GREEN_CHECK',
]
/* 🚨 22/10: `INBOX` e `SENT` ENTRARAM NESTA LISTA porque viraram CAIXA, não
   etiqueta (*"enviadas devem ter seu proprio grupo, igual no Gmail"*). Antes
   "Entrada" aparecia em dois controles ao mesmo tempo, e a tela mandava os
   dois juntos -- era isso que escondia 11 enviadas dentro da Lixeira. */
const ESCONDIDOS = ['SPAM', 'TRASH', 'CHAT', 'DRAFT', 'INBOX', 'SENT',
                    ...ESTRELAS_DO_GMAIL]

function rotulo(m) {
  return NOMES[m.id_externo] || m.nome
}

const ondeEstou = computed(() => {
  const lugar = NOMES_DE_CAIXA[caixaAtual.value] || 'Entrada'
  const etiqueta = marcadorAtual.value
  if (!etiqueta) return lugar
  return `${lugar} › ${NOMES[etiqueta] || etiqueta}`
})

const visiveis = computed(() =>
  marcadores.value
    .filter((m) => !ESCONDIDOS.includes(m.id_externo))
    .filter((m) => !m.id_externo.startsWith('CATEGORY_'))
    .sort((a, b) => {
      // Caixa de entrada e Enviados primeiro; os seus marcadores depois.
      const ordem = ['INBOX', 'SENT', 'STARRED', 'IMPORTANT', 'UNREAD']
      const ia = ordem.indexOf(a.id_externo)
      const ib = ordem.indexOf(b.id_externo)
      if (ia !== ib) return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib)
      return rotulo(a).localeCompare(rotulo(b))
    }),
)

/* 🚨 AS DUAS FUNÇÕES SAÍRAM DAQUI EM 25/08. Viviam neste arquivo, e quando a
   caixa de entrada precisou do mesmo avatar, copiar teria criado duas versões
   da mesma regra. Agora vivem em `util/avatar.js` e recebem o NOME, não a
   mensagem -- assim servem contato, atendente e remetente sem saber o que
   cada tela chama de quê. */
function iniciais(m) {
  return iniciaisDe(m.remetente_nome || m.remetente)
}

function corDaInicial(m) {
  return corDe(m.remetente || m.remetente_nome)
}

/* ---- as caixas de quem está logado --------------------------------------
   🚨 QUEM NÃO CONECTOU CAIXA NENHUMA PRECISA SABER DISSO. Desde a migração
   030 a tela só mostra as caixas de quem entrou -- antes mostrava a do owner
   para qualquer um. Sem esta verificação, a pessoa nova abriria uma tela
   silenciosamente vazia e concluiria que o e-mail está quebrado. */
const caixas = ref([])

/* ---- seleção e estrela (25/08) -------------------------------------------
   Pedido do usuário: *"o recurso de 'estrela' do gmail não poderíamos ter?
   selecionar, botão de leitura de e-mails, etc"*. Nada disto pediu
   consentimento novo -- o escopo já é `gmail.modify`. */
/* ---- qual caixa está em uso (25/08) --------------------------------------
   🚨 A CAIXA ATIVA PRECISA SER ÓBVIA, e foi o que o usuário pediu com todas
   as letras: *"só precisa ficar evidente qual é a que estão usando"*. Cada
   atendente vê as caixas que ELE conectou (migração 030) -- a dele e, por
   exemplo, o `sac@` numa segunda aba.

   ⚠️ `conta_id` vai em TODA leitura e no envio. O backend recusa envio sem
   caixa escolhida quando há mais de uma: "pega a primeira" era o defeito que
   mandaria o e-mail pelo endereço errado, calado. */
const contaAtual = ref(null)

const caixaAtiva = computed(
  () => caixas.value.find((c) => c.id === contaAtual.value) || null,
)

/* A cor é derivada do endereço: a mesma caixa tem a mesma faixa todo dia, e é
   ela que o olho usa para saber onde está antes de ler o endereço. */
function corDaCaixa(conta) {
  return corDe(conta.endereco)
}

async function trocarCaixa(id) {
  if (contaAtual.value === id) return
  contaAtual.value = id
  localStorage.setItem('movizap.email.caixa', String(id))
  aberta.value = null
  marcadas.value = []
  marcadorAtual.value = ''
  caixaAtual.value = 'entrada'
  await carregarMarcadores()
  await carregar()
}

const marcadas = ref([])
const aplicandoLote = ref(false)

function alternarMarcada(id) {
  marcadas.value = marcadas.value.includes(id)
    ? marcadas.value.filter((m) => m !== id)
    : [...marcadas.value, id]
}

const todasMarcadas = computed(
  () => mensagens.value.length > 0
    && mensagens.value.every((m) => marcadas.value.includes(m.id)),
)

function alternarTodas() {
  marcadas.value = todasMarcadas.value ? [] : mensagens.value.map((m) => m.id)
}

async function alternarEstrela(m) {
  /* ⚠️ Vira na tela ANTES da resposta: estrela é clique de meio segundo, e
     esperar o Gmail para o ícone mudar faz a pessoa clicar de novo. Se falhar,
     desfaz e diz. */
  const antes = m.estrela
  m.estrela = !antes
  try {
    await api.post(`/api/email/mensagens/${m.id}/estrela?ligada=${!antes}`)

    /* 🚨 DENTRO DE "COM ESTRELA", TIRAR A ESTRELA TIRA DA LISTA (27/08).
       Ele viu e apontou: *"tirar estrela não removeu ele da lista"*. A lista
       é o marcador aberto; uma mensagem sem estrela dentro de "Com estrela"
       é uma mensagem que não pertence mais àquela lista, e deixá-la ali é a
       tela contradizendo o próprio título.

       ⚠️ SÓ NESTA LISTA. Na caixa de entrada, tirar a estrela não muda nada
       sobre estar na caixa -- remover ali faria a mensagem sumir por um
       motivo que não tem nada a ver com o lugar onde ela está. */
    if (marcadorAtual.value === 'STARRED' && !m.estrela) {
      mensagens.value = mensagens.value.filter((x) => x.id !== m.id)
      marcadas.value = marcadas.value.filter((id) => id !== m.id)
      // A que estava aberta saiu junto: mostrá-la sem estar na lista deixaria
      // a leitura apontando para algo que a coluna já não tem.
      if (aberta.value && aberta.value.id === m.id) aberta.value = null
    }
  } catch (e) {
    m.estrela = antes
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui mexer na estrela.'
  }
}

/* ---- 🆕 09/12 (noite): CATEGORIAS, IMPORTANTE e SPAM ----------------------
   Do levantamento `email_gmail_091226.md` (E3, sem decisão pendente): as
   categorias do Gmail como abas da Entrada (os rótulos `CATEGORY_*` já vêm no
   espelho: 706 Atualizações, 164 Principal...), e marcar importante / spam.
   ⚠️ "Silenciar fio" não existe na API do Gmail -- não entra.
   Tudo pela rota de marcadores que já existe (`messages.modify`): reversível. */
const CATEGORIAS = [
  { id: '', rotulo: 'Todas' },
  { id: 'CATEGORY_PERSONAL', rotulo: 'Principal' },
  { id: 'CATEGORY_PROMOTIONS', rotulo: 'Promoções' },
  { id: 'CATEGORY_SOCIAL', rotulo: 'Social' },
  { id: 'CATEGORY_UPDATES', rotulo: 'Atualizações' },
  { id: 'CATEGORY_FORUMS', rotulo: 'Fóruns' },
]
const mostraCategorias = computed(() => caixaAtual.value === 'entrada'
  && (!marcadorAtual.value || marcadorAtual.value.startsWith('CATEGORY_')))
const desfazerSpam = ref([])

async function marcarVarias(poe, tira) {
  let feitas = 0
  for (const id of marcadas.value) {
    try {
      await api.post(`/api/email/mensagens/${id}/marcadores`, { poe, tira })
      feitas += 1
    } catch { /* conta abaixo */ }
  }
  return feitas
}

async function loteRotulo(acao) {
  if (!marcadas.value.length) return
  aplicandoLote.value = true
  erro.value = ''
  desfazerSpam.value = []
  const ids = [...marcadas.value]
  try {
    let feitas = 0
    if (acao === 'importante') feitas = await marcarVarias(['IMPORTANT'], [])
    else if (acao === 'nao_importante') feitas = await marcarVarias([], ['IMPORTANT'])
    else if (acao === 'spam') {
      feitas = await marcarVarias(['SPAM'], ['INBOX'])
      desfazerSpam.value = ids
    }
    recado.value = feitas < ids.length
      ? `${feitas} de ${ids.length} — ${ids.length - feitas} não deu.`
      : `${feitas} mensagem(ns).`
    marcadas.value = []
    await carregar()
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui aplicar.'
  } finally {
    aplicandoLote.value = false
  }
}

async function desfazerOSpam() {
  const ids = desfazerSpam.value
  desfazerSpam.value = []
  for (const id of ids) {
    try {
      await api.post(`/api/email/mensagens/${id}/marcadores`, { poe: ['INBOX'], tira: ['SPAM'] })
    } catch { /* segue */ }
  }
  recado.value = 'Voltaram para a Entrada.'
  await carregar()
}

async function lote(acao) {
  if (!marcadas.value.length) return
  aplicandoLote.value = true
  erro.value = ''
  try {
    const r = await api.post('/api/email/lote',
                             { ids: marcadas.value, acao })
    recado.value = r.falhas
      ? `${r.feitas} de ${r.pedidas} — ${r.falhas} não deu.`
      : `${r.feitas} mensagem(ns).`
    marcadas.value = []
    await carregar()
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui aplicar.'
  } finally {
    aplicandoLote.value = false
  }
}

async function carregarCaixas() {
  try {
    const r = await api.get('/api/email/caixas')
    caixas.value = r.caixas || []
    precisamReconectar.value = r.precisam_reconectar || []
    /* ⚠️ Guarda qual estava aberta: quem trabalha no `sac@` o dia inteiro não
       quer voltar para a caixa pessoal a cada F5. Se a caixa guardada sumiu
       (foi desconectada), cai na primeira em vez de ficar em nenhuma. */
    const guardada = Number(localStorage.getItem('movizap.email.caixa') || 0)
    const existe = caixas.value.some((c) => c.id === guardada)
    contaAtual.value = existe ? guardada : (caixas.value[0]?.id ?? null)
  } catch {
    caixas.value = []
    contaAtual.value = null
  }
}

async function carregarMarcadores() {
  try {
    const q = contaAtual.value ? `?conta_id=${contaAtual.value}` : ''
    marcadores.value = (await api.get(`/api/email/marcadores${q}`)).marcadores || []
  } catch {
    marcadores.value = []
  }
}

async function carregar() {
  carregando.value = true
  erro.value = ''
  try {
    const q = new URLSearchParams({ marcador: marcadorAtual.value, busca: busca.value,
                                    caixa: caixaAtual.value })
    if (contaAtual.value) q.set('conta_id', String(contaAtual.value))
    mensagens.value = (await api.get(`/api/email/mensagens?${q}`)).mensagens || []
    temMais.value = mensagens.value.length >= POR_PAGINA
    foraDoEspelho.value = []
    proximaGmail.value = null
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui ler a caixa.'
  } finally {
    carregando.value = false
  }
}

/* ---- o fio da conversa (25/08) -------------------------------------------
   🚨 `thread_externa` É COLUNA DESDE A MIGRAÇÃO 014 E NUNCA FOI USADA. Uma
   troca de seis e-mails virava seis linhas idênticas na lista, sem ninguém
   saber que eram a mesma conversa -- e responder a mensagem errada de um fio
   é como se perde contexto com o cliente. */
const fio = ref([])

async function carregarFio() {
  if (!aberta.value?.thread_externa) { fio.value = []; return }
  try {
    const r = await api.get(
      `/api/email/fio?thread=${encodeURIComponent(aberta.value.thread_externa)}`)
    fio.value = r.mensagens || []
  } catch { fio.value = [] }
}

/* ---- ações da mensagem aberta -------------------------------------------- */
async function marcarNaoLida(m) {
  try {
    await api.post(`/api/email/mensagens/${m.id}/nao-lida`, {})
    const naLista = mensagens.value.find((x) => x.id === m.id)
    if (naLista) naLista.lida = false
    recado.value = 'Marcada como não lida.'
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui marcar.'
  }
}

async function arquivarAberta() {
  if (!aberta.value) return
  const id = aberta.value.id
  try {
    await api.post('/api/email/lote', { ids: [id], acao: 'arquivar' })
    aberta.value = null
    await carregar()
    recado.value = 'Arquivada — saiu da caixa aqui e no Gmail.'
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui arquivar.'
  }
}

async function excluirAberta() {
  if (!aberta.value) return
  const id = aberta.value.id
  try {
    await api.post(`/api/email/mensagens/${id}/excluir`)
    aberta.value = null
    await carregar()
    recado.value = 'Foi para a lixeira — aqui e no Gmail. Dá para restaurar.'
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui excluir.'
  }
}

async function restaurarAberta() {
  if (!aberta.value) return
  const id = aberta.value.id
  try {
    await api.post(`/api/email/mensagens/${id}/restaurar`)
    aberta.value = null
    await carregar()
    recado.value = 'Restaurada para a Caixa.'
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui restaurar.'
  }
}

/* ---- atalhos de teclado --------------------------------------------------
   🚨 CAIXA DE E-MAIL SEM ATALHO OBRIGA O MOUSE PARA TUDO, e quem passa o dia
   nela sente isso em toda mensagem. São os mesmos do Gmail: quem vem de lá
   não reaprende.

   ⚠️ NUNCA DENTRO DE CAMPO DE TEXTO. Sem esta guarda, escrever "responder"
   num e-mail dispararia `r`, `e`, `s`... e a pessoa perderia o que digitou. */

/* 🚨 OS ATALHOS SÓ EXISTEM SE A PESSOA OS LIGOU (28/08). Ele pediu a tela de
   Configurações com o interruptor DESLIGADO -- e desligado é o padrão do
   banco, não uma opção que eu escolhi aqui.

   ⚠️ Começa FALSO e só vira verdadeiro quando `/api/eu/atalhos` responder:
   entre montar a tela e a resposta chegar, nenhuma tecla age. Se a chamada
   falhar, continua falso -- o lado seguro é o teclado inerte. */
const atalhosLigados = ref(false)
const atalhosTeclas = ref({})

function tecla(acao) {
  return atalhosTeclas.value[acao]
}

async function carregarAtalhos() {
  try {
    const r = await api.get('/api/eu/atalhos')
    atalhosTeclas.value = r.teclas || {}
    atalhosLigados.value = Boolean(r.ligados)
  } catch {
    atalhosLigados.value = false
  }
}

function atalho(evento) {
  const alvo = evento.target
  const digitando = alvo?.isContentEditable
    || ['INPUT', 'TEXTAREA', 'SELECT'].includes(alvo?.tagName)
  if (!atalhosLigados.value) return
  if (digitando || evento.ctrlKey || evento.metaKey || evento.altKey) return
  if (escrevendo.value) return

  const ordem = mensagens.value
  const atual = ordem.findIndex((m) => aberta.value && m.id === aberta.value.id)

  if (evento.key === tecla('email_proxima') || evento.key === tecla('email_anterior')) {
    evento.preventDefault()
    const passo = evento.key === tecla('email_proxima') ? 1 : -1
    const proximo = ordem[Math.min(Math.max(atual + passo, 0), ordem.length - 1)]
    if (proximo) abrir(proximo.id)
    return
  }
  if (!aberta.value) return
  if (evento.key === tecla('email_responder')) { evento.preventDefault(); responder(false) }
  if (evento.key === tecla('email_arquivar')) { evento.preventDefault(); arquivarAberta() }
  if (evento.key === tecla('email_nao_lida')) { evento.preventDefault(); marcarNaoLida(aberta.value) }
  if (evento.key === tecla('email_estrela')) {
    evento.preventDefault()
    const naLista = mensagens.value.find((m) => m.id === aberta.value.id)
    if (naLista) alternarEstrela(naLista)
  }
}

async function abrir(id) {
  try {
    aberta.value = await api.get(`/api/email/mensagens/${id}`)
    carregarFio()
    /* Marca lida no Gmail, não só aqui. Falha em silêncio: não conseguir
       marcar não pode impedir a pessoa de LER a mensagem. */
    const naLista = mensagens.value.find((m) => m.id === id)
    if (naLista && !naLista.lida) {
      naLista.lida = true
      api.post(`/api/email/mensagens/${id}/lida`, {}).catch(() => {})
    }
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui abrir.'
  }
}

async function buscarNovos() {
  recado.value = 'buscando no Gmail…'
  try {
    const r = await api.post('/api/email/ler', {})
    recado.value = `${r.novas} nova(s), ${r.repetidas} já tínhamos.`
    await carregar()
  } catch (e) {
    recado.value = ''
    erro.value = e instanceof ErroDeApi ? e.message : 'Falha ao buscar.'
  }
}

function trocar(id) {
  marcadorAtual.value = id
  aberta.value = null
  marcadas.value = []
  carregar()
}

function trocarAba(id) {
  caixaAtual.value = id
  aberta.value = null
  /* 🚨 SOLTAR A ETIQUETA AO TROCAR DE LUGAR. Sem esta linha, ir para a
     Lixeira mantinha `marcador=INBOX` e a Lixeira mostrava só o que tinha o
     rótulo da Entrada -- 11 mensagens enviadas ficavam invisíveis lá dentro
     (medido em 22/10). Etiqueta escolhida num lugar não segue para o outro. */
  marcadorAtual.value = ''
  marcadas.value = []
  // 🆕 09/12: Rascunhos (do Gmail) e Agendados (fila do MoviZap) têm lista própria.
  if (id === 'rascunhos') return carregarRascunhos()
  if (id === 'agendados') return carregarAgendados()
  carregar()
}

function quando(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  const hoje = new Date().toDateString() === d.toDateString()
  return hoje
    ? d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
    : d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' })
}

const podeConectarCaixa = computed(() => codigosPermitidos.value.has('CFG_1.1'))
const conectando = ref(false)

/* ⚠️ Navega na MESMA aba, de propósito: o Google devolve para o nosso callback,
   e uma aba nova deixaria a original mostrando "nenhuma caixa" para sempre. */
async function conectarCaixa() {
  conectando.value = true
  try {
    const r = await api.get('/api/email/autorizar')
    window.location.href = r.url
  } catch (e) {
    conectando.value = false
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui abrir o Google.'
  }
}


/* ============================================================================
   🆕 09/12/2026 — E1 a E5. Dele: *"deve ser 100% aderente ao Gmail e permitir
   por abas logar mais contas de google também, que ficarão fixas e não
   precisarão de recall"*. D1 owner/admin penduram; D3 escopos novos uma vez.
   ============================================================================ */

/* ---- E1: caixa que o Google recusou NÃO some (vem para reconectar) ------- */
const precisamReconectar = ref([])

/* ---- E3: paginação sem o teto de 60 --------------------------------------- */
const POR_PAGINA = 60
const temMais = ref(false)
const carregandoMais = ref(false)

async function carregarMais() {
  carregandoMais.value = true
  try {
    const q = new URLSearchParams({ marcador: marcadorAtual.value, busca: busca.value,
                                    caixa: caixaAtual.value,
                                    deslocamento: String(mensagens.value.length) })
    if (contaAtual.value) q.set('conta_id', String(contaAtual.value))
    const novas = (await api.get(`/api/email/mensagens?${q}`)).mensagens || []
    mensagens.value = [...mensagens.value, ...novas]
    temMais.value = novas.length >= POR_PAGINA
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui trazer mais.'
  } finally {
    carregandoMais.value = false
  }
}

/* ---- E3: a busca do Gmail, com os operadores dele -------------------------
   Ligada, a busca vai ao Gmail (`from:`, `has:attachment`, `before:`...): o
   que já está no painel volta como a lista de sempre; o que não está vem em
   "fora do painel", só com o cabeçalho. Desligada, é a busca local de antes. */
const buscaNoGmail = ref(false)
const foraDoEspelho = ref([])
const proximaGmail = ref(null)

function buscar() {
  if (buscaNoGmail.value && busca.value.trim()) return buscarNoGmail(false)
  return carregar()
}

async function buscarNoGmail(continuar = false) {
  if (!contaAtual.value) return
  carregando.value = true
  erro.value = ''
  try {
    let url = `/api/email/busca-gmail?q=${encodeURIComponent(busca.value.trim())}`
      + `&conta_id=${contaAtual.value}`
    if (continuar && proximaGmail.value) url += `&pagina=${encodeURIComponent(proximaGmail.value)}`
    const r = await api.get(url)
    mensagens.value = continuar ? [...mensagens.value, ...(r.mensagens || [])] : (r.mensagens || [])
    foraDoEspelho.value = continuar
      ? [...foraDoEspelho.value, ...(r.fora_do_espelho || [])] : (r.fora_do_espelho || [])
    proximaGmail.value = r.proxima || null
    temMais.value = false
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'A busca no Gmail falhou.'
  } finally {
    carregando.value = false
  }
}

/* ---- E3: responder a todos -------------------------------------------------
   Para = quem escreveu; Cc = todos os outros que receberam, MENOS a caixa de
   onde estou respondendo (ela já é o "De:"). */
function enderecoDe(texto) {
  const m = /<([^>]+)>/.exec(texto || '')
  return (m ? m[1] : texto || '').trim().toLowerCase()
}

function responderTodos() {
  if (!aberta.value) return
  responder(false)
  const eu = (caixaAtiva.value?.endereco || '').toLowerCase()
  const de = enderecoDe(aberta.value.remetente)
  const outros = (aberta.value.destinatarios || '').split(/[,;]/)
    .map((s) => s.trim()).filter(Boolean)
    .filter((e) => ![eu, de].includes(enderecoDe(e)))
  rascunho.value.cc = outros.join(', ')
  mostrarCopias.value = outros.length > 0
}

/* ---- E4: marcadores criados e aplicados daqui ----------------------------- */
const marcadoresDoUsuario = computed(() => marcadores.value.filter((m) => m.natureza === 'usuario'))

async function aplicarMarcador(idExterno, tirar = false) {
  if (!aberta.value || !idExterno) return
  try {
    await api.post(`/api/email/mensagens/${aberta.value.id}/marcadores`,
                   tirar ? { poe: [], tira: [idExterno] } : { poe: [idExterno], tira: [] })
    recado.value = tirar ? 'Marcador tirado.' : 'Marcador aplicado.'
    await carregarMarcadores()
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui mexer no marcador.'
  }
}

async function novoMarcador() {
  const nome = (prompt('Nome do novo marcador:') || '').trim()
  if (!nome || !contaAtual.value) return
  try {
    const r = await api.post('/api/email/marcadores', { conta_id: contaAtual.value, nome })
    await carregarMarcadores()
    if (aberta.value) await aplicarMarcador(r.id_externo)
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui criar o marcador.'
  }
}

/* ---- E3: ver o anexo sem baixar (imagem e PDF) ---------------------------- */
const previa = ref(null)

function podeVer(a) {
  return /^image\//.test(a.mime || '') || a.mime === 'application/pdf'
}

async function verAnexo(indice, anexo) {
  try {
    const blob = await pedirBlob(`/api/email/mensagens/${aberta.value.id}/anexo/${indice}`)
    previa.value = { url: URL.createObjectURL(blob), mime: anexo.mime, nome: anexo.nome }
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui abrir o anexo.'
  }
}

function fecharPrevia() {
  if (previa.value) URL.revokeObjectURL(previa.value.url)
  previa.value = null
}

/* ---- E4: imagem no corpo --------------------------------------------------
   A imagem sobe como anexo e entra no editor com um identificador; no envio
   o `src` vira `cid:` e ela vai como parte relacionada (não como anexo). */
const inlines = ref([])

async function inserirImagem(evento) {
  const arquivo = evento.target.files && evento.target.files[0]
  evento.target.value = ''
  if (!arquivo) return
  const dados = new FormData()
  dados.append('arquivo', arquivo)
  try {
    const r = await fetch('/api/email/anexo', {
      method: 'POST',
      headers: { Authorization: `Bearer ${localStorage.getItem('movizap.token')}` },
      body: dados,
    })
    if (!r.ok) throw new Error()
    const subido = await r.json()
    const cid = `img${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`
    const url = URL.createObjectURL(arquivo)
    inlines.value.push({ id: subido.id, cid, url })
    editor.value?.focus()
    document.execCommand('insertHTML', false,
      `<img src="${url}" data-cid="${cid}" alt="" style="max-width:100%">`)
  } catch {
    erro.value = `Não consegui subir ${arquivo.name}.`
  }
}

/* ---- E4: autocompletar destinatário ---------------------------------------- */
const sugestoes = ref([])
const contatosDoGoogleFaltando = ref(false)
let esperaSugestao = null

function sugerir(valor) {
  clearTimeout(esperaSugestao)
  const termo = String(valor || '').split(/[,;]/).pop().trim()
  if (termo.length < 2 || !contaAtual.value) { sugestoes.value = []; return }
  esperaSugestao = setTimeout(async () => {
    try {
      const r = await api.get(`/api/email/contatos?q=${encodeURIComponent(termo)}`
                              + `&conta_id=${contaAtual.value}`)
      sugestoes.value = r.contatos || []
      contatosDoGoogleFaltando.value = Boolean(r.reconectar_para_mais)
    } catch { sugestoes.value = [] }
  }, 300)
}

/* ---- E4: rascunhos sincronizados com o Gmail ------------------------------ */
const rascunhosGmail = ref([])
const salvandoRascunho = ref(false)

async function carregarRascunhos() {
  if (!contaAtual.value) return
  carregando.value = true
  try {
    rascunhosGmail.value = (await api.get(`/api/email/rascunhos?conta_id=${contaAtual.value}`)).rascunhos || []
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui ler os rascunhos.'
  } finally {
    carregando.value = false
  }
}

function semScript(html) {
  return String(html || '').replace(/<script[\s\S]*?<\/script>/gi, '').replace(/\son\w+="[^"]*"/gi, '')
}

async function abrirRascunho(r) {
  try {
    const d = await api.get(`/api/email/rascunhos/${encodeURIComponent(r.id)}?conta_id=${contaAtual.value}`)
    rascunho.value = { id: d.id, para: d.para || '', cc: d.cc || '', cco: d.cco || '',
                       assunto: d.assunto || '', corpo: d.corpo || '', responder_a: null }
    mostrarCopias.value = Boolean(d.cc || d.cco)
    escrevendo.value = true
    await nextTick()
    if (d.html && editor.value) editor.value.innerHTML = semScript(d.html)
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui abrir o rascunho.'
  }
}

async function descartarRascunho(r) {
  try {
    await api.del(`/api/email/rascunhos/${encodeURIComponent(r.id)}?conta_id=${contaAtual.value}`)
    rascunhosGmail.value = rascunhosGmail.value.filter((x) => x.id !== r.id)
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui descartar.'
  }
}

async function salvarRascunho() {
  if (!contaAtual.value) return
  salvandoRascunho.value = true
  try {
    const c = corpoDoEditor()
    const r = await api.post('/api/email/rascunhos', {
      id: rascunho.value.id || null, conta_id: contaAtual.value,
      para: rascunho.value.para, cc: rascunho.value.cc, cco: rascunho.value.cco,
      assunto: rascunho.value.assunto, corpo: c.texto, html: c.html, inline: c.inline,
      anexos: anexos.value.map((a) => a.id), responder_a: rascunho.value.responder_a,
    })
    rascunho.value.id = r.id
    recado.value = 'Rascunho salvo no Gmail.'
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui salvar o rascunho.'
  } finally {
    salvandoRascunho.value = false
  }
}

/* ---- E5: desfazer envio e agendar envio ------------------------------------
   Enviar não sai na hora: espera a janela (10 s) com "Desfazer" à vista, como
   o Gmail. Desfazer devolve a mensagem para o compositor. Agendar guarda para
   a hora escolhida; a aba "Agendados" lista, muda a hora e cancela. */
const desfazendo = ref(null)        // { id, restante }
const agendando = ref(false)
const quandoAgendar = ref('')
const agendados = ref([])
let relogioDesfazer = null
let ultimoEnvio = null

function comecarDesfazer(r) {
  const fim = r.enviar_em ? new Date(r.enviar_em).getTime() : Date.now() + 10000
  desfazendo.value = { id: r.agendado_id, restante: Math.max(1, Math.round((fim - Date.now()) / 1000)) }
  clearInterval(relogioDesfazer)
  relogioDesfazer = setInterval(() => {
    if (!desfazendo.value) { clearInterval(relogioDesfazer); return }
    desfazendo.value.restante -= 1
    if (desfazendo.value.restante <= 0) {
      clearInterval(relogioDesfazer)
      desfazendo.value = null
      recado.value = 'Enviado.'
      carregar()
    }
  }, 1000)
}

async function desfazerEnvio() {
  if (!desfazendo.value) return
  const id = desfazendo.value.id
  clearInterval(relogioDesfazer)
  desfazendo.value = null
  try {
    await api.post(`/api/email/agendados/${id}/cancelar`)
    recado.value = 'Envio desfeito.'
    if (ultimoEnvio) {
      rascunho.value = { ...ultimoEnvio.rascunho }
      escrevendo.value = true
      await nextTick()
      if (editor.value) editor.value.innerHTML = ultimoEnvio.html
    }
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Já tinha saído -- não deu para desfazer.'
  }
}

async function carregarAgendados() {
  if (!contaAtual.value) return
  carregando.value = true
  try {
    agendados.value = (await api.get(`/api/email/agendados?conta_id=${contaAtual.value}`)).agendados || []
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui ler os agendados.'
  } finally {
    carregando.value = false
  }
}

async function cancelarAgendado(a) {
  try {
    await api.post(`/api/email/agendados/${a.id}/cancelar`)
    recado.value = 'Envio cancelado.'
    await carregarAgendados()
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui cancelar.'
  }
}

async function reagendar(a, quando) {
  if (!quando) return
  try {
    await api.put(`/api/email/agendados/${a.id}`, { enviar_em: new Date(quando).toISOString() })
    recado.value = 'Hora do envio alterada.'
    await carregarAgendados()
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui mudar a hora.'
  }
}

function paraCampoData(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  const p = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`
}

/* ---- E4 (D3): férias e filtros --------------------------------------------
   Pedem o escopo novo: a caixa que ainda não reconectou recebe 409 e a tela
   oferece "Reconectar" -- o resto do e-mail segue funcionando. */
const configurando = ref(false)
const ferias = ref(null)
const filtros = ref([])
const avisoConfig = ref('')
const filtroNovo = ref({ de: '', assunto: '', contem: '', acao: 'arquivar' })

async function abrirConfig() {
  configurando.value = true
  avisoConfig.value = ''
  if (!contaAtual.value) return
  try {
    ferias.value = await api.get(`/api/email/ferias?conta_id=${contaAtual.value}`)
    filtros.value = (await api.get(`/api/email/filtros?conta_id=${contaAtual.value}`)).filtros || []
  } catch (e) {
    avisoConfig.value = e instanceof ErroDeApi ? e.message : 'Não consegui ler a configuração.'
  }
}

function dataParaMs(v) { return v ? new Date(v).getTime() : null }

async function gravarFerias() {
  try {
    await api.put(`/api/email/ferias?conta_id=${contaAtual.value}`, {
      ligada: Boolean(ferias.value.ligada), assunto: ferias.value.assunto || '',
      mensagem: ferias.value.mensagem || '', so_contatos: Boolean(ferias.value.so_contatos),
      so_dominio: Boolean(ferias.value.so_dominio),
      inicio: dataParaMs(ferias.value.inicio_campo), fim: dataParaMs(ferias.value.fim_campo),
    })
    recado.value = ferias.value.ligada ? 'Resposta automática ligada.' : 'Resposta automática desligada.'
  } catch (e) {
    avisoConfig.value = e instanceof ErroDeApi ? e.message : 'Não consegui gravar.'
  }
}

function acaoDoFiltro(acao) {
  if (acao === 'arquivar') return { removeLabelIds: ['INBOX'] }
  if (acao === 'lida') return { removeLabelIds: ['UNREAD'] }
  if (acao === 'estrela') return { addLabelIds: ['STARRED'] }
  if (acao.startsWith('marcador:')) return { addLabelIds: [acao.slice(9)] }
  return {}
}

async function criarFiltro() {
  const f = filtroNovo.value
  const criterio = { from: f.de.trim(), subject: f.assunto.trim(), query: f.contem.trim() }
  try {
    await api.post('/api/email/filtros', { conta_id: contaAtual.value, criterio, acao: acaoDoFiltro(f.acao) })
    filtroNovo.value = { de: '', assunto: '', contem: '', acao: 'arquivar' }
    filtros.value = (await api.get(`/api/email/filtros?conta_id=${contaAtual.value}`)).filtros || []
  } catch (e) {
    avisoConfig.value = e instanceof ErroDeApi ? e.message : 'Não consegui criar o filtro.'
  }
}

async function apagarFiltro(f) {
  try {
    await api.del(`/api/email/filtros/${encodeURIComponent(f.id)}?conta_id=${contaAtual.value}`)
    filtros.value = filtros.value.filter((x) => x.id !== f.id)
  } catch (e) {
    avisoConfig.value = e instanceof ErroDeApi ? e.message : 'Não consegui apagar o filtro.'
  }
}

function descreverFiltro(f) {
  const c = f.criteria || {}
  const a = f.action || {}
  const quando = [c.from && `de ${c.from}`, c.subject && `assunto "${c.subject}"`, c.query && `contém "${c.query}"`]
    .filter(Boolean).join(', ')
  const faz = [
    (a.removeLabelIds || []).includes('INBOX') && 'arquivar',
    (a.removeLabelIds || []).includes('UNREAD') && 'marcar como lida',
    (a.addLabelIds || []).includes('STARRED') && 'estrela',
    ...(a.addLabelIds || []).filter((x) => x !== 'STARRED')
      .map((x) => `marcador ${(marcadores.value.find((m) => m.id_externo === x) || {}).nome || x}`),
  ].filter(Boolean).join(', ')
  return `${quando || '(qualquer)'} → ${faz || '(nada)'}`
}

onUnmounted(() => clearInterval(relogioDesfazer))

onMounted(async () => {
  document.addEventListener('keydown', atalho)
  carregarAtalhos()
  await carregarCaixas()
  await carregarMarcadores()
  await carregar()
  await carregarAssinatura()
})

onUnmounted(() => document.removeEventListener('keydown', atalho))
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <div>
        <h1 class="tela__titulo">E-mail</h1>
        <!-- 🚨 A FRASE QUE ESTAVA AQUI ERA FALSA, não só comprida (28/08).
             Ela dizia "Por enquanto dá para ler e consultar. Responder pela
             tela vem em breve" -- e esta tela tem Responder, Encaminhar,
             atalho `r` e a rota /api/email/enviar no ar. O texto era verdade
             quando foi escrito e ninguém voltou para matá-lo quando o
             responder ficou pronto.

             ⚠️ A TRAVA QUE ISSO DEIXA: entrega de função nova inclui varrer o
             que a tela diz sobre si mesma. Tela que anuncia "vem em breve"
             ou recebe o recurso, ou perde a frase -- nunca as duas coisas
             convivendo, porque aí a tela mente sobre a própria capacidade. -->
        <AjudaDaTela>
          As caixas conectadas, com o cliente já vinculado na linha. Dá para
          ler, responder, encaminhar e arquivar sem sair daqui.
        </AjudaDaTela>
      </div>
      <div class="linha">
        <input v-model="busca" class="campo__entrada" type="search"
               :placeholder="buscaNoGmail ? 'Buscar no Gmail (from:, has:attachment, before:...)' : 'Buscar por assunto ou remetente'"
               @keyup.enter="buscar" />
        <!-- 🆕 09/12 (E3): a busca do Gmail, com os operadores dele. -->
        <label class="email__gmail-busca pequeno" title="Buscar direto no Gmail, com os operadores dele">
          <input v-model="buscaNoGmail" type="checkbox" /> no Gmail
        </label>
        <button class="botao botao--pequeno botao--contorno" type="button" @click="buscarNovos">
          <i class="bi bi-arrow-clockwise" aria-hidden="true"></i> Atualizar
        </button>
      </div>
    </header>

    <!-- 🚨 SEM CAIXA, A TELA EXPLICA em vez de ficar vazia. É o estado de
         quem entra no painel pela primeira vez: a caixa é de quem a conecta
         (migração 030), e conectar é ação do owner na CFG_1.1. -->
    <div v-if="!caixas.length" class="vazio">
      <i class="bi bi-envelope-x vazio__icone" aria-hidden="true"></i>
      <p class="vazio__titulo">Nenhuma caixa conectada à sua conta</p>
      <p>Peça ao administrador para conectar a sua caixa.</p>
      <!-- 🚨 O BOTÃO QUE FALTAVA (28/08). A rota existia com zero chamadores,
           e a única caixa da base foi conectada na mão. Só aparece para quem
           tem CFG_1.1, que é a permissão que a rota exige: mostrar para os
           outros seria oferecer um 403. -->
      <button v-if="podeConectarCaixa" class="botao botao--primario"
              type="button" :disabled="conectando" @click="conectarCaixa">
        <span v-if="conectando" class="girando"></span>
        <i v-else class="bi bi-google" aria-hidden="true"></i>
        Conectar minha caixa
      </button>
    </div>

    <p v-if="erro" class="aviso aviso--erro">{{ erro }}</p>
    <p v-if="recado" class="apagado pequeno">{{ recado }}</p>

    <!-- 🚨 ABAS DE CAIXA, como pasta de planilha (pedido do usuário em 25/08).
         O endereço INTEIRO fica visível na ativa -- abreviar "sac@..." é
         exatamente onde alguém responde pela caixa errada. A faixa de cor é
         derivada do endereço: a mesma caixa tem a mesma cor todo dia, e é ela
         que o olho usa antes de ler. -->
    <div v-if="caixas.length" class="caixas" role="tablist">
      <button
        v-for="cx in caixas"
        :key="cx.id"
        class="caixas__aba"
        :class="{ 'caixas__aba--ativa': cx.id === contaAtual }"
        type="button"
        role="tab"
        :aria-selected="cx.id === contaAtual"
        @click="trocarCaixa(cx.id)"
      >
        <span class="caixas__cor" :style="{ background: corDaCaixa(cx) }"
              aria-hidden="true"></span>
        {{ cx.endereco }}
        <!-- 🆕 09/12 (E1): pendurada pela delegação = fixa, nunca pede recall. -->
        <span v-if="cx.via === 'delegacao'" class="chip chip--pequeno" title="Pendurada pela delegação do domínio: não pede reconexão">fixa</span>
        <span v-if="cx.escopos_faltando && cx.escopos_faltando.length" class="chip chip--pequeno chip--aviso"
              title="Reconecte uma vez para liberar contatos do Google, filtros e férias">recursos novos</span>
      </button>
      <!-- 🆕 09/12 (E1): a caixa que o Google recusou NÃO some. -->
      <span v-for="cx in precisamReconectar" :key="'r' + cx.id" class="caixas__aba email__reconectar">
        <i class="bi bi-exclamation-triangle" aria-hidden="true"></i>
        {{ cx.endereco }}
        <button v-if="podeConectarCaixa" class="botao botao--pequeno botao--contorno" type="button"
                :disabled="conectando" @click="conectarCaixa">Reconectar</button>
        <span v-else class="apagado pequeno">precisa reconectar</span>
      </span>
    </div>
    <p v-if="!caixas.length && precisamReconectar.length" class="aviso aviso--atencao pequeno">
      Sua caixa precisa ser reconectada.
    </p>

    <!-- 🔵 17/09: Entrada, Arquivadas e Lixeira. As duas últimas não tinham
         tela nenhuma antes -- "arquivada" só tirava da vista, sem lugar
         para ver de novo, e exclusão no Gmail nem era detectada.

         🔵 22/10: entrou **Enviados**, pedido dele (*"enviadas devem ter seu
         proprio grupo, igual no Gmail"*), na posição que o Gmail usa. Ela
         existia só como marcador, e por isso o único jeito de ver as
         enviadas era trocar de etiqueta -- com "Entrada" aparecendo nos dois
         controles ao mesmo tempo. -->
    <div class="caixas caixas--secundaria" role="tablist">
      <button v-for="ab in [
                { id: 'entrada', rotulo: 'Entrada', icone: 'bi-inbox' },
                { id: 'enviados', rotulo: 'Enviados', icone: 'bi-send' },
                { id: 'arquivadas', rotulo: 'Arquivadas', icone: 'bi-archive' },
                { id: 'lixeira', rotulo: 'Lixeira', icone: 'bi-trash' },
                { id: 'rascunhos', rotulo: 'Rascunhos', icone: 'bi-file-earmark-text' },
                { id: 'agendados', rotulo: 'Agendados', icone: 'bi-clock' },
              ]"
              :key="ab.id"
              class="caixas__aba"
              :class="{ 'caixas__aba--ativa': ab.id === caixaAtual }"
              type="button" role="tab"
              :aria-selected="ab.id === caixaAtual"
              @click="trocarAba(ab.id)">
        <i class="bi" :class="ab.icone" aria-hidden="true"></i>
        {{ ab.rotulo }}
      </button>
    </div>

    <!-- barra de orientação: onde estou, quantas há, e o que dá para fazer -->
    <div class="email__barra">
      <div class="linha">
        <button class="botao botao--pequeno botao--fantasma" type="button"
                :aria-expanded="menuAberto" title="Mostrar ou esconder as pastas"
                @click="alternarMenu">
          <i class="bi bi-list" aria-hidden="true"></i>
        </button>
        <!-- 🚨 ESTA LINHA DIZIA A ETIQUETA, NÃO O LUGAR, e com o marcador
             começando em 'INBOX' ela escrevia "Caixa de entrada" mesmo com a
             aba Lixeira aberta: `M12`, e ninguém tinha visto porque os dois
             controles concordavam por acidente. Agora diz o lugar, e a
             etiqueta só entra quando há uma escolhida. -->
        <strong>{{ ondeEstou }}</strong>
        <span class="apagado pequeno">{{ mensagens.length }} mensagens</span>
      </div>

      <div class="linha email__acoes">
        <button class="botao botao--pequeno" type="button" @click="novaMensagem">
          <i class="bi bi-pencil-square" aria-hidden="true"></i> Nova mensagem
        </button>
        <span class="email__separador" aria-hidden="true"></span>
        <button class="botao botao--pequeno botao--fantasma" type="button"
                :disabled="!aberta"
                :title="aberta ? 'Responder (r)' : 'Abra uma mensagem primeiro'"
                @click="responder(false)">
          <i class="bi bi-reply" aria-hidden="true"></i> Responder
        </button>
        <button class="botao botao--pequeno botao--fantasma" type="button"
                :disabled="!aberta"
                :title="aberta ? 'Encaminhar' : 'Abra uma mensagem primeiro'"
                @click="responder(true)">
          <i class="bi bi-arrow-right" aria-hidden="true"></i> Encaminhar
        </button>
        <span class="email__separador" aria-hidden="true"></span>
        <button class="botao botao--pequeno botao--fantasma" type="button"
                title="Sua assinatura, usada nos e-mails que você enviar"
                @click="editandoAssinatura = !editandoAssinatura">
          <i class="bi bi-vector-pen" aria-hidden="true"></i> Assinatura
        </button>
        <button class="botao botao--pequeno botao--fantasma" type="button"
                title="Resposta automática (férias) e filtros desta caixa"
                @click="configurando ? (configurando = false) : abrirConfig()">
          <i class="bi bi-gear" aria-hidden="true"></i> Configurar caixa
        </button>
      </div>
    </div>

    <!-- assinatura: HTML colado da que a pessoa já usa -->
    <section v-if="editandoAssinatura" class="cartao email__painel">
      <h2 class="inicio__titulo">Sua assinatura</h2>
      <!-- ⚠️ O que sobra é a única parte acionável: a do Gmail não vale aqui.
           "Cole o HTML da que você já usa" o campo vazio já pede. -->
      <p class="apagado pequeno">A assinatura do Gmail não vale nesta tela.</p>
      <textarea v-model="assinatura" class="campo__entrada email__area" rows="6"
                placeholder="<div>Seu nome<br>Movisat</div>"></textarea>
      <div v-if="assinatura" class="email__previa" v-html="assinatura"></div>

      <!-- 🚨 A IMAGEM VOLTOU PARA A TELA (27/08). Ele perguntou: *"assinatura
           por upload de imagem oculto? onde foi parar"*. O backend estava
           inteiro — a rota, a pasta, e o `enviar._assinatura()` que embute a
           imagem por CID no e-mail. **Faltava só o controle aqui.**

           ⚠️ A IMAGEM NÃO SUBSTITUI O HTML: o e-mail sai com os dois, e é por
           isso que os dois ficam no mesmo painel. O HTML é o texto (nome,
           cargo, telefone); a imagem é o logo. -->
      <div class="email__assinatura-imagem">
        <p class="campo__rotulo">Imagem (logo)</p>
        <!-- ⚠️ MOSTRA O NOME, NÃO A IMAGEM. Não existe rota que devolva o
             arquivo, e inventar uma só para a prévia seria escopo que ninguém
             pediu. O nome + "ativa" responde o que a pessoa precisa saber:
             tem imagem, e qual é. -->
        <div v-if="temImagem" class="linha">
          <span class="chip chip--ok">
            <i class="bi bi-image" aria-hidden="true"></i> {{ imagemNome }}
          </span>
          <button class="botao botao--pequeno botao--fantasma" type="button"
                  @click="tirarImagem">
            <i class="bi bi-x-circle" aria-hidden="true"></i> Tirar
          </button>
        </div>
        <p v-else class="apagado pequeno">Nenhuma imagem — o e-mail sai só com o texto.</p>
        <label class="botao botao--pequeno botao--contorno">
          <i class="bi bi-upload" aria-hidden="true"></i>
          {{ temImagem ? 'Trocar imagem' : 'Enviar imagem' }}
          <input type="file" accept="image/png,image/jpeg" hidden
                 @change="subirImagem" />
        </label>
        <span class="apagado pequeno">PNG ou JPG, até 2 MB.</span>
      </div>

      <div class="linha">
        <button class="botao botao--pequeno" type="button" @click="salvarAssinatura">
          Salvar
        </button>
        <button class="botao botao--pequeno botao--fantasma" type="button"
                @click="editandoAssinatura = false">Fechar</button>
      </div>
    </section>

    <!-- 🆕 09/12 (E4, D3): férias e filtros da caixa aberta -->
    <section v-if="configurando" class="cartao email__config">
      <h2 class="inicio__titulo">Configurar {{ caixaAtiva ? caixaAtiva.endereco : 'caixa' }}</h2>
      <div v-if="avisoConfig" class="aviso aviso--atencao pequeno linha">
        <span>{{ avisoConfig }}</span>
        <button v-if="podeConectarCaixa" class="botao botao--pequeno botao--contorno" type="button"
                @click="conectarCaixa">Reconectar</button>
      </div>
      <template v-if="ferias">
        <h3 class="email__subtitulo">Resposta automática</h3>
        <label class="linha pequeno"><input v-model="ferias.ligada" type="checkbox" /> Ligada</label>
        <div class="email__config-grade">
          <label class="campo"><span class="campo__rotulo">Assunto</span>
            <input v-model="ferias.assunto" class="campo__entrada" type="text" /></label>
          <label class="campo"><span class="campo__rotulo">De</span>
            <input v-model="ferias.inicio_campo" class="campo__entrada" type="date" /></label>
          <label class="campo"><span class="campo__rotulo">Até</span>
            <input v-model="ferias.fim_campo" class="campo__entrada" type="date" /></label>
        </div>
        <label class="campo"><span class="campo__rotulo">Mensagem</span>
          <textarea v-model="ferias.mensagem" class="campo__entrada email__area" rows="3"></textarea></label>
        <div class="linha">
          <label class="linha pequeno"><input v-model="ferias.so_contatos" type="checkbox" /> Só para meus contatos</label>
          <label class="linha pequeno"><input v-model="ferias.so_dominio" type="checkbox" /> Só para @movisat.com.br</label>
          <button class="botao botao--pequeno" type="button" @click="gravarFerias">Salvar resposta automática</button>
        </div>
      </template>
      <template v-if="ferias">
        <h3 class="email__subtitulo">Filtros</h3>
        <p v-if="!filtros.length" class="apagado pequeno">Nenhum filtro.</p>
        <div v-for="f in filtros" :key="f.id" class="linha email__filtro">
          <span class="pequeno">{{ descreverFiltro(f) }}</span>
          <button class="botao botao--pequeno botao--fantasma" type="button" @click="apagarFiltro(f)">Apagar</button>
        </div>
        <div class="email__config-grade">
          <label class="campo"><span class="campo__rotulo">De</span>
            <input v-model="filtroNovo.de" class="campo__entrada" type="text" /></label>
          <label class="campo"><span class="campo__rotulo">Assunto</span>
            <input v-model="filtroNovo.assunto" class="campo__entrada" type="text" /></label>
          <label class="campo"><span class="campo__rotulo">Contém</span>
            <input v-model="filtroNovo.contem" class="campo__entrada" type="text" /></label>
          <label class="campo"><span class="campo__rotulo">Então</span>
            <select v-model="filtroNovo.acao" class="campo__entrada">
              <option value="arquivar">Arquivar</option>
              <option value="lida">Marcar como lida</option>
              <option value="estrela">Marcar com estrela</option>
              <option v-for="m in marcadoresDoUsuario" :key="m.id" :value="'marcador:' + m.id_externo">
                Marcador: {{ m.nome }}</option>
            </select></label>
        </div>
        <div class="linha">
          <button class="botao botao--pequeno" type="button" @click="criarFiltro">Criar filtro</button>
          <button class="botao botao--pequeno botao--fantasma" type="button" @click="configurando = false">Fechar</button>
        </div>
      </template>
    </section>

    <!-- escrever: UMA mensagem, nunca lista -->
    <section v-if="escrevendo" class="cartao email__painel">
      <h2 class="inicio__titulo">
        {{ rascunho.responder_a ? 'Responder' : 'Nova mensagem' }}
      </h2>
      <div class="campo email__para">
        <span class="campo__rotulo">Para</span>
        <div class="linha">
          <input v-model="rascunho.para" class="campo__entrada" type="email"
                 list="email-contatos" data-campo="para"
                 placeholder="alguem@empresa.com.br" @input="sugerir(rascunho.para)" />
          <button class="email__quadrado" type="button"
                  :class="{ 'email__quadrado--ligado': mostrarCopias }"
                  title="Cópia e cópia oculta"
                  @click="mostrarCopias = !mostrarCopias">Cc</button>
        </div>
      </div>

      <template v-if="mostrarCopias">
        <label class="campo">
          <span class="campo__rotulo">Cc <span class="apagado">— todos veem quem recebeu</span></span>
          <input v-model="rascunho.cc" class="campo__entrada" type="text" list="email-contatos"
                 placeholder="separe por vírgula" @input="sugerir(rascunho.cc)" />
        </label>
        <label class="campo">
          <span class="campo__rotulo">Cco <span class="apagado">— ninguém vê quem recebeu</span></span>
          <input v-model="rascunho.cco" class="campo__entrada" type="text" list="email-contatos"
                 placeholder="separe por vírgula" @input="sugerir(rascunho.cco)" />
        </label>
      </template>

      <label class="campo">
        <span class="campo__rotulo">Assunto</span>
        <input v-model="rascunho.assunto" class="campo__entrada" type="text" data-campo="assunto" />
      </label>
      <div class="campo">
        <span class="campo__rotulo">Mensagem</span>
        <!-- 🚨 DE QUAL CAIXA ESTÁ SAINDO. Campo fixo, não editável: com duas
             caixas conectadas, escrever sem ver o remetente é como o
             destinatário acaba respondendo para o endereço errado. -->
        <p v-if="caixaAtiva" class="email__de-fixo pequeno">
          <span class="apagado">De:</span>
          <span class="caixas__cor" :style="{ background: corDaCaixa(caixaAtiva) }"
                aria-hidden="true"></span>
          <strong>{{ caixaAtiva.endereco }}</strong>
        </p>

        <div class="email__ferramentas">
          <template v-for="(f, i) in FERRAMENTAS" :key="i">
            <span v-if="f.sep" class="email__separador" aria-hidden="true"></span>
            <button v-else class="email__quadrado" type="button" :title="f.t"
                    @mousedown.prevent="formatar(f.c, f.v)">
              <i class="bi" :class="f.i" aria-hidden="true"></i>
            </button>
          </template>
          <select class="email__tamanho" title="Tamanho"
                  @change="formatar('fontSize', $event.target.value)">
            <option value="">Tamanho</option>
            <option value="2">Pequeno</option>
            <option value="3">Normal</option>
            <option value="5">Grande</option>
          </select>
          <button class="email__quadrado" type="button" title="Inserir link"
                  @mousedown.prevent="inserirLink">
            <i class="bi bi-link-45deg" aria-hidden="true"></i>
          </button>
          <!-- 🆕 09/12 (E4): imagem no corpo (vai como parte relacionada). -->
          <label class="email__quadrado" title="Imagem no corpo">
            <i class="bi bi-image" aria-hidden="true"></i>
            <input type="file" accept="image/*" hidden @change="inserirImagem" />
          </label>
        </div>
        <div ref="editor" class="email__editor" contenteditable="true"
             v-html="rascunho.corpo.replace(/\n/g, '<br>')"></div>
      </div>
      <!-- ⚠️ "Um destinatário por vez" é limite e fica; o resto o compositor
           já mostra no campo "De:". -->
      <p class="apagado pequeno">Um destinatário por vez.</p>
      <div class="linha linha--quebra email__anexos">
        <label class="botao botao--pequeno botao--contorno">
          <i class="bi bi-paperclip" aria-hidden="true"></i>
          {{ subindo ? 'subindo…' : 'Anexar' }}
          <input type="file" multiple hidden @change="anexar" />
        </label>
        <span v-for="a in anexos" :key="a.id" class="chip">
          {{ a.nome }} <span class="apagado">{{ tamanho(a.tamanho) }}</span>
          <button class="email__tirar" type="button" title="Remover"
                  @click="tirarAnexo(a.id)">×</button>
        </span>
      </div>

      <datalist id="email-contatos">
        <option v-for="c in sugestoes" :key="c.email" :value="c.email">{{ c.nome || c.email }}</option>
      </datalist>
      <p v-if="contatosDoGoogleFaltando && sugestoes.length" class="apagado pequeno">
        Reconecte a caixa para os contatos do Google entrarem nas sugestões.
      </p>
      <div v-if="agendando" class="linha email__agendar">
        <label class="campo"><span class="campo__rotulo">Enviar em</span>
          <input v-model="quandoAgendar" class="campo__entrada" type="datetime-local" /></label>
        <button class="botao botao--pequeno" type="button" :disabled="!quandoAgendar || enviando"
                @click="mandar(new Date(quandoAgendar).toISOString())">Confirmar agendamento</button>
      </div>
      <div class="linha">
        <button class="botao" type="button" :disabled="enviando" @click="mandar()">
          <i class="bi bi-send" aria-hidden="true"></i>
          {{ enviando ? 'enviando…' : 'Enviar' }}
        </button>
        <!-- 🆕 09/12 (E5): agendar envio e rascunho no Gmail. -->
        <button class="botao botao--contorno" type="button" :disabled="enviando"
                @click="agendando = !agendando">
          <i class="bi bi-clock" aria-hidden="true"></i> Agendar
        </button>
        <button class="botao botao--fantasma" type="button" :disabled="salvandoRascunho"
                @click="salvarRascunho">
          {{ salvandoRascunho ? 'salvando…' : 'Salvar rascunho' }}
        </button>
        <button class="botao botao--fantasma" type="button" @click="escrevendo = false">
          Cancelar
        </button>
      </div>
    </section>

    <div class="email" :class="{ 'email--sem-menu': !menuAberto }">
      <!-- marcadores: a navegação, como no Gmail -->
      <nav v-show="menuAberto" class="cartao email__lado">
        <button
          v-for="m in visiveis"
          :key="m.id"
          class="email__marcador"
          :class="{ 'email__marcador--ativo': marcadorAtual === m.id_externo }"
          type="button"
          @click="trocar(m.id_externo)"
        >
          <span>{{ rotulo(m) }}</span>
          <span v-if="m.quantidade" class="apagado pequeno">{{ m.quantidade }}</span>
        </button>
        <p v-if="!visiveis.length" class="apagado pequeno">
          Clique em <strong>Atualizar</strong> para trazer suas pastas.
        </p>
      </nav>

      <!-- lista -->
      <div class="cartao email__lista">
        <!-- 🚨 A BARRA SÓ EXISTE COM ALGO MARCADO. Barra de ação permanente
             numa caixa de 336 mensagens é convite para clique errado, e
             ocupa a altura que a lista precisa. -->
        <div v-if="marcadas.length" class="email__lote">
          <strong class="pequeno">{{ marcadas.length }} selecionada(s)</strong>
          <span class="espaco"></span>
          <button class="botao botao--pequeno botao--fantasma" type="button"
                  :disabled="aplicandoLote" title="Marcar como lida"
                  @click="lote('lida')">
            <i class="bi bi-envelope-open" aria-hidden="true"></i>
          </button>
          <button class="botao botao--pequeno botao--fantasma" type="button"
                  :disabled="aplicandoLote" title="Marcar como não lida"
                  @click="lote('nao_lida')">
            <i class="bi bi-envelope" aria-hidden="true"></i>
          </button>
          <button class="botao botao--pequeno botao--fantasma" type="button"
                  :disabled="aplicandoLote" title="Marcar com estrela"
                  @click="lote('estrela')">
            <i class="bi bi-star" aria-hidden="true"></i>
          </button>
          <button class="botao botao--pequeno botao--fantasma" type="button"
                  :disabled="aplicandoLote" title="Arquivar"
                  @click="lote('arquivar')">
            <i class="bi bi-archive" aria-hidden="true"></i>
          </button>
          <!-- 🆕 09/12 (noite): importante e spam, como no Gmail. -->
          <button class="botao botao--pequeno botao--fantasma" type="button"
                  :disabled="aplicandoLote" title="Marcar como importante"
                  aria-label="Marcar como importante" @click="loteRotulo('importante')">
            <i class="bi bi-bookmark-star" aria-hidden="true"></i>
          </button>
          <button class="botao botao--pequeno botao--fantasma" type="button"
                  :disabled="aplicandoLote" title="Tirar de importante"
                  aria-label="Tirar de importante" @click="loteRotulo('nao_importante')">
            <i class="bi bi-bookmark-x" aria-hidden="true"></i>
          </button>
          <button class="botao botao--pequeno botao--fantasma" type="button"
                  :disabled="aplicandoLote" title="Marcar como spam"
                  aria-label="Marcar como spam" @click="loteRotulo('spam')">
            <i class="bi bi-exclamation-octagon" aria-hidden="true"></i>
          </button>
          <button class="botao botao--pequeno botao--fantasma" type="button"
                  @click="marcadas = []">
            limpar
          </button>
        </div>

        <!-- 🆕 09/12 (noite): as categorias do Gmail, na Entrada. -->
        <nav v-if="mostraCategorias" class="email__categorias" aria-label="Categorias">
          <button v-for="c in CATEGORIAS" :key="c.id" type="button" class="email__categoria"
                  :class="{ 'email__categoria--ativa': marcadorAtual === c.id }"
                  :aria-pressed="marcadorAtual === c.id" @click="trocar(c.id)">{{ c.rotulo }}</button>
        </nav>
        <p v-if="desfazerSpam.length" class="aviso aviso--info pequeno email__desfazer-spam" role="status">
          {{ desfazerSpam.length }} marcada(s) como spam.
          <button type="button" class="botao botao--pequeno botao--contorno" @click="desfazerOSpam">Desfazer</button>
        </p>

        <label v-if="mensagens.length" class="email__todas pequeno">
          <input type="checkbox" :checked="todasMarcadas" @change="alternarTodas" />
          <span>selecionar tudo</span>
        </label>

        <p v-if="carregando" class="apagado pequeno">carregando…</p>
        <!-- 🆕 09/12 (E4): Rascunhos vêm do Gmail -->
        <template v-else-if="caixaAtual === 'rascunhos'">
          <p v-if="!rascunhosGmail.length" class="apagado pequeno">Nenhum rascunho.</p>
          <div v-for="r in rascunhosGmail" :key="r.id" class="email__item email__especial">
            <button class="email__abrir" type="button" @click="abrirRascunho(r)">
              <span class="email__linha1"><span class="email__de">{{ r.para || '(sem destinatário)' }}</span></span>
              <span class="email__linha2"><span class="email__assunto">{{ r.assunto || '(sem assunto)' }}</span></span>
            </button>
            <button class="botao botao--pequeno botao--fantasma" type="button" @click="descartarRascunho(r)">Descartar</button>
          </div>
        </template>
        <!-- 🆕 09/12 (E5): a fila de envio -->
        <template v-else-if="caixaAtual === 'agendados'">
          <p v-if="!agendados.length" class="apagado pequeno">Nenhum envio agendado.</p>
          <div v-for="a in agendados" :key="a.id" class="email__item email__especial">
            <span class="email__abrir">
              <span class="email__linha1">
                <span class="email__de">{{ a.para }}</span>
                <span class="apagado pequeno email__quando">{{ new Date(a.enviar_em).toLocaleString('pt-BR') }}</span>
              </span>
              <span class="email__linha2">
                <span class="email__assunto">{{ a.assunto || '(sem assunto)' }}</span>
                <span v-if="a.estado === 'falhou'" class="chip chip--pequeno chip--erro" :title="a.motivo">falhou</span>
              </span>
            </span>
            <input v-if="a.tipo === 'agendado' && a.estado === 'pendente'" class="campo__entrada email__nova-hora"
                   type="datetime-local" :value="paraCampoData(a.enviar_em)"
                   @change="reagendar(a, $event.target.value)" />
            <button v-if="a.estado === 'pendente'" class="botao botao--pequeno botao--fantasma" type="button"
                    @click="cancelarAgendado(a)">Cancelar envio</button>
          </div>
        </template>
        <div v-else-if="!mensagens.length" class="email__vazio">
          <i class="bi bi-inbox" aria-hidden="true"></i>
          <p>Nenhuma mensagem por aqui.</p>
          <p class="apagado pequeno">Clique em <strong>Atualizar</strong> para buscar as novas.</p>
        </div>
        <!-- 🚨 DUAS ALTURAS DE INFORMAÇÃO, NÃO UMA FILA. A linha antiga punha
             remetente, assunto, cliente, clipe e hora lado a lado, todos com
             o mesmo peso -- e numa caixa de 336 mensagens isso obriga a LER
             cada linha inteira para achar qualquer coisa. Remetente e hora em
             cima, assunto embaixo: o olho varre a primeira coluna e só desce
             onde interessa. -->
        <div
          v-for="m in mensagens"
          :key="m.id"
          class="email__item"
          :class="{ 'email__item--aberta': aberta && aberta.id === m.id,
                    'email__item--nova': !m.lida }"
        >
          <input
            class="email__marca"
            type="checkbox"
            :checked="marcadas.includes(m.id)"
            :aria-label="`Selecionar: ${m.assunto || 'sem assunto'}`"
            @change="alternarMarcada(m.id)"
          />

          <!-- ⚠️ A estrela é botão PRÓPRIO, fora do que abre a mensagem:
               estrelar sem abrir é metade do uso dela. -->
          <button
            class="email__estrela"
            :class="{ 'email__estrela--ligada': m.estrela }"
            type="button"
            :title="m.estrela ? 'Tirar a estrela' : 'Marcar com estrela'"
            :aria-label="m.estrela ? 'Tirar a estrela' : 'Marcar com estrela'"
            @click.stop="alternarEstrela(m)"
          >
            <i class="bi" :class="m.estrela ? 'bi-star-fill' : 'bi-star'"></i>
          </button>

          <button class="email__abrir" type="button" @click="abrir(m.id)">
            <span class="email__linha1">
              <span class="email__inicial"
                    :style="{ background: corDaInicial(m) }" aria-hidden="true">
                {{ iniciais(m) }}
              </span>
              <span class="email__de">{{ m.remetente_nome || m.remetente }}</span>
              <i v-if="m.tem_anexo" class="bi bi-paperclip apagado" aria-hidden="true"></i>
              <span class="apagado pequeno email__quando">{{ quando(m.enviado_em) }}</span>
            </span>
            <span class="email__linha2">
              <span class="email__assunto">{{ m.assunto || '(sem assunto)' }}</span>
              <!-- 🚨 O CHIP DO CLIENTE É O QUE ESTA CAIXA TEM E O GMAIL NÃO.
                   Ficava só dentro da mensagem aberta; na lista, é ele que
                   transforma "um e-mail" em "um e-mail da Pastelaria". -->
              <span v-if="m.cliente_nome" class="chip chip--pequeno email__cliente">
                {{ m.cliente_nome }}
              </span>
              <!-- 🔵 22/10: na Lixeira convivem duas coisas diferentes -- a
                   que dá para restaurar no Gmail e a que já não existe lá.
                   Sem esta marca, descobrir qual é qual custa um clique por
                   mensagem, e o aviso só aparecia com ela aberta. -->
              <span v-if="m.sumida_do_gmail_em"
                    class="chip chip--pequeno email__orfa"
                    title="Removida do Gmail — esta é a única cópia que existe">
                só a nossa cópia
              </span>
            </span>
          </button>
        </div>
        <!-- 🆕 09/12 (E3): sem o teto de 60 -->
        <button v-if="temMais && !['rascunhos', 'agendados'].includes(caixaAtual)"
                class="botao botao--pequeno botao--contorno email__mais" type="button"
                :disabled="carregandoMais" @click="carregarMais">
          {{ carregandoMais ? 'carregando…' : 'Carregar mais' }}
        </button>
        <!-- 🆕 09/12 (E3): resultado da busca do Gmail que não está no painel -->
        <template v-if="foraDoEspelho.length">
          <p class="email__subtitulo pequeno">Fora do painel ({{ foraDoEspelho.length }}) — abra no Gmail</p>
          <div v-for="f in foraDoEspelho" :key="f.id_externo" class="email__fora pequeno">
            <strong>{{ f.assunto || '(sem assunto)' }}</strong>
            <span class="apagado">{{ f.remetente }}</span>
            <span class="apagado">{{ f.trecho }}</span>
          </div>
        </template>
        <button v-if="proximaGmail" class="botao botao--pequeno botao--contorno email__mais" type="button"
                @click="buscarNoGmail(true)">Mais resultados do Gmail</button>
      </div>

      <!-- leitura -->
      <div class="cartao email__leitura">
        <div v-if="!aberta" class="email__vazio">
          <i class="bi bi-envelope-open" aria-hidden="true"></i>
          <p>Escolha uma mensagem para ler</p>
        </div>
        <template v-else>
          <!-- 🚨 CABEÇALHO FIXO. Numa mensagem longa, rolar fazia sumir de
               QUEM ela é -- e responder sem ver o remetente é como se
               responde para a pessoa errada. -->
          <header class="email__cabecalho">
            <div class="email__cabecalho-topo">
              <h2 class="email__titulo">{{ aberta.assunto || '(sem assunto)' }}</h2>
              <div class="linha">
                <button class="botao botao--pequeno botao--contorno" type="button"
                        title="Responder (r)" @click="responder(false)">
                  <i class="bi bi-reply" aria-hidden="true"></i> Responder
                </button>
                <!-- 🆕 09/12 (E3) -->
                <button class="botao botao--pequeno botao--fantasma" type="button"
                        title="Responder a todos" @click="responderTodos">
                  <i class="bi bi-reply-all" aria-hidden="true"></i> Responder a todos
                </button>
                <!-- 🆕 09/12 (E4): marcador criado e aplicado daqui -->
                <select v-if="!semEscritaNoGmail" class="email__tamanho" title="Aplicar marcador"
                        @change="$event.target.value === '__novo' ? novoMarcador() : aplicarMarcador($event.target.value); $event.target.value = ''">
                  <option value="">Marcador…</option>
                  <option v-for="m in marcadoresDoUsuario" :key="m.id" :value="m.id_externo">{{ m.nome }}</option>
                  <option value="__novo">+ Novo marcador</option>
                </select>
                <button v-if="marcadorAtual && marcadoresDoUsuario.some((m) => m.id_externo === marcadorAtual)"
                        class="botao botao--pequeno botao--fantasma" type="button"
                        @click="aplicarMarcador(marcadorAtual, true)">Tirar deste marcador</button>
                <button v-if="!semEscritaNoGmail"
                        class="botao botao--pequeno botao--fantasma botao--icone"
                        type="button" title="Marcar como não lida (u)"
                        aria-label="Marcar como não lida"
                        @click="marcarNaoLida(aberta)">
                  <i class="bi bi-envelope" aria-hidden="true"></i>
                </button>
                <!-- Arquivar tira a mensagem da vista: ação sobre o registro,
                     e pela régua de 28/08 ela tem palavra. O envelope de
                     "não lida" fica só ícone -- é convenção de caixa de
                     correio e o atalho `u` está no ícone de ajuda. -->
                <button v-if="!aberta.na_lixeira_desde && !semEscritaNoGmail"
                        class="botao botao--pequeno botao--fantasma"
                        type="button" title="Arquivar (e)"
                        @click="arquivarAberta">
                  <i class="bi bi-archive" aria-hidden="true"></i>
                  Arquivar
                </button>
                <!-- 🔵 17/09: excluir e restaurar, espelhando o Gmail --
                     um ou outro, nunca os dois, porque não faz sentido
                     restaurar o que não está na lixeira. -->
                <button v-if="!aberta.na_lixeira_desde && !semEscritaNoGmail"
                        class="botao botao--pequeno botao--fantasma"
                        type="button" title="Excluir"
                        @click="excluirAberta">
                  <i class="bi bi-trash" aria-hidden="true"></i>
                  Excluir
                </button>
                <!-- 🚨 NADA DE "RESTAURAR" NUMA MENSAGEM QUE NÃO EXISTE MAIS.
                     Este botão ficava colado no aviso logo abaixo, que diz
                     exatamente que restaurar não dá -- e o Gmail devolve 404.
                     O aviso explica; o botão só prometia. -->
                <button v-else-if="!semEscritaNoGmail"
                        class="botao botao--pequeno botao--contorno"
                        type="button" title="Restaurar para a Caixa"
                        @click="restaurarAberta">
                  <i class="bi bi-arrow-counterclockwise" aria-hidden="true"></i>
                  Restaurar
                </button>
              </div>
              <!-- 🚨 ESTE AVISO FICOU SENDO A ÚNICA EXPLICAÇÃO, desde que os
                   botões que não funcionam saíram (22/10). Então ele diz o que
                   some e por quê -- botão que desaparece sem palavra é o
                   mesmo defeito do rótulo que mente, pelo avesso. -->
              <p v-if="aberta.sumida_do_gmail_em" class="aviso aviso--erro pequeno">
                <i class="bi bi-exclamation-triangle" aria-hidden="true"></i>
                Removida do Gmail — esta é a única cópia que existe. Não dá
                para restaurar, arquivar nem excluir lá; só responder.
              </p>
            </div>
            <p class="apagado pequeno mono">
              {{ aberta.remetente }} ·
              {{ new Date(aberta.enviado_em).toLocaleString('pt-BR') }}
            </p>
          </header>

          <!-- a mesma faixa da ficha do WhatsApp: quem é, ou como vincular -->
          <p v-if="aberta.cliente_nome" class="chip chip--acento">
            <i class="bi bi-building" aria-hidden="true"></i> {{ aberta.cliente_nome }}
          </p>
          <div v-if="aberta.bitrix" class="gaveta__bitrix">
            <strong class="pequeno">Aparece no Bitrix</strong>
            <span v-if="aberta.bitrix.nome">{{ aberta.bitrix.nome }}</span>
            <span v-if="aberta.bitrix.empresa" class="apagado pequeno">{{ aberta.bitrix.empresa }}</span>
            <span v-if="aberta.bitrix.tipo" class="chip">{{ aberta.bitrix.tipo }}</span>
            <span class="apagado pequeno">Sistema antigo — <strong>não é vínculo</strong>.</span>
          </div>

          <div v-if="!aberta.cliente_nome" class="email__vincular">
            <!-- O campo de busca logo abaixo já diz o que fazer; a frase só
                 repetia o estado que o bloco inteiro anuncia. -->
            <p class="apagado pequeno">Remetente sem cliente vinculado.</p>
            <input v-model="buscaEmpresa" class="campo__entrada" type="search"
                   placeholder="Buscar empresa por nome ou CNPJ"
                   @input="procurarEmpresa" />
            <ul v-if="achados.length" class="gaveta__lista">
              <li v-for="c in achados" :key="c.id">
                <button class="botao botao--pequeno botao--contorno gaveta__achado"
                        type="button" @click="vincular(c.id)">
                  <span>{{ c.nome }}</span>
                  <span class="apagado pequeno mono">{{ c.documento }}</span>
                </button>
              </li>
            </ul>
          </div>

          <!-- 🚨 ATÉ 12/08 ISTO ERA SÓ UM SELO. A tela dizia "tem anexo" e
               não deixava abrir: 48 dos 226 e-mails, e quem precisava do
               boleto ia no Gmail. Os bytes continuam no Google -- guardá-los
               custaria ~360 MB/ano para duplicar o que já está lá --, mas
               agora o clique busca na hora. -->
          <div v-if="aberta.anexos && aberta.anexos.length"
               class="linha linha--quebra pequeno">
            <button
              v-for="(a, i) in aberta.anexos"
              :key="a.nome + i"
              class="botao botao--pequeno botao--contorno"
              type="button"
              :disabled="baixando === i"
              :title="a.id_externo
                ? `Baixar ${a.nome}`
                : 'Anexo sem id no Gmail — abra pelo Gmail'"
              @click="baixarAnexo(i, a)"
            >
              <span v-if="baixando === i" class="girando"></span>
              <i v-else class="bi bi-paperclip" aria-hidden="true"></i>
              {{ a.nome }}
              <span v-if="a.tamanho" class="apagado">{{ tamanho(a.tamanho) }}</span>
            </button>
            <!-- 🆕 09/12 (E3): ver imagem e PDF sem baixar -->
            <template v-for="(a, i) in aberta.anexos" :key="'v' + a.nome + i">
              <button v-if="podeVer(a) && a.id_externo" class="botao botao--pequeno botao--fantasma"
                      type="button" :title="`Ver ${a.nome}`" @click="verAnexo(i, a)">
                <i class="bi bi-eye" aria-hidden="true"></i> Ver
              </button>
            </template>
          </div>

          <pre class="email__corpo">{{ aberta.texto || '(sem texto legível)' }}</pre>

          <!-- 🚨 O FIO. `thread_externa` é coluna desde a migração 014 e nunca
               foi usada: cada mensagem aparecia solta, e uma troca de seis
               e-mails virava seis linhas idênticas na lista, sem ninguém saber
               que eram a mesma conversa. -->
          <section v-if="fio.length > 1" class="email__fio">
            <h3 class="email__subtitulo">
              Nesta conversa ({{ fio.length }} mensagens)
            </h3>
            <button
              v-for="f in fio"
              :key="f.id"
              class="email__fio-item"
              :class="{ 'email__fio-item--atual': f.id === aberta.id }"
              type="button"
              @click="abrir(f.id)"
            >
              <span class="email__fio-de">{{ f.remetente_nome || f.remetente }}</span>
              <span class="apagado pequeno">{{ quando(f.enviado_em) }}</span>
            </button>
          </section>
        </template>
      </div>
    </div>

    <!-- 🆕 09/12 (E5): a janela do "Desfazer", como no Gmail -->
    <div v-if="desfazendo" class="email__desfazer" role="status">
      <span>Enviando em {{ desfazendo.restante }} s…</span>
      <button class="botao botao--pequeno botao--contorno" type="button" @click="desfazerEnvio">Desfazer</button>
    </div>

    <!-- 🆕 09/12 (E3): pré-visualização do anexo -->
    <div v-if="previa" class="modal" @click.self="fecharPrevia">
      <div class="email__previa-caixa" role="dialog" aria-modal="true" :aria-label="previa.nome">
        <div class="linha email__previa-topo">
          <strong class="pequeno">{{ previa.nome }}</strong>
          <button class="botao botao--pequeno botao--fantasma" type="button" @click="fecharPrevia">Fechar</button>
        </div>
        <img v-if="/^image\//.test(previa.mime || '')" :src="previa.url" :alt="previa.nome" class="email__previa-img" />
        <iframe v-else :src="previa.url" :title="previa.nome" class="email__previa-pdf"></iframe>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* 🆕 09/12 — E1 a E5 */
/* ⚠️ `chip--pequeno` é SCOPED nas telas que a definem: sem esta regra aqui a
   marcação sai sem estilo (a conferência do build não pega, o jsdom também não). */
.chip--pequeno { font-size: var(--txt-xs); padding: 1px 6px; }
.email__gmail-busca { display: inline-flex; align-items: center; gap: var(--e-1); white-space: nowrap; }
.email__reconectar { display: inline-flex; align-items: center; gap: var(--e-2); opacity: 0.85; }
.email__config { display: flex; flex-direction: column; gap: var(--e-2); margin-bottom: var(--e-3); }
.email__config-grade { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: var(--e-2); }
.email__filtro { justify-content: space-between; border-bottom: 1px solid var(--borda); padding: var(--e-1) 0; }
.email__agendar { align-items: flex-end; }
.email__especial { align-items: center; }
.email__nova-hora { max-width: 200px; }
.email__mais { align-self: center; margin: var(--e-2) auto; display: block; }
.email__fora { display: flex; flex-direction: column; gap: 2px; padding: var(--e-2); border-bottom: 1px solid var(--borda); }
.email__desfazer {
  position: fixed; left: 50%; bottom: var(--e-5); transform: translateX(-50%);
  z-index: var(--z-flutuante); display: flex; align-items: center; gap: var(--e-3);
  padding: var(--e-2) var(--e-4); background: var(--superficie); border: 1px solid var(--borda);
  border-radius: var(--r-md); box-shadow: var(--sombra-2);
}
.email__previa-caixa {
  background: var(--superficie); border-radius: var(--r-md); padding: var(--e-3);
  width: min(900px, 94vw); max-height: 90vh; display: flex; flex-direction: column; gap: var(--e-2);
}
.email__previa-topo { justify-content: space-between; }
.email__previa-img { max-width: 100%; max-height: 78vh; object-fit: contain; align-self: center; }
.email__previa-pdf { width: 100%; height: 78vh; border: 0; }
/* A barra fica GRUDADA acima das colunas, com respiro embaixo: sem a margem
   o botão de recolher parecia flutuando solto sobre a lista. */
.email__barra {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--e-2);
  padding: var(--e-2) var(--e-3);
  margin-bottom: var(--e-3);
  background: var(--superficie);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-lg);
  box-shadow: var(--sombra-1);
}
.email__acoes { flex-wrap: wrap; gap: var(--e-1); }
.email__separador {
  width: 1px; height: 20px;
  background: var(--borda);
  margin: 0 var(--e-1);
}
/* Desabilitado tem que PARECER desabilitado, senão vira clique frustrado. */
.email__acoes .botao:disabled { opacity: .45; cursor: not-allowed; }

/* 🚨 AS TRES AREAS DIVIDEM A MESMA ALTURA e rolam por dentro. Antes cada
   cartao terminava onde o conteudo dele acabava, e o desalinhamento aparecia
   de cara -- lista curta ao lado de leitura longa. */
.email {
  display: grid;
  grid-template-columns: 190px minmax(280px, 360px) 1fr;
  gap: var(--e-3);
  align-items: stretch;
  height: calc(100vh - 250px);   /* desconta cabeçalho + barra de ações */
  min-height: 420px;
}
.email--sem-menu { grid-template-columns: minmax(280px, 360px) 1fr; }

/* Abaixo de 1100px o painel ja tem o menu lateral dele: dois menus lado a
   lado espremem a leitura. A lista some e fica só o que se está lendo. */
@media (max-width: 1100px) {
  .email { grid-template-columns: minmax(260px, 320px) 1fr; }
  .email__lado { display: none; }
}
@media (max-width: 760px) {
  .email { grid-template-columns: 1fr; height: auto; }
  .email__lista, .email__leitura { max-height: 60vh; }
}

.email__lado { padding: var(--e-2); display: flex; flex-direction: column; gap: 2px; }

.email__inicial {
  width: 26px; height: 26px; flex: none;
  display: grid; place-items: center;
  border-radius: var(--r-full);
  color: #fff; font-size: var(--txt-sm); font-weight: 600;
}
.email__de {
  width: 150px; flex: none;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.email__assunto {
  flex: 1; min-width: 0;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  color: var(--texto-fraco);
}
/* 🔵 22/10: a marca da mensagem órfã, na Lixeira. Mesma forma do chip do
   cliente, cor de aviso -- é informação de ESTADO, não de identidade, e o
   chip do cliente ao lado continua sendo quem a mensagem é. */
.email__orfa { flex: none; white-space: nowrap; background: var(--aviso-fundo, #fdecea); color: var(--aviso-texto, #a32018); }
.email__cliente { flex: none; max-width: 130px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.email__quando { flex: none; width: 46px; text-align: right; font-variant-numeric: tabular-nums; }

/* Não lida em negrito e com barra: é o que a pessoa procura ao abrir. */
.email__item--nova { border-left: 3px solid var(--acento); }
.email__item--nova .email__de { font-weight: 700; }

/* Botão quadrado: ocupa o mínimo. Espaço de tela é caro, e formatação é
   coisa que se reconhece pelo ícone, não pelo rótulo. */
.email__quadrado {
  width: 30px; height: 30px; flex: none;
  display: grid; place-items: center;
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-sm);
  background: var(--superficie);
  color: var(--texto-fraco);
  cursor: pointer;
  font-size: var(--txt-sm);
  font-family: var(--fonte);
}
.email__quadrado:hover { background: var(--superficie-2); color: var(--texto); }
.email__quadrado--ligado { background: var(--acento-suave); color: var(--acento); border-color: var(--acento-borda); }

.email__ferramentas {
  display: flex; flex-wrap: wrap; align-items: center; gap: 2px;
  padding: var(--e-1);
  border: var(--borda-fina) solid var(--borda);
  border-bottom: none;
  border-radius: var(--r-sm) var(--r-sm) 0 0;
  background: var(--superficie-2);
}
.email__tamanho {
  height: 30px; border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-sm); background: var(--superficie);
  font-size: var(--txt-sm); font-family: var(--fonte); color: var(--texto-fraco);
}

.email__editor {
  min-height: 190px; max-height: 40vh; overflow-y: auto;
  padding: var(--e-3);
  border: var(--borda-fina) solid var(--borda);
  border-radius: 0 0 var(--r-sm) var(--r-sm);
  background: var(--superficie);
  font-size: var(--txt-md);
  line-height: 1.55;
}
.email__editor:focus { outline: none; box-shadow: var(--foco); }
.email__editor blockquote {
  margin: 0 0 0 var(--e-2); padding-left: var(--e-2);
  border-left: 3px solid var(--borda-forte); color: var(--texto-fraco);
}
.email__para .linha { gap: var(--e-1); }
.email__para .campo__entrada { flex: 1; }

.email__anexos { gap: var(--e-2); align-items: center; }
.email__tirar {
  border: none; background: transparent; cursor: pointer;
  color: var(--texto-fraco); font-size: var(--txt-md); line-height: 1;
  padding: 0 0 0 4px;
}
.email__tirar:hover { color: var(--erro); }

.email__painel { padding: var(--e-4); margin-bottom: var(--e-3); display: flex; flex-direction: column; gap: var(--e-2); }
.email__area { font-family: var(--fonte-mono); font-size: var(--txt-sm); resize: vertical; }
.email__previa {
  border: var(--borda-fina) dashed var(--borda-forte);
  border-radius: var(--r-sm);
  padding: var(--e-2);
  background: var(--superficie-2);
}
.gaveta__bitrix {
  display: flex; flex-direction: column; gap: 2px;
  padding: var(--e-2); margin: var(--e-2) 0;
  border-left: 3px solid var(--aviso);
  background: var(--aviso-suave);
  border-radius: var(--r-sm);
}
.email__vincular { display: flex; flex-direction: column; gap: var(--e-2); margin: var(--e-2) 0; }
.gaveta__lista { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--e-1); max-height: 200px; overflow-y: auto; }
.gaveta__achado { width: 100%; display: flex; justify-content: space-between; gap: var(--e-2); text-align: left; }

.email__vazio {
  display: flex; flex-direction: column; align-items: center; gap: var(--e-1);
  padding: var(--e-6) var(--e-3); text-align: center; color: var(--texto-apagado);
}
.email__vazio i { font-size: 30px; opacity: .5; }
.email__vazio p { margin: 0; }
.email__marcador {
  display: flex;
  justify-content: space-between;
  gap: var(--e-2);
  padding: var(--e-2);
  border: none;
  background: transparent;
  border-radius: var(--r-sm);
  cursor: pointer;
  text-align: left;
  font-family: var(--fonte);
  font-size: var(--txt-sm);
  color: var(--texto);
}
.email__marcador:hover { background: var(--superficie-2); }
.email__marcador--ativo { background: var(--acento-suave); color: var(--acento); font-weight: 600; }

.email__lista {
  padding: var(--e-2);
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-height: 0;   /* sem isto o filho de grid não encolhe e a rolagem não nasce */
}
.email__item {
  display: flex;
  align-items: center;
  gap: var(--e-2);
  min-width: 0;
  padding: var(--e-2);
  border: none;
  border-bottom: var(--borda-fina) solid var(--borda);
  /* 🚨 A BARRA DE NÃO LIDA. 3px à esquerda em vez de negrito no texto inteiro:
     negrito muda a largura das palavras e faz a lista "tremer" conforme as
     mensagens são abertas. A barra não mexe em nada. */
  border-left: 3px solid transparent;
  background: transparent;
  text-align: left;
  font-family: var(--fonte);
}
.email__item:hover { background: var(--superficie-2); }
.email__item--aberta { background: var(--acento-suave); }
.email__item--nova { border-left-color: var(--acento); background: var(--superficie); }
.email__item--nova .email__de { font-weight: var(--peso-forte); color: var(--texto); }

/* O que abre a mensagem é só o miolo: caixa de seleção e estrela ficam de
   fora, senão marcar uma mensagem a abriria junto. */
.email__abrir {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
  border: 0;
  background: none;
  padding: 0;
  cursor: pointer;
  text-align: left;
  font-family: var(--fonte);
}
.email__linha1 { display: flex; align-items: center; gap: var(--e-2); min-width: 0; }
.email__linha2 { display: flex; align-items: center; gap: var(--e-2); min-width: 0; }

.email__de {
  flex: 1 1 auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--texto-fraco);
}
.email__quando { flex: none; white-space: nowrap; }
.email__assunto {
  flex: 1 1 auto;
  min-width: 0;
  font-size: var(--txt-sm);
  color: var(--texto-fraco);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.email__cliente { flex: none; }

.email__marca { flex: none; }
.email__estrela {
  flex: none;
  border: 0;
  background: none;
  padding: 2px;
  cursor: pointer;
  color: var(--texto-apagado);
  line-height: 1;
}
.email__estrela:hover { color: var(--aviso); }
.email__estrela--ligada { color: var(--aviso); }

/* ---- abas de caixa ------------------------------------------------------
   Pasta de planilha: a ativa "sai" da linha, as outras ficam recuadas. */
.caixas {
  display: flex;
  gap: 2px;
  align-items: flex-end;
  margin-bottom: -1px;
  overflow-x: auto;
}
.caixas__aba {
  display: flex;
  align-items: center;
  gap: var(--e-2);
  flex: none;
  padding: var(--e-2) var(--e-3);
  border: var(--borda-fina) solid var(--borda);
  border-bottom: none;
  border-radius: var(--r-md) var(--r-md) 0 0;
  background: var(--superficie-2);
  color: var(--texto-fraco);
  font-family: var(--fonte);
  font-size: var(--txt-sm);
  cursor: pointer;
  white-space: nowrap;
}
.caixas__aba:hover { color: var(--texto); }
.caixas__aba--ativa {
  background: var(--superficie);
  color: var(--texto);
  font-weight: var(--peso-forte);
  /* +1px de altura e fundo igual ao painel: é o que faz a aba parecer
     CONTINUAR na área de leitura, em vez de flutuar acima dela. */
  padding-top: calc(var(--e-2) + 2px);
}
.caixas__aba:focus-visible { outline: none; box-shadow: var(--foco); }
.caixas__cor {
  width: 8px;
  height: 8px;
  border-radius: var(--r-full);
  flex: none;
}

/* A segunda fileira (Entrada/Arquivadas/Lixeira) fica colada na primeira
   por padrão (margin-bottom: -1px do .caixas); esta reabre o respiro. */
.caixas--secundaria { margin-top: var(--e-2); margin-bottom: 0; }

.email__de-fixo {
  display: flex;
  align-items: center;
  gap: var(--e-2);
  padding: var(--e-2) 0;
  border-bottom: var(--borda-fina) solid var(--borda);
  margin-bottom: var(--e-2);
}

.email__lote {
  display: flex;
  align-items: center;
  gap: var(--e-1);
  padding: var(--e-2);
  background: var(--acento-suave);
  border-bottom: var(--borda-fina) solid var(--acento-borda);
  position: sticky;
  top: 0;
  z-index: var(--z-conteudo);
}
/* 🆕 09/12 (noite): categorias do Gmail na Entrada. */
.email__categorias {
  display: flex; flex-wrap: wrap; gap: var(--e-1);
  padding: var(--e-2) var(--e-3); border-bottom: var(--borda-fina) solid var(--borda);
}
.email__categoria {
  height: 30px; padding: 0 var(--e-3); border-radius: var(--r-full);
  border: var(--borda-fina) solid var(--borda); background: var(--superficie);
  color: var(--texto); font-family: var(--fonte); font-size: var(--txt-sm); cursor: pointer;
}
.email__categoria--ativa {
  border-color: var(--acento); background: var(--acento-suave); color: var(--acento-texto);
  font-weight: var(--peso-forte);
}
.email__categoria:focus-visible { outline: none; box-shadow: var(--foco); }
.email__desfazer-spam { display: flex; align-items: center; gap: var(--e-2); margin: var(--e-2) var(--e-3); }

.email__todas {
  display: flex;
  align-items: center;
  gap: var(--e-2);
  padding: var(--e-1) var(--e-2);
  color: var(--texto-fraco);
}

.email__leitura { padding: 0; overflow-y: auto; min-height: 0; }

/* Cabeçalho fixo: numa mensagem longa, rolar fazia sumir de quem ela é. */
.email__cabecalho {
  position: sticky;
  top: 0;
  z-index: var(--z-conteudo);
  padding: var(--e-4);
  background: var(--superficie);
  border-bottom: var(--borda-fina) solid var(--borda);
}
.email__cabecalho-topo {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: var(--e-3);
}
.email__leitura > *:not(.email__cabecalho) { padding-left: var(--e-4); padding-right: var(--e-4); }

.email__subtitulo {
  font-size: var(--txt-sm);
  text-transform: uppercase;
  letter-spacing: .06em;
  color: var(--texto-apagado);
  margin: var(--e-4) 0 var(--e-2);
}
.email__fio { padding-bottom: var(--e-4); }
.email__fio-item {
  display: flex;
  justify-content: space-between;
  gap: var(--e-2);
  width: 100%;
  padding: var(--e-2);
  border: 0;
  border-bottom: var(--borda-fina) solid var(--borda);
  background: none;
  cursor: pointer;
  text-align: left;
  font-family: var(--fonte);
  font-size: var(--txt-sm);
}
.email__fio-item:hover { background: var(--superficie-2); }
.email__fio-item--atual {
  background: var(--acento-suave);
  border-left: 3px solid var(--acento);
}
.email__fio-de { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.email__lado { overflow-y: auto; min-height: 0; }
.email__titulo { font-size: var(--txt-lg); margin: 0 0 var(--e-1); }
/* Largura de leitura confortável. Texto esticado até a borda de uma tela
   larga cansa: o olho perde a linha na volta. */
.email__corpo {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  font-family: var(--fonte);
  font-size: var(--txt-md);
  line-height: 1.55;
  /* ⚠️ O token `--largura-texto` existia desde o primeiro dia e não era
     usado: havia um `65ch` escrito à mão aqui. Texto esticado até a borda de
     uma tela larga cansa -- o olho perde a linha na volta. */
  max-width: var(--largura-texto);
  margin-top: var(--e-3);
  padding-bottom: var(--e-4);
}
</style>
