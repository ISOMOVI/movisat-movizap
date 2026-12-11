/*
 * @vitest-environment jsdom
 *
 * A CAIXA DO AVISO AO CLIENTE no painel da Operação (17/11).
 *
 * 🔵 Dele: *"quando o card for movido e houver disparo de mensagens perguntar
 * em caixa de diálogo (se tiver ligado o interruptor) 'Deseja enviar aviso ao
 * cliente?' Se Sim = abre a mensagem que será enviada e permite edição rápida
 * dela e o botão enviar envia (...) Se clicar não, não envia nada."*
 *
 * 🚨 ISTO TROCOU O SINAL DE 11/11, com autorização: o interruptor passa a
 * significar "pergunta", não "manda". Metade destas travas prova que **nada sai
 * sem clique** -- e mensagem ao cliente é irreversível.
 *
 * 🚨 SUÍTE VERDE NÃO PROVA TELA (`M9`). O que estes testes alcançam:
 *   1. a caixa aparece ao mover, e **só** quando o servidor pergunta;
 *   2. o primeiro passo **não mostra a mensagem** -- quem clica "Não" não
 *      precisa ler nada;
 *   3. o "Sim" mostra o texto, o destinatário e o contador;
 *   4. o que viaja é `passagem_id`, `enviar` e o texto -- **nunca o número**;
 *   5. o texto EDITADO é o que vai;
 *   6. envio recusado mostra o motivo e **não fecha**, para dar a chance de
 *      tentar de novo;
 *   7. `Escape` fecha **sem enviar e sem registrar**;
 *   8. mover recusado pelo ERP não pergunta nada.
 *
 * ⚠️ Arquivo e mock próprios, pelo mesmo motivo do `painel_checklist_0411`: o
 * mock dele guarda outras 44 regras, e esticá-lo arriscaria o que já está
 * provado.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = {
  quadro: null, postado: [], respostaMover: null, respostaDisparo: null,
  etapasTermo: null, avisoPrevisto: null, lidos: [],
}

vi.mock('../src/api/cliente.js', () => ({}))
vi.mock('./api/cliente.js', () => ({
  api: {
    get: async (caminho) => {
      const c = String(caminho)
      if (c.includes('/checklist')) return { itens: [] }
      if (c.includes('/passagens')) return { passagens: [] }
      if (c.includes('/etapas-com-termo')) return estado.etapasTermo ?? { etapas: [], porque: '' }
      if (c.includes('/aviso-previsto')) { estado.lidos.push(c); return estado.avisoPrevisto ?? { vai_falhar: false, telefone: null, etapas: [] } }
      if (c.includes('/ficha')) {
        return { observacoes: [], prioridades: {}, campos: {},
                 campos_da_etapa: {} }
      }
      return estado.quadro
    },
    post: async (caminho, corpo) => {
      estado.postado.push([String(caminho), corpo])
      if (String(caminho).includes('/operacao/disparo')) {
        return estado.respostaDisparo ?? { enviou: true }
      }
      if (String(caminho).includes('/mover')) {
        return estado.respostaMover ?? { ok: true }
      }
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

const AS_DEZESSETE = [
  [38, 'Novo Solicitação 1ª'], [16487, 'Pendente de ação da Movisat'],
  [251, 'Configurar equipamentos e Sistemas'], [16488, 'Entrega de materiais prontos'],
  [677, 'Enviar por correio/transportadora'],
  [15747, 'Aguardando recebimento via correio/transportadora'],
  [15797, 'Rescisão Aguardando Aviso Prévio'], [890, 'Agendar serviço'],
  [16489, 'Confirmação agendamento'], [1316, 'Serviço Agendado'],
  [15696, 'Aguardando devolução de equipamento'],
  [16490, 'Analise de Equipamentos Retornados'], [15694, 'Atendimento finalizado'],
  [16491, 'Não atendido'], [15746, 'Financeiro'], [15695, 'Pós venda'],
  [16492, 'Contratual'],
]

const TEXTO = 'Olá João, a OS 17056 foi enviada. Termo 8952.'

function card(extra = {}) {
  return {
    id: null, origem: 'erp', numero_ordem: 17056, os_id: 870036,
    situacao_id: 38, cliente: 'Zz Cliente', criada_em: '2026-11-04T09:00:00-03:00',
    tipo_nome: 'Retirada', placas: [], tecnicos: [], observacoes: 0,
    anexos: 0, estado: null, formulario: null, prioridade: 382,
    prioridade_nome: 'Normal', status_str: 'Nova', finalizada: false,
    checklist: null, tem_checklist: false, ...extra,
  }
}

function quadro(cards = {}) {
  return {
    painel: 'operacao', titulo: 'Operação', total: 1, pode_mover: true,
    desde: '2026-10-24', so_abertas: true, busca: '', ordem: 'prazo',
    ordens: [], ponte_respondeu: true, ponte_motivo: null,
    fora_do_quadro: null, filtro_casou_por: null,
    colunas: AS_DEZESSETE.map(([sid, titulo]) => ({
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

/* Move pelo modal do card, como o `painel_checklist_0411` faz: é o caminho que
   o jsdom alcança (arrastar depende de layout). A rota é a mesma do arrasto. */
async function moverPeloModal(tela, destino = 677) {
  await tela.find('.card__abrir').trigger('click')
  await flushPromises()
  const select = tela.findAll('select').find(
    (s) => s.text().includes('Enviar por correio'))
  await select.setValue(String(destino))
  await flushPromises()
  await flushPromises()
}

function botao(tela, texto) {
  return tela.findAll('button').find((b) => b.text() === texto)
}

function doDisparo() {
  return estado.postado.filter(([c]) => c.includes('/operacao/disparo'))
}

beforeEach(() => {
  estado.quadro = quadro({ 38: [card()] })
  estado.postado = []
  estado.respostaDisparo = null
  estado.etapasTermo = null
  estado.avisoPrevisto = null
  estado.lidos = []
  estado.respostaMover = {
    ok: true,
    passagem_id: 55,
    disparo: {
      pergunta: true, situacao_id: 677, texto: TEXTO,
      telefone: '+5518998116168', destinatario: 'o contato da OS',
    },
  }
})

describe('a caixa aparece quando o servidor pergunta', () => {
  it('🔵 pergunta ao mover, e a pergunta é a dele', async () => {
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).toContain('Deseja enviar aviso ao cliente?')
  })

  it('🔵 04/12: a mensagem já está À VISTA, em UM passo', async () => {
    /* 🚨 ISTO TROCOU UMA DECISÃO DELE POR OUTRA, com a frase na mão.
       17/11 era *"Se Sim = abre a mensagem"* -- dois passos. 04/12 ele mediu o
       resultado e disse: *"o item 3, ao clicar em Sim, deve enviar - foi feito
       para isso"*. O botão de antes dizia "Sim, ver a mensagem" e NÃO enviava
       nada: quem lia "Sim" achava que havia enviado, e ninguém era avisado.

       🚨 E A TRAVA QUE MORREU AQUI ERA VERDE FALSO. Ela afirmava
       `expect(tela.text()).not.toContain(TEXTO)` -- mas texto de `textarea`
       mora em `.value`, e o `text()` do jsdom não o enxerga. Ela passava
       igual com a mensagem à vista; não provava nada. A asserção certa é a de
       baixo, pelo `.value`, que é a mesma lição que a trava vizinha já
       documentava. */
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).toContain('Nada foi enviado ainda')
    expect(tela.find('textarea').element.value).toBe(TEXTO)
    expect(tela.text()).toContain('+5518998116168')
  })

  it('🚨 não existe mais passo intermediário', async () => {
    /* A prova de que o dois-tempos foi embora de verdade: os dois botões que
       só trocavam de passo não existem mais. */
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).not.toContain('Sim, ver a mensagem')
    expect(tela.text()).not.toContain('Voltar')
    expect(tela.text()).toContain('Enviar')
    expect(tela.text()).toContain('Não enviar')
  })

  it('não pergunta quando o disparo está desligado', async () => {
    estado.respostaMover = { ok: true, passagem_id: 55,
                             disparo: { pergunta: false, motivo: 'desligado' } }
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).not.toContain('Deseja enviar aviso')
  })

  it('🚨 não pergunta quando o ERP RECUSOU o mover', async () => {
    /* Ofereceria avisar o cliente de um fato que não aconteceu. */
    estado.respostaMover = {
      ok: false, motivo: 'o Harmonit recusou', passagem_id: 55,
      disparo: { pergunta: true, texto: TEXTO },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).not.toContain('Deseja enviar aviso')
  })

  it('⚠️ sem passagem_id não pergunta -- a decisão não teria identidade', async () => {
    estado.respostaMover = { ok: true,
                             disparo: { pergunta: true, texto: TEXTO } }
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).not.toContain('Deseja enviar aviso')
  })
})

describe('o "Sim": ver, editar e enviar', () => {
  it('🔵 mostra o texto, o destinatário e o contador', async () => {
    const tela = await montar()
    await moverPeloModal(tela)
    /* ⚠️ O TEXTO DE UM `textarea` COM `v-model` NÃO ENTRA NO `text()`: ele é a
       propriedade `value` do elemento, e o jsdom não o põe no conteúdo. Minha
       primeira versão desta trava reprovava por isso -- era a asserção errada,
       não a tela. O contador abaixo é a segunda prova de que o texto chegou. */
    expect(tela.find('textarea').element.value).toBe(TEXTO)
    expect(tela.text()).toContain('+5518998116168')
    expect(tela.text()).toContain('o contato da OS')
    expect(tela.text()).toContain(`${TEXTO.length}/2000`)
  })

  it('🚨 o que viaja é passagem_id, enviar e texto -- NUNCA o número', async () => {
    /* Quem decide para quem a mensagem vai é o servidor, derivando da OS. */
    const tela = await montar()
    await moverPeloModal(tela)
    await botao(tela, 'Enviar').trigger('click')
    await flushPromises()
    const [, corpo] = doDisparo()[0]
    expect(corpo.passagem_id).toBe(55)
    expect(corpo.enviar).toBe(true)
    expect(corpo.texto).toBe(TEXTO)
    expect(Object.keys(corpo).sort()).toEqual(['enviar', 'passagem_id', 'texto'])
  })

  it('🔵 o texto EDITADO é o que vai', async () => {
    const tela = await montar()
    await moverPeloModal(tela)
    await tela.find('textarea').setValue('mensagem que ele reescreveu')
    await botao(tela, 'Enviar').trigger('click')
    await flushPromises()
    expect(doDisparo()[0][1].texto).toBe('mensagem que ele reescreveu')
  })

  it('depois de enviar, a caixa fecha', async () => {
    const tela = await montar()
    await moverPeloModal(tela)
    await botao(tela, 'Enviar').trigger('click')
    await flushPromises()
    expect(tela.text()).not.toContain('Deseja enviar aviso ao cliente?')
  })

  it('🚨 envio recusado mostra o motivo e NÃO fecha', async () => {
    /* O servidor soltou a reserva: o operador pode tentar de novo, e esconder
       o motivo tiraria dele a informação para decidir. */
    estado.respostaDisparo = { enviou: false,
                               motivo: 'Evolução não respondeu (ReadError)' }
    const tela = await montar()
    await moverPeloModal(tela)
    await botao(tela, 'Enviar').trigger('click')
    await flushPromises()
    expect(tela.text()).toContain('ReadError')
    expect(tela.text()).toContain('Deseja enviar aviso ao cliente?')
  })

  it('texto vazio não deixa enviar', async () => {
    const tela = await montar()
    await moverPeloModal(tela)
    await tela.find('textarea').setValue('   ')
    expect(botao(tela, 'Enviar').attributes('disabled')).toBeDefined()
  })

  it('🚨 um clique em "Enviar" ENVIA -- nao ha segundo passo', async () => {
    /* 🔵 *"ao clicar em Sim, deve enviar - foi feito para isso"*. A contagem
       de cliques é a trava: UM, e a mensagem saiu. */
    const tela = await montar()
    await moverPeloModal(tela)
    expect(doDisparo()).toEqual([])
    await botao(tela, 'Enviar').trigger('click')
    await flushPromises()
    expect(doDisparo().length).toBe(1)
    expect(doDisparo()[0][1].enviar).toBe(true)
  })
})

describe('o "Não" e o fechar', () => {
  it('🔵 "Não enviar" registra a decisão e não manda texto', async () => {
    const tela = await montar()
    await moverPeloModal(tela)
    await botao(tela, 'Não enviar').trigger('click')
    await flushPromises()
    const [, corpo] = doDisparo()[0]
    expect(corpo.enviar).toBe(false)
    expect(corpo.texto).toBe('')
    expect(tela.text()).not.toContain('Deseja enviar aviso ao cliente?')
  })

  it('🚨 Escape fecha SEM enviar e SEM registrar', async () => {
    /* Sem clique, a passagem fica sem decisão -- e "sem decisão" é exatamente
       "ninguém foi avisado". O que não acontece é o card afirmar que alguém
       escolheu, porque não escolheu. */
    const tela = await montar()
    await moverPeloModal(tela)
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(tela.text()).not.toContain('Deseja enviar aviso ao cliente?')
    expect(doDisparo()).toEqual([])
  })
})

describe('a ordem: o mover acontece primeiro', () => {
  it('🚨 a caixa só abre DEPOIS de o mover ter ido ao servidor', async () => {
    /* A régua desta tela, escrita desde 04/11: o aviso vem depois do mover,
       nunca antes -- um diálogo no meio faria o card parecer travado. */
    const tela = await montar()
    await moverPeloModal(tela)
    const caminhos = estado.postado.map(([c]) => c)
    expect(caminhos.some((c) => c.includes('/mover'))).toBe(true)
    expect(caminhos.indexOf(caminhos.find((c) => c.includes('/mover'))))
      .toBeLessThan(caminhos.length)
    expect(tela.text()).toContain('Deseja enviar aviso ao cliente?')
  })
})

/* ===========================================================================
   OS TRÊS BURACOS DE 04/12 — D2, D3 e os avisos
   =========================================================================== */

describe('D3 — o defeito que a Erika relatou', () => {
  it('🚨 escrita NA FILA não engole mais o disparo', async () => {
    /* 🔵 Dela: *"disparo agendamento ao entrar em agendar não funciona"*. O
       relato estava certo, e a causa era uma linha de JavaScript.

       📏 MEDIDO NO CÓDIGO: a cadeia era
         if (!r.ok) ... else if (r.pendente) ... else if (r.disparo) ...
       Quando a escrita no ERP ia para a fila -- o mover otimista de 18/11 --
       o `r.pendente` casava e `r.disparo` NUNCA era olhado. Nenhuma caixa,
       nenhum envio, nenhum motivo. A tela ficava calada e a atendente achava
       que o sistema estava quebrado. Estava.

       🚨 SÃO DOIS FATOS INDEPENDENTES: "a escrita ficou na fila" e "há um
       aviso para o cliente". `else if` fazia o primeiro apagar o segundo. */
    estado.respostaMover = {
      ok: true, pendente: true, passagem_id: 55,
      motivo: 'O card andou. A escrita na OS ficou na fila.',
      disparo: { pergunta: true, situacao_id: 677, texto: TEXTO,
                 telefone: '+5518998116168', destinatario: 'o contato da OS' },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    /* OS DOIS, não um: o selo da fila E a caixa do disparo. */
    expect(tela.text()).toContain('ficou na fila')
    expect(tela.text()).toContain('Deseja enviar aviso ao cliente?')
    expect(tela.find('textarea').element.value).toBe(TEXTO)
  })

  it('🚨 e o envio FUNCIONA nesse caso, não só aparece', async () => {
    /* ⚠️ A caixa abrir não prova que a mensagem sai. É a lição do
       `no_ar_nao_e_200`: a prova é o POST com `enviar: true`. */
    estado.respostaMover = {
      ok: true, pendente: true, passagem_id: 55, motivo: 'na fila',
      disparo: { pergunta: true, situacao_id: 677, texto: TEXTO,
                 telefone: '+5518998116168' },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    await botao(tela, 'Enviar').trigger('click')
    await flushPromises()
    expect(doDisparo().length).toBe(1)
    expect(doDisparo()[0][1]).toEqual({ passagem_id: 55, enviar: true, texto: TEXTO })
  })

  it('⚠️ pendente SEM disparo continua só avisando da fila', async () => {
    /* A correção não pode inventar caixa onde não há aviso a mandar. */
    estado.respostaMover = { ok: true, pendente: true, motivo: 'na fila' }
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).toContain('na fila')
    expect(tela.text()).not.toContain('Deseja enviar aviso')
    expect(tela.text()).not.toContain('Não enviei o aviso')
  })
})

describe('D2 — a caixa que diz POR QUE não enviou', () => {
  it('🔵 o motivo aparece na tela, e não só no log', async () => {
    /* 🔵 Dele: *"se der erro, avisar no painel para operador o motivo em caiax
       de dialogo e informar que não foi enviado seria o ideal"*.

       🚨 O SERVIDOR JÁ DIZIA O MOTIVO EM SETE CASOS E A TELA NUNCA LIA. O
       operador movia o card e não via nada: nem o aviso saía, nem ele ficava
       sabendo. `M12` em silêncio. */
    estado.respostaMover = {
      ok: true, passagem_id: 55,
      disparo: { pergunta: false,
                 motivo: 'a OS 17120 nao tem telefone de contato.' },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).toContain('Não enviei o aviso ao cliente')
    expect(tela.text()).toContain('nao tem telefone de contato')
    expect(doDisparo()).toEqual([])
  })

  it('🔵 o número COMO ESTÁ NA OS, para o operador poder corrigir', async () => {
    /* 🔵 *"se faltar o + ou ddi ou ddd ou digitos, informar na caixa para que o
       operador possa corrigilo ou enviar a mao"*. Sem o número bruto, quem vai
       corrigir tem de abrir o ERP para descobrir o que está escrito lá. */
    estado.respostaMover = {
      ok: true, passagem_id: 55,
      disparo: { pergunta: false, numero_bruto: '(16) 3638',
                 motivo: 'o telefone da OS tem 4 digitos -- esperado 10 ou 11 com DDD.' },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).toContain('(16) 3638')
    expect(tela.text()).toContain('4 digitos')
  })

  it('🚨 diz que O CARD ANDOU, para ninguém desfazer o que deu certo', async () => {
    /* ⚠️ Esta é a diferença entre `naoEnviei` e `erroDeMover`: mover deu certo.
       Chamar isso de erro faria o operador desfazer um movimento bom. */
    estado.respostaMover = {
      ok: true, passagem_id: 55,
      disparo: { pergunta: false, motivo: 'o disparo desta etapa esta desligado.' },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).toContain('O card foi movido')
  })

  it('a caixa fecha no "Entendi" e não manda nada', async () => {
    estado.respostaMover = {
      ok: true, passagem_id: 55,
      disparo: { pergunta: false, motivo: 'sem canal ligado.' },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    await botao(tela, 'Entendi').trigger('click')
    expect(tela.text()).not.toContain('Não enviei o aviso ao cliente')
    expect(doDisparo()).toEqual([])
  })

  it('🚨 as chaves que faltaram vêm nomeadas', async () => {
    /* A mesma régua: qual chave, não "faltou uma chave". */
    estado.respostaMover = {
      ok: true, passagem_id: 55,
      disparo: { pergunta: false, motivo: 'a mensagem tem chave sem valor.',
                 chaves_sem_valor: ['{{Data do agendamento}}'] },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).toContain('{{Data do agendamento}}')
  })

  it('⚠️ o ERP recusar o mover NÃO abre esta caixa', async () => {
    /* Aí o card não andou, e a caixa diria o contrário. O erro de mover é
       outro, e já tem o seu lugar. */
    estado.respostaMover = {
      ok: false, motivo: 'o Harmonit recusou', passagem_id: 55,
      disparo: { pergunta: false, motivo: 'sem telefone' },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).not.toContain('Não enviei o aviso ao cliente')
    expect(tela.text()).toContain('o Harmonit recusou')
  })
})

/* 🆕 10/12, dele: *"o objetivo é que se tiver erro, saibamos já e que o operador
   também tenha informações se ele mesmo pode arrumar ou me chamar"*. A caixa
   diz QUEM resolve e COMO, com o texto do servidor (a classificação mora lá). */
describe('quem resolve (10/12)', () => {
  it('causa do OPERADOR: "Você pode resolver" e o como', async () => {
    estado.respostaMover = {
      ok: true, passagem_id: 55,
      disparo: { pergunta: false, motivo: 'a OS nao tem telefone.', causa: 'telefone',
                 quem_resolve: 'operador', como: 'Corrija o telefone de contato na OS.' },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).toContain('Você pode resolver.')
    expect(tela.text()).toContain('Corrija o telefone de contato na OS.')
    expect(tela.text()).not.toContain('Precisa do Iago.')
  })

  it('causa do IAGO: "Precisa do Iago" e diz se ele já foi avisado', async () => {
    estado.respostaMover = {
      ok: true, passagem_id: 55,
      disparo: { pergunta: false, motivo: 'nao consegui ler a OS.', causa: 'ficha',
                 quem_resolve: 'iago', como: 'O FPSL não respondeu agora.', iago_avisado: true },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).toContain('Precisa do Iago.')
    expect(tela.text()).toContain('O FPSL não respondeu agora.')
    expect(tela.text()).toContain('O Iago já recebeu este aviso pelo WhatsApp.')
  })

  it('🚨 a frase fixa "Corrija a OS" saiu: ela mentia quando a causa era do Iago', async () => {
    estado.respostaMover = {
      ok: true, passagem_id: 55,
      disparo: { pergunta: false, motivo: 'sem canal.', causa: 'sem_canal',
                 quem_resolve: 'iago', como: 'Chame o Iago: o WhatsApp está desconectado.' },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).not.toContain('Corrija a OS e mova o card de novo')
  })
})

/* 🆕 10/12, preventivos 2 e 6 (dele): o "?" com o porquê, e o "Tentar de novo"
   quando o FPSL não respondeu, com limite e espera controlados pelo servidor. */
describe('preventivos 2 e 6 (10/12)', () => {
  const tentar = (tela) => tela.findAll('button').find((b) => b.text().startsWith('Tentar de novo'))

  it('o "?" mostra o porquê que veio do servidor', async () => {
    estado.respostaMover = {
      ok: true, passagem_id: 55,
      disparo: { pergunta: false, motivo: 'sem telefone.', causa: 'telefone',
                 quem_resolve: 'operador', como: 'Corrija o telefone.',
                 porque: 'O aviso vai para o telefone de contato da OS.' },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).not.toContain('O aviso vai para o telefone de contato da OS.')
    await tela.find('button[aria-label="Por que isso acontece?"]').trigger('click')
    expect(tela.text()).toContain('O aviso vai para o telefone de contato da OS.')
  })

  it('"Tentar de novo" só existe quando o FPSL não respondeu', async () => {
    estado.respostaMover = {
      ok: true, passagem_id: 55,
      disparo: { pergunta: false, motivo: 'sem telefone.', causa: 'telefone',
                 quem_resolve: 'operador', como: 'Corrija o telefone.' },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tentar(tela)).toBeFalsy()
  })

  it('o FPSL voltou: a caixa vira a PERGUNTA de sempre, sem mover de novo', async () => {
    estado.respostaMover = {
      ok: true, passagem_id: 55,
      disparo: { pergunta: false, motivo: 'nao li a OS.', causa: 'ficha',
                 quem_resolve: 'iago', como: 'O FPSL não respondeu agora.' },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    estado.respostaDisparo = { pergunta: true, passagem_id: 55, texto: TEXTO,
                               telefone: '+5518998116168', destinatario: 'o contato da OS' }
    const movidosAntes = estado.postado.filter(([c]) => c.includes('/mover')).length
    await tentar(tela).trigger('click')
    await flushPromises()
    expect(estado.postado.some(([c, b]) => c.endsWith('/disparo/tentar-de-novo') && b.passagem_id === 55)).toBe(true)
    expect(estado.postado.filter(([c]) => c.includes('/mover')).length).toBe(movidosAntes)
    expect(tela.text()).toContain('Deseja enviar aviso ao cliente?')
    expect(tela.text()).not.toContain('Não enviei o aviso ao cliente')
  })

  it('sem tentativas: o botão some e a caixa diz que o Iago foi avisado', async () => {
    estado.respostaMover = {
      ok: true, passagem_id: 55,
      disparo: { pergunta: false, motivo: 'nao li a OS.', causa: 'ficha',
                 quem_resolve: 'iago', como: 'O FPSL não respondeu agora.' },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    estado.respostaDisparo = { pergunta: false, causa: 'ficha', quem_resolve: 'iago',
                               restam: 0, espera_s: 0, passagem_id: 55,
                               como: 'Tentei 3 vezes e o FPSL não respondeu. Parei de tentar. Chame o Iago.',
                               iago_avisado: true }
    await tentar(tela).trigger('click')
    await flushPromises()
    expect(tentar(tela)).toBeFalsy()
    expect(tela.text()).toContain('Parei de tentar')
    expect(tela.text()).toContain('O Iago já recebeu este aviso pelo WhatsApp.')
  })
})

describe('os avisos que vão JUNTO com a mensagem', () => {
  it('🚨 a mensagem sai, e a tela diz o que falta nela', async () => {
    /* ⚠️ O caso do código de transporte: a etapa usa a chave, a OS está sem
       ela, e a decisão é mandar igual. Quem envia tem de SABER que vai sem o
       código -- senão a tela deixa ele prometer rastreio que não existe. */
    estado.respostaMover = {
      ok: true, passagem_id: 55,
      disparo: { pergunta: true, situacao_id: 677, texto: TEXTO,
                 telefone: '+5518998116168',
                 avisos: ['o codigo de transporte da OS esta vazio: a mensagem sai sem ele.'] },
    }
    const tela = await montar()
    await moverPeloModal(tela)
    expect(tela.text()).toContain('codigo de transporte')
    /* E continua podendo enviar: é aviso, não bloqueio. */
    expect(botao(tela, 'Enviar').attributes('disabled')).toBeUndefined()
  })
})

/* 🆕 10/12, preventivo 5 (dele): o aviso ao cliente vai falhar — dito ANTES de
   mover (card aberto) e "sem termo" no quadro, com o "?" do porquê. */
describe('preventivo 5 (10/12)', () => {
  it('"sem termo" no quadro só quando alguma etapa ligada EXIGE o termo', async () => {
    estado.etapasTermo = { etapas: [251], porque: 'Algumas etapas usam o termo.' }
    const tela = await montar()
    expect(tela.find('.card__sem-termo').exists()).toBe(true)
    expect(tela.find('.card__sem-termo').attributes('title')).toContain('usam o termo')
  })

  it('sem etapa que exija o termo, o quadro não acusa nada', async () => {
    estado.etapasTermo = { etapas: [], porque: '' }
    const tela = await montar()
    expect(tela.find('.card__sem-termo').exists()).toBe(false)
  })

  it('o card aberto diz que o aviso NÃO vai sair, e o "?" explica', async () => {
    estado.avisoPrevisto = { vai_falhar: true, telefone: null,
                             etapas: [{ situacao_id: 251, nome: 'Configurar equipamentos e Sistemas',
                                        faltando: ['{{Termo}}'] }],
                             porque_dado: 'A mensagem desta etapa usa um dado da OS.' }
    const tela = await montar()
    await tela.find('.card__abrir').trigger('click')
    await flushPromises()
    const caixa = tela.find('.painel__aviso-previsto')
    expect(caixa.exists()).toBe(true)
    expect(caixa.text()).toContain('O aviso ao cliente não vai sair')
    expect(caixa.text()).toContain('Configurar equipamentos e Sistemas')
    expect(caixa.text()).not.toContain('A mensagem desta etapa usa um dado da OS.')
    await caixa.find('button[aria-label="Por que isso acontece?"]').trigger('click')
    expect(tela.find('.painel__aviso-previsto').text()).toContain('A mensagem desta etapa usa um dado da OS.')
    expect(estado.lidos.some((c) => c.startsWith('/api/paineis/operacao/aviso-previsto?numero_os=17056'))).toBe(true)
    expect(estado.postado.some(([c]) => c.includes('aviso-previsto'))).toBe(false)
  })

  it('aviso que vai sair: nenhum selo no card aberto', async () => {
    const tela = await montar()
    await tela.find('.card__abrir').trigger('click')
    await flushPromises()
    expect(tela.find('.painel__aviso-previsto').exists()).toBe(false)
  })
})