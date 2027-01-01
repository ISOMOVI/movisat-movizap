/**
 * @vitest-environment jsdom
 *
 * A PERGUNTA DA WESO NA OFICINA DA OS INTERNA — 31/12/2026.
 *
 * Dele, 31/12: "pode ligar o desligado da weso pela oficina da OS interna somente, mas com a caixa de pergunta tbm ao
 * confirmar, bem como caixa em caso de erro". Regra dele de 29/12: pergunta com Sim ou Não ao tirar o equipamento da
 * oficina; uma tentativa; "se der erro, deve devolver operador e fim".
 *
 * A tela é MONTADA e clicada. O servidor é um duplo só na borda (`api/fpslInterno.js`): guarda a ficha e anota cada pedido.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const srv = vi.hoisted(() => ({ ficha: null, pedidos: [], weso: null, falha: {} }))

vi.mock('./api/fpslInterno.js', () => ({
  interno: {
    get: (c) => Promise.resolve(c.startsWith('os/') ? JSON.parse(JSON.stringify(srv.ficha)) : { itens: [] }),
    post: (c, corpo) => {
      srv.pedidos.push([String(c), corpo])
      const gesto = String(c).split('/').pop()
      if (srv.falha[gesto]) return Promise.reject(new Error(srv.falha[gesto]))
      const e = srv.ficha.equipamentos[0]
      if (gesto === 'desinstalar') { e.status = 'desinstalado'; return Promise.resolve({ ok: true }) }
      if (gesto === 'weso') {
        const r = corpo.resposta === 'nao' ? { resultado: 'nao', frase: 'Não desativado na WESO, por escolha do operador.' } : srv.weso
        e.weso = { resposta: corpo.resposta, ...r }
        return Promise.resolve({ ...r, repetido: false })
      }
      return Promise.resolve({ ok: true })
    },
    enviar: () => Promise.resolve({}),
    blob: () => Promise.resolve(new Blob()),
  },
}))
vi.mock('./api/cliente.js', () => ({ api: { get: () => Promise.resolve({}), post: () => Promise.resolve({}) } }))
vi.mock('./estado/sessao.js', () => ({ sessao: { nome: 'Iago', telas: [] }, codigosPermitidos: { value: new Set(['OPE_1.1']) }, sair: () => {} }))
vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {} }),
  useRouter: () => ({ push: () => {}, replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
}))

import OsFicha from './telas/operacional/OsFicha.vue'

const FEITO = { resultado: 'desativado', frase: 'Rastreador 007736453 da placa ABC1D23 devolvido ao estoque na WESO.' }
const ERRO = { resultado: 'erro', frase: 'A WESO não desativou o rastreador 007736453: ele continua como Instalado.' }

function fichaBase(extra = {}) {
  return {
    os: { numero: 17300, status_codigo: 2, status: 'Nova', cliente_nome: 'Pastelaria Velasco', placa: 'ABC1D23', veiculo: 'FIAT/STRADA', origem: 'manual' },
    itens: [], tecnicos: [], anexos: [], historico: [], checklists: [], checklists_datascope: [], checklist_modelos: [], total_cent: 0, total_cobrar_cent: 0,
    equipamentos: [{ id: 5, id_aparelho: '007736453', placa: 'ABC1D23', veiculo: 'FIAT/STRADA', instalado_em: null, registrado_em: '2026-12-31T11:00:00+00:00', status: 'instalado', contrato: null, weso: null }],
    weso_ligada: true, ...extra,
  }
}
async function abrir(extra) {
  srv.ficha = fichaBase(extra); srv.pedidos = []; srv.weso = FEITO; srv.falha = {}
  const tela = mount(OsFicha, { props: { numero: 17300 }, global: { stubs: { OsImpressa: true, RouterLink: { template: '<a><slot /></a>' } } } })
  await flushPromises(); await flushPromises()
  return tela
}
const botao = (tela, texto) => tela.findAll('button').find((b) => b.text().trim() === texto)
const caixa = (tela, rotulo) => tela.findAll('[role="dialog"], [role="alertdialog"]').find((d) => d.attributes('aria-label') === rotulo)
const clicar = async (tela, texto) => { await botao(tela, texto).trigger('click'); await flushPromises(); await flushPromises() }
const caminhos = () => srv.pedidos.map((p) => p[0].split('/').pop())

describe('Desinstalar abre a pergunta, e nada vai ao servidor antes da resposta', () => {
  it('mostra placa, número de série e cliente, com Cancelar, Não e Sim', async () => {
    const tela = await abrir()
    await clicar(tela, 'Desinstalar')
    const c = caixa(tela, 'Desativar na WESO')
    expect(c).toBeTruthy()
    expect(c.text()).toContain('Desativar este rastreador na WESO?')
    for (const dado of ['ABC1D23', '007736453', 'Pastelaria Velasco']) expect(c.text()).toContain(dado)
    expect(c.findAll('button').map((b) => b.text().trim())).toEqual(['Cancelar', 'Não, só desinstalar', 'Sim, desativar'])
    expect(srv.pedidos).toEqual([])
  })
  it('Cancelar fecha sem desinstalar e sem falar com a WESO', async () => {
    const tela = await abrir()
    await clicar(tela, 'Desinstalar'); await clicar(tela, 'Cancelar')
    expect(caixa(tela, 'Desativar na WESO')).toBeFalsy()
    expect(srv.pedidos).toEqual([])
    expect(botao(tela, 'Desinstalar')).toBeTruthy()
  })
})

describe('A resposta do operador', () => {
  it('Não: desinstala, grava a escolha e não abre caixa de resposta', async () => {
    const tela = await abrir()
    await clicar(tela, 'Desinstalar'); await clicar(tela, 'Não, só desinstalar')
    expect(srv.pedidos).toEqual([['os/17300/equipamento/5/desinstalar', {}], ['os/17300/equipamento/5/weso', { resposta: 'nao' }]])
    expect(caixa(tela, 'Resposta da WESO')).toBeFalsy()
    expect(tela.text()).toContain('Equipamento desinstalado. Não desativado na WESO.')
    expect(tela.text()).toContain('WESO: não desativar')
  })
  it('Sim e a WESO desativa: desinstala, pergunta UMA vez e mostra a caixa com a frase', async () => {
    const tela = await abrir()
    await clicar(tela, 'Desinstalar'); await clicar(tela, 'Sim, desativar')
    expect(srv.pedidos).toEqual([['os/17300/equipamento/5/desinstalar', {}], ['os/17300/equipamento/5/weso', { resposta: 'sim' }]])
    const c = caixa(tela, 'Resposta da WESO')
    expect(c.find('h2').text()).toBe('Rastreador desativado na WESO')
    expect(c.text()).toContain(FEITO.frase)
    expect(c.findAll('button').map((b) => b.text().trim())).toEqual(['Fechar'])
    await clicar(tela, 'Fechar')
    expect(caixa(tela, 'Resposta da WESO')).toBeFalsy()
    expect(tela.text()).toContain('WESO: desativado')
    expect(botao(tela, 'Desativar na WESO')).toBeFalsy()
  })
  it('Sim e a WESO dá erro: caixa de erro com a frase, nenhuma nova tentativa sozinha', async () => {
    const tela = await abrir(); srv.weso = ERRO
    await clicar(tela, 'Desinstalar'); await clicar(tela, 'Sim, desativar')
    const c = caixa(tela, 'Resposta da WESO')
    expect(c.attributes('role')).toBe('alertdialog')
    expect(c.find('h2').text()).toBe('A WESO não desativou o rastreador')
    expect(c.find('.os__weso-frase--erro').text()).toBe(ERRO.frase)
    expect(c.findAll('button').map((b) => b.text().trim())).toEqual(['Tentar de novo', 'Fechar'])
    expect(caminhos()).toEqual(['desinstalar', 'weso'])
    await new Promise((r) => setTimeout(r, 60)); await flushPromises()
    expect(caminhos()).toEqual(['desinstalar', 'weso'])
  })
  it('depois do erro, o botão da linha e o "Tentar de novo" voltam à PERGUNTA, sem desinstalar de novo', async () => {
    const tela = await abrir(); srv.weso = ERRO
    await clicar(tela, 'Desinstalar'); await clicar(tela, 'Sim, desativar')
    await clicar(tela, 'Tentar de novo')
    expect(caixa(tela, 'Resposta da WESO')).toBeFalsy()
    const c = caixa(tela, 'Desativar na WESO')
    expect(c.findAll('button').map((b) => b.text().trim())).toEqual(['Cancelar', 'Não', 'Sim, desativar'])
    expect(caminhos()).toEqual(['desinstalar', 'weso'])
    srv.weso = FEITO
    await clicar(tela, 'Sim, desativar')
    expect(caminhos()).toEqual(['desinstalar', 'weso', 'weso'])
    expect(caixa(tela, 'Resposta da WESO').find('h2').text()).toBe('Rastreador desativado na WESO')
    await clicar(tela, 'Fechar')
    expect(tela.text()).not.toContain('WESO: não desativou')
  })
  it('a linha com erro mostra o selo e o botão "Desativar na WESO"', async () => {
    const tela = await abrir(); srv.weso = ERRO
    await clicar(tela, 'Desinstalar'); await clicar(tela, 'Sim, desativar'); await clicar(tela, 'Fechar')
    expect(tela.find('.os__selo--erro').text()).toBe('WESO: não desativou')
    expect(tela.find('.os__selo--erro').attributes('title')).toBe(ERRO.frase)
    await clicar(tela, 'Desativar na WESO')
    expect(caixa(tela, 'Desativar na WESO')).toBeTruthy()
  })
  it('se a OS não deixa desinstalar, a pergunta da WESO NÃO é enviada', async () => {
    const tela = await abrir(); srv.falha = { desinstalar: 'A OS está finalizada: reabra antes de mexer nos equipamentos.' }
    await clicar(tela, 'Desinstalar'); await clicar(tela, 'Sim, desativar')
    expect(caminhos()).toEqual(['desinstalar'])
    expect(caixa(tela, 'Resposta da WESO')).toBeFalsy()
    expect(tela.text()).toContain('A OS está finalizada')
  })
  it('se a pergunta cai no caminho (rede, 504), a caixa de erro diz que desinstalou e que a WESO não foi concluída', async () => {
    const tela = await abrir(); srv.falha = { weso: 'O FPSL interno não respondeu no tempo.' }
    await clicar(tela, 'Desinstalar'); await clicar(tela, 'Sim, desativar')
    const c = caixa(tela, 'Resposta da WESO')
    expect(c.text()).toContain('O equipamento foi desinstalado na OS, mas a pergunta da WESO não foi concluída: O FPSL interno não respondeu no tempo.')
  })
})

describe('Desligada e linhas antigas', () => {
  it('com a pergunta desligada, Desinstalar age direto, como antes', async () => {
    const tela = await abrir({ weso_ligada: false })
    await clicar(tela, 'Desinstalar')
    expect(caixa(tela, 'Desativar na WESO')).toBeFalsy()
    expect(srv.pedidos).toEqual([['os/17300/equipamento/5/desinstalar', {}]])
  })
  it('equipamento desinstalado SEM pergunta respondida (OS antiga) não ganha botão da WESO', async () => {
    const f = fichaBase(); f.equipamentos[0].status = 'desinstalado'
    const tela = await abrir({ equipamentos: f.equipamentos })
    expect(botao(tela, 'Desativar na WESO')).toBeFalsy()
    expect(botao(tela, 'Desinstalar')).toBeFalsy()
  })
})
