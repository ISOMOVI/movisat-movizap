// @vitest-environment jsdom
/* 🆕 09/12 (noite) — a planilha é a lei: a tela "Gerar" mostra o bloco do que
   a planilha cobra e o contrato não sustenta, antes do "Fechar competência".
   🚨 Escrito ANTES do código (M17.1). */
import { describe, it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const fonte = readFileSync(resolve(__dirname, 'telas/financeiro/GerarContasAReceber.vue'), 'utf-8')

describe('Gerar: bloco "só na planilha"', () => {
  it('aparece com linhas, valor, clientes e motivos, ANTES do rodapé do Fechar', () => {
    const bloco = fonte.indexOf('class="cartao ger__planilha"')
    const rodape = fonte.indexOf('class="cartao ger__rodape"')
    expect(bloco).toBeGreaterThan(0)
    expect(bloco).toBeLessThan(rodape)
    for (const campo of ['so_na_planilha.linhas', 'so_na_planilha.valor',
      'so_na_planilha.clientes', 'so_na_planilha.por_motivo']) expect(fonte, campo).toContain(campo)
    expect(fonte).toMatch(/^\.ger__planilha \{/m)
  })
})
