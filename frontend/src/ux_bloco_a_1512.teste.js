/**
 * @vitest-environment jsdom
 *
 * Bloco A das melhorias de UX (15/12/2026) — apuração em `docs/ux_apuracao_151226.md`.
 * 🔵 Dele: *"das outras coloque em ordem e pode seguir com todas"*.
 *
 * O jsdom não faz layout: o que é LARGURA, ALTURA e QUEBRA se prova aqui pela
 * regra que tem de estar no CSS da tela (o que mede de verdade é a sonda no
 * Chromium, registrada no relatório). O que é marcação e comportamento se prova
 * montando o componente.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import fs from 'node:fs'
import path from 'node:path'

const fonte = (rel) => fs.readFileSync(path.resolve(process.cwd(), 'src', rel), 'utf8')
/** O trecho de CSS de uma regra `@media (...) { ... }` que contém a marca dada. */
function blocoDeMidia(css, consulta, marca) {
  let i = -1
  for (;;) {
    i = css.indexOf('@media ' + consulta, i + 1)
    if (i < 0) return ''
    let nivel = 0, j = css.indexOf('{', i)
    const ini = j
    for (; j < css.length; j++) {
      if (css[j] === '{') nivel++
      else if (css[j] === '}') { nivel--; if (nivel === 0) break }
    }
    const bloco = css.slice(ini, j + 1)
    if (bloco.includes(marca)) return bloco
  }
}

const estado = vi.hoisted(() => ({ respostas: {}, chamadas: [] }))
vi.mock('./api/fpsl.js', () => ({
  fpsl: {
    get: (c) => { estado.chamadas.push(c); const r = estado.respostas[c.split('?')[0]]; return r === undefined ? Promise.reject(new Error('sem resposta')) : Promise.resolve(r) },
    post: () => Promise.resolve({}), put: () => Promise.resolve({}), del: () => Promise.resolve({}), baixar: () => Promise.resolve(),
  },
}))
vi.mock('./api/cliente.js', () => ({
  api: { get: () => Promise.resolve({}), post: () => Promise.resolve({}), put: () => Promise.resolve({}), del: () => Promise.resolve({}) },
  definirToken: () => {}, temToken: () => true, quandoPerderSessao: () => {}, pedirBlob: () => Promise.reject(new Error('x')),
  ErroDeApi: class ErroDeApi extends Error {},
}))
vi.mock('./estado/sessao.js', () => ({ sessao: { usuario: { owner: true, perfil: 'owner' }, telas: [], owner: true }, sair: () => {} }))
vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {}, meta: {} }),
  useRouter: () => ({ push: () => {}, replace: () => {} }),
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
}))

beforeEach(() => { estado.respostas = {}; estado.chamadas = [] })

/* 🔵 15/12 (noite), dele: *"a tela de filas ficou muito grande, houveram reclamações, a tela a direita
   com mais espaços para conversas deve ser retornada ao tamanho anterior"* · *"ficou com muito espaço
   à toa"*. O item 7 (lista larga e prévia em duas linhas a partir de 1280 px) foi RETIRADO. Esta trava
   foi invertida: prende a largura de sempre e reprova se o alargamento voltar. */
describe('item 7 (retirado) — a lista do WhatsApp tem a largura de sempre em qualquer tela', () => {
  const css = fonte('telas/CaixaDeEntrada.vue')
  const estilo = css.slice(css.lastIndexOf('<style'))
  it('a coluna da lista tem 348 px e nenhuma regra a alarga em tela grande', () => {
    expect(estilo).toMatch(/\.painel\s*\{\s*display:\s*grid;\s*grid-template-columns:\s*348px 1fr/)
    expect(estilo).not.toMatch(/34vw/)
    expect(estilo).not.toMatch(/clamp\(420px/)
    expect(estilo).not.toMatch(/@media\s*\(min-width:\s*1280px\)/)
  })
  it('o nome e a prévia continuam em uma linha só, e nada os solta', () => {
    expect(estilo).toMatch(/\.conversa__topo \.conversa__quem,\s*\.conversa__previa\s*\{[^}]*white-space:\s*nowrap/)
    expect(estilo).not.toMatch(/\.conversa__previa\s*\{[^}]*white-space:\s*normal/)
  })
})

describe('item 9 — alvos de clique', () => {
  const comp = fonte('estilo/componentes.css')
  it('o "?" da ajuda tem 32 px de área, sem mudar a altura do cabeçalho', () => {
    const ajuda = fonte('componentes/AjudaDaTela.vue')
    expect(ajuda).toMatch(/\.ajuda__gatilho\s*\{[^}]*width:\s*32px;[^}]*height:\s*32px;[^}]*margin:\s*-5px/)
  })
  it('botão pequeno e botão de ícone pequeno têm piso de 32 px no computador', () => {
    expect(comp).toMatch(/\n\.botao--pequeno\s*\{\s*min-height:\s*32px/)
    expect(comp).toMatch(/\n\.botao--icone\.botao--pequeno\s*\{\s*width:\s*32px;\s*height:\s*32px/)
  })
  it('em tela estreita OU de toque o piso é a altura de toque (44 px)', () => {
    const bloco = blocoDeMidia(comp, '(max-width: 860px), (hover: none) and (pointer: coarse)', '.ajuda__gatilho')
    expect(bloco).toMatch(/\.botao, \.botao--pequeno\s*\{\s*min-height:\s*var\(--altura-toque\)/)
    expect(bloco).toMatch(/\.botao--icone, \.botao--icone\.botao--pequeno\s*\{\s*width:\s*var\(--altura-toque\)/)
    expect(bloco).toMatch(/\.ajuda__gatilho\s*\{\s*min-width:\s*var\(--altura-toque\)/)
    expect(fonte('estilo/tokens.css')).toMatch(/--altura-toque:\s*44px/)
  })
  it('a estrela do E-mail e o número da OS no card deixam de ser alvo miúdo', () => {
    expect(fonte('telas/Email.vue')).toMatch(/\.email__estrela\s*\{[^}]*min-width:\s*32px;[^}]*min-height:\s*32px/)
    expect(fonte('componentes/CorpoDoCard.vue')).toMatch(/\.card__os\s*\{[^}]*min-height:\s*24px/)
  })
})

describe('item 10 — um botão principal por tela', () => {
  it('WhatsApp: o "+", a busca e o Assumir da lista são contorno', () => {
    const t = fonte('telas/CaixaDeEntrada.vue')
    expect(t).toMatch(/class="botao botao--pequeno botao--contorno botao--icone"\s+type="button"\s+title="Nova mensagem para um número"/)
    expect(t).toMatch(/class="botao botao--contorno botao--icone"\s+type="button"\s+title="Buscar conversa"/)
    expect(t).toContain('class="botao botao--pequeno botao--contorno conversas__assumir"')
    expect(t).not.toMatch(/botao--primario[^"]*conversas__assumir/)
  })
  it('Fila: só o Assumir da primeira da fila é principal', () => {
    const t = fonte('telas/Fila.vue')
    expect(t).toContain(`:class="gi === 0 && ci === 0 ? 'botao--primario' : 'botao--contorno'"`)
    expect(t).not.toContain('class="botao botao--pequeno botao--primario"')
  })
  it('Agendamentos: o principal é o da primeira pendência; "Marcar como visto" só é principal sem pendência', () => {
    const t = fonte('telas/Agendamentos.vue')
    expect((t.match(/:class="pi === 0 \? 'botao--primario' : 'botao--contorno'"/g) || []).length).toBe(3)
    expect(t).toContain(`:class="pendencias.length ? 'botao--contorno' : 'botao--primario'"`)
    expect(t).not.toContain('class="botao botao--primario botao--pequeno"')
  })
  it('E-mail: "Nova mensagem" é o principal', () => {
    expect(fonte('telas/Email.vue')).toMatch(/class="botao botao--pequeno botao--primario" type="button" @click="novaMensagem"/)
  })
})

describe('item 11 — título igual ao nome do menu', () => {
  it('a aba Orçamento abre com o título "Orçamento"', () => {
    const t = fonte('telas/OrcamentoNumeracao.vue')
    expect(t).toContain('<h1>Orçamento</h1>')
    expect(t).not.toContain('<h1>Numeração do orçamento</h1>')
  })
})

describe('item 12 — não pede a foto de quem não tem', () => {
  it('a tela pula o pedido quando a lista diz `sem_foto`', () => {
    const t = fonte('telas/CaixaDeEntrada.vue')
    const i = t.indexOf('async function carregarFoto(conversa)')
    const corpo = t.slice(i, t.indexOf('function soltarMidias', i))
    expect(corpo).toMatch(/conversa\.sem_foto === true \|\| \(naLista && naLista\.sem_foto === true\)\) return/)
    expect(corpo.indexOf('sem_foto === true')).toBeLessThan(corpo.indexOf('pedirBlob('))
  })
})

describe('item 13 — a tabela larga não rola a página no celular', () => {
  it('o contêiner que rola é o bloco de referência dos filhos absolutos', () => {
    expect(fonte('estilo/componentes.css')).toMatch(/\n\.tabela--rolavel\s*\{\s*position:\s*relative/)
    expect(fonte('telas/financeiro/RegrasDeCobranca.vue')).toMatch(/\.regras__rolo\s*\{\s*overflow-x:\s*auto;\s*position:\s*relative/)
  })
  it('as cinco telas usam um contêiner que rola', () => {
    for (const f of ['telas/cadastro/GradeCadastro.vue', 'telas/Atendentes.vue']) expect(fonte(f)).toContain('class="tabela--rolavel"')
    expect(fonte('telas/financeiro/RegrasDeCobranca.vue')).toContain('class="regras__rolo"')
    for (const f of ['EmpresasPessoas', 'Parceiros', 'Interno']) expect(fonte(`telas/cadastro/${f}.vue`)).toContain('<GradeCadastro')
  })
})

describe('item 14 — a Conferência de Fechamento não comenta a chave', () => {
  it('a nota mostra só a última passada, ligada ou desligada', async () => {
    const { default: Conferencia } = await import('./telas/financeiro/ConferenciaFechamento.vue')
    for (const ativa of [true, false]) {
      estado.respostas = { 'conferencia-fechamento/interruptor': { ativa, intervalo_min: 60, sem_registro: true } }
      const t = mount(Conferencia, { attachTo: document.body })
      await flushPromises()
      const nota = t.find('.conf__nota').text()
      expect(nota).toBe('Última passada: sem registro ainda.')
      expect(t.text()).not.toMatch(/Roda sozinha|ligar não roda na hora|Nada roda sozinho|proprietário/)
      t.unmount()
    }
  })
})

describe('item 15 — Inventário e Ordem de serviço no celular', () => {
  it('as abas quebram de linha e ganham a altura de toque em tela estreita', () => {
    const bloco = blocoDeMidia(fonte('telas/operacional/operacional.css'), '(max-width: 700px)', '.ope__abas')
    expect(bloco).toMatch(/\.ope__abas\s*\{\s*flex-wrap:\s*wrap/)
    expect(bloco).toMatch(/\.ope__aba\s*\{[^}]*min-height:\s*var\(--altura-toque\)/)
  })
  it('a grade do Inventário fica com código, item, saldo e Abrir em tela estreita', () => {
    const t = fonte('telas/estoque/Inventario.vue')
    expect(t).toContain('<table class="tabela est-inv__tabela" data-e="grade">')
    const bloco = blocoDeMidia(t, '(max-width: 700px)', '.est-inv__tabela')
    for (const n of [3, 4, 6, 7]) expect(bloco).toContain(`.est-inv__tabela th:nth-child(${n}), .est-inv__tabela td:nth-child(${n})`)
    for (const n of [1, 2, 5, 8]) expect(bloco).not.toContain(`.est-inv__tabela th:nth-child(${n})`)
    // a linha de grupo fica com uma célula só à vista: senão o saldo dela abre uma coluna a mais e esconde o "Abrir"
    expect(bloco).toContain('.est-inv__tabela .os__grupo-linha td:nth-child(2) { display: none; }')
    expect(bloco).toMatch(/display:\s*none/)
  })
})
