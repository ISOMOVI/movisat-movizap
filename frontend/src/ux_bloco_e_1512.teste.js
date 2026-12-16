// @vitest-environment jsdom
/* ============================================================================
   UX, bloco E (15/12/2026) — item 8 do `docs/ux_apuracao_151226.md`.

   📏 Medido em 15/12: a grade de Contas a Receber já aparece em ~1,1 s; o que
   demorava a "assentar" era `car/fila-sem-valor` (até 2 s, no FPSL), que roda
   à parte. E a altura do Gerar (33.528 px no desktop, 55.430 px no celular)
   vinha de UM bloco: "Placas ativas sem cobrança" desenhava 91 clientes e 323
   placas de uma vez.

   O que se protege:
     · o bloco desenha os CLIENTES em páginas (10, 25, 50, 100, Todos; nasce em 10);
     · 🚨 só o DESENHO é paginado: o que está marcado, a soma do rodapé e o que
       vai no "Incluir na cobrança" saem da lista INTEIRA, não da página;
     · buscar volta para a primeira página;
     · a grade de Contas a Receber aparece sem esperar as consultas lentas.
   ============================================================================ */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ respostas: [], gets: [], posts: [], sessao: { usuario: { nome: 'Iago', owner: true }, telas: [] } }))

function responder(caminho) {
  for (const [prefixo, valor] of estado.respostas) {
    if (caminho.startsWith(prefixo)) {
      return typeof valor === 'function' ? valor(caminho) : Promise.resolve(JSON.parse(JSON.stringify(valor)))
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

import PlacasSemCobranca from './telas/financeiro/PlacasSemCobranca.vue'
import ContasAReceber from './telas/financeiro/ContasAReceber.vue'

const B = 'car/entrar-cobranca-1012/'
const N = 25
function lista() {
  const placas = []
  for (let c = 1; c <= N; c++) {
    const nome = 'CLIENTE ' + String(c).padStart(2, '0')
    for (const sufixo of ['A', 'B']) {
      placas.push({ cnpj: String(c), cliente: nome, placa_chave: `P${String(c).padStart(2, '0')}${sufixo}11`, placa: `P${String(c).padStart(2, '0')}${sufixo}11`,
        grupo: 'sem_linha', termo: '2058', tipo_termo: 'ADITIVO', planilha: null, valor_proposto: '10,00', fonte: 'unico', fonte_texto: 'valor único' })
    }
  }
  return { competencia_padrao: '2026-12', placas, separadas: [], entraram: [] }
}

async function montar() {
  const w = mount(PlacasSemCobranca)
  await flushPromises()
  return w
}
const clientesNaTela = (w) => w.findAll('.psc__cliente').length
const faixa = (w) => w.find('[data-e="psc-faixa"]').text()
const botao = (w, rotulo) => w.find(`button[aria-label="${rotulo}"]`)

beforeEach(() => {
  estado.gets = []; estado.posts = []
  estado.respostas = [
    [B + 'lista', lista()],
    ['POST ' + B + 'conferir', { resumo: { placas: 50, soma: '500,00', clientes: 25 }, placas: [] }],
  ]
})

describe('Placas ativas sem cobrança — os clientes em páginas', () => {
  it('nasce em 10 clientes por página, com a faixa', async () => {
    const w = await montar()
    expect(clientesNaTela(w)).toBe(10)
    expect(faixa(w)).toBe('1–10 de 25 clientes')
    expect(w.find('select[name="pscPorPagina"]').findAll('option').map((o) => o.text())).toEqual(['10', '25', '50', '100', 'Todos'])
    expect(botao(w, 'Página anterior').element.disabled).toBe(true)
  })

  it('avança e volta de página; a última traz o que sobra', async () => {
    const w = await montar()
    await botao(w, 'Próxima página').trigger('click')
    expect(faixa(w)).toBe('11–20 de 25 clientes')
    expect(w.text()).toContain('CLIENTE 11')
    expect(w.text()).not.toContain('CLIENTE 01')
    await botao(w, 'Próxima página').trigger('click')
    expect(faixa(w)).toBe('21–25 de 25 clientes')
    expect(clientesNaTela(w)).toBe(5)
    expect(botao(w, 'Próxima página').element.disabled).toBe(true)
    await botao(w, 'Página anterior').trigger('click')
    expect(faixa(w)).toBe('11–20 de 25 clientes')
  })

  it('"Todos" desenha a lista inteira', async () => {
    const w = await montar()
    await w.find('select[name="pscPorPagina"]').setValue(0)
    expect(clientesNaTela(w)).toBe(25)
    expect(faixa(w)).toBe('1–25 de 25 clientes')
  })

  it('🚨 só o desenho é paginado: o rodapé soma a lista INTEIRA e o Incluir manda a lista INTEIRA', async () => {
    const w = await montar()
    expect(clientesNaTela(w)).toBe(10)
    expect(w.find('.psc__rodape').text()).toContain('50 selecionada(s)')
    expect(w.find('.psc__rodape').text()).toContain('500,00')
    await w.findAll('button').find((b) => b.text().trim() === 'Incluir na cobrança').trigger('click')
    await flushPromises()
    const conferir = estado.posts.find((p) => p.c === B + 'conferir')
    expect(conferir.corpo.itens.length).toBe(50)
    expect(conferir.corpo.itens[49]).toMatchObject({ cnpj: '25', valor: '10,00', competencia_inicio: '2026-12' })
  })

  it('desmarcar numa página continua valendo depois de trocar de página', async () => {
    const w = await montar()
    await w.find('input[aria-label="Incluir P01A11"]').trigger('change')
    expect(w.find('.psc__rodape').text()).toContain('49 selecionada(s)')
    await botao(w, 'Próxima página').trigger('click')
    expect(w.find('.psc__rodape').text()).toContain('49 selecionada(s)')
    await botao(w, 'Página anterior').trigger('click')
    expect(w.find('input[aria-label="Incluir P01A11"]').element.checked).toBe(false)
  })

  it('buscar volta para a primeira página e pagina o que achou', async () => {
    const w = await montar()
    await botao(w, 'Próxima página').trigger('click')
    await w.find('input[type="search"]').setValue('p21a')
    expect(faixa(w)).toBe('1–1 de 1 clientes')
    expect(clientesNaTela(w)).toBe(1)
    expect(w.text()).toContain('CLIENTE 21')
    expect(w.find('.psc__rodape').text()).toContain('50 selecionada(s)')
  })

  it('lista vazia não desenha a paginação', async () => {
    estado.respostas = [[B + 'lista', { competencia_padrao: '2026-12', placas: [], separadas: [], entraram: [] }]]
    const w = await montar()
    expect(w.find('[data-e="psc-paginas"]').exists()).toBe(false)
    expect(w.text()).toContain('Nenhuma placa para incluir.')
  })
})

describe('Contas a Receber — a grade não espera as consultas lentas', () => {
  it('desenha os clientes com a fila e o espelho ainda sem resposta', async () => {
    const pendente = () => new Promise(() => {})
    estado.respostas = [
      ['car/clientes', { competencia: '2026-11', contratos: [
        { termo_id: 1, cnpj: '23076958000161', nome: 'HORSE LOCADORA', numero: '765', empresa: 'MOVISAT', situacao: 'ATIVO',
          placas_ativas: 5, placas_sem_valor: 0, valor_mensal_total: '500,50', divergencia: null }] }],
      ['car/fila-sem-valor', pendente],
      ['car/faturado/interruptor', pendente],
    ]
    const w = mount(ContasAReceber, { global: { stubs: { RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } } } })
    await flushPromises()
    expect(w.find('.grade-fin__caixa').text()).toContain('HORSE LOCADORA')
    expect(estado.gets.some((g) => g.startsWith('car/fila-sem-valor'))).toBe(true)
  })
})
