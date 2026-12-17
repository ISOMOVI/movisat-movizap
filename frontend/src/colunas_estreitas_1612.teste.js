/*
 * @vitest-environment jsdom
 *
 * COLUNA SEM CARD É FAIXA ESTREITA — EM TODO PAINEL DE COLUNAS (16/12/2026).
 *
 * 🔵 Dele, 16/12: *"A melhoria de deixar as colunas 'fechadas' em caso de card zerado, ficou
 * boa, aplique em todas e incorpore no padrão das abas, caso tenhamos novas etapas."*
 *
 * Duas travas:
 *  1. DE PADRÃO: toda tela de `telas/` que desenha um quadro de colunas (`v-for="(coluna, indice) in`)
 *     tem a faixa estreita (a regra `estreita`, a classe e o estilo). Tela nova de painel
 *     que nascer sem isso reprova aqui, sem ninguém precisar lembrar.
 *  2. DE COMPORTAMENTO, na tela que não tinha (Serviço dos técnicos): coluna sem card
 *     nasce estreita, a primeira coluna nunca, e o clique no título alarga e estreita.
 */
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const PASTA = join(process.cwd(), 'src', 'telas')
const telasDePainel = readdirSync(PASTA)
  .filter((n) => n.endsWith('.vue'))
  .filter((n) => /v-for="\(coluna, indice\) in/.test(readFileSync(join(PASTA, n), 'utf8')))

describe('o padrão das abas de painel: coluna vazia é faixa estreita', () => {
  it('a varredura acha as telas de painel (se der zero, o seletor da trava quebrou)', () => {
    expect(telasDePainel).toEqual(expect.arrayContaining(['PainelOperacao.vue', 'PainelAba.vue', 'PainelServicoDosTecnicos.vue']))
  })

  it.each(telasDePainel)('%s tem a regra, a classe e o estilo da faixa estreita', (nome) => {
    const fonte = readFileSync(join(PASTA, nome), 'utf8')
    expect(fonte, 'a regra').toMatch(/function estreita\(coluna\)/)
    expect(fonte, 'a classe na coluna').toMatch(/'coluna--estreita': estreita\(coluna\)/)
    expect(fonte, 'o estilo (o CSS é da própria tela)').toMatch(/\.coluna--estreita \{[^}]*flex: 0 0 52px/)
    expect(fonte, 'a classe vai junto do `v-for` das colunas').toMatch(/'coluna--estreita': estreita\(coluna\)/)
    expect(fonte, 'o nome na vertical').toMatch(/\.coluna--estreita \.coluna__nome \{[^}]*writing-mode: vertical-rl/)
  })
})

const QUADRO = {
  titulo: 'Serviço dos técnicos', desde: '2026-11-01', varrido_em: '2026-12-16T12:00:00+00:00', escondidos_pela_data: 0,
  abas: [{ codigo_tela: 'PNL_1.4', titulo: 'Financeiro' }, { codigo_tela: 'PNL_1.6', titulo: 'Serviço dos técnicos' }],
  colunas: [
    { chave: 'movimentacao', nome: 'Movimentação', total: 0, cards: [] },
    { chave: 'preparacao', nome: 'Preparação', total: 0, cards: [] },
    { chave: 'validacao', nome: 'Validação', total: 1, cards: [{ lote: 8, tecnico_id: 5, tecnico_nome: 'Fulano', total_pagamento: 100, total_km: 0,
      artefatos: [{ id: 1, numero_os: 17000, valor_pagamento: 100, valor_km: 0, cliente: 'CLIENTE', data_os: '10/12/2026 09:00:00', semaforo: 'verde' }] }] },
    { chave: 'procfy', nome: 'Procfy', total: 0, cards: [] },
    { chave: 'enviado', nome: 'Enviado', total: 0, cards: [] },
  ],
}

vi.mock('./api/cliente.js', () => ({
  api: {
    get: vi.fn(async () => JSON.parse(JSON.stringify(QUADRO))),
    post: vi.fn(async () => ({ ok: true })),
    put: vi.fn(async () => ({ ok: true })),
  },
  ErroDeApi: class extends Error {},
}))
vi.mock('./estado/sessao.js', () => ({
  sessao: { nome: 'Iago', owner: true, telas: [] },
  codigosPermitidos: { value: new Set() },
  sair: () => {},
}))
vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: { codigo: 'PNL_1.6', aba: 'PNL_1.6' }, query: {}, params: {} }),
  useRouter: () => ({ push: () => {}, replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

const Tela = (await import('./telas/PainelServicoDosTecnicos.vue')).default

describe('Serviço dos técnicos: a coluna sem card', () => {
  let tela
  beforeEach(async () => { tela = mount(Tela, { attachTo: document.body }); await flushPromises() })
  afterEach(() => tela && tela.unmount())
  const colunas = () => tela.findAll('.painel__quadro > .coluna')
  const estreitas = () => colunas().map((c) => c.classes().includes('coluna--estreita'))

  it('nasce estreita; a primeira nunca, e a que tem card também não', () => {
    expect(colunas().length).toBe(5)
    expect(estreitas()).toEqual([false, true, false, true, true])
  })

  it('a faixa mostra o nome (no title também) e o zero, e continua sendo botão', () => {
    const botao = colunas()[1].find('button.coluna__botao')
    expect(botao.text()).toContain('Preparação')
    expect(botao.text()).toContain('0')
    expect(botao.attributes('title')).toBe('Preparação')
    expect(botao.attributes('aria-expanded')).toBe('false')
    expect(colunas()[0].find('button.coluna__botao').attributes('title')).toBeUndefined()
  })

  it('o clique no título alarga, e outro clique estreita de novo', async () => {
    const botao = () => colunas()[1].find('button.coluna__botao')
    await botao().trigger('click')
    expect(estreitas()[1]).toBe(false)
    expect(botao().attributes('aria-expanded')).toBe('true')
    expect(colunas()[1].find('.coluna__corpo').exists(), 'alargada, a coluna mostra o corpo').toBe(true)
    await botao().trigger('click')
    expect(estreitas()[1]).toBe(true)
  })

  it('coluna COM card segue recolhendo e abrindo como antes', async () => {
    const botao = () => colunas()[2].find('button.coluna__botao')
    expect(colunas()[2].find('.coluna__corpo').exists()).toBe(true)
    await botao().trigger('click')
    expect(colunas()[2].find('.coluna__corpo').exists()).toBe(false)
    expect(estreitas()[2]).toBe(false)
  })
})
