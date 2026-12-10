// @vitest-environment jsdom
/* ============================================================================
   🆕 09/12 — o Início na VARIANTE aprovada. Dele: *"mockup 'Início — variante:
   uma lista única de pendências' aprovado"*. Barra "Você" (avatar com status,
   recado, play/pausa), agenda em faixa (próximo em destaque, seguintes em
   pílulas), lista única "Para fazer" com filtros Tudo / Conversas / Menções /
   Agenda, sem cartões numéricos, faixa "Sistema" só para owner, e o resto
   esmaecido até o play.
   🚨 Escrito ANTES do código (M17.1).
   ============================================================================ */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({
  sessao: { usuario: { nome: 'Ana Souza', vinculoAtendimento: true }, telas: [], owner: false },
  respostas: {},
  enviados: [],
  rotas: [],
}))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (url) => (url in estado.respostas ? Promise.resolve(estado.respostas[url]) : Promise.resolve({})),
    put: (url, corpo) => { estado.enviados.push({ metodo: 'PUT', url, corpo }); return Promise.resolve({}) },
    post: (url, corpo) => { estado.enviados.push({ metodo: 'POST', url, corpo }); return Promise.resolve({}) },
    del: (url) => { estado.enviados.push({ metodo: 'DELETE', url }); return Promise.resolve({}) },
  },
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))
vi.mock('./estado/sessao.js', () => ({ sessao: estado.sessao, sair: () => {} }))
vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: {}, query: {}, params: {} }),
  useRouter: () => ({ push: (r) => estado.rotas.push(r), replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

import Inicio from './telas/Inicio.vue'

const minAtras = (m) => new Date(Date.now() - m * 60000).toISOString()
const minAFrente = (m) => new Date(Date.now() + m * 60000).toISOString()

function base(extra = {}) {
  return {
    meu_dia: [{ chave: 'adiadas', rotulo: 'adiadas que venceram', valor: 4, rota: '/atendimento?minhas=1' }],
    desfecho: { periodos: ['hoje'], minhas: { hoje: 7 }, segundos_ate_resposta: { minha: 60 } },
    configuracao: { perfil: 'atendimento', estado: 'disponivel', jornada_hoje: [], dentro_do_horario: true,
                    times: [], filas: [], ve_a_fila_inteira: true, transferivel: true },
    owner: false,
    canal_atendimento: { nome: 'Atendimento', estado: 'conectado', conectado: true, desde: null },
    eu: { estado: 'disponivel', estado_automatico: false, recado: null },
    para_fazer: {
      conversas: [
        { id: 501, tipo: 'direta', titulo: 'Transportadora Exemplo', detalhe: 'O rastreador parou', detalhe_tipo: 'texto', desde: minAtras(42) },
        { id: 502, tipo: 'direta', titulo: 'Mercado Bom Preço', detalhe: null, detalhe_tipo: 'imagem', desde: minAtras(12) },
      ],
      mencoes: [
        { sala_id: 77, sala_tipo: 'grupo', sala_nome: 'Operação', autor: 'Carlos', detalhe: '@Ana confirma a OS?', desde: minAtras(5) },
      ],
      agendamentos: [
        { id: 9001, inicio: minAFrente(90), fim: null, cliente_nome: 'Padaria Modelo', estado: 'aguardando',
          tecnico_nome: 'Marcos', veiculos: 1 },
      ],
    },
    ...extra,
  }
}

const JORNADA = { disponivel: true, turno_iniciado: true, em_pausa: false, minutos_em_pausa: 0, pausa_desde: null }

async function montar(dados = base(), jornada = JORNADA, agenda = { estado: 'conectada', eventos: [], erro: null }) {
  estado.respostas = {
    '/api/inicio': dados,
    '/api/agenda': agenda,
    '/api/eu/perfil': { estado: 'disponivel', estados_possiveis: ['disponivel', 'ausente', 'offline'] },
    '/api/eu/jornada': jornada,
  }
  const t = mount(Inicio, { global: { stubs: { AvisoDistribuicao: true } } })
  await flushPromises()
  return t
}

beforeEach(() => { estado.enviados = []; estado.rotas = [] })

describe('sem cartões numéricos', () => {
  it('saem "O seu dia", o desfecho e o "Como você está configurado"', async () => {
    const t = await montar()
    expect(t.find('.inicio__card').exists()).toBe(false)
    expect(t.text()).not.toContain('adiadas que venceram')
    expect(t.text()).not.toContain('concluídos por você')
    expect(t.text()).not.toContain('Como você está configurado')
    expect(t.find('h1').text()).toBe('Início')
  })
})

describe('a barra "Você"', () => {
  it('avatar com as iniciais e o ponto do status, nome, status e o play', async () => {
    const t = await montar()
    const barra = t.find('.inicio__eu')
    expect(barra.find('.inicio__avatar').text()).toContain('AS')
    expect(barra.find('.inicio__avatar-ponto--ok').exists()).toBe(true)
    expect(barra.text()).toContain('Ana Souza')
    expect(barra.find('.inicio__status-botao').text()).toContain('Disponível')
    expect(barra.find('.inicio__turno').text()).toContain('Pausa')
  })
  it('recado sem seletor de validade: grava "sempre" (até trocar, dele)', async () => {
    const t = await montar()
    expect(t.find('select').exists()).toBe(false)
    const campo = t.find('input.inicio__recado')
    await campo.setValue('Em reunião')
    await campo.trigger('keydown', { key: 'Enter' })
    await flushPromises()
    expect(estado.enviados).toContainEqual({ metodo: 'PUT', url: '/api/eu/recado', corpo: { texto: 'Em reunião', validade: 'sempre' } })
  })
})

describe('a lista única "Para fazer"', () => {
  it('filtros com o contador; Tudo mostra as três origens', async () => {
    const t = await montar()
    const filtros = t.findAll('.inicio__filtro').map((b) => b.text())
    expect(filtros).toEqual(['Tudo', 'Conversas 2', 'Menções 1', 'Agenda 1'])
    const itens = t.findAll('.inicio__item')
    expect(itens).toHaveLength(4)
    expect(t.text()).toContain('Transportadora Exemplo')
    expect(t.text()).toContain('Carlos')
    expect(t.text()).toContain('Menção · Operação')
    expect(t.text()).toContain('Padaria Modelo')
    expect(t.text()).toContain('1 veículo · técnico Marcos')
  })
  it('o filtro mostra só o grupo escolhido', async () => {
    const t = await montar()
    await t.findAll('.inicio__filtro').find((b) => b.text().startsWith('Menções')).trigger('click')
    const itens = t.findAll('.inicio__item')
    expect(itens).toHaveLength(1)
    expect(itens[0].text()).toContain('Carlos')
  })
  it('Abrir / Responder / Ver levam para onde se resolve', async () => {
    const t = await montar()
    const acao = (txt) => t.findAll('.inicio__item').find((i) => i.text().includes(txt)).find('.inicio__item-acao')
    expect(acao('Transportadora').text()).toBe('Abrir')
    await acao('Transportadora').trigger('click')
    await acao('Carlos').trigger('click')
    await acao('Padaria').trigger('click')
    expect(estado.rotas).toEqual(['/atendimento/501', '/chat?sala=77', '/agendamentos'])
  })
  it('mídia sem texto vira o nome do tipo; espera de 30 min ou mais fica em vermelho', async () => {
    const t = await montar()
    const mercado = t.findAll('.inicio__item').find((i) => i.text().includes('Mercado'))
    expect(mercado.text()).toContain('Imagem')
    expect(mercado.find('.inicio__item-quando--atrasada').exists()).toBe(false)
    const transp = t.findAll('.inicio__item').find((i) => i.text().includes('Transportadora'))
    expect(transp.find('.inicio__item-quando--atrasada').exists()).toBe(true)
  })
  it('lista vazia diz que nada espera', async () => {
    const t = await montar(base({ para_fazer: { conversas: [], mencoes: [], agendamentos: [] } }))
    expect(t.find('.inicio__lista').text()).toContain('Nada esperando por você')
  })
})

describe('a agenda em faixa', () => {
  it('o próximo em destaque com "em N min" e o Meet; os seguintes em pílulas', async () => {
    const t = await montar(base(), JORNADA, {
      estado: 'conectada', erro: null,
      eventos: [
        { titulo: 'Alinhamento', quando: minAFrente(25), fim: minAFrente(55), dia_inteiro: false,
          link: 'https://meet.google.com/aa', url: 'https://calendar.google.com/1' },
        { titulo: 'Revisão de contratos', quando: minAFrente(120), dia_inteiro: false, link: null,
          url: 'https://calendar.google.com/2' },
      ],
    })
    const destaque = t.find('.inicio__agenda-item--proximo')
    expect(destaque.text()).toMatch(/em 2[45] min/)
    expect(destaque.find('a.inicio__meet').attributes('href')).toBe('https://meet.google.com/aa')
    const pilula = t.find('.inicio__agenda-pilula')
    expect(pilula.text()).toContain('Revisão de contratos')
    expect(pilula.find('a').attributes('href')).toBe('https://calendar.google.com/2')
    expect(pilula.find('a').attributes('target')).toBe('_blank')
  })
})

describe('owner e a faixa "Sistema"', () => {
  it('só o owner vê a faixa, numa linha', async () => {
    const t = await montar()
    expect(t.find('.inicio__sistema').exists()).toBe(false)
    const o = await montar(base({ owner: true,
      canais: [{ id: 1, nome: 'Atendimento', estado: 'conectado', desde: null }],
      saude: { pendentes: 0, com_erro: 0, sync: null } }))
    const s = o.find('.inicio__sistema')
    expect(s.text()).toContain('Sistema')
    expect(s.text()).toContain('Atendimento conectado')
    expect(s.text()).toContain('fila técnica: 0 pendente(s), 0 com erro')
  })
})

describe('sem play, o resto esmaecido', () => {
  it('sem turno: faixa pede o play e o resto fica esmaecido', async () => {
    const t = await montar(base(), { ...JORNADA, turno_iniciado: false })
    expect(t.find('.inicio__play').text()).toBe('Turno não iniciado. Dê o play para continuar.')
    expect(t.find('.inicio__resto').classes()).toContain('inicio__resto--esmaecido')
    expect(t.find('.inicio__turno').text()).toContain('Iniciar turno')
  })
  it('com turno: nada esmaecido', async () => {
    const t = await montar()
    expect(t.find('.inicio__play').exists()).toBe(false)
    expect(t.find('.inicio__resto').classes()).not.toContain('inicio__resto--esmaecido')
  })
})
