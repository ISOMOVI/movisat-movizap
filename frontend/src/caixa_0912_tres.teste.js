// @vitest-environment jsdom
/* 09/12, três pedidos dele, escritos ANTES do conserto (M17.1):
   1. a etiqueta de data vira DIVISOR (rótulo preenchido, letra branca);
   2. "Encerrar para todos" só na aba Time, com recorte "Encerradas";
   3. silenciar GRUPO, por pessoa, pelo cabeçalho e pelas informações do grupo. */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

let respostas
let posts
let removidos

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      const chave = Object.keys(respostas)
        .filter((k) => rota.startsWith(k))
        .sort((a, b) => b.length - a.length)[0]
      return Promise.resolve(chave ? respostas[chave] : {})
    },
    post: (rota, corpo) => { posts.push({ rota, corpo }); return Promise.resolve({ ok: true }) },
    put: () => Promise.resolve({ ok: true }),
    del: (rota) => { removidos.push(rota); return Promise.resolve({ ok: true }) },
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

const CONVERSA = {
  id: 7, tipo: 'direta', telefone_e164: '+5518998116168', nome_whatsapp: 'Cliente Teste',
  contato_id: null, contato_nome: null, atendente_id: null, atendente_nome: null,
  canal_nome: 'Atendimento', estado: 'fila', mensagens: [], tem_anteriores: false,
  janela: 40, empresa: null, bitrix: null, candidatos: [], time_nome: 'Suporte',
}
const GRUPO = { ...CONVERSA, tipo: 'grupo', grupo_nome: 'Grupo Teste', telefone_e164: null }

function estadoPadrao() {
  return {
    '/api/conversas/resumo': { conversas: 1, sem_dono: 1, eventos_pendentes: 0 },
    '/api/conversas/7/participantes': { participantes: [], convidaveis: [], sou_dono: false, sou_participante: false },
    '/api/conversas/7/silencio': { silenciada: false, ate: null },
    '/api/conversas/7': { ...CONVERSA },
    '/api/conversas?': [{ ...CONVERSA }],
    '/api/time/encerradas': [{ id: 7, nome: 'Cliente Teste', time_nome: 'Suporte',
                               encerrada_por: 'Erika', encerrada_em: '2026-12-09T12:00:00-03:00' }],
    '/api/times': [],
    '/api/classificacoes': [],
    '/api/chat/salas': { salas: [], contatos: [] },
    '/api/historico': [],
  }
}

async function assentar(w, voltas = 6) {
  for (let i = 0; i < voltas; i++) {
    await new Promise((r) => setTimeout(r, 0))
    await w.vm.$nextTick()
  }
}
const botao = (w, texto) => w.findAll('button').find((b) => b.text().includes(texto))

beforeEach(() => { respostas = estadoPadrao(); posts = []; removidos = [] })

describe('1. divisor de data', () => {
  for (const arq of ['CaixaDeEntrada.vue', 'ChatInterno.vue']) {
    it(`${arq}: o rótulo do dia é preenchido com o acento e letra branca`, () => {
      const fonte = readFileSync(resolve(__dirname, 'telas', arq), 'utf-8')
      const regra = fonte.match(/\.diario__marca\s*\{([^}]*)\}/)
      expect(regra, 'regra .diario__marca').toBeTruthy()
      expect(regra[1]).toContain('background: var(--acento)')
      expect(regra[1]).toContain('color: var(--acento-texto)')
      expect(regra[1]).not.toContain('lowercase')
    })
  }
})

describe('2. Encerrar para todos, só na aba Time', () => {
  it('fora do Time continua "Concluir atendimento"', async () => {
    // A conversa é MINHA (é quando o "Concluir" aparece hoje).
    respostas['/api/conversas/7'] = { ...CONVERSA, atendente_id: 1, estado: 'humano' }
    respostas['/api/conversas/7/participantes'] = { participantes: [], convidaveis: [], sou_dono: true, sou_participante: true }
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    await w.vm.abrir(7)
    await assentar(w)
    expect(botao(w, 'Concluir atendimento')).toBeTruthy()
    expect(botao(w, 'Encerrar para todos')).toBeFalsy()
  })

  it('no Time o botão vira "Encerrar para todos" e manda para_todos', async () => {
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    w.vm.filtro = 'time'
    await assentar(w)
    await w.vm.abrir(7)
    await assentar(w)
    await botao(w, 'Encerrar para todos').trigger('click')
    await assentar(w)
    const confirma = w.find('.modal__acoes').findAll('button').find((b) => b.text().includes('Encerrar para todos'))
    expect(confirma, 'confirmação no modal').toBeTruthy()
    await confirma.trigger('click')
    await assentar(w)
    const p = posts.find((x) => x.rota === '/api/conversas/7/encerrar')
    expect(p).toBeTruthy()
    expect(p.corpo.para_todos).toBe(true)
  })

  it('o recorte "Encerradas" mostra quem encerrou', async () => {
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    w.vm.filtro = 'time'
    await assentar(w)
    await botao(w, 'Encerradas').trigger('click')
    await assentar(w)
    expect(w.text()).toContain('encerrada por Erika')
  })
})

describe('3. silenciar grupo', () => {
  it('pelas informações do grupo: silencia por 8 horas e reativa', async () => {
    respostas['/api/conversas/7'] = { ...GRUPO }
    respostas['/api/conversas?'] = [{ ...GRUPO }]
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    await w.vm.abrir(7)
    await assentar(w)
    await botao(w, 'Informações do grupo').trigger('click')
    await assentar(w)
    await botao(w, '8 horas').trigger('click')
    await assentar(w)
    const p = posts.find((x) => x.rota === '/api/conversas/7/silenciar')
    expect(p && p.corpo.prazo).toBe('8h')
    expect(w.find('.grupo-info').text()).toContain('silenciad')
    await botao(w, 'Reativar notificações').trigger('click')
    await assentar(w)
    expect(removidos).toContain('/api/conversas/7/silenciar')
  })

  it('o cabeçalho do grupo tem o atalho de silenciar', async () => {
    respostas['/api/conversas/7'] = { ...GRUPO }
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    await w.vm.abrir(7)
    await assentar(w)
    expect(w.find('[aria-label="Silenciar notificações do grupo"]').exists()).toBe(true)
  })

  it('a lista marca a conversa silenciada', async () => {
    respostas['/api/conversas?'] = [{ ...GRUPO, silenciada: true }]
    const w = mount(CaixaDeEntrada)
    await assentar(w)
    expect(w.find('.conversa__mudo').exists()).toBe(true)
  })
})
