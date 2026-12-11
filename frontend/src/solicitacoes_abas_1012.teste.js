/**
 * @vitest-environment jsdom
 *
 * `FRM_1.1` Solicitações em DUAS ABAS (10/12). 🔵 Dele: *"pode colocar os flags
 * de ativo em uma aba e o relatório dos formulários em outra, por favor e ver o
 * ajuste e dimensionamento"*.
 *
 * Prova: a tela abre no Relatório (lista + filtros) sem a tabela dos
 * interruptores; a aba Formulários mostra os interruptores e o PUT de sempre;
 * o link `?solicitacao=` do painel abre no Relatório com a ficha; a lista
 * ocupa a largura toda e só divide com a ficha aberta; a aba ativa usa
 * `--acento` (nunca a letra branca sobre fundo claro).
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const estado = vi.hoisted(() => ({ query: {}, gets: [], puts: [] }))

/* Formato REAL: `/api/formularios` e `/api/solicitacoes` devolvem LISTAS
   (formularios.lista_para_o_painel / listar_solicitacoes). */
const FORMULARIOS = [
  { codigo: 'FRM-SUB', titulo: 'Substituição de veículos', setor: 'Operação',
    slug: 'substituicao-veiculos', novas: 2, solicitacoes: 9,
    ultima_em: '2026-12-10T16:34:00-03:00', ativo: true },
  { codigo: 'FRM-RES', titulo: 'Rescisão', setor: 'Comercial',
    slug: 'rescisao', novas: 0, solicitacoes: 3,
    ultima_em: '2026-12-08T10:00:00-03:00', ativo: false },
]
const SOLICITACOES = [
  { id: 7, titulo: 'Substituição de veículos', slug: 'substituicao-veiculos',
    setor: 'Operação', criada_em: '2026-12-10T16:34:00-03:00', estado: 'nova',
    valores: { COMPANY_TITLE: 'FIRST S/A', PLACA: 'SXB1J90' }, anexos: 1,
    card_id: 12, card_aba: 'Operação', card_etapa: 'Nova solicitação',
    card_tela: 'PNL_1.1', lida_por_nome: null },
]
const FICHA = { ...SOLICITACOES[0], respostas: [{ nome: 'COMPANY_TITLE', rotulo: 'Empresa', valor: 'FIRST S/A' }], anexos: [] }

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      estado.gets.push(rota)
      if (rota.startsWith('/api/formularios')) return Promise.resolve(FORMULARIOS)
      if (/^\/api\/solicitacoes\/\d+/.test(rota)) return Promise.resolve(FICHA)
      if (rota.startsWith('/api/solicitacoes')) return Promise.resolve(SOLICITACOES)
      return Promise.resolve({})
    },
    put: (rota, corpo) => {
      estado.puts.push({ rota, corpo })
      return Promise.resolve({ ativo: corpo.ativo, slug: 'substituicao-veiculos' })
    },
    post: () => Promise.resolve({}),
    del: () => Promise.resolve({}),
  },
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))
vi.mock('vue-router', () => ({
  useRoute: () => ({ query: estado.query, params: {}, meta: {} }),
  useRouter: () => ({ push: () => {}, replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
}))

import { sessao } from './estado/sessao.js'
import Solicitacoes from './telas/Solicitacoes.vue'

beforeEach(() => {
  estado.query = {}
  estado.gets = []
  estado.puts = []
  sessao.usuario = { id: 1, nome: 'Dono', owner: true }
})

async function montar() {
  const w = mount(Solicitacoes)
  await flushPromises(); await flushPromises()
  return w
}
const abas = (w) => w.findAll('[role=tab]')
const aba = (w, rotulo) => abas(w).find((b) => b.text().includes(rotulo))

describe('Solicitações em duas abas', () => {
  it('abre no Relatório: a lista, sem a tabela dos interruptores', async () => {
    const w = await montar()
    expect(abas(w).map((b) => b.text().split(' ')[0])).toEqual(['Relatório', 'Formulários'])
    expect(aba(w, 'Relatório').attributes('aria-selected')).toBe('true')
    expect(w.findAll('.grade__linha').length).toBe(1)
    expect(w.findAll('.interruptor').length).toBe(0)
  })

  it('as abas dizem quantas novas e quantos no ar', async () => {
    const w = await montar()
    expect(aba(w, 'Relatório').text()).toContain('2 nova(s)')
    expect(aba(w, 'Formulários').text()).toContain('1 de 2 no ar')
  })

  it('a aba Formulários mostra os interruptores e liga/desliga pela mesma rota', async () => {
    const w = await montar()
    await aba(w, 'Formulários').trigger('click')
    expect(w.findAll('.grade__linha').length).toBe(0)
    const chaves = w.findAll('.interruptor input')
    expect(chaves.length).toBe(2)
    await chaves[1].trigger('change')
    await flushPromises()
    expect(estado.puts).toEqual([{ rota: '/api/formularios/FRM-RES/ativo', corpo: { ativo: true } }])
  })

  it('quem não é owner vê o estado do formulário, sem interruptor', async () => {
    sessao.usuario = { id: 2, nome: 'Operadora', owner: false }
    const w = await montar()
    await aba(w, 'Formulários').trigger('click')
    expect(w.findAll('.interruptor').length).toBe(0)
    expect(w.text()).toContain('fora do ar')
  })

  it('o link ?solicitacao= do painel abre no Relatório com a ficha', async () => {
    estado.query = { solicitacao: '7' }
    const w = await montar()
    expect(aba(w, 'Relatório').attributes('aria-selected')).toBe('true')
    expect(estado.gets).toContain('/api/solicitacoes/7')
    expect(w.text()).toContain('FIRST S/A')
  })

  it('a lista ocupa a largura toda e só divide quando a ficha abre', async () => {
    const w = await montar()
    expect(w.find('.colunas').classes()).not.toContain('colunas--com-ficha')
    await w.find('.grade__linha').trigger('click')
    await flushPromises()
    expect(w.find('.colunas').classes()).toContain('colunas--com-ficha')
  })

  it('a aba ativa usa o azul, nunca a letra branca sobre fundo claro', () => {
    const fonte = readFileSync(resolve(__dirname, 'telas/Solicitacoes.vue'), 'utf-8')
    const estilo = fonte.split('<style')[1]
    expect(estilo).toMatch(/\.abas-sol__aba--ativa\s*\{[^}]*color:\s*var\(--acento\)/)
    expect(estilo).not.toMatch(/--acento-texto/)
    expect(estilo).toMatch(/\.colunas > \*\s*\{\s*min-width:\s*0/)
  })
})
