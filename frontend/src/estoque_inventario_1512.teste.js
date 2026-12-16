/**
 * @vitest-environment jsdom
 *
 * `EST_1.3` — Inventário do estoque no MoviZap (15/12/2026, migração 150).
 * 🔵 Dele: *"cadastre os itens no inventário e use o mesmo código"* · *"todos
 * eles podem nascer com a quantidade 1"* · *"a mesma lógica das telas de OS com
 * abas por interação"*. Mockup aprovado em 15/12.
 *
 * O que se prova: cabeçalho padrão e as cinco abas; a grade por grupo com o
 * código do catálogo, o saldo e "provisório"; filtro por tipo e por ponto a
 * revisar; "Abrir" busca o item e "Salvar" manda o PUT; "Novo item" só cria com
 * nome e subgrupo e manda o POST; a contagem anda em quatro etapas, prende sem
 * motivo e sem contado, e grava o corpo certo; Cadastros inclui grupo no tipo
 * escolhido; nenhuma tela tem bloco de cartões.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ dados: null, item: null, chamadas: [] }))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      estado.chamadas.push({ metodo: 'GET', rota })
      if (rota.includes('/item/')) return Promise.resolve(estado.item)
      if (rota.includes('/movimentos')) return Promise.resolve({ movimentos: [] })
      return Promise.resolve(estado.dados)
    },
    post: (rota, corpo) => {
      estado.chamadas.push({ metodo: 'POST', rota, corpo })
      if (rota.endsWith('/contagem')) return Promise.resolve({ contagem_id: 1, itens: corpo.itens.length, ajustes: 1 })
      if (rota.endsWith('/item')) return Promise.resolve({ ...estado.item, id: 50, codigo: 'P-129', nome: corpo.nome })
      return Promise.resolve({ id: 9, nome: corpo.nome })
    },
    put: (rota, corpo) => { estado.chamadas.push({ metodo: 'PUT', rota, corpo }); return Promise.resolve({ ...estado.item, ...corpo }) },
    del: () => Promise.resolve({}),
  },
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))

import Inventario from './telas/estoque/Inventario.vue'

const ESTADOS = [{ estado: 'novo', rotulo: 'Novo', local: 'Novos' }, { estado: 'rotativo', rotulo: 'Rotativo', local: 'Rotativo' },
  { estado: 'reutilizavel', rotulo: 'Reutilizável', local: 'Reutilizaveis' }, { estado: 'danificado', rotulo: 'Danificado', local: 'Equipamentos danificados' }]

function item(id, extra = {}) {
  return { id, codigo: 'P-' + String(id).padStart(3, '0'), nome: 'Item ' + id, unidade: 'un', ativo: true, catalogo_id: 100 + id,
    tipo_id: 1, tipo: 'Rastreador', grupo_id: 10, grupo: 'Veicular 2G', subgrupo_id: 100, subgrupo: 'Suntech', controle: 'serie',
    minimo: 0, provisorio: true, revisar: [], harmonit_modelo_id: null, harmonit_operadora_id: null, harmonit_produtos: [],
    ref_total: null, ref_fora: null, saldos: { novo: 1, rotativo: 0, reutilizavel: 0, danificado: 0 }, saldo: 1, ...extra }
}
const ST310 = item(90, { nome: 'Suntech ST310U', harmonit_modelo_id: 134, harmonit_produtos: [20314], ref_total: 1279, ref_fora: 541 })
const CRX = item(60, { nome: 'CRX1', subgrupo_id: 101, subgrupo: 'Concox', revisar: ['vínculo sugerido'] })
const RELE = item(30, { nome: 'RELÉ 12V 5 PINOS', tipo_id: 2, tipo: 'Material de instalação', grupo_id: 20, grupo: 'Relés',
  subgrupo_id: 200, subgrupo: 'Relés', controle: 'quantidade' })
const DADOS = () => ({
  itens: [ST310, CRX, RELE],
  tipos: [{ id: 1, nome: 'Rastreador', controle: 'serie', ativo: true, grupos: 1, itens: 2 }, { id: 2, nome: 'Material de instalação', controle: 'quantidade', ativo: true, grupos: 1, itens: 1 }],
  grupos: [{ id: 10, nome: 'Veicular 2G', ativo: true, tipo_id: 1, tipo: 'Rastreador', subgrupos: 2, itens: 2 }, { id: 20, nome: 'Relés', ativo: true, tipo_id: 2, tipo: 'Material de instalação', subgrupos: 1, itens: 1 }],
  subgrupos: [{ id: 100, nome: 'Suntech', ativo: true, grupo_id: 10, grupo: 'Veicular 2G', tipo_id: 1, tipo: 'Rastreador', itens: 1 },
    { id: 101, nome: 'Concox', ativo: true, grupo_id: 10, grupo: 'Veicular 2G', tipo_id: 1, tipo: 'Rastreador', itens: 1 },
    { id: 200, nome: 'Relés', ativo: true, grupo_id: 20, grupo: 'Relés', tipo_id: 2, tipo: 'Material de instalação', itens: 1 }],
  estados: ESTADOS,
})

async function montar() {
  const tela = mount(Inventario, { attachTo: document.body })
  await flushPromises()
  return tela
}
const botao = (no, texto) => no.findAll('button').find((b) => b.text().trim() === texto)
const posts = (fim) => estado.chamadas.filter((c) => c.metodo === 'POST' && c.rota.endsWith(fim))

beforeEach(() => {
  estado.dados = DADOS()
  estado.item = { ...ST310, movimentos: [{ id: 1, estado: 'novo', delta: 1, saldo_depois: 1, origem: 'nascimento', motivo: 'saldo de nascimento', criado_em: '2026-12-15T10:00:00-03:00', quem: null }] }
  estado.chamadas = []
})

describe('EST_1.3 — a tela e a grade', () => {
  it('cabeçalho padrão, cinco abas e nenhum bloco de cartões', async () => {
    const t = await montar()
    expect(t.find('.tela__cabecalho h1').text()).toBe('Inventário')
    expect(t.findAll('.ope__aba').map((b) => b.text())).toEqual(['Itens', 'O item', 'Contagem', 'Movimentos', 'Cadastros'])
    expect(t.findAll('.cartoes, .tile, .cartao-resumo, .resumo-cartoes').length).toBe(0)
    t.unmount()
  })

  it('a grade mostra o código do catálogo, o saldo provisório e agrupa por grupo', async () => {
    const t = await montar()
    const texto = t.find('[data-e="grade"]').text()
    expect(texto).toContain('P-090')
    expect(texto).toContain('Suntech ST310U')
    expect(texto).toContain('provisório')
    expect(texto).toContain('1.279 aparelhos · 541 fora de veículo')
    expect(t.findAll('.os__grupo-linha').map((l) => l.text())).toEqual(['Rastreador › Veicular 2G · 2 itens2', 'Material de instalação › Relés · 1 item1'])
    expect(t.find('[data-e="conta"]').text()).toBe('3 de 3 itens · saldo 3')
    t.unmount()
  })

  it('filtra por tipo e por ponto a revisar', async () => {
    const t = await montar()
    await botao(t, 'Material de instalação · 1').trigger('click')
    expect(t.find('[data-e="conta"]').text()).toBe('1 de 3 itens · saldo 1')
    await botao(t, 'Todos · 3').trigger('click')
    await t.find('select[name="ponto"]').setValue('vínculo sugerido')
    expect(t.find('[data-e="grade"]').text()).toContain('CRX1')
    expect(t.find('[data-e="grade"]').text()).not.toContain('Suntech ST310U')
    t.unmount()
  })
})

describe('EST_1.3 — o item', () => {
  it('Abrir busca o item e Salvar manda o PUT com a classificação', async () => {
    const t = await montar()
    await botao(t.find('[data-e="grade"]'), 'Abrir').trigger('click')
    await flushPromises()
    expect(estado.chamadas.some((c) => c.metodo === 'GET' && c.rota === '/api/estoque/inventario/item/90')).toBe(true)
    expect(t.find('input[name="nome"]').element.value).toBe('Suntech ST310U')
    expect(t.text()).toContain('Carga inicial')
    await t.find('input[name="minimo"]').setValue('5')
    await t.find('[data-e="salvar"]').trigger('click')
    await flushPromises()
    const put = estado.chamadas.find((c) => c.metodo === 'PUT')
    expect(put.rota).toBe('/api/estoque/inventario/item/90')
    expect(put.corpo).toMatchObject({ nome: 'Suntech ST310U', subgrupo_id: 100, controle: 'serie', minimo: 5 })
    t.unmount()
  })

  it('Novo item só cria com nome e subgrupo, e manda o POST', async () => {
    const t = await montar()
    await t.find('[data-e="novo"]').trigger('click')
    expect(t.find('[data-e="salvar"]').element.disabled).toBe(true)
    await t.find('input[name="nome"]').setValue('Bloqueio 12V')
    await t.find('select[name="tipo"]').setValue(2)
    expect(t.find('select[name="controle"]').element.value).toBe('quantidade')
    await t.find('select[name="grupo"]').setValue(20)
    expect(t.find('[data-e="salvar"]').element.disabled).toBe(true)
    await t.find('select[name="subgrupo"]').setValue(200)
    await t.find('[data-e="salvar"]').trigger('click')
    await flushPromises()
    expect(posts('/item')[0].corpo).toEqual({ nome: 'Bloqueio 12V', unidade: 'un', subgrupo_id: 200, controle: 'quantidade', minimo: 0 })
    expect(t.find('.os__ok').text()).toContain('P-129')
    t.unmount()
  })
})

describe('EST_1.3 — a contagem em quatro etapas', () => {
  it('prende sem motivo e sem contado, e grava o corpo certo', async () => {
    const t = await montar()
    await t.find('[data-e="contar"]').trigger('click')
    expect(t.find('[data-e="avancar"]').element.disabled).toBe(true)
    await t.find('input[name="ct-motivo"]').setValue('contagem inicial')
    await t.find('[data-e="avancar"]').trigger('click')
    await t.find('select[name="ct-tipo"]').setValue(1)
    await t.find('[data-e="avancar"]').trigger('click')
    expect(t.find('[data-e="avancar"]').element.disabled).toBe(true)
    await t.find('[data-e="repetir"]').trigger('click')
    await t.find('input[name="contado_90"]').setValue('541')
    await t.find('[data-e="avancar"]').trigger('click')
    expect(t.text()).toContain('+540')
    await t.find('[data-e="gravar"]').trigger('click')
    await flushPromises()
    expect(posts('/contagem')[0].corpo).toEqual({ estado: 'novo', motivo: 'contagem inicial',
      itens: [{ item_id: 90, contado: 541 }, { item_id: 60, contado: 1 }] })
    expect(t.find('.os__ok').text()).toBe('Contagem gravada: 2 itens, 1 com ajuste.')
    t.unmount()
  })
})

describe('EST_1.3 — os cadastros', () => {
  it('inclui grupo só com o tipo escolhido', async () => {
    const t = await montar()
    await botao(t, 'Cadastros').trigger('click')
    await botao(t, 'Grupos').trigger('click')
    await t.find('input[name="cad-nome"]').setValue('Telemetria CAN')
    expect(t.find('[data-e="incluir"]').element.disabled).toBe(true)
    await t.find('select[name="cad-tipo"]').setValue(1)
    await t.find('form.os__novo').trigger('submit')
    await flushPromises()
    expect(posts('/cadastro/grupos')[0].corpo).toEqual({ nome: 'Telemetria CAN', tipo_id: 1 })
    t.unmount()
  })
})
