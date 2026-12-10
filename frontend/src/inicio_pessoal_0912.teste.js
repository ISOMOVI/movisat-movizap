// @vitest-environment jsdom
/* ============================================================================
   🆕 09/12 — o Início PESSOAL. Dele: *"ali um atalho para ajuste do status uma
   mensagem de 'como se sente hoje?' igual tem no whatsapp e tinha no MSN ...
   tbm trazer compromissos como a agenda pedida - os resumos de conversa devem
   ser do atendente apenas e informar se o canal Atendimento está logado ou
   deslogado - em caso de deslogado informar 'Acione iago'"* e *"agenda deve
   trazer os itens do meet tbm em resumo para abrir em outra aba com clique,
   como na aba inicial do chrome"*.
   🚨 Escrito ANTES do código (M17.1).
   ============================================================================ */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({
  sessao: { usuario: { nome: 'Erika', vinculoAtendimento: true }, telas: [], owner: false },
  respostas: {},
  pedidos: [],
  enviados: [],
}))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (url) => {
      estado.pedidos.push(url)
      if (url in estado.respostas) return Promise.resolve(estado.respostas[url])
      return Promise.resolve({ nao_lidas: 0 })
    },
    put: (url, corpo) => {
      estado.enviados.push({ url, corpo })
      if (url === '/api/eu/recado') return Promise.resolve({ recado: corpo.texto ? { texto: corpo.texto, ate: null } : null })
      return Promise.resolve({})
    },
    post: () => Promise.resolve({}),
  },
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))

vi.mock('./estado/sessao.js', () => ({ sessao: estado.sessao, sair: () => {} }))
vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: {}, query: {}, params: {} }),
  useRouter: () => ({ push: () => {}, replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}))

import Inicio from './telas/Inicio.vue'

function inicio(extra = {}) {
  return {
    meu_dia: [
      { chave: 'minhas', rotulo: 'esperando sua resposta', valor: 2, rota: '/atendimento?minhas=1' },
      { chave: 'acompanho', rotulo: 'acompanhando', valor: 0, rota: '/atendimento?minhas=1' },
      { chave: 'adiadas', rotulo: 'adiadas que venceram', valor: 1, rota: '/atendimento?minhas=1' },
    ],
    desfecho: { periodos: ['hoje', 'semana', 'mes'], minhas: { hoje: 3, semana: 9, mes: 20 },
                segundos_ate_resposta: { minha: 120 } },
    owner: false,
    canal_atendimento: { nome: 'Atendimento', estado: 'conectado', conectado: true, desde: null },
    eu: { estado: 'disponivel', estado_automatico: false, recado: { texto: 'Bom dia!', ate: null } },
    ...extra,
  }
}

function emHoras(h) {
  const d = new Date()
  d.setHours(d.getHours() + h)
  return d.toISOString()
}

async function montar(dados = inicio(), agenda = { estado: 'conectada', eventos: [], erro: null }) {
  estado.respostas = {
    '/api/inicio': dados,
    '/api/agenda': agenda,
    '/api/eu/perfil': { estado: 'disponivel', estados_possiveis: ['disponivel', 'ausente', 'offline'], em_jornada: true },
  }
  const tela = mount(Inicio, { global: { stubs: { AvisoDistribuicao: true } } })
  await flushPromises()
  return tela
}

beforeEach(() => { estado.pedidos = []; estado.enviados = [] })

describe('o canal Atendimento', () => {
  it('conectado', async () => {
    const tela = await montar()
    const c = tela.find('.inicio__canal-atendimento')
    expect(c.text()).toContain('Canal Atendimento')
    expect(c.text()).toContain('conectado')
    expect(c.text()).not.toContain('acione')
  })
  it('desconectado: "acione Iago"', async () => {
    const tela = await montar(inicio({ canal_atendimento: { nome: 'Atendimento', estado: 'desconectado', conectado: false } }))
    expect(tela.find('.inicio__canal-atendimento').text()).toContain('Desconectado — acione Iago')
  })
})

describe('os resumos são só do atendente', () => {
  it('sem a faixa da operação e sem números da equipe', async () => {
    const tela = await montar(inicio({ atencao: [{ chave: 'em_aberto', rotulo: 'conversas em aberto', valor: 99, rota: '/' }] }))
    expect(tela.text()).not.toContain('A operação')
    expect(tela.text()).not.toContain('equipe:')
    // 🆕 09/12 (variante aprovada): sem cartões numéricos -- o que espera a
    // pessoa está na lista "Para fazer" (ver `inicio_variante_0912.teste.js`).
    expect(tela.find('.inicio__card').exists()).toBe(false)
  })
})

describe('o atalho do status', () => {
  it('mostra o estado e troca pelo PUT que a Minha Conta já usa', async () => {
    const tela = await montar()
    const bloco = tela.find('.inicio__eu')
    expect(bloco.text()).toContain('Disponível')
    const pausa = bloco.findAll('button').find((b) => b.text().includes('Em pausa'))
    await pausa.trigger('click')
    await flushPromises()
    expect(estado.enviados).toContainEqual({ url: '/api/eu/estado', corpo: { estado: 'ausente' } })
  })
})

describe('o recado "Como você está hoje?"', () => {
  it('mostra o recado atual e grava, até 139 caracteres', async () => {
    const tela = await montar()
    const bloco = tela.find('.inicio__eu')
    const campo = bloco.find('input.inicio__recado')
    expect(campo.attributes('placeholder')).toContain('Como você está hoje?')
    expect(campo.attributes('maxlength')).toBe('139')
    expect(campo.element.value).toBe('Bom dia!')
    await campo.setValue('Em reunião até 15h')
    expect(bloco.text()).toContain('18/139')
    await bloco.find('button.inicio__recado-salvar').trigger('click')
    await flushPromises()
    expect(estado.enviados).toContainEqual({ url: '/api/eu/recado', corpo: { texto: 'Em reunião até 15h', validade: 'sempre' } })
  })
})

describe('o recado fica até trocar, igual WhatsApp (decisão dele)', () => {
  // 🆕 09/12 (variante aprovada): o seletor de validade saiu da tela -- o
  // recado grava sempre "sempre". 24 h e 7 dias seguem aceitos pela rota.
  it('sem seletor de validade; Enter grava com "sempre"', async () => {
    const tela = await montar()
    const bloco = tela.find('.inicio__eu')
    expect(bloco.find('select').exists()).toBe(false)
    const campo = bloco.find('input.inicio__recado')
    await campo.setValue('Trabalhando de casa')
    await campo.trigger('keydown', { key: 'Enter' })
    await flushPromises()
    expect(estado.enviados).toContainEqual({ url: '/api/eu/recado', corpo: { texto: 'Trabalhando de casa', validade: 'sempre' } })
  })
})

describe('o Meet na agenda, como na página inicial do Chrome', () => {
  it('evento com Meet: botão com o link certo em outra aba; evento sem Meet: sem botão', async () => {
    const tela = await montar(inicio(), {
      estado: 'conectada', erro: null,
      eventos: [
        { titulo: 'Com Meet', quando: emHoras(1), dia_inteiro: false, local: null,
          link: 'https://meet.google.com/zz', url: 'https://calendar.google.com/ev1' },
        { titulo: 'Sem Meet', quando: emHoras(2), dia_inteiro: false, local: null,
          link: null, url: 'https://calendar.google.com/ev2' },
      ],
    })
    const itens = tela.findAll('.inicio__agenda li')
    const com = itens.find((l) => l.text().includes('Com Meet'))
    const sem = itens.find((l) => l.text().includes('Sem Meet'))
    const meet = com.find('a.inicio__meet')
    expect(meet.attributes('href')).toBe('https://meet.google.com/zz')
    expect(meet.attributes('target')).toBe('_blank')
    expect(meet.attributes('rel')).toContain('noopener')
    expect(meet.text()).toContain('Meet')
    expect(sem.find('a.inicio__meet').exists()).toBe(false)
    // o compromisso abre o evento no Google Agenda, em outra aba
    const ev = com.find('a.inicio__evento')
    expect(ev.attributes('href')).toBe('https://calendar.google.com/ev1')
    expect(ev.attributes('target')).toBe('_blank')
    // o próximo compromisso em destaque
    expect(com.classes()).toContain('inicio__agenda-item--proximo')
    expect(sem.classes()).not.toContain('inicio__agenda-item--proximo')
  })
})
