/**
 * @vitest-environment jsdom
 *
 * 🆕 17/12 — auditoria do Financeiro, com os números MEDIDOS na tela naquele dia.
 *
 * (1) Franck: 10 pedidos (R$ 2.126,40, 24 OS), 5 aprovados (R$ 680,00, 8 OS). Só
 *     o aprovado segue para a Movimentação, então o card tem as 8 OS. A tela
 *     comparava R$ 2.126,40 com os R$ 680,00 do card e dizia "pedido difere do
 *     ERP" -- e o aprovado batia centavo a centavo.
 * (2) Bruno: sem cadastro no Harmonit, pedido aprovado de R$ 54,70 (ERP R$ 94,70).
 *     O card "não cadastrados no Harmonit" dizia "não há a quem pagar" e "—".
 * (3) Publicado um build, a tela pedida dava 404 e o clique não fazia nada.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ quadro: null, porTecnico: null }))

vi.mock('./api/cliente.js', () => {
  class ErroDeApi extends Error {}
  return {
    api: {
      get: (url) => {
        if (String(url).includes('pagamento-tecnicos/por-tecnico')) return Promise.resolve(estado.porTecnico)
        return Promise.resolve(estado.quadro)
      },
      post: () => Promise.resolve({ ok: true }),
      put: () => Promise.resolve({}),
      del: () => Promise.resolve({}),
    },
    definirToken: () => {},
    temToken: () => true,
    quandoPerderSessao: () => {},
    relatarErroDeBotao: () => {},
    ErroDeApi,
  }
})
vi.mock('./estado/sessao.js', () => ({
  sessao: { nome: 'Iago', owner: true, telas: [] },
  codigosPermitidos: { value: new Set() },
  sair: () => {},
}))
vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: { codigo: 'PNL_1.6', aba: 'PNL_1.6' }, query: {}, params: {} }),
  useRouter: () => ({ push: () => {}, replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

import PainelServicoDosTecnicos from './telas/PainelServicoDosTecnicos.vue'

import { ehFalhaDeCarregarTela, recarregarNaTela } from './router/recarga.js'

function artefato(id, os, pagamento, km = 0, extra = {}) {
  return { id, numero_os: os, orcamento_numero: null, termo: null,
           data_os: '10/12/2026 10:00:00', valor_pagamento: pagamento, valor_km: km,
           semaforo: 'verde', ciente_em: null, justificativa: null,
           cliente: 'Zz Pastelaria Velasco', cliente_id: 33365,
           tipo_nome: 'Instalação', status_str: 'Serviço Realizado',
           datascope_form_state: null, comprovante_arquivo: null,
           valor_do_comprovante: null, comprovante_dispensa: null, ...extra }
}
const OS_APROVADAS = [17177, 17179, 17180, 17219, 17220, 17218, 17217, 17241]
const VALORES = [80, 80, 80, 85, 85, 100, 100, 70]           /* soma R$ 680,00 */

function pedido(id, os, centavos, estado, erp = centavos, tecnico = 'Franck | Campinas - SP') {
  return { id, tecnico, os, estado, valor_centavos: centavos, valor: '', erp_centavos: erp }
}
function porTecnico() {
  const aprovados = [pedido(9438, [17177, 17179, 17180], 24000, 'aprovado'),
                     pedido(9711, [17219, 17220], 17000, 'aprovado'),
                     pedido(9974, [17218], 10000, 'aprovado'),
                     pedido(10443, [17217], 10000, 'aprovado'),
                     pedido(10444, [17241], 7000, 'aprovado')]
  const abertos = [pedido(8068, [17155, 17156, 17157, 17158, 17159], 49700, 'aberto')]
  const bruno = pedido(10445, [17239], 5470, 'aprovado', 9470, 'Bruno de Góis | Barueri - SP')
  const por_os = {}
  for (const p of [...aprovados, ...abertos, bruno]) for (const n of p.os) (por_os[String(n)] ||= []).push(p)
  return { dia_de_pagamento: '18/12', por_os,
           tecnicos: { 14262: { pedido: 'R$ 2.126,40', pedido_centavos: 212640,
                                aprovado: 'R$ 680,00', aprovado_centavos: 68000,
                                os_pedidas: [...OS_APROVADAS, 17155, 17156, 17157, 17158, 17159],
                                para_resolver: 0, dia_de_pagamento: '18/12' } } }
}
function quadro() {
  return {
    painel: 'financeiro', aba: 'PNL_1.6', titulo: 'Serviço dos técnicos',
    abas: [{ codigo_tela: 'PNL_1.6', titulo: 'Serviço dos técnicos' }],
    colunas: [
      { chave: 'movimentacao', titulo: 'Movimentação', total: 9,
        cards: [{ tecnico_id: 14262, tecnico_nome: 'Franck', lote_id: null, pode_preparar: true,
                  artefatos: OS_APROVADAS.map((os, i) => artefato(100 + i, os, VALORES[i])) },
                { tecnico_id: null, tecnico_nome: 'não cadastrados no Harmonit', lote_id: null,
                  pode_preparar: false,
                  artefatos: [artefato(300, 17239, 40, 54.7,
                                       { tecnico_provisorio: 'Bruno de Góis | Barueri - SP' })] }] },
      { chave: 'preparacao', titulo: 'Preparação', total: 0, cards: [] },
      { chave: 'validacao', titulo: 'Validação', total: 0, cards: [] },
      { chave: 'procfy', titulo: 'Procfy', total: 0, cards: [] },
      { chave: 'enviado', titulo: 'Pagamento enviado', total: 0, cards: [] },
    ],
  }
}
async function abrir(por = porTecnico()) {
  estado.quadro = quadro()
  estado.porTecnico = por
  const tela = mount(PainelServicoDosTecnicos, { attachTo: document.body })
  await flushPromises(); await flushPromises()
  const col = tela.findAll('.coluna').find((c) => c.attributes('aria-label') === 'Movimentação')
  return col.findAll('.card')
}

beforeEach(() => { document.body.innerHTML = '' })

describe('1. o card compara o pedido das OS QUE ELE TEM', () => {
  it('Franck: pedido R$ 680,00 x ERP R$ 680,00, sem selo de diferença', async () => {
    const [franck] = await abrir()
    const caixas = franck.findAll('.card__valor')
    expect(caixas[0].text()).toContain('680,00')
    expect(caixas[1].text()).toContain('680,00')
    expect(caixas[1].text()).not.toContain('2.126,40')
    expect(franck.find('.card__valor--difere').exists()).toBe(false)
    expect(franck.text()).not.toContain('pedido difere do ERP')
    expect(franck.text()).toContain('8 de 8 OS pedidas')
  })

  it('pedido que difere de verdade continua acusado', async () => {
    const por = porTecnico()
    por.por_os['17241'][0].erp_centavos = 9000          /* pediu 70,00; ERP 90,00 */
    const [franck] = await abrir(por)
    expect(franck.find('.card__valor--difere').exists()).toBe(true)
    expect(franck.text()).toContain('pedido difere do ERP')
  })

  it('servidor sem o índice por OS: vale a conta antiga, pelo técnico', async () => {
    const por = porTecnico()
    delete por.por_os
    const [franck] = await abrir(por)
    expect(franck.findAll('.card__valor')[1].text()).toContain('R$ 2.126,40')
  })
})

describe('2. o card sem técnico do Harmonit acha o pedido pela OS', () => {
  it('Bruno: mostra o pedido, quem pediu e a diferença verdadeira', async () => {
    const [, semTecnico] = await abrir()
    expect(semTecnico.findAll('.card__valor')[1].text()).toContain('54,70')
    expect(semTecnico.text()).toContain('1 de 1 OS pedidas')
    expect(semTecnico.text()).toContain('pedido difere do ERP')
    expect(semTecnico.text()).toContain('Técnico do pedido sem cadastro no Harmonit: Bruno de Góis | Barueri - SP')
    expect(semTecnico.text()).not.toContain('não há a quem pagar')
  })

  it('sem pedido nenhum, a frase de antes continua', async () => {
    const por = porTecnico()
    delete por.por_os['17239']
    const [, semTecnico] = await abrir(por)
    expect(semTecnico.text()).toContain('não há a quem pagar')
    expect(semTecnico.findAll('.card__valor')[1].text()).toContain('—')
  })
})

describe('3. tela que não carrega depois de uma publicação', () => {
  const guarda = () => { const m = {}; return { getItem: (k) => m[k] ?? null, setItem: (k, v) => { m[k] = v } } }

  it('reconhece a falha de carregar o arquivo da tela, e só ela', () => {
    expect(ehFalhaDeCarregarTela(new TypeError('Failed to fetch dynamically imported module: https://x/assets/Gastos-BMUMqxfH.js'))).toBe(true)
    expect(ehFalhaDeCarregarTela(new Error('Unable to preload CSS for /assets/Gastos-B6.css'))).toBe(true)
    expect(ehFalhaDeCarregarTela(new Error('Cannot read properties of undefined'))).toBe(false)
    expect(ehFalhaDeCarregarTela(null)).toBe(false)
  })

  it('recarrega na tela pedida, e não entra em laço', () => {
    const g = guarda(); const idas = []
    expect(recarregarNaTela('/financeiro/gastos', 1000, g, (d) => idas.push(d))).toBe(true)
    expect(recarregarNaTela('/financeiro/gastos', 5000, g, (d) => idas.push(d))).toBe(false)   /* 4 s depois: não repete */
    expect(recarregarNaTela('/financeiro/conferencia', 6000, g, (d) => idas.push(d))).toBe(true) /* outra tela: recarrega */
    expect(recarregarNaTela('/financeiro/conferencia', 40000, g, (d) => idas.push(d))).toBe(true) /* 34 s depois: de novo */
    expect(idas).toEqual(['/financeiro/gastos', '/financeiro/conferencia', '/financeiro/conferencia'])
  })
})
