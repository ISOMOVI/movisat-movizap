// @vitest-environment jsdom
/* ============================================================================
   F12 (10/12/2026): "Incluir na cobrança" das placas ativas sem cobrança.
   A tela é ferramenta: valor e competência decididos nela; nada grava sem o
   resumo do SERVIDOR confirmado; sem preço e "à parte" nascem desmarcadas.
   🚨 Escrito ANTES do componente: sem ele, todo caso falha.
   ============================================================================ */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ respostas: [], gets: [], posts: [] }))

function responder(caminho) {
  for (const [prefixo, valor] of estado.respostas) {
    if (caminho.startsWith(prefixo)) {
      return typeof valor === 'function'
        ? valor(caminho)
        : Promise.resolve(JSON.parse(JSON.stringify(valor)))
    }
  }
  return Promise.reject(new Error('sem resposta de teste para ' + caminho))
}

vi.mock('./api/fpsl.js', () => ({
  fpsl: {
    get: (c) => { estado.gets.push(c); return responder(c) },
    post: (c, corpo) => { estado.posts.push({ c, corpo }); return responder('POST ' + c) },
  },
}))

import PlacasSemCobranca from './telas/financeiro/PlacasSemCobranca.vue'

const B = 'car/entrar-cobranca-1012/'
const LISTA = {
  competencia_padrao: '2026-12',
  placas: [
    { cnpj: '1', cliente: 'CLIENTE A', placa_chave: 'NOV1A11', placa: 'NOV1A11', grupo: 'sem_linha',
      termo: '2058', tipo_termo: 'ADITIVO', planilha: null, valor_proposto: '89,90',
      fonte: 'unico', fonte_texto: 'valor único das placas do cliente' },
    { cnpj: '1', cliente: 'CLIENTE A', placa_chave: 'PAR1A11', placa: 'PAR1A11', grupo: 'planilha_parou',
      termo: '2058', tipo_termo: 'ADITIVO', planilha: 'CALADA 72,2267', valor_proposto: '72,2267',
      fonte: 'da_placa', fonte_texto: 'o que a planilha cobrava desta placa (CALADA)' },
    { cnpj: '1', cliente: 'CLIENTE A', placa_chave: 'SEM1A11', placa: 'SEM1A11', grupo: 'sem_linha',
      termo: '2058', tipo_termo: 'ADITIVO', planilha: null, valor_proposto: null,
      fonte: 'sem_preco', fonte_texto: 'sem preço' },
  ],
  separadas: [
    { cnpj: '2', cliente: 'CLIENTE B', placa_chave: 'EMP1A11', placa: 'EMP1A11', grupo: 'sem_linha',
      valor_proposto: '60,00', fonte: 'unico', motivo_separada: 'termo de empréstimo/teste' },
  ],
  entraram: [
    { id: 7, cnpj: '3', cliente: 'CLIENTE C', placa_chave: 'OLD1A11', placa: 'OLD1A11', valor: '50,00',
      competencia_inicio: '2026-12', por: 'Iago', criado_em: '2026-12-10T12:00:00' },
  ],
}
const CONFERIDO = { resumo: { placas: 2, soma: '162,13', clientes: 1 }, placas: [] }

function caixa(w, placa) { return w.find(`input[aria-label="Incluir ${placa}"]`) }
function botao(w, texto) {
  const b = w.findAll('button').find((x) => x.text().trim() === texto)
  if (!b) throw new Error('botão não achado: ' + texto)
  return b
}

async function montar() {
  const w = mount(PlacasSemCobranca)
  await flushPromises()
  return w
}

beforeEach(() => {
  estado.gets = []; estado.posts = []
  estado.respostas = [
    [B + 'lista', LISTA],
    ['POST ' + B + 'conferir', CONFERIDO],
    ['POST ' + B + 'entrar', { resumo: CONFERIDO.resumo, entraram: [] }],
    ['POST ' + B + 'desfazer', { desfeito: true }],
  ]
  window.confirm = vi.fn(() => true)
})

describe('Placas ativas sem cobrança', () => {
  it('com valor nasce marcada; sem preço e "à parte" nascem desmarcadas', async () => {
    const w = await montar()
    expect(caixa(w, 'NOV1A11').element.checked).toBe(true)
    expect(caixa(w, 'PAR1A11').element.checked).toBe(true)
    expect(caixa(w, 'SEM1A11').element.checked).toBe(false)
    expect(caixa(w, 'SEM1A11').element.disabled).toBe(true)
    expect(caixa(w, 'EMP1A11').element.checked).toBe(false)
    expect(w.text()).toContain('termo de empréstimo/teste')
    expect(w.text()).toContain('sem preço')
    expect(w.find('input[aria-label="Valor de PAR1A11"]').element.value).toBe('72,2267')
  })

  it('sem preço só marca depois de digitar o valor', async () => {
    const w = await montar()
    await w.find('input[aria-label="Valor de SEM1A11"]').setValue('80,00')
    expect(caixa(w, 'SEM1A11').element.disabled).toBe(false)
    await caixa(w, 'SEM1A11').setValue(true)
    expect(w.find('.psc__rodape').text()).toContain('3 selecionada(s)')
  })

  it('rodapé soma em centavos sem perder as casas', async () => {
    const w = await montar()
    const r = w.find('.psc__rodape').text()
    expect(r).toContain('2 selecionada(s)')
    expect(r.replace(/\s/g, ' ')).toMatch(/R\$\s?162,13/)
  })

  it('a competência começa na padrão e nunca antes', async () => {
    const w = await montar()
    const opcoes = w.findAll('select[aria-label="Competência de início"] option').map((o) => o.element.value)
    expect(opcoes[0]).toBe('2026-12')
    expect(opcoes).not.toContain('2026-11')
    expect(opcoes.length).toBe(12)
  })

  it('Incluir só CONFERE; grava só no Confirmar, com o resumo do servidor', async () => {
    const w = await montar()
    await botao(w, 'Incluir na cobrança').trigger('click')
    await flushPromises()
    expect(estado.posts.map((p) => p.c)).toEqual([B + 'conferir'])
    expect(estado.posts[0].corpo.itens).toEqual([
      { cnpj: '1', placa_chave: 'NOV1A11', valor: '89,90', competencia_inicio: '2026-12' },
      { cnpj: '1', placa_chave: 'PAR1A11', valor: '72,2267', competencia_inicio: '2026-12' },
    ])
    const dialogo = w.find('[role="dialog"]')
    expect(dialogo.text()).toContain('R$ 162,13')
    expect(dialogo.text()).toContain('12/2026')
    await botao(w, 'Confirmar').trigger('click')
    await flushPromises()
    const entrar = estado.posts.find((p) => p.c === B + 'entrar')
    expect(entrar.corpo.confirmado).toBe(true)
    expect(entrar.corpo.resumo).toEqual(CONFERIDO.resumo)
    expect(estado.gets.filter((g) => g === B + 'lista').length).toBe(2)
    expect(w.find('[role="dialog"]').exists()).toBe(false)
  })

  it('Voltar fecha o resumo sem gravar', async () => {
    const w = await montar()
    await botao(w, 'Incluir na cobrança').trigger('click')
    await flushPromises()
    await botao(w, 'Voltar').trigger('click')
    expect(w.find('[role="dialog"]').exists()).toBe(false)
    expect(estado.posts.some((p) => p.c === B + 'entrar')).toBe(false)
  })

  it('recusa do servidor aparece com a frase dele', async () => {
    estado.respostas.unshift(['POST ' + B + 'conferir', () => Promise.reject(new Error('NOV1A11 já entrou na cobrança'))])
    const w = await montar()
    await botao(w, 'Incluir na cobrança').trigger('click')
    await flushPromises()
    expect(w.find('[role="alert"]').text()).toContain('já entrou na cobrança')
  })

  it('Desfazer pede confirmação e manda o id', async () => {
    const w = await montar()
    await botao(w, 'Desfazer').trigger('click')
    await flushPromises()
    expect(window.confirm).toHaveBeenCalled()
    expect(estado.posts.find((p) => p.c === B + 'desfazer').corpo).toEqual({ id: 7 })
  })
})
