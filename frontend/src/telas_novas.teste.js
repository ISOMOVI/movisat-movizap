/**
 * @vitest-environment jsdom
 *
 * As duas telas de 28/08 ABREM? — CFG_6.1 Atalhos e CFG_7.1 Geral.
 *
 * 🚨 SUITE VERDE NÃO PROVA QUE A TELA ABRE (`M9`). Hoje mesmo, três cortes de
 * texto deixaram markup inválido em três telas com 75 verdes -- porque nenhum
 * teste as montava. Estas duas nasceram hoje e ninguém as tinha montado.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'

let respostas
let puts
let blobs = []

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      const chave = Object.keys(respostas)
        .filter((k) => rota.startsWith(k))
        .sort((a, b) => b.length - a.length)[0]
      return Promise.resolve(chave ? respostas[chave] : {})
    },
    put: (rota, corpo) => { puts.push({ rota, corpo }); return Promise.resolve(respostas[rota] || {}) },
    post: () => Promise.resolve({ ok: true }),
    del: () => Promise.resolve({ ok: true }),
  },
  pedirBlob: (rota) => { blobs.push(rota); return Promise.resolve(new Blob()) },
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {} }),
  useRouter: () => ({ replace: () => {}, push: () => {} }),
  RouterLink: { template: '<a><slot /></a>' },
}))

vi.mock('./estado/sessao.js', () => ({
  sessao: { nome: 'Fulano de Tal', telas: [], owner: false },
  sair: () => {},
}))

import Atalhos from './telas/Atalhos.vue'
import Geral from './telas/Geral.vue'
import MinhaConta from './telas/MinhaConta.vue'

const CATALOGO = [
  { acao: 'proxima', tela: 'WhatsApp', padrao: 'j',
    descricao: 'Próxima conversa', perigo: false },
  { acao: 'assumir', tela: 'WhatsApp', padrao: 'a',
    descricao: 'Assumir a conversa aberta', perigo: true,
    aviso: 'Assume na hora, sem perguntar.' },
  { acao: 'email_arquivar', tela: 'E-mail', padrao: 'e',
    descricao: 'Arquivar a mensagem aberta', perigo: true,
    aviso: 'Arquiva na hora, sem perguntar.' },
]

function estadoPadrao() {
  return {
    '/api/eu/atalhos': {
      ligados: false,
      teclas: { proxima: 'j', assumir: 'a', email_arquivar: 'e' },
      catalogo: CATALOGO,
    },
    '/api/config/jornada': { jornada_ativa: false },
    '/api/eu/perfil': {
      id: 7, nome: 'Fulano de Tal', login: 'fulano',
      email: 'fulano@movisat.com.br', perfil: 'atendimento',
      estado: 'disponivel', tem_foto: false, fuso: 'America/Sao_Paulo',
      max_conversas: null, ativo: true, enviar_com_enter: false,
      estados_possiveis: ['disponivel', 'ausente', 'offline'],
    },
  }
}

async function assentar(w, voltas = 5) {
  for (let i = 0; i < voltas; i++) {
    await new Promise((r) => setTimeout(r, 0))
    await w.vm.$nextTick()
  }
}

beforeEach(() => { respostas = estadoPadrao(); puts = [] })

describe('CFG_6.1 — Atalhos', () => {
  it('a tela abre e mostra as ações agrupadas por tela', async () => {
    const w = mount(Atalhos)
    await assentar(w)
    expect(w.text()).toContain('Atalhos de teclado')
    expect(w.text()).toContain('WhatsApp')
    expect(w.text()).toContain('E-mail')
    expect(w.text()).toContain('Próxima conversa')
  })

  it('🚨 nasce DESLIGADO e a tela diz isso', async () => {
    const w = mount(Atalhos)
    await assentar(w)
    expect(w.text()).toContain('desligados')
    expect(w.find('input[type="checkbox"]').element.checked).toBe(false)
  })

  it('avisa que há atalhos que agem sem perguntar ANTES de ligar', async () => {
    const w = mount(Atalhos)
    await assentar(w)
    expect(w.text()).toContain('agem sem perguntar')
    expect(w.text()).toContain('age direto')
  })

  it('ligar chama a rota', async () => {
    respostas['/api/eu/atalhos/ligados'] = {
      ligados: true, teclas: { proxima: 'j' }, catalogo: CATALOGO,
    }
    const w = mount(Atalhos)
    await assentar(w)
    await w.find('input[type="checkbox"]').trigger('change')
    await assentar(w)
    expect(puts.some((p) => p.rota.endsWith('/ligados') && p.corpo.ligados === true)).toBe(true)
  })
})

describe('CFG_7.1 — Geral', () => {
  it('a tela abre com os dois interruptores', async () => {
    const w = mount(Geral)
    await assentar(w)
    expect(w.text()).toContain('jornada dos atendentes')
    expect(w.text()).toContain('Pedir nota de 1 a 5')
  })

  it('🚨 a avaliação aparece TRAVADA, dizendo o que falta', async () => {
    const w = mount(Geral)
    await assentar(w)
    const caixas = w.findAll('input[type="checkbox"]')
    const travada = caixas.find((c) => c.attributes('disabled') !== undefined)
    expect(travada).toBeTruthy()
    expect(w.text()).toContain('ainda não existe no atendimento')
  })

  it('a jornada liga pela rota', async () => {
    respostas['/api/config/jornada'] = { jornada_ativa: false }
    const w = mount(Geral)
    await assentar(w)
    const jornada = w.findAll('input[type="checkbox"]')
      .find((c) => c.attributes('disabled') === undefined)
    await jornada.trigger('change')
    await assentar(w)
    expect(puts.some((p) => p.rota === '/api/config/jornada')).toBe(true)
  })
})

/* ==========================================================================
   CFG_10.1 — Minha conta (17/09).

   🚨 MONTA DE VERDADE, porque foi assim que se descobriu, em 28/08, que duas
   telas novas tinham markup quebrado com a suíte inteira verde.
   ========================================================================== */
describe('CFG_10.1 — Minha conta', () => {
  it('abre e mostra os quatro blocos', async () => {
    const w = mount(MinhaConta)
    await assentar(w)
    expect(w.text()).toContain('Como você está')
    expect(w.text()).toContain('Sua foto')
    expect(w.text()).toContain('Como você envia')
    expect(w.text()).toContain('Seus dados')
  })

  it('🚨 mostra o RÓTULO, não o valor do banco', async () => {
    /* `nao_perturbe` é o que o CHECK aceita; quem atende lê "Não perturbe".
       Mostrar nome de coluna na tela foi erro real em outras telas. */
    const w = mount(MinhaConta)
    await assentar(w)
    expect(w.text()).toContain('Em pausa')
    expect(w.text()).toContain('Fora do expediente')
    // 🔵 19/10: o "Não perturbe" saiu (068). O teste passou a cobrar a
    // AUSÊNCIA dele, que é o que ele pediu, e segue cobrando que nenhum valor
    // de banco vaze para a tela.
    expect(w.text()).not.toContain('Não perturbe')
    expect(w.text()).not.toContain('nao_perturbe')
  })

  it('trocar de estado chama a rota de "eu"', async () => {
    const w = mount(MinhaConta)
    await assentar(w)
    const pausa = w.findAll('button').find((b) => b.text().includes('Em pausa'))
    await pausa.trigger('click')
    await assentar(w)
    const chamada = puts.find((p) => p.rota === '/api/eu/estado')
    expect(chamada).toBeTruthy()
    expect(chamada.corpo).toEqual({ estado: 'ausente' })
  })

  it('sem foto, cai nas iniciais do nome', async () => {
    const w = mount(MinhaConta)
    await assentar(w)
    expect(w.find('img').exists()).toBe(false)
    expect(w.text()).toContain('FT')          // Fulano de Tal
  })

  it('com foto, desenha a imagem do atendente', async () => {
    respostas['/api/eu/perfil'] = { ...estadoPadrao()['/api/eu/perfil'], tem_foto: true }
    const w = mount(MinhaConta)
    await assentar(w)
    /* 🆕 09/12: a trava prendia o DEFEITO -- `<img src="/api/atendentes/7/foto">`
       volta 401 no navegador (a rota exige `Bearer` e `src` não manda
       cabeçalho; latente porque 0 de 9 atendentes tinha foto). Agora a foto
       é pedida COM o token (`pedirBlob`) e a imagem recebe o endereço local. */
    const antes = URL.createObjectURL
    URL.createObjectURL = () => 'blob:foto-7'
    blobs = []
    try {
      const w2 = mount(MinhaConta)
      await assentar(w2)
      expect(blobs).toContain('/api/atendentes/7/foto')
      const img = w2.find('img')
      expect(img.exists()).toBe(true)
      expect(img.attributes('src')).toBe('blob:foto-7')
    } finally {
      URL.createObjectURL = antes
    }
  })

  it('o tipo de envio usa a MESMA rota da CFG_6.1', async () => {
    /* Espelho, não cópia: duas portas para o mesmo quarto. */
    const w = mount(MinhaConta)
    await assentar(w)
    await w.find('input[type="checkbox"]').trigger('change')
    await assentar(w)
    expect(puts.some((p) => p.rota === '/api/eu/enviar-com-enter')).toBe(true)
  })
})
