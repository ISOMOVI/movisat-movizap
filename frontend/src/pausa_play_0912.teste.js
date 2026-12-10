// @vitest-environment jsdom
/* ============================================================================
   🆕 09/12 — PAUSA ATÉ O PLAY. Dele: *"até que o usuário volte e dê o play
   novamente, quando voltar para o movizap, não consegue trocar de aba sem dar
   o play"*. E a pausa da Minha conta é a MESMA pausa (uma palavra, um
   comportamento). Escrito ANTES do código (M17.1).
   ============================================================================ */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ jornada: {}, enviados: [] }))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (url) => {
      if (url.startsWith('/api/eu/jornada')) return Promise.resolve({ ...estado.jornada })
      if (url.startsWith('/api/eu/perfil')) {
        return Promise.resolve({
          id: 9, nome: 'Teste', login: 't', email: null, perfil: 'atendimento',
          estado: estado.jornada.em_pausa ? 'ausente' : 'disponivel',
          tem_foto: false, ativo: true, estado_automatico: false, sempre_online: false,
          tem_jornada: false, regra_de_tempo: false, enviar_com_enter: true,
          estados_possiveis: ['disponivel', 'ausente', 'offline'], em_jornada: false,
          escala_fonte: 0, tom: 'classico', volume: 3,
        })
      }
      return Promise.resolve({})
    },
    put: (url, corpo) => { estado.enviados.push({ metodo: 'PUT', url, corpo }); return Promise.resolve({ ok: true }) },
    post: (url, corpo) => {
      estado.enviados.push({ metodo: 'POST', url, corpo })
      if (url === '/api/eu/turno') estado.jornada = { ...estado.jornada, turno_iniciado: true, em_pausa: false }
      if (url === '/api/eu/pausa') estado.jornada = { ...estado.jornada, em_pausa: true, minutos_em_pausa: 0 }
      return Promise.resolve({ ...estado.jornada })
    },
    del: (url) => {
      estado.enviados.push({ metodo: 'DELETE', url })
      if (url === '/api/eu/pausa') estado.jornada = { ...estado.jornada, em_pausa: false }
      return Promise.resolve({ ...estado.jornada })
    },
  },
  rede: {},
  pedirBlob: () => Promise.resolve(new Blob()),
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  relatarErroDeBotao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))

import { precisaDoPlay, destinoDaJornada, jornada, lerJornada, aplicarJornada } from './estado/jornada.js'
import { sessao } from './estado/sessao.js'
import { router } from './router/index.js'
import MinhaConta from './telas/MinhaConta.vue'

const LIVRE = { disponivel: true, turno_iniciado: true, em_pausa: false, minutos_em_pausa: 0 }

beforeEach(() => {
  estado.enviados = []
  estado.jornada = { ...LIVRE }
})

describe('a regra: precisa do play', () => {
  it('em pausa ou sem turno precisa; livre não; sem a jornada ativa ninguém é travado', () => {
    expect(precisaDoPlay({ ...LIVRE, em_pausa: true })).toBe(true)
    expect(precisaDoPlay({ ...LIVRE, turno_iniciado: false })).toBe(true)
    expect(precisaDoPlay(LIVRE)).toBe(false)
    expect(precisaDoPlay({ disponivel: false, turno_iniciado: false, em_pausa: true })).toBe(false)
  })

  it('o desvio leva ao Início com play=1, e o Início e o login ficam livres', () => {
    const j = { ...LIVRE, em_pausa: true }
    expect(destinoDaJornada({ name: 'ATD_1.2', meta: {} }, j)).toEqual({ name: 'INI_1.1', query: { play: '1' } })
    expect(destinoDaJornada({ name: 'INI_1.1', meta: {} }, j)).toBe(null)
    expect(destinoDaJornada({ name: 'login', meta: { publica: true } }, j)).toBe(null)
    expect(destinoDaJornada({ name: 'ATD_1.2', meta: {} }, LIVRE)).toBe(null)
  })

  it('a pausa não tem limite: 8 horas continua só "em pausa"', () => {
    aplicarJornada({ ...LIVRE, em_pausa: true, minutos_em_pausa: 480 })
    expect(precisaDoPlay(jornada)).toBe(true)
    expect('pausa_excedida' in jornada).toBe(false)
  })
})

describe('a guarda do roteador', () => {
  const atd = () => router.getRoutes().find((r) => r.name === 'ATD_1.2')

  beforeEach(async () => {
    sessao.usuario = { id: 1, nome: 'Teste', login: 'teste' }
    sessao.telas = router.getRoutes().filter((r) => r.meta?.codigo).map((r) => ({ codigo: r.meta.codigo }))
  })

  it('EM PAUSA: trocar de aba volta ao Início com a faixa do play', async () => {
    estado.jornada = { ...LIVRE, em_pausa: true }
    await lerJornada()
    await router.push(atd().path)
    expect(router.currentRoute.value.name).toBe('INI_1.1')
    expect(router.currentRoute.value.query.play).toBe('1')
  })

  it('SEM TURNO: idem', async () => {
    estado.jornada = { ...LIVRE, turno_iniciado: false }
    await lerJornada()
    await router.push(atd().path)
    expect(router.currentRoute.value.name).toBe('INI_1.1')
  })

  it('depois do play, a aba abre', async () => {
    estado.jornada = { ...LIVRE }
    await lerJornada()
    await router.push(atd().path)
    expect(router.currentRoute.value.name).toBe('ATD_1.2')
  })
})

describe('a Minha conta usa a MESMA pausa', () => {
  it('"Em pausa" chama POST /api/eu/pausa (sai da fila), não só o estado', async () => {
    estado.jornada = { ...LIVRE }
    await lerJornada()
    const t = mount(MinhaConta, { global: { stubs: { AjudaDaTela: true } } })
    await flushPromises()
    const b = t.findAll('button').find((x) => x.text().includes('Em pausa'))
    expect(b, 'botão Em pausa').toBeTruthy()
    await b.trigger('click')
    await flushPromises()
    expect(estado.enviados.some((e) => e.metodo === 'POST' && e.url === '/api/eu/pausa')).toBe(true)
    expect(estado.enviados.some((e) => e.metodo === 'PUT' && e.url === '/api/eu/estado')).toBe(false)
    expect(jornada.em_pausa).toBe(true)
  })

  it('"Disponível" em pausa chama DELETE /api/eu/pausa', async () => {
    estado.jornada = { ...LIVRE, em_pausa: true }
    await lerJornada()
    const t = mount(MinhaConta, { global: { stubs: { AjudaDaTela: true } } })
    await flushPromises()
    const b = t.findAll('button').find((x) => x.text().includes('Disponível'))
    await b.trigger('click')
    await flushPromises()
    expect(estado.enviados.some((e) => e.metodo === 'DELETE' && e.url === '/api/eu/pausa')).toBe(true)
    expect(jornada.em_pausa).toBe(false)
  })
})
