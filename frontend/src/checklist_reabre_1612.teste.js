/*
 * @vitest-environment jsdom
 *
 * CHECKLIST DO TÉCNICO: O LINK NOVO REABRE A RESPOSTA JÁ ENVIADA (16/12/2026).
 *
 * 🔵 Dele, 16/12: o técnico edita depois de enviar? *"não, mas o operador pode clicar em gerar link
 * sobre o mesmo atendimento e daí pode (então ela fica aberta, só o link que expira mesmo)"*.
 *
 * O que se prova na página pública: com `anterior` no que o servidor entrega, a página nasce
 * PREENCHIDA, diz que é correção, foto e assinatura já enviadas contam como feitas (não se refaz o
 * que não mudou), e o envio manda os valores sem arquivo nenhum. Sem `anterior`, nada muda.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

window.history.replaceState({}, '', '/f/checklist?c=' + 'a'.repeat(32))

const CAMPOS = [
  { nome: 'km', rotulo: 'KM', tipo: 'numero', obrigatorio: true, etapa: 'O serviço' },
  { nome: 'foto_frente', rotulo: 'Frente/Lateral', tipo: 'foto', obrigatorio: true, etapa: 'O serviço' },
  { nome: 'assinatura_tecnico', rotulo: 'Assinatura do técnico', tipo: 'assinatura', obrigatorio: true, etapa: 'Técnico' },
]
const CTX = (anterior) => ({
  os: { numero: 17300, servico: 'INSTALAÇÃO', cliente: 'Pastelaria Velasco', cidade: 'Campinas/SP', placa: 'ABC1D23', veiculo: 'FIAT/STRADA', descricao: null },
  tecnico: 'Franck', agendada_para: '2026-12-15T09:00', expira_em: '2026-12-17T12:00:00+00:00',
  modelo: { slug: 'instalacao', titulo: 'Instalação', campos: CAMPOS }, anterior,
})
const ANTERIOR = { id: 9, enviado_em: '2026-12-16T13:05:00+00:00', valores: { km: '48210' }, arquivos: { foto_frente: 2, assinatura_tecnico: 1 } }

const estado = { ctx: null, posts: [] }
beforeEach(() => {
  estado.posts = []
  localStorage.clear()
  globalThis.fetch = vi.fn(async (url, opcoes) => {
    if (opcoes && opcoes.method === 'POST') { estado.posts.push(opcoes.body); return { ok: true, status: 200, json: async () => ({ id: 9 }) } }
    return { ok: true, status: 200, json: async () => JSON.parse(JSON.stringify(estado.ctx)) }
  })
})

const Pagina = (await import('../publico/ChecklistPublico.vue')).default

describe('página do técnico: link novo sobre o mesmo atendimento', () => {
  let p
  afterEach(() => p && p.unmount())
  async function abrir(anterior) { estado.ctx = CTX(anterior); p = mount(Pagina, { attachTo: document.body }); await flushPromises() }

  it('nasce preenchida, diz que é correção e conta foto e assinatura já enviadas como feitas', async () => {
    await abrir(ANTERIOR)
    expect(p.find('[data-e="correcao"]').text()).toContain('já foi enviado')
    expect(p.find('input[inputmode="decimal"]').element.value).toBe('48210')
    const avisos = p.findAll('[data-e="ja-tem"]').map((x) => x.text())
    expect(avisos).toEqual(['2 foto(s) já enviada(s). Enviar nova substitui.', 'Assinatura já enviada. Assinar de novo substitui.'])
    expect(p.find('.ck__ok').exists(), 'nada falta: não se refaz o que não mudou').toBe(true)
    expect(p.find('.ck__falta').exists()).toBe(false)
  })

  it('enviar a correção manda os valores e NENHUM arquivo, e a página diz "corrigido"', async () => {
    await abrir(ANTERIOR)
    await p.find('input[inputmode="decimal"]').setValue('50000')
    await p.find('button.ck__enviar').trigger('click')
    await flushPromises()
    expect(estado.posts.length).toBe(1)
    expect(JSON.parse(estado.posts[0].get('valores')).km).toBe('50000')
    expect(estado.posts[0].getAll('arquivos')).toEqual([])
    expect(p.find('h1').text()).toBe('Checklist corrigido e enviado.')
  })

  it('sem resposta anterior a página segue em branco e cobrando tudo', async () => {
    await abrir(null)
    expect(p.find('[data-e="correcao"]').exists()).toBe(false)
    expect(p.findAll('[data-e="ja-tem"]').length).toBe(0)
    expect(p.find('input[inputmode="decimal"]').element.value).toBe('')
    expect(p.find('.ck__falta').text()).toContain('Faltam 3')
  })
})
