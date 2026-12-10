// @vitest-environment jsdom
/* ============================================================================
   09/12/2026 — E-mail E1 a E5 (dele: "deve ser 100% aderente ao Gmail e
   permitir por abas logar mais contas de google também, que ficarão fixas").
   🚨 Escrito ANTES da tela mudar (M17.1). O servidor é duplo: este teste prova
   o que a tela MANDA e o que ela DESENHA com o que volta.
   ============================================================================ */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ respostas: {}, pedidos: [] }))
// ⚠️ 09/12: a VPS roda várias suítes ao mesmo tempo (carga 22); 5 s não bastam.
vi.setConfig({ testTimeout: 20000 })

function responder(chave) {
  const k = Object.keys(estado.respostas).filter((x) => chave.startsWith(x))
    .sort((a, b) => b.length - a.length)[0]
  const r = k ? estado.respostas[k] : {}
  return Promise.resolve(typeof r === 'function' ? r(chave) : r)
}

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (url) => { estado.pedidos.push({ m: 'GET', url }); return responder('GET ' + url) },
    post: (url, corpo) => { estado.pedidos.push({ m: 'POST', url, corpo }); return responder('POST ' + url) },
    put: (url, corpo) => { estado.pedidos.push({ m: 'PUT', url, corpo }); return responder('PUT ' + url) },
    del: (url) => { estado.pedidos.push({ m: 'DELETE', url }); return responder('DELETE ' + url) },
  },
  pedirBlob: () => Promise.resolve(new Blob(['x'], { type: 'image/png' })),
  definirToken: () => {}, temToken: () => true, quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))
vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {} }),
  useRouter: () => ({ replace: () => {}, push: () => {} }),
}))
vi.mock('./estado/sessao.js', async () => {
  const { computed, ref } = await import('vue')
  return {
    sessao: { usuario: { id: 1, nome: 'Teste' }, telas: [], iniciadaEm: 0 },
    codigosPermitidos: ref(new Set(['EML_1.1', 'CFG_1.1'])),
    autenticado: computed(() => true),
  }
})

import Email from './telas/Email.vue'

const CAIXA = { id: 7, endereco: 'eu@movisat.com.br', via: 'oauth', estado: 'ok', escopos_faltando: [] }
function msg(i, extra = {}) {
  return { id: i, remetente: 'quem@fora.com', remetente_nome: 'Quem', assunto: `Assunto ${i}`,
           enviado_em: '2026-12-09T10:00:00Z', lida: true, estrela: false, conta_id: 7, ...extra }
}

beforeEach(() => {
  estado.pedidos = []
  localStorage.clear()
  estado.respostas = {
    'GET /api/email/caixas': { caixas: [CAIXA],
      precisam_reconectar: [{ id: 9, endereco: 'velha@movisat.com.br', estado: 'reconectar', via: 'oauth' }] },
    'GET /api/email/marcadores': { marcadores: [{ id: 1, id_externo: 'Label_1', nome: 'Clientes VIP', natureza: 'usuario' }] },
    'GET /api/email/mensagens?': { mensagens: Array.from({ length: 60 }, (_, i) => msg(i + 1)) },
    'GET /api/email/mensagens/1': { ...msg(1), destinatarios: 'eu@movisat.com.br, outro@x.com', texto: 'oi', anexos: [] },
    'GET /api/email/fio': { mensagens: [] },
    'GET /api/eu/assinatura': { html: '' },
    'GET /api/eu/atalhos': { ligados: false, teclas: {} },
    'POST /api/email/enviar': { ok: true, tipo: 'desfazer', agendado_id: 55, enviar_em: '2026-12-09T10:00:10Z' },
    'POST /api/email/agendados/': { ok: true },
    'GET /api/email/agendados': { agendados: [{ id: 81, tipo: 'agendado', assunto: 'Para amanhã', para: 'c@d.com',
                                                enviar_em: '2026-12-10T12:00:00Z', estado: 'pendente' }], desfazer_s: 10 },
    'GET /api/email/rascunhos': { rascunhos: [{ id: 'r1', para: 'c@d.com', assunto: 'Meu rascunho', trecho: '' }] },
    'POST /api/email/rascunhos': { id: 'r9' },
    'GET /api/email/busca-gmail': { mensagens: [msg(500, { assunto: 'Achado' })],
                                    fora_do_espelho: [{ id_externo: 'g2', assunto: 'Só no Gmail', remetente: 'x@y.com' }],
                                    proxima: null },
    'GET /api/email/contatos': { contatos: [{ email: 'fulano@x.com', nome: 'Fulano' }], reconectar_para_mais: true },
  }
})

async function montar() {
  const t = mount(Email, { attachTo: document.body, global: { stubs: { AjudaDaTela: true } } })
  await flushPromises()
  return t
}
const botao = (t, texto) => t.findAll('button').find((b) => b.text().trim().includes(texto))
const pedido = (m, prefixo) => estado.pedidos.filter((p) => p.m === m && p.url.startsWith(prefixo))

describe('E1 — abas', () => {
  it('caixa que o Google recusou aparece para reconectar, não some', async () => {
    const t = await montar()
    expect(t.text()).toContain('velha@movisat.com.br')
    expect(botao(t, 'Reconectar')).toBeTruthy()
    t.unmount()
  })
})

describe('E3 — paginação, busca do Gmail, responder a todos', () => {
  it('"Carregar mais" pede a página seguinte', async () => {
    const t = await montar()
    await botao(t, 'Carregar mais').trigger('click')
    await flushPromises()
    expect(pedido('GET', '/api/email/mensagens?').some((p) => p.url.includes('deslocamento=60'))).toBe(true)
    t.unmount()
  })

  it('a busca do Gmail manda os operadores e mostra o que está fora do painel', async () => {
    const t = await montar()
    await t.find('.email__gmail-busca input[type="checkbox"]').setValue(true)
    const campo = t.find('input[type="search"]')
    await campo.setValue('from:x@y.com has:attachment')
    await campo.trigger('keyup.enter')
    await flushPromises()
    const p = pedido('GET', '/api/email/busca-gmail')
    expect(p.length).toBe(1)
    expect(decodeURIComponent(p[0].url)).toContain('q=from:x@y.com has:attachment')
    expect(t.text()).toContain('Achado')
    expect(t.text()).toContain('Só no Gmail')
    t.unmount()
  })

  it('responder a todos põe os outros em Cc, sem a minha caixa', async () => {
    const t = await montar()
    await t.findAll('.email__abrir')[0].trigger('click')
    await flushPromises()
    await botao(t, 'Responder a todos').trigger('click')
    await flushPromises()
    const inputs = t.findAll('.email__painel input')
    const para = inputs.find((i) => i.element.value === 'quem@fora.com')
    expect(para).toBeTruthy()
    const cc = inputs.map((i) => i.element.value).find((v) => v.includes('outro@x.com'))
    expect(cc).toBeTruthy()
    expect(cc).not.toContain('eu@movisat.com.br')
    t.unmount()
  })
})

describe('E5 — desfazer e agendar', () => {
  async function compor(t) {
    await botao(t, 'Nova mensagem').trigger('click')
    const inputs = t.findAll('.email__painel input')
    await inputs[0].setValue('c@d.com')
    await t.findAll('.email__painel input').find((i) => i.attributes('data-campo') === 'assunto').setValue('Oi')
  }

  it('Enviar sai com desfazer e o "Desfazer" cancela', async () => {
    const t = await montar()
    await compor(t)
    await botao(t, 'Enviar').trigger('click')
    await flushPromises()
    const [p] = pedido('POST', '/api/email/enviar')
    expect(p.corpo.desfazer).toBe(true)
    await botao(t, 'Desfazer').trigger('click')
    await flushPromises()
    expect(pedido('POST', '/api/email/agendados/55/cancelar').length).toBe(1)
    t.unmount()
  })

  it('Agendar manda a data e a hora escolhidas', async () => {
    const t = await montar()
    await compor(t)
    await botao(t, 'Agendar').trigger('click')
    await t.find('input[type="datetime-local"]').setValue('2026-12-10T08:30')
    await botao(t, 'Confirmar agendamento').trigger('click')
    await flushPromises()
    const [p] = pedido('POST', '/api/email/enviar')
    expect(p.corpo.agendar_para).toBeTruthy()
    expect(p.corpo.desfazer).toBeFalsy()
    t.unmount()
  })

  it('a aba Agendados lista e cancela', async () => {
    const t = await montar()
    await botao(t, 'Agendados').trigger('click')
    await flushPromises()
    expect(t.text()).toContain('Para amanhã')
    await botao(t, 'Cancelar envio').trigger('click')
    await flushPromises()
    expect(pedido('POST', '/api/email/agendados/81/cancelar').length).toBe(1)
    t.unmount()
  })
})

describe('E4 — rascunhos e autocompletar', () => {
  it('a aba Rascunhos vem do Gmail e "Salvar rascunho" sincroniza', async () => {
    const t = await montar()
    await botao(t, 'Rascunhos').trigger('click')
    await flushPromises()
    expect(t.text()).toContain('Meu rascunho')
    await botao(t, 'Nova mensagem').trigger('click')
    await t.findAll('.email__painel input')[0].setValue('c@d.com')
    await botao(t, 'Salvar rascunho').trigger('click')
    await flushPromises()
    const [p] = pedido('POST', '/api/email/rascunhos')
    expect(p.corpo.conta_id).toBe(7)
    expect(p.corpo.para).toBe('c@d.com')
    t.unmount()
  })

  it('o autocompletar busca contatos ao digitar no Para', async () => {
    vi.useFakeTimers()
    const t = await montar()
    await botao(t, 'Nova mensagem').trigger('click')
    const para = t.findAll('.email__painel input')[0]
    await para.setValue('ful')
    await para.trigger('input')
    vi.advanceTimersByTime(400)
    vi.useRealTimers()
    await flushPromises()
    expect(pedido('GET', '/api/email/contatos').some((p) => p.url.includes('q=ful'))).toBe(true)
    expect(t.find('datalist option').attributes('value')).toBe('fulano@x.com')
    t.unmount()
  })
})
