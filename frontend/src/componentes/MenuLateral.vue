<script setup>
/* ============================================================================
   Menu lateral.
   ----------------------------------------------------------------------------
   🚨 O menu é DESENHADO, não decidido. Título, rota e ícone vêm de
   /api/telas — este componente não tem uma linha de "se for admin, mostra".
   Acrescentar uma tela é mexer em `movizap/telas.py`; aqui não se toca.

   🚨 O AGRUPAMENTO DEIXOU DE SAIR DO PREFIXO EM 21/10. Grupo e subgrupo são
   dados da tela (`movizap/telas.py`), porque o código é imutável e deduzir o
   grupo dele impedia pôr "Ligações" dentro de Atendimento. Continua sendo
   apresentação, não permissão.
   ============================================================================ */
import { iniciais, corDaInicial } from '../util/avatar.js'
import { fotoDe } from '../util/fotos.js'
import TemaDesenho from './TemaDesenho.vue'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { sessao, sair } from '../estado/sessao.js'
import { notificacoes } from '../estado/notificacoes.js'
import { api } from '../api/cliente.js'
import { repetirVisivel } from '../util/visivel.js'

const router = useRouter()
const rota = useRoute()

// 🔵 Erika pediu o selo de mensagem nova (15/09) -- a API já existia
// (`/api/chat/nao-lidas`, "o selo do menu" na própria docstring) e nada a
// chamava: mensagem no chat interno só se descobria abrindo a tela.
const naoLidas = ref(0)

/* 🔵 22/10, pedido dele: o selo do Chat interno passa a ter irmãos -- o do
   WhatsApp (*"conforme notificações da aba 'Minhas'"*) e o do E-mail (não
   lidos), e o cabeçalho de "Atendimento" fechado mostra A SOMA DOS TRÊS.

   🚨 OS DOIS NOVOS NÃO ABREM UM TERCEIRO RITMO. O `Notificador.vue` está
   montado no `App.vue` e já pergunta `/api/eu/notificacoes` de 8 em 8 s em
   TODA tela; o número de "Minhas" e o de e-mail saem de lá, do estado
   reativo, sem uma requisição nova. Selo que pisca em dois relógios
   diferentes (8 s e 15 s) mostraria soma que não bate com as partes por
   alguns segundos, e "a bolinha não pode discordar da aba" é a regra desta
   casa desde 24/09.

   ⚠️ O do Chat interno continua tendo chamada própria porque `nao-lidas` e
   `mencoes` exigem a ATD_6.1 e trazem a conta de menção separada (a que muda
   a COR do selo) -- juntá-los a esta rota é uma limpeza de outro dia. */
const naoLidasWhatsapp = computed(() => notificacoes.abas?.minhas || 0)
const naoLidosEmail = computed(() => notificacoes.email_nao_lidos || 0)
/* 🔵 22/10: o quarto selo -- solicitações de formulário ainda novas. O número
   já vem travado no backend por quem tem a FRM_1.1 e por quem não desligou o
   aviso na CFG_11.1, então aqui não há regra nenhuma: zero não desenha nada. */
const solicitacoesNovas = computed(() => notificacoes.solicitacoes_novas || 0)

/* A soma que o grupo fechado carrega. Os três, sempre -- inclusive quando um
   deles é zero: é a mesma conta, só sem a parcela. */
const somaDoGrupo = computed(
  () => naoLidasWhatsapp.value + naoLidas.value + naoLidosEmail.value
        + solicitacoesNovas.value)

/* O selo de um item qualquer. Fora destes três códigos não há selo: devolver
   0 é o que faz o `v-if` do template não desenhar nada. */
function seloDaTela(codigo) {
  if (codigo === 'ATD_1.1') return naoLidasWhatsapp.value
  if (codigo === 'ATD_6.1') return naoLidas.value
  if (codigo === 'EML_1.1') return naoLidosEmail.value
  if (codigo === 'FRM_1.1') return solicitacoesNovas.value
  return 0
}

function textoDoSelo(codigo) {
  if (codigo === 'ATD_1.1') {
    return `${naoLidasWhatsapp.value} conversa(s) sua(s) com mensagem não lida`
  }
  if (codigo === 'EML_1.1') {
    return `${naoLidosEmail.value} e-mail(s) não lido(s) na entrada`
  }
  if (codigo === 'FRM_1.1') {
    return `${solicitacoesNovas.value} solicitação(ões) nova(s) de formulário`
  }
  return mencoes.value > 0
    ? `${mencoes.value} vez(es) em que te chamaram pelo nome, de ${naoLidas.value} não lida(s)`
    : `${naoLidas.value} mensagem(ns) nova(s) no chat interno`
}

/* 🚨 QUANTOS SÃO SÓ 99+ NO DESENHO. O número real vai no `title`, porque
   "99+" no cabeçalho fechado é a única informação que a pessoa tem. */
function curto(n) {
  return n > 99 ? '99+' : String(n)
}

/* 🟡 S11, feito em 15/09: `/api/chat/mencoes` tem conta SEPARADA de propósito
   ("40 não lidas num grupo é rotina; UMA em que te chamaram pelo nome não
   pode esperar") e não tinha um único chamador -- o `@` de 27/08 estava pela
   metade. Um selo só, que MUDA DE COR quando há menção: dois badges no mesmo
   item de menu brigariam por 18px e nenhum dos dois seria legível. */
const mencoes = ref(0)
let timerNaoLidas = null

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

async function atualizarNaoLidas() {
  // Só chama quem tem a tela -- caso contrário é 403 certo, todo intervalo.
  if (!sessao.telas.some((t) => t.codigo === 'ATD_6.1')) return
  try {
    const r = await pendentesDoChat()
    naoLidas.value = r.nao_lidas || 0
    mencoes.value = r.mencoes.reduce((soma, s) => soma + Number(s.quantas || 0), 0)
  } catch {
    // silencioso -- selo é conveniência, não pode gerar erro na tela toda
  }
}

onMounted(() => {
  atualizarNaoLidas()
  // 🆕 09/12: aba oculta não consulta (ver `util/visivel.js`).
  timerNaoLidas = repetirVisivel(atualizarNaoLidas, 15000)
})

onUnmounted(() => timerNaoLidas && timerNaoLidas())

// 🔵 Rodrigo pediu (15/09): botão sanduíche -- aberto mostra tudo, fechado só
// ícone. Passar o mouse no fechado abre, mas sem fixar; só o botão fixa.
const CHAVE_COLAPSADO = 'movizap_menu_colapsado'

function lerColapsadoSalvo() {
  try {
    return localStorage.getItem(CHAVE_COLAPSADO) === '1'
  } catch {
    return false // sem localStorage (aba anônima, storage bloqueado): abre.
  }
}

const colapsado = ref(lerColapsadoSalvo())
const emHover = ref(false)

function alternarColapso() {
  colapsado.value = !colapsado.value
  try {
    localStorage.setItem(CHAVE_COLAPSADO, colapsado.value ? '1' : '0')
  } catch {
    // Não lembra na próxima visita -- não é motivo pra travar o clique.
  }
}

// O grid do App.vue é `auto 1fr`: a coluna do menu segue a largura real do
// `.menu`, então mudar a classe aqui já empurra o conteúdo sozinho -- não
// precisa de posição fixa nem de tocar em nenhum outro componente.
const visualCompacto = computed(() => colapsado.value && !emHover.value)

/* 🔵 19/10, pedido dele: o menu abre "em grupos e subgrupos", que ficam
   abertos até clicar de novo, e a escolha é lembrada por pessoa. Vários
   grupos podem ficar abertos ao mesmo tempo -- é decisão dele, não economia
   de código: fechar um ao abrir outro esconderia justamente o item de onde a
   pessoa acabou de sair.

   Chave própria, no mesmo desenho (e com o mesmo `try/catch` silencioso) do
   `CHAVE_COLAPSADO` acima: sem localStorage o menu abre e não lembra, que é
   degradar, não quebrar. */
const CHAVE_GRUPOS = 'movizap_menu_grupos'

function lerGruposSalvos() {
  try {
    const cru = localStorage.getItem(CHAVE_GRUPOS)
    return cru ? new Set(JSON.parse(cru)) : null
  } catch {
    return null // storage bloqueado ou JSON estragado: cai no padrão.
  }
}

const fechados = ref(new Set())
const salvoCarregado = ref(false)

/** 🚨 Guarda-se o que está FECHADO, não o que está aberto.

    Grupo novo (e a tela Agendamentos vem aí) nasce ABERTO para quem já tem
    escolha gravada. Se a lista fosse de abertos, toda entrega nova nasceria
    escondida para quem usa o painel há mais tempo -- e ninguém descobriria,
    porque para mim, de conta limpa, apareceria. */
function carregarUmaVez() {
  if (salvoCarregado.value) return
  const salvo = lerGruposSalvos()
  if (salvo) fechados.value = salvo
  salvoCarregado.value = true
}
carregarUmaVez()

function gravarFechados() {
  try {
    localStorage.setItem(CHAVE_GRUPOS, JSON.stringify([...fechados.value]))
  } catch {
    // Não lembra na próxima visita -- não é motivo pra travar o clique.
  }
}

/** O grupo da tela aberta agora -- ele NASCE ABERTO, mesmo se estiver na
    lista de fechados: menu que esconde o item em que a pessoa está é o
    mesmo defeito do rótulo que mente. */
const grupoDaTelaAtual = computed(() => {
  const codigo = rota?.meta?.codigo
  if (!codigo) return null
  const tela = sessao.telas.find((t) => t.codigo === codigo)
  return tela ? tela.grupo : null
})

function estaAberto(nome) {
  if (nome === grupoDaTelaAtual.value) return true
  return !fechados.value.has(nome)
}

/* 🔵 15/12, dele: *"somente 1 menu aberto na aba lateral do movizap, evitando deixar
   muito longa, então se tiver duas abertas e clicar em outro grupo, fecha os demais
   grupos abertos - mas coloque interruptor nas configurações"* · *"o interruptor entra
   em minha conta, cada um gere o seu"*.

   Ligado (o padrão), ABRIR um grupo fecha os outros. O grupo da tela aberta agora
   continua aberto (regra de 19/10: o menu não esconde o item em que a pessoa está).
   Desligado, vale a decisão de 19/10: vários abertos.
   O valor de verdade vem de `/api/eu/menu`; o `localStorage` só evita o menu piscar
   no carregamento. Minha conta avisa a troca pelo evento `movizap:menu-um-grupo`. */
const CHAVE_UM_GRUPO = 'movizap_menu_um_grupo'
function lerUmGrupo() {
  try { return localStorage.getItem(CHAVE_UM_GRUPO) !== '0' } catch { return true }
}
const umGrupo = ref(lerUmGrupo())
function definirUmGrupo(ligado) {
  umGrupo.value = ligado !== false
  try { localStorage.setItem(CHAVE_UM_GRUPO, umGrupo.value ? '1' : '0') } catch { /* não lembra; segue */ }
}
function aoMudarUmGrupo(evento) { definirUmGrupo(evento.detail) }
/* 🔵 28/12, dele: *"No item início, só tem o item início, vamos permitir criar mais 3
   itens de atalho ali, que poderão ser escolhidos com base na árvore do menu lateral,
   assim cada usuário coloca se quiser ali - itens da configuração não aparecem na
   árvore - pode ter as 3 como 'atalho 1', 'atalho 2' e 3, e ao clicar abre um modal e
   vai andando pela árvore - a árvore pode ligar com os dados de telas e permissões
   para não ter a mais ou a menos, sem gerar contrarregra"*.

   A árvore do modal é o PRÓPRIO `grupos` deste menu (que sai de `sessao.telas`, o que
   o registro e a permissão entregaram a ESTA pessoa): não há lista paralela. Fora dela
   só o Início e a Configuração. O servidor confere de novo ao gravar. */
const atalhos = ref([null, null, null])
const atalhoAberto = ref(-1)          // qual dos 3 lugares está sendo escolhido; -1 = modal fechado
const grupoDoAtalho = ref('')         // '' = o passo dos grupos; com nome = as telas daquele grupo
const erroAtalho = ref('')
const telaDoAtalho = (cod) => (cod ? sessao.telas.find((t) => t.codigo === cod && !t.rota.includes('{')) || null : null)
/* ⚠️ A árvore sai de `sessao.telas` (a mesma fonte de `grupos`), e NÃO de `grupos`: tela que virou
   aba de outra (Agenda, Técnicos e Orçamentos dentro do Hub, as abas dos painéis) some do menu
   mas continua sendo tela da pessoa -- e é justamente a que mais pede atalho. Fora ficam o
   Início, a Configuração e rota com parâmetro: a mesma régua de `_telas_de_atalho` no servidor. */
const arvoreDeAtalho = computed(() => {
  const porGrupo = new Map()
  for (const t of sessao.telas) {
    if (!t.grupo || t.grupo === 'Configuração' || t.grupo === 'Início' || t.aba_de === 'CFG_0.1' || t.rota.includes('{')) continue
    if (!porGrupo.has(t.grupo)) porGrupo.set(t.grupo, new Map())
    const subs = porGrupo.get(t.grupo); const s = t.subgrupo || ''
    if (!subs.has(s)) subs.set(s, [])
    subs.get(s).push(t)
  }
  return [...porGrupo].map(([nome, subs]) => ({ nome,
    subgrupos: [...subs].sort(([a], [b]) => (a === '' ? -1 : b === '' ? 1 : 0)).map(([sub, telas]) => ({ nome: sub, telas })) }))
})
const grupoEscolhido = computed(() => arvoreDeAtalho.value.find((g) => g.nome === grupoDoAtalho.value) || null)
function abrirAtalho(i) { atalhoAberto.value = i; grupoDoAtalho.value = ''; erroAtalho.value = '' }
function fecharAtalho() { atalhoAberto.value = -1 }
async function gravarAtalho(codigo) {
  const novo = atalhos.value.slice(); novo[atalhoAberto.value] = codigo
  erroAtalho.value = ''
  try {
    const r = await api.put('/api/eu/menu-atalhos', { atalhos: novo })
    atalhos.value = (r && Array.isArray(r.atalhos) ? r.atalhos : novo).concat([null, null, null]).slice(0, 3)
    fecharAtalho()
  } catch (e) { erroAtalho.value = (e && e.message) || 'Não foi possível gravar o atalho.' }
}

onMounted(async () => {
  window.addEventListener('movizap:menu-um-grupo', aoMudarUmGrupo)
  try {
    const r = await api.get('/api/eu/menu')
    if (r && Array.isArray(r.atalhos)) atalhos.value = r.atalhos.concat([null, null, null]).slice(0, 3)
    if (r && typeof r.um_grupo === 'boolean') definirUmGrupo(r.um_grupo)
  } catch {
    // sem resposta: fica o que o navegador lembrava
  }
})
onUnmounted(() => window.removeEventListener('movizap:menu-um-grupo', aoMudarUmGrupo))

function alternarGrupo(nome) {
  let proximo = new Set(fechados.value)
  if (proximo.has(nome)) {
    // abrindo: com o interruptor ligado, os outros grupos fecham
    if (umGrupo.value) proximo = new Set(grupos.value.map((g) => g.nome).filter((n) => n !== nome))
    else proximo.delete(nome)
  } else {
    proximo.add(nome)
  }
  fechados.value = proximo
  gravarFechados()
}

/* 🚨 NO MENU COMPACTO NÃO EXISTE ACORDEÃO. O nome do grupo some por CSS
   (`.menu--compacto .menu__grupo-nome`), e sem ele não há onde clicar para
   reabrir: um grupo fechado sumiria sem volta. Compacto mostra tudo. */
function mostrarItens(nome) {
  return visualCompacto.value || estaAberto(nome)
}

/* 🟡 Defeito que o acordeão CRIA, e que o acordeão tem de resolver: com o
   grupo fechado, o selo de mensagem nova do chat interno some junto com o
   item -- e o selo existe exatamente para quem não está olhando a tela. O
   cabeçalho fechado passa a carregá-lo. */
/* 🔵 22/10: era só o Chat interno; passou a ser qualquer um dos três que
   têm selo. O grupo fechado some com o item E com o aviso dele, e o aviso é
   justamente para quem não está olhando -- valia para o chat em 21/10 e vale
   igual para o WhatsApp e para o e-mail agora. */
const CODIGOS_COM_SELO = ['ATD_1.1', 'ATD_6.1', 'EML_1.1']

function temSelo(grupo) {
  return grupo.subgrupos.some(
    (s) => s.telas.some((t) => CODIGOS_COM_SELO.includes(t.codigo)))
}

/** Agrupa em dois níveis, preservando a ordem em que o backend mandou.

    🚨 GRUPO SEM NENHUMA TELA VISÍVEL NÃO É DESENHADO -- e é isso que deixa
    um grupo existir no registro sem mentir na tela. ⚠️ O exemplo era
    "Painéis › Operacional"; desde 22/10 "Painéis" tem tela (a `PNL_1.1`) e o
    grupo declarado e vazio é o "E-mail". Vale
    igual para permissão: quem não tem nenhuma tela do grupo não vê o grupo,
    porque ele é construído a partir das telas que chegaram, nunca de uma
    lista fixa aqui. */
const grupos = computed(() => {
  const porGrupo = new Map()
  // 🚨 06/11, A PORTA TRANCADA, consertada: o conjunto dos códigos que ESTA
  // pessoa alcança. Serve para saber se a tela-mãe de uma aba chegou junto.
  // 🔵 Ele, sobre a armadilha: *"4 ok"* — e ela deixou de ser hipótese no
  // mesmo dia, porque a aba `CFG_15.1` concede painel aba por aba.
  const alcanca = new Set(sessao.telas.map((t) => t.codigo))
  for (const tela of sessao.telas) {
    // rota com parâmetro (/atendimento/{id}) não é item de menu: só se chega
    // nela a partir de outra tela.
    if (tela.rota.includes('{')) continue
    // 🚨 TELA QUE É ABA DE OUTRA NÃO É ITEM DE MENU (27/08). As seis telas de
    // configuração continuam existindo, com rota e permissão próprias -- elas
    // só deixaram de ocupar seis linhas do menu, que é o que fazia o usuário
    // ter de adivinhar em qual delas estava cada interruptor.
    //
    // ⚠️ APRESENTAÇÃO, NÃO PERMISSÃO. Elas continuam vindo em `sessao.telas`,
    // e têm de continuar: é essa lista que a guarda de rota usa para saber o
    // que este usuário pode abrir.
    //
    // 🚨 06/11 — A PORTA TRANCADA. Até hoje esta linha era `if (tela.aba_de)
    // continue`, e isso bastava porque toda aba vinha acompanhada da mãe: a
    // casca `/config` é `atendimento`, então todo mundo que tem uma aba de
    // configuração tem a `CFG_0.1` também. Com a aba de permissão dos painéis
    // isso deixou de ser verdade: conceder **só** a `PNL_1.3` (a aba de dentro
    // do Pós-venda) dava uma pessoa com a tela, com a rota e com permissão --
    // e **sem nenhum item de menu**, porque o item era da `PNL_1.2`. O 403
    // nunca aparecia; a tela simplesmente não existia para ela.
    //
    // ⚠️ A CONDIÇÃO É "A MÃE CHEGOU?", e não uma lista de exceções: aba cuja
    // mãe está presente continua escondida (as seis `CFG_*` e a `PNL_1.3` de
    // quem tem as duas), e aba órfã desenha o próprio item, com o título e a
    // rota dela. Nada muda para quem já usava o menu ontem.
    if (tela.aba_de && alcanca.has(tela.aba_de)) continue
    // ⚠️ Fallback do fallback: backend antigo (ou tela sem grupo) ainda cai
    // no prefixo. O MoviZap serve o `dist` do disco -- tela e backend podem
    // ficar um passo fora de sincronia no meio de uma publicação.
    const nome = tela.grupo || tela.codigo.split('_')[0]
    if (!porGrupo.has(nome)) porGrupo.set(nome, new Map())
    const sub = tela.subgrupo || ''
    const subgrupos = porGrupo.get(nome)
    if (!subgrupos.has(sub)) subgrupos.set(sub, [])
    subgrupos.get(sub).push(tela)
  }
  return [...porGrupo].map(([nome, subgrupos]) => ({
    nome,
    // O subgrupo vazio ('') não desenha rótulo: tela sem subgrupo pendura
    // direto no grupo, como era antes desta entrega. E vem primeiro por
    // ordenação explícita, não por sorte da ordem de inserção.
    subgrupos: [...subgrupos]
      .sort(([a], [b]) => (a === '' ? -1 : b === '' ? 1 : 0))
      .map(([sub, telas]) => ({ nome: sub, telas })),
  }))
})

/* 🆕 09/12 (Fase 0, M-1): O ITEM ATIVO SAI DO CÓDIGO DA ROTA.
   📏 Provado em 09/12: com o vue-router 4 e rotas PLANAS, o `active-class` do
   RouterLink não acende `/atendimento` em `/atendimento/5` -- com uma conversa
   aberta (a tela mais usada) o "WhatsApp" ficava apagado; idem `/config/*`,
   credenciamento e ficha do técnico, as abas dos painéis.
   A regra, em ordem: (1) a própria tela, se é item do menu; (2) a mãe dela
   (`aba_de`), se a mãe é item; (3) o item cuja rota é o PREFIXO mais longo do
   caminho atual (é o caso da conversa `/atendimento/{id}`, que não é aba). */
const itemAtivo = computed(() => {
  const itens = grupos.value.flatMap((g) => g.subgrupos.flatMap((s) => s.telas))
  const noMenu = new Set(itens.map((t) => t.codigo))
  const codigo = rota?.meta?.codigo
  if (codigo && noMenu.has(codigo)) return codigo
  const tela = sessao.telas.find((t) => t.codigo === codigo)
  if (tela && tela.aba_de && noMenu.has(tela.aba_de)) return tela.aba_de
  const caminho = rota?.path || ''
  let melhor = null
  let tamanho = 0
  for (const t of itens) {
    if ((caminho === t.rota || caminho.startsWith(t.rota + '/')) && t.rota.length > tamanho) {
      melhor = t.codigo
      tamanho = t.rota.length
    }
  }
  return melhor
})

function encerrar() {
  confirmandoSair.value = false
  sair()
  router.push({ name: 'login' })
}

/* 🆕 09/12 (noite), dele: *"O botão 'Sair', precisa exigir confirmação ou
   cancelar, para não clicar sem querer"*. O clique abre a pergunta; "Cancelar"
   é o botão principal e recebe o foco (Enter sem pensar NÃO sai); Esc e o
   fundo fecham sem sair. */
const confirmandoSair = ref(false)
const botaoCancelarSair = ref(null)
function pedirSair() {
  confirmandoSair.value = true
  setTimeout(() => botaoCancelarSair.value?.focus(), 0)
}
function teclaDoSair(e) {
  if (confirmandoSair.value && e.key === 'Escape') confirmandoSair.value = false
}
onMounted(() => document.addEventListener('keydown', teclaDoSair))
onUnmounted(() => document.removeEventListener('keydown', teclaDoSair))

/* 🆕 09/12, dele: *"anexar foto também para identificação e maior a miniatura
   do ícone"*. O SEU avatar no rodapé do menu: a foto da Minha conta quando
   existe, senão as iniciais. 🚨 A foto vem com o token (`pedirBlob`): `<img
   src>` não manda o cabeçalho e voltaria 401. Import dinâmico dentro do `try`
   de propósito: os testes do menu duplicam o cliente da API sem `pedirBlob`. */
/* 🆕 18/12, dele: *"alterou, muda tudo"*. A foto vem de `util/fotos.js` (um lugar só): troca
   feita na Minha conta, ou em outra máquina, aparece aqui sem F5. ⚠️ O blob é DE LÁ -- não revogar aqui. */
const minhaFoto = computed(() => fotoDe(sessao.usuario?.atendenteId, sessao.usuario?.temFoto))
</script>

<template>
  <aside
    class="menu"
    :class="{ 'menu--compacto': visualCompacto }"
    @mouseenter="emHover = true"
    @mouseleave="emHover = false"
  >
    <div class="menu__topo">
      <div class="menu__marca">
        <img class="menu__logo" src="/movisat-logo.png" alt="Movisat" />
        <b class="menu__nome">MoviZap</b>
      </div>
      <button
        class="menu__colapsar"
        type="button"
        @click="alternarColapso"
        :title="colapsado ? 'Fixar menu aberto' : 'Recolher menu'"
      >
        <i class="bi bi-list" aria-hidden="true"></i>
      </button>
    </div>
    <!-- 🆕 17/12: o fio de luzes do tema de época (mockup aprovado). -->
    <TemaDesenho v-if="sessao.tema && !visualCompacto" :tema="sessao.tema" tipo="fio" class="menu__fio-tema" />

    <nav class="menu__nav" aria-label="Telas">
      <div v-for="grupo in grupos" :key="grupo.nome" class="menu__grupo">
        <!-- O nome do grupo era um <p> sem clique até 21/10. Virou botão para
             abrir e fechar; no menu compacto ele some por CSS, e por isso o
             `mostrarItens` ignora o acordeão lá. -->
        <button
          class="menu__grupo-nome"
          type="button"
          :aria-expanded="estaAberto(grupo.nome)"
          :title="estaAberto(grupo.nome) ? 'Fechar grupo' : 'Abrir grupo'"
          @click="alternarGrupo(grupo.nome)"
        >
          <span>{{ grupo.nome }}</span>
          <span
            v-if="!mostrarItens(grupo.nome) && temSelo(grupo) && somaDoGrupo > 0"
            class="menu__selo menu__selo--grupo"
            :class="{ 'menu__selo--mencao': mencoes > 0 }"
            :title="`${somaDoGrupo} não lida(s) neste grupo fechado: `
              + `${naoLidasWhatsapp} no WhatsApp, ${naoLidas} no chat interno, `
              + `${naoLidosEmail} no e-mail, `
              + `${solicitacoesNovas} em solicitações`"
          >{{ curto(somaDoGrupo) }}</span>
          <i
            class="bi menu__seta"
            :class="estaAberto(grupo.nome) ? 'bi-chevron-down' : 'bi-chevron-right'"
            aria-hidden="true"
          ></i>
        </button>

        <template v-if="mostrarItens(grupo.nome)">
          <div v-for="sub in grupo.subgrupos" :key="sub.nome" class="menu__sub">
            <p v-if="sub.nome" class="menu__sub-nome">{{ sub.nome }}</p>
            <RouterLink
              v-for="tela in sub.telas"
              :key="tela.codigo"
              :to="tela.rota"
              class="menu__link"
              :class="{ 'menu__link--sub': sub.nome, 'menu__link--ativo': tela.codigo === itemAtivo }"
              active-class=""
              exact-active-class=""
              :title="tela.codigo"
            >
              <i class="bi" :class="tela.icone" aria-hidden="true"></i>
              <span class="menu__titulo">{{ tela.titulo }}</span>
              <span
                v-if="seloDaTela(tela.codigo) > 0"
                class="menu__selo"
                :class="{
                  'menu__selo--mencao': tela.codigo === 'ATD_6.1' && mencoes > 0,
                }"
                :title="textoDoSelo(tela.codigo)"
              >{{ curto(seloDaTela(tela.codigo)) }}</span>
            </RouterLink>
          </div>
          <!-- 🆕 28/12: os 3 atalhos da pessoa, só no grupo Início. Lugar vazio chama
               "Atalho N" e abre a árvore; lugar cheio é o link da tela, com o lápis para trocar. -->
          <div v-if="grupo.nome === 'Início'" class="menu__sub menu__atalhos">
            <template v-for="(cod, i) in atalhos" :key="'atalho-' + i">
              <div v-if="telaDoAtalho(cod)" class="menu__atalho">
                <RouterLink :to="telaDoAtalho(cod).rota" class="menu__link" active-class="" exact-active-class=""
                            :title="`Atalho ${i + 1}: ${telaDoAtalho(cod).titulo}`">
                  <i class="bi" :class="telaDoAtalho(cod).icone" aria-hidden="true"></i>
                  <span class="menu__titulo">{{ telaDoAtalho(cod).titulo }}</span>
                </RouterLink>
                <button type="button" class="menu__atalho-trocar" :aria-label="`Trocar o atalho ${i + 1}`"
                        :title="`Trocar o atalho ${i + 1}`" @click="abrirAtalho(i)">
                  <i class="bi bi-pencil" aria-hidden="true"></i>
                </button>
              </div>
              <button v-else type="button" class="menu__link menu__atalho-vazio"
                      :title="`Escolher a tela do atalho ${i + 1}`" @click="abrirAtalho(i)">
                <i class="bi bi-plus-square" aria-hidden="true"></i>
                <span class="menu__titulo">Atalho {{ i + 1 }}</span>
              </button>
            </template>
          </div>
        </template>
      </div>

      <p v-if="!grupos.length" class="menu__vazio">
        Nenhuma tela liberada para esta conta.
      </p>
    </nav>

    <div v-if="sessao.tema && !visualCompacto" class="menu__pe-tema">
      <TemaDesenho :tema="sessao.tema" tipo="pe" />
    </div>
    <div class="menu__rodape">
      <!-- 🆕 09/12 (noite), dele: *"ao clicar no nome, no canto inferior
           'Iago', abrir o 'Minha conta' direto, como atalho"*. -->
      <RouterLink v-if="sessao.usuario" to="/config/minha-conta" class="menu__eu"
                  :class="{ 'menu__eu--atual': rota.path === '/config/minha-conta' }"
                  :title="`${sessao.usuario.nome} — Minha conta`"
                  aria-label="Abrir Minha conta">
        <!-- 🆕 17/12: o enfeite do tema também na MINHA foto (dele: "no ícone do user"). -->
        <span class="menu__eu-moldura">
          <TemaDesenho v-if="sessao.tema" :tema="sessao.tema" tipo="enfeite" />
          <img v-if="minhaFoto" :src="minhaFoto" class="menu__eu-foto" alt="" />
          <span v-else class="menu__eu-foto menu__eu-foto--iniciais" aria-hidden="true"
                :style="{ background: corDaInicial(sessao.usuario.nome) }">{{ iniciais(sessao.usuario.nome) }}</span>
        </span>
        <span class="menu__eu-texto">
          <span class="menu__eu-nome">{{ sessao.usuario.nome }}</span>
          <span class="menu__eu-dica">Minha conta</span>
        </span>
      </RouterLink>
      <button class="botao botao--contorno menu__acao" type="button" @click="pedirSair">
        <i class="bi bi-box-arrow-left" aria-hidden="true"></i>
        <span class="menu__acao-texto">Sair</span>
      </button>
    </div>

    <!-- 🆕 28/12: escolher a tela de um atalho andando pela árvore do menu (grupo → tela). -->
    <div v-if="atalhoAberto >= 0" class="sair__fundo" @click.self="fecharAtalho" @keydown.esc="fecharAtalho">
      <section class="sair__caixa atalho__caixa" role="dialog" aria-modal="true" aria-labelledby="atalhoTitulo">
        <h2 id="atalhoTitulo" class="sair__titulo">Atalho {{ atalhoAberto + 1 }}{{ grupoEscolhido ? ' · ' + grupoEscolhido.nome : '' }}</h2>
        <p v-if="erroAtalho" class="aviso aviso--erro" role="alert">{{ erroAtalho }}</p>
        <div v-if="!grupoEscolhido" class="atalho__lista">
          <button v-for="g in arvoreDeAtalho" :key="g.nome" type="button" class="atalho__item" @click="grupoDoAtalho = g.nome">
            <span>{{ g.nome }}</span><i class="bi bi-chevron-right" aria-hidden="true"></i>
          </button>
        </div>
        <div v-else class="atalho__lista">
          <template v-for="s in grupoEscolhido.subgrupos" :key="s.nome">
            <p v-if="s.nome" class="atalho__sub">{{ s.nome }}</p>
            <button v-for="t in s.telas" :key="t.codigo" type="button" class="atalho__item"
                    :disabled="atalhos.includes(t.codigo) && atalhos[atalhoAberto] !== t.codigo"
                    :aria-pressed="atalhos[atalhoAberto] === t.codigo" @click="gravarAtalho(t.codigo)">
              <span><i class="bi" :class="t.icone" aria-hidden="true"></i> {{ t.titulo }}</span>
            </button>
          </template>
        </div>
        <div class="sair__botoes">
          <button v-if="grupoEscolhido" type="button" class="botao botao--contorno" @click="grupoDoAtalho = ''">Voltar</button>
          <button v-if="atalhos[atalhoAberto]" type="button" class="botao botao--contorno" @click="gravarAtalho(null)">Tirar atalho</button>
          <button type="button" class="botao botao--primario" @click="fecharAtalho">Cancelar</button>
        </div>
      </section>
    </div>

    <div v-if="confirmandoSair" class="sair__fundo" @click.self="confirmandoSair = false">
      <section class="sair__caixa" role="dialog" aria-modal="true" aria-labelledby="sairTitulo">
        <h2 id="sairTitulo" class="sair__titulo">Sair do MoviZap?</h2>
        <p class="sair__texto">Você volta para a tela de entrada e precisa entrar de novo para continuar.</p>
        <div class="sair__botoes">
          <button ref="botaoCancelarSair" type="button" class="botao botao--primario"
                  @click="confirmandoSair = false">Cancelar</button>
          <button type="button" class="botao botao--contorno sair__sim" @click="encerrar">Sair</button>
        </div>
      </section>
    </div>
  </aside>
</template>

<style scoped>
/* 🚨 O menu é ESCURO nos dois temas — é a assinatura visual do MoviChat e o
   que mais distingue o painel à primeira vista. Por isso usa os tokens
   --menu-*, que não seguem claro/escuro. */
.menu {
  grid-area: menu;
  display: flex;
  flex-direction: column;
  min-height: 0;
  width: var(--largura-menu);
  padding: var(--e-4) var(--e-3);
  background: var(--menu-fundo);
  color: var(--menu-texto);
  border-right: var(--borda-fina) solid var(--menu-borda);
  /* O grid do App.vue é `auto 1fr` -- a largura real do `.menu` já é a
     largura da coluna, então a transição aqui move o layout inteiro. */
  transition: width .15s ease;
}

.menu__topo {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--e-2);
  padding: 0 var(--e-2);
}

.menu__colapsar {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border: none;
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--menu-texto);
  cursor: pointer;
  font-size: 16px;
  transition: background var(--tempo-rapido) var(--curva);
}
.menu__colapsar:hover { background: var(--menu-hover); }

/* 🔵 05/11: *"no topo alinha melhor o MOVIZAP"*.
   🚨 O QUE ESTAVA DESALINHADO, medido: a marca era uma COLUNA (logo de 34px
   em cima, `MOVIZAP` embaixo) e o botao de recolher e IRMAO dela dentro do
   `.menu__topo`. O botao se alinhava pela logo, e o `MOVIZAP` sobrava
   pendurado uma linha abaixo, sem alinhar com nada.
   Agora a marca e uma LINHA: logo de 24px e o nome ao lado, e os dois dividem
   a linha de base com o botao. O topo perde ~20px de altura morta.
   ⚠️ O MODO COMPACTO E O CELULAR VOLTAM A SER COLUNA (as duas regras no fim
   deste arquivo): numa faixa de 62px a logo em linha ficaria deslocada, e o
   `.menu__nome` ja esta escondido nos dois. */
.menu__marca {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: var(--e-2);
  padding: var(--e-1) 0 var(--e-4);
  min-width: 0;
}
.menu__logo {
  height: 24px;
  width: auto;
  max-width: 100%;
  /* A logo é escura; no fundo escuro do menu ela precisa inverter. */
  filter: brightness(0) invert(1);
  /* 🆕 09/12 (noite), dele: o topo acompanha a cor -- logo branca com letra
     branca, PRETA com letra preta (`--menu-logo-inverte` 1 ou 0). A linha de
     cima fica de reserva para navegador sem `var()` em `filter`. */
  filter: brightness(0) invert(var(--menu-logo-inverte));
}
.menu__nome {
  font-size: var(--txt-md);
  font-weight: var(--peso-forte);
  letter-spacing: .08em;
  text-transform: uppercase;
  /* ⚠️ O nome da marca e texto FORTE: em `--menu-texto` ele ficava com o
     mesmo peso dos itens do menu, e a marca nao e um item. */
  color: var(--menu-texto-forte);
  white-space: nowrap;
}

.menu__nav { flex: 1 1 auto; overflow-y: auto; min-height: 0; }

.menu__grupo + .menu__grupo { margin-top: var(--e-4); }
/* Era um <p>; virou botão em 21/10 (acordeão). O reset aqui é o que impede
   o botão de herdar o visual de botão do tema -- o rótulo tem de continuar
   parecendo rótulo, só que clicável. */
.menu__grupo-nome {
  display: flex;
  align-items: center;
  gap: var(--e-2);
  width: 100%;
  padding: 4px var(--e-3) var(--e-2);
  border: none;
  background: transparent;
  font-family: inherit;
  font-size: var(--txt-xs);
  font-weight: var(--peso-forte);
  text-align: left;
  text-transform: uppercase;
  letter-spacing: .06em;
  color: var(--menu-rotulo);
  cursor: pointer;
  border-radius: var(--r-sm);
  transition: color var(--tempo-rapido) var(--curva);
}
.menu__grupo-nome:hover { color: var(--menu-texto-forte); }
.menu__seta { margin-left: auto; font-size: 10px; flex: none; }
.menu__selo--grupo { margin-left: 0; }

/* O subgrupo só ganha rótulo quando tem nome. 🚨 Hoje NENHUMA tela usa, e
   nenhum grupo declara subgrupo: o único que declarava era "Painéis ›
   Operacional", e o subgrupo saiu em 22/10 quando o painel da Operação entrou
   como ITEM do grupo. A estrutura fica porque o menu em dois níveis é decisão
   dele (19/10) e o próximo subgrupo entra sem código novo. */
.menu__sub-nome {
  padding: var(--e-2) var(--e-3) 4px calc(var(--e-3) + 12px);
  margin: 0;
  font-size: var(--txt-xs);
  letter-spacing: .04em;
  color: var(--menu-rotulo);
}
.menu__link--sub { padding-left: calc(var(--e-3) + 12px); }

.menu__link {
  display: flex;
  align-items: center;
  gap: var(--e-3);
  min-height: var(--altura-toque);
  padding: 8px var(--e-3);
  border-radius: var(--r-sm);
  color: var(--menu-texto);
  font-size: var(--txt-md);
  text-decoration: none;
  transition: background var(--tempo-rapido) var(--curva),
              color var(--tempo-rapido) var(--curva);
}
.menu__link:hover {
  background: var(--menu-hover);
  color: var(--menu-texto-forte);
  text-decoration: none;
}
/* 🚨 A BARRA NAO E ENFEITE: e o que faz o item ativo nao depender de cor.
   O fundo do ativo e o `--acento` (#2563EB) e o fundo do menu passou a ser
   TAMBEM azul (#04034D) -- entre os dois ha **3,6:1**, e era exatamente o
   ponto onde um recurso sumia por conflito de matiz. 🔵 Ele previu:
   *"perceba que podem ter recursos ocultos por conflito de cor"*.
   ⚠️ Trocar o azul do ativo por um mais claro NAO resolve: com #3B82F6 a
   separacao entre os fundos sobe para 5,1:1, mas o texto branco em cima dele
   cai para **3,7:1** e falha a norma em 16px. A barra resolve sem cor, que e
   a regua desta casa -- *"a cor nunca e o unico portador"*. */
.menu__link--ativo {
  position: relative;
  /* 🆕 09/12 (noite): token da aparência -- o acento no azul de sempre, véu
     da própria letra nos outros fundos (`tokens.css`). */
  background: var(--menu-ativo-fundo);
  color: var(--menu-texto-forte);
  font-weight: var(--peso-forte);
}
.menu__link--ativo::before {
  content: "";
  position: absolute;
  left: 0; top: 6px; bottom: 6px;
  width: 3px;
  border-radius: 0 var(--r-sm) var(--r-sm) 0;
  background: var(--menu-ativo-barra);
}
.menu__link .bi { font-size: 15px; flex: none; width: 18px; text-align: center; }
.menu__titulo { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.menu__selo {
  flex: none;
  margin-left: auto;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 999px;
  background: var(--menu-selo-fundo);
  color: var(--menu-selo-texto);
  font-size: var(--txt-xs);
  font-weight: var(--peso-forte);
  line-height: 18px;
  text-align: center;
}
/* Ativo já usa o acento como fundo do link inteiro -- o selo muda de cor
   pra não desaparecer contra o próprio fundo. */
.menu__link--ativo .menu__selo { background: var(--menu-selo-ativo); }

/* Menção pesa mais que mensagem nova: o selo troca de cor em vez de ganhar
   um segundo badge ao lado (S11). */
.menu__selo--mencao { background: var(--menu-selo-mencao); color: #FFFFFF; }
.menu__link--ativo .menu__selo--mencao { background: rgba(255, 255, 255, .45); }

.menu__vazio {
  padding: var(--e-4) var(--e-3);
  font-size: var(--txt-sm);
  color: var(--menu-rotulo);
}

.menu__rodape {
  flex: none;
  display: flex;
  flex-direction: column;
  gap: var(--e-2);
  margin-top: var(--e-4);
  padding-top: var(--e-3);
  border-top: var(--borda-fina) solid var(--menu-borda);
}
/* Os botões do rodapé vivem no fundo escuro: não podem herdar o botão claro. */
.menu__acao {
  justify-content: flex-start;
  min-height: var(--altura-toque);
  font-size: var(--txt-sm);
  background: transparent;
  border-color: var(--menu-borda);
  color: var(--menu-texto);
}
.menu__acao:hover:not(:disabled) {
  background: var(--menu-hover);
  border-color: var(--menu-borda-forte);
  color: var(--menu-texto-forte);
}

/* Recolhido pelo botão (15/09, pedido do Rodrigo) -- mesmo visual do modo
   estreito de tela, só que por escolha da pessoa, e revertido ao passar o
   mouse (ver `visualCompacto` no script: hover tira esta classe sem mexer
   no que está fixado). Regras repetidas do `@media` abaixo de propósito --
   uma é presença de tela, a outra é escolha de quem usa; são independentes
   e não dá pra expressar as duas com um seletor só. */
.menu--compacto { width: 62px; padding: var(--e-3) var(--e-2); }
.menu--compacto .menu__nome,
.menu--compacto .menu__titulo,
.menu--compacto .menu__grupo-nome,
.menu--compacto .menu__sub-nome,
.menu--compacto .menu__acao-texto { display: none; }
.menu--compacto .menu__topo { flex-direction: column; align-items: center; gap: var(--e-2); padding: 0; }
.menu--compacto .menu__marca { flex-direction: column; align-items: center; padding: 0; }
.menu--compacto .menu__logo { height: 22px; }
.menu--compacto .menu__link { justify-content: center; padding: 10px 0; position: relative; }
.menu--compacto .menu__acao { justify-content: center; }
.menu--compacto .menu__selo { position: absolute; top: 2px; right: 6px; margin-left: 0; }

/* Estreitou: vira coluna de ícones. O rodapé CONTINUA — perder o "Sair" numa
   tela menor é o tipo de detalhe que só aparece com o usuário preso dentro. */
@media (max-width: 860px) {
  .menu { width: 62px; padding: var(--e-3) var(--e-2); }
  .menu__nome,
  .menu__titulo,
  .menu__grupo-nome,
  .menu__sub-nome,
  .menu__acao-texto { display: none; }
  .menu__topo { flex-direction: column; align-items: center; gap: var(--e-2); padding: 0; }
  .menu__marca { flex-direction: column; align-items: center; padding-left: 0; padding-right: 0; }
  .menu__logo { height: 22px; }
  .menu__link { justify-content: center; padding: 10px 0; position: relative; }
  .menu__acao { justify-content: center; }
  /* Compacto some com o título, não com o selo -- vira badge no canto do
     ícone, senão a mensagem nova fica invisível justo em quem recolheu o
     menu (S1 da rodada anterior). */
  .menu__selo {
    position: absolute;
    top: 2px;
    right: 6px;
    margin-left: 0;
  }
}
/* 🆕 09/12: o seu avatar, maior (40px), no rodapé escuro do menu. */
.menu__eu {
  display: flex; align-items: center; gap: var(--e-2); min-width: 0;
  /* 🆕 09/12 (noite): é LINK para a Minha conta (atalho, dele). */
  padding: var(--e-1); margin: calc(-1 * var(--e-1));
  border-radius: var(--r-md); color: var(--menu-texto); text-decoration: none;
  transition: background var(--tempo-rapido) var(--curva);
}
.menu__eu:hover { background: var(--menu-hover); color: var(--menu-texto-forte); }
.menu__eu:focus-visible { outline: 2px solid var(--menu-ativo-barra); outline-offset: 1px; }
.menu__eu--atual { background: var(--menu-hover); }
.menu__eu-texto { display: flex; flex-direction: column; min-width: 0; line-height: 1.2; }
.menu__eu-dica { font-size: var(--txt-xs); color: var(--menu-rotulo); }
.menu--compacto .menu__eu-texto { display: none; }

/* 🆕 09/12 (noite): a confirmação do Sair. Classes PRÓPRIAS (o estilo é
   escopado: copiar `.modal__*` de outra tela daria marcação sem forma). */
.sair__fundo {
  position: fixed; inset: 0; z-index: var(--z-modal);
  background: rgba(15, 23, 42, .55);
  display: flex; align-items: center; justify-content: center;
  padding: var(--e-4);
}
.sair__caixa {
  width: min(420px, 100%);
  background: var(--superficie); color: var(--texto);
  border-radius: var(--r-lg); box-shadow: var(--sombra-2);
  padding: var(--e-5);
  display: flex; flex-direction: column; gap: var(--e-3);
}
.sair__titulo { margin: 0; font-size: var(--txt-lg); font-weight: var(--peso-forte); }
.sair__texto { margin: 0; font-size: var(--txt-md); color: var(--texto-fraco); }
.sair__botoes { display: flex; justify-content: flex-end; gap: var(--e-2); }
.sair__sim { color: var(--erro); border-color: var(--erro); }
.menu__eu-foto {
  flex: none; width: 40px; height: 40px; border-radius: 50%; object-fit: cover;
  display: inline-flex; align-items: center; justify-content: center;
  color: var(--menu-texto-forte); font-weight: var(--peso-forte); font-size: var(--txt-sm);
}
.menu__eu-nome { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: var(--txt-sm); }
.menu--compacto .menu__eu-nome { display: none; }
.menu__eu-foto--iniciais { user-select: none; letter-spacing: .02em; }

/* 🆕 17/12: tema de época -- o fio de luzes sob a marca e o desenho no pé. */
.menu__fio-tema { padding: 0 var(--e-3); margin-top: -2px; color: var(--menu-texto); flex: none; }
.menu__pe-tema { padding: 0 var(--e-3) 0; opacity: .45; flex: none; line-height: 0; }
.menu__eu-moldura { position: relative; flex: none; display: inline-flex; }
.menu__eu-moldura :deep(.tema-desenho--enfeite) { z-index: var(--z-conteudo); }

/* 🆕 28/12: os 3 atalhos do grupo Início. O lugar vazio é um botão com o desenho do item
   de menu, mais apagado; o cheio é o item, com o lápis de trocar à direita. */
.menu__atalhos { margin-top: var(--e-1); }
.menu__atalho { display: flex; align-items: center; }
.menu__atalho .menu__link { flex: 1; min-width: 0; }
.menu__atalho-vazio { width: 100%; background: none; border: 0; font: inherit; text-align: left; cursor: pointer; opacity: .65; }
.menu__atalho-vazio:hover { opacity: 1; }
.menu__atalho-trocar { flex: none; background: none; border: 0; color: inherit; cursor: pointer; padding: var(--e-1) var(--e-2); opacity: 0; border-radius: var(--r-md); }
.menu__atalho:hover .menu__atalho-trocar, .menu__atalho-trocar:focus-visible { opacity: .8; }
.menu--compacto .menu__atalho-trocar { display: none; }
.atalho__caixa { width: min(420px, calc(100vw - 2 * var(--e-4))); }
.atalho__lista { display: flex; flex-direction: column; gap: var(--e-1); max-height: 50vh; overflow-y: auto; margin: var(--e-3) 0; }
.atalho__item { display: flex; align-items: center; justify-content: space-between; gap: var(--e-2); width: 100%; padding: var(--e-2) var(--e-3); font: inherit; text-align: left; color: var(--texto); background: var(--superficie); border: var(--borda-fina) solid var(--borda); border-radius: var(--r-md); cursor: pointer; }
.atalho__item:hover:not(:disabled) { background: var(--superficie-2); }
.atalho__item[aria-pressed="true"] { border-color: var(--acento); }
.atalho__item:disabled { opacity: .45; cursor: default; }
.atalho__sub { margin: var(--e-2) 0 0; font-size: var(--txt-xs); letter-spacing: .06em; text-transform: uppercase; color: var(--texto-fraco); }
</style>
