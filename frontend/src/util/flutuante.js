/* ============================================================================
   ONDE UMA CAIXA FLUTUANTE CABE NA TELA (10/12/2026).
   ----------------------------------------------------------------------------
   🔵 Dele: *"atenção as caixas aparecendo atrás de abas ou páginas"* e *"texto
   do botão da figurinha está cortado"*. Medido num Chromium de verdade: o
   painel de figurinhas abria ancorado à DIREITA do botão e crescia para a
   esquerda -- no computador 2 de 5 pontos ficavam por baixo da coluna da lista
   (e o `section.cartao` com overflow cortava), no celular saía pela esquerda.

   🚨 A REGRA: a caixa sai do contêiner (`<Teleport to="body">`) e é posta pela
   TELA, em `position: fixed`, a partir do retângulo do botão que a abriu:
   · cabe na largura (nunca passa da borda, folga de 8 px);
   · abre para CIMA quando há espaço, senão para baixo;
   · a altura é o que sobra, até o teto pedido.
   Nenhum pai com `overflow` corta, e nenhuma coluna fica por cima.
   ============================================================================ */
export function posicaoFlutuante(rect, { largura = 300, alturaMax = 320, folga = 8 } = {}) {
  const vw = window.innerWidth
  const vh = window.innerHeight
  const w = Math.max(0, Math.min(largura, vw - 2 * folga))
  const left = Math.min(Math.max(folga, rect.left), Math.max(folga, vw - w - folga))
  const acimaLivre = rect.top - 2 * folga
  const abaixoLivre = vh - rect.bottom - 2 * folga
  const acima = acimaLivre >= Math.min(alturaMax, 200) || acimaLivre >= abaixoLivre
  const h = Math.max(120, Math.min(alturaMax, acima ? acimaLivre : abaixoLivre))
  const estilo = { position: 'fixed', left: `${Math.round(left)}px`, width: `${Math.round(w)}px`,
                   maxHeight: `${Math.round(h)}px` }
  if (acima) estilo.bottom = `${Math.round(vh - rect.top + folga)}px`
  else estilo.top = `${Math.round(rect.bottom + folga)}px`
  return estilo
}
