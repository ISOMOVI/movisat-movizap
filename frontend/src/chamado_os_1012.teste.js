/*
 * @vitest-environment jsdom
 *
 * GERAR OS DO CHAMADO — 10/12 (F14).
 *
 * 🔵 Dele: *"os itens da aba 'Chamados' depois de clicar no botão Finalizar, ao
 * invés de perguntar se virou OS, trazer [...] 'Gerar OS' e ao clicar, permite
 * gerar as funções de 'Manutenção com troca de tecnologia', 'Manutenção com
 * troca' e 'Manutenção no local' do FPSL [...] em um modal na tela conforme as
 * etapas do FPSL [...] as regras são as mesmas e validações também"*.
 *
 * O que se trava (escrito ANTES do componente):
 *  · as 4 etapas falam SÓ com `/gerar-os/fpsl/...` (as rotas do FPSL) e a
 *    geração com `/gerar-os/gerar`;
 *  · o que o chamado já sabe entra sozinho (documento, placas, observação);
 *  · perfil que ESCREVE placa ("cria") pergunta antes; o que só confere, não;
 *  · o recipiente de bancada entra sozinho no perfil que o pede;
 *  · "Gerar OS" só com a prévia limpa, e pergunta antes; nascida, avisa o card;
 *  · o tipo do veículo nasce "(manter)" (null), nunca "Carro" calado;
 *  · camada por cima do card e sem letra branca sobre fundo claro.
 */
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = { pedidos: [], postados: [], gerar: null }
const BASE = '/api/paineis/operacao/chamado/87/gerar-os'

const PERFIS = [
  { id: 'manutencao_local', label: 'Manutenção no local', etapa_placas: 'confere',
    recipiente: null, servicos: [{ id: 501, descricao: 'MANUTENÇÃO' }] },
  { id: 'manutencao_troca', label: 'Manutenção com troca', etapa_placas: 'cria',
    recipiente: '-MANUT', servicos: [{ id: 501, descricao: 'MANUTENÇÃO' }] },
]

vi.mock('../src/api/cliente.js', () => ({}))
vi.mock('./api/cliente.js', () => ({
  api: {
    get: async (c) => {
      c = String(c)
      estado.pedidos.push(c)
      if (c === BASE) {
        return { card_id: 87, documento: '11222333000144', placas: ['ABC1D23'],
                 observacao: 'Chamado #87 — rastreador parou', perfis: [] }
      }
      if (c.endsWith('/fpsl/perfis')) return { perfis: PERFIS }
      if (c.includes('/fpsl/cliente?')) {
        return { documento: '11222333000144', situacao: 'ok', recado: '',
                 harmonit: { id: 55, nome: 'Velasco Leite Pastelaria ME' },
                 weso: { id: 9, nome: 'PASTELARIA VELASCO LTDA' } }
      }
      if (c.includes('/fpsl/placas/do-cliente')) {
        return { veiculos: [{ placa: 'ABC1D23', veiculo: 'FIAT UNO' },
                            { placa: 'XYZ9K87', veiculo: 'HONDA CG' }] }
      }
      if (c.endsWith('/fpsl/prioridades')) return { prioridades: [{ id: 382, descricao: 'Normal' }], default: 382 }
      if (c.endsWith('/fpsl/modelos')) return { modelos: [{ modelo: 'ST310' }] }
      return {}
    },
    post: async (c, corpo) => {
      c = String(c)
      estado.postados.push([c, corpo])
      if (c.endsWith('/fpsl/lote')) return { lote: 'a1b2c3d4e5f6' }
      if (c.endsWith('/fpsl/placas/uma')) {
        return { harmonit: { acao: 'confere_ok' }, weso: { acao: 'ja_existia', id: 77 } }
      }
      if (c.endsWith('/fpsl/os/previa')) {
        return { operacoes: [{ descricao: 'MANUTENÇÃO NO LOCAL: ABC1D23 | FIAT UNO' }],
                 placas: [{ placa: 'ABC1D23', modelo_na_weso: 'ST310' }],
                 avisos: [], pendentes: [], pode_gerar: true }
      }
      if (c === BASE + '/gerar') return estado.gerar
      return {}
    },
  },
  ErroDeApi: class extends Error {},
}))

import GerarOsDoChamado from './componentes/GerarOsDoChamado.vue'

beforeEach(() => {
  estado.pedidos = []
  estado.postados = []
  estado.gerar = { criadas: [{ ok: true, numero_ordem: 17401, placa: 'ABC1D23', semaforo: 'verde' }],
                   chamado_finalizado: true, os_geradas: [17401] }
})

async function abrir() {
  const w = mount(GerarOsDoChamado, { props: { card: { id: 87 } },
                                      global: { stubs: { teleport: true } } })
  await flushPromises()
  return w
}
const botao = (w, texto) => w.findAll('button').find((b) => b.text() === texto)
async function clicar(w, texto) {
  const b = botao(w, texto)
  expect(b, `botão "${texto}"`).toBeTruthy()
  await b.trigger('click')
  await flushPromises()
}

async function ateAsPlacas(w, perfil = 'manutencao_local') {
  await w.find(`input[value="${perfil}"]`).setValue(true)
  await clicar(w, 'Avançar')
  await clicar(w, 'Conferir')        // o cliente, pelo documento que o chamado trouxe
  await clicar(w, 'Avançar')
}

describe('Gerar OS do chamado', () => {
  it('🔵 abre com as manutenções do FPSL e o documento do chamado', async () => {
    const w = await abrir()
    expect(estado.pedidos).toEqual([BASE, BASE + '/fpsl/perfis'])
    expect(w.text()).toContain('Manutenção no local')
    expect(w.text()).toContain('Manutenção com troca')
    await w.find('input[value="manutencao_local"]').setValue(true)
    await clicar(w, 'Avançar')
    expect(w.find('input[name="gos-documento"]').element.value).toBe('11222333000144')
  })

  it('🔵 o cliente vem do FPSL pelo documento, e a placa citada no chamado entra sozinha', async () => {
    const w = await abrir()
    await ateAsPlacas(w)
    expect(estado.pedidos).toContain(BASE + '/fpsl/cliente?documento=11222333000144')
    expect(estado.pedidos).toContain(BASE + '/fpsl/placas/do-cliente?cliente_harmonit_id=55')
    const linhas = w.findAll('.gos__tabela tbody tr')
    expect(linhas.length).toBe(1)
    expect(linhas[0].text()).toContain('ABC1D23')
  })

  it('🚨 "Manutenção no local" só CONFERE: não pergunta, abre a rodada e confere a placa', async () => {
    const w = await abrir()
    await ateAsPlacas(w)
    await clicar(w, 'Conferir')
    const rotas = estado.postados.map(([c]) => c)
    expect(rotas).toEqual([BASE + '/fpsl/lote', BASE + '/fpsl/placas/uma'])
    expect(estado.postados[0][1]).toMatchObject({ perfil: 'manutencao_local', cliente_harmonit_id: 55 })
    expect(estado.postados[1][1]).toMatchObject({ lote: 'a1b2c3d4e5f6', placa: 'ABC1D23', recipiente: false })
  })

  it('🚨 "com troca" CRIA: o recipiente entra sozinho e nada é gravado antes do "Prosseguir"', async () => {
    const w = await abrir()
    await ateAsPlacas(w, 'manutencao_troca')
    expect(w.text()).toContain('ABC1D23-MANUT')
    await clicar(w, 'Cadastrar')
    expect(estado.postados).toEqual([])
    expect(w.find('.gos__pergunta').text()).toContain('só na WESO')
    await clicar(w, 'Prosseguir')
    const placas = estado.postados.filter(([c]) => c.endsWith('/placas/uma')).map(([, b]) => b)
    expect(placas.map((b) => [b.placa, b.recipiente])).toEqual([['ABC1D23', false], ['ABC1D23-MANUT', true]])
  })

  it('🚨 o tipo do veículo nasce "(manter)" — vai null, nunca "Carro" calado', async () => {
    const w = await abrir()
    await ateAsPlacas(w, 'manutencao_troca')
    await clicar(w, 'Cadastrar')
    await clicar(w, 'Prosseguir')
    await clicar(w, 'Avançar')
    await clicar(w, 'Conferir prévia')
    const [, corpo] = estado.postados.find(([c]) => c.endsWith('/fpsl/os/previa'))
    expect(corpo.placas).toEqual([expect.objectContaining({ placa: 'ABC1D23', tipo_veiculo: null,
                                                            weso_veiculo_id: 77 })])
  })

  it('🔵 prévia do FPSL e só então "Gerar OS", que pergunta antes e avisa o card', async () => {
    const w = await abrir()
    await ateAsPlacas(w)
    await clicar(w, 'Conferir')
    await clicar(w, 'Avançar')
    expect(botao(w, 'Gerar OS').attributes('disabled')).toBeDefined()
    await clicar(w, 'Conferir prévia')
    const [, previa] = estado.postados.find(([c]) => c.endsWith('/fpsl/os/previa'))
    expect(previa).toMatchObject({ perfil: 'manutencao_local', cliente_id: 55, lote: 'a1b2c3d4e5f6',
                                   produto_servico_id: 501, prioridade_id: 382, confirmar: false })
    expect(previa.observacao).toContain('rastreador parou')
    expect(previa.placas.map((p) => p.placa)).toEqual(['ABC1D23'])
    expect(w.text()).toContain('MANUTENÇÃO NO LOCAL: ABC1D23')
    await clicar(w, 'Gerar OS')
    expect(estado.postados.some(([c]) => c === BASE + '/gerar')).toBe(false)
    const confirmar = w.findAll('.gos__pergunta button').find((b) => b.text() === 'Gerar OS')
    await confirmar.trigger('click')
    await flushPromises()
    const [, gerar] = estado.postados.find(([c]) => c === BASE + '/gerar')
    expect(gerar.confirmar).toBe(true)
    expect(w.text()).toContain('OS 17401')
    expect(w.text()).toContain('Virou OS')
    expect(w.emitted('gerada')).toHaveLength(1)
  })

  it('🚨 nenhuma OS nascida: o card não é avisado', async () => {
    estado.gerar = { criadas: [{ ok: false, erro: 'Harmonit recusou', semaforo: 'vermelho' }],
                     chamado_finalizado: false }
    const w = await abrir()
    await ateAsPlacas(w)
    await clicar(w, 'Conferir')
    await clicar(w, 'Avançar')
    await clicar(w, 'Conferir prévia')
    await clicar(w, 'Gerar OS')
    await w.findAll('.gos__pergunta button').find((b) => b.text() === 'Gerar OS').trigger('click')
    await flushPromises()
    expect(w.text()).toContain('Harmonit recusou')
    expect(w.emitted('gerada')).toBeUndefined()
  })

  it('🚨 a fonte: só as rotas da lista fechada, camada por cima do card, sem letra branca', () => {
    const fonte = readFileSync(resolve(__dirname, 'componentes/GerarOsDoChamado.vue'), 'utf-8')
    expect(fonte).not.toMatch(/['"`]\/painel\/api\//)
    expect(fonte).not.toMatch(/api\/fpsl\//)
    expect(fonte).toMatch(/\.modal--gerar-os\s*\{\s*z-index:\s*calc\(var\(--z-modal, 50\) \+ 20\)/)
    expect(fonte).not.toMatch(/color:\s*var\(--acento-texto\)/)
  })
})
