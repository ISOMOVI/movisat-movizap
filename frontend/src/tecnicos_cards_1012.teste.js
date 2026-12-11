/**
 * @vitest-environment jsdom
 *
 * 🆕 10/12 — os cards do Serviço dos técnicos (PNL_1.6), mockup APROVADO por ele
 * ("aprovado, faça"): https://claude.ai/artifact/H88WHogJJcQLYifzxnnFho
 *
 * 📏 Medido no ar antes: o card aberto tinha 420 px de largura e 3.271 px de
 * rolagem — a `.modal__caixa` da casa (`max-width: 420px`) vencia o
 * `min(760px, 92vw)` da tela. Escrito ANTES do código.
 *
 * Gestos: (1) o card fechado diz o dinheiro em duas caixas — a pagar (ERP) ×
 * pedido — e a do pedido fica âmbar quando o pedido difere do ERP das OS
 * pedidas; (2) o rodapé diz desde quando e a sexta de pagamento; (3) o card
 * aberto é largo, com cabeçalho de tabela e as ações num rodapé fixo com a
 * contagem do que está marcado; (4) na Validação o "Montar arquivo" diz com
 * quantos e quantos ficam para trás; (5) o token `--erro-texto`; (6) o
 * `CorpoDoCard` (Operação também) não repete o tipo nem o cliente.
 */
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ quadro: null }))

vi.mock('./api/cliente.js', () => {
  class ErroDeApi extends Error {}
  return {
    api: {
      get: (url) => {
        if (String(url).includes('pagamento-tecnicos/por-tecnico')) {
          /* O formato REAL de `pagamento_tecnicos.por_tecnico`. */
          return Promise.resolve({
            dia_de_pagamento: '11/12'  /* formato REAL do servidor (dd/mm) */,
            tecnicos: { 55: { pedido: 'R$ 271,00', pedido_centavos: 27100,
                              aprovado: 'R$ 0,00', aprovado_centavos: 0,
                              os_pedidas: [17124], para_resolver: 1,
                              dia_de_pagamento: '11/12'  /* formato REAL do servidor (dd/mm) */ } } })
        }
        return Promise.resolve(estado.quadro)
      },
      post: () => Promise.resolve({ ok: true }),
      put: () => Promise.resolve({}),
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
  useRoute: () => ({ meta: { codigo: 'PNL_1.6', aba: 'PNL_1.6' }, query: {}, params: {} }),
  useRouter: () => ({ push: () => {}, replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

import PainelServicoDosTecnicos from './telas/PainelServicoDosTecnicos.vue'
import CorpoDoCard from './componentes/CorpoDoCard.vue'

function artefato(id, os, data, extra = {}) {
  return { id, numero_os: os, orcamento_numero: null, termo: null,
           data_os: data, valor_pagamento: 70, valor_km: 10,
           semaforo: 'verde', ciente_em: null, justificativa: null,
           cliente: 'Zz Pastelaria Velasco', cliente_id: 33365,
           tipo_nome: 'Instalação', status_str: 'Serviço Realizado',
           datascope_form_state: null, comprovante_arquivo: null,
           valor_do_comprovante: null, comprovante_dispensa: null, ...extra }
}

function quadro() {
  return {
    painel: 'financeiro', aba: 'PNL_1.6', titulo: 'Serviço dos técnicos',
    abas: [{ codigo_tela: 'PNL_1.6', titulo: 'Serviço dos técnicos' }],
    colunas: [
      { chave: 'movimentacao', titulo: 'Movimentação', total: 3,
        cards: [{ tecnico_id: 55, tecnico_nome: 'Franck', lote_id: null, pode_preparar: true,
                  artefatos: [artefato(101, 17001, '20/10/2026 14:00:00'),
                              artefato(102, 17100, '10/11/2026 11:30:00'),
                              artefato(103, 17124, '16/11/2026 15:35:00')] }] },
      { chave: 'preparacao', titulo: 'Preparação', total: 0, cards: [] },
      { chave: 'validacao', titulo: 'Validação', total: 1,
        cards: [{ tecnico_id: 55, tecnico_nome: 'Franck', lote_id: 7, pode_preparar: true,
                  artefatos: [artefato(201, 17124, '16/11/2026 15:35:00',
                                       { comprovante_arquivo: 'anexo:1', valor_do_comprovante: 80 }),
                              artefato(202, 17125, '17/11/2026 10:00:00')] }] },
      { chave: 'procfy', titulo: 'Procfy', total: 0, cards: [] },
      { chave: 'enviado', titulo: 'Pagamento enviado', total: 0, cards: [] },
    ],
  }
}

async function abrirATela() {
  estado.quadro = quadro()
  const tela = mount(PainelServicoDosTecnicos, { attachTo: document.body })
  await flushPromises(); await flushPromises()
  return tela
}

function cardFechado(tela, coluna) {
  const col = tela.findAll('.coluna').find((c) => c.attributes('aria-label') === coluna)
  return col.find('.card')
}

beforeEach(() => { document.body.innerHTML = '' })

describe('o card fechado (mockup aprovado)', () => {
  it('o dinheiro em duas caixas: a pagar (ERP) × pedido', async () => {
    const tela = await abrirATela()
    const card = cardFechado(tela, 'Movimentação')
    const caixas = card.findAll('.card__valor')
    expect(caixas.length).toBe(2)
    expect(caixas[0].text()).toContain('a pagar (ERP)')
    expect(caixas[0].text()).toContain('240,00')
    expect(caixas[1].text()).toContain('pedido')
    expect(caixas[1].text()).toContain('R$ 271,00')
  })

  it('pedido diferente do ERP das OS pedidas pinta a caixa e diz em selo', async () => {
    const tela = await abrirATela()
    const card = cardFechado(tela, 'Movimentação')
    /* OS pedida 17124 vale R$ 80,00 no ERP; o pedido é R$ 271,00. */
    expect(card.find('.card__valor--difere').exists()).toBe(true)
    expect(card.text()).toContain('pedido difere do ERP')
  })

  it('o rodapé diz desde quando e a sexta de pagamento', async () => {
    const tela = await abrirATela()
    const pe = cardFechado(tela, 'Movimentação').find('.card__pe')
    expect(pe.exists()).toBe(true)
    expect(pe.text()).toContain('serviços desde 20/10')
    expect(pe.text()).toContain('paga sexta 11/12')
  })

  it('a contagem diz DO QUÊ', async () => {
    const tela = await abrirATela()
    expect(cardFechado(tela, 'Movimentação').text()).toContain('3 de 3 artefatos')
  })
})

describe('o card aberto (largo, tabela, ações no rodapé)', () => {
  it('a caixa é a larga desta aba, com cabeçalho de tabela', async () => {
    const tela = await abrirATela()
    await cardFechado(tela, 'Movimentação').find('button').trigger('click')
    await flushPromises()
    expect(tela.find('.modal__caixa--tecnicos').exists()).toBe(true)
    const cabeca = tela.find('.artefatos__cabeca')
    expect(cabeca.exists()).toBe(true)
    expect(cabeca.attributes('aria-hidden')).toBe('true')
  })

  it('o rodapé de ação diz quantas marcadas e quanto somam', async () => {
    const tela = await abrirATela()
    await cardFechado(tela, 'Movimentação').find('button').trigger('click')
    await flushPromises()
    const rodape = tela.find('.acoes--rodape')
    expect(rodape.exists()).toBe(true)
    expect(rodape.text()).toContain('0 marcada(s)')
    await tela.findAll('.artefato input[type=checkbox]')[0].setValue(true)
    expect(tela.find('.acoes--rodape').text()).toContain('1 marcada(s)')
    /* ⚠️ `toLocaleString` separa "R$" do número com espaço NÃO separável. */
    expect(tela.find('.acoes--rodape').text()).toMatch(/R\$\s80,00/)
  })

  it('na Validação, "Montar arquivo" diz com quantos e quantos ficam para trás', async () => {
    const tela = await abrirATela()
    await cardFechado(tela, 'Validação').find('button').trigger('click')
    await flushPromises()
    expect(tela.text()).toContain('Montar arquivo com 1')
    expect(tela.find('.acoes--rodape').text()).toContain('recibo em 1 de 2')
    expect(tela.find('.acoes--rodape').text()).toContain('1 fica(m) para trás')
  })
})

describe('o CSS (o jsdom não faz layout: a fonte é a prova)', () => {
  const tela = readFileSync(resolve(__dirname, 'telas/PainelServicoDosTecnicos.vue'), 'utf-8')
  const estilo = tela.split(/^<style scoped>/m)[1] || ''
  it('a caixa larga NÃO herda os 420 px da casa', () => {
    const r = estilo.match(/\.modal__caixa--tecnicos\s*\{([^}]*)\}/)
    expect(r, 'a regra da caixa larga tem de existir').toBeTruthy()
    expect(r[1]).toMatch(/max-width:\s*none/)
    expect(r[1]).toMatch(/width:\s*min\(1180px,\s*94vw\)/)
  })
  it('o token --erro-texto existe e o selo vermelho o usa', () => {
    const tokens = readFileSync(resolve(__dirname, 'estilo/tokens.css'), 'utf-8')
    expect(tokens).toMatch(/--erro-texto:\s*#B91C1C/i)
    expect(estilo).toMatch(/\.selo--vermelho\s*\{[^}]*color:\s*var\(--erro-texto\)/)
  })
  it('o rodapé de ação é fixo', () => {
    expect(estilo).toMatch(/\.acoes--rodape\s*\{[^}]*position:\s*sticky/)
  })
})

describe('CorpoDoCard (Operação também): cada dado uma vez', () => {
  it('chamado sem título: o formulário aparece UMA vez', () => {
    const w = mount(CorpoDoCard, { props: { card: {
      id: 9, origem: 'formulario', formulario: 'Suporte', cliente: 'IVA QUIMICA DO BRASIL LTDA',
      criada_em: '2026-11-27T10:00:00-03:00', resumo: null } } })
    expect(w.text().split('Suporte').length - 1).toBe(1)
  })
  it('o resumo não repete o cliente', () => {
    const w = mount(CorpoDoCard, { props: { card: {
      id: 9, origem: 'formulario', formulario: 'Suporte', cliente: 'IVA QUIMICA DO BRASIL LTDA',
      criada_em: '2026-11-27T10:00:00-03:00',
      resumo: 'IVA QUIMICA DO BRASIL LTDA · Peterson' } } })
    expect(w.find('.card__resumo').text()).toBe('Peterson')
    expect(w.text().split('IVA QUIMICA DO BRASIL LTDA').length - 1).toBe(1)
  })
  it('tempo e atraso viram selos (a forma está no CSS)', () => {
    const corpo = readFileSync(resolve(__dirname, 'componentes/CorpoDoCard.vue'), 'utf-8')
    expect(corpo).toMatch(/\.card__etapa,\s*\.card__prazo\s*\{[^}]*border-radius:\s*var\(--r-full\)/)
    expect(corpo).toMatch(/\.card__prazo--atrasado\s*\{[^}]*color:\s*var\(--erro-texto\)/)
  })
})
