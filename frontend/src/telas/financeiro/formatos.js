/* ============================================================================
   Formatos das telas do Financeiro migradas do FPSL (09/12/2026).

   🚨 COPIADOS DAS TELAS DE ORIGEM, NÃO REINVENTADOS. Cada função diz de onde
   veio. A régua do dinheiro é do SERVIDOR: a tela só formata o que vem pronto
   ("1080,00" ou número) e, onde o HTML somava, soma CENTAVOS INTEIROS que o
   backend já manda (`total_centavos`). Foi conversão de dinheiro em dois
   lugares que fez R$ 200,53 virar R$ 20.053,00 em 30/10.
   ============================================================================ */

/* contas_receber_gerar.html `din`: nulo vira travessão, NUNCA R$ 0,00 -- zero
   afirma "não cobra nada", nulo diz "não há valor". */
export function din(v) {
  if (v == null || v === '') return '—'
  if (typeof v === 'number') return v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
  const x = Number(String(v).replace(/\./g, '').replace(',', '.'))
  return isNaN(x) ? 'R$ ' + v : x.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
}

/* financeiro.html / cobranca.html `dinOuNada`: o texto da casa, como veio. */
export function dinOuNada(v) { return v ? 'R$ ' + v : '—' }

/* contas_receber.html `reais`: número vira moeda; texto fica como veio. */
export function reais(v) {
  if (v === null || v === undefined || v === '') return ''
  return typeof v === 'number' ? v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }) : String(v)
}

/* contas_receber.html `num`: dinheiro chega como NÚMERO (500.5) ou TEXTO
   brasileiro ("1.234,56"). Tirar o ponto de um número transformava R$ 500,50
   em R$ 5.005,00. Usado só na soma por cliente que o HTML já fazia. */
export function num(v) {
  if (typeof v === 'number') return v
  const s = String(v == null ? '' : v).trim()
  if (!s) return 0
  return Number(s.includes(',') ? s.replace(/\./g, '').replace(',', '.') : s) || 0
}

/* financeiro.html `cent`: só para a ALTURA da barra do gráfico. */
export function cent(txt) {
  const n = parseFloat(String(txt || '0').replace(/\./g, '').replace(',', '.'))
  return isNaN(n) ? 0 : n
}

/* contas_receber_gerar.html `deCentavos`: inteiro -> "1080,00", sem milhar. */
export function deCentavos(c) {
  if (c == null) return null
  const s = String(Math.abs(c)).padStart(3, '0')
  return (c < 0 ? '-' : '') + s.slice(0, -2) + ',' + s.slice(-2)
}

export function n(v) { return v == null ? '—' : v }

/* "2026-11" ou "2026-11-30" -> "11/2026" / "30/11/2026" */
export function dataBr(iso) { return (iso || '').split('-').reverse().join('/') }

/* conferencia_fechamento.html `quando`: dd/mm/aaaa hh:mm na marra, no horário
   local -- `toLocaleString` segue o idioma do navegador (ano 0002 em 07/08). */
export function quando(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  if (isNaN(d)) return iso
  const z = (x) => String(x).padStart(2, '0')
  return `${z(d.getDate())}/${z(d.getMonth() + 1)}/${d.getFullYear()} ${z(d.getHours())}:${z(d.getMinutes())}`
}

/* "2026-10-30T12:17:38.05+00:00" -> "2026-10-30 12:17" (como o HTML fazia). */
export function isoCurto(iso) { return (iso || '').replace('T', ' ').slice(0, 16) }

export function competenciaDe(data) {
  return data.getFullYear() + '-' + String(data.getMonth() + 1).padStart(2, '0')
}
export function competenciaAtual() { return competenciaDe(new Date()) }
export function competenciaAnterior() {
  const h = new Date()
  return competenciaDe(new Date(h.getFullYear(), h.getMonth() - 1, 1))
}

export const porNome = (a, b) => String(a || '').trim().localeCompare(String(b || '').trim(), 'pt-BR',
  { sensitivity: 'base', numeric: true })

/* grade.js `exportar`: BOM + ";" + aspas -- abre direto no Excel. */
export function baixarCsv(nome, linhas) {
  const csv = '﻿' + linhas.map((r) => r.map((v) => '"' + String(v == null ? '' : v).replace(/"/g, '""') + '"').join(';')).join('\r\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  a.download = nome.endsWith('.csv') ? nome : nome + '.csv'
  document.body.appendChild(a)
  a.click()
  a.remove()
}

export function textoDoErro(e) { return (e && e.message) || String(e) }
