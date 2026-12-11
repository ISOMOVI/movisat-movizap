/**
 * @vitest-environment jsdom
 *
 * `CAD_3.5` — o Catálogo de produtos e serviços, fase 1 (10/12, migração 144).
 * 🔵 Dele: *"uma base de produtos e serviços ... como a do Harmonit, só que
 * aqui no MoviZap"*. Mockup 4 aprovado.
 *
 * O que se prova: a grade do mockup (código, nome, tipo, cobrança, preço,
 * Harmonit, Abrir); preço vazio é "—" e o valor do aparelho vem marcado
 * "patrimonial"; paginação nasce em 10 e tem 25/50/100/Todos; "Ocultar
 * inativos" nasce marcado e, desmarcado, pede os inativos; filtro por tipo vai
 * ao servidor; "Novo item" manda os reais em centavos; "Abrir" edita com PUT e
 * não deixa trocar o tipo; recusa do servidor aparece; número mal escrito é
 * recusado na tela, sem POST.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ itens: [], gets: [], posts: [], puts: [], falhar: '' }))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => { estado.gets.push(rota); return Promise.resolve({ itens: estado.itens }) },
    post: (rota, corpo) => {
      estado.posts.push({ rota, corpo })
      if (estado.falhar) return Promise.reject(new Error(estado.falhar))
      return Promise.resolve({ id: 99, codigo: 'S-099', ...corpo })
    },
    put: (rota, corpo) => {
      estado.puts.push({ rota, corpo })
      if (estado.falhar) return Promise.reject(new Error(estado.falhar))
      return Promise.resolve({ ...corpo })
    },
    del: () => Promise.resolve({}),
  },
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {}, meta: {} }),
  useRouter: () => ({ push: () => {}, replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
}))

import Catalogo from './telas/Catalogo.vue'

function item(n, extra = {}) {
  return {
    id: n, codigo: `S-${String(n).padStart(3, '0')}`, nome: `Serviço ${n}`, tipo: 'servico',
    cobranca: 'unica', unidade: 'un', preco_centavos: 10000, valor_patrimonial_centavos: null,
    harmonit_id: null, harmonit_tipo: null, origem: 'manual', ativo: true,
    criado_em: '2026-12-10T10:00:00-03:00', criado_por_nome: 'Iago',
    atualizado_em: null, atualizado_por_nome: null, ...extra,
  }
}

const XT40 = item(1, { codigo: 'P-001', nome: 'XT40 · Rastreador veicular 4G CAT1', tipo: 'produto',
                       preco_centavos: null, valor_patrimonial_centavos: 110000, harmonit_id: 338502 })
const KM = item(2, { codigo: 'S-020', nome: 'KM deslocamento', cobranca: 'por_unidade', unidade: 'km',
                     preco_centavos: 100 })
const ADIC = item(3, { codigo: 'A-001', nome: 'Adicional 4G', tipo: 'adicional', cobranca: 'mensal',
                       preco_centavos: null })

async function montar(lista) {
  estado.itens = lista
  const tela = mount(Catalogo, { attachTo: document.body })
  await flushPromises()
  return tela
}

const botao = (no, texto) => no.findAll('button').find((b) => b.text().trim() === texto)
const linhas = (tela) => tela.findAll('tbody tr')

beforeEach(() => {
  estado.itens = []
  estado.gets = []
  estado.posts = []
  estado.puts = []
  estado.falhar = ''
})

describe('CAD_3.5 — a grade do catálogo', () => {
  it('tem as colunas do mockup e cada linha com Abrir', async () => {
    const tela = await montar([XT40, KM, ADIC])
    const cab = tela.findAll('thead th').map((t) => t.text())
    expect(cab.slice(0, 6)).toEqual(['Código', 'Nome', 'Tipo', 'Cobrança', 'Preço padrão', 'Harmonit'])
    expect(linhas(tela)).toHaveLength(3)
    for (const l of linhas(tela)) expect(botao(l, 'Abrir')).toBeTruthy()
  })

  it('preço: "patrimonial" no aparelho sem preço, "/ km" na cobrança por unidade, "—" sem nada', async () => {
    const tela = await montar([XT40, KM, ADIC])
    const [x, k, a] = linhas(tela).map((l) => l.text())
    expect(x).toContain('1.100,00')
    expect(x).toContain('patrimonial')
    expect(x).toContain('338502')
    expect(k).toContain('Por km')
    expect(k).toContain('1,00')
    expect(k).toContain('/ km')
    expect(a).toContain('Mensal')
    expect(a).toContain('—')
  })

  it('paginação nasce em 10 e tem 25/50/100/Todos', async () => {
    const tela = await montar(Array.from({ length: 12 }, (_, i) => item(i + 10)))
    expect(linhas(tela)).toHaveLength(10)
    expect(tela.text()).toContain('1–10 de 12 itens')
    for (const n of ['10', '25', '50', '100', 'Todos']) expect(botao(tela, n), n).toBeTruthy()
    expect(botao(tela, '10').attributes('aria-pressed')).toBe('true')
    await botao(tela, 'Todos').trigger('click')
    expect(linhas(tela)).toHaveLength(12)
    expect(tela.text()).toContain('1–12 de 12 itens')
  })

  it('"Ocultar inativos" nasce marcado; desmarcado, pede os inativos', async () => {
    const tela = await montar([KM])
    const caixa = tela.find('input[name="ocultar-inativos"]')
    expect(caixa.element.checked).toBe(true)
    expect(estado.gets[0]).not.toContain('incluir_inativos')
    await caixa.setValue(false)
    await flushPromises()
    expect(estado.gets.at(-1)).toContain('incluir_inativos=true')
  })

  it('o filtro de tipo vai ao servidor', async () => {
    const tela = await montar([KM])
    await tela.find('select[name="filtro-tipo"]').setValue('adicional')
    await flushPromises()
    expect(estado.gets.at(-1)).toContain('tipo=adicional')
  })
})

describe('CAD_3.5 — Novo item e Abrir', () => {
  it('"Novo item" manda os reais em centavos', async () => {
    const tela = await montar([])
    await botao(tela, 'Novo item').trigger('click')
    await tela.find('input[name="nome"]').setValue('Mensalidade de rastreamento')
    await tela.find('select[name="cobranca"]').setValue('mensal')
    await tela.find('input[name="preco"]').setValue('79,90')
    await botao(tela, 'Salvar').trigger('click')
    await flushPromises()
    expect(estado.posts).toHaveLength(1)
    const { rota, corpo } = estado.posts[0]
    expect(rota).toBe('/api/catalogo')
    expect(corpo).toMatchObject({ tipo: 'servico', nome: 'Mensalidade de rastreamento',
                                  cobranca: 'mensal', preco_centavos: 7990 })
  })

  it('número mal escrito é recusado na tela, sem POST', async () => {
    const tela = await montar([])
    await botao(tela, 'Novo item').trigger('click')
    await tela.find('input[name="nome"]').setValue('X')
    await tela.find('input[name="preco"]').setValue('1.100,00')
    await botao(tela, 'Salvar').trigger('click')
    await flushPromises()
    expect(estado.posts).toHaveLength(0)
    expect(tela.find('.aviso--erro').text()).toContain('Preço padrão')
  })

  it('"Abrir" edita com PUT, não deixa trocar o tipo e mostra quem criou', async () => {
    const tela = await montar([XT40])
    await botao(linhas(tela)[0], 'Abrir').trigger('click')
    expect(tela.find('select[name="tipo"]').attributes('disabled')).toBeDefined()
    expect(tela.find('input[name="patrimonial"]').element.value).toBe('1100,00')
    expect(tela.text()).toContain('Criado por Iago')
    await tela.find('input[name="preco"]').setValue('1290,00')
    await botao(tela, 'Salvar').trigger('click')
    await flushPromises()
    expect(estado.puts).toHaveLength(1)
    expect(estado.puts[0].rota).toBe('/api/catalogo/1')
    expect(estado.puts[0].corpo).toMatchObject({ preco_centavos: 129000, valor_patrimonial_centavos: 110000,
                                                 harmonit_id: 338502, ativo: true })
  })

  it('a recusa do servidor aparece e o formulário fica aberto', async () => {
    estado.falhar = 'Já existe um item com este nome neste tipo.'
    const tela = await montar([])
    await botao(tela, 'Novo item').trigger('click')
    await tela.find('input[name="nome"]').setValue('Repetido')
    await botao(tela, 'Salvar').trigger('click')
    await flushPromises()
    expect(tela.find('.aviso--erro').text()).toContain('Já existe')
    expect(tela.find('input[name="nome"]').exists()).toBe(true)
  })
})
