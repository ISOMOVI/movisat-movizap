/**
 * @vitest-environment jsdom
 *
 * A Caixa de entrada de 23/09 -- o que a TELA desenha e o que ela MANDA.
 *
 * Os itens dele daquele dia que chegam a esta tela:
 *   21  o recado do convite vira nota; o resumo diz onde fica
 *   17  a bolinha do estado de quem responde (lista, cabeçalho, seletores)
 *   22  a aba "Time"
 *   11  bloquear e desbloquear, e o acesso a "Bloqueados"
 *   16  editar e apagar a MINHA mensagem, dentro da janela do WhatsApp
 *
 * ⚠️ Mesma disciplina do `ficha_e_rotulos.teste.js`: afirma TEXTO VISÍVEL e o
 * que vai para a API -- nunca `title` como prova de que dá para achar.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'

let respostas
let posts
let gets

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      gets.push(rota)
      const chave = Object.keys(respostas)
        .filter((k) => rota.startsWith(k))
        .sort((a, b) => b.length - a.length)[0]
      // Rota marcada como NEGADA devolve erro, como o 403 real.
      if (chave && respostas[chave] === 'NEGADO') return Promise.reject(new Error('403'))
      return Promise.resolve(chave ? JSON.parse(JSON.stringify(respostas[chave])) : {})
    },
    post: (rota, corpo) => { posts.push({ rota, corpo }); return Promise.resolve({ ok: true }) },
    put: () => Promise.resolve({ ok: true }),
    del: () => Promise.resolve({ ok: true }),
  },
  pedirBlob: () => Promise.resolve(new Blob()),
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  relatarErroDeBotao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {} }),
  useRouter: () => ({ replace: () => {}, push: () => {} }),
}))

vi.mock('./estado/sessao.js', async () => {
  const { computed, ref } = await import('vue')
  return {
    sessao: { usuario: { id: 1, nome: 'Teste' }, telas: [], iniciadaEm: 0 },
    codigosPermitidos: ref(new Set(['ATD_1.2', 'CAD_1.2', 'ATD_6.1'])),
    autenticado: computed(() => true),
  }
})

import CaixaDeEntrada from './telas/CaixaDeEntrada.vue'

const agoraMenos = (min) => new Date(Date.now() - min * 60000).toISOString()

function mensagem(id, { autor = 1, idade = 1, direcao = 'saida', tipo = 'texto' } = {}) {
  return {
    id, direcao, tipo, autor: direcao === 'entrada' ? 'cliente' : 'atendente',
    conteudo: `mensagem ${id}`, criada_em: agoraMenos(idade), entrega: 'enviada',
    atendente_id: autor, atendente_nome: autor === 1 ? 'Teste' : 'Outra', reacoes: [],
  }
}

const CONVERSA = {
  id: 7, tipo: 'direta', telefone_e164: '+5599900000007', nome_whatsapp: 'Cliente',
  contato_id: null, contato_nome: null, atendente_id: 1, atendente_nome: 'Teste',
  atendente_estado: 'ausente', canal_nome: 'Atendimento', estado: 'humano',
  mensagens: [], tem_anteriores: false, janela: 40, empresa: null, bitrix: null,
  candidatos: [], bloqueio: null,
}

function estadoPadrao() {
  return {
    '/api/conversas/resumo': { conversas: 3, sem_dono: 1, eventos_pendentes: 0, bloqueados: 0 },
    '/api/conversas/7/participantes': {
      participantes: [], sou_dono: true, sou_participante: true, eu: 1,
      convidaveis: [{ id: 5, nome: 'Rodrigo', estado: 'offline' }],
      transferiveis: [{ id: 5, nome: 'Rodrigo', estado: 'ausente' }],
    },
    '/api/conversas/7': { ...CONVERSA },
    '/api/conversas?': [{ ...CONVERSA, atendente_estado: 'offline' }],
    '/api/conversas/buscar-empresa': { itens: [] },
    '/api/times': [{ id: 3, nome: 'Financeiro', qtd_membros: 9 }],
    '/api/classificacoes': [],
  }
}

async function assentar(w, voltas = 6) {
  for (let i = 0; i < voltas; i++) {
    await new Promise((r) => setTimeout(r, 0))
    await w.vm.$nextTick()
  }
}

async function aberta(extra = {}) {
  respostas['/api/conversas/7'] = { ...CONVERSA, ...extra }
  const w = mount(CaixaDeEntrada)
  await assentar(w)
  await w.vm.abrir(7)
  await assentar(w)
  return w
}

const botao = (w, texto) => w.findAll('button').find((b) => b.text().trim() === texto)
const postado = (fim) => posts.filter((p) => p.rota.endsWith(fim))

beforeEach(() => { respostas = estadoPadrao(); posts = []; gets = [] })

describe('22 — a aba Time', () => {
  it('existe, e pede as conversas dos MEUS times', async () => {
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    const aba = w.findAll('.abas__aba').find((b) => b.text() === 'Time')
    expect(aba, 'a aba Time não está na tela').toBeTruthy()
    gets = []
    await aba.trigger('click')
    await assentar(w)
    expect(gets.some((g) => g.includes('meus_times=true'))).toBe(true)
  })

  it('vazia, diz o motivo dela', async () => {
    respostas['/api/conversas?'] = []
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    await w.findAll('.abas__aba').find((b) => b.text() === 'Time').trigger('click')
    await assentar(w)
    expect(w.text()).toContain('Nenhuma conversa sem dono nos times de que você faz parte')
  })

  /* 🔵 25/09: *"o filtro dele pode ter filtro por times que a pessoa estiver
     inserida"*. */
  it('com dois times meus, filtra por um deles e mostra de qual é cada conversa', async () => {
    respostas['/api/times'] = [
      { id: 3, nome: 'Financeiro', qtd_membros: 2, sou_membro: true },
      { id: 4, nome: 'Suporte', qtd_membros: 2, sou_membro: true },
      { id: 5, nome: 'Vendas', qtd_membros: 2, sou_membro: false },
    ]
    respostas['/api/conversas?'] = [{ ...CONVERSA, atendente_id: null, atendente_nome: null, time_nome: 'Suporte' }]
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    await w.findAll('.abas__aba').find((b) => b.text() === 'Time').trigger('click')
    await assentar(w)
    const opcoes = w.findAll('.campo--time option').map((o) => o.text())
    expect(opcoes).toEqual(['Todos os meus times', 'Financeiro', 'Suporte'])
    expect(w.find('.conversa__marcas').text()).toContain('Suporte')
    gets = []
    await w.find('.campo--time select').setValue('4')
    await assentar(w)
    expect(gets.some((g) => g.includes('meus_times=true') && g.includes('time_id=4'))).toBe(true)
  })

  it('com um time só, não há seletor', async () => {
    respostas['/api/times'] = [{ id: 3, nome: 'Financeiro', qtd_membros: 2, sou_membro: true }]
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    await w.findAll('.abas__aba').find((b) => b.text() === 'Time').trigger('click')
    await assentar(w)
    expect(w.find('.campo--time').exists()).toBe(false)
  })
})

describe('17 — o estado de quem responde', () => {
  it('a lista pinta a bolinha do dono', async () => {
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    expect(w.find('.conversas__item .estado-bolinha').exists()).toBe(true)
  })

  it('o cabeçalho diz o estado em TEXTO', async () => {
    const w = await aberta()
    expect(w.text()).toContain('· em pausa')
  })

  it('convidar e transferir mostram o estado de cada um', async () => {
    const w = await aberta()
    await botao(w, 'Convidar').trigger('click')
    await assentar(w)
    expect(w.text()).toContain('fora do expediente')
    await botao(w, 'Cancelar').trigger('click')
    await botao(w, 'Transferir').trigger('click')
    await assentar(w)
    const opcao = w.findAll('option').find((o) => o.text().startsWith('Rodrigo'))
    expect(opcao.text()).toBe('Rodrigo — em pausa')
  })
})

describe('21 — o recado vira nota', () => {
  it('convidar com recado grava a nota interna', async () => {
    const w = await aberta()
    await botao(w, 'Convidar').trigger('click')
    await assentar(w)
    await w.find('.modal input[type="checkbox"]').setValue(true)
    const campo = w.findAll('.modal input.campo__entrada')[0]
    await campo.setValue('ver a placa ABC1D23')
    await w.findAll('.modal button').find((b) => b.text().startsWith('Convidar')).trigger('click')
    await assentar(w)
    expect(postado('/convidar')).toHaveLength(1)
    const nota = postado('/nota')
    expect(nota).toHaveLength(1)
    expect(nota[0].corpo.texto).toBe('Chamou Rodrigo para a conversa. Recado: ver a placa ABC1D23')
  })

  it('convidar SEM recado não cria nota', async () => {
    const w = await aberta()
    await botao(w, 'Convidar').trigger('click')
    await assentar(w)
    await w.find('.modal input[type="checkbox"]').setValue(true)
    await w.findAll('.modal button').find((b) => b.text().startsWith('Convidar')).trigger('click')
    await assentar(w)
    expect(postado('/nota')).toHaveLength(0)
  })

  it('o resumo da transferência diz onde fica', async () => {
    const w = await aberta()
    await botao(w, 'Transferir').trigger('click')
    await assentar(w)
    expect(w.text()).toContain('Fica na conversa como nota interna')
  })
})

describe('16 — editar e apagar a MINHA mensagem', () => {
  const balaoDe = (w, id) => w.findAll('.balao').find((b) => b.text().includes(`mensagem ${id}`))

  it('recente e minha: editar e apagar; de outra pessoa: nenhum', async () => {
    const w = await aberta({ mensagens: [mensagem(1), mensagem(2, { autor: 2 })] })
    expect(balaoDe(w, 1).find('[aria-label="Editar mensagem"]').exists()).toBe(true)
    expect(balaoDe(w, 1).find('[aria-label="Apagar para todos"]').exists()).toBe(true)
    expect(balaoDe(w, 2).find('[aria-label="Editar mensagem"]').exists()).toBe(false)
    expect(balaoDe(w, 2).find('[aria-label="Apagar para todos"]').exists()).toBe(false)
  })

  it('passados 15 minutos, só apagar', async () => {
    const w = await aberta({ mensagens: [mensagem(3, { idade: 20 })] })
    expect(balaoDe(w, 3).find('[aria-label="Editar mensagem"]').exists()).toBe(false)
    expect(balaoDe(w, 3).find('[aria-label="Apagar para todos"]').exists()).toBe(true)
  })

  it('mensagem do cliente não se edita', async () => {
    const w = await aberta({ mensagens: [mensagem(4, { direcao: 'entrada', autor: null })] })
    expect(balaoDe(w, 4).find('[aria-label="Editar mensagem"]').exists()).toBe(false)
  })

  it('editar manda o texto novo', async () => {
    const w = await aberta({ mensagens: [mensagem(1)] })
    await balaoDe(w, 1).find('[aria-label="Editar mensagem"]').trigger('click')
    await assentar(w)
    await w.find('.modal textarea').setValue('texto corrigido')
    await botao(w, 'Salvar').trigger('click')
    await assentar(w)
    expect(postado('/editar')[0].corpo).toEqual({ mensagem_id: 1, texto: 'texto corrigido' })
  })

  it('apagar pergunta antes, e só então manda', async () => {
    const w = await aberta({ mensagens: [mensagem(1)] })
    await balaoDe(w, 1).find('[aria-label="Apagar para todos"]').trigger('click')
    await assentar(w)
    expect(postado('/apagar')).toHaveLength(0)
    await w.vm.confirmar()
    await assentar(w)
    expect(postado('/apagar')[0].corpo).toEqual({ mensagem_id: 1 })
  })
})

describe('11 — bloquear pelo painel', () => {
  it('bloquear pergunta antes, e só então manda', async () => {
    const w = await aberta()
    await botao(w, 'Bloquear').trigger('click')
    await assentar(w)
    expect(postado('/bloquear')).toHaveLength(0)
    await w.vm.confirmar()
    await assentar(w)
    expect(postado('/bloquear')).toHaveLength(1)
  })

  it('bloqueada: a faixa diz, o Bloquear some, e Desbloquear manda', async () => {
    const w = await aberta({ bloqueio: { id: 1, bloqueado_por_nome: 'Teste' } })
    expect(w.text()).toContain('Número bloqueado pelo painel')
    expect(botao(w, 'Bloquear')).toBeFalsy()
    await botao(w, 'Desbloquear').trigger('click')
    await assentar(w)
    expect(postado('/desbloquear')).toHaveLength(1)
  })

  it('grupo não oferece bloquear', async () => {
    const w = await aberta({ tipo: 'grupo', grupo_jid: '1203@g.us', telefone_e164: null })
    expect(botao(w, 'Bloquear')).toBeFalsy()
  })

  it('com bloqueados, o placar dá acesso a eles', async () => {
    respostas['/api/conversas/resumo'].bloqueados = 2
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    const acesso = botao(w, 'Bloqueados (2)')
    expect(acesso, 'o acesso a Bloqueados não está na tela').toBeTruthy()
    gets = []
    await acesso.trigger('click')
    await assentar(w)
    expect(gets.some((g) => g.includes('bloqueados=true'))).toBe(true)
  })

  it('sem bloqueados, o acesso não aparece', async () => {
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    expect(w.text()).not.toContain('Bloqueados (')
  })
})

describe('o defeito de 07/08: classificação negada não apaga os times', () => {
  /* 🔴 A Caixa pedia times e classificações num Promise.all; o 403 da segunda
     derrubava a primeira, e o atendente via "Transferir" sem time nenhum. */
  it('com classificações negadas, o Transferir mostra os times', async () => {
    respostas['/api/classificacoes'] = 'NEGADO'
    const w = await aberta()
    await botao(w, 'Transferir').trigger('click')
    await assentar(w)
    const opcoes = w.findAll('option').map((o) => o.text())
    expect(opcoes.some((t) => t.startsWith('Financeiro')), opcoes.join(' | ')).toBe(true)
  })
})

describe('Plano 2 (25/09) — só marca lida o que foi visto', () => {
  function aba(escondida) {
    Object.defineProperty(document, 'hidden', { value: escondida, configurable: true })
  }

  /* 🆕 09/12 (Bloco 1, aba oculta não consulta): a releitura de 8 s NÃO
     ACONTECE MAIS com a aba escondida -- antes ela ia com `ler=false`. A regra
     de 25/09 ("só marca lida o que foi visto") fica mais forte, não mais
     fraca: escondida, nada é pedido e nada é marcado. Ao voltar, marca. */
  it('com a aba escondida, nada é relido nem marcado como lida; ao voltar, marca', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
    try {
      aba(false)
      const w = await aberta()
      aba(true)
      gets = []
      vi.advanceTimersByTime(24000)
      await assentar(w)
      expect(gets.filter((g) => g.startsWith('/api/conversas/7')),
        'com a aba escondida a conversa não pode ser pedida').toEqual([])
      expect(gets).not.toContain('/api/conversas/7?ler=true')
      gets = []
      aba(false)
      document.dispatchEvent(new Event('visibilitychange'))
      await assentar(w)
      expect(gets).toContain('/api/conversas/7?ler=true')
    } finally {
      aba(false)
      vi.useRealTimers()
    }
  })
})

/* 🔵 30/09 — a linha da lista e o "está em andamento" dele:
   *"Se o grupo já está aberto e com alguém... deveria entrar pelo botão de
   entrar"*, e *"parece que tem duas conversas"* (a encerrada ao lado da viva). */
describe('30/09 — Entrar na linha, e a viva no lugar de reabrir', () => {
  it('conversa EM ANDAMENTO com dono oferece "Entrar", não "Assumir", e entra sem assumir', async () => {
    // A lista padrão já é uma conversa com dono (atendente_id 1, estado humano).
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    expect(botao(w, 'Entrar'), 'faltou o botão Entrar na conversa com dono').toBeTruthy()
    expect(botao(w, 'Assumir'), 'conversa com dono não pode oferecer Assumir').toBeFalsy()
    await botao(w, 'Entrar').trigger('click')
    await assentar(w)
    expect(postado('/api/conversas/7/entrar').length, 'o clique tem de entrar como participante').toBe(1)
    expect(postado('/api/conversas/7/assumir').length, 'não pode assumir').toBe(0)
  })

  it('conversa ENCERRADA com uma viva do mesmo grupo leva à aberta, e não oferece Reabrir', async () => {
    respostas['/api/conversas?'] = [
      { ...CONVERSA, id: 8, estado: 'resolvida', atendente_id: 2, atendente_nome: 'Outra', conversa_viva_id: 9 },
    ]
    respostas['/api/conversas/9'] = { ...CONVERSA, id: 9, estado: 'humano' }
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    expect(botao(w, 'Ir para a aberta'), 'faltou o atalho para a conversa viva').toBeTruthy()
    expect(botao(w, 'Reabrir'), 'com viva, reabrir só erraria no índice').toBeFalsy()
    gets = []
    await botao(w, 'Ir para a aberta').trigger('click')
    await assentar(w)
    expect(gets.some((g) => g.startsWith('/api/conversas/9')), 'tem de abrir a conversa viva').toBe(true)
  })

  it('conversa ENCERRADA sem viva mantém o "Reabrir" de sempre', async () => {
    respostas['/api/conversas?'] = [
      { ...CONVERSA, id: 8, estado: 'resolvida', atendente_id: null, atendente_nome: null, conversa_viva_id: null },
    ]
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    expect(botao(w, 'Reabrir'), 'sem viva, reabrir continua sendo a ação').toBeTruthy()
    expect(botao(w, 'Ir para a aberta')).toBeFalsy()
  })
})
