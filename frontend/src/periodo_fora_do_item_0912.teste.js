/* ============================================================================
   🆕 09/12 (noite) — o rótulo "HOJE" da LISTA de conversas não disputa o card.
   Dele: *"a faixa de 'HOJE' permanece disputando o card da conversa"*. Medido:
   o rótulo de período (13/11) morava DENTRO do `.conversas__item`, que é linha
   flex -- ficava AO LADO do card e espremia o nome. Agora é `<li>` próprio.
   🚨 Escrito ANTES do código (M17.1).
   ============================================================================ */
import { describe, it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const fonte = readFileSync(resolve(__dirname, 'telas/CaixaDeEntrada.vue'), 'utf-8')

describe('o rótulo de período fica fora do item da conversa', () => {
  it('é um <li> próprio, antes do item', () => {
    expect(fonte).toMatch(/<li v-if="comecaPeriodo\(c, i\)" class="conversas__periodo"/)
    expect(fonte).not.toMatch(/<span v-if="comecaPeriodo/)
  })
  it('dentro do .conversas__item não há rótulo de período', () => {
    const i = fonte.indexOf('<li class="conversas__item">')
    expect(i).toBeGreaterThan(0)
    const fim = fonte.indexOf('</li>', i)
    expect(fonte.slice(i, fim)).not.toContain('conversas__periodo')
  })
})
