/**
 * @vitest-environment jsdom
 *
 * Duplicado no FORMULÁRIO PÚBLICO de pagamento (10/12/2026) — resposta 6 dele:
 * avisar que a OS já foi pedida, com o pedido anterior e o que houve com ele, e
 * perguntar se SUBSTITUI. 🚨 Escrito ANTES do código. O 409 tem o formato REAL
 * de `pagamento_tecnicos.conferir_envio`. Nada sai daqui: `fetch` é dublado.
 * E os outros 14 formulários NÃO mudam: mesmo recebendo um 409 igual, o
 * `suporte` segue a tela de sempre e não manda `duplicado`.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import FormularioPublico from '../publico/FormularioPublico.vue'

const DEF = {
  titulo: 'Pagamento de parceiros técnicos', formato: 'velho', regras: [],
  campos: [{ nome: 'DEAL_UF_CRM_DEAL_1707489721530', rotulo: 'Ordem de serviço executada',
             tipo: 'string', obrigatorio: false, visivel: true }],
  abertura: 'a123', desafio: null,
}
const DUPLICADOS = {
  detail: 'Esta solicitação repete OS que já foram pedidas. Confira antes de enviar.',
  duplicados: [
    { pedido_id: 8060, os: [12217], mesmo_tecnico: true, data: '03/12',
      estado: 'em conferência no Financeiro', pode_substituir: true,
      log: [{ quando: '03/12 15:00', o_que: 'enviado' }] },
    { os: [17061], mesmo_tecnico: false },
  ],
}

let respostasDoEnvio = []
let envios = []

function responder(url, opcoes) {
  if (opcoes?.method === 'POST') {
    envios.push(opcoes.body)
    const r = respostasDoEnvio.shift()
    return Promise.resolve({ ok: r.status < 400, status: r.status, json: () => Promise.resolve(r.corpo) })
  }
  return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ ...DEF }) })
}

async function montar(slug) {
  delete window.location
  window.location = { pathname: `/f/${slug}`, search: '', href: '' }
  vi.resetModules()
  const { default: Tela } = await import('../publico/FormularioPublico.vue')
  const tela = mount(Tela, { attachTo: document.body })
  await flushPromises()
  await flushPromises()
  return tela
}

beforeEach(() => {
  envios = []
  vi.stubGlobal('fetch', vi.fn(responder))
  window.scrollTo = () => {}
})
afterEach(() => { vi.unstubAllGlobals() })

describe('o duplicado no formulário de pagamento', () => {
  it('avisa com o pedido anterior e o log, e reenvia com "substituir"', async () => {
    respostasDoEnvio = [{ status: 409, corpo: DUPLICADOS }, { status: 201, corpo: { ok: true } }]
    const tela = await montar('pagamento-tecnicos')
    await tela.find('form').trigger('submit')
    await flushPromises()
    const t = tela.text()
    expect(t).toContain('Esta OS já foi pedida')
    expect(t).toContain('OS 12217: já pedida em 03/12 (pedido #8060), em conferência no Financeiro.')
    expect(t).toContain('03/12 15:00 — enviado')
    expect(t).toContain('OS 17061: já pedida por outro técnico.')
    expect(envios[0].get('duplicado')).toBe(null)
    await tela.findAll('button').find((b) => b.text() === 'Substituir o anterior').trigger('click')
    await flushPromises()
    expect(envios.length).toBe(2)
    expect(envios[1].get('duplicado')).toBe('substituir')
    expect(tela.text()).toContain('Recebemos sua solicitação')
    tela.unmount()
  })

  it('anterior que não se substitui: oferece enviar assim mesmo ("manter")', async () => {
    const so = { ...DUPLICADOS, duplicados: [{ ...DUPLICADOS.duplicados[0], pode_substituir: false }] }
    respostasDoEnvio = [{ status: 409, corpo: so }, { status: 201, corpo: { ok: true } }]
    const tela = await montar('pagamento-tecnicos')
    await tela.find('form').trigger('submit')
    await flushPromises()
    expect(tela.findAll('button').some((b) => b.text() === 'Substituir o anterior')).toBe(false)
    await tela.findAll('button').find((b) => b.text() === 'Enviar assim mesmo').trigger('click')
    await flushPromises()
    expect(envios[1].get('duplicado')).toBe('manter')
    tela.unmount()
  })

  it('cancelar não envia de novo', async () => {
    respostasDoEnvio = [{ status: 409, corpo: DUPLICADOS }]
    const tela = await montar('pagamento-tecnicos')
    await tela.find('form').trigger('submit')
    await flushPromises()
    await tela.findAll('button').find((b) => b.text() === 'Cancelar').trigger('click')
    await flushPromises()
    expect(envios.length).toBe(1)
    expect(tela.text()).not.toContain('Esta OS já foi pedida')
    tela.unmount()
  })

  it('os outros formulários não mudam: o suporte nunca mostra o aviso nem manda "duplicado"', async () => {
    respostasDoEnvio = [{ status: 409, corpo: DUPLICADOS }]
    const tela = await montar('suporte')
    await tela.find('form').trigger('submit')
    await flushPromises()
    expect(tela.text()).not.toContain('Esta OS já foi pedida')
    expect(envios[0].get('duplicado')).toBe(null)
    tela.unmount()
  })
})

void FormularioPublico
