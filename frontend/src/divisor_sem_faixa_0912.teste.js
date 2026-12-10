/* ============================================================================
   🆕 09/12 (noite) — o divisor de dia NÃO é faixa. Dele: *"ainda vejo a faixa
   das conversas disputando campo com elas e faz tempo que foi passado"* (a
   faixa que diz "HOJE" na conversa do WhatsApp). O fio de ponta a ponta e a
   margem alta saem; fica a pílula no centro (cor dela: `caixa_0912_tres`).
   🚨 Escrito ANTES do código (M17.1).
   ============================================================================ */
import { describe, it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

describe('o divisor de dia sem faixa', () => {
  for (const arq of ['CaixaDeEntrada.vue', 'ChatInterno.vue']) {
    it(`${arq}: sem fio de ponta a ponta, pílula centralizada e pouco respiro`, () => {
      const fonte = readFileSync(resolve(__dirname, 'telas', arq), 'utf-8')
      expect(fonte).not.toMatch(/\.diario::before/)
      expect(fonte).not.toMatch(/\.diario::after/)
      const regra = fonte.match(/\n\.diario\s*\{([^}]*)\}/)
      expect(regra, 'regra .diario').toBeTruthy()
      expect(regra[1]).toContain('justify-content: center')
      expect(regra[1]).toContain('margin: var(--e-2) 0')
      expect(regra[1]).not.toContain('var(--e-5)')
    })
  }
})
