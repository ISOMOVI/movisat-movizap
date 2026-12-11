/*
 * @vitest-environment jsdom
 *
 * CFG_16.1 — "Etapa em que o card nasce" (10/12, D21 dele).
 *
 * 🔵 *"os cards já nasçam nas etapas devidas e se tiver disparos automáticos,
 * 5 seg depois do card nascer, já dispara também"*. O mapa tipo de OS -> etapa
 * mora em Disparos Operação; cada tipo diz se a etapa dele avisa ao nascer.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = { posto: [], erroDoMapa: null, leituras: [] }

function disparos() {
  return {
    canal: 'whatsapp', vai_para: 'cliente', teto: 2000, variaveis: [],
    etapas: [{ situacao_id: 251, nome: 'Configurar equipamentos e Sistemas',
               texto: 'Oi', ativo: true, atualizado_por_nome: null }],
  }
}

function mapa() {
  return {
    padrao: 16487, atraso_s: 5, teto_por_minuto: 10,
    etapas: [
      { situacao_id: 16487, nome: 'Pendente de ação da Movisat', avisa: false },
      { situacao_id: 251, nome: 'Configurar equipamentos e Sistemas', avisa: true },
      { situacao_id: 890, nome: 'Agendar serviço', avisa: true },
    ],
    tipos: [
      { problema_id: 7457, tipo: 'Contrato novo', situacao_id: 251,
        etapa: 'Configurar equipamentos e Sistemas', avisa_ao_nascer: true },
      { problema_id: 7484, tipo: 'Upgrade', situacao_id: 16487,
        etapa: 'Pendente de ação da Movisat', avisa_ao_nascer: false },
    ],
  }
}

vi.mock('./api/cliente.js', () => ({
  api: {
    get: async (caminho) => {
      estado.leituras.push(String(caminho))
      if (String(caminho).includes('etapa-inicial')) {
        if (estado.erroDoMapa) throw estado.erroDoMapa
        return mapa()
      }
      return disparos()
    },
    put: async (caminho, corpo) => { estado.posto.push([String(caminho), corpo]); return {} },
    post: async () => ({}),
    del: async () => ({}),
  },
  ErroDeApi: class extends Error {},
}))

import DisparosOperacao from './telas/DisparosOperacao.vue'

async function montar() {
  const tela = mount(DisparosOperacao)
  await flushPromises()
  return tela
}

beforeEach(() => {
  estado.posto = []
  estado.erroDoMapa = null
  estado.leituras = []
})

describe('etapa em que o card nasce', () => {
  it('uma linha por tipo de OS, com a etapa escolhida', async () => {
    const tela = await montar()
    const linhas = tela.findAll('.nascer__linha')
    expect(linhas.length).toBe(2)
    expect(linhas[0].text()).toContain('Contrato novo')
    expect(linhas[0].find('select').element.value).toBe('251')
    expect(linhas[1].find('select').element.value).toBe('16487')
  })

  it('🚨 cada tipo diz, por extenso, se AVISA o cliente ao nascer', async () => {
    const tela = await montar()
    const selos = tela.findAll('.nascer__linha .pilula').map((s) => s.text())
    expect(selos).toEqual(['Avisa ao nascer', 'Não avisa'])
  })

  it('trocar a etapa grava pelo servidor e relê', async () => {
    const tela = await montar()
    const antes = estado.leituras.filter((c) => c.includes('etapa-inicial')).length
    await tela.findAll('.nascer__linha select')[1].setValue('890')
    await flushPromises()
    expect(estado.posto).toEqual([['/api/config/etapa-inicial/7484', { situacao_id: 890 }]])
    expect(estado.leituras.filter((c) => c.includes('etapa-inicial')).length).toBe(antes + 1)
  })

  it('erro ao ler o mapa aparece, e os disparos continuam na tela', async () => {
    estado.erroDoMapa = new Error('caiu')
    const tela = await montar()
    expect(tela.find('.nascer [role="alert"]').exists()).toBe(true)
    expect(tela.findAll('.etapa__porta').length).toBe(1)
  })

  it('🚨 a ajuda diz o que o interruptor faz HOJE: mover pergunta; nascer envia em 5 s', async () => {
    const tela = await montar()
    const html = tela.html()
    expect(html).toContain('5 segundos')
    expect(html).not.toContain('mover o card envia sem outra confirmação')
  })
})
