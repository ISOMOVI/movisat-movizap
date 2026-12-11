/**
 * @vitest-environment jsdom
 *
 * 🆕 10/12, dele: *"as imagens demoram para carregar na conversa interna, não
 * poderia aplicar o mesmo recurso de ocultar igual do WhatsApp e daí as mais
 * recentes já ficam carregadas"*.
 *
 * 📏 MEDIDO no Chromium (10/12): abrir a sala 875 pedia 39 mídias e a 6786, 60
 * — a sala traz até 500 mensagens e o `abrir` buscava a mídia de TODAS. A regra
 * da Caixa (WhatsApp): abre com as 60 mais recentes e sobe de 200 em 200
 * ("Carregar N anteriores"); só o que está na janela busca mídia.
 * Escrito ANTES do código.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

let respostas
let blobs
let segurar

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      const chave = Object.keys(respostas)
        .filter((k) => rota.startsWith(k))
        .sort((a, b) => b.length - a.length)[0]
      return Promise.resolve(chave ? JSON.parse(JSON.stringify(respostas[chave])) : {})
    },
    post: () => Promise.resolve({ ok: true }),
    put: () => Promise.resolve({}),
    del: () => Promise.resolve({}),
  },
  pedirBlob: (rota) => {
    blobs.push(rota)
    return segurar ? new Promise(() => {}) : Promise.resolve(new Blob())
  },
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {} }),
  useRouter: () => ({ replace: () => {}, push: () => {} }),
  RouterLink: { template: '<a><slot /></a>' },
}))

vi.mock('./estado/sessao.js', () => ({
  sessao: { nome: 'Fulano de Tal', telas: [], owner: false },
  sair: () => {},
}))

import ChatInterno from './telas/ChatInterno.vue'

if (!URL.createObjectURL) URL.createObjectURL = () => 'blob:falso'
if (!URL.revokeObjectURL) URL.revokeObjectURL = () => {}

const TOTAL = 150
function mensagens() {
  return Array.from({ length: TOTAL }, (_, k) => ({
    id: k + 1, autor: k % 2 ? 'Erika' : 'Fulano de Tal', minha: k % 2 === 0,
    criada_em: '2026-12-10T10:00:00-03:00', texto: '', tipo: 'imagem',
    midia_id: 1000 + k + 1, midia_mime: 'image/jpeg', midia_nome: `foto${k + 1}.jpg`,
  }))
}

beforeEach(() => {
  blobs = []
  segurar = false
  respostas = {
    '/api/eu/atalhos': { ligados: false, teclas: {}, catalogo: [], enviar_com_enter: true },
    '/api/chat/salas/1': { mensagens: mensagens() },
    '/api/chat/salas': {
      salas: [{ id: 1, tipo: 'direta', com: 'Erika', com_estado: 'disponivel', nao_lidas: 0 }],
      contatos: [],
    },
  }
})

const pedidosDeMidia = () => blobs.filter((r) => /\/api\/midia\/\d+\/ver$/.test(r))

async function abrirErika() {
  const t = mount(ChatInterno)
  await flushPromises()
  await t.findAll('.ci__sala').find((b) => b.text().includes('Erika')).trigger('click')
  await flushPromises()
  return t
}

describe('Chat interno: imagens como no WhatsApp', () => {
  it('abre com as 60 mais recentes e só busca a mídia delas', async () => {
    const t = await abrirErika()
    expect(t.findAll('.balao').length).toBe(60)
    expect(pedidosDeMidia().length).toBe(60)
    // as 60 MAIS RECENTES: a última da sala está, a primeira não
    expect(pedidosDeMidia()).toContain(`/api/midia/${1000 + TOTAL}/ver`)
    expect(pedidosDeMidia()).not.toContain('/api/midia/1001/ver')
  })

  it('"Carregar N anteriores" sobe de 200 em 200 e busca a mídia das que aparecem', async () => {
    const t = await abrirErika()
    const botao = t.findAll('button').find((b) => /Carregar 90 anteriores/.test(b.text()))
    expect(botao, 'o botão diz quantas faltam').toBeTruthy()
    await botao.trigger('click')
    await flushPromises()
    expect(t.findAll('.balao').length).toBe(TOTAL)
    expect(pedidosDeMidia().length).toBe(TOTAL)
    expect(t.findAll('button').some((b) => /anteriores/.test(b.text()))).toBe(false)
  })

  it('o laço de 5 s não busca a mídia das ocultas', async () => {
    vi.useFakeTimers()
    const t = await abrirErika()
    await vi.advanceTimersByTimeAsync(15000)
    await flushPromises()
    expect(pedidosDeMidia().length).toBe(60)
    t.unmount()
    vi.useRealTimers()
  })

  it('imagem ainda chegando reserva o lugar (a rolagem não pula)', async () => {
    segurar = true
    const t = await abrirErika()
    expect(t.findAll('.balao__imagem--carregando').length).toBe(60)
  })
})
