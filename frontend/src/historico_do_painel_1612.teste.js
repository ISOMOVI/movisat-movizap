/*
 * @vitest-environment jsdom
 *
 * HISTÓRICO DE ALTERAÇÕES NAS DUAS ABAS DO FINANCEIRO (16/12/2026).
 * 🔵 Dele: *"nas abas financeiro, em ambas, botão para ver o histórico de logs de alteração,
 * botão sutil, pode ser um ícone"*.
 *
 * O que se prova: o botão é só ícone, com o nome no `aria-label` e no `title`; abre o diálogo e lê
 * a rota da ABA; cada linha diz quando, quem e o que mudou; o que o servidor diz que fica de fora
 * aparece escrito; erro do servidor vira aviso; e as DUAS telas (e só as duas abas) o hospedam.
 */
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ resposta: null, gets: [], Erro: class ErroDeApi extends Error {} }))
vi.mock('./api/cliente.js', () => ({
  api: { get: vi.fn(async (rota) => { estado.gets.push(rota); if (estado.resposta instanceof Error) throw estado.resposta; return estado.resposta }) },
  ErroDeApi: estado.Erro,
}))

import HistoricoDoPainel from './componentes/HistoricoDoPainel.vue'

const RESPOSTA = {
  aba: 'PNL_1.6', titulo: 'Serviço dos técnicos', limite: 200, tem_mais: true,
  fora: 'O que acontece com o serviço depois da Movimentação (preparar, conferir, comprovante, arquivo do Procfy e pagamento enviado) é registrado no FPSL e não aparece nesta lista.',
  eventos: [
    { quando: '2026-12-16T14:10:00+00:00', quem: 'Karla Financeiro', acao: 'pedido', alvo: 'pedido #8065 · Franck', de: null, para: 'devolveu ao técnico', detalhe: 'valor não confere com a OS' },
    { quando: '2026-12-16T14:00:00+00:00', quem: 'Karla Financeiro', acao: 'pedido', alvo: 'pedido #8064 · Franck', de: null, para: 'aprovou', detalhe: null },
    { quando: '2026-12-15T12:00:00+00:00', quem: 'Erika', acao: 'moveu', alvo: 'Solicitações financeiras · #5900', de: 'Nova solicitação', para: 'Em tratativa', detalhe: null },
    { quando: '2026-12-15T11:00:00+00:00', quem: null, acao: 'chegou', alvo: 'Pagamento de parceiros técnicos · #5890', de: null, para: 'Pagamento técnicos', detalhe: null },
    { quando: '2026-12-14T11:00:00+00:00', quem: 'Iago', acao: 'finalizou', alvo: 'Fornecedores · #5800', de: null, para: 'Resolvido', detalhe: null },
  ],
}

describe('o ícone do histórico de alterações', () => {
  let t
  beforeEach(() => { document.body.innerHTML = ''; estado.gets = []; estado.resposta = JSON.parse(JSON.stringify(RESPOSTA)) })
  afterEach(() => t && t.unmount())
  const dialogo = () => document.body.querySelector('[role="dialog"]')

  it('é só ícone, com o nome no aria-label e no title, e não lê nada antes do clique', () => {
    t = mount(HistoricoDoPainel, { props: { codigo: 'PNL_1.6' }, attachTo: document.body })
    const b = t.find('button[data-e="historico"]')
    expect(b.text()).toBe('')
    expect(b.attributes('aria-label')).toBe('Histórico de alterações')
    expect(b.attributes('title')).toBe('Histórico de alterações')
    expect(b.classes()).toEqual(expect.arrayContaining(['botao--fantasma', 'botao--icone']))
    expect(estado.gets).toEqual([])
    expect(dialogo()).toBeNull()
  })

  it('abre o diálogo, lê a rota da ABA e diz quando, quem e o que mudou', async () => {
    t = mount(HistoricoDoPainel, { props: { codigo: 'PNL_1.6' }, attachTo: document.body })
    await t.find('button[data-e="historico"]').trigger('click')
    await flushPromises()
    expect(estado.gets).toEqual(['/api/historico-do-painel/PNL_1.6'])
    const linhas = [...dialogo().querySelectorAll('tbody tr')].map((tr) => [...tr.children].map((td) => td.textContent.trim()))
    expect(linhas.length).toBe(5)
    expect(linhas[0][1]).toBe('Karla Financeiro')
    expect(linhas[0][2]).toBe('pedido #8065 · Franck: devolveu ao técnico (valor não confere com a OS)')
    expect(linhas[1][2]).toBe('pedido #8064 · Franck: aprovou')
    expect(linhas[2][2]).toBe('Solicitações financeiras · #5900: de Nova solicitação para Em tratativa')
    expect(linhas[3][1]).toBe('sistema')
    expect(linhas[3][2]).toBe('Pagamento de parceiros técnicos · #5890 chegou em Pagamento técnicos')
    expect(linhas[4][2]).toBe('Fornecedores · #5800 finalizado como Resolvido')
    expect(linhas[0][0]).toMatch(/16\/12\/2026/)
    expect(dialogo().querySelector('.modal__titulo').textContent).toContain('Serviço dos técnicos')
  })

  it('registro do SERVIÇO (o que o FPSL guarda): diz a OS, o que foi feito e o de/para', async () => {
    estado.resposta = { aba: 'PNL_1.6', titulo: 'Serviço dos técnicos', limite: 200, tem_mais: false, fora: null, eventos: [
      { quando: '2026-12-12T13:00:00+00:00', quem: 'Karla Financeiro', acao: 'servico', alvo: 'OS 17006', de: 'movimentacao', para: 'preparou para pagamento', detalhe: 'preparacao' },
      { quando: '2026-12-11T19:22:38+00:00', quem: 'varredura', acao: 'servico', alvo: 'OS 17006', de: '120.00 + 0.00', para: 'valor atualizado', detalhe: '130.00 + 0.00 · a OS mudou no Harmonit (pagamento + km)' },
      { quando: '2026-12-10T19:22:38+00:00', quem: 'Erika', acao: 'servico', alvo: 'OS 17007', de: null, para: 'marcou ciente', detalhe: null },
      { quando: '2026-12-09T19:22:38+00:00', quem: 'Karla Financeiro', acao: 'servico', alvo: 'lote 8', de: null, para: 'montou o arquivo do Procfy', detalhe: '2 artefatos' }] }
    t = mount(HistoricoDoPainel, { props: { codigo: 'PNL_1.6' }, attachTo: document.body })
    await t.find('button[data-e="historico"]').trigger('click')
    await flushPromises()
    const oque = [...dialogo().querySelectorAll('tbody tr')].map((tr) => tr.children[2].textContent.trim())
    expect(oque).toEqual([
      'OS 17006: preparou para pagamento (de movimentacao para preparacao)',
      'OS 17006: valor atualizado (de 120.00 + 0.00 para 130.00 + 0.00 · a OS mudou no Harmonit (pagamento + km))',
      'OS 17007: marcou ciente',
      'lote 8: montou o arquivo do Procfy (2 artefatos)'])
  })

  it('DENTRO DO CARD: lê só os serviços (ou os pedidos) daquele card e diz de quem é', async () => {
    estado.resposta = { aba: 'PNL_1.6', titulo: null, limite: 200, tem_mais: false, fora: null, eventos: [] }
    t = mount(HistoricoDoPainel, { props: { codigo: 'PNL_1.6', artefatos: [31, 32], nome: 'Franck' }, attachTo: document.body })
    const b = t.find('button[data-e="historico"]')
    expect(b.attributes('aria-label')).toBe('Histórico de alterações deste card')
    expect(b.attributes('title')).toBe('Histórico de alterações deste card')
    await b.trigger('click')
    await flushPromises()
    expect(estado.gets).toEqual(['/api/historico-do-painel/PNL_1.6/card?artefatos=31,32'])
    expect(dialogo().querySelector('.modal__titulo').textContent).toBe('Histórico de alterações · Franck')
    t.unmount(); document.body.innerHTML = ''; estado.gets = []
    t = mount(HistoricoDoPainel, { props: { codigo: 'PNL_1.6', pedidos: [8064, 8065], nome: 'Franck' }, attachTo: document.body })
    await t.find('button[data-e="historico"]').trigger('click')
    await flushPromises()
    expect(estado.gets).toEqual(['/api/historico-do-painel/PNL_1.6/card?pedidos=8064,8065'])
  })

  it('o que fica de fora e o corte da lista aparecem escritos', async () => {
    t = mount(HistoricoDoPainel, { props: { codigo: 'PNL_1.6' }, attachTo: document.body })
    await t.find('button[data-e="historico"]').trigger('click')
    await flushPromises()
    expect(dialogo().querySelector('[data-e="fora"]').textContent).toContain('é registrado no FPSL e não aparece nesta lista')
    expect(dialogo().querySelector('[data-e="tem-mais"]').textContent).toContain('200 alterações mais recentes')
  })

  it('sem alteração diz que não há; erro do servidor vira aviso; Fechar fecha', async () => {
    estado.resposta = { aba: 'PNL_1.4', titulo: 'Financeiro', limite: 200, tem_mais: false, fora: null, eventos: [] }
    t = mount(HistoricoDoPainel, { props: { codigo: 'PNL_1.4' }, attachTo: document.body })
    await t.find('button[data-e="historico"]').trigger('click')
    await flushPromises()
    expect(dialogo().textContent).toContain('Nenhuma alteração registrada.')
    expect(dialogo().querySelector('[data-e="fora"]')).toBeNull()
    dialogo().querySelector('footer button').click()
    await flushPromises()
    expect(dialogo()).toBeNull()
    estado.resposta = new estado.Erro('Sem permissão para PNL_1.4.')
    await t.find('button[data-e="historico"]').trigger('click')
    await flushPromises()
    expect(dialogo().querySelector('[role="alert"]').textContent).toContain('Sem permissão para PNL_1.4.')
  })
})

describe('quem hospeda o ícone', () => {
  const fonte = (nome) => readFileSync(join(process.cwd(), 'src', 'telas', nome), 'utf8')
  it('a aba Serviço dos técnicos, no cabeçalho, com o código dela', () => {
    expect(fonte('PainelServicoDosTecnicos.vue')).toMatch(/<HistoricoDoPainel codigo="PNL_1\.6" \/>/)
  })
  it('a aba Financeiro -- e só ela, entre os painéis que usam a mesma tela', () => {
    expect(fonte('PainelAba.vue')).toMatch(/<HistoricoDoPainel v-if="codigo === 'PNL_1\.4'" :codigo="codigo" \/>/)
  })
  it('🔵 16/12: o card ABERTO de cada etapa do fechamento técnico tem o ícone, com os serviços daquele card', () => {
    expect(fonte('PainelServicoDosTecnicos.vue')).toMatch(/<HistoricoDoPainel codigo="PNL_1\.6" :artefatos="\(cardAberto\.artefatos \|\| \[\]\)\.map\(\(a\) => a\.id\)"\s+:nome="cardAberto\.tecnico_nome/)
  })
  it('🔵 16/12: o card aberto do técnico na coluna Pagamento técnicos tem o ícone, com os pedidos dele', () => {
    const f = readFileSync(join(process.cwd(), 'src', 'componentes', 'PagamentoTecnicos.vue'), 'utf8')
    expect(f).toMatch(/<HistoricoDoPainel v-if="!somenteVer" codigo="PNL_1\.6" :pedidos="aberto\.pedidos\.map\(\(p\) => p\.id\)" :nome="aberto\.tecnico" \/>/)
  })
  it('a ajuda da aba Serviço dos técnicos não fala mais em cinco colunas', () => {
    const f = fonte('PainelServicoDosTecnicos.vue')
    expect(f).not.toMatch(/o card anda pelas cinco colunas/)
    expect(f).toMatch(/Pagamento técnicos<\/strong>/)
  })
})
