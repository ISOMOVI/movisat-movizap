/* 🆕 17/12 (auditoria do Financeiro): a recarga quando o arquivo de uma tela não
   carrega depois de uma publicação. Fica fora do `index.js` para ser testada
   sem montar o roteador inteiro. A explicação e a medida estão lá. */
const CHAVE_RECARGA = 'movizap.recarga-por-tela'
export function ehFalhaDeCarregarTela(erro) {
  return /Failed to fetch dynamically imported module|error loading dynamically imported module|Importing a module script failed|Unable to preload CSS/i
    .test(String((erro && erro.message) || erro || ''))
}
export function recarregarNaTela(destino, agora = Date.now(), guarda = globalThis.sessionStorage,
                                 ir = (d) => globalThis.location.assign(d)) {
  let ultima = {}
  try { ultima = JSON.parse(guarda.getItem(CHAVE_RECARGA) || '{}') } catch { ultima = {} }
  if (ultima.destino === destino && agora - Number(ultima.em || 0) < 30000) return false
  try { guarda.setItem(CHAVE_RECARGA, JSON.stringify({ destino, em: agora })) } catch { /* sem sessionStorage, recarrega do mesmo jeito */ }
  ir(destino)
  return true
}
