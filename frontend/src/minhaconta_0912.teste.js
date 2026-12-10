// @vitest-environment jsdom
/* Minha conta (09/12): fonte +1/+2/+3 que escala DE VERDADE e fica; mais tons
   de notificação. Escrito ANTES do código (M17.1). */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const enviados = []
vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => Promise.resolve(rota.startsWith('/api/eu/perfil') ? {
      id: 9, nome: 'Teste', login: 't', email: null, perfil: 'atendimento', estado: 'disponivel',
      tem_foto: false, ativo: true, estado_automatico: false, sempre_online: false,
      tem_jornada: false, regra_de_tempo: false, enviar_com_enter: true,
      estados_possiveis: ['disponivel', 'ausente', 'offline'], em_jornada: false,
      escala_fonte: 0, tom: 'classico', volume: 3,
    } : {}),
    put: (rota, corpo) => {
      enviados.push({ rota, corpo })
      if (rota === '/api/eu/fonte') return Promise.resolve({ ok: true, escala: corpo.escala })
      return Promise.resolve({ ok: true, ...corpo })
    },
    post: () => Promise.resolve({}), del: () => Promise.resolve({}),
  },
  pedirBlob: () => Promise.resolve(new Blob()),
  definirToken: () => {}, temToken: () => true, quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))
vi.mock('./util/som.js', async (orig) => {
  const real = await orig()
  return { ...real, tocar: vi.fn(() => Promise.resolve(true)) }
})

import { TONS } from './util/som.js'
import { aplicarEscala } from './util/fonte.js'
import MinhaConta from './telas/MinhaConta.vue'

beforeEach(() => { enviados.length = 0; delete document.documentElement.dataset.fonte })

describe('a escala de fonte', () => {
  it('aplicarEscala marca a raiz (0 = sem marca)', () => {
    aplicarEscala(2)
    expect(document.documentElement.dataset.fonte).toBe('2')
    aplicarEscala(0)
    expect(document.documentElement.dataset.fonte).toBeUndefined()
  })

  it('os tokens de texto multiplicam --escala, e a raiz sobe com data-fonte', () => {
    const css = readFileSync(resolve(__dirname, 'estilo/tokens.css'), 'utf8')
    for (const t of ['--txt-xs', '--txt-sm', '--txt-md', '--txt-lg', '--txt-xl']) {
      const m = css.match(new RegExp(`${t}:\\s*([^;]+);`))
      expect(m && m[1], t).toContain('var(--escala)')
    }
    expect(css).toMatch(/--escala:\s*1\s*;/)
    for (const n of ['1', '2', '3']) expect(css).toContain(`html[data-fonte="${n}"]`)
  })

  // 🆕 09/12 (noite): o tamanho mora no cartão Aparência (mockup aprovado):
  // o clique aplica NA HORA (prévia) e "Salvar" grava.
  it('na Minha conta, +2 aplica na hora e Salvar grava no servidor', async () => {
    const t = mount(MinhaConta, { global: { stubs: { AjudaDaTela: true } } })
    await flushPromises()
    const b = t.findAll('button').find((x) => x.text().trim() === '+2')
    expect(b, 'botão +2').toBeTruthy()
    await b.trigger('click')
    await flushPromises()
    expect(document.documentElement.dataset.fonte).toBe('2')
    expect(enviados.find((e) => e.rota === '/api/eu/fonte')).toBeUndefined()
    await t.findAll('button').find((x) => x.text().trim() === 'Salvar').trigger('click')
    await flushPromises()
    expect(enviados).toContainEqual({ rota: '/api/eu/fonte', corpo: { escala: 2 } })
    expect(document.documentElement.dataset.fonte).toBe('2')
  })
})

describe('os tons', () => {
  it('há pelo menos 10, com valores únicos, e os 4 antigos ficam', () => {
    expect(TONS.length).toBeGreaterThanOrEqual(10)
    expect(new Set(TONS.map((t) => t.valor)).size).toBe(TONS.length)
    for (const v of ['classico', 'suave', 'sino', 'alerta']) expect(TONS.map((t) => t.valor)).toContain(v)
  })

  it('na Minha conta, escolher um tom grava com o volume atual', async () => {
    const t = mount(MinhaConta, { global: { stubs: { AjudaDaTela: true } } })
    await flushPromises()
    const sel = t.find('select#conta_tom')
    expect(sel.exists(), 'seletor de tom').toBe(true)
    await sel.setValue(TONS[TONS.length - 1].valor)
    await flushPromises()
    expect(enviados).toContainEqual({ rota: '/api/eu/notificacao',
      corpo: { tom: TONS[TONS.length - 1].valor, volume: 3 } })
  })
})
