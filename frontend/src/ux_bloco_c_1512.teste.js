// @vitest-environment jsdom
/* Bloco C de UX — a conversa do WhatsApp (15/12/2026). Itens 2 e 3 de
   `docs/ux_apuracao_151226.md` e o pedido dele do mesmo dia.

   📏 Em 7 dias, 23 dos 30 erros de botão foram `enviar_mensagem`; 18 chegaram
   como "O WhatsApp recusou: Bad Request". E a tela oferecia ações que a rota
   recusa: citar mensagem de outra conversa (4), assumir grupo que já tem
   conversa aberta (2), "remover" a si mesmo (2), concluir de fora (1), salvar
   edição sem mudança (2).
   🔵 Dele, 15/12: *"as conversas que já tem dono não precisam de botão de
   entrar novamente na aba 'minhas' não faz sentido -- botões em excesso não
   são bons"*.

   O que se prova: a recusa do envio mostra a causa, o texto digitado fica no
   campo e a falha passageira ganha "Tentar de novo"; número sem WhatsApp não
   ganha o botão; assumir recusado leva à conversa aberta; "Salvar" da edição
   só acende com o texto mudado; citação de outra conversa não entra nem vai
   no envio; o "×" do meu nome é Sair; concluir de fora oferece "Entrar e
   concluir" sem ir ao servidor; e o "Entrar" some da lista em "Minhas" e
   onde a pessoa já é a dona. */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => {
  class ErroDeApi extends Error {
    constructor(mensagem, status = 409, reqId = '', detalhe = null) {
      super(mensagem); this.status = status; this.reqId = reqId; this.detalhe = detalhe
    }
  }
  return { ErroDeApi, respostas: {}, posts: [], gets: [], falhas: [], query: {} }
})

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      estado.gets.push(rota)
      const chave = Object.keys(estado.respostas)
        .filter((k) => rota.startsWith(k))
        .sort((a, b) => b.length - a.length)[0]
      return Promise.resolve(chave ? JSON.parse(JSON.stringify(estado.respostas[chave])) : {})
    },
    post: (rota, corpo) => {
      estado.posts.push({ rota, corpo })
      const falha = estado.falhas.find((f) => rota.endsWith(f.fim))
      if (falha) {
        estado.falhas.splice(estado.falhas.indexOf(falha), 1)
        return Promise.reject(falha.erro)
      }
      return Promise.resolve({ ok: true, papel: 'participante' })
    },
    put: () => Promise.resolve({ ok: true }),
    del: () => Promise.resolve({ ok: true }),
  },
  pedirBlob: () => Promise.resolve(new Blob()),
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  relatarErroDeBotao: () => {},
  ErroDeApi: estado.ErroDeApi,
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ query: estado.query, params: {} }),
  useRouter: () => ({ replace: () => {}, push: () => {} }),
  RouterLink: { template: '<a><slot /></a>' },
}))

vi.mock('./estado/sessao.js', async () => {
  const { computed, ref } = await import('vue')
  return {
    sessao: { nome: 'Teste', usuario: { id: 1, nome: 'Teste' }, telas: [], owner: false, iniciadaEm: 0 },
    codigosPermitidos: ref(new Set(['ATD_1.2', 'CAD_1.2', 'ATD_6.1'])),
    autenticado: computed(() => true),
    sair: () => {},
  }
})

import CaixaDeEntrada from './telas/CaixaDeEntrada.vue'

if (!URL.createObjectURL) URL.createObjectURL = () => 'blob:falso'
if (!URL.revokeObjectURL) URL.revokeObjectURL = () => {}

const MSG = { id: 50, conversa_id: 7, direcao: 'saida', autor: 'atendente', tipo: 'texto', conteudo: 'bom dia',
  entrega: 'enviada', criada_em: '2026-12-15T10:00:00-03:00', atendente_id: 1, atendente_nome: 'Teste', reacoes: [] }
const CONVERSA = {
  id: 7, tipo: 'direta', telefone_e164: '+5599900000007', nome_whatsapp: 'Cliente',
  contato_id: null, contato_nome: null, atendente_id: 1, atendente_nome: 'Teste',
  atendente_estado: 'ausente', canal_nome: 'Atendimento', estado: 'humano',
  mensagens: [MSG], tem_anteriores: false, janela: 40, empresa: null, bitrix: null,
  candidatos: [], bloqueio: null,
}
const DE_OUTRA = { ...CONVERSA, id: 8, nome_whatsapp: 'Outra pessoa', atendente_id: 2, atendente_nome: 'Colega', mensagens: [] }

function base() {
  return {
    '/api/eu/atalhos': { ligados: false, teclas: {}, catalogo: [], enviar_com_enter: false },
    '/api/conversas/resumo': { conversas: 2, sem_dono: 0, eventos_pendentes: 0, bloqueados: 0 },
    '/api/conversas/7/participantes': { participantes: [], sou_dono: true, sou_participante: true, eu: 1, convidaveis: [], transferiveis: [] },
    '/api/conversas/8/participantes': { participantes: [], sou_dono: false, sou_participante: false, eu: 1, convidaveis: [], transferiveis: [] },
    '/api/conversas/7': { ...CONVERSA },
    '/api/conversas/8': { ...DE_OUTRA },
    '/api/conversas/55760': { ...CONVERSA, id: 55760 },
    '/api/conversas?': [{ ...CONVERSA }, { ...DE_OUTRA }],
    '/api/times': [],
    '/api/classificacoes': [],
  }
}

beforeEach(() => {
  estado.respostas = base(); estado.posts = []; estado.gets = []; estado.falhas = []; estado.query = {}
})

async function aberta(id = 7) {
  const w = mount(CaixaDeEntrada, { attachTo: document.body })
  await flushPromises()
  await w.vm.abrir(id)
  await flushPromises()
  return w
}
const compositor = (w) => w.findAll('textarea').find((x) => (x.attributes('placeholder') || '').startsWith('Escreva'))
const enviados = () => estado.posts.filter((p) => p.rota.endsWith('/7/responder'))
const recusa = (motivo, detalhe) => new estado.ErroDeApi(motivo, 409, 'r1', detalhe)

describe('item 2 — o envio recusado diz a causa, guarda o texto e deixa tentar de novo', () => {
  it('falha passageira: o texto fica, a causa aparece e "Tentar de novo" reenvia', async () => {
    const w = await aberta()
    const motivo = 'O canal do WhatsApp não respondeu. A mensagem não saiu.'
    estado.falhas.push({ fim: '/7/responder', erro: recusa(motivo, { motivo, causa: 'sem_resposta', tentar_de_novo: true }) })
    await compositor(w).setValue('segue o boleto')
    await w.vm.enviar(false)
    await flushPromises()
    expect(w.find('.aviso--erro').text()).toContain(motivo)
    expect(compositor(w).element.value, 'o texto digitado não se perde').toBe('segue o boleto')
    const botao = w.find('[data-e="erro-acao"]')
    expect(botao.text()).toBe('Tentar de novo')
    await botao.trigger('click')
    await flushPromises()
    expect(enviados().length).toBe(2)
    expect(enviados()[1].corpo.texto).toBe('segue o boleto')
    expect(compositor(w).element.value, 'enviado: aí sim o campo limpa').toBe('')
    expect(w.find('[data-e="erro-acao"]').exists()).toBe(false)
    w.unmount()
  })

  it('a atualização automática da lista NÃO apaga o erro nem o "Tentar de novo"', async () => {
    const w = await aberta()
    const motivo = 'O canal do WhatsApp falhou ao enviar. A mensagem não saiu.'
    estado.falhas.push({ fim: '/7/responder', erro: recusa(motivo, { motivo, causa: 'falha_do_canal', tentar_de_novo: true }) })
    await compositor(w).setValue('oi')
    await w.vm.enviar(false)
    await flushPromises()
    await w.vm.carregar({ silencioso: true })       // é o que o relógio da tela faz sozinho
    await flushPromises()
    expect(w.find('.aviso--erro').text()).toContain(motivo)
    expect(w.find('[data-e="erro-acao"]').text()).toBe('Tentar de novo')
    await w.vm.carregar()                            // recarregar pedido pela pessoa limpa, como sempre
    await flushPromises()
    expect(w.find('.aviso--erro').exists()).toBe(false)
    w.unmount()
  })

  it('número sem WhatsApp: a frase diz, o texto fica e NÃO há "Tentar de novo"', async () => {
    const w = await aberta()
    const motivo = 'Este número não tem WhatsApp. A mensagem não saiu: confira o telefone do contato.'
    estado.falhas.push({ fim: '/7/responder', erro: recusa(motivo, { motivo, causa: 'sem_whatsapp', tentar_de_novo: false }) })
    await compositor(w).setValue('olá')
    await w.vm.enviar(false)
    await flushPromises()
    expect(w.find('.aviso--erro').text()).toContain('não tem WhatsApp')
    expect(compositor(w).element.value).toBe('olá')
    expect(w.find('[data-e="erro-acao"]').exists()).toBe(false)
    w.unmount()
  })

  it('servidor sem resposta também oferece tentar de novo; recusa de regra (texto) não', async () => {
    const w = await aberta()
    estado.falhas.push({ fim: '/7/responder', erro: new estado.ErroDeApi('Sem resposta do servidor. Verifique a conexão.', 0, '') })
    await compositor(w).setValue('teste')
    await w.vm.enviar(false)
    await flushPromises()
    expect(w.find('[data-e="erro-acao"]').text()).toBe('Tentar de novo')
    estado.falhas.push({ fim: '/7/responder', erro: recusa('Conversa encerrada. Reabra ou espere o cliente escrever.') })
    await w.vm.enviar(false)
    await flushPromises()
    expect(w.find('.aviso--erro').text()).toContain('Conversa encerrada')
    expect(w.find('[data-e="erro-acao"]').exists(), 'a ação velha não sobrevive ao erro novo').toBe(false)
    w.unmount()
  })
})

describe('item 3 — a ação certa no lugar do erro', () => {
  it('assumir recusado porque o grupo já tem conversa aberta: "Ir para a conversa #N" abre ela', async () => {
    const w = await aberta()
    const motivo = 'Este grupo já tem uma conversa aberta (#55760). É nela que a resposta chega.'
    estado.falhas.push({ fim: '/7/assumir', erro: recusa(motivo, { motivo, conversa_aberta_id: 55760 }) })
    await w.vm.assumir(7)
    await flushPromises()
    const botao = w.find('[data-e="erro-acao"]')
    expect(botao.text()).toBe('Ir para a conversa #55760')
    estado.gets = []
    await botao.trigger('click')
    await flushPromises()
    expect(estado.gets).toContain('/api/conversas/55760')
    w.unmount()
  })

  it('editar: "Salvar" só acende quando o texto muda', async () => {
    const w = await aberta()
    w.vm.abrirEdicao(MSG)
    await flushPromises()
    const salvar = () => w.find('[data-e="salvar-edicao"]')
    expect(salvar().element.disabled).toBe(true)
    const campo = w.findAll('textarea').find((x) => x.element.value === 'bom dia')
    await campo.setValue('bom dia ')
    expect(salvar().element.disabled, 'só espaço não é mudança').toBe(true)
    await campo.setValue('bom dia!')
    expect(salvar().element.disabled).toBe(false)
    w.unmount()
  })

  it('citar: mensagem de outra conversa não entra, e a desta vai no envio', async () => {
    const w = await aberta()
    w.vm.citar({ ...MSG, id: 99, conversa_id: 8 })
    await flushPromises()
    expect(w.find('.citando').exists(), 'citação de outra conversa é recusada na origem').toBe(false)
    w.vm.citar(MSG)
    await flushPromises()
    expect(w.find('.citando').exists()).toBe(true)
    await compositor(w).setValue('sobre isto')
    await w.vm.enviar(false)
    await flushPromises()
    expect(enviados()[0].corpo.citando_id).toBe(50)
    w.unmount()
  })

  /* 🔵 15/12 (noite): o teste do "×" no MEU nome SAIU daqui. O "×" virou um segundo caminho para o
     "Sair" da barra de ações e foi retirado (botões da conversa, ponto 6); a prova nova está no
     bloco "botões da conversa", no fim deste arquivo. */

  it('concluir de fora da conversa: oferece "Entrar e concluir" sem ir ao servidor', async () => {
    const w = await aberta(8)
    await w.vm.encerrar()
    await flushPromises()
    expect(estado.posts.some((p) => p.rota.endsWith('/encerrar'))).toBe(false)
    expect(w.find('.aviso--erro').text()).toContain('Você não está nesta conversa.')
    expect(w.find('[data-e="erro-acao"]').text()).toBe('Entrar e concluir')
    estado.respostas['/api/conversas/8/participantes'] = { participantes: [], sou_dono: false, sou_participante: true, eu: 1, convidaveis: [], transferiveis: [] }
    await w.find('[data-e="erro-acao"]').trigger('click')
    await flushPromises()
    const rotas = estado.posts.map((p) => p.rota)
    expect(rotas.indexOf('/api/conversas/8/entrar')).toBeGreaterThan(-1)
    expect(rotas.indexOf('/api/conversas/8/encerrar')).toBeGreaterThan(rotas.indexOf('/api/conversas/8/entrar'))
    w.unmount()
  })
})

describe('🔵 15/12, dele — sem "Entrar" onde a pessoa já está', () => {
  it('em "Todas": conversa de colega tem "Entrar"; a que eu respondo, não', async () => {
    const w = await aberta()          // abrir a 7 diz quem sou eu (eu: 1)
    const linhas = w.findAll('[data-e="entrar-da-lista"]')
    expect(linhas.length, 'só a conversa do colega').toBe(1)
    w.unmount()
  })

  it('em "Minhas": nenhuma linha tem "Entrar"', async () => {
    estado.query = { minhas: '1' }
    const w = await aberta()
    expect(w.findAll('[data-e="entrar-da-lista"]').length).toBe(0)
    w.unmount()
  })
})

/* ============================================================================
   🔵 15/12 (noite) — BOTÕES DA CONVERSA: cada ação num lugar só.
   Proposta de `docs/propostas_151226.md` §1, que ele mandou seguir. A tabela
   "ação → único lugar" está em `docs/06_Conteudo_das_Telas.md`.
   ============================================================================ */
describe('🔵 15/12 (noite) — botões da conversa: cada ação num lugar só', () => {
  const painel = (w) => w.find('section.coluna--larga')
  const rotulos = (w) => painel(w).findAll('button')
    .map((b) => b.text().replace(/\s+/g, ' ').trim())
  const quantos = (w, rotulo) => rotulos(w).filter((t) => t === rotulo).length
  const DE_FORA = { participantes: [], sou_dono: false, sou_participante: false, eu: 1, convidaveis: [], transferiveis: [] }

  it('ponto 1: quem JÁ ACOMPANHA a conversa do colega não tem "Entrar" na linha', async () => {
    estado.respostas['/api/conversas?'] = [{ ...CONVERSA }, { ...DE_OUTRA, acompanho: true }]
    const w = await aberta()
    expect(w.findAll('[data-e="entrar-da-lista"]').length).toBe(0)
    w.unmount()
  })

  it('ponto 2: encerrada tem "Reabrir e assumir" UMA vez, no cabeçalho, e o aviso continua', async () => {
    estado.respostas['/api/conversas/7'] = { ...CONVERSA, estado: 'resolvida' }
    const w = await aberta()
    expect(quantos(w, 'Reabrir e assumir')).toBe(1)
    expect(painel(w).find('header').findAll('button').some((b) => b.text().includes('Reabrir e assumir'))).toBe(true)
    expect(painel(w).text()).toContain('Atendimento concluído.')
    w.unmount()
  })

  it('ponto 4: de fora, com dono — "Entrar" está no cabeçalho, a um clique, e só lá', async () => {
    const w = await aberta(8)
    const entrar = painel(w).find('header').find('[data-e="entrar-do-cabecalho"]')
    expect(entrar.exists()).toBe(true)
    expect(quantos(w, 'Entrar'), 'um "Entrar" só na conversa aberta').toBe(1)
    expect(painel(w).find('header').text(), 'o dono continua à vista').toContain('Colega')
    estado.respostas['/api/conversas/8/participantes'] = { ...DE_FORA, sou_participante: true }
    await entrar.trigger('click')
    await flushPromises()
    expect(estado.posts.map((p) => p.rota)).toContain('/api/conversas/8/entrar')
    expect(painel(w).find('[data-e="entrar-do-cabecalho"]').exists(), 'depois de entrar, o botão sai').toBe(false)
    w.unmount()
  })

  it('ponto 4: na conversa em que eu respondo ou acompanho não há "Entrar" no cabeçalho', async () => {
    const w = await aberta()
    expect(painel(w).find('[data-e="entrar-do-cabecalho"]').exists()).toBe(false)
    expect(quantos(w, 'Entrar')).toBe(0)
    w.unmount()
  })

  it('ponto 4: o "Entrar" não aparece com o papel da conversa ANTERIOR', async () => {
    const w = await aberta(8)                      // de fora: papel sabido da 8
    expect(painel(w).find('[data-e="entrar-do-cabecalho"]').exists()).toBe(true)
    /* a rota de participantes da 7 FALHA (o dublê estoura ao ler `undefined`): a tela continua
       com o papel que tinha na 8, e por isso não pode oferecer "Entrar" na 7. */
    estado.respostas['/api/conversas/7/participantes'] = undefined
    estado.respostas['/api/conversas/7'] = { ...CONVERSA, atendente_id: 2, atendente_nome: 'Colega' }
    await w.vm.abrir(7)
    await flushPromises()
    expect(painel(w).find('header').text()).toContain('Colega')
    expect(painel(w).find('[data-e="entrar-do-cabecalho"]').exists(), 'sem saber o papel nesta conversa, não oferece').toBe(false)
    w.unmount()
  })

  it('ponto 5: "Ações" só existe quando a barra tem botão', async () => {
    let w = await aberta(8)                        // de fora, aba Todas: a barra não teria botão
    expect(painel(w).find('[data-e="abrir-acoes"]').exists()).toBe(false)
    w.unmount()
    w = await aberta()                             // minha: tem
    expect(painel(w).find('[data-e="abrir-acoes"]').exists()).toBe(true)
    w.unmount()
    estado.query = { time: '1' }                   // de fora, aba Time: "Encerrar para todos" mora na barra
    w = await aberta(8)
    expect(painel(w).find('[data-e="abrir-acoes"]').exists()).toBe(true)
    await painel(w).find('[data-e="abrir-acoes"]').trigger('click')
    expect(quantos(w, 'Encerrar para todos')).toBe(1)
    w.unmount()
  })

  it('ponto 5: conversa sem dono vista de fora tem "Assumir" e não tem "Ações"', async () => {
    estado.respostas['/api/conversas/8'] = { ...DE_OUTRA, atendente_id: null, atendente_nome: null }
    const w = await aberta(8)
    expect(quantos(w, 'Assumir')).toBe(1)
    expect(painel(w).find('[data-e="abrir-acoes"]').exists()).toBe(false)
    expect(painel(w).find('[data-e="entrar-do-cabecalho"]').exists()).toBe(false)
    w.unmount()
  })

  it('ponto 6: o MEU nome em "acompanhando" não tem "×"; o do colega tem, para o dono', async () => {
    estado.respostas['/api/conversas/7/participantes'] = {
      participantes: [{ atendente_id: 1, nome: 'Teste' }, { atendente_id: 2, nome: 'Colega' }],
      sou_dono: true, sou_participante: true, eu: 1, convidaveis: [], transferiveis: [] }
    const w = await aberta()
    expect(w.findAll('[data-e="sair-pelo-chip"]').length).toBe(0)
    const xs = w.findAll('.chip__x')
    expect(xs.length, 'só o × de tirar o colega').toBe(1)
    expect(xs[0].attributes('title')).toBe('tirar Colega da conversa')
    w.unmount()
  })

  /* 🚨 PONTO 8, A TRAVA CONTRA NOVA DUPLICAÇÃO: na conversa aberta, nenhum
     rótulo de AÇÃO aparece duas vezes -- em nenhum dos quatro estados, com a
     barra fechada ou aberta. Ícone sem texto fica de fora (não é rótulo). */
  const ESTADOS = [
    ['minha, aberta', () => {}, 7],
    ['de fora, com dono', () => {}, 8],
    ['de fora, sem dono', () => { estado.respostas['/api/conversas/8'] = { ...DE_OUTRA, atendente_id: null, atendente_nome: null } }, 8],
    ['encerrada', () => { estado.respostas['/api/conversas/7'] = { ...CONVERSA, estado: 'resolvida' } }, 7],
  ]
  const ACOES = ['Entrar', 'Assumir', 'Reabrir', 'Reabrir e assumir', 'Sair', 'Encerrar para todos',
    'Concluir atendimento', 'Transferir', 'Convidar', 'Devolver', 'Ações']
  for (const [nome, preparar, id] of ESTADOS) {
    it(`ponto 8: nenhum rótulo de ação repetido — ${nome}`, async () => {
      preparar()
      const w = await aberta(id)
      const conferir = (quando) => {
        for (const a of ACOES) expect(quantos(w, a), `"${a}" repetido (${nome}, ${quando})`).toBeLessThanOrEqual(1)
      }
      conferir('barra fechada')
      const acoes = painel(w).find('[data-e="abrir-acoes"]')
      if (acoes.exists()) { await acoes.trigger('click'); await flushPromises(); conferir('barra aberta') }
      w.unmount()
    })
  }
})
