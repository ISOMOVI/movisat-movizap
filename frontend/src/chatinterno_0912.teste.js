// @vitest-environment jsdom
/* Chat interno, 09/12/2026 — o desenho aprovado ("lembra o Teams"), a sala
   fixa "Anotações", o hub de anexos EM MODAL e o seletor de emoji maior.
   🔵 Dele: *"o design do mockup está aprovado"*; *"talvez os anexos possam
   abrir em modal?"* (decidido: modal); *"verifique de pacotes de emoji maior
   no chat interno"*. 🚨 Escrito ANTES do código (M17.1). */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

let respostas
let posts
const pickerOpcoes = []

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      const chave = Object.keys(respostas)
        .filter((k) => rota.startsWith(k))
        .sort((a, b) => b.length - a.length)[0]
      return Promise.resolve(chave ? JSON.parse(JSON.stringify(respostas[chave])) : {})
    },
    post: (rota, corpo) => {
      posts.push({ rota, corpo })
      if (rota === '/api/chat/anotacoes') return Promise.resolve({ ok: true, sala_id: 77, nome: 'Anotações' })
      return Promise.resolve({ ok: true })
    },
    put: () => Promise.resolve({ ok: true }),
    del: () => Promise.resolve({ ok: true }),
  },
  pedirBlob: () => Promise.resolve(new Blob()),
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  relatarErroDeBotao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {} }),
  useRouter: () => ({ replace: () => {}, push: () => {} }),
  RouterLink: { template: '<a><slot /></a>' },
}))

vi.mock('./estado/sessao.js', async () => {
  const { computed, ref } = await import('vue')
  return {
    sessao: { nome: 'Teste', usuario: { id: 1, nome: 'Teste' }, telas: [], owner: false, iniciadaEm: 0 },
    codigosPermitidos: ref(new Set(['ATD_1.2', 'CAD_1.2', 'ATD_6.1'])),
    autenticado: computed(() => true),
    sair: () => {},
  }
})

/* O emoji-mart de verdade é um web component pesado; aqui um duplo na BORDA
   que guarda as opções e devolve o emoji no clique. */
vi.mock('emoji-mart', () => ({
  Picker: class {
    constructor(o) {
      pickerOpcoes.push(o)
      const el = document.createElement('div')
      el.setAttribute('data-picker', '1')
      el.addEventListener('click', () => o.onEmojiSelect({ native: '😀' }))
      return el
    }
  },
}))
vi.mock('@emoji-mart/data/sets/15/google.json', () => ({ default: { categories: [] } }))
vi.mock('@emoji-mart/data/i18n/pt.json', () => ({ default: {} }))

import ChatInterno from './telas/ChatInterno.vue'

if (!URL.createObjectURL) URL.createObjectURL = () => 'blob:falso'
if (!URL.revokeObjectURL) URL.revokeObjectURL = () => {}

function base() {
  return {
    '/api/eu/atalhos': { ligados: false, teclas: {}, catalogo: [], enviar_com_enter: false },
    '/api/chat/salas/1/anexos': {
      ok: true, sala_id: 1,
      contagem: { imagem: 2, video: 0, audio: 1, documento: 1 },
      itens: [
        { mensagem_id: 30, midia_id: 300, tipo: 'imagem', mime: 'image/png', nome: 'b.png', autor: 'Erika', criada_em: '2026-12-09T10:00:00Z' },
        { mensagem_id: 29, midia_id: 290, tipo: 'documento', mime: 'application/pdf', nome: 'c.pdf', autor: 'Erika', criada_em: '2026-12-09T09:00:00Z' },
        { mensagem_id: 28, midia_id: 280, tipo: 'audio', mime: 'audio/ogg', nome: 'v.ogg', autor: 'Teste', criada_em: '2026-12-09T08:00:00Z' },
        { mensagem_id: 27, midia_id: 270, tipo: 'imagem', mime: 'image/jpeg', nome: 'a.jpg', autor: 'Teste', criada_em: '2026-12-09T07:00:00Z' },
      ],
    },
    '/api/chat/salas/1': {
      mensagens: [
        { id: 40, texto: '👍', minha: true, autor: 'Teste', criada_em: '2026-12-09T11:00:00Z' },
        { id: 41, texto: 'ok 👍', minha: false, autor: 'Erika', criada_em: '2026-12-09T11:01:00Z' },
      ],
    },
    '/api/chat/salas/77': { mensagens: [] },
    '/api/chat/salas': {
      salas: [{ id: 1, tipo: 'direta', com: 'Erika', com_estado: 'disponivel', nao_lidas: 2 }],
      contatos: [],
    },
    '/api/chat/mencoes': { mencoes: [] },
    '/api/chat/nao-lidas': { nao_lidas: 0 },
  }
}

beforeEach(() => {
  respostas = base()
  posts = []
  pickerOpcoes.length = 0
})

async function montarEAbrir() {
  const w = mount(ChatInterno, { attachTo: document.body })
  await flushPromises()
  const item = w.findAll('.ci__sala').find((b) => b.text().includes('Erika'))
  await item.trigger('click')
  await flushPromises()
  return w
}

describe('a lista', () => {
  it('"Anotações" é um atalho FIXO no topo e o clique pede a sala ao servidor', async () => {
    const w = mount(ChatInterno, { attachTo: document.body })
    await flushPromises()
    const itens = w.findAll('.ci__sala')
    expect(itens[0].text()).toContain('Anotações')
    expect(itens[0].classes()).toContain('ci__sala--notas')
    await itens[0].trigger('click')
    await flushPromises()
    expect(posts.some((p) => p.rota === '/api/chat/anotacoes')).toBe(true)
    w.unmount()
  })

  it('a sala de anotações que vem do servidor não aparece duas vezes', async () => {
    respostas['/api/chat/salas'].salas.unshift({ id: 77, tipo: 'anotacoes', nome: 'Anotações', nao_lidas: 0 })
    const w = mount(ChatInterno, { attachTo: document.body })
    await flushPromises()
    expect(w.findAll('.ci__sala').filter((b) => b.text().includes('Anotações'))).toHaveLength(1)
    w.unmount()
  })
})

describe('o cabeçalho da conversa', () => {
  it('áudio e vídeo aparecem DESABILITADOS, com "em breve"', async () => {
    const w = await montarEAbrir()
    for (const rotulo of ['Chamada de áudio', 'Chamada de vídeo']) {
      const b = w.find(`button[aria-label^="${rotulo}"]`)
      expect(b.exists(), rotulo).toBe(true)
      expect(b.attributes('disabled')).toBeDefined()
      expect((b.attributes('title') || '').toLowerCase()).toContain('em breve')
    }
    w.unmount()
  })
})

describe('o hub de anexos, em MODAL', () => {
  it('abre com abas por tipo e contagem, anda com ← → e fecha com Esc', async () => {
    const w = await montarEAbrir()
    await w.find('button[aria-label="Anexos da conversa"]').trigger('click')
    await flushPromises()
    const hub = w.find('.hub')
    expect(hub.exists()).toBe(true)
    expect(hub.attributes('role')).toBe('dialog')
    const abas = hub.findAll('.hub__aba').map((a) => a.text().replace(/\s+/g, ' '))
    expect(abas).toEqual(['Imagens 2', 'Vídeos 0', 'Áudios 1', 'Documentos 1'])
    expect(hub.find('.hub__pos').text()).toContain('1 de 2')
    expect(hub.find('.hub__nome').text()).toContain('b.png')
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight' }))
    await flushPromises()
    expect(w.find('.hub__nome').text()).toContain('a.jpg')
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight' }))
    await flushPromises()
    expect(w.find('.hub__nome').text()).toContain('b.png')   // dá a volta
    await w.findAll('.hub__aba')[3].trigger('click')
    expect(w.find('.hub__nome').text()).toContain('c.pdf')
    expect(w.findAll('.hub__mini')).toHaveLength(1)
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(w.find('.hub').exists()).toBe(false)
    w.unmount()
  })
})

describe('as mensagens', () => {
  it('emoji SOZINHO vira emoji grande; com texto, não', async () => {
    const w = await montarEAbrir()
    const b40 = w.find('[data-mensagem="40"]')
    const b41 = w.find('[data-mensagem="41"]')
    expect(b40.classes()).toContain('balao--so-emoji')
    expect(b41.classes()).not.toContain('balao--so-emoji')
    w.unmount()
  })
})

describe('a barra de digitação', () => {
  /* 🆕 10/12, dele: *"emojis e figurinhas no chat do WhatsApp, pode compartilhar
     a mesma base do interno"*. O "em breve" de 09/12 sai: o interno usa a MESMA
     coleção da Caixa (`ColecaoDeFigurinhas`), e a escolhida vai como ARQUIVO
     pela rota que o chat já tem (`/arquivo`) -- nenhuma rota nova. */
  it('figurinhas: a coleção da Caixa, e a escolhida vai como arquivo pela rota que já existe', async () => {
    respostas['/api/figurinhas'] = { figurinhas: [{ id: 5, midia_id: 900, da_casa: false }] }
    const enviados = []
    vi.stubGlobal('fetch', vi.fn(async (url, o) => {
      enviados.push({ url, corpo: o.body })
      return { ok: true, json: async () => ({ ok: true }) }
    }))
    try {
      const w = await montarEAbrir()
      await w.find('textarea').setValue('rascunho')
      const f = w.find('button[aria-label="Figurinhas"]')
      expect(f.exists(), 'o botão da coleção').toBe(true)
      expect(f.attributes('disabled')).toBeUndefined()
      expect(w.findAll('button[aria-label^="Figurinhas"]')
        .some((b) => /em breve/i.test(`${b.attributes('aria-label')} ${b.attributes('title') || ''}`)),
      'nenhum botão de figurinha "em breve"').toBe(false)
      await f.trigger('click')
      await flushPromises()
      const item = document.body.querySelector('button[aria-label="Enviar figurinha 5"]')
      expect(item, 'o painel abriu (no body)').not.toBeNull()
      item.click()
      await flushPromises()
      await flushPromises()
      expect(enviados).toHaveLength(1)
      expect(enviados[0].url).toBe('/api/chat/salas/1/arquivo')
      expect(enviados[0].corpo.get('arquivo').name).toMatch(/^figurinha\./)
      expect(enviados[0].corpo.get('legenda'), 'a figurinha não leva o texto').toBe('')
      expect(enviados[0].corpo.get('mencionados')).toBe('')
      expect(w.find('textarea').element.value, 'o rascunho fica no campo').toBe('rascunho')
      w.unmount()
    } finally {
      vi.unstubAllGlobals()
    }
  })

  it('o seletor de emoji novo: conjunto Google servido LOCAL, busca ligada, insere no campo', async () => {
    const w = await montarEAbrir()
    await w.find('button[aria-label="Emoji"]').trigger('click')
    await flushPromises()
    await flushPromises()
    const el = w.find('[data-picker]')
    expect(el.exists(), 'o seletor abriu').toBe(true)
    const o = pickerOpcoes[0]
    expect(o.set).toBe('google')
    expect(o.getSpritesheetURL('google')).toMatch(/^\/emoji\//)
    expect(o.searchPosition).not.toBe('none')
    await el.trigger('click')
    expect(w.find('textarea').element.value).toContain('😀')
    w.unmount()
  })
})
