/*
 * @vitest-environment jsdom
 *
 * "PAGAMENTO TÉCNICOS" É A 1ª COLUNA DA ABA SERVIÇO DOS TÉCNICOS (16/12/2026, migração 157).
 *
 * 🔵 Dele, 16/12: *"Na aba 'Financeiro' a coluna inteira de pagamento técnicos, e suas amarrações,
 * chegadas e saídas, deve ir para a aba 'Serviço dos Técnicos' - deverá ser a primeira coluna com o
 * mesmo nome mesmo. O botão 'aprovar' são os itens que aparecerão na coluna movimentação apenas."*
 *
 * O que se prova: a coluna é a primeira, com o nome dela, desenha os grupos (o mesmo componente que
 * o Financeiro usava) e é a fila de trabalho (azul, nunca faixa); aprovar/mudar um pedido relê o
 * quadro, porque é isso que põe o serviço na Movimentação; e a tela CONTA o que ficou fora da
 * Movimentação por não ter pedido aprovado.
 */
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ quadro: null, gets: [] }))
const QUADRO = (sem) => ({
  titulo: 'Serviço dos técnicos', desde: '2026-11-01', varrido_em: '2026-12-16T12:00:00+00:00', escondidos_pela_data: 0,
  sem_aprovacao: sem,
  abas: [{ codigo_tela: 'PNL_1.4', titulo: 'Financeiro' }, { codigo_tela: 'PNL_1.6', titulo: 'Serviço dos técnicos' }],
  colunas: [
    { chave: 'pagamento_tecnicos', nome: 'Pagamento técnicos', total: 0, cards: [] },
    { chave: 'movimentacao', nome: 'Movimentação', total: 0, cards: [] },
    { chave: 'preparacao', nome: 'Preparação', total: 0, cards: [] },
    { chave: 'validacao', nome: 'Validação', total: 0, cards: [] },
    { chave: 'procfy', nome: 'Procfy', total: 0, cards: [] },
    { chave: 'enviado', nome: 'Enviado', total: 0, cards: [] },
  ],
})

vi.mock('./api/cliente.js', () => ({
  api: {
    get: vi.fn(async (rota) => { estado.gets.push(rota); return JSON.parse(JSON.stringify(estado.quadro)) }),
    post: vi.fn(async () => ({ ok: true })),
    put: vi.fn(async () => ({ ok: true })),
  },
  ErroDeApi: class extends Error {},
}))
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

const Tela = (await import('./telas/PainelServicoDosTecnicos.vue')).default
const STUB = { PagamentoTecnicos: { emits: ['mudou'], template: '<div class="stub-pagamento"><button class="stub-mudou" @click="$emit(\'mudou\')">mudou</button></div>' } }
const QUADRO_DA_TELA = '/api/paineis/servico-dos-tecnicos'

describe('Serviço dos técnicos: a coluna Pagamento técnicos', () => {
  let tela
  async function abrir(sem = 0) {
    estado.quadro = QUADRO(sem); estado.gets = []
    tela = mount(Tela, { attachTo: document.body, global: { stubs: STUB } })
    await flushPromises()
  }
  beforeEach(() => { document.body.innerHTML = '' })
  afterEach(() => tela && tela.unmount())
  const colunas = () => tela.findAll('.painel__quadro > .coluna')

  it('é a PRIMEIRA, com o mesmo nome, e desenha os grupos de pedidos', async () => {
    await abrir()
    expect(colunas().length).toBe(6)
    expect(colunas()[0].find('.coluna__nome').text()).toBe('Pagamento técnicos')
    expect(colunas()[0].find('.stub-pagamento').exists()).toBe(true)
    expect(colunas()[1].find('.coluna__nome').text()).toBe('Movimentação')
    expect(colunas()[1].find('.stub-pagamento').exists()).toBe(false)
  })

  it('é a fila de trabalho: azul e nunca faixa estreita, mesmo com zero; a Movimentação vazia vira faixa', async () => {
    await abrir()
    expect(colunas()[0].classes()).toContain('coluna--fila')
    expect(colunas()[0].classes()).not.toContain('coluna--estreita')
    expect(colunas()[1].classes()).toContain('coluna--estreita')
  })

  it('mudar um pedido (aprovar, devolver...) RELÊ o quadro: é o que põe o serviço na Movimentação', async () => {
    await abrir()
    const antes = estado.gets.filter((r) => r === QUADRO_DA_TELA).length
    await tela.find('.stub-mudou').trigger('click')
    await flushPromises()
    expect(estado.gets.filter((r) => r === QUADRO_DA_TELA).length).toBe(antes + 1)
  })

  it('a tela CONTA o que ficou fora da Movimentação por não ter pedido aprovado', async () => {
    await abrir(37)
    expect(tela.find('.painel__corte, .corte, [data-e="sem-aprovacao"]').exists()).toBe(true)
    expect(tela.find('[data-e="sem-aprovacao"]').text()).toMatch(/37 serviços sem pedido aprovado/)
    tela.unmount()
    await abrir(1)
    expect(tela.find('[data-e="sem-aprovacao"]').text()).toMatch(/1 serviço sem pedido aprovado/)
    tela.unmount()
    await abrir(0)
    expect(tela.find('[data-e="sem-aprovacao"]').exists()).toBe(false)
  })
})

describe('o componente dos grupos avisa quem o hospeda', () => {
  it('depois de uma ação que deu certo, emite "mudou"', () => {
    const fonte = readFileSync(join(process.cwd(), 'src', 'componentes', 'PagamentoTecnicos.vue'), 'utf8')
    expect(fonte).toMatch(/defineEmits\(\['mudou'\]\)/)
    expect(fonte).toMatch(/await carregar\(\)\s*\n\s*emit\('mudou'\)/)
  })
})
