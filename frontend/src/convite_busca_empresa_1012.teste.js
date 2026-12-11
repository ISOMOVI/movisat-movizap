/**
 * @vitest-environment jsdom
 */
/* 🆕 10/12 — o CONVITE preenche o CNPJ mas não buscava a empresa.

   Medido em produção (10/12, FIRST S/A, CNPJ 00.802.235/0007-92, cliente 213):
   o formulário de Substituição aberto por convite do chat veio com "Já
   preenchemos o que sabemos" e, no Enviar, perguntou "Sem empresa vinculada" —
   com a empresa CERTA na base. O `preencherDoConvite` escrevia o valor no campo
   de CNPJ e não chamava a busca, então `clienteAchado` ficava vazio. Quem digita
   e clica em Buscar não passa por isso. Escrito ANTES do conserto. */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

import FormularioPublico from '../publico/FormularioPublico.vue'

const DEF = {
  slug: 'substituicao-veiculos',
  titulo: 'Substituição de veículos',
  formato: 'novo',
  busca_cliente: true,
  campos: [
    { nome: 'COMPANY_CNPJ', rotulo: 'CNPJ', tipo: 'string', validacao: 'cnpj',
      obrigatorio: true, visivel: true },
    { nome: 'COMPANY_TITLE', rotulo: 'Empresa', tipo: 'company-name',
      obrigatorio: true, visivel: true },
  ],
  regras: [],
  abertura: 'a123',
  desafio: null,
}
const DO_CONVITE = { COMPANY_CNPJ: '00.802.235/0007-92', COMPANY_TITLE: 'FIRST S/A' }

function responder(url, opcoes) {
  const u = String(url)
  if (u.includes('/api/publico/convite/')) {
    return Promise.resolve({ ok: true, status: 200,
      json: () => Promise.resolve({ slug: 'substituicao-veiculos', valores: DO_CONVITE }) })
  }
  if (u.endsWith('/cliente')) {
    return Promise.resolve({ ok: true, status: 200,
      json: () => Promise.resolve({ achou: true, nome: 'FIRST S/A', varios: false, placas: [] }) })
  }
  if (u.includes('/api/publico/formulario/') && opcoes?.method === 'POST') {
    return Promise.resolve({ ok: true, status: 201,
      json: () => Promise.resolve({ ok: true, id: 1, mensagem: 'Recebemos.' }) })
  }
  return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(DEF) })
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(responder))
  window.scrollTo = () => {}
  delete window.location
  window.location = { pathname: '/f/substituicao-veiculos', search: '?c=bilhete', href: '' }
})
afterEach(() => { vi.unstubAllGlobals() })

const buscas = () => fetch.mock.calls.filter(([u]) => String(u).endsWith('/cliente'))
const envios = () => fetch.mock.calls.filter(([u, o]) => String(u).includes('/api/publico/formulario/')
  && o?.method === 'POST' && !String(u).endsWith('/cliente') && !String(u).endsWith('/placa'))

describe('convite com CNPJ: a empresa é buscada sozinha', () => {
  it('abre preenchido e já busca a empresa pelo CNPJ do convite', async () => {
    const tela = mount(FormularioPublico)
    await flushPromises(); await flushPromises(); await flushPromises()
    expect(buscas().length).toBe(1)
    expect(tela.text()).toContain('FIRST S/A')
  })

  it('🔵 regra dele: CNPJ digitado SEM clicar em Buscar — o Enviar busca e não pergunta', async () => {
    window.location = { pathname: '/f/substituicao-veiculos', search: '', href: '' }
    const tela = mount(FormularioPublico)
    await flushPromises(); await flushPromises()
    expect(buscas().length).toBe(0)
    const entradas = tela.findAll('input')
    await entradas[0].setValue('00.802.235/0007-92')
    if (entradas[1]) await entradas[1].setValue('FIRST S/A')
    await tela.find('form').trigger('submit')
    await flushPromises(); await flushPromises()
    expect(buscas().length).toBe(1)
    expect(tela.text()).not.toContain('Sem empresa vinculada')
    expect(envios().length).toBe(1)
  })

  it('no Enviar NÃO pergunta "Sem empresa vinculada" e envia', async () => {
    const tela = mount(FormularioPublico)
    await flushPromises(); await flushPromises(); await flushPromises()
    await tela.find('form').trigger('submit')
    await flushPromises()
    expect(tela.text()).not.toContain('Sem empresa vinculada')
    expect(envios().length).toBe(1)
  })
})
