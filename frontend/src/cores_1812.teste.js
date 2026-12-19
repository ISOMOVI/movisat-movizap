// @vitest-environment jsdom
/* ============================================================================
   🆕 18/12 — o PERFIL DE CORES (mockup de 18/12): a conta da tela, a aplicação
   na raiz e o que não muda. A conta do servidor (`movizap/cores.py`) é
   conferida contra os MESMOS casos (`util/cores_casos_1812.json`).
   ============================================================================ */
import { describe, it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { calcular, aplicarCores, PERFIS, perfilDe, hex, hsl2rgb, contraste, deHex, VARIAVEIS } from './util/cores.js'

const CASOS = JSON.parse(readFileSync(resolve(__dirname, 'util/cores_casos_1812.json'), 'utf8'))
const estilo = () => document.documentElement.style

describe('a conta', () => {
  it('dá o mesmo que os casos de referência (os mesmos que o servidor confere)', () => {
    expect(CASOS.length).toBeGreaterThanOrEqual(40)
    for (const caso of CASOS) {
      const r = calcular(caso.entrada)
      expect(r.vars, JSON.stringify(caso.entrada)).toEqual(caso.vars)
      r.linhas.forEach((l, i) => {
        expect(l.onde).toBe(caso.linhas[i].onde)
        expect(Math.abs(l.razao - caso.linhas[i].razao)).toBeLessThan(0.002)
      })
    }
  })
  it('toda cor da roda passa 4,5 nos três acabamentos', () => {
    let pior = 99
    for (let h = 0; h < 360; h += 20) for (let s = 0; s <= 100; s += 25) for (let l = 0; l <= 100; l += 10) {
      const cor = hex(hsl2rgb(h, s, l)); const outra = hex(hsl2rgb((h * 7 + 40) % 360, (s + 30) % 101, (l + 37) % 101))
      for (const a of ['fosco', 'brilhante', 'neon']) {
        for (const e of [{ menu: cor, destaque: outra, acabamento: a }, { menu: outra, destaque: cor, acabamento: a }]) {
          for (const linha of calcular(e).linhas) pior = Math.min(pior, linha.razao)
        }
      }
    }
    expect(pior).toBeGreaterThanOrEqual(4.5)
  })
  it('destaque claro vira tom escuro; letra do botão branca', () => {
    const r = calcular({ menu: '#04034D', destaque: '#FFFF00', acabamento: 'fosco' })
    expect(r.vars['--acento-texto']).toBe('#FFFFFF')
    expect(contraste(deHex(r.vars['--acento']), [255, 255, 255])).toBeGreaterThanOrEqual(4.5)
    expect(r.ajustes.join(' ')).toContain('tom mais escuro')
  })
  it('perfis: Movisat é o padrão (nulo) e os outros se reconhecem', () => {
    expect(perfilDe(null).id).toBe('movisat')
    expect(perfilDe({ menu: '#f2c318', destaque: '#2563eb', acabamento: 'fosco' }).id).toBe('amarelo')
    expect(perfilDe({ menu: '#F2C318', destaque: '#2563EB', acabamento: 'neon' })).toBeNull()
    expect(PERFIS.filter((p) => p.padrao)).toHaveLength(1)
  })
})

describe('aplicar na raiz', () => {
  it('põe as variáveis e a marca do acabamento; nulo tira tudo', () => {
    aplicarCores({ menu: '#00E5FF', destaque: '#00B8D9', acabamento: 'neon' })
    expect(estilo().getPropertyValue('--menu-fundo')).toContain('linear-gradient')
    expect(estilo().getPropertyValue('--acento')).toMatch(/^#[0-9A-F]{6}$/)
    expect(document.documentElement.dataset.acabamento).toBe('neon')
    aplicarCores(null)
    for (const v of VARIAVEIS) expect(estilo().getPropertyValue(v)).toBe('')
    expect(document.documentElement.dataset.acabamento).toBeUndefined()
  })
  it('não mexe nas cores de situação nem nas da conversa', () => {
    const r = calcular({ menu: '#8CC63F', destaque: '#DB2777', acabamento: 'brilhante' })
    for (const nome of Object.keys(r.vars)) {
      expect(nome).toMatch(/^--(menu-|acento|foco)/)
    }
  })
  it('o neon acende no menu por CSS, sem brilho no texto corrido', () => {
    const css = readFileSync(resolve(__dirname, 'estilo/tokens.css'), 'utf8')
    expect(css).toMatch(/html\[data-acabamento="neon"\] \.menu__link--ativo \{ text-shadow/)
    expect(css).not.toMatch(/html\[data-acabamento="neon"\] \.menu__link \{/)
  })
})
