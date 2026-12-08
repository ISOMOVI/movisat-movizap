/*
 * @vitest-environment jsdom
 */

/* ============================================================================
   PNL_1.1 — o "Mover para" do card aberto e as etapas NOSSAS (08/12/2026)
   ----------------------------------------------------------------------------
   🚨 O DEFEITO, MEDIDO NO LOG: tres `POST /api/paineis/operacao/mover -> 422`
   (07/12 14:58, 08/12 09:20 e 14:49), em 9-14 ms, sem nenhuma chamada ao
   Harmonit. A lista do card aberto oferecia as colunas que sao etapas NOSSAS
   (`Chamados`, `Servico Realizado`, `situacao_id` nulo) com `:value` nulo; a
   opcao sem `value` devolve o TITULO, `Number(titulo)` e `NaN`, o JSON leva
   `null`, e a rota recusa a validacao.

   O arrasto ja tinha a guarda certa (`soltarNaColuna`): etapa nossa vai pela
   `/etapa-nossa`, e `Chamados` nao recebe OS. Estas travas prendem a MESMA
   guarda na lista -- o gesto de teclado, que e o caminho acessivel.

   ⚠️ O contrato das situacoes do ERP NAO MUDOU: o valor continua sendo o
   numero da situacao, e as travas do `painel_2210.teste.js` seguem valendo.
   ============================================================================ */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = { quadro: null, postado: [], resposta: null }

vi.mock('../src/api/cliente.js', () => ({}))
vi.mock('./api/cliente.js', () => ({
  api: {
    get: async (caminho) => {
      if (String(caminho).includes('/passagens')) return { passagens: [] }
      if (String(caminho).includes('/ficha')) return {}
      return estado.quadro
    },
    post: async (caminho, corpo) => {
      estado.postado.push([caminho, corpo])
      return estado.resposta ?? { ok: true }
    },
  },
  quandoPerderSessao: () => {},
  definirToken: () => {},
  temToken: () => false,
  relatarErroDeBotao: () => {},
  ErroDeApi: class extends Error {},
}))

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: () => {} }),
  useRoute: () => ({ query: {} }),
}))

import PainelOperacao from './telas/PainelOperacao.vue'

const SITUACOES = [
  [38, 'Novo Solicitação 1ª'], [16487, 'Pendente de ação da Movisat'],
  [251, 'Configurar equipamentos e Sistemas'], [16488, 'Entrega de materiais prontos'],
  [677, 'Enviar por correio/transportadora'],
  [15747, 'Aguardando recebimento via correio/transportadora'],
  [15797, 'Rescisão Aguardando Aviso Prévio'], [890, 'Agendar serviço'],
  [16489, 'Confirmação agendamento'], [1316, 'Serviço Agendado'],
  [15696, 'Aguardando devolução de equipamento'],
  [16490, 'Analise de Equipamentos Retornados'], [15694, 'Atendimento finalizado'],
  [16491, 'Não atendido'], [15746, 'Financeiro'], [15695, 'Pós venda'],
  [16492, 'Contratual'],
]

const CHAMADOS = { chave: 'e501', titulo: 'Chamados', situacao_id: null, etapa_id: 501 }
const SERVICO_REALIZADO = { chave: 'e502', titulo: 'Serviço Realizado',
                            situacao_id: null, etapa_id: 502 }

function quadroComEtapasNossas() {
  const card = {
    id: 7, formulario: 'Suporte', slug: 'suporte', criada_em: '2026-12-08T09:00:00-03:00',
    estado: 'nova', cliente: 'Cliente de exemplo', resumo: 'zz · prova', anexos: 0,
    os_id: 555, numero_ordem: 17099, situacao_id: 38, situacao_em: null,
    etapa_desde: null, observacoes: 0, prioridade: null, prioridade_nome: null,
  }
  const colunas = [
    { ...CHAMADOS, nota: null, cards: [] },
    ...SITUACOES.map(([sid, titulo]) => ({
      chave: `s${sid}`, titulo, situacao_id: sid, nota: null,
      cards: sid === 38 ? [card] : [],
    })),
  ]
  /* `Servico Realizado` entra ENTRE a 1316 e a 15694, como no quadro real. */
  colunas.splice(colunas.findIndex(c => c.situacao_id === 15694), 0,
                 { ...SERVICO_REALIZADO, nota: null, cards: [] })
  for (const c of colunas) c.total = c.cards.length
  return {
    painel: 'operacao', titulo: 'Operação', colunas,
    total: 1, pode_mover: true, ponte_respondeu: true, busca: null, ordem: 'prazo',
    filtro_casou_por: null, ordens: ['prazo'], ponte_motivo: null,
    desde: '2026-11-10', so_abertas: true,
    fora_do_quadro: { sem_os: 0, situacao_fora: 0, situacoes: [],
                      os_falhou: 0, os_falhou_chamados: 0, os_falhou_em: null },
  }
}

function selectMoverPara(tela) {
  return tela.findAll('.faixa__campo')
    .find((l) => l.text().includes('Mover para'))
    ?.find('select')
}

async function abrirCard() {
  estado.quadro = quadroComEtapasNossas()
  const tela = mount(PainelOperacao)
  await flushPromises()
  await tela.find('.card__os').trigger('click')
  await flushPromises()
  return tela
}

beforeEach(() => {
  estado.postado = []
  estado.resposta = null
})

describe('o "Mover para" do card aberto e as etapas nossas', () => {
  it('🚨 a lista NAO oferece "Chamados" para card de OS', async () => {
    const sel = selectMoverPara(await abrirCard())
    const titulos = sel.findAll('option').map((o) => o.text())
    expect(titulos).not.toContain('Chamados')
    expect(titulos).toContain('Serviço Realizado')
    expect(sel.findAll('option')).toHaveLength(18)
  })

  it('🚨 toda opcao tem VALOR -- nenhuma devolve o titulo', async () => {
    const sel = selectMoverPara(await abrirCard())
    for (const o of sel.findAll('option')) {
      expect(o.attributes('value')).toBeTruthy()
    }
    const servico = sel.findAll('option').find((o) => o.text() === 'Serviço Realizado')
    expect(servico.attributes('value')).toBe('etapa:502')
  })

  it('🚨 escolher "Serviço Realizado" vai pela rota da ETAPA NOSSA, nao pela /mover',
     async () => {
    const tela = await abrirCard()
    await selectMoverPara(tela).setValue('etapa:502')
    await flushPromises()
    expect(estado.postado).toEqual([
      ['/api/paineis/operacao/etapa-nossa', { numero_os: 17099, etapa_id: 502 }],
    ])
  })

  it('🚨 nenhum caminho da lista manda situacao nula para a /mover', async () => {
    const tela = await abrirCard()
    for (const valor of ['etapa:502', '1316']) {
      await selectMoverPara(tela).setValue(valor)
      await flushPromises()
      if (!selectMoverPara(tela)) {
        await tela.find('.card__os').trigger('click')
        await flushPromises()
      }
    }
    const paraMover = estado.postado.filter(([c]) => c === '/api/paineis/operacao/mover')
    expect(paraMover.length).toBeGreaterThan(0)
    for (const [, corpo] of paraMover) {
      expect(Number.isInteger(corpo.para_situacao)).toBe(true)
    }
  })

  it('situacao do ERP continua indo pela /mover com a trava de concorrencia', async () => {
    const tela = await abrirCard()
    await selectMoverPara(tela).setValue('1316')
    await flushPromises()
    expect(estado.postado).toEqual([
      ['/api/paineis/operacao/mover',
       { numero_os: 17099, para_situacao: 1316, situacao_esperada: 38 }],
    ])
  })
})
