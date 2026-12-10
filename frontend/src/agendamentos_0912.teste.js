/**
 * @vitest-environment jsdom
 *
 * `ATD_7.1` — o desenho de 09/12. 🔵 Dele: *"tela de agendamentos ... precisa
 * ficar mais claro o que tem para fazer, centralizado e esteticamente melhor"*
 * e, sobre o mockup: *"mockup agendamento ok"*.
 *
 * O que muda: no topo a faixa "Precisa de você" (atrasados, aguardando
 * confirmação, não foi para a OS no Harmonit, não vistos), cada item com a
 * ação que o resolve; abaixo, a agenda do dia em linha do tempo, ORDENADA
 * pela hora; os 7 dias com a contagem escrita. Nenhuma ação antiga sai, e
 * todas seguem chamando as mesmas rotas.
 *
 * Escrito ANTES do desenho (M17.1). ⚠️ Placar verde não vê layout (`M9`).
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ respostas: {}, posts: [], navegou: [] }))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      const chave = Object.keys(estado.respostas)
        .filter((k) => rota.startsWith(k))
        .sort((a, b) => b.length - a.length)[0]
      return Promise.resolve(chave ? estado.respostas[chave] : {})
    },
    post: (rota, corpo) => {
      estado.posts.push({ rota, corpo })
      return Promise.resolve({ visto_em: '2026-12-09T08:12:00-03:00',
                               visto_automatico: !!corpo?.automatico })
    },
    del: () => Promise.resolve({}),
    put: () => Promise.resolve({}),
  },
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {}, meta: {} }),
  useRouter: () => ({
    push: (d) => { estado.navegou.push(d) },
    replace: (d) => { estado.navegou.push(d) },
  }),
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
}))

import { sessao } from './estado/sessao.js'
import Agendamentos from './telas/Agendamentos.vue'

function isoDe(desloc) {
  const d = new Date()
  d.setDate(d.getDate() + desloc)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const ONTEM = isoDe(-1)
const HOJE = isoDe(0)
const AMANHA = isoDe(1)

function ag(extra = {}) {
  return {
    id: 1, inicio: `${HOJE}T10:00:00`, cliente_nome: 'CLIENTE UM',
    cliente_harmonit_id: '1', conversa_id: 55, tecnico_nome: 'Técnico A',
    endereco: 'Rua X, 1', responsavel_cliente: 'Maria', orcamento_numero: null,
    estado: 'confirmado', ordens: [{ numero_os: 90001, placa: 'ABC1D23' }],
    criado_em: `${ONTEM}T08:00:00-03:00`, harmonit_agendamento_id: 77,
    harmonit_erro: null, visto_em: `${HOJE}T07:00:00-03:00`, visto_automatico: false,
    ...extra,
  }
}

async function montar(lista, telas = []) {
  estado.respostas['/api/agendamentos'] = { agendamentos: lista }
  sessao.telas = telas.map((codigo) => ({ codigo }))
  const tela = mount(Agendamentos, { attachTo: document.body })
  await flushPromises()
  return tela
}

function botao(no, texto) {
  return no.findAll('button').find((b) => b.text().trim() === texto)
}

beforeEach(() => {
  estado.posts = []
  estado.navegou = []
  estado.respostas = {}
  sessao.telas = []
})

describe('a faixa "Precisa de você"', () => {
  it('não aparece quando nada pede ação', async () => {
    const tela = await montar([ag()])
    expect(tela.find('.agd__pendencias').exists()).toBe(false)
  })

  it('o ATRASADO (passou da hora sem confirmação) vem com Reagendar', async () => {
    const tela = await montar([ag({ id: 3, estado: 'aguardando', inicio: `${ONTEM}T10:00:00`,
                                    cliente_nome: 'ATRASADO LTDA' })])
    const faixa = tela.find('.agd__pendencias')
    expect(faixa.exists()).toBe(true)
    const item = faixa.findAll('.agd__pend').find((n) => n.text().includes('ATRASADO LTDA'))
    expect(item, 'o atrasado na faixa').toBeTruthy()
    expect(item.classes()).toContain('agd__pend--erro')
    await botao(item, 'Reagendar').trigger('click')
    await flushPromises()
    // A MESMA ação de sempre: o diálogo de reagendar, que posta em /reagendar.
    expect(tela.find('.modal').text()).toContain('Reagendar')
    await tela.find('.modal input').setValue(`${AMANHA}T09:00`)
    await botao(tela.find('.modal'), 'Reagendar').trigger('click')
    await flushPromises()
    expect(estado.posts.map((p) => p.rota)).toContain('/api/agendamentos/3/reagendar')
  })

  it('o AGUARDANDO confirmação (futuro) reenvia sem enviar nada', async () => {
    const tela = await montar([ag({ id: 4, estado: 'aguardando', inicio: `${AMANHA}T10:00:00`,
                                    cliente_nome: 'ESPERA SA', responsavel_cliente: null })])
    const item = tela.findAll('.agd__pend').find((n) => n.text().includes('ESPERA SA'))
    expect(item.classes()).toContain('agd__pend--aviso')
    await botao(item, 'Reenviar confirmação').trigger('click')
    await flushPromises()
    // Abre o cartão no dia dele e mostra os dois textos para copiar.
    expect(tela.find('.agd__dia--ativo').text()).toContain(String(Number(AMANHA.slice(8))))
    expect(tela.findAll('.agd__reenvio-pre')).toHaveLength(2)
    expect(estado.posts.filter((p) => !p.rota.endsWith('/visto'))).toHaveLength(0)
  })

  it('o que NÃO FOI para a OS no Harmonit aparece com o motivo', async () => {
    const tela = await montar([ag({ id: 5, harmonit_agendamento_id: null,
                                    harmonit_erro: 'OS 90001: esta OS nao tem tecnico',
                                    cliente_nome: 'SEM HARMONIT' })], ['PNL_1.1'])
    const item = tela.findAll('.agd__pend').find((n) => n.text().includes('SEM HARMONIT'))
    expect(item.text()).toContain('Não foi para a OS no Harmonit')
    expect(item.text()).toContain('nao tem tecnico')
    const link = item.findAll('a').find((a) => a.text().includes('Ir para o card'))
    expect(link.attributes('target')).toBe('_blank')
    await botao(item, 'Ver detalhes').trigger('click')
    await flushPromises()
    expect(tela.find('.agd__cartao-corpo').exists()).toBe(true)
  })

  it('os NÃO VISTOS vêm juntos, e o botão marca cada um sem abrir', async () => {
    const tela = await montar([
      ag({ id: 6, visto_em: null }),
      ag({ id: 7, visto_em: null, inicio: `${AMANHA}T09:00:00` }),
      ag({ id: 8, visto_em: null, estado: 'cancelado' }),
    ])
    const item = tela.findAll('.agd__pend').find((n) => n.classes().includes('agd__pend--acento'))
    expect(item.text()).toContain('2')
    await botao(item, 'Marcar todos como vistos').trigger('click')
    await flushPromises()
    const vistos = estado.posts.filter((p) => p.rota.endsWith('/visto'))
    expect(vistos.map((p) => p.rota).sort())
      .toEqual(['/api/agendamentos/6/visto', '/api/agendamentos/7/visto'])
    expect(vistos.every((p) => p.corpo.automatico === false)).toBe(true)
    expect(tela.find('.agd__cartao-corpo').exists()).toBe(false)
  })
})

describe('a linha do tempo do dia', () => {
  it('ordena pela hora, mesmo que a lista venha fora de ordem', async () => {
    const tela = await montar([
      ag({ id: 10, inicio: `${HOJE}T16:00:00`, cliente_nome: 'TARDE' }),
      ag({ id: 11, inicio: `${HOJE}T08:30:00`, cliente_nome: 'MANHA' }),
    ])
    const nomes = tela.findAll('.agd__cartao-cliente').map((n) => n.text())
    expect(nomes).toEqual(['MANHA', 'TARDE'])
  })

  it('o dia escolhido filtra, e cada dia diz quantos tem', async () => {
    const tela = await montar([
      ag({ id: 12, cliente_nome: 'DE HOJE' }),
      ag({ id: 13, inicio: `${AMANHA}T11:00:00`, cliente_nome: 'DE AMANHA' }),
    ])
    const dias = tela.findAll('.agd__dia')
    expect(dias).toHaveLength(7)
    expect(tela.find('.agd__dia--hoje').text()).toContain('Hoje')
    expect(dias[2].text()).toContain('1 agend.')
    expect(dias[3].text()).toContain('livre')
    expect(tela.text()).toContain('DE HOJE')
    expect(tela.text()).not.toContain('DE AMANHA')
    await dias[2].trigger('click')
    await flushPromises()
    expect(tela.findAll('.agd__cartao-cliente').map((n) => n.text())).toEqual(['DE AMANHA'])
  })

  it('o conteúdo fica numa coluna centralizada (classe do layout)', async () => {
    const tela = await montar([ag()])
    expect(tela.find('.agd').classes()).toContain('agd--centro')
  })
})

describe('as ações antigas seguem nas mesmas rotas', () => {
  it('cancelar posta o motivo em /cancelar', async () => {
    const tela = await montar([ag({ id: 20 })])
    await tela.find('.agd__cartao-topo').trigger('click')
    await flushPromises()
    await botao(tela.find('.agd__cartao-corpo'), 'Cancelar').trigger('click')
    await tela.find('.modal textarea').setValue('cliente pediu')
    await botao(tela.find('.modal'), 'Cancelar o agendamento').trigger('click')
    await flushPromises()
    const p = estado.posts.find((x) => x.rota === '/api/agendamentos/20/cancelar')
    expect(p.corpo).toEqual({ motivo: 'cliente pediu' })
  })

  it('abrir conversa navega para a conversa', async () => {
    const tela = await montar([ag({ id: 21, conversa_id: 99 })])
    await tela.find('.agd__cartao-topo').trigger('click')
    await flushPromises()
    await botao(tela.find('.agd__cartao-corpo'), 'Abrir conversa').trigger('click')
    expect(estado.navegou).toContain('/atendimento/99')
  })
})
