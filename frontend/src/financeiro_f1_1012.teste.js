// @vitest-environment jsdom
/* ============================================================================
   F1 (10/12/2026): a revisão do Financeiro pedida por ele -- Contas a Receber
   (sem o bloco de totais, "Ativos", "Ocultar inativos", busca pelo fantasia,
   divergência dita na linha, Voltar do termo) e Gerar (sem avisos de
   bastidor nem comentários de totais, seleção unitária e "todos", Fechar que
   funciona sem vencimento escolhido pedindo o vencimento, Voltar), e a grade
   que não deixa mais o documento rolar além do <main>.
   🚨 Escrito ANTES do conserto: contra as telas de 09/12, todo caso falha.
   ============================================================================ */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const estado = vi.hoisted(() => ({
  respostas: [], gets: [], posts: [],
  sessao: { usuario: { nome: 'Iago', owner: true }, telas: [] },
}))

function responder(caminho) {
  for (const [prefixo, valor] of estado.respostas) {
    if (caminho.startsWith(prefixo)) {
      return Promise.resolve(typeof valor === 'function' ? valor(caminho) : JSON.parse(JSON.stringify(valor)))
    }
  }
  return Promise.reject(new Error('sem resposta de teste para ' + caminho))
}

vi.mock('./api/fpsl.js', () => ({
  fpsl: {
    get: (c) => { estado.gets.push(c); return responder(c) },
    post: (c, corpo) => { estado.posts.push({ c, corpo }); return responder('POST ' + c) },
    put: (c) => responder('PUT ' + c),
    del: (c) => responder('DEL ' + c),
    baixar: () => Promise.resolve(),
  },
}))
vi.mock('./estado/sessao.js', () => ({ sessao: estado.sessao }))
vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: {}, query: {}, params: {} }),
  useRouter: () => ({ push: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

import ContasAReceber from './telas/financeiro/ContasAReceber.vue'
import GerarContasAReceber from './telas/financeiro/GerarContasAReceber.vue'

const STUBS = { global: { stubs: { RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } } } }
const espera = (ms) => new Promise((r) => setTimeout(r, ms))

function botao(w, texto) {
  const b = w.findAll('button').find((x) => x.text().trim().includes(texto))
  if (!b) throw new Error('botão não achado: ' + texto)
  return b
}

beforeEach(() => {
  estado.respostas = []; estado.gets = []; estado.posts = []
  window.confirm = vi.fn(() => true)
})

// ── CAR_1.1 ────────────────────────────────────────────────────────────────
const DIV = '27 placa(s) sustentadas na CTR com termo sem assinatura'
const CLIENTES = { competencia: '2026-12', contratos: [
  { termo_id: 1742, cnpj: '16099194000326', nome: 'ELETRODATA ENGENHARIA LTDA', fantasia: 'ELETRODATA ENGENHARIA  - RJ',
    numero: '246', empresa: 'MOVISAT', situacao: 'INATIVO', placas_ativas: 27, placas_sem_valor: 27,
    valor_mensal_total: null, divergencia: DIV },
  { termo_id: 1750, cnpj: '16099194000326', nome: 'ELETRODATA ENGENHARIA LTDA', fantasia: 'ELETRODATA ENGENHARIA  - RJ',
    numero: '735', empresa: 'MOVISAT', situacao: 'ATIVO', placas_ativas: 2, placas_sem_valor: 2,
    valor_mensal_total: null, divergencia: null },
  { termo_id: 2259, cnpj: '23076958000161', nome: 'HORSE LOCADORA LTDA', fantasia: 'Cavalo Rent',
    numero: '765', empresa: 'MOVISAT', situacao: 'ATIVO', placas_ativas: 5, placas_sem_valor: 0,
    valor_mensal_total: '500,50', divergencia: null },
] }
const TERMO = { competencia: '2026-12', termo_id: 1742, cnpj: '16099194000326', porque_sem_linhas: null,
  contrato: { cliente: { cnpj: '16099194000326', nome: 'ELETRODATA ENGENHARIA LTDA' }, termo_id: 1742, numero: '246',
              situacao: 'INATIVO', motivo: 'termo não assinado', assinado: false, placas: 27, com_valor: 0, sem_valor: 27,
              divergencia: DIV, linhas: [] },
  historico_preco: [] }

function respostasCar() {
  return [
    ['car/prefatura', { totais: { total: '1,00', placas: 1, com_valor: 1, cobertura: 1 }, faturado: { lido: false } }],
    ['car/clientes', CLIENTES],
    ['car/fila-sem-valor', { competencia: '2026-12', fila: [] }],
    ['car/faturado/interruptor', { ativa: false, botao: { pode: true }, espelho: {} }],
    ['car/cliente/', { totais: { contratos: 2, placas: 29, total: '0,00' } }],
    ['car/termo/1742', TERMO],
    ['car/inventario/', { cnpj: '16099194000326', placas: [], ficha: [], falhas: [], contrato_ativas: 29, ativas_sem_valor: [] }],
  ]
}

describe('F1 — Contas a Receber (10/12)', () => {
  it('🔵 ponto 2: sem o bloco "Mensalidade do contrato · Cobrado no Harmonit · Recebido · Em aberto"', async () => {
    estado.respostas = respostasCar()
    const w = mount(ContasAReceber, STUBS)
    await flushPromises()
    for (const t of ['Mensalidade do contrato', 'Cobrado no Harmonit', 'Em aberto', 'em uso sem cobrança']) {
      expect(w.text(), t).not.toContain(t)
    }
    expect(estado.gets.some((c) => c.startsWith('car/prefatura'))).toBe(false)
  })

  it('🔵 ponto 3: coluna "Ativos", abre só com os ativos e a flag "Ocultar inativos" recarrega tudo', async () => {
    estado.respostas = respostasCar()
    const w = mount(ContasAReceber, STUBS)
    await flushPromises()
    const cab = w.findAll('thead th').map((th) => th.text())
    expect(cab).toContain('Ativos')
    expect(cab).not.toContain('Placas ativas')
    const flag = w.find('input[name="ocultarInativos"]')
    expect(flag.exists()).toBe(true)
    expect(flag.element.checked).toBe(true)
    // a flag mora no cabeçalho, logo depois de "Valor mensal"
    const ths = w.findAll('thead th')
    const iValor = ths.findIndex((th) => th.text() === 'Valor mensal')
    expect(ths[iValor + 1].find('input[name="ocultarInativos"]').exists()).toBe(true)
    expect(estado.gets.find((c) => c.startsWith('car/clientes'))).toContain('situacao=ATIVO')
    estado.gets = []
    await flag.setValue(false)
    await flushPromises()
    const pedido = estado.gets.find((c) => c.startsWith('car/clientes'))
    expect(pedido).toBeTruthy()
    expect(pedido).not.toContain('situacao=')
  })

  it('🔵 ponto 6: a busca da tela acha pelo NOME FANTASIA', async () => {
    estado.respostas = respostasCar()
    const w = mount(ContasAReceber, STUBS)
    await flushPromises()
    await w.find('.grade-fin__busca input').setValue('cavalo rent')
    await espera(200)
    await flushPromises()
    const corpo = w.find('.grade-fin tbody').text()
    expect(corpo).toContain('HORSE LOCADORA LTDA')
    expect(corpo).not.toContain('ELETRODATA')
  })

  it('🔵 termos do cliente: a linha diz QUAIS são as divergências', async () => {
    estado.respostas = respostasCar()
    const w = mount(ContasAReceber, STUBS)
    await flushPromises()
    await botao(w, 'Abrir').trigger('click')
    await flushPromises()
    // 10/12 (C1, mockup 2 aprovado): a aba "Contratos" passou a se chamar "Termos"
    await botao(w.find('.gaveta-fin'), 'Termos').trigger('click')
    await flushPromises()
    const linha = w.findAll('.gaveta-fin tbody tr').find((tr) => tr.text().includes('246'))
    expect(linha.text()).toContain(DIV)
    expect(linha.text()).not.toMatch(/·\s*divergência\s*$/)
  })

  it('🔵 ponto 9: o termo aberto da ficha tem "Voltar", que devolve a ficha na aba Termos', async () => {
    estado.respostas = respostasCar()
    const w = mount(ContasAReceber, STUBS)
    await flushPromises()
    await botao(w, 'Abrir').trigger('click')
    await flushPromises()
    await botao(w.find('.gaveta-fin'), 'Termos').trigger('click')
    await flushPromises()
    const linha = w.findAll('.gaveta-fin tbody tr').find((tr) => tr.text().includes('246'))
    // 10/12 (C1, mockup 2): "Abrir" mostra o termo na própria aba; as ações
    // de preço ficam em "Preço e ações"
    await botao(linha, 'Abrir').trigger('click')
    await flushPromises()
    await botao(w.find('.car__termo-detalhe'), 'Preço e ações').trigger('click')
    await flushPromises()
    expect(w.find('.gaveta-fin__titulo').text()).toBe('Termo 246')
    await botao(w.find('.gaveta-fin'), 'Voltar').trigger('click')
    await flushPromises()
    expect(w.find('.gaveta-fin__titulo').text()).toBe('ELETRODATA ENGENHARIA LTDA')
    expect(w.find('.gaveta-fin__aba--ativa').text()).toBe('Termos')
  })
})

// ── CAR_1.2 ────────────────────────────────────────────────────────────────
function lote(vencimento) {
  const docs = [
    { cnpj: '1', nome: 'ALFA', fixo: '100,00', variavel: null, total: '100,00', total_centavos: 10000,
      fixo_linhas: [{ termo_id: 11, numero: '8771', placas: 2, em_uso: 2, valor: '100,00', assinado: true }],
      variavel_linhas: [], pendencias: [], situacao: 'sem pendência', geravel: true },
    { cnpj: '2', nome: 'BETA', fixo: '50,00', variavel: '20,00', total: '70,00', total_centavos: 7000,
      fixo_linhas: [], variavel_linhas: [], pendencias: ['conferir amarração'], situacao: 'conferir amarração', geravel: true },
    { cnpj: '3', nome: 'GAMA', fixo: null, variavel: null, total: null, total_centavos: null,
      fixo_linhas: [], variavel_linhas: [], pendencias: ['sem preço'], situacao: 'sem preço', geravel: false },
  ]
  const lanc = [
    { cnpj: '1', cliente: 'ALFA', descricao: 'l1', centro_custo: 'Mensalidades', categoria: 'Boleto', vencimento, valor: '100,00' },
    { cnpj: '2', cliente: 'BETA', descricao: 'l2', centro_custo: 'Mensalidades', categoria: 'Boleto', vencimento, valor: '70,00' },
  ]
  return {
    competencia: '2026-11', competencia_extenso: 'novembro de 2026', vencimento,
    documentos: docs, lancamentos: lanc, fora: [],
    totais: { a_gerar: 2, lancamentos: 2, fixo: '150,00', variavel: '20,00', total: '170,00',
              cobrado_hoje: '139138,32', com_achado: 1, sem_preco: 268 },
    limites: { harmonit_continua_faturando: true }, weso: { lido: true, idade_h: 10.1 },
    faturado: { lido: true, lido_em: '2026-10-30T12:17:38+00:00' },
    variavel: { totais: { os_a_gerar: 1 } }, prefatura_totais: { clientes: 478 },
  }
}
const TERMO_GER = { competencia: '2026-11', termo_id: 11, cnpj: '1',
  contrato: { cliente: { cnpj: '1', nome: 'ALFA' }, numero: '8771', placas: 2, em_uso: 2, contratadas_sem_uso: 0,
              situacao: 'ATIVO', linhas: [] } }

describe('F1 — Gerar Contas a Receber (10/12)', () => {
  it('🔵 ponto 7: sem avisos de bastidor e sem comentários de totais', async () => {
    estado.respostas = [['car/gerar/fechamentos', { fechamentos: [] }], ['car/gerar?', lote(null)]]
    const w = mount(GerarContasAReceber, STUBS)
    await flushPromises()
    for (const t of ['não emite boleto', 'não escreve no Harmonit', 'WESO de', 'espelho lido', 'Harmonit ainda fatura',
      'NÃO emite', 'Total a gerar', 'Cobrado hoje no Harmonit', 'Exigem conferência', 'Fixo de contrato',
      'Variável de OS', 'linha(s) de lançamento', 'sem vencimento']) {
      expect(w.text(), t).not.toContain(t)
    }
    expect(w.find('.ger__rodape').text()).toContain('2 selecionados')
  })

  it('🔵 ponto 7: seleção UNITÁRIA na linha e "todos" no cabeçalho', async () => {
    estado.respostas = [['car/gerar/fechamentos', { fechamentos: [] }], ['car/gerar?', lote(null)]]
    const w = mount(GerarContasAReceber, STUBS)
    await flushPromises()
    const grade = w.find('[data-grade="documentos"]')
    const caixas = grade.findAll('tbody input[name="marcar"]')
    expect(caixas).toHaveLength(2)                    // GAMA não é gerável: sem caixa
    await caixas[0].setValue(false)
    expect(w.find('.ger__rodape').text()).toContain('1 selecionados')
    const todos = grade.find('thead input[name="marcarTodos"]')
    expect(todos.element.checked).toBe(false)
    await todos.setValue(true)
    expect(w.find('.ger__rodape').text()).toContain('2 selecionados')
    await todos.setValue(false)
    expect(w.find('.ger__rodape').text()).toContain('0 selecionados')
  })

  it('🚨 ponto 7: "Fechar competência" não fica morto sem vencimento — pede o vencimento', async () => {
    estado.respostas = [['car/gerar/fechamentos', { fechamentos: [] }], ['car/gerar?', lote(null)],
                        ['POST car/gerar/fechar', { totais: { lancamentos: 2, total: '170,00' }, assinatura: 'abcdef1234567890' }]]
    const w = mount(GerarContasAReceber, STUBS)
    await flushPromises()
    const fechar = botao(w, 'Fechar competência')
    expect(fechar.attributes('disabled')).toBeUndefined()
    await fechar.trigger('click')
    await flushPromises()
    expect(estado.posts).toHaveLength(0)
    expect(w.text()).toContain('Escolha o vencimento')
    await w.find('input[name="vencimento"]').setValue('2026-12-15')
    await botao(w, 'Fechar competência').trigger('click')
    await flushPromises()
    const p = estado.posts.find((x) => x.c === 'car/gerar/fechar')
    expect(p.corpo.vencimento).toBe('2026-12-15')
    expect(window.confirm.mock.calls[0][0]).not.toMatch(/boleto|Harmonit/)
    expect(w.text()).toContain('Competência fechada')
  })

  /* ⚠️ 10/12 (C2, mockup 3): "Abrir" passou a levar ao CLIENTE ABERTO (a gaveta
     do documento saiu). O ponto 9 continua: o contrato aberto dali tem "Voltar",
     que devolve o cliente. */
  it('🔵 ponto 9: contrato aberto do cliente tem "Voltar" para o cliente', async () => {
    const CLI = { competencia: '2026-11', cnpj: '1', nome: 'ALFA', modo: 'junto', servicos: [], lancamentos: [],
      mensalidade: [{ chave: 'm:11:AAA1A11', placa: 'AAA1A11', termo_id: 11, contrato: '8771', item: 'Mensalidade',
                      periodo: '2026-11', valor: '100,00', valor_centavos: 10000, faturavel: true, faturar: true }] }
    estado.respostas = [['car/gerar/fechamentos', { fechamentos: [] }], ['car/gerar?', lote(null)],
                        ['car/gerar-1012/cliente', CLI], ['car/termo/11', TERMO_GER]]
    const w = mount(GerarContasAReceber, STUBS)
    await flushPromises()
    await botao(w.find('[data-grade="documentos"]'), 'Abrir').trigger('click')
    await flushPromises()
    await botao(w.find('[data-lado="mensalidade"]'), '8771').trigger('click')
    await flushPromises()
    expect(w.find('.gaveta-fin__titulo').text()).toBe('Contrato 8771')
    await botao(w.find('.gaveta-fin'), 'Voltar').trigger('click')
    await flushPromises()
    expect(w.find('.gcli__nome').text()).toBe('ALFA')
  })
})

// ── a grade e a gaveta (CSS que o jsdom não desenha: lido na fonte) ─────────
describe('F1 — grade e gaveta', () => {
  const fonte = (f) => readFileSync(resolve(__dirname, 'telas/financeiro/' + f), 'utf-8')
  it('🚨 ponto 9: a grade é pai posicionado (os .so-leitor não esticam o documento)', () => {
    expect(fonte('GradeFin.vue')).toMatch(/^\.grade-fin \{[^}]*position:\s*relative/m)
  })
  it('🚨 a aba ativa e o link do Gerar não usam --acento-texto (branco sobre fundo claro)', () => {
    expect(fonte('GavetaFin.vue')).not.toMatch(/\.gaveta-fin__aba--ativa[^}]*color:\s*var\(--acento-texto\)/)
    expect(fonte('GerarContasAReceber.vue')).not.toMatch(/\.ger__link \{[^}]*color:\s*var\(--acento-texto\)/)
  })
})
