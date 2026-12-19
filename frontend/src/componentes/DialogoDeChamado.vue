<script setup>
/* ============================================================================
   O CARD DE PIPELINE ABERTO — chamado, treinamento, pós-venda
   ----------------------------------------------------------------------------
   🔵 Ele, 05/11: *"nessa coluna não são OS ainda, somente o CARD mesmo, com
   OBS, etc"* · *"ter o botão de 'Finalizar Chamado' e daí vai perguntar
   'Resolvido' ou 'Não resolvido'"* · *"um botão de 'abrir conversa'"*.

   🚨 COMPONENTE, E NÃO UMA SEGUNDA CÓPIA: a coluna `Chamados` e as abas de
   Pós-venda usam o mesmo diálogo. Duplicar o markup faria a correção seguinte
   ter de ser lembrada em dois lugares — e é assim que uma delas apodrece.

   🚨 UMA LEITURA DAQUI VAI AO ERP, E SÓ UMA, desde 19/11: a ficha da OS do
   card, quando ele tem OS. 🔵 Pedido dele: *"faltam trazer os dados das OS
   para os cards, no menu da direita do card aberto"* · *"igual os cards que
   são de OS do operacional"*.

   ⚠️ E ELA É SEPARADA DA OUTRA de propósito: a `/chamado/{id}` lê o nosso
   banco e não pode devolver 502 por falha de terceiro, então uma falha do
   Harmonit não pode levar o diálogo inteiro junto. São dois estados de
   carregamento e dois de erro, e o da OS é dito na própria caixa dela.

   ⚠️ O DIÁLOGO DECLARA O PRÓPRIO TETO: a `.modal__caixa` da casa impõe
   `max-width: 420px`, e teto não se vence com especificidade — só
   redeclarando. Foi o defeito que ele apontou três vezes em 05/11, e aqui ele
   voltaria inteiro, porque o `.painel__dialogo` da tela da Operação é
   `scoped` e não alcança este componente.
   ============================================================================ */
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api, ErroDeApi } from '../api/cliente.js'
/* 🚨 O HELPER COMPARTILHADO, e nao um `<a href>` cru: link cru nao leva o
   cabecalho de sessao, e o 401 abria uma aba em branco EM SILENCIO. O
   `util/baixar.js` existe porque o mesmo defeito apareceu em tres telas. */
import { baixarArquivo } from '../util/baixar.js'
import BalaoDeRecado from './BalaoDeRecado.vue'
import GerarOsDoChamado from './GerarOsDoChamado.vue'
import GerarVenda from './GerarVenda.vue'
import RegistrarCompra from './RegistrarCompra.vue'
import ChecklistFinanceiroCard from './ChecklistFinanceiroCard.vue'
import { sessao } from '../estado/sessao.js'

const props = defineProps({
  card: { type: Object, required: true },
  /* ⚠️ O rótulo do botão é da TELA, não do componente: na Operação ele é
     *"Finalizar Chamado"*, palavra dele; numa aba de Pós-venda, "chamado" não
     diz nada. */
  rotuloFinalizar: { type: String, default: 'Finalizar Chamado' },
  /* 🚨 QUAL PAINEL ABRIU ESTE DIÁLOGO. A `PainelAba.vue` serve QUATRO telas
     (`PNL_1.2`, `PNL_1.3`, `PNL_1.4`, `PNL_1.5`), e a pergunta nova do
     "Finalizar" é só da etapa 888 do Contratual. Sem isto a condição seria o
     número da etapa sozinho, e no dia em que outra aba tivesse uma etapa 888 a
     pergunta apareceria onde não deve.
     ⚠️ Vazio é o caso da Operação, que monta este diálogo direto e não tem
     aba de pipeline nenhuma. */
  aba: { type: String, default: '' },
})
const emit = defineEmits(['fechar', 'mudou'])

/* ===========================================================================
   A FICHA DO TÉCNICO — o botão "Enviar para ficha" do card de credenciamento

   🔵 Dele, 04/12: *"via botão do card aberto, um modal em tela pode rodar
   comparação no ato, se tiver em branco nada faz com o campo da ficha
   interna"* · *"se não tiver cadastrado ja para e avisa operador"* · *"acho
   mais seguro e temos o log de quando o operador enviou os dados e escolheu
   isso"*.

   🚨 NENHUMA TELA ESCREVE NA FICHA SEM MOSTRAR O DIFF ANTES. Era isto que
   faltava: a `FichaDoTecnico.vue` despejava a sugestão no formulário em
   silêncio, e o card do painel não tinha caminho nenhum.
   =========================================================================== */
const fichaDoTecnico = ref(null)      // o diff que o servidor devolveu
const abrindoFicha = ref(false)
const gravandoFicha = ref(false)
const erroDaFicha = ref('')
const marcados = ref(new Set())
const caixaDaFicha = ref(null)
/* ⚠️ Aviso PRÓPRIO, e não o do painel: este componente serve cinco telas
   (`PNL_1.1` a `PNL_1.5`) e nenhuma delas pode depender do estado da outra. */
const gravouNaFicha = ref('')

/* 🚨 SÓ CARD DE FORMULÁRIO TEM O BOTÃO. Card de OS não tem solicitação, e
   oferecer o botão ali seria a tela prometendo o que não existe. */
const temFichaDeTecnico = computed(
  () => !!(props.card && props.card.solicitacao_id))

/* ⚠️ "o que muda" conta campo E preço: são duas listas na resposta porque
   gravam em tabelas diferentes, mas para quem olha é uma só decisão. */
const mudancasDaFicha = computed(() => {
  const d = fichaDoTecnico.value
  if (!d) return []
  return [...(d.campos || []), ...(d.precos || [])].filter((c) => c.muda)
})

async function abrirFichaDoTecnico() {
  if (!props.card) return
  abrindoFicha.value = true
  erroDaFicha.value = ''
  fichaDoTecnico.value = null
  try {
    const d = await api.get(
      `/api/paineis/operacao/chamado/${props.card.id}/ficha-do-tecnico`)
    fichaDoTecnico.value = d
    /* 🔵 *"se tiver em branco nada faz"*: o que não muda nem entra marcado, e
       o que muda nasce marcado -- o operador desmarca o que não quiser, em vez
       de ter de marcar dezesseis. */
    marcados.value = new Set(
      [...(d.campos || []), ...(d.precos || [])]
        .filter((c) => c.muda).map((c) => c.campo))
  } catch (e) {
    erroDaFicha.value = e instanceof ErroDeApi
      ? e.message : 'Não consegui ler a comparação.'
  } finally {
    abrindoFicha.value = false
  }
}

function alternarCampo(campo) {
  const s = new Set(marcados.value)
  if (s.has(campo)) s.delete(campo)
  else s.add(campo)
  marcados.value = s
}

function fecharFichaDoTecnico() {
  fichaDoTecnico.value = null
  erroDaFicha.value = ''
  marcados.value = new Set()
}

async function gravarFichaDoTecnico() {
  if (!props.card || !marcados.value.size) return
  gravandoFicha.value = true
  erroDaFicha.value = ''
  try {
    const r = await api.post(
      `/api/paineis/operacao/chamado/${props.card.id}/ficha-do-tecnico`,
      { campos: [...marcados.value] })
    /* 🚨 A TELA DIZ O QUE O SERVIDOR GRAVOU, não o que ela pediu. Se um campo
       não entrou, quem olha tem de ver isso -- é a régua `M12`. */
    gravouNaFicha.value = r.gravados === 1
      ? 'Gravei 1 campo na ficha do técnico.'
      : `Gravei ${r.gravados} campos na ficha do técnico.`
    fecharFichaDoTecnico()
  } catch (e) {
    erroDaFicha.value = e instanceof ErroDeApi
      ? e.message : 'Não consegui gravar na ficha.'
  } finally {
    gravandoFicha.value = false
  }
}

const router = useRouter()
const caixa = ref(null)
const ficha = ref(null)
const lendo = ref(false)
const erro = ref('')
const perguntandoDesfecho = ref(false)
const finalizando = ref(false)
/* 🆕 10/12 (F14): o "Gerar OS" do Finalizar, na Operação. O `virou_os` é
   gravado pelo SERVIDOR quando a OS nasce; aqui só se relê o card. */
const gerandoOs = ref(false)
/* 🆕 15/12, dele: *"para a coluna de comprado e botão final de vincular a compra a qual item do
   inventário, adicionar comprovante e depois entra como gasto no financeiro"*. O botão existe SÓ no
   painel Compras e SÓ com o card na coluna Comprado (o servidor confere de novo). */
const ABA_DE_COMPRAS = 'PNL_1.7'
const registrandoCompra = ref(false)
async function aoRegistrarCompra() {
  await carregarFicha()
  emit('mudou')
}
async function aoGerarOs() {
  perguntandoDesfecho.value = false
  await carregarFicha()
  emit('mudou')
}
const movendo = ref(false)
const recado = ref('')
const enviandoRecado = ref(false)
const erroDoRecado = ref('')

/* 🚨 ESTADO PRÓPRIO DA OS, e não o `lendo`/`erro` do diálogo: a leitura do
   Harmonit falha sozinha, e misturar os dois faria uma falha do ERP apagar o
   card inteiro -- que é lido do nosso banco e estava certo. */
const fichaDaOs = ref(null)
const lendoOs = ref(false)
const erroDaOs = ref('')
const temaAberto = ref('descricao')

/* ==========================================================================
   A ETAPA 888 DO CONTRATUAL — 🔵 D1 e D8 dele, 23/11
   ==========================================================================
   🔵 *"o botão 'Finalizar' do card de 'Assinado' pergunta se há termo para
   gerar OS e em caso de não, ele continua o fluxo local. Em caso de 'Sim' abre
   o modal"* (19/11) · 🔵 **D1**: o "Não" grava `resolvido` e o "Sim" grava
   `virou_os` · 🔵 **D8**: o caminho é o **C**, aba nova, e não o modal.

   🚨 **POR QUE NÃO É `final`.** Medido em 23/11 no `pipeline_etapa`: a 888
   (Assinado) é `final = true`, MAS a 889 (Não assinado) e a 890 (Desistiu de
   cancelar) também são. Condicionar por "etapa final" levaria a pergunta do
   termo para duas colunas onde ela não faz sentido nenhum.

   🚨 **POR QUE A ABA ENTRA NA CONDIÇÃO.** O número 888 é um id de
   `pipeline_etapa`, não um conceito. A aba é quem diz que estamos no
   Contratual, e as duas juntas é o que a D1 descreve.

   ⚠️ **E POR QUE AS OUTRAS ETAPAS NÃO MUDAM.** Medido: os cards 1500 e 2241
   estão na etapa 885 com `desfecho = virou_os`, e o 2588 na 885 com
   `resolvido`. O "Finalizar" já é usado fora da 888, e trocar o texto para
   todos reescreveria o significado de três cards reais. */
const ETAPA_ASSINADO = 888
const ABA_DO_CONTRATUAL = 'PNL_1.5'

/* 🚨 O ENDEREÇO PÚBLICO DO FPSL, lido em 23/11 do nginx
   (`/etc/nginx/sites-available/fpsl.conf`: `server_name fpsl.movisat.com.br`).
   ⚠️ **NÃO é o `FPSL_BASE_URL` do `.env`**, que vale `http://127.0.0.1:8004`:
   aquele é o endereço servidor-a-servidor da ponte, e o navegador de quem usa
   a tela não o alcança. Esta constante mora aqui, e não em configuração,
   porque este app não tem `VITE_*` nem rota de config que o frontend leia --
   medido hoje. No dia em que houver um segundo ambiente, isto vira campo do
   servidor, e a trava do `contratual_termo_os_2311.teste.js` avisa. */
const URL_DO_FPSL_OPERACOES = 'https://fpsl.movisat.com.br/painel/operacoes'
/* 🔵 02/12 -- A TELA DO FPSL ONDE O TERMO SE SOBE. Medida, nao adivinhada:
   `/painel/gerar-os` e a *"Gerar OS por contrato"*, a unica do FPSL que recebe
   o PDF do contrato e gera a OS (`frontend/gerar_os.html`, campo
   `arquivo accept="application/pdf"`). A `/painel/operacoes` que o Contratual
   usa e outra coisa: ela LISTA operacoes.
   ⚠️ Se ele quiser outra tela, muda esta linha e mais nada. */
const URL_DO_FPSL_GERAR_OS = 'https://fpsl.movisat.com.br/painel/gerar-os'
const ABA_DO_FINANCEIRO = 'PNL_1.4'

const observacoes = computed(() => ficha.value?.observacoes || [])

/* 🔵 27/11, ele: *"quem ve usa tudo"* · *"pode subir tudo"*.

   🚨 **A FICHA JA TRAZIA ISTO E A TELA NAO DESENHAVA.**
   `chamado.anexos` sao os arquivos que a pessoa anexou NO FORMULARIO. Eles
   chegavam ao servidor, ficavam em `formulario_arquivo`, apareciam na
   `FRM_1.1` -- e no card nao havia sinal deles. Campo que o servidor devolve e
   a tela nunca mostra e dado inalcancavel.

   ⚠️ SAO DUAS PASTAS E DUAS ROTAS: `formulario_arquivo` (o envio) e
   `os_observacao_arquivo` (o que alguem juntou numa observacao). Trocar uma
   pela outra da 404. */
const anexosDoFormulario = computed(() => ficha.value?.chamado?.anexos || [])
const baixandoAnexo = ref(null)
const erroDoAnexo = ref('')

/* ⚠️ KB e MB com uma casa, porque o que a pessoa decide com este numero e
   *"vale abrir agora ou espero o wi-fi"*. Byte cru nao responde isso. */
function tamanhoLegivel(bytes) {
  const n = Number(bytes) || 0
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${Math.round(n / 1024)} KB`
  return `${(n / 1024 / 1024).toFixed(1)} MB`
}

async function baixarAnexoDoFormulario(anexo) {
  const sid = ficha.value?.chamado?.solicitacao_id
  if (!anexo || !sid) return
  baixandoAnexo.value = anexo.id
  erroDoAnexo.value = ''
  try {
    await baixarArquivo(`/api/solicitacoes/${sid}/arquivo/${anexo.id}`,
                        anexo.nome_original || 'anexo')
  } catch (e) {
    /* 🚨 A FALHA E DITA. Esta pasta nao tem backup: 410 acontece, e a tela
       precisa dizer *"o arquivo nao esta mais aqui"* em vez de nao fazer
       nada. */
    erroDoAnexo.value = e?.message || 'Nao consegui baixar este anexo.'
  } finally {
    baixandoAnexo.value = null
  }
}
const etapas = computed(() => ficha.value?.etapas || [])
const etapaAtual = computed(() => ficha.value?.card?.etapa_id ?? null)
const podeRegistrarCompra = computed(() => props.aba === ABA_DE_COMPRAS
  && ((etapas.value.find((e) => e.id === etapaAtual.value) || {}).titulo || '').trim().toLowerCase() === 'comprado')

/* ⚠️ A FICHA PRIMEIRO, O CARD DEPOIS: a ficha é o retrato fresco (ela é relida
   a cada passagem de etapa), mas ela chega por rede e o botão existe antes
   dela. Sem o `props.card` o diálogo mostraria a pergunta ERRADA pelo tempo da
   leitura -- e tela que muda de texto sozinha é a `M12`. */
/* 🔵 02/12, dele: *"No financeiro, depois de abrir a outra aba do FPSL para
   subir o termo, abrir na tela do Movizap uma caixa de dialogo que pergunta: 'O
   termo foi enviado pelo painel?'"*.

   🚨 **A ORDEM E INVERTIDA EM RELACAO AO CONTRATUAL, e e o pedido dele.** La
   a pergunta vem ANTES de abrir o FPSL e o "Sim" grava no mesmo clique; aqui
   ela vem DEPOIS, porque e sobre o que a pessoa acabou de fazer la. Por isso
   abrir o FPSL nao escreve nada -- abrir e navegar -- e e o retorno que
   pergunta.

   ⚠️ FECHAR SEM RESPONDER NAO GRAVA NADA: o card fica como estava e a
   pergunta volta no proximo clique. Gravar algo no fechamento seria decidir
   pela pessoa que nao decidiu. */
/* 🔵 02/12 -- PARA ONDE O CARD ANDOU ao ser finalizado (migracao 125).
   🚨 A tela TEM de dizer isso: o `emit('mudou')` redesenha o quadro e o card
   aparece noutra coluna. Sem a frase, ele "pula" sem explicacao -- e card que
   se move sozinho e indistinguivel de defeito. */
const andouPara = ref(null)
const perguntandoTermoEnviado = ref(false)
const respondendoTermo = ref(false)
const cardGerado = ref(null)
const ehDoFinanceiro = computed(() => props.aba === ABA_DO_FINANCEIRO)
/* 🆕 18/12 (lista dele de 17/12, aba Financeiro; migração 161).
   · "Concluir" na "Nova solicitação" leva o card para "Aguardando Datascope +
     Oficina";
   · na coluna "Dados corretos" o "Finalizar" só confirma e o card vai para
     "Atendimento feito" (desfecho `resolvido`, o mesmo de sempre).
   🚨 PELO TÍTULO, nunca pelo id: o id é o que mente quando alguém recadastra a
   coluna. Sem a coluna de destino o "Concluir" não aparece, em vez de oferecer
   um gesto que falha. */
const ETAPA_NOVA_SOLICITACAO = 'Nova solicitação'
const ETAPA_DATASCOPE_OFICINA = 'Aguardando Datascope + Oficina'
const ETAPA_DADOS_CORRETOS = 'Dados corretos'
const tituloDaEtapaAtual = computed(
  () => ((etapas.value.find((e) => e.id === etapaAtual.value) || {}).titulo || '').trim())
const etapaDeConcluir = computed(
  () => etapas.value.find((e) => (e.titulo || '').trim() === ETAPA_DATASCOPE_OFICINA) || null)
const podeConcluir = computed(() => ehDoFinanceiro.value && !props.card.desfecho
  && tituloDaEtapaAtual.value === ETAPA_NOVA_SOLICITACAO
  && (props.card.titulo === 'Venda de Equipamento' || !!etapaDeConcluir.value))
const finalizaConfirmando = computed(
  () => ehDoFinanceiro.value && tituloDaEtapaAtual.value === ETAPA_DADOS_CORRETOS)

/* 🆕 18/12 (item 30 d, mockup aprovado): o caminho da COMPRA DE EQUIPAMENTO.
   · Contratual, card do formulário `compra-de-equipamento`: "Venda lançada"
     pede o PDF da venda, finaliza o card e abre o chamado na Operação;
   · Operação, chamado "Compra de equipamento": "Gerar Venda" (modal próprio,
     a regra é a do perfil Venda do FPSL) no lugar do "Gerar OS";
   · Financeiro, card "Venda de Equipamento": o "Concluir" vai DIRETO para
     "Atendimento feito" (os outros vão para "Aguardando Datascope + Oficina").
   A regra de cada gesto mora em `movizap/venda_equipamento.py`. */
const SLUG_DA_COMPRA = 'compra-de-equipamento'
const TITULO_DO_CHAMADO_DE_COMPRA = 'Compra de equipamento'
const TITULO_DA_VENDA_NO_FINANCEIRO = 'Venda de Equipamento'
const ehCompraNoContratual = computed(() => props.aba === ABA_DO_CONTRATUAL
  && !props.card.desfecho && props.card.slug === SLUG_DA_COMPRA)
const ehChamadoDeCompra = computed(() => !props.aba && !props.card.desfecho
  && props.card.titulo === TITULO_DO_CHAMADO_DE_COMPRA)
const ehVendaNoFinanceiro = computed(() => ehDoFinanceiro.value
  && props.card.titulo === TITULO_DA_VENDA_NO_FINANCEIRO)
const gerandoVenda = ref(false)
const lancandoVenda = ref(false)
const pdfDaVenda = ref(null)
const enviandoVenda = ref(false)
const erroDaVenda = ref('')
const vendaLancada = ref('')
function escolherPdfDaVenda(evento) {
  pdfDaVenda.value = (evento.target.files || [])[0] || null
  erroDaVenda.value = ''
}
/* ⚠️ `fetch` cru com `FormData`, como o anexo da observação: definir o
   `Content-Type` na mão quebraria o upload em silêncio. */
async function confirmarVendaLancada() {
  if (!pdfDaVenda.value) { erroDaVenda.value = 'Anexe o PDF da venda.'; return }
  enviandoVenda.value = true
  erroDaVenda.value = ''
  try {
    const forma = new FormData()
    forma.append('arquivo', pdfDaVenda.value)
    const r = await fetch(`/api/paineis/contratual/chamado/${props.card.id}/venda-lancada`,
      { method: 'POST',
        headers: { Authorization: `Bearer ${localStorage.getItem('movizap.token')}` },
        body: forma })
    let corpo = null
    try { corpo = JSON.parse(await r.text()) } catch { corpo = null }
    if (!r.ok) throw new Error((corpo && corpo.detail) || `Falha ao lançar a venda (${r.status}).`)
    andouPara.value = corpo?.andou_para || null
    vendaLancada.value = 'Venda lançada: o pedido foi para Chamados, na Operação.'
    lancandoVenda.value = false
    pdfDaVenda.value = null
    await carregarFicha()
    emit('mudou')
  } catch (e) {
    erroDaVenda.value = e.message || 'Não consegui lançar a venda.'
  } finally {
    enviandoVenda.value = false
  }
}
async function aoGerarVenda() {
  perguntandoDesfecho.value = false
  await carregarFicha()
  emit('mudou')
}
/* O "Concluir" do Financeiro: a venda finaliza, o resto anda para a coluna. */
async function concluir() {
  if (ehVendaNoFinanceiro.value) return finalizar('resolvido')
  return mover(etapaDeConcluir.value.id)
}
/* ⚠️ O par de ponteiros vem da ficha, nao do card: o card da coluna sabe de
   onde VEIO (`origem_card_id`), e so a ficha sabe o que ele GEROU -- isso se
   descobre com uma consulta, e consulta por card fechado seria N por quadro. */
const par = computed(() => ficha.value?.par || {})

async function responderTermoEnviado(enviado) {
  if (respondendoTermo.value) return
  respondendoTermo.value = true
  erro.value = ''
  try {
    const r = await api.post(
      `/api/paineis/financeiro/chamado/${props.card.id}/termo-enviado`,
      { enviado })
    cardGerado.value = r.card_gerado || null
    perguntandoTermoEnviado.value = false
    await carregarFicha()
    emit('mudou')
  } catch (e) {
    erro.value = e instanceof ErroDeApi
      ? e.message : 'Nao deu para registrar a resposta.'
  } finally {
    respondendoTermo.value = false
  }
}

/* ⚠️ Trocar de card limpa a pergunta e o aviso: reaproveitar o estado faria
   o modal abrir no card B dizendo que o card A gerou uma tarefa. */
watch(() => props.card.id, () => {
  perguntandoTermoEnviado.value = false
  cardGerado.value = null
  andouPara.value = null
})

const perguntaDoTermo = computed(() =>
  props.aba === ABA_DO_CONTRATUAL
  && (etapaAtual.value ?? props.card?.etapa_id ?? null) === ETAPA_ASSINADO)

/* 🚨 OS MESMOS QUATRO TEMAS DA OPERAÇÃO, na mesma ordem e com os mesmos
   títulos: é o *"igual os cards que são de OS do operacional"* dele. O que
   muda é UMA linha -- o Agendamento, que lá acende pela situação 1316 do ERP e
   aqui não pode: 🚨 o card de uma aba tem `situacao_id` NULO de propósito (é
   esse nulo que o mantém fora do arrasto para o Harmonit). Então aqui ele
   acende pelo que a ficha respondeu, que é a única fonte que esta tela tem.

   ⚠️ VAZIO É DITO, nunca deixado em branco: caixa branca parece defeito. */
const temas = computed(() => {
  const f = fichaDaOs.value
  return [
    {
      chave: 'descricao',
      titulo: 'Descrição da OS',
      resumo: f ? (f.descricao || 'sem descrição escrita') : '…',
      texto: f?.descricao || null,
      vazio: !!f && !f.descricao,
      ligado: true,
    },
    {
      chave: 'solucao',
      titulo: 'Solução técnica',
      resumo: f ? (f.solucao_tecnica || 'sem solução técnica escrita') : '…',
      texto: f?.solucao_tecnica || null,
      vazio: !!f && !f.solucao_tecnica,
      ligado: true,
    },
    {
      chave: 'chamado',
      titulo: 'Dados do chamado',
      resumo: f
        ? (f.chamado
            ? `${f.chamado.formulario} · ${f.chamado.respostas.length} campos`
              + (f.chamado.anexos ? ` · ${f.chamado.anexos} anexo(s)` : '')
            : 'esta OS não veio de formulário')
        : '…',
      respostas: f?.chamado?.respostas || [],
      vazio: !!f && !f.chamado,
      ligado: true,
    },
    {
      chave: 'agendamento',
      titulo: 'Agendamento',
      ligado: !!f?.tem_agendamento,
      resumo: f
        ? (f.tem_agendamento
            ? `${f.agendamentos.length} compromisso(s)`
            : 'nenhum compromisso nesta OS')
        : '…',
      agendamentos: f?.agendamentos || [],
      vazio: !!f && !f.tem_agendamento,
    },
  ]
})

/* 🔵 25/11 — O TERMO POSTO A MAO (migração 120).
   📏 A razão, medida: o quadro do Contratual tem 6 cards e nenhum com termo,
   porque os seis são solicitações SEM OS -- e o termo não é campo da OS, é
   extraído de dentro dela. Ele: *"o operador coloca a mão no card, pois só
   depois de assinado que ele será gerado oficialmente"*.
   ⚠️ O campo só existe no Contratual, pela `aba` que o diálogo já recebe. */
const termo = ref(props.card.termo || '')
const salvandoTermo = ref(false)
const erroDoTermo = ref('')

/* 🚨 SÓ quando o número é do OPERADOR. Com a OS no card o termo é o oficial e
   não se digita por cima: deixar o campo editável ali faria a tela prometer
   uma escrita que a regra do servidor ignora (`M12`). */
const podePorTermo = computed(() =>
  props.aba === ABA_DO_CONTRATUAL && !props.card.numero_os)

/* ⚠️ Reabrir o diálogo em outro card tem de trazer o número DAQUELE card. */
watch(() => props.card.id, () => {
  termo.value = props.card.termo || ''
  erroDoTermo.value = ''
})

async function salvarTermo() {
  if (salvandoTermo.value) return
  salvandoTermo.value = true
  erroDoTermo.value = ''
  try {
    await api.post(`/api/paineis/operacao/chamado/${props.card.id}/termo`,
                   { termo: termo.value.trim() })
    /* `mudou` para o quadro reler: o card fechado mostra o termo na linha 1, e
       sem reler ele continuaria com o número antigo até a próxima abertura. */
    emit('mudou')
  } catch (e) {
    erroDoTermo.value = e instanceof ErroDeApi
      ? e.message : 'Não consegui salvar o número do termo.'
  } finally {
    salvandoTermo.value = false
  }
}

function quando(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit',
                                     hour: '2-digit', minute: '2-digit' })
}

async function carregarFicha() {
  lendo.value = true
  erro.value = ''
  try {
    ficha.value = await api.get(
      `/api/paineis/operacao/chamado/${props.card.id}`)
  } catch (e) {
    erro.value = e instanceof ErroDeApi
      ? e.message : 'Não deu para ler este card agora.'
  } finally {
    lendo.value = false
  }
}

/* 🚨 `requestAnimationFrame` e não `nextTick`: o `nextTick` do Vue resolve
   antes de o navegador pintar, e `focus()` num elemento ainda não pintado não
   move o foco. */
function focar() {
  requestAnimationFrame(() => {
    if (caixa.value && typeof caixa.value.focus === 'function') {
      caixa.value.focus()
    }
  })
}

/* 🚨 A OS SÓ É PEDIDA SE O CARD TIVER OS, e o número sai do CARD no servidor:
   o chamado de verdade não tem OS, e pedir por ele seria um 404 por desenho.
   ⚠️ 404 aqui é *"este card não tem OS"* e não é erro de tela: o diálogo
   simplesmente não mostra a caixa. */
async function carregarOs() {
  fichaDaOs.value = null
  erroDaOs.value = ''
  if (!props.card?.numero_os) return
  lendoOs.value = true
  try {
    fichaDaOs.value = await api.get(
      `/api/paineis/operacao/chamado/${props.card.id}/os`)
  } catch (e) {
    /* 🚨 ERRO, NÃO CAIXA VAZIA: ficha vazia é indistinguível de OS sem dados,
       e quem lê concluiria que não há o que ver. */
    erroDaOs.value = e instanceof ErroDeApi
      ? e.message : 'Não deu para ler a OS no Harmonit agora.'
  } finally {
    lendoOs.value = false
  }
}

onMounted(async () => {
  focar()
  await Promise.all([carregarFicha(), carregarOs()])
})

watch(() => props.card?.id, async (novo, velho) => {
  if (novo && novo !== velho) {
    perguntandoDesfecho.value = false
    recado.value = ''
    temaAberto.value = 'descricao'
    await Promise.all([carregarFicha(), carregarOs()])
  }
})

/* 🔵 *"Resolvido"* ou *"Não resolvido"* -- e, na etapa 888 do Contratual,
   *"Não"* ou *"Sim"* (D1, 23/11), com os MESMOS dois desfechos.
   🚨 Os dois SÓ MARCAM — decisão dele: *"só marca; a OS é pelo Operação"*.
   Nada escreve no ERP, e é isso que torna o botão reversível.
   ⚠️ Nem o *"Sim"*: abrir o FPSL é NAVEGAR, não escrever. A OS continua
   nascendo pelas mãos de quem chega lá. */
async function finalizar(desfecho) {
  finalizando.value = true
  erro.value = ''
  try {
    const r = await api.post(
      `/api/paineis/operacao/chamado/${props.card.id}/finalizar`, { desfecho })
    /* ⚠️ Vem NULO quando o card nao andou -- e isso e o normal em quem ja
       estava numa coluna final (*Comprado*, *Assinado*). Nulo nao desenha
       aviso, em vez de desenhar "andou para null". */
    andouPara.value = r?.andou_para || null
    perguntandoDesfecho.value = false
    await carregarFicha()
    emit('mudou')
  } catch (e) {
    erro.value = e instanceof ErroDeApi
      ? e.message : 'Não deu para finalizar.'
  } finally {
    finalizando.value = false
  }
}

async function reabrir() {
  finalizando.value = true
  try {
    const r = await api.post(
      `/api/paineis/operacao/chamado/${props.card.id}/reabrir`)
    /* ⚠️ Reabrir DESANDA o passo, entao a frase tambem muda de direcao. */
    andouPara.value = r?.voltou_para
      ? { ...r.voltou_para, voltou: true } : null
    await carregarFicha()
    emit('mudou')
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não deu para reabrir.'
  } finally {
    finalizando.value = false
  }
}

/* 🔵 11/11: apagar observação. Apaga **qualquer pessoa com o painel**
   (decisão dele) e **sem janela de tempo**. ⚠️ O conteúdo só o owner vê, e quem
   esconde é o servidor -- aqui só se decide o botão. */
const souOwner = computed(() => Boolean(sessao.usuario?.owner))

async function apagarRecado(recado) {
  if (!recado) return
  erro.value = ''
  try {
    await api.post(`/api/paineis/operacao/observacao/${recado.id}/apagar`, {})
    await carregarFicha()
    emit('mudou')
  } catch (e) {
    erro.value = e instanceof ErroDeApi
      ? e.message : 'Não consegui excluir esta observação.'
  }
}

/* ⚠️ Mover aqui NÃO fala com o Harmonit — rota separada, de propósito: a
   `/operacao/mover` grava `situacaoId` no ERP, e um card de pipeline não tem
   situação para gravar. Duas rotas é o que impede o caminho errado. */
async function mover(paraEtapa) {
  const destino = Number(paraEtapa)
  if (!destino || destino === etapaAtual.value) return
  movendo.value = true
  erro.value = ''
  try {
    await api.post(`/api/paineis/operacao/chamado/${props.card.id}/mover`,
                   { para_etapa: destino })
    await carregarFicha()
    emit('mudou')
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não deu para mover.'
  } finally {
    movendo.value = false
  }
}

/* 🚨 ABRIR CONVERSA É UM `router.push`, E NADA MAIS — o padrão já existe e está
   em uso na ficha do cliente (`Clientes.vue`): a Caixa de Entrada lê `?numero=`
   e resolve os três casos sozinha (uma conversa achada abre; nenhuma abre o
   painel do `+` já preenchido; várias deixam a lista filtrada).
   ⚠️ E NÃO se usa o `conversas.iniciar_conversa`: essa função EXIGE texto, de
   propósito, para não deixar conversa vazia órfã na Caixa. */
function abrirConversa() {
  const tel = props.card?.telefone
  if (!tel) return
  router.push(`/atendimento?numero=${encodeURIComponent(tel)}`)
}

/* 🔵 27/11, ele: *"ja pode colocar o campo de OBS nas mesmas regras dos demais
   paineis - com anexo, historico"*.

   🚨 **O QUE A MEDIÇÃO MOSTROU, E MUDOU O PEDIDO:** subir arquivo numa
   observação estava escrito **só** na `PainelOperacao.vue`. Este diálogo --
   o de Compras, Contratual, Financeiro e Pós-venda -- baixava anexo que já
   existisse e **não tinha como anexar**. Então *"as mesmas regras dos demais
   painéis"* era, até hoje, SEM anexo.

   ⚠️ **ESTE ARQUIVO SERVE QUATRO TELAS DELE.** O caminho antigo -- salvar
   observação sem anexo -- não muda em nada, e é a primeira coisa que o
   `obs_anexo_no_dialogo_2711.teste.js` mede. Foi o erro de 25/11 (mexer na
   tela compartilhada mudou quatro painéis sem ele pedir) que põe essa trava
   aqui. */
const anexoEscolhido = ref(null)

function escolherAnexo(evento) {
  anexoEscolhido.value = evento.target.files?.[0] || null
  erroDoRecado.value = ''
}

function tirarAnexo() {
  anexoEscolhido.value = null
  /* ⚠️ Limpa o `<input type=file>` também: sem isto, escolher o MESMO arquivo
     de novo não dispara `change` e a tela ficaria sem o anexo em silêncio. */
  const campo = document.getElementById(`obs-anexo-${props.card.id}`)
  if (campo) campo.value = ''
}

/* 🚨 `fetch` cru, e não `api.post`: arquivo vai por `FormData`, e o navegador
   precisa montar o `Content-Type` com o boundary. Definir o cabeçalho na mão
   quebra o upload EM SILÊNCIO, com o servidor recebendo corpo vazio. */
async function subirAnexoDaObservacao(observacaoId, arquivo) {
  const forma = new FormData()
  forma.append('arquivo', arquivo)
  const r = await fetch(
    `/api/paineis/operacao/observacao/${observacaoId}/anexo`,
    { method: 'POST',
      headers: { Authorization: `Bearer ${localStorage.getItem('movizap.token')}` },
      body: forma })
  const texto = await r.text()
  let corpo = null
  try { corpo = JSON.parse(texto) } catch { corpo = null }
  if (!r.ok) {
    throw new Error((corpo && corpo.detail) || `Falha no anexo (${r.status}).`)
  }
  return corpo
}

async function salvarRecado() {
  const texto = (recado.value || '').trim()
  const arquivo = anexoEscolhido.value
  const sid = ficha.value?.chamado?.solicitacao_id
  /* 🔵 27/11 -- O DEFEITO QUE A KARLA ACHOU, e ele era SILÊNCIOSO.
     Esta função lia **só** `ficha.chamado.solicitacao_id`. Num card de **OS** a
     ficha não traz `chamado` nenhum -- o servidor só o monta quando o card tem
     `solicitacao_id` --, então o `sid` vinha vazio e a função **retornava sem
     fazer nada**: nenhum pedido, nenhuma mensagem, nenhum erro no console. O
     botão Salvar parecia morto.
     📏 Medido: o Financeiro tem **13 cards que são só OS** de 19, e o
     Contratual tem **zero** -- é por isso que ela viu lá e ninguém viu aqui.
     ⚠️ É ANTERIOR à entrega de hoje: o arquivo de antes tem o mesmo
     `if (!texto || !sid) return`. */
  const numeroOs = props.card?.numero_os
    || ficha.value?.card?.numero_os || null
  /* 🚨 SEM DONO NÃO SE MANDA: o CHECK `os_observacao_tem_um_dono` exige OS
     **ou** chamado. Card sem os dois não deveria existir, e se existir a tela
     não pode mandar um pedido que o banco vai recusar. */
  if ((!texto && !arquivo) || (!sid && !numeroOs)) return
  enviandoRecado.value = true
  erroDoRecado.value = ''
  try {
    /* ⚠️ O anexo pende de uma observação, então ela vem primeiro. Sem texto,
       um é inventado com o nome do arquivo -- a rota recusa texto vazio (422),
       e anexo solto não se explica sozinho daqui a três meses. É a mesma frase
       da Operação. */
    const corpo = { texto: texto || `(anexo) ${arquivo.name}` }
    /* 🚨 SÃO DUAS ROTAS, E A DIFERENÇA NÃO É ESTILO: a do chamado grava
       `solicitacao_id`, a da OS grava `numero_os`. Mandar uma pela outra dá
       recado sem dono, que o CHECK recusa. */
    const r = sid
      ? await api.post('/api/paineis/operacao/chamado/observacao',
                       { ...corpo, solicitacao_id: sid })
      : await api.post('/api/paineis/operacao/observacao',
                       { ...corpo, numero_os: numeroOs })
    /* 🚨 A LISTA VEM DA RESPOSTA DA ROTA, e isto é GARANTIA ANTIGA desta
       tela: a observação aparece **sem recarregar a ficha**. Eu a troquei por
       uma releitura ao por o anexo e o `painel_chamados_0511.teste.js` me
       pegou -- entrega que muda comportamento garantido sem ele pedir é o
       mesmo defeito da `M12`, pelo avesso. */
    ficha.value = { ...ficha.value, observacoes: r.observacoes || [] }

    /* 🚨 AS DUAS RESPOSTAS TÊM FORMAS DIFERENTES: a do chamado devolve
       `{id, observacoes}`; a da OS devolve `{numero_os, observacoes}`, **sem
       `id`**. Então o id do recado novo é o da resposta, ou o `[0]` da lista.
       ⚠️ E `[0]` É O NOVO: as duas consultas de `passagem` ordenam
       `o.em DESC, o.id DESC` -- da mais nova para a mais velha. Eu havia
       escrito aqui, hoje, que vinham da mais antiga para a mais nova; errado.
       Quem inverte é o TEMPLATE, na hora de desenhar. */
    const idDoRecado = r?.id ?? (r?.observacoes || [])[0]?.id ?? null

    if (arquivo && idDoRecado) {
      try {
        await subirAnexoDaObservacao(idDoRecado, arquivo)
      } catch (e) {
        /* 🚨 A OBSERVAÇÃO JÁ ESTÁ GRAVADA, e a tela tem de dizer isso: sem a
           primeira frase, quem lê o erro acha que nada foi salvo e escreve
           tudo de novo. ⚠️ O arquivo não fica solto no disco -- a rota recusa
           extensão e tamanho ANTES de escrever. */
        erroDoRecado.value = 'A observação foi salva, mas o anexo não: '
          + (e?.message || 'falha ao anexar.')
        await carregarFicha()
        emit('mudou')
        return
      }
      /* ⚠️ E SÓ COM ANEXO SE RELÊ: os anexos de cada observação não vêm na
         resposta da rota, só na ficha. Sem anexo, a releitura seria uma ida à
         rede para não mudar nada -- e mataria a garantia de cima. */
      await carregarFicha()
    }

    recado.value = ''
    anexoEscolhido.value = null
    tirarAnexo()
    emit('mudou')
  } catch (e) {
    erroDoRecado.value = e instanceof ErroDeApi
      ? e.message
      : (e?.message || 'Não deu para salvar a observação.')
  } finally {
    enviandoRecado.value = false
  }
}

/* ⚠️ O `Escape` E DA TELA, E NAO DAQUI, e e deliberado: a tela da Operacao
   tem tres dialogos e a ORDEM de fechamento importa (*"fechar o card por baixo
   de um modal aberto em cima dele deixaria o de cima orfao"*). Dois ouvintes
   fariam o `fechar` disparar duas vezes -- e `devolverFoco` tirando dois da
   pilha devolveria o foco ao lugar errado. Cada tela que abre este componente
   amarra o seu. */
</script>

<template>
  <div class="modal modal--chamado" role="dialog" aria-modal="true"
       :aria-label="`Card ${card.id}`" @click.self="emit('fechar')">
    <div ref="caixa" tabindex="-1"
         class="modal__caixa painel__dialogo--chamado">

      <header class="modal__topo">
        <div class="modal__quem">
          <h2 class="modal__cliente">
            {{ card.cliente || 'Sem cliente identificado' }}
          </h2>
          <p class="modal__ident">
            <strong class="modal__os">{{ card.formulario || 'Card' }}</strong>
            <span class="modal__risco" aria-hidden="true"></span>
            <span>aberto {{ quando(card.criada_em) }}</span>
            <!-- ⚠️ O selo diz QUAL desfecho: esmaecer o card não distingue
                 Resolvido de Virou OS. -->
            <template v-if="card.desfecho">
              <span class="modal__risco" aria-hidden="true"></span>
              <span class="card__arquivado">{{ card.desfecho_rotulo }}</span>
            </template>
          </p>
        </div>
        <button class="modal__fechar" type="button" aria-label="Fechar"
                @click="emit('fechar')">✕</button>
      </header>

      <div class="modal__faixa">
        <div class="faixa__medida faixa__medida--etapa">
          <span class="faixa__rotulo">Etapa</span>
          <!-- 🔵 12/11, dele: *"pode ocultar essa barra ou transformá-la em
               lista, como no OP"* → *"A"*. A barra de passos numerados de
               11/11 saiu: 📏 com as 10 etapas do Financeiro sobravam 6 ou 7
               letras por passo, e ele leu "1. Nova s…" na tela.
               ⚠️ Um card arquivado não se move: reabrir primeiro é o gesto, e
               oferecer os dois ao mesmo tempo deixaria o estado ambíguo —
               por isso o `<strong>` no `v-else`, que continua DIZENDO a etapa
               mesmo quando não deixa mudar. -->
          <select v-if="etapas.length > 1 && !card.desfecho"
                  class="campo faixa__select" :disabled="movendo"
                  aria-label="Mover de etapa"
                  :value="etapaAtual"
                  @change="mover($event.target.value)">
            <option v-for="e in etapas" :key="e.id" :value="e.id">
              {{ e.titulo }}
            </option>
          </select>
          <strong v-else>
            {{ etapas.find((e) => e.id === etapaAtual)?.titulo || '—' }}
          </strong>
        </div>
        <div class="faixa__medida">
          <span class="faixa__rotulo">Observações</span>
          <strong>{{ observacoes.length }}</strong>
        </div>
        <div v-if="card.desfecho" class="faixa__medida">
          <span class="faixa__rotulo">Finalizado</span>
          <strong>{{ quando(card.desfecho_em) }}</strong>
        </div>
        <!-- 🔵 02/12 — O PAR DE PONTEIROS (migração 124).
             🚨 Sem ele o card gerado é um bilhete anônimo: *"Termo assinado"*
             de qual contrato? As respostas e o PDF moram na solicitação do card
             de ORIGEM, e o caminho até ela é este número.
             ⚠️ NÃO É LINK: trocar de card dentro do modal trocaria a aba por
             baixo dele. O número é o que liga os dois, e é o que a tela mostra. -->
        <div v-if="par.gerado" class="faixa__medida">
          <span class="faixa__rotulo">Gerou</span>
          <strong>{{ par.gerado.titulo }} · card {{ par.gerado.id }}</strong>
        </div>
        <div v-if="par.origem" class="faixa__medida">
          <span class="faixa__rotulo">Veio do card</span>
          <strong>{{ par.origem.id }} · {{ par.origem.aba_titulo }}</strong>
        </div>
      </div>

      <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
      <!-- ⚠️ DIZ O QUE ACONTECEU, com o número: *"pronto"* deixaria a pessoa
           sem saber se a tarefa nasceu e onde. -->
      <p v-if="cardGerado" class="aviso" role="status">
        Nasceu o card {{ cardGerado }} na Operação: Termo assinado.
      </p>
      <!-- ⚠️ DIZ A COLUNA PELO NOME: *"movido"* não responde para onde, e
           quem acabou de finalizar vai procurar o card. -->
      <p v-if="andouPara" class="aviso" role="status">
        <template v-if="andouPara.voltou">O card voltou para</template>
        <template v-else>O card foi para</template>
        <strong>{{ andouPara.titulo }}</strong>.
      </p>

      <div class="modal__corpo modal__corpo--duas">
        <div class="modal__coluna">
          <!-- 🔵 25/11 — O NÚMERO DO TERMO, posto pelo operador. Fica no topo
               da coluna porque é o identificador do contrato, e é o que ele
               carrega para o FPSL quando clica "Sim" no Finalizar.
               ⚠️ A frase diz POR QUE existe o campo: número que ainda não
               nasceu oficialmente não está em lugar nenhum do sistema. -->
          <section v-if="podePorTermo" class="modal__painel">
            <h3>Número do termo</h3>
            <p class="nota pequeno">
              O termo oficial só nasce com a OS. Até lá, o número vai aqui.
            </p>
            <div class="termo__linha">
              <input v-model="termo" class="campo campo--termo" type="text"
                     maxlength="20" placeholder="12345"
                     :disabled="salvandoTermo" />
              <button class="botao botao--contorno" type="button"
                      :disabled="salvandoTermo" @click="salvarTermo">
                <i class="bi bi-check2" aria-hidden="true"></i>
                Salvar termo
              </button>
            </div>
            <p v-if="erroDoTermo" class="nota pequeno erro">{{ erroDoTermo }}</p>
            <p v-else-if="card.termo_a_mao && card.termo_por_nome"
               class="nota pequeno">
              posto por {{ card.termo_por_nome }}
            </p>
          </section>

          <p class="modal__secao">O que o cliente disse</p>

          <section class="modal__painel">
            <h3>
              Chamado
              <span v-if="ficha && ficha.chamado" class="pilula">
                {{ ficha.chamado.respostas.length }} campos
              </span>
            </h3>
            <p v-if="lendo" class="nota pequeno">Lendo…</p>
            <!-- 🚨 Os campos com RÓTULO, nunca as chaves do Bitrix: a tela não
                 pode mostrar `COMPANY_UF_CRM_1646332310941` a ninguém. -->
            <dl v-else-if="ficha && ficha.chamado" class="temas__respostas">
              <template v-for="r in ficha.chamado.respostas" :key="r.nome">
                <dt>{{ r.rotulo }}</dt>
                <dd>{{ Array.isArray(r.valor) ? r.valor.join(' · ') : r.valor }}</dd>
              </template>
            </dl>
            <p v-else class="nota pequeno">
              Este card não veio de formulário.
            </p>

            <!-- 🔵 02/12: QUANDO AS RESPOSTAS SAO DE OUTRO CARD, a tela diz.
                 ⚠️ O card *"Termo assinado"* nao tem solicitacao propria; ele
                 mostra a do card que o gerou. Desenhar isso calado faria
                 parecer que alguem respondeu o formulario aqui. -->
            <p v-if="ficha?.chamado?.de_outro_card" class="nota pequeno">
              Do card {{ ficha.chamado.de_outro_card.id }} ·
              {{ ficha.chamado.de_outro_card.aba_titulo }}
            </p>

            <!-- 🔵 27/11: OS ANEXOS DO FORMULÁRIO.
                 🚨 `v-if` na lista, e não um cabeçalho fixo: card sem anexo
                 ganharia um título com nada embaixo, que é o que parece
                 defeito -- a mesma régua da caixa "A OS no Harmonit" logo
                 abaixo. -->
            <div v-if="anexosDoFormulario.length" class="anexo__bloco">
              <p class="anexo__titulo">Anexos do formulário</p>
              <ul class="anexo__lista">
                <li v-for="a in anexosDoFormulario" :key="a.id">
                  <button class="anexo__baixar" type="button"
                          :disabled="baixandoAnexo === a.id"
                          @click="baixarAnexoDoFormulario(a)">
                    <i class="bi bi-download" aria-hidden="true"></i>
                    {{ a.nome_original || 'anexo' }}
                    <span class="anexo__peso">{{ tamanhoLegivel(a.bytes) }}</span>
                  </button>
                </li>
              </ul>
              <p v-if="erroDoAnexo" class="aviso aviso--erro pequeno"
                 role="alert">{{ erroDoAnexo }}</p>
            </div>
          </section>

          <section class="modal__painel">
            <h3>Observações <span class="pilula">{{ observacoes.length }}</span></h3>
            <ul v-if="observacoes.length" class="recados">
              <BalaoDeRecado v-for="o in [...observacoes].reverse()"
                             :key="o.id" :recado="o" :quando="quando"
                             :sou-owner="souOwner" :pode-apagar="true"
                             @apagar="apagarRecado" />
            </ul>
            <p v-else class="nota pequeno">Nenhuma observação ainda.</p>

            <div class="modal__rodape--escrever">
              <textarea v-model="recado" rows="2" :disabled="enviandoRecado"
                        placeholder="o que a análise deste card precisa registrar"
                        aria-label="Escrever observação"></textarea>

              <!-- 🔵 27/11: o anexo da observação, que até hoje só existia na
                   Operação. 🚨 BOTÃO COM RÓTULO, não só ícone: `title` não é
                   rótulo -- o balão do navegador demora cerca de um segundo e
                   não existe em toque. -->
              <div class="modal__pe">
                <label class="botao botao--contorno obs__anexar"
                       :class="{ 'botao--ocupado': enviandoRecado }">
                  <i class="bi bi-paperclip" aria-hidden="true"></i>
                  Anexar
                  <input :id="`obs-anexo-${card.id}`" class="so-leitor"
                         type="file" :disabled="enviandoRecado"
                         @change="escolherAnexo" />
                </label>

                <span v-if="anexoEscolhido" class="obs__escolhido">
                  {{ anexoEscolhido.name }}
                  <button class="obs__tirar" type="button"
                          :disabled="enviandoRecado"
                          aria-label="Tirar o anexo escolhido"
                          @click="tirarAnexo">✕</button>
                </span>

                <button class="botao obs__salvar" type="button"
                        :disabled="enviandoRecado
                                   || (!recado.trim() && !anexoEscolhido)"
                        @click="salvarRecado">
                  {{ enviandoRecado ? 'Salvando…' : 'Salvar' }}
                </button>
              </div>
              <p v-if="erroDoRecado" class="aviso aviso--erro" role="alert">
                {{ erroDoRecado }}
              </p>
            </div>
          </section>
          <!-- 🆕 18/12 (item 30 e, migração 164): o checklist por TIPO de card do Financeiro. -->
          <section v-if="ehDoFinanceiro" class="modal__painel">
            <ChecklistFinanceiroCard :card-id="card.id" @mudou="emit('mudou')" />
          </section>
        </div>

        <div class="modal__coluna">
          <!-- 🔵 19/11, dele: *"faltam trazer os dados das OS para os cards, no
               menu da direita do card aberto"* · *"igual os cards que são de OS
               do operacional"*. 🚨 A caixa só existe quando o card TEM OS --
               num chamado de verdade ela seria um cabeçalho com nada embaixo,
               que é o que parece defeito. -->
          <template v-if="card.numero_os">
            <p class="modal__secao">A OS no Harmonit</p>
            <section class="modal__painel modal__temas">
              <h3>OS {{ card.numero_os }}</h3>
              <p v-if="lendoOs" class="nota pequeno">Lendo a OS no Harmonit…</p>
              <p v-else-if="erroDaOs" class="aviso aviso--erro" role="alert">
                {{ erroDaOs }}
              </p>

              <div class="temas__abas" role="tablist">
                <button v-for="t in temas" :key="t.chave" type="button"
                        role="tab" class="temas__aba"
                        :class="{ 'temas__aba--ativa': temaAberto === t.chave,
                                  'temas__aba--apagada': !t.ligado }"
                        :aria-selected="temaAberto === t.chave"
                        :disabled="!t.ligado"
                        @click="temaAberto = t.chave">
                  <strong>{{ t.titulo }}</strong>
                  <span class="temas__resumo">{{ t.resumo }}</span>
                </button>
              </div>

              <div v-for="t in temas" :key="`c-${t.chave}`" class="temas__corpo">
                <template v-if="temaAberto === t.chave">
                  <p v-if="t.vazio" class="nota pequeno">{{ t.resumo }}</p>

                  <pre v-else-if="t.texto" class="temas__texto">{{ t.texto }}</pre>

                  <!-- os dados do chamado, com RÓTULO e nunca a chave do Bitrix -->
                  <dl v-else-if="t.respostas && t.respostas.length"
                      class="temas__respostas">
                    <template v-for="r in t.respostas" :key="r.nome">
                      <dt>{{ r.rotulo }}</dt>
                      <dd>{{ Array.isArray(r.valor) ? r.valor.join(' · ') : r.valor }}</dd>
                    </template>
                  </dl>

                  <ul v-else-if="t.agendamentos && t.agendamentos.length"
                      class="temas__respostas">
                    <li v-for="a in t.agendamentos" :key="a.agendamento_id">
                      {{ a.nome || `usuário ${a.usuario_id}` }} —
                      <template v-if="a.janela">{{ a.janela }} · </template>compromisso {{ a.agendamento_id }}
                    </li>
                  </ul>

                  <p v-else class="nota pequeno">{{ t.resumo }}</p>
                </template>
              </div>
            </section>
          </template>

          <p class="modal__secao">O histórico</p>
          <section class="modal__painel">
            <h3>Passagens de etapa</h3>
            <ol v-if="ficha && ficha.historico.length" class="modal__passagens">
              <li v-for="p in ficha.historico" :key="p.id">
                <span class="nota pequeno">{{ quando(p.em) }}</span>
                <span>
                  <template v-if="p.de_titulo">{{ p.de_titulo }} &#8594; </template>
                  <strong>{{ p.para_titulo }}</strong>
                </span>
                <span class="pilula">{{ p.quem || 'sem autor' }}</span>
              </li>
            </ol>
            <p v-else class="nota pequeno">Nenhuma passagem registrada.</p>
          </section>
        </div>
      </div>

      <footer class="modal__rodape">
        <!-- 🚨 O AVISO VIVE AQUI, FORA DA COMPARAÇÃO, e isto foi um defeito que
             a trava pegou: quando ele morava dentro do modal da ficha, gravar
             fechava o modal e a confirmação sumia junto. O operador escrevia no
             cadastro do técnico e a tela não dizia nada. -->
        <p v-if="gravouNaFicha" class="aviso">{{ gravouNaFicha }}</p>
        <p v-if="erroDaVenda" class="aviso aviso--erro" role="alert">{{ erroDaVenda }}</p>
        <p v-if="vendaLancada" class="aviso aviso--ok" role="status">{{ vendaLancada }}</p>
        <div class="modal__agir">
          <!-- 🔵 04/12: *"via botão do card aberto"*.
               🚨 SÓ ONDE HÁ SOLICITAÇÃO: card criado à mão não veio de
               formulário, e o botão ali prometeria o que não existe. -->
          <button v-if="podeRegistrarCompra" class="botao botao--primario" type="button"
                  data-e="registrar-compra" @click="registrandoCompra = true">Registrar compra</button>
          <button v-if="temFichaDeTecnico" class="botao botao--contorno"
                  type="button" :disabled="abrindoFicha"
                  @click="abrirFichaDoTecnico">
            {{ abrindoFicha ? 'Comparando…' : 'Enviar para ficha' }}
          </button>

          <!-- ⚠️ Sem telefone o botão NÃO APARECE, em vez de oferecer um gesto
               que falha: o campo é obrigatório no formulário de suporte, mas um
               card criado a mão não terá. -->
          <button v-if="card.telefone" class="botao botao--contorno"
                  type="button" @click="abrirConversa">
            <i class="bi bi-whatsapp" aria-hidden="true"></i>
            Abrir conversa
          </button>

          <!-- 🔵 02/12 — O FINANCEIRO: subir o termo no FPSL, e depois a
               pergunta. 🚨 **ÂNCORA, nunca `window.open`** -- bloqueador de
               pop-up come `window.open` sem aviso, e aí o clique não faria
               nada e pareceria defeito. 🚨 `rel="noopener"`: sem isto a aba do
               FPSL ganha `window.opener` e pode navegar a nossa.
               ⚠️ O `@click` aqui SÓ ABRE A PERGUNTA -- nenhuma escrita. É a
               inversão que ele pediu: a pergunta é sobre o que a pessoa vai
               fazer na outra aba, então ela espera o retorno. -->
          <!-- 🆕 18/12: "Concluir" na "Nova solicitação" do Financeiro. Move o
               card para "Aguardando Datascope + Oficina" pela rota de mover
               de sempre (grava só no nosso banco). -->
          <button v-if="podeConcluir && !perguntandoDesfecho && !perguntandoTermoEnviado"
                  class="botao botao--primario" type="button" data-e="concluir"
                  :disabled="movendo || finalizando" @click="concluir">
            Concluir
          </button>

          <!-- 🆕 18/12: "Venda lançada" no card de Compra de equipamento do
               Contratual. Sem o PDF da venda o card não segue. -->
          <template v-if="ehCompraNoContratual && !perguntandoDesfecho">
            <button v-if="!lancandoVenda" class="botao botao--primario" type="button"
                    data-e="venda-lancada" @click="lancandoVenda = true">Venda lançada</button>
            <span v-else class="desfecho__pergunta" data-e="venda-lancada-caixa">
              <span class="desfecho__rotulo">PDF da venda emitido no Harmonit</span>
              <input type="file" accept=".pdf,application/pdf" name="pdf-da-venda"
                     :disabled="enviandoVenda" @change="escolherPdfDaVenda">
              <button class="botao" type="button" :disabled="enviandoVenda || !pdfDaVenda"
                      @click="confirmarVendaLancada">Confirmar e concluir</button>
              <button class="botao botao--fantasma" type="button" :disabled="enviandoVenda"
                      @click="lancandoVenda = false; pdfDaVenda = null; erroDaVenda = ''">Cancelar</button>
            </span>
          </template>

          <!-- 🆕 18/12: "Gerar Venda" no chamado de Compra de equipamento da Operação. -->
          <button v-if="ehChamadoDeCompra && !perguntandoDesfecho" class="botao botao--primario"
                  type="button" data-e="gerar-venda" @click="gerandoVenda = true">Gerar Venda</button>

          <template v-if="ehDoFinanceiro && !card.desfecho
                          && !perguntandoDesfecho">
            <a v-if="!perguntandoTermoEnviado" class="botao botao--contorno"
               :href="URL_DO_FPSL_GERAR_OS" target="_blank"
               rel="noopener noreferrer"
               @click="perguntandoTermoEnviado = true">
              <i class="bi bi-box-arrow-up-right" aria-hidden="true"></i>
              Subir termo no FPSL
            </a>
            <span v-else class="desfecho__pergunta">
              <span class="desfecho__rotulo">O termo foi enviado pelo painel?</span>
              <button class="botao" type="button" :disabled="respondendoTermo"
                      @click="responderTermoEnviado(true)">Sim</button>
              <button class="botao botao--contorno" type="button"
                      :disabled="respondendoTermo"
                      @click="responderTermoEnviado(false)">Não</button>
              <!-- ⚠️ Cancelar NÃO GRAVA NADA: a pergunta volta no próximo
                   clique, e o card fica como estava. -->
              <button class="botao botao--fantasma" type="button"
                      :disabled="respondendoTermo"
                      @click="perguntandoTermoEnviado = false">Cancelar</button>
            </span>
          </template>

          <!-- 🔵 A pergunta aparece NO LUGAR do botão, e não num terceiro
               diálogo empilhado: empilhar foi o que deixou o modal das
               observações atrás do card em 05/11. -->
          <template v-if="!card.desfecho">
            <button v-if="!perguntandoDesfecho" class="botao" type="button"
                    @click="perguntandoDesfecho = true">
              {{ rotuloFinalizar }}
            </button>
            <!-- 🔵 D1, 23/11: NA ETAPA 888 DO CONTRATUAL a pergunta é outra.
                 🚨 Os dois botões gravam os MESMOS dois desfechos, na mesma
                 ordem: "Não" grava `resolvido` (o que "Resolvido" já gravava)
                 e "Sim" grava `virou_os` (o que "Não resolvido" já gravava).
                 Nenhum payload muda, nenhuma migração, e o `DESFECHOS` do
                 `pipeline.py` não foi tocado. -->
            <!-- 🆕 18/12: NA COLUNA "Dados corretos" DO FINANCEIRO o Finalizar
                 só confirma, e o card vai para "Atendimento feito". -->
            <span v-else-if="finalizaConfirmando" class="desfecho__pergunta"
                  data-e="confirmar-dados-corretos">
              <span class="desfecho__rotulo">Finalizar e levar para Atendimento feito?</span>
              <button class="botao" type="button" :disabled="finalizando"
                      @click="finalizar('resolvido')">Confirmar</button>
              <button class="botao botao--fantasma" type="button"
                      :disabled="finalizando"
                      @click="perguntandoDesfecho = false">Cancelar</button>
            </span>
            <span v-else-if="perguntaDoTermo" class="desfecho__pergunta">
              <span class="desfecho__rotulo">Há termo para gerar OS?</span>
              <!-- 🔵 D8: o "Sim" abre o FPSL em ABA NOVA (caminho C).
                   ⚠️ **ÂNCORA, NÃO `window.open`** -- a lição está no
                   `ModalKm.vue`: *"bloqueador de pop-up come `window.open` sem
                   aviso, e aí o clique não faria nada e pareceria defeito"*. A
                   navegação nativa de um `<a target="_blank">` nunca é
                   bloqueada, e o `@click` grava o desfecho no mesmo gesto.
                   🚨 `rel="noopener"`: sem isto a aba do FPSL ganharia
                   `window.opener` e poderia navegar a nossa.
                   ⚠️ Se o POST falhar a aba já abriu. É aceitável e reversível:
                   nada foi escrito no ERP, o erro aparece aqui, e o card segue
                   sem desfecho -- o "Reabrir" existe para o caso inverso. -->
              <!-- ⚠️ `<a>` NÃO ACEITA `disabled`: os irmãos são `<button>` e
                   param sozinhos durante o POST, este não. Sem a classe, dois
                   cliques mandariam dois POST, e o segundo volta com *"este
                   card já foi finalizado"* -- erro vermelho numa ação que deu
                   certo. `pointer-events: none` é o que de fato segura. -->
              <a class="botao" :class="{ 'desfecho__sim--inerte': finalizando }"
                 :href="URL_DO_FPSL_OPERACOES"
                 target="_blank" rel="noopener noreferrer"
                 :aria-disabled="finalizando ? 'true' : 'false'"
                 @click="finalizar('virou_os')">Sim</a>
              <button class="botao botao--contorno" type="button"
                      :disabled="finalizando"
                      @click="finalizar('resolvido')">Não</button>
              <button class="botao botao--fantasma" type="button"
                      :disabled="finalizando"
                      @click="perguntandoDesfecho = false">Cancelar</button>
            </span>
            <!-- 🔵 02/12 — O TERCEIRO DESFECHO (migração 125): *"Os cards
                 estão só desaparecendo após o finalizar, devem vir para cá"*.
                 🚨 Sem ele a coluna *Não atendido* seria enfeite — nenhum gesto
                 a alcançaria, porque nem *Resolvido* nem *Virou OS* significam
                 "não atendido".
                 ⚠️ A pergunta do Contratual (*"Há termo para gerar OS?"*) **não**
                 ganha o terceiro: lá a pergunta tem duas respostas e os dois
                 botões são o desenho dele de 23/11. -->
            <!-- 🆕 10/12 (F14), dele: *"os itens da aba 'Chamados' depois de
                 clicar no botão Finalizar, ao invés de perguntar se virou OS,
                 trazer [...] 'Gerar OS'"*. SÓ NA OPERAÇÃO (`aba` vazia: é ela
                 que monta este diálogo direto): o "Não resolvido" (que só
                 MARCAVA `virou_os`) vira "Gerar OS", que abre o modal com as
                 etapas do FPSL; nascida a OS, o servidor grava o `virou_os`.
                 ⚠️ "Não atendido" fica: sem ele a coluna dele (02/12) não teria
                 gesto que a alcançasse. Nas outras abas, nada muda. -->
            <span v-else class="desfecho__pergunta">
              <span class="desfecho__rotulo">Resolvido?</span>
              <button class="botao" type="button" :disabled="finalizando"
                      @click="finalizar('resolvido')">Resolvido</button>
              <button v-if="!aba && !ehChamadoDeCompra" class="botao botao--contorno" type="button"
                      :disabled="finalizando"
                      @click="gerandoOs = true">Gerar OS</button>
              <button v-else class="botao botao--contorno" type="button"
                      :disabled="finalizando"
                      @click="finalizar('virou_os')">Não resolvido</button>
              <button class="botao botao--contorno" type="button"
                      :disabled="finalizando"
                      @click="finalizar('nao_atendido')">Não atendido</button>
              <button class="botao botao--fantasma" type="button"
                      :disabled="finalizando"
                      @click="perguntandoDesfecho = false">Cancelar</button>
            </span>
          </template>
          <!-- ⚠️ Reabrir existe porque finalizar SÓ MARCA: nada foi escrito
               fora, então desfazer é seguro — e marca que não se desmarca seria
               porta de mão única numa tela de uso diário. -->
          <button v-else class="botao botao--contorno" type="button"
                  :disabled="finalizando" @click="reabrir">
            Reabrir
          </button>
        </div>

        <div class="modal__acoes">
          <button class="botao" type="button" @click="emit('fechar')">Fechar</button>
        </div>
      </footer>
    </div>
  </div>
    <!-- 🆕 10/12 (F14): o modal de gerar a OS de manutenção (Teleport para o
         body, por cima deste card). -->
    <RegistrarCompra v-if="registrandoCompra" :card="card"
                     @fechar="registrandoCompra = false" @registrada="aoRegistrarCompra" />
    <GerarOsDoChamado v-if="gerandoOs" :card="card"
                      @fechar="gerandoOs = false" @gerada="aoGerarOs" />
    <GerarVenda v-if="gerandoVenda" :card="card"
                @fechar="gerandoVenda = false" @gerada="aoGerarVenda" />
    <!-- ====== O MODAL DE COMPARAÇÃO DA FICHA DO TÉCNICO (04/12) ======
         🔵 *"um modal em tela pode rodar comparação no ato"*.
         🚨 ELE MOSTRA ANTES DE ESCREVER, e é o único caminho de escrita: o
         operador vê de→para campo a campo e escolhe. -->
    <div v-if="fichaDoTecnico" class="modal modal--disparo" role="dialog"
         aria-modal="true" aria-label="Enviar para a ficha do técnico">
      <div ref="caixaDaFicha" tabindex="-1"
           class="modal__caixa painel__dialogo--ficha">
        <header class="modal__topo">
          <strong>Enviar para a ficha do técnico</strong>
          <span class="pequeno fraco">{{ fichaDoTecnico.contato_nome || '' }}</span>
        </header>

        <div class="modal__corpo">
          <!-- 🔵 *"se não tiver cadastrado ja para e avisa operador"*.
               🚨 NÃO CRIA FICHA e não adivinha vínculo: para e diz por quê. -->
          <template v-if="!fichaDoTecnico.cadastrado">
            <p class="aviso aviso--atencao">{{ fichaDoTecnico.motivo }}</p>
            <p class="pequeno fraco">
              Cadastre o técnico no Harmonit e abra esta comparação de novo.
              A busca de técnicos roda 1× por dia, então pode levar até 24 h
              para ele aparecer aqui.
            </p>
          </template>

          <template v-else>
            <!-- 🚨 PORTA TRANCADA DITA, NÃO ESCONDIDA (régua M14): quem vê o
                 card e não tem a chave de escrita lê o motivo, em vez de
                 clicar num botão que estoura 403. -->
            <p v-if="!fichaDoTecnico.pode_gravar" class="aviso aviso--atencao">
              {{ fichaDoTecnico.motivo_sem_gravar }}
            </p>

            <p v-if="!mudancasDaFicha.length" class="pequeno">
              Nada a enviar: o que o técnico respondeu já está igual na ficha.
            </p>

            <table v-else class="ficha__diff">
              <thead>
                <tr><th>Enviar</th><th>Campo</th><th>Está na ficha</th><th>Vai ficar</th></tr>
              </thead>
              <tbody>
                <tr v-for="c in mudancasDaFicha" :key="c.campo">
                  <td>
                    <input type="checkbox" :checked="marcados.has(c.campo)"
                           :disabled="!fichaDoTecnico.pode_gravar || gravandoFicha"
                           :aria-label="`Enviar ${c.rotulo}`"
                           @change="alternarCampo(c.campo)">
                  </td>
                  <td>{{ c.rotulo }}</td>
                  <!-- ⚠️ "em branco" escrito, e não célula vazia: célula vazia
                       não distingue "não havia" de "eu não li". -->
                  <td class="fraco">{{ c.atual_texto || 'em branco' }}</td>
                  <td><strong>{{ c.novo_texto }}</strong></td>
                </tr>
              </tbody>
            </table>

            <!-- 🔵 *"se tiver em branco nada faz com o campo da ficha
                 interna"*: o que o técnico deixou em branco aparece aqui, dito,
                 em vez de desaparecer e parecer esquecimento. -->
            <details v-if="fichaDoTecnico.em_branco_conta" class="pequeno">
              <summary>
                {{ fichaDoTecnico.em_branco_conta }} campo(s) em branco no
                formulário — não alteram a ficha
              </summary>
              <ul>
                <li v-for="c in (fichaDoTecnico.campos || []).filter((x) => x.em_branco)"
                    :key="c.campo">{{ c.rotulo }}</li>
              </ul>
            </details>

            <!-- 🔵 *"deixar os 3 fora da comparação"* -- mas DITO, com o valor
                 que ele respondeu, para quem credencia digitar. Esconder
                 faria o painel engolir resposta de técnico. -->
            <div v-if="(fichaDoTecnico.so_mostra || []).length" class="pequeno">
              <p><strong>O técnico respondeu, e isto não entra sozinho:</strong></p>
              <ul>
                <li v-for="s in fichaDoTecnico.so_mostra" :key="s.rotulo">
                  {{ s.rotulo }}: <strong>{{ s.respondeu }}</strong> — {{ s.motivo }}
                </li>
              </ul>
            </div>
          </template>

          <p v-if="erroDaFicha" class="aviso aviso--erro">{{ erroDaFicha }}</p>
        </div>

        <div class="modal__rodape">
          <button class="botao botao--contorno" type="button"
                  :disabled="gravandoFicha"
                  @click="fecharFichaDoTecnico">Fechar</button>
          <button v-if="fichaDoTecnico.cadastrado" class="botao botao--primario"
                  type="button"
                  :disabled="gravandoFicha || !fichaDoTecnico.pode_gravar
                            || !marcados.size"
                  @click="gravarFichaDoTecnico">
            {{ gravandoFicha ? 'Gravando…'
               : `Enviar ${marcados.size} campo(s) para a ficha` }}
          </button>
        </div>
      </div>
    </div>

</template>

<style scoped>
/* 🚨 O DIÁLOGO DECLARA AS QUATRO PROPRIEDADES DE FORMA, e nenhuma delas é
   herdada: a `.modal__caixa` global (`estilo/componentes.css`) é um aviso de
   420px com `padding: var(--e-5)` e `overflow-y: auto`. `max-width` é teto
   aplicado DEPOIS do `width`, então especificidade não resolve — só
   redeclarar. ⚠️ E não adianta o `.painel__dialogo` da tela da Operação: ele é
   `scoped` daquele componente e não alcança este. */
.painel__dialogo--chamado {
  width: min(900px, 100%);
  max-width: min(900px, 100%);
  padding: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  max-height: min(88vh, 900px);
}
/* O card abre por cima do quadro, e abaixo dos avisos. */
.modal--chamado { z-index: calc(var(--z-modal, 50) + 5); }

/* ====== A COMPARAÇÃO DA FICHA DO TÉCNICO (04/12) ======
   🚨 ESTA REGRA EXISTE PORQUE O CONFERIDOR DE CSS ME PEGOU. Eu escrevi
   `painel__dialogo--ficha` e `ficha__diff` no template e nenhuma das duas tinha
   regra: o navegador ignora classe inexistente EM SILÊNCIO e o elemento sai sem
   forma -- a tabela viria colada, sem respiro e com 420px de largura herdada
   da `.modal__caixa` global. Nenhuma trava de jsdom pega isso, porque o jsdom
   não faz layout.
   ⚠️ E o `.painel__dialogo` da tela da Operação NÃO alcança aqui: é `scoped`
   daquele componente. Mesma lição do `--chamado` logo acima. */
.painel__dialogo--ficha {
  width: min(760px, 100%);
  max-width: min(760px, 100%);
  padding: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  max-height: min(88vh, 820px);
}

/* 🚨 POR CIMA DO CARD, que já está por cima do quadro: a comparação é a caixa
   que escreve no cadastro do técnico, e caixa invisível atrás de outra já foi
   defeito aqui em 05/11. */
.modal--disparo { z-index: calc(var(--z-modal, 50) + 30); }

.ficha__diff {
  width: 100%;
  border-collapse: collapse;
  margin: var(--e-3) 0;
  font-size: 0.95rem;
}
.ficha__diff th,
.ficha__diff td {
  text-align: left;
  padding: var(--e-2) var(--e-3);
  border-bottom: 1px solid var(--borda, #E2E8F0);
  vertical-align: top;
}
.ficha__diff th {
  font-weight: 600;
  /* ⚠️ Cabeçalho que não contrasta com a linha deixa de ser cabeçalho. */
  background: var(--superficie-2, #F8FAFC);
  white-space: nowrap;
}
/* ⚠️ A coluna da marca fica estreita e centrada: ela é um gesto, não um dado,
   e larga ela empurra o "Vai ficar" para fora do campo de leitura. */
.ficha__diff th:first-child,
.ficha__diff td:first-child { width: 4rem; text-align: center; }
/* 🚨 O "está na ficha" é o valor que SAI, e ele não pode competir com o que
   entra: a decisão que a tela pede é olhar a coluna da direita. */
.ficha__diff td.fraco { color: var(--texto-fraco, #64748B); }

.modal__topo {
  display: flex; align-items: flex-start; gap: var(--e-3);
  padding: var(--e-4) var(--e-5);
  border-bottom: var(--borda-fina) solid var(--borda);
}
.modal__quem { flex: 1 1 auto; min-width: 0; }
.modal__cliente {
  margin: 0; font-size: var(--txt-lg); line-height: 1.25;
  color: var(--texto);
}
.modal__ident {
  margin: var(--e-1) 0 0; display: flex; flex-wrap: wrap;
  align-items: center; gap: var(--e-2);
  font-size: var(--txt-sm); color: var(--texto-fraco);
}
.modal__os { color: var(--texto); }
.modal__risco {
  width: 3px; height: 3px; border-radius: var(--r-full);
  background: var(--borda-forte);
}
.modal__fechar {
  flex: 0 0 auto; border: 0; background: transparent; cursor: pointer;
  font-size: var(--txt-md); color: var(--texto-fraco);
  padding: var(--e-1) var(--e-2); border-radius: var(--r-sm);
}
.modal__fechar:hover { background: var(--superficie-2); color: var(--texto); }

.modal__faixa {
  display: flex; flex-wrap: wrap; gap: var(--e-5);
  padding: var(--e-3) var(--e-5);
  background: var(--superficie-2);
  border-bottom: var(--borda-fina) solid var(--borda);
}
.faixa__medida { display: flex; flex-direction: column; gap: 2px; }
.faixa__rotulo {
  font-size: var(--txt-xs); color: var(--texto-fraco);
  text-transform: uppercase; letter-spacing: .04em;
}
/* ⚠️ 190px: largura do `<select>` de etapas. Sem um mínimo, ele encolhe para
   o tamanho da opção escolhida e muda de largura a cada troca -- a faixa
   inteira dançava. */
.faixa__select { min-width: 190px; }

/* 🚨 UMA rolagem só, e é esta: duas rolagens empilhadas (o palco e o corpo)
   foi um dos defeitos de 05/11. */
.modal__corpo {
  display: grid; gap: var(--e-5);
  padding: var(--e-5);
  overflow-y: auto;
}
.modal__corpo--duas { grid-template-columns: 1.3fr 1fr; }
/* O campo e o botão na MESMA linha, e o campo cresce: número de 5 dígitos num
   campo de largura total ao lado de um botão pequeno fica desequilibrado.
   ⚠️ `min-width: 0` para o campo poder encurtar em coluna estreita em vez de
   empurrar o botão para fora. */
.termo__linha { display: flex; gap: var(--e-2); align-items: center; }
/* ⚠️ A regra e da CLASSE, nao do descendente: a 12ª conferência de CSS
   reprovou o build porque `campo--termo` estava escrita no template e não
   existia em CSS nenhum -- a trava achou a própria órfã que eu criei, no
   dia em que ela nasceu. E a classe diz o PAPEL, que é o que a trava de
   tela também seleciona (`M13`). */
.campo--termo { flex: 1 1 auto; min-width: 0; }
@media (max-width: 760px) {
  .modal__corpo--duas { grid-template-columns: 1fr; }
}
.modal__coluna { display: flex; flex-direction: column; gap: var(--e-4); min-width: 0; }
.modal__secao {
  margin: 0; font-size: var(--txt-xs); font-weight: var(--peso-forte);
  text-transform: uppercase; letter-spacing: .04em; color: var(--texto-fraco);
}
/* ⚠️ A seção define o PRÓPRIO respiro: a `.modal__caixa` tem `padding: 0`
   agora, e filha direta sem padding colava na borda — o defeito D1 de 05/11. */
.modal__painel {
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md);
  background: var(--superficie);
  padding: var(--e-4);
}
.modal__painel h3 {
  margin: 0 0 var(--e-3); font-size: var(--txt-sm);
  display: flex; align-items: center; gap: var(--e-2);
}
/* 🚨 AS CLASSES `temas__*` SÃO REDECLARADAS AQUI, e não herdadas: as da
   Operação vivem no `<style scoped>` daquela TELA e não alcançam este
   componente. Foi a lição de 05/11 com o `max-width` do modal, e a de 12/11
   com a `.pilula`: nome de classe igual não é estilo igual. */
.modal__temas { display: flex; flex-direction: column; gap: var(--e-2); }
.temas__abas { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: var(--e-2); }
.temas__aba {
  text-align: left; min-height: 56px; padding: var(--e-2) var(--e-3);
  border: var(--borda-fina) solid var(--borda); border-radius: var(--r-sm, 6px);
  background: var(--superficie); color: var(--texto); cursor: pointer;
  display: flex; flex-direction: column; gap: 2px;
  transition: border-color .15s ease, box-shadow .15s ease;
}
.temas__aba:hover:not(:disabled) { box-shadow: var(--sombra-1); }
.temas__aba--ativa { border-color: var(--acento); box-shadow: var(--sombra-1); }
.temas__aba--apagada { border-style: dashed; opacity: .65; cursor: not-allowed; }
.temas__resumo { font-size: var(--txt-xs); color: var(--texto-fraco); }
.temas__corpo:empty { display: none; }
.temas__texto {
  margin: 0; white-space: pre-wrap; word-break: break-word;
  font-family: inherit; font-size: var(--txt-sm);
  background: var(--superficie-2); border-radius: var(--r-sm, 6px);
  padding: var(--e-3); max-height: 240px; overflow-y: auto;
}
.temas__respostas { margin: 0; display: grid; gap: var(--e-2); }
.temas__respostas dt {
  font-size: var(--txt-xs); color: var(--texto-fraco);
  text-transform: uppercase; letter-spacing: .03em;
}
.temas__respostas dd {
  margin: 0 0 var(--e-2); font-size: var(--txt-sm); color: var(--texto);
  overflow-wrap: anywhere;
}
.recados { list-style: none; margin: 0 0 var(--e-3); padding: 0;
           display: flex; flex-direction: column; gap: var(--e-2); }
/* 🔵 27/11 -- os anexos do formulário no card aberto. 🚨 Toda classe composta
   usada no template precisa de regra publicada, senão o navegador a ignora EM
   SILÊNCIO: é a 12ª conferência do `npm run build`. */
.anexo__bloco { margin-top: var(--e-3); }
.anexo__titulo {
  margin: 0 0 var(--e-2);
  font-size: var(--txt-xs); font-weight: var(--peso-forte);
  letter-spacing: .04em; text-transform: uppercase;
  color: var(--texto-apagado);
}
.anexo__lista {
  list-style: none; margin: 0; padding: 0;
  display: flex; flex-wrap: wrap; gap: var(--e-2);
}
.anexo__baixar {
  display: inline-flex; align-items: center; gap: var(--e-1);
  max-width: 260px; padding: var(--e-1) var(--e-2);
  font: inherit; font-size: var(--txt-sm);
  color: var(--acento); background: var(--acento-suave);
  border: var(--borda-fina) solid var(--acento-borda);
  border-radius: var(--r-full);
  cursor: pointer;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.anexo__baixar:hover:not(:disabled) { background: var(--superficie-2); }
.anexo__baixar:disabled { color: var(--texto-fraco); cursor: progress; }
.anexo__peso { flex-shrink: 0; font-size: var(--txt-xs); color: var(--texto-fraco); }

/* 🔵 27/11 -- o anexo da observação. 🚨 Toda classe composta usada no
   template precisa de regra publicada, senão o navegador a ignora EM SILÊNCIO
   e o elemento sai sem forma: é a 12ª conferência do `npm run build`, e ela já
   me pegou uma órfã hoje. */
.obs__anexar { cursor: pointer; }
.obs__escolhido {
  display: inline-flex; align-items: center; gap: var(--e-1);
  max-width: 220px; padding: 2px var(--e-2);
  font-size: var(--txt-sm); color: var(--texto-fraco);
  background: var(--superficie-2);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-full);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.obs__tirar {
  flex-shrink: 0; padding: 0 2px; border: 0; background: transparent;
  color: var(--texto-fraco); font: inherit; line-height: 1; cursor: pointer;
}
.obs__tirar:hover:not(:disabled) { color: var(--erro); }
/* ⚠️ Piso de largura porque o rótulo troca para *"Salvando…"*, que é mais
   curto: sem ele o botão encolhe debaixo do dedo no instante do clique. */
.obs__salvar { min-width: 10ch; }

.modal__passagens {
  list-style: none; margin: 0; padding: 0;
  display: flex; flex-direction: column; gap: var(--e-2);
  font-size: var(--txt-sm);
}
.modal__passagens li { display: flex; flex-wrap: wrap; gap: var(--e-2);
                       align-items: center; }
.modal__rodape--escrever textarea {
  width: 100%; resize: vertical;
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-sm); padding: var(--e-2);
  font: inherit; color: var(--texto); background: var(--superficie);
}
.modal__pe { display: flex; justify-content: flex-end; margin-top: var(--e-2); }

.modal__rodape {
  display: flex; flex-wrap: wrap; gap: var(--e-3);
  justify-content: space-between; align-items: center;
  padding: var(--e-4) var(--e-5);
  border-top: var(--borda-fina) solid var(--borda);
  background: var(--superficie-2);
}
.modal__agir { display: flex; flex-wrap: wrap; gap: var(--e-2); align-items: center; }

/* 🔵 A pergunta do desfecho fica NO LUGAR do botão. */
.desfecho__pergunta {
  display: inline-flex; align-items: center; gap: var(--e-2); flex-wrap: wrap;
}
.desfecho__rotulo {
  font-size: var(--txt-sm); font-weight: var(--peso-forte);
  color: var(--texto-fraco);
}
/* 🚨 O "Sim" da etapa 888 é uma `<a>`, não um `<button>` (D8: aba nova, e
   âncora não é comida por bloqueador de pop-up -- lição do `ModalKm.vue`).
   ⚠️ O `estilo/base.css:37` tem `a:hover { text-decoration: underline }`, e o
   `.botao:hover` só mexe no fundo: sem esta linha o "Sim" sublinharia no hover
   e os três botões da pergunta pareceriam de famílias diferentes. Nenhum teste
   de jsdom veria isso -- ele não faz layout. */
.desfecho__pergunta a.botao:hover { text-decoration: none; }
/* ⚠️ Nome PRÓPRIO e não `.botao:disabled`: este componente é `scoped`, e
   reusar um nome que já existe no global faria trava-por-texto virar sorteio.
   📏 `.5` é a mesma opacidade do `.botao:disabled` do `componentes.css`. */
.desfecho__sim--inerte { opacity: .5; pointer-events: none; }
.card__arquivado {
  display: inline-flex; align-items: center; gap: var(--e-1);
  padding: 1px var(--e-2);
  border: var(--borda-fina) solid var(--borda-forte);
  border-radius: var(--r-full);
  background: var(--superficie-2);
  font-size: var(--txt-xs); font-weight: var(--peso-forte);
  color: var(--texto-fraco);
}
.pilula {
  display: inline-flex; align-items: center;
  padding: 1px var(--e-2); border-radius: var(--r-full);
  background: var(--superficie-2); color: var(--texto-fraco);
  font-size: var(--txt-xs); font-weight: var(--peso-forte);
}
.nota { color: var(--texto-fraco); }
.pequeno { font-size: var(--txt-sm); }
</style>
