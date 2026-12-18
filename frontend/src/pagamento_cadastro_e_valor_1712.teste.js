// @vitest-environment jsdom
/* 17/12/2026 — auditoria do Financeiro, dele: *"não pode aprovar técnico sem cadastro na etapa anterior"* e
   *"quando o pedido é aprovado, o pedido é aprovado portanto o dele segue"*.
   A coluna Pagamento técnicos: (1) grupo de técnico SEM cadastro no Harmonit não oferece aprovação e diz por quê;
   (2) aprovado com valor diferente do ERP, a tela diz em que OS o valor do pedido foi gravado. */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ grupos: null, porTecnico: null, previa: null,
                                    quadro: null, posts: [], gets: [], resposta: null }))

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
        if (estado.resposta) return Promise.resolve(estado.resposta)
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
  estado.resposta = null
})

const OPC = { attachTo: document.body, global: { stubs: { teleport: true } } }
const botao = (w, texto) => w.findAll('button').find((b) => b.text() === texto)
const comeca = (w, texto) => w.findAll('button').find((b) => b.text().startsWith(texto))

describe('técnico sem cadastro no Harmonit não se aprova', () => {
  beforeEach(() => {
    estado.grupos.grupos[0].harmonit_tecnico_id = null
    estado.grupos.grupos[0].tecnico = 'Bruno de Góis | Barueri - SP'
  })

  it('os três botões de aprovar ficam travados e a tela diz por quê', async () => {
    const w = mount(PagamentoTecnicos, OPC)
    await flushPromises()
    await w.findAll('button').find((b) => b.text().includes('Bruno de Góis')).trigger('click')
    expect(w.find('[data-e="sem-cadastro"]').text()).toBe('Técnico sem cadastro no Harmonit: cadastre o técnico para poder aprovar.')
    expect(botao(w, 'Aprovar').attributes('disabled')).toBeDefined()
    expect(botao(w, 'Aprovar com justificativa').attributes('disabled')).toBeDefined()
    expect(comeca(w, 'Aprovar os').attributes('disabled')).toBeDefined()
    await botao(w, 'Aprovar').trigger('click')
    await flushPromises()
    expect(estado.posts).toEqual([])
    w.unmount()
  })

  it('devolver e descartar continuam à mão', async () => {
    const w = mount(PagamentoTecnicos, OPC)
    await flushPromises()
    await w.findAll('button').find((b) => b.text().includes('Bruno de Góis')).trigger('click')
    expect(botao(w, 'Devolver').attributes('disabled')).toBeUndefined()
    expect(botao(w, 'Descartar').attributes('disabled')).toBeUndefined()
    w.unmount()
  })
})

describe('técnico com cadastro segue como era', () => {
  it('nada travado e nenhum aviso de cadastro', async () => {
    const w = mount(PagamentoTecnicos, OPC)
    await flushPromises()
    await w.findAll('button').find((b) => b.text().includes('Franck')).trigger('click')
    expect(w.find('[data-e="sem-cadastro"]').exists()).toBe(false)
    expect(botao(w, 'Aprovar').attributes('disabled')).toBeUndefined()
    w.unmount()
  })

  it('aprovado com valor diferente: a tela diz em que OS o valor do pedido foi gravado', async () => {
    estado.resposta = { ok: true, id: 8061, estado: 'aprovado',
                        valor_na_os: { os: [{ numero_os: 12217, pagamento_centavos: 4000, km_centavos: 1470, mudou: true }] } }
    const w = mount(PagamentoTecnicos, OPC)
    await flushPromises()
    await w.findAll('button').find((b) => b.text().includes('Franck')).trigger('click')
    await botao(w, 'Aprovar com justificativa').trigger('click')
    await w.find('#pgt-motivo').setValue('visita improdutiva')
    await w.find('form.pgt__motivo').trigger('submit')
    await flushPromises()
    expect(estado.posts[0].corpo).toEqual({ estado: 'aprovado', motivo: 'visita improdutiva' })
    expect(w.find('.pgt__ok').text()).toBe('#8061 aprovado com justificativa. Valor do pedido gravado na OS 12217.')
    w.unmount()
  })

  it('aprovado sem gravação na OS: a frase de sempre', async () => {
    estado.resposta = { ok: true, id: 7354, estado: 'aprovado', valor_na_os: null }
    const w = mount(PagamentoTecnicos, OPC)
    await flushPromises()
    await w.findAll('button').find((b) => b.text().includes('Franck')).trigger('click')
    await botao(w, 'Aprovar').trigger('click')
    await flushPromises()
    expect(w.find('.pgt__ok').text()).toBe('#7354 aprovado.')
    w.unmount()
  })
})
