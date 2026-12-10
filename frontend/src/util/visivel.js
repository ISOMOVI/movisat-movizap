/* O laço de consulta que respeita a aba oculta (09/12/2026, Bloco 1 do plano).

   🔵 Dele, 09/12: *"go urgente"* — a aba esquecida aberta continuava perguntando
   ao servidor a cada 5–15 s. 📏 08/12: ~100 mil requisições ao painel em 12 h
   (`notificacoes` 20 mil, `chat` 24 mil, `conversas` 31 mil), e só a Caixa e o
   Notificador olhavam `document.hidden` — e nenhum dos dois parava.

   O que faz:
     · com a aba OCULTA, a volta do relógio não chama nada (sem requisição);
     · ao VOLTAR para a aba, uma leitura imediata — quem volta vê o atual na
       hora, sem esperar a próxima volta do relógio;
     · devolve a função que desliga TUDO (relógio e ouvinte) para o
       `onUnmounted`: `setInterval` e ouvinte sobrevivem ao componente.

   🚨 O NOTIFICADOR NÃO USA ISTO DO MESMO JEITO: ele é quem avisa com a aba
   oculta (balão e som) e é a requisição dele que mantém `painel_visto_em`
   carimbado (presença para a distribuição). Ele passa `comAbaOculta` com um
   intervalo mais longo, em vez de parar.
*/
export function repetirVisivel(fn, ms, { lerAoVoltar = true, comAbaOculta = 0 } = {}) {
  /* ⚠️ O espaçamento oculto conta VOLTAS do próprio laço, não `Date.now()`:
     relógio de parede pula (suspensão do notebook, aba congelada pelo
     navegador) e os testes que falsificam só o `setInterval` não o veem. */
  let voltasOcultas = 0
  const volta = () => {
    if (!document.hidden) { voltasOcultas = 0; return fn() }
    // `comAbaOculta` = intervalo mínimo com a aba oculta (0 = não chama).
    if (!comAbaOculta) return
    voltasOcultas += 1
    if (voltasOcultas * ms >= comAbaOculta) { voltasOcultas = 0; fn() }
  }
  const aoMudar = () => { if (!document.hidden && lerAoVoltar) fn() }
  const relogio = setInterval(volta, ms)
  document.addEventListener('visibilitychange', aoMudar)
  return () => {
    clearInterval(relogio)
    document.removeEventListener('visibilitychange', aoMudar)
  }
}
