// @vitest-environment jsdom
/* ============================================================================
   Os cartões dos Resumos (10/12/2026): Financeiro, Contratual e Cadastro.

   🔵 Dele, 10/12: *"Do financeiro deve ter o faturado mês anterior | Entradas
   (as OS dos termos que geraram acréscimos fixos ou variáveis) e saídas (mesmo
   conceito - somente OS de termos) | Expectativa do próximo mês | // Contratual
   mesmos dados mas ao invés de valores, quantidades totais nos cards por item
   de OS // Cadastro deve medir novos cadastros inseridos, número movizap
   vinculados com tipos e que ainda não tem tipo"*.

   🚨 Escrito ANTES das telas. As respostas têm a FORMA (e os números) medidos
   no FPSL e no MoviZap de produção em 10/12.
   🚨 Sem fonte o cartão mostra "—" (padrão dele), nunca R$ 0,00, e nenhuma
   legenda explica o porquê.
   ============================================================================ */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ fpsl: {}, api: {}, gets: [] }))

function de(mapa, caminho) {
  const k = Object.keys(mapa).sort((a, b) => b.length - a.length).find((x) => caminho.startsWith(x))
  if (k === undefined) return Promise.reject(new Error('sem resposta para ' + caminho))
  return Promise.resolve(JSON.parse(JSON.stringify(mapa[k])))
}

vi.mock('./api/fpsl.js', () => ({
  fpsl: {
    get: (c) => { estado.gets.push(c); return de(estado.fpsl, c) },
    post: () => Promise.resolve({}), put: () => Promise.resolve({}), del: () => Promise.resolve({}),
    baixar: () => Promise.resolve(),
  },
}))
vi.mock('./api/cliente.js', () => ({
  api: { get: (c) => { estado.gets.push(c); return de(estado.api, c) } },
  ErroDeApi: class ErroDeApi extends Error {},
}))
vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: {}, query: {}, params: {} }),
  useRouter: () => ({ push: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

import FinanceiroResumo from './telas/financeiro/FinanceiroResumo.vue'
import ContratualResumo from './telas/contratual/ContratualResumo.vue'
import CadastroResumo from './telas/cadastro/CadastroResumo.vue'

const STUBS = { global: { stubs: { RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } } } }

const CARTOES = {
  anterior: '2026-11', atual: '2026-12',
  faturado: { competencia: '2026-11', total: '141274,55', linhas: 1650 },
  entradas: { competencia: '2026-11', termos: 18, placas: 29, valor: null, por_tipo: [
    { tipo: 'aditivo', rotulo: 'Aditivo ou teste upgrade', termos: 13, placas: 24 },
    { tipo: 'contrato_novo', rotulo: 'Contrato novo ou teste de tecnologia', termos: 2, placas: 2 },
  ] },
  saidas: { competencia: '2026-11', termos: 10, placas: 91, valor: null, por_tipo: [
    { tipo: 'rescisao', rotulo: 'Rescisão', termos: 8, placas: 89 },
    { tipo: 'transferencia_antigo_titular', rotulo: 'Transferência — Antigo titular', termos: 2, placas: 2 },
  ] },
  expectativa: { competencia: '2026-12', fixo: '148969,23', placas: 1719, variavel: '21941,40', os: 2,
                 total: '170910,63' },
}
const SERIE = { serie: [{ competencia: '2026-11', agendado: false, linhas: 1650, total: '141274,55' }] }

beforeEach(() => {
  estado.fpsl = {}
  estado.api = {}
  estado.gets = []
})

const rotulos = (w, sel) => w.findAll(sel).map((c) => c.text())

describe('REC_1.1 — os quatro cartões dele', () => {
  it('faturado do mês anterior, entradas, saídas e expectativa, nessa ordem', async () => {
    estado.fpsl = { 'receita/cartoes': CARTOES, 'receita/serie': SERIE }
    const w = mount(FinanceiroResumo, STUBS)
    await flushPromises()
    expect(estado.gets).toContain('receita/cartoes')
    const cs = w.findAll('.resumo__cartao')
    expect(cs).toHaveLength(4)
    expect(rotulos(w, '.resumo__rotulo')).toEqual(
      ['Faturado · 2026-11', 'Entradas · 2026-11', 'Saídas · 2026-11', 'Expectativa · 2026-12'])
    expect(cs[0].text()).toContain('R$ 141274,55')
    expect(cs[0].text()).toContain('1650 linhas')
    expect(cs[1].find('.resumo__valor').text()).toBe('—')     // a operação não grava valor
    expect(cs[1].text()).toContain('18 termos · 29 placas')
    expect(cs[2].find('.resumo__valor').text()).toBe('—')
    expect(cs[2].text()).toContain('10 termos · 91 placas')
    expect(cs[3].text()).toContain('R$ 170910,63')
    expect(cs[3].text()).toContain('fixo R$ 148969,23 · variável R$ 21941,40')
  })

  it('sem fonte é travessão, nunca R$ 0,00 -- e a ponte que cai não inventa cartão', async () => {
    const vazio = JSON.parse(JSON.stringify(CARTOES))
    vazio.faturado.total = null
    vazio.expectativa.total = null
    vazio.expectativa.variavel = null
    estado.fpsl = { 'receita/cartoes': vazio, 'receita/serie': SERIE }
    const w = mount(FinanceiroResumo, STUBS)
    await flushPromises()
    const cs = w.findAll('.resumo__cartao')
    expect(cs[0].find('.resumo__valor').text()).toBe('—')
    expect(cs[3].find('.resumo__valor').text()).toBe('—')
    expect(w.text()).not.toContain('R$ 0,00')

    estado.fpsl = { 'receita/serie': SERIE }
    const w2 = mount(FinanceiroResumo, STUBS)
    await flushPromises()
    expect(w2.findAll('.resumo__cartao')).toHaveLength(0)
    expect(w2.find('.aviso--erro').exists()).toBe(true)
  })
})

describe('CTR_2.1 — os mesmos cartões, em quantidade, por tipo de OS', () => {
  it('quantidades, sem R$, com cada tipo de OS e o seu total', async () => {
    estado.fpsl = { 'contratos/visao/cartoes': CARTOES }
    const w = mount(ContratualResumo, STUBS)
    await flushPromises()
    expect(estado.gets).toContain('contratos/visao/cartoes')
    const cs = w.findAll('.qtd')
    expect(cs).toHaveLength(4)
    expect(cs.map((c) => c.find('.tile__rot').text())).toEqual(
      ['Faturado · 2026-11', 'Entradas · 2026-11', 'Saídas · 2026-11', 'Expectativa · 2026-12'])
    expect(cs.map((c) => c.find('.tile__val').text())).toEqual(['1650', '18', '10', '1719'])
    for (const c of cs) expect(c.text()).not.toContain('R$')
    expect(cs[1].text()).toContain('Aditivo ou teste upgrade')
    expect(cs[1].text()).toContain('13 termos · 24 placas')
    expect(cs[2].text()).toContain('Rescisão')
    expect(cs[2].text()).toContain('8 termos · 89 placas')
    expect(cs[3].text()).toContain('2 OS')
  })
})

describe('CAD_3.1 — novos cadastros e números do MoviZap', () => {
  const RESUMO = {
    novos: { competencia: '2026-12', desde: '2026-12-10', quantos: 1 },
    empresas: { total: 963, ativas: 963 }, parceiros: { total: 0, ativos: 0 }, interno: { total: 9, ativos: 8 },
  }
  const NUMEROS = { com_tipo: 2343, sem_tipo: 88, por_tipo: [
    { tipo: 'cliente', numeros: 1928 }, { tipo: 'tecnico', numeros: 317 }] }

  it('três medidas novas, sem mexer nos três cartões das telas', async () => {
    estado.fpsl = { 'cadastros/resumo': RESUMO }
    estado.api = { '/api/resumos/cadastro/numeros': NUMEROS }
    const w = mount(CadastroResumo, STUBS)
    await flushPromises()
    expect(estado.gets).toContain('/api/resumos/cadastro/numeros')
    expect(w.findAll('.cadres__cartao')).toHaveLength(3)
    const ms = w.findAll('.cadres__medida')
    expect(ms).toHaveLength(3)
    expect(ms[0].text()).toContain('Novos cadastros')
    expect(ms[0].find('.cadres__valor').text()).toBe('1')
    expect(ms[1].text()).toContain('Números com tipo')
    expect(ms[1].find('.cadres__valor').text()).toBe('2343')
    expect(ms[1].text()).toContain('Cliente 1928')
    expect(ms[1].text()).toContain('Técnico 317')
    expect(ms[2].text()).toContain('Números sem tipo')
    expect(ms[2].find('.cadres__valor').text()).toBe('88')
  })

  it('sem a medida, travessão; sem explicação', async () => {
    estado.fpsl = { 'cadastros/resumo': { ...RESUMO, novos: undefined } }
    const w = mount(CadastroResumo, STUBS)
    await flushPromises()
    const ms = w.findAll('.cadres__medida')
    expect(ms).toHaveLength(3)
    expect(ms.map((m) => m.find('.cadres__valor').text())).toEqual(['—', '—', '—'])
    expect(w.findAll('.cadres__cartao')).toHaveLength(3)
  })
})
