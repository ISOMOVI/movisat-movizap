// @vitest-environment jsdom
/* 09/12, dele: "3 sim" — o orçamento ganha "cancelar": marca com motivo, não
   apaga. Escrito ANTES do conserto (M17.1). */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ posts: [], permitidos: new Set(['ORC_1.1', 'ATD_1.2']) }))

const UM = (extra = {}) => ({
  id: 7, numero: 41, criado_em: '2026-12-09T10:00:00-03:00', total_centavos: 10000,
  total: '100,00', tecnico: 'Zz Tecnico', atendente: 'Zz', ordens_os: [999101],
  midia_id: null, conversa_id: 1, agendamento: null,
  itens: [{ ordem: 1, servico: 'PAGAMENTO DE TECNICO', quantidade_texto: '1 un',
            preco_unit: '100,00', valor: '100,00' }],
  ...extra,
})
let lista

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => Promise.resolve(rota.startsWith('/api/orcamentos/filtros')
      ? { tecnicos: [], atendentes: [] } : lista),
    post: (rota, corpo) => {
      estado.posts.push({ rota, corpo })
      return Promise.resolve(UM({ cancelado_em: '2026-12-09T11:00:00-03:00',
                                  cancelado_motivo: corpo.motivo, cancelado_por_nome: 'Zz' }))
    },
    put: () => Promise.resolve({}), del: () => Promise.resolve({}),
  },
  pedirBlob: () => Promise.resolve(new Blob()),
  definirToken: () => {}, temToken: () => true, quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))
vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {} }),
  useRouter: () => ({ replace: () => {}, push: () => {} }),
  RouterLink: { template: '<a><slot /></a>' },
}))
// ⚠️ Lê o valor VIVO: um `computed` sobre objeto não reativo guardaria o
// primeiro conjunto e o teste "sem ATD_1.2" mentiria.
vi.mock('./estado/sessao.js', () => ({
  sessao: { nome: 'Zz', telas: [], owner: false },
  codigosPermitidos: { get value() { return estado.permitidos } },
  sair: () => {},
}))

import Orcamentos from './telas/Orcamentos.vue'

async function montar() {
  const t = mount(Orcamentos, { attachTo: document.body })
  await flushPromises()
  return t
}
const botao = (t, texto) => t.findAll('button').find((b) => b.text().trim().toLowerCase() === texto)

beforeEach(() => {
  estado.posts = []
  estado.permitidos = new Set(['ORC_1.1', 'ATD_1.2'])
  lista = { itens: [UM()], total: 1, cancelados: 0, paginas: 1, soma: '100,00' }
})

describe('cancelar orçamento', () => {
  it('pede MOTIVO: sem motivo não chama a rota', async () => {
    const t = await montar()
    await botao(t, 'cancelar').trigger('click')
    const confirmar = botao(t, 'cancelar orçamento')
    expect(confirmar, 'diálogo com o botão de confirmar').toBeTruthy()
    expect(confirmar.attributes('disabled')).toBeDefined()
    expect(estado.posts).toHaveLength(0)
    t.unmount()
  })

  it('com motivo, chama a rota certa e mostra "Cancelado" com o motivo', async () => {
    const t = await montar()
    await botao(t, 'cancelar').trigger('click')
    await t.find('textarea').setValue('valor errado')
    lista = { itens: [UM({ cancelado_em: '2026-12-09T11:00:00-03:00', cancelado_motivo: 'valor errado',
                           cancelado_por_nome: 'Zz' })], total: 0, cancelados: 1, paginas: 1, soma: '0,00' }
    await botao(t, 'cancelar orçamento').trigger('click')
    await flushPromises()
    expect(estado.posts).toEqual([{ rota: '/api/orcamentos/7/cancelar', corpo: { motivo: 'valor errado' } }])
    expect(t.text()).toContain('Cancelado')
    expect(t.text()).toContain('valor errado')
    expect(botao(t, 'cancelar'), 'cancelado não oferece cancelar de novo').toBeFalsy()
    t.unmount()
  })

  it('quem não emite (sem ATD_1.2) não vê o botão', async () => {
    estado.permitidos = new Set(['ORC_1.1'])
    const t = await montar()
    expect(botao(t, 'cancelar')).toBeFalsy()
    t.unmount()
  })

  it('a tela não diz mais que "não se cancela"', async () => {
    const t = await montar()
    expect(t.text().toLowerCase()).not.toContain('não se cancela')
    t.unmount()
  })
})
