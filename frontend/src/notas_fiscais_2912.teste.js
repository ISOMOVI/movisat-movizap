/* 29/12/2026 — FIN_4.1 Notas fiscais: só a aba Lista, para consulta, no molde da Lista de OS.
   Dele: "apenas a aba 'lista' para consulta, no padrao das demais"; "mockup aprovado - go". */
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const fonte = (c) => readFileSync(new URL('./' + c, import.meta.url), 'utf8')

describe('FIN_4.1 — Notas fiscais', () => {
  const s = fonte('telas/financeiro/NotasFiscais.vue')
  it('está na rota do Financeiro, com o código da tela', () => {
    const r = fonte('router/index.js')
    expect(r).toMatch(/path: '\/financeiro\/notas-fiscais',\s*name: 'FIN_4\.1',\s*component: \(\) => import\('\.\.\/telas\/financeiro\/NotasFiscais\.vue'\)/)
  })
  it('só consulta: lê a lista, a nota e o XML; não grava nada', () => {
    expect(s).toContain("interno.get('notas/lista'")
    expect(s).toContain("interno.blob('notas/' + encodeURIComponent(n.chave) + '/xml')")
    expect(s).not.toMatch(/interno\.(post|enviar|put|del)/)
  })
  it('nasce como a Lista de OS: datas em hoje, em branco até o primeiro gesto, com filtros avançados', () => {
    expect(s).toContain('const VAZIO = { de: hoje, ate: hoje,')
    expect(s).toContain('const buscou = ref(false)')
    expect(s).toContain('<template v-if="buscou">')
    expect(s).not.toMatch(/onMounted/)
    expect(s).toContain("'Fechar filtros avançados' : 'Filtros avançados'")
  })
  it('tem os quatro recortes, os filtros e os botões do molde', () => {
    for (const r of ["'Todas'", "'Com cliente'", "'Sem cliente'", "'Canceladas'"]) expect(s).toContain(r)
    for (const r of ['Emissão — de', 'Emissão — até', 'Nº da nota', 'CNPJ / CPF', 'Nome / Razão social', 'Competência', 'Série', 'Situação', 'Descrição do serviço', 'Valor — de', 'Valor — até', 'Limpar', 'Colunas', 'Exportar', 'Buscar']) expect(s).toContain(r)
  })
  it('o dinheiro vem em centavos do servidor e a tela só formata', () => {
    expect(s).toContain('const dinheiro = (cent) =>')
    expect(s).not.toMatch(/parseFloat|\* 100/)
  })
})
