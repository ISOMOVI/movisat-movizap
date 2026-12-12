// @vitest-environment jsdom
/* ============================================================================
   🆕 11/12 — AVISOS DE EVENTO: a agenda do Google 30 min e 5 min antes.
   🔵 Dele: *"notificações de eventos ... 30min antes e depois 5min antes ...
   no canto superior, ele aparece e fica 10seg ou até clicar em Ok"* e *"a
   fonte (oriundo) deve aparecer como no caso do 'google meet'"*.
   🚨 Escrito ANTES do código (M17.1).
   ============================================================================ */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'

const estado = vi.hoisted(() => ({
  sessao: { usuario: { login: 'erika', nome: 'Erika' } },
  avisos: [],
  pedidos: [],
  baloes: [],
}))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (url) => {
      estado.pedidos.push(url)
      return Promise.resolve({ agora: new Date().toISOString(), avisos: estado.avisos })
    },
  },
}))
vi.mock('./estado/sessao.js', () => ({ sessao: estado.sessao }))

import AvisosDeEvento from './componentes/AvisosDeEvento.vue'
import {
  DURACAO_MS, MOMENTOS, devidos, linhaDe, momentoDe, rotuloDe,
} from './util/avisos.js'

const aqui = dirname(fileURLToPath(import.meta.url))
const MIN = 60000
const BASE = new Date('2026-12-11T15:00:00-03:00').getTime()
let oculto = false
let emFoco = true

function em(minutos) { return new Date(Date.now() + minutos * MIN).toISOString() }

function reuniao(minutos, extra = {}) {
  return {
    id: 'agenda:zz1', tipo: 'agenda', origem: 'Google Meet',
    titulo: 'Reunião com Pastelaria Velasco',
    inicio: em(minutos), fim: em(minutos + 30), local: null,
    acao: { rotulo: 'Entrar no Meet', url: 'https://meet.google.com/zz-zz' },
    abrir: 'https://www.google.com/calendar/event?eid=zz', ...extra,
  }
}

async function montar(avisos) {
  estado.avisos = avisos
  const tela = mount(AvisosDeEvento)
  await flushPromises()
  return tela
}

async function passar(ms) {
  vi.advanceTimersByTime(ms)
  await flushPromises()
}

function esconder(v) {
  oculto = v
  document.dispatchEvent(new Event('visibilitychange'))
}

beforeEach(() => {
  vi.useFakeTimers()
  vi.setSystemTime(BASE)
  localStorage.clear()
  estado.pedidos = []
  estado.baloes = []
  oculto = false
  emFoco = true
  Object.defineProperty(document, 'hidden', { configurable: true, get: () => oculto })
  document.hasFocus = () => emFoco
  window.Notification = class {
    constructor(titulo, opcoes) { estado.baloes.push({ titulo, ...opcoes }) }
    close() {}
  }
  window.Notification.permission = 'granted'
})
afterEach(() => { vi.useRealTimers() })

// ------------------------------------------------------------------ a regra
describe('a regra (util/avisos.js)', () => {
  it('são dois momentos, 30 e 5 minutos antes, e o aviso fica 10 s', () => {
    expect(MOMENTOS).toEqual([30, 5])
    expect(DURACAO_MS).toBe(10000)
  })

  it('momentoDe: longe demais e depois do início não avisam', () => {
    expect(momentoDe(31 * MIN)).toBe(null)
    expect(momentoDe(30 * MIN)).toBe(30)
    expect(momentoDe(12 * MIN)).toBe(30)
    expect(momentoDe(5 * MIN)).toBe(5)
    expect(momentoDe(1000)).toBe(5)
    expect(momentoDe(0)).toBe(null)
    expect(momentoDe(-MIN)).toBe(null)
  })

  it('o rótulo diz o tempo que falta de verdade', () => {
    expect(rotuloDe(30 * MIN - 5000)).toBe('Em 30 minutos')
    expect(rotuloDe(12 * MIN + 20000)).toBe('Em 12 minutos')
    expect(rotuloDe(5 * MIN)).toBe('Em 5 minutos')
    expect(rotuloDe(50000)).toBe('Em 1 minuto')
    expect(rotuloDe(1000)).toBe('Em 1 minuto')
  })

  it('a linha de apoio traz horário, ORIGEM e local', () => {
    const a = reuniao(30, { local: 'Sala 2', origem: 'Google Agenda' })
    // ⚠️ só os minutos: a hora depende do fuso de quem roda o teste
    expect(linhaDe(a)).toMatch(/^\d{2}:30 – \d{2}:00 · Google Agenda · Sala 2$/)
    expect(linhaDe(reuniao(30))).toMatch(/· Google Meet$/)
  })

  it('devidos: uma vez por evento, horário e momento', () => {
    const a = reuniao(30)
    const vistos = new Set()
    const ja = (c) => vistos.has(c)
    const um = devidos([a], Date.now(), ja)
    expect(um).toHaveLength(1)
    expect(um[0].momento).toBe(30)
    vistos.add(um[0].chave)
    expect(devidos([a], Date.now(), ja)).toHaveLength(0)
    // 25 min depois: o momento de 5 min é OUTRO aviso
    const dois = devidos([a], Date.now() + 25 * MIN, ja)
    expect(dois).toHaveLength(1)
    expect(dois[0].momento).toBe(5)
    // o horário mudou: avisa de novo
    const mudou = { ...a, inicio: em(20) }
    expect(devidos([mudou], Date.now(), ja)).toHaveLength(1)
  })
})

// ------------------------------------------------------------------ o cartão
describe('o cartão', () => {
  it('lê /api/avisos e mostra o aviso de 30 min com a origem, sem botão do Meet', async () => {
    const tela = await montar([reuniao(30)])
    expect(estado.pedidos).toContain('/api/avisos')
    const cartao = tela.find('.aviso-ev')
    expect(cartao.exists()).toBe(true)
    expect(cartao.classes()).toContain('aviso-ev--agenda')
    expect(cartao.classes()).not.toContain('aviso-ev--perto')
    expect(cartao.text()).toContain('Em 30 minutos')
    expect(cartao.text()).toContain('Reunião com Pastelaria Velasco')
    expect(cartao.text()).toContain('Google Meet')
    expect(cartao.find('a').exists()).toBe(false)
    expect(cartao.find('button').text()).toBe('Ok')
    tela.unmount()
  })

  it('evento longe (mais de 30 min) não mostra nada', async () => {
    const tela = await montar([reuniao(40)])
    expect(tela.find('.aviso-ev').exists()).toBe(false)
    tela.unmount()
  })

  it('o Ok fecha na hora', async () => {
    const tela = await montar([reuniao(30)])
    await tela.find('.aviso-ev button').trigger('click')
    expect(tela.find('.aviso-ev').exists()).toBe(false)
    tela.unmount()
  })

  it('sem Ok, some sozinho em 10 s', async () => {
    const tela = await montar([reuniao(30)])
    await passar(9000)
    expect(tela.find('.aviso-ev').exists()).toBe(true)
    await passar(1500)
    expect(tela.find('.aviso-ev').exists()).toBe(false)
    tela.unmount()
  })

  it('o mouse em cima segura a contagem', async () => {
    const tela = await montar([reuniao(30)])
    await tela.find('.aviso-ev').trigger('mouseenter')
    await passar(14000)
    expect(tela.find('.aviso-ev').exists()).toBe(true)
    await tela.find('.aviso-ev').trigger('mouseleave')
    await passar(10500)
    expect(tela.find('.aviso-ev').exists()).toBe(false)
    tela.unmount()
  })

  it('janela sem foco não gasta os 10 s, e o balão do Windows avisa', async () => {
    emFoco = false
    const tela = await montar([reuniao(30)])
    expect(estado.baloes).toHaveLength(1)
    expect(estado.baloes[0].titulo).toBe('Em 30 minutos · Reunião com Pastelaria Velasco')
    await passar(14000)
    expect(tela.find('.aviso-ev').exists()).toBe(true)
    emFoco = true
    await passar(10500)
    expect(tela.find('.aviso-ev').exists()).toBe(false)
    tela.unmount()
  })

  it('depois do de 30 vem o de 5 min, âmbar e com "Entrar no Meet"', async () => {
    const tela = await montar([reuniao(30)])
    await passar(11000)
    expect(tela.find('.aviso-ev').exists()).toBe(false)
    await passar(25 * MIN - 11000)          // exatamente 5 min antes
    const cartao = tela.find('.aviso-ev')
    expect(cartao.exists()).toBe(true)
    expect(cartao.classes()).toContain('aviso-ev--perto')
    expect(cartao.text()).toContain('Em 5 minutos')
    const entrar = cartao.find('a')
    expect(entrar.text()).toBe('Entrar no Meet')
    expect(entrar.attributes('href')).toBe('https://meet.google.com/zz-zz')
    expect(entrar.attributes('target')).toBe('_blank')
    expect(cartao.find('button').text()).toBe('Ok')
    tela.unmount()
  })

  it('painel aberto atrasado: um aviso com o tempo que falta', async () => {
    const tela = await montar([reuniao(12)])
    expect(tela.find('.aviso-ev').text()).toContain('Em 12 minutos')
    expect(tela.find('.aviso-ev').classes()).not.toContain('aviso-ev--perto')
    tela.unmount()
  })

  it('F5 e segunda aba não repetem o aviso', async () => {
    const uma = await montar([reuniao(30)])
    expect(uma.find('.aviso-ev').exists()).toBe(true)
    uma.unmount()
    const outra = await montar([reuniao(30)])
    expect(outra.find('.aviso-ev').exists()).toBe(false)
    outra.unmount()
  })

  it('outra pessoa no mesmo navegador recebe o aviso dela', async () => {
    const uma = await montar([reuniao(30)])
    uma.unmount()
    estado.sessao.usuario = { login: 'claudia', nome: 'Claudia' }
    const outra = await montar([reuniao(30)])
    expect(outra.find('.aviso-ev').exists()).toBe(true)
    outra.unmount()
    estado.sessao.usuario = { login: 'erika', nome: 'Erika' }
  })

  it('aba oculta: sem cartão, com balão; ao voltar, o cartão aparece', async () => {
    oculto = true
    const tela = await montar([reuniao(30)])
    expect(tela.find('.aviso-ev').exists()).toBe(false)
    expect(estado.baloes).toHaveLength(1)
    await passar(60000)
    expect(estado.baloes).toHaveLength(1)          // um balão só, não um por volta
    esconder(false)
    await flushPromises()
    expect(tela.find('.aviso-ev').exists()).toBe(true)
    expect(tela.find('.aviso-ev').text()).toContain('Em 29 minutos')
    tela.unmount()
  })

  it('evento que começou sai da tela mesmo com o mouse em cima', async () => {
    const tela = await montar([reuniao(1)])
    await tela.find('.aviso-ev').trigger('mouseenter')
    await passar(2 * MIN)
    expect(tela.find('.aviso-ev').exists()).toBe(false)
    tela.unmount()
  })

  it('dois eventos no mesmo horário: dois cartões, cada um com o seu Ok', async () => {
    const tela = await montar([reuniao(30), reuniao(30, { id: 'agenda:zz2', titulo: 'Treinamento' })])
    expect(tela.findAll('.aviso-ev')).toHaveLength(2)
    await tela.findAll('.aviso-ev')[0].find('button').trigger('click')
    expect(tela.findAll('.aviso-ev')).toHaveLength(1)
    expect(tela.find('.aviso-ev').text()).toContain('Treinamento')
    tela.unmount()
  })

  it('família sem cor própria ainda aparece, com a origem', async () => {
    const tela = await montar([reuniao(30, { tipo: 'tarefa', origem: 'Tarefa interna', acao: null })])
    const cartao = tela.find('.aviso-ev')
    expect(cartao.classes()).toContain('aviso-ev--tarefa')
    expect(cartao.text()).toContain('Tarefa interna')
    tela.unmount()
  })
})

// ------------------------------------------------------------------ a casca
describe('onde mora', () => {
  it('na casca do painel, para valer em toda tela', () => {
    const src = readFileSync(join(aqui, 'App.vue'), 'utf8')
    expect(src).toMatch(/import AvisosDeEvento from '\.\/componentes\/AvisosDeEvento\.vue'/)
    expect(src).toMatch(/<AvisosDeEvento \/>/)
  })

  it('no canto de cima; o "Recarregar" segue no de baixo', () => {
    const meu = readFileSync(join(aqui, 'componentes/AvisosDeEvento.vue'), 'utf8')
    const versao = readFileSync(join(aqui, 'componentes/AvisoVersao.vue'), 'utf8')
    expect(meu).toMatch(/\.avisos-ev \{[^}]*top: var\(--e-4\);[^}]*right: var\(--e-4\);/)
    expect(versao).toMatch(/bottom: var\(--e-5\)/)
  })

  it('nenhum texto do cartão comenta o dado nem fala de quem decidiu', () => {
    const meu = readFileSync(join(aqui, 'componentes/AvisosDeEvento.vue'), 'utf8')
    const template = meu.slice(meu.indexOf('<template>'), meu.indexOf('</template>'))
    expect(template.toLowerCase()).not.toMatch(/owner|não sabemos|rotina/)
  })
})
