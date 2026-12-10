// @vitest-environment jsdom
/* 09/12, dele: *"aba 'contatos' botão abrir não abre nada"*.
   📏 Medido no log: o clique das 14:35:19 e 14:35:22 leu o contato (200) -- a
   ficha nascia ABAIXO da lista e da paginação, fora da tela. Agora abre numa
   gaveta lateral, o padrão das telas da mescla. Escrito ANTES do conserto. */
import { describe, it, expect, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const LISTA = {
  itens: [{ id: 7, nome: 'Maria Teste', cliente_nome: 'Pastelaria Velasco', relacao: 'cliente',
            telefone: '+5519999990000', telefones: 1 }],
  total: 1, pagina: 1, por_pagina: 50, contagem_por_relacao: {},
}
const UM = { id: 7, nome: 'Maria Teste', cliente_nome: 'Pastelaria Velasco', cliente_documento: '1',
             relacao: 'cliente', email: null, origem: 'harmonit', harmonit_id: '9', ativo: true,
             telefones: [], papeis: [] }

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => Promise.resolve(/\/api\/contatos\/\d+/.test(rota) ? UM : LISTA),
    post: () => Promise.resolve({}), put: () => Promise.resolve({}), del: () => Promise.resolve({}),
  },
  pedirBlob: () => Promise.resolve(new Blob()),
  definirToken: () => {}, temToken: () => true, quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))
vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {}, meta: { codigo: 'CAD_1.2' } }),
  useRouter: () => ({ replace: () => {}, push: () => {} }),
}))
vi.mock('./estado/sessao.js', async () => {
  const { computed, ref } = await import('vue')
  return {
    sessao: { usuario: { id: 1, nome: 'Teste', owner: true }, telas: [], iniciadaEm: 0 },
    codigosPermitidos: ref(new Set(['CAD_1.2'])),
    autenticado: computed(() => true),
  }
})

import Contatos from './telas/Contatos.vue'

describe('Contatos: o abrir', () => {
  it('abre a ficha numa GAVETA à vista, e fecha', async () => {
    const t = mount(Contatos, { attachTo: document.body })
    await flushPromises()
    const botao = t.findAll('button').find((b) => b.text().trim().toLowerCase() === 'abrir')
    expect(botao, 'botão abrir na linha').toBeTruthy()
    await botao.trigger('click')
    await flushPromises()
    const gav = t.find('.gav')
    expect(gav.exists(), 'a ficha abre na gaveta').toBe(true)
    expect(gav.text()).toContain('Maria Teste')
    expect(gav.text()).toContain('Pastelaria Velasco')
    await t.find('.gav__fundo').trigger('click')
    expect(t.find('.gav').exists()).toBe(false)
    t.unmount()
  })
})
