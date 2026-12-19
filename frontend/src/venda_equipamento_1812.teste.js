// @vitest-environment jsdom
/* ============================================================================
   18/12 — VENDA DE EQUIPAMENTO (item 30 d): os três gestos no card aberto e o
   modal "Gerar Venda".
   O que este arquivo prende:
     · Contratual: "Venda lançada" só no card do formulário de compra; sem PDF
       não confirma; o PDF vai por FormData para a rota certa;
     · Operação: o chamado "Compra de equipamento" tem "Gerar Venda" e o
       Finalizar não oferece "Gerar OS";
     · Financeiro: "Venda de Equipamento" na Nova solicitação conclui direto
       (finalizar resolvido), os outros cards continuam indo para "Aguardando
       Datascope + Oficina";
     · o modal: lê, confere, prévia sem confirmar, gera só depois da pergunta.
   ============================================================================ */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ ficha: null, posts: [], gets: [], lido: null }))

vi.mock('./api/cliente.js', () => {
  class ErroDeApi extends Error {}
  return {
    api: {
      get: (caminho) => {
        estado.gets.push(caminho)
        if (caminho.endsWith('/gerar-venda')) return Promise.resolve(estado.lido)
        if (caminho.endsWith('/os')) return Promise.resolve({ agendamentos: [], observacoes: [] })
        return Promise.resolve(estado.ficha)
      },
      post: (caminho, corpo) => {
        estado.posts.push([caminho, corpo])
        if (caminho.endsWith('/gerar-venda/previa')) {
          return Promise.resolve({ operacoes: [{ descricao: 'ENTREGA MATERIAL: 02 ST4305 | VENDA 439' }],
                                   avisos: [] })
        }
        if (caminho.endsWith('/gerar-venda/gerar')) {
          return Promise.resolve({ os_geradas: [17300], card_financeiro: 55, chamado_finalizado: true })
        }
        return Promise.resolve({ ok: true })
      },
      put: () => Promise.resolve({}),
      del: () => Promise.resolve({}),
    },
    definirToken: () => {},
    temToken: () => true,
    quandoPerderSessao: () => {},
    relatarErroDeBotao: () => {},
    ErroDeApi,
  }
})

vi.mock('./estado/sessao.js', () => ({
  sessao: { nome: 'Zz Teste', owner: false, telas: [] },
  codigosPermitidos: { value: new Set() },
  sair: () => {},
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: {}, query: {}, params: {} }),
  useRouter: () => ({ push: () => {}, replace: () => {} }),
}))

import DialogoDeChamado from './componentes/DialogoDeChamado.vue'
import GerarVenda from './componentes/GerarVenda.vue'

const ETAPAS_FIN = [
  { id: 875, titulo: 'Nova solicitação' },
  { id: 879, titulo: 'Aguardando Datascope + Oficina' },
  { id: 883, titulo: 'Atendimento feito' },
]
const ETAPAS_CTR = [{ id: 885, titulo: 'Elaborar contrato' }, { id: 8501, titulo: 'Atendimento feito' }]
const ETAPAS_OP = [{ id: 1, titulo: 'Chamados' }]

async function montar(card, aba, etapas, etapaId) {
  estado.ficha = { card: { ...card, etapa_id: etapaId }, etapas, observacoes: [], historico: [],
                   chamado: null }
  const tela = mount(DialogoDeChamado, {
    props: { card: { desfecho: null, desfecho_em: null, telefone: null, ...card, etapa_id: etapaId },
             aba, rotuloFinalizar: aba ? 'Finalizar' : 'Finalizar Chamado' },
    attachTo: document.body })
  await flushPromises()
  await flushPromises()
  return tela
}
const botao = (tela, texto) => tela.findAll('button').find((b) => b.text().trim() === texto)

let fetchFalso
beforeEach(() => {
  estado.posts = []; estado.gets = []
  fetchFalso = vi.fn(async () => ({ ok: true, status: 201,
    text: async () => JSON.stringify({ ok: true, andou_para: { titulo: 'Atendimento feito' },
                                       chamado_id: 77 }) }))
  vi.stubGlobal('fetch', fetchFalso)
})
afterEach(() => { vi.unstubAllGlobals(); document.body.innerHTML = '' })

describe('Contratual: Venda lançada', () => {
  const COMPRA = { id: 501, slug: 'compra-de-equipamento', cliente: 'Zz Pastelaria Velasco' }

  it('aparece no card de compra e não em outro card do Contratual', async () => {
    expect((await montar(COMPRA, 'PNL_1.5', ETAPAS_CTR, 885)).find('[data-e="venda-lancada"]').exists())
      .toBe(true)
    expect((await montar({ ...COMPRA, slug: 'administrativo' }, 'PNL_1.5', ETAPAS_CTR, 885))
      .find('[data-e="venda-lancada"]').exists()).toBe(false)
  })

  it('sem PDF não confirma; com PDF manda por FormData para a rota do card', async () => {
    const tela = await montar(COMPRA, 'PNL_1.5', ETAPAS_CTR, 885)
    await tela.find('[data-e="venda-lancada"]').trigger('click')
    const confirmar = botao(tela, 'Confirmar e concluir')
    expect(confirmar.attributes('disabled')).toBeDefined()

    const arquivo = new File(['%PDF-1.4'], 'venda 439.pdf', { type: 'application/pdf' })
    const campo = tela.find('input[name="pdf-da-venda"]')
    Object.defineProperty(campo.element, 'files', { value: [arquivo] })
    await campo.trigger('change')
    await botao(tela, 'Confirmar e concluir').trigger('click')
    await flushPromises()

    expect(fetchFalso).toHaveBeenCalledTimes(1)
    const [url, opcoes] = fetchFalso.mock.calls[0]
    expect(url).toBe('/api/paineis/contratual/chamado/501/venda-lancada')
    expect(opcoes.body).toBeInstanceOf(FormData)
    expect(opcoes.body.get('arquivo').name).toBe('venda 439.pdf')
    expect(opcoes.headers['Content-Type']).toBeUndefined()
    expect(tela.text()).toContain('Venda lançada: o pedido foi para Chamados, na Operação.')
  })
})

describe('Operação: Gerar Venda', () => {
  const CHAMADO = { id: 77, titulo: 'Compra de equipamento', origem_card_id: 501 }

  it('o chamado de compra tem Gerar Venda e o Finalizar não oferece Gerar OS', async () => {
    const tela = await montar(CHAMADO, '', ETAPAS_OP, 1)
    expect(tela.find('[data-e="gerar-venda"]').exists()).toBe(true)
    await botao(tela, 'Finalizar Chamado').trigger('click')
    expect(botao(tela, 'Gerar OS')).toBeUndefined()
    expect(botao(tela, 'Não atendido')).toBeDefined()
  })

  it('outro chamado da Operação continua com Gerar OS e sem Gerar Venda', async () => {
    const tela = await montar({ id: 78, titulo: null }, '', ETAPAS_OP, 1)
    expect(tela.find('[data-e="gerar-venda"]').exists()).toBe(false)
    await botao(tela, 'Finalizar Chamado').trigger('click')
    expect(botao(tela, 'Gerar OS')).toBeDefined()
  })
})

describe('Financeiro: Concluir da Venda de Equipamento', () => {
  it('na Nova solicitação conclui direto, finalizando como resolvido', async () => {
    const tela = await montar({ id: 55, titulo: 'Venda de Equipamento', origem_card_id: 501 },
                              'PNL_1.4', ETAPAS_FIN, 875)
    await tela.find('[data-e="concluir"]').trigger('click')
    await flushPromises()
    expect(estado.posts).toContainEqual(
      ['/api/paineis/operacao/chamado/55/finalizar', { desfecho: 'resolvido' }])
    expect(estado.posts.some(([c]) => c.endsWith('/mover'))).toBe(false)
  })

  it('o card comum da Nova solicitação continua indo para Datascope + Oficina', async () => {
    const tela = await montar({ id: 56, titulo: null }, 'PNL_1.4', ETAPAS_FIN, 875)
    await tela.find('[data-e="concluir"]').trigger('click')
    await flushPromises()
    expect(estado.posts).toContainEqual(
      ['/api/paineis/operacao/chamado/56/mover', { para_etapa: 879 }])
  })
})

describe('o modal Gerar Venda', () => {
  const LIDO = {
    pdf: { id: 9, nome: 'venda 439.pdf' },
    venda: { numero: '439', data: '02/12/2026', cliente_documento: '12345678000190', avisos: [],
             item: { codigo: 'ST4305', descricao: 'ST4305 (SKD)', quantidade: '2' },
             produto: { id: 6966, codigo: 'ST4305', descricao: 'ST4305 (SKD)' } },
    cliente: { harmonit: { id: 257686, nome: 'Zz Cliente' }, weso: null, recado: '' },
    pedido: [{ rotulo: 'Rastreadores', valor: '2' }],
  }

  it('lê, confere, mostra a prévia e só gera depois da pergunta', async () => {
    estado.lido = LIDO
    const tela = mount(GerarVenda, { props: { card: { id: 77 } }, attachTo: document.body })
    await flushPromises()
    const texto = () => document.body.textContent
    expect(estado.gets).toContain('/api/paineis/operacao/chamado/77/gerar-venda')
    expect(texto()).toContain('439')
    expect(texto()).toContain('Zz Cliente')
    expect(texto()).toContain('Rastreadores')

    document.querySelector('[data-e="gv-previa"]').click()
    await flushPromises()
    expect(estado.posts[0]).toEqual(['/api/paineis/operacao/chamado/77/gerar-venda/previa',
      { cliente_id: 257686, produto_servico_id: 6966, numero: '439',
        item: LIDO.venda.item }])
    expect(texto()).toContain('ENTREGA MATERIAL: 02 ST4305 | VENDA 439')
    expect(estado.posts.some(([c]) => c.endsWith('/gerar'))).toBe(false)

    document.querySelector('[data-e="gv-gerar"]').click()
    await flushPromises()
    expect(estado.posts.some(([c]) => c.endsWith('/gerar'))).toBe(false)
    document.querySelector('[data-e="gv-confirmar"]').click()
    await flushPromises()
    expect(estado.posts.at(-1)[0]).toBe('/api/paineis/operacao/chamado/77/gerar-venda/gerar')
    expect(texto()).toContain('OS de venda 17300')
    expect(texto()).toContain('Venda de Equipamento')
    expect(tela.emitted('gerada')).toBeTruthy()
    tela.unmount()
  })

  it('produto que não casou trava a prévia e diz para usar a tela do FPSL', async () => {
    estado.lido = { ...LIDO, venda: { ...LIDO.venda, produto: null } }
    const tela = mount(GerarVenda, { props: { card: { id: 77 } }, attachTo: document.body })
    await flushPromises()
    expect(document.querySelector('[data-e="gv-previa"]').disabled).toBe(true)
    expect(document.body.textContent).toContain('tela Operações do FPSL')
    tela.unmount()
  })
})
