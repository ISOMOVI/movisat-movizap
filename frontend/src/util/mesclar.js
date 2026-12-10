/* Mesclar a lista nova do servidor na que já está na tela, por `id`
   (09/12/2026, Bloco 4 do plano).

   🔵 O relato dele: o chat interno "trava ao digitar". 📏 A causa medida: o
   laço de 5 s REATRIBUÍA a lista inteira (`mensagens.value = r.mensagens`,
   até 500 mensagens, e as salas também) a cada volta, mesmo sem nada novo --
   e reatribuir é pedir ao Vue para redesenhar tudo, inclusive o que está ao
   lado do campo onde a pessoa digita.

   O que faz:
     · item que não mudou continua sendo o MESMO objeto (o Vue não o redesenha);
     · item que mudou (tique de lida, reação, edição, exclusão) é trocado;
     · `mudou: false` quando nada mudou -- aí quem chama NÃO reatribui.

   ⚠️ Compara só os campos que o SERVIDOR manda. Campo que a tela pendurou no
   objeto (ex.: o endereço da mídia já baixada) não conta como mudança e
   continua no objeto mantido.
*/
function mesmoValor(a, b) {
  if (a === b) return true
  if (a == null || b == null) return false
  if (typeof a !== 'object' || typeof b !== 'object') return false
  return JSON.stringify(a) === JSON.stringify(b)
}

export function mesclarPorId(atuais, novas) {
  const porId = new Map((atuais || []).map((m) => [m.id, m]))
  let mudou = (atuais || []).length !== (novas || []).length
  const lista = (novas || []).map((n, i) => {
    const a = porId.get(n.id)
    if (a && Object.keys(n).every((k) => mesmoValor(a[k], n[k]))) {
      if (!mudou && atuais[i] !== a) mudou = true // mesma coisa, outra ordem
      return a
    }
    mudou = true
    return n
  })
  return { lista, mudou }
}
