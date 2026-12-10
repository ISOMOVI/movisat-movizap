// @vitest-environment jsdom
/* ============================================================================
   09/12/2026 — o grupo CADASTRO migrado do FPSL (CAD_3.1 a CAD_3.4) e o
   frontend da mescla.

   🔵 Dele: *"devem seguir o estilo do painel movizap"*, *"escrita já"* pela
   ponte; o aviso de origem *"no painel e dentro da ficha, deve informar isso
   como comentario de forma sutil"*; o botão "Preencher do que já se sabe"
   *"sai quando a mescla rodar"* (rodou em 09/12).

   🚨 As formas das respostas foram MEDIDAS no FPSL real em 09/12 (só GET) e
   estão copiadas aqui -- fixture inventada é como o verde mente.
   ============================================================================ */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({
  respostas: {},
  pedidos: [],
  clientes: {},
}))

function responder(caminho) {
  // ⚠️ O PREFIXO MAIS LONGO ganha: `cadastros/interno` não pode responder
  // por `cadastros/interno/acessos/...` (defeito do primeiro rascunho deste duplo).
  const chave = Object.keys(estado.respostas).find((k) => caminho === k)
    ?? Object.keys(estado.respostas).filter((k) => caminho.startsWith(k))
      .sort((a, b) => b.length - a.length)[0]
  if (chave === undefined) return Promise.reject(new Error('sem resposta para ' + caminho))
  const r = estado.respostas[chave]
  return Promise.resolve(typeof r === 'function' ? r(caminho) : r)
}

vi.mock('./api/fpsl.js', () => ({
  fpsl: {
    get: (c) => { estado.pedidos.push({ metodo: 'GET', c }); return responder(c) },
    post: (c, corpo) => { estado.pedidos.push({ metodo: 'POST', c, corpo }); return responder('POST ' + c) },
    put: (c, corpo) => { estado.pedidos.push({ metodo: 'PUT', c, corpo }); return responder('PUT ' + c) },
    del: (c) => { estado.pedidos.push({ metodo: 'DELETE', c }); return responder('DELETE ' + c) },
    baixar: () => Promise.resolve(),
  },
}))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (url) => {
      estado.pedidos.push({ metodo: 'GET', c: url })
      const r = Object.keys(estado.clientes).find((k) => url.startsWith(k))
      return Promise.resolve(r ? estado.clientes[r] : { itens: [], total: 0, paginas: 1, busca: { tipo: 'vazio' } })
    },
  },
  ErroDeApi: class ErroDeApi extends Error {},
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: {}, query: {}, params: {} }),
  useRouter: () => ({ push: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

import CadastroResumo from './telas/cadastro/CadastroResumo.vue'
import EmpresasPessoas from './telas/cadastro/EmpresasPessoas.vue'
import Parceiros from './telas/cadastro/Parceiros.vue'
import Interno from './telas/cadastro/Interno.vue'
import Clientes from './telas/Clientes.vue'

const STUBS = { global: { stubs: { RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } } } }

/* --------------------------------------------------- formas medidas (09/12) */
const RESUMO = {
  empresas: { total: 963, ativas: 963, com_harmonit: 912, por_fonte: { contrato: 51, harmonit: 912 }, sem_ficha: 0 },
  parceiros: { total: 0, ativos: 0 },
  interno: { total: 9, ativos: 8 },
}
function linhaEmpresa(i, extra = {}) {
  return {
    cnpj: String(30862769000100 + i), tipo_pessoa: 1, razao: ` Razão ${String(i).padStart(2, '0')}`,
    fantasia: `Fantasia ${String(i).padStart(2, '0')} `, cidade: 'Diamantina', uf: 'MG',
    email: `e${i}@x.com`, telefone: '(38) 35315420', fonte: 'harmonit', harmonit_id: 76800 + i,
    situacao: 'Ativo', ativo: true, atualizado_em: '2026-12-09T15:01:04.959106+00:00',
    criado_em: '2026-12-03T19:09:46.369310+00:00', tem_contrato: false, ...extra,
  }
}
const FICHA_CONTRATO = {
  cnpj: '13812883000186', tipo_pessoa: null, razao: 'AEROCIENTIFICA SERVICOS AEREOS ESPECIALIZADOS LTDA',
  fantasia: null, cep: null, endereco: null, numero: null, bairro: null, cidade: null, uf: null,
  email: null, telefone: null, fonte: 'contrato', harmonit_id: null, harmonit_sync_em: null,
  situacao: null, ativo: true, criado_em: '2026-12-03T19:09:46.369310+00:00',
  atualizado_em: '2026-12-03T19:09:46.369310+00:00', atualizado_por: 'semeadura_0312',
  no_contrato: { nome: 'AEROCIENTIFICA SERVICOS AEREOS ESPECIALIZADOS LTDA', nome_fonte: 'carga', em: '2026-10-14T12:32:00.885534+00:00' },
  no_harmonit: null,
}
const FICHA_HARMONIT = {
  cnpj: '35351648857', tipo_pessoa: 2, razao: ' GABRIELA RODRIGUES AMORIM ', fantasia: null,
  cep: '05572100', endereco: 'Rua Mário Ancona', numero: '79', bairro: 'Parque Ipê',
  cidade: 'São Paulo', uf: 'SP', email: 'consultoriagilauto@gmail.com', telefone: '(11) 23725360',
  fonte: 'harmonit', harmonit_id: 188807, situacao: 'Ativo', ativo: true,
  atualizado_em: '2026-12-09T15:01:04.959106+00:00', atualizado_por: 'rotina-cadastro',
  no_contrato: { nome: 'GABRIELA RODRIGUES AMORIM', nome_fonte: 'carga', em: '2026-10-14T12:32:00.885534+00:00' },
  no_harmonit: { id: 188807, nome: ' GABRIELA RODRIGUES AMORIM ', fantasia: null, situacao: 'Ativo', cidade: 'São Paulo', uf: 'SP' },
}
const INTERNO = {
  pessoas: Array.from({ length: 9 }, (_, i) => ({
    id: i + 1, login: i ? `u${i}` : 'admin', email: i ? `u${i}@movisat.com.br` : 'iago@movisat.com.br',
    ativo: i !== 8, owner: !i, permissoes: i ? [{ nome: 'Contratos' }] : [],
    movizap: i < 2 ? { id: 121 + i, login: i ? 'u1' : 'owner', nome: i ? 'Karla' : 'Iago', email: i ? 'u1@movisat.com.br' : 'iago@movisat.com.br',
      ativo: true, owner: !i, estado: 'disponivel', ramal: '3404', times: i ? ['Suporte'] : [], jornada_faixas: 5, jornada_dias: [1, 2, 3, 4, 5] } : null,
  })),
  so_no_movizap: Array.from({ length: 3 }, (_, i) => ({
    id: 61491 + i, login: `mz${i}`, nome: `Fabio ${i}`, email: `fabio${i}@movisat.com.br`, ativo: false,
    owner: false, estado: 'offline', ramal: null, times: ['Comercial'], jornada_faixas: 5, jornada_dias: [1, 2, 3, 4, 5],
  })),
  setores: { 'u1@movisat.com.br': 'Suporte' },
}

beforeEach(() => {
  estado.respostas = {}
  estado.pedidos = []
  estado.clientes = {}
  vi.stubGlobal('confirm', () => true)
})

const enviados = (metodo, prefixo) => estado.pedidos.filter((p) => p.metodo === metodo && p.c.startsWith(prefixo))

/* ======================================================================= */
describe('CAD_3.1 — Resumo', () => {
  it('três cartões, cada um com o número e o link da tela dele', async () => {
    estado.respostas['cadastros/resumo'] = RESUMO
    const t = mount(CadastroResumo, STUBS)
    await flushPromises()
    const cartoes = t.findAll('.cadres__cartao')
    expect(cartoes).toHaveLength(3)
    expect(cartoes[0].text()).toContain('963')
    expect(cartoes[0].text()).toContain('963 ativas')
    expect(cartoes[2].text()).toContain('8 ativos')
    expect(cartoes.map((c) => c.attributes('href'))).toEqual(['/cadastro/empresas', '/cadastro/parceiros', '/cadastro/interno'])
  })

  it('erro da ponte aparece, sem cartão inventado', async () => {
    const t = mount(CadastroResumo, STUBS)
    await flushPromises()
    expect(t.find('.aviso--erro').exists()).toBe(true)
    expect(t.findAll('.cadres__cartao')).toHaveLength(0)
  })
})

/* ======================================================================= */
async function montarEmpresas(linhas, extra = {}) {
  estado.respostas['cadastros/empresas?todos=1'] = { total: linhas.length, mostrando: linhas.length, fora_do_teto: 0, teto: 5000, linhas }
  estado.respostas['cadastros/interruptor'] = { ligada: false, muda_quem_tem: 'config' }
  Object.assign(estado.respostas, extra)
  const t = mount(EmpresasPessoas, { ...STUBS, attachTo: document.body })
  await flushPromises()
  return t
}

describe('CAD_3.2 — Empresas e Pessoas', () => {
  it('nasce em 10 por página, com o total e o documento formatado', async () => {
    const t = await montarEmpresas(Array.from({ length: 23 }, (_, i) => linhaEmpresa(i)))
    expect(t.findAll('tbody tr')).toHaveLength(10)
    expect(t.text()).toContain('23 cadastros')
    expect(t.text()).toContain('30.862.769/0001-00')
  })

  it('a busca acha pelo documento sem pontuação e ignora acento', async () => {
    const t = await montarEmpresas([linhaEmpresa(1), linhaEmpresa(2, { razao: 'São Ãngelo', fantasia: null })])
    await t.find('input[type="search"]').setValue('sao angelo')
    await new Promise((r) => setTimeout(r, 200))
    expect(t.findAll('tbody tr')).toHaveLength(1)
    await t.find('input[type="search"]').setValue('30862769000101')
    await new Promise((r) => setTimeout(r, 200))
    expect(t.findAll('tbody tr')).toHaveLength(1)
    expect(t.find('tbody tr').text()).toContain('Fantasia 01')
  })

  it('🚨 o botão "Preencher do que já se sabe" NÃO existe (a mescla rodou)', async () => {
    const t = await montarEmpresas([linhaEmpresa(1)])
    expect(t.text()).not.toMatch(/preencher do que/i)
  })

  it('ficha de origem CONTRATO: o aviso sutil de origem aparece', async () => {
    const t = await montarEmpresas([linhaEmpresa(1, { cnpj: '13812883000186', fonte: 'contrato', harmonit_id: null })],
      { 'cadastros/empresas/13812883000186': FICHA_CONTRATO })
    await t.find('tbody tr button').trigger('click')
    await flushPromises()
    const nota = t.find('.cademp__origem')
    expect(nota.exists()).toBe(true)
    expect(nota.text().toLowerCase()).toContain('contrato')
    t.unmount()
  })

  it('ficha do Harmonit: sem aviso de origem; Salvar grava os 10 campos no FPSL', async () => {
    const t = await montarEmpresas([linhaEmpresa(1, { cnpj: '35351648857' })], {
      'cadastros/empresas/35351648857': FICHA_HARMONIT,
      'cadastros/empresas/35351648857/envios': { envios: [] },
      'POST cadastros/empresas': { ...FICHA_HARMONIT, email: 'novo@x.com' },
    })
    await t.find('tbody tr button').trigger('click')
    await flushPromises()
    expect(t.find('.cademp__origem').exists()).toBe(false)
    await t.find('#cademp_email').setValue('novo@x.com')
    await t.find('.cademp__salvar').trigger('click')
    await flushPromises()
    const [p] = enviados('POST', 'cadastros/empresas')
    expect(p.corpo.cnpj).toBe('35351648857')
    expect(p.corpo.email).toBe('novo@x.com')
    expect(Object.keys(p.corpo).sort()).toEqual(['bairro', 'cep', 'cidade', 'cnpj', 'email', 'endereco', 'fantasia', 'numero', 'razao', 'telefone', 'uf'])
    t.unmount()
  })

  it('interruptor desligado: o envio ao Harmonit fica desabilitado', async () => {
    const t = await montarEmpresas([linhaEmpresa(1, { cnpj: '35351648857' })], {
      'cadastros/empresas/35351648857': FICHA_HARMONIT,
      'cadastros/empresas/35351648857/envios': { envios: [] },
    })
    await t.find('tbody tr button').trigger('click')
    await flushPromises()
    await t.findAll('.cademp__aba').find((a) => a.text() === 'Vínculos').trigger('click')
    const b = t.find('.cademp__enviar')
    expect(b.text()).toContain('Atualizar no Harmonit')
    expect(b.attributes('disabled')).toBeDefined()
    t.unmount()
  })

  it('a aba Contatos lê o cadastro do MoviZap pelo documento (N fichas -> todas)', async () => {
    estado.clientes['/api/clientes?'] = { itens: [{ id: 951 }, { id: 952 }], total: 2, paginas: 1, busca: { tipo: 'documento' } }
    estado.clientes['/api/clientes/951'] = { id: 951, nome: 'HORSE SANASA', origem: 'harmonit', contatos: [{ id: 1, nome: 'Ana', relacao: 'financeiro', telefones: [{ id: 9, e164: '+5519999990000', principal: true }] }] }
    estado.clientes['/api/clientes/952'] = { id: 952, nome: 'HORSE UNICAMP', origem: 'harmonit', contatos: [{ id: 2, nome: 'Beto', relacao: 'contato', telefones: [] }] }
    const t = await montarEmpresas([linhaEmpresa(1, { cnpj: '35351648857' })], {
      'cadastros/empresas/35351648857': FICHA_HARMONIT,
      'cadastros/empresas/35351648857/envios': { envios: [] },
    })
    await t.find('tbody tr button').trigger('click')
    await flushPromises()
    await t.findAll('.cademp__aba').find((a) => a.text() === 'Contatos').trigger('click')
    await flushPromises()
    expect(estado.pedidos.some((p) => p.c.startsWith('/api/clientes?') && p.c.includes('35351648857'))).toBe(true)
    expect(t.text()).toContain('Ana')
    expect(t.text()).toContain('Beto')
    expect(t.text()).toContain('(19) 99999-0000')
    t.unmount()
  })

  it('atualizar o espelho é POST na ponte e mostra a conta', async () => {
    const t = await montarEmpresas([linhaEmpresa(1)], {
      'POST cadastros/espelho/atualizar': { antes: 960, depois: 962, contador_do_erp: 962 },
    })
    await t.find('.cademp__espelho').trigger('click')
    await flushPromises()
    expect(enviados('POST', 'cadastros/espelho/atualizar')).toHaveLength(1)
    expect(t.text()).toContain('960 → 962')
    t.unmount()
  })
})

/* ======================================================================= */
describe('CAD_3.3 — Parceiros', () => {
  it('lista vazia diz "Nenhum resultado"; novo parceiro grava pela ponte', async () => {
    estado.respostas['cadastros/parceiros'] = { total: 0, mostrando: 0, fora_do_teto: 0, teto: 5000, linhas: [] }
    estado.respostas['POST cadastros/parceiros'] = { id: 7 }
    const t = mount(Parceiros, { ...STUBS, attachTo: document.body })
    await flushPromises()
    expect(t.text()).toContain('Nenhum resultado')
    await t.find('.cadpar__novo').trigger('click')
    await t.find('#cadpar_razao').setValue('Oficina X')
    await t.find('#cadpar_cnpj').setValue('12.345.678/0001-90')
    await t.find('.cadpar__salvar').trigger('click')
    await flushPromises()
    const [p] = enviados('POST', 'cadastros/parceiros')
    expect(p.corpo).toMatchObject({ razao: 'Oficina X', cnpj: '12345678000190', tipo: 'fornecedor', ativo: true })
    expect(p.corpo.id).toBeUndefined()
    t.unmount()
  })
})

/* ======================================================================= */
describe('CAD_3.4 — Interno', () => {
  async function montarInterno() {
    estado.respostas['cadastros/interno'] = INTERNO
    estado.respostas['cadastros/interno/ficha?email='] = (c) => ({ email: decodeURIComponent(c.split('=')[1]), setor: 'Suporte' })
    estado.respostas['cadastros/interno/acessos/'] = { ligada: true, dias: [{ dia: '2026-12-09', entrada: '07:45', saida: '13:04', logins: 2, ip: null }], microsip: null, motivo: null }
    estado.respostas['POST cadastros/interno/ficha'] = { ok: true }
    const t = mount(Interno, { ...STUBS, attachTo: document.body })
    await flushPromises()
    return t
  }

  it('junta as contas do FPSL e as que só existem no MoviZap (9 + 3)', async () => {
    const t = await montarInterno()
    expect(t.text()).toContain('12 pessoas')
    expect(t.text()).toContain('Suporte')
    t.unmount()
  })

  it('a ficha lê e grava o setor pela ponte; o log de entradas pede 30 dias', async () => {
    const t = await montarInterno()
    const linha = t.findAll('tbody tr').find((l) => l.text().includes('Karla'))
    await linha.find('button').trigger('click')
    await flushPromises()
    expect(estado.pedidos.some((p) => p.c === 'cadastros/interno/ficha?email=u1%40movisat.com.br')).toBe(true)
    await t.find('#cadint_setor').setValue('Financeiro')
    await t.find('.cadint__salvar').trigger('click')
    await flushPromises()
    const [p] = enviados('POST', 'cadastros/interno/ficha')
    expect(p.corpo).toMatchObject({ email: 'u1@movisat.com.br', nome: 'Karla', setor: 'Financeiro' })
    await t.findAll('.cadint__aba').find((a) => a.text() === 'Acessos').trigger('click')
    await t.find('.cadint__logs').trigger('click')
    await flushPromises()
    expect(estado.pedidos.some((p) => p.c === 'cadastros/interno/acessos/122?dias=30')).toBe(true)
    expect(t.text()).toContain('07:45')
    t.unmount()
  })
})

/* ======================================================================= */
describe('CAD_1.1 — a ficha do cliente avisa a origem FPSL, de forma sutil', () => {
  it('origem fpsl: a nota aparece; origem harmonit: não', async () => {
    estado.clientes['/api/clientes?'] = { itens: [{ id: 1, nome: 'AERO', documento: '13812883000186', ativo: true, origem: 'fpsl', telefones: 0 },
                                                   { id: 2, nome: 'GABRIELA', documento: '35351648857', ativo: true, origem: 'harmonit', telefones: 1 }],
                                          total: 2, paginas: 1, busca: { tipo: 'vazio' } }
    estado.clientes['/api/clientes/1'] = { id: 1, nome: 'AERO', documento: '13812883000186', origem: 'fpsl', contatos: [] }
    estado.clientes['/api/clientes/2'] = { id: 2, nome: 'GABRIELA', documento: '35351648857', origem: 'harmonit', contatos: [] }
    const t = mount(Clientes, STUBS)
    await flushPromises()
    await t.findAll('tbody tr')[0].find('button').trigger('click')
    await flushPromises()
    expect(t.find('.cli__origem').exists()).toBe(true)
    await t.findAll('tbody tr')[1].find('button').trigger('click')
    await flushPromises()
    expect(t.find('.cli__origem').exists()).toBe(false)
  })
})
