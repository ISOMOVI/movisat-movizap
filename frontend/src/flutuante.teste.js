/**
 * @vitest-environment jsdom
 * `posicaoFlutuante` (10/12): a caixa flutuante cabe na TELA, sempre.
 * 🔵 Dele: *"atenção as caixas aparecendo atrás de abas ou páginas"*.
 */
import { describe, it, expect, beforeEach } from 'vitest'
import { posicaoFlutuante } from './util/flutuante.js'

function tela(w, h) { window.innerWidth = w; window.innerHeight = h }
const px = (v) => Number(String(v).replace('px', ''))

describe('posicaoFlutuante', () => {
  beforeEach(() => tela(1366, 768))

  it('nunca passa da borda DIREITA (botão encostado à direita)', () => {
    const e = posicaoFlutuante({ left: 1300, right: 1340, top: 600, bottom: 640 }, { largura: 300 })
    expect(px(e.left) + px(e.width)).toBeLessThanOrEqual(1366 - 8)
  })

  it('nunca passa da borda ESQUERDA', () => {
    const e = posicaoFlutuante({ left: -40, right: 0, top: 600, bottom: 640 }, { largura: 300 })
    expect(px(e.left)).toBeGreaterThanOrEqual(8)
  })

  it('no celular estreito a largura encolhe para caber', () => {
    tela(360, 740)
    const e = posicaoFlutuante({ left: 300, right: 340, top: 600, bottom: 640 }, { largura: 352 })
    expect(px(e.width)).toBe(344)
    expect(px(e.left)).toBe(8)
  })

  it('abre para CIMA quando há espaço, e para BAIXO quando não há', () => {
    const cima = posicaoFlutuante({ left: 100, right: 140, top: 600, bottom: 640 })
    expect(cima.bottom).toBeDefined()
    expect(cima.top).toBeUndefined()
    const baixo = posicaoFlutuante({ left: 100, right: 140, top: 30, bottom: 70 })
    expect(baixo.top).toBeDefined()
  })

  it('é `fixed`: posição da tela, não do contêiner (nenhum pai corta)', () => {
    expect(posicaoFlutuante({ left: 100, right: 140, top: 600, bottom: 640 }).position).toBe('fixed')
  })
})
