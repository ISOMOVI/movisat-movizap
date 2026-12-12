/**
 * @vitest-environment jsdom
 *
 * A ABA 2 INFORMA A OS ANTERIOR AO CORTE QUE ENTROU PELO PEDIDO — 11/12.
 *
 * 🔵 Dele (11/12): *"Se tiver alguma OS antes [do corte] exiba ela neste, mas
 * informe isso - e se houver pedido de tecnico de OS antes da data corte,
 * consulte apenas ela - para as proximas"*.
 *
 * O servidor manda `antes_do_corte` e `por_pedido` no artefato; a tela põe o
 * selo "anterior ao corte · pedido #N" na Movimentação e dentro do lote.
 * 🚨 Escrito ANTES do código (M17.1).
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ quadro: null }))

vi.mock('./api/cliente.js', () => {
  class ErroDeApi extends Error {}
  return {
    api: {
      get: () => Promise.resolve(estado.quadro),
      post: () => Promise.resolve({ ok: true }),
      put: () => Promise.resolve({ ok: true }),
      del: () => Promise.resolve({}),
    },
    definirToken: () => {},
    temToken: () => true,
    quandoPerderSessao: () => {},
    relatarErroDeBotao: () => {},
    ErroDeApi,
  }
})

vi.mock('./estado/sessao.js', () => ({
  sessao: { nome: 'Iago', owner: true, telas: [] },
  codigosPermitidos: { value: new Set() },
  sair: () => {},
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: { codigo: 'PNL_1.6', aba: 'PNL_1.6' },
                     query: {}, params: {} }),
  useRouter: () => ({ push: () => {}, replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

import PainelServicoDosTecnicos from './telas/PainelServicoDosTecnicos.vue'

function artefato(extra = {}) {
  return { id: 31, numero_os: 17006, orcamento_numero: 23, termo: null,
           data_os: '13/10/2026 16:41:00', valor_pagamento: 130, valor_km: 35.3,
           semaforo: null, ciente_em: null, justificativa: null,
           cliente: 'Zz Velasco', cliente_id: 33365, ...extra }
}

function quadro(naMovimentacao, noLote = []) {
  return {
    painel: 'financeiro', aba: 'PNL_1.6', titulo: 'Serviço dos técnicos',
    abas: [{ codigo_tela: 'PNL_1.6', titulo: 'Serviço dos técnicos' }],
    artefatos: naMovimentacao.length + noLote.length,
    desde: '2026-11-01', escondidos_pela_data: 0,
    colunas: [
      { chave: 'movimentacao', titulo: 'Movimentação', total: naMovimentacao.length,
        cards: naMovimentacao.length
          ? [{ tecnico_id: 55, tecnico_nome: 'Felipe', lote_id: null,
               pode_preparar: true, artefatos: naMovimentacao }] : [] },
      { chave: 'preparacao', titulo: 'Preparação', total: 0, cards: [] },
      { chave: 'validacao', titulo: 'Validação', total: noLote.length,
        cards: noLote.length
          ? [{ tecnico_id: 55, tecnico_nome: 'Felipe', lote_id: 9,
               pode_preparar: true, artefatos: noLote }] : [] },
      { chave: 'procfy', titulo: 'Procfy', total: 0, cards: [] },
      { chave: 'enviado', titulo: 'Pagamento enviado', total: 0, cards: [] },
    ],
  }
}

async function abrirATela(q) {
  estado.quadro = q
  const tela = mount(PainelServicoDosTecnicos, {
    attachTo: document.body,
    global: { stubs: { RouterLink: { props: ['to'],
                                     template: '<a :href="to"><slot /></a>' } } },
  })
  await flushPromises()
  await flushPromises()
  return tela
}

const selosDoCorte = (tela) => tela.findAll('.selo')
  .filter((s) => s.text().includes('anterior ao corte'))

beforeEach(() => { estado.quadro = null })

describe('o selo da OS anterior ao corte', () => {
  it('na Movimentação: diz que é anterior ao corte e qual pedido a trouxe', async () => {
    const tela = await abrirATela(quadro([
      artefato({ antes_do_corte: true, por_pedido: 'pedido #8258' })]))
    /* o card da coluna 1 nasce fechado: abre para ver as OS */
    const abrir = tela.find('.card__abrir, .card__cabeca button, .card button')
    if (abrir.exists()) await abrir.trigger('click')
    await flushPromises()
    const selos = selosDoCorte(tela)
    expect(selos.length).toBeGreaterThan(0)
    expect(selos[0].text()).toContain('pedido #8258')
    expect(selos[0].classes()).toContain('selo--amarelo')
  })

  it('OS dentro do corte não ganha o selo', async () => {
    const tela = await abrirATela(quadro([
      artefato({ data_os: '18/11/2026 10:00:00', antes_do_corte: false, por_pedido: null })]))
    const abrir = tela.find('.card__abrir, .card__cabeca button, .card button')
    if (abrir.exists()) await abrir.trigger('click')
    await flushPromises()
    expect(selosDoCorte(tela)).toHaveLength(0)
  })

  it('dentro do lote o aviso continua', async () => {
    const tela = await abrirATela(quadro([], [
      artefato({ id: 32, numero_os: 17007, antes_do_corte: true, por_pedido: 'pedido #8258' })]))
    const abrir = tela.findAll('button').filter((b) => /17007|Felipe|abrir|ver/i.test(b.text()))
    for (const b of abrir.slice(0, 3)) { await b.trigger('click'); await flushPromises() }
    const fonte = tela.html()
    expect(fonte).toContain('anterior ao corte')
    expect(fonte).toContain('pedido #8258')
  })

  it('o template tem o selo nas DUAS formas do artefato, com ícone e texto', async () => {
    const { readFileSync } = await import('node:fs')
    const { fileURLToPath } = await import('node:url')
    const { dirname, join } = await import('node:path')
    const aqui = dirname(fileURLToPath(import.meta.url))
    const src = readFileSync(join(aqui, 'telas/PainelServicoDosTecnicos.vue'), 'utf8')
    expect(src.match(/v-if="a\.antes_do_corte"/g)).toHaveLength(2)
    expect(src.match(/bi-calendar-x/g)).toHaveLength(2)
    expect(src.match(/anterior ao corte<template v-if="a\.por_pedido">/g)).toHaveLength(2)
  })
})
