/**
 * @vitest-environment jsdom
 *
 * O modal Agendar e a tela Agendamentos — 21/10.
 *
 * 🚨 SUÍTE VERDE NÃO PROVA TELA (`M9`). O que estes testes provam é o que um
 * teste consegue provar: que as telas MONTAM, que a aba que abre depende do
 * tipo do contato, que a regra de agrupamento das mensagens é a que ele
 * declarou, e que ausência não é desenhada como vazio.
 *
 * O que se protege:
 *  · conversa de TÉCNICO vê Orçamento e Agendar; de CLIENTE vê Confirmar;
 *  · 🚨 conversa sem contato NÃO esconde o botão -- ela explica por quê;
 *  · mesma data e hora => UMA mensagem só, com placas e OS somadas;
 *  · OS sem oficina aparece como "sem placa registrada", nunca em branco;
 *  · OS já presa a outro compromisso vem marcada e não deixa escolher;
 *  · a tela de Agendamentos diz a COBERTURA dela.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ respostas: {}, posts: [], navegou: [],
                                   pedidos: [], erroNoPost: '' }))

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      // 🚨 Os GET ficam registrados: ha teste que prova que uma consulta NAO
      // sai (CEP curto nem deve chegar ao servidor).
      estado.pedidos.push(rota)
      const chave = Object.keys(estado.respostas)
        .filter((k) => rota.startsWith(k))
        .sort((a, b) => b.length - a.length)[0]
      return Promise.resolve(chave ? estado.respostas[chave] : {})
    },
    post: (rota, corpo) => {
      estado.posts.push({ rota, corpo })
      // Para provar o caminho da recusa: sem isto, "envio falhou" nao tem como
      // ser exercitado, e e o estado que o atendente mais precisa entender.
      if (estado.erroNoPost && rota === estado.erroNoPost) {
        return Promise.reject(new Error('o WhatsApp recusou'))
      }
      return Promise.resolve(estado.respostas[rota] || { ok: true })
    },
    put: () => Promise.resolve({}),
    del: () => Promise.resolve({}),
  },
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {}, meta: {} }),
  // 🆕 21/10: a navegação é REGISTRADA. "Reenviar confirmação" oferece abrir a
  // conversa com o texto no compositor (ponta 2), e sem isto o teste não teria
  // como provar que ela foi aberta -- só que o clique não estourou.
  useRouter: () => ({
    push: (destino) => { estado.navegou.push(destino) },
    replace: (destino) => { estado.navegou.push(destino) },
  }),
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
}))

import ModalAgendar from './componentes/ModalAgendar.vue'
import Agendamentos from './telas/Agendamentos.vue'

/* 🔵 04/11: o catálogo deixou de ser lista fechada. As duas fixas vêm sempre
   primeiro, e os serviços COM PREÇO na ficha do técnico entram depois, já com o
   valor escrito pelo backend (`preco_unit`) e marcados com `da_ficha`. */
const CATALOGO = {
  catalogo: [
    { servico: 'KM DESLOCAMENTO', harmonit_id: 6971, unidade: 'km' },
    { servico: 'PAGAMENTO DE TECNICO', harmonit_id: 653939, unidade: 'un' },
  ],
  tecnico_contato_id: null,
  proximo_numero: 1668,
}

/* O mesmo técnico, com dois serviços precificados na ficha — e um deles em
   R$ 0,00, que é cortesia e **pode** ir ao orçamento (decisão dele). */
const CATALOGO_COM_FICHA = {
  catalogo: [
    { servico: 'KM DESLOCAMENTO', harmonit_id: 6971, unidade: 'km' },
    { servico: 'PAGAMENTO DE TECNICO', harmonit_id: 653939, unidade: 'un' },
    { servico: 'Instalação', unidade: 'un', preco_unit_centavos: 18000,
      preco_unit: '180,00', da_ficha: true },
    { servico: 'Treinamento', unidade: 'un', preco_unit_centavos: 0,
      preco_unit: '0,00', da_ficha: true },
  ],
  tecnico_contato_id: 91041,
  proximo_numero: 1668,
}

const CLIENTES = {
  clientes: [
    { harmonit_id: '998063', nome: 'VELASCO LEITE PASTELARIA ME',
      sem_cadastro: false, quantas_os: 17 },
    { harmonit_id: '50665', nome: 'OUTRA EMPRESA', sem_cadastro: false,
      quantas_os: 71 },
  ],
}

const OS_DO_CLIENTE = {
  os: [
    { numero_os: 16548, tipo: 2, status_str: 'Nova', sem_situacao: false,
      veiculos: [{ placa: 'FZU5D16', veiculo: 'FIORINO' }] },
    // ⚠️ Sem oficina: 336 das 572 OS da base estão assim.
    { numero_os: 16547, tipo: 2, status_str: null, sem_situacao: true, veiculos: [] },
    { numero_os: 16546, tipo: 2, status_str: 'Nova', sem_situacao: false, veiculos: [] },
  ],
  ja_agendadas: [16546],
}

/* 🚨 O TEXTO DAS MENSAGENS VIVE NO VALOR DO `textarea`, e nao no texto do
   DOM -- desde 21/10 elas sao editaveis no proprio modal (🔵 *"ao inves de
   editar na caixa de mensagem, pode editar ali no modal mesmo"*). `.text()`
   nao ve valor de campo, e por isso quatro testes passaram a ler daqui. */
function textoDaMensagem(tela, i = 0) {
  return tela.findAll('.agm__texto')[i].element.value
}

function montarModal(props = {}) {
  return mount(ModalAgendar, {
    props: {
      conversaId: 1, relacao: 'tecnico', contatoNome: 'Franck Salustiano',
      clienteHarmonitId: '', clienteNome: '', ...props,
    },
  })
}

beforeEach(() => {
  estado.posts = []
  estado.navegou = []
  estado.pedidos = []
  estado.erroNoPost = ''
  // O rascunho por conversa vive no `localStorage` (Bloco 7, 15/10), e a ponta
  // 2 escreve nele: teste que deixa lixo lá contamina o seguinte.
  try { localStorage.clear() } catch { /* sem storage */ }
  estado.respostas = {
    '/api/orcamento/catalogo': CATALOGO,
    '/api/agendamento/clientes/998063/os': OS_DO_CLIENTE,
    '/api/agendamento/clientes': CLIENTES,
    '/api/agendamento/endereco-sugerido': { endereco: 'Rua Antiga, 1' },
    '/api/agendamento/aguardando': { agendamentos: [] },
    '/api/agendamentos': { agendamentos: [] },
  }
})

describe('qual aba abre', () => {
  it('técnico vê Orçamento e Agendar', async () => {
    const tela = montarModal()
    await flushPromises()
    expect(tela.findAll('.agm__aba').map((n) => n.text()))
      .toEqual(['Orçamento', 'Agendar', 'Últimos orçamentos'])  // 🆕 10/12
  })

  it('cliente vê só Confirmar', async () => {
    const tela = montarModal({ relacao: 'cliente', clienteHarmonitId: '998063' })
    await flushPromises()
    expect(tela.findAll('.agm__aba').map((n) => n.text())).toEqual(['Confirmar'])
  })

  it('🚨 sem contato o modal EXPLICA, em vez de sumir', async () => {
    const tela = montarModal({ relacao: '' })
    await flushPromises()
    expect(tela.findAll('.agm__aba')).toHaveLength(0)
    expect(tela.text()).toContain('Marque o tipo do contato')
  })
})

describe('aba Orçamento', () => {
  it('técnico SEM preço na ficha: as duas de sempre, como antes', async () => {
    /* 🚨 A GARANTIA DE QUE NINGUÉM PERDE A CAPACIDADE DE EMITIR. Em 04/11 havia
       287 fichas e 0 preços: se o catálogo fosse só o da ficha, o modal abriria
       sem opção para todos os técnicos. */
    const tela = montarModal()
    await flushPromises()
    /* 🆕 10/12: o KM tem CAMPO PRÓPRIO; "Mais uma linha" continua
       oferecendo as duas de sempre -- ninguém perde a capacidade de emitir. */
    expect(tela.find('input[aria-label="KM do deslocamento"]').exists()).toBe(true)
    await tela.findAll('button').find((b) => b.text() === 'Mais uma linha').trigger('click')
    const opcoes = tela.findAll('option').map((n) => n.text())
    expect(opcoes).toEqual(['KM DESLOCAMENTO', 'PAGAMENTO DE TECNICO'])
    expect(tela.text()).toContain('1668')
  })

  it('🚨 manda a CONVERSA no catálogo, nunca o id do técnico', async () => {
    /* De quem é o preço não vem do navegador — a régua da calculadora de KM. */
    montarModal()
    await flushPromises()
    const pedido = estado.pedidos.find((r) => r.startsWith('/api/orcamento/catalogo'))
    expect(pedido).toContain('conversa_id=1')
    expect(pedido).not.toContain('tecnico_contato_id')
  })

  it('🔵 os serviços da ficha aparecem, com o valor PREENCHIDO', async () => {
    estado.respostas['/api/orcamento/catalogo'] = CATALOGO_COM_FICHA
    const tela = montarModal()
    await flushPromises()
    const opcoes = tela.findAll('option').map((n) => n.text())
    expect(opcoes.slice(0, 2)).toEqual(['KM DESLOCAMENTO', 'PAGAMENTO DE TECNICO'])
    expect(opcoes).toContain('Instalação')
    expect(opcoes).toContain('Treinamento')

    /* Escolher o serviço da ficha preenche o preço e marca a origem. */
    const linha = tela.find('tbody tr')
    await linha.find('select').setValue('Instalação')
    await flushPromises()
    const preco = linha.findAll('input').find((i) => i.element.value === '180,00')
    expect(preco).toBeTruthy()
    expect(linha.text()).toContain('da ficha')
  })

  it('⚠️ trocar de serviço NÃO apaga valor digitado à mão', async () => {
    estado.respostas['/api/orcamento/catalogo'] = CATALOGO_COM_FICHA
    const tela = montarModal()
    await flushPromises()
    const linha = tela.find('tbody tr')
    const preco = linha.findAll('input')[0]
    await preco.setValue('99,00')
    await linha.find('select').setValue('Instalação')
    await flushPromises()
    expect(linha.findAll('input')[0].element.value).toBe('99,00')
  })

  it('🔵 preço ZERO pode ser emitido (cortesia)', async () => {
    estado.respostas['/api/orcamento/catalogo'] = CATALOGO_COM_FICHA
    const tela = montarModal()
    await flushPromises()
    /* 🆕 10/12: a linha da ficha JÁ VEM na lista, quantidade 0; pôr 1 é emitir. */
    const linha = tela.findAll('tbody tr')
      .find((tr) => tr.find('select').element.value === 'Treinamento')
    await linha.findAll('input')[1].setValue('1')
    await flushPromises()
    const botao = tela.findAll('button').find((b) => b.text().includes('Gerar e anexar'))
    expect(botao.attributes('disabled')).toBeUndefined()
  })

  it('⚠️ mas preço VAZIO continua recusado', async () => {
    estado.respostas['/api/orcamento/catalogo'] = CATALOGO_COM_FICHA
    const tela = montarModal()
    await flushPromises()
    const linha = tela.find('tbody tr')
    await linha.findAll('input')[0].setValue('')
    await flushPromises()
    const botao = tela.findAll('button').find((b) => b.text().includes('Gerar e anexar'))
    expect(botao.attributes('disabled')).toBeDefined()
  })

  it('a unidade acompanha o serviço escolhido (km no deslocamento)', async () => {
    const tela = montarModal()
    await flushPromises()
    // 🆕 10/12: o KM tem campo próprio, e a unidade dele é dita ali
    expect(tela.find('.agm__km').text()).toContain('por km')
  })

  it('não emite com linha incompleta', async () => {
    const tela = montarModal()
    await flushPromises()
    const botao = tela.findAll('button').find((b) => b.text().includes('Gerar e anexar'))
    expect(botao.attributes('disabled')).toBeDefined()
  })
})

describe('🚨 emitido e NÃO enviado é um terceiro caso', () => {
  async function emitir(resposta) {
    estado.respostas['/api/conversas/1/orcamento'] = resposta
    const tela = montarModal()
    await flushPromises()
    // 🆕 10/12: o KM (preço e quantidade) tem campo próprio
    await tela.find('input[aria-label="Preço por km"]').setValue('1,00')
    await tela.find('input[aria-label="KM do deslocamento"]').setValue('77,7')
    await tela.findAll('button').find((b) => b.text().includes('Gerar e anexar'))
      .trigger('click')
    await flushPromises()
    return tela
  }

  it('diz o nome do CADASTRO DO HARMONIT que saiu no documento', async () => {
    const tela = await emitir({
      id: 9, numero: 1668, total_centavos: 7770, enviado: { ok: true },
      tecnico_nome: 'Franck',
      tecnico_do_harmonit: { achado: true, nome: 'Franck' } })
    expect(tela.text()).toContain('Saiu em nome de')
    expect(tela.text()).toContain('cadastro do Harmonit')
  })

  it('avisa quando NÃO achou o técnico no cadastro e usou o nome daqui', async () => {
    const tela = await emitir({
      id: 9, numero: 1668, total_centavos: 7770, enviado: { ok: true },
      tecnico_nome: 'Franck | Campinas - SP',
      tecnico_do_harmonit: { achado: false, motivo: 'nenhum tecnico' } })
    expect(tela.text()).toContain('Não achei este técnico no cadastro')
    expect(tela.text()).toContain('Franck | Campinas - SP')
  })

  it('envio ok diz que o PDF foi para a conversa', async () => {
    const tela = await emitir({ id: 9, numero: 1668, total_centavos: 7770,
                                enviado: { ok: true } })
    expect(tela.text()).toContain('O PDF foi para')
    expect(tela.text()).not.toContain('Reenviar o PDF')
  })

  it('envio falho diz que o número JÁ FOI USADO e oferece reenviar', async () => {
    const tela = await emitir({
      id: 9, numero: 1668, total_centavos: 7770,
      enviado: { ok: false, motivo: 'o WhatsApp recusou' } })
    expect(tela.text()).toContain('o PDF não chegou à conversa')
    expect(tela.text()).toContain('o WhatsApp recusou')
    expect(tela.text()).toContain('reenvie este mesmo documento')
    expect(tela.findAll('button').some((b) => b.text().includes('Reenviar o PDF')))
      .toBe(true)
  })

  it('reenviar não emite outro: chama a rota do mesmo orçamento', async () => {
    const tela = await emitir({
      id: 9, numero: 1668, total_centavos: 7770,
      enviado: { ok: false, motivo: 'caiu' } })
    estado.respostas['/api/conversas/1/orcamento/9/reenviar'] = {
      numero: 1668, enviado: { ok: true } }
    await tela.findAll('button').find((b) => b.text().includes('Reenviar o PDF'))
      .trigger('click')
    await flushPromises()
    expect(estado.posts.map((p) => p.rota))
      .toContain('/api/conversas/1/orcamento/9/reenviar')
    expect(tela.text()).toContain('O PDF foi para')
  })
})

describe('🚨 o corpo do POST do orçamento — o defeito de 26/11', () => {
  /* A Aline digitou `60,00` no preço e leu *"Erro interno"*, duas vezes, na
     conversa 32613. O `Decimal` do servidor não lê vírgula, e
     `InvalidOperation` não é `ValueError`: escapava do 400 e virava 500.

     🚨 E O HELPER `emitir()` LOGO ACIMA JÁ DIGITAVA `'1,00'` E `'77,7'` DESDE
     21/10. A suíte ficou verde porque nenhum teste lia `estado.posts[0].corpo`
     -- só o que a tela desenhava DEPOIS da resposta. É esse buraco que estes
     testes fecham: o que atravessa a ponte passa a ser medido. */
  async function emitirCom(preco, quantidade) {
    estado.respostas['/api/conversas/1/orcamento'] = {
      id: 9, numero: 1668, total_centavos: 7770, enviado: { ok: true } }
    const tela = montarModal()
    await flushPromises()
    // 🆕 10/12: o KM (preço e quantidade) tem campo próprio
    await tela.find('input[aria-label="Preço por km"]').setValue(preco)
    await tela.find('input[aria-label="KM do deslocamento"]').setValue(quantidade)
    const botao = tela.findAll('button')
      .find((b) => b.text().includes('Gerar e anexar'))
    await botao.trigger('click')
    await flushPromises()
    return { tela, botao }
  }

  function corpoDoOrcamento() {
    return estado.posts.find((p) => p.rota === '/api/conversas/1/orcamento')?.corpo
  }

  it('🚨 a VÍRGULA NÃO ATRAVESSA: 1,00 e 77,7 saem como 1 e 77.7', async () => {
    await emitirCom('1,00', '77,7')
    const corpo = corpoDoOrcamento()
    expect(corpo).toBeTruthy()
    expect(corpo.itens[0].preco_unit).toBe('1')
    expect(corpo.itens[0].quantidade).toBe('77.7')
    expect(JSON.stringify(corpo)).not.toContain(',00')
    expect(JSON.stringify(corpo.itens)).not.toMatch(/\d,\d/)
  })

  it('o preço do cliente que digita centavos chega inteiro', async () => {
    await emitirCom('60,50', '2')
    expect(corpoDoOrcamento().itens[0].preco_unit).toBe('60.5')
  })

  it('🔵 preço ZERO atravessa — é a cortesia, não um vazio', async () => {
    await emitirCom('0,00', '1')
    expect(corpoDoOrcamento().itens[0].preco_unit).toBe('0')
  })

  it('⚠️ vão só os campos que o servidor declara', async () => {
    /* 🆕 11/12: eram quatro; o `ItemDeOrcamento` ganhou `os` (de qual OS é a
       linha, migração 149) -- salvar o orçamento grava o valor na OS. */
    await emitirCom('1,00', '77,7')
    expect(Object.keys(corpoDoOrcamento().itens[0]).sort())
      .toEqual(['os', 'preco_unit', 'quantidade', 'servico', 'unidade'])
    expect(corpoDoOrcamento().itens[0].os).toEqual([])
  })

  it('a unidade da linha vai junto, senão o PDF imprime "77.7 un"', async () => {
    await emitirCom('1,00', '77,7')
    expect(corpoDoOrcamento().itens[0].unidade).toBe('km')
  })

  it('⚠️ "1.000,00" não emite e não posta: entre recusar e adivinhar, recusa',
     async () => {
    const { botao } = await emitirCom('1.000,00', '1')
    expect(botao.attributes('disabled')).toBeDefined()
    expect(corpoDoOrcamento()).toBeUndefined()
  })

  it('⚠️ "R$ 60,00" também não atravessa', async () => {
    const { botao } = await emitirCom('R$ 60,00', '1')
    expect(botao.attributes('disabled')).toBeDefined()
    expect(corpoDoOrcamento()).toBeUndefined()
  })

  it('🚨 o total da LINHA e o do RODAPÉ saem da mesma conta', async () => {
    /* Até 26/11 eram duas: o rodapé somava `arredonda(preço) × quantidade` e a
       célula fazia `arredonda(preço × quantidade)`. O papel sai do
       `orcamento.calcular`, que arredonda o preço primeiro -- então a da tela
       era a que mentia. */
    const tela = montarModal()
    await flushPromises()
    // 🆕 10/12: o KM (preço e quantidade) tem campo próprio
    await tela.find('input[aria-label="Preço por km"]').setValue('1,00')
    await tela.find('input[aria-label="KM do deslocamento"]').setValue('77,7')
    await flushPromises()
    // 🆕 10/12: o valor da linha do KM fica no campo próprio (`.agm__km-valor`)
    const celula = tela.find('.agm__km-valor').text()
    expect(celula).toContain('77,70')
    expect(tela.text()).toContain('77,70')
  })
})

describe('aba Agendar', () => {
  it('não avança do passo 1 sem data e hora', async () => {
    const tela = montarModal()
    await flushPromises()
    await tela.findAll('.agm__aba')[1].trigger('click')
    const continuar = tela.findAll('button').find((b) => b.text() === 'Continuar')
    expect(continuar.attributes('disabled')).toBeDefined()
  })

  it('lista os clientes com OS em aberto', async () => {
    const tela = montarModal()
    await flushPromises()
    await tela.findAll('.agm__aba')[1].trigger('click')
    await tela.find('input[type="datetime-local"]').setValue('2026-10-23T09:00')
    await tela.findAll('button').find((b) => b.text() === 'Continuar').trigger('click')
    expect(tela.text()).toContain('VELASCO LEITE PASTELARIA ME')
    expect(tela.text()).toContain('OS em aberto nos últimos 6 meses')
  })

  it('OS sem oficina diz "sem placa registrada", e a já agendada não deixa escolher',
     async () => {
    const tela = montarModal()
    await flushPromises()
    await tela.findAll('.agm__aba')[1].trigger('click')
    await tela.find('input[type="datetime-local"]').setValue('2026-10-23T09:00')
    await tela.findAll('button').find((b) => b.text() === 'Continuar').trigger('click')
    await tela.findAll('.agm__item')[0].trigger('click') // escolhe a Velasco
    await flushPromises()
    expect(tela.text()).toContain('sem placa registrada')
    expect(tela.text()).toContain('sem situação')
    const presa = tela.findAll('.agm__item').find((b) => b.text().includes('16546'))
    expect(presa.attributes('disabled')).toBeDefined()
    expect(presa.text()).toContain('já agendada')
  })
})

describe('as duas confirmações', () => {
  const UM = {
    id: 1, cliente_nome: 'VELASCO', inicio: '2026-10-23T09:00:00-03:00',
    endereco: 'Rua Um, 100', tecnico_nome: 'Franck', orcamento_numero: 1668,
    responsavel_cliente: 'Dona Maria',
    ordens: [{ numero_os: 16548, placa: 'FZU5D16' }],
  }
  const OUTRO_MESMA_HORA = {
    ...UM, id: 2, ordens: [{ numero_os: 16547, placa: 'ABC1D23' }],
  }
  const OUTRA_HORA = {
    ...UM, id: 3, inicio: '2026-10-23T14:00:00-03:00',
    ordens: [{ numero_os: 16540, placa: 'XYZ9W87' }],
  }

  async function confirmar(lista) {
    estado.respostas['/api/agendamento/aguardando'] = { agendamentos: lista }
    for (const a of lista) estado.respostas[`/api/agendamentos/${a.id}/confirmar`] = a
    const tela = montarModal({ relacao: 'cliente', clienteHarmonitId: '998063' })
    await flushPromises()
    for (const item of tela.findAll('.agm__item')) await item.trigger('click')
    await tela.find('.agm__campo input').setValue('Dona Maria')
    await tela.findAll('button').find((b) => b.text().includes('Confirmar e escrever'))
      .trigger('click')
    await flushPromises()
    return tela
  }

  it('🚨 mesma data e hora => UMA mensagem só, com placas e OS somadas', async () => {
    const tela = await confirmar([UM, OUTRO_MESMA_HORA])
    expect(tela.findAll('.agm__mensagem')).toHaveLength(1)
    // O do cliente tem as placas; o do tecnico, as OS.
    expect(textoDaMensagem(tela, 0)).toContain('FZU5D16, ABC1D23')
    expect(textoDaMensagem(tela, 1)).toContain('16548, 16547')
  })

  it('horas diferentes => mensagens separadas', async () => {
    const tela = await confirmar([UM, OUTRA_HORA])
    expect(tela.findAll('.agm__mensagem')).toHaveLength(2)
  })

  it('a do técnico leva OS e orçamento; a do cliente, não', async () => {
    const tela = await confirmar([UM])
    const blocos = tela.findAll('.agm__texto').map((n) => n.element.value)
    expect(blocos[0]).not.toContain('ORÇAMENTO')
    expect(blocos[1]).toMatch(/OS \.+ 16548/)
    expect(blocos[1]).toMatch(/ORÇAMENTO \.+ 1668/)
    // O campo que ele exigiu nas duas. 🔵 26/10: o rótulo encurtou para
    // `ACOMPANHA` com o quadro alinhado -- 48 caracteres de rótulo
    // empurrariam o valor para fora de qualquer celular.
    expect(blocos[0]).toMatch(/ACOMPANHA \.+ Dona Maria/)
  })

  it('não confirma sem dizer quem acompanha o técnico', async () => {
    estado.respostas['/api/agendamento/aguardando'] = { agendamentos: [UM] }
    const tela = montarModal({ relacao: 'cliente', clienteHarmonitId: '998063' })
    await flushPromises()
    await tela.find('.agm__item').trigger('click')
    await tela.findAll('button').find((b) => b.text().includes('Confirmar e escrever'))
      .trigger('click')
    await flushPromises()
    expect(tela.text()).toContain('quem acompanha o técnico')
    expect(estado.posts.filter((p) => p.rota.includes('confirmar'))).toHaveLength(0)
  })

  it('o atendente é quem envia: o modal só escreve no compositor', async () => {
    const tela = await confirmar([UM])
    await tela.findAll('button').find((b) => b.text() === 'Escrever no compositor')
      .trigger('click')
    expect(tela.emitted('inserir')).toBeTruthy()
    expect(tela.emitted('inserir')[0][0]).toMatch(/DATA \.+ \d\d\/\d\d/)
    expect(tela.emitted('fechar')).toBeTruthy()
  })
})

describe('tela ATD_7.1 Agendamentos', () => {
  it('monta e diz a cobertura dela', async () => {
    const tela = mount(Agendamentos)
    await flushPromises()
    expect(tela.text()).toContain('agendado por este painel')
    expect(tela.text()).toContain('Nenhum serviço agendado por este painel neste dia')
  })

  it('o carrossel mostra ontem, hoje e os 5 próximos', async () => {
    const tela = mount(Agendamentos)
    await flushPromises()
    expect(tela.findAll('.agd__dia')).toHaveLength(7)
    expect(tela.findAll('.agd__dia--hoje')).toHaveLength(1)
  })

  /* 🚨 26/11: A TABELA VIROU CARTAO. Este teste lia `tbody tr`; agora abre o
     cartao e mede o mesmo que media -- placa, OS e estado. A INTENCAO e a de
     21/10, e foi ela que se preservou: "OS sem oficina diz 'sem placa
     registrada', nunca em branco". */
  it('o cartão traz placa, OS e estado — e "sem placa registrada" quando não há',
     async () => {
    const hoje = new Date()
    const iso = `${hoje.getFullYear()}-${String(hoje.getMonth() + 1).padStart(2, '0')}-${String(hoje.getDate()).padStart(2, '0')}`
    estado.respostas['/api/agendamentos'] = {
      agendamentos: [
        { id: 1, inicio: `${iso}T09:00:00`, cliente_nome: 'VELASCO',
          tecnico_nome: 'Franck', endereco: 'Rua Um', responsavel_cliente: 'Maria',
          orcamento_numero: 1668, estado: 'confirmado',
          ordens: [{ numero_os: 16548, placa: null }] },
      ],
    }
    const tela = mount(Agendamentos)
    await flushPromises()
    const cartao = tela.find('.agd__cartao')
    expect(cartao.exists()).toBe(true)
    // Fechado já diz o que decide: hora, cliente, estado e o resumo.
    expect(cartao.text()).toContain('16548')
    expect(cartao.text()).toContain('sem placa registrada')
    expect(cartao.text()).toContain('Confirmado')
    // E aberto traz a ficha inteira.
    await cartao.find('.agd__cartao-topo').trigger('click')
    await flushPromises()
    expect(cartao.find('.agd__ficha').text()).toContain('Rua Um')
    expect(cartao.find('.agd__ficha').text()).toContain('Maria')
  })

  it('🔵 o cartão nasce FECHADO: o detalhe é escolha, não despejo', async () => {
    const hoje = new Date()
    const iso = `${hoje.getFullYear()}-${String(hoje.getMonth() + 1).padStart(2, '0')}-${String(hoje.getDate()).padStart(2, '0')}`
    estado.respostas['/api/agendamentos'] = {
      agendamentos: [
        { id: 1, inicio: `${iso}T09:00:00`, cliente_nome: 'VELASCO',
          tecnico_nome: 'Franck', endereco: 'Rua Um', estado: 'confirmado',
          ordens: [{ numero_os: 16548, placa: 'FZU5D16' }] },
      ],
    }
    const tela = mount(Agendamentos)
    await flushPromises()
    expect(tela.find('.agd__cartao-corpo').exists()).toBe(false)
    expect(tela.findAll('button').some((b) => b.text() === 'Reagendar')).toBe(false)
  })
})

/* ==========================================================================
   AS TRÊS PONTAS DO PLANO QUE FALTAVAM — 21/10, tarde.
   --------------------------------------------------------------------------
   Ponta 1: o cabeçalho imprime o TIPO DA OS (era `(SERVIÇO)` literal), e
            OMITE o segmento quando o tipo não tem nome no Harmonit. 🚨 É a
            única das quatro que sai para o cliente.
   Ponta 2: "Reenviar confirmação", a quarta ação da linha da `ATD_7.1`.
            🚨 Não envia nada -- decisão 6 dele.
   Ponta 3: o mês navegável ao lado do carrossel.
   ========================================================================== */

describe('ponta 1 — o cabeçalho diz o TIPO DA OS', () => {
  const COM_TIPO = {
    id: 1, cliente_nome: 'VELASCO', inicio: '2026-10-23T09:00:00-03:00',
    endereco: 'Rua Um, 100', tecnico_nome: 'Franck', orcamento_numero: 1668,
    responsavel_cliente: 'Dona Maria',
    ordens: [{ numero_os: 16548, placa: 'FZU5D16', tipo_nome: 'Contrato' }],
  }

  async function confirmar(lista) {
    estado.respostas['/api/agendamento/aguardando'] = { agendamentos: lista }
    for (const a of lista) estado.respostas[`/api/agendamentos/${a.id}/confirmar`] = a
    const tela = montarModal({ relacao: 'cliente', clienteHarmonitId: '998063' })
    await flushPromises()
    for (const item of tela.findAll('.agm__item')) await item.trigger('click')
    await tela.find('.agm__campo input').setValue('Dona Maria')
    await tela.findAll('button').find((b) => b.text().includes('Confirmar e escrever'))
      .trigger('click')
    await flushPromises()
    return tela
  }

  it('imprime o nome do tipo, e NÃO a palavra SERVIÇO', async () => {
    const tela = await confirmar([COM_TIPO])
    const texto = textoDaMensagem(tela)
    expect(texto).toContain('(CONTRATO) | FZU5D16 | VELASCO')
    expect(texto).not.toContain('SERVIÇO')
  })

  it('🚨 sem nome de tipo, o segmento SAI FORA — não vira número nem rótulo inventado',
     async () => {
    // 173 das 547 OS estão assim: `tipo` fora da lista do Harmonit.
    const tela = await confirmar([{
      ...COM_TIPO,
      ordens: [{ numero_os: 16548, placa: 'FZU5D16', tipo_nome: null }],
    }])
    const texto = textoDaMensagem(tela)
    expect(texto.split('\n')[0]).toBe('FZU5D16 | VELASCO')
    // ⚠️ O parêntese só pode faltar NO CABEÇALHO: o corpo tem sempre a
    // linha `PLACA(S)`, e medir o texto inteiro mediria a linha errada.
    // (o rótulo era `VEÍCULO(S) / PLACA(S)` até 26/10)
    expect(texto.split('\n')[0]).not.toContain('(')
    expect(texto).not.toContain('tipo 73')
  })

  it('grupo com tipos diferentes lista os dois, sem repetir', async () => {
    const tela = await confirmar([
      COM_TIPO,
      { ...COM_TIPO, id: 2,
        ordens: [{ numero_os: 16547, placa: 'ABC1D23', tipo_nome: 'Ordem de Serviço' },
                 { numero_os: 16545, placa: 'DEF2G34', tipo_nome: 'Contrato' }] },
    ])
    expect(tela.findAll('.agm__mensagem')).toHaveLength(1)
    expect(textoDaMensagem(tela)).toContain('(CONTRATO, ORDEM DE SERVIÇO)')
  })

  it('a OS escolhida leva o tipo GRAVADO para o compromisso (retrato)', async () => {
    estado.respostas['/api/agendamento/clientes/998063/os'] = {
      os: [{ numero_os: 16548, tipo: 2, tipo_nome: 'Contrato', status_str: 'Nova',
             sem_situacao: false, veiculos: [{ placa: 'FZU5D16' }] }],
      ja_agendadas: [],
    }
    const tela = montarModal()
    await flushPromises()
    await tela.findAll('.agm__aba')[1].trigger('click')
    await tela.find('input[type="datetime-local"]').setValue('2026-10-23T09:00')
    await tela.findAll('button').find((b) => b.text() === 'Continuar').trigger('click')
    await tela.findAll('.agm__item')[0].trigger('click')
    await flushPromises()
    // O tipo aparece na lista, para o operador ver antes de marcar o que o
    // cliente vai ler.
    expect(tela.text()).toContain('Contrato')
    // ⚠️ O PRIMEIRO clique escolheu o CLIENTE; a lista de OS substitui a de
    // clientes no mesmo `.agm__item`, então é o segundo que marca a OS.
    await tela.findAll('.agm__item')[0].trigger('click')
    await tela.findAll('button').find((b) => b.text() === 'Continuar').trigger('click')
    await flushPromises()
    // ⚠️ `Agendar` é também o rótulo da aba: a ação é a do passo 3, não a
    // primeira ocorrência no DOM.
    await tela.findAll('.botao--primario').find((b) => b.text() === 'Agendar')
      .trigger('click')
    await flushPromises()
    const post = estado.posts.find((p) => p.rota === '/api/agendamentos')
    expect(post.corpo.ordens[0]).toMatchObject({
      numero_os: 16548, placa: 'FZU5D16', tipo_nome: 'Contrato' })
  })

  it('OS sem nome de tipo diz isso na lista, em vez de calar', async () => {
    estado.respostas['/api/agendamento/clientes/998063/os'] = {
      os: [{ numero_os: 16451, tipo: 73, tipo_nome: null, status_str: 'Nova',
             sem_situacao: false, veiculos: [] }],
      ja_agendadas: [],
    }
    const tela = montarModal()
    await flushPromises()
    await tela.findAll('.agm__aba')[1].trigger('click')
    await tela.find('input[type="datetime-local"]').setValue('2026-10-23T09:00')
    await tela.findAll('button').find((b) => b.text() === 'Continuar').trigger('click')
    await tela.findAll('.agm__item')[0].trigger('click')
    await flushPromises()
    // 🔵 21/10: o tipo virou SELO (*"pode ter mais destaque"*), e o rotulo
    // do que nao tem nome acompanhou. Troca deliberada, nao regressao.
    expect(tela.text()).toContain('tipo sem nome no Harmonit')
  })
})

describe('ponta 2 — reenviar confirmação NÃO envia', () => {
  const hoje = new Date()
  const ISO_HOJE = `${hoje.getFullYear()}-${String(hoje.getMonth() + 1).padStart(2, '0')}-${String(hoje.getDate()).padStart(2, '0')}`

  function linha(extra = {}) {
    return {
      id: 1, inicio: `${ISO_HOJE}T09:00:00`, cliente_nome: 'VELASCO',
      cliente_harmonit_id: '998063', conversa_id: 77, tecnico_nome: 'Franck',
      endereco: 'Rua Um', responsavel_cliente: 'Dona Maria',
      orcamento_numero: 1668, estado: 'confirmado',
      ordens: [{ numero_os: 16548, placa: 'FZU5D16', tipo_nome: 'Contrato' }],
      ...extra,
    }
  }

  async function abrirReenvio(lista) {
    estado.respostas['/api/agendamentos'] = { agendamentos: lista }
    const tela = mount(Agendamentos)
    await flushPromises()
    /* 🚨 26/11: O CARTAO ABRE PRIMEIRO. As acoes sairam da celula da tabela e
       passaram a viver no cartao aberto -- antes elas estavam sempre no DOM,
       e era isso que este helper assumia. Uma linha aqui conserta os DEZ
       testes desta ponta, e a intencao de cada um deles nao muda. */
    await tela.find('.agd__cartao-topo').trigger('click')
    await flushPromises()
    await tela.findAll('button').find((b) => b.text() === 'Reenviar confirmação')
      .trigger('click')
    await flushPromises()
    return tela
  }

  it('mostra as duas mensagens e diz, por extenso, que não envia', async () => {
    const tela = await abrirReenvio([linha()])
    expect(tela.text()).toContain('não envia nada')
    const blocos = tela.findAll('.agd__reenvio-pre').map((n) => n.text())
    expect(blocos).toHaveLength(2)
    expect(blocos[0]).toContain('(CONTRATO) | FZU5D16 | VELASCO')
    expect(blocos[0]).not.toContain('ORÇAMENTO')
    expect(blocos[1]).toMatch(/OS \.+ 16548/)
    expect(blocos[1]).toMatch(/ORÇAMENTO \.+ 1668/)
    /* 🚨 NADA FOI ENVIADO AO CLIENTE -- a intencao deste teste desde 21/10,
       e ela nao mudou. O que mudou em 26/11 e que abrir o cartao marca o
       selo "Visto", e ISSO e um POST: entao a medida passou a ser precisa em
       vez de ampla. "Zero pedidos" media o acidente de a tela nao ter nenhum
       outro; o que se guarda e que o reenvio nao manda mensagem. */
    const naoSaoVisto = estado.posts.filter((p) => !p.rota.endsWith('/visto'))
    expect(naoSaoVisto).toHaveLength(0)
    expect(estado.posts.every((p) => p.rota.endsWith('/visto'))).toBe(true)
  })

  it('🚨 junta os IRMÃOS da mesma hora — o cliente recebeu uma mensagem só',
     async () => {
    const tela = await abrirReenvio([
      linha(),
      linha({ id: 2, ordens: [{ numero_os: 16547, placa: 'ABC1D23', tipo_nome: 'Contrato' }] }),
      // Outra hora: fica de fora.
      linha({ id: 3, inicio: `${ISO_HOJE}T14:00:00`,
              ordens: [{ numero_os: 16540, placa: 'XYZ9W87', tipo_nome: 'Contrato' }] }),
      // Cancelado: fica de fora.
      linha({ id: 4, estado: 'cancelado',
              ordens: [{ numero_os: 16539, placa: 'QQQ1Q11', tipo_nome: 'Contrato' }] }),
    ])
    const doCliente = tela.findAll('.agd__reenvio-pre')[0].text()
    expect(doCliente).toContain('FZU5D16, ABC1D23')
    expect(doCliente).not.toContain('XYZ9W87')
    expect(doCliente).not.toContain('QQQ1Q11')
    expect(tela.text()).toContain('2 compromissos entraram numa mensagem só')
  })

  it('⚠️ compromisso aguardando sai com o campo vazio, e a tela diz por quê',
     async () => {
    const tela = await abrirReenvio([
      linha({ estado: 'aguardando', responsavel_cliente: null })])
    expect(tela.text()).toContain('ninguém disse quem acompanha o técnico')
    expect(tela.findAll('.agd__reenvio-pre')[0].text())
      .toMatch(/ACOMPANHA \.+/)
  })

  it('a ação não aparece em cartão cancelado — nem com ele aberto', async () => {
    /* ⚠️ ABRE O CARTAO DE PROPOSITO: so medir a tela fechada passaria por
       acidente agora que as acoes vivem no corpo. O que se guarda e que
       cancelado NAO reenvia, e isso tem de valer com o corpo a vista. */
    estado.respostas['/api/agendamentos'] = {
      agendamentos: [linha({ estado: 'cancelado', motivo_cancelamento: 'cliente pediu' })] }
    const tela = mount(Agendamentos)
    await flushPromises()
    await tela.find('.agd__cartao-topo').trigger('click')
    await flushPromises()
    expect(tela.find('.agd__cartao-corpo').exists()).toBe(true)
    expect(tela.findAll('button').some((b) => b.text() === 'Reenviar confirmação'))
      .toBe(false)
    expect(tela.text()).toContain('cliente pediu')
  })

  it('abrir a conversa deixa o texto no rascunho DELA, e navega', async () => {
    const tela = await abrirReenvio([linha()])
    await tela.findAll('button')
      .find((b) => b.text() === 'Abrir conversa com este texto').trigger('click')
    await flushPromises()
    expect(localStorage.getItem('movizap.rascunho.77'))
      .toContain('(CONTRATO) | FZU5D16 | VELASCO')
    expect(estado.navegou).toContain('/atendimento/77')
  })

  async function tentarAbrirComRascunho() {
    localStorage.setItem('movizap.rascunho.77', 'meia frase do colega')
    const tela = await abrirReenvio([linha()])
    await tela.findAll('button')
      .find((b) => b.text() === 'Abrir conversa com este texto').trigger('click')
    await flushPromises()
    return tela
  }

  it('⚠️ não sobrescreve rascunho do colega sem perguntar', async () => {
    /* 🚨 26/10: era `window.confirm`. A pergunta é "substituir o que o colega
       digitou?", e o `confirm` não mostrava o texto em jogo -- decidia-se às
       cegas sobre o texto de outra pessoa. */
    const tela = await tentarAbrirComRascunho()
    expect(tela.find('.modal').exists()).toBe(true)
    expect(localStorage.getItem('movizap.rascunho.77')).toBe('meia frase do colega')
    expect(estado.navegou).not.toContain('/atendimento/77')
  })

  it('🔵 o modal MOSTRA o texto que seria perdido', async () => {
    const tela = await tentarAbrirComRascunho()
    expect(tela.find('.agd__rascunho').text()).toContain('meia frase do colega')
  })

  it('"Voltar" preserva o rascunho do colega', async () => {
    const tela = await tentarAbrirComRascunho()
    await tela.findAll('.modal button').find((b) => b.text() === 'Voltar')
      .trigger('click')
    expect(localStorage.getItem('movizap.rascunho.77')).toBe('meia frase do colega')
    expect(tela.find('.modal').exists()).toBe(false)
  })

  it('"Substituir e abrir" grava o texto novo e navega', async () => {
    const tela = await tentarAbrirComRascunho()
    await tela.findAll('.modal button')
      .find((b) => b.text() === 'Substituir e abrir').trigger('click')
    await flushPromises()
    expect(localStorage.getItem('movizap.rascunho.77'))
      .toContain('(CONTRATO) | FZU5D16 | VELASCO')
    expect(estado.navegou).toContain('/atendimento/77')
  })
})

describe('ponta 3 — o mês navegável ao lado', () => {
  it('nasce fechado e abre pelo botão Mês', async () => {
    const tela = mount(Agendamentos)
    await flushPromises()
    expect(tela.find('.agd__mes').exists()).toBe(false)
    await tela.findAll('button').find((b) => b.text().includes('Mês')).trigger('click')
    expect(tela.find('.agd__mes').exists()).toBe(true)
  })

  it('o mês tem os dias do mês e nenhum a mais', async () => {
    const tela = mount(Agendamentos)
    await flushPromises()
    await tela.findAll('button').find((b) => b.text().includes('Mês')).trigger('click')
    const agora = new Date()
    const quantos = new Date(agora.getFullYear(), agora.getMonth() + 1, 0).getDate()
    expect(tela.findAll('.cal__dia')).toHaveLength(quantos)
  })

  it('🚨 o carrossel continua sendo o que manda: escolher um dia move a âncora',
     async () => {
    const tela = mount(Agendamentos)
    await flushPromises()
    await tela.findAll('button').find((b) => b.text().includes('Mês')).trigger('click')
    const dia = tela.findAll('.cal__dia')[0]
    await dia.trigger('click')
    await flushPromises()
    // Fecha ao escolher, e o carrossel segue com os seus 7 dias.
    expect(tela.find('.agd__mes').exists()).toBe(false)
    expect(tela.findAll('.agd__dia')).toHaveLength(7)
    expect(tela.find('.agd__dia--ativo').exists()).toBe(true)
  })

  it('e diz onde estão as marcas de serviço, para o mês vazio não mentir',
     async () => {
    const tela = mount(Agendamentos)
    await flushPromises()
    await tela.findAll('button').find((b) => b.text().includes('Mês')).trigger('click')
    expect(tela.text()).toContain('As marcas de serviço ficam')
  })
})


/* ==========================================================================
   AS CINCO FRENTES DE 21/10, TARDE — depois do teste dele no navegador.
   --------------------------------------------------------------------------
   F1 (barreira do tecnico) vive na suite do FPSL: e regra de backend.
   Aqui ficam as quatro de tela.
   ========================================================================== */

describe('F3 — a trava do modal', () => {
  /* 🔵 21/10: *"se clicar fora dele no movizap ele aparece aviso de 'cancelar'
     ou 'continuar'"*.

     🚨 26/10 — SAIU O `window.confirm`. Ele só tem OK/Cancelar, e o texto
     antigo precisava EXPLICAR a inversão ("OK cancela o agendamento. Cancelar
     continua aqui"): a tela pedindo desculpa pela ferramenta. Agora a pergunta
     mora dentro da caixa e cada botão diz o que faz. Estes testes passaram a
     medir a PERGUNTA na tela, não a chamada ao navegador. */

  async function clicarNoFundo(tela) {
    /* ⚠️ `mousedown` ANTES do `click`: a trava só vale para quem apertou E
       soltou no fundo -- ver o teste da seleção arrastada, abaixo. */
    await tela.find('.agm__fundo').trigger('mousedown')
    await tela.find('.agm__fundo').trigger('click')
  }

  function botao(tela, texto) {
    return tela.findAll('.agm__pergunta button').find((b) => b.text() === texto)
  }

  it('🚨 clicar fora NÃO fecha: pergunta primeiro', async () => {
    const tela = montarModal()
    await flushPromises()
    await clicarNoFundo(tela)
    expect(tela.find('.agm__pergunta').exists()).toBe(true)
    // A pergunta está na tela: o modal fica, e o trabalho não se perde.
    expect(tela.emitted('fechar')).toBeFalsy()
  })

  it('🔵 os botões TÊM NOME — era o que o `confirm` não permitia', async () => {
    const tela = montarModal()
    await flushPromises()
    await clicarNoFundo(tela)
    expect(botao(tela, 'Cancelar o agendamento')).toBeTruthy()
    expect(botao(tela, 'Continuar')).toBeTruthy()
    // E a pergunta diz O QUE SE PERDE, não só que algo se perde.
    expect(tela.find('.agm__pergunta').text()).toContain('orçamento em digitação')
  })

  it('confirmando, fecha', async () => {
    const tela = montarModal()
    await flushPromises()
    await clicarNoFundo(tela)
    await botao(tela, 'Cancelar o agendamento').trigger('click')
    expect(tela.emitted('fechar')).toBeTruthy()
  })

  it('"Continuar" volta ao modal e NÃO fecha', async () => {
    const tela = montarModal()
    await flushPromises()
    await clicarNoFundo(tela)
    await botao(tela, 'Continuar').trigger('click')
    expect(tela.find('.agm__pergunta').exists()).toBe(false)
    expect(tela.emitted('fechar')).toBeFalsy()
  })

  it('o X também pergunta — é o mesmo caminho de saída', async () => {
    const tela = montarModal()
    await flushPromises()
    await tela.find('[aria-label="Fechar"]').trigger('click')
    expect(tela.find('.agm__pergunta').exists()).toBe(true)
    expect(tela.emitted('fechar')).toBeFalsy()
  })

  it('🚨 arrastar seleção de texto e soltar fora NÃO pergunta', async () => {
    /* Quem seleciona texto num campo e solta o mouse além da borda dispara
       `click` no fundo. Sem conferir onde o botão DESCEU, isso pediria para
       cancelar o agendamento no meio de uma digitação. Mesmo cuidado do
       `ModalEdicao.vue`. */
    const tela = montarModal()
    await flushPromises()
    await tela.find('.agm').trigger('mousedown')   // desceu DENTRO da caixa
    await tela.find('.agm__fundo').trigger('click')
    expect(tela.find('.agm__pergunta').exists()).toBe(false)
    expect(tela.emitted('fechar')).toBeFalsy()
  })

  it('Esc fecha a pergunta antes de falar do modal', async () => {
    const tela = montarModal()
    await flushPromises()
    await clicarNoFundo(tela)
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await tela.vm.$nextTick()
    expect(tela.find('.agm__pergunta').exists()).toBe(false)
    expect(tela.emitted('fechar')).toBeFalsy()
  })
})

describe('F3 — o calendário sempre aberto', () => {
  async function naAbaAgendar() {
    const tela = montarModal()
    await flushPromises()
    await tela.findAll('.agm__aba')[1].trigger('click')
    return tela
  }

  it('🚨 nasce aberto, sem clique nenhum', async () => {
    const tela = await naAbaAgendar()
    expect(tela.find('.agm__cal').exists()).toBe(true)
    expect(tela.findAll('.cal__dia').length).toBeGreaterThan(27)
    expect(tela.findAll('.agm__hora').length).toBeGreaterThan(10)
  })

  it('o passo é de 30 min, das 7h às 19h', async () => {
    const tela = await naAbaAgendar()
    const horas = tela.findAll('.agm__hora').map((n) => n.text())
    expect(horas[0]).toBe('07:00')
    expect(horas[1]).toBe('07:30')
    expect(horas[horas.length - 1]).toBe('19:00')
    expect(horas).toHaveLength(25)
  })

  it('escolher dia e hora monta o `quando`, e um não apaga o outro', async () => {
    const tela = await naAbaAgendar()
    await tela.findAll('.cal__dia')[9].trigger('click')   // dia 10
    await tela.findAll('.agm__hora')[4].trigger('click')      // 09:00
    const campo = tela.find('input[type="datetime-local"]')
    expect(campo.element.value).toMatch(/-10T09:00$/)
    // Troca o dia: a hora tem de ficar.
    await tela.findAll('.cal__dia')[14].trigger('click')  // dia 15
    expect(tela.find('input[type="datetime-local"]').element.value)
      .toMatch(/-15T09:00$/)
  })

  it('o campo digitado continua existindo, para fora do expediente', async () => {
    const tela = await naAbaAgendar()
    await tela.find('input[type="datetime-local"]').setValue('2026-10-23T05:15')
    const continuar = tela.findAll('button').find((b) => b.text() === 'Continuar')
    expect(continuar.attributes('disabled')).toBeUndefined()
  })
})

describe('F4 — o endereço em campos, e o CEP', () => {
  const OS_COM_ENDERECO = {
    numero_os: 16991,
    endereco: { cep: '19013180', endereco: 'Rua Domingos de Moraes',
                numero: 'S/N', bairro: 'Jardim Bela Daria',
                cidade: 'Presidente Prudente', uf: 'SP', complemento: null },
    tem_endereco: true,
  }

  async function noPasso3(resposta = OS_COM_ENDERECO) {
    estado.respostas['/api/agendamento/os/16548/endereco'] = resposta
    const tela = montarModal()
    await flushPromises()
    await tela.findAll('.agm__aba')[1].trigger('click')
    await tela.find('input[type="datetime-local"]').setValue('2026-10-23T09:00')
    await tela.findAll('button').find((b) => b.text() === 'Continuar').trigger('click')
    await tela.findAll('.agm__item')[0].trigger('click')   // cliente
    await flushPromises()
    await tela.findAll('.agm__item')[0].trigger('click')   // OS 16548
    await tela.findAll('button').find((b) => b.text() === 'Continuar').trigger('click')
    await flushPromises()
    return tela
  }

  it('são sete campos, com os nomes do Harmonit', async () => {
    const tela = await noPasso3()
    // O seletor precisa ser o PRIMEIRO span de cada label: o do CEP tem um
    // segundo span, que embrulha o campo e o botao Buscar.
    const rotulos = tela.findAll('.agm__endereco .agm__campo > span:first-child')
      .map((n) => n.text().split(' ')[0])
    expect(rotulos).toEqual(['CEP', 'Rua', 'Número', 'Bairro', 'Cidade', 'UF',
                             'Complemento'])
  })

  it('🚨 pré-preenche com o endereço da PRÓPRIA OS', async () => {
    const tela = await noPasso3()
    const valores = tela.findAll('.agm__endereco input').map((n) => n.element.value)
    expect(valores).toContain('19013180')
    expect(valores).toContain('Rua Domingos de Moraes')
    expect(valores).toContain('Presidente Prudente')
  })

  it('OS sem endereço avisa que o que for digitado vai gravado nela', async () => {
    const tela = await noPasso3({ numero_os: 16991, endereco: {}, tem_endereco: false })
    expect(tela.text()).toContain('não tem endereço')
  })

  it('o CEP preenche rua, bairro, cidade e UF — e nunca o número', async () => {
    estado.respostas['/api/cep/19013180'] = {
      achado: true, cep: '19013180', logradouro: 'Rua Domingos de Moraes',
      bairro: 'Jardim Bela Daria', cidade: 'Presidente Prudente', uf: 'SP' }
    const tela = await noPasso3({ numero_os: 1, endereco: {}, tem_endereco: false })
    const campos = tela.findAll('.agm__endereco input')
    await campos[0].setValue('19013180')
    await tela.findAll('button').find((b) => b.text() === 'Buscar').trigger('click')
    await flushPromises()
    const valores = tela.findAll('.agm__endereco input').map((n) => n.element.value)
    expect(valores[1]).toBe('Rua Domingos de Moraes')
    expect(valores[3]).toBe('Jardim Bela Daria')
    expect(valores[5]).toBe('SP')
    // 🚨 O número é do operador: o CEP não sabe.
    expect(valores[2]).toBe('')
  })

  it('🚨 CEP que não existe e CEP que não deu para consultar são DIFERENTES',
     async () => {
    estado.respostas['/api/cep/19013180'] = { achado: false, cep: '19013180' }
    const tela = await noPasso3({ numero_os: 1, endereco: {}, tem_endereco: false })
    await tela.findAll('.agm__endereco input')[0].setValue('19013180')
    await tela.findAll('button').find((b) => b.text() === 'Buscar').trigger('click')
    await flushPromises()
    expect(tela.text()).toContain('não existe na base dos Correios')
    expect(tela.text()).not.toContain('não quer dizer que')
  })

  it('CEP curto nem sai da tela', async () => {
    const tela = await noPasso3({ numero_os: 1, endereco: {}, tem_endereco: false })
    await tela.findAll('.agm__endereco input')[0].setValue('190')
    await tela.findAll('button').find((b) => b.text() === 'Buscar').trigger('click')
    await flushPromises()
    expect(tela.text()).toContain('8 dígitos')
    expect(estado.pedidos.filter((p) => p.includes('/api/cep/'))).toHaveLength(0)
  })

  it('sem rua, avisa que a OS do Harmonit não muda', async () => {
    const tela = await noPasso3({ numero_os: 1, endereco: {}, tem_endereco: false })
    expect(tela.text()).toContain('não vai para a OS do Harmonit')
  })

  it('manda os campos no POST, e a linha montada como endereço', async () => {
    const tela = await noPasso3()
    await tela.findAll('.agm__endereco input')[2].setValue('26')
    await tela.findAll('.botao--primario').find((b) => b.text() === 'Agendar')
      .trigger('click')
    await flushPromises()
    const post = estado.posts.find((p) => p.rota === '/api/agendamentos')
    expect(post.corpo.endereco_campos).toMatchObject({
      cep: '19013180', logradouro: 'Rua Domingos de Moraes', numero: '26',
      cidade: 'Presidente Prudente', uf: 'SP' })
    // A linha é o que o cliente lê, e sai montada dos campos.
    expect(post.corpo.endereco)
      .toBe('Rua Domingos de Moraes, 26 · Jardim Bela Daria · '
            + 'Presidente Prudente - SP · CEP 19013180')
  })
})

describe('F5 — enviar ao cliente, e abrir na conversa do técnico', () => {
  const UM = {
    id: 1, cliente_nome: 'VELASCO', inicio: '2026-10-23T09:00:00-03:00',
    endereco: 'Rua Um, 100', tecnico_nome: 'Franck', orcamento_numero: 1668,
    responsavel_cliente: 'Dona Maria', conversa_id: 777,
    ordens: [{ numero_os: 16548, placa: 'FZU5D16', tipo_nome: 'Contrato' }],
  }

  async function confirmar(lista = [UM]) {
    estado.respostas['/api/agendamento/aguardando'] = { agendamentos: lista }
    for (const a of lista) estado.respostas[`/api/agendamentos/${a.id}/confirmar`] = a
    const tela = montarModal({ relacao: 'cliente', clienteHarmonitId: '998063' })
    await flushPromises()
    for (const item of tela.findAll('.agm__item')) await item.trigger('click')
    await tela.find('.agm__campo input').setValue('Dona Maria')
    await tela.findAll('button').find((b) => b.text().includes('Confirmar e escrever'))
      .trigger('click')
    await flushPromises()
    return tela
  }

  it('os dois botões são os que ele pediu', async () => {
    const tela = await confirmar()
    const textos = tela.findAll('button').map((b) => b.text())
    expect(textos).toContain('Enviar ao cliente')
    expect(textos).toContain('Abrir na conversa do técnico')
  })

  it('🚨 envia o do cliente e o MODAL PERSISTE', async () => {
    const tela = await confirmar()
    await tela.findAll('button').find((b) => b.text() === 'Enviar ao cliente')
      .trigger('click')
    await flushPromises()
    expect(estado.posts.map((p) => p.rota)).toContain('/api/conversas/1/responder')
    // Como o orçamento faz: não fecha, porque o segundo passo é opcional.
    expect(tela.emitted('fechar')).toBeFalsy()
    expect(tela.text()).toContain('Enviado')
    expect(tela.text()).toContain('O do técnico é opcional')
  })

  it('o texto editado no modal é o que vai enviado', async () => {
    const tela = await confirmar()
    await tela.findAll('.agm__texto')[0].setValue('texto que eu reescrevi')
    await tela.findAll('button').find((b) => b.text() === 'Enviar ao cliente')
      .trigger('click')
    await flushPromises()
    const post = estado.posts.find((p) => p.rota === '/api/conversas/1/responder')
    expect(post.corpo.texto).toBe('texto que eu reescrevi')
  })

  it('envio falho diz o motivo e deixa tentar de novo', async () => {
    const tela = await confirmar()
    estado.erroNoPost = '/api/conversas/1/responder'
    await tela.findAll('button').find((b) => b.text() === 'Enviar ao cliente')
      .trigger('click')
    await flushPromises()
    expect(tela.text()).toContain('o WhatsApp recusou')
    expect(tela.findAll('button').some((b) => b.text() === 'Enviar ao cliente'))
      .toBe(true)
    estado.erroNoPost = ''
  })

  it('🚨 o do técnico ABRE a conversa dele e semeia o compositor — não envia',
     async () => {
    const tela = await confirmar()
    await tela.findAll('button')
      .find((b) => b.text() === 'Abrir na conversa do técnico').trigger('click')
    await flushPromises()
    expect(localStorage.getItem('movizap.rascunho.777')).toMatch(/OS \.+ 16548/)
    expect(estado.navegou).toContain('/atendimento/777')
    // Nenhum envio na conversa do técnico: a rota exige estar nela.
    expect(estado.posts.map((p) => p.rota))
      .not.toContain('/api/conversas/777/responder')
  })

  it('compromisso sem conversa de origem não oferece o botão ativo', async () => {
    const tela = await confirmar([{ ...UM, conversa_id: null }])
    const botao = tela.findAll('button')
      .find((b) => b.text() === 'Abrir na conversa do técnico')
    expect(botao.attributes('disabled')).toBeDefined()
    expect(tela.text()).toContain('não guarda a conversa de origem')
  })
})


/* ==========================================================================
   26/10 — OS DIALOGOS DO NAVEGADOR, varridos por LISTA (M11)
   --------------------------------------------------------------------------
   🚨 ESTE BLOCO EXISTE POR UM ERRO MEU. O `window.confirm` do rascunho vivia
   em DOIS lugares -- a `ATD_7.1` e o `ModalAgendar` --, porque o mecanismo do
   rascunho por conversa (Bloco 7) e usado pelas duas telas. Consertei um,
   `grep`-ei o arquivo que estava olhando, e escrevi no controle da sprint que
   os dialogos tinham saido. A auditoria final e que achou o gemeo.

   A licao nao e "faltou atencao": e que varredura por arquivo prova coisa
   sobre arquivo. A lista abaixo e NOMINAL, e e ela que tem de crescer quando
   nascer tela nova.
   ========================================================================== */
import { readFileSync as _ler } from 'node:fs'
import { URL as _Url, fileURLToPath as _paraCaminho } from 'node:url'

describe('nenhum dialogo do navegador nas telas de agendamento', () => {
  /* ⚠️ Lista nominal: as tres pecas do agendamento. Tela nova entra AQUI. */
  const PECAS = [
    './componentes/ModalAgendar.vue',
    './telas/Agendamentos.vue',
    './componentes/CalendarioMes.vue',
    './componentes/ModalKm.vue',
  ]

  it.each(PECAS)('%s nao usa confirm, prompt nem alert', (rel) => {
    const fonte = _ler(_paraCaminho(new _Url(rel, import.meta.url)), 'utf8')
    /* Mede a CHAMADA, nao a mencao: os comentarios citam `window.confirm`
       para explicar por que ele saiu. */
    expect(fonte).not.toMatch(/window\.confirm\s*\(/)
    expect(fonte).not.toMatch(/window\.prompt\s*\(/)
    expect(fonte).not.toMatch(/window\.alert\s*\(/)
  })
})

/* ⚠️ NAO HA TESTE DE EXERCICIO do gemeo aqui, e e escolha: `UM` e as fixtures
   vivem dentro do `describe` de cima, e o bloco teria de ser movido para
   dentro dele. O que impede o defeito voltar e a varredura nominal acima; o
   comportamento "mostra o texto que seria perdido" esta provado nos 4 testes
   do gemeo da `ATD_7.1`, que e o mesmo caminho de codigo. */
