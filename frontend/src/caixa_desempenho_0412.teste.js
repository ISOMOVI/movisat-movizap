/**
 * @vitest-environment jsdom
 *
 * O CUSTO DE DIGITAR na Caixa de entrada. 2026-12-04.
 *
 * 🔵 Dele, 04/12: *"as abas demorando para carregar conversa e gerando lentidão
 * ao responder e digitar"*.
 *
 * 📏 O QUE FOI MEDIDO NO SERVIDOR, e que tira o servidor da conta: serviço de
 * pé sem reinício, API em 9 ms, lista de conversas em 34-76 ms, resumo em
 * 38-77 ms, mensagem do cliente entrando no banco em 1 s. Nada disso explica
 * digitação pastosa.
 *
 * 🚨 O QUE EXPLICA, e é o que este arquivo mede: a `CaixaDeEntrada.vue` tem
 * 7.027 linhas num COMPONENTE SÓ, com 112 refs, e o campo de digitar é um
 * `v-model="resposta"` dentro dele. Em Vue, mexer num ref re-executa o render
 * do componente INTEIRO -- então cada tecla reprocessa a lista de 100 conversas
 * e os 60 balões abertos.
 *
 * ⚠️ O NÚMERO DAQUI NÃO É O NÚMERO DO NAVEGADOR. O jsdom não faz layout, então
 * o custo de pintar não aparece. O que aparece é o custo de criar e comparar os
 * vnodes, que é justamente o que a correção muda -- e por isso a comparação
 * ANTES x DEPOIS no mesmo andaime vale, mesmo que o valor absoluto não valha.
 *
 * ⚠️ MEDE COM VOLUME REAL, não com a conversa de 1 mensagem do
 * `caixa_2309.teste.js`: com lista vazia o defeito não aparece, e um teste que
 * não vê o defeito é verde falso.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'

let respostas
let gets

vi.mock('./api/cliente.js', () => ({
  api: {
    get: (rota) => {
      gets.push(rota)
      const chave = Object.keys(respostas)
        .filter((k) => rota.startsWith(k))
        .sort((a, b) => b.length - a.length)[0]
      return Promise.resolve(chave ? JSON.parse(JSON.stringify(respostas[chave])) : {})
    },
    post: () => Promise.resolve({ ok: true }),
    put: () => Promise.resolve({ ok: true }),
    del: () => Promise.resolve({ ok: true }),
  },
  pedirBlob: () => Promise.resolve(new Blob()),
  definirToken: () => {},
  temToken: () => true,
  quandoPerderSessao: () => {},
  relatarErroDeBotao: () => {},
  ErroDeApi: class ErroDeApi extends Error {},
}))

/* 🚨 O CONTADOR DO DEFEITO. `corDaInicial` e `iniciais` são chamadas UMA VEZ
   POR LINHA da lista (`CaixaDeEntrada.vue`, no `v-for` das conversas). Contar
   chamada é medir redesenho sem cronômetro -- e cronômetro em jsdom é ruído. */
const chamadasAvatar = []

vi.mock('./util/avatar.js', () => ({
  corDaInicial: (nome) => { chamadasAvatar.push(nome); return '#abc123' },
  iniciais: (nome) => { chamadasAvatar.push(nome); return String(nome || '?').slice(0, 2) },
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {}, params: {} }),
  useRouter: () => ({ replace: () => {}, push: () => {} }),
}))

vi.mock('./estado/sessao.js', async () => {
  const { computed, ref } = await import('vue')
  return {
    sessao: { usuario: { id: 1, nome: 'Teste' }, telas: [], iniciadaEm: 0 },
    codigosPermitidos: ref(new Set(['ATD_1.2', 'CAD_1.2', 'ATD_6.1'])),
    autenticado: computed(() => true),
  }
})

import CaixaDeEntrada from './telas/CaixaDeEntrada.vue'

const agoraMenos = (min) => new Date(Date.now() - min * 60000).toISOString()

/* 📏 100 conversas: é o `limite` padrão da rota `/api/conversas`, medido em
   `conversas.py:1328`. A tela pede 100 e recebe 100 -- é esse o volume que o
   atendente tem na frente, não um punhado. */
const QUANTAS_CONVERSAS = 100
/* 📏 60 balões: é a `JANELA_INICIAL` de `conversas.py:2131`. */
const QUANTOS_BALOES = 60
/* Teclas medidas. Mais amostras, menos ruído de GC. */
const TECLAS = 40

function conversa(id) {
  return {
    id,
    tipo: 'direta',
    telefone_e164: `+55999000${String(id).padStart(4, '0')}`,
    nome_whatsapp: `Cliente ${id}`,
    contato_id: null,
    contato_nome: null,
    atendente_id: id % 3 === 0 ? 1 : null,
    atendente_nome: id % 3 === 0 ? 'Teste' : null,
    atendente_estado: 'ausente',
    canal_nome: 'Atendimento',
    estado: 'humano',
    ultima_mensagem: `conversa numero ${id} com texto de tamanho realista aqui`,
    ultima_em: agoraMenos(id),
    nao_lidas: id % 4,
    mensagens: [],
    tem_anteriores: false,
    janela: 40,
    empresa: null,
    bitrix: null,
    candidatos: [],
    bloqueio: null,
  }
}

function mensagem(id) {
  const entrada = id % 2 === 0
  return {
    id,
    direcao: entrada ? 'entrada' : 'saida',
    tipo: 'texto',
    autor: entrada ? 'cliente' : 'atendente',
    conteudo: `mensagem ${id} com um texto de tamanho parecido com o real, `
      + 'porque balao vazio custa menos do que balao de verdade',
    criada_em: agoraMenos(QUANTOS_BALOES - id),
    entrega: 'lida',
    atendente_id: 1,
    atendente_nome: 'Teste',
    reacoes: [],
  }
}

const LISTA = Array.from({ length: QUANTAS_CONVERSAS }, (_, i) => conversa(i + 1))
const BALOES = Array.from({ length: QUANTOS_BALOES }, (_, i) => mensagem(i + 1))
const ABERTA = { ...conversa(1), mensagens: BALOES, tem_anteriores: true }

function estadoPadrao() {
  return {
    '/api/conversas/resumo': { conversas: 100, sem_dono: 12, eventos_pendentes: 0, bloqueados: 0 },
    '/api/conversas/1/participantes': {
      participantes: [], sou_dono: true, sou_participante: true, eu: 1,
      convidaveis: [], transferiveis: [],
    },
    '/api/conversas/1': ABERTA,
    '/api/conversas?': LISTA,
    '/api/conversas/buscar-empresa': { itens: [] },
    '/api/times': [{ id: 3, nome: 'Financeiro', qtd_membros: 9 }],
    '/api/classificacoes': [],
  }
}

async function assentar(w, voltas = 6) {
  for (let i = 0; i < voltas; i++) {
    await new Promise((r) => setTimeout(r, 0))
    await w.vm.$nextTick()
  }
}

async function caixaCheia() {
  return caixaCom(QUANTAS_CONVERSAS, QUANTOS_BALOES)
}

/* 🚨 ONDE MORA O CUSTO, medido antes de refatorar nada: a tecla reprocessa a
   LISTA e os BALÕES. Refatorar os dois é o dobro do risco; refatorar o errado é
   risco sem ganho. Então mede-se cada um sozinho. */
async function caixaCom(nConversas, nBaloes) {
  respostas['/api/conversas?'] = LISTA.slice(0, nConversas)
  respostas['/api/conversas/1'] = { ...ABERTA, mensagens: BALOES.slice(0, nBaloes) }
  const w = mount(CaixaDeEntrada, { attachTo: document.body })
  await assentar(w)
  await w.vm.abrir(1)
  await assentar(w)
  return w
}

async function custoDaTecla(w, teclas = TECLAS) {
  const amostras = []
  for (let i = 0; i < teclas; i++) {
    const t = performance.now()
    w.vm.resposta = 'a'.repeat(i + 1)
    await w.vm.$nextTick()
    amostras.push(performance.now() - t)
  }
  return mediana(amostras)
}

const mediana = (xs) => [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)]

/* 🆕 09/12: FOLGA SOB CARGA. Nenhum caso aqui reprova por TEMPO (as medidas
   são régua, não trava); o que caía sob carga era o teto padrão de 5 s do
   vitest -- 'onde mora o custo' monta a Caixa cheia QUATRO vezes. Sozinho
   passa; com a suíte inteira e a VPS carregada, estourava. 60 s por caso. */
describe('O custo de digitar, com a caixa cheia', { timeout: 60000 }, () => {
  beforeEach(() => {
    respostas = estadoPadrao()
    gets = []
  })

  it('a caixa monta com o volume que o atendente tem na frente', async () => {
    const w = await caixaCheia()
    /* ⚠️ A PROVA DO ANDAIME, antes de medir qualquer coisa: andaime que não
       carregou o volume mede o nada e acusa melhora que não existe. */
    expect(w.vm.lista.length).toBe(QUANTAS_CONVERSAS)
    expect(w.vm.aberta.mensagens.length).toBe(QUANTOS_BALOES)
    const nos = w.element.querySelectorAll('*').length
    console.log(`\n   [medida] nos no DOM com a caixa cheia: ${nos}`)
    expect(nos).toBeGreaterThan(500)
  })

  it('MEDE o custo de uma tecla', async () => {
    const w = await caixaCheia()
    const amostras = []
    for (let i = 0; i < TECLAS; i++) {
      const t = performance.now()
      w.vm.resposta = 'a'.repeat(i + 1)
      await w.vm.$nextTick()
      amostras.push(performance.now() - t)
    }
    const med = mediana(amostras)
    const soma = amostras.reduce((a, b) => a + b, 0)
    console.log(
      `   [medida] ${TECLAS} teclas: mediana ${med.toFixed(2)} ms, `
      + `total ${soma.toFixed(0)} ms, pior ${Math.max(...amostras).toFixed(2)} ms`,
    )
    /* Sem limite aqui de propósito: este caso é a RÉGUA, não a trava. A trava
       que reprova antes e passa depois é a de baixo. */
    expect(amostras.length).toBe(TECLAS)
  })

  it('MEDE onde mora o custo: lista ou balões', async () => {
    /* ⚠️ Conversa aberta com UM balão em todos os casos: a tela sem conversa
       aberta esconde o compositor, e aí não há o que digitar. O que varia é só
       o volume. */
    const so1 = await custoDaTecla(await caixaCom(1, 1), 12)
    const soLista = await custoDaTecla(await caixaCom(QUANTAS_CONVERSAS, 1), 12)
    const soBaloes = await custoDaTecla(await caixaCom(1, QUANTOS_BALOES), 12)
    const tudo = await custoDaTecla(await caixaCom(QUANTAS_CONVERSAS, QUANTOS_BALOES), 12)
    console.log(
      `   [medida] mediana por tecla --`
      + ` vazia(1+1): ${so1.toFixed(1)} ms |`
      + ` 100 conversas: ${soLista.toFixed(1)} ms |`
      + ` 60 baloes: ${soBaloes.toFixed(1)} ms |`
      + ` cheia: ${tudo.toFixed(1)} ms`,
    )
    expect(tudo).toBeGreaterThan(0)
  })

  it('🚨 digitar NÃO redesenha a lista de conversas', async () => {
    /* 🚨 ESTA É A TRAVA, e ela NÃO É CRONÔMETRO. Tempo em jsdom varia com a
       máquina e com o coletor de lixo; um limite em milissegundos reprovaria
       sozinho num dia movimentado e passaria num defeito pequeno.

       O que se conta é CHAMADA DE FUNÇÃO: a linha da conversa chama
       `corDaInicial(quem(c))` e `iniciais(quem(c))` uma vez por conversa. Com
       100 conversas na tela, cada redesenho da lista são ~100 chamadas de cada.
       Se digitar redesenhar a lista, o contador sobe; se não redesenhar, fica
       em ZERO. É binário, e é o defeito medido, não o sintoma. */
    const w = await caixaCheia()
    await new Promise((r) => setTimeout(r, 0))

    /* ⚠️ A PRIMEIRA TECLA REDESENHA, E ISSO ESTÁ CERTO -- não é sobra do
       defeito. `temAlgoParaEnviar` é um computed que vira de `false` para
       `true` quando o campo deixa de estar vazio, e é ele que LIGA o botão
       Enviar. O botão tem de ligar. Computed é fronteira de cache: ele avisa a
       tela uma vez, na virada, e não a cada tecla.
       📏 Medido: 200 chamadas nessa virada -- exatamente um redesenho das 100
       linhas (100 × as 2 funções de avatar). */
    chamadasAvatar.length = 0
    w.vm.resposta = 'a'
    await w.vm.$nextTick()
    const naVirada = chamadasAvatar.length

    /* 🚨 E DA SEGUNDA TECLA EM DIANTE, NADA. É aqui que o defeito morava: eram
       200 por tecla, para sempre, enquanto a pessoa escrevia a frase inteira. */
    chamadasAvatar.length = 0
    for (let i = 2; i <= 20; i++) {
      w.vm.resposta = 'a'.repeat(i)
      await w.vm.$nextTick()
    }
    console.log(
      `   [medida] chamadas de avatar: ${naVirada} na 1a tecla (liga o Enviar), `
      + `${chamadasAvatar.length} nas 19 seguintes`,
    )
    expect(chamadasAvatar.length).toBe(0)
  })

  it('⚠️ e a lista AINDA se redesenha quando o dado dela muda', async () => {
    /* 🚨 O CONTRAPESO DA TRAVA DE CIMA, e sem ele a correção seria pior que o
       defeito: parar de redesenhar é fácil demais -- basta congelar a tela.
       Esta trava exige que a lista continue acompanhando o dado. Tela que não
       atualiza é tela que mente. */
    const w = await caixaCheia()
    chamadasAvatar.length = 0

    respostas['/api/conversas?'] = LISTA.map((c) => (
      c.id === 3 ? { ...c, nome_whatsapp: 'Cliente RENOMEADO' } : c
    ))
    await w.vm.carregar({ silencioso: true })
    await assentar(w)

    expect(chamadasAvatar.length).toBeGreaterThan(0)
    expect(w.element.textContent).toContain('Cliente RENOMEADO')
  })

  it('⚠️ o texto digitado continua chegando ao envio', async () => {
    /* 🚨 A PROVA DE QUE O CAMPO NÃO VIROU ENFEITE. O campo saiu para um
       componente; se o texto parar de voltar ao pai, a tela fica bonita e o
       atendente não consegue responder -- que é infinitamente pior do que
       lentidão. */
    const w = await caixaCheia()
    const campo = w.find('textarea')
    expect(campo.exists()).toBe(true)

    await campo.setValue('mensagem digitada de verdade')
    expect(w.vm.resposta).toBe('mensagem digitada de verdade')

    /* E o caminho de volta: o pai escreve, o campo mostra. É o que o rascunho
       e a mensagem rápida fazem. */
    w.vm.resposta = 'posto pelo pai'
    await w.vm.$nextTick()
    expect(w.find('textarea').element.value).toBe('posto pelo pai')
  })

  it('🚨 o campo continua dentro do ESCOPO de estilo da tela', async () => {
    /* 🚨 A ARMADILHA DO `.pilula`, DE NOVO, e nenhum teste de comportamento a
       pega: `<style scoped>` da `CaixaDeEntrada.vue` desenha
       `.compositor .campo__entrada` -- borda, foco, `resize`. Estilo scoped só
       casa com elemento que carrega o atributo de escopo da tela.

       O `textarea` saiu para um componente. O Vue põe o escopo do PAI no
       elemento-raiz do filho, e é por isso que isto funciona -- mas supor e
       conferir não são a mesma coisa: se um dia alguém puser um `<div>` em
       volta do `textarea` no filho, o `textarea` deixa de ser raiz, perde o
       escopo e o campo aparece SEM BORDA em produção, com a suíte verde,
       porque o jsdom não faz layout e não lê CSS.

       📏 O que se afirma: o `textarea` renderizado carrega atributo `data-v-`. */
    const w = await caixaCheia()
    const campo = w.find('textarea')
    const atributos = Object.keys(campo.attributes())
    const escopo = atributos.filter((a) => a.startsWith('data-v-'))
    console.log(`   [medida] atributos de escopo no campo: ${escopo.join(', ') || 'NENHUM'}`)
    expect(escopo.length).toBeGreaterThan(0)
  })

  it('⚠️ o cursor do campo continua ao alcance do pai', async () => {
    /* 🚨 `inserirNoCampo`, `escolherArroba` e o foco ao citar mexem em
       `selectionStart` e `setSelectionRange`. Se o pai receber a INSTÂNCIA do
       componente em vez do `textarea`, nada estoura -- `undefined` em
       `selectionStart` é silencioso -- e o cursor para de funcionar calado. */
    const w = await caixaCheia()
    const el = w.vm.campoResposta
    expect(el).toBeTruthy()
    expect(el.tagName).toBe('TEXTAREA')
    expect(typeof el.setSelectionRange).toBe('function')
  })
})
