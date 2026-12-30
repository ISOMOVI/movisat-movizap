/* 29/12/2026 — Checklist interno: a aba Lista (respostas internas + histórico do DataScope) e os checklists do
   DataScope dentro da OS. Dele: "o checklist interno precisa de uma aba 'lista' como a de OS, adaptado da aba
   'Respostas'", com o cabeçalho padrão; mockup aprovado em 29/12 ("esta otimo - pode seguir com isso"). */
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const fonte = (c) => readFileSync(new URL('./' + c, import.meta.url), 'utf8')

describe('Checklist interno — aba Lista', () => {
  const s = fonte('telas/operacional/ChecklistInterno.vue')
  it('a Lista é a primeira aba e a que abre', () => {
    const abas = [...s.matchAll(/@click="trocar\('(\w+)'\)">([^<]+)<\/button>/g)].filter((m) => m[2] !== 'Novo checklist').map((m) => m[2])
    expect(abas).toEqual(['Lista', 'Respostas', 'Checklist técnico', 'Perguntas'])
    expect(s).toContain("const aba = ref('lista')")
  })
  it('lê a lista única e o detalhe do DataScope pelo FPSL interno, e não grava nada no DataScope', () => {
    expect(s).toContain("interno.get('checklist/lista'")
    expect(s).toContain("interno.get('checklist/datascope/' + x.id)")
    expect(s).not.toMatch(/interno\.(post|enviar)\([^)]*datascope/)
  })
  it('tem os cinco recortes, os filtros da Lista de OS e o cabeçalho com a ação à direita', () => {
    for (const r of ["'Todos'", "'Com OS'", "'Sem OS'", "'Interno'", "'DataScope'"]) expect(s).toContain(r)
    for (const r of ['Enviado — de', 'Enviado — até', 'Nº da OS', 'Placa', 'Nome / Razão social', 'Técnico', 'Limpar', 'Colunas', 'Exportar', 'Buscar']) expect(s).toContain(r)
    expect(s).toMatch(/class="linha"><button[^>]*botao--primario[^>]*>Novo checklist/)
    expect(s).toContain('<style scoped src="./os.css"></style>')
  })
  it('nasce como a Lista de OS: datas em hoje, em branco até o primeiro gesto, e com os filtros avançados', () => {
    expect(s).toContain('const FL_VAZIO = { de: hojeLocal, ate: hojeLocal,')
    expect(s).toContain('const buscouLista = ref(false)')
    expect(s).toMatch(/onMounted[\s\S]*\} else dominiosDaLista\(\)/)
    expect(s).toContain('<template v-if="buscouLista">')
    expect(s).toContain("'Fechar filtros avançados' : 'Filtros avançados'")
  })
})

describe('A OS — seção Checklist interno com o DataScope', () => {
  const s = fonte('telas/operacional/OsFicha.vue')
  it('a seção se chama Checklist interno e mostra os checklists do DataScope daquela OS, só para consulta', () => {
    expect(s).toContain('<span class="os__sec-nome">Checklist interno</span>')
    expect(s).toContain('v-for="d in ficha.checklists_datascope || []"')
    expect(s).toContain('<span class="os__selo os__selo--azul">DataScope</span>')
    const artigo = s.slice(s.indexOf('v-for="d in ficha.checklists_datascope'), s.indexOf('Nenhuma resposta recebida para esta OS'))
    expect(artigo).not.toMatch(/Aprovar|Devolver/)
    expect(artigo).toContain('v-if="d.tem_pdf"'); expect(s).toContain("interno.blob('checklist/datascope/' + d.id + '/pdf')")
  })
})
