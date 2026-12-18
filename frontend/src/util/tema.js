/* ============================================================================
   TEMAS POR ÉPOCA (17/12/2026) — mockups aprovados por ele (*"100% aprovado"*).

   O servidor decide QUAL tema vale para cada pessoa (`movizap/tema.py`: nasce
   automático, 20 dias antes da data e 1 depois). Aqui mora só o DESENHO: as
   cores, o desenho pequeno de cada tema e os winks.

   🚨 Todo SVG daqui é texto FIXO deste arquivo (nada vem do servidor nem de
   usuário): é por isso que o `TemaDesenho` pode usar `v-html`.
   ============================================================================ */

import { desenhoDoWink, jeitoDoWink } from './winks_desenhos.js'

const ICONE = {
  azevinho: (c) => `<path d="M12 12C5 6 1 9 0 14c5 0 8 1 12-2z" fill="${c[0]}"/><path d="M12 12c6-7 11-4 12 1-5 0-8 2-12-1z" fill="${c[0]}" opacity=".85"/><circle cx="10.5" cy="13.5" r="2.4" fill="${c[1]}"/><circle cx="14" cy="14" r="2.4" fill="${c[1]}"/><circle cx="12.2" cy="10.6" r="2.4" fill="${c[1]}"/>`,
  fogos: (c) => `<g stroke-width="2" stroke-linecap="round"><path d="M12 12V3M12 12v9M12 12H3M12 12h9" stroke="${c[0]}"/><path d="M12 12L5.5 5.5M12 12l6.5 6.5M12 12l6.5-6.5M12 12l-6.5 6.5" stroke="${c[1]}"/></g><circle cx="12" cy="12" r="2.2" fill="${c[2]}"/>`,
  broto: (c) => `<path d="M12 22V11" stroke="${c[1]}" stroke-width="2.2" stroke-linecap="round"/><path d="M12 12C5 12 3 7 3 4c5 0 9 2 9 8z" fill="${c[1]}"/><path d="M12 10c0-5 4-7 9-7 0 4-3 8-9 7z" fill="${c[0]}"/>`,
  mascara: (c) => `<path d="M2 9c3-3 7-3 10 0 3-3 7-3 10 0-1 6-5 9-8 6-1-1-3-1-4 0-3 3-7 0-8-6z" fill="${c[0]}"/><ellipse cx="7.5" cy="11" rx="2.2" ry="1.5" fill="#fff"/><ellipse cx="16.5" cy="11" rx="2.2" ry="1.5" fill="#fff"/><circle cx="12" cy="5" r="1.6" fill="${c[1]}"/><circle cx="4" cy="5" r="1.2" fill="${c[2]}"/><circle cx="20" cy="5" r="1.2" fill="${c[3] || c[2]}"/>`,
  ovo: (c) => `<path d="M12 2c5 0 8 7 8 12a8 8 0 01-16 0c0-5 3-12 8-12z" fill="${c[0]}"/><path d="M4.6 11h14.8M4 15h16" stroke="${c[1]}" stroke-width="2"/><circle cx="12" cy="6.5" r="1.4" fill="${c[2]}"/>`,
  balao: (c) => `<ellipse cx="12" cy="9" rx="7" ry="8" fill="${c[0]}"/><path d="M12 17l-1.5 2h3z" fill="${c[0]}"/><path d="M12 19c-2 2 2 2 0 4" stroke="${c[1]}" stroke-width="1.2" fill="none"/><ellipse cx="9.5" cy="6" rx="1.6" ry="2.4" fill="#fff" opacity=".45"/>`,
  laco: (c) => `<path d="M12 12C6 4 2 6 2 12s4 8 10 0z" fill="${c[0]}"/><path d="M12 12c6-8 10-6 10 0s-4 8-10 0z" fill="${c[1]}"/><path d="M10 13l-3 9 5-4 5 4-3-9z" fill="${c[0]}" opacity=".85"/><circle cx="12" cy="12" r="2.4" fill="${c[2] || c[1]}"/>`,
  engrenagem: (c) => `<path d="M12 1l2 3 3.5-1 .5 3.6 3.6.5-1 3.5 3 2-3 2 1 3.5-3.6.5-.5 3.6-3.5-1-2 3-2-3-3.5 1-.5-3.6-3.6-.5 1-3.5-3-2 3-2-1-3.5 3.6-.5.5-3.6 3.5 1z" fill="${c[0]}"/><circle cx="12" cy="12" r="4" fill="#fff"/><circle cx="12" cy="12" r="1.8" fill="${c[1]}"/>`,
  estrela: (c) => `<path d="M12 1.5l3.1 6.6 7.2.9-5.3 5 1.4 7.2L12 17.6 5.6 21.2 7 14 1.7 9l7.2-.9z" fill="${c[1]}" stroke="${c[0]}" stroke-width="1"/>`,
  losango: (c) => `<rect x="1" y="4" width="22" height="16" rx="2" fill="${c[0]}"/><path d="M12 6l8.5 6-8.5 6-8.5-6z" fill="${c[1]}"/><circle cx="12" cy="12" r="3.3" fill="${c[2]}"/>`,
  faixas: (c) => `<circle cx="12" cy="12" r="10.5" fill="${c[1]}"/><path d="M2.2 8.4h19.6A10.5 10.5 0 002.2 8.4z" fill="${c[0]}"/><path d="M2.2 15.6h19.6a10.5 10.5 0 01-19.6 0z" fill="${c[2]}"/>`,
  flor: (c) => `<g fill="${c[0]}"><circle cx="12" cy="5.5" r="4"/><circle cx="18.2" cy="10" r="4"/><circle cx="15.8" cy="17.3" r="4"/><circle cx="8.2" cy="17.3" r="4"/><circle cx="5.8" cy="10" r="4"/></g><circle cx="12" cy="12" r="3.4" fill="${c[1]}"/>`,
}

/* ⚠️ Os nomes e a ordem dos winks são os MESMOS de `movizap/tema.py`: o texto
   da mensagem ("[wink] Natal · Neve") é lido de volta por `lerWink`. */
export const TEMAS = {
  natal: { nome: 'Natal', cores: ['#1f7a4d', '#c0392b', '#c9a227'], icone: 'azevinho', winks: ['Neve', 'Presente', 'Sino', 'Estrela'] },
  'ano-novo': { nome: 'Ano novo', cores: ['#c9a227', '#1e3a8a', '#e5e7eb'], icone: 'fogos', winks: ['Fogos', 'Brinde', 'Contagem', 'Confete dourado'] },
  inicio: { nome: 'Início de ano', cores: ['#38bdf8', '#16a34a', '#f59e0b'], icone: 'broto', winks: ['Broto', 'Sol nascendo', 'Foguete', 'Meta batida'] },
  carnaval: { nome: 'Carnaval', cores: ['#7c3aed', '#f59e0b', '#16a34a', '#db2777'], icone: 'mascara', winks: ['Confete', 'Serpentina', 'Máscara', 'Batucada'] },
  pascoa: { nome: 'Páscoa', cores: ['#a78bfa', '#f9a8d4', '#fde68a'], icone: 'ovo', winks: ['Ovo surpresa', 'Coelho', 'Cenoura', 'Chocolate'] },
  aniversario: { nome: 'Aniversário', cores: ['#f97316', '#db2777', '#2563eb'], icone: 'balao', winks: ['Balões', 'Bolo', 'Parabéns', 'Presente'] },
  tiradentes: { nome: 'Tiradentes', cores: ['#16a34a', '#eab308', '#1d4ed8'], icone: 'laco', winks: ['Bandeira', 'Laço', 'Sino', 'Estrela'] },
  trabalho: { nome: 'Dia do Trabalho', cores: ['#2563eb', '#f59e0b', '#64748b'], icone: 'engrenagem', winks: ['Aplauso', 'Engrenagens', 'Troféu', 'Café'] },
  'nove-julho': { nome: 'Revolução Constitucionalista (SP)', cores: ['#111827', '#f8fafc', '#b91c1c'], icone: 'faixas', winks: ['Bandeira paulista', 'Estrela', 'Obelisco', '9 de julho'] },
  independencia: { nome: 'Independência', cores: ['#15803d', '#eab308', '#1d4ed8'], icone: 'losango', winks: ['Bandeira', 'Fogos', 'Losango', 'Desfile'] },
  aparecida: { nome: 'Nossa Senhora Aparecida', cores: ['#1d4ed8', '#c9a227', '#93c5fd'], icone: 'flor', winks: ['Estrelas', 'Flores', 'Luz', 'Manto'] },
  republica: { nome: 'Proclamação da República', cores: ['#15803d', '#eab308', '#1d4ed8'], icone: 'estrela', winks: ['Bandeira', 'Estrela', 'Faixa', 'Fogos'] },
  consciencia: { nome: 'Consciência Negra', cores: ['#b91c1c', '#111827', '#15803d'], icone: 'faixas', winks: ['Sol', 'Tambor', 'Faixa tricolor', 'Estrela'] },
}

/* 🆕 17/12 (tarde), dele: *"estava melhor"* e *"chapeuzinho de natal tbm, esse foi
   o mockup dos desenhos aprovados, no ícone do user"*. O NATAL usa os desenhos
   do mockup aprovado; os outros temas ficam com o desenho pequeno até ganharem
   os seus. */
const PROPRIOS = {
  natal: {
    // o gorro apoiado na foto, com o anel fino em volta
    enfeite: `<svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="46.5" fill="none" stroke="#1f7a4d" stroke-width="2" stroke-dasharray="12 5" opacity=".8"/><circle cx="50" cy="50" r="46.5" fill="none" stroke="#c0392b" stroke-width="2.2" stroke-dasharray="5 29" stroke-dashoffset="-12" opacity=".9"/><g transform="translate(-4 -6) rotate(-22 30 22)"><path d="M10 30 C14 8 34 0 52 10 C44 12 40 20 40 30 Z" fill="#c0392b"/><rect x="6" y="27" width="38" height="8" rx="4" fill="#fff" stroke="#e2e8f0" stroke-width="1"/><circle cx="53" cy="11" r="5" fill="#fff" stroke="#e2e8f0" stroke-width="1"/></g></svg>`,
    // dois pinheiros sobre a neve, no pé do menu
    pe: `<svg viewBox="0 0 180 64" width="150" height="54" aria-hidden="true"><path d="M22 60 L36 30 L30 30 L40 12 L50 30 L44 30 L58 60 Z" fill="#27935d"/><path d="M70 60 L80 40 L76 40 L84 24 L92 40 L88 40 L98 60 Z" fill="#1f7a4d"/><path d="M0 60 Q45 52 90 60 T180 58 L180 64 L0 64 Z" fill="#e2e8f0"/><circle cx="40" cy="11" r="2.5" fill="#c9a227"/></svg>`,
    // azevinho de três folhas no canto de cima e a estrela no de baixo
    canto: `<svg viewBox="0 0 46 46" width="46" height="46" aria-hidden="true"><path d="M24 22 C10 12 2 18 1 27 C10 27 17 29 24 22Z" fill="#1f7a4d"/><path d="M24 22 C34 8 43 13 45 22 C36 23 30 27 24 22Z" fill="#27935d"/><path d="M24 22 C20 8 26 2 33 1 C34 9 31 16 24 22Z" fill="#23875a"/><circle cx="21" cy="25" r="4" fill="#c0392b"/><circle cx="28" cy="26" r="4" fill="#d6453a"/><circle cx="24.5" cy="19.5" r="4" fill="#b53224"/></svg>`,
    cantoBaixo: `<svg viewBox="0 0 34 34" width="34" height="34" aria-hidden="true"><path d="M17 2 L20.5 12.5 L31.5 12.5 L22.5 19 L26 30 L17 23.3 L8 30 L11.5 19 L2.5 12.5 L13.5 12.5 Z" fill="#c9a227" opacity=".9"/></svg>`,
    botao: `<svg viewBox="0 0 20 20" width="15" height="15" aria-hidden="true"><path d="M10 1.5l2.3 5.4 5.9.5-4.5 3.9 1.4 5.7L10 14l-5.1 3 1.4-5.7L1.8 7.4l5.9-.5z" fill="#f4d35e"/></svg>`,
    estilo: {
      '--tema-botao': 'linear-gradient(135deg, #c0392b 0%, #a52a1f 55%, #1f7a4d 56%, #186a41 100%)',
      '--tema-3': '#c9a227',
    },
  },
}

/* ---- 🆕 17/12 (tarde): AS PEÇAS PRÓPRIAS DOS OUTROS 12 TEMAS ----------------
   Dele: *"siga os demais temas"*. Cada tema ganha o que o Natal tem: o enfeite da
   foto (com um "chapéu" ou um selo do tema), o pé do menu, os dois cantos do
   quadro e o desenho do Enviar. Os desenhos reaproveitam os dos winks. */
const ESTRELA_BOTAO = `<svg viewBox="0 0 20 20" width="15" height="15" aria-hidden="true"><path d="M10 1.5l2.3 5.4 5.9.5-4.5 3.9 1.4 5.7L10 14l-5.1 3 1.4-5.7L1.8 7.4l5.9-.5z" fill="#f4d35e"/></svg>`
const anel = (a, b) => `<circle cx="50" cy="50" r="46.5" fill="none" stroke="${a}" stroke-width="2" stroke-dasharray="12 5" opacity=".85"/><circle cx="50" cy="50" r="46.5" fill="none" stroke="${b}" stroke-width="2.2" stroke-dasharray="5 29" stroke-dashoffset="-12" opacity=".95"/>`
const posto = (nome, cores, x, y, k) => `<g transform="translate(${x} ${y}) scale(${k})">${desenhoDoWink(nome, cores)}</g>`
const CHAPEU = {
  // cone de festa, inclinado sobre a foto
  cone: (a, b, c) => `<g transform="translate(2 -16) rotate(-20 24 24)"><path d="M24 2L41 40H7z" fill="${a}"/><path d="M15.5 24h17M11.5 33h25" stroke="${b}" stroke-width="4.5"/><circle cx="24" cy="3" r="5" fill="${c}"/></g>`,
  // orelhas de coelho
  orelhas: () => `<path d="M36 24C29 4 32-10 38-10s8 14 5 32z" fill="#f8fafc" stroke="#94a3b8" stroke-width="1.6"/><path d="M38 17c-2-11-1-19 1-19" stroke="#f9a8d4" stroke-width="3.2" stroke-linecap="round" fill="none"/><path d="M64 24c7-20 4-34-2-34s-8 14-5 32z" fill="#f8fafc" stroke="#94a3b8" stroke-width="1.6"/><path d="M62 17c2-11 1-19-1-19" stroke="#f9a8d4" stroke-width="3.2" stroke-linecap="round" fill="none"/>`,
  // capacete de obra
  capacete: () => `<path d="M21 27a29 27 0 0158 0z" fill="#f59e0b"/><path d="M50 1v25" stroke="#d97706" stroke-width="6"/><rect x="14" y="24" width="72" height="8" rx="4" fill="#d97706"/>`,
  // coroa
  coroa: () => `<path d="M29 22l3-20 9 11 9-15 9 15 9-11 3 20z" fill="#c9a227" stroke="#a8851a" stroke-width="1.4"/><circle cx="50" cy="-3" r="3.2" fill="#1d4ed8"/><circle cx="32" cy="1" r="2.4" fill="#b91c1c"/><circle cx="68" cy="1" r="2.4" fill="#b91c1c"/>`,
}
function pecas(id, { chapeu, selo, pe, canto, baixo }) {
  const t = TEMAS[id]
  const [a, b, c] = t.cores
  const tom = (cor) => (cor === '#f8fafc' || cor === '#e5e7eb' || cor === '#fde68a' ? a : cor)
  const topo = chapeu ? CHAPEU[chapeu](tom(a), tom(b), tom(c || b)) : posto(selo, t.cores, 60, -6, 1)
  return {
    enfeite: `<svg viewBox="0 0 100 100" aria-hidden="true">${anel(tom(a), tom(b === a ? c : b))}${topo}</svg>`,
    pe: `<svg viewBox="0 0 180 64" width="150" height="54" aria-hidden="true">${posto(pe[0], t.cores, 14, 14, 1.15)}${posto(pe[1], t.cores, 74, 24, 0.9)}<path d="M0 60 Q45 54 90 60 T180 58 L180 64 L0 64 Z" fill="#e2e8f0"/></svg>`,
    canto: `<svg viewBox="0 0 40 40" width="46" height="46" aria-hidden="true">${desenhoDoWink(canto, t.cores)}</svg>`,
    cantoBaixo: `<svg viewBox="0 0 40 40" width="32" height="32" aria-hidden="true">${desenhoDoWink(baixo, t.cores)}</svg>`,
    botao: ESTRELA_BOTAO,
  }
}
Object.assign(PROPRIOS, {
  'ano-novo': pecas('ano-novo', { chapeu: 'cone', pe: ['Fogos', 'Brinde'], canto: 'Fogos', baixo: 'Contagem' }),
  inicio: pecas('inicio', { selo: 'Broto', pe: ['Sol nascendo', 'Foguete'], canto: 'Broto', baixo: 'Meta batida' }),
  carnaval: pecas('carnaval', { selo: 'Máscara', pe: ['Batucada', 'Serpentina'], canto: 'Máscara', baixo: 'Confete' }),
  pascoa: pecas('pascoa', { chapeu: 'orelhas', pe: ['Ovo surpresa', 'Cenoura'], canto: 'Ovo surpresa', baixo: 'Chocolate' }),
  aniversario: pecas('aniversario', { chapeu: 'cone', pe: ['Bolo', 'Presente'], canto: 'Balões', baixo: 'Parabéns' }),
  tiradentes: pecas('tiradentes', { selo: 'Laço', pe: ['Bandeira', 'Sino'], canto: 'Laço', baixo: 'Estrela' }),
  trabalho: pecas('trabalho', { chapeu: 'capacete', pe: ['Engrenagens', 'Café'], canto: 'Troféu', baixo: 'Aplauso' }),
  'nove-julho': pecas('nove-julho', { selo: 'Bandeira paulista', pe: ['Obelisco', 'Bandeira paulista'], canto: 'Bandeira paulista', baixo: '9 de julho' }),
  independencia: pecas('independencia', { selo: 'Losango', pe: ['Bandeira', 'Desfile'], canto: 'Bandeira', baixo: 'Losango' }),
  aparecida: pecas('aparecida', { chapeu: 'coroa', pe: ['Flores', 'Luz'], canto: 'Flores', baixo: 'Estrelas' }),
  republica: pecas('republica', { selo: 'Estrela', pe: ['Bandeira', 'Faixa'], canto: 'Faixa', baixo: 'Estrela' }),
  consciencia: pecas('consciencia', { selo: 'Sol', pe: ['Tambor', 'Sol'], canto: 'Faixa tricolor', baixo: 'Tambor' }),
})

/** As peças próprias de um tema (pé do menu, cantos e o desenho do Enviar). */
export function svgProprio(id, parte) {
  const t = temaValido(id)
  if (!t) return ''
  const proprio = PROPRIOS[t]?.[parte]
  if (proprio) return proprio
  if (parte === 'pe') return svgIcone(t, 34)
  if (parte === 'canto') return svgIcone(t, 38)
  if (parte === 'botao') return svgIcone(t, 15)
  return ''
}

/** O desenho de UM wink do tema (40 x 40). */
export function svgWink(id, indice, tam = 34) {
  const t = TEMAS[temaValido(id)]
  const nome = t?.winks?.[indice]
  if (!nome) return ''
  const miolo = desenhoDoWink(nome, t.cores)
  return miolo ? `<svg viewBox="0 0 40 40" width="${tam}" height="${tam}" aria-hidden="true">${miolo}</svg>` : svgIcone(id, tam)
}

export const PREFIXO_WINK = '[wink] '
const CLARAS = ['#f8fafc', '#e5e7eb', '#fde68a']
const clara = (cor) => CLARAS.includes(cor)

export function temaValido(id) {
  return id && Object.prototype.hasOwnProperty.call(TEMAS, id) ? id : null
}

/** O desenho pequeno do tema (24 x 24). */
export function svgIcone(id, tam = 24) {
  const t = TEMAS[temaValido(id)]
  if (!t) return ''
  return `<svg viewBox="0 0 24 24" width="${tam}" height="${tam}" aria-hidden="true">${ICONE[t.icone](t.cores)}</svg>`
}

/** O enfeite em volta da foto: anel fino, toques na segunda cor e o desenho no canto. */
export function svgEnfeite(id) {
  const t = TEMAS[temaValido(id)]
  if (!t) return ''
  if (PROPRIOS[id]?.enfeite) return PROPRIOS[id].enfeite
  return `<svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="46.5" fill="none" stroke="${t.cores[0]}" stroke-width="2" stroke-dasharray="14 5" opacity=".8"/>`
    + `<circle cx="50" cy="50" r="46.5" fill="none" stroke="${t.cores[1]}" stroke-width="2.2" stroke-dasharray="5 33" stroke-dashoffset="-14" opacity=".95"/>`
    + `<g transform="translate(62 0) scale(1.45)">${ICONE[t.icone](t.cores)}</g></svg>`
}

/** O fio de luzes do menu lateral. */
export function svgFio(id) {
  const t = TEMAS[temaValido(id)]
  if (!t) return ''
  const luzes = [12, 36, 60, 84, 108, 132, 156, 180].map((x, i) => {
    const cor = t.cores[i % t.cores.length]
    return `<circle cx="${x}" cy="${i % 2 ? 8 : 10}" r="2.6" fill="${cor === '#111827' ? '#94a3b8' : cor}"/>`
  }).join('')
  return `<svg viewBox="0 0 192 18" preserveAspectRatio="none" aria-hidden="true"><path d="M0 3 Q24 15 48 4 T96 4 T144 4 T192 3" fill="none" stroke="currentColor" stroke-width="1" opacity=".45"/>${luzes}</svg>`
}

/** As cores de trabalho do tema na MINHA tela (borda, fio do cabeçalho e o Enviar). */
export function estiloDoTema(id) {
  const t = TEMAS[temaValido(id)]
  if (!t) return null
  const [a, b, c] = t.cores
  const segunda = clara(b) ? c : b
  const contorno = clara(c) ? b : c
  const principal = clara(a) ? b : a
  return {
    '--tema-1': principal,
    '--tema-2': segunda,
    '--tema-3': contorno,
    '--tema-fio': `repeating-linear-gradient(90deg, ${a} 0 18px, transparent 18px 24px, ${segunda} 24px 30px, transparent 30px 36px, ${contorno} 36px 42px, transparent 42px 48px)`,
    '--tema-botao': `linear-gradient(135deg, ${principal} 0%, ${principal} 55%, ${segunda} 56%, ${segunda} 100%)`,
    ...(PROPRIOS[id]?.estilo || {}),
  }
}

/** Põe o tema na RAIZ da página: é o que o título de todas as telas lê (`base.css`). */
export function aplicarTema(id) {
  const raiz = document.documentElement
  const estilo = estiloDoTema(id)
  if (!estilo) {
    delete raiz.dataset.tema
    raiz.style.removeProperty('--tema-fio')
    return
  }
  raiz.dataset.tema = temaValido(id)
  raiz.style.setProperty('--tema-fio', estilo['--tema-fio'])
}

/** "[wink] Natal · Neve" -> { tema: 'natal', indice: 0, nome: 'Neve', temaNome: 'Natal' } (ou null). */
export function lerWink(texto) {
  if (typeof texto !== 'string' || !texto.startsWith(PREFIXO_WINK)) return null
  const [temaNome, nome] = texto.slice(PREFIXO_WINK.length).split(' · ')
  const tema = Object.keys(TEMAS).find((k) => TEMAS[k].nome === temaNome)
  if (!tema) return null
  const indice = TEMAS[tema].winks.indexOf(nome)
  return indice < 0 ? null : { tema, indice, nome, temaNome }
}

/** A prévia da lista não mostra o prefixo técnico. */
export function semPrefixoWink(texto) {
  return typeof texto === 'string' && texto.startsWith(PREFIXO_WINK)
    ? `Wink: ${texto.slice(PREFIXO_WINK.length)}` : texto
}

/** As peças de uma cena de wink (3 s). O JEITO vem do próprio wink: neve e confete
    caem, presente salta com brilho, sino balança, estrela risca, fogos estouram... */
export function cenaDoWink(id, indice) {
  const nome = TEMAS[temaValido(id)]?.winks?.[indice]
  const jeito = jeitoDoWink(nome)
  if (jeito === 'chuva') {
    return Array.from({ length: 22 }, (_, i) => ({
      jeito, tam: 14 + ((i * 7) % 16),
      estilo: { left: `${(i * 43) % 96}%`, top: '0', animationDuration: `${1.6 + ((i * 3) % 10) / 10}s`, animationDelay: `${((i * 7) % 12) / 10}s` },
    }))
  }
  if (jeito === 'sobe') {
    return Array.from({ length: 5 }, (_, i) => ({
      jeito, tam: 44 + ((i * 9) % 24),
      estilo: { left: `${8 + i * 19}%`, bottom: '0', animationDelay: `${(i % 3) * 0.25}s` },
    }))
  }
  if (jeito === 'explode') {
    return [[18, 22, 0], [62, 12, 0.35], [40, 44, 0.7]].map(([x, y, espera], i) => ({
      jeito, tam: 96 - i * 12, estilo: { left: `${x}%`, top: `${y}%`, animationDelay: `${espera}s` },
    }))
  }
  if (jeito === 'balanco') return [{ jeito, tam: 96, estilo: { left: 'calc(50% - 48px)', top: '10px' } }]
  if (jeito === 'risco') return [{ jeito, tam: 64, estilo: { left: '0', top: '55%' } }]
  if (jeito === 'gira') return [{ jeito, tam: 110, estilo: { left: 'calc(50% - 55px)', top: '22%' } }]
  return [
    { jeito: 'salto', tam: 110, estilo: { left: 'calc(50% - 55px)', top: '24%' } },
    { jeito: 'brilho', parte: 'botao', tam: 30, estilo: { left: 'calc(50% - 70px)', top: '18%' } },
    { jeito: 'brilho', parte: 'botao', tam: 22, estilo: { left: 'calc(50% + 48px)', top: '22%', animationDelay: '.2s' } },
  ]
}

const CHAVE_MUDO = 'movizap.winks.mudo'
export const winksMudos = () => localStorage.getItem(CHAVE_MUDO) === '1'
export const silenciarWinks = (sim) => (sim ? localStorage.setItem(CHAVE_MUDO, '1') : localStorage.removeItem(CHAVE_MUDO))
