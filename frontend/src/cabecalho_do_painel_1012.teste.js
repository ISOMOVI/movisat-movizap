/**
 * @vitest-environment jsdom
 *
 * O CABEÇALHO PADRÃO DOS PAINÉIS — 10/12 (F18).
 *
 * 🔵 Ele: *"ajuste o cabeçalho padrão dos painéis ... o nome fica feio e o '?'
 * fica flutuando, o cabeçalho pode ser melhorzinho sim"*. 📏 Medido no ar, num
 * Chromium de verdade: na Operação o "?" caía UMA LINHA ABAIXO do título (y 64
 * contra y 30), porque a identidade era `flex-direction: column`; o nome tinha
 * 26 px na Operação e 21 px nas abas; no celular a Operação gastava 276 px.
 *
 * A trava: o "?" é IRMÃO do título, dentro da mesma linha de identidade (e não
 * um bloco abaixo); ações e filtros têm lugares próprios; a 2ª linha só existe
 * quando há filtros; e as duas telas que usam o componente o usam de fato.
 */
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import CabecalhoDoPainel from './componentes/CabecalhoDoPainel.vue'

/* 🚨 O BLOCO <style> REAL É A TAG NO COMEÇO DA LINHA: nas abas e no Serviço
   dos técnicos os COMENTÁRIOS citam "<style scoped>" (no template E dentro do
   CSS), e cortar no primeiro ou no último `<style` partia o arquivo no lugar
   errado (medido duas vezes: a trava reprovou por isso, não pela tela). */
function partes(rel) {
  const t = readFileSync(resolve(__dirname, rel), 'utf-8')
  const i = t.search(/^<style\b[^>]*>/m)
  return { template: t.slice(0, i), css: t.slice(i) }
}
const semComentarios = (s) => s.replace(/<!--[\s\S]*?-->/g, '').replace(/\/\*[\s\S]*?\*\//g, '')

function montar(slots = {}, props = { titulo: 'Operação' }) {
  return mount(CabecalhoDoPainel, { props, slots })
}

describe('CabecalhoDoPainel', () => {
  it('o "?" fica na MESMA linha do título, colado nele', () => {
    const w = montar({ ajuda: 'Como funciona o quadro.' })
    const id = w.find('.cab-painel__id')
    expect(id.exists()).toBe(true)
    expect(id.find('h1').text()).toBe('Operação')
    // a ajuda é irmã do h1, dentro da linha de identidade
    expect(id.find('.ajuda__gatilho').exists()).toBe(true)
    expect(w.find('h1').element.nextElementSibling?.classList.contains('ajuda')).toBe(true)
  })

  it('sem conteúdo de ajuda, não desenha "?" vazio', () => {
    const w = montar()
    expect(w.find('.ajuda__gatilho').exists()).toBe(false)
  })

  it('ações à direita e filtros numa segunda linha', () => {
    const w = montar({
      acoes: '<button type="button">Atualizar</button>',
      filtros: '<input type="search" aria-label="Buscar">',
    })
    expect(w.find('.cab-painel__l1 .cab-painel__acoes button').text()).toBe('Atualizar')
    expect(w.find('.cab-painel__filtros input[type=search]').exists()).toBe(true)
    // a 2ª linha vem DEPOIS da 1ª, não dentro dela
    expect(w.find('.cab-painel__l1 .cab-painel__filtros').exists()).toBe(false)
  })

  it('sem filtros, não há segunda linha vazia', () => {
    const w = montar({ acoes: '<button type="button">Atualizar</button>' })
    expect(w.find('.cab-painel__filtros').exists()).toBe(false)
  })

  it('o nome é limpo: o código da tela NÃO entra no cabeçalho', () => {
    const w = montar({}, { titulo: 'Financeiro' })
    expect(w.text()).not.toMatch(/PNL_\d/)
  })

  it('mantém os nomes que as travas das abas já leem', () => {
    const w = montar({ ajuda: 'x', filtros: '<select><option>a</option></select>' })
    expect(w.find('header.tela__cabecalho').exists()).toBe(true)
    expect(w.find('.painel__identidade .painel__titulo').exists()).toBe(true)
    expect(w.find('.painel__medidas select').exists()).toBe(true)
  })

  it('a Operação, as abas e o Serviço dos técnicos usam o componente', () => {
    for (const tela of ['telas/PainelOperacao.vue', 'telas/PainelAba.vue',
                        'telas/PainelServicoDosTecnicos.vue']) {
      // só o <template>: os comentários do CSS citam o cabeçalho antigo
      const fonte = semComentarios(partes(tela).template)
      expect(fonte, tela).toContain('<CabecalhoDoPainel')
      expect(fonte, tela).not.toMatch(/<header class="tela__cabecalho/)
    }
  })

  /* 🔵 10/12, ele aprovou o mockup com três pedidos: (1) a coluna destacada em
     azul claro vale para a FILA DE TRABALHO de todos os painéis; (2) "Atualizar"
     vira só ícone; (4) *"um pouco mais de sombra nas bordas do card"*, por
     token. A Operação já cumpre; as abas entram quando a F17 liberar. */
  it('Operação: a fila de trabalho (1ª coluna) é a coluna destacada', () => {
    const fonte = readFileSync(resolve(__dirname, 'telas/PainelOperacao.vue'), 'utf-8')
    expect(fonte).toMatch(/'coluna--fila':\s*indice === 0/)
    expect(fonte).toMatch(/\.coluna--fila\s*\{[^}]*background:\s*var\(--acento-suave\)/)
  })

  it('abas: a fila de trabalho é a coluna destacada, com UMA regra só', () => {
    const fonte = readFileSync(resolve(__dirname, 'telas/PainelAba.vue'), 'utf-8')
    expect(fonte).toMatch(/'coluna--fila':\s*indice === 0/)
    expect(fonte).toMatch(/\.coluna--fila\s*\{[^}]*background:\s*var\(--acento-suave\)/)
    // a `.coluna--pagamento` da F17 era a mesma regra com outro nome
    expect(semComentarios(fonte)).not.toMatch(/coluna--pagamento/)
  })

  it('"Atualizar" é só o ícone, com nome para leitor de tela e mouse, nos 3 painéis', () => {
    for (const tela of ['telas/PainelOperacao.vue', 'telas/PainelAba.vue',
                        'telas/PainelServicoDosTecnicos.vue']) {
      const fonte = semComentarios(partes(tela).template)
      const botao = fonte.match(/<button[^>]*aria-label="Atualizar"[^>]*>([\s\S]*?)<\/button>/)
      expect(botao, `${tela}: botão Atualizar com aria-label`).toBeTruthy()
      expect(botao[0], tela).toContain('title="Atualizar"')
      expect(botao[0], tela).toContain('botao--icone')
      expect(botao[1].replace(/<[^>]+>/g, '').trim(), tela).toBe('')
    }
  })

  it('o card tem a sombra própria, por TOKEN, no card compartilhado e nos 3 painéis', () => {
    const tokens = readFileSync(resolve(__dirname, 'estilo/tokens.css'), 'utf-8')
    expect(tokens).toMatch(/--sombra-card:\s*[^;]+;/)
    for (const f of ['componentes/CorpoDoCard.vue', 'telas/PainelOperacao.vue',
                     'telas/PainelAba.vue', 'telas/PainelServicoDosTecnicos.vue']) {
      const css = semComentarios(partes(f).css)
      expect(css, f).toMatch(/\.card__abrir\s*\{[^}]*box-shadow:\s*var\(--sombra-card\)/)
    }
  })

  it('no celular nada vaza: as linhas quebram e a busca ocupa a largura', () => {
    const fonte = readFileSync(resolve(__dirname, 'componentes/CabecalhoDoPainel.vue'), 'utf-8')
    expect(fonte).toMatch(/\.cab-painel__l1\s*\{[^}]*flex-wrap:\s*wrap/)
    expect(fonte).toMatch(/\.cab-painel__filtros\s*\{[^}]*flex-wrap:\s*wrap/)
    expect(fonte).toMatch(/@media \(max-width: 600px\)/)
  })
})
