// @vitest-environment jsdom
/* ============================================================================
   Estoque (09/12/2026) — EST_1.1 Resumo, EST_1.2 Compras, EST_1.3 Inventário,
   EST_1.4 Base tecnológica, EST_1.5 Relatórios. Dados no FPSL, pela ponte.
   🔵 Dele, sobre o mockup: "o cabeçalho também deve ser o mesmo padrão dos
   demais e itens por grid ... lógica de ficha de itens também permanece --
   cards no topo com resumo não devem permanecer em nenhuma aba - o padrão é o
   cabeçalho e o grid". Daí a trava: toda tela tem `tela__cabecalho` + grade, a
   linha abre a ficha na gaveta, e nenhuma tem bloco de cartões.
   🚨 Escrito antes das telas (M17.1): com os provisórios, falha.
   ============================================================================ */
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const estado = vi.hoisted(() => ({ respostas: {}, chamadas: [] }))

vi.mock('./api/fpsl.js', () => {
  const responder = (metodo, caminho, corpo) => {
    estado.chamadas.push({ metodo, caminho, corpo })
    const r = estado.respostas[metodo + ' ' + caminho.split('?')[0]]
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

import EstoqueResumo from './telas/estoque/EstoqueResumo.vue'
import Compras from './telas/estoque/Compras.vue'
import Inventario from './telas/estoque/Inventario.vue'
import BaseTecnologica from './telas/estoque/BaseTecnologica.vue'
import Relatorios from './telas/estoque/Relatorios.vue'

const ESTADOS = [{ estado: 'novo', rotulo: 'Novo' }, { estado: 'rotativo', rotulo: 'Rotativo' },
  { estado: 'reutilizavel', rotulo: 'Reutilizável' }, { estado: 'danificado', rotulo: 'Danificado' }]
const RESUMO = {
  espelho: { lido_em: '2026-12-09T15:00:00+00:00', resultado: { produtos: 117 } },
  interruptores: { espelho_ativo: false, harmonit_compras_ativo: false },
  produtos: { total: 117, ativos: 106, sem_grupo: 13 },
  rastreadores: { total: 4109, instalados: 2321, fora_de_veiculo: 1788 },
  chips: { total: 5876, em_rastreador: 3680, soltos: 2196 },
  locais: [{ harmonit_id: 1068, descricao: 'Novos', inativo: false, estado: 'novo' },
    { harmonit_id: 72, descricao: 'Estoque sem contabilidade', inativo: false, estado: null }],
  saldo_total: 0, estados: ESTADOS,
}
const ARVORE = { grupos: [{ id: 20, nome: 'RASTREADORES', quantidade: 33, filhos: [
  { id: 21, nome: '4G', quantidade: 13, filhos: [] }] }, { id: 10, nome: 'ACESSÓRIOS', quantidade: 61, filhos: [] }],
  sem_grupo: 13 }
const OPCOES = { estados: ESTADOS, locais: [{ harmonit_id: 1068, descricao: 'Novos', inativo: 0 }],
  itens: [{ item_tipo: 'modelo', item_ref: '33', descricao: 'SUNTECH 8 FIOS' },
    { item_tipo: 'produto', item_ref: '1', descricao: 'ADESIVO RFID' }], fornecedores: ['Fornecedor X'] }
const COMPRAS = { compras: [
  { id: 5, data: '2026-12-09', fornecedor: 'Fornecedor X', item_tipo: 'modelo', item_ref: '33',
    descricao: 'SUNTECH 8 FIOS', quantidade: 10, valor_unitario_centavos: 12345, valor_total_centavos: 123450,
    local_id: 1068, estado: 'novo', nota: 'NF 1', recebida_em: null, series: [], harmonit_resultado: null,
    anulado_em: null, por: 'movizap:Iago' }], total_centavos: 123450 }
const SALDOS = { saldos: [{ id: 1, item_tipo: 'modelo', item_ref: '33', descricao: 'SUNTECH 8 FIOS',
  local_id: 1068, estado: 'novo', quantidade: 7, atualizado_em: '2026-12-09T16:00:00+00:00' }], total: 7 }
const BASE_R = { tipo: 'rastreador', itens: [
  { harmonit_id: 7, equipamento: '907011861', modelo: 'SUNTECH 8 FIOS', instalado: false, placa: null, numero_chip: '8955A' },
  { harmonit_id: 8, equipamento: '907011862', modelo: 'SUNTECH 8 FIOS', instalado: true, placa: 'ABC1D23', numero_chip: '8955B' }] }
const BASE_C = { tipo: 'chip', itens: [{ harmonit_id: 72, numero_chip: '8955C', numero_linha: '551192', operadora_id: 0, rastreador: null }] }
const REL = { fora_de_veiculo_por_modelo: [{ modelo: 'SUNTECH 8 FIOS', quantidade: 573 }],
  instalados_por_modelo: [{ modelo: 'SUNTECH 8 FIOS', quantidade: 669 }], chips_soltos: 2196, chips_em_rastreador: 3680,
  saldo_por_estado: ESTADOS.map((e) => ({ ...e, quantidade: 0 })), danificados: [] }

beforeEach(() => {
  estado.chamadas = []
  estado.respostas = {
    'GET estoque/resumo': RESUMO, 'GET estoque/arvore': ARVORE, 'GET estoque/opcoes': OPCOES,
    'GET estoque/compras': COMPRAS, 'GET estoque/saldos': SALDOS, 'GET estoque/inventarios': { inventarios: [] },
    'GET estoque/movimentos': { movimentos: [] }, 'GET estoque/relatorios': REL,
    'GET estoque/base': (_, c) => (c.includes('tipo=chip') ? BASE_C : BASE_R),
    'GET estoque/interruptores': RESUMO.interruptores,
    'POST estoque/espelho/rodar': { locais: 7, produtos: 117, rastreadores: 4109, chips: 5876 },
    'PUT estoque/interruptores': (b) => ({ ...RESUMO.interruptores, ...b }),
    'POST estoque/compras': (b) => ({ ...COMPRAS.compras[0], id: 6, ...b }),
    'POST estoque/compras/5/receber': { ...COMPRAS.compras[0], recebida_em: 'x', harmonit: { enviado: false } },
    'POST estoque/inventarios': { id: 1, itens: 1 },
  }
})

const TELAS = [['Resumo', EstoqueResumo], ['Compras', Compras], ['Inventário', Inventario],
  ['Base tecnológica', BaseTecnologica], ['Relatórios', Relatorios]]

describe('o padrão de toda tela do Estoque', () => {
  it.each(TELAS)('%s: cabeçalho padrão + grade, e sem bloco de cartões', async (nome, Tela) => {
    const t = mount(Tela, { attachTo: document.body })
    await flushPromises()
    expect(t.find('.tela__cabecalho h1').text()).toBe(nome)
    expect(t.find('.grade-fin__caixa').exists(), 'tem grade').toBe(true)
    expect(t.findAll('.cartoes, .tile, .cartao-resumo, .resumo-cartoes').length, 'sem cartões no topo').toBe(0)
    t.unmount()
  })
})

describe('EST_1.1 Resumo', () => {
  it('Atualizar agora lê o Harmonit e os interruptores gravam pelo servidor', async () => {
    const t = mount(EstoqueResumo)
    await flushPromises()
    expect(t.text()).toContain('RASTREADORES')
    await t.find('button.est__atualizar').trigger('click')
    await flushPromises()
    expect(estado.chamadas.some((c) => c.metodo === 'POST' && c.caminho === 'estoque/espelho/rodar')).toBe(true)
    await t.find('input[name="harmonit_compras_ativo"]').setValue(true)
    await flushPromises()
    const put = estado.chamadas.find((c) => c.metodo === 'PUT' && c.caminho === 'estoque/interruptores')
    expect(put.corpo).toEqual({ harmonit_compras_ativo: true })
  })
})

describe('EST_1.2 Compras', () => {
  it('nova compra manda o valor como digitado e recebe com as séries', async () => {
    const t = mount(Compras, { attachTo: document.body })
    await flushPromises()
    await t.find('button.est__novo').trigger('click')
    await t.find('input[name="fornecedor"]').setValue('Fornecedor Y')
    await t.find('select[name="item"]').setValue('modelo|33')
    await t.find('input[name="quantidade"]').setValue('3')
    await t.find('input[name="valor_unitario"]').setValue('1.234,56')
    await t.find('select[name="estado"]').setValue('novo')
    await t.find('button.est__salvar').trigger('click')
    await flushPromises()
    const post = estado.chamadas.find((c) => c.metodo === 'POST' && c.caminho === 'estoque/compras')
    expect(post.corpo).toMatchObject({ fornecedor: 'Fornecedor Y', item_tipo: 'modelo', item_ref: '33',
      quantidade: 3, valor_unitario: '1.234,56', estado: 'novo' })
    // abrir a compra da lista e receber
    const abrir = t.findAll('button').find((b) => b.text() === 'Abrir')
    await abrir.trigger('click')
    await t.find('textarea[name="series"]').setValue('SN-1\n8955Z;5511999')
    await t.find('button.est__receber').trigger('click')
    await flushPromises()
    const rec = estado.chamadas.find((c) => c.caminho === 'estoque/compras/5/receber')
    expect(rec.corpo.series).toEqual([{ equipamento: 'SN-1', modelo_id: 33 },
      { numero_chip: '8955Z', numero_linha: '5511999' }])
    t.unmount()
  })
})

describe('EST_1.3 Inventário', () => {
  it('a contagem grava pelo servidor com motivo', async () => {
    const t = mount(Inventario, { attachTo: document.body })
    await flushPromises()
    expect(t.text()).toContain('SUNTECH 8 FIOS')
    await t.find('button.est__contagem').trigger('click')
    await t.find('select[name="estado"]').setValue('novo')
    await t.find('input[name="motivo"]').setValue('contagem de dezembro')
    await t.find('select[name="item_0"]').setValue('modelo|33')
    await t.find('input[name="contado_0"]').setValue('5')
    await t.find('button.est__gravar').trigger('click')
    await flushPromises()
    const post = estado.chamadas.find((c) => c.metodo === 'POST' && c.caminho === 'estoque/inventarios')
    expect(post.corpo).toMatchObject({ estado: 'novo', motivo: 'contagem de dezembro',
      itens: [{ item_tipo: 'modelo', item_ref: '33', contado: 5 }] })
    t.unmount()
  })
})

describe('EST_1.4 Base tecnológica', () => {
  it('rastreadores e chips, e a linha abre a ficha', async () => {
    const t = mount(BaseTecnologica, { attachTo: document.body })
    await flushPromises()
    expect(t.text()).toContain('907011861')
    const abrir = t.findAll('button').find((b) => b.text() === 'Abrir')
    await abrir.trigger('click')
    expect(document.body.querySelector('.gaveta-fin')).not.toBeNull()
    await t.find('select[name="tipo"]').setValue('chip')
    await flushPromises()
    expect(estado.chamadas.some((c) => c.caminho.startsWith('estoque/base?tipo=chip'))).toBe(true)
    expect(t.text()).toContain('8955C')
    t.unmount()
  })
})

describe('EST_1.5 Relatórios', () => {
  it('fora de veículo por modelo, e a linha abre a ficha com os aparelhos', async () => {
    const t = mount(Relatorios, { attachTo: document.body })
    await flushPromises()
    expect(t.text()).toContain('573')
    const abrir = t.findAll('button').find((b) => b.text() === 'Abrir')
    await abrir.trigger('click')
    await flushPromises()
    expect(estado.chamadas.some((c) => c.caminho.startsWith('estoque/base?tipo=rastreador'))).toBe(true)
    expect(document.body.querySelector('.gaveta-fin')).not.toBeNull()
    t.unmount()
  })
})
