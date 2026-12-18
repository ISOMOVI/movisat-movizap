/**
 * @vitest-environment jsdom
 *
 * 🆕 17/12 — Configurações em DUAS FILEIRAS DE ABAS (mockup aprovado por ele: *"mockup novo das
 * configurações ok"*, depois de *"fica melhor com as abas mesmo, se não o menu lateral fica muito longo"*).
 *
 * O que não pode acontecer: aba sumir, rota mudar, ou grupo aparecer para quem não vê nenhuma aba dele.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { reactive } from 'vue'

const TODAS = [
  ['CFG_7.1', '/config/geral'], ['CFG_2.1', '/config/ia/prompt'], ['CFG_1.1', '/config/canais'],
  ['CFG_5.1', '/config/automacao'], ['CFG_4.1', '/config/classificacoes'], ['CFG_3.1', '/config/sync'],
  ['CFG_15.1', '/config/permissao-paineis'], ['CFG_17.1', '/config/checklist-de-cards'],
  ['CFG_16.1', '/config/disparos-operacao'], ['CFG_14.1', '/config/vinculo-tecnicos'],
  ['CFG_13.1', '/config/orcamento'], ['CFG_10.1', '/config/minha-conta'], ['CFG_11.1', '/config/notificacoes'],
  ['CFG_12.1', '/config/mensagens-rapidas'], ['CFG_6.1', '/config/atalhos'], ['CFG_8.1', '/config/eventos'],
  ['CFG_9.1', '/config/telas'],
]
const estado = vi.hoisted(() => ({ sessao: null, rota: null, idas: [] }))

vi.mock('./api/cliente.js', () => ({
  api: { get: () => Promise.resolve({}), post: () => Promise.resolve({}), put: () => Promise.resolve({}), del: () => Promise.resolve({}) },
  rede: {}, pedirBlob: () => Promise.resolve(new Blob()), definirToken: () => {}, temToken: () => false,
  quandoPerderSessao: () => {}, relatarErroDeBotao: () => {}, ErroDeApi: class ErroDeApi extends Error {},
}))
vi.mock('./estado/sessao.js', () => ({
  get sessao() { return estado.sessao },
  codigosPermitidos: { value: new Set() }, sair: () => {}, restaurar: () => Promise.resolve(), autenticado: { value: true },
}))
vi.mock('vue-router', () => ({
  useRoute: () => estado.rota,
  useRouter: () => ({
    push: (caminho) => {
      estado.idas.push(caminho)
      const t = estado.sessao.telas.find((x) => x.rota === caminho)
      estado.rota.path = caminho; estado.rota.fullPath = caminho; estado.rota.meta = { codigo: t && t.codigo }
    },
    replace: () => {},
  }),
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
}))

import Configuracoes from './telas/Configuracoes.vue'

function abrirEm(codigo, telas = TODAS) {
  const rota = telas.find((t) => t[0] === codigo)[1]
  estado.sessao = reactive({ nome: 'Iago', owner: true, telas: telas.map(([c, r]) => ({ codigo: c, rota: r })) })
  estado.rota = reactive({ path: rota, fullPath: rota, meta: { codigo } })
  estado.idas = []
  return mount(Configuracoes, { shallow: true })
}
const grupos = (w) => w.findAll('.config__grupo').map((g) => g.text().replace(/\s+/g, ' '))
const fileira = (w) => w.findAll('.config__aba').map((a) => a.text().replace(/\s+/g, ' '))

beforeEach(() => { document.body.innerHTML = '' })

describe('duas fileiras de abas', () => {
  it('em cima os quatro grupos com a contagem; embaixo só as abas do grupo da rota', async () => {
    const w = abrirEm('CFG_17.1')
    await flushPromises()
    expect(grupos(w)).toEqual(['Geral 4', 'Atendimento 5', 'Operação e painéis 5', 'Sistema 3'])
    expect(w.find('.config__grupo--ativo').text()).toContain('Operação e painéis')
    expect(fileira(w)).toEqual(['Permissão dos painéis CFG_15.1', 'Checklist de Cards CFG_17.1', 'Disparos Operação CFG_16.1',
                                'Vínculo dos técnicos CFG_14.1', 'Orçamento CFG_13.1'])
    expect(w.find('.config__aba--ativa').text()).toContain('Checklist de Cards')
  })

  it('nenhuma das 17 abas se perde: a soma dos grupos é a lista inteira', async () => {
    const w = abrirEm('CFG_7.1')
    await flushPromises()
    const vistas = new Set()
    for (const g of w.findAll('.config__grupo')) {
      await g.trigger('click'); await flushPromises()
      w.findAll('.config__codigo').forEach((c) => vistas.add(c.text()))
    }
    expect([...vistas].sort()).toEqual(TODAS.map((t) => t[0]).sort())
  })

  it('trocar de grupo troca a ROTA para a primeira aba dele, e a volta lembra a última usada', async () => {
    const w = abrirEm('CFG_17.1')
    await flushPromises()
    await w.findAll('.config__grupo')[1].trigger('click'); await flushPromises()          /* Atendimento */
    expect(estado.idas.at(-1)).toBe('/config/canais')
    await w.findAll('.config__aba').find((a) => a.text().includes('Mensagens rápidas')).trigger('click'); await flushPromises()
    expect(estado.idas.at(-1)).toBe('/config/mensagens-rapidas')
    await w.findAll('.config__grupo')[2].trigger('click'); await flushPromises()          /* Operação: volta ao Checklist */
    expect(estado.idas.at(-1)).toBe('/config/checklist-de-cards')
    await w.findAll('.config__grupo')[1].trigger('click'); await flushPromises()          /* Atendimento: volta às Mensagens */
    expect(estado.idas.at(-1)).toBe('/config/mensagens-rapidas')
  })
})

describe('a busca', () => {
  it('acha em qualquer grupo, diz de que grupo é, e abrir limpa a busca', async () => {
    const w = abrirEm('CFG_7.1')
    await flushPromises()
    await w.find('.config__busca').setValue('check')
    expect(w.findAll('.config__aba').length).toBe(1)
    expect(fileira(w)[0]).toContain('Checklist de Cards')
    expect(w.find('.config__de').text()).toBe('Operação e painéis')
    expect(w.find('.config__codigo').text()).toBe('CFG_17.1')
    expect(w.find('.config__grupo--ativo').exists()).toBe(false)
    await w.find('.config__aba').trigger('click'); await flushPromises()
    expect(estado.idas.at(-1)).toBe('/config/checklist-de-cards')
    expect(w.find('.config__busca').element.value).toBe('')
    expect(w.find('.config__grupo--ativo').text()).toContain('Operação e painéis')
  })

  it('acha pelo código e diz quando não há nada', async () => {
    const w = abrirEm('CFG_7.1')
    await flushPromises()
    await w.find('.config__busca').setValue('cfg_13')
    expect(w.findAll('.config__aba').length).toBe(1)
    expect(fileira(w)[0]).toContain('Orçamento')
    expect(w.find('.config__de').text()).toBe('Operação e painéis')
    expect(w.find('.config__codigo').text()).toBe('CFG_13.1')
    await w.find('.config__busca').setValue('zzz')
    expect(w.find('.config__nada').text()).toBe('Nada com esse nome.')
  })
})

describe('a permissão continua por tela', () => {
  it('quem só tem duas abas vê um grupo só, com a contagem dele', async () => {
    const w = abrirEm('CFG_10.1', TODAS.filter((t) => ['CFG_10.1', 'CFG_6.1'].includes(t[0])))
    await flushPromises()
    expect(grupos(w)).toEqual(['Geral 2'])
    expect(fileira(w)).toEqual(['Minha conta CFG_10.1', 'Atalhos CFG_6.1'])
  })

  it('aba nova que ninguém pôs em grupo cai em Sistema, não some', async () => {
    const w = abrirEm('CFG_9.1')
    await flushPromises()
    /* a casca só lista o que conhece (ORDEM): as 3 de Sistema seguem lá */
    expect(fileira(w)).toEqual(['Sincronização CFG_3.1', 'Eventos CFG_8.1', 'Telas CFG_9.1'])
  })
})
