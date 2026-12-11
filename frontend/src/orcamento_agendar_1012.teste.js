/**
 * @vitest-environment jsdom
 *
 * 🆕 10/12 — os 6 pontos dele sobre Orçamentos e Agendar (F23).
 *
 *  1. editar o orçamento (mesmo número, versão, reenviar ao técnico), com TRAVA
 *     quando a OS já saiu da etapa 1 do fechamento dos técnicos;
 *  2. técnico: campo de KM + os serviços da ficha na lista, quantidade 0 (não vai);
 *  3. Agendar: o resumo do dia escolhido, marcando o choque do MESMO técnico;
 *  4. aba "Últimos orçamentos" (5) com Editar e "Ver todos";
 *  5. "Concluir" depois de agendar;
 *  6. a mensagem: bloco ``` desenhado como no WhatsApp, o quadro alinhado, e
 *     o mesmo texto não sai duas vezes.
 *
 * 🚨 Escrito ANTES do código. Os dublês seguem o FORMATO REAL das rotas
 * (`/api/orcamento/catalogo`, `/api/orcamento/ultimos`, `/api/agenda/do-dia`,
 * `/api/orcamentos/{id}/edicao`) — em 10/12 dois dublês irreais esconderam defeitos.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ respostas: {}, posts: [], puts: [], navegou: [], pedidos: [] }))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      estado.pedidos.push(rota)
      const chave = Object.keys(estado.respostas).filter((k) => rota.startsWith(k))
        .sort((a, b) => b.length - a.length)[0]
      return Promise.resolve(chave ? estado.respostas[chave] : {})
    },
    post: (rota, corpo) => { estado.posts.push({ rota, corpo }); return Promise.resolve(estado.respostas[rota] || { ok: true }) },
    put: (rota, corpo) => { estado.puts.push({ rota, corpo }); return Promise.resolve(estado.respostas['PUT ' + rota] || {}) },
    del: () => Promise.resolve({}),
  },
  pedirBlob: () => Promise.resolve(new Blob()),
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))
vi.mock('vue-router', () => ({
  useRoute: () => ({ query: estado.query || {}, params: {}, meta: {} }),
  useRouter: () => ({ push: (d) => { estado.navegou.push(d) }, replace: (d) => { estado.navegou.push(d) } }),
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
}))

import ModalAgendar from './componentes/ModalAgendar.vue'
import EditarOrcamento from './componentes/EditarOrcamento.vue'
import Orcamentos from './telas/Orcamentos.vue'
import { blocosDeTexto } from './util/blocos_mono.js'
import { quadro, LARGURA } from './util/mensagem_agendamento.js'

/* O formato REAL de `GET /api/orcamento/catalogo` (orcamento.catalogo). */
const CATALOGO = {
  catalogo: [
    { servico: 'KM DESLOCAMENTO', harmonit_id: 6971, unidade: 'km' },
    { servico: 'PAGAMENTO DE TECNICO', harmonit_id: 653939, unidade: 'un' },
    { servico: 'INSTALAÇÃO SIMPLES', unidade: 'un', preco_unit_centavos: 12000, preco_unit: '120,00', da_ficha: true },
    { servico: 'RETIRADA', unidade: 'un', preco_unit_centavos: 0, preco_unit: '0,00', da_ficha: true },
  ],
  tecnico_contato_id: 91041,
  proximo_numero: 50,
}
/* O formato REAL de `GET /api/orcamento/ultimos` (orcamento.ultimos_do_tecnico). */
const ULTIMOS = {
  tecnico_contato_id: 91041,
  orcamentos: [
    { id: 5, numero: 49, total_centavos: 18600, ordens_os: [17105], criado_em: '2026-12-10T17:20:00-03:00',
      midia_id: 9, cancelado_em: null, versao: 2, trava: null, editavel: true },
    { id: 4, numero: 45, total_centavos: 26000, ordens_os: [16991], criado_em: '2026-12-05T10:00:00-03:00',
      midia_id: 8, cancelado_em: null, versao: 1,
      trava: 'a OS 16991 já está em Validação no fechamento dos técnicos — editar agora daria conflito',
      editavel: false },
  ],
}

function montarModal(props = {}) {
  return mount(ModalAgendar, { props: { conversaId: 1, relacao: 'tecnico', contatoNome: 'Iago Teste',
                                        clienteHarmonitId: '', clienteNome: '', ...props } })
}

beforeEach(() => {
  estado.respostas = { '/api/orcamento/catalogo': CATALOGO, '/api/agendamento/clientes': { clientes: [] } }
  estado.posts = []; estado.puts = []; estado.navegou = []; estado.pedidos = []; estado.query = {}
  try { localStorage.clear() } catch { /* sem storage */ }
})

// ------------------------------------------------------------------ 6
describe('6 · a mensagem', () => {
  it('o bloco ``` vira monoespaçado SEM as crases', () => {
    const b = blocosDeTexto('cabeçalho\n\n```\nDATA ... 10/12\n```')
    expect(b).toEqual([{ mono: false, texto: 'cabeçalho\n\n' }, { mono: true, texto: 'DATA ... 10/12' }])
    expect(blocosDeTexto('sem bloco ``` aberto')).toEqual([{ mono: false, texto: 'sem bloco ``` aberto' }])
  })

  it('🔵 o endereço fica NA COLUNA do valor, um pedaço por linha, sem passar da largura', () => {
    const linhas = quadro([['DATA', '10/12'],
      ['ENDEREÇO', 'Rua Melancia, S/N · Morada do Sol · Rio Branco - AC · CEP 69901088'],
      ['ACOMPANHA', 'iago - teste']])
    const i = linhas.findIndex((l) => l.startsWith('ENDEREÇO'))
    const coluna = linhas[i].indexOf('Rua Melancia')
    expect(coluna).toBeGreaterThan(8)
    expect(linhas[i + 1].indexOf('Morada do Sol')).toBe(coluna)
    expect(linhas[i + 2].indexOf('Rio Branco - AC')).toBe(coluna)
    expect(linhas[i + 3].indexOf('CEP 69901088')).toBe(coluna)
    expect(linhas.every((l) => l.length <= LARGURA)).toBe(true)
  })

  it('🚨 enviado ao cliente, "Escrever no compositor" trava (o texto saiu 2× em 10/12)', async () => {
    const UM = { id: 31, inicio: '2026-12-10T18:00:00-03:00', estado: 'confirmado', cliente_nome: 'Velasco',
                 endereco: 'Rua Melancia, S/N', tecnico_nome: 'Iago', orcamento_numero: 49,
                 responsavel_cliente: 'iago - teste', conversa_id: 777,
                 ordens: [{ numero_os: 17105, placa: '', tipo_nome: '' }] }
    estado.respostas['/api/agendamento/aguardando'] = { agendamentos: [UM] }
    estado.respostas['/api/agendamentos/31/confirmar'] = UM
    const tela = montarModal({ relacao: 'cliente', clienteHarmonitId: '998063' })
    await flushPromises()
    for (const item of tela.findAll('.agm__item')) await item.trigger('click')
    await tela.find('.agm__campo input').setValue('iago - teste')
    await tela.findAll('button').find((b) => b.text().includes('Confirmar e escrever')).trigger('click')
    await flushPromises()
    await tela.findAll('button').find((b) => b.text() === 'Enviar ao cliente').trigger('click')
    await flushPromises()
    const comp = tela.findAll('button').find((b) => b.text() === 'Escrever no compositor')
    expect(comp.attributes('disabled')).toBeDefined()
  })
})

// ------------------------------------------------------------------ 2
describe('2 · KM e os serviços da ficha', () => {
  it('nasce com o campo de KM e TODOS os serviços da ficha, quantidade 0 (zero incluído)', async () => {
    const tela = montarModal()
    await flushPromises()
    expect(tela.find('input[aria-label="KM do deslocamento"]').exists()).toBe(true)
    const texto = tela.text()
    expect(texto).toContain('INSTALAÇÃO SIMPLES')
    expect(texto).toContain('RETIRADA')
  })

  it('🚨 quantidade 0 NÃO vai: o POST leva só o KM e o serviço marcado', async () => {
    const tela = montarModal()
    await flushPromises()
    await tela.find('input[aria-label="KM do deslocamento"]').setValue('55')
    await tela.find('input[aria-label="Preço por km"]').setValue('1,20')
    const selects = tela.findAll('.agm__itens select')
    const linhaInst = selects.findIndex((s) => s.element.value === 'INSTALAÇÃO SIMPLES')
    await tela.findAll('.agm__itens tbody tr')[linhaInst].findAll('input')[1].setValue('1')
    await tela.findAll('button').find((b) => b.text().includes('Gerar e anexar')).trigger('click')
    await flushPromises()
    const post = estado.posts.find((p) => p.rota === '/api/conversas/1/orcamento')
    expect(post.corpo.itens.map((i) => i.servico)).toEqual(['KM DESLOCAMENTO', 'INSTALAÇÃO SIMPLES'])
  })
})

// ------------------------------------------------------------------ 4
describe('4 · os últimos 5 do técnico', () => {
  it('lista, Editar só no editável, travado diz por quê, e Editar abre a MESMA edição', async () => {
    estado.respostas['/api/orcamento/ultimos'] = ULTIMOS
    estado.respostas['/api/orcamentos/5/edicao'] = { orcamento: { id: 5, numero: 49, versao: 2, itens: [], ordens_os: [17105] },
                                                    editavel: true, trava: null, historico: [], catalogo: CATALOGO.catalogo }
    const tela = montarModal()
    await flushPromises()
    await tela.findAll('.agm__aba').find((b) => b.text() === 'Últimos orçamentos').trigger('click')
    await flushPromises()
    expect(estado.pedidos.some((p) => p.startsWith('/api/orcamento/ultimos?conversa_id=1'))).toBe(true)
    const linhas = tela.findAll('.agm__ultimos tbody tr')
    expect(linhas.length).toBe(2)
    expect(linhas[1].text()).toContain('travado')
    await linhas[0].findAll('button').find((b) => b.text() === 'Editar').trigger('click')
    await flushPromises()
    expect(tela.findComponent(EditarOrcamento).exists()).toBe(true)
  })

  it('"Ver todos" leva à aba Orçamentos filtrada pelo técnico', async () => {
    estado.respostas['/api/orcamento/ultimos'] = ULTIMOS
    const tela = montarModal()
    await flushPromises()
    await tela.findAll('.agm__aba').find((b) => b.text() === 'Últimos orçamentos').trigger('click')
    await flushPromises()
    await tela.findAll('button').find((b) => b.text().includes('Ver todos')).trigger('click')
    expect(estado.navegou).toContain('/orcamentos?tecnico_contato_id=91041')
  })
})

// ------------------------------------------------------------------ 3
describe('3 · o resumo do dia no Agendar', () => {
  it('escolher o dia lê o resumo e marca o MESMO técnico perto do horário', async () => {
    estado.respostas['/api/agenda/do-dia'] = {
      data: '2026-12-11', de: '00:00', ate: '23:59',
      agendamentos: [
        { id: 1, inicio: '2026-12-11T10:00:00-03:00', fim: null, estado: 'confirmado', cliente_nome: 'Velasco',
          tecnico_contato_id: 91041, tecnico_nome: 'Iago', ordens: [17105], mesmo_tecnico: true },
        { id: 2, inicio: '2026-12-11T10:00:00-03:00', fim: null, estado: 'aguardando', cliente_nome: 'Alfa',
          tecnico_contato_id: 7, tecnico_nome: 'Franck', ordens: [], mesmo_tecnico: false },
      ],
    }
    const tela = montarModal()
    await flushPromises()
    await tela.findAll('.agm__aba').find((b) => b.text() === 'Agendar').trigger('click')
    await flushPromises()
    await tela.find('input[type="datetime-local"]').setValue('2026-12-11T10:30')
    await flushPromises()
    expect(estado.pedidos.some((p) => p.startsWith('/api/agenda/do-dia?data=2026-12-11'))).toBe(true)
    const itens = tela.findAll('.agm__dodia-lista li')
    expect(itens.length).toBe(2)
    expect(itens[0].classes()).toContain('agm__dodia--choque')
    expect(itens[1].classes()).not.toContain('agm__dodia--choque')
  })
})

// ------------------------------------------------------------------ 5
describe('5 · Concluir depois de agendar', () => {
  it('há "Concluir", e ele só fecha', async () => {
    const tela = montarModal()
    await flushPromises()
    tela.vm.aba = 'agendar'
    tela.vm.agendado = { id: 9, inicio: '2026-12-10T18:00:00-03:00', estado: 'aguardando',
                         harmonit: { ligado: true, quantas_foram: 1 } }
    await flushPromises()
    const b = tela.findAll('button').find((x) => x.text() === 'Concluir')
    expect(b).toBeTruthy()
    await b.trigger('click')
    expect(tela.emitted('fechar')).toBeTruthy()
    expect(estado.posts.some((p) => p.rota.includes('cancelar'))).toBe(false)
  })
})

// ------------------------------------------------------------------ 1
describe('1 · editar o orçamento', () => {
  it('travado: diz por quê e NÃO oferece salvar', async () => {
    estado.respostas['/api/orcamentos/4/edicao'] = {
      orcamento: { id: 4, numero: 45, versao: 1, itens: [], ordens_os: [16991] }, editavel: false,
      trava: 'a OS 16991 já está em Validação no fechamento dos técnicos — editar agora daria conflito',
      historico: [], catalogo: [] }
    const tela = mount(EditarOrcamento, { props: { orcamentoId: 4 } })
    await flushPromises()
    expect(tela.text()).toContain('Validação')
    expect(tela.findAll('button').some((b) => b.text().includes('Salvar e reenviar'))).toBe(false)
  })

  it('editável: salvar manda PUT com as linhas, as OS e o MOTIVO; sem motivo não salva', async () => {
    estado.respostas['/api/orcamentos/5/edicao'] = {
      orcamento: { id: 5, numero: 49, versao: 1, ordens_os: [17105],
                   itens: [{ ordem: 1, servico: 'KM DESLOCAMENTO', unidade: 'km', preco_unit_centavos: 120,
                             preco_unit: '1,20', quantidade: '40', valor_centavos: 4800 }] },
      editavel: true, trava: null,
      historico: [{ acao: 'criado', versao: 1, antes: null, depois: { total_centavos: 4800 }, motivo: null,
                    em: '2026-12-10T17:20:00-03:00', atendente_nome: 'Iago' }],
      catalogo: CATALOGO.catalogo }
    estado.respostas['PUT /api/orcamentos/5'] = { id: 5, numero: 49, versao: 2, total_centavos: 6600,
                                                 itens: [], enviado: { ok: true, conversa_id: 1, mensagem_id: 3, midia_id: 9, id_externo: 'x' } }
    const tela = mount(EditarOrcamento, { props: { orcamentoId: 5 } })
    await flushPromises()
    const salvar = () => tela.findAll('button').find((b) => b.text().includes('Salvar e reenviar'))
    expect(salvar().attributes('disabled')).toBeDefined()
    await tela.findAll('input')[1].setValue('55')
    await tela.find('textarea').setValue('KM corrigido')
    await salvar().trigger('click')
    await flushPromises()
    expect(estado.puts[0].rota).toBe('/api/orcamentos/5')
    expect(estado.puts[0].corpo.motivo).toBe('KM corrigido')
    expect(estado.puts[0].corpo.ordens).toEqual([17105])
    expect(tela.text()).toContain('Versão 2 salva')
    expect(tela.text()).toContain('enviada ao técnico')
  })

  it('a aba Orçamentos tem Editar e abre direto por ?editar=', async () => {
    estado.query = { editar: '5' }
    estado.respostas['/api/orcamentos/filtros'] = { tecnicos: [], atendentes: [] }
    estado.respostas['/api/orcamentos?'] = { itens: [{ id: 5, numero: 49, total_centavos: 4800, midia_id: null,
                                                        ordens_os: [17105], criado_em: '2026-12-10T17:20:00-03:00' }],
                                              total: 1, paginas: 1, soma: '48,00' }
    estado.respostas['/api/orcamentos/5/edicao'] = { orcamento: { id: 5, numero: 49, versao: 1, itens: [], ordens_os: [] },
                                                    editavel: true, trava: null, historico: [], catalogo: [] }
    const tela = mount(Orcamentos, { global: { stubs: { AjudaDaTela: true } } })
    await flushPromises()
    expect(tela.findComponent(EditarOrcamento).exists()).toBe(true)
    expect(tela.text()).not.toContain('aqui não se edita')
  })
})
