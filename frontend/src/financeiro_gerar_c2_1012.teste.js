// @vitest-environment jsdom
/* ============================================================================
   C2 (10/12/2026): o Gerar com o CLIENTE ABERTO (mockup 3, aprovado por ele) --
   mensalidade placa a placa, serviços OS a OS, "Todas", junto/separado, o
   lançamento novo na hora, "Salvar seleção" e a barra fixa.
   🚨 Escrito ANTES da tela: contra a CAR_1.2 de 10/12 (F1), todo caso falha
   -- "Abrir" abria a gaveta do documento, sem seleção por item.
   ============================================================================ */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const estado = vi.hoisted(() => ({ respostas: [], gets: [], posts: [] }))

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
vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: {}, query: {}, params: {} }),
  useRouter: () => ({ push: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

import GerarContasAReceber from './telas/financeiro/GerarContasAReceber.vue'

const STUBS = { global: { stubs: { RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } } } }

function lote() {
  return {
    competencia: '2026-11', competencia_extenso: 'novembro de 2026', vencimento: null,
    documentos: [{ cnpj: '1', nome: 'MOTO HELP', fixo: '164,80', variavel: '120,00', total: '284,80',
      total_centavos: 28480, fixo_linhas: [], variavel_linhas: [], pendencias: ['conferir amarração'],
      situacao: 'conferir amarração', geravel: true }],
    lancamentos: [{ cnpj: '1', cliente: 'MOTO HELP', descricao: 'x', valor: '284,80' }], fora: [], totais: {},
  }
}
const m = (chave, placa, valor, c, extra = {}) => ({ chave, placa, termo_id: 11, contrato: '8711', item: 'Mensalidade',
  periodo: '2026-11', valor, valor_centavos: c, faturavel: c != null, faturar: c != null, ...extra })
function cliente(extra = {}) {
  return {
    competencia: '2026-11', cnpj: '1', nome: 'MOTO HELP', modo: 'junto',
    mensalidade: [m('m:11:BYL2170', 'BYL2170', '79,90', 7990), m('m:11:CLU3E28', 'CLU3E28', '84,90', 8490),
                  m('m:11:DLK7A93', 'DLK7A93', null, null)],
    servicos: [{ chave: 'os:17011', numero_os: 17011, item: 'INSTALAÇÃO', valor: '120,00', valor_centavos: 12000,
                 faturavel: true, faturar: true }],
    lancamentos: [], itens_sugeridos: ['Instalação simples'], gravavel: true,
    totais: {}, ...extra,
  }
}
const LANC = { id: 5, chave: 'l:5', item: 'Instalação simples', placa: 'BYL2170', quantidade: 1, valor_unitario: '100,00',
  valor: '100,00', valor_centavos: 10000, recorrencia: 'unica', descricao: 'Instalação simples · placa BYL2170',
  faturavel: true, faturar: true }

function botao(w, texto) {
  const b = w.findAll('button').find((x) => x.text().trim().includes(texto))
  if (!b) throw new Error('botão não achado: ' + texto)
  return b
}
async function abrir() {
  const w = mount(GerarContasAReceber, STUBS)
  await flushPromises()
  await botao(w.find('[data-grade="documentos"]'), 'Abrir').trigger('click')
  await flushPromises()
  return w
}

beforeEach(() => {
  estado.gets = []; estado.posts = []
  estado.respostas = [['car/gerar/fechamentos', { fechamentos: [] }], ['car/gerar?', lote()],
                      ['car/gerar-1012/cliente', cliente()]]
  window.confirm = vi.fn(() => true)
})

describe('C2 — o Gerar com o cliente aberto', () => {
  it('"Abrir" leva à página do cliente, com os dois lados e o "Voltar à geração"', async () => {
    const w = await abrir()
    expect(estado.gets.some((g) => g.startsWith('car/gerar-1012/cliente?') && g.includes('cnpj=1') &&
      g.includes('competencia='))).toBe(true)
    expect(w.find('.gcli__nome').text()).toBe('MOTO HELP')
    expect(w.find('[data-grade="documentos"]').exists()).toBe(false)
    expect(w.find('[data-lado="mensalidade"]').findAll('tbody tr')).toHaveLength(3)
    expect(w.find('[data-lado="servicos"]').text()).toContain('17011')
    expect(w.text()).toContain('conferir amarração')
    // placa sem valor: sem caixa
    expect(w.find('[data-lado="mensalidade"]').findAll('input[name="faturar"]')).toHaveLength(2)
    expect(w.find('.gcli__rodape').text()).toContain('3 de 3 selecionados')
    expect(w.find('.gcli__soma').text()).toMatch(/284,80/)
  })

  it('desmarcar item a item e "Todas" mudam a conta; "Salvar seleção" grava o que NÃO fatura e o modo', async () => {
    const w = await abrir()
    expect(botao(w, 'Salvar seleção').attributes('disabled')).toBeDefined()
    await w.find('[data-lado="mensalidade"]').findAll('input[name="faturar"]')[1].setValue(false)
    expect(w.find('.gcli__rodape').text()).toContain('2 de 3 selecionados')
    expect(w.find('.gcli__soma').text()).toMatch(/199,90/)
    // com a lista parcial, "Todas" desmarcada: clicar marca todas; clicar de novo desmarca
    expect(w.find('input[name="todasMensalidade"]').element.checked).toBe(false)
    await w.find('input[name="todasMensalidade"]').setValue(true)
    expect(w.find('.gcli__rodape').text()).toContain('3 de 3 selecionados')
    await w.find('input[name="todasMensalidade"]').setValue(false)
    expect(w.find('.gcli__rodape').text()).toContain('1 de 3 selecionados')
    await w.find('input[name="todasMensalidade"]').setValue(true)
    await w.find('[data-lado="servicos"]').find('input[name="faturar"]').setValue(false)
    await w.find('input[name="modo"][value="separado"]').setValue(true)
    estado.respostas.unshift(['POST car/gerar-1012/selecao', cliente({ modo: 'separado',
      servicos: [{ ...cliente().servicos[0], faturar: false }] })])
    await botao(w, 'Salvar seleção').trigger('click')
    await flushPromises()
    const p = estado.posts.find((x) => x.c === 'car/gerar-1012/selecao')
    expect(p.corpo).toMatchObject({ cnpj: '1', desmarcar: ['os:17011'], modo: 'separado' })
    expect(w.text()).toContain('Seleção salva')
    expect(botao(w, 'Salvar seleção').attributes('disabled')).toBeDefined()
    // "Selecionar tudo" na barra fixa
    await w.find('input[name="selecionarTudo"]').setValue(true)
    expect(w.find('.gcli__rodape').text()).toContain('3 de 3 selecionados')
  })

  it('o lançamento novo vai na hora, aparece com "Tirar", e tirar anula', async () => {
    const w = await abrir()
    await w.find('input[name="item"]').setValue('Instalação simples')
    await w.find('input[name="placa"]').setValue('BYL2170')
    await w.find('input[name="valor"]').setValue('100,00')
    estado.respostas.unshift(['POST car/gerar-1012/lancamento', cliente({ lancamentos: [LANC] })])
    estado.respostas.unshift(['POST car/gerar-1012/lancamento/', cliente()])
    await w.find('form.gcli__novo').trigger('submit')
    await flushPromises()
    const p = estado.posts.find((x) => x.c === 'car/gerar-1012/lancamento')
    expect(p.corpo).toMatchObject({ cnpj: '1', item: 'Instalação simples', placa: 'BYL2170', quantidade: 1,
                                    valor: '100,00', recorrencia: 'unica' })
    const serv = w.find('[data-lado="servicos"]')
    expect(serv.text()).toContain('Instalação simples · placa BYL2170')
    expect(w.find('.gcli__rodape').text()).toContain('4 de 4 selecionados')
    expect(w.find('input[name="item"]').element.value).toBe('')
    await botao(serv, 'Tirar').trigger('click')
    await flushPromises()
    expect(estado.posts.some((x) => x.c === 'car/gerar-1012/lancamento/5/anular')).toBe(true)
    expect(w.find('[data-lado="servicos"]').text()).not.toContain('Instalação simples · placa')
  })

  it('o contrato abre na gaveta com "Voltar", que devolve o cliente aberto', async () => {
    estado.respostas.push(['car/termo/11', { competencia: '2026-11', termo_id: 11, cnpj: '1',
      contrato: { cliente: { cnpj: '1', nome: 'MOTO HELP' }, numero: '8711', placas: 2, linhas: [] } }])
    const w = await abrir()
    await w.find('[data-lado="mensalidade"]').findAll('button').find((b) => b.text() === '8711').trigger('click')
    await flushPromises()
    expect(w.find('.gaveta-fin__titulo').text()).toBe('Contrato 8711')
    await botao(w.find('.gaveta-fin'), 'Voltar').trigger('click')
    await flushPromises()
    expect(w.find('.gcli__nome').text()).toBe('MOTO HELP')
  })

  it('"Fechar competência" no cliente pede o vencimento; "Voltar à geração" recarrega o lote', async () => {
    const w = await abrir()
    await botao(w.find('.gcli__rodape'), 'Fechar competência').trigger('click')
    await flushPromises()
    expect(estado.posts.some((x) => x.c === 'car/gerar/fechar')).toBe(false)
    expect(w.text()).toContain('Escolha o vencimento')
    const antes = estado.gets.filter((g) => g.startsWith('car/gerar?')).length
    await botao(w, 'Voltar à geração').trigger('click')
    await flushPromises()
    expect(w.find('[data-grade="documentos"]').exists()).toBe(true)
    expect(estado.gets.filter((g) => g.startsWith('car/gerar?')).length).toBe(antes + 1)
  })

  it('a fonte: ponto de montagem da lista de placas sem cobrança, e nada de letra branca', () => {
    const fonte = readFileSync(resolve(__dirname, 'telas/financeiro/GerarContasAReceber.vue'), 'utf-8')
    // 10/12: a lista é GERAL (329 placas, 92 clientes) -> montada na página
    // principal do Gerar, depois do "Conferir antes de fechar"
    expect(fonte).toContain("import PlacasSemCobranca from './PlacasSemCobranca.vue'")
    expect(fonte).toMatch(/<\/section>\s*<!--[^>]*-->\s*<PlacasSemCobranca \/>\s*<div class="cartao ger__rodape">/)
    expect(fonte).not.toMatch(/color:\s*var\(--acento-texto\)/)
  })
})
