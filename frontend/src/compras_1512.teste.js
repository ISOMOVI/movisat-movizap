/**
 * @vitest-environment jsdom
 *
 * COMPRAS — do card "Comprado" ao gasto e ao saldo (15/12/2026, migração 151).
 * 🔵 Dele: *"para a coluna de comprado e botão final de vincular a compra a qual
 * item do inventário, adicionar comprovante e depois entra como gasto no
 * financeiro e entra no estoque de compras como registro e por fim como saldo"*.
 *
 * O que se prova:
 *  · `RegistrarCompra`: as três etapas prendem (sem item, sem valor, sem
 *    comprovante); o envio é multipart com o valor em CENTAVOS e o arquivo;
 *    "sem item de estoque" manda o item vazio; gasto que não saiu aparece como
 *    "não lançado" com a frase e o botão "Tentar o gasto de novo"; card que já
 *    tem compra abre a compra, não o passo a passo;
 *  · `EST_1.2 Compras`: cabeçalho padrão, grade com o código do item, o valor e
 *    o gasto; "Receber" manda o estado; "Tentar o gasto de novo" e "Anular"
 *    (só com motivo); recebida não oferece Receber; sem bloco de cartões.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ dados: null, compras: [], chamadas: [], resposta: null }))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      estado.chamadas.push({ metodo: 'GET', rota })
      if (rota.startsWith('/api/paineis/compras/card/') || rota === '/api/estoque/compras/nova') return Promise.resolve(estado.dados)
      return Promise.resolve({ compras: estado.compras, estados: ESTADOS })
    },
    post: (rota, corpo) => { estado.chamadas.push({ metodo: 'POST', rota, corpo }); return Promise.resolve(estado.resposta(rota, corpo)) },
    put: () => Promise.resolve({}),
    del: () => Promise.resolve({}),
  },
  enviarFormulario: (rota, formulario) => {
    estado.chamadas.push({ metodo: 'FORM', rota, corpo: Object.fromEntries(formulario.entries()) })
    return Promise.resolve(estado.resposta(rota))
  },
  pedirBlob: (rota) => { estado.chamadas.push({ metodo: 'BLOB', rota }); return Promise.resolve(new Blob(['x'])) },
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))

import RegistrarCompra from './componentes/RegistrarCompra.vue'
import Compras from './telas/estoque/Compras.vue'

const ESTADOS = [{ estado: 'novo', rotulo: 'Novo' }, { estado: 'rotativo', rotulo: 'Rotativo' },
  { estado: 'reutilizavel', rotulo: 'Reutilizável' }, { estado: 'danificado', rotulo: 'Danificado' }]

function compra(extra = {}) {
  return { id: 7, card_id: 5887, solicitacao_id: 7618, item_id: 30, descricao: 'Buzzer 12V', fornecedor: 'Fornecedor X', quantidade: 10,
    valor_total_centavos: 123456, data: '2026-12-15', categoria: 'Equipamentos e rastreadores', centro_custo: 'Operação', forma_pagamento: 'PIX',
    comprovante_nome: 'nota.pdf', comprovante_bytes: 10, gasto_id: 4321, gasto_erro: null, recebida_em: null, recebida_estado: null,
    recebida_por_nome: null, anulada_em: null, anulada_motivo: null, criado_em: '2026-12-15T11:00:00-03:00', criado_por_nome: 'Iago',
    item_codigo: 'P-007', item_nome: 'BUZZER 12V', item_unidade: 'un', situacao: 'a_receber', ...extra }
}
const DADOS = () => ({ card_id: 5887, compra: null,
  pedido: { justificativa: 'Buzzer para a bancada', valor_estimado: 'R$ 1.300,00', solicitante: 'Iago' },
  itens: [{ id: 30, codigo: 'P-007', nome: 'BUZZER 12V', unidade: 'un', grupo: 'Alerta e áudio' }, { id: 31, codigo: 'P-090', nome: 'ST310U', unidade: 'un', grupo: 'Veicular 2G' }],
  opcoes: { categorias: ['Equipamentos e rastreadores', 'Outros'], centros_custo: ['Operação', 'Administrativo'], formas_pagamento: ['PIX', 'Boleto'] },
  estados: ESTADOS })

const forms = () => estado.chamadas.filter((c) => c.metodo === 'FORM')
const posts = (fim) => estado.chamadas.filter((c) => c.metodo === 'POST' && c.rota.endsWith(fim))
const corpo = () => document.body
const q = (sel) => corpo().querySelector(sel)
async function por(sel, valor) {
  const el = q(sel)
  el.value = valor
  el.dispatchEvent(new Event(el.tagName === 'SELECT' ? 'change' : 'input'))
  await flushPromises()
}
async function clicar(sel) { q(sel).click(); await flushPromises() }

beforeEach(() => {
  document.body.innerHTML = ''
  estado.dados = DADOS()
  estado.compras = [compra(), compra({ id: 8, item_id: null, item_codigo: null, item_nome: null, descricao: 'Serviço de bancada', situacao: 'sem_item', gasto_id: null, gasto_erro: 'categoria fora da lista' }),
    compra({ id: 9, situacao: 'recebida', recebida_em: '2026-12-15T12:00:00-03:00', recebida_estado: 'novo', recebida_por_nome: 'Iago' })]
  estado.chamadas = []
  estado.resposta = () => compra()
})

describe('Registrar compra — o passo a passo do card', () => {
  async function abrir() {
    const t = mount(RegistrarCompra, { props: { card: { id: 5887 } }, attachTo: document.body })
    await flushPromises()
    return t
  }

  it('traz a justificativa do pedido e prende a etapa 1 até ter item, valor, fornecedor e gasto', async () => {
    const t = await abrir()
    expect(estado.chamadas[0]).toEqual({ metodo: 'GET', rota: '/api/paineis/compras/card/5887/compra' })
    expect(q('input[name="rc-descricao"]').value).toBe('Buzzer para a bancada')
    expect(q('[data-e="avancar"]').disabled).toBe(true)
    await por('select[name="rc-item"]', '30')
    await por('input[name="rc-valor"]', '1234,56')
    await por('input[name="rc-fornecedor"]', 'Fornecedor X')
    expect(q('[data-e="avancar"]').disabled).toBe(true)
    await por('select[name="rc-categoria"]', 'Equipamentos e rastreadores')
    await por('select[name="rc-centro"]', 'Operação')
    expect(q('[data-e="avancar"]').disabled).toBe(false)
    for (const ruim of ['12.5', '1,234', 'mil', '0', '-5']) {
      await por('input[name="rc-valor"]', ruim)
      expect(q('[data-e="avancar"]').disabled, ruim + ' é recusado, não adivinhado').toBe(true)
    }
    await por('input[name="rc-valor"]', '1.000')
    expect(q('[data-e="avancar"]').disabled, '"1.000" é mil reais em pt-BR').toBe(false)
    t.unmount()
  })

  it('sem comprovante não avança; com ele, grava multipart com o valor em centavos', async () => {
    const t = await abrir()
    await por('select[name="rc-item"]', '30')
    await por('input[name="rc-quantidade"]', '10')
    await por('input[name="rc-valor"]', '1234,56')
    await por('input[name="rc-fornecedor"]', 'Fornecedor X')
    await por('select[name="rc-categoria"]', 'Equipamentos e rastreadores')
    await por('select[name="rc-centro"]', 'Operação')
    await clicar('[data-e="avancar"]')
    expect(q('[data-e="avancar"]').disabled).toBe(true)
    const arq = new File(['%PDF'], 'nota.pdf', { type: 'application/pdf' })
    const campo = q('input[name="rc-comprovante"]')
    Object.defineProperty(campo, 'files', { value: [arq] })
    campo.dispatchEvent(new Event('change'))
    await flushPromises()
    await clicar('[data-e="avancar"]')
    expect(q('[data-e="conferir"]').textContent).toContain('P-007')
    expect(q('[data-e="conferir"]').textContent).toContain('R$ 1234,56')
    await clicar('[data-e="gravar"]')
    const f = forms()[0]
    expect(f.rota).toBe('/api/paineis/compras/card/5887/compra')
    expect(f.corpo).toMatchObject({ descricao: 'Buzzer para a bancada', fornecedor: 'Fornecedor X', quantidade: '10',
      valor_total_centavos: '123456', categoria: 'Equipamentos e rastreadores', centro_custo: 'Operação', item_id: '30' })
    expect(f.corpo.comprovante.name).toBe('nota.pdf')
    expect(t.emitted('registrada')).toHaveLength(1)
    expect(q('[data-e="feita"]').textContent).toContain('gasto nº 4321')
    t.unmount()
  })

  it('"Sem item de estoque" manda o item vazio', async () => {
    const t = await abrir()
    const radios = corpo().querySelectorAll('input[name="rc-tipo"]')
    radios[1].checked = true
    radios[1].dispatchEvent(new Event('change'))
    await flushPromises()
    expect(q('select[name="rc-item"]')).toBeNull()
    await por('input[name="rc-valor"]', '50,00')
    await por('input[name="rc-fornecedor"]', 'Oficina Y')
    await por('select[name="rc-categoria"]', 'Outros')
    await por('select[name="rc-centro"]', 'Administrativo')
    await clicar('[data-e="avancar"]')
    const campo = q('input[name="rc-comprovante"]')
    Object.defineProperty(campo, 'files', { value: [new File(['x'], 'recibo.png')] })
    campo.dispatchEvent(new Event('change'))
    await flushPromises()
    await clicar('[data-e="avancar"]')
    await clicar('[data-e="gravar"]')
    expect(forms()[0].corpo).toMatchObject({ item_id: '', valor_total_centavos: '5000' })
  })

  it('o valor vai em centavos inteiros: "1.000" é mil reais, "1.234,5" é 123450', async () => {
    const t = await abrir()
    await por('select[name="rc-item"]', '30')
    await por('input[name="rc-valor"]', '1.234,5')
    await por('input[name="rc-fornecedor"]', 'Fornecedor X')
    await por('select[name="rc-categoria"]', 'Outros')
    await por('select[name="rc-centro"]', 'Operação')
    await clicar('[data-e="avancar"]')
    const campo = q('input[name="rc-comprovante"]')
    Object.defineProperty(campo, 'files', { value: [new File(['x'], 'nf.pdf')] })
    campo.dispatchEvent(new Event('change'))
    await flushPromises()
    await clicar('[data-e="avancar"]')
    await clicar('[data-e="gravar"]')
    expect(forms()[0].corpo.valor_total_centavos).toBe('123450')
    t.unmount()
  })

  it('🚨 gasto que não saiu fica DITO, com a frase e o "Tentar o gasto de novo"', async () => {
    estado.dados = { ...DADOS(), compra: compra({ gasto_id: null, gasto_erro: 'Não foi possível falar com o Financeiro (ConnectError).' }), opcoes: null, itens: [] }
    estado.resposta = () => compra({ gasto_id: 777 })
    const t = await abrir()
    const texto = q('[data-e="feita"]').textContent
    expect(texto).toContain('não lançado')
    expect(texto).toContain('Não foi possível falar com o Financeiro')
    expect(texto).not.toContain('gasto nº')
    expect(q('[data-e="avancar"]'), 'card com compra não abre o passo a passo').toBeNull()
    await clicar('[data-e="tentar-gasto"]')
    expect(posts('/api/estoque/compras/7/gasto')).toHaveLength(1)
    expect(q('[data-e="feita"]').textContent).toContain('gasto nº 777')
    expect(q('[data-e="tentar-gasto"]')).toBeNull()
    t.unmount()
  })
})

describe('EST_1.2 — Estoque › Compras', () => {
  async function montar() {
    const t = mount(Compras, { attachTo: document.body })
    await flushPromises()
    return t
  }
  const botao = (t, texto) => t.findAll('button').find((b) => b.text().trim() === texto)

  it('cabeçalho padrão, grade com código, valor e gasto, e sem bloco de cartões', async () => {
    const t = await montar()
    expect(t.find('.tela__cabecalho h1').text()).toBe('Compras')
    expect(t.findAll('.cartoes, .tile, .cartao-resumo, .resumo-cartoes').length).toBe(0)
    const texto = t.find('[data-e="grade"]').text()
    expect(texto).toContain('P-007')
    expect(texto).toContain('R$ 1234,56')
    expect(texto).toContain('nº 4321')
    expect(texto).toContain('não lançado')
    expect(texto).toContain('Serviço de bancada')
    expect(t.find('[data-e="conta"]').text()).toBe('3 de 3 compras · total R$ 3703,68')
    await t.find('select[name="situacao"]').setValue('recebida')
    expect(t.find('[data-e="conta"]').text()).toBe('1 de 3 compras · total R$ 1234,56')
    t.unmount()
  })

  it('Abrir e Receber manda o estado escolhido', async () => {
    estado.resposta = () => compra({ situacao: 'recebida', recebida_em: '2026-12-15T12:00:00-03:00', recebida_estado: 'rotativo' })
    const t = await montar()
    await botao(t, 'Abrir').trigger('click')
    expect(t.text()).toContain('Compra #7')
    await t.find('select[name="estado"]').setValue('rotativo')
    await t.find('[data-e="receber"]').trigger('click')
    await flushPromises()
    expect(posts('/7/receber')[0].corpo).toEqual({ estado: 'rotativo' })
    expect(t.find('.os__ok').text()).toBe('Compra #7 recebida: 10 em Rotativo.')
    expect(t.find('[data-e="receber"]').exists(), 'recebida não oferece Receber').toBe(false)
    t.unmount()
  })

  it('compra sem item não tem Receber; gasto não lançado tem "Tentar o gasto de novo"', async () => {
    estado.resposta = () => compra({ id: 8, item_id: null, item_codigo: null, situacao: 'sem_item', gasto_id: 555 })
    const t = await montar()
    await t.findAll('[data-e="grade"] button')[1].trigger('click')
    expect(t.text()).toContain('categoria fora da lista')
    expect(t.find('[data-e="receber"]').exists()).toBe(false)
    await t.find('[data-e="tentar-gasto"]').trigger('click')
    await flushPromises()
    expect(posts('/8/gasto')).toHaveLength(1)
    expect(t.find('.os__ok').text()).toBe('Gasto nº 555 lançado no Financeiro.')
    t.unmount()
  })

  it('Anular só com motivo; Baixar pede o comprovante pelo id', async () => {
    estado.resposta = () => compra({ situacao: 'anulada', anulada_em: '2026-12-15T12:00:00-03:00', anulada_motivo: 'card errado' })
    const t = await montar()
    await botao(t, 'Abrir').trigger('click')
    URL.createObjectURL = () => 'blob:x'
    URL.revokeObjectURL = () => {}
    await t.find('[data-e="baixar"]').trigger('click')
    await flushPromises()
    expect(estado.chamadas.some((c) => c.metodo === 'BLOB' && c.rota === '/api/estoque/compras/7/comprovante')).toBe(true)
    await t.find('[data-e="anular"]').trigger('click')
    expect(t.find('[data-e="confirmar-anular"]').element.disabled).toBe(true)
    await t.find('input[name="motivo"]').setValue('card errado')
    await t.find('[data-e="confirmar-anular"]').trigger('click')
    await flushPromises()
    expect(posts('/7/anular')[0].corpo).toEqual({ motivo: 'card errado' })
    expect(t.find('.os__ok').text()).toBe('Compra #7 anulada.')
    t.unmount()
  })
})

// 🆕 16/12/2026 — 🔵 dele: "Nova compra" direto pelo Estoque e o campo "item do inventário" no
// formulário de sugestão ("ok" em 15/12, "sim" em 16/12).
describe('Nova compra — direto pelo Estoque, sem card (16/12)', () => {
  it('o botão da tela Compras abre o mesmo passo a passo, lendo e gravando nas rotas do Estoque', async () => {
    estado.dados = { ...DADOS(), card_id: null, pedido: {} }
    const t = mount(Compras, { attachTo: document.body })
    await flushPromises()
    expect(q('[role="dialog"]')).toBeNull()
    await clicar('[data-e="nova-compra"]')
    expect(q('[role="dialog"] .modal__titulo').textContent.trim()).toBe('Nova compra')
    expect(estado.chamadas.some((c) => c.metodo === 'GET' && c.rota === '/api/estoque/compras/nova')).toBe(true)
    await por('select[name="rc-item"]', '30')
    await por('input[name="rc-descricao"]', 'Buzzer avulso')
    await por('input[name="rc-quantidade"]', '2')
    await por('input[name="rc-valor"]', '90,00')
    await por('input[name="rc-fornecedor"]', 'Fornecedor Y')
    await por('select[name="rc-categoria"]', 'Equipamentos e rastreadores')
    await por('select[name="rc-centro"]', 'Operação')
    await clicar('[data-e="avancar"]')
    const arq = new File(['%PDF'], 'recibo.pdf', { type: 'application/pdf' })
    const campo = q('input[name="rc-comprovante"]')
    Object.defineProperty(campo, 'files', { value: [arq] })
    campo.dispatchEvent(new Event('change'))
    await flushPromises()
    await clicar('[data-e="avancar"]')
    const listasAntes = estado.chamadas.filter((c) => c.metodo === 'GET' && c.rota.startsWith('/api/estoque/compras') && !c.rota.endsWith('/nova')).length
    await clicar('[data-e="gravar"]')
    const f = forms()[0]
    expect(f.rota).toBe('/api/estoque/compras')
    expect(f.corpo).toMatchObject({ descricao: 'Buzzer avulso', quantidade: '2', valor_total_centavos: '9000', item_id: '30' })
    const listasDepois = estado.chamadas.filter((c) => c.metodo === 'GET' && c.rota.startsWith('/api/estoque/compras') && !c.rota.endsWith('/nova')).length
    expect(listasDepois, 'a lista é lida de novo depois de registrar').toBe(listasAntes + 1)
    t.unmount()
  })

  it('no card, o item que o pedido já escolheu nasce selecionado; código que não existe mais não escolhe nada', async () => {
    estado.dados = { ...DADOS(), pedido: { ...DADOS().pedido, item_codigo: 'P-090' } }
    let t = mount(RegistrarCompra, { props: { card: { id: 5887 } }, attachTo: document.body })
    await flushPromises()
    expect(q('select[name="rc-item"]').value).toBe('31')
    expect(q('[role="dialog"] .modal__titulo').textContent).toContain('card #5887')
    t.unmount()
    document.body.innerHTML = ''
    estado.dados = { ...DADOS(), pedido: { ...DADOS().pedido, item_codigo: 'P-999' } }
    t = mount(RegistrarCompra, { props: { card: { id: 5887 } }, attachTo: document.body })
    await flushPromises()
    expect(q('select[name="rc-item"]').value).toBe('')
    t.unmount()
  })
})
