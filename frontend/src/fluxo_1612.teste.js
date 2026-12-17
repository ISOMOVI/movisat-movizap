/*
 * @vitest-environment jsdom
 *
 * AJUSTES DO FLUXO DO FECHAMENTO TÉCNICO (16/12/2026), com as respostas dele.
 * 🔵 Etapa 1: *"o objetivo não é aprovar com divergência, esse é justamente o trabalho do operador, encontrar onde
 * a divergência está, se é no orçamento (OS) ou no pedido dele mesmo, por isso ele pode aprovar justificando ou
 * alterar à mão ou pedir para gerar outro pedido"*. Etapa 2: *"pode ter um ícone para visualizar isso ... mas a
 * regra é eles pedirem ... só as aprovadas seguem"*. Etapa 6 e demais ajustes: *"ok"*.
 */
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ posts: [], Erro: class ErroDeApi extends Error {} }))
vi.mock('./api/cliente.js', () => ({
  api: {
    get: vi.fn(async () => JSON.parse(JSON.stringify(GRUPOS))),
    post: vi.fn(async (rota, corpo) => { estado.posts.push({ rota, corpo }); return { ok: true } }),
  },
  ErroDeApi: estado.Erro,
}))

import PagamentoTecnicos from './componentes/PagamentoTecnicos.vue'
import ServicosSemPedido from './componentes/ServicosSemPedido.vue'

const pedido = (id, mais = {}) => ({ id, card_id: id, data: '10/12', data_iso: '2026-12-10', nome: 'Fulano', os: [17000 + id], orcamentos: [], valor_centavos: 10000,
  valor: 'R$ 100,00', detalhe: '', estado: 'aberto', motivo: null, substituido_por: null, erp_centavos: 10000, erp: 'R$ 100,00', divergencias: [], info: [],
  duplicado: [], conferido: true, atrasado_de: null, sem_servico: [], ja_seguiu: [], pode_desfazer: true, ...mais })
const GRUPOS = { dia_de_pagamento: '18/12', sem_tecnico: { titulo: 'sem técnico identificado', pedidos: [], pedido_centavos: 0, pedido: 'R$ 0,00' }, a_parte: [],
  pedidos: 4, pedido_centavos: 0, erp_centavos: 0, pedido: 'R$ 0,00', erp: 'R$ 0,00', erp_respondeu: true, erp_lido_em: '2026-12-16T08:10:00+00:00',
  grupos: [{ tecnico_contato_id: 9, tecnico: 'Fulano de Tal', harmonit_tecnico_id: 5, documento: '***', dia_de_pagamento: '18/12',
    pedido_centavos: 0, erp_centavos: 0, aprovado_centavos: 0, conferidos: 1, para_resolver: 1, aprovados: 2, os: 4, pedido: 'R$ 400,00', erp: 'R$ 380,00', aprovado: 'R$ 200,00',
    encerrados: [{ id: 90, data: '02/12', os: [16990], valor: 'R$ 70,00', estado: 'pago', motivo: 'OS em Enviado no Serviço dos técnicos', desfecho: 'atendimento feito' },
      { id: 91, data: '03/12', os: [16991], valor: 'R$ 30,00', estado: 'descartado', motivo: 'pedido em dobro', desfecho: 'não atendido' },
      { id: 92, data: '26/11', os: [16992], valor: 'R$ 10,00', estado: 'aberto', motivo: null, desfecho: 'atendimento feito' }],
    pedidos: [pedido(1), pedido(2, { conferido: false, erp_centavos: 8000, erp: 'R$ 80,00', divergencias: [{ campo: 'valor', texto: 'pedido R$ 100,00, ERP R$ 80,00' }] }),
      pedido(3, { estado: 'aprovado', sem_servico: [17003] }),
      pedido(4, { estado: 'aprovado', pode_desfazer: false, ja_seguiu: [{ numero_os: 17004, coluna: 'validacao' }] })] }] }

describe('Pagamento técnicos: aprovar, desfazer e os encerrados', () => {
  let t
  beforeEach(() => { document.body.innerHTML = ''; estado.posts = [] })
  afterEach(() => t && t.unmount())
  const D = () => document.body.querySelector('[role="dialog"]')
  const linha = (id) => [...D().querySelectorAll('tbody tr')].find((tr) => tr.children[0].textContent.includes('#' + id))
  const botao = (id, texto) => [...linha(id).querySelectorAll('button')].find((b) => b.textContent.trim() === texto)
  async function abrir() { t = mount(PagamentoTecnicos, { attachTo: document.body }); await flushPromises(); await t.find('button.pgt__grupo').trigger('click'); await flushPromises() }

  it('pedido que confere aprova direto', async () => {
    await abrir()
    botao(1, 'Aprovar').click(); await flushPromises()
    expect(estado.posts).toEqual([{ rota: '/api/pagamento-tecnicos/pedido/1/estado', corpo: { estado: 'aprovado' } }])
  })

  it('pedido com DIVERGÊNCIA não aprova direto: pede a justificativa, e ela vai junto', async () => {
    await abrir()
    expect(botao(2, 'Aprovar')).toBeUndefined()
    botao(2, 'Aprovar com justificativa').click(); await flushPromises()
    expect(estado.posts, 'o clique só abre a pergunta').toEqual([])
    const form = D().querySelector('form.pgt__motivo')
    expect(form.querySelector('label').textContent.trim()).toBe('Justificativa para aprovar o #2 com divergência')
    const confirmar = [...form.querySelectorAll('button')].find((b) => b.textContent.trim() === 'Confirmar')
    expect(confirmar.disabled, 'sem justificativa não confirma').toBe(true)
    const campo = form.querySelector('input'); campo.value = 'valor combinado por telefone'; campo.dispatchEvent(new Event('input')); await flushPromises()
    form.dispatchEvent(new Event('submit')); await flushPromises()
    expect(estado.posts).toEqual([{ rota: '/api/pagamento-tecnicos/pedido/2/estado', corpo: { estado: 'aprovado', motivo: 'valor combinado por telefone' } }])
  })

  it('aprovado cuja OS não está nos serviços diz isso na linha', async () => {
    await abrir()
    expect(linha(3).querySelector('[data-e="sem-servico"]').textContent.trim()).toBe('aprovado, mas a OS 17003 não está nos serviços')
    expect(linha(4).querySelector('[data-e="sem-servico"]')).toBeNull()
  })

  it('aprovação com serviço adiante não se desfaz: o botão fica cinza e diz o motivo', async () => {
    await abrir()
    expect(botao(3, 'Desfazer').disabled).toBe(false)
    const b = botao(4, 'Desfazer')
    expect(b.disabled).toBe(true)
    expect(b.getAttribute('title')).toBe('OS 17004 já está em Validação: devolva o serviço à Movimentação antes de desfazer.')
  })

  it('os pedidos encerrados do técnico ficam no card, recolhidos, só para consulta', async () => {
    await abrir()
    const enc = D().querySelector('details[data-e="encerrados"]')
    expect(enc.open).toBe(false)
    expect(enc.querySelector('summary').textContent.trim()).toBe('Pedidos encerrados · 3')
    const texto = [...enc.querySelectorAll('li')].map((li) => li.textContent.replace(/\s+/g, ' ').trim())
    expect(texto).toEqual(['#90 · 02/12 · OS 16990 · R$ 70,00 · pago — OS em Enviado no Serviço dos técnicos', '#91 · 03/12 · OS 16991 · R$ 30,00 · descartado — pedido em dobro',
      '#92 · 26/11 · OS 16992 · R$ 10,00 · atendimento feito'])   // finalizado antes de haver estado: vale o desfecho, nunca "aberto"
    expect(enc.querySelectorAll('button').length, 'nada para clicar aqui').toBe(0)
  })
})

describe('os serviços sem pedido aprovado: ícone e lista só de consulta', () => {
  let t
  afterEach(() => t && t.unmount())
  const LISTA = [{ numero_os: 17061, tecnico: 'Franck', cliente: 'MOTO HELP', data_os: '30/10/2026 14:45:00', valor_pagamento: 70, valor_km: 12.5 },
    { numero_os: 17010, tecnico: 'Alison', cliente: 'OUTRO', data_os: '02/11/2026 09:00:00', valor_pagamento: 100, valor_km: 0 }]

  it('é só ícone, com o nome no aria-label; abre a lista por técnico com o total; nada para agir', async () => {
    document.body.innerHTML = ''
    t = mount(ServicosSemPedido, { props: { lista: LISTA }, attachTo: document.body })
    const b = t.find('button[data-e="ver-sem-pedido"]')
    expect(b.text()).toBe('')
    expect(b.attributes('aria-label')).toBe('Ver os serviços sem pedido aprovado')
    await b.trigger('click')
    const d = document.body.querySelector('[role="dialog"]')
    const linhas = [...d.querySelectorAll('tbody tr')].map((tr) => [...tr.children].map((td) => td.textContent.replace(/\u00a0/g, ' ').trim()))
    expect(linhas).toEqual([['Alison', '17010', 'OUTRO', '02/11/2026', 'R$ 100,00', 'R$ 0,00'], ['Franck', '17061', 'MOTO HELP', '30/10/2026', 'R$ 70,00', 'R$ 12,50']])
    expect(d.querySelector('[data-e="total"]').textContent.replace(/\u00a0/g, ' ')).toBe('2 serviços · R$ 182,50')
    expect(d.textContent).toContain('Só para consulta')
    expect([...d.querySelectorAll('button')].map((x) => x.textContent.trim())).toEqual(['Fechar'])
  })

  it('a aba hospeda o ícone ao lado da conta, e a Movimentação volta a ter a largura das outras colunas', () => {
    const f = readFileSync(join(process.cwd(), 'src', 'telas', 'PainelServicoDosTecnicos.vue'), 'utf8')
    expect(f).toMatch(/<ServicosSemPedido :lista="quadro\.sem_aprovacao_lista \|\| \[\]" \/>/)
    expect(f).toMatch(/\.coluna:not\(\.coluna--fila\) \{ min-width: 0; \}/)
    expect(f).toMatch(/\.card__nomes \{[^}]*min-width: 0/)
  })
})
