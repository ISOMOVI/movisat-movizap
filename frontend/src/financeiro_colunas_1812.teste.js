// @vitest-environment jsdom
/* ============================================================================
   18/12 — FINANCEIRO: "Concluir" na "Nova solicitação" e "Finalizar" que só
   confirma na coluna "Dados corretos" (lista dele de 17/12; migração 161).
   ----------------------------------------------------------------------------
   O que este arquivo prende:
     · o "Concluir" existe SÓ no Financeiro e SÓ na "Nova solicitação", e move
       o card para a coluna "Aguardando Datascope + Oficina" achada PELO TÍTULO;
     · sem a coluna de destino o botão não aparece (gesto que falharia);
     · em "Dados corretos" o Finalizar pergunta uma coisa só e grava `resolvido`;
     · nas outras colunas e nas outras abas a pergunta de sempre continua.
   ============================================================================ */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ ficha: null, posts: [] }))

vi.mock('./api/cliente.js', () => {
  class ErroDeApi extends Error {}
  return {
    api: {
      get: (caminho) => (caminho.endsWith('/os')
        ? Promise.resolve({ numero_os: 17134, agendamentos: [], observacoes: [] })
        : Promise.resolve(estado.ficha)),
      post: (caminho, corpo) => {
        estado.posts.push([caminho, corpo])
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

const ETAPAS = [
  { id: 875, titulo: 'Nova solicitação' },
  { id: 878, titulo: 'Aguardando Aviso Prévio' },
  { id: 879, titulo: 'Aguardando Datascope + Oficina' },
  { id: 9001, titulo: 'Dados corretos' },
  { id: 883, titulo: 'Atendimento feito' },
  { id: 884, titulo: 'Não atendido' },
]

function fichaNa(etapaId, etapas = ETAPAS) {
  return { card: { id: 2645, etapa_id: etapaId, desfecho: null, desfecho_em: null },
           etapas, observacoes: [], historico: [], chamado: null }
}

function oCard(etapaId, extra = {}) {
  return { id: 2645, etapa_id: etapaId, numero_os: 17134, numero_ordem: null,
           cliente: 'Zz Pastelaria Velasco', desfecho: null, desfecho_em: null,
           telefone: null, ...extra }
}

async function montar(etapaId, aba = 'PNL_1.4', etapas = ETAPAS) {
  estado.ficha = fichaNa(etapaId, etapas)
  const tela = mount(DialogoDeChamado, {
    props: { card: oCard(etapaId), aba, rotuloFinalizar: 'Finalizar' } })
  await flushPromises()
  await flushPromises()
  return tela
}

const botao = (tela, texto) => tela.findAll('button')
  .find((b) => b.text().trim() === texto)

beforeEach(() => { estado.posts = [] })

describe('Financeiro: Concluir na Nova solicitação', () => {
  it('aparece na Nova solicitação e move para Aguardando Datascope + Oficina', async () => {
    const tela = await montar(875)
    const concluir = tela.find('[data-e="concluir"]')
    expect(concluir.exists()).toBe(true)
    expect(concluir.text().trim()).toBe('Concluir')
    await concluir.trigger('click')
    await flushPromises()
    expect(estado.posts).toContainEqual(
      ['/api/paineis/operacao/chamado/2645/mover', { para_etapa: 879 }])
  })

  it('não aparece nas outras colunas do Financeiro', async () => {
    for (const etapa of [878, 879, 9001]) {
      const tela = await montar(etapa)
      expect(tela.find('[data-e="concluir"]').exists()).toBe(false)
    }
  })

  it('não aparece em outra aba, mesmo numa coluna com o mesmo nome', async () => {
    const tela = await montar(875, 'PNL_1.5')
    expect(tela.find('[data-e="concluir"]').exists()).toBe(false)
  })

  it('sem a coluna de destino o botão não aparece', async () => {
    const semDestino = ETAPAS.filter((e) => e.id !== 879)
    const tela = await montar(875, 'PNL_1.4', semDestino)
    expect(tela.find('[data-e="concluir"]').exists()).toBe(false)
  })

  it('card finalizado não tem Concluir', async () => {
    estado.ficha = fichaNa(875)
    const tela = mount(DialogoDeChamado, {
      props: { card: oCard(875, { desfecho: 'resolvido' }), aba: 'PNL_1.4' } })
    await flushPromises()
    expect(tela.find('[data-e="concluir"]').exists()).toBe(false)
  })
})

describe('Financeiro: Finalizar na coluna Dados corretos', () => {
  it('pergunta só a confirmação e grava resolvido', async () => {
    const tela = await montar(9001)
    await botao(tela, 'Finalizar').trigger('click')
    const pergunta = tela.find('[data-e="confirmar-dados-corretos"]')
    expect(pergunta.exists()).toBe(true)
    expect(pergunta.text()).toContain('Atendimento feito')
    expect(botao(tela, 'Não atendido')).toBeUndefined()
    expect(botao(tela, 'Não resolvido')).toBeUndefined()
    await botao(tela, 'Confirmar').trigger('click')
    await flushPromises()
    expect(estado.posts).toContainEqual(
      ['/api/paineis/operacao/chamado/2645/finalizar', { desfecho: 'resolvido' }])
  })

  it('Cancelar não grava nada', async () => {
    const tela = await montar(9001)
    await botao(tela, 'Finalizar').trigger('click')
    await botao(tela, 'Cancelar').trigger('click')
    expect(estado.posts).toEqual([])
    expect(tela.find('[data-e="confirmar-dados-corretos"]').exists()).toBe(false)
  })

  it('nas outras colunas a pergunta de sempre continua, com Não atendido', async () => {
    const tela = await montar(879)
    await botao(tela, 'Finalizar').trigger('click')
    expect(tela.find('[data-e="confirmar-dados-corretos"]').exists()).toBe(false)
    expect(botao(tela, 'Resolvido')).toBeDefined()
    expect(botao(tela, 'Não atendido')).toBeDefined()
  })

  it('fora do Financeiro, uma coluna chamada Dados corretos não muda a pergunta', async () => {
    const tela = await montar(9001, 'PNL_1.5')
    await botao(tela, 'Finalizar').trigger('click')
    expect(tela.find('[data-e="confirmar-dados-corretos"]').exists()).toBe(false)
  })
})
