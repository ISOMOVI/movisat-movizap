// @vitest-environment jsdom
/* Pagamento técnicos (10/12/2026) — mockup aprovado: "mockup perfeito".
   🚨 Escrito ANTES do código. As respostas têm o FORMATO REAL das rotas
   `/api/pagamento-tecnicos/*` (montadas por `pagamento_tecnicos.montar`) e do
   quadro do Serviço dos técnicos. */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ grupos: null, porTecnico: null, previa: null,
                                    quadro: null, posts: [], gets: [] }))

vi.mock('./api/cliente.js', () => {
  class ErroDeApi extends Error {}
  return {
    api: {
      get: (caminho) => {
        estado.gets.push(caminho)
        if (caminho.endsWith('/api/pagamento-tecnicos/grupos')) return Promise.resolve(estado.grupos)
        if (caminho.endsWith('/api/pagamento-tecnicos/por-tecnico')) return Promise.resolve(estado.porTecnico)
        return Promise.resolve(estado.quadro)
      },
      post: (caminho, corpo) => {
        estado.posts.push({ caminho, corpo })
        if (caminho.endsWith('/preparar/previa')) return Promise.resolve(estado.previa)
        return Promise.resolve({ ok: true, preparados: (corpo?.artefatos || []).length })
      },
      put: () => Promise.resolve({}),
      del: () => Promise.resolve({}),
    },
    definirToken: () => {}, temToken: () => true, quandoPerderSessao: () => {},
    relatarErroDeBotao: () => {}, ErroDeApi,
  }
})
vi.mock('./estado/sessao.js', () => ({
  sessao: { nome: 'Iago', owner: true,
            telas: [{ codigo: 'PNL_1.4', rota: '/paineis/financeiro' },
                    { codigo: 'PNL_1.6', rota: '/paineis/servico-dos-tecnicos' }] },
  codigosPermitidos: { value: new Set() }, sair: () => {},
}))
vi.mock('./componentes/BarraDeRolagem.vue', () => ({ default: { name: 'BarraDeRolagem', template: '<div />' } }))
vi.mock('./componentes/RolagemDaBorda.vue', () => ({ default: { name: 'RolagemDaBorda', template: '<div />' } }))

import PagamentoTecnicos from './componentes/PagamentoTecnicos.vue'
import PainelServicoDosTecnicos from './telas/PainelServicoDosTecnicos.vue'

function linha(extra) {
  return { id: 7354, card_id: 5535, data: '28/11', nome: 'Franck Salustiano', os: [17153],
           orcamentos: [7], valor_centavos: 27100, valor: 'R$ 271,00', detalhe: '70,00',
           estado: 'aberto', motivo: null, substituido_por: null, erp_centavos: 27100,
           erp: 'R$ 271,00', divergencias: [], info: [], duplicado: [], conferido: true,
           atrasado_de: null, ...extra }
}
function grupos() {
  return {
    dia_de_pagamento: '11/12', pedidos: 2, pedido: 'R$ 571,00', erp: 'R$ 271,00',
    pedido_centavos: 57100, erp_centavos: 27100, erp_respondeu: true,
    grupos: [{
      tecnico_contato_id: 56298, tecnico: 'Franck | Campinas - SP', harmonit_tecnico_id: 14262,
      documento: '***.***.***-05', dia_de_pagamento: '11/12', os: 2,
      pedido_centavos: 57100, erp_centavos: 27100, aprovado_centavos: 0, conferidos: 1,
      para_resolver: 1, aprovados: 0, pedido: 'R$ 571,00', erp: 'R$ 271,00', aprovado: 'R$ 0,00',
      pedidos: [
        linha(),
        linha({ id: 8061, data: '03/12', os: [12217], orcamentos: [16], valor: 'R$ 300,00',
                erp: '—', conferido: false, atrasado_de: '04/12',
                divergencias: [{ campo: 'duplicado', texto: 'OS 12217 também pedida no #8060 em 03/12',
                                 pedido: 8061, outro: 8060, fonte: 'pedidos' },
                               { campo: 'os_erp', texto: 'OS fora do Serviço dos técnicos: 12217',
                                 pedido: [12217], outro: null, fonte: 'ERP' }],
                duplicado: [{ pedido_id: 8060, os: [12217], data: '03/12', anterior: true }] }),
      ],
    }],
    sem_tecnico: { titulo: 'sem técnico identificado', pedido_centavos: 16100, pedido: 'R$ 161,00',
                   pedidos: [linha({ id: 9, nome: 'Fulano De Tal', conferido: false })] },
    a_parte: [linha({ id: 7413, nome: 'Erika Ito', por_que: 'usuário interno não é técnico pago' })],
  }
}

beforeEach(() => {
  estado.grupos = grupos()
  estado.posts = []
  estado.gets = []
})

const OPC = { attachTo: document.body, global: { stubs: { teleport: true } } }

describe('a coluna Pagamento técnicos', () => {
  it('mostra o dia do pagamento, o grupo do técnico e os selos', async () => {
    const w = mount(PagamentoTecnicos, OPC)
    await flushPromises()
    const t = w.text()
    expect(t).toContain('Pago em 11/12')
    expect(t).toContain('Franck | Campinas - SP')
    expect(t).toContain('R$ 571,00')
    expect(t).toContain('1 para resolver')
    expect(t).toContain('sem técnico identificado')
    expect(t).toContain('À parte · 1 pedido')
    w.unmount()
  })

  it('o grupo aberto diz o que diverge campo a campo e aprova pela rota', async () => {
    const w = mount(PagamentoTecnicos, OPC)
    await flushPromises()
    await w.findAll('button').find((b) => b.text().includes('Franck')).trigger('click')
    const t = w.text()
    expect(t).toContain('Duplicado: OS 12217 também pedida no #8060 em 03/12')
    expect(t).toContain('OS: OS fora do Serviço dos técnicos: 12217')
    expect(t).toContain('da semana de 04/12')
    expect(w.findAll('button').some((b) => b.text() === 'Substituir o #8060')).toBe(true)
    await w.findAll('button').find((b) => b.text() === 'Aprovar').trigger('click')
    await flushPromises()
    expect(estado.posts[0]).toEqual({ caminho: '/api/pagamento-tecnicos/pedido/7354/estado',
                                      corpo: { estado: 'aprovado' } })
    w.unmount()
  })

  it('descartar pede o motivo antes de gravar', async () => {
    const w = mount(PagamentoTecnicos, OPC)
    await flushPromises()
    await w.findAll('button').find((b) => b.text().includes('Franck')).trigger('click')
    await w.findAll('button').find((b) => b.text() === 'Descartar').trigger('click')
    expect(estado.posts).toEqual([])
    await w.find('#pgt-motivo').setValue('pedido em dobro')
    await w.find('form.pgt__motivo').trigger('submit')
    await flushPromises()
    expect(estado.posts[0].corpo).toEqual({ estado: 'descartado', motivo: 'pedido em dobro' })
    w.unmount()
  })

  it('"sem técnico identificado" é só para ver: nenhuma ação', async () => {
    const w = mount(PagamentoTecnicos, OPC)
    await flushPromises()
    await w.findAll('button').find((b) => b.text().includes('sem técnico identificado')).trigger('click')
    expect(w.text()).toContain('Só para ver: sem técnico, não gera pagamento.')
    const nomes = w.findAll('button').map((b) => b.text())
    expect(nomes.some((n) => n === 'Aprovar' || n === 'Descartar' || n.startsWith('Aprovar os'))).toBe(false)
    w.unmount()
  })
})

function quadro() {
  return {
    artefatos: 3, desde: '2026-11-16', escondidos_pela_data: 0, varrido_em: null,
    colunas: [
      { chave: 'movimentacao', total: 1, cards: [{
        tecnico_id: 14262, tecnico_nome: 'Franck', pode_preparar: true,
        total_pagamento: 341, total_km: 0,
        artefatos: [
          { id: 78, numero_os: 17153, valor_pagamento: 271, valor_km: 0, data_os: '16/11/2026 15:35:00',
            cliente: 'MOTO HELP ENTREGAS RAPIDAS LTDA', tipo_nome: 'Retirada', status_str: 'Finalizado' },
          { id: 79, numero_os: 17155, valor_pagamento: 70, valor_km: 0, data_os: '17/11/2026 15:35:00',
            cliente: 'MOTO HELP ENTREGAS RAPIDAS LTDA', tipo_nome: 'Retirada', status_str: 'Finalizado' },
        ] }] },
      { chave: 'preparacao', total: 0, cards: [] },
      { chave: 'validacao', total: 0, cards: [] },
      { chave: 'procfy', total: 0, cards: [] },
      { chave: 'enviado', total: 0, cards: [] },
    ],
  }
}

describe('o Serviço dos técnicos com o pedido do técnico', () => {
  beforeEach(() => {
    estado.quadro = quadro()
    estado.porTecnico = { dia_de_pagamento: '11/12', tecnicos: { 14262: {
      pedido: 'R$ 271,00', pedido_centavos: 27100, aprovado: 'R$ 0,00', aprovado_centavos: 0,
      os_pedidas: [17153], para_resolver: 0, dia_de_pagamento: '11/12' } } }
  })

  it('o card do técnico diz o pedido e quantas OS já foram pedidas', async () => {
    const w = mount(PainelServicoDosTecnicos, OPC)
    await flushPromises()
    expect(w.text()).toContain('pedido R$ 271,00')
    expect(w.text()).toContain('1 de 2 OS pedidas')
    w.unmount()
  })

  it('o Preparar mostra o que vai sem acordo; tirar uma OS prepara só a outra', async () => {
    estado.previa = { pendencias: [{ artefato_id: 79, numero_os: 17155,
                                     texto: 'o técnico não pediu o pagamento desta OS' }],
                      sem_pendencia: [78] }
    const w = mount(PainelServicoDosTecnicos, OPC)
    await flushPromises()
    await w.find('.card__abrir--botao').trigger('click')
    await flushPromises()
    await w.findAll('button').find((b) => b.text().startsWith('Marcar todos')).trigger('click')
    await w.findAll('button').find((b) => b.text().startsWith('Preparar os marcados')).trigger('click')
    await flushPromises()
    expect(w.text()).toContain('Conferir antes de preparar')
    expect(w.text()).toContain('OS 17155: o técnico não pediu o pagamento desta OS')
    expect(estado.posts.map((p) => p.caminho)).toEqual(['/api/pagamento-tecnicos/preparar/previa'])
    await w.find('.prep-aviso__item input').setValue(false)
    await w.findAll('button').find((b) => b.text().startsWith('Concordo, preparar')).trigger('click')
    await flushPromises()
    const prep = estado.posts.find((p) => p.caminho.endsWith('/servico-dos-tecnicos/preparar'))
    expect(prep.corpo).toEqual({ artefatos: [78] })
    w.unmount()
  })

  it('sem pendência o Preparar segue direto', async () => {
    estado.previa = { pendencias: [], sem_pendencia: [78, 79] }
    const w = mount(PainelServicoDosTecnicos, OPC)
    await flushPromises()
    await w.find('.card__abrir--botao').trigger('click')
    await flushPromises()
    await w.findAll('button').find((b) => b.text().startsWith('Marcar todos')).trigger('click')
    await w.findAll('button').find((b) => b.text().startsWith('Preparar os marcados')).trigger('click')
    await flushPromises()
    const prep = estado.posts.find((p) => p.caminho.endsWith('/servico-dos-tecnicos/preparar'))
    expect(prep.corpo).toEqual({ artefatos: [78, 79] })
    w.unmount()
  })
})
