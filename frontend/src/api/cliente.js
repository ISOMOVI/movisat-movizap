/* ============================================================================
   Cliente HTTP do MoviZap — o ÚNICO lugar que fala com o backend.
   ----------------------------------------------------------------------------
   Concentra aqui porque três coisas precisam valer para toda requisição, sem
   exceção e sem depender de disciplina:

     1. o token vai no Authorization;
     2. o X-Request-Id da resposta alimenta a barra de status — quando algo dá
        errado, o que se procura no journal é `req=a3f9`, não a tela;
     3. 401 encerra a sessão em UM lugar. Espalhar isso pelas telas é como se
        perde sessão expirada virando tela em branco.
   ============================================================================ */
import { reactive } from 'vue'

const CHAVE_TOKEN = 'movizap.token'

/** Estado que a barra de status observa. Só o cliente escreve aqui. */
export const rede = reactive({
  /** id da última requisição — é o `req a3f9` da barra */
  ultimoReqId: '',
  /** requisições em voo; > 0 mostra o indicador de carregando */
  emVoo: 0,
})

let token = localStorage.getItem(CHAVE_TOKEN) || ''
let aoPerderSessao = () => {}

/** O estado de sessão registra aqui o que fazer quando o backend disser 401. */
export function quandoPerderSessao(fn) {
  aoPerderSessao = fn
}

export function definirToken(novo) {
  token = novo || ''
  if (token) localStorage.setItem(CHAVE_TOKEN, token)
  else localStorage.removeItem(CHAVE_TOKEN)
}

export function temToken() {
  return Boolean(token)
}

/** Erro de API: carrega o status e o req_id para a tela poder mostrá-los. */
export class ErroDeApi extends Error {
  /* 🚨 `detalhe` GUARDA O CORPO ESTRUTURADO. Até 25/08 o cliente lia
     `dados.detail`, e se ele não fosse string virava "Erro 409." -- o corpo
     inteiro era jogado fora. Isso apagava exatamente a informação que faz a
     tela reagir certo: o `+` precisa distinguir "este número não tem
     WhatsApp" de "falhou por outro motivo", e as duas coisas chegam no mesmo
     409. Mensagem para ler; `detalhe` para decidir. */
  constructor(mensagem, status, reqId, detalhe = null) {
    super(mensagem)
    this.name = 'ErroDeApi'
    this.status = status
    this.reqId = reqId
    this.detalhe = detalhe
  }
}

/* 🔵 17/11, TEXTO DELE: 422 sem `motivo` é a validação do servidor recusando o
   corpo (`detail` vem como LISTA), e "Erro 422." não dizia nada a quem atende.
   Foi assim com a D&C Refrigeração (complemento de 60 caracteres). ⚠️ 422 com
   `detail` em TEXTO continua mostrando o texto: ele já é legível. */
function textoDoErroSemMotivo(status) {
  if (status === 422) {
    return 'Há um erro de comunicação entre os servidores, reporte a iago, por favor'
  }
  return `Erro ${status}.`
}

async function pedir(metodo, caminho, corpo, jaRepetiu = false) {
  const cabecalhos = { Accept: 'application/json' }
  if (token) cabecalhos.Authorization = `Bearer ${token}`
  if (corpo !== undefined) cabecalhos['Content-Type'] = 'application/json'

  rede.emVoo += 1
  let resposta
  try {
    resposta = await fetch(caminho, {
      method: metodo,
      headers: cabecalhos,
      body: corpo === undefined ? undefined : JSON.stringify(corpo),
    })
  } catch (e) {
    // rede caiu, backend fora do ar, DNS. Não há req_id: a requisição não chegou.
    rede.emVoo -= 1
    throw new ErroDeApi('Sem resposta do servidor. Verifique a conexão.', 0, '')
  }
  rede.emVoo -= 1

  const reqId = resposta.headers.get('X-Request-Id') || ''
  if (reqId) rede.ultimoReqId = reqId

  // 🚨 Não confiar no código de retorno: o corpo é que diz o que houve.
  // Ler antes de decidir, e nunca supor que veio JSON.
  const texto = await resposta.text()
  let dados = null
  if (texto) {
    try {
      dados = JSON.parse(texto)
    } catch {
      dados = null
    }
  }

  if (resposta.ok) {
    if (dados === null && texto) {
      // 200 com corpo que não é JSON = quase sempre o index.html da SPA
      // devolvido para uma rota de API que não existe.
      throw new ErroDeApi(`Resposta não-JSON em ${caminho}.`, resposta.status, reqId)
    }
    return dados
  }

  /* 🟡 S3, 15/09: o Postgres reinicia no `apt upgrade` e o backend devolve
     503 com `banco_piscou` por ~12 s. Uma segunda chance depois de 3 s cobre
     a janela sem a pessoa precisar fazer nada.

     🚨 SÓ GET, E SÓ UMA VEZ. Repetir POST reenviaria mensagem para cliente --
     erro na tela é muito melhor que mensagem duplicada no WhatsApp de alguém.
     E uma vez só: se em 3 s não voltou, quem decide esperar mais é a pessoa. */
  if (resposta.status === 503 && dados && dados.banco_piscou
      && metodo === 'GET' && !jaRepetiu) {
    await new Promise((r) => setTimeout(r, 3000))
    return pedir(metodo, caminho, corpo, true)
  }

  if (resposta.status === 401) {
    definirToken('')
    aoPerderSessao()
  }

  const detalhe = dados && dados.detail ? dados.detail : `Erro ${resposta.status}.`
  const ehTexto = typeof detalhe === 'string'
  throw new ErroDeApi(
    // Corpo estruturado costuma trazer `motivo`: é ele que a pessoa lê.
    ehTexto ? detalhe : (detalhe.motivo || textoDoErroSemMotivo(resposta.status)),
    resposta.status,
    reqId,
    ehTexto ? null : detalhe,
  )
}

/* Busca um arquivo protegido e devolve um Blob.

   🚨 NÃO DÁ PARA USAR <img src="/api/midia/1/ver">. O token vive no cabeçalho
   Authorization, e o navegador não manda cabeçalho em `src` -- a imagem
   voltaria 401 e o atendente veria um ícone quebrado sem explicação. Por isso
   o binário vem por fetch e vira object URL. */
export async function pedirBlob(caminho) {
  const cabecalhos = {}
  if (token) cabecalhos.Authorization = `Bearer ${token}`

  rede.emVoo += 1
  let resposta
  try {
    resposta = await fetch(caminho, { headers: cabecalhos })
  } catch {
    rede.emVoo -= 1
    throw new ErroDeApi('Sem resposta do servidor.', 0, '')
  }
  rede.emVoo -= 1

  if (resposta.status === 401) {
    definirToken('')
    aoPerderSessao()
  }
  if (!resposta.ok) {
    throw new ErroDeApi(`Não consegui buscar o arquivo (${resposta.status}).`,
                        resposta.status, '')
  }
  return await resposta.blob()
}

/* 🆕 09/12: envio com ARQUIVO (multipart). O navegador põe o `Content-Type`
   com o boundary sozinho -- por isso este caminho não passa pelo `pedir`, que
   força JSON. Usado pela Movimentação de contratos (migrada do FPSL). */
export async function enviarFormulario(caminho, formulario, metodo = 'POST') {
  const cabecalhos = { Accept: 'application/json' }
  if (token) cabecalhos.Authorization = `Bearer ${token}`
  rede.emVoo += 1
  let resposta
  try {
    resposta = await fetch(caminho, { method: metodo, headers: cabecalhos, body: formulario })
  } catch {
    rede.emVoo -= 1
    throw new ErroDeApi('Sem resposta do servidor. Verifique a conexão.', 0, '')
  }
  rede.emVoo -= 1
  const reqId = resposta.headers.get('X-Request-Id') || ''
  const texto = await resposta.text()
  let dados = null
  try { dados = texto ? JSON.parse(texto) : null } catch { dados = null }
  if (resposta.ok) return dados
  if (resposta.status === 401) { definirToken(''); aoPerderSessao() }
  const detalhe = dados && dados.detail ? dados.detail : `Erro ${resposta.status}.`
  throw new ErroDeApi(typeof detalhe === 'string' ? detalhe : (detalhe.motivo || `Erro ${resposta.status}.`),
                      resposta.status, reqId, typeof detalhe === 'string' ? null : detalhe)
}

export const api = {
  get: (caminho) => pedir('GET', caminho),
  post: (caminho, corpo) => pedir('POST', caminho, corpo ?? {}),
  put: (caminho, corpo) => pedir('PUT', caminho, corpo ?? {}),
  del: (caminho) => pedir('DELETE', caminho),
}

/* 🔵 Pedido dele em 15/09, pelo caso da Aline: um journal de erro de BOTÃO
   pra eu conseguir olhar depois, sem precisar de print na hora.

   🚨 DISPARA E ESQUECE, DE PROPÓSITO. Isto é chamado de DENTRO do `catch` de
   uma ação que já falhou -- se o relato também falhar (rede caiu), não pode
   virar um segundo erro por cima do primeiro. */
/* 🚨 `alvoId` entrou em 16/10: sem o id do que a ação tentou mexer, o journal
   registra que falhou e não deixa descobrir em QUE falhou. Opcional porque a
   maioria das ações não tem alvo. */
export function relatarErroDeBotao(acao, erro, conversaId = null, alvoId = null) {
  const mensagem = erro instanceof ErroDeApi ? erro.message : String(erro?.message || erro)
  api.post('/api/erros/frontend', {
    acao,
    mensagem: mensagem.slice(0, 500),
    url: window.location.pathname,
    conversa_id: conversaId,
    alvo_id: alvoId,
  }).catch(() => {
    // Se até relatar falhar, não há mais nada a fazer daqui.
  })
}
