// @vitest-environment jsdom
/* 09/12, dele: "fichas de anexos no whatsapp ... o hub de anexos; a partir dele,
   andar nas mídias, por tipo, para esquerda e direita" e "ter acesso ao contato
   dos grupos". Escrito ANTES dos componentes (M17.1). */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ respostas: {}, blobs: [] }))

vi.mock('./api/cliente.js', () => ({
  api: { get: (rota) => Promise.resolve(estado.respostas[rota] || {}) },
  pedirBlob: (rota) => { estado.blobs.push(rota); return Promise.resolve(new Blob(['x'])) },
  ErroDeApi: class ErroDeApi extends Error {},
}))

globalThis.URL.createObjectURL = (b) => `blob:${Math.random()}`
globalThis.URL.revokeObjectURL = () => {}

import HubAnexos from './componentes/HubAnexos.vue'
import ParticipantesDoGrupo from './componentes/ParticipantesDoGrupo.vue'

const ANEXOS = [
  { midia_id: 11, tipo: 'imagem', nome: 'a.jpg', quando: '2026-12-09T10:00:00Z', de: 'cliente' },
  { midia_id: 12, tipo: 'documento', nome: 'nf.pdf', quando: '2026-12-09T10:01:00Z', de: 'nós' },
  { midia_id: 13, tipo: 'imagem', nome: 'b.jpg', quando: '2026-12-09T10:02:00Z', de: 'cliente' },
  { midia_id: 14, tipo: 'imagem', nome: 'c.jpg', quando: '2026-12-09T10:03:00Z', de: 'nós' },
]

beforeEach(() => {
  estado.respostas = {
    '/api/conversas/5/anexos': { anexos: ANEXOS },
    '/api/conversas/5/participantes-grupo': { participantes: [
      { nome: 'Ana Cadastrada', telefone: '+5519999990001', sem_numero: false, contato_id: 7, conversa_id: 40, admin: true },
      { nome: 'Bruno', telefone: '+5519999990002', sem_numero: false, contato_id: null, conversa_id: null, admin: false },
      { nome: 'Participante sem número', telefone: null, sem_numero: true, contato_id: null, conversa_id: null, admin: false },
    ] },
  }
  estado.blobs = []
})

describe('hub de anexos (modal)', () => {
  it('abre no item pedido, conta por tipo e anda com ‹ › e com as setas do teclado', async () => {
    const t = mount(HubAnexos, { props: { conversaId: 5, inicialMidiaId: 13 }, attachTo: document.body })
    await flushPromises()
    expect(t.find('[role="dialog"]').exists()).toBe(true)
    expect(t.find('.hub__aba--ativa').text()).toContain('Imagens')
    expect(t.find('.hub__aba--ativa').text()).toContain('3')
    expect(t.find('.hub__pos').text()).toBe('2 de 3')
    await t.find('[aria-label="Próximo"]').trigger('click')
    expect(t.find('.hub__pos').text()).toBe('3 de 3')
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight' }))
    await flushPromises()
    expect(t.find('.hub__pos').text()).toBe('1 de 3')   // dá a volta
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft' }))
    await flushPromises()
    expect(t.find('.hub__pos').text()).toBe('3 de 3')
    expect(estado.blobs.some((r) => r === '/api/midia/14/ver')).toBe(true)
    t.unmount()
  })

  it('a aba Documentos mostra só os documentos', async () => {
    const t = mount(HubAnexos, { props: { conversaId: 5 }, attachTo: document.body })
    await flushPromises()
    const aba = t.findAll('.hub__aba').find((b) => b.text().includes('Documentos'))
    await aba.trigger('click')
    expect(t.find('.hub__pos').text()).toBe('1 de 1')
    expect(t.text()).toContain('nf.pdf')
    t.unmount()
  })

  it('Esc e o fundo fecham', async () => {
    const t = mount(HubAnexos, { props: { conversaId: 5 }, attachTo: document.body })
    await flushPromises()
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    expect(t.emitted('fechar')).toHaveLength(1)
    await t.find('.hub__fundo').trigger('click')
    expect(t.emitted('fechar')).toHaveLength(2)
    t.unmount()
  })
})

describe('participantes do grupo', () => {
  it('lista com contato, conversar e "sem número" sem telefone inventado', async () => {
    const t = mount(ParticipantesDoGrupo, { props: { conversaId: 5, podeAbrirContato: true } })
    await flushPromises()
    const linhas = t.findAll('.part__linha')
    expect(linhas).toHaveLength(3)
    expect(linhas[0].text()).toContain('(19) 99999-0001')
    expect(linhas[0].text()).toContain('admin')
    await linhas[0].findAll('button').find((b) => b.text() === 'Abrir contato').trigger('click')
    expect(t.emitted('abrir-contato')[0]).toEqual([7])
    await linhas[1].findAll('button').find((b) => b.text() === 'Conversar').trigger('click')
    expect(t.emitted('conversar')[0][0].telefone).toBe('+5519999990002')
    expect(linhas[1].text()).not.toContain('Abrir contato')
    expect(linhas[2].text()).toContain('sem número')
    expect(linhas[2].findAll('button')).toHaveLength(0)
  })

  it('sem permissão de Contatos, não oferece "Abrir contato"', async () => {
    const t = mount(ParticipantesDoGrupo, { props: { conversaId: 5, podeAbrirContato: false } })
    await flushPromises()
    expect(t.text()).not.toContain('Abrir contato')
  })
})
