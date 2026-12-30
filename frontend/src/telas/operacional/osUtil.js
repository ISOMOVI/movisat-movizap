/* Formatação comum da tela Ordem de serviço (OPE_1.1). 14/12/2026. */
export const txt = (e) => (e && e.message) || String(e)

/** Centavos -> "1.234,56" (sem o R$: é assim que a grade do hControl mostra). */
export const din = (c) => (c == null ? '—' : (c / 100).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }))

/** "1.234,56" ou "1234.56" -> centavos. Vazio -> 0. Inválido -> null. */
export function paraCentavos(v) {
  const s = String(v ?? '').trim()
  if (!s) return 0
  const n = Number(s.includes(',') ? s.replace(/\./g, '').replace(',', '.') : s)
  return Number.isFinite(n) && n >= 0 ? Math.round(n * 100) : null
}

/** Instante ISO (UTC ou local) -> "dd/mm/aaaa hh:mm" no fuso de quem olha. */
export function dataHora(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return String(iso)
  return d.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }).replace(',', '')
}
export const dataCurta = (iso) => (iso ? dataHora(iso).slice(0, 10) : '—')

/** Minutos -> "h:mm". */
export const horas = (min) => (min == null ? '—' : `${Math.floor(min / 60)}:${String(min % 60).padStart(2, '0')}`)

/** O selo do prazo: rótulo e variação. */
export function prazo(o, agora) {
  if (o.prazo === 'finalizada') return { rotulo: dataCurta(o.fechado_em), classe: '' }
  if (o.prazo === 'excluida') return { rotulo: 'excluída', classe: '' }
  // 29/12: OS antiga importada do retrato do Harmonit (2017 a 2024): não tem prazo correndo.
  if (o.prazo === 'historico') return { rotulo: 'histórico', classe: '' }
  if (o.prazo === 'em_atraso') {
    const dias = Math.floor((new Date(agora || Date.now()) - new Date(o.previsao_entrega)) / 86400000)
    return { rotulo: 'em atraso' + (dias >= 1 ? ` · ${dias} d` : ''), classe: 'os__selo--erro' }
  }
  return { rotulo: 'no prazo', classe: 'os__selo--ok' }
}

/** Cor do selo do status (os 18 fixos): azul em andamento, verde finalizado, cinza o resto. */
export function classeDoStatus(codigo) {
  if (codigo === 4) return 'os__selo--ok'
  if (codigo === 18 || codigo === 17) return 'os__selo--erro'
  if ([1, 3, 5, 6, 7, 9, 10].includes(codigo)) return 'os__selo--azul'
  return ''
}

/** Baixa um CSV (ponto e vírgula, com BOM: abre certo no Excel). */
export function baixarCsv(nome, cabecalho, linhas) {
  const cel = (v) => { const s = v == null ? '' : String(v); return /[";\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s }
  const corpo = [cabecalho, ...linhas].map((l) => l.map(cel).join(';')).join('\r\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob(['﻿' + corpo], { type: 'text/csv;charset=utf-8' }))
  a.download = nome
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}

/** Primeiro e último dia do mês corrente, em AAAA-MM-DD (a Lista nasce no mês atual, como no hControl). */
export function mesAtual() {
  const h = new Date(); const p = (n) => String(n).padStart(2, '0')
  const fim = new Date(h.getFullYear(), h.getMonth() + 1, 0).getDate()
  return [`${h.getFullYear()}-${p(h.getMonth() + 1)}-01`, `${h.getFullYear()}-${p(h.getMonth() + 1)}-${p(fim)}`]
}
