<script setup>
/* ============================================================================
   CFG_10.1 — Minha conta.
   ----------------------------------------------------------------------------
   🔵 Pedido dele em 17/09: *"central de perfil 'minha conta' para foto de
   usuario, dados de perfil, tipo de envio 'entrer ou clique'"*. O status é
   🟢 pedido do Rodrigo, trazido por ele em 15/09.

   🚨 O `atendente.estado` JÁ EXISTIA, desde a migração 001, com três valores
   -- e nunca chegou a tela nenhuma. Por isso ele lembrava do status e não o
   via: coluna viva no banco e morta no produto. A 044 acrescentou o quarto
   (`offline`) e esta tela é o produto que faltava em cima dela.

   🚨 O TIPO DE ENVIO É ESPELHO, NÃO CÓPIA. O mesmo interruptor mora na
   CFG_6.1 (Atalhos), porque lá ele responde "o que o teclado faz por mim".
   Aqui ele responde "como EU envio". São a mesma preferência
   (`enviar_com_enter`) e a mesma rota -- duas portas para o mesmo quarto,
   nunca dois quartos.

   🔵 O NOME SE EDITA AQUI DESDE 24/09, decisão dele: *"Nome de exibição pode
   ser alterado por todos os tipos, se quiser"*. Login, e-mail e perfil
   continuam fora: e-mail é a chave do login Google, perfil é permissão.

   🔵 E NEM TODO CAMPO APARECE PARA TODOS (mesmo dia): *"o campo de e-mail,
   deve aparecer somente para admin e owner"* e *"o 'Login' pode ser oculto a
   todos menos owner, pois usamos o auth google para logar"*.
   ============================================================================ */
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'

import { api, ErroDeApi } from '../api/cliente.js'
import { sessao } from '../estado/sessao.js'
import AjudaDaTela from '../componentes/AjudaDaTela.vue'
import TemaDesenho from '../componentes/TemaDesenho.vue'
import { fotos, urlFoto, minhaFotoMudou, abrirFoto } from '../util/fotos.js'
import { aplicarEscala, aplicarAparencia, normalizarAparencia, FONTES, FUNDOS_MENU } from '../util/fonte.js'
import { PERFIS, ACABAMENTOS, calcular, perfilDe, hsl2rgb, rgb2hsl, hex, deHex, corAplicada,
         letraPara, normalizarCores } from '../util/cores.js'
import { TONS, tocar } from '../util/som.js'
import { notificacoes } from '../estado/notificacoes.js'
import { useRouter } from 'vue-router'
import { jornada, pausar as pausarJornada, voltar as voltarJornada } from '../estado/jornada.js'

const carregando = ref(true)
const salvando = ref(false)
const erro = ref('')
const recado = ref('')
const perfil = ref(null)
/* Muda a cada troca de foto para o navegador não servir a antiga do cache:
   o caminho da imagem é o mesmo, só o conteúdo mudou. */
const versaoFoto = ref(Date.now())
/* 🆕 09/12: 🚨 A FOTO VEM COM O TOKEN. Era `<img src="/api/atendentes/N/foto">`,
   e a rota é protegida por `Bearer` -- o navegador não manda cabeçalho em
   `src`, então a pré-visualização voltaria 401. Ninguém viu porque, medido em
   09/12, 0 dos 9 atendentes ativos tinha foto. Mesmo conserto do `pedirBlob`
   da mídia (27/08). */
const fotoBlob = ref('')
watch(() => [perfil.value?.id, perfil.value?.tem_foto, versaoFoto.value,
             fotos.versoes?.[perfil.value?.id]], async ([id, tem]) => {
  if (fotoBlob.value) URL.revokeObjectURL(fotoBlob.value)
  fotoBlob.value = ''
  if (!id || !tem) return
  try {
    const { pedirBlob } = await import('../api/cliente.js')
    fotoBlob.value = URL.createObjectURL(await pedirBlob(urlFoto(id)))
  } catch {
    fotoBlob.value = ''
  }
})

/* ---- o nome de exibição (24/09) ---- */
const nomeNovo = ref('')
const nomeMudou = computed(() =>
  perfil.value && nomeNovo.value.trim() && nomeNovo.value.trim() !== perfil.value.nome)
const veEmail = computed(() => ['owner', 'admin'].includes(perfil.value?.perfil))
const veLogin = computed(() => perfil.value?.perfil === 'owner')

async function salvarNome () {
  if (!nomeMudou.value || salvando.value) return
  salvando.value = true
  erro.value = ''
  recado.value = ''
  try {
    await api.put('/api/eu/nome', { nome: nomeNovo.value })
    await carregar()
    recado.value = `Seu nome agora aparece como "${perfil.value.nome}".`
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui trocar o seu nome.'
  } finally {
    salvando.value = false
  }
}

/* 🚨 O RÓTULO É DA PESSOA, O VALOR É DO BANCO: `ausente` é o que o `CHECK`
   aceita, "Em pausa" é o que se lê. Misturar os dois faria a tela mostrar nome
   de coluna para quem atende.
   🔵 19/10: eram quatro estados; o "Não perturbe" saiu na migração 068. */
const ESTADOS = [
  { valor: 'disponivel', rotulo: 'Disponível', cor: 'ok',
    ajuda: 'Recebendo conversa normalmente.' },
  { valor: 'ausente', rotulo: 'Em pausa', cor: 'aviso',
    ajuda: 'Almoço, reunião, café. Você volta hoje.' },
  { valor: 'offline', rotulo: 'Fora do expediente', cor: '',
    ajuda: 'Encerrou o dia. Enquanto estiver assim, não recebe conversa transferida.' },
]

/* 🚨 19/10 — A LISTA DE CIMA NÃO MANDA MAIS SOZINHA. O backend diz quais
   estados existem (`estados_possiveis`, de `GET /api/eu/perfil`), e até hoje
   NINGUÉM usava esse campo: os botões saíam só da lista escrita aqui. Resultado
   medido ao tirar o "não perturbe": o backend deixou de aceitar o valor e o
   botão continuou na tela, dando 400 em quem clicasse. Agora a lista local diz
   o RÓTULO e a AJUDA, e o backend diz QUAIS -- que é a divisão certa. */
const estadosOferecidos = computed(() => {
  const aceitos = perfil.value?.estados_possiveis
  if (!Array.isArray(aceitos) || !aceitos.length) return ESTADOS
  return ESTADOS.filter((e) => aceitos.includes(e.valor))
})

/* 🔵 19/10, regra dele: *"dentro da jornada cadastrada, impossível ficar fora
   do expediente"*. O botão fica travado com o motivo ESCRITO ao lado -- `title`
   não é rótulo (`M10`) e no celular nem existe.
   🚨 Quem barra é o backend (`presenca.definir_estado_manual`): isto aqui
   explica, não protege. E `em_jornada` vem do perfil, lido no `mount`, então
   às 18:00 o botão só destrava no F5 -- por isso o 400 do servidor é o portão
   de verdade, e o `catch` relê o perfil. */
const foraDoExpedienteTravado = computed(
  () => Boolean(perfil.value?.em_jornada))

const estadoAtual = computed(
  () => ESTADOS.find((e) => e.valor === perfil.value?.estado) || null,
)

const iniciais = computed(() => {
  const nome = (perfil.value?.nome || sessao.nome || '').trim()
  if (!nome) return '?'
  const partes = nome.split(/\s+/)
  return ((partes[0]?.[0] || '') + (partes.length > 1 ? partes[partes.length - 1][0] : ''))
    .toUpperCase()
})

async function carregar () {
  carregando.value = true
  erro.value = ''
  try {
    perfil.value = await api.get('/api/eu/perfil')
    nomeNovo.value = perfil.value.nome
    voltaNova.value = perfil.value.afastado_ate || perfil.value.afasta_ate || ''
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui carregar seus dados.'
  } finally {
    carregando.value = false
  }
}

async function alternarSempreOnline (evento) {
  salvando.value = true
  erro.value = ''
  recado.value = ''
  try {
    await api.put('/api/eu/sempre-online', { ligado: evento.target.checked })
    await carregar()
    recado.value = perfil.value.sempre_online
      ? '"Sempre online" ligado: dentro da sua jornada, a regra de tempo não muda o seu estado.'
      : '"Sempre online" desligado.'
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui mudar.'
    await carregar()
  } finally {
    salvando.value = false
  }
}

/* ---- afastamento (25/09) ----------------------------------------------------
   🔵 *"ela loga e vai na configuração dela e coloca o dia de ontem"*. Enquanto
   está afastada, os estados ficam travados (o backend também recusa); o
   caminho de volta é a data. Hoje ou antes encerra; um marcado, cancela. */
const afastado = computed(() => Boolean(perfil.value?.afastamento_motivo))
const marcado = computed(() => Boolean(perfil.value?.afasta_em))
const voltaNova = ref('')
const dataBR = (iso) => (iso ? new Date(iso + 'T12:00').toLocaleDateString('pt-BR') : '')

async function mudarVolta () {
  if (!voltaNova.value || salvando.value) return
  const eraAfastado = afastado.value
  salvando.value = true
  erro.value = ''
  recado.value = ''
  try {
    const r = await api.put('/api/eu/afastamento', { volta: voltaNova.value })
    await carregar()
    if (!r.encerrado) recado.value = `Volta mudada para ${dataBR(voltaNova.value)}.`
    else if (eraAfastado) recado.value = 'Afastamento encerrado: você está Disponível.'
    else recado.value = 'O afastamento marcado foi cancelado.'
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui mudar a data de volta.'
  } finally {
    salvando.value = false
  }
}

/* 🆕 09/12, dele: a pausa é UMA só. "Em pausa" aqui é a mesma Pausa do Início
   (sai da fila, fica até o play) e leva ao Início, onde o play está; sair da
   pausa por "Disponível" é o mesmo "Voltar". Sem a jornada ativa no servidor,
   segue o caminho antigo (só o estado). */
const router = useRouter()

async function definirEstado (valor) {
  if (salvando.value || afastado.value || perfil.value?.estado === valor) return
  salvando.value = true
  erro.value = ''
  recado.value = ''
  try {
    if (jornada.disponivel && valor === 'ausente') {
      await pausarJornada()
      await carregar()
      router?.push({ name: 'INI_1.1', query: { play: '1' } })
      return
    }
    if (jornada.disponivel && jornada.em_pausa && valor === 'disponivel') {
      await voltarJornada()
      await carregar()
      recado.value = 'Agora você está como "Disponível".'
      return
    }
    await api.put('/api/eu/estado', { estado: valor })
    /* 🚨 RELÊ EM VEZ DE CONFIAR NO 200 -- a prova é o estado, não o código de
       retorno. Vale para o painel inteiro e já custou caro em 12/08. */
    await carregar()
    recado.value = `Agora você está como "${estadoAtual.value?.rotulo || valor}".`
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui mudar o seu estado.'
  } finally {
    salvando.value = false
  }
}

/* ---- 🆕 09/12: tamanho da letra e som, salvos POR PESSOA no servidor ----
   🔵 Dele: *"aumentar o tamanho das fontes em +1, +2 e +3 e salvar e ficar"*
   e *"biblioteca com mais opções de som de notificação"*. A escala vale na
   hora (`aplicarEscala`) e no próximo login em qualquer máquina (a sessão
   devolve `escala_fonte`). O tom é o mesmo `PUT /api/eu/notificacao` da tela
   de Notificações, com o volume que já estava escolhido. */
const ESCALAS = [
  { valor: 0, rotulo: 'Normal' },
  { valor: 1, rotulo: '+1' },
  { valor: 2, rotulo: '+2' },
  { valor: 3, rotulo: '+3' },
]

/* ---- 🆕 09/12 (noite): A APARÊNCIA (mockup aprovado) ----------------------
   🔵 Dele: fundo do menu nas cores da logo, letra *"preto ou branco"*, fonte
   Inter / Arial / Roboto, e o tamanho que já existia -- num cartão só. A
   escolha aparece NA HORA (prévia no menu de verdade); "Salvar" grava
   (`PUT /api/eu/aparencia` + `PUT /api/eu/fonte`) e vale em qualquer máquina.
   Sair da tela sem salvar devolve o que estava gravado. Cada fundo tem UMA
   letra com contraste: a outra fica bloqueada, e o servidor recusa também. */
/* 🆕 18/12 — O PERFIL DE CORES (mockup de 18/12) substituiu "Fundo do menu" e "Cor da letra":
   perfis prontos (os 8 fundos de 09/12 e mais cinco), a bolinha, a régua, o código da cor e o
   acabamento. A pessoa escolhe a cor do MENU e a do DESTAQUE; letra, item ativo e tom do destaque
   são CALCULADOS (`util/cores.js`) para todo texto passar 4,5:1, e o servidor refaz a conta.
   `cores` nulo = o perfil Movisat, o painel de sempre. Fonte e tamanho continuam aqui. */
function coresIniciais(ap) {
  const n = normalizarCores(ap?.cores)
  if (n) return n
  /* Quem gravou um fundo em 09/12 abre com o perfil equivalente marcado (nada muda até mexer). */
  const antigo = FUNDOS_MENU.find((f) => f.chave === ap?.fundo && f.chave !== 'navy')
  const p = antigo && PERFIS.find((x) => x.menu === antigo.hex && !x.padrao)
  return p ? { menu: p.menu, destaque: p.destaque, acabamento: p.acabamento } : null
}
const escolha = ref({ ...normalizarAparencia(sessao.aparencia), cores: coresIniciais(sessao.aparencia), escala: 0 })
const salvoAparencia = ref(false)
const alvo = ref('menu')   // qual das duas cores a bolinha e a régua mexem
const MOVISAT = PERFIS.find((p) => p.padrao)
const trabalho = computed(() => escolha.value.cores
  || { menu: MOVISAT.menu, destaque: MOVISAT.destaque, acabamento: MOVISAT.acabamento })
const perfilAtual = computed(() => perfilDe(escolha.value.cores))
const resultado = computed(() => (escolha.value.cores ? calcular(escolha.value.cores) : null))
const hslDoAlvo = computed(() => rgb2hsl(deHex(trabalho.value[alvo.value === 'menu' ? 'menu' : 'destaque'])))
const efetivaDoAlvo = computed(
  () => hex(corAplicada(trabalho.value[alvo.value === 'menu' ? 'menu' : 'destaque'], trabalho.value.acabamento)))
const ehNeon = computed(() => trabalho.value.acabamento === 'neon')
const codigoDigitado = ref('')
watch(() => trabalho.value[alvo.value === 'menu' ? 'menu' : 'destaque'], (v) => { codigoDigitado.value = v }, { immediate: true })
const ROTULO_ACABAMENTO = { fosco: 'Fosco', brilhante: 'Brilhante', neon: 'Neon' }
const AJUDA_ACABAMENTO = { fosco: 'cor chapada', brilhante: 'cor viva com reflexo', neon: 'fundo escuro, a cor acende' }
const razaoBR = (r) => r.toFixed(1).replace('.', ',')
function bolinhaDoPerfil(p) {
  return p.acabamento === 'neon'
    ? { background: '#0B0B14', boxShadow: `0 0 7px ${p.menu}, inset 0 0 0 4px #0B0B14, inset 0 0 0 11px ${p.menu}` }
    : { background: `linear-gradient(90deg, ${p.menu} 0 62%, ${p.destaque} 62% 100%)` }
}
const VOLTAS = [0, 30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330, 360]
const fundoDaRoda = computed(() => {
  const L = ehNeon.value ? 56 : hslDoAlvo.value.l
  const voltas = VOLTAS.map((a) => `hsl(${a} 100% ${L}%)`).join(',')
  return ehNeon.value
    ? `radial-gradient(closest-side, #0B0B14 0 58%, transparent 60%), conic-gradient(${voltas})`
    : `radial-gradient(closest-side, hsl(0 0% ${L}%), transparent), conic-gradient(${voltas})`
})
const pinoDaRoda = computed(() => {
  const c = hslDoAlvo.value
  const rs = (ehNeon.value ? 0.8 : c.s / 100) * 50
  const ang = c.h * Math.PI / 180
  return { left: `${50 + Math.sin(ang) * rs}%`, top: `${50 - Math.cos(ang) * rs}%`, background: efetivaDoAlvo.value }
})
const trilhoMatiz = `linear-gradient(90deg, ${VOLTAS.map((a) => `hsl(${a} 100% 50%)`).join(',')})`
const trilhoIntensidade = computed(() => `linear-gradient(90deg, hsl(${hslDoAlvo.value.h} 0% ${hslDoAlvo.value.l}%), hsl(${hslDoAlvo.value.h} 100% ${hslDoAlvo.value.l}%))`)
const trilhoClaridade = computed(() => `linear-gradient(90deg, hsl(${hslDoAlvo.value.h} ${hslDoAlvo.value.s}% 4%), hsl(${hslDoAlvo.value.h} ${hslDoAlvo.value.s}% 50%), hsl(${hslDoAlvo.value.h} ${hslDoAlvo.value.s}% 92%))`)
const letraDoBloco = computed(() => hex(letraPara([deHex(efetivaDoAlvo.value)]).cor))

/* ---- 🆕 17/12: TEMA DE ÉPOCA (mockups aprovados por ele) --------------------
   *"temas nascem ligados e com datas programadas, usuario pode desligar e
   alterar manualmente tbm se quiser"*. O servidor decide o tema do dia.
   🆕 18/12, dele: com tema no ar a COR PODE SER TROCADA (caiu a trava de 17/12), e quem desligou
   ou escolheu à mão volta ao automático quando a época de um tema começa (`movizap/tema.py`). */
const tema = ref(null)
const temaManual = ref('natal')
/* 🆕 17/12 (tarde), dele: o cartão fica RECOLHIDO *"para economizar espaço em tela"*. */
const temaAberto = ref(false)
const rotuloDoModo = computed(() => {
  const m = tema.value?.modo
  if (m === 'auto') return 'Automático pelas datas'
  if (m === 'nenhum') return 'Sem tema'
  return 'Escolhido à mão'
})
const nomeDoTema = (id) => (tema.value?.temas || []).find((t) => t.id === id)?.nome || ''
function receberTema(r) {
  tema.value = r
  sessao.tema = r?.ativo || null
  if (r?.modo && r.modo !== 'auto' && r.modo !== 'nenhum') temaManual.value = r.modo
}
async function lerTema() {
  try { receberTema(await api.get('/api/eu/tema')) } catch { tema.value = null }
}
async function escolherTema(modo) {
  erro.value = ''
  try { receberTema(await api.put('/api/eu/tema', { modo })) }
  catch (e) { erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui trocar o tema.' }
}
lerTema()

function preVer() {
  aplicarAparencia({ fundo: 'navy', letra: 'branco', fonte: escolha.value.fonte, cores: escolha.value.cores })
  aplicarEscala(escolha.value.escala)
  salvoAparencia.value = false
}
function escolherPerfil(p) {
  escolha.value = { ...escolha.value, cores: p.padrao ? null : { menu: p.menu, destaque: p.destaque, acabamento: p.acabamento } }
  preVer()
}
/* Mexer numa cor (bolinha, régua ou código) deixa o perfil personalizado. */
function mudarCor(parte) {
  const atual = hslDoAlvo.value
  const novo = hex(hsl2rgb(parte.h ?? atual.h, parte.s ?? atual.s, parte.l ?? atual.l))
  const campo = alvo.value === 'menu' ? 'menu' : 'destaque'
  escolha.value = { ...escolha.value, cores: { ...trabalho.value, [campo]: novo } }
  preVer()
}
function digitarCodigo(valor) {
  codigoDigitado.value = valor
  const rgb = deHex(valor)
  if (!rgb) return
  const campo = alvo.value === 'menu' ? 'menu' : 'destaque'
  escolha.value = { ...escolha.value, cores: { ...trabalho.value, [campo]: hex(rgb) } }
  preVer()
}
function escolherAcabamento(a) {
  escolha.value = { ...escolha.value, cores: { ...trabalho.value, acabamento: a } }
  preVer()
}
const roda = ref(null)
function daRoda(evento) {
  const q = roda.value?.getBoundingClientRect()
  if (!q || !q.width) return
  const raio = q.width / 2
  const x = evento.clientX - q.left - raio
  const y = evento.clientY - q.top - raio
  let h = Math.atan2(x, -y) * 180 / Math.PI
  if (h < 0) h += 360
  const s = Math.min(1, Math.hypot(x, y) / raio)
  mudarCor(ehNeon.value ? { h: Math.round(h) % 360 } : { h: Math.round(h) % 360, s: Math.round(s * 100) })
}
function apertarRoda(evento) {
  roda.value?.setPointerCapture?.(evento.pointerId)
  daRoda(evento)
}
function arrastarRoda(evento) {
  if (roda.value?.hasPointerCapture?.(evento.pointerId)) daRoda(evento)
}
function escolherFonte(chave) {
  escolha.value = { ...escolha.value, fonte: chave }
  preVer()
}
function escolherEscala(n) {
  escolha.value = { ...escolha.value, escala: n }
  preVer()
}
function voltarAoPadrao() {
  escolha.value = { fundo: 'navy', letra: 'branco', fonte: 'inter', cores: null, escala: 0 }
  preVer()
}

async function salvarAparencia() {
  if (salvando.value) return
  salvando.value = true
  erro.value = ''
  recado.value = ''
  try {
    const r = await api.put('/api/eu/cores', { cores: escolha.value.cores, fonte: escolha.value.fonte })
    const f = await api.put('/api/eu/fonte', { escala: escolha.value.escala })
    sessao.aparencia = aplicarAparencia(r?.aparencia
      || { fundo: 'navy', letra: 'branco', fonte: escolha.value.fonte, cores: escolha.value.cores })
    perfil.value = { ...perfil.value, escala_fonte: f.escala }
    aplicarEscala(f.escala)
    salvoAparencia.value = true
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui salvar a aparência.'
  } finally {
    salvando.value = false
  }
}

/* A escala gravada chega com o perfil. */
watch(() => perfil.value?.escala_fonte, (n) => {
  escolha.value = { ...escolha.value, escala: n || 0 }
}, { immediate: true })

/* Saiu sem salvar: volta ao gravado. */
onUnmounted(() => {
  aplicarAparencia(sessao.aparencia)
  aplicarEscala(perfil.value?.escala_fonte || 0)
})

async function escolherTom (evento) {
  const tom = evento.target.value
  salvando.value = true
  erro.value = ''
  recado.value = ''
  try {
    const r = await api.put('/api/eu/notificacao', { tom, volume: perfil.value.volume || 3 })
    perfil.value = { ...perfil.value, tom: r.tom, volume: r.volume }
    notificacoes.tom = r.tom
    notificacoes.volume = r.volume
    tocar(r.tom, r.volume)
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui trocar o som.'
  } finally {
    salvando.value = false
  }
}

function ouvir () {
  tocar(perfil.value.tom, perfil.value.volume)
}

/* 🔵 15/12: o menu lateral com um grupo aberto por vez -- *"o interruptor entra em
   minha conta, cada um gere o seu"*. O estado vem de `/api/eu/menu`. */
const menuUmGrupo = ref(true)
onMounted(async () => {
  try { menuUmGrupo.value = (await api.get('/api/eu/menu')).um_grupo !== false } catch { /* fica o padrão */ }
})
async function alternarMenuUmGrupo (evento) {
  const ligado = evento.target.checked
  salvando.value = true
  erro.value = ''
  recado.value = ''
  try {
    await api.put('/api/eu/menu-um-grupo', { ligado })
    menuUmGrupo.value = ligado
    window.dispatchEvent(new CustomEvent('movizap:menu-um-grupo', { detail: ligado }))
    recado.value = ligado ? 'Menu com um grupo aberto por vez.' : 'Menu com vários grupos abertos.'
  } catch (e) {
    evento.target.checked = menuUmGrupo.value
    erro.value = (e && e.message) || 'Não consegui gravar.'
  } finally {
    salvando.value = false
  }
}

async function alternarEnter (evento) {
  const ligado = evento.target.checked
  salvando.value = true
  erro.value = ''
  recado.value = ''
  try {
    await api.put('/api/eu/enviar-com-enter', { ligado })
    await carregar()
    recado.value = ligado
      ? 'Enter envia. Shift+Enter quebra a linha.'
      : 'Enter quebra a linha. O envio é pelo botão ou Ctrl+Enter.'
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui salvar a preferência.'
    await carregar()
  } finally {
    salvando.value = false
  }
}

/* 🆕 18/12, dele: *"alterou, muda tudo"*. Subir ou tirar a foto aqui muda na hora o menu, o
   Início e o chat desta página (`util/fotos.js` relê as versões); nos colegas, em até 60 s. */
async function avisarFotoNaSessao () {
  if (sessao.usuario) sessao.usuario.temFoto = !!perfil.value?.tem_foto
  await minhaFotoMudou(perfil.value?.id, !!perfil.value?.tem_foto)
}

async function subirFoto (evento) {
  const arquivo = evento.target.files && evento.target.files[0]
  evento.target.value = ''            // deixa reenviar o mesmo arquivo
  if (!arquivo) return
  erro.value = ''
  recado.value = ''
  const corpo = new FormData()
  corpo.append('arquivo', arquivo)
  try {
    /* `fetch` direto para o navegador montar o `boundary` -- mesmo caminho da
       imagem de assinatura no E-mail. */
    const r = await fetch('/api/eu/foto', {
      method: 'POST',
      headers: { Authorization: `Bearer ${localStorage.getItem('movizap.token')}` },
      body: corpo,
    })
    if (!r.ok) {
      /* O backend recusa COM MOTIVO (não é imagem, passa de 2 MB, conta sem
         linha em `atendente`): "não consegui" perderia o porquê. */
      const detalhe = await r.json().catch(() => ({}))
      throw new ErroDeApi(detalhe.detail || 'O servidor recusou a imagem.', r.status, '')
    }
    await carregar()
    versaoFoto.value = Date.now()
    await avisarFotoNaSessao()
    recado.value = 'Foto salva.'
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui subir a foto.'
  }
}

async function tirarFoto () {
  erro.value = ''
  recado.value = ''
  try {
    await api.del('/api/eu/foto')
    await carregar()
    versaoFoto.value = Date.now()
    await avisarFotoNaSessao()
    recado.value = 'Foto removida. Voltou para as suas iniciais.'
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui remover a foto.'
  }
}

onMounted(carregar)
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <div>
        <h1>Minha conta</h1>
        <AjudaDaTela>
          O que está aqui vale só para você. Nome, e-mail e perfil vêm do
          login pelo Google e da sua ficha de atendente — quem muda perfil é
          o responsável pelo painel, porque perfil é permissão.
        </AjudaDaTela>
      </div>
      <span v-if="estadoAtual" class="chip" :class="estadoAtual.cor ? 'chip--' + estadoAtual.cor : ''">
        {{ estadoAtual.rotulo }}
      </span>
    </header>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
    <p v-if="recado" class="aviso aviso--ok" role="status">{{ recado }}</p>
    <p v-if="carregando" class="apagado">Carregando…</p>

    <template v-if="!carregando && perfil">
      <!-- ---------------------------------------------------------- estado -->
      <section class="cartao tela__bloco">
        <div class="cartao__corpo pilha">
          <h2 class="cartao__titulo">Como você está</h2>
          <!-- 🚨 A FRASE MUDA COM A REGRA (24/09). Dizia "É você quem escolhe —
               não é deduzido", verdade até existir a regra de tempo. Com ela
               ligada, o sistema também muda o estado, e a tela tem de dizer. -->
          <p v-if="perfil.regra_de_tempo" class="apagado pequeno">
            Você escolhe, e o sistema também muda quando você fica sem atender
            (Configurações › Geral). O que o sistema mudou volta a
            <strong>Disponível</strong> na sua próxima ação; o que você escolheu fica.
          </p>
          <p v-else class="apagado pequeno">
            É você quem escolhe — não é deduzido de ter o painel aberto.
          </p>
          <p v-if="perfil.estado_automatico" class="aviso aviso--info pequeno">
            <i class="bi bi-clock-history aviso__icone" aria-hidden="true"></i>
            <span>Este estado foi posto pelo sistema, por tempo sem atender.</span>
          </p>
          <!-- 🔵 25/09: a frase dizia "Escolher um estado abaixo encerra o
               afastamento" -- deixou de ser verdade (M12). Agora a volta é
               pela data, e os estados ficam travados. -->
          <div v-if="afastado || marcado" class="aviso aviso--atencao pequeno conta__afastamento">
            <i class="bi bi-airplane aviso__icone" aria-hidden="true"></i>
            <div class="pilha">
              <span v-if="afastado">
                Você está afastado ({{ perfil.afastamento_motivo }})<template
                v-if="perfil.afastado_ate"> até {{ dataBR(perfil.afastado_ate) }}</template>
                e não recebe conversa. Os estados abaixo ficam travados até a volta.
              </span>
              <span v-else>
                Você tem um afastamento marcado ({{ perfil.afasta_motivo }}): sai em
                {{ dataBR(perfil.afasta_em) }} e volta em {{ dataBR(perfil.afasta_ate) }}.
              </span>
              <form class="conta__volta" @submit.prevent="mudarVolta">
                <label class="campo">
                  <span class="campo__rotulo">Dia da volta</span>
                  <input v-model="voltaNova" class="campo__entrada" type="date" />
                </label>
                <button class="botao botao--contorno" type="submit"
                        :disabled="!voltaNova || salvando">Mudar a volta</button>
              </form>
              <small class="apagado">
                {{ afastado
                  ? 'Para voltar agora, escolha hoje ou um dia anterior.'
                  : 'Escolher hoje ou um dia anterior cancela o afastamento marcado.' }}
              </small>
            </div>
          </div>
          <div class="conta__estados">
            <button
              v-for="e in estadosOferecidos"
              :key="e.valor"
              type="button"
              class="conta__estado"
              :class="{ 'conta__estado--ativo': perfil.estado === e.valor }"
              :disabled="salvando || afastado
                         || (e.valor === 'offline' && foraDoExpedienteTravado)"
              :aria-pressed="perfil.estado === e.valor"
              @click="definirEstado(e.valor)"
            >
              <span class="conta__bolinha" :class="'conta__bolinha--' + e.valor"
                    aria-hidden="true"></span>
              <span class="conta__estado-texto">
                <strong>{{ e.rotulo }}</strong>
                <small v-if="e.valor === 'offline' && foraDoExpedienteTravado"
                       class="apagado">
                  Você está dentro do seu turno, então este estado não dá. Use
                  <strong>Em pausa</strong> se precisar parar — no fim do turno
                  o sistema põe você fora do expediente sozinho.
                </small>
                <small v-else class="apagado">{{ e.ajuda }}</small>
              </span>
            </button>
          </div>

          <!-- 🔵 24/09: *"Para o owner, pode ter o status para marcar 'sempre
               online' - dentro da jornada que o owner tbm terá, mas será
               exclusivo dele"*. -->
          <label v-if="perfil.perfil === 'owner'" class="conta__sempre">
            <input type="checkbox" :checked="perfil.sempre_online" :disabled="salvando"
                   @change="alternarSempreOnline" />
            <span>
              <strong>Sempre online</strong>
              <small class="apagado">
                Dentro da sua jornada, a regra de tempo não muda o
                seu estado.
                <template v-if="!perfil.tem_jornada">
                  Você ainda não tem jornada: monte a sua em Atendentes.
                </template>
              </small>
            </span>
          </label>
        </div>
      </section>

      <!-- ------------------------------------------------------------ foto -->
      <section class="cartao tela__bloco">
        <div class="cartao__corpo pilha">
          <h2 class="cartao__titulo">Sua foto</h2>
          <div class="conta__foto-linha">
            <img
              v-if="perfil.tem_foto"
              class="conta__foto"
              :src="fotoBlob"
              :alt="`Foto de ${perfil.nome}`"
              title="Ver foto"
              style="cursor: zoom-in"
              @click="abrirFoto(perfil.id, perfil.nome, true)"
            />
            <span v-else class="conta__foto conta__foto--iniciais" aria-hidden="true">
              {{ iniciais }}
            </span>
            <div class="pilha">
              <label class="botao botao--contorno conta__subir">
                <i class="bi bi-upload" aria-hidden="true"></i>
                {{ perfil.tem_foto ? 'Trocar foto' : 'Escolher foto' }}
                <input type="file" accept="image/*" hidden @change="subirFoto" />
              </label>
              <button v-if="perfil.tem_foto" type="button"
                      class="botao botao--contorno" @click="tirarFoto">
                <i class="bi bi-trash" aria-hidden="true"></i> Remover
              </button>
              <p class="apagado pequeno">PNG ou JPG, até 2 MB.</p>
            </div>
          </div>
        </div>
      </section>

      <!-- --------------------------------------------------- tipo de envio -->
      <section class="cartao tela__bloco">
        <div class="cartao__corpo pilha">
          <h2 class="cartao__titulo">Como você envia</h2>
          <label class="interruptor">
            <input type="checkbox" :checked="perfil.enviar_com_enter"
                   :disabled="salvando" @change="alternarEnter" />
            <span><strong>Enter envia a mensagem</strong></span>
          </label>
          <p class="apagado pequeno">
            {{ perfil.enviar_com_enter
              ? 'Shift+Enter quebra a linha.'
              : 'Enter quebra a linha; o envio é pelo botão ou Ctrl+Enter.' }}
            <!-- 🚨 Dizia "É a mesma preferência que aparece em Atalhos" -- e
                 desde 24/09 Atalhos é só do owner: para quem atende, a frase
                 apontava para uma tela que ele não abre. -->
            <template v-if="perfil.perfil === 'owner'">É a mesma preferência que aparece em Atalhos.</template>
          </p>
        </div>
      </section>

      <!-- ------------------ 🆕 15/12 MENU LATERAL: um grupo aberto por vez -->
      <section class="cartao tela__bloco">
        <div class="cartao__corpo pilha">
          <h2 class="cartao__titulo">Menu lateral</h2>
          <label class="interruptor">
            <input type="checkbox" name="menu-um-grupo" :checked="menuUmGrupo"
                   :disabled="salvando" @change="alternarMenuUmGrupo" />
            <span><strong>Um grupo aberto por vez</strong></span>
          </label>
          <p class="apagado pequeno">
            {{ menuUmGrupo ? 'Abrir um grupo fecha os outros.' : 'Os grupos ficam abertos até você fechar.' }}
          </p>
        </div>
      </section>

      <!-- ------------------ 🆕 17/12 TEMA DE ÉPOCA (mockups aprovados) -->
      <section v-if="tema" class="cartao tela__bloco">
        <div class="cartao__corpo pilha">
          <button type="button" class="conta__tema-cabeca" :aria-expanded="temaAberto"
                  @click="temaAberto = !temaAberto">
            <h2 class="cartao__titulo">Tema</h2>
            <span class="conta__tema-no-ar">
              <TemaDesenho v-if="tema.ativo" :tema="tema.ativo" :tam="18" />
              {{ tema.ativo ? `No ar: ${nomeDoTema(tema.ativo)}` : 'Nenhum tema no ar' }} · {{ rotuloDoModo }}
            </span>
            <i class="bi" :class="temaAberto ? 'bi-chevron-up' : 'bi-chevron-down'" aria-hidden="true"></i>
          </button>
          <template v-if="temaAberto">
          <p class="apagado pequeno conta__tema-texto">
            Na sua tela mudam o menu, o quadro do Chat interno e o botão Enviar. Os colegas veem um
            enfeite em volta da sua foto e os winks que você enviar.
          </p>
          <div class="conta__tema-modos" role="radiogroup" aria-label="Tema">
            <label class="conta__tema-modo" :class="{ 'conta__tema-modo--ligado': tema.modo === 'auto' }">
              <input type="radio" name="tema-modo" :checked="tema.modo === 'auto'" @change="escolherTema('auto')" />
              <span><strong>Automático pelas datas</strong>
                <span class="apagado pequeno">Entra 20 dias antes de cada data e sai 1 dia depois.</span></span>
            </label>
            <label class="conta__tema-modo"
                   :class="{ 'conta__tema-modo--ligado': tema.modo !== 'auto' && tema.modo !== 'nenhum' }">
              <input type="radio" name="tema-modo" :checked="tema.modo !== 'auto' && tema.modo !== 'nenhum'"
                     @change="escolherTema(temaManual)" />
              <span><strong>Escolher um tema</strong>
                <span class="apagado pequeno">Fica nesse tema até começar a época do próximo; aí volta ao automático.</span>
                <select v-model="temaManual" class="campo__entrada conta__tema-seletor" aria-label="Tema escolhido"
                        @change="escolherTema(temaManual)">
                  <option v-for="t in tema.temas" :key="t.id" :value="t.id">{{ t.nome }}</option>
                </select></span>
            </label>
            <label class="conta__tema-modo" :class="{ 'conta__tema-modo--ligado': tema.modo === 'nenhum' }">
              <input type="radio" name="tema-modo" :checked="tema.modo === 'nenhum'" @change="escolherTema('nenhum')" />
              <span><strong>Sem tema</strong>
                <span class="apagado pequeno">A tela fica como sempre foi e a foto sem enfeite, até começar a época do próximo tema; aí volta ao automático.</span></span>
            </label>
          </div>
          <div class="conta__tema-rolagem">
            <table class="tabela conta__tema-tabela">
              <thead><tr><th>Tema</th><th>Data</th><th>Fica no ar</th></tr></thead>
              <tbody>
                <tr v-for="t in tema.temas" :key="t.id" :class="{ 'conta__tema-linha--agora': t.no_ar }">
                  <td><TemaDesenho :tema="t.id" :tam="18" /> {{ t.nome }}
                    <span v-if="t.no_ar" class="conta__tema-agora">no ar agora</span></td>
                  <td>{{ t.data || '—' }}</td>
                  <td>{{ t.janela }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          </template>
        </div>
      </section>

      <!-- ------------------ 🆕 09/12 (noite) APARÊNCIA (mockup aprovado) -->
      <section class="cartao tela__bloco conta__aparencia">
        <div class="cartao__corpo pilha">
          <div class="linha conta__aparencia-topo">
            <h2 class="cartao__titulo">Aparência</h2>
            <span v-if="salvoAparencia" class="conta__salvo" role="status">
              Salvo. Vale em qualquer computador em que você entrar.
            </span>
          </div>

          <!-- 🆕 18/12: o PERFIL DE CORES (mockup de 18/12) -->
          <div class="conta__grupo">
            <h3 class="conta__subtitulo">Perfis prontos</h3>
            <div class="conta__perfis" role="group" aria-label="Perfis prontos">
              <button v-for="p in PERFIS" :key="p.id" type="button" class="conta__perfil"
                      :data-perfil="p.id" :aria-pressed="perfilAtual?.id === p.id" @click="escolherPerfil(p)">
                <span class="conta__perfil-bola" :style="bolinhaDoPerfil(p)" aria-hidden="true"></span>
                {{ p.nome }}
              </button>
            </div>
          </div>

          <div class="conta__grupo">
            <div class="conta__grupo-topo">
              <h3 class="conta__subtitulo">Cor personalizada</h3>
              <span v-if="!perfilAtual" class="apagado pequeno">Personalizado</span>
            </div>
            <div class="conta__seg conta__seg--2" role="group" aria-label="Qual cor mudar">
              <button type="button" class="conta__seg-botao" data-alvo="menu" :aria-pressed="alvo === 'menu'" @click="alvo = 'menu'">
                <span class="conta__seg-linha"><i class="conta__seg-amostra" :style="{ background: trabalho.menu }"></i>Menu</span>
                <small>fundo do menu lateral</small>
              </button>
              <button type="button" class="conta__seg-botao" data-alvo="destaque" :aria-pressed="alvo === 'destaque'" @click="alvo = 'destaque'">
                <span class="conta__seg-linha"><i class="conta__seg-amostra" :style="{ background: trabalho.destaque }"></i>Destaque</span>
                <small>botões, links e seleção</small>
              </button>
            </div>

            <div class="conta__roda-area">
              <div ref="roda" class="conta__roda" :class="{ 'conta__roda--so-matiz': ehNeon }"
                   :style="{ background: fundoDaRoda }" aria-hidden="true"
                   @pointerdown="apertarRoda" @pointermove="arrastarRoda">
                <span class="conta__roda-pino" :style="pinoDaRoda"></span>
              </div>
              <div class="conta__cor-atual">
                <div class="conta__cor-bloco" :style="{ background: efetivaDoAlvo, color: letraDoBloco }">Aa 123</div>
                <input class="campo__entrada conta__cor-codigo" name="cor-codigo" maxlength="7" spellcheck="false"
                       aria-label="Código da cor" :value="codigoDigitado"
                       @input="digitarCodigo($event.target.value)">
                <p v-if="efetivaDoAlvo !== trabalho[alvo]" class="apagado pequeno conta__cor-nota">
                  No acabamento {{ ROTULO_ACABAMENTO[trabalho.acabamento].toLowerCase() }} a cor aplicada é {{ efetivaDoAlvo }}.
                </p>
              </div>
            </div>

            <label class="conta__regua"><span>Matiz</span>
              <input type="range" name="cor-matiz" min="0" max="359" :value="hslDoAlvo.h"
                     :style="{ background: trilhoMatiz }" @input="mudarCor({ h: +$event.target.value })">
              <output>{{ hslDoAlvo.h }}°</output></label>
            <label class="conta__regua"><span>Intensidade</span>
              <input type="range" name="cor-intensidade" min="0" max="100" :value="hslDoAlvo.s" :disabled="ehNeon"
                     :style="{ background: trilhoIntensidade }" @input="mudarCor({ s: +$event.target.value })">
              <output>{{ hslDoAlvo.s }}%</output></label>
            <label class="conta__regua"><span>Claridade</span>
              <input type="range" name="cor-claridade" min="4" max="92" :value="hslDoAlvo.l" :disabled="ehNeon"
                     :style="{ background: trilhoClaridade }" @input="mudarCor({ l: +$event.target.value })">
              <output>{{ hslDoAlvo.l }}%</output></label>

            <h3 class="conta__subtitulo">Acabamento</h3>
            <div class="conta__seg conta__seg--3" role="group" aria-label="Acabamento">
              <button v-for="a in ACABAMENTOS" :key="a" type="button" class="conta__seg-botao" :data-acabamento="a"
                      :aria-pressed="trabalho.acabamento === a" @click="escolherAcabamento(a)">
                {{ ROTULO_ACABAMENTO[a] }}<small>{{ AJUDA_ACABAMENTO[a] }}</small>
              </button>
            </div>
          </div>

          <div v-if="resultado" class="conta__grupo">
            <h3 class="conta__subtitulo">Legibilidade</h3>
            <div class="conta__tema-rolagem">
              <table class="tabela conta__legivel">
                <thead><tr><th>Onde</th><th>Amostra</th><th>Contraste</th><th>Mínimo 4,5</th></tr></thead>
                <tbody>
                  <tr v-for="l in resultado.linhas" :key="l.onde">
                    <td>{{ l.onde }}</td>
                    <td><span class="conta__legivel-amostra" :style="{ color: l.letra, background: l.fundo }">Caixa de entrada 12</span></td>
                    <td class="conta__legivel-razao">{{ razaoBR(l.razao) }} para 1</td>
                    <td :class="l.razao >= 4.5 ? 'conta__legivel-passa' : 'conta__legivel-reprova'">{{ l.razao >= 4.5 ? 'Passa' : 'Reprova' }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <ul class="conta__ajustes">
              <li v-for="(a, i) in resultado.ajustes" :key="i">{{ a }}</li>
            </ul>
          </div>

          <div class="conta__grupo">
            <div class="conta__grupo-topo">
              <h3 class="conta__subtitulo">Fonte</h3>
              <span class="apagado pequeno">Vale para o painel inteiro.</span>
            </div>
            <div class="conta__fontes" role="group" aria-label="Fonte">
              <button v-for="o in FONTES" :key="o.chave" type="button" class="conta__fonte"
                      :class="{ 'conta__fonte--ativa': escolha.fonte === o.chave }"
                      :style="{ fontFamily: o.familia }"
                      :aria-pressed="escolha.fonte === o.chave" @click="escolherFonte(o.chave)">
                <span class="conta__fonte-aa">Aa</span>
                <strong>{{ o.nome }}</strong>
                <span class="apagado pequeno">Atendimento concluído às 14:30</span>
              </button>
            </div>
          </div>

          <div class="conta__grupo">
            <h3 class="conta__subtitulo">Tamanho da letra</h3>
            <div class="linha conta__escala" role="group" aria-label="Tamanho da letra">
              <button v-for="e in ESCALAS" :key="e.valor" type="button"
                      class="botao botao--pequeno"
                      :class="escolha.escala === e.valor ? 'botao--primario' : 'botao--contorno'"
                      :aria-pressed="escolha.escala === e.valor"
                      @click="escolherEscala(e.valor)">{{ e.rotulo }}</button>
            </div>
          </div>

          <div class="conta__aparencia-acoes">
            <button type="button" class="botao botao--contorno" :disabled="salvando"
                    @click="voltarAoPadrao">Voltar ao padrão</button>
            <button type="button" class="botao botao--primario" :disabled="salvando"
                    @click="salvarAparencia">Salvar</button>
          </div>
        </div>
      </section>

      <!-- ------------------------------------------ 🆕 09/12 som da notificação -->
      <section class="cartao tela__bloco">
        <div class="cartao__corpo pilha">
          <h2 class="cartao__titulo">Som da notificação</h2>
          <div class="linha conta__som">
            <select id="conta_tom" class="campo__entrada" :value="perfil.tom || 'classico'"
                    :disabled="salvando" aria-label="Som da notificação" @change="escolherTom">
              <option v-for="t in TONS" :key="t.valor" :value="t.valor">{{ t.rotulo }} — {{ t.ajuda }}</option>
            </select>
            <button class="botao botao--contorno botao--pequeno" type="button" @click="ouvir">
              <i class="bi bi-play-fill" aria-hidden="true"></i> Ouvir
            </button>
          </div>
        </div>
      </section>

      <!-- ----------------------------------------------------------- dados -->
      <section class="cartao tela__bloco">
        <div class="cartao__corpo pilha">
          <h2 class="cartao__titulo">Seus dados</h2>
          <form class="conta__nome" @submit.prevent="salvarNome">
            <label class="campo">
              <span class="campo__rotulo">Nome de exibição</span>
              <input v-model="nomeNovo" class="campo__entrada" maxlength="200" autocomplete="name" />
              <span class="campo__ajuda">É o que o cliente e a equipe veem.</span>
            </label>
            <button class="botao botao--primario" type="submit" :disabled="!nomeMudou || salvando">
              Salvar nome
            </button>
          </form>
          <dl class="conta__dados">
            <div v-if="veLogin"><dt>Login</dt><dd>{{ perfil.login }}</dd></div>
            <div v-if="veEmail"><dt>E-mail</dt><dd>{{ perfil.email || '—' }}</dd></div>
            <div><dt>Perfil</dt><dd>{{ perfil.perfil }}</dd></div>
            <!-- 🔵 25/09: "Teto de conversas" saiu -- *"não deve haver máximo
                 de conversas"*, e o campo nunca foi lido por nada. -->
          </dl>
          <p class="apagado pequeno">
            O nome é seu para mudar. Os outros campos são alterados em Atendentes.
          </p>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.conta__nome { display: flex; flex-direction: column; align-items: flex-start; gap: var(--e-2); }
.conta__nome .campo { width: 100%; max-width: 420px; margin-bottom: 0; }
.conta__estados { display: grid; gap: var(--e-2); }
.conta__afastamento { align-items: flex-start; }
/* Travado tem de PARECER travado (visto na prévia de 25/09): desabilitado sem
   mudança visual convida ao clique que não faz nada. */
.conta__estado:disabled { opacity: .55; cursor: not-allowed; }
.conta__estado:disabled:hover { border-color: var(--borda); }
.conta__volta { display: flex; align-items: flex-end; flex-wrap: wrap; gap: var(--e-2); }
.conta__volta .campo { margin-bottom: 0; }
.conta__sempre { display: flex; align-items: flex-start; gap: var(--e-3); padding: var(--e-3); border: 1px dashed var(--borda-forte); border-radius: var(--r-md); cursor: pointer; }
.conta__sempre input { width: 18px; height: 18px; margin-top: 2px; accent-color: var(--acento); }
.conta__sempre span { display: flex; flex-direction: column; gap: 2px; }

/* Alvo grande de propósito: 44px é o piso do padrão dos quatro painéis, e
   trocar de estado é coisa que se faz de celular, a caminho do almoço. */
.conta__estado {
  display: flex;
  align-items: center;
  gap: var(--e-3);
  min-height: 44px;
  padding: var(--e-2) var(--e-3);
  border: 1px solid var(--borda);
  border-radius: var(--r-md);
  background: var(--superficie);
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}
.conta__estado:hover { border-color: var(--acento); }
.conta__estado--ativo {
  border-color: var(--acento);
  box-shadow: inset 0 0 0 1px var(--acento);
}
.conta__estado-texto { display: flex; flex-direction: column; }
.conta__estado-texto small { font-size: var(--txt-sm); }

/* 🚨 DEFINIDAS AQUI PORQUE NÃO SÃO GLOBAIS. `.interruptor` mora no escopo da
   CFG_6.1 e `.cartao__titulo` não existe em CSS nenhum -- conferido antes de
   usar, que é a lição do `var(--raio, 12px)` que nunca existiu e caía no
   valor de emergência em silêncio. */
.interruptor { display: flex; align-items: center; gap: var(--e-3); cursor: pointer; }
.interruptor input { width: 18px; height: 18px; accent-color: var(--acento); }

.cartao__titulo { margin: 0; font-size: var(--txt-lg); }

.conta__bolinha {
  width: 12px; height: 12px; border-radius: 50%;
  flex: 0 0 auto;
  border: 1px solid rgba(0, 0, 0, .15);
}
.conta__bolinha--disponivel   { background: var(--ok); }
.conta__bolinha--ausente      { background: var(--aviso); }
.conta__bolinha--offline      { background: var(--texto-apagado); }

.conta__foto-linha { display: flex; align-items: flex-start; gap: var(--e-3); }
.conta__foto {
  width: 96px; height: 96px;
  border-radius: 50%;
  object-fit: cover;
  flex: 0 0 auto;
  border: 1px solid var(--borda);
}
.conta__foto--iniciais {
  display: grid;
  place-items: center;
  background: var(--acento);
  color: var(--acento-texto);
  font-size: 2rem;
  font-weight: var(--peso-forte);
}
/* O input de arquivo fica escondido dentro do label: o botão do navegador não
   se veste, e ter dois controles para a mesma ação confunde. */
.conta__subir { cursor: pointer; }

.conta__dados { display: grid; gap: var(--e-2); margin: 0; }
.conta__dados > div { display: flex; gap: var(--e-2); flex-wrap: wrap; }
.conta__dados dt { color: var(--texto-apagado); min-width: 10rem; }
.conta__dados dd { margin: 0; }
/* 🆕 09/12 */
.conta__escala { gap: var(--e-2); flex-wrap: wrap; }

/* 🆕 09/12 (noite): o cartão Aparência (mockup aprovado). */
.conta__aparencia .pilha { gap: var(--e-5); }
.conta__aparencia-topo { justify-content: space-between; flex-wrap: wrap; gap: var(--e-2); }
.conta__salvo {
  padding: var(--e-1) var(--e-3); border-radius: var(--r-full);
  background: var(--ok-suave); color: var(--ok-texto); font-size: var(--txt-sm);
}
.conta__grupo { display: flex; flex-direction: column; gap: var(--e-2); }
.conta__grupo-topo { display: flex; align-items: baseline; flex-wrap: wrap; gap: var(--e-2); }
.conta__subtitulo { margin: 0; font-size: var(--txt-md); font-weight: var(--peso-forte); }
/* 🆕 18/12: o perfil de cores. */
.conta__perfis { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: var(--e-2); }
.conta__perfil {
  display: flex; align-items: center; gap: var(--e-2); min-height: var(--altura-toque);
  padding: var(--e-1) var(--e-2); border: var(--borda-fina) solid var(--borda); border-radius: var(--r-md);
  background: var(--superficie); color: var(--texto); font-family: var(--fonte); font-size: var(--txt-sm);
  text-align: left; cursor: pointer;
}
.conta__perfil:hover { background: var(--superficie-2); }
.conta__perfil[aria-pressed="true"] { border-color: var(--acento); box-shadow: 0 0 0 1px var(--acento); }
.conta__perfil-bola { width: 22px; height: 22px; border-radius: var(--r-full); flex: none; border: var(--borda-fina) solid var(--borda-forte); }
.conta__seg { display: grid; border: var(--borda-fina) solid var(--borda-forte); border-radius: var(--r-md); overflow: hidden; }
.conta__seg--2 { grid-template-columns: 1fr 1fr; }
.conta__seg--3 { grid-template-columns: 1fr 1fr 1fr; }
.conta__seg-botao {
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px;
  min-height: var(--altura-toque); padding: var(--e-2); border: 0; border-left: var(--borda-fina) solid var(--borda-forte);
  background: var(--superficie); color: var(--texto); font-family: var(--fonte); font-size: var(--txt-sm); cursor: pointer;
}
.conta__seg-botao:first-child { border-left: 0; }
.conta__seg-botao[aria-pressed="true"] { background: var(--acento); color: var(--acento-texto); }
.conta__seg-botao small { font-size: var(--txt-xs); opacity: .8; }
.conta__seg-linha { display: flex; align-items: center; gap: var(--e-1); }
.conta__seg-amostra { width: 14px; height: 14px; border-radius: var(--r-full); display: inline-block; border: var(--borda-fina) solid var(--borda-forte); }
.conta__roda-area { display: flex; flex-wrap: wrap; gap: var(--e-4); align-items: center; }
.conta__roda {
  position: relative; width: 180px; height: 180px; flex: none; border-radius: var(--r-full);
  border: var(--borda-fina) solid var(--borda-forte); cursor: crosshair; touch-action: none;
}
.conta__roda--so-matiz { cursor: ew-resize; }
.conta__roda-pino {
  position: absolute; width: 20px; height: 20px; margin: -10px 0 0 -10px; border-radius: var(--r-full);
  border: 3px solid var(--superficie); box-shadow: var(--sombra-2); pointer-events: none;
}
.conta__cor-atual { flex: 1 1 180px; min-width: 0; display: flex; flex-direction: column; gap: var(--e-2); }
.conta__cor-bloco {
  height: 54px; border-radius: var(--r-md); border: var(--borda-fina) solid var(--borda-forte);
  display: flex; align-items: center; justify-content: center; font-weight: var(--peso-forte);
}
.conta__cor-codigo { font-family: var(--fonte-mono); text-transform: uppercase; max-width: 200px; }
.conta__cor-nota { margin: 0; }
.conta__regua { display: grid; grid-template-columns: 90px 1fr 48px; align-items: center; gap: var(--e-2); font-size: var(--txt-sm); }
.conta__regua output { text-align: right; font-variant-numeric: tabular-nums; }
.conta__regua input[type=range] {
  -webkit-appearance: none; appearance: none; width: 100%; height: 12px; margin: 0;
  border-radius: var(--r-full); border: var(--borda-fina) solid var(--borda-forte);
}
.conta__regua input[type=range]::-webkit-slider-thumb {
  -webkit-appearance: none; width: 20px; height: 20px; border-radius: var(--r-full);
  background: var(--superficie); border: 2px solid var(--texto); box-shadow: var(--sombra-1); cursor: pointer;
}
.conta__regua input[type=range]::-moz-range-thumb {
  width: 16px; height: 16px; border-radius: var(--r-full);
  background: var(--superficie); border: 2px solid var(--texto); cursor: pointer;
}
.conta__regua input[type=range]:disabled { opacity: .4; }
.conta__legivel td { vertical-align: middle; }
.conta__legivel-amostra { display: inline-block; padding: 2px var(--e-2); border-radius: var(--r-sm); font-weight: var(--peso-forte); font-size: var(--txt-sm); white-space: nowrap; }
.conta__legivel-razao { font-variant-numeric: tabular-nums; font-weight: var(--peso-forte); }
.conta__legivel-passa { color: var(--ok-texto); font-weight: var(--peso-forte); }
.conta__legivel-reprova { color: var(--erro-texto); font-weight: var(--peso-forte); }
.conta__ajustes { margin: 0; padding-left: var(--e-4); font-size: var(--txt-sm); color: var(--texto-fraco); }
.conta__fontes { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: var(--e-3); }
.conta__fonte {
  display: flex; flex-direction: column; align-items: flex-start; gap: var(--e-1);
  padding: var(--e-3) var(--e-4); border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-lg); background: var(--superficie); color: var(--texto);
  text-align: left; cursor: pointer;
}
.conta__fonte--ativa { border: 2px solid var(--acento); }
.conta__fonte-aa { font-size: var(--txt-xl); font-weight: var(--peso-forte); line-height: 1; }
.conta__aparencia-acoes {
  display: flex; justify-content: flex-end; flex-wrap: wrap; gap: var(--e-2);
  padding-top: var(--e-3); border-top: var(--borda-fina) solid var(--borda);
}
.conta__som { gap: var(--e-2); align-items: center; }
.conta__som .campo__entrada { max-width: 360px; }

/* 🆕 17/12: o cartão Tema e a trava de cores com tema aplicado. */
.conta__tema-texto { margin: 0; }
.conta__tema-cabeca {
  display: flex; align-items: center; gap: var(--e-3); width: 100%; padding: 0;
  background: none; border: 0; font: inherit; color: inherit; text-align: left; cursor: pointer;
}
.conta__tema-cabeca .conta__tema-no-ar { margin-left: auto; }
.conta__tema-no-ar { display: inline-flex; align-items: center; gap: var(--e-2); font-size: var(--txt-sm); color: var(--texto-fraco); }
.conta__tema-modos { display: grid; gap: var(--e-2); grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); }
.conta__tema-modo {
  display: flex; gap: var(--e-2); align-items: flex-start; padding: var(--e-3);
  border: var(--borda-fina) solid var(--borda); border-radius: var(--r-md); cursor: pointer;
}
.conta__tema-modo > span { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.conta__tema-modo--ligado { border-color: var(--acento); background: var(--acento-suave); }
.conta__tema-seletor { margin-top: var(--e-2); }
.conta__tema-rolagem { overflow-x: auto; }
.conta__tema-tabela td, .conta__tema-tabela th { white-space: nowrap; }
.conta__tema-linha--agora td { font-weight: var(--peso-forte); background: var(--acento-suave); }
.conta__tema-agora { margin-left: var(--e-2); font-size: var(--txt-xs); color: var(--acento); }
</style>
