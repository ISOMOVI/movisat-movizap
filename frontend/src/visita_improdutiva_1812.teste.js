// @vitest-environment jsdom
/* ============================================================================
   18/12 — VISITA IMPRODUTIVA: o modal do Painel operacional (lista dele de 17/12).
   O que este arquivo prende:
     · a OS digitada aparece com o cliente e as placas que o QUADRO sabe, e a
       que não está no quadro é dita como tal (e entra do mesmo jeito);
     · o que não é número trava o envio e é mostrado;
     · o envio manda os números sem repetir, a observação e o cliente do quadro;
     · depois de abrir, a tela diz onde o card nasceu.
   ============================================================================ */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ posts: [], falha: null }))

vi.mock('./api/cliente.js', () => {
  class ErroDeApi extends Error {}
  return {
    api: {
      get: () => Promise.resolve({}),
      post: (caminho, corpo) => {
        estado.posts.push([caminho, corpo])
        if (estado.falha) return Promise.reject(new ErroDeApi(estado.falha))
        return Promise.resolve({ ok: true, card_id: 9, numeros: corpo.numeros,
                                 etapa: 'Nova solicitação', painel: 'financeiro' })
      },
    },
    ErroDeApi,
  }
})

import VisitaImprodutiva from './componentes/VisitaImprodutiva.vue'

const CARDS = [
  { numero_ordem: 17120, cliente: 'Zz Pastelaria Velasco', placas: [{ placa: 'ABC1D23' }] },
  { numero_ordem: 17133, cliente: 'Zz Pastelaria Velasco', placas: [] },
  { numero_ordem: 17140, cliente: 'Zz Transportes Aurora', placas: [{ placa: 'XYZ9K87' }] },
  { numero_ordem: null, cliente: 'chamado sem OS' },
]

function montar() { return mount(VisitaImprodutiva, { props: { cards: CARDS } }) }
const abrir = (tela) => tela.find('[data-e="vim-abrir"]')

beforeEach(() => { estado.posts = []; estado.falha = null })

describe('Visita improdutiva: o modal', () => {
  it('nasce com o botão travado e sem lista', () => {
    const tela = montar()
    expect(abrir(tela).attributes('disabled')).toBeDefined()
    expect(tela.find('.vim__lista').exists()).toBe(false)
  })

  it('mostra o cliente e as placas da OS que está no quadro', async () => {
    const tela = montar()
    await tela.find('input[name="vim-os"]').setValue('17120')
    const linha = tela.find('.vim__item').text()
    expect(linha).toContain('OS 17120')
    expect(linha).toContain('Zz Pastelaria Velasco')
    expect(linha).toContain('ABC1D23')
  })

  it('diz quando a OS não está no quadro, e deixa enviar', async () => {
    const tela = montar()
    await tela.find('input[name="vim-os"]').setValue('15999')
    expect(tela.find('.vim__item').text()).toContain('não está no quadro')
    expect(abrir(tela).attributes('disabled')).toBeUndefined()
  })

  it('o que não é número trava o envio e aparece no aviso', async () => {
    const tela = montar()
    await tela.find('input[name="vim-os"]').setValue('17120, abc, 17x')
    expect(tela.text()).toContain('Não é número de OS: abc, 17x')
    expect(abrir(tela).attributes('disabled')).toBeDefined()
  })

  it('manda os números sem repetir, a observação e o cliente do quadro', async () => {
    const tela = montar()
    await tela.find('input[name="vim-os"]').setValue('17120, 17133 17120;17140')
    await tela.find('textarea[name="vim-observacao"]').setValue('  cliente não estava no local ')
    await abrir(tela).trigger('click')
    await flushPromises()
    expect(estado.posts).toEqual([['/api/paineis/operacao/visita-improdutiva', {
      numeros: [17120, 17133, 17140],
      observacao: 'cliente não estava no local',
      cliente: 'Zz Pastelaria Velasco / Zz Transportes Aurora',
    }]])
    expect(tela.text()).toContain('aberto em Nova solicitação')
    expect(tela.text()).toContain('17120, 17133, 17140')
  })

  it('se o servidor recusa, a frase dele aparece e nada é dado como aberto', async () => {
    estado.falha = 'O formulário de visita improdutiva está desligado.'
    const tela = montar()
    await tela.find('input[name="vim-os"]').setValue('17120')
    await abrir(tela).trigger('click')
    await flushPromises()
    expect(tela.text()).toContain('O formulário de visita improdutiva está desligado.')
    expect(tela.text()).not.toContain('aberto em')
  })

  it('mais de 30 OS não passa', async () => {
    const tela = montar()
    const muitas = Array.from({ length: 31 }, (_, i) => 20000 + i).join(' ')
    await tela.find('input[name="vim-os"]').setValue(muitas)
    expect(tela.text()).toContain('um card leva até 30')
    expect(abrir(tela).attributes('disabled')).toBeDefined()
  })
})
