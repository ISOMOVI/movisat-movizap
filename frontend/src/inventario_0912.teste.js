// @vitest-environment jsdom
/* ============================================================================
   CAR_1.1 — a aba Inventário na ficha do cliente e o Pareamento com a
   planilha (09/12/2026, pendências 5 e 14 do Financeiro).

   🚨 Escrito ANTES da tela (M17.1). A forma das respostas é a das rotas novas
   do FPSL (`car/inventario/{cnpj}`, `car/pareamento`), conferida no teste do
   backend `tests/teste_carteira_inventario_0912.py`.
   ⚠️ A tela redesenha do que o SERVIDOR devolveu: depois de casar/desfazer
   ela relê, e o teste prova pela releitura.
   ============================================================================ */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({
  respostas: [], gets: [], posts: [],
  sessao: { usuario: { nome: 'Iago', owner: true }, telas: [] },
}))

function responder(caminho) {
  for (const [prefixo, valor] of estado.respostas) {
    if (caminho.startsWith(prefixo)) {
      return Promise.resolve(typeof valor === 'function' ? valor(caminho) : JSON.parse(JSON.stringify(valor)))
    }
  }
  return Promise.reject(new Error('sem resposta de teste para ' + caminho))
}

vi.mock('./api/fpsl.js', () => ({
  fpsl: {
    get: (c) => { estado.gets.push(c); return responder(c) },
    post: (c, corpo) => { estado.posts.push({ c, corpo }); return responder('POST ' + c) },
    put: (c) => responder('PUT ' + c),
    del: (c) => responder('DEL ' + c),
    baixar: () => Promise.resolve(),
  },
}))
vi.mock('./estado/sessao.js', () => ({ sessao: estado.sessao }))
vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: {}, query: {}, params: {} }),
  useRouter: () => ({ push: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

import ContasAReceber from './telas/financeiro/ContasAReceber.vue'

const STUBS = { global: { stubs: { RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } } } }

function botao(w, texto) {
  const b = w.findAll('button').find((x) => x.text().trim().includes(texto))
  if (!b) throw new Error('botão não achado: ' + texto)
  return b
}

const CNPJ = '23076958000161'
const CLIENTES = { competencia: '2026-12', contratos: [
  { termo_id: 2259, cnpj: CNPJ, nome: 'HORSE LOCADORA', numero: '765', empresa: 'MOVISAT',
    situacao: 'ATIVO', placas_ativas: 3, placas_sem_valor: 1, valor_mensal_total: '140,00', divergencia: null },
] }
function inventario(pareada = true) {
  return {
    cnpj: CNPJ, contrato_ativas: 3, falhas: [],
    ativas_sem_valor: pareada ? [] : [{ placa_chave: 'NOV1A11', placa_texto: 'NOV1A11', situacao: 'ATIVA' }],
    placas: [
      { id: 1, numero: '765', placa_chave: 'AAA1B23', placa_texto: 'AAA 1B23', placa_tipo: 'placa_br', item: '1',
        valor_vigente: '70,00', valor_motivo: null, vigente_desde: '2026-11', encerra_em: null,
        situacao: 'COBRAVEL', fonte: 'planilha', por: 'carga', pareada_placa: null },
      { id: 2, numero: '765', placa_chave: 'FUT1A11', placa_texto: 'FUT1A11', placa_tipo: 'placa_br', item: '',
        valor_vigente: '70,00', valor_motivo: 'termo 9001 (RESCISAO)', vigente_desde: '2026-12',
        encerra_em: '2027-03-09', situacao: 'COBRAVEL', fonte: 'termo', por: 'movizap:Iago', pareada_placa: null },
      ...(pareada ? [{ id: 3, numero: '765', placa_chave: 'NOV1A11', placa_texto: 'NOV1A11', placa_tipo: 'placa_br',
        item: '2', valor_vigente: '71,00', valor_motivo: 'pareada com a linha 9 da planilha (PLA 1A11)',
        vigente_desde: '2026-12', encerra_em: null, situacao: 'COBRAVEL', fonte: 'pareamento',
        por: 'movizap:Iago', pareada_placa: null }] : []),
    ],
    ficha: [{ id: 50, numero: '765', placa_chave: 'FUT1A11', item: '', acao: 'SAI', valor_de: '70,00',
              valor_para: null, competencia: '2027-03', fonte: 'termo',
              motivo: 'termo 9001 (RESCISAO): rescisão, fim em 09/03/2027', por: 'movizap:Iago',
              criado_em: '2026-12-09T18:00:00+00:00', termo_id: 9001, anula_id: null }],
  }
}
function pareamento(casada = false) {
  return {
    placas: casada ? 0 : 1,
    clientes: casada ? [] : [{
      cnpj: CNPJ, nome: 'HORSE LOCADORA', valores: ['71,00', '93,00'],
      contrato_sem_par: [{ placa_chave: 'NOV1A11', placa_texto: 'NOV1A11',
        sugestao: { regra: 'substituicao', carteira_placa_id: 9, placa_texto: 'PLA 1A11', valor: '71,00' } }],
      carteira_sem_contrato: [
        { id: 9, numero: '765', placa_chave: 'PLA1A11', placa_texto: 'PLA 1A11', placa_tipo: 'placa_br', item: '2', valor: '71,00', situacao: 'COBRAVEL' },
        { id: 10, numero: '765', placa_chave: 'OUT1A11', placa_texto: 'OUT 1A11', placa_tipo: 'placa_br', item: '3', valor: '93,00', situacao: 'COBRAVEL' },
      ],
    }],
    casadas: casada ? [{ id: 77, cnpj: CNPJ, placa_chave: 'NOV1A11', placa_texto: 'NOV1A11', valor: '71,00',
                         por: 'movizap:Iago', criado_em: '2026-12-09T18:00:00+00:00' }] : [],
  }
}

let casou = false
function respostas() {
  casou = false
  return [
    ['car/prefatura', { totais: { clientes: 1, placas: 3, com_valor: 2, sem_valor: 1, total: '140,00', cobertura: 0.66 },
                        faturado: { lido: false } }],
    ['car/clientes', CLIENTES],
    ['car/fila-sem-valor', { competencia: '2026-12', fila: [] }],
    ['car/cliente/', { totais: { contratos: 1, placas: 3, total: '140,00' } }],
    ['car/inventario/', () => inventario(true)],
    ['car/pareamento', () => pareamento(casou)],
    ['POST car/pareamento/desfazer', () => { casou = false; return { desfeito: true } }],
    ['POST car/pareamento', () => { casou = true; return { valor: '71,00' } }],
  ]
}

beforeEach(() => {
  estado.respostas = respostas()
  estado.gets = []; estado.posts = []
})

describe('CAR_1.1 — Inventário na ficha do cliente', () => {
  it('a aba Inventário lê o inventário do cliente e mostra valor, situação, fim e fonte', async () => {
    const w = mount(ContasAReceber, STUBS)
    await flushPromises()
    await botao(w, 'Abrir').trigger('click')
    await flushPromises()
    await botao(w.find('.gaveta-fin'), 'Inventário').trigger('click')
    await flushPromises()
    expect(estado.gets).toContain(`car/inventario/${CNPJ}`)
    const t = w.find('.gaveta-fin').text()
    expect(t).toContain('AAA 1B23')
    expect(t).toContain('R$ 70,00')
    expect(t).toContain('09/03/2027')          // cobra até o fim do aviso prévio
    expect(t).toContain('pareamento')
    expect(t).toContain('rescisão, fim em 09/03/2027')  // o histórico (ficha)
    // 09/12, dele: sem números de resumo no topo da aba; eles ficam numa
    // linha abaixo da tabela.
    expect(w.find('.car__inv-numeros').exists()).toBe(false)
    expect(w.find('.car__inv-conta').text()).toContain('3 placas ativas no contrato')
  })

  it('"Desfazer" na linha pareada chama a rota e relê o inventário', async () => {
    const w = mount(ContasAReceber, STUBS)
    await flushPromises()
    await botao(w, 'Abrir').trigger('click')
    await flushPromises()
    await botao(w.find('.gaveta-fin'), 'Inventário').trigger('click')
    await flushPromises()
    const antes = estado.gets.filter((g) => g.startsWith('car/inventario/')).length
    await botao(w.find('.gaveta-fin'), 'Desfazer').trigger('click')
    await flushPromises()
    expect(estado.posts).toContainEqual({ c: 'car/pareamento/desfazer', corpo: { cnpj: CNPJ, placa_contrato: 'NOV1A11' } })
    expect(estado.gets.filter((g) => g.startsWith('car/inventario/')).length).toBe(antes + 1)
  })
})

describe('CAR_1.1 — Pareamento com a planilha', () => {
  it('lista por cliente com a sugestão MARCADA, casa pela rota e redesenha da releitura', async () => {
    const w = mount(ContasAReceber, STUBS)
    await flushPromises()
    await botao(w, 'Pareamento com a planilha').trigger('click')
    await flushPromises()
    const dlg = w.find('[aria-label="Pareamento com a planilha"]')
    expect(dlg.text()).toContain('HORSE LOCADORA')
    expect(dlg.text()).toContain('substituição')
    const sel = dlg.find('select')
    expect(sel.element.value).toBe('9')     // a sugestão vem escolhida
    await botao(dlg, 'Casar').trigger('click')
    await flushPromises()
    expect(estado.posts).toContainEqual({ c: 'car/pareamento',
      corpo: { cnpj: CNPJ, placa_contrato: 'NOV1A11', carteira_placa_id: 9 } })
    const depois = w.find('[aria-label="Pareamento com a planilha"]')
    expect(depois.find('select').exists()).toBe(false)   // o servidor tirou da lista
    expect(depois.text()).toContain('Casadas')
    await botao(depois, 'Desfazer').trigger('click')
    await flushPromises()
    expect(estado.posts).toContainEqual({ c: 'car/pareamento/desfazer', corpo: { cnpj: CNPJ, placa_contrato: 'NOV1A11' } })
    expect(w.find('[aria-label="Pareamento com a planilha"] select').exists()).toBe(true)
  })

  it('sem escolha não casa e diz por quê', async () => {
    const w = mount(ContasAReceber, STUBS)
    await flushPromises()
    await botao(w, 'Pareamento com a planilha').trigger('click')
    await flushPromises()
    const dlg = w.find('[aria-label="Pareamento com a planilha"]')
    await dlg.find('select').setValue('')
    await botao(dlg, 'Casar').trigger('click')
    await flushPromises()
    expect(estado.posts).toEqual([])
    expect(dlg.text()).toContain('Escolha a linha da planilha')
  })
})
