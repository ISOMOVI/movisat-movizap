/* 17/12/2026 — três pedidos dele para o celular:
   (1) Chat interno: figurinha "um pouco" menor e salvar ao tocar nela
       (*"quando clica na figurinha para salvar, não tem essa função"*);
   (2) Chat interno: *"os botões do chat no mobile, podem ficar ocultos tbm,
       até que eu os abra, dando mais espaço de leitura em tela"*;
   (3) E-mail: *"não abrem leitura ao clicar no mobile, pois não há espaço em
       tela, poderia sobrepor e ter 'x'"*.
   O jsdom não faz layout: aqui se confere a marcação e a regra escrita; o
   desenho se confere abrindo a tela em 390 px. */
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'

const ler = (c) => readFileSync(fileURLToPath(new URL(c, import.meta.url)), 'utf8')
const chat = ler('./telas/ChatInterno.vue')
const email = ler('./telas/Email.vue')
const bloco = (fonte, largura) => {
  const i = fonte.indexOf(`@media (max-width: ${largura}px) {`)
  let n = 0
  for (let j = fonte.indexOf('{', i); j < fonte.length; j++) {
    if (fonte[j] === '{') n++
    if (fonte[j] === '}' && --n === 0) return fonte.slice(i, j + 1)
  }
  return ''
}

describe('Chat interno no celular (17/12)', () => {
  it('a figurinha tem classe própria, menor que a foto, e ganha da regra geral da imagem', () => {
    expect(chat).toContain(":class=\"{ 'balao__imagem--figurinha': ehFigurinha(m) }\"")
    expect(chat).toMatch(/\.balao__imagem\.balao__imagem--figurinha \{[^}]*max-width: 150px/)
  })

  it('tocar na figurinha abre a tela cheia com "Salvar figurinha", que chama a rota da sala', () => {
    expect(chat).toContain('@click="abrirImagem(m)"')
    expect(chat).toMatch(/v-if="figurinhaAberta"[^>]*cheia__salvar[\s\S]{0,200}Salvar figurinha/)
    expect(chat).toContain('/mensagens/${m.id}/salvar-figurinha')
    expect(chat).toContain('@click.stop="salvarFigurinhaAberta"')
  })

  it('os botões do campo ficam recolhidos no celular; sobram o "+" e o Enviar', () => {
    const celular = bloco(chat, 860)
    expect(celular).toContain('.ci__envio:not(.ci__envio--aberto) > *:not(.ci__mais):not(.ci__sempre) { display: none; }')
    expect(celular).toContain('.ci__envio > .ci__mais { display: inline-flex; }')
    expect(chat).toMatch(/class="botao botao--primario ci__sempre"/)
    expect(chat).toContain(":aria-label=\"ferramentasAbertas ? 'Recolher os botões' : 'Mostrar os botões'\"")
    // fora do celular o "+" não existe, e a regra de esconder não vale
    expect(chat.replace(celular, '')).toMatch(/\.ci__mais \{ display: none; \}/)
    expect(chat.replace(celular, '')).not.toContain(':not(.ci__sempre) { display: none; }')
  })
})

describe('E-mail no celular (17/12)', () => {
  it('com mensagem aberta a leitura cobre a tela; sem mensagem, some e a lista fica com o espaço', () => {
    const celular = bloco(email, 760)
    expect(email).toContain(":class=\"{ 'email__leitura--aberta': !!aberta }\"")
    expect(celular).toContain('.email__leitura { display: none; }')
    expect(celular).toMatch(/\.email__leitura\.email__leitura--aberta \{[^}]*position: fixed;[^}]*inset: 0;[^}]*z-index: var\(--z-modal\)/)
  })

  it('o "x" fecha a leitura e só aparece no celular', () => {
    const celular = bloco(email, 760)
    expect(email).toMatch(/email__fechar-leitura"[^>]*\n?[^>]*aria-label="Fechar a leitura" @click="aberta = null"/)
    expect(celular).toContain('.email__fechar-leitura { display: inline-flex;')
    expect(email.replace(celular, '')).toContain('.email__fechar-leitura { display: none; }')
  })
})

describe('Frase de "como se sente hoje" no chat aberto (17/12)', () => {
  it('o campo mantém a largura e só o texto corre, e só quando não cabe', () => {
    expect(chat).toMatch(/ref="recadoCab" class="ci__recado-cab apagado pequeno"/)
    expect(chat).toContain(":class=\"{ 'ci__recado-cab--corre': recadoSobra > 0 }\"")
    expect(chat).toContain('<span class="ci__recado-texto">{{ recadoDoOutro }}</span>')
    expect(chat).toMatch(/\.ci__recado-cab \{ display: inline-block; max-width: 40ch; \}/)   // a dimensão de antes
    expect(chat).toMatch(/\.ci__recado--corre \.ci__recado-texto \{\s*animation: ci-recado-corre/)
    expect(chat).toContain('recadoSobra.value = sobra > 2 ? sobra : 0')
    expect(chat).toMatch(/prefers-reduced-motion: reduce\) \{\s*\.ci__recado-cab--corre \.ci__recado-texto,\s*\.ci__recado--corre \.ci__recado-texto \{ animation: none; \}/)
  })

  it('na lista de conversas a frase também corre quando não cabe (pedido da tarde)', () => {
    expect(chat).toContain('<span v-if="sl.com_recado" v-corre class="ci__recado pequeno apagado" :title="sl.com_recado"><span class="ci__recado-texto">{{ sl.com_recado }}</span></span>')
    expect(chat).toContain('const vCorre = { mounted: medirCorre, updated: medirCorre }')
    expect(chat).toContain("el.classList.toggle('ci__recado--corre', corre)")
  })
})
