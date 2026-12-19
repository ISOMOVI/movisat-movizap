// @vitest-environment jsdom
/* ============================================================================
   🆕 09/12 (noite) — a APARÊNCIA da pessoa (mockup aprovado). Dele: fundo do
   menu nas cores da logo, letra *"preto ou branco"*, fonte Inter / Arial /
   Roboto, *"o topo do menu tbm precisa acompanhar a cor ... todo ele"*, o nome
   no rodapé abre a Minha conta e o Sair pede confirmação.
   🚨 Escrito ANTES do código (M17.1).
   ============================================================================ */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const estado = vi.hoisted(() => ({
  enviados: [],
  saiu: 0,
  rotas: [],
  sessao: { usuario: { nome: 'Iago', atendenteId: 1, temFoto: false }, telas: [], owner: false,
            aparencia: { fundo: 'navy', letra: 'branco', fonte: 'inter' } },
}))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => Promise.resolve(rota.startsWith('/api/eu/perfil') ? {
      id: 9, nome: 'Iago', login: 't', email: null, perfil: 'atendimento', estado: 'disponivel',
      tem_foto: false, ativo: true, estado_automatico: false, sempre_online: false,
      tem_jornada: false, regra_de_tempo: false, enviar_com_enter: true,
      estados_possiveis: ['disponivel', 'ausente', 'offline'], em_jornada: false,
      escala_fonte: 0, tom: 'classico', volume: 3,
    } : { nao_lidas: 0 }),
    put: (rota, corpo) => {
      estado.enviados.push({ rota, corpo })
      if (rota === '/api/eu/fonte') return Promise.resolve({ ok: true, escala: corpo.escala })
      if (rota === '/api/eu/aparencia') return Promise.resolve({ ok: true, aparencia: corpo })
      if (rota === '/api/eu/cores') return Promise.resolve({ ok: true,
        aparencia: { fundo: 'navy', letra: 'branco', fonte: corpo.fonte, cores: corpo.cores } })
      return Promise.resolve({ ok: true })
    },
    post: () => Promise.resolve({}), del: () => Promise.resolve({}),
  },
  pedirBlob: () => Promise.resolve(new Blob()),
  definirToken: () => {}, temToken: () => true, quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))
vi.mock('./estado/sessao.js', () => ({ sessao: estado.sessao, sair: () => { estado.saiu += 1 } }))
vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: {}, path: '/inicio', query: {}, params: {} }),
  useRouter: () => ({ push: (r) => estado.rotas.push(r), replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a :data-to="to"><slot /></a>' },
}))

import { aplicarAparencia, normalizarAparencia, FUNDOS_MENU } from './util/fonte.js'
import MenuLateral from './componentes/MenuLateral.vue'
import MinhaConta from './telas/MinhaConta.vue'

const STUB = { props: ['to'], template: '<a :data-to="to"><slot /></a>' }
const raiz = () => document.documentElement.dataset

beforeEach(() => { estado.enviados = []; estado.saiu = 0; estado.rotas = [] })

describe('util: a letra é a que o fundo pede', () => {
  it('normaliza e marca a raiz', () => {
    // 🆕 18/12: a aparência traz o perfil de cores (`cores`; nulo = o painel de sempre).
    expect(normalizarAparencia({ fundo: 'amarelo', letra: 'branco', fonte: 'roboto' }))
      .toEqual({ fundo: 'amarelo', letra: 'preto', fonte: 'roboto', cores: null })
    expect(normalizarAparencia({ fundo: 'rosa', fonte: 'comic' }))
      .toEqual({ fundo: 'navy', letra: 'branco', fonte: 'inter', cores: null })
    aplicarAparencia({ fundo: 'verde', fonte: 'arial' })
    expect(raiz().menuFundo).toBe('verde')
    expect(raiz().menuLetra).toBe('preto')
    expect(raiz().fonteFamilia).toBe('arial')
  })
})

describe('tokens: cada fundo pinta o menu, e a letra preta deixa a logo PRETA', () => {
  const css = readFileSync(resolve(__dirname, 'estilo/tokens.css'), 'utf8')
  it('um seletor por fundo (fora o azul de sempre) e as duas letras', () => {
    for (const f of FUNDOS_MENU.filter((x) => x.chave !== 'navy')) {
      expect(css, f.chave).toMatch(new RegExp(`html\\[data-menu-fundo="${f.chave}"\\][^{]*\\{[^}]*--menu-fundo:\\s*${f.hex}`, 'i'))
    }
    expect(css).toMatch(/html\[data-menu-letra="preto"\]\s*\{[^}]*--menu-logo-inverte:\s*0/)
    expect(css).toMatch(/html\[data-menu-letra="branco"\]\s*\{[^}]*--menu-logo-inverte:\s*1/)
    expect(css).toMatch(/--fonte:\s*"Inter Variable"/)
  })
  it('o menu lê os tokens: logo, ativo e selo', () => {
    const vue = readFileSync(resolve(__dirname, 'componentes/MenuLateral.vue'), 'utf8')
    expect(vue).toContain('invert(var(--menu-logo-inverte))')
    expect(vue).toContain('background: var(--menu-ativo-fundo)')
    expect(vue).toContain('background: var(--menu-selo-fundo)')
  })
  it('as fontes são servidas pelo painel', () => {
    const main = readFileSync(resolve(__dirname, 'main.js'), 'utf8')
    expect(main).toContain("import '@fontsource-variable/inter'")
    expect(main).toContain("import '@fontsource/roboto/400.css'")
  })
})

describe('o menu: nome abre a Minha conta, Sair pede confirmação', () => {
  it('o nome é link para /config/minha-conta', () => {
    const w = mount(MenuLateral, { global: { stubs: { RouterLink: STUB } } })
    const eu = w.find('.menu__eu')
    expect(eu.attributes('data-to')).toBe('/config/minha-conta')
    expect(eu.text()).toContain('Iago')
    expect(eu.text()).toContain('Minha conta')
  })
  it('Sair abre a pergunta; Cancelar não sai; o Sair da pergunta sai', async () => {
    const w = mount(MenuLateral, { global: { stubs: { RouterLink: STUB } }, attachTo: document.body })
    await w.find('.menu__acao').trigger('click')
    expect(estado.saiu).toBe(0)
    const dialogo = w.find('[role="dialog"]')
    expect(dialogo.text()).toContain('Sair do MoviZap?')
    await dialogo.findAll('button').find((b) => b.text() === 'Cancelar').trigger('click')
    expect(w.find('[role="dialog"]').exists()).toBe(false)
    expect(estado.saiu).toBe(0)
    await w.find('.menu__acao').trigger('click')
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(w.find('[role="dialog"]').exists()).toBe(false)
    await w.find('.menu__acao').trigger('click')
    await w.find('[role="dialog"]').findAll('button').find((b) => b.text() === 'Sair').trigger('click')
    expect(estado.saiu).toBe(1)
    w.unmount()
  })
})

/* 🆕 18/12: o cartão Aparência virou o PERFIL DE CORES (mockup de 18/12). "Fundo do menu" e "Cor da
   letra" saíram; perfis prontos, bolinha, régua, código da cor, acabamento e legibilidade entraram. */
const css = () => document.documentElement.style
describe('a Minha conta: o cartão Aparência (perfil de cores)', () => {
  it('perfil Amarelo: prévia na hora, legibilidade passa, Salvar grava pelas cores', async () => {
    estado.sessao.aparencia = { fundo: 'navy', letra: 'branco', fonte: 'inter', cores: null }
    const t = mount(MinhaConta, { global: { stubs: { AjudaDaTela: true } } })
    await flushPromises()
    expect(t.text()).toContain('Aparência')
    expect(t.text()).not.toContain('Fundo do menu')
    expect(t.find('[data-perfil="movisat"]').attributes('aria-pressed')).toBe('true')
    await t.find('[data-perfil="amarelo"]').trigger('click')
    expect(css().getPropertyValue('--menu-fundo')).toBe('#F2C318')
    expect(css().getPropertyValue('--menu-texto')).toBe('#111111')
    const linhas = t.findAll('.conta__legivel tbody tr')
    expect(linhas.length).toBeGreaterThanOrEqual(5)
    expect(linhas.every((l) => l.text().includes('Passa'))).toBe(true)
    await t.findAll('.conta__fonte').find((b) => b.text().includes('Roboto')).trigger('click')
    expect(estado.enviados).toHaveLength(0)
    await t.findAll('button').find((b) => b.text().trim() === 'Salvar').trigger('click')
    await flushPromises()
    expect(estado.enviados).toContainEqual({ rota: '/api/eu/cores',
      corpo: { cores: { menu: '#F2C318', destaque: '#2563EB', acabamento: 'fosco' }, fonte: 'roboto' } })
    expect(t.text()).toContain('Salvo')
    t.unmount()
  })
  it('régua e código da cor deixam o perfil personalizado; o acabamento troca', async () => {
    estado.sessao.aparencia = { fundo: 'navy', letra: 'branco', fonte: 'inter', cores: null }
    const t = mount(MinhaConta, { global: { stubs: { AjudaDaTela: true } } })
    await flushPromises()
    await t.find('input[name="cor-claridade"]').setValue('40')
    expect(t.text()).toContain('Personalizado')
    expect(t.find('[data-perfil="movisat"]').attributes('aria-pressed')).toBe('false')
    await t.find('[data-alvo="destaque"]').trigger('click')
    await t.find('input[name="cor-codigo"]').setValue('#ffff00')
    expect(css().getPropertyValue('--acento')).not.toBe('#FFFF00')
    expect(t.text()).toContain('tom mais escuro')
    await t.find('[data-acabamento="neon"]').trigger('click')
    expect(document.documentElement.dataset.acabamento).toBe('neon')
    expect(t.find('input[name="cor-intensidade"]').attributes('disabled')).toBeDefined()
    t.unmount()
  })
  it('sair da tela sem salvar devolve a aparência gravada', async () => {
    estado.sessao.aparencia = { fundo: 'navy', letra: 'branco', fonte: 'inter', cores: null }
    const t = mount(MinhaConta, { global: { stubs: { AjudaDaTela: true } } })
    await flushPromises()
    await t.find('[data-perfil="verde"]').trigger('click')
    expect(css().getPropertyValue('--menu-fundo')).toBe('#8CC63F')
    t.unmount()
    expect(css().getPropertyValue('--menu-fundo')).toBe('')
    expect(raiz().menuFundo).toBe('navy')
  })
  it('Voltar ao padrão: Movisat, Inter, Normal', async () => {
    estado.sessao.aparencia = { fundo: 'navy', letra: 'branco', fonte: 'inter', cores: null }
    const t = mount(MinhaConta, { global: { stubs: { AjudaDaTela: true } } })
    await flushPromises()
    await t.find('[data-perfil="laranja"]').trigger('click')
    await t.findAll('button').find((b) => b.text().trim() === 'Voltar ao padrão').trigger('click')
    expect(css().getPropertyValue('--menu-fundo')).toBe('')
    expect(raiz().menuFundo).toBe('navy')
    expect(raiz().fonteFamilia).toBe('inter')
    expect(t.find('[data-perfil="movisat"]').attributes('aria-pressed')).toBe('true')
    t.unmount()
  })
  it('quem gravou um fundo em 09/12 abre com o perfil equivalente marcado', async () => {
    estado.sessao.aparencia = { fundo: 'vinho', letra: 'branco', fonte: 'inter', cores: null }
    const t = mount(MinhaConta, { global: { stubs: { AjudaDaTela: true } } })
    await flushPromises()
    expect(t.find('[data-perfil="vinho"]').attributes('aria-pressed')).toBe('true')
    t.unmount()
  })
})
