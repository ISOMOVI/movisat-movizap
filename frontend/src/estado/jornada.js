/* ============================================================================
   🆕 09/12 — A JORNADA DA PESSOA, compartilhada (Início, Minha conta, roteador).
   ----------------------------------------------------------------------------
   🔵 Dele: *"até que o usuário volte e dê o play novamente, quando voltar para o
   movizap, não consegue trocar de aba sem dar o play"*. E a pausa da Minha
   conta é a MESMA pausa do Início: uma palavra, um comportamento.

   🚨 PRECISA DO PLAY = em pausa OU sem turno iniciado hoje. Enquanto precisar,
   a guarda do roteador (`router/index.js`) só deixa o Início aberto, com a
   faixa "Dê o play para continuar". A pausa NÃO tem limite: dura até o play.

   ⚠️ Sem a migração 142 a rota diz `disponivel: false` e ninguém é travado.
   ⚠️ Lida no login (primeira navegação) e ao voltar para a aba
   (`visibilitychange`), sem laço: a jornada só muda por gesto da própria
   pessoa ou pela virada do dia.
   ============================================================================ */
import { reactive } from 'vue'

import { api } from '../api/cliente.js'

const VAZIA = { lida: false, de: null, disponivel: false, turno_iniciado: true,
                em_pausa: false, minutos_em_pausa: 0 }

export const jornada = reactive({ ...VAZIA })

export function aplicarJornada(r, de = jornada.de) {
  if (!r) return jornada
  Object.assign(jornada, {
    lida: true,
    de,
    disponivel: Boolean(r.disponivel),
    turno_iniciado: r.turno_iniciado !== false,
    em_pausa: Boolean(r.em_pausa),
    minutos_em_pausa: Number(r.minutos_em_pausa || 0),
  })
  return jornada
}

export function esquecerJornada() {
  Object.assign(jornada, { ...VAZIA })
}

/* Pausa ou sem turno, com a jornada ativa no servidor. */
export function precisaDoPlay(j = jornada) {
  return Boolean(j && j.disponivel && (j.turno_iniciado === false || j.em_pausa))
}

/* As telas que abrem mesmo sem o play: o Início (onde o play está), o login e
   a recusa de permissão. Sair não é rota: é gesto do menu, e sempre funciona. */
const LIVRES = new Set(['INI_1.1', 'login', 'sem-permissao'])

export function destinoDaJornada(para, j = jornada) {
  if (!precisaDoPlay(j)) return null
  if (para?.meta?.publica || LIVRES.has(para?.name)) return null
  return { name: 'INI_1.1', query: { play: '1' } }
}

export async function lerJornada(de = jornada.de) {
  try {
    aplicarJornada(await api.get('/api/eu/jornada'), de)
  } catch {
    // Sem resposta não se trava ninguém: a regra que vale é a da fila no servidor.
    aplicarJornada({ disponivel: false }, de)
  }
  return jornada
}

export async function iniciarTurno() { return aplicarJornada(await api.post('/api/eu/turno', {})) }
export async function pausar() { return aplicarJornada(await api.post('/api/eu/pausa', {})) }
export async function voltar() { return aplicarJornada(await api.del('/api/eu/pausa')) }
