// @vitest-environment jsdom
/* ============================================================================
   🆕 09/12 — a AGENDA do Google no Início, de hoje e dos próximos 7 dias.
   🔵 Dele: *"no início já trazer a agenda do google agenda que deve ser
   sincronizada ao logar"*. A tela lê `/api/agenda` (só a agenda de quem está
   logado) e relê quando a aba volta a ficar visível.
   🚨 Escrito ANTES do código (M17.1).
   ============================================================================ */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({
  sessao: { usuario: { nome: 'Erika', vinculoAtendimento: true }, telas: [], owner: false },
  respostas: {},
  pedidos: [],
}))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (url) => {
      estado.pedidos.push(url)
      if (url in estado.respostas) return Promise.resolve(estado.respostas[url])
      return Promise.resolve({ nao_lidas: 0 })
    },
    post: () => Promise.resolve({}),
  },
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))

vi.mock('./estado/sessao.js', () => ({ sessao: estado.sessao, sair: () => {} }))

vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: {}, query: {}, params: {} }),
  useRouter: () => ({ push: () => {}, replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

import Inicio from './telas/Inicio.vue'

const INICIO = { meu_dia: [], atencao: [], owner: false }

function emHoras(h) {
  const d = new Date()
  d.setHours(d.getHours() + h)
  return d.toISOString()
}

function emDias(dias, hora = 10) {
  const d = new Date()
  d.setDate(d.getDate() + dias)
  d.setHours(hora, 0, 0, 0)
  return d.toISOString()
}

async function montar(agenda) {
  estado.respostas = { '/api/inicio': INICIO, '/api/agenda': agenda }
  const tela = mount(Inicio, { global: { stubs: { AvisoDistribuicao: true } } })
  await flushPromises()
  return tela
}

beforeEach(() => { estado.pedidos = [] })
afterEach(() => { vi.restoreAllMocks() })

describe('o cartão da agenda', () => {
  it('lê a agenda DA PESSOA em /api/agenda', async () => {
    await montar({ estado: 'conectada', eventos: [], erro: null })
    expect(estado.pedidos).toContain('/api/agenda')
    expect(estado.pedidos).not.toContain('/api/agenda/hoje')
  })

  it('mostra hoje e os próximos dias, com título, hora, local e o Meet', async () => {
    const tela = await montar({
      estado: 'conectada', erro: null,
      eventos: [
        { titulo: 'Reunião de equipe', quando: emHoras(2), dia_inteiro: false, local: 'Sala 1', link: 'https://meet.google.com/zz' },
        { titulo: 'Visita técnica', quando: emDias(3), dia_inteiro: false, local: null, link: null },
      ],
    })
    const cartao = tela.find('.inicio__agenda-cartao')
    expect(cartao.exists()).toBe(true)
    expect(cartao.text()).toContain('Agenda')
    expect(cartao.text()).toContain('Hoje')
    expect(cartao.text()).toContain('Reunião de equipe')
    expect(cartao.text()).toContain('Sala 1')
    expect(cartao.text()).toContain('Visita técnica')
    expect(cartao.find('a[href="https://meet.google.com/zz"]').exists()).toBe(true)
  })

  it('agenda conectada e sem compromisso: diz isso, sem sumir', async () => {
    const tela = await montar({ estado: 'conectada', eventos: [], erro: null })
    expect(tela.find('.inicio__agenda-cartao').text()).toContain('Nenhum compromisso')
  })

  it('não conectada: mostra o estado e o botão de conectar', async () => {
    const tela = await montar({ estado: 'nao_conectada', eventos: [], erro: null,
                                conectar_url: 'https://accounts.google.com/zz' })
    const cartao = tela.find('.inicio__agenda-cartao')
    expect(cartao.text()).toContain('Agenda do Google não conectada')
    expect(cartao.find('a[href="https://accounts.google.com/zz"]').text()).toContain('Conectar')
  })

  it('o erro da sincronização aparece no cartão', async () => {
    const tela = await montar({ estado: 'conectada', eventos: [], erro: 'autorização da agenda expirada',
                                conectar_url: 'https://accounts.google.com/zz' })
    expect(tela.find('.inicio__agenda-cartao').text()).toContain('autorização da agenda expirada')
  })

  it('relê a agenda quando a aba volta a ficar visível', async () => {
    await montar({ estado: 'conectada', eventos: [], erro: null })
    const antes = estado.pedidos.filter((u) => u === '/api/agenda').length
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => false })
    document.dispatchEvent(new Event('visibilitychange'))
    await flushPromises()
    expect(estado.pedidos.filter((u) => u === '/api/agenda').length).toBeGreaterThan(antes)
  })
})
