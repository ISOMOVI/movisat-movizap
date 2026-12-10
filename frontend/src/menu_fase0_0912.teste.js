// @vitest-environment jsdom
/* Fase 0 do menu (09/12): o item ativo em rota filha e o aviso de versão nova.
   🚨 Escrito ANTES do conserto (M17.1).
   📏 Provado em 09/12 por teste descartável: com o vue-router 4 e rotas planas,
   `/atendimento/5` NÃO acende o link `/atendimento` -- com uma conversa aberta
   (a tela mais usada) o "WhatsApp" ficava apagado no menu. */
import { describe, it, expect, vi, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({
  sessao: { nome: 'Fulano', telas: [], owner: false },
  rota: { meta: { codigo: 'ATD_1.1' }, path: '/atendimento', query: {}, params: {} },
}))

vi.mock('./api/cliente.js', () => ({
  api: { get: () => Promise.resolve({ nao_lidas: 0 }) },
  definirToken: () => {}, temToken: () => true, quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))
vi.mock('./estado/sessao.js', () => ({ sessao: estado.sessao, sair: () => {} }))
vi.mock('vue-router', () => ({
  useRoute: () => estado.rota,
  useRouter: () => ({ push: () => {}, replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
}))

import MenuLateral from './componentes/MenuLateral.vue'
import AvisoVersao from './componentes/AvisoVersao.vue'

const T = (codigo, titulo, rota, grupo, aba_de = null) =>
  ({ codigo, titulo, rota, icone: 'bi-x', aba_de, grupo, subgrupo: null })
const CATALOGO = [
  T('ATD_1.1', 'WhatsApp', '/atendimento', 'Atendimento'),
  T('ATD_1.2', 'Conversa', '/atendimento/{id}', 'Atendimento'),
  T('ATD_1.3', 'Fila', '/atendimento/fila', 'Atendimento'),
  T('TEC_1.1', 'Técnicos', '/tecnicos', 'Atendimento'),
  T('TEC_1.2', 'Credenciamento', '/tecnicos/credenciar', 'Atendimento', 'TEC_1.1'),
  T('CFG_0.1', 'Configurações', '/config', 'Configuração'),
  T('CFG_1.1', 'Canais', '/config/canais', 'Configuração', 'CFG_0.1'),
]
const STUB = { props: ['to'], template: '<a :data-to="to"><slot /></a>' }

function ativos(codigo, path) {
  estado.sessao.telas = CATALOGO
  estado.rota.meta = { codigo }
  estado.rota.path = path
  const w = mount(MenuLateral, { global: { stubs: { RouterLink: STUB } } })
  return w.findAll('.menu__link--ativo').map((a) => a.attributes('data-to'))
}

describe('M-1: o item do menu acende também em rota filha', () => {
  it('conversa aberta acende o WhatsApp (e só ele)', () => {
    expect(ativos('ATD_1.2', '/atendimento/5')).toEqual(['/atendimento'])
  })
  it('a Fila acende a si mesma, não o WhatsApp', () => {
    expect(ativos('ATD_1.3', '/atendimento/fila')).toEqual(['/atendimento/fila'])
  })
  it('aba de Configurações acende Configurações', () => {
    expect(ativos('CFG_1.1', '/config/canais')).toEqual(['/config'])
  })
  it('credenciamento (aba) e ficha (mesmo código) acendem Técnicos', () => {
    expect(ativos('TEC_1.2', '/tecnicos/credenciar')).toEqual(['/tecnicos'])
    expect(ativos('TEC_1.1', '/tecnicos/ficha/9')).toEqual(['/tecnicos'])
  })
})

describe('M-2: aviso de versão nova', () => {
  afterEach(() => { vi.unstubAllGlobals(); document.head.innerHTML = '' })
  function comScript(src) {
    const s = document.createElement('script'); s.setAttribute('src', src); s.type = 'module'
    document.head.appendChild(s)
  }
  it('pacote diferente no servidor mostra o aviso com "Recarregar"', async () => {
    comScript('/assets/index-AAA.js')
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve({ text: () => Promise.resolve('<script type="module" src="/assets/index-BBB.js"></script>') })))
    const w = mount(AvisoVersao)
    await flushPromises()
    expect(w.text()).toContain('versão nova')
    expect(w.find('button').text()).toContain('Recarregar')
  })
  it('mesmo pacote não mostra nada', async () => {
    comScript('/assets/index-AAA.js')
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve({ text: () => Promise.resolve('<script type="module" src="/assets/index-AAA.js"></script>') })))
    const w = mount(AvisoVersao)
    await flushPromises()
    expect(w.text()).toBe('')
  })
})
