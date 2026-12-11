// @vitest-environment jsdom
/* 10/12, dele: emojis e figurinhas no chat do WhatsApp com a MESMA base do
   interno, e *"atenção as caixas aparecendo atrás de abas ou páginas"* /
   *"texto do botão da figurinha está cortado"*. Escrito ANTES do conserto. */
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


/* O seletor real carrega o emoji-mart por import dinâmico; aqui ele é dublado
   na borda (o pacote), e o que se prova é a POSIÇÃO e quem o abre. */
vi.mock('emoji-mart', () => ({ Picker: class { constructor() { return document.createElement('div') } } }))
vi.mock('@emoji-mart/data/sets/15/google.json', () => ({ default: {} }))
vi.mock('@emoji-mart/data/i18n/pt.json', () => ({ default: {} }))

import ColecaoDeFigurinhas from './componentes/ColecaoDeFigurinhas.vue'
import SeletorEmoji from './componentes/SeletorEmoji.vue'

beforeEach(() => { respostas = estadoPadrao(); posts = []; removidos = [] })

const px = (v) => Number(String(v || '').replace('px', ''))

describe('as caixas flutuantes ficam POR CIMA e DENTRO da tela', () => {
  it('🚨 o painel de figurinhas sai do contêiner (vai para o body) e cabe na tela', async () => {
    window.innerWidth = 390; window.innerHeight = 844
    respostas['/api/figurinhas'] = { figurinhas: [] }
    const w = mount(ColecaoDeFigurinhas, { attachTo: document.body })
    await w.find('.fig__botao').trigger('click')
    await assentar(w)
    const painel = document.body.querySelector(':scope > .fig__painel')
    expect(painel, 'o painel no body, fora de qualquer contêiner').toBeTruthy()
    expect(painel.style.position).toBe('fixed')
    expect(px(painel.style.left)).toBeGreaterThanOrEqual(8)
    expect(px(painel.style.left) + px(painel.style.width)).toBeLessThanOrEqual(390 - 8)
    w.unmount()
  })

  it('o painel de figurinhas fecha no toque fora dele', async () => {
    respostas['/api/figurinhas'] = { figurinhas: [] }
    const w = mount(ColecaoDeFigurinhas, { attachTo: document.body })
    await w.find('.fig__botao').trigger('click')
    await assentar(w)
    document.body.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    await assentar(w)
    expect(document.body.querySelector('.fig__painel')).toBeFalsy()
    w.unmount()
  })

  it('o seletor de emoji com âncora sai para o body e é `fixed`', async () => {
    window.innerWidth = 390; window.innerHeight = 844
    const ancora = document.createElement('button')
    ancora.getBoundingClientRect = () => ({ left: 300, right: 340, top: 700, bottom: 740, width: 40, height: 40 })
    const w = mount(SeletorEmoji, { props: { ancora }, attachTo: document.body })
    await assentar(w)
    const caixa = document.body.querySelector(':scope > .seletor-emoji')
    expect(caixa).toBeTruthy()
    expect(caixa.style.position).toBe('fixed')
    expect(px(caixa.style.left) + px(caixa.style.width)).toBeLessThanOrEqual(390 - 8)
    w.unmount()
  })
})

describe('o emoji no WhatsApp, com a base do interno', () => {
  it('o compositor tem o botão Emoji À VISTA e ele abre o MESMO seletor', async () => {
    respostas['/api/conversas/7'] = { ...CONVERSA, atendente_id: 1, estado: 'humano' }
    respostas['/api/conversas/7/participantes'] = { participantes: [], convidaveis: [], sou_dono: true, sou_participante: true }
    const w = mount(CaixaDeEntrada, { attachTo: document.body })
    await assentar(w)
    await w.vm.abrir(7)
    await assentar(w)
    const emoji = w.find('.emoji-caixa button[aria-label="Emoji"]')
    expect(emoji.exists(), 'botão Emoji fora do "+"').toBe(true)
    await emoji.trigger('click')
    await assentar(w)
    expect(w.findComponent(SeletorEmoji).exists()).toBe(true)
    expect(w.findComponent(SeletorEmoji).props('ancora')).toBeTruthy()
    w.unmount()
  })
})