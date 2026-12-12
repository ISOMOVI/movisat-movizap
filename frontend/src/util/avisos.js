/* ============================================================================
   A REGRA dos avisos de evento (11/12/2026) -- pura, sem tela e sem rede.
   ----------------------------------------------------------------------------
   🔵 Dele (11/12): *"notificações de eventos ... 30min antes e depois 5min
   antes ... ele aparece e fica 10seg ou até clicar em Ok"*.

   Vale para TODA fonte (hoje só a agenda do Google): o servidor entrega os
   avisos num formato único (`movizap/avisos.py`) e é aqui que se decide
   QUANDO cada um aparece. Doc dono: `docs/20_Avisos_de_Evento.md`.

     · dois momentos: 30 min e 5 min antes do início;
     · painel aberto ENTRE os dois: um aviso com o tempo que falta de verdade,
       e depois o de 5 min; aberto com menos de 5 min: só um;
     · depois que o evento começou, nenhum;
     · cada aviso sai UMA vez por pessoa, evento, horário e momento -- F5 e
       segunda aba não repetem; horário que muda avisa de novo.
   ============================================================================ */

/** Minutos antes do início em que o aviso aparece, do mais longe ao mais perto. */
export const MOMENTOS = [30, 5]
/** O último momento: é o aviso "perto", o que ganha o botão de ação. */
export const PERTO = MOMENTOS[MOMENTOS.length - 1]
/** Quanto o aviso fica na tela, com o painel diante da pessoa. */
export const DURACAO_MS = 10000

const MIN = 60000
const CHAVE = 'movizap.avisos.vistos'
const GUARDA_MS = 60 * MIN // o registro de "já avisei" vive 1 h além do início

/* A FAMÍLIA do aviso (`tipo`) escolhe o ícone aqui e a COR no componente
   (`.aviso-ev--<tipo>`). Fonte nova = uma linha aqui + um bloco de cor lá. */
export const TIPOS = {
  agenda: { icone: 'bi-calendar3' },
}
const ICONE_PADRAO = 'bi-bell'
const ICONE_PERTO = 'bi-stopwatch'

export function iconeDe(tipo, momento) {
  if (momento === PERTO) return ICONE_PERTO
  return (TIPOS[tipo] || {}).icone || ICONE_PADRAO
}

/** Em que momento estamos, dado quanto falta. null = não é hora de avisar. */
export function momentoDe(faltaMs) {
  if (!(faltaMs > 0)) return null
  let achado = null
  for (const m of MOMENTOS) if (faltaMs <= m * MIN) achado = m
  return achado
}

export function chaveDe(aviso, momento) {
  return `${aviso.id}|${aviso.inicio}|${momento}`
}

/** "Em 30 minutos" -- sempre o tempo que falta DE VERDADE, nunca o do momento. */
export function rotuloDe(faltaMs) {
  const m = Math.max(1, Math.round(faltaMs / MIN))
  return m === 1 ? 'Em 1 minuto' : `Em ${m} minutos`
}

function hora(iso) {
  return new Date(iso).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
}

/** "15:30 – 16:00 · Google Meet · Sala 2": horário, ORIGEM (sempre) e local. */
export function linhaDe(aviso) {
  const partes = [aviso.fim ? `${hora(aviso.inicio)} – ${hora(aviso.fim)}` : hora(aviso.inicio)]
  if (aviso.origem) partes.push(aviso.origem)
  if (aviso.local) partes.push(aviso.local)
  return partes.join(' · ')
}

/**
 * Os avisos que devem aparecer AGORA.
 * @param {Array} avisos      o que `/api/avisos` devolveu
 * @param {number} agoraMs    relógio do servidor, em ms
 * @param {(chave:string) => boolean} jaVisto
 */
export function devidos(avisos, agoraMs, jaVisto) {
  const saida = []
  for (const aviso of avisos || []) {
    const inicio = Date.parse(aviso.inicio)
    if (!Number.isFinite(inicio)) continue
    const momento = momentoDe(inicio - agoraMs)
    if (momento === null) continue
    const chave = chaveDe(aviso, momento)
    if (jaVisto(chave)) continue
    saida.push({ chave, aviso, momento, inicio })
  }
  return saida
}

/* ── o "já avisei", por pessoa, neste navegador ─────────────────────────────
   localStorage pode falhar (aba privada, bloqueio): aí o aviso pode repetir
   depois de um F5, e é só isso. */
function tudo() {
  try {
    return JSON.parse(localStorage.getItem(CHAVE) || '{}') || {}
  } catch {
    return {}
  }
}

export function lerVistos(dono) {
  return tudo()[dono || ''] || {}
}

export function marcarVisto(dono, chave, inicioMs, agoraMs) {
  const todos = tudo()
  const meus = todos[dono || ''] || {}
  for (const [c, ate] of Object.entries(meus)) if (ate < agoraMs) delete meus[c]
  meus[chave] = inicioMs + GUARDA_MS
  todos[dono || ''] = meus
  try {
    localStorage.setItem(CHAVE, JSON.stringify(todos))
  } catch { /* sem armazenamento: pode repetir depois do F5 */ }
}
