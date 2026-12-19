/* ============================================================================
   🆕 18/12 — O PERFIL DE CORES da pessoa (Minha conta). Mockup de 18/12:
   `C:\code\movizap_painel\mockup\perfil_de_cores.html` (perfis prontos, bolinha,
   régua, código da cor, acabamento Fosco / Brilhante / Neon, legibilidade).
   ----------------------------------------------------------------------------
   A pessoa escolhe DUAS cores (menu e destaque) e o acabamento. Tudo o mais é
   CALCULADO aqui -- letra do menu, item ativo, selo, tom do destaque -- para
   que todo texto passe 4,5:1. 🚨 A MESMA CONTA mora no servidor
   (`movizap/cores.py`), que recusa o que não passa; as duas são conferidas
   contra os mesmos casos (`util/cores_casos_1812.json`).
   ⚠️ O painel tem UM destaque (`--acento`), usado como TEXTO sobre branco e
   como FUNDO de botão com letra branca. Por isso o destaque aplicado é o tom da
   cor escolhida escurecido até passar 4,5 sobre branco, sobre o cinza claro e
   sobre o tom suave -- e a letra do botão é sempre branca.
   ⚠️ Sem perfil gravado (`null`) nada é aplicado: o painel fica como sempre.
   Verde, amarelo e vermelho de situação e as cores da conversa não mudam.
   ============================================================================ */

export const ACABAMENTOS = ['fosco', 'brilhante', 'neon']

/* Os perfis prontos. Os oito primeiros são os fundos de menu que existiam
   (09/12); "Movisat" é o padrão e grava `null`. */
export const PERFIS = [
  { id: 'movisat', nome: 'Movisat', menu: '#04034D', destaque: '#2563EB', acabamento: 'fosco', padrao: true },
  { id: 'preto', nome: 'Preto', menu: '#141414', destaque: '#2563EB', acabamento: 'fosco' },
  { id: 'vermelho', nome: 'Vermelho', menu: '#D52B2B', destaque: '#2563EB', acabamento: 'fosco' },
  { id: 'vinho', nome: 'Vinho', menu: '#B8235A', destaque: '#2563EB', acabamento: 'fosco' },
  { id: 'laranja', nome: 'Laranja', menu: '#E8792B', destaque: '#2563EB', acabamento: 'fosco' },
  { id: 'amarelo', nome: 'Amarelo', menu: '#F2C318', destaque: '#2563EB', acabamento: 'fosco' },
  { id: 'verde', nome: 'Verde', menu: '#8CC63F', destaque: '#2563EB', acabamento: 'fosco' },
  { id: 'azul', nome: 'Azul claro', menu: '#3FA6DE', destaque: '#2563EB', acabamento: 'fosco' },
  { id: 'grafite', nome: 'Grafite', menu: '#1B1E24', destaque: '#3FA6DE', acabamento: 'fosco' },
  { id: 'areia', nome: 'Areia', menu: '#E7DCC8', destaque: '#8A5A2B', acabamento: 'fosco' },
  { id: 'neon-ciano', nome: 'Neon ciano', menu: '#00E5FF', destaque: '#00B8D9', acabamento: 'neon' },
  { id: 'neon-rosa', nome: 'Neon rosa', menu: '#FF2D95', destaque: '#FF2D95', acabamento: 'neon' },
  { id: 'neon-verde', nome: 'Neon verde', menu: '#39FF14', destaque: '#22C55E', acabamento: 'neon' },
]

/* ---------- conta de cor (igual, passo a passo, à de `movizap/cores.py`) ---------- */
export function hsl2rgb(h, s, l) {
  s /= 100; l /= 100
  const k = (n) => (n + h / 30) % 12
  const a = s * Math.min(l, 1 - l)
  const f = (n) => l - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1)))
  return [Math.round(f(0) * 255), Math.round(f(8) * 255), Math.round(f(4) * 255)]
}
export function rgb2hsl([r, g, b]) {
  r /= 255; g /= 255; b /= 255
  const mx = Math.max(r, g, b); const mn = Math.min(r, g, b); const d = mx - mn
  let h = 0
  const l = (mx + mn) / 2
  const s = d === 0 ? 0 : d / (1 - Math.abs(2 * l - 1))
  if (d !== 0) {
    if (mx === r) h = ((g - b) / d) % 6
    else if (mx === g) h = (b - r) / d + 2
    else h = (r - g) / d + 4
    h *= 60
    if (h < 0) h += 360
  }
  return { h: Math.round(h) % 360, s: Math.round(s * 100), l: Math.round(l * 100) }
}
export const hex = ([r, g, b]) => '#' + [r, g, b].map((v) => v.toString(16).padStart(2, '0')).join('').toUpperCase()
export function deHex(t) {
  const m = /^#?([0-9a-f]{6})$/i.exec(String(t ?? '').trim())
  if (!m) return null
  const n = parseInt(m[1], 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}
function lum([r, g, b]) {
  const c = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4) }
  return 0.2126 * c(r) + 0.7152 * c(g) + 0.0722 * c(b)
}
export function contraste(a, b) {
  const la = lum(a); const lb = lum(b)
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05)
}
const mistura = (cima, baixo, a) => cima.map((v, i) => Math.round(v * a + baixo[i] * (1 - a)))
const rgba = ([r, g, b], a) => `rgba(${r}, ${g}, ${b}, ${a})`
const BRANCO = [255, 255, 255]
const PRETO_SUAVE = [17, 17, 17]
const PRETO = [0, 0, 0]
const CINZA_CLARO = [241, 245, 249]   // = --superficie-2
const ERRO = [220, 38, 38]            // = --erro (selo de menção, letra branca)

/* A letra que passa 4,5 em TODOS os fundos dados (as pontas do reflexo). */
export function letraPara(fundos) {
  const pior = (c) => Math.min(...fundos.map((f) => contraste(c, f)))
  const w = pior(BRANCO); const p = pior(PRETO_SUAVE); const k = pior(PRETO)
  if (w >= 4.5 && w >= p) return { cor: BRANCO, razao: w, nome: 'branca' }
  if (p >= 4.5) return { cor: PRETO_SUAVE, razao: p, nome: 'preta' }
  if (w >= 4.5) return { cor: BRANCO, razao: w, nome: 'branca' }
  if (k >= 4.5 || k >= w) return { cor: PRETO, razao: k, nome: 'preta' }
  return { cor: BRANCO, razao: w, nome: 'branca' }
}

/* O que o acabamento faz com a cor escolhida. */
export function efetiva(c, acabamento) {
  if (acabamento === 'neon') return { h: c.h, s: 100, l: Math.max(52, Math.min(62, c.l < 30 ? 56 : c.l)) }
  if (acabamento === 'brilhante') return { h: c.h, s: Math.max(c.s, Math.min(100, c.s + 12)), l: c.l }
  return { ...c }
}

/* A cor que o acabamento aplica, em hex. 🚨 Quando o acabamento não muda a cor (fosco, ou brilhante
   já no máximo), vale o CÓDIGO EXATO escolhido: a volta por matiz/intensidade/claridade arredonda e
   trocaria #F2C318 por #F2C218. */
export function corAplicada(codigo, acabamento) {
  const rgb = deHex(codigo)
  const c = rgb2hsl(rgb)
  const e = efetiva(c, acabamento)
  return (e.h === c.h && e.s === c.s && e.l === c.l) ? rgb : hsl2rgb(e.h, e.s, e.l)
}

/* Normaliza o que veio do servidor ou da tela: `null` se não serve. */
export function normalizarCores(c) {
  if (!c) return null
  const menu = deHex(c.menu); const destaque = deHex(c.destaque)
  if (!menu || !destaque) return null
  const acabamento = ACABAMENTOS.includes(c.acabamento) ? c.acabamento : 'fosco'
  return { menu: hex(menu), destaque: hex(destaque), acabamento }
}

/** O perfil inteiro: as variáveis CSS, a tabela de legibilidade e os ajustes ditos à pessoa. */
export function calcular(entrada) {
  const c = normalizarCores(entrada)
  if (!c) return null
  const neon = c.acabamento === 'neon'
  const brilho = c.acabamento === 'brilhante'
  const m = efetiva(rgb2hsl(deHex(c.menu)), c.acabamento)
  const d = efetiva(rgb2hsl(deHex(c.destaque)), c.acabamento)
  let mRgb = corAplicada(c.menu, c.acabamento)
  const dRgb = corAplicada(c.destaque, c.acabamento)
  const v = {}
  const linhas = []
  const ajustes = []
  let fundosDoMenu

  if (neon) {
    const topo = hsl2rgb(m.h, 45, 9); const pe = hsl2rgb(m.h, 45, 5)
    let ml = m.l
    while (ml < 92 && contraste(mRgb, mistura(mRgb, topo, 0.14)) < 4.6) { ml += 1; mRgb = hsl2rgb(m.h, m.s, ml) }
    if (ml !== m.l) ajustes.push(`A luz do menu foi clareada para ${hex(mRgb)}: no tom escolhido ela não se leria sobre o fundo escuro.`)
    const letra = [230, 234, 242]
    const ativo = mistura(mRgb, topo, 0.14)
    const selo = letraPara([mRgb])
    fundosDoMenu = [topo, pe]
    v['--menu-fundo'] = `linear-gradient(180deg, ${hex(topo)}, ${hex(pe)})`
    v['--menu-texto'] = hex(letra)
    v['--menu-texto-forte'] = hex(mRgb)
    v['--menu-rotulo'] = hex(mRgb)
    v['--menu-hover'] = 'rgba(255, 255, 255, .08)'
    v['--menu-borda'] = rgba(mRgb, 0.35)
    v['--menu-borda-forte'] = rgba(mRgb, 0.55)
    v['--menu-ativo-fundo'] = hex(ativo)
    v['--menu-ativo-barra'] = hex(mRgb)
    v['--menu-selo-fundo'] = hex(mRgb)
    v['--menu-selo-texto'] = hex(selo.cor)
    v['--menu-selo-ativo'] = hex(mRgb)
    v['--menu-logo-inverte'] = '1'
    linhas.push({ onde: 'Letra do menu', letra: hex(letra), fundo: hex(topo), razao: Math.min(contraste(letra, topo), contraste(letra, pe)) })
    linhas.push({ onde: 'Rótulo de grupo', letra: hex(mRgb), fundo: hex(topo), razao: Math.min(contraste(mRgb, topo), contraste(mRgb, pe)) })
    linhas.push({ onde: 'Item ativo do menu', letra: hex(mRgb), fundo: hex(ativo), razao: contraste(mRgb, ativo) })
    linhas.push({ onde: 'Selo de não lidas', letra: hex(selo.cor), fundo: hex(mRgb), razao: selo.razao })
    ajustes.push('No neon o fundo do menu escurece e a cor escolhida vira a luz: barra, selo, item ativo e marca.')
  } else {
    let escolhida = null; let topo = mRgb; let pe = mRgb; let delta = 0
    for (const dl of (brilho ? [7, 5, 3, 1, 0] : [0])) {
      const t = dl ? mistura(BRANCO, hsl2rgb(m.h, m.s, Math.min(96, m.l + dl)), 0.10) : mRgb
      const p = dl ? hsl2rgb(m.h, m.s, Math.max(2, m.l - dl)) : mRgb
      const l = letraPara([t, p, mRgb])
      escolhida = l; topo = t; pe = p; delta = dl
      if (l.razao >= 4.5) break
    }
    if (brilho && delta < 7) ajustes.push('O reflexo do menu foi reduzido para a letra continuar legível de cima a baixo.')
    const letra = escolhida.cor
    const clara = escolhida.nome === 'branca'
    fundosDoMenu = [topo, pe, mRgb]
    v['--menu-fundo'] = delta ? `linear-gradient(180deg, ${hex(topo)} 0%, ${hex(mRgb)} 45%, ${hex(pe)} 100%)` : hex(mRgb)
    v['--menu-texto'] = hex(letra)
    v['--menu-texto-forte'] = hex(letra)
    v['--menu-rotulo'] = hex(letra)
    v['--menu-hover'] = clara ? 'rgba(255, 255, 255, .14)' : 'rgba(0, 0, 0, .08)'
    v['--menu-borda'] = clara ? 'rgba(255, 255, 255, .28)' : 'rgba(0, 0, 0, .22)'
    v['--menu-borda-forte'] = clara ? 'rgba(255, 255, 255, .45)' : 'rgba(0, 0, 0, .40)'
    v['--menu-ativo-barra'] = hex(letra)
    v['--menu-logo-inverte'] = clara ? '1' : '0'
    /* 🚨 No item ativo a letra é a DO MENU (`--menu-texto-forte`), então o fundo do ativo é um véu
       que mantém essa letra legível: véu da própria letra e, se não bastar, o oposto. */
    let veu = mistura(letra, mRgb, 0.20)
    if (contraste(letra, veu) < 4.5) veu = mistura(clara ? PRETO : BRANCO, mRgb, 0.22)
    v['--menu-ativo-fundo'] = hex(veu)
    const selo = letraPara([letra])
    v['--menu-selo-fundo'] = hex(letra)
    v['--menu-selo-texto'] = hex(selo.cor)
    v['--menu-selo-ativo'] = hex(letra)
    linhas.push({ onde: 'Letra do menu', letra: hex(letra), fundo: hex(mRgb), razao: escolhida.razao })
    linhas.push({ onde: 'Item ativo do menu', letra: hex(letra), fundo: hex(veu), razao: contraste(letra, veu) })
    linhas.push({ onde: 'Selo de não lidas', letra: hex(selo.cor), fundo: hex(letra), razao: selo.razao })
    ajustes.push(`A letra do menu é ${escolhida.nome}: é a que tem contraste nesse fundo.`)
  }
  /* O selo de menção tem letra branca fixa: vermelho ou quase preto, o que mais se separar do menu. */
  const separa = (cor) => Math.min(...fundosDoMenu.map((f) => contraste(cor, f)))
  v['--menu-selo-mencao'] = separa(ERRO) >= separa(PRETO_SUAVE) ? hex(ERRO) : hex(PRETO_SUAVE)

  /* ---- o destaque ---- */
  const suave = hsl2rgb(d.h, Math.min(d.s, 90), 96)
  const borda = hsl2rgb(d.h, Math.min(d.s, 80), 82)
  let al = d.l; let acento = dRgb
  const passa = (cor) => contraste(cor, BRANCO) >= 4.5 && contraste(cor, CINZA_CLARO) >= 4.5 && contraste(cor, suave) >= 4.5
  while (al > 4 && !passa(acento)) { al -= 1; acento = hsl2rgb(d.h, d.s, al) }
  const hover = hsl2rgb(d.h, d.s, Math.max(2, al - 8))
  v['--acento'] = hex(acento)
  v['--acento-hover'] = hex(hover)
  v['--acento-suave'] = hex(suave)
  v['--acento-borda'] = hex(borda)
  v['--acento-texto'] = '#FFFFFF'
  v['--foco'] = `0 0 0 3px ${rgba(acento, 0.28)}`
  linhas.push({ onde: 'Letra do botão', letra: '#FFFFFF', fundo: hex(acento), razao: contraste(BRANCO, acento) })
  linhas.push({ onde: 'Botão com o mouse em cima', letra: '#FFFFFF', fundo: hex(hover), razao: contraste(BRANCO, hover) })
  linhas.push({ onde: 'Destaque sobre cinza claro', letra: hex(acento), fundo: hex(CINZA_CLARO), razao: contraste(acento, CINZA_CLARO) })
  linhas.push({ onde: 'Destaque na linha selecionada', letra: hex(acento), fundo: hex(suave), razao: contraste(acento, suave) })
  if (hex(acento) !== hex(dRgb)) {
    ajustes.push(`O destaque usa ${hex(acento)}, um tom mais escuro de ${hex(dRgb)}: o original sobre branco daria ${contraste(dRgb, BRANCO).toFixed(1).replace('.', ',')} para 1.`)
  }
  return { cores: c, vars: v, linhas, ajustes, menuEfetivo: hex(mRgb), destaqueEfetivo: hex(dRgb) }
}

export const VARIAVEIS = [
  '--menu-fundo', '--menu-texto', '--menu-texto-forte', '--menu-rotulo', '--menu-hover', '--menu-borda',
  '--menu-borda-forte', '--menu-ativo-fundo', '--menu-ativo-barra', '--menu-selo-fundo', '--menu-selo-texto',
  '--menu-selo-ativo', '--menu-selo-mencao', '--menu-logo-inverte',
  '--acento', '--acento-hover', '--acento-suave', '--acento-borda', '--acento-texto', '--foco',
]

/** Põe o perfil na RAIZ (estilo em linha, que vence os seletores da aparência antiga); `null` tira tudo. */
export function aplicarCores(entrada) {
  const raiz = document.documentElement
  const r = calcular(entrada)
  for (const nome of VARIAVEIS) raiz.style.removeProperty(nome)
  if (!r) { delete raiz.dataset.acabamento; return null }
  for (const [nome, valor] of Object.entries(r.vars)) raiz.style.setProperty(nome, valor)
  raiz.dataset.acabamento = r.cores.acabamento
  return r.cores
}

/** O perfil pronto que bate com as cores (ou null: personalizado). */
export function perfilDe(c) {
  const n = normalizarCores(c)
  if (!n) return PERFIS[0]
  return PERFIS.find((p) => !p.padrao && p.menu === n.menu && p.destaque === n.destaque && p.acabamento === n.acabamento) || null
}
