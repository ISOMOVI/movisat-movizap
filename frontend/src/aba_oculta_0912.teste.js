// @vitest-environment jsdom
/* Trava do Bloco 1 de 09/12: aba oculta não consulta o servidor.
   🚨 Escrita ANTES do conserto (M17.1): sem `util/visivel.js` e sem as telas
   trocadas, este arquivo inteiro falha. */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'
import { repetirVisivel } from './util/visivel.js'

const aqui = dirname(fileURLToPath(import.meta.url))
let oculto = false

beforeEach(() => {
  vi.useFakeTimers()
  oculto = false
  Object.defineProperty(document, 'hidden', { configurable: true, get: () => oculto })
})
afterEach(() => { vi.useRealTimers() })

function esconder(v) {
  oculto = v
  document.dispatchEvent(new Event('visibilitychange'))
}

describe('repetirVisivel', () => {
  it('com a aba à vista, chama a cada volta', () => {
    const fn = vi.fn()
    const parar = repetirVisivel(fn, 5000)
    vi.advanceTimersByTime(15000)
    expect(fn).toHaveBeenCalledTimes(3)
    parar()
  })

  it('com a aba oculta, NÃO chama nada', () => {
    const fn = vi.fn()
    const parar = repetirVisivel(fn, 5000)
    esconder(true)
    vi.advanceTimersByTime(60000)
    expect(fn).not.toHaveBeenCalled()
    parar()
  })

  it('ao voltar para a aba, lê na hora', () => {
    const fn = vi.fn()
    const parar = repetirVisivel(fn, 60000)
    esconder(true)
    vi.advanceTimersByTime(30000)
    esconder(false)
    expect(fn).toHaveBeenCalledTimes(1)
    parar()
  })

  it('lerAoVoltar=false não duplica a leitura de quem já tem a sua', () => {
    const fn = vi.fn()
    const parar = repetirVisivel(fn, 8000, { lerAoVoltar: false })
    esconder(true); esconder(false)
    expect(fn).not.toHaveBeenCalled()
    parar()
  })

  it('comAbaOculta espaça em vez de parar (o Notificador)', () => {
    const fn = vi.fn()
    const parar = repetirVisivel(fn, 8000, { comAbaOculta: 15000 })
    esconder(true)
    vi.advanceTimersByTime(48000)          // 6 voltas de 8 s
    expect(fn.mock.calls.length).toBeGreaterThanOrEqual(2)
    expect(fn.mock.calls.length).toBeLessThanOrEqual(3)   // nunca mais de 1 a cada 15 s
    parar()
  })

  it('parar desliga o relógio E o ouvinte', () => {
    const fn = vi.fn()
    const parar = repetirVisivel(fn, 5000)
    parar()
    vi.advanceTimersByTime(20000)
    esconder(true); esconder(false)
    expect(fn).not.toHaveBeenCalled()
  })
})

/* As telas: nenhum laço de CONSULTA ao servidor fica de fora. Relógio de
   segundos (gravação, contador na tela) não consulta nada e pode seguir. */
const TELAS = {
  'telas/CaixaDeEntrada.vue': 8000,
  'telas/ChatInterno.vue': 5000,
  'componentes/MenuLateral.vue': 15000,
  'componentes/BarraCelular.vue': 15000,
  'telas/Fila.vue': 10000,
  'telas/Inicio.vue': 60000,
  'componentes/AvisoDistribuicao.vue': 60000,
  'componentes/Notificador.vue': null,
  'componentes/AvisosDeEvento.vue': 300000,
}

describe('as telas que consultam usam repetirVisivel', () => {
  for (const [arq, ms] of Object.entries(TELAS)) {
    it(arq, () => {
      const src = readFileSync(join(aqui, arq), 'utf8')
      expect(src).toMatch(/import \{ repetirVisivel \} from '\.\.\/util\/visivel\.js'/)
      if (ms) expect(src).toContain(`, ${ms}`)
      // o setInterval de consulta antigo não pode sobrar
      expect(src).not.toMatch(/setInterval\((ler|atualizar|atualizarNaoLidas|carregar)\b/)
      expect(src).not.toMatch(/timer = setInterval\(/)
    })
  }

  it('o Notificador segue com a aba oculta, espaçado', () => {
    const src = readFileSync(join(aqui, 'componentes/Notificador.vue'), 'utf8')
    expect(src).toMatch(/comAbaOculta:/)
  })
})
