/* ============================================================================
   A escala da fonte (09/12) — dele: *"aumentar o tamanho das fontes em +1, +2
   e +3 e salvar e ficar, deve redimensionar certamente"*.
   ----------------------------------------------------------------------------
   Marca a raiz com `data-fonte="1|2|3"`; o tamanho de verdade sai dos tokens
   (`--escala` em `estilo/tokens.css`), então TODA tela que usa `--txt-*` cresce
   junto. 0 = normal (sem marca). Chamado no login/F5 (`estado/sessao.js`) com
   a escala que o servidor guardou, e na hora pela Minha conta.
   ============================================================================ */
/* ============================================================================
   🆕 09/12 (noite) — a APARÊNCIA da pessoa: fundo e letra do menu e a fonte.
   Dele (mockup aprovado): fundo nas cores da logo, letra preta ou branca (a
   que tiver contraste), fonte Inter / Arial / Roboto; o topo do menu, logo
   inclusive, acompanha. Marca a raiz com `data-menu-fundo`, `data-menu-letra`
   e `data-fonte-familia`; as cores e a fonte de verdade saem de
   `estilo/tokens.css`. Os valores aceitos são os do servidor
   (`movizap/preferencia.py`, `FUNDOS_MENU`) -- valor estranho vira o padrão.
   ============================================================================ */
import { aplicarCores, normalizarCores } from './cores.js'

export const FUNDOS_MENU = [
  { chave: 'navy', nome: 'Azul Movisat', hex: '#04034D', letra: 'branco' },
  { chave: 'preto', nome: 'Preto', hex: '#141414', letra: 'branco' },
  { chave: 'vermelho', nome: 'Vermelho', hex: '#D52B2B', letra: 'branco' },
  { chave: 'vinho', nome: 'Vinho', hex: '#B8235A', letra: 'branco' },
  { chave: 'laranja', nome: 'Laranja', hex: '#E8792B', letra: 'preto' },
  { chave: 'amarelo', nome: 'Amarelo', hex: '#F2C318', letra: 'preto' },
  { chave: 'verde', nome: 'Verde', hex: '#8CC63F', letra: 'preto' },
  { chave: 'azul', nome: 'Azul claro', hex: '#3FA6DE', letra: 'preto' },
]
export const LETRAS_MENU = [
  { chave: 'branco', nome: 'Branco', hex: '#FFFFFF' },
  { chave: 'preto', nome: 'Preto', hex: '#111111' },
]
export const FONTES = [
  { chave: 'inter', nome: 'Inter', familia: '"Inter Variable", "Inter", "Segoe UI", sans-serif' },
  { chave: 'arial', nome: 'Arial', familia: 'Arial, Helvetica, sans-serif' },
  { chave: 'roboto', nome: 'Roboto', familia: '"Roboto", "Segoe UI", sans-serif' },
]
export const APARENCIA_PADRAO = { fundo: 'navy', letra: 'branco', fonte: 'inter' }

/* 🆕 18/12: o PERFIL DE CORES (`util/cores.js`) vem junto da aparência na sessão
   (`aparencia.cores`, ou nulo = o painel de sempre) e é aplicado aqui, no mesmo
   gesto do login, da Minha conta e do logout. */

/* Normaliza para o que o servidor aceita: a letra é SEMPRE a que o fundo pede. */
export function normalizarAparencia(a) {
  const fundo = FUNDOS_MENU.find((f) => f.chave === a?.fundo) || FUNDOS_MENU[0]
  const fonte = FONTES.find((f) => f.chave === a?.fonte) ? a.fonte : 'inter'
  return { fundo: fundo.chave, letra: fundo.letra, fonte, cores: normalizarCores(a?.cores) }
}

export function aplicarAparencia(a) {
  const ap = normalizarAparencia(a)
  const raiz = document.documentElement
  raiz.dataset.menuFundo = ap.fundo
  raiz.dataset.menuLetra = ap.letra
  raiz.dataset.fonteFamilia = ap.fonte
  aplicarCores(ap.cores)
  return ap
}

export function aplicarEscala(escala) {
  const n = Number(escala) || 0
  const raiz = document.documentElement
  if (n >= 1 && n <= 3) raiz.dataset.fonte = String(n)
  else delete raiz.dataset.fonte
}
