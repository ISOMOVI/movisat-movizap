// @vitest-environment jsdom
/* ============================================================================
   Pendências do inventário do cliente em DOIS grupos (15/12/2026, noite).

   🔵 Proposta que ele mandou seguir: as pendências que são LIMITE DO
   CRUZAMENTO (identificador que não é placa, cliente sem placa nos termos)
   ficam separadas das DIVERGÊNCIAS reais. Nada some; só deixa de misturar.

   🚨 Escrito ANTES (M17.1): contra a tela anterior (uma lista só, cabeçalho
   "Pendências · 3"), falha.
   ============================================================================ */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ inventario: null, gets: [] }))
const CNPJ = '52048662000135'

vi.mock('./api/fpsl.js', () => ({
  fpsl: {
    get: (c) => {
      if (c.startsWith('contratos/clientes')) {
        return Promise.resolve({ itens: [{ cnpj: CNPJ, termos: 9, a_revisar: 0, empresas: ['MOVISAT'], ativas: 1, aviso: 0,
          encerradas: 0, so_nao_assinado: 0, achados: 0, na_fila: 0, em_uso: 1, nome: '2B SOLUCOES HIDRAULICAS LTDA',
          fantasia: '2B SOLUCOES HIDRAULICAS', razao: '2B SOLUCOES HIDRAULICAS LTDA', estado: 'EM_DIA', aderencia: 'ADERENTE', acoes: [] }] })
      }
      if (c.includes('/carteira')) return Promise.resolve({ existe: false, cnpj: CNPJ, contratos: [], placas: [], movimento: [], serie: [] })
      if (c.includes('/aderencia')) return Promise.resolve({ tem_cache: true, idade_h: 1, cache_velho: false, veiculos_weso: 1, itens: [] })
      if (c.startsWith('contratos/carga/fila')) return Promise.resolve({ total: 0, itens: [] })
      if (c.startsWith('contratos/auditoria/achados')) return Promise.resolve({ rodada_em: 'x', achados: [] })
      if (c.startsWith('contratos/cliente/')) {
        return Promise.resolve({ cnpj: CNPJ, nome: '2B SOLUCOES HIDRAULICAS LTDA', nome_fonte: 'carga', placas: [], sustentadas: [], termos: [], a_revisar: [] })
      }
      return Promise.resolve({})
    },
    post: () => Promise.resolve({}), put: () => Promise.resolve({}), del: () => Promise.resolve({}),
    enviar: () => Promise.resolve({}), baixar: () => Promise.resolve(),
  },
}))
vi.mock('./api/fpslInterno.js', () => ({
  interno: { get: (rota) => { estado.gets.push(rota); return Promise.resolve(JSON.parse(JSON.stringify(estado.inventario))) } },
}))
vi.mock('./estado/sessao.js', async () => {
  const { ref } = await import('vue')
  return { codigosPermitidos: ref(new Set(['CTR_1.1', 'OPE_1.1'])), sessao: { telas: [] } }
})
vi.mock('vue-router', () => ({
  useRoute: () => ({ path: '/contratual/gestao', query: {}, meta: {} }),
  useRouter: () => ({ push: () => {}, replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
}))

import GestaoContratos from './telas/contratual/GestaoContratos.vue'

const DIV1 = { id: 1, termo: -8711, seq: 3, motivo: 'ZZZ9Z99: cobrando na Planilha Lei (termo 8711, R$ 79,9) e NÃO está na WESO', tipo: 'divergencia' }
const DIV2 = { id: 2, termo: -8711, seq: 4, motivo: 'BBB2B22: está na WESO e sem cobrança na Planilha Lei', tipo: 'divergencia' }
const LIM1 = { id: 3, termo: -1052048662, seq: 1, motivo: '9BWAG45U0LT045693: está na WESO e não aparece nos termos', tipo: 'limite_do_cruzamento' }

function inventarioCom(pendencias) {
  return { cliente: { chave: CNPJ, doc: CNPJ, razao: '2B' }, veiculos: [], ativos: 0, mensal_cent: 0, pendencias }
}

async function abrirInventario() {
  const t = mount(GestaoContratos)
  await flushPromises()
  await t.findAll('tbody tr').find((l) => l.text().includes('2B SOLUCOES')).trigger('click')
  await flushPromises()
  await t.findAll('button.aba').find((b) => b.text() === 'Inventário').trigger('click')
  await flushPromises()
  return t
}

const grupos = (t) => t.findAll('section[data-pendencia]').map((s) => ({
  tipo: s.attributes('data-pendencia'),
  titulo: s.find('.cartao__cabecalho').text(),
  linhas: s.findAll('tbody tr').map((l) => l.text()),
}))

describe('aba Inventário do cliente — pendências por tipo', () => {
  beforeEach(() => { estado.gets = []; estado.inventario = inventarioCom([DIV1, LIM1, DIV2]) })

  it('as duas listas ficam separadas, cada uma com a sua contagem, e nenhuma pendência some', async () => {
    const t = await abrirInventario()
    expect(estado.gets).toEqual(['cliente/' + CNPJ + '/inventario'])
    const g = grupos(t)
    expect(g.map((x) => [x.tipo, x.titulo])).toEqual([
      ['divergencia', 'Pendências · 2'],
      ['limite_do_cruzamento', 'Limite do cruzamento · 1'],
    ])
    expect(g[0].linhas.join(' | ')).toContain('ZZZ9Z99')
    expect(g[0].linhas.join(' | ')).toContain('BBB2B22')
    expect(g[0].linhas.join(' | ')).not.toContain('9BWAG45U0LT045693')
    expect(g[1].linhas).toHaveLength(1)
    expect(g[1].linhas[0]).toContain('9BWAG45U0LT045693')
    expect(g[0].linhas.length + g[1].linhas.length).toBe(3)
  })

  it('grupo vazio não desenha: só divergência, só um cartão', async () => {
    estado.inventario = inventarioCom([DIV1])
    const g = grupos(await abrirInventario())
    expect(g.map((x) => x.titulo)).toEqual(['Pendências · 1'])
  })

  it('só limite do cruzamento: o cartão de pendências não aparece vazio', async () => {
    estado.inventario = inventarioCom([LIM1])
    const g = grupos(await abrirInventario())
    expect(g.map((x) => x.titulo)).toEqual(['Limite do cruzamento · 1'])
  })

  it('pendência sem tipo (servidor antigo) ou de tipo desconhecido fica nas pendências, nunca de fora', async () => {
    estado.inventario = inventarioCom([{ id: 9, termo: 8970, seq: 1, motivo: 'item sem veiculo escolhido' }, { ...DIV2, tipo: 'outro' }])
    const g = grupos(await abrirInventario())
    expect(g.map((x) => x.titulo)).toEqual(['Pendências · 2'])
  })

  it('sem pendência nenhuma, nenhum cartão de pendência', async () => {
    estado.inventario = inventarioCom([])
    expect(grupos(await abrirInventario())).toEqual([])
  })
})
