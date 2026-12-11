// @vitest-environment jsdom
/* ============================================================================
   C1 (10/12/2026): o CLIENTE do Financeiro -- mockups 1 e 2 aprovados por ele
   (*"mockups aprovados ... é para hoje"*). Aba Competência (o resumo numa
   linha, a grade das placas com "cobrar" por placa, contrato, placa, ocultar
   inativos, 10/25/50/100/Todos) e aba Termos (tipo, par MOVISAT/INSTITUTO, o
   termo aberto na própria aba com "Voltar aos termos").
   🚨 Escrito ANTES da tela: contra a ficha de 10/12 (F1), todo caso falha.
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

const STUBS = { global: { stubs: { RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } } } }
const CNPJ = '07098192000160'

function botao(w, texto) {
  const b = w.findAll('button').find((x) => x.text().trim().includes(texto))
  if (!b) throw new Error('botão não achado: ' + texto)
  return b
}

const CLIENTES = { competencia: '2026-11', contratos: [
  { termo_id: 3034, cnpj: CNPJ, nome: 'MOTO HELP ENTREGAS RAPIDAS LTDA', numero: '8711', empresa: 'MOVISAT',
    situacao: 'ATIVO', placas_ativas: 54, placas_sem_valor: 0, valor_mensal_total: '5208,50', divergencia: null },
] }

function linha(i, extra = {}) {
  return { origem: 'planilha', id: i, numero: '8711', placa_chave: 'AAA' + i, item: String(i),
    placa: 'AAA ' + i, termo: '8711', termo_id: 3034, situacao: 'Ativa', tom: 'ok', entrou: '2026-04',
    saiu: null, valor: '79,90', valor_centavos: 7990, padrao: true, cobrar: true, marcacao: null,
    fonte: 'planilha', dentro: true, ...extra }
}
const PLACAS = [
  linha(1, { placa: 'BYL 2170', placa_chave: 'BYL2170', item: '74' }),
  ...Array.from({ length: 10 }, (_, i) => linha(i + 2)),
  linha(20, { placa: 'ZZZ 0A00', situacao: 'Encerrada', tom: 'neutro', saiu: '2026-11', valor: null,
    valor_centavos: null, padrao: false, cobrar: false, dentro: false }),
  linha(21, { origem: 'contrato', numero: '', item: '', placa: 'QQQ1A11', placa_chave: 'QQQ1A11', termo: '692',
    termo_id: 3032, situacao: 'Rescindida', tom: 'neutro', saiu: 'termo 8810', valor: null,
    valor_centavos: null, padrao: false, cobrar: false, fonte: 'contrato', dentro: false }),
]
const COMPETENCIA = { cnpj: CNPJ, nome: 'MOTO HELP ENTREGAS RAPIDAS LTDA', competencia: '2026-11',
  resumo: { saldo_liquido: 54, entraram: 2, sairam: 7, com_cobrar: 11, com_cobrar_sem_valor: 0,
    valor: '878,90', valor_centavos: 87890 },
  contratos: ['692', '8711'], placas: PLACAS, marcacao_disponivel: true }
const TERMOS = { cnpj: CNPJ, nome: 'MOTO HELP', termos: [
  { termo_id: 3034, numero: '8711', empresa: 'MOVISAT', tipo: 'Contrato', situacao: 'ATIVO',
    divergencia: null, placas: 54, par_de: null, par_numero: null },
  { termo_id: 3090, numero: '246', empresa: 'INSTITUTO', tipo: 'Contrato', situacao: 'INATIVO',
    divergencia: null, placas: 0, par_de: 3089, par_numero: '246' },
  { termo_id: 3037, numero: '8810', empresa: 'MOVISAT', tipo: 'Rescisão', situacao: 'INATIVO',
    divergencia: '2 placa(s) sustentadas na CTR com termo sem assinatura', placas: 0, par_de: null, par_numero: null },
] }
const TERMO = { termo_id: 3034, numero: '8711', empresa: 'MOVISAT', tipo: 'Contrato', competencia: '2026-11',
  entraram: 68, sairam: 14, sairam_por: ['8720', '8810'], saldo: 54, valor: '4314,60',
  placas: [{ ...PLACAS[0], saiu_termo: null }, { ...PLACAS[12], saiu_termo: '8810' }] }
const TERMO_PRECO = { competencia: '2026-11', termo_id: 3034, cnpj: CNPJ, porque_sem_linhas: null,
  contrato: { cliente: { cnpj: CNPJ, nome: 'MOTO HELP' }, termo_id: 3034, numero: '8711', situacao: 'ATIVO',
    assinado: false, placas: 54, com_valor: 54, sem_valor: 0, divergencia: null, linhas: [] },
  historico_preco: [] }

function respostas() {
  return [
    ['car/clientes', CLIENTES],
    ['car/fila-sem-valor', { fila: [] }],
    ['car/faturado/interruptor', { ativa: false, botao: { pode: true }, espelho: {} }],
    [`car/cliente-1012/${CNPJ}/termos/3034`, TERMO],
    [`car/cliente-1012/${CNPJ}/termos`, TERMOS],
    [`car/cliente-1012/${CNPJ}`, COMPETENCIA],
    [`POST car/cliente-1012/${CNPJ}/cobrar`, () => ({ gravou: true,
      linha: { ...PLACAS[0], cobrar: false, marcacao: { cobrar: false, por: 'Erika', em: '2026-12-10T15:00:00+00:00', a_partir: '2026-11' } },
      resumo: { ...COMPETENCIA.resumo, com_cobrar: 10, valor: '799,00' } })],
    ['car/termo/3034', TERMO_PRECO],
    ['car/cliente/', { totais: {} }],
  ]
}

async function abrirFicha() {
  const w = mount(ContasAReceber, STUBS)
  await flushPromises()
  await botao(w, 'Abrir').trigger('click')
  await flushPromises()
  return w
}

beforeEach(() => {
  estado.respostas = respostas()
  estado.gets = []; estado.posts = []
})

describe('C1 — a aba Competência do cliente (mockup 1)', () => {
  it('a ficha abre na aba Competência e lê a competência do cliente', async () => {
    const w = await abrirFicha()
    const abas = w.findAll('.gaveta-fin__aba').map((a) => a.text())
    expect(abas).toEqual(['Competência', 'Termos', 'Inventário', 'Resumo'])
    expect(w.find('.gaveta-fin__aba--ativa').text()).toBe('Competência')
    expect(estado.gets.some((g) => g.startsWith(`car/cliente-1012/${CNPJ}?competencia=`))).toBe(true)
  })

  it('o resumo numa linha: saldo líquido, entraram, saíram, com "cobrar" e valor', async () => {
    const w = await abrirFicha()
    const r = w.find('.car__c1-resumo')
    expect(r.exists()).toBe(true)
    const cab = r.findAll('th').map((x) => x.text())
    expect(cab[0]).toContain('Saldo líquido')
    const cel = r.findAll('td').map((x) => x.text())
    expect(cel[0]).toBe('54')
    expect(cel[1]).toBe('+2')
    expect(cel[2]).toBe('−7')
    expect(cel[3]).toBe('11')
    expect(cel[4]).toContain('878,90')
  })

  it('a grade: 10 por página, inativas ocultas, e "Todos" mostra tudo', async () => {
    const w = await abrirFicha()
    const grade = () => w.find('[data-grade="placas-c1"]')
    expect(grade().findAll('tbody tr')).toHaveLength(10)
    expect(w.find('.car__c1-paginas').text()).toContain('1–10 de 11 placas')
    expect(grade().text()).not.toContain('ZZZ 0A00')
    await w.find('input[name="c1OcultarInativas"]').setValue(false)
    await botao(w.find('.car__c1-paginas'), 'Todos').trigger('click')
    expect(grade().findAll('tbody tr')).toHaveLength(13)
    expect(grade().text()).toContain('ZZZ 0A00')
    expect(grade().text()).toContain('termo 8810')
  })

  it('filtra por contrato e por placa', async () => {
    const w = await abrirFicha()
    await w.find('input[name="c1OcultarInativas"]').setValue(false)
    await w.find('select[name="c1Contrato"]').setValue('692')
    const grade = w.find('[data-grade="placas-c1"]')
    expect(grade.findAll('tbody tr')).toHaveLength(1)
    expect(grade.text()).toContain('QQQ1A11')
    await w.find('select[name="c1Contrato"]').setValue('')
    await w.find('input[name="c1Placa"]').setValue('byl')
    expect(w.find('[data-grade="placas-c1"]').findAll('tbody tr')).toHaveLength(1)
  })

  it('"cobrar" por placa grava pela ponte e a linha diz quem e quando', async () => {
    const w = await abrirFicha()
    const tr = w.findAll('[data-grade="placas-c1"] tbody tr').find((x) => x.text().includes('BYL 2170'))
    expect(tr.text()).toContain('ligado · planilha')
    await tr.find('input[type="checkbox"]').setValue(false)
    await flushPromises()
    expect(estado.posts).toHaveLength(1)
    expect(estado.posts[0].c).toBe(`car/cliente-1012/${CNPJ}/cobrar`)
    expect(estado.posts[0].corpo).toMatchObject({ numero: '8711', placa_chave: 'BYL2170', item: '74', cobrar: false })
    expect(estado.posts[0].corpo.competencia).toMatch(/^\d{4}-\d{2}$/)
    const depois = w.findAll('[data-grade="placas-c1"] tbody tr').find((x) => x.text().includes('BYL 2170'))
    expect(depois.text()).toContain('desligado · Erika')
    expect(w.find('.car__c1-resumo').findAll('td').map((x) => x.text())[3]).toBe('10')
  })

  it('a ficha não comenta o dado', async () => {
    const w = await abrirFicha()
    for (const t of ['não sabemos', 'Espelho do ERP', 'Sincronizado em', 'rotina']) {
      expect(w.find('.gaveta-fin').text().toLowerCase()).not.toContain(t.toLowerCase())
    }
  })
})

describe('C1 — a aba Termos do cliente (mockup 2)', () => {
  it('lista com tipo, situação, placas, divergência e o par contado uma vez', async () => {
    const w = await abrirFicha()
    await botao(w.find('.gaveta-fin'), 'Termos').trigger('click')
    await flushPromises()
    const cab = w.findAll('[data-grade="termos-c1"] thead th').map((x) => x.text())
    expect(cab).toEqual(['Termo', 'Empresa', 'Tipo', 'Situação', 'Placas', 'Divergência', ''])
    const t = w.find('[data-grade="termos-c1"]').text()
    expect(t).toContain('Rescisão')
    expect(t).toContain('Par do 246 MOVISAT: as mesmas placas, contadas uma vez')
    expect(t).toContain('2 placa(s) sustentadas na CTR com termo sem assinatura')
  })

  it('"Abrir" mostra o termo na própria aba; "Voltar aos termos" volta; "Preço e ações" abre o contrato', async () => {
    const w = await abrirFicha()
    await botao(w.find('.gaveta-fin'), 'Termos').trigger('click')
    await flushPromises()
    const tr = w.findAll('[data-grade="termos-c1"] tbody tr').find((x) => x.text().includes('8711'))
    await botao(tr, 'Abrir').trigger('click')
    await flushPromises()
    const det = w.find('.car__termo-detalhe')
    expect(det.exists()).toBe(true)
    expect(det.text()).toContain('Termo 8711 · MOVISAT · Contrato')
    const nums = det.find('.car__c1-resumo').findAll('td').map((x) => x.text())
    expect(nums[0]).toBe('68')
    expect(nums[1]).toContain('14')
    expect(nums[1]).toContain('8720 e 8810')
    expect(nums[2]).toBe('54')
    expect(det.text()).toContain('8810')
    await botao(det, 'Voltar aos termos').trigger('click')
    expect(w.find('.car__termo-detalhe').exists()).toBe(false)
    const tr2 = w.findAll('[data-grade="termos-c1"] tbody tr').find((x) => x.text().includes('8711'))
    await botao(tr2, 'Abrir').trigger('click')
    await flushPromises()
    await botao(w.find('.car__termo-detalhe'), 'Preço e ações').trigger('click')
    await flushPromises()
    expect(w.find('.gaveta-fin__titulo').text()).toBe('Termo 8711')
    await botao(w.find('.gaveta-fin'), 'Voltar').trigger('click')
    await flushPromises()
    expect(w.find('.gaveta-fin__aba--ativa').text()).toBe('Termos')
    expect(w.find('.car__termo-detalhe').exists()).toBe(true)
  })

  it('cada classe nova tem regra no CSS da tela, e nenhuma letra branca fora do azul', () => {
    const fonte = readFileSync(resolve(__dirname, 'telas/financeiro/ContasAReceber.vue'), 'utf8')
    const css = fonte.split('<style')[1]
    for (const cls of ['car__c1-resumo', 'car__c1-paginas', 'car__c1-controles', 'car__termo-detalhe',
      'car__termo-topo', 'car__c1-mais', 'car__c1-menos', 'car__c1-flag', 'car__termo-aberto']) {
      expect(css, cls).toContain('.' + cls)
    }
    expect(css).not.toMatch(/color:\s*var\(--acento-texto\)/)
  })
})
