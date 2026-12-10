/* ============================================================================
   🆕 09/12 (noite) — E-mail: categorias do Gmail na Entrada, importante e spam
   (levantamento `email_gmail_091226.md`, E3, sem decisão pendente).
   🚨 Escrito ANTES do código (M17.1).
   ============================================================================ */
import { describe, it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const fonte = readFileSync(resolve(__dirname, 'telas/Email.vue'), 'utf-8')

describe('categorias, importante e spam', () => {
  it('as cinco categorias do Gmail viram abas da Entrada', () => {
    for (const id of ['CATEGORY_PERSONAL', 'CATEGORY_PROMOTIONS', 'CATEGORY_SOCIAL',
      'CATEGORY_UPDATES', 'CATEGORY_FORUMS']) expect(fonte, id).toContain(`'${id}'`)
    expect(fonte).toMatch(/class="email__categorias"/)
    expect(fonte).toMatch(/caixaAtual\.value === 'entrada'/)
  })
  it('importante e spam pela rota de marcadores; spam sai da Entrada e tem Desfazer', () => {
    expect(fonte).toContain("marcarVarias(['IMPORTANT'], [])")
    expect(fonte).toContain("marcarVarias([], ['IMPORTANT'])")
    expect(fonte).toContain("marcarVarias(['SPAM'], ['INBOX'])")
    expect(fonte).toContain("{ poe: ['INBOX'], tira: ['SPAM'] }")
    expect(fonte).toContain('/api/email/mensagens/${id}/marcadores')
  })
})
