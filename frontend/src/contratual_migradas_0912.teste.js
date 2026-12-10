// @vitest-environment jsdom
/* ============================================================================
   As 4 telas do Contratual migradas do FPSL (09/12/2026): CTR_2.1, CTR_1.1,
   CTR_2.2, CTR_2.3.

   🔵 Dele: *"devem seguir o estilo do painel movizap"* e *"escrita já"*. O
   que se prova aqui: cada tela desenha a resposta REAL do FPSL (as formas
   foram medidas pela ponte em 09/12, só GET) e cada ação de escrita chama o
   caminho certo, com o corpo certo, por `api/fpsl.js`.

   🚨 Escrito ANTES (M17.1): contra os componentes provisórios, falha.
   ============================================================================ */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({
  respostas: {},
  pedidos: [],
  rota: { path: '/contratual/movimentacao', query: {}, meta: {} },
  empurrados: [],
  trocados: [],
}))

function responder(caminho) {
  const chaves = Object.keys(estado.respostas).sort((a, b) => b.length - a.length)
  const k = chaves.find((c) => caminho.startsWith(c))
  const r = k ? estado.respostas[k] : {}
  return Promise.resolve(typeof r === 'function' ? r(caminho) : JSON.parse(JSON.stringify(r)))
}

vi.mock('./api/fpsl.js', () => ({
  fpsl: {
    get: (c) => { estado.pedidos.push({ m: 'GET', c }); return responder(c) },
    post: (c, corpo) => { estado.pedidos.push({ m: 'POST', c, corpo }); return responder('POST ' + c) },
    put: (c, corpo) => { estado.pedidos.push({ m: 'PUT', c, corpo }); return responder('PUT ' + c) },
    del: (c) => { estado.pedidos.push({ m: 'DELETE', c }); return responder('DELETE ' + c) },
    enviar: (c, fd) => { estado.pedidos.push({ m: 'ENVIAR', c, fd }); return responder('ENVIAR ' + c) },
    baixar: (c, nome) => { estado.pedidos.push({ m: 'BAIXAR', c, nome }); return Promise.resolve() },
  },
}))

vi.mock('vue-router', () => ({
  useRoute: () => estado.rota,
  useRouter: () => ({ push: (x) => estado.empurrados.push(x), replace: (x) => estado.trocados.push(x) }),
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
}))

import ContratualResumo from './telas/contratual/ContratualResumo.vue'
import GestaoContratos from './telas/contratual/GestaoContratos.vue'
import Movimentacao from './telas/contratual/Movimentacao.vue'
import AuditoriaContratos from './telas/contratual/AuditoriaContratos.vue'

/* ── formas medidas no FPSL real (09/12, GET pela ponte) ─────────────── */
const RESUMO = {
  clientes: 731,
  termos: { total: 4599, assinados: 3056, sem_assinar: 1543, a_revisar: 796, sem_arquivo: 333,
    por_tipo: [{ tipo: 'ADITIVO', quantos: 1180 }, { tipo: 'RESCISAO', quantos: 878 }] },
  placas_no_papel: { de: 'contrato_placa', total: 6812, por_situacao: { ATIVA: 2763, RESCINDIDA: 3093 } },
  placas_na_carteira: { de: 'carteira_placa', total: 2138, por_situacao: { COBRAVEL: 1650, CALADA: 310 } },
  contratos_na_carteira: { de: 'carteira_contrato', total: 800, por_situacao: { ATIVO: 711, ENCERRADO: 89 } },
  eventos: 12132,
  lancamentos_carteira: 3613,
  auditoria: { rodada_em: '2026-10-14T19:27:55.716011+00:00', total: 2422, clientes_com_achado: 398,
    por_tipo: [{ tipo: 'CONTRATADA_NAO_INSTALADA', quantos: 1349 }] },
}
const MOVIMENTO = {
  por_mes: [{ mes: '2026-10', acao: 'RESCINDE', quantos: 7 }, { mes: '2026-10', acao: 'ENTRA', quantos: 3 },
    { mes: '2026-09', acao: 'ENTRA', quantos: 40 }],
  carteira_por_mes: [{ mes: '2026-10', acao: 'ENTRA', quantos: 5 }],
}
const CARTEIRA = {
  existe: true,
  linhas: [{ cnpj: '52048662000135', cliente: '2B SOLUCOES HIDRAULICAS LTDA', contrato: '8668', placa: 'RRP 2E41',
    placa_chave: 'RRP2E41', valor: '77,22', desde: '2026-07', parcela: 5, situacao: 'encerrada', reservado: true,
    reserva: 'rescindida no termo', sem_termo: false }],
  mostrando: 1, de: 2138,
  resumo: { existe: true, contratos: 800, contratos_ativos: 711, contratos_encerrados: 89, placas: 2138, cobraveis: 1650,
    caladas: 310, encerradas: 178, reservadas: 966, por_motivo: { 'fora da CTR': 255 }, soma_vigente: '141274,55',
    caladas_valor: '29541,54', caladas_desde: '2026-03' },
}
const CNPJ = '52048662000135'
const CLIENTES = {
  itens: [
    { cnpj: CNPJ, termos: 9, a_revisar: 1, ultima_assinatura: '2026-08-11', empresas: ['MOVISAT'], ativas: 1, aviso: 0,
      encerradas: 10, so_nao_assinado: 0, achados: 2, na_fila: 0, em_uso: 1, nome: '2B SOLUCOES HIDRAULICAS LTDA',
      fantasia: '2B SOLUCOES HIDRAULICAS', razao: '2B SOLUCOES HIDRAULICAS LTDA', email: '2b.solucoesh@gmail.com',
      telefone: '(66) 92006363', estado: 'A_REVISAR', aderencia: 'ADERENTE',
      acoes: [{ id: 'subir_termo', label: 'Subir termo', ativa: true }, { id: 'ficha', label: 'Ver ficha', ativa: true }] },
    { cnpj: '11222333000181', nome: 'ZETA LTDA', fantasia: 'ZETA', razao: 'ZETA LTDA', empresas: ['INSTITUTO'],
      ativas: 5, estado: 'EM_DIA', aderencia: 'ADERENTE', acoes: [] },
  ],
}
const FICHA_CLIENTE = {
  cnpj: CNPJ, nome: '2B SOLUCOES HIDRAULICAS LTDA', nome_fonte: 'carga',
  placas: [{ placa: 'SPE0A55', base: 'assinado', termo_vigente: '8668', situacao: 'ATIVA', aviso_ate: null, obs: null, chave: 'SPE0A55' }],
  sustentadas: ['SPE0A55'],
  termos: [{ id: 1, numero: '3185', tipo: 'CONTRATO', empresa: 'MOVISAT', assinado: true, assinado_em: '2023-12-01',
    harmonit_assinado: 'sim', arquivo: null, revisar: false, revisar_motivo: null, troca_registrada: null,
    eventos: [{ id: 1, acao: 'ENTRA', placa: 'SPD5H90' }] },
  { id: 7, numero: '3203', tipo: 'ADITIVO', empresa: 'MOVISAT', assinado: false, assinado_em: null, harmonit_assinado: 'sim',
    arquivo: null, revisar: true, revisar_motivo: 'placas diferentes', troca_registrada: null, eventos: [] }],
  a_revisar: [{ numero: '3203', motivo: 'placas diferentes entre o PDF e o Harmonit' }],
}
const CARTEIRA_CLIENTE = {
  existe: true, cnpj: CNPJ,
  contratos: [{ numero: '8668', situacao: 'ENCERRADO', dia_vencimento: 10, dias_distintos: 3, vigente_desde: '2026-11', sem_termo: false }],
  placas: [{ numero: '8668', placa: '(em branco)', placa_chave: '', valor: '77,22', desde: '2026-11', parcela: 9, situacao: 'cobrável', reserva: 'linha sem placa' }],
  movimento: [{ competencia: '2026-03', acao: 'entrada', placa: '', de: null, para: '77,22', motivo: null }],
  serie: [{ competencia: '2026-03', agendado: false, total: '154,44' }],
}
const FICHA_CONTRATO = {
  cnpj: CNPJ, numero: '8668',
  ficha: { pro_rata: false, pro_rata_base: 'dias_do_mes', aviso_previo_dias: null, forma_pagamento: null, dia_pagamento: null,
    observacao: null, atualizado_em: null, atualizado_por: null, gravada: false },
  medido: { dia_vencimento: 10, dias_distintos: 3, placas_cobraveis: 1, placas_sem_data_de_inicio: 1, aviso_previo_padrao: 90 },
  bases: { dias_do_mes: 'dias corridos do mes real' },
  em_uso: { pro_rata: true, pro_rata_base: true, aviso_previo_dias: false, forma_pagamento: false, dia_pagamento: false, observacao: false },
}
const ACHADOS = {
  rodada_em: '2026-10-14T19:27:55.716011+00:00',
  resumo: [{ tipo: 'CONTRATADA_NAO_INSTALADA', o_que_e: 'sustentada pelo contrato e ausente na WESO', quantos: 2 },
    { tipo: 'EM_USO_SEM_CONTRATO', o_que_e: 'em uso sem termo', quantos: 1 }],
  achados: [
    { tipo: 'CONTRATADA_NAO_INSTALADA', cnpj: '00240872622', placa: 'HJG5409', detalhe: 'não está na WESO' },
    { tipo: 'CONTRATADA_NAO_INSTALADA', cnpj: '00240872622', placa: 'JJU0768', detalhe: 'não está na WESO' },
    { tipo: 'EM_USO_SEM_CONTRATO', cnpj: '', placa: 'ABC1D23', detalhe: 'sem termo' },
  ],
}
const EXTRATO = {
  total: 2,
  itens: [
    { id: '5114ca7ed2fc', perfil: 'manutencao_upgrade', termo: null, quem: 'Erika', dia: '09/12/2026', hora: '12:44',
      criado_em: '2026-12-09T15:44:08.245288+00:00', os_criadas: 1, os_incompletas: 0, os_falharam: 0, etapa: 4,
      encerrado_em: '2026-12-09T15:44:36.685861+00:00', resultado: 'concluído' },
    { id: 'aa', perfil: 'rescisao', termo: '9001', quem: 'Karla', dia: '01/12/2026', hora: '09:00',
      criado_em: '2026-12-01T12:00:00+00:00', os_criadas: 3, resultado: 'concluído' },
  ],
}
const PERFIS = {
  aceitos: [{ id: 'contrato_novo', label: 'Contrato novo ou teste de tecnologia', acao: 'ENTRA' },
    { id: 'rescisao', label: 'Rescisão', acao: 'RESCINDE' }],
  recusados: [{ id: 'manutencao_local', motivo: 'não mexe no contrato' }],
}

beforeEach(() => {
  estado.pedidos = []
  estado.empurrados = []
  estado.trocados = []
  estado.rota = { path: '/contratual/movimentacao', query: {}, meta: {} }
  estado.respostas = {}
})

const gets = () => estado.pedidos.filter((p) => p.m === 'GET').map((p) => p.c)
const escritas = () => estado.pedidos.filter((p) => p.m !== 'GET')

function anexar(input, nome) {
  const f = new File(['%PDF-1.4'], nome, { type: 'application/pdf' })
  Object.defineProperty(input.element, 'files', { value: [f], configurable: true })
  return f
}

// ─────────────────────────────────────────────────────────────────────────
describe('CTR_2.1 — Resumo', () => {
  beforeEach(() => {
    estado.respostas = {
      'contratos/visao/resumo': RESUMO,
      'contratos/visao/movimentacao': MOVIMENTO,
      'contratos/carteira': CARTEIRA,
    }
  })

  it('desenha os números, as duas contagens de placa e a carteira da resposta real', async () => {
    const t = mount(ContratualResumo)
    await flushPromises()
    expect(gets()).toEqual(expect.arrayContaining(['contratos/visao/resumo', 'contratos/visao/movimentacao', 'contratos/carteira']))
    const txt = t.text()
    expect(txt).toContain('4599 termos · 731 clientes')
    expect(txt).toContain('Placas: o papel e a carteira')
    expect(txt).toContain('6812')            // no papel
    expect(txt).toContain('2138')            // na carteira — lado a lado, não somadas
    expect(txt).not.toContain('8950')
    expect(txt).toContain('2B SOLUCOES HIDRAULICAS LTDA')
    expect(txt).toContain('1 de 2138 na carteira.')
    expect(txt).toContain('out/2026')
    expect(t.find('.tela__cabecalho h1').text()).toBe('Resumo')
  })

  it('🚨 a tela não comenta o dado: sem a frase da rotina parada', async () => {
    const t = mount(ContratualResumo)
    await flushPromises()
    expect(t.text().toLowerCase()).not.toContain('rotina nao roda')
    expect(t.text().toLowerCase()).not.toContain('rotina não roda')
  })

  it('buscar na carteira manda a busca e a situação ao servidor', async () => {
    const t = mount(ContratualResumo)
    await flushPromises()
    estado.pedidos = []
    await t.find('input[placeholder="placa, contrato, cliente ou CNPJ"]').setValue('RRP')
    await t.find('form.filtros').trigger('submit')
    await flushPromises()
    expect(gets()).toContain('contratos/carteira?q=RRP')
  })
})

// ─────────────────────────────────────────────────────────────────────────
describe('CTR_2.3 — Auditoria de Contratos', () => {
  beforeEach(() => {
    estado.respostas = {
      'contratos/auditoria/achados': ACHADOS,
      'contratos/visao/auditoria-por-cliente': { linhas: [{ cnpj: '00240872622', cliente: 'FULANO DE TAL' }] },
      'contratos/auditoria/interruptor': { ativa: false, ultima_em: '2026-12-09T16:04:01+00:00', ultimo_resultado: 'desligada', sem_registro: false },
      'PUT contratos/auditoria/interruptor': { ativa: true },
      'POST contratos/auditoria/rodar-agora': { rodou: true, achados: 3, veiculos_weso: 1906, idade_h: 11.8 },
    }
  })

  it('uma linha por cliente, com o nome que a visão traz e o "Sem cliente"', async () => {
    const t = mount(AuditoriaContratos)
    await flushPromises()
    const linhas = t.findAll('tbody tr')
    expect(linhas).toHaveLength(2)
    expect(linhas[0].text()).toContain('FULANO DE TAL')
    expect(linhas[0].text()).toContain('2')
    expect(t.text()).toContain('Sem cliente')
    expect(t.text()).toContain('2 clientes com achado')
  })

  it('abrir a linha mostra os achados do cliente na gaveta', async () => {
    const t = mount(AuditoriaContratos)
    await flushPromises()
    await t.findAll('tbody tr')[0].trigger('click')
    expect(t.find('.gaveta').text()).toContain('HJG5409')
    expect(t.find('.gaveta').text()).toContain('JJU0768')
  })

  it('ligar a rotina grava pela ponte e mostra o que o servidor releu', async () => {
    const t = mount(AuditoriaContratos)
    await flushPromises()
    const sel = t.find('.rotina select')
    sel.element.value = 'true'
    await sel.trigger('change')
    await flushPromises()
    expect(escritas()).toEqual([{ m: 'PUT', c: 'contratos/auditoria/interruptor', corpo: { ativa: true } }])
    expect(t.text()).toContain('Rotina ligada.')
  })

  it('"Rodar agora" chama a rota e relê a auditoria', async () => {
    const t = mount(AuditoriaContratos)
    await flushPromises()
    estado.pedidos = []
    await t.findAll('.rotina button').find((b) => b.text().includes('Rodar agora')).trigger('click')
    await flushPromises()
    expect(escritas()[0]).toMatchObject({ m: 'POST', c: 'contratos/auditoria/rodar-agora' })
    expect(gets()).toContain('contratos/auditoria/achados?limite=2000')
    expect(t.text()).toContain('3 achado(s) sobre 1906 veículos da WESO (cache de 12h).')
  })
})

// ─────────────────────────────────────────────────────────────────────────
describe('CTR_2.2 — Movimentação', () => {
  const CONFERIDO = {
    numero: '9001', tipo: 'CONTRATO', cnpj: CNPJ, cliente_nome_sugerido: '2B SOLUCOES', avisos: ['confira a data'],
    base_de_comparacao: 'assinado', sustentadas: ['SPE0A55'],
    placas: [{ placa: 'SPE0A55', situacao: 'ATIVA', base: 'assinado', aviso_ate: null, obs: '' }],
    valores: { itens: [{ descricao: 'Rastreador', quantidade: '1', valor_unitario: '77,22' }], por_placa: {}, sem_valor: [] },
  }
  beforeEach(() => {
    estado.respostas = {
      'contratos/visao/extrato-operacoes': EXTRATO,
      'contratos/perfis': PERFIS,
      [`contratos/cliente/${CNPJ}/candidatos`]: { candidatos: [] },
      'ENVIAR contratos/conferir': CONFERIDO,
      'ENVIAR contratos/gravar': { modo: 'novo', gravado: { termo_id: 55, eventos_novos: [], nao_confirmados: [] },
        ficha: { sustentadas: ['SPE0A55'] }, a_revisar: false },
    }
  })

  it('o extrato vira a grade, e o filtro por quem enviou funciona', async () => {
    const t = mount(Movimentacao)
    await flushPromises()
    expect(t.findAll('tbody tr')).toHaveLength(2)
    expect(t.findAll('tbody tr')[0].text()).toContain('manutencao_upgrade')   // mais recentes primeiro
    await t.find('select[aria-label="Quem"]').setValue('Karla')
    expect(t.findAll('tbody tr')).toHaveLength(1)
    expect(t.text()).toContain('1 lotes')
  })

  it('vindo da Gestão (?subir=1&cnpj=), o assistente abre sozinho com o cliente', async () => {
    estado.rota = { path: '/contratual/movimentacao', query: { subir: '1', cnpj: CNPJ, nome: '2B' }, meta: {} }
    const t = mount(Movimentacao)
    await flushPromises()
    expect(t.find('.janela').exists()).toBe(true)
    expect(t.find('.janela').text()).toContain('2B · ' + CNPJ)
    expect(t.find('.janela').text()).toContain('manutencao_local')   // os recusados, com o motivo
    expect(estado.trocados).toHaveLength(1)                          // a URL é limpa
  })

  it('🚨 conferir manda o PDF (multipart) e desenha as placas — o mapa TAG existe', async () => {
    const t = mount(Movimentacao)
    await flushPromises()
    await t.find('button.subir').trigger('click')
    await flushPromises()
    const f = anexar(t.findAll('.janela input[type="file"]')[0], 'termo.pdf')
    await t.findAll('.janela button').find((b) => b.text().includes('Conferir')).trigger('click')
    await flushPromises()
    const env = escritas().find((p) => p.m === 'ENVIAR')
    expect(env.c).toBe('contratos/conferir?perfil=contrato_novo')
    expect(env.fd.get('arquivo')).toBe(f)
    const janela = t.find('.janela').text()
    expect(janela).toContain('2 · O termo')
    expect(janela).toContain('3 · O que o termo faz com cada placa')
    expect(janela).toContain('Ativa')
    expect(janela).toContain('vai entrar como termo novo')
    expect(janela).not.toContain('TAG is not defined')
  })

  it('gravar manda o PDF, o CNPJ confirmado e o perfil, e relê o extrato', async () => {
    const t = mount(Movimentacao)
    await flushPromises()
    await t.find('button.subir').trigger('click')
    await flushPromises()
    anexar(t.findAll('.janela input[type="file"]')[0], 'termo.pdf')
    await t.findAll('.janela button').find((b) => b.text().includes('Conferir')).trigger('click')
    await flushPromises()
    estado.pedidos = []
    await t.find('.janela button.gravar').trigger('click')
    await flushPromises()
    const env = escritas().find((p) => p.m === 'ENVIAR')
    expect(env.c).toBe('contratos/gravar?perfil=contrato_novo')
    expect(env.fd.get('cnpj')).toBe(CNPJ)
    expect(env.fd.get('arquivo')).toBeTruthy()
    expect(gets()).toContain('contratos/visao/extrato-operacoes')
    expect(t.find('.janela').text()).toContain('Gravado no termo 55.')
  })
})

// ─────────────────────────────────────────────────────────────────────────
describe('CTR_1.1 — Gestão de Contratos', () => {
  beforeEach(() => {
    estado.respostas = {
      'contratos/clientes': CLIENTES,
      [`contratos/cliente/${CNPJ}/carteira`]: CARTEIRA_CLIENTE,
      [`contratos/cliente/${CNPJ}/aderencia`]: { tem_cache: true, idade_h: 11.8, cache_velho: false, veiculos_weso: 1906,
        itens: [{ chave: 'SPE0A55', destino: 'em uso', falta_assinar: false }] },
      [`contratos/cliente/${CNPJ}`]: FICHA_CLIENTE,
      'contratos/carga/fila': { total: 0, itens: [] },
      'contratos/auditoria/achados': { rodada_em: 'x', achados: [{ tipo: 'T', cnpj: CNPJ, placa: 'SPE0A55', detalhe: 'd' }] },
      [`contratos/ficha/${CNPJ}/8668`]: FICHA_CONTRATO,
      [`PUT contratos/ficha/${CNPJ}/8668`]: { ...FICHA_CONTRATO, ficha: { ...FICHA_CONTRATO.ficha, aviso_previo_dias: 30, gravada: true, atualizado_em: '2026-12-09', atualizado_por: 'movizap:Iago' } },
      [`PUT contratos/cliente/${CNPJ}/nome`]: { nome: '2B NOVO NOME' },
      'POST contratos/termo/7/revisado': { numero: '3203' },
    }
  })

  async function abrir() {
    const t = mount(GestaoContratos)
    await flushPromises()
    await t.findAll('tbody tr').find((l) => l.text().includes('2B SOLUCOES')).trigger('click')
    await flushPromises()
    return t
  }

  it('a grade em ordem de nome fantasia, e o filtro de empresa é a regra do servidor', async () => {
    const t = mount(GestaoContratos)
    await flushPromises()
    const linhas = t.findAll('tbody tr')
    expect(linhas).toHaveLength(2)
    expect(linhas[0].text()).toContain('2B SOLUCOES HIDRAULICAS')
    expect(linhas[0].text()).toContain('52.048.662/0001-35')
    await t.find('select[aria-label="Empresa"]').setValue('INSTITUTO')
    expect(t.findAll('tbody tr')).toHaveLength(1)
    expect(t.find('tbody tr').text()).toContain('ZETA')
  })

  it('a ficha abre com placas, "Na WESO", termos e carteira', async () => {
    const t = await abrir()
    const g = t.find('.gaveta').text()
    expect(g).toContain('Placas · 1 sustentada(s)')
    expect(g).toContain('em uso')
    expect(g).toContain('Linha do tempo dos termos')
    expect(g).toContain('Harmonit diz “sim”')
    expect(g).toContain('8668')
    expect(g).toContain('"Na WESO" comparado com o cache de 12h atrás (1906 veículos).')
  })

  it('corrigir o nome grava pela ponte e a gaveta mostra o que o servidor releu', async () => {
    const t = await abrir()
    vi.spyOn(window, 'prompt').mockReturnValue('2B NOVO NOME')
    estado.pedidos = []
    await t.findAll('.gaveta__acoes button').find((b) => b.text().includes('Nome')).trigger('click')
    await flushPromises()
    expect(escritas()[0]).toEqual({ m: 'PUT', c: `contratos/cliente/${CNPJ}/nome`, corpo: { nome: '2B NOVO NOME' } })
    expect(t.find('.gaveta h2').text()).toBe('2B NOVO NOME')
  })

  it('marcar revisado manda a nota e relê a ficha', async () => {
    const t = await abrir()
    vi.spyOn(window, 'prompt').mockReturnValue('conferi o PDF')
    estado.pedidos = []
    await t.findAll('.gaveta button').find((b) => b.text() === 'Marcar revisado').trigger('click')
    await flushPromises()
    expect(escritas()[0]).toEqual({ m: 'POST', c: 'contratos/termo/7/revisado', corpo: { nota: 'conferi o PDF' } })
    expect(gets()).toContain(`contratos/cliente/${CNPJ}`)
    expect(t.find('.gaveta').text()).toContain('Termo 3203 marcado como revisado.')
  })

  it('a ficha contratual salva os campos e repinta com o que o servidor releu', async () => {
    const t = await abrir()
    await t.findAll('.gaveta button').find((b) => b.text().includes('Ficha')).trigger('click')
    await flushPromises()
    await t.find('.ficha-contrato input[type="number"][max="365"]').setValue('30')
    estado.pedidos = []
    await t.find('.ficha-contrato').trigger('submit')
    await flushPromises()
    const put = escritas()[0]
    expect(put.m).toBe('PUT')
    expect(put.c).toBe(`contratos/ficha/${CNPJ}/8668`)
    expect(put.corpo).toMatchObject({ pro_rata: false, pro_rata_base: 'dias_do_mes', aviso_previo_dias: '30' })
    expect(t.find('.ficha-contrato').text()).toContain('alterada em 2026-12-09 por movizap:Iago')
  })

  it('"Anexar assinado" leva à Movimentação com o cliente e o termo', async () => {
    const t = await abrir()
    await t.findAll('.gaveta button').find((b) => b.text() === 'Anexar assinado').trigger('click')
    expect(estado.empurrados[0]).toEqual({ path: '/contratual/movimentacao',
      query: { subir: '1', cnpj: CNPJ, nome: '2B SOLUCOES HIDRAULICAS LTDA', termo: '7', numero: '3203' } })
  })

  it('a aba Auditoria lê os achados do cliente ao abrir', async () => {
    const t = await abrir()
    await t.findAll('.aba').find((b) => b.text() === 'Auditoria').trigger('click')
    await flushPromises()
    expect(gets()).toContain('contratos/auditoria/achados?limite=2000')
    expect(t.find('.gaveta').text()).toContain('Termo 3203: placas diferentes')
  })

  it('exportar baixa o CSV do servidor no recorte aplicado', async () => {
    const t = mount(GestaoContratos)
    await flushPromises()
    await t.find('select[aria-label="Empresa"]').setValue('MOVISAT')
    await t.findAll('header button').find((b) => b.text().includes('Exportar')).trigger('click')
    await flushPromises()
    expect(estado.pedidos.find((p) => p.m === 'BAIXAR')).toEqual({ m: 'BAIXAR', c: 'contratos/clientes.csv?empresa=MOVISAT', nome: 'contratos.csv' })
  })
})
