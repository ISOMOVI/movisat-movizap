/**
 * @vitest-environment jsdom
 *
 * 🆕 09/12 — o recado "Como você está hoje?" do colega no chat interno.
 * 🔵 Dele: *"uma mensagem de 'como se sente hoje?' igual tem no whatsapp e
 * tinha no MSN"*: visível onde o nome da pessoa aparece -- a lista de
 * conversas e o cabeçalho da conversa direta. 🚨 Escrito ANTES do código.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

let respostas

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      const chave = Object.keys(respostas)
        .filter((k) => rota.startsWith(k))
        .sort((a, b) => b.length - a.length)[0]
      return Promise.resolve(chave ? JSON.parse(JSON.stringify(respostas[chave])) : {})
    },
    post: () => Promise.resolve({ ok: true }),
    put: () => Promise.resolve({}),
    del: () => Promise.resolve({}),
  },
  pedirBlob: () => Promise.resolve(new Blob()),
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))
vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {} }),
  useRouter: () => ({ replace: () => {}, push: () => {} }),
  RouterLink: { template: '<a><slot /></a>' },
}))
vi.mock('./estado/sessao.js', () => ({
  sessao: { nome: 'Fulano de Tal', telas: [], owner: false },
  sair: () => {},
}))

import ChatInterno from './telas/ChatInterno.vue'

if (!URL.createObjectURL) URL.createObjectURL = () => 'blob:falso'
if (!URL.revokeObjectURL) URL.revokeObjectURL = () => {}

beforeEach(() => {
  respostas = {
    '/api/eu/atalhos': { ligados: false, teclas: {}, catalogo: [], enviar_com_enter: true },
    '/api/chat/salas/1/membros': { membros: [
      { atendente_id: 5, nome: 'Erika', sou_eu: false, recado: 'Almoçando, volto 13h' },
      { atendente_id: 2, nome: 'Fulano de Tal', sou_eu: true, recado: null },
    ] },
    '/api/chat/salas/1': { mensagens: [] },
    '/api/chat/salas/3': { mensagens: [] },
    '/api/chat/salas': {
      salas: [
        { id: 1, tipo: 'direta', com: 'Erika', com_id: 5, com_estado: 'disponivel', nao_lidas: 0,
          com_recado: 'Almoçando, volto 13h' },
        { id: 3, tipo: 'direta', com: 'Rodrigo', com_id: 6, com_estado: 'disponivel', nao_lidas: 0,
          com_recado: null },
      ],
      contatos: [],
    },
  }
})

describe('o recado do colega no chat interno', () => {
  it('aparece na lista, abaixo do nome; quem não tem recado não mostra nada', async () => {
    const t = mount(ChatInterno)
    await flushPromises()
    const erika = t.findAll('.ci__sala').find((b) => b.text().includes('Erika'))
    const rodrigo = t.findAll('.ci__sala').find((b) => b.text().includes('Rodrigo'))
    expect(erika.find('.ci__recado').text()).toBe('Almoçando, volto 13h')
    expect(rodrigo.find('.ci__recado').exists()).toBe(false)
  })

  it('aparece no cabeçalho da conversa direta', async () => {
    const t = mount(ChatInterno)
    await flushPromises()
    await t.findAll('.ci__sala').find((b) => b.text().includes('Erika')).trigger('click')
    await flushPromises()
    expect(t.find('.cartao__cabecalho .ci__recado-cab').text()).toBe('Almoçando, volto 13h')
  })
})
