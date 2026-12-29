// @vitest-environment jsdom
/* 28/12 — o chat interno toca como o WhatsApp (dele: "ao chegar mensagem interna, notificação com som,
   como do whatsapp externo também"), e as abas do Hub Técnicos aparecem nas telas dele. */
import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

import { decidirToqueChat } from './util/regraToque.js'

const sessao = vi.hoisted(() => ({ telas: [] }))
vi.mock('./estado/sessao.js', () => ({ sessao }))

import AbasDoHub from './telas/operacional/AbasDoHub.vue'

describe('quando o chat interno toca', () => {
  it('a primeira leitura depois de abrir o painel nunca toca', () => {
    expect(decidirToqueChat(null, 5).tocar).toBe(false)
    expect(decidirToqueChat(undefined, 0).tocar).toBe(false)
  })
  it('toca quando a conta de não lidas sobe; igual ou caindo, não', () => {
    expect(decidirToqueChat(0, 1).tocar).toBe(true)
    expect(decidirToqueChat(3, 4).tocar).toBe(true)
    expect(decidirToqueChat(4, 4).tocar).toBe(false)
    expect(decidirToqueChat(4, 0).tocar).toBe(false)
  })
  it('com a tela do chat aberta e à vista não toca', () => {
    expect(decidirToqueChat(0, 2, true)).toEqual({ tocar: false, motivo: 'chat à vista' })
  })
})

describe('as abas do Hub Técnicos', () => {
  const LINK = { props: ['to'], template: '<a :href="to"><slot /></a>' }
  const montar = (atual) => mount(AbasDoHub, { props: { atual }, global: { stubs: { RouterLink: LINK } } })
  it('quem alcança o Hub vê as 4 abas dele e o caminho para Serviços e pagamento; a atual não é link', () => {
    sessao.telas = [{ codigo: 'OPE_2.1' }]
    const w = montar('tecnicos')
    expect(w.findAll('.ope__aba').map((x) => x.text())).toEqual(['OS do técnico', 'Técnicos', 'Agenda', 'Orçamentos', 'Serviços e pagamento'])
    expect(w.find('[aria-current="page"]').text()).toBe('Técnicos')
    expect(w.findAll('a').map((a) => a.attributes('href'))).toEqual(['/operacional/tecnicos', '/agendamentos', '/orcamentos', '/paineis/financeiro'])
  })
  it('quem NÃO alcança o Hub não vê a faixa', () => {
    sessao.telas = [{ codigo: 'TEC_1.1' }]
    expect(montar('tecnicos').find('nav').exists()).toBe(false)
  })
})
