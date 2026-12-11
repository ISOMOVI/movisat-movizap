// @vitest-environment jsdom
/* 09/12, dele: (6) "Sair do grupo" -- só owner e admin, confirmação DUPLA (a
   segunda pede o nome do grupo ou SAIR); (11) figurinhas: salvar a recebida na
   coleção e reenviar. Escrito ANTES dos componentes (M17.1). */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ respostas: {}, posts: [] }))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => Promise.resolve(estado.respostas[rota] || {}),
    post: (rota, corpo) => { estado.posts.push({ rota, corpo }); return Promise.resolve({ ok: true }) },
    del: () => Promise.resolve({ ok: true }),
  },
  pedirBlob: () => Promise.resolve(new Blob(['x'])),
  ErroDeApi: class ErroDeApi extends Error {},
}))
globalThis.URL.createObjectURL = () => 'blob:x'
globalThis.URL.revokeObjectURL = () => {}

import ParticipantesDoGrupo from './componentes/ParticipantesDoGrupo.vue'
import ColecaoDeFigurinhas from './componentes/ColecaoDeFigurinhas.vue'

const PESSOAS = [{ nome: 'Ana', telefone: '+5519999990001', sem_numero: false, contato_id: null, conversa_id: null, admin: false }]

beforeEach(() => {
  estado.posts = []
  estado.respostas = {
    '/api/conversas/5/participantes-grupo': { participantes: PESSOAS, pode_sair: true, saimos_em: null },
    '/api/figurinhas': { figurinhas: [
      { id: 1, midia_id: 31, da_casa: false }, { id: 2, midia_id: 32, da_casa: true, pacote: 'Movisat' }] },
  }
})

describe('sair do grupo', () => {
  it('confirmação dupla: aviso, depois o nome do grupo ou SAIR libera o botão', async () => {
    const t = mount(ParticipantesDoGrupo, { props: { conversaId: 5, nomeGrupo: 'Equipe Campinas' } })
    await flushPromises()
    await t.find('.part__sair').trigger('click')                 // 1ª: abre o aviso
    expect(t.text()).toContain('não dá para voltar pelo painel')
    await t.find('.part__continuar').trigger('click')            // 2ª: pede o nome
    const confirmar = () => t.find('.part__confirmar')
    expect(confirmar().attributes('disabled')).toBeDefined()
    await t.find('.part__digitar').setValue('equipe')
    expect(confirmar().attributes('disabled')).toBeDefined()
    await t.find('.part__digitar').setValue(' equipe campinas ')
    expect(confirmar().attributes('disabled')).toBeUndefined()
    await confirmar().trigger('click')
    await flushPromises()
    expect(estado.posts).toEqual([{ rota: '/api/conversas/5/sair-do-grupo', corpo: { confirmacao: ' equipe campinas ' } }])
    expect(t.emitted('saiu')).toHaveLength(1)
  })

  it('SAIR também confirma', async () => {
    const t = mount(ParticipantesDoGrupo, { props: { conversaId: 5, nomeGrupo: 'X' } })
    await flushPromises()
    await t.find('.part__sair').trigger('click')
    await t.find('.part__continuar').trigger('click')
    await t.find('.part__digitar').setValue('SAIR')
    expect(t.find('.part__confirmar').attributes('disabled')).toBeUndefined()
  })

  it('quem não pode sair não vê o botão', async () => {
    estado.respostas['/api/conversas/5/participantes-grupo'].pode_sair = false
    const t = mount(ParticipantesDoGrupo, { props: { conversaId: 5, nomeGrupo: 'X' } })
    await flushPromises()
    expect(t.find('.part__sair').exists()).toBe(false)
  })

  it('depois de sair, mostra o estado e não oferece o botão', async () => {
    estado.respostas['/api/conversas/5/participantes-grupo'].saimos_em = '2026-12-09T18:00:00Z'
    const t = mount(ParticipantesDoGrupo, { props: { conversaId: 5, nomeGrupo: 'X' } })
    await flushPromises()
    expect(t.text()).toContain('Saímos deste grupo')
    expect(t.find('.part__sair').exists()).toBe(false)
  })
})

describe('coleção de figurinhas', () => {
  it('abre, mostra a minha e a da casa, e o clique escolhe', async () => {
    // 10/12: o painel sai para o body (Teleport); aqui ele fica no lugar para o
    // teste ler o que ele lista -- o teste da posição está em emoji_figurinha_1012.
    const t = mount(ColecaoDeFigurinhas, { global: { stubs: { teleport: true } } })
    await t.find('.fig__botao').trigger('click')
    await flushPromises()
    const itens = t.findAll('.fig__item')
    expect(itens).toHaveLength(2)
    expect(t.text()).toContain('Da casa')
    await itens[0].trigger('click')
    expect(t.emitted('escolher')[0][0].id).toBe(1)
  })

  it('desabilitado não abre', async () => {
    const t = mount(ColecaoDeFigurinhas, { props: { desabilitado: true } })
    expect(t.find('.fig__botao').attributes('disabled')).toBeDefined()
  })
})
