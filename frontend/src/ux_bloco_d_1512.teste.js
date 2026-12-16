// @vitest-environment jsdom
/* Bloco D de UX — as consultas automáticas (15/12/2026). Item 4 de
   `docs/ux_apuracao_151226.md`.

   📏 Em 7 dias: a Caixa pediu `/api/conversas` e `/api/conversas/resumo` sempre
   em par (55 mil de cada) e o menu pediu `/api/chat/nao-lidas` e
   `/api/chat/mencoes` sempre em par (51,8 mil de cada); abrir conversa passou
   de 1 s 444 vezes (pior 24,5 s), com a conversa ANTERIOR na tela enquanto isso.

   O que se prova: a lista e o resumo saem num pedido só (e a tela ainda funciona
   com o servidor que responde a lista pura); o selo do chat sai num pedido só (e
   cai no par antigo se a rota nova não responder no formato); abrir mostra na
   hora o que a lista já sabe; reabrir pinta o que já estava carregado e a
   resposta nova SUBSTITUI; resposta de clique antigo não pinta a conversa
   errada; releitura de uma conversa não entra em outra; o que a pessoa digitou
   enquanto a conversa chegava não é trocado. */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => {
  class ErroDeApi extends Error {
    constructor(mensagem, status = 409) { super(mensagem); this.status = status }
  }
  return { ErroDeApi, respostas: {}, gets: [], pendentes: {}, falhar: {}, telas: [] }
})

/* Resposta ATRASADA sob comando: `segurar('/api/conversas/7')` devolve quem solta. */
function segurar(prefixo) {
  let soltar
  const promessa = new Promise((ok) => { soltar = ok })
  estado.pendentes[prefixo] = promessa
  return (corpo) => { soltar(JSON.parse(JSON.stringify(corpo))) }
}

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      estado.gets.push(rota)
      const maior = (mapa) => Object.keys(mapa).filter((k) => rota.startsWith(k)).sort((a, b) => b.length - a.length)[0]
      const erro = maior(estado.falhar)
      if (erro) return Promise.reject(new estado.ErroDeApi(estado.falhar[erro], 404))
      const p = maior(estado.pendentes)
      if (p) { const promessa = estado.pendentes[p]; delete estado.pendentes[p]; return promessa }
      const chave = maior(estado.respostas)
      return Promise.resolve(chave ? JSON.parse(JSON.stringify(estado.respostas[chave])) : {})
    },
    post: () => Promise.resolve({ ok: true }),
    put: () => Promise.resolve({ ok: true }),
    del: () => Promise.resolve({ ok: true }),
  },
  pedirBlob: () => Promise.resolve(new Blob()),
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  relatarErroDeBotao: () => {},
  ErroDeApi: estado.ErroDeApi,
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {}, meta: {} }),
  useRouter: () => ({ replace: () => {}, push: () => {} }),
  RouterLink: { template: '<a><slot /></a>' },
}))

vi.mock('./estado/sessao.js', async () => {
  const { computed, ref } = await import('vue')
  return {
    sessao: { nome: 'Teste', usuario: { id: 1, nome: 'Teste' }, telas: estado.telas, owner: false, iniciadaEm: 0 },
    codigosPermitidos: ref(new Set(['ATD_1.2', 'CAD_1.2', 'ATD_6.1'])),
    autenticado: computed(() => true),
    sair: () => {},
  }
})

import CaixaDeEntrada from './telas/CaixaDeEntrada.vue'
import MenuLateral from './componentes/MenuLateral.vue'

if (!URL.createObjectURL) URL.createObjectURL = () => 'blob:falso'
if (!URL.revokeObjectURL) URL.revokeObjectURL = () => {}

const msg = (id, conversa, texto) => ({ id, conversa_id: conversa, direcao: 'entrada', autor: 'cliente', tipo: 'texto', conteudo: texto,
  entrega: 'recebida', criada_em: '2026-12-15T10:00:00-03:00', atendente_id: null, atendente_nome: null, reacoes: [] })
const SETE = { id: 7, tipo: 'direta', telefone_e164: '+5599900000007', nome_whatsapp: 'Cliente Sete', contato_id: null, contato_nome: null,
  atendente_id: 1, atendente_nome: 'Teste', atendente_estado: 'ausente', canal_nome: 'Atendimento', estado: 'humano',
  mensagens: [msg(50, 7, 'mensagem antiga do sete')], tem_anteriores: false, janela: 40, empresa: null, bitrix: null, candidatos: [], bloqueio: null,
  ultima_mensagem: 'prévia do sete', ultima_direcao: 'entrada' }
const OITO = { ...SETE, id: 8, telefone_e164: '+5599900000008', nome_whatsapp: 'Cliente Oito', atendente_id: 2, atendente_nome: 'Colega',
  mensagens: [msg(60, 8, 'mensagem do oito')], ultima_mensagem: 'prévia do oito' }
const RESUMO = { conversas: 2, sem_dono: 0, eventos_pendentes: 0, bloqueados: 0 }
const PART = { participantes: [], sou_dono: true, sou_participante: true, eu: 1, convidaveis: [], transferiveis: [] }

function base() {
  return {
    '/api/eu/atalhos': { ligados: false, teclas: {}, catalogo: [], enviar_com_enter: false },
    '/api/conversas/resumo': { ...RESUMO },
    '/api/conversas/7/participantes': PART, '/api/conversas/8/participantes': PART,
    '/api/conversas/7': { ...SETE }, '/api/conversas/8': { ...OITO },
    '/api/conversas?': { conversas: [{ ...SETE }, { ...OITO }], resumo: { ...RESUMO } },
    '/api/times': [], '/api/classificacoes': [],
  }
}
beforeEach(() => { estado.respostas = base(); estado.gets = []; estado.pendentes = {}; estado.falhar = {}; estado.telas.length = 0; localStorage.clear() })

async function caixa() {
  const w = mount(CaixaDeEntrada, { attachTo: document.body })
  await flushPromises()
  return w
}
const daLista = () => estado.gets.filter((r) => r.startsWith('/api/conversas?'))
const colunaDaConversa = (w) => w.find('.coluna--larga').text()

describe('a lista e o resumo num pedido só', () => {
  it('pede `com_resumo=1` e NÃO pede o resumo à parte', async () => {
    const w = await caixa()
    expect(daLista().length).toBe(1)
    expect(daLista()[0]).toMatch(/[?&]com_resumo=1$/)
    expect(estado.gets).not.toContain('/api/conversas/resumo')
    expect(w.text()).toContain('Cliente Sete')
    expect(w.vm.resumo).toMatchObject(RESUMO)
    w.unmount()
  })

  it('servidor que responde a lista pura: a tela pede o resumo como antes e funciona', async () => {
    estado.respostas['/api/conversas?'] = [{ ...SETE }, { ...OITO }]
    const w = await caixa()
    expect(estado.gets).toContain('/api/conversas/resumo')
    expect(w.text()).toContain('Cliente Oito')
    expect(w.vm.resumo).toMatchObject(RESUMO)
    w.unmount()
  })
})

describe('abrir conversa mostra na hora o que a tela já sabe', () => {
  it('sem nada carregado: nome, telefone, dono e prévia da lista aparecem enquanto a resposta não chega', async () => {
    const w = await caixa()
    const soltar = segurar('/api/conversas/8')
    const abrindo = w.vm.abrir(8)
    await flushPromises()
    const caixaAbrindo = w.find('[data-e="abrindo"]')
    expect(caixaAbrindo.exists()).toBe(true)
    expect(caixaAbrindo.text()).toContain('Cliente Oito')
    expect(caixaAbrindo.text()).toContain('+5599900000008')
    expect(caixaAbrindo.text()).toContain('Colega')
    expect(caixaAbrindo.text()).toContain('prévia do oito')
    soltar(OITO); await abrindo; await flushPromises()
    expect(w.find('[data-e="abrindo"]').exists()).toBe(false)
    expect(colunaDaConversa(w)).toContain('mensagem do oito')
    w.unmount()
  })

  it('a conversa ANTERIOR sai da tela na hora do clique', async () => {
    const w = await caixa()
    await w.vm.abrir(7); await flushPromises()
    expect(colunaDaConversa(w)).toContain('mensagem antiga do sete')
    segurar('/api/conversas/8')
    w.vm.abrir(8); await flushPromises()
    expect(colunaDaConversa(w)).not.toContain('mensagem antiga do sete')
    expect(colunaDaConversa(w)).toContain('Cliente Oito')
    w.unmount()
  })

  it('reabrir pinta o que já estava carregado, e a resposta nova SUBSTITUI', async () => {
    const w = await caixa()
    await w.vm.abrir(7); await flushPromises()
    await w.vm.abrir(8); await flushPromises()
    const soltar = segurar('/api/conversas/7')
    const abrindo = w.vm.abrir(7)
    await flushPromises()
    expect(w.find('[data-e="abrindo"]').exists()).toBe(false)
    expect(colunaDaConversa(w)).toContain('mensagem antiga do sete')
    soltar({ ...SETE, atendente_nome: 'Outro dono', mensagens: [msg(50, 7, 'mensagem antiga do sete'), msg(51, 7, 'chegou depois')] })
    await abrindo; await flushPromises()
    expect(colunaDaConversa(w)).toContain('chegou depois')
    expect(w.vm.aberta.atendente_nome).toBe('Outro dono')
    w.unmount()
  })

  it('resposta de clique antigo que chega depois NÃO pinta a conversa errada', async () => {
    const w = await caixa()
    const soltarSete = segurar('/api/conversas/7')
    const primeiro = w.vm.abrir(7)
    await flushPromises()
    await w.vm.abrir(8); await flushPromises()          // a pessoa clicou em outra, que respondeu antes
    expect(w.vm.aberta.id).toBe(8)
    soltarSete(SETE); await primeiro; await flushPromises()
    expect(w.vm.aberta.id).toBe(8)
    expect(colunaDaConversa(w)).toContain('mensagem do oito')
    expect(colunaDaConversa(w)).not.toContain('mensagem antiga do sete')
    w.unmount()
  })

  it('falha ao abrir: o que estava chegando some e o erro aparece', async () => {
    const w = await caixa()
    estado.falhar['/api/conversas/8'] = 'Conversa não encontrada.'
    await w.vm.abrir(8); await flushPromises()
    expect(w.find('[data-e="abrindo"]').exists()).toBe(false)
    expect(w.vm.erro).toBe('Conversa não encontrada.')
    w.unmount()
  })

  it('o que a pessoa digita com a conversa já pintada não é trocado quando a resposta chega', async () => {
    const w = await caixa()
    await w.vm.abrir(7); await flushPromises()
    await w.vm.abrir(8); await flushPromises()
    const soltar = segurar('/api/conversas/7')
    const abrindo = w.vm.abrir(7)
    await flushPromises()
    w.vm.resposta = 'comecei a escrever'
    soltar(SETE); await abrindo; await flushPromises()
    expect(w.vm.resposta).toBe('comecei a escrever')
    w.unmount()
  })
})

describe('a releitura de fundo é da conversa que está na tela', () => {
  it('releitura da conversa anterior que chega depois da troca não entra na nova', async () => {
    const w = await caixa()
    await w.vm.abrir(7); await flushPromises()
    const soltar = segurar('/api/conversas/7?ler=')
    const relendo = w.vm.atualizarMensagens()
    await w.vm.abrir(8); await flushPromises()
    soltar({ ...SETE, estado: 'encerrada', mensagens: [msg(50, 7, 'mensagem antiga do sete'), msg(52, 7, 'só do sete')] })
    await relendo; await flushPromises()
    expect(w.vm.aberta.id).toBe(8)
    expect(w.vm.aberta.estado).toBe('humano')
    expect(w.vm.aberta.mensagens.map((m) => m.id)).toEqual([60])
    w.unmount()
  })
})

describe('o selo do chat interno num pedido só', () => {
  const TELA_CHAT = { codigo: 'ATD_6.1', titulo: 'Chat interno', rota: '/chat', icone: 'bi-chat', aba_de: null, grupo: 'Atendimento', subgrupo: null }
  const montarMenu = async () => {
    estado.telas.push(TELA_CHAT)
    const w = mount(MenuLateral, { global: { stubs: { RouterLink: { props: ['to'], template: '<a><slot /></a>' } } } })
    await flushPromises()
    return w
  }

  it('pede `/api/chat/pendentes` e NÃO o par antigo', async () => {
    estado.respostas['/api/chat/pendentes'] = { nao_lidas: 3, mencoes: [{ sala_id: 1, quantas: 2 }] }
    const w = await montarMenu()
    expect(estado.gets.filter((r) => r === '/api/chat/pendentes').length).toBe(1)
    expect(estado.gets).not.toContain('/api/chat/nao-lidas')
    expect(estado.gets).not.toContain('/api/chat/mencoes')
    expect(w.vm.naoLidas).toBe(3)
    expect(w.vm.mencoes).toBe(2)
    w.unmount()
  })

  it('servidor sem a rota nova: cai no par antigo e o selo não some', async () => {
    estado.falhar['/api/chat/pendentes'] = 'Not Found'
    estado.respostas['/api/chat/nao-lidas'] = { nao_lidas: 4 }
    estado.respostas['/api/chat/mencoes'] = [{ sala_id: 9, quantas: 1 }]
    const w = await montarMenu()
    expect(estado.gets).toContain('/api/chat/nao-lidas')
    expect(estado.gets).toContain('/api/chat/mencoes')
    expect(w.vm.naoLidas).toBe(4)
    expect(w.vm.mencoes).toBe(1)
    w.unmount()
  })
})
