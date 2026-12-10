// @vitest-environment jsdom
/* 09/12/2026 — a seção "Contas Google" na ficha Interno (E2). Dele: "essa info
   também deve ir à ficha interna de contas logadas". D1: owner/admin penduram.
   Escrito ANTES da tela mudar (M17.1). */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ pedidos: [] }))

const INTERNO = {
  pessoas: [{ id: 1, login: 'u1', email: 'u1@movisat.com.br', ativo: true, owner: false, permissoes: [],
              movizap: { id: 122, login: 'u1', nome: 'Karla', email: 'u1@movisat.com.br', ativo: true, owner: false,
                         estado: 'disponivel', ramal: '3404', times: [], jornada_faixas: 0, jornada_dias: [] } }],
  so_no_movizap: [], setores: {},
}
const CONTAS = {
  contas: [{ id: 31, endereco: 'sac@movisat.com.br', via: 'delegacao', estado: 'ok', estado_legivel: 'conectada',
             ativa: true, pendurada_em: '2026-12-09T10:00:00Z', ultima_leitura_em: null,
             pendurada_por_nome: 'Iago', permissoes: [], escopos_faltando: [] }],
  agenda: { email: 'u1@movisat.com.br', conectada_em: '2026-12-09T09:00:00Z', permissoes: ['calendar.readonly'] },
  pode_pendurar: true,
}

vi.mock('./api/fpsl.js', () => ({
  fpsl: {
    get: (c) => Promise.resolve(c.startsWith('cadastros/interno/ficha') ? { email: 'u1@movisat.com.br' } : INTERNO),
    post: () => Promise.resolve({ ok: true }),
  },
}))
vi.mock('./api/cliente.js', () => ({
  api: {
    get: (url) => { estado.pedidos.push({ m: 'GET', url }); return Promise.resolve(CONTAS) },
    post: (url, corpo) => { estado.pedidos.push({ m: 'POST', url, corpo }); return Promise.resolve({ ok: true }) },
  },
  ErroDeApi: class ErroDeApi extends Error {},
}))
vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: {}, query: {}, params: {} }),
  useRouter: () => ({ replace: () => {}, push: () => {} }),
}))

import Interno from './telas/cadastro/Interno.vue'

beforeEach(() => { estado.pedidos = [] })

describe('Interno — Contas Google', () => {
  it('a aba mostra as caixas da pessoa e owner/admin pendura e tira', async () => {
    const t = mount(Interno, { attachTo: document.body,
      global: { stubs: { RouterLink: { props: ['to'], template: '<a><slot /></a>' }, AjudaDaTela: true } } })
    await flushPromises()
    await t.findAll('tbody tr').find((l) => l.text().includes('Karla')).find('button').trigger('click')
    await flushPromises()
    await t.findAll('button').find((b) => b.text().trim() === 'Contas Google').trigger('click')
    await flushPromises()
    expect(estado.pedidos.some((p) => p.url === '/api/atendentes/122/contas-google')).toBe(true)
    expect(t.text()).toContain('sac@movisat.com.br')
    expect(t.text()).toContain('delegação')
    expect(t.text()).toContain('Iago')
    await t.find('input[data-campo="pendurar"]').setValue('financeiro@movisat.com.br')
    await t.findAll('button').find((b) => b.text().trim() === 'Pendurar caixa').trigger('click')
    await flushPromises()
    const p = estado.pedidos.find((x) => x.m === 'POST' && x.url === '/api/email/contas/pendurar')
    expect(p.corpo).toEqual({ atendente_id: 122, endereco: 'financeiro@movisat.com.br' })
    await t.findAll('button').find((b) => b.text().trim() === 'Tirar').trigger('click')
    await flushPromises()
    expect(estado.pedidos.some((x) => x.m === 'POST' && x.url === '/api/email/contas/31/despendurar')).toBe(true)
    t.unmount()
  })
})
