// @vitest-environment jsdom
/* ============================================================================
   🆕 11/12 — SALVAR O ORÇAMENTO GRAVA O VALOR NA OS.
   🔵 Dele: *"proponha regra que altere o orçamento, no ato de salvá-lo já
   dispara alteração do valor para a OS"* · aprovada: *"siga com as duas
   propostas"*.

   A tela: (1) com mais de uma OS, cada linha diz a OS dela; (2) depois de
   salvar, diz por OS se gravou ou por que NÃO atualizou, com "gravar de novo";
   (3) a lista marca "OS não atualizada"; (4) o interruptor mora na aba da
   numeração e mostra o estado que o SERVIDOR devolve.
   🚨 Escrito ANTES do código (M17.1).
   ============================================================================ */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'

const estado = vi.hoisted(() => ({ respostas: {}, gets: [], puts: [], posts: [], aoPut: null, aoPost: null }))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      estado.gets.push(rota)
      const chave = Object.keys(estado.respostas)
        .filter((k) => rota.startsWith(k)).sort((a, b) => b.length - a.length)[0]
      return Promise.resolve(chave ? estado.respostas[chave] : {})
    },
    put: (rota, corpo) => {
      estado.puts.push([rota, corpo])
      return Promise.resolve(estado.aoPut ? estado.aoPut(rota, corpo) : { ok: true })
    },
    post: (rota, corpo) => {
      estado.posts.push([rota, corpo])
      return Promise.resolve(estado.aoPost ? estado.aoPost(rota, corpo) : { ok: true })
    },
    del: () => Promise.resolve({ ok: true }),
  },
  pedirBlob: () => Promise.resolve(new Blob(['%PDF-1.4'])),
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {} }),
  useRouter: () => ({ replace: () => {}, push: () => {} }),
  RouterLink: { template: '<a><slot /></a>' },
}))

vi.mock('./estado/sessao.js', async () => {
  const { computed } = await import('vue')
  return {
    sessao: { nome: 'Fulano de Tal', telas: [], owner: true },
    codigosPermitidos: computed(() => new Set(['ORC_1.1', 'ATD_1.2'])),
    sair: () => {},
  }
})

import OsDaLinha from './componentes/OsDaLinha.vue'
import ResultadoNaOs from './componentes/ResultadoNaOs.vue'
import EditarOrcamento from './componentes/EditarOrcamento.vue'
import Orcamentos from './telas/Orcamentos.vue'
import OrcamentoNumeracao from './telas/OrcamentoNumeracao.vue'

const aqui = dirname(fileURLToPath(import.meta.url))

beforeEach(() => {
  estado.respostas = {}
  estado.gets = []; estado.puts = []; estado.posts = []
  estado.aoPut = null; estado.aoPost = null
})

const GRAVADO = { ligado: true, os: [
  { numero_os: 17219, ok: true, mudou: false, motivo: null, pagamento_centavos: 7000, km_centavos: 0 },
  { numero_os: 17220, ok: true, mudou: true, motivo: null, pagamento_centavos: 10000, km_centavos: 0 },
] }
const RECUSADO = { ligado: true, os: [
  { numero_os: 17132, ok: false, mudou: false, causa: 'em_lote',
    motivo: 'a OS 17132 já está em validacao no Serviço dos técnicos: o valor não é alterado depois que entra em lote',
    pagamento_centavos: 23000, km_centavos: 6380 },
] }

// -------------------------------------------------------------- OsDaLinha
describe('a OS de cada linha', () => {
  it('uma caixa por OS do orçamento; marcar devolve a lista em ordem', async () => {
    const c = mount(OsDaLinha, { props: { ordens: [17219, 17220], modelValue: [17220] } })
    const caixas = c.findAll('input[type="checkbox"]')
    expect(caixas).toHaveLength(2)
    expect(caixas[1].element.checked).toBe(true)
    await caixas[0].trigger('change')
    expect(c.emitted('update:modelValue')[0]).toEqual([[17219, 17220]])
    await caixas[1].trigger('change')
    expect(c.emitted('update:modelValue')[1]).toEqual([[]])
  })

  it('OS que saiu do orçamento não continua marcada na linha', async () => {
    const c = mount(OsDaLinha, { props: { ordens: [17220], modelValue: [17219] } })
    await c.find('input').trigger('change')
    expect(c.emitted('update:modelValue')[0]).toEqual([[17220]])
  })
})

// ---------------------------------------------------------- ResultadoNaOs
describe('o resultado da gravação na OS', () => {
  it('interruptor desligado ou sem resultado: não desenha nada', () => {
    expect(mount(ResultadoNaOs, { props: { resultado: { ligado: false, os: [] } } }).find('.rno').exists()).toBe(false)
    expect(mount(ResultadoNaOs, { props: { resultado: null } }).find('.rno').exists()).toBe(false)
  })

  it('diz por OS o que gravou e o que já estava igual, sem botão', () => {
    const c = mount(ResultadoNaOs, { props: { resultado: GRAVADO, orcamentoId: 9 } })
    expect(c.text()).toContain('17219')
    expect(c.text()).toContain('já estava com o valor (R$ 70,00)')
    expect(c.text()).toContain('valor gravado (R$ 100,00)')
    expect(c.find('button').exists()).toBe(false)
    expect(c.find('.rno').classes()).not.toContain('rno--faltou')
  })

  it('OS não atualizada: diz o motivo, mostra o valor pedido e oferece gravar de novo', async () => {
    const c = mount(ResultadoNaOs, { props: { resultado: RECUSADO, orcamentoId: 9 } })
    expect(c.text()).toContain('OS 17132 não atualizada (R$ 230,00 + km R$ 63,80)')
    expect(c.text()).toContain('já está em validacao')
    estado.aoPost = () => GRAVADO
    await c.find('button').trigger('click')
    await flushPromises()
    expect(estado.posts[0][0]).toBe('/api/orcamentos/9/gravar-na-os')
    expect(c.emitted('gravado')[0]).toEqual([GRAVADO])
  })

  it('motivo geral (repartição indefinida) também é dito', () => {
    const c = mount(ResultadoNaOs, { props: { orcamentoId: 9, resultado: {
      ligado: true, os: [], motivo: 'a linha "KM DESLOCAMENTO" não diz de qual OS é: escolha a OS de cada linha para gravar o valor' } } })
    expect(c.text()).toContain('OS não atualizada: a linha "KM DESLOCAMENTO" não diz de qual OS é')
    expect(c.find('button').text()).toContain('Gravar de novo na OS')
  })
})

// --------------------------------------------------------- EditarOrcamento
function edicao(extra = {}) {
  return {
    orcamento: { id: 9, numero: 47, versao: 2, ordens_os: [17219, 17220], os_gravacao: null,
                 itens: [
                   { servico: 'RETIRADA SIMPLES', unidade: 'un', preco_unit: '70.00', quantidade: '1', ordens_os: [17219] },
                   { servico: 'INSTALAÇÃO COM BLOQUEIO', unidade: 'un', preco_unit: '100.00', quantidade: '1', ordens_os: null },
                 ] },
    editavel: true, trava: null, historico: [], escreve_os: true,
    catalogo: [{ servico: 'RETIRADA SIMPLES', unidade: 'un' }, { servico: 'INSTALAÇÃO COM BLOQUEIO', unidade: 'un' }],
    ...extra,
  }
}

async function abrirEdicao(dados) {
  estado.respostas = { '/api/orcamentos/9/edicao': dados }
  const c = mount(EditarOrcamento, { props: { orcamentoId: 9 }, attachTo: document.body })
  await flushPromises()
  return c
}

describe('editar o orçamento', () => {
  it('com duas OS, cada linha mostra as OS e a que veio marcada do banco', async () => {
    const c = await abrirEdicao(edicao())
    expect(c.text()).toContain('OS da linha')
    const grupos = c.findAllComponents(OsDaLinha)
    expect(grupos).toHaveLength(2)
    expect(grupos[0].props('modelValue')).toEqual([17219])
    expect(grupos[1].props('modelValue')).toEqual([])
    c.unmount()
  })

  it('salvar manda a OS de cada linha', async () => {
    const c = await abrirEdicao(edicao())
    await c.findAllComponents(OsDaLinha)[1].findAll('input')[1].trigger('change')
    await c.find('textarea').setValue('valor da instalação')
    estado.aoPut = () => ({ versao: 3, enviado: null, os: GRAVADO })
    await c.findAll('button').find((b) => b.text().includes('Salvar')).trigger('click')
    await flushPromises()
    const [rota, corpo] = estado.puts[0]
    expect(rota).toBe('/api/orcamentos/9')
    expect(corpo.itens.map((i) => i.os)).toEqual([[17219], [17220]])
    expect(corpo.ordens).toEqual([17219, 17220])
    c.unmount()
  })

  it('com UMA OS não há o que escolher: a coluna não aparece', async () => {
    const d = edicao()
    d.orcamento.ordens_os = [17132]
    const c = await abrirEdicao(d)
    expect(c.text()).not.toContain('OS da linha')
    expect(c.findAllComponents(OsDaLinha)).toHaveLength(0)
    c.unmount()
  })

  it('mostra o que o servidor guardou da última gravação na OS', async () => {
    const d = edicao()
    d.orcamento.os_gravacao = RECUSADO
    const c = await abrirEdicao(d)
    expect(c.text()).toContain('OS 17132 não atualizada')
    expect(c.text()).toContain('Gravar de novo na OS')
    c.unmount()
  })
})

// ------------------------------------------------------------ a lista
function lista(os_gravacao) {
  return { itens: [{ id: 9, numero: 48, criado_em: '2026-12-10T13:00:00-03:00', total_centavos: 29380,
                     total: '293,80', tecnico: 'Pedro Felipe Aguilar', atendente: 'Erika',
                     ordens_os: [17132], midia_id: 1, conversa_id: 1, agendamento: null,
                     itens: [], os_gravacao }],
           total: 1, pagina: 1, por_pagina: 50, paginas: 1, soma_centavos: 29380, soma: '293,80' }
}

async function abrirLista(os_gravacao) {
  estado.respostas = { '/api/orcamentos/filtros': { tecnicos: [], atendentes: [] },
                       '/api/orcamentos': lista(os_gravacao) }
  const tela = mount(Orcamentos)
  await flushPromises()
  await flushPromises()
  return tela
}

describe('a lista de orçamentos', () => {
  it('marca "OS não atualizada", com o motivo, quando a gravação não fechou', async () => {
    const tela = await abrirLista(RECUSADO)
    const selo = tela.find('.orc__os-pendente')
    expect(selo.exists()).toBe(true)
    expect(selo.text()).toContain('OS não atualizada')
    expect(selo.attributes('title')).toContain('OS 17132')
  })

  it('gravou, nunca gravou ou interruptor desligado: sem a marca', async () => {
    for (const g of [GRAVADO, null, { ligado: false, os: [] }]) {
      const tela = await abrirLista(g)
      expect(tela.find('.orc__os-pendente').exists()).toBe(false)
      tela.unmount()
    }
  })
})

// ---------------------------------------------------------- o interruptor
describe('o interruptor, na aba da numeração', () => {
  it('mostra o estado que o servidor devolve e grava pelo PUT', async () => {
    estado.respostas = { '/api/config/orcamento-numero': { proximo_numero: 52 },
                         '/api/config/orcamento-escreve-os': { ligado: false } }
    estado.aoPut = (rota, corpo) => ({ ligado: corpo.ligado })
    const tela = mount(OrcamentoNumeracao, { global: { stubs: { AjudaDaTela: true } } })
    await flushPromises()
    const caixa = tela.find('.orcnum__interruptor input')
    expect(caixa.element.checked).toBe(false)
    expect(tela.find('.orcnum__interruptor').text()).toContain('desligado')
    await caixa.setValue(true)
    await flushPromises()
    expect(estado.puts[0]).toEqual(['/api/config/orcamento-escreve-os', { ligado: true }])
    expect(tela.find('.orcnum__interruptor').text()).toContain('ligado')
    expect(tela.text()).toContain('Cancelar um orçamento não mexe na OS')
  })
})

// ------------------------------------------------------------ a emissão
describe('a emissão, no modal de agendar', () => {
  const src = readFileSync(join(aqui, 'componentes/ModalAgendar.vue'), 'utf8')

  it('manda a OS de cada linha, só entre as OS do orçamento', () => {
    expect(src).toMatch(/quantidade, os: \(l\.os \|\| \[\]\)\.filter\(\(o\) => ordens\.includes\(o\)\) \}\)/)
  })

  it('pede a OS de cada linha só com mais de uma OS, e mostra o resultado depois de emitir', () => {
    expect(src).toMatch(/v-if="ordensDoOrcamento\.length > 1 && linhasQueVao\.length"/)
    expect(src).toMatch(/<OsDaLinha v-model="l\.os" :ordens="ordensDoOrcamento"/)
    expect(src).toMatch(/<ResultadoNaOs :resultado="orcamentoEmitido\.os"/)
  })
})
