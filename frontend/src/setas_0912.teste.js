// @vitest-environment jsdom
/* As SETAS do teclado no campo de texto (09/12/2026).
   🔵 Dele: *"no chat interno as setas de direção do windows não conseguem
   andar nas linhas, veja pois precisam, interno e externo chats"*.
   📏 Causa medida: no `ChatInterno.vue` o campo declarava
   `@keydown.down.prevent` / `@keydown.up.prevent` -- o `.prevent` cancela a
   seta SEMPRE, antes de `andarNaLista` saber se a lista do `@` está aberta.
   A Caixa já cancelava só com a lista aberta; o teste dela prende isso.
   🚨 Escrito ANTES do conserto (M17.1). */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

let respostas

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      const chave = Object.keys(respostas)
        .filter((k) => rota.startsWith(k))
        .sort((a, b) => b.length - a.length)[0]
      return Promise.resolve(chave ? JSON.parse(JSON.stringify(respostas[chave])) : {})
    },
    post: () => Promise.resolve({ ok: true }),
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
  RouterLink: { template: '<a><slot /></a>' },
}))

vi.mock('./estado/sessao.js', async () => {
  const { computed, ref } = await import('vue')
  return {
    sessao: { nome: 'Teste', usuario: { id: 1, nome: 'Teste' }, telas: [], owner: false, iniciadaEm: 0 },
    codigosPermitidos: ref(new Set(['ATD_1.2', 'CAD_1.2', 'ATD_6.1'])),
    autenticado: computed(() => true),
    sair: () => {},
  }
})

import ChatInterno from './telas/ChatInterno.vue'
import CaixaDeEntrada from './telas/CaixaDeEntrada.vue'

if (!URL.createObjectURL) URL.createObjectURL = () => 'blob:falso'
if (!URL.revokeObjectURL) URL.revokeObjectURL = () => {}

const CONVERSA = {
  id: 7, tipo: 'direta', telefone_e164: '+5599900000007', nome_whatsapp: 'Cliente',
  contato_id: null, contato_nome: null, atendente_id: 1, atendente_nome: 'Teste',
  atendente_estado: 'ausente', canal_nome: 'Atendimento', estado: 'humano',
  mensagens: [], tem_anteriores: false, janela: 40, empresa: null, bitrix: null,
  candidatos: [], bloqueio: null,
}

function base() {
  return {
    '/api/eu/atalhos': { ligados: false, teclas: {}, catalogo: [], enviar_com_enter: false },
    '/api/chat/salas/1': { mensagens: [] },
    '/api/chat/salas/9/membros': {
      membros: [{ atendente_id: 5, nome: 'Rodrigo', sou_eu: false },
                { atendente_id: 7, nome: 'Claudia', sou_eu: false }],
    },
    '/api/chat/salas/9': { mensagens: [] },
    '/api/chat/salas': {
      salas: [{ id: 1, tipo: 'direta', com: 'Erika', com_estado: 'disponivel', nao_lidas: 0 },
              { id: 9, tipo: 'grupo', nome: 'Financeiro', nao_lidas: 0 }],
      contatos: [{ id: 5, nome: 'Rodrigo' }, { id: 7, nome: 'Claudia' }],
    },
    '/api/conversas/resumo': { conversas: 1, sem_dono: 0, eventos_pendentes: 0, bloqueados: 0 },
    '/api/conversas/7/participantes': {
      participantes: [], sou_dono: true, sou_participante: true, eu: 1,
      convidaveis: [], transferiveis: [],
    },
    '/api/conversas/7': { ...CONVERSA },
    '/api/conversas?': [{ ...CONVERSA }],
    '/api/times': [],
    '/api/classificacoes': [],
  }
}

beforeEach(() => { respostas = base() })

function seta(el, key) {
  const ev = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true })
  el.dispatchEvent(ev)
  return ev.defaultPrevented
}

async function salaInterna(rotulo) {
  const t = mount(ChatInterno)
  await flushPromises()
  await t.findAll('.ci__sala').find((b) => b.text().includes(rotulo)).trigger('click')
  await flushPromises()
  return t
}

describe('chat interno: as setas andam nas linhas', () => {
  it('sem a lista do @, ↑ ↓ ← → NÃO são canceladas', async () => {
    const t = await salaInterna('Erika')
    const campo = t.get('textarea')
    campo.element.value = 'linha um\nlinha dois\nlinha três'
    await campo.trigger('input')
    for (const k of ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight']) {
      expect(seta(campo.element, k), k).toBe(false)
    }
  })

  it('com a lista do @ aberta, ↓ continua escolhendo a pessoa (e é cancelada)', async () => {
    const t = await salaInterna('Financeiro')
    const campo = t.get('textarea')
    campo.element.value = 'oi @'
    campo.element.selectionStart = 4
    await campo.trigger('input')
    await flushPromises()
    const antes = t.findAll('[role="option"], .ci__arroba li, .arroba__item')
    expect(seta(campo.element, 'ArrowDown')).toBe(true)
    // a lista segue aberta depois da seta
    expect(t.findAll('[role="option"], .ci__arroba li, .arroba__item').length).toBe(antes.length)
  })
})

describe('caixa (chat externo): as setas andam nas linhas', () => {
  it('sem a lista do @, ↑ ↓ ← → NÃO são canceladas', async () => {
    const w = mount(CaixaDeEntrada)
    await flushPromises()
    await w.vm.abrir(7)
    await flushPromises()
    const campo = w.findAll('textarea').find((x) => (x.attributes('placeholder') || '').startsWith('Escreva'))
    expect(campo, 'compositor não encontrado').toBeTruthy()
    campo.element.value = 'linha um\nlinha dois'
    await campo.trigger('input')
    await flushPromises()
    for (const k of ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight']) {
      expect(seta(campo.element, k), k).toBe(false)
    }
  })
})
