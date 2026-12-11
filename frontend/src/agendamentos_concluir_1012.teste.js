/**
 * @vitest-environment jsdom
 *
 * `ATD_7.1` — o "Concluir" do "Precisa de você" (10/12, migração 143).
 * 🔵 Dele: *"cada card deve ter um botão de concluir tbm, que dará esse mini
 * card como concluso, é só uma anotação mesmo"*.
 *
 * O que se prova: TODO item da faixa tem "Concluir"; o clique chama a rota e
 * o item SAI da faixa; o concluído não volta à faixa ao recarregar; o cartão
 * da agenda mostra quem concluiu, com "Desfazer"; falha do servidor não tira
 * nada da faixa.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ respostas: {}, posts: [], dels: [], falhar: false }))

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
      if (rota.endsWith('/concluido')) {
        if (estado.falhar) return Promise.reject(new Error('servidor fora'))
        return Promise.resolve({ concluido_em: '2026-12-10T09:30:00-03:00',
                                 concluido_por_nome: 'Erika' })
      }
      return Promise.resolve({ visto_em: '2026-12-10T08:12:00-03:00',
                               visto_automatico: !!corpo?.automatico })
    },
    del: (rota) => { estado.dels.push(rota); return Promise.resolve({}) },
    put: () => Promise.resolve({}),
  },
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {}, meta: {} }),
  useRouter: () => ({ push: () => {}, replace: () => {} }),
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
    concluido_em: null, concluido_por_nome: null,
    ...extra,
  }
}

async function montar(lista) {
  estado.respostas['/api/agendamentos'] = { agendamentos: lista }
  sessao.telas = []
  const tela = mount(Agendamentos, { attachTo: document.body })
  await flushPromises()
  return tela
}

function botao(no, texto) {
  return no.findAll('button').find((b) => b.text().trim() === texto)
}

function itemDa(tela, nome) {
  return tela.findAll('.agd__pend').find((n) => n.text().includes(nome))
}

const ATRASADO = { id: 3, estado: 'aguardando', inicio: `${ONTEM}T10:00:00`, cliente_nome: 'ATRASADO LTDA' }
const ESPERA = { id: 4, estado: 'aguardando', inicio: `${AMANHA}T10:00:00`, cliente_nome: 'ESPERA SA' }
const SEM_HARMONIT = { id: 5, harmonit_agendamento_id: null, harmonit_erro: 'OS 90001: sem tecnico',
                       cliente_nome: 'SEM HARMONIT' }

beforeEach(() => {
  estado.posts = []
  estado.dels = []
  estado.falhar = false
  estado.respostas = {}
})

describe('o "Concluir" do "Precisa de você"', () => {
  it('TODO item da faixa tem "Concluir" (atrasado, aguardando e Harmonit)', async () => {
    const tela = await montar([ag(ATRASADO), ag(ESPERA), ag(SEM_HARMONIT)])
    for (const nome of ['ATRASADO LTDA', 'ESPERA SA', 'SEM HARMONIT']) {
      const item = itemDa(tela, nome)
      expect(item, `${nome} na faixa`).toBeTruthy()
      expect(botao(item, 'Concluir'), `Concluir em ${nome}`).toBeTruthy()
    }
  })

  it('concluir chama a rota e o item SAI da faixa', async () => {
    const tela = await montar([ag(ATRASADO), ag(ESPERA)])
    await botao(itemDa(tela, 'ATRASADO LTDA'), 'Concluir').trigger('click')
    await flushPromises()
    expect(estado.posts.map((p) => p.rota)).toContain('/api/agendamentos/3/concluido')
    expect(itemDa(tela, 'ATRASADO LTDA')).toBeFalsy()
    expect(itemDa(tela, 'ESPERA SA')).toBeTruthy()
  })

  it('o que já veio concluído do servidor NÃO entra na faixa', async () => {
    const tela = await montar([ag({ ...ATRASADO, concluido_em: `${HOJE}T08:00:00-03:00`,
                                    concluido_por_nome: 'Aline' })])
    expect(tela.find('.agd__pendencias').exists()).toBe(false)
  })

  it('NÃO muda o estado: concluir não posta em confirmar, cancelar nem reagendar', async () => {
    const tela = await montar([ag(ATRASADO)])
    await botao(itemDa(tela, 'ATRASADO LTDA'), 'Concluir').trigger('click')
    await flushPromises()
    const outras = estado.posts.filter((p) => !p.rota.endsWith('/concluido') && !p.rota.endsWith('/visto'))
    expect(outras).toHaveLength(0)
  })

  it('servidor falhou: o item FICA na faixa e o erro aparece', async () => {
    estado.falhar = true
    const tela = await montar([ag(ATRASADO)])
    await botao(itemDa(tela, 'ATRASADO LTDA'), 'Concluir').trigger('click')
    await flushPromises()
    expect(itemDa(tela, 'ATRASADO LTDA')).toBeTruthy()
    expect(tela.find('.aviso--erro').text()).toContain('servidor fora')
  })

  it('o cartão da agenda diz QUEM concluiu e o Desfazer volta o item à faixa', async () => {
    // 00:01 de hoje: já passou (é atrasado) e o cartão está na agenda de hoje.
    const tela = await montar([ag({ ...ATRASADO, inicio: `${HOJE}T00:01:00`,
                                    concluido_em: `${HOJE}T08:00:00-03:00`,
                                    concluido_por_nome: 'Aline' })])
    const selo = tela.find('.agd__concluido')
    expect(selo.exists()).toBe(true)
    expect(selo.text()).toContain('Concluído por Aline')
    await botao(selo, 'Desfazer').trigger('click')
    await flushPromises()
    expect(estado.dels).toContain('/api/agendamentos/3/concluido')
    expect(itemDa(tela, 'ATRASADO LTDA')).toBeTruthy()
  })
})
