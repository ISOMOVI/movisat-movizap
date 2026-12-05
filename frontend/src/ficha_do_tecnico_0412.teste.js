/*
 * @vitest-environment jsdom
 *
 * O BOTÃO "ENVIAR PARA FICHA" e o modal de comparação (04/12).
 *
 * 🔵 Dele: *"via botão do card aberto, um modal em tela pode rodar comparação
 * no ato, se tiver em branco nada faz com o campo da ficha interna"* · *"se não
 * tiver cadastrado ja para e avisa operador"* · *"acho mais seguro e temos o log
 * de quando o operador enviou os dados e escolheu isso"*.
 *
 * 🚨 O QUE ESTE ARQUIVO EXISTE PARA IMPEDIR: a tela escrever na ficha do
 * técnico sem mostrar antes o que vai mudar. Era assim na `FichaDoTecnico.vue`
 * -- `puxarSugestao()` despejava a sugestão no formulário em silêncio -- e o
 * card do painel não tinha caminho nenhum.
 *
 * ⚠️ Arquivo e mock próprios, pelo mesmo motivo do `disparo_dialogo_1711`: o
 * mock dele guarda 26 regras de outra frente.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const estado = { quadro: null, diff: null, postado: [], erroNoDiff: null }

vi.mock('../src/api/cliente.js', () => ({}))
vi.mock('./api/cliente.js', () => ({
  api: {
    get: async (caminho) => {
      const c = String(caminho)
      if (c.includes('/ficha-do-tecnico')) {
        if (estado.erroNoDiff) throw new Error(estado.erroNoDiff)
        return estado.diff
      }
      /* 🚨 O DIÁLOGO DO CHAMADO BUSCA `/chamado/<id>` SEM SUFIXO, e o meu
         primeiro mock caía no `else` e devolvia o QUADRO. O componente lê
         `ficha.historico.length` sem guarda, então o render estourava e o modal
         da ficha nem chegava a aparecer -- com o teste apontando para a
         asserção, não para a causa. Duplo irreal quebra o teste, não o código:
         é a régua do `duplo_se_poe_na_borda`. */
      if (/\/chamado\/\d+$/.test(c)) {
        return { chamado: { id: 6699, titulo: 'Credenciamento',
                            solicitacao_id: 8065, formulario: 'CREDENCIAMENTO',
                            respostas: [], anexos: [] },
                 historico: [], recados: [], observacoes: [] }
      }
      if (c.includes('/checklist')) return { itens: [] }
      if (c.includes('/passagens')) return { passagens: [] }
      if (c.includes('/ficha')) {
        /* ⚠️ `historico` e `chamado` ENTRAM AQUI porque o `DialogoDeChamado`
           os lê sem guarda (`ficha.historico.length`). Mock sem eles estoura o
           render e o modal da ficha nem chega a aparecer -- foi o que me custou
           uma rodada. Duplo irreal quebra o teste, não o código. */
        return { observacoes: [], prioridades: {}, campos: {},
                 campos_da_etapa: {}, historico: [], recados: [],
                 chamado: { id: 6699, titulo: 'Credenciamento',
                            solicitacao_id: 8065, respostas: [], anexos: [] } }
      }
      return estado.quadro
    },
    post: async (caminho, corpo) => {
      estado.postado.push([String(caminho), corpo])
      return { gravados: (corpo.campos || []).length }
    },
    put: async () => ({}),
    del: async () => ({}),
  },
  quandoPerderSessao: () => {}, definirToken: () => {}, temToken: () => false,
  relatarErroDeBotao: () => {},
  ErroDeApi: class extends Error {},
}))

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: () => {} }),
  useRoute: () => ({ query: {} }),
}))

import PainelOperacao from './telas/PainelOperacao.vue'

function cardDeFormulario(extra = {}) {
  return {
    id: 6699, origem: 'nosso', numero_ordem: null, os_id: null,
    situacao_id: null, solicitacao_id: 8065, cliente: 'Raster Company',
    criada_em: '2026-12-03T09:00:00-03:00', tipo_nome: null, placas: [],
    tecnicos: [], observacoes: 0, anexos: 0, estado: null,
    formulario: 'CREDENCIAMENTO', prioridade: null, prioridade_nome: null,
    status_str: null, finalizada: false, checklist: null,
    tem_checklist: false, titulo: 'Credenciamento', ...extra,
  }
}

function cardDeOs(extra = {}) {
  return { ...cardDeFormulario(), id: null, origem: 'erp', numero_ordem: 17056,
           situacao_id: 38, solicitacao_id: null, ...extra }
}

function quadro(cards) {
  return {
    painel: 'operacao', titulo: 'Operação', total: 1, pode_mover: true,
    desde: '2026-10-24', so_abertas: true, busca: '', ordem: 'prazo',
    ordens: [], ponte_respondeu: true, ponte_motivo: null,
    fora_do_quadro: null, filtro_casou_por: null,
    colunas: [{ chave: 'c1', titulo: 'Chamados', situacao_id: null, nota: null,
                total: cards.length, cards },
              { chave: 's38', titulo: 'Novo Solicitação 1ª', situacao_id: 38,
                nota: null, total: 0, cards: [] }],
  }
}

const DIFF = {
  cadastrado: true, pode_gravar: true, contato_id: 269100,
  contato_nome: 'Raster Company', solicitacao_id: 8065, card_id: 6699,
  motivo: null, avisos: [], em_branco_conta: 5,
  campos: [
    { campo: 'nome_fantasia', rotulo: 'Nome fantasia', atual: null,
      atual_texto: null, novo: 'Raster Company', novo_texto: 'Raster Company',
      em_branco: false, muda: true },
    { campo: 'cnpj', rotulo: 'CNPJ', atual: '11.111.111/0001-11',
      atual_texto: '11.111.111/0001-11', novo: '11.111.111/0001-11',
      novo_texto: '11.111.111/0001-11', em_branco: false, muda: false },
    { campo: 'telefone_fixo', rotulo: 'Telefone fixo', atual: null,
      atual_texto: null, novo: null, novo_texto: null,
      em_branco: true, muda: false },
  ],
  precos: [
    { campo: 'preco:1', servico_id: 1, rotulo: 'INSTALAÇÃO SIMPLES',
      pergunta: 'Instalação simples', atual: null, atual_texto: null,
      novo: 12000, novo_texto: '120,00', respondeu: '120',
      em_branco: false, muda: true },
  ],
  so_mostra: [
    { rotulo: 'Manutenção / correção', respondeu: '120',
      motivo: 'o catálogo tem COM TROCA e SEM TROCA, e a pergunta não diz qual' },
  ],
}

async function montar() {
  const tela = mount(PainelOperacao, { global: { stubs: { AjudaDaTela: true } } })
  await flushPromises()
  return tela
}

function botao(tela, texto) {
  return tela.findAll('button').find((b) => b.text() === texto)
}

async function abrirOModal(tela) {
  await tela.find('.card__abrir').trigger('click')
  await flushPromises()
  await botao(tela, 'Enviar para ficha').trigger('click')
  await flushPromises()
}

beforeEach(() => {
  estado.quadro = quadro([cardDeFormulario()])
  estado.postado = []
  estado.erroNoDiff = null
  estado.diff = JSON.parse(JSON.stringify(DIFF))
})

describe('o botão só existe onde há o que enviar', () => {
  it('🔵 card de formulário TEM o botão', async () => {
    const tela = await montar()
    await tela.find('.card__abrir').trigger('click')
    await flushPromises()
    expect(botao(tela, 'Enviar para ficha')).toBeTruthy()
  })

  it('🚨 card de OS NÃO tem o botão', async () => {
    /* Card de OS não tem solicitação: o botão ali prometeria o que não existe,
       e o clique daria 400. A tela não oferece o que não dá. */
    estado.quadro = quadro([cardDeOs()])
    const tela = await montar()
    await tela.find('.card__abrir').trigger('click')
    await flushPromises()
    expect(botao(tela, 'Enviar para ficha')).toBeUndefined()
  })
})

describe('a comparação mostra ANTES de escrever', () => {
  it('🔵 o de→para de cada campo que muda', async () => {
    const tela = await montar()
    await abrirOModal(tela)
    expect(tela.text()).toContain('Enviar para a ficha do técnico')
    expect(tela.text()).toContain('Nome fantasia')
    expect(tela.text()).toContain('Raster Company')
    expect(tela.text()).toContain('INSTALAÇÃO SIMPLES')
    expect(tela.text()).toContain('120,00')
  })

  it('🚨 abrir a comparação NÃO ESCREVE nada', async () => {
    /* A rota é `GET` por isso mesmo. Se abrir gravasse, o operador perderia a
       escolha que ele pediu: *"o operador enviou os dados e escolheu isso"*. */
    const tela = await montar()
    await abrirOModal(tela)
    expect(estado.postado).toEqual([])
  })

  it('🚨 campo que NÃO muda não aparece como mudança', async () => {
    /* O CNPJ já está igual na ficha. Listá-lo faria o operador achar que há 3
       mudanças onde há 2 -- e é a tela mentindo sobre o estado (`M12`). */
    const tela = await montar()
    await abrirOModal(tela)
    const linhas = tela.findAll('.ficha__diff tbody tr')
    expect(linhas.length).toBe(2)
    expect(tela.find('.ficha__diff').text()).not.toContain('CNPJ')
  })

  it('🔵 os campos em BRANCO são DITOS, não escondidos', async () => {
    /* 🔵 *"se tiver em branco nada faz com o campo da ficha interna"*. Eles não
       alteram nada -- e desaparecer faria parecer esquecimento de quem
       escreveu o botão. */
    const tela = await montar()
    await abrirOModal(tela)
    expect(tela.text()).toContain('5 campo(s) em branco')
    expect(tela.text()).toContain('não alteram a ficha')
  })

  it('🔵 os 3 que só MOSTRAM aparecem com o valor e o motivo', async () => {
    /* 🔵 *"deixar os 3 fora da comparação"* -- fora da GRAVAÇÃO, não da tela.
       Esconder faria o painel engolir resposta de técnico. */
    const tela = await montar()
    await abrirOModal(tela)
    expect(tela.text()).toContain('Manutenção / correção')
    expect(tela.text()).toContain('COM TROCA e SEM TROCA')
  })

  it('⚠️ "em branco" escrito, não célula vazia', async () => {
    /* Célula vazia não distingue "não havia valor" de "eu não li o valor". */
    const tela = await montar()
    await abrirOModal(tela)
    expect(tela.find('.ficha__diff').text()).toContain('em branco')
  })
})

describe('o técnico que não está cadastrado', () => {
  it('🔵 PARA e avisa o operador, sem criar ficha', async () => {
    /* 🔵 *"se não tiver cadastrado ja para e avisa operador"*. */
    estado.diff = {
      cadastrado: false, pode_gravar: true,
      motivo: 'esta solicitação não tem contato ligado, então não há ficha.',
      campos: [], precos: [], so_mostra: [], avisos: [], em_branco_conta: 0,
    }
    const tela = await montar()
    await abrirOModal(tela)
    expect(tela.text()).toContain('não tem contato ligado')
    expect(botao(tela, 'Enviar 0 campo(s) para a ficha')).toBeUndefined()
    expect(estado.postado).toEqual([])
  })

  it('📏 e diz que a busca de técnico leva até 24 h', async () => {
    /* 📏 MEDIDO EM 04/12: `loop_sync_tecnicos` tem `INTERVALO_SEG = 86_400` --
       1× por dia, e o intervalo conta do boot do FPSL. Técnico cadastrado no
       Harmonit agora pode levar 24 h para aparecer aqui, e sem esta frase o
       operador acharia que o sistema está errado. */
    estado.diff = { cadastrado: false, pode_gravar: true, motivo: 'sem ficha.',
                    campos: [], precos: [], so_mostra: [], avisos: [],
                    em_branco_conta: 0 }
    const tela = await montar()
    await abrirOModal(tela)
    expect(tela.text()).toContain('24 h')
  })
})

describe('a porta trancada é DITA, não escondida (régua M14)', () => {
  it('🚨 sem a chave de escrita: motivo na tela e botão desabilitado', async () => {
    /* 🚨 Quem tem a aba do painel e não tem a `TEC_1.2` vê a comparação com o
       motivo escrito. Botão que estoura 403 depois de a pessoa escolher os
       campos é a porta trancada sem aviso -- e já custou 9 de 10 sem acesso
       numa entrega anterior. */
    estado.diff.pode_gravar = false
    estado.diff.motivo_sem_gravar =
      'voce pode ver a comparacao, mas nao tem permissao para escrever na ficha do tecnico (TEC_1.2).'
    const tela = await montar()
    await abrirOModal(tela)
    expect(tela.text()).toContain('nao tem permissao para escrever')
    expect(tela.text()).toContain('TEC_1.2')
    const b = tela.findAll('button').find((x) => x.text().includes('para a ficha'))
    expect(b.attributes('disabled')).toBeDefined()
  })

  it('🚨 e as caixas de marcar também ficam travadas', async () => {
    /* Deixar marcar e travar só o botão faria a pessoa escolher dezesseis
       campos para descobrir no fim que não podia. */
    estado.diff.pode_gravar = false
    estado.diff.motivo_sem_gravar = 'sem TEC_1.2.'
    const tela = await montar()
    await abrirOModal(tela)
    for (const cx of tela.findAll('.ficha__diff input[type="checkbox"]')) {
      expect(cx.attributes('disabled')).toBeDefined()
    }
  })
})

describe('a gravação manda SÓ o que ficou marcado', () => {
  it('🔵 o que muda nasce marcado', async () => {
    /* O operador desmarca o que não quiser, em vez de ter de marcar dezesseis
       -- e o que não muda não entra nem marcado. */
    const tela = await montar()
    await abrirOModal(tela)
    await botao(tela, 'Enviar 2 campo(s) para a ficha').trigger('click')
    await flushPromises()
    expect(estado.postado.length).toBe(1)
    expect(estado.postado[0][1].campos.sort())
      .toEqual(['nome_fantasia', 'preco:1'])
  })

  it('🚨 campo DESMARCADO não viaja', async () => {
    /* A trava do gesto dele: *"o operador enviou os dados e escolheu isso"*. */
    const tela = await montar()
    await abrirOModal(tela)
    await tela.findAll('.ficha__diff input[type="checkbox"]')[0].setValue(false)
    await botao(tela, 'Enviar 1 campo(s) para a ficha').trigger('click')
    await flushPromises()
    expect(estado.postado[0][1].campos).toEqual(['preco:1'])
  })

  it('🚨 nada marcado, nada enviado', async () => {
    const tela = await montar()
    await abrirOModal(tela)
    for (const cx of tela.findAll('.ficha__diff input[type="checkbox"]')) {
      await cx.setValue(false)
    }
    const b = tela.findAll('button').find((x) => x.text().includes('para a ficha'))
    expect(b.attributes('disabled')).toBeDefined()
  })

  it('⚠️ a URL é a do CARD, não a da solicitação', async () => {
    /* 🔵 *"via botão do card aberto"*: quem está no painel tem o card na
       frente, não o número da solicitação. */
    const tela = await montar()
    await abrirOModal(tela)
    await botao(tela, 'Enviar 2 campo(s) para a ficha').trigger('click')
    await flushPromises()
    expect(estado.postado[0][0])
      .toBe('/api/paineis/operacao/chamado/6699/ficha-do-tecnico')
  })

  it('🚨 a tela diz quantos o SERVIDOR gravou, não quantos ela pediu', async () => {
    /* `M12`: se um campo não entrou, quem olha tem de ver isso. */
    const tela = await montar()
    await abrirOModal(tela)
    await botao(tela, 'Enviar 2 campo(s) para a ficha').trigger('click')
    await flushPromises()
    expect(tela.text()).toContain('Gravei 2 campos na ficha')
  })

  it('a comparação fecha depois de gravar', async () => {
    const tela = await montar()
    await abrirOModal(tela)
    await botao(tela, 'Enviar 2 campo(s) para a ficha').trigger('click')
    await flushPromises()
    expect(tela.text()).not.toContain('Enviar para a ficha do técnico')
  })
})

describe('nada a enviar, e o erro', () => {
  it('🔵 ficha já igual: diz isso, e não oferece botão de gravar', async () => {
    estado.diff.campos = estado.diff.campos.map((c) => ({ ...c, muda: false }))
    estado.diff.precos = estado.diff.precos.map((c) => ({ ...c, muda: false }))
    const tela = await montar()
    await abrirOModal(tela)
    expect(tela.text()).toContain('Nada a enviar')
    const b = tela.findAll('button').find((x) => x.text().includes('para a ficha'))
    expect(b.attributes('disabled')).toBeDefined()
  })

  it('⚠️ falha ao ler a comparação não abre modal mudo', async () => {
    estado.erroNoDiff = 'a ponte nao respondeu'
    const tela = await montar()
    await abrirOModal(tela)
    expect(tela.text()).not.toContain('Enviar para a ficha do técnico')
  })
})
