/**
 * @vitest-environment jsdom
 *
 * 18/12 — SERVIÇO DOS TÉCNICOS, item 30 (b) da lista dele de 17/12:
 *   *"cards da Movimentação: mais 2 filtros de data (do pedido e da aprovação), um por vez, e a
 *   caixa dos filtros melhorada; 'X' e clique fora em todos os cards abertos, perguntando se mantém
 *   as alterações"*.
 *
 * O que este arquivo prende:
 *   · o seletor "pela" com as três datas, e um par de/até só;
 *   · o filtro pela data do PEDIDO e pela da APROVAÇÃO, que vêm do `por_os` do servidor;
 *   · OS sem pedido (ou sem pedido aprovado) fica de fora desses dois filtros;
 *   · a caixa diz quantos ficaram e por qual data; o card fechado diz por qual data filtrou;
 *   · o "X" e o clique fora: sem alteração fecham direto; com artefato marcado perguntam
 *     "Manter as alterações?" -- Manter fecha e guarda a marcação, Descartar fecha e limpa,
 *     Continuar editando volta ao card;
 *   · todo diálogo da tela tem o X e o clique fora pelo mesmo caminho.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const estado = vi.hoisted(() => ({ quadro: null, porTecnico: null }))

vi.mock('./api/cliente.js', () => {
  class ErroDeApi extends Error {}
  return {
    api: {
      get: (c) => Promise.resolve(String(c).includes('por-tecnico') ? estado.porTecnico : estado.quadro),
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
  sessao: { nome: 'Zz Teste', owner: true, telas: [] },
  codigosPermitidos: { value: new Set() },
  sair: () => {},
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: { codigo: 'PNL_1.6', aba: 'PNL_1.6' }, query: {}, params: {} }),
  useRouter: () => ({ push: () => {}, replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

import PainelServicoDosTecnicos from './telas/PainelServicoDosTecnicos.vue'

/* Quatro serviços em datas de serviço iguais, para que só o pedido e a aprovação os separem. */
const ARTEFATOS = [
  { id: 201, numero_os: 99918201, data_os: '01/12/2026 09:00:00', valor_pagamento: 50, valor_km: 0, semaforo: 'verde' },
  { id: 202, numero_os: 99918202, data_os: '01/12/2026 09:00:00', valor_pagamento: 50, valor_km: 0, semaforo: 'verde' },
  { id: 203, numero_os: 99918203, data_os: '01/12/2026 09:00:00', valor_pagamento: 50, valor_km: 0, semaforo: 'verde' },
  { id: 204, numero_os: 99918204, data_os: '01/12/2026 09:00:00', valor_pagamento: 50, valor_km: 0, semaforo: 'verde' },
]
/* 201: pedido 05/12, aprovado 08/12 · 202: pedido 10/12, aprovado 15/12 · 203: pedido 10/12, ainda
   aberto (sem aprovação) · 204: sem pedido nenhum. */
const POR_OS = {
  99918201: [{ id: 1, os: [99918201], estado: 'aprovado', valor_centavos: 5000, erp_centavos: 5000,
               pedido_iso: '2026-12-05', aprovado_iso: '2026-12-08' }],
  99918202: [{ id: 2, os: [99918202], estado: 'aprovado', valor_centavos: 5000, erp_centavos: 5000,
               pedido_iso: '2026-12-10', aprovado_iso: '2026-12-15' }],
  99918203: [{ id: 3, os: [99918203], estado: 'aberto', valor_centavos: 5000, erp_centavos: 5000,
               pedido_iso: '2026-12-10', aprovado_iso: null }],
}

function quadro() {
  return {
    painel: 'financeiro', aba: 'PNL_1.6', titulo: 'Serviço dos técnicos',
    abas: [{ codigo_tela: 'PNL_1.6', titulo: 'Serviço dos técnicos' }],
    colunas: [
      { chave: 'movimentacao', titulo: 'Movimentação', total: 4,
        cards: [{ tecnico_id: 77, tecnico_nome: 'Zz Tecnico', lote_id: null,
                  pode_preparar: true, artefatos: ARTEFATOS }] },
      { chave: 'preparacao', titulo: 'Preparação', total: 0, cards: [] },
      { chave: 'validacao', titulo: 'Validação', total: 0, cards: [] },
      { chave: 'procfy', titulo: 'Procfy', total: 0, cards: [] },
      { chave: 'enviado', titulo: 'Pagamento enviado', total: 0, cards: [] },
    ],
  }
}

async function abrirOCard() {
  estado.quadro = quadro()
  estado.porTecnico = { tecnicos: {}, dia_de_pagamento: null, por_os: POR_OS }
  const tela = mount(PainelServicoDosTecnicos, {
    attachTo: document.body,
    global: { stubs: { RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } } },
  })
  await flushPromises()
  await flushPromises()
  const fechado = tela.findAll('article.card').find((a) => a.text().includes('Zz Tecnico'))
  expect(fechado, 'o card do técnico tem de estar no quadro').toBeTruthy()
  await fechado.find('button.card__abrir').trigger('click')
  await flushPromises()
  return tela
}

const cardAberto = (tela) =>
  tela.findAll('.modal').find((m) => m.attributes('aria-label')?.includes('Card de')) || null

const osVisiveis = (tela) => cardAberto(tela).findAll('li.artefato').map((li) => li.text())
  .map((t) => (t.match(/9991820\d/) || [])[0]).filter(Boolean)

async function filtrar(tela, por, de, ate) {
  const card = cardAberto(tela)
  const sel = card.find('select[data-e="filtro-por"]')
  await sel.setValue(por)
  await sel.trigger('change')
  const datas = card.findAll('input[type="date"]')
  expect(datas.length, 'um par de datas só').toBe(2)
  await datas[0].setValue(de); await datas[0].trigger('change')
  await datas[1].setValue(ate); await datas[1].trigger('change')
  await flushPromises()
}

const pergunta = (tela) => tela.find('[data-e="manter-alteracoes"]')

beforeEach(() => { document.body.innerHTML = '' })

describe('o filtro do card da Movimentação, pela data escolhida', () => {
  it('o seletor oferece as três datas, e a do serviço é o padrão', async () => {
    const tela = await abrirOCard()
    const sel = cardAberto(tela).find('select[data-e="filtro-por"]')
    expect(sel.findAll('option').map((o) => o.text()))
      .toEqual(['Data do serviço', 'Data do pedido', 'Data da aprovação'])
    expect(sel.element.value).toBe('servico')
    expect(osVisiveis(tela)).toHaveLength(4)
  })

  it('pela data do PEDIDO: entra quem tem pedido no período; OS sem pedido fica de fora', async () => {
    const tela = await abrirOCard()
    await filtrar(tela, 'pedido', '2026-12-09', '2026-12-31')
    expect(osVisiveis(tela).sort()).toEqual(['99918202', '99918203'])
    const conta = cardAberto(tela).find('[data-e="filtro-conta"]').text()
    expect(conta).toContain('2 de 4')
    expect(conta).toContain('data do pedido')
  })

  it('pela data da APROVAÇÃO: pedido ainda aberto e OS sem pedido ficam de fora', async () => {
    const tela = await abrirOCard()
    await filtrar(tela, 'aprovacao', '2026-12-01', '2026-12-31')
    expect(osVisiveis(tela).sort()).toEqual(['99918201', '99918202'])
    await filtrar(tela, 'aprovacao', '2026-12-10', '2026-12-31')
    expect(osVisiveis(tela)).toEqual(['99918202'])
    expect(cardAberto(tela).find('[data-e="filtro-conta"]').text()).toContain('sem pedido aprovado')
  })

  it('pela data do serviço continua como antes', async () => {
    const tela = await abrirOCard()
    await filtrar(tela, 'servico', '2026-12-02', '2026-12-31')
    expect(osVisiveis(tela)).toEqual([])
    await filtrar(tela, 'servico', '2026-12-01', '2026-12-01')
    expect(osVisiveis(tela)).toHaveLength(4)
  })

  it('Limpar tira o período e mantém a data escolhida', async () => {
    const tela = await abrirOCard()
    await filtrar(tela, 'aprovacao', '2026-12-10', '2026-12-31')
    const limpar = cardAberto(tela).findAll('button').find((b) => b.text().includes('Limpar o filtro'))
    await limpar.trigger('click')
    await flushPromises()
    expect(osVisiveis(tela)).toHaveLength(4)
    expect(cardAberto(tela).find('select[data-e="filtro-por"]').element.value).toBe('aprovacao')
  })

  it('o card fechado diz por qual data filtrou', async () => {
    const tela = await abrirOCard()
    await filtrar(tela, 'pedido', '2026-12-09', '2026-12-31')
    const fechado = tela.findAll('article.card').find((a) => a.text().includes('Zz Tecnico'))
    expect(fechado.text()).toContain('filtrado pela data do pedido')
  })
})

describe('o "X" e o clique fora, perguntando se mantém as alterações', () => {
  it('sem alteração, o X fecha direto, sem pergunta', async () => {
    const tela = await abrirOCard()
    await cardAberto(tela).find('button.fechar-canto').trigger('click')
    await flushPromises()
    expect(cardAberto(tela)).toBeNull()
    expect(pergunta(tela).exists()).toBe(false)
  })

  it('sem alteração, o clique fora fecha direto', async () => {
    const tela = await abrirOCard()
    await cardAberto(tela).trigger('click')
    await flushPromises()
    expect(cardAberto(tela)).toBeNull()
  })

  it('com artefato marcado, o X pergunta; Continuar editando volta ao card', async () => {
    const tela = await abrirOCard()
    await cardAberto(tela).find('li.artefato input[type="checkbox"]').setValue(true)
    await flushPromises()
    await cardAberto(tela).find('button.fechar-canto').trigger('click')
    await flushPromises()
    expect(pergunta(tela).exists()).toBe(true)
    expect(pergunta(tela).text()).toContain('Manter as alterações?')
    await pergunta(tela).findAll('button').find((b) => b.text() === 'Continuar editando').trigger('click')
    await flushPromises()
    expect(pergunta(tela).exists()).toBe(false)
    expect(cardAberto(tela)).not.toBeNull()
    expect(cardAberto(tela).find('li.artefato input[type="checkbox"]').element.checked).toBe(true)
  })

  it('Manter fecha e a marcação continua guardada no card', async () => {
    const tela = await abrirOCard()
    await cardAberto(tela).find('li.artefato input[type="checkbox"]').setValue(true)
    await flushPromises()
    await cardAberto(tela).find('button.fechar-canto').trigger('click')
    await flushPromises()
    await pergunta(tela).findAll('button').find((b) => b.text() === 'Manter').trigger('click')
    await flushPromises()
    expect(cardAberto(tela)).toBeNull()
    const fechado = tela.findAll('article.card').find((a) => a.text().includes('Zz Tecnico'))
    await fechado.find('button.card__abrir').trigger('click')
    await flushPromises()
    expect(cardAberto(tela).find('li.artefato input[type="checkbox"]').element.checked).toBe(true)
  })

  it('com artefato marcado, Descartar limpa a marcação e fecha', async () => {
    const tela = await abrirOCard()
    await cardAberto(tela).find('li.artefato input[type="checkbox"]').setValue(true)
    await flushPromises()
    await cardAberto(tela).trigger('click')            // clique fora
    await flushPromises()
    expect(pergunta(tela).exists()).toBe(true)
    await pergunta(tela).findAll('button').find((b) => b.text() === 'Descartar').trigger('click')
    await flushPromises()
    expect(cardAberto(tela)).toBeNull()
    // reabrir: a marcação não voltou
    const fechado = tela.findAll('article.card').find((a) => a.text().includes('Zz Tecnico'))
    await fechado.find('button.card__abrir').trigger('click')
    await flushPromises()
    expect(cardAberto(tela).findAll('li.artefato input[type="checkbox"]')
      .some((c) => c.element.checked)).toBe(false)
  })

  it('o Esc passa pela mesma pergunta, e com ela aberta o Esc é Continuar editando', async () => {
    const tela = await abrirOCard()
    await cardAberto(tela).find('li.artefato input[type="checkbox"]').setValue(true)
    await flushPromises()
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(pergunta(tela).exists()).toBe(true)
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(pergunta(tela).exists()).toBe(false)
    expect(cardAberto(tela)).not.toBeNull()
  })

  it('todo diálogo da tela tem o X e fecha com clique fora pelo mesmo caminho', () => {
    /* ⚠️ Lido do FONTE: os diálogos de dentro (conferir, remover, recibo, prévia, OS, DataScope) só
       abrem com dado de outras colunas, e montar cada um aqui seria encenar seis telas. A regra que
       vale para todos é a mesma: cada `class="modal"` tem `@click.self="pedirFechar(...)"` e um X. */
    const fonte = readFileSync(resolve(__dirname, 'telas/PainelServicoDosTecnicos.vue'), 'utf-8')
    const modais = fonte.match(/<div v-if="[A-Za-z]+" class="modal"[^>]*>/g) || []
    expect(modais.length).toBeGreaterThanOrEqual(8)
    for (const m of modais) {
      if (m.includes('pedindoFechar')) continue
      expect(m, m).toMatch(/@click\.self="pedirFechar\('[A-Za-z]+'\)"/)
    }
    const comClique = (fonte.match(/@click\.self="pedirFechar\('/g) || []).length
    const comX = (fonte.match(/class="fechar-canto"/g) || []).length
    expect(comClique).toBe(8)
    expect(comX).toBe(8)
  })
})
