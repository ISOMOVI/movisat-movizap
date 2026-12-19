// @vitest-environment jsdom
/* ============================================================================
   18/12 — O CARD DO FINANCEIRO (item 30 c e e): assunto "OS · TERMO · tipo",
   prazo do aviso, Oficina/DataScope/WESO, e o checklist por tipo (card aberto e
   aba de configuração).
   ============================================================================ */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ gets: {}, posts: [], puts: [], falha: null }))

vi.mock('./api/cliente.js', () => {
  class ErroDeApi extends Error {}
  return {
    api: {
      get: (c) => Promise.resolve(JSON.parse(JSON.stringify(estado.gets[c] ?? {}))),
      post: (c, corpo) => {
        estado.posts.push([c, corpo])
        return estado.falha ? Promise.reject(new ErroDeApi(estado.falha)) : Promise.resolve({ ok: true })
      },
      put: (c, corpo) => { estado.puts.push([c, corpo]); return Promise.resolve({ ok: true }) },
    },
    ErroDeApi,
  }
})

import CorpoDoCard from './componentes/CorpoDoCard.vue'
import ChecklistFinanceiroCard from './componentes/ChecklistFinanceiroCard.vue'
import ChecklistFinanceiroConfig from './componentes/ChecklistFinanceiroConfig.vue'

beforeEach(() => { estado.gets = {}; estado.posts = []; estado.puts = []; estado.falha = null })

function cardFin(extra = {}) {
  return { id: 7, numero_os: 17147, numero_ordem: null, cliente: 'Zz Pastelaria Velasco',
           criada_em: '2026-11-23T11:47:00-03:00', etapa_desde: null, termo: '8956',
           tipo_nome: 'Contrato', placas: [], ...extra }
}

describe('o card fechado do Financeiro', () => {
  it('mostra o assunto OS · TERMO · tipo, sem repetir o tipo à direita', () => {
    const w = mount(CorpoDoCard, { props: { card: cardFin({ assunto_tipo: 'Aditivo contratual' }) } })
    const linha = w.find('.card__ident').text().replace(/\s+/g, ' ')
    expect(linha).toContain('OS 17147')
    expect(linha).toContain('TERMO 8956')
    expect(linha).toContain('· Aditivo contratual')
    expect(w.text()).toContain('Contrato')   // tipo da OS continua à direita quando difere
  })

  it('quando o assunto é o próprio tipo da OS, a direita não o repete', () => {
    const w = mount(CorpoDoCard, { props: { card: cardFin({ assunto_tipo: 'Contrato' }) } })
    expect(w.text().match(/Contrato/g)).toHaveLength(1)
  })

  it('prazo do aviso no lugar da previsão, com a data certa (sem voltar um dia)', () => {
    const w = mount(CorpoDoCard, { props: { card: cardFin({ aviso_ate: '2027-03-09T08:00:00-03:00' }) } })
    const prazo = w.find('[data-e="prazo-do-aviso"]')
    expect(prazo.exists()).toBe(true)
    expect(prazo.text()).toContain('prazo do aviso 09/03/2027')
    expect(w.text()).not.toContain('previsão')
  })

  it('sem prazo do aviso a previsão de sempre continua', () => {
    const w = mount(CorpoDoCard, { props: { card: cardFin() } })
    expect(w.find('[data-e="prazo-do-aviso"]').exists()).toBe(false)
    expect(w.text()).toContain('previsão')
  })

  it('Oficina, DataScope e WESO em texto, com o detalhe no title', () => {
    const w = mount(CorpoDoCard, { props: { card: cardFin({
      oficina: { com: 1, total: 1, os: [{ numero_os: 17146, oficinas: 1, tipo: 'Instalação rastreador' }] },
      datascope: { estados: ['Finalizado'], os: [{ numero_os: 17146, estado: 'Finalizado' }] },
      weso: { ativas: 0, total: 1, placas: [{ placa: 'RUJ 8D32', ativa: false }] },
    }) } })
    const of = w.find('[data-e="pilula-oficina"]')
    expect(of.text().replace(/\s+/g, ' ')).toBe('Oficina 1 de 1 OS')
    expect(of.attributes('title')).toBe('OS 17146: 1 oficina')
    expect(w.find('[data-e="pilula-datascope"]').text().replace(/\s+/g, ' ')).toBe('DataScope Finalizado')
    const we = w.find('[data-e="pilula-weso"]')
    expect(we.text().replace(/\s+/g, ' ')).toBe('WESO 0 de 1 placa ativa')
    expect(we.attributes('title')).toBe('RUJ 8D32: não está na WESO')
  })

  it('card de outro painel (sem os campos novos) fica como era', () => {
    const w = mount(CorpoDoCard, { props: { card: cardFin({ termo: null }) } })
    expect(w.find('[data-e="assunto-tipo"]').exists()).toBe(false)
    expect(w.find('[data-e="pilula-oficina"]').exists()).toBe(false)
    expect(w.find('[data-e="pilula-weso"]').exists()).toBe(false)
  })
})

const BASE = '/api/paineis/financeiro/card/7/checklist'
function fichaCk(extra = {}) {
  return {
    card_id: 7, a_mao: false, deduzido: 'ressarcimento', finalizado: false,
    tipo: { chave: 'ressarcimento', titulo: 'Ressarcimento – Manutenção', nota: null },
    tipos: [{ chave: 'ressarcimento', titulo: 'Ressarcimento – Manutenção' },
            { chave: 'rescisao', titulo: 'Rescisão imediata / Aviso prévio' }],
    itens: [
      { id: 1, texto: 'Origem do ressarcimento', forma: 'escolha', opcoes: ['Manutenção', 'Outros'], feito: false, valor: null },
      { id: 2, texto: 'Motivo / descrição do ressarcimento', forma: 'texto', opcoes: [], feito: false, valor: null },
      { id: 3, texto: 'Finalizar OS de cobrança', forma: 'marcar', opcoes: [], feito: true, valor: null, por_nome: 'Erika', em: '2026-12-18T12:00:00-03:00' },
    ],
    feitos: 1, total: 3, ...extra }
}

describe('o checklist no card aberto', () => {
  it('mostra o tipo deduzido, a conta e as três formas de item', async () => {
    estado.gets[BASE] = fichaCk()
    const w = mount(ChecklistFinanceiroCard, { props: { cardId: 7 } })
    await flushPromises()
    expect(w.find('[data-e="ckf-conta"]').text()).toBe('1 de 3')
    expect(w.find('select[name="ckf-tipo"]').element.value).toBe('ressarcimento')
    expect(w.text()).toContain('pelo título da OS')
    expect(w.find('[data-item="1"] select').exists()).toBe(true)
    expect(w.find('[data-item="2"] textarea').exists()).toBe(true)
    expect(w.find('[data-item="3"] input[type="checkbox"]').element.checked).toBe(true)
    expect(w.text()).toContain('Erika')
  })

  it('marcar, escolher e escrever gravam no item certo', async () => {
    estado.gets[BASE] = fichaCk()
    const w = mount(ChecklistFinanceiroCard, { props: { cardId: 7 } })
    await flushPromises()
    await w.find('[data-item="3"] input').setValue(false)
    await flushPromises()
    await w.find('[data-item="1"] select').setValue('Outros')
    await flushPromises()
    await w.find('[data-item="2"] textarea').setValue('sensor quebrado')
    await w.find('[data-item="2"] textarea').trigger('change')
    await flushPromises()
    expect(estado.posts).toEqual([
      [`${BASE}/item/3`, { feito: false }],
      [`${BASE}/item/1`, { valor: 'Outros' }],
      [`${BASE}/item/2`, { valor: 'sensor quebrado' }],
    ])
  })

  it('trocar o tipo grava a escolha à mão; "Sem tipo" volta à dedução', async () => {
    estado.gets[BASE] = fichaCk()
    const w = mount(ChecklistFinanceiroCard, { props: { cardId: 7 } })
    await flushPromises()
    await w.find('select[name="ckf-tipo"]').setValue('rescisao')
    await flushPromises()
    await w.find('select[name="ckf-tipo"]').setValue('')
    await flushPromises()
    expect(estado.posts).toEqual([[`${BASE}/tipo`, { tipo_chave: 'rescisao' }],
                                  [`${BASE}/tipo`, { tipo_chave: null }]])
  })

  it('card finalizado trava tudo', async () => {
    estado.gets[BASE] = fichaCk({ finalizado: true })
    const w = mount(ChecklistFinanceiroCard, { props: { cardId: 7 } })
    await flushPromises()
    expect(w.find('select[name="ckf-tipo"]').attributes('disabled')).toBeDefined()
    expect(w.find('[data-item="3"] input').attributes('disabled')).toBeDefined()
  })

  it('a recusa do servidor aparece', async () => {
    estado.gets[BASE] = fichaCk()
    estado.falha = 'Esta opção não é do item.'
    const w = mount(ChecklistFinanceiroCard, { props: { cardId: 7 } })
    await flushPromises()
    await w.find('[data-item="1"] select').setValue('Outros')
    await flushPromises()
    expect(w.text()).toContain('Esta opção não é do item.')
  })
})

describe('a lista na aba Checklist de Cards', () => {
  const CFG = {
    tipos: [{ chave: 'rescisao', titulo: 'Rescisão imediata / Aviso prévio', palavras: ['RESCIS', 'RETIRADA'],
              problemas: [], nota: null, ativo: true, ordem: 3,
              itens: [{ id: 11, tipo_chave: 'rescisao', texto: 'Finalizar OS de cobrança', forma: 'marcar',
                        opcoes: [], ordem: 1, ativo: true },
                      { id: 12, tipo_chave: 'rescisao', texto: 'Velho', forma: 'marcar', opcoes: [], ordem: 2, ativo: false }] }],
    formas: ['marcar', 'escolha', 'texto'] }

  it('lista os tipos com a conta de itens ativos e abre o editor', async () => {
    estado.gets['/api/config/checklist-financeiro'] = CFG
    const w = mount(ChecklistFinanceiroConfig)
    await flushPromises()
    expect(w.text()).toContain('Rescisão imediata / Aviso prévio')
    expect(w.text()).toContain('1 item')
    await w.find('.ckfc__porta').trigger('click')
    expect(w.find('input[name="ckfc-palavras-rescisao"]').element.value).toBe('RESCIS, RETIRADA')
  })

  it('editar palavras, desativar item e acrescentar gravam pelas rotas da CFG', async () => {
    estado.gets['/api/config/checklist-financeiro'] = CFG
    const w = mount(ChecklistFinanceiroConfig)
    await flushPromises()
    await w.find('.ckfc__porta').trigger('click')
    const pal = w.find('input[name="ckfc-palavras-rescisao"]')
    await pal.setValue('RESCIS; CANCELAMENT')   // o setValue já dispara o change
    await flushPromises()
    expect(estado.puts[0]).toEqual(['/api/config/checklist-financeiro/tipo/rescisao',
      { titulo: 'Rescisão imediata / Aviso prévio', palavras: ['RESCIS', 'CANCELAMENT'], problemas: [], nota: null, ativo: true }])
    await w.findAll('.ckfc__item button')[0].trigger('click')
    await flushPromises()
    expect(estado.puts[1]).toEqual(['/api/config/checklist-financeiro/item/11',
      { texto: 'Finalizar OS de cobrança', opcoes: [], ordem: 1, ativo: false }])
    await w.find('input[name="ckfc-novo-rescisao"]').setValue('Conferir NF')
    await w.findAll('.ckfc__novo button').at(-1).trigger('click')
    await flushPromises()
    expect(estado.posts).toEqual([['/api/config/checklist-financeiro/item',
      { tipo_chave: 'rescisao', texto: 'Conferir NF', forma: 'marcar', opcoes: [] }]])
  })
})
