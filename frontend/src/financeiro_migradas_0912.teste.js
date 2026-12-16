// @vitest-environment jsdom
/* ============================================================================
   As 5 telas do Financeiro migradas do FPSL (09/12/2026).

   🚨 Escrito ANTES das telas (M17.1): contra os componentes provisórios, todo
   caso aqui falha. As respostas têm a FORMA medida no FPSL de produção em
   09/12 (GET pela ponte), com valores reduzidos.
   🔵 Dele: *"escrita já"* -- cada tela prova que a ação dela chama o caminho
   certo, com o corpo certo, pela passagem `/api/fpsl`.
   ============================================================================ */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({
  respostas: [],          // [[prefixo, valor | fn(caminho)]]
  gets: [], posts: [], puts: [], baixados: [],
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
    put: (c, corpo) => { estado.puts.push({ c, corpo }); return responder('PUT ' + c) },
    del: (c) => responder('DEL ' + c),
    baixar: (c, nome) => { estado.baixados.push({ c, nome }); return Promise.resolve() },
  },
}))
vi.mock('./estado/sessao.js', () => ({ sessao: estado.sessao }))
vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: {}, query: {}, params: {} }),
  useRouter: () => ({ push: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

import FinanceiroResumo from './telas/financeiro/FinanceiroResumo.vue'
import Cobranca from './telas/financeiro/Cobranca.vue'
import ConferenciaFechamento from './telas/financeiro/ConferenciaFechamento.vue'
import ContasAReceber from './telas/financeiro/ContasAReceber.vue'
import GerarContasAReceber from './telas/financeiro/GerarContasAReceber.vue'

const STUBS = { global: { stubs: { RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } } } }

function botao(w, texto) {
  const b = w.findAll('button').find((x) => x.text().trim().includes(texto))
  if (!b) throw new Error('botão não achado: ' + texto)
  return b
}

beforeEach(() => {
  estado.respostas = []
  estado.gets = []; estado.posts = []; estado.puts = []; estado.baixados = []
  globalThis.URL.createObjectURL = vi.fn(() => 'blob:x')
  globalThis.URL.revokeObjectURL = vi.fn()
  window.confirm = vi.fn(() => true)
  window.prompt = vi.fn(() => 'motivo de teste')
})

// ── REC_1.1 ────────────────────────────────────────────────────────────────
// 🔵 10/12: os cartões passaram a ser os quatro dele (faturado do mês anterior,
// entradas, saídas, expectativa), de `receita/cartoes`. O detalhe de cada um é
// provado em `resumos_cartoes_1012.teste.js`; aqui fica a tela inteira de pé.
const CARTOES = {
  anterior: '2026-11', atual: '2026-12',
  faturado: { competencia: '2026-11', total: '141274,55', linhas: 1650 },
  entradas: { competencia: '2026-11', termos: 18, placas: 29, valor: null, por_tipo: [] },
  saidas: { competencia: '2026-11', termos: 10, placas: 91, valor: null, por_tipo: [] },
  expectativa: { competencia: '2026-12', fixo: '148969,23', placas: 1719, variavel: '21941,40', os: 2,
                 total: '170910,63' },
}
const SERIE = { serie: [
  { competencia: '2026-10', agendado: false, linhas: 1600, total: '139000,10' },
  { competencia: '2026-11', agendado: false, linhas: 1650, total: '141274,55' },
  { competencia: '2026-12', agendado: true, linhas: 1455, total: '123976,65' },
] }

describe('REC_1.1 — Resumo', () => {
  it('desenha os quatro cartões, o gráfico e a série', async () => {
    estado.respostas = [['receita/cartoes', CARTOES], ['receita/serie', SERIE]]
    const w = mount(FinanceiroResumo, STUBS)
    await flushPromises()
    expect(w.text()).toContain('Faturado · 2026-11')
    expect(w.text()).toContain('R$ 141274,55')
    expect(w.text()).toContain('Expectativa · 2026-12')
    expect(w.findAll('[data-barra]')).toHaveLength(3)
    expect(w.findAll('tbody tr').length).toBeGreaterThanOrEqual(3)
    // 🔵 10/12, dele (já pedido em 03/12 e 08/12): o cartão de bastidor do
    // espelho NÃO aparece, nem com a rotina desligada -- a tela mostra o dado,
    // não o motivo de faltar.
    for (const lixo of ['Sem dado de recebido', 'Espelho do ERP', 'Sincronizado em',
                        'Última passada', 'desligada']) {
      expect(w.text()).not.toContain(lixo)
    }
  })

  it('"Baixar" gera o CSV da série no navegador', async () => {
    estado.respostas = [['receita/cartoes', CARTOES], ['receita/serie', SERIE]]
    const w = mount(FinanceiroResumo, STUBS)
    await flushPromises()
    await botao(w, 'Baixar').trigger('click')
    expect(URL.createObjectURL).toHaveBeenCalled()
  })
})

// ── COB_1.1 ────────────────────────────────────────────────────────────────
const MACROS = {
  contrato_diz: '141274,55', linhas_do_mes: 1650, erp_cobrou: null, recebido: null, em_aberto: null,
  espelho: { lido: true, linhas: 3070 },
  faixas: [{ faixa: 'a vencer', clientes: null, valor: null }, { faixa: '1 a 30 dias', clientes: 4, valor: '900,00' }],
  devedores: [],
  contraprova: { existe: true, competencia: '2026-11', placas: 1491, sustentadas: 1082, achados: 409,
                 por_situacao: { ATIVA: 1082, RESCINDIDA: 150 } },
  rotina: { ligada: false, carencia_dias: '7', ultima_em: '2026-12-09T15:54:40+00:00', resultado: 'desligada' },
}
const EM_ABERTO = { itens: [
  { leitura_id: 7, cnpj: '55524605000173', cliente: 'ELVINO SOARES', competencia: '2026-11',
    vencimento: '2026-12-10', lancamentos: 2, total: '5215,60' },
], total: '5215,60' }

describe('COB_1.1 — Cobrança', () => {
  it('desenha as macros, sem numeração e sem comentário do dado', async () => {
    estado.respostas = [['cobranca/macros', MACROS], ['car/gerar/em-aberto', EM_ABERTO]]
    const w = mount(Cobranca, STUBS)
    await flushPromises()
    // 09/12, dele: sem cartões de resumo no topo -- os 4 números saíram.
    expect(w.find('.cob__tiles').exists()).toBe(false)
    expect(w.text()).not.toContain('O contrato diz')
    expect(w.text()).toContain('409')
    expect(w.text()).toContain('Sem registros.')
    expect(w.text()).not.toMatch(/\b1 ·/)
    expect(w.text()).not.toContain('espelho desligado')
    expect(w.text()).toContain('ELVINO SOARES')
  })

  it('"Recebido" na ficha do em aberto grava pela ponte', async () => {
    estado.respostas = [['cobranca/macros', MACROS], ['car/gerar/em-aberto', EM_ABERTO],
                        ['POST car/gerar/fechamento/7/recebido', { id: 7 }]]
    const w = mount(Cobranca, STUBS)
    await flushPromises()
    await botao(w, 'Abrir').trigger('click')
    await botao(w, 'Recebido').trigger('click')
    await flushPromises()
    expect(estado.posts).toEqual([{ c: 'car/gerar/fechamento/7/recebido',
                                    corpo: { cnpj: '55524605000173', recebido: true } }])
  })

  it('Exportar baixa o em aberto filtrado como CSV', async () => {
    estado.respostas = [['cobranca/macros', MACROS], ['car/gerar/em-aberto', EM_ABERTO]]
    const w = mount(Cobranca, STUBS)
    await flushPromises()
    await botao(w, 'Exportar').trigger('click')
    expect(URL.createObjectURL).toHaveBeenCalled()
  })
})

// ── FIN_1.1 ────────────────────────────────────────────────────────────────
const CONF = { itens: [
  { numero_os: 16991, harmonit_ok: true, datascope_ok: null, datascope_form_state: 'Aprovado análise técnica',
    weso_ok: true, detalhe: 'a WESO diz produto X', conferido_em: '2026-10-31T12:31:30+00:00',
    finalizado_em: '2026-10-07T18:01:33+00:00', finalizado_por: 'Iago Santos', acao_ok: true,
    modelo_ok: false, status_str: 'Iniciada', problema: 7421 },
] }
const CONF_INT = { ativa: true, intervalo_min: 60, ultima_em: '2026-12-09T16:04:29+00:00',
                   ultimo_resultado: '21 conferidas, 0 datas preenchidas', atrasada: false, sem_registro: false }

describe('FIN_1.1 — Conferência de Fechamento', () => {
  it('desenha a grade com os vereditos e o estado da rotina', async () => {
    estado.respostas = [['conferencia-fechamento/interruptor', CONF_INT], ['conferencia-fechamento', CONF]]
    const w = mount(ConferenciaFechamento, STUBS)
    await flushPromises()
    expect(w.text()).toContain('16991')
    expect(w.text()).toContain('diverge')
    expect(w.text()).toContain('ainda não')
    expect(w.text()).toContain('Rotina ligada')
    // 🔵 15/12 (UX, item 14): a tela não comenta a chave ("Roda sozinha a cada 60 min — ligar não roda
    // na hora" saiu). Fica o estado: a última passada.
    expect(w.text()).toContain('Última passada')
    expect(w.text()).not.toContain('a cada 60 min')
  })

  it('o interruptor grava o que foi pedido e "Rodar agora" chama a rotina', async () => {
    estado.respostas = [['conferencia-fechamento/interruptor', CONF_INT], ['conferencia-fechamento', CONF],
                        ['PUT conferencia-fechamento/interruptor', { ...CONF_INT, ativa: false }],
                        ['POST conferencia-fechamento/rodar-agora', { conferidas: 3, em_servico_realizado: 1, janela_dias: 30,
                                                                      datascope_sincronizadas: 0, datas_preenchidas: 0 }]]
    const w = mount(ConferenciaFechamento, STUBS)
    await flushPromises()
    await w.find('input[type="checkbox"]').setValue(false)
    await flushPromises()
    expect(estado.puts).toEqual([{ c: 'conferencia-fechamento/interruptor', corpo: { ativa: false } }])
    expect(w.text()).toContain('Rotina desligada')
    await botao(w, 'Rodar agora').trigger('click')
    await flushPromises()
    expect(estado.posts.map((p) => p.c)).toEqual(['conferencia-fechamento/rodar-agora'])
    expect(w.text()).toContain('3 OS conferidas')
  })
})

// ── CAR_1.1 ────────────────────────────────────────────────────────────────
const PREFATURA = {
  totais: { clientes: 478, placas: 2946, com_valor: 1142, sem_valor: 1804, total: '96678,02', cobertura: 0.3876,
            clientes_em_uso_sem_faturar: 61 },
  faturado: { lido: true, totais: { clientes: 237, mensalidade: '140518,13', recebido: '12076,57', em_aberto: '128761,16' } },
}
const CLIENTES = { competencia: '2026-11', contratos: [
  { termo_id: 2259, cnpj: '23076958000161', nome: 'HORSE LOCADORA', numero: '765', empresa: 'MOVISAT',
    situacao: 'ATIVO', placas_ativas: 335, placas_sem_valor: 335, valor_mensal_total: null, divergencia: null },
  { termo_id: 2260, cnpj: '23076958000161', nome: 'HORSE LOCADORA', numero: '766', empresa: 'MOVISAT',
    situacao: 'ATIVO', placas_ativas: 5, placas_sem_valor: 0, valor_mensal_total: '500,50', divergencia: null },
] }
const TERMO = { competencia: '2026-11', termo_id: 2259, cnpj: '23076958000161', porque_sem_linhas: null,
  contrato: { cliente: { cnpj: '23076958000161', nome: 'HORSE LOCADORA' }, termo_id: 2259, numero: '765',
              situacao: 'ATIVO', motivo: '335 placa(s)', assinado: true, placas: 335, com_valor: 0, sem_valor: 335,
              divergencia: null, linhas: [{ placa: 'BQI5647', situacao: 'ATIVA', valor: null, fonte_do_valor: '', motivo: null }] },
  historico_preco: [] }
const FATURADO = { ativa: false, intervalo_h: 24, ultima_em: '2026-12-09T16:04:01+00:00', ultimo_resultado: 'desligada',
  atrasada: false, sem_registro: false, botao: { pode: true, motivo: '' },
  espelho: { lancamentos: 3070, lido_em: '2026-10-30T12:17:38+00:00', competencia_de: '2025-02', competencia_ate: '2027-09' } }

function respostasCar() {
  return [
    ['car/prefatura', PREFATURA], ['car/clientes', CLIENTES],
    ['car/fila-sem-valor', { competencia: '2026-11', fila: [{ termo_id: 2259, numero: '765', cnpj: '23076958000161', placas: 335, sem_valor: 335 }] }],
    ['car/faturado/interruptor', FATURADO],
    ['car/cliente/', { totais: { contratos: 2, placas: 340, total: '500,50' } }],
    ['car/termo/2259', TERMO],
    ['POST car/termo/2259/preco', { evento_id: 99, por: 'movizap:Iago' }],
    ['POST car/lote/preco', { lancados: 1, repetidos: 0, recusados: [] }],
    ['PUT car/faturado/interruptor', { ...FATURADO, ativa: true }],
  ]
}

describe('CAR_1.1 — Contas a Receber', () => {
  it('agrupa por cliente (10/12, dele: sem o bloco de totais no topo)', async () => {
    estado.respostas = respostasCar()
    const w = mount(ContasAReceber, STUBS)
    await flushPromises()
    expect(w.text()).toContain('HORSE LOCADORA')
    expect(w.text()).toContain('1 clientes')
    expect(w.text()).not.toContain('Mensalidade do contrato')
  })

  it('"Lançar preço" no contrato aberto da ficha grava o evento pela ponte', async () => {
    estado.respostas = respostasCar()
    const w = mount(ContasAReceber, STUBS)
    await flushPromises()
    await botao(w, 'Abrir').trigger('click')
    await flushPromises()
    // 10/12 (C1, mockup 2 aprovado): a aba é "Termos", e "Abrir" mostra o
    // termo na própria aba; as ações de preço ficam em "Preço e ações"
    await botao(w.find('.gaveta-fin'), 'Termos').trigger('click')
    await flushPromises()
    await botao(w.find('.gaveta-fin'), 'Abrir').trigger('click')
    await flushPromises()
    await botao(w.find('.car__termo-detalhe'), 'Preço e ações').trigger('click')
    await flushPromises()
    expect(w.text()).toContain('Termo 765')
    await w.find('input[name="acValor"]').setValue('199,90')
    await w.find('input[name="acMotivo"]').setValue('carga inicial')
    await botao(w.find('.gaveta-fin'), 'Lançar preço').trigger('click')
    await flushPromises()
    expect(estado.posts[0].c).toBe('car/termo/2259/preco')
    expect(estado.posts[0].corpo).toMatchObject({ valor: '199,90', motivo: 'carga inicial' })
    expect(estado.posts[0].corpo.competencia).toMatch(/^\d{4}-\d{2}$/)
  })

  it('o lote lança preço nos primeiros da fila', async () => {
    estado.respostas = respostasCar()
    const w = mount(ContasAReceber, STUBS)
    await flushPromises()
    await botao(w, 'Lançar preço em lote').trigger('click')
    await w.find('input[name="loteValor"]').setValue('99,00')
    await w.find('input[name="loteMotivo"]').setValue('carga')
    await botao(w.find('[aria-label="Lançar preço em lote"]'), 'Lançar').trigger('click')
    await flushPromises()
    const p = estado.posts.find((x) => x.c === 'car/lote/preco')
    expect(p.corpo).toMatchObject({ termos: [2259], valor: '99,00', motivo: 'carga' })
  })

  it('o espelho do faturado liga a rotina e exporta a pré-fatura pela ponte', async () => {
    estado.respostas = respostasCar()
    const w = mount(ContasAReceber, STUBS)
    await flushPromises()
    await botao(w, 'Espelho do faturado').trigger('click')
    await botao(w, 'Ligar a rotina').trigger('click')
    await flushPromises()
    expect(estado.puts).toEqual([{ c: 'car/faturado/interruptor', corpo: { ativa: true } }])
    await botao(w, 'Exportar pré-fatura').trigger('click')
    await flushPromises()
    expect(estado.baixados[0].c).toMatch(/^car\/prefatura\.csv\?competencia=\d{4}-\d{2}$/)
  })
})

// ── CAR_1.2 ────────────────────────────────────────────────────────────────
function lote(vencimento, nLancamentos = 3) {
  const docs = [
    { cnpj: '1', nome: 'ALFA', fixo: '100,00', variavel: null, total: '100,00', total_centavos: 10000,
      fixo_linhas: [{ termo_id: 11, numero: '8771', placas: 2, em_uso: 2, valor: '100,00', assinado: true }],
      variavel_linhas: [], pendencias: [], situacao: 'sem pendência', geravel: true },
    { cnpj: '2', nome: 'BETA', fixo: '50,00', variavel: '20,00', total: '70,00', total_centavos: 7000,
      fixo_linhas: [], variavel_linhas: [{ numero_os: 17082, itens: [{ descricao: 'AVISO PRÉVIO' }], total: '20,00' }],
      pendencias: ['conferir amarração'], situacao: 'conferir amarração', geravel: true },
  ]
  const lanc = Array.from({ length: nLancamentos }, (_, i) => ({
    cnpj: i % 2 ? '2' : '1', cliente: i % 2 ? 'BETA' : 'ALFA', descricao: 'linha ' + i,
    centro_custo: 'Mensalidades', categoria: 'Boleto', vencimento, valor: '10,00' }))
  return {
    competencia: '2026-11', competencia_extenso: 'novembro de 2026', vencimento,
    documentos: docs, lancamentos: lanc,
    fora: [{ motivo: 'sem preço lançado na CAR', clientes: 268, onde: 'Lançar preço' }],
    totais: { a_gerar: 2, lancamentos: nLancamentos, fixo: '150,00', variavel: '20,00', total: '170,00',
              cobrado_hoje: '139138,32', com_achado: 1, sem_preco: 268 },
    limites: { harmonit_continua_faturando: true }, weso: { lido: true, idade_h: 11.8 },
    faturado: { lido: true, lido_em: '2026-10-30T12:17:38+00:00' },
    variavel: { totais: { os_a_gerar: 1 } }, prefatura_totais: { clientes: 478 },
  }
}

describe('CAR_1.2 — Gerar Contas a Receber', () => {
  it('desenha a seleção no rodapé, os documentos e o que ficou fora', async () => {
    estado.respostas = [['car/gerar/fechamentos', { fechamentos: [] }], ['car/gerar?', lote(null)]]
    const w = mount(GerarContasAReceber, STUBS)
    await flushPromises()
    // 09/12, dele: sem cartões no topo. 10/12, dele: sem avisos de bastidor
    // nem comentários de totais -- o rodapé diz a seleção e a soma.
    expect(w.find('.ger__cartoes').exists()).toBe(false)
    expect(w.find('.ger__rodape').text()).toContain('2 selecionados')
    expect(w.text()).toContain('ALFA')
    expect(w.text()).toContain('sem preço lançado na CAR')
    expect(w.text()).not.toContain('Harmonit ainda fatura')
  })

  it('🔵 os lançamentos do lote NÃO param em 200 linhas', async () => {
    estado.respostas = [['car/gerar/fechamentos', { fechamentos: [] }], ['car/gerar?', lote(null, 250)]]
    const w = mount(GerarContasAReceber, STUBS)
    await flushPromises()
    const lanc = w.find('[data-grade="lancamentos"]')
    await lanc.find('select[name="porPagina"]').setValue('0')
    expect(lanc.findAll('tbody tr')).toHaveLength(250)
    expect(w.text()).not.toContain('mostrando 200')
  })

  it('"Fechar competência" manda competência, vencimento e os CNPJs do lote', async () => {
    estado.respostas = [['car/gerar/fechamentos', { fechamentos: [] }], ['car/gerar?', lote('2026-12-10')],
                        ['POST car/gerar/fechar', { totais: { lancamentos: 3, total: '170,00' }, assinatura: 'abcdef1234567890' }]]
    const w = mount(GerarContasAReceber, STUBS)
    await flushPromises()
    await botao(w, 'Fechar competência').trigger('click')
    await flushPromises()
    const p = estado.posts.find((x) => x.c === 'car/gerar/fechar')
    expect(p.corpo.cnpjs.sort()).toEqual(['1', '2'])
    expect(p.corpo.competencia).toMatch(/^\d{4}-\d{2}$/)
    expect(w.text()).toContain('Competência fechada')
  })

  it('"Recebido" no fechamento aberto grava pela ponte', async () => {
    const FECH = { id: 5, competencia: '2026-11', recebidos: 0, em_aberto: 1, total: '170,00', vencimento: '2026-12-10',
                   clientes: [{ cnpj: '1', cliente: 'ALFA', lancamentos: 1, total: '100,00', recebido_em: null }] }
    estado.respostas = [
      ['car/gerar/fechamentos', { fechamentos: [{ id: 5, gerada_em: '2026-12-09T10:00:00', por: 'Iago', clientes: 2,
                                                  lancamentos: 3, total: '170,00', vencimento: '2026-12-10', assinatura: 'abc' }] }],
      ['car/gerar/fechamento/5', FECH], ['car/gerar?', lote('2026-12-10')],
      ['POST car/gerar/fechamento/5/recebido', { ...FECH, recebidos: 1 }]]
    const w = mount(GerarContasAReceber, STUBS)
    await flushPromises()
    await botao(w.find('[data-grade="fechamentos"]'), 'Abrir').trigger('click')
    await flushPromises()
    await botao(w.find('.gaveta-fin'), 'Recebido').trigger('click')
    await flushPromises()
    expect(estado.posts).toEqual([{ c: 'car/gerar/fechamento/5/recebido', corpo: { cnpj: '1', recebido: true } }])
  })
})
