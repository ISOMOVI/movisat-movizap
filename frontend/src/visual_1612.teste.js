/*
 * @vitest-environment node
 *
 * FORMATAÇÃO DA ABA SERVIÇO DOS TÉCNICOS (16/12/2026).
 * 🔵 Dele: *"nessa mesma aba tem botões meio tortos, com os cards abertos ou sem bordas, veja as ações deles
 * também e ajuste - a visão do card fechado também está com problemas de formatação - apure todas as etapas"*.
 *
 * 📏 Medido no Chromium antes do conserto: o card fechado das etapas tinha borda 0, respiro 0 e fundo nenhum
 * (o texto encostava na borda da coluna); "Marcar todos" tinha 60 px de altura ao lado de "Preparar" com 78;
 * na coluna de pedidos a célula de ação era um `td` em flex, com os botões quebrando em três linhas tortas; e
 * Fechar, Devolver, Desfazer, Cancelar e "Concluir os pagos" não tinham borda no meio de botões com borda.
 * O jsdom não faz layout: estas travas leem a FONTE das duas telas; a prova de olho é a sonda do navegador.
 */
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, it, expect } from 'vitest'

const ler = (...p) => readFileSync(join(process.cwd(), 'src', ...p), 'utf8')
const ABA = ler('telas', 'PainelServicoDosTecnicos.vue')
const PEDIDOS = ler('componentes', 'PagamentoTecnicos.vue')
const regra = (fonte, seletor) => {
  const i = fonte.indexOf('\n' + seletor + ' {')
  return i < 0 ? null : fonte.slice(i, fonte.indexOf('}', i) + 1)
}

describe('o card FECHADO das etapas volta a ter cara de card', () => {
  it('a regra do botão não apaga a borda, o respiro e o fundo do card', () => {
    const r = regra(ABA, '.card__abrir--botao')
    expect(r).not.toBeNull()
    expect(r).not.toMatch(/border:\s*0/)
    expect(r).not.toMatch(/padding:\s*0/)
    expect(r).not.toMatch(/background:\s*none/)
    const card = regra(ABA, '.card__abrir')
    expect(card).toMatch(/padding: var\(--e-2\) var\(--e-3\)/)
    expect(card).toMatch(/border: var\(--borda-fina\) solid var\(--borda-forte\)/)
    expect(ABA.indexOf('\n.card__abrir--botao {'), 'e ela vem DEPOIS da do card: a ordem é o que apagava').toBeGreaterThan(ABA.indexOf('\n.card__abrir {'))
  })
})

describe('os botões das duas telas da aba', () => {
  it.each([['PainelServicoDosTecnicos.vue', ABA], ['PagamentoTecnicos.vue', PEDIDOS]])('%s: botão de TEXTO sempre tem borda (sem borda, só os de ícone)', (nome, fonte) => {
    const semBorda = [...fonte.matchAll(/class="([^"]*botao--fantasma[^"]*)"/g)].map((m) => m[1]).filter((c) => !c.includes('botao--icone'))
    expect(semBorda).toEqual([])
  })

  it('no card aberto, os dois blocos de ação do rodapé ficam com a mesma altura', () => {
    expect(regra(ABA, '.acoes--rodape')).toMatch(/align-items: stretch/)
    expect(ABA).toMatch(/\.acoes--rodape \.acoes__grupo \{[^}]*display: flex;[^}]*flex-direction: column/)
    expect(ABA).toMatch(/\.acoes--rodape \.acoes__grade \{[^}]*flex: 1 1 auto/)
  })

  it('na coluna de pedidos a célula de ação é uma célula de tabela; os botões ficam numa faixa dentro dela', () => {
    expect(PEDIDOS).not.toMatch(/<td[^>]*class="pgt__acoes"/)
    expect(PEDIDOS).toMatch(/<td v-if="!somenteVer" class="pgt__acao-celula">\s*<div class="pgt__acoes">/)
    const r = regra(PEDIDOS, '.pgt__acoes')
    expect(r).toMatch(/display: flex/)
    expect(PEDIDOS).toMatch(/\.pgt__acoes \.botao \{[^}]*flex: 1 1 0/)
    expect(PEDIDOS).toMatch(/\.pgt__acoes \.pgt__larga \{[^}]*flex-basis: 100%/)
    expect(PEDIDOS).toMatch(/class="botao botao--pequeno botao--contorno pgt__larga"[^>]*>Aprovar com justificativa/s)
  })

  it('o filtro de data do card de pedidos tem a regra do rótulo que faltava (igual ao da Movimentação)', () => {
    for (const seletor of ['.campo__rotulo', '.campo__rotulo--lado']) expect(regra(PEDIDOS, seletor), seletor).not.toBeNull()
    expect(regra(PEDIDOS, '.campo__rotulo')).toBe(regra(ABA, '.campo__rotulo'))
    expect(regra(PEDIDOS, '.campo__rotulo--lado')).toBe(regra(ABA, '.campo__rotulo--lado'))
    expect(regra(PEDIDOS, '.card__filtro')).toBe(regra(ABA, '.card__filtro'))
    expect(regra(PEDIDOS, '.acoes__titulo')).toBe(regra(ABA, '.acoes__titulo'))
  })
})
