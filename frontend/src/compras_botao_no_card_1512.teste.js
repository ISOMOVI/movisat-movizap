/**
 * @vitest-environment jsdom
 *
 * O BOTÃO "Registrar compra" NO CARD (15/12/2026).
 * 🔵 Dele: *"para a coluna de comprado e botão final de vincular a compra a qual
 * item do inventário"*.
 *
 * 🚨 O `DialogoDeChamado` serve VÁRIOS painéis. O botão novo só pode existir no
 * painel Compras (`PNL_1.7`) E com o card na coluna "Comprado" -- nos outros
 * painéis e nas outras colunas, nada muda (o risco de 25/11).
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ etapa: 7787, gets: [] }))
const ETAPAS = [{ id: 7547, titulo: 'Nova solicitação' }, { id: 7786, titulo: 'Em cotação' }, { id: 7787, titulo: 'Comprado' }]
const CARD = { id: 9001, etapa_id: 7787, cliente: 'Iago', cliente_id: null, numero_os: null, numero_ordem: null, os_id: null,
  situacao_id: null, formulario: 'Sugestão de compras', slug: 'compras', resumo: 'Buzzer', criada_em: '2026-12-15T10:00:00-03:00',
  observacoes: 0, anexos: 0, placas: [], tecnicos: [], termo: null, termo_a_mao: false, desfecho: null }

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (url) => {
      estado.gets.push(String(url))
      if (String(url).includes('/api/paineis/compras/card/')) {
        return Promise.resolve({ card_id: 9001, compra: null, pedido: {}, itens: [], estados: [],
          opcoes: { categorias: [], centros_custo: [], formas_pagamento: [] } })
      }
      return Promise.resolve(String(url).includes('/chamado/')
        ? { card: { ...CARD, etapa_id: estado.etapa }, chamado: { solicitacao_id: 7001, respostas: [] }, observacoes: [], historico: [], etapas: ETAPAS }
        : {})
    },
    post: () => Promise.resolve({}),
    put: () => Promise.resolve({}),
    del: () => Promise.resolve({}),
  },
  enviarFormulario: () => Promise.resolve({}),
  ErroDeApi: class ErroDeApi extends Error {},
  baixarArquivo: () => Promise.resolve(),
}))

vi.mock('./estado/sessao.js', () => ({
  sessao: { nome: 'Iago', usuario: { owner: true, id: 1 }, owner: true, telas: [] },
  codigosPermitidos: { value: new Set(['PNL_1.7']) },
  sair: () => {},
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: {}, query: {}, params: {} }),
  useRouter: () => ({ push: () => {}, replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

import DialogoDeChamado from './componentes/DialogoDeChamado.vue'

async function montar(aba, etapa) {
  estado.etapa = etapa
  const t = mount(DialogoDeChamado, { props: { card: { ...CARD, etapa_id: etapa }, aba, rotuloFinalizar: 'Finalizar' }, attachTo: document.body })
  await flushPromises()
  return t
}
const botao = () => document.body.querySelector('[data-e="registrar-compra"]')

beforeEach(() => { document.body.innerHTML = ''; estado.gets = [] })

describe('"Registrar compra" só no painel Compras e na coluna Comprado', () => {
  it('aparece com o card do Compras em "Comprado", e abre o passo a passo', async () => {
    const t = await montar('PNL_1.7', 7787)
    expect(botao()).not.toBeNull()
    expect(botao().textContent.trim()).toBe('Registrar compra')
    botao().click()
    await flushPromises()
    expect(estado.gets).toContain('/api/paineis/compras/card/9001/compra')
    expect(document.body.querySelector('[aria-label="Registrar compra"]')).not.toBeNull()
    t.unmount()
  })

  it('🚨 não aparece nas outras colunas do Compras', async () => {
    for (const etapa of [7547, 7786]) {
      const t = await montar('PNL_1.7', etapa)
      expect(botao(), 'etapa ' + etapa).toBeNull()
      t.unmount()
    }
  })

  it('🚨 não aparece nos outros painéis nem na Operação, mesmo numa etapa chamada "Comprado"', async () => {
    for (const aba of ['PNL_1.4', 'PNL_1.5', '']) {
      const t = await montar(aba, 7787)
      expect(botao(), 'aba ' + (aba || 'Operação')).toBeNull()
      t.unmount()
    }
  })
})
