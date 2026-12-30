// @vitest-environment jsdom
/* 29/12/2026 — CFG_18.1 Caixas de e-mail compartilhadas. Dele: "definirá neste
   quem verá qual e-mail nas abas [...] máximo de 3 por enquanto". */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ pedidos: [], grade: null }))

function grade() {
  return {
    teto: 3,
    administradores: ['Iago', 'Rodrigo'],
    pessoas: [{ id: 1, nome: 'Ana', propria: 'ana@movisat.com.br' }, { id: 2, nome: 'Bia', propria: 'bia@movisat.com.br' }],
    caixas: ['sac', 'fin', 'ope', 'ctr'].map((n, i) => ({
      id: 10 + i, endereco: n + '@movisat.com.br', nome_exibicao: n.toUpperCase(), via: 'delegacao',
      estado: 'ok', estado_legivel: 'conectada', ultima_leitura_em: null, pessoas: i < 3 ? [2] : [],
    })),
  }
}

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (url) => { estado.pedidos.push({ m: 'GET', url }); return Promise.resolve(estado.grade) },
    post: (url, corpo) => { estado.pedidos.push({ m: 'POST', url, corpo }); return Promise.resolve(estado.grade) },
    put: (url, corpo) => { estado.pedidos.push({ m: 'PUT', url, corpo }); return Promise.resolve(estado.grade) },
    del: (url) => { estado.pedidos.push({ m: 'DELETE', url }); return Promise.resolve(estado.grade) },
  },
}))

import CaixasEmail from './telas/CaixasEmail.vue'

beforeEach(() => { estado.pedidos = []; estado.grade = grade() })

async function montar() {
  const t = mount(CaixasEmail)
  await flushPromises()
  return t
}

describe('CFG_18.1 — Caixas de e-mail', () => {
  it('desenha as caixas, a grade e quem administra', async () => {
    const t = await montar()
    expect(estado.pedidos[0]).toEqual({ m: 'GET', url: '/api/email/compartilhadas' })
    expect(t.text()).toContain('sac@movisat.com.br')
    expect(t.text()).toContain('3 de 3')
    expect(t.text()).toContain('Rodrigo')
    expect(t.find('[data-acao="salvar"]').exists()).toBe(false)
  })

  it('no teto, a caixinha que falta fica travada', async () => {
    const t = await montar()
    expect(t.find('[data-marca="13:2"]').element.disabled).toBe(true)
    expect(t.find('[data-marca="13:1"]').element.disabled).toBe(false)
  })

  it('marcar não grava; Salvar manda a grade inteira e a barra diz o que muda', async () => {
    const t = await montar()
    await t.find('[data-marca="10:1"]').setValue(true)
    expect(estado.pedidos.some((p) => p.m === 'PUT')).toBe(false)
    expect(t.text()).toContain('Ana passa a ver sac@movisat.com.br')
    await t.find('[data-acao="salvar"]').trigger('click')
    await flushPromises()
    const put = estado.pedidos.find((p) => p.m === 'PUT')
    expect(put.url).toBe('/api/email/compartilhadas/acessos')
    expect(put.corpo.acessos[10].sort()).toEqual([1, 2])
    expect(put.corpo.acessos[13]).toEqual([])
  })

  it('conectar manda o endereço; remover pede confirmação antes', async () => {
    const t = await montar()
    await t.find('[data-acao="conectar"]').trigger('click')
    await t.find('[data-campo="endereco"]').setValue('novo@movisat.com.br')
    await t.find('form').trigger('submit')
    await flushPromises()
    expect(estado.pedidos.find((p) => p.m === 'POST').corpo).toEqual({ endereco: 'novo@movisat.com.br', nome_exibicao: null })
    await t.find('[data-remover="10"]').trigger('click')
    expect(estado.pedidos.some((p) => p.m === 'DELETE')).toBe(false)
    await t.find('[data-acao="confirmar-remover"]').trigger('click')
    await flushPromises()
    expect(estado.pedidos.find((p) => p.m === 'DELETE').url).toBe('/api/email/compartilhadas/10')
  })
})
