// @vitest-environment jsdom
/* ============================================================================
   🆕 09/12 — a JORNADA no Início. Dele (pergunta 5): ninguém recebe conversa da
   fila antes de "Iniciar turno"; *"botão de pausa que impede novas conversas
   também e muda o status para Ausente"*; passar do limite é só AVISO.
   🚨 Escrito ANTES do código (M17.1).
   ============================================================================ */
import { describe, it, expect, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({
  sessao: { usuario: { nome: 'Erika', vinculoAtendimento: true }, telas: [], owner: false },
  respostas: {},
  enviados: [],
}))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (url) => Promise.resolve(url in estado.respostas ? estado.respostas[url] : { nao_lidas: 0 }),
    put: (url, corpo) => { estado.enviados.push({ metodo: 'PUT', url, corpo }); return Promise.resolve({}) },
    post: (url, corpo) => {
      estado.enviados.push({ metodo: 'POST', url, corpo })
      if (url === '/api/eu/turno') return Promise.resolve({ ...estado.respostas['/api/eu/jornada'], turno_iniciado: true, em_pausa: false })
      if (url === '/api/eu/pausa') return Promise.resolve({ ...estado.respostas['/api/eu/jornada'], em_pausa: true, minutos_em_pausa: 0 })
      return Promise.resolve({})
    },
    del: (url) => {
      estado.enviados.push({ metodo: 'DELETE', url })
      return Promise.resolve({ ...estado.respostas['/api/eu/jornada'], em_pausa: false, pausa_excedida: false })
    },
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

const som = vi.hoisted(() => ({ toques: [] }))
vi.mock('./util/som.js', () => ({
  somBloqueado: { value: false },
  tocar: (tom, volume) => { som.toques.push({ tom, volume }); return Promise.resolve() },
}))

import Inicio from './telas/Inicio.vue'
import Notificador from './componentes/Notificador.vue'

const BASE = {
  meu_dia: [], desfecho: { periodos: ['hoje'], minhas: { hoje: 0 }, segundos_ate_resposta: { minha: 0 } },
  owner: false,
  canal_atendimento: { nome: 'Atendimento', estado: 'conectado', conectado: true, desde: null },
  eu: { estado: 'disponivel', estado_automatico: false, recado: null },
}
const JORNADA = { disponivel: true, turno_iniciado: true, turno_iniciado_em: null, em_pausa: false,
                  pausa_desde: null, minutos_em_pausa: 0, limite_pausa_min: 15, pausa_excedida: false }

async function montar(jornada) {
  estado.enviados = []
  estado.respostas = {
    '/api/inicio': BASE,
    '/api/agenda': { estado: 'conectada', eventos: [], erro: null },
    '/api/eu/perfil': { estado: 'disponivel', estados_possiveis: ['disponivel', 'ausente', 'offline'] },
    '/api/eu/jornada': { ...JORNADA, ...jornada },
  }
  const t = mount(Inicio, { global: { stubs: { AvisoDistribuicao: true } } })
  await flushPromises()
  return t
}

const botao = (t, texto) => t.findAll('button').find((b) => b.text().trim() === texto)

describe('a jornada no Início', () => {
  it('sem turno: mostra "Iniciar turno" e o clique chama a rota', async () => {
    const t = await montar({ turno_iniciado: false })
    expect(t.find('.inicio__jornada').text()).toContain('Turno não iniciado')
    await botao(t, 'Iniciar turno').trigger('click')
    await flushPromises()
    expect(estado.enviados.some((e) => e.metodo === 'POST' && e.url === '/api/eu/turno')).toBe(true)
    expect(botao(t, 'Pausa')).toBeTruthy()
  })

  it('com turno: "Pausa" chama a rota e vira "Voltar da pausa"', async () => {
    const t = await montar({})
    await botao(t, 'Pausa').trigger('click')
    await flushPromises()
    expect(estado.enviados.some((e) => e.metodo === 'POST' && e.url === '/api/eu/pausa')).toBe(true)
    expect(botao(t, 'Voltar da pausa')).toBeTruthy()
  })

  it('em pausa: "Voltar da pausa" chama DELETE; não há limite nem aviso de limite', async () => {
    // 🆕 09/12, dele: a pausa dura até o play.
    const t = await montar({ em_pausa: true, minutos_em_pausa: 480 })
    const j = t.find('.inicio__jornada').text()
    expect(j).toContain('480 min')
    expect(t.find('.inicio__jornada .aviso').exists()).toBe(false)
    expect(t.find('.inicio__play').text()).toContain('Dê o play para continuar')
    await botao(t, 'Voltar da pausa').trigger('click')
    await flushPromises()
    expect(estado.enviados.some((e) => e.metodo === 'DELETE' && e.url === '/api/eu/pausa')).toBe(true)
    expect(t.find('.inicio__play').exists()).toBe(false)
  })

  it('no atalho de status, "Em pausa" usa a PAUSA (fora da fila), não só o estado', async () => {
    const t = await montar({})
    await botao(t, 'Em pausa').trigger('click')
    await flushPromises()
    expect(estado.enviados.some((e) => e.metodo === 'POST' && e.url === '/api/eu/pausa')).toBe(true)
    expect(estado.enviados.some((e) => e.metodo === 'PUT' && e.url === '/api/eu/estado' && e.corpo.estado === 'ausente')).toBe(false)
  })

  it('Notificador: pausa não toca (não há limite)', async () => {
    const base = { ativa: true, tom: 'classico', volume: 4, abas: { minhas: 0, time: 0 },
                   assumidas: [], donas: [], notas: [], email_nao_lidos: 0 }
    estado.respostas = { '/api/eu/notificacoes': { ...base, pausa: { em_pausa: true, minutos_em_pausa: 600 } } }
    som.toques = []
    const n = mount(Notificador)
    await flushPromises()
    expect(som.toques).toHaveLength(0)
    n.unmount()
  })

  it('sem a migração (disponivel=false) não mostra a jornada', async () => {
    const t = await montar({ disponivel: false })
    expect(t.find('.inicio__jornada').exists()).toBe(false)
  })
})
