/* Trava do Bloco 4 de 09/12: o chat interno não redesenha a sala sem motivo.
   🔵 Relato dele: "trava ao digitar". 🚨 Escrita ANTES do conserto (M17.1). */
import { describe, it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'
import { mesclarPorId } from './util/mesclar.js'

const aqui = dirname(fileURLToPath(import.meta.url))
const M = (id, extra = {}) => ({ id, texto: `m${id}`, lida: false, reacoes: [], ...extra })

describe('mesclarPorId', () => {
  it('nada mudou: mudou=false e os MESMOS objetos', () => {
    const atuais = [M(1), M(2), M(3)]
    const r = mesclarPorId(atuais, [M(1), M(2), M(3)])
    expect(r.mudou).toBe(false)
    r.lista.forEach((m, i) => expect(m).toBe(atuais[i]))
  })

  it('mensagem nova no fim: mudou=true, as antigas mantidas', () => {
    const atuais = [M(1), M(2)]
    const r = mesclarPorId(atuais, [M(1), M(2), M(3)])
    expect(r.mudou).toBe(true)
    expect(r.lista[0]).toBe(atuais[0])
    expect(r.lista[2].id).toBe(3)
  })

  it('tique de lida, reação, edição e exclusão trocam SÓ aquele item', () => {
    for (const mud of [{ lida: true }, { reacoes: [{ emoji: '👍', n: 1 }] },
      { texto: 'editado' }, { apagada_em: '2026-12-09T10:00:00' }]) {
      const atuais = [M(1), M(2)]
      const r = mesclarPorId(atuais, [M(1), M(2, mud)])
      expect(r.mudou).toBe(true)
      expect(r.lista[0]).toBe(atuais[0])
      expect(r.lista[1]).not.toBe(atuais[1])
    }
  })

  it('campo que a tela pendurou no objeto não conta como mudança', () => {
    const atuais = [{ ...M(1), _midiaUrl: 'blob:x' }]
    const r = mesclarPorId(atuais, [M(1)])
    expect(r.mudou).toBe(false)
    expect(r.lista[0]._midiaUrl).toBe('blob:x')
  })

  it('trocar de sala (ids todos diferentes) troca a lista', () => {
    const r = mesclarPorId([M(1), M(2)], [M(10), M(11)])
    expect(r.mudou).toBe(true)
    expect(r.lista.map((m) => m.id)).toEqual([10, 11])
  })
})

describe('ChatInterno usa a mescla', () => {
  const src = readFileSync(join(aqui, 'telas/ChatInterno.vue'), 'utf8')
  it('as mensagens não são mais reatribuídas inteiras a cada volta', () => {
    expect(src).not.toMatch(/mensagens\.value = r\.mensagens/)
    expect(src).toMatch(/mesclarPorId\(mensagens\.value/)
  })
  it('nem as salas', () => {
    expect(src).not.toMatch(/salas\.value = r\.salas/)
    expect(src).toMatch(/mesclarPorId\(salas\.value/)
  })
})
