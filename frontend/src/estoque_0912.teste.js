// @vitest-environment jsdom
/* ============================================================================
   Estoque — EST_1.1 Resumo, EST_1.4 Base tecnológica, EST_1.5 Relatórios.
   🆕 16/12/2026: as três passaram para a BASE NOVA do MoviZap (`/api/estoque/...`,
   pelo `api/cliente.js`). Até 15/12 liam o estoque do FPSL pela ponte (`api/fpsl.js`),
   que estava vazio. 🔵 Dele, 15/12 e 16/12: trazer para a base nova.
   🔵 Dele, sobre o mockup de 09/12: "o cabeçalho também deve ser o mesmo padrão dos
   demais e itens por grid ... lógica de ficha de itens também permanece --
   cards no topo com resumo não devem permanecer em nenhuma aba - o padrão é o
   cabeçalho e o grid". Daí a trava: toda tela tem `tela__cabecalho` + grade, a
   linha abre a ficha na gaveta, e nenhuma tem bloco de cartões.
   🚨 A trava de 16/12: NENHUMA das três fala mais com o FPSL (a ponte é dublada
   para acusar qualquer chamada).
   ============================================================================ */
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const estado = vi.hoisted(() => ({ respostas: {}, chamadas: [], fpsl: [], Erro: class ErroDeApi extends Error {} }))

vi.mock('./api/fpsl.js', () => {
  const acusar = (m) => (c) => { estado.fpsl.push(m + ' ' + c); return Promise.resolve({}) }
  return { fpsl: { get: acusar('GET'), post: acusar('POST'), put: acusar('PUT'), del: acusar('DEL'), baixar: acusar('BAIXAR') } }
})

vi.mock('./api/cliente.js', () => {
  return {
    api: {
      get: (rota) => {
        estado.chamadas.push({ metodo: 'GET', rota })
        const r = estado.respostas[rota.split('?')[0]]
        if (r instanceof Error) return Promise.reject(r)
        return Promise.resolve(typeof r === 'function' ? r(rota) : r)
      },
      post: (rota, corpo) => { estado.chamadas.push({ metodo: 'POST', rota, corpo }); return Promise.resolve({}) },
      put: (rota, corpo) => { estado.chamadas.push({ metodo: 'PUT', rota, corpo }); return Promise.resolve({}) },
      del: () => Promise.resolve({}),
    },
    ErroDeApi: estado.Erro,
    definirToken: () => {},
    temToken: () => true,
    quandoPerderSessao: () => {},
  }
})

import EstoqueResumo from './telas/estoque/EstoqueResumo.vue'
import BaseTecnologica from './telas/estoque/BaseTecnologica.vue'
import Relatorios from './telas/estoque/Relatorios.vue'

// O formato real de `GET /api/estoque/resumo` (estoque_base.resumo, 16/12).
const RESUMO = {
  produtos: { total: 128 }, saldo_total: 131,
  rastreadores: { instalados: 1878, em_estoque: 42 },
  chips: { em_rastreador: 1848, em_estoque: 14 },
  veiculos_lidos_em: '2026-12-14T14:14:51+00:00',
  arvore: { grupos: [
    { id: 9, nome: 'Rastreador', quantidade: 42, saldo: 42, filhos: [
      { id: 90, nome: 'SUNTECH', quantidade: 13, saldo: 13, filhos: [{ id: 900, nome: '4G', quantidade: 5, saldo: 5, filhos: [] }] }] },
    { id: 11, nome: 'Acessório', quantidade: 48, saldo: 51, filhos: [] }] },
}
const BASE_R = { tipo: 'rastreador', itens: [
  { equipamento: '907011861', modelo: 'SUNTECH 8 FIOS', codigo: 'P-094', instalado: true, placa: 'XYZ9K88', numero_chip: '8955A' },
  { equipamento: '907011862', modelo: 'SUNTECH 8 FIOS', codigo: '', instalado: true, placa: 'ABC1D23', numero_chip: '' }] }
const BASE_C = { tipo: 'chip', itens: [
  { numero_chip: '8955C', numero_linha: '551192', operadora: 'ESEYE', codigo: 'P-024', rastreador: '907011861', placa: 'XYZ9K88' }] }
const REL = {
  fora_de_veiculo_por_modelo: [{ modelo: 'P-094 SUNTECH 8 FIOS', quantidade: 573 }],
  instalados_por_modelo: [{ modelo: 'SUNTECH 8 FIOS', quantidade: 669 }],
  chips_em_estoque: 14, chips_em_rastreador: 1848,
  saldo_por_estado: [{ estado: 'novo', rotulo: 'Novo', quantidade: 131 }, { estado: 'rotativo', rotulo: 'Rotativo', quantidade: 0 },
    { estado: 'reutilizavel', rotulo: 'Reutilizável', quantidade: 0 }, { estado: 'danificado', rotulo: 'Danificado', quantidade: 2 }],
  danificados: [{ item_ref: 'P-007', descricao: 'P-007 BUZZER 12V', quantidade: 2 }],
}

beforeEach(() => {
  estado.chamadas = []
  estado.fpsl = []
  estado.respostas = {
    '/api/estoque/resumo': RESUMO,
    '/api/estoque/relatorios': REL,
    '/api/estoque/base': (rota) => (rota.includes('tipo=chip') ? BASE_C : BASE_R),
  }
})

// 15/12: o Inventário saiu daqui -- virou tela do MoviZap com abas (estoque_inventario_1512.teste.js).
// 15/12: a Compras também saiu daqui -- virou tela do MoviZap (compras_1512.teste.js).
const TELAS = [['Resumo', EstoqueResumo],
  ['Base tecnológica', BaseTecnologica], ['Relatórios', Relatorios]]

describe('o padrão de toda tela do Estoque', () => {
  it.each(TELAS)('%s: cabeçalho padrão + grade, sem bloco de cartões e sem falar com o FPSL', async (nome, Tela) => {
    const t = mount(Tela, { attachTo: document.body })
    await flushPromises()
    expect(t.find('.tela__cabecalho h1').text()).toBe(nome)
    expect(t.find('.grade-fin__caixa').exists(), 'tem grade').toBe(true)
    expect(t.findAll('.cartoes, .tile, .cartao-resumo, .resumo-cartoes').length, 'sem cartões no topo').toBe(0)
    expect(estado.fpsl, 'a tela não lê mais o estoque do FPSL').toEqual([])
    expect(estado.chamadas.every((c) => c.rota.startsWith('/api/estoque/'))).toBe(true)
    t.unmount()
  })

  it.each(TELAS)('%s: servidor que recusa vira aviso com a frase, não tela vazia calada', async (nome, Tela) => {
    const recusa = new estado.Erro('Não deu para ler: a base dos veículos não respondeu (ConnectError).')
    estado.respostas = { '/api/estoque/resumo': recusa, '/api/estoque/relatorios': recusa, '/api/estoque/base': recusa }
    const t = mount(Tela, { attachTo: document.body })
    await flushPromises()
    expect(t.find('[role="alert"]').text()).toContain('a base dos veículos não respondeu')
    t.unmount()
  })
})

describe('EST_1.1 Resumo', () => {
  it('a árvore tipo › grupo › subgrupo com itens e saldo, e a linha dos números', async () => {
    const t = mount(EstoqueResumo, { attachTo: document.body })
    await flushPromises()
    expect(t.text()).toContain('Rastreador')
    expect(t.text()).toContain('SUNTECH › 4G')
    expect(t.find('.est__linha').text()).toContain('128 itens')
    expect(t.find('.est__linha').text()).toContain('rastreadores: 1878 em veículos, 42 em estoque')
    expect(t.find('.est__linha').text()).toContain('chips: 1848 em veículos, 14 em estoque')
    t.unmount()
  })

  it('Atualizar lê de novo o resumo; os interruptores do Harmonit saíram', async () => {
    const t = mount(EstoqueResumo)
    await flushPromises()
    const botao = t.find('button.est__atualizar')
    expect(botao.attributes('aria-label')).toBe('Atualizar')
    await botao.trigger('click')
    await flushPromises()
    expect(estado.chamadas.filter((c) => c.rota === '/api/estoque/resumo').length).toBe(2)
    expect(t.find('input[name="harmonit_compras_ativo"]').exists()).toBe(false)
    expect(t.find('input[name="espelho_ativo"]').exists()).toBe(false)
    expect(t.text()).not.toContain('Harmonit')
  })
})

describe('EST_1.4 Base tecnológica', () => {
  it('rastreadores e chips com o código do inventário, e a linha abre a ficha', async () => {
    const t = mount(BaseTecnologica, { attachTo: document.body })
    await flushPromises()
    expect(t.text()).toContain('907011861')
    expect(t.text()).toContain('P-094')
    expect(t.text()).not.toContain('Harmonit')
    const abrir = t.findAll('button').find((b) => b.text() === 'Abrir')
    await abrir.trigger('click')
    expect(document.body.querySelector('.gaveta-fin')).not.toBeNull()
    await t.find('select[name="tipo"]').setValue('chip')
    await flushPromises()
    expect(estado.chamadas.some((c) => c.rota === '/api/estoque/base?tipo=chip')).toBe(true)
    expect(t.text()).toContain('8955C')
    expect(t.text()).toContain('ESEYE')
    t.unmount()
  })
})

describe('EST_1.5 Relatórios', () => {
  it('fora de veículo por item é quantidade, sem ficha de séries', async () => {
    const t = mount(Relatorios, { attachTo: document.body })
    await flushPromises()
    expect(t.text()).toContain('573')
    expect(t.findAll('button').find((b) => b.text() === 'Abrir')).toBeUndefined()
    t.unmount()
  })

  it('instalados por modelo: a linha abre a ficha com os aparelhos por série', async () => {
    const t = mount(Relatorios, { attachTo: document.body })
    await flushPromises()
    await t.find('select[name="relatorio"]').setValue('instalados')
    await flushPromises()
    expect(t.text()).toContain('669')
    const abrir = t.findAll('button').find((b) => b.text() === 'Abrir')
    await abrir.trigger('click')
    await flushPromises()
    expect(estado.chamadas.some((c) => c.rota === '/api/estoque/base?tipo=rastreador')).toBe(true)
    expect(document.body.querySelector('.gaveta-fin').textContent).toContain('907011861')
    t.unmount()
  })

  it('chips: em rastreador e em estoque', async () => {
    const t = mount(Relatorios, { attachTo: document.body })
    await flushPromises()
    await t.find('select[name="relatorio"]').setValue('chips')
    await flushPromises()
    expect(t.text()).toContain('1848')
    expect(t.text()).toContain('Em estoque')
    t.unmount()
  })
})
