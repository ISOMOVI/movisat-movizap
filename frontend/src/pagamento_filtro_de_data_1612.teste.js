/*
 * @vitest-environment jsdom
 *
 * PAGAMENTO TÉCNICOS: O FILTRO DE DATA É DENTRO DO CARD ABERTO DO TÉCNICO (16/12/2026).
 * 🔵 Dele: *"a primeira e nova coluna da aba 'serviços dos técnicos' precisa ter filtro de data do
 * formulário pedido e + a data atual da origem dos valores"* · depois, ao ver a 1ª versão no topo da
 * coluna: *"ficou horrível o filtro, obviamente era dentro do card aberto, pois cada técnico é um
 * fechamento"* · *"e mantenha o design dos filtros também"*.
 *
 * O que se prova: a coluna NÃO tem campo de data; o card aberto tem o filtro no MESMO desenho do da
 * Movimentação (quadro com título, "de" e "até" lado a lado, "Limpar o filtro"); ele é DESTE técnico
 * (abrir outro não herda); filtra as linhas pela data do pedido e refaz as contas do card; conta o
 * que ficou fora; "Aprovar os conferidos" manda o período; e o card diz de quando são os valores do ERP.
 */
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ gets: [], posts: [], Erro: class ErroDeApi extends Error {} }))
vi.mock('./api/cliente.js', () => ({
  api: {
    get: vi.fn(async (rota) => { estado.gets.push(rota); return JSON.parse(JSON.stringify(GRUPOS)) }),
    post: vi.fn(async (rota, corpo) => { estado.posts.push({ rota, corpo }); return { ok: true } }),
  },
  ErroDeApi: estado.Erro,
}))

import PagamentoTecnicos from './componentes/PagamentoTecnicos.vue'

const pedido = (id, iso, centavos, mais = {}) => ({ id, card_id: id, data: iso.slice(8) + '/' + iso.slice(5, 7), data_iso: iso, nome: 'Fulano', os: [909900 + id], orcamentos: [],
  valor_centavos: centavos, valor: 'x', detalhe: '', estado: 'aberto', motivo: null, substituido_por: null, erp_centavos: centavos, erp: 'x',
  divergencias: [], info: [], duplicado: [], conferido: true, atrasado_de: null, ...mais })
const grupo = (id, nome, pedidos) => ({ tecnico_contato_id: id, tecnico: nome, harmonit_tecnico_id: 5, documento: '***.***.***-35', dia_de_pagamento: '18/12', pedidos,
  pedido_centavos: 0, erp_centavos: 0, aprovado_centavos: 0, conferidos: 0, para_resolver: 0, aprovados: 0, os: pedidos.length,
  pedido: 'R$ 999,99', erp: 'R$ 999,99', aprovado: 'R$ 0,00' })
const GRUPOS = { dia_de_pagamento: '18/12', sem_tecnico: { titulo: 'sem técnico identificado', pedidos: [], pedido_centavos: 0, pedido: 'R$ 0,00' }, a_parte: [],
  pedidos: 5, pedido_centavos: 0, erp_centavos: 0, pedido: 'R$ 0,00', erp: 'R$ 0,00', erp_respondeu: true, erp_lido_em: '2026-12-16T08:10:00+00:00',
  grupos: [
    grupo(9, 'Fulano de Tal', [pedido(1, '2026-12-01', 10000), pedido(2, '2026-12-08', 5000, { estado: 'aprovado' }), pedido(3, '2026-12-15', 2500),
      pedido(4, '2026-12-15', 4000, { conferido: false, divergencias: [{ campo: 'valor', texto: 'pedido difere do ERP' }], erp_centavos: 3000 })]),
    grupo(10, 'Beltrano', [pedido(7, '2026-12-02', 7000)]),
  ] }

describe('Pagamento técnicos: o filtro de data dentro do card do técnico', () => {
  let t
  beforeEach(() => { document.body.innerHTML = ''; estado.gets = []; estado.posts = [] })
  afterEach(() => t && t.unmount())
  const q = (s) => document.body.querySelector(s)
  /* 16/12: o cabeçalho do card ganhou o ícone do histórico; o Fechar é achado pelo nome, não pela posição. */
  const fecharCard = () => [...document.body.querySelectorAll('[role="dialog"] .pgt__cabeca button')].find((x) => x.textContent.trim() === 'Fechar').click()
  const linhas = () => [...document.body.querySelectorAll('[role="dialog"] tbody tr')].map((tr) => tr.children[0].textContent.trim().split(' ')[0])
  const caixas = () => [...document.body.querySelectorAll('[role="dialog"] .pgt__caixa strong')].map((x) => x.textContent.replace(/\u00a0/g, ' ').trim())
  async function abrir(n = 0) { t = mount(PagamentoTecnicos, { attachTo: document.body }); await flushPromises(); await t.findAll('button.pgt__grupo')[n].trigger('click'); await flushPromises() }
  async function por(nome, valor) { const i = q(`[role="dialog"] input[name="${nome}"]`); i.value = valor; i.dispatchEvent(new Event('change')); await flushPromises() }

  it('a COLUNA não tem campo de data: só o card aberto', async () => {
    t = mount(PagamentoTecnicos, { attachTo: document.body }); await flushPromises()
    expect(t.findAll('input[type="date"]').length).toBe(0)
    expect(estado.gets).toEqual(['/api/pagamento-tecnicos/grupos'])
  })

  it('o filtro tem o MESMO desenho do da Movimentação', async () => {
    await abrir()
    const quadro = q('[role="dialog"] .acoes .acoes__grupo')
    expect(quadro.querySelector('.acoes__titulo').textContent.trim()).toBe('Filtrar pela data do pedido')
    const rotulos = [...quadro.querySelectorAll('.card__filtro label.campo__rotulo.campo__rotulo--lado')]
    expect(rotulos.map((l) => l.textContent.trim())).toEqual(['de', 'até'])
    expect(rotulos.every((l) => l.querySelector('input.campo[type="date"]'))).toBe(true)
    expect(quadro.querySelector('.card__filtro button')).toBeNull()
    await por('pgt-de', '2026-12-08')
    const limpar = quadro.querySelector('.card__filtro button.botao.botao--contorno')   // 16/12: todo botão de texto da aba tem borda
    expect(limpar.textContent.trim()).toBe('Limpar o filtro')
    expect(limpar.querySelector('i.bi.bi-x-lg')).not.toBeNull()
    const fonte = readFileSync(join(process.cwd(), 'src', 'componentes', 'PagamentoTecnicos.vue'), 'utf8')
    for (const regra of ['.acoes__titulo {', '.card__filtro {', '.campo__rotulo--lado {', '.campo__rotulo--lado .campo { width: auto; }'])
      expect(fonte, 'o estilo vem junto (é scoped): ' + regra).toContain(regra)
  })

  it('filtra as linhas pela data do pedido, refaz as contas do card e conta o que ficou fora', async () => {
    await abrir()
    expect(linhas()).toEqual(['#1', '#2', '#3', '#4'])
    expect(caixas()).toEqual(['R$ 999,99', 'R$ 999,99', '0 · R$ 0,00', '0'])
    expect(q('[data-e="fora-do-periodo"]')).toBeNull()
    await por('pgt-de', '2026-12-08')
    expect(linhas()).toEqual(['#2', '#3', '#4'])
    expect(caixas()).toEqual(['R$ 115,00', 'R$ 105,00', '1 · R$ 50,00', '1'])
    expect(q('[data-e="fora-do-periodo"]').textContent.trim()).toBe('1 pedido fora do período')
    await por('pgt-ate', '2026-12-08')
    expect(linhas()).toEqual(['#2'])
    expect(q('[data-e="fora-do-periodo"]').textContent.trim()).toBe('3 pedidos fora do período')
    q('[role="dialog"] .card__filtro button').click(); await flushPromises()
    expect(linhas()).toEqual(['#1', '#2', '#3', '#4'])
    expect(estado.gets.length, 'filtrar não pede nada ao servidor').toBe(1)
  })

  it('o filtro é DESTE técnico: abrir outro não herda, e voltar encontra o que foi deixado', async () => {
    await abrir(0)
    await por('pgt-de', '2026-12-15')
    expect(linhas()).toEqual(['#3', '#4'])
    fecharCard(); await flushPromises()
    await t.findAll('button.pgt__grupo')[1].trigger('click'); await flushPromises()
    expect(q('[role="dialog"] input[name="pgt-de"]').value).toBe('')
    expect(linhas()).toEqual(['#7'])
    fecharCard(); await flushPromises()
    await t.findAll('button.pgt__grupo')[0].trigger('click'); await flushPromises()
    expect(q('[role="dialog"] input[name="pgt-de"]').value).toBe('2026-12-15')
  })

  it('ano pela metade não esvazia o card (o defeito de 19/11 da Movimentação)', async () => {
    await abrir()
    await por('pgt-ate', '0002-12-15')
    expect(linhas()).toEqual(['#1', '#2', '#3', '#4'])
  })

  it('"Aprovar os conferidos" conta e manda só o período que está à vista', async () => {
    await abrir()
    await por('pgt-de', '2026-12-10')
    const botao = [...document.body.querySelectorAll('[role="dialog"] .pgt__rodape button')].find((b) => b.textContent.includes('Aprovar os'))
    expect(botao.textContent.trim()).toBe('Aprovar os 1 conferidos')
    botao.click(); await flushPromises()
    expect(estado.posts.at(-1)).toEqual({ rota: '/api/pagamento-tecnicos/aprovar-conferidos', corpo: { tecnico_contato_id: 9, de: '2026-12-10', ate: null } })
  })

  it('o card diz de quando são os valores do ERP', async () => {
    await abrir()
    expect(q('[role="dialog"] [data-e="erp-lido"]').textContent).toMatch(/Valores do ERP lidos em 16\/12\/2026/)
  })
})
