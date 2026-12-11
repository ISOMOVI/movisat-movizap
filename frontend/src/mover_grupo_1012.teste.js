/*
 * @vitest-environment jsdom
 *
 * MOVER EM GRUPO no Painel OP (10/12).
 * 🔵 Dele: *"um botão acima de mover em grupo, daí mover tickets em grupo a
 * partir do filtro de número de termo ou cliente e a mensagem enviada ser
 * somente referente ao grupo, mas informando as placas e OS envolvidas"*.
 *
 * O que a tela tem de fazer (a regra é do servidor):
 *   1. o botão aparece só para quem move (`pode_mover`);
 *   2. o filtro por TERMO acha os cards daquele termo, todos marcados; por
 *      CLIENTE, sem diferença de acento e caixa;
 *   3. ANTES de mover, pede a prévia e mostra a mensagem única e as OS;
 *   4. "Mover e avisar" e "Mover sem avisar" levam `avisar` certo, com a
 *      situação que a tela tinha (trava de concorrência) em cada card;
 *   5. desmarcar tira o card; card já na etapa de destino fica de fora;
 *   6. o resultado diz quantos andaram, quais não e o que aconteceu ao aviso.
 */
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = { quadro: null, postado: [], previa: null, mover: null }

vi.mock('./api/cliente.js', () => ({
  api: {
    get: async (caminho) => {
      const c = String(caminho)
      if (c.includes('/etapas-com-termo')) return { etapas: [], porque: '' }
      if (c.includes('/checklist')) return { itens: [] }
      return estado.quadro
    },
    post: async (caminho, corpo) => {
      estado.postado.push([String(caminho), corpo])
      if (String(caminho).includes('/grupo/previa')) return estado.previa
      if (String(caminho).includes('/grupo/mover')) return estado.mover
      return { ok: true }
    },
    put: async () => ({}),
    del: async () => ({}),
  },
  quandoPerderSessao: () => {},
  definirToken: () => {},
  temToken: () => false,
  relatarErroDeBotao: () => {},
  ErroDeApi: class extends Error {},
}))

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: () => {} }),
  useRoute: () => ({ query: {} }),
}))

import PainelOperacao from './telas/PainelOperacao.vue'

const COLUNAS = [[38, 'Novo Solicitação 1ª'], [251, 'Configurar equipamentos e Sistemas'],
                 [677, 'Enviar por correio/transportadora']]

function card(numero, extra = {}) {
  return {
    id: null, origem: 'erp', numero_ordem: numero, os_id: numero, situacao_id: 38,
    cliente: 'Pastelaria Velasco', termo: '8952', criada_em: '2026-12-10T09:00:00-03:00',
    tipo_nome: 'Transferência', placas: [{ placa: 'TJN0B09' }], tecnicos: [], observacoes: 0,
    anexos: 0, estado: null, formulario: null, prioridade: 382, prioridade_nome: 'Normal',
    status_str: 'Nova', finalizada: false, checklist: null, tem_checklist: false, ...extra,
  }
}

function quadro(cards, podeMover = true) {
  return {
    painel: 'operacao', titulo: 'Operação', total: 3, pode_mover: podeMover,
    desde: '2026-10-24', so_abertas: true, busca: '', ordem: 'prazo', ordens: [],
    ponte_respondeu: true, ponte_motivo: null, fora_do_quadro: null, filtro_casou_por: null,
    colunas: COLUNAS.map(([sid, titulo]) => ({
      chave: `s${sid}`, titulo, situacao_id: sid, nota: null,
      total: (cards[sid] || []).length, cards: cards[sid] || [],
    })),
  }
}

async function montar() {
  const tela = mount(PainelOperacao, { global: { stubs: { AjudaDaTela: true } } })
  await flushPromises()
  return tela
}

const botao = (tela, texto) => tela.findAll('button').find(b => b.text() === texto)

async function abrirEFiltrar(tela, por, valor) {
  await botao(tela, 'Mover em grupo').trigger('click')
  await flushPromises()
  await tela.find('select[name="meg-por"]').setValue(por)
  await tela.find('input[name="meg-valor"]').setValue(valor)
  await flushPromises()
}

beforeEach(() => {
  estado.quadro = quadro({ 38: [card(17056), card(17057), card(17058, { termo: '9001', cliente: 'Outro Cliente' })] })
  estado.postado = []
  estado.previa = {
    para: 677, numeros: [17056, 17057], teto: 30, motivo: null, fora: [],
    grupos: [{ telefone: '+5518998116168', numeros: [17056, 17057], pergunta: true,
               texto: 'Olá! Suas OS:\nOS 17056 – TJN 0B09\nOS 17057 – ABC 1D23',
               itens: [] }],
  }
  estado.mover = {
    para: 677, andaram: 2, recusados: 0,
    resultados: [{ numero_os: 17056, ok: true }, { numero_os: 17057, ok: true }],
    avisos: [{ enviou: true, telefone: '+5518998116168', numeros: [17056, 17057] }],
  }
})

describe('Mover em grupo', () => {
  it('o botão aparece só para quem pode mover', async () => {
    expect(botao(await montar(), 'Mover em grupo')).toBeTruthy()
    estado.quadro = quadro({ 38: [card(17056)] }, false)
    expect(botao(await montar(), 'Mover em grupo')).toBeFalsy()
  })

  it('filtro por TERMO acha os cards do termo, todos marcados', async () => {
    const tela = await montar()
    await abrirEFiltrar(tela, 'termo', '8952')
    const itens = tela.findAll('.meg__item')
    expect(itens.map(i => i.find('.meg__os').text())).toEqual(['OS 17056', 'OS 17057'])
    expect(itens.every(i => i.find('input').element.checked)).toBe(true)
  })

  it('filtro por CLIENTE ignora acento e caixa', async () => {
    estado.quadro = quadro({ 38: [card(17056, { cliente: 'Pastelaria Velásco' }), card(17058, { cliente: 'Outro' })] })
    const tela = await montar()
    await abrirEFiltrar(tela, 'cliente', 'pastelaria velasco')
    expect(tela.findAll('.meg__item').map(i => i.find('.meg__os').text())).toEqual(['OS 17056'])
  })

  it('confere ANTES: a prévia mostra a mensagem única; depois "Mover e avisar" leva avisar=true', async () => {
    const tela = await montar()
    await abrirEFiltrar(tela, 'termo', '8952')
    await tela.find('select[name="meg-destino"]').setValue('677')
    await botao(tela, 'Conferir').trigger('click')
    await flushPromises()
    const [rota, corpo] = estado.postado.at(-1)
    expect(rota).toContain('/grupo/previa')
    expect(corpo).toEqual({ numeros: [17056, 17057], para_situacao: 677 })
    expect(tela.find('.meg__texto').text()).toContain('OS 17057 – ABC 1D23')
    expect(estado.postado.some(([r]) => r.includes('/grupo/mover'))).toBe(false)

    await botao(tela, 'Mover e avisar').trigger('click')
    await flushPromises()
    const [rota2, corpo2] = estado.postado.at(-1)
    expect(rota2).toContain('/grupo/mover')
    expect(corpo2).toEqual({
      cards: [{ numero_os: 17056, situacao_esperada: 38 }, { numero_os: 17057, situacao_esperada: 38 }],
      para_situacao: 677, avisar: true,
    })
    expect(tela.find('.meg__resumo').text()).toContain('2')
    expect(tela.find('.meg__avisos').text()).toContain('Mensagem enviada para +5518998116168')
  })

  it('"Mover sem avisar" leva avisar=false', async () => {
    const tela = await montar()
    await abrirEFiltrar(tela, 'termo', '8952')
    await tela.find('select[name="meg-destino"]').setValue('677')
    await botao(tela, 'Conferir').trigger('click')
    await flushPromises()
    await botao(tela, 'Mover sem avisar').trigger('click')
    await flushPromises()
    expect(estado.postado.at(-1)[1].avisar).toBe(false)
  })

  it('desmarcar tira o card; card já na etapa de destino fica de fora', async () => {
    estado.quadro = quadro({ 38: [card(17056), card(17057)], 677: [card(17059, { situacao_id: 677 })] })
    const tela = await montar()
    await abrirEFiltrar(tela, 'termo', '8952')
    await tela.find('select[name="meg-destino"]').setValue('677')
    await tela.findAll('.meg__item')[1].find('input').setValue(false)
    await botao(tela, 'Conferir').trigger('click')
    await flushPromises()
    expect(estado.postado.at(-1)[1].numeros).toEqual([17056])
    expect(tela.text()).toContain('já está(ão) nesta etapa')
  })

  it('o resultado diz quem não andou e o aviso que não saiu, com quem resolve', async () => {
    estado.mover = {
      para: 677, andaram: 1, recusados: 1,
      resultados: [{ numero_os: 17056, ok: true }, { numero_os: 17057, ok: false, motivo: 'o Harmonit recusou' }],
      avisos: [{ enviou: false, numeros: [17056], motivo: 'a OS não tem telefone',
                 quem_resolve: 'operador', como: 'Corrija o telefone na OS.' }],
    }
    const tela = await montar()
    await abrirEFiltrar(tela, 'termo', '8952')
    await tela.find('select[name="meg-destino"]').setValue('677')
    await botao(tela, 'Conferir').trigger('click')
    await flushPromises()
    await botao(tela, 'Mover e avisar').trigger('click')
    await flushPromises()
    expect(tela.text()).toContain('OS 17057: o Harmonit recusou')
    expect(tela.find('.meg__avisos').text()).toContain('Você pode resolver.')
  })

  it('o componente não usa letra branca e toda classe meg__ tem regra', () => {
    const fonte = readFileSync(resolve(__dirname, 'componentes/MoverEmGrupo.vue'), 'utf-8')
    expect(fonte).not.toMatch(/--acento-texto/)
    const [tpl, css] = [fonte.split('<style')[0], fonte.split('<style')[1]]
    const usadas = new Set([...tpl.matchAll(/class="([^"]+)"/g)].flatMap(m => m[1].split(/\s+/))
      .filter(c => c.startsWith('meg__')))
    for (const c of usadas) expect(css).toContain(`.${c}`)
  })
})

/* 🆕 10/12: medido no Chromium — o Esc não fechava o modal (a raiz não tem foco). */
describe('Mover em grupo: teclado', () => {
  it('o Esc fecha o modal', async () => {
    const { default: MoverEmGrupo } = await import('./componentes/MoverEmGrupo.vue')
    const w = mount(MoverEmGrupo, { props: {}, attachTo: document.body })
    await flushPromises()
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(w.emitted('fechar')).toBeTruthy()
    w.unmount()
  })
})
