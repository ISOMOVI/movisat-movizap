/* ============================================================================
   Os blocos entre TRÊS CRASES, como o WhatsApp os desenha — 🆕 10/12.

   🔵 Dele: *"as mensagens de teste saíram feias e sem a tabulação adequada"*.
   Medido: a mensagem do agendamento é um quadro dentro de ``` (monoespaçado no
   WhatsApp); a bolha do PAINEL mostrava o texto cru em fonte proporcional — as
   crases à vista e os pontinhos desalinhados. Isto separa o texto em pedaços
   `{ mono, texto }`: o `mono` a bolha desenha em fonte monoespaçada, SEM as
   crases, como o WhatsApp.

   🚨 SÓ EXIBIÇÃO: o texto gravado e enviado não muda. Crase sem par fica como
   veio (é texto, não bloco). A quebra de linha logo depois da crase de abertura
   e logo antes da de fechamento sai, porque o WhatsApp também não a mostra.
============================================================================ */
const CERCA = '```'

export function blocosDeTexto(texto) {
  const s = String(texto ?? '')
  const saida = []
  let i = 0
  while (i < s.length) {
    const ini = s.indexOf(CERCA, i)
    if (ini < 0) break
    const fim = s.indexOf(CERCA, ini + CERCA.length)
    if (fim < 0) break
    if (ini > i) saida.push({ mono: false, texto: s.slice(i, ini) })
    let dentro = s.slice(ini + CERCA.length, fim)
    if (dentro.startsWith('\n')) dentro = dentro.slice(1)
    if (dentro.endsWith('\n')) dentro = dentro.slice(0, -1)
    saida.push({ mono: true, texto: dentro })
    i = fim + CERCA.length
    if (s[i] === '\n') i += 1
  }
  if (i < s.length) saida.push({ mono: false, texto: s.slice(i) })
  return saida.length ? saida : [{ mono: false, texto: s }]
}
