// @vitest-environment jsdom
/* ============================================================================
   E6/E7 (09/12/2026) — Regras de Cobrança (COB_2.1) e Gastos (FIN_3.1).
   🔵 Dele: *"Hoje, com padrão meu"*. As duas telas falam com o FPSL só por
   `api/fpsl.js`; o FPSL guarda (regras DESLIGADAS, nada dispara) e converte o
   valor do gasto para centavos NO SERVIDOR -- a tela manda o que foi digitado.
   🚨 Escrito antes das telas (M17.1): com os provisórios, falha.
   ============================================================================ */
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const estado = vi.hoisted(() => ({ respostas: {}, chamadas: [] }))

vi.mock('./api/fpsl.js', () => {
  const responder = (metodo, caminho, corpo) => {
    estado.chamadas.push({ metodo, caminho, corpo })
    const r = estado.respostas[metodo + ' ' + caminho.split('?')[0]]
    if (r instanceof Error) return Promise.reject(r)
    return Promise.resolve(typeof r === 'function' ? r(corpo, caminho) : r)
  }
  return {
    fpsl: {
      get: (c) => responder('GET', c),
      post: (c, b) => responder('POST', c, b),
      put: (c, b) => responder('PUT', c, b),
      del: (c) => responder('DEL', c),
      baixar: (c, nome) => { estado.chamadas.push({ metodo: 'BAIXAR', caminho: c, corpo: nome }); return Promise.resolve() },
    },
  }
})

import RegrasDeCobranca from './telas/financeiro/RegrasDeCobranca.vue'
import Gastos from './telas/financeiro/Gastos.vue'

const REGRAS = [
  { id: 1, nome: 'Lembrete antes do vencimento', dias: -3, canal: 'whatsapp', acao: 'lembrete',
    modelo: 'Olá, {{Nome}}. Vence em {{Vencimento}}.', ativa: false, removida_em: null, por: 'padrao' },
  { id: 2, nome: 'Aviso no dia seguinte ao vencimento', dias: 1, canal: 'whatsapp', acao: 'aviso',
    modelo: 'Olá, {{Nome}}.', ativa: false, removida_em: null, por: 'padrao' },
  { id: 3, nome: 'Aviso por e-mail com 7 dias', dias: 7, canal: 'email', acao: 'aviso',
    modelo: 'Prezado(a) {{Nome}}.', ativa: true, removida_em: null, por: 'padrao' },
]
const LISTA = { regras: REGRAS, canais: ['whatsapp', 'email'],
  acoes: ['lembrete', 'aviso', 'inadimplencia', 'bloqueio_sugerido'],
  chaves: ['Nome', 'Valor', 'Vencimento', 'Competencia'] }

const OPCOES = {
  categorias: ['Pessoal', 'Chips e telecom', 'Impostos e taxas', 'Outros'],
  centros_custo: ['Mensalidades', 'Operação', 'Administrativo', 'Comercial'],
  formas_pagamento: ['Boleto', 'PIX'],
}
const GASTOS = {
  gastos: [
    { id: 7, data: '2026-12-05', competencia: '2026-12', descricao: 'Chips do mês', valor_centavos: 123456,
      valor: '1.234,56', categoria: 'Chips e telecom', centro_custo: 'Operação', fornecedor: 'Operadora X',
      forma_pagamento: 'Boleto', observacao: null, por: 'movizap:Iago', anulado: false, anulado_em: null },
    { id: 8, data: '2026-12-02', competencia: '2026-12', descricao: 'Folha', valor_centavos: 500000,
      valor: '5.000,00', categoria: 'Pessoal', centro_custo: 'Administrativo', fornecedor: null,
      forma_pagamento: 'PIX', observacao: null, por: 'movizap:Iago', anulado: false, anulado_em: null },
  ],
  total_centavos: 623456,
  total: '6.234,56',
  por_categoria: [
    { categoria: 'Pessoal', total_centavos: 500000, total: '5.000,00' },
    { categoria: 'Chips e telecom', total_centavos: 123456, total: '1.234,56' },
  ],
}

beforeEach(() => {
  estado.chamadas = []
  estado.respostas = {
    'GET cobranca/regras': LISTA,
    'GET gastos/categorias': OPCOES,
    'GET gastos': GASTOS,
  }
  vi.spyOn(window, 'confirm').mockReturnValue(true)
})

const chamadas = (metodo) => estado.chamadas.filter((c) => c.metodo === metodo)

// ─── Regras de Cobrança ─────────────────────────────────────────────────────
describe('COB_2.1 — Regras de Cobrança', () => {
  it('desenha as regras com quando, canal, ação e o interruptor no estado do servidor', async () => {
    const t = mount(RegrasDeCobranca)
    await flushPromises()
    const linhas = t.findAll('tbody tr')
    expect(linhas).toHaveLength(3)
    expect(linhas[0].text()).toContain('3 dias antes do vencimento')
    expect(linhas[0].text()).toContain('WhatsApp')
    expect(linhas[0].text()).toContain('Lembrete')
    expect(linhas[2].text()).toContain('E-mail')
    const chaves = t.findAll('tbody input[type="checkbox"]')
    expect(chaves.map((c) => c.element.checked)).toEqual([false, false, true])
  })

  it('o interruptor grava pelo PUT e a tela pinta o que o servidor DEVOLVEU', async () => {
    estado.respostas['PUT cobranca/regras/1'] = { ...REGRAS[0], ativa: false }  // servidor discorda
    const t = mount(RegrasDeCobranca)
    await flushPromises()
    await t.findAll('tbody input[type="checkbox"]')[0].setValue(true)
    await flushPromises()
    expect(chamadas('PUT')[0]).toMatchObject({ caminho: 'cobranca/regras/1', corpo: { ativa: true } })
    expect(t.findAll('tbody input[type="checkbox"]')[0].element.checked).toBe(false)
  })

  it('editar abre a gaveta e salva só pelo PUT da regra', async () => {
    estado.respostas['PUT cobranca/regras/2'] = (corpo) => ({ ...REGRAS[1], ...corpo })
    const t = mount(RegrasDeCobranca)
    await flushPromises()
    await t.findAll('tbody tr')[1].find('button').trigger('click')
    await flushPromises()
    await t.find('textarea[name="modelo"]').setValue('Olá, {{Nome}}. Valor {{Valor}}.')
    await t.find('input[name="dias"]').setValue('2')
    await t.find('button.regras__salvar').trigger('click')
    await flushPromises()
    const put = chamadas('PUT')[0]
    expect(put.caminho).toBe('cobranca/regras/2')
    expect(put.corpo).toMatchObject({ modelo: 'Olá, {{Nome}}. Valor {{Valor}}.', dias: 2, canal: 'whatsapp', acao: 'aviso' })
    expect(chamadas('POST')).toHaveLength(0)
  })

  it('nova regra vai pelo POST, nasce desligada, e o 422 do servidor aparece na tela', async () => {
    estado.respostas['POST cobranca/regras'] = new Error('chave desconhecida no modelo: {{Placa}}')
    const t = mount(RegrasDeCobranca)
    await flushPromises()
    await t.find('button.regras__nova').trigger('click')
    await t.find('input[name="nome"]').setValue('D+3')
    await t.find('input[name="dias"]').setValue('3')
    await t.find('select[name="canal"]').setValue('email')
    await t.find('select[name="acao"]').setValue('aviso')
    await t.find('textarea[name="modelo"]').setValue('Placa {{Placa}}')
    await t.find('button.regras__salvar').trigger('click')
    await flushPromises()
    expect(chamadas('POST')[0]).toMatchObject({ caminho: 'cobranca/regras',
      corpo: { nome: 'D+3', dias: 3, canal: 'email', acao: 'aviso', modelo: 'Placa {{Placa}}', ativa: false } })
    expect(t.text()).toContain('chave desconhecida no modelo')
  })

  it('remover desativa pelo DELETE e a regra sai da lista relida', async () => {
    estado.respostas['DEL cobranca/regras/1'] = { ...REGRAS[0], removida_em: '2026-12-09' }
    const t = mount(RegrasDeCobranca)
    await flushPromises()
    estado.respostas['GET cobranca/regras'] = { ...LISTA, regras: REGRAS.slice(1) }
    await t.findAll('tbody tr')[0].find('button').trigger('click')
    await flushPromises()
    await t.find('button.regras__remover').trigger('click')
    await flushPromises()
    expect(chamadas('DEL')[0].caminho).toBe('cobranca/regras/1')
    expect(t.findAll('tbody tr')).toHaveLength(2)
  })

  it('a tela não tem botão de enviar mensagem', async () => {
    const t = mount(RegrasDeCobranca)
    await flushPromises()
    expect(t.findAll('button').map((b) => b.text().toLowerCase()).join(' ')).not.toMatch(/enviar|disparar/)
  })
})

// ─── Gastos ─────────────────────────────────────────────────────────────────
describe('FIN_3.1 — Gastos', () => {
  it('pede a competência e desenha a grade, com o total numa linha abaixo dela', async () => {
    const t = mount(Gastos)
    await flushPromises()
    const get = chamadas('GET').map((c) => c.caminho)
    expect(get.some((c) => /^gastos\?competencia=\d{4}-\d{2}$/.test(c))).toBe(true)
    expect(get).toContain('gastos/categorias')
    // 09/12, dele: "cards no topo com resumo não devem permanecer em nenhuma
    // aba - o padrão é o cabeçalho e o grid".
    expect(t.find('.gastos__cartoes').exists()).toBe(false)
    expect(t.find('.gastos__total').text()).toContain('R$ 6.234,56')
    expect(t.findAll('tbody tr')).toHaveLength(2)
  })

  it('novo gasto manda o valor COMO DIGITADO (o servidor converte)', async () => {
    estado.respostas['POST gastos'] = (corpo) => ({ id: 9, ...corpo, valor_centavos: 9990, valor: '99,90', anulado: false })
    const t = mount(Gastos)
    await flushPromises()
    await t.find('button.gastos__novo').trigger('click')
    await t.find('input[name="data"]').setValue('2026-12-08')
    await t.find('input[name="descricao"]').setValue('Licença de software')
    await t.find('input[name="valor"]').setValue('99,90')
    await t.find('select[name="categoria"]').setValue('Outros')
    await t.find('select[name="centro_custo"]').setValue('Operação')
    await t.find('button.gastos__salvar').trigger('click')
    await flushPromises()
    expect(chamadas('POST')[0]).toMatchObject({ caminho: 'gastos',
      corpo: { data: '2026-12-08', descricao: 'Licença de software', valor: '99,90', categoria: 'Outros', centro_custo: 'Operação' } })
  })

  it('editar vai pelo PUT do gasto', async () => {
    estado.respostas['PUT gastos/7'] = (corpo) => ({ ...GASTOS.gastos[0], ...corpo })
    const t = mount(Gastos)
    await flushPromises()
    await t.findAll('tbody tr')[0].find('button').trigger('click')
    await t.find('input[name="descricao"]').setValue('Chips de dezembro')
    await t.find('button.gastos__salvar').trigger('click')
    await flushPromises()
    expect(chamadas('PUT')[0]).toMatchObject({ caminho: 'gastos/7', corpo: { descricao: 'Chips de dezembro' } })
  })

  it('anular exige motivo: vazio não chama nada; com motivo vai pelo POST /anular', async () => {
    estado.respostas['POST gastos/7/anular'] = { ...GASTOS.gastos[0], anulado: true, anulado_em: '2026-12-09' }
    const t = mount(Gastos)
    await flushPromises()
    await t.findAll('tbody tr')[0].find('button').trigger('click')
    await t.find('button.gastos__anular').trigger('click')
    await flushPromises()
    expect(chamadas('POST')).toHaveLength(0)
    expect(t.text()).toContain('motivo')
    await t.find('input[name="motivo"]').setValue('lançado em dobro')
    await t.find('button.gastos__anular').trigger('click')
    await flushPromises()
    expect(chamadas('POST')[0]).toMatchObject({ caminho: 'gastos/7/anular', corpo: { motivo: 'lançado em dobro' } })
  })

  it('exportar baixa o CSV do servidor da competência', async () => {
    const t = mount(Gastos)
    await flushPromises()
    await t.find('button.gastos__exportar').trigger('click')
    const b = chamadas('BAIXAR')[0]
    expect(b.caminho).toMatch(/^gastos\/csv\?competencia=\d{4}-\d{2}$/)
    expect(b.corpo).toMatch(/^gastos_\d{4}-\d{2}\.csv$/)
  })
})
