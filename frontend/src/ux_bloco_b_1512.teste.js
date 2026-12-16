/**
 * @vitest-environment jsdom
 *
 * UX, bloco B (15/12/2026) — itens 1, 6 e 14 de `docs/ux_apuracao_151226.md`, aprovados por ele.
 *
 * 📏 Medido antes: mover passou de 1 s em 75 ocasiões numa semana; o quadro da Operação
 * tinha 5.763 px para 2 cards abertos; cada coluna vazia repetia "solte um card aqui...".
 *
 * O que se prova, nas duas telas de painel (`PainelOperacao` e `PainelAba`):
 *   · item 1: ao soltar, o card JÁ está na coluna nova, com a marca "gravando", ANTES de o
 *     servidor responder; recusa (`ok: false`, sem erro) e falha devolvem o card à coluna de
 *     origem com o aviso — mesmo quando a releitura do quadro também falha;
 *   · item 6: a coluna sem card é faixa estreita, CONTINUA com corpo e alvo de soltar (a regra
 *     dele: "sem as colunas, arrastar o card não vai para lugar algum"), alarga no clique e
 *     quando um card passa por cima, e só volta quando o arrasto termina;
 *   · item 14: a frase "solte um card aqui" não existe mais.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({
  quadro: null, postado: [], falharGet: false, soltar: null,
  sessao: { nome: 'Iago', owner: true, telas: [], usuario: { owner: true } },
  rota: { meta: { codigo: 'PNL_1.7', aba: 'PNL_1.7' }, query: {}, params: {} },
}))

vi.mock('./api/cliente.js', () => {
  class ErroDeApi extends Error {}
  return {
    api: {
      get: (caminho) => {
        if (estado.falharGet) return Promise.reject(new Error('rede'))
        if (String(caminho).includes('/passagens')) return Promise.resolve({ passagens: [] })
        return Promise.resolve(estado.quadro)
      },
      /* 🚨 O `post` fica PENDENTE até o teste soltar: é o que deixa medir a tela ANTES da resposta. */
      post: (caminho, corpo) => {
        estado.postado.push([caminho, corpo])
        return new Promise((resolve, reject) => { estado.soltar = { resolve, reject, ErroDeApi } })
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
  sessao: estado.sessao,
  codigosPermitidos: { value: new Set(['PNL_1.7', 'PNL_1.1']) },
  sair: () => {},
}))

vi.mock('vue-router', () => ({
  useRoute: () => estado.rota,
  useRouter: () => ({ push: () => {}, replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

import PainelAba from './telas/PainelAba.vue'
import PainelOperacao from './telas/PainelOperacao.vue'

const DADOS = { dataTransfer: { setData: () => {} } }
const titulosDosCards = (coluna) => coluna.findAll('.card').length

beforeEach(() => {
  estado.postado = []
  estado.falharGet = false
  estado.soltar = null
  estado.rota = { meta: { codigo: 'PNL_1.7', aba: 'PNL_1.7' }, query: {}, params: {} }
})

/* ───────────────────────────── PainelOperacao ───────────────────────────── */
const SITUACOES = [[38, 'Novo Solicitação 1ª'], [890, 'Agendar serviço'], [1316, 'Serviço Agendado'], [16492, 'Contratual']]
const cardOS = (extra = {}) => ({
  id: 7, formulario: 'Suporte', slug: 'suporte', criada_em: '2026-10-22T14:02:00-03:00', estado: 'nova',
  cliente: 'Cliente de exemplo', resumo: 'zz · prova', anexos: 0, os_id: 555, numero_ordem: 17099,
  situacao_id: 38, situacao_em: null, etapa_desde: null, observacoes: 0, prioridade: null, prioridade_nome: null, ...extra,
})
function quadroOp(cards = {}) {
  const colunas = SITUACOES.map(([sid, titulo]) => ({ chave: `s${sid}`, titulo, situacao_id: sid, nota: null, cards: cards[`s${sid}`] || [] }))
  for (const c of colunas) c.total = c.cards.length
  return { painel: 'operacao', titulo: 'Operação', colunas, total: colunas.reduce((s, c) => s + c.total, 0), pode_mover: true,
    ponte_respondeu: true, busca: null, ordem: 'prazo', filtro_casou_por: null, ordens: ['prazo'], ponte_motivo: null,
    desde: '2026-10-24', so_abertas: true,
    fora_do_quadro: { sem_os: 0, situacao_fora: 0, situacoes: [], os_falhou: 0, os_falhou_chamados: 0, os_falhou_em: null } }
}
async function abrirOp(cards) {
  estado.quadro = quadroOp(cards)
  const tela = mount(PainelOperacao)
  await flushPromises()
  return tela
}
const colunaOp = (tela, titulo) => tela.findAll('.coluna').find((c) => c.find('.coluna__nome').text() === titulo)

describe('Operação — item 6: a coluna vazia é faixa estreita, e continua sendo destino', () => {
  it('a vazia é estreita, TEM corpo e alvo de soltar, e não traz frase; a que tem card, não', async () => {
    const tela = await abrirOp({ s38: [cardOS()] })
    const vazia = colunaOp(tela, 'Agendar serviço')
    expect(vazia.classes()).toContain('coluna--estreita')
    expect(vazia.classes()).not.toContain('coluna--fechada')
    expect(vazia.find('.coluna__corpo').exists()).toBe(true)
    expect(vazia.find('.coluna__alvo-vazio').exists()).toBe(true)
    expect(vazia.find('.coluna__conta').text()).toBe('0')
    expect(vazia.find('.coluna__botao').attributes('title')).toBe('Agendar serviço')
    expect(colunaOp(tela, 'Novo Solicitação 1ª').classes()).not.toContain('coluna--estreita')
    expect(tela.text()).not.toContain('solte um card aqui')
  })

  it('o clique no título alarga e estreita de novo, sem nunca tirar o corpo', async () => {
    const tela = await abrirOp({ s38: [cardOS()] })
    const vazia = colunaOp(tela, 'Agendar serviço')
    await vazia.find('.coluna__botao').trigger('click')
    expect(vazia.classes()).not.toContain('coluna--estreita')
    expect(vazia.find('.coluna__botao').attributes('aria-expanded')).toBe('true')
    expect(vazia.find('.coluna__corpo').exists()).toBe(true)
    await vazia.find('.coluna__botao').trigger('click')
    expect(vazia.classes()).toContain('coluna--estreita')
    expect(vazia.find('.coluna__corpo').exists()).toBe(true)
  })

  it('alarga quando um card passa por cima, e só volta quando o arrasto termina', async () => {
    const tela = await abrirOp({ s38: [cardOS()] })
    const a = colunaOp(tela, 'Agendar serviço'), b = colunaOp(tela, 'Serviço Agendado')
    await a.trigger('dragenter')
    expect(a.classes(), 'sem card na mão, passar o mouse não alarga').toContain('coluna--estreita')
    await tela.find('.card').trigger('dragstart', DADOS)
    await a.trigger('dragenter')
    expect(a.classes()).not.toContain('coluna--estreita')
    expect(b.classes()).toContain('coluna--estreita')
    await a.trigger('dragleave')
    await b.trigger('dragover')
    expect(a.classes(), 'a que alargou não encolhe no meio do arrasto').not.toContain('coluna--estreita')
    expect(b.classes()).not.toContain('coluna--estreita')
    await tela.find('.card').trigger('dragend')
    expect(a.classes()).toContain('coluna--estreita')
    expect(b.classes()).toContain('coluna--estreita')
  })
})

describe('Operação — item 1: o card anda na hora e volta se a gravação falhar', () => {
  async function arrastarPara(tela, titulo) {
    await tela.find('.card').trigger('dragstart', DADOS)
    await colunaOp(tela, titulo).trigger('drop')
  }

  it('ANTES da resposta o card já está na coluna nova, com "gravando"; o pedido leva a situação de antes', async () => {
    const tela = await abrirOp({ s38: [cardOS()] })
    await arrastarPara(tela, 'Agendar serviço')
    expect(estado.soltar, 'o pedido saiu e ainda não voltou').not.toBeNull()
    expect(titulosDosCards(colunaOp(tela, 'Agendar serviço'))).toBe(1)
    expect(titulosDosCards(colunaOp(tela, 'Novo Solicitação 1ª'))).toBe(0)
    expect(colunaOp(tela, 'Agendar serviço').find('.card__gravando').text()).toBe('gravando…')
    expect(colunaOp(tela, 'Agendar serviço').find('.coluna__conta').text()).toBe('1')
    expect(colunaOp(tela, 'Novo Solicitação 1ª').find('.coluna__conta').text()).toBe('0')
    expect(estado.postado[0]).toEqual(['/api/paineis/operacao/mover', { numero_os: 17099, para_situacao: 890, situacao_esperada: 38 }])
    estado.quadro = quadroOp({ s890: [cardOS({ situacao_id: 890 })] })
    estado.soltar.resolve({ ok: true })
    await flushPromises()
    expect(titulosDosCards(colunaOp(tela, 'Agendar serviço'))).toBe(1)
    expect(tela.find('.card__gravando').exists()).toBe(false)
    expect(tela.find('[role="alert"]').exists()).toBe(false)
  })

  it('🚨 recusa SEM erro (`ok: false`): o card volta e o motivo aparece — mesmo se a releitura falhar', async () => {
    const tela = await abrirOp({ s38: [cardOS()] })
    await arrastarPara(tela, 'Agendar serviço')
    expect(titulosDosCards(colunaOp(tela, 'Agendar serviço'))).toBe(1)
    estado.falharGet = true
    estado.soltar.resolve({ ok: false, motivo: 'A OS mudou de situação no Harmonit.' })
    await flushPromises()
    expect(titulosDosCards(colunaOp(tela, 'Novo Solicitação 1ª'))).toBe(1)
    expect(titulosDosCards(colunaOp(tela, 'Agendar serviço'))).toBe(0)
    expect(colunaOp(tela, 'Novo Solicitação 1ª').find('.coluna__conta').text()).toBe('1')
    expect(tela.find('.card__gravando').exists()).toBe(false)
    expect(tela.text()).toContain('A OS mudou de situação no Harmonit.')
  })

  it('🚨 falha da chamada: o card volta e o aviso aparece', async () => {
    const tela = await abrirOp({ s38: [cardOS()] })
    await arrastarPara(tela, 'Serviço Agendado')
    expect(titulosDosCards(colunaOp(tela, 'Serviço Agendado'))).toBe(1)
    estado.falharGet = true
    estado.soltar.reject(new estado.soltar.ErroDeApi('O servidor não respondeu.'))
    await flushPromises()
    expect(titulosDosCards(colunaOp(tela, 'Novo Solicitação 1ª'))).toBe(1)
    expect(titulosDosCards(colunaOp(tela, 'Serviço Agendado'))).toBe(0)
    expect(tela.text()).toContain('O servidor não respondeu.')
  })
})

/* ─────────────────────────────── PainelAba ──────────────────────────────── */
const cardAba = (extra = {}) => ({
  id: 9001, origem: 'chamado', etapa_id: 7547, solicitacao_id: 7001, formulario: 'Sugestão de compras', slug: 'compras',
  criada_em: '2026-11-27T14:30:00-03:00', estado: null, cliente: 'Iago Vannucci', cliente_id: null, resumo: 'Cabo de rede cat6',
  anexos: 0, numero_os: null, os_id: null, numero_ordem: null, situacao_id: null, situacao_em: null, tipo_nome: null,
  status_str: null, finalizada: null, placas: [], tecnicos: [], visto_em: null, etapa_desde: '2026-11-27T14:30:00-03:00',
  prazo: null, observacoes: 0, prioridade: null, prioridade_nome: null, termo: null, termo_a_mao: false, termo_por_nome: null,
  termo_em: null, desfecho: null, desfecho_em: null, desfecho_rotulo: null, desfecho_por: null, telefone: null, ...extra,
})
const ETAPAS = [[7547, 'Nova solicitação'], [7786, 'Em cotação'], [7785, 'Aprovado']]
function quadroAba(cards = {}) {
  const colunas = ETAPAS.map(([id, titulo]) => ({ chave: `e${id}`, titulo, situacao_id: null, etapa_id: id, final: false, nota: null, cards: cards[id] || [] }))
  for (const c of colunas) c.total = c.cards.length
  return { painel: 'compras', aba: 'PNL_1.7', titulo: 'Compras', abas: [{ codigo_tela: 'PNL_1.7', titulo: 'Compras' }], colunas,
    total: colunas.reduce((s, c) => s + c.total, 0), pode_mover: true, fora_do_quadro: {}, etapas: ETAPAS.map(([id, titulo]) => ({ id, titulo })), desfechos: [] }
}
async function abrirAba(cards) {
  estado.quadro = quadroAba(cards)
  const tela = mount(PainelAba)
  await flushPromises(); await flushPromises()
  return tela
}
const colunaAba = (tela, titulo) => tela.findAll('.coluna').find((c) => c.find('.coluna__nome').text() === titulo)

describe('Abas (Compras, Pós-venda, Financeiro, Contratual) — itens 6 e 1', () => {
  it('a coluna vazia é faixa estreita e só diz "Vazia." depois de alargada', async () => {
    const tela = await abrirAba({ 7547: [cardAba()] })
    const vazia = colunaAba(tela, 'Em cotação')
    expect(vazia.classes()).toContain('coluna--estreita')
    expect(vazia.text()).not.toContain('Vazia.')
    expect(colunaAba(tela, 'Nova solicitação').classes()).not.toContain('coluna--estreita')
    await vazia.find('.coluna__botao').trigger('click')
    expect(vazia.classes()).not.toContain('coluna--estreita')
    expect(vazia.text()).toContain('Vazia.')
  })

  it('a PRIMEIRA coluna (a fila de trabalho) nunca vira faixa, mesmo vazia — nas duas telas', async () => {
    const aba = await abrirAba({})
    expect(colunaAba(aba, 'Nova solicitação').classes()).not.toContain('coluna--estreita')
    expect(colunaAba(aba, 'Nova solicitação').text()).toContain('Vazia.')
    expect(colunaAba(aba, 'Em cotação').classes()).toContain('coluna--estreita')
    const op = await abrirOp({})
    expect(colunaOp(op, 'Novo Solicitação 1ª').classes()).not.toContain('coluna--estreita')
    expect(colunaOp(op, 'Agendar serviço').classes()).toContain('coluna--estreita')
  })

  it('alarga quando o card passa por cima e volta quando o arrasto termina', async () => {
    const tela = await abrirAba({ 7547: [cardAba()] })
    const vazia = colunaAba(tela, 'Aprovado')
    await tela.find('.card').trigger('dragstart', DADOS)
    await vazia.trigger('dragover')
    expect(vazia.classes()).not.toContain('coluna--estreita')
    await tela.find('.card').trigger('dragend')
    expect(vazia.classes()).toContain('coluna--estreita')
  })

  it('o card anda na hora, com "gravando", e fica quando o servidor confirma', async () => {
    const tela = await abrirAba({ 7547: [cardAba()] })
    await tela.find('.card').trigger('dragstart', DADOS)
    await colunaAba(tela, 'Em cotação').trigger('drop')
    expect(estado.postado[0]).toEqual(['/api/paineis/operacao/chamado/9001/mover', { para_etapa: 7786 }])
    expect(titulosDosCards(colunaAba(tela, 'Em cotação'))).toBe(1)
    expect(titulosDosCards(colunaAba(tela, 'Nova solicitação'))).toBe(0)
    expect(colunaAba(tela, 'Em cotação').find('.card__gravando').text()).toBe('gravando…')
    estado.quadro = quadroAba({ 7786: [cardAba({ etapa_id: 7786 })] })
    estado.soltar.resolve({ id: 9001, etapa_id: 7786 })
    await flushPromises(); await flushPromises()
    expect(titulosDosCards(colunaAba(tela, 'Em cotação'))).toBe(1)
    expect(tela.find('.card__gravando').exists()).toBe(false)
  })

  it('🚨 falha: o card volta para a coluna de origem, com o aviso do servidor', async () => {
    const tela = await abrirAba({ 7547: [cardAba()] })
    await tela.find('.card').trigger('dragstart', DADOS)
    await colunaAba(tela, 'Em cotação').trigger('drop')
    expect(titulosDosCards(colunaAba(tela, 'Em cotação'))).toBe(1)
    estado.soltar.reject(new estado.soltar.ErroDeApi('Esta etapa não aceita este card.'))
    await flushPromises()
    expect(titulosDosCards(colunaAba(tela, 'Nova solicitação'))).toBe(1)
    expect(titulosDosCards(colunaAba(tela, 'Em cotação'))).toBe(0)
    expect(colunaAba(tela, 'Em cotação').classes()).toContain('coluna--estreita')
    expect(tela.find('[role="alert"]').text()).toContain('Esta etapa não aceita este card.')
  })

  it('🚨 recusa SEM erro (`ok: false`) também devolve o card', async () => {
    const tela = await abrirAba({ 7547: [cardAba()] })
    await tela.find('.card').trigger('dragstart', DADOS)
    await colunaAba(tela, 'Aprovado').trigger('drop')
    estado.soltar.resolve({ ok: false, motivo: 'Card arquivado não se move.' })
    await flushPromises()
    expect(titulosDosCards(colunaAba(tela, 'Nova solicitação'))).toBe(1)
    expect(titulosDosCards(colunaAba(tela, 'Aprovado'))).toBe(0)
    expect(tela.find('[role="alert"]').text()).toContain('Card arquivado não se move.')
  })
})
