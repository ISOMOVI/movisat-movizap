/**
 * @vitest-environment jsdom
 *
 * O campo de PARES "veículo que sai → veículo que entra" (15/12, migrações 152 e 153).
 *
 * 🔵 Dele: *"formulario de substituição, precisa ter veiculo que saira e que
 * entrara, pode ser um ao lado do outro ... para quando os dados entrarem
 * ficarem 'sai: -> Entra:'"*. Mockup aprovado no mesmo dia.
 *
 * O que se prova: o campo marcado `par_sai_entra` desenha os dois lados, com a
 * placa obrigatória; o que se digita vira UMA LINHA por par, na forma exata
 * `Sai: PLACA · MODELO → Entra: PLACA · MODELO`; "+ Adicionar outra
 * substituição" e "Remover" mexem na lista e na quantidade, que é só leitura;
 * a frase de erro aparece junto do campo (placa faltando, "a definir", entra
 * igual à que sai, mesma placa saindo duas vezes); o Avançar usa a mesma conta
 * e diz QUAL substituição está errada; par vindo pronto (convite, voltar de
 * etapa) é lido de volta; campo sem a marca continua o repetidor de antes.
 */
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import { reactive } from 'vue'

import CamposDoFormulario from './componentes/CamposDoFormulario.vue'
import { conferir, linhaDoPar, parDaLinha, problemas, problemasDoPar } from './util/validacao_campo.js'

const QTD = { nome: 'QTD', rotulo: 'Quantidade de veículos que serão substituídos', tipo: 'double', obrigatorio: true, visivel: true, validacao: 'conta_pares' }
const PARES = { nome: 'SUBST', rotulo: 'Substituição de veículos', tipo: 'string', obrigatorio: true, multiplo: true, visivel: true, validacao: 'par_sai_entra',
  ajuda: '1 por linha, caso tenha mais de 1 clique em adicionar mais' }

function montar(valoresIniciais = {}, extra = {}) {
  const valores = reactive({ ...valoresIniciais })
  const tela = mount(CamposDoFormulario, { props: { campos: [QTD, PARES], valores, formato: 'novo', ...extra }, attachTo: document.body })
  return { tela, valores }
}
const entrada = (tela, nome) => tela.find(`input[name="${nome}"]`)
const frases = (tela) => tela.findAll('.par__frase').map((f) => f.text())

describe('as funções do par (a mesma forma do servidor)', () => {
  it('monta a linha com a placa normalizada e o modelo só quando há', () => {
    expect(linhaDoPar({ sai: { placa: 'abc-1d23', modelo: ' fiat/strada ' }, entra: { placa: 'xyz 9z99', modelo: '' } }))
      .toBe('Sai: ABC1D23 · FIAT/STRADA → Entra: XYZ9Z99')
    expect(linhaDoPar({ sai: { placa: '', modelo: '' }, entra: { placa: '', modelo: '' } })).toBe('')
    expect(linhaDoPar({ sai: { placa: 'ABC1D23', modelo: '' }, entra: { placa: '', modelo: '' } })).toBe('Sai: ABC1D23 → Entra:')
  })

  it('lê a linha de volta, e texto livre antigo não é adivinhado', () => {
    expect(parDaLinha('Sai: ABC1D23 · FIAT/STRADA → Entra: XYZ9Z99 · VW/SAVEIRO')).toEqual({
      sai: { placa: 'ABC1D23', modelo: 'FIAT/STRADA' }, entra: { placa: 'XYZ9Z99', modelo: 'VW/SAVEIRO' } })
    expect(parDaLinha('sai: EYU 1B67 -> entra: FWC 5G60').entra.placa).toBe('FWC5G60')
    expect(parDaLinha('DRP3E88')).toBeNull()
    expect(parDaLinha('')).toBeNull()
  })

  it('diz o que falta em cada lado', () => {
    expect(problemasDoPar({ sai: { placa: '' }, entra: { placa: '' } })).toEqual({
      sai_placa: 'Informe a placa do veículo que sai.', entra_placa: 'Informe a placa do veículo que entra.' })
    expect(problemasDoPar({ sai: { placa: 'ABC1D23' }, entra: { placa: 'abc 1d23' } }).entra_placa).toBe('A placa que entra é a mesma que sai.')
    expect(problemasDoPar({ sai: { placa: 'ABC1D23' }, entra: { placa: 'a definir' } }).entra_placa).toBe('Confira a placa do veículo que entra.')
    expect(problemasDoPar({ sai: { placa: 'ABC1D23' }, entra: { placa: 'XYZ9Z99' } })).toEqual({})
    expect(conferir('par_sai_entra', 'DRP3E88')).toBe('Informe a placa que sai e a placa que entra.')
  })

  it('o Avançar usa a mesma conta e diz QUAL substituição está errada', () => {
    const dePe = new Set(['QTD', 'SUBST'])
    expect(problemas([QTD, PARES], { QTD: '1', SUBST: [''] }, dePe)).toEqual([{ nome: 'SUBST', mensagem: 'Preencha este campo.' }])
    expect(problemas([QTD, PARES], { QTD: '2', SUBST: ['Sai: ABC1D23 → Entra: XYZ9Z99', 'Sai: EYU1B67 → Entra:'] }, dePe))
      .toEqual([{ nome: 'SUBST', mensagem: 'Substituição 2: Informe a placa do veículo que entra.' }])
    expect(problemas([QTD, PARES], { QTD: '2', SUBST: ['Sai: ABC1D23 → Entra: XYZ9Z99', 'Sai: ABC1D23 → Entra: WWW7W77'] }, dePe))
      .toEqual([{ nome: 'SUBST', mensagem: 'Substituição 2: Esta placa já sai em outra substituição.' }])
    expect(problemas([QTD, PARES], { QTD: '1', SUBST: ['Sai: ABC1D23 · FIAT → Entra: XYZ9Z99'] }, dePe)).toEqual([])
  })
})

describe('o campo desenhado', () => {
  it('mostra os dois lados, a placa obrigatória e não repete a ajuda antiga do texto livre', () => {
    const { tela } = montar()
    expect(tela.findAll('.par__nome').map((n) => n.text())).toEqual(['Veículo que sai', 'Veículo que entra'])
    expect(tela.findAll('[data-e="par"]').length).toBe(1)
    expect(entrada(tela, 'sai_placa_1').exists() && entrada(tela, 'entra_placa_1').exists()).toBe(true)
    expect(entrada(tela, 'sai_modelo_1').exists() && entrada(tela, 'entra_modelo_1').exists()).toBe(true)
    expect(tela.text()).not.toContain('1 por linha')
    expect(tela.find('[data-e="remover"]').exists(), 'um par só não tem Remover').toBe(false)
    tela.unmount()
  })

  it('o que se digita vira a linha "Sai: ... → Entra: ..." e a quantidade é contada, só leitura', async () => {
    const { tela, valores } = montar()
    await entrada(tela, 'sai_placa_1').setValue('abc-1d23')
    await entrada(tela, 'sai_modelo_1').setValue('Fiat/Strada')
    await entrada(tela, 'entra_placa_1').setValue('xyz 9z99')
    await entrada(tela, 'entra_modelo_1').setValue('VW/Saveiro')
    expect(valores.SUBST).toEqual(['Sai: ABC1D23 · FIAT/STRADA → Entra: XYZ9Z99 · VW/SAVEIRO'])
    expect(valores.QTD).toBe('1')
    const contador = tela.find('[data-e="contador"]')
    expect(contador.element.value).toBe('1')
    expect(contador.attributes('readonly')).toBeDefined()
    tela.unmount()
  })

  it('adiciona e remove pares, e a quantidade acompanha', async () => {
    const { tela, valores } = montar()
    await entrada(tela, 'sai_placa_1').setValue('ABC1D23')
    await entrada(tela, 'entra_placa_1').setValue('XYZ9Z99')
    await tela.find('[data-e="mais"]').trigger('click')
    expect(tela.findAll('[data-e="par"]').length).toBe(2)
    expect(valores.QTD).toBe('2')
    await entrada(tela, 'sai_placa_2').setValue('EYU1B67')
    await entrada(tela, 'entra_placa_2').setValue('FWC5G60')
    expect(valores.SUBST).toEqual(['Sai: ABC1D23 → Entra: XYZ9Z99', 'Sai: EYU1B67 → Entra: FWC5G60'])
    await tela.findAll('[data-e="remover"]')[0].trigger('click')
    expect(valores.SUBST).toEqual(['Sai: EYU1B67 → Entra: FWC5G60'])
    expect(valores.QTD).toBe('1')
    expect(tela.find('[data-e="remover"]').exists()).toBe(false)
    tela.unmount()
  })

  it('a frase aparece junto do campo ao sair dele, e some ao corrigir', async () => {
    const { tela } = montar()
    expect(frases(tela)).toEqual([])
    await entrada(tela, 'sai_placa_1').setValue('ABC1D23')
    await entrada(tela, 'entra_placa_1').setValue('abc 1d23')
    await entrada(tela, 'entra_placa_1').trigger('blur')
    expect(frases(tela)).toEqual(['A placa que entra é a mesma que sai.'])
    await entrada(tela, 'entra_placa_1').setValue('XYZ9Z99')
    expect(frases(tela)).toEqual([])
    tela.unmount()
  })

  it('quando a página tenta avançar, mostra o que falta em todos os pares, inclusive a placa repetida', async () => {
    const { tela } = montar()
    await entrada(tela, 'sai_placa_1').setValue('ABC1D23')
    await entrada(tela, 'entra_placa_1').setValue('XYZ9Z99')
    await tela.find('[data-e="mais"]').trigger('click')
    await entrada(tela, 'sai_placa_2').setValue('abc1d23')
    expect(frases(tela)).toEqual([])
    await tela.setProps({ mostrarErros: true })
    expect(frases(tela)).toEqual(['Esta placa já sai em outra substituição.', 'Informe a placa do veículo que entra.'])
    tela.unmount()
  })

  it('par que já veio no valor (convite, voltar de etapa) é lido de volta', () => {
    const { tela, valores } = montar({ SUBST: ['Sai: ABC1D23 · FIAT/STRADA → Entra: XYZ9Z99', 'Sai: EYU1B67 → Entra: FWC5G60'] })
    expect(tela.findAll('[data-e="par"]').length).toBe(2)
    expect(entrada(tela, 'sai_modelo_1').element.value).toBe('FIAT/STRADA')
    expect(entrada(tela, 'entra_placa_2').element.value).toBe('FWC5G60')
    expect(valores.QTD).toBe('2')
    tela.unmount()
  })

  it('campo SEM a marca continua o repetidor de texto de antes', () => {
    const valores = reactive({})
    const livre = { ...PARES, validacao: null }
    const tela = mount(CamposDoFormulario, { props: { campos: [{ ...QTD, validacao: null }, livre], valores, formato: 'novo' } })
    expect(tela.find('[data-e="pares"]').exists()).toBe(false)
    expect(tela.find('[data-e="contador"]').exists()).toBe(false)
    expect(tela.text()).toContain('+ Adicionar outro')
    tela.unmount()
  })
})
