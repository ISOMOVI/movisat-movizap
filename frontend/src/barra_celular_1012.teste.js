/**
 * @vitest-environment jsdom
 *
 * A barra de baixo do CELULAR ganha Início, Agendamentos e E-mail (10/12).
 * 🔵 Dele: *"sim, por favor"* — antes (25/09) eram só os dois chats e o Sair.
 * O que se prova: cada item só aparece para quem PODE abrir a tela (como os
 * chats já faziam), o selo do e-mail vem do mesmo número do menu lateral, a
 * tela atual fica marcada, e o Sair continua por último.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ path: '/inicio', telas: [] }))

vi.mock('./api/cliente.js', () => ({
  api: { get: () => Promise.resolve({ nao_lidas: 0 }) },
  definirToken: () => {}, temToken: () => true, quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))
vi.mock('./estado/sessao.js', () => ({
  sessao: { get telas() { return estado.telas } },
  sair: () => {},
}))
vi.mock('vue-router', () => ({
  useRoute: () => ({ get path() { return estado.path } }),
  useRouter: () => ({ push: () => {} }),
}))

import { notificacoes } from './estado/notificacoes.js'
import BarraCelular from './componentes/BarraCelular.vue'

const LINK = { props: ['to'], template: '<a :href="to"><slot /></a>' }
const TODAS = ['INI_1.1', 'ATD_1.1', 'ATD_6.1', 'ATD_7.1', 'EML_1.1']

async function montar(codigos, path = '/inicio') {
  estado.telas = codigos.map((codigo) => ({ codigo }))
  estado.path = path
  const w = mount(BarraCelular, { global: { stubs: { RouterLink: LINK } } })
  await flushPromises()
  return w
}
const rotulos = (w) => w.findAll('.barra-celular__item').map((i) => i.text().replace(/\d+|99\+/g, '').trim())

beforeEach(() => { notificacoes.email_nao_lidos = 0; notificacoes.abas.minhas = 0 })

describe('a barra do celular (10/12)', () => {
  it('com todas as telas: Início, WhatsApp, Chat, Agenda, E-mail e o Sair por último', async () => {
    const w = await montar(TODAS)
    expect(rotulos(w)).toEqual(['Início', 'WhatsApp', 'Chat', 'Agenda', 'E-mail', 'Sair'])
    expect(w.findAll('a').map((a) => a.attributes('href')))
      .toEqual(['/inicio', '/atendimento', '/chat', '/agendamentos', '/email'])
  })

  it('só aparece o que a pessoa PODE abrir (permissão por tela)', async () => {
    const w = await montar(['ATD_1.1', 'ATD_6.1'])
    expect(rotulos(w)).toEqual(['WhatsApp', 'Chat', 'Sair'])
  })

  it('o selo do e-mail é o MESMO número do menu lateral', async () => {
    notificacoes.email_nao_lidos = 7
    const w = await montar(TODAS)
    const email = w.findAll('.barra-celular__item').find((i) => i.text().includes('E-mail'))
    expect(email.find('.barra-celular__selo').text()).toBe('7')
  })

  it('a tela atual fica marcada (Agendamentos)', async () => {
    const w = await montar(TODAS, '/agendamentos')
    const aqui = w.findAll('.barra-celular__item--aqui')
    expect(aqui).toHaveLength(1)
    expect(aqui[0].text()).toContain('Agenda')
  })
})
