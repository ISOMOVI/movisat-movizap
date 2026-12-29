<script setup>
/* ============================================================================
   ORC_1.1 — Orçamentos.
   ----------------------------------------------------------------------------
   🔵 Pedido dele (26/10): *"Painel de orçamento salvo para consulta apenas;
   Consultar em grid os orçamentos aba nova 'Orçamentos' (como das ligações)"*.

   🚨 NÃO SE EDITA NEM SE EMITE AQUI, E A TELA DIZ ISSO EM TEXTO. Orçamento
   emitido não muda de conteúdo: o `reenviar` do backend remonta o MESMO papel
   a partir do que está gravado.
   🆕 09/12 (M9), dele: "3 sim" — CANCELAR entrou: marca com motivo, não apaga
   (o número continua gasto e o PDF que foi ao cliente continua lá). Só para
   quem pode EMITIR (`ATD_1.2`), a mesma regra da rota. Quem emite é o modal de agendar, na conversa do
   técnico. O precedente é o card do `PNL_1.1`, que escreve por que não se
   arrasta.

   🚨 O VALOR JÁ CHEGA ESCRITO. O backend manda `total` ("629,00") junto com
   `total_centavos`, porque `orcamento.reais()` é o único lugar do projeto que
   escreve centavos em português. Dividir por 100 aqui seria um segundo lugar,
   com outra regra de arredondamento — e seria o grid divergindo do PDF.

   🚨 O NOME DO TÉCNICO VEM DO HARMONIT, não do contato: em conversa de técnico
   o `contato.nome` é o telefone cru. Quem resolve isso é o backend; a tela só
   mostra o que veio.

   🚨 O PDF SAI POR `/api/midia/{id}/ver`, que já existia. Ele é uma `midia` de
   conversa, e essa rota já serve quem tem `ATD_1.2` — a mesma permissão desta
   aba. Vem por `pedirBlob` porque o token vive no cabeçalho, e o navegador não
   o manda sozinho num `<a href>`.
   ============================================================================ */
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'

import { api, pedirBlob, ErroDeApi } from '../api/cliente.js'
import { codigosPermitidos } from '../estado/sessao.js'
import AjudaDaTela from '../componentes/AjudaDaTela.vue'
import AbasDoHub from './operacional/AbasDoHub.vue'
import EditarOrcamento from '../componentes/EditarOrcamento.vue'
import { useRoute } from 'vue-router'

const dados = ref({ itens: [], total: 0, paginas: 1, soma: '0,00' })
const filtros = ref({ tecnicos: [], atendentes: [] })
const carregando = ref(true)
const erro = ref('')

const de = ref('')
const ate = ref('')
const numero = ref('')
const osNumero = ref('')
const tecnicoId = ref('')
const atendenteId = ref('')
const soComPdf = ref(false)
const pagina = ref(1)

/* 🆕 11/12, dele: *"quando clicar em abrir o orçamento no painel, abra ele em
   outra aba no leitor de PDF e não embaixo na mesma tela"*. Cada blob é
   memória presa até o revoke: as urls abertas são soltas ao sair da tela (a
   aba do PDF que já carregou continua mostrando o documento). */
const urlsAbertas = []

const vazio = computed(() => !carregando.value && !dados.value.itens.length)

function parametros() {
  const p = new URLSearchParams()
  if (de.value) p.set('de', de.value)
  if (ate.value) p.set('ate', ate.value)
  if (numero.value.trim()) p.set('numero', numero.value.trim())
  if (osNumero.value.trim()) p.set('os_numero', osNumero.value.trim())
  if (tecnicoId.value) p.set('tecnico_contato_id', tecnicoId.value)
  if (atendenteId.value) p.set('atendente_id', atendenteId.value)
  if (soComPdf.value) p.set('com_pdf', 'true')
  return p
}

async function carregar() {
  carregando.value = true
  try {
    const p = parametros()
    p.set('pagina', String(pagina.value))
    dados.value = await api.get(`/api/orcamentos?${p.toString()}`)
    erro.value = ''
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Falha ao ler os orçamentos.'
  } finally {
    carregando.value = false
  }
}

function buscar() {
  pagina.value = 1
  carregar()
}

watch(pagina, carregar)

/* 🆕 10/12: editar (mesmo número, versão + 1, reenvia ao técnico). A trava e o
   histórico vêm do servidor. Quem pode: quem pode emitir (`ATD_1.2`). O modal do
   técnico chega aqui por `?editar=<id>` e o "Ver todos" por `?tecnico_contato_id=`. */
const route = useRoute()
const editando = ref(null)
function abrirEditar(o) { editando.value = o.id }
function aoSalvar() { carregar() }

onMounted(async () => {
  const q = route?.query || {}
  if (q.tecnico_contato_id) tecnicoId.value = String(q.tecnico_contato_id)
  if (q.editar && Number(q.editar) > 0) editando.value = Number(q.editar)
  try {
    filtros.value = await api.get('/api/orcamentos/filtros')
  } catch {
    /* os seletores são conveniência, não pré-requisito do grid */
    filtros.value = { tecnicos: [], atendentes: [] }
  }
  await carregar()
})

onUnmounted(() => soltarPdf())

/* 🆕 11/12: `os_gravacao` é o que o servidor guardou da última gravação na OS. */
function osNaoAtualizada(o) {
  const g = o.os_gravacao
  return Boolean(g && g.ligado && !o.cancelado_em && (g.motivo || (g.os || []).some((l) => !l.ok)))
}
function motivoDaOs(o) {
  const g = o.os_gravacao || {}
  return [g.motivo, ...(g.os || []).filter((l) => !l.ok).map((l) => `OS ${l.numero_os}: ${l.motivo}`)]
    .filter(Boolean).join(' · ')
}

function soltarPdf() {
  while (urlsAbertas.length) URL.revokeObjectURL(urlsAbertas.pop())
}

async function abrirPdf(o) {
  /* 🚨 A ABA NASCE NO CLIQUE, antes do `await`: aberta depois da resposta, o
     navegador a trata como pop-up e bloqueia -- e o clique pareceria não
     fazer nada. O PDF chega e a aba, que já existe, vai até ele. */
  const aba = window.open('', '_blank')
  try {
    const blob = await pedirBlob(`/api/midia/${o.midia_id}/ver`)
    /* ⚠️ O tipo é dito aqui: sem `application/pdf` o navegador baixa o
       arquivo em vez de abrir no leitor. */
    const url = URL.createObjectURL(new Blob([blob], { type: 'application/pdf' }))
    urlsAbertas.push(url)
    if (aba) aba.location.href = url
    else erro.value = 'O navegador bloqueou a nova aba. Permita pop-ups para o painel e clique em abrir de novo.'
  } catch (e) {
    if (aba) aba.close()
    erro.value = e instanceof ErroDeApi
      ? e.message
      : 'Não consegui abrir o PDF deste orçamento.'
  }
}

async function baixarPdf(o) {
  try {
    const blob = await pedirBlob(`/api/midia/${o.midia_id}/ver`)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `orcamento-${o.numero}.pdf`
    a.click()
    URL.revokeObjectURL(url)
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui baixar o PDF.'
  }
}

function limpar() {
  de.value = ''
  ate.value = ''
  numero.value = ''
  osNumero.value = ''
  tecnicoId.value = ''
  atendenteId.value = ''
  soComPdf.value = false
  buscar()
}

/* 🆕 09/12 (M9): cancelar com motivo. Quem pode: quem pode emitir. */
const podeCancelar = computed(() => !!codigosPermitidos.value?.has?.('ATD_1.2'))
const cancelando = ref(null)
const motivo = ref('')
const erroCancelar = ref('')
const salvandoCancelar = ref(false)

function abrirCancelar(o) {
  cancelando.value = o
  motivo.value = ''
  erroCancelar.value = ''
}
function fecharCancelar() {
  cancelando.value = null
}
async function confirmarCancelar() {
  if (!cancelando.value || !motivo.value.trim()) return
  salvandoCancelar.value = true
  erroCancelar.value = ''
  try {
    await api.post(`/api/orcamentos/${cancelando.value.id}/cancelar`, { motivo: motivo.value.trim() })
    cancelando.value = null
    await carregar()
  } catch (e) {
    erroCancelar.value = e instanceof ErroDeApi ? e.message : 'Não deu para cancelar.'
  } finally {
    salvandoCancelar.value = false
  }
}

function data(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
}
</script>

<template>
  <div class="tela">
    <AbasDoHub atual="orcamentos" />
    <header class="tela__cabecalho">
      <div>
        <h1>Orçamentos</h1>
        <AjudaDaTela>
          Os orçamentos já emitidos, com número, técnico, valor, as OS que o
          documento imprime e o PDF. A busca por número é exata: número de
          orçamento é documento, e o 1 não casa com o 10.
        </AjudaDaTela>
      </div>
      <div class="linha">
        <span class="chip">{{ dados.total }} orçamentos</span>
        <span v-if="dados.cancelados" class="chip">{{ dados.cancelados }} cancelado(s)</span>
        <span class="chip chip--acento">R$ {{ dados.soma }}</span>
      </div>
    </header>

    <!-- 🆕 10/12: a regra mudou (dele) -- orçamento se EDITA enquanto as OS dele
         estão na 1ª etapa do fechamento dos técnicos; depois disso, trava. A
         frase antiga ("aqui não se edita") viraria tela que mente (`M12`). -->
    <p class="aviso aviso--info orc__regra">
      <i class="bi bi-info-circle aviso__icone" aria-hidden="true"></i>
      <span>
        <strong>Editar</strong> mantém o número, gera uma nova versão e reenvia o PDF
        ao técnico — só enquanto as OS dele estão na 1ª etapa do fechamento dos
        técnicos. O que saiu errado também se <strong>cancela</strong>, com motivo.
        Tudo fica no histórico. Para emitir, abra a conversa do técnico e use
        <em>Agendar</em>. A numeração fica em Configuração › Orçamento.
      </span>
    </p>

    <section class="cartao tela__bloco">
      <div class="cartao__corpo linha linha--quebra">
        <label class="campo">
          <span class="campo__rotulo">De</span>
          <input v-model="de" class="campo__entrada" type="date" />
        </label>
        <label class="campo">
          <span class="campo__rotulo">Até</span>
          <input v-model="ate" class="campo__entrada" type="date" />
        </label>
        <label class="campo campo--curto">
          <span class="campo__rotulo">Nº</span>
          <input
            v-model="numero"
            class="campo__entrada"
            type="search"
            inputmode="numeric"
            placeholder="exato"
            @keyup.enter="buscar"
          />
        </label>
        <label class="campo campo--curto">
          <span class="campo__rotulo">OS</span>
          <input
            v-model="osNumero"
            class="campo__entrada"
            type="search"
            inputmode="numeric"
            placeholder="nº da OS"
            @keyup.enter="buscar"
          />
        </label>
        <label class="campo">
          <span class="campo__rotulo">Técnico</span>
          <select v-model="tecnicoId" class="campo__entrada" @change="buscar">
            <option value="">todos</option>
            <option v-for="t in filtros.tecnicos" :key="t.contato_id" :value="t.contato_id">
              {{ t.tecnico }} ({{ t.orcamentos }})
            </option>
          </select>
        </label>
        <label class="campo">
          <span class="campo__rotulo">Emitido por</span>
          <select v-model="atendenteId" class="campo__entrada" @change="buscar">
            <option value="">todos</option>
            <option
              v-for="a in filtros.atendentes"
              :key="a.atendente_id"
              :value="a.atendente_id"
            >
              {{ a.nome }} ({{ a.orcamentos }})
            </option>
          </select>
        </label>
        <label class="campo campo--caixa">
          <input v-model="soComPdf" type="checkbox" @change="buscar" />
          <span class="campo__rotulo">só com PDF</span>
        </label>

        <button class="botao botao--primario" type="button" @click="buscar">
          <i class="bi bi-search" aria-hidden="true"></i> Buscar
        </button>
        <button class="botao botao--contorno" type="button" @click="limpar">
          limpar
        </button>
      </div>
    </section>

    <p v-if="erro" class="aviso aviso--erro" role="alert">
      <i class="bi bi-exclamation-octagon aviso__icone" aria-hidden="true"></i>
      <span>{{ erro }}</span>
    </p>

    <p v-if="carregando" class="linha fraco">
      <span class="girando"></span> Lendo…
    </p>

    <div v-else-if="vazio" class="vazio">
      <i class="bi bi-receipt-cutoff vazio__icone" aria-hidden="true"></i>
      <p class="vazio__titulo">Nenhum orçamento neste filtro</p>
      <p>
        Orçamento se emite na conversa do técnico, pelo botão
        <strong>Agendar</strong> — esta aba só mostra os que já saíram.
      </p>
    </div>

    <section v-else class="cartao tela__bloco">
      <div class="tabela--rolavel">
        <table class="tabela">
          <thead>
            <tr>
              <th>Nº</th>
              <th>Quando</th>
              <th>Técnico</th>
              <th>Linhas</th>
              <th>Total</th>
              <th>OS</th>
              <th>Agendamento</th>
              <th>PDF</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="o in dados.itens" :key="o.id" :class="{ 'orc__cancelado': o.cancelado_em }">
              <td><span class="chip chip--codigo">{{ o.numero }}</span></td>
              <td class="pequeno fraco">{{ data(o.criado_em) }}</td>
              <td>
                <strong class="pequeno">{{ o.tecnico || '—' }}</strong>
                <p class="apagado pequeno">emitido por {{ o.atendente || '—' }}</p>
              </td>
              <td>
                <p v-for="i in o.itens" :key="i.ordem" class="pequeno orc__linha">
                  {{ i.servico }}
                  <span class="apagado">{{ i.quantidade_texto }} × R$ {{ i.preco_unit }}</span>
                  <span class="mono">R$ {{ i.valor }}</span>
                </p>
              </td>
              <td class="mono">
                <span :class="{ 'orc__riscado': o.cancelado_em }">R$ {{ o.total }}</span>
                <template v-if="o.cancelado_em">
                  <span class="chip chip--pequeno chip--erro">Cancelado</span>
                  <p class="apagado pequeno">
                    {{ o.cancelado_motivo }}
                    <br />{{ o.cancelado_por_nome || '—' }} · {{ data(o.cancelado_em) }}
                  </p>
                </template>
              </td>
              <td>
                <!-- ⚠️ `ordens_os` é array de números, SEM chave estrangeira:
                     a OS vive no Harmonit. Então aqui é o número, e nada mais
                     se promete sobre ele. -->
                <template v-if="o.ordens_os.length">
                  <span v-for="n in o.ordens_os" :key="n" class="chip chip--pequeno mono">
                    {{ n }}
                  </span>
                </template>
                <span v-else class="apagado pequeno">sem OS</span>
                <!-- 🆕 11/12: o valor do orçamento não chegou à OS. O detalhe e
                     o "gravar de novo" estão no editar. -->
                <span v-if="osNaoAtualizada(o)" class="orc__os-pendente" :title="motivoDaOs(o)">
                  <i class="bi bi-exclamation-triangle" aria-hidden="true"></i> OS não atualizada
                </span>
              </td>
              <td>
                <template v-if="o.agendamento">
                  <span class="chip chip--ok chip--pequeno">{{ o.agendamento.estado }}</span>
                  <p class="apagado pequeno">
                    {{ data(o.agendamento.inicio) }}
                    <br />{{ o.agendamento.cliente_nome }}
                  </p>
                </template>
                <!-- "sem agendamento" é o estado COMUM (1 de 3 em 26/10), não
                     defeito: o elo só existe quando o orçamento foi emitido
                     antes do compromisso, no mesmo modal. -->
                <span v-else class="apagado pequeno">—</span>
              </td>
              <td>
                <div v-if="o.midia_id" class="orc__pdf">
                  <button
                    class="botao botao--pequeno botao--contorno"
                    type="button"
                    @click="abrirPdf(o)"
                  >
                    <i class="bi bi-file-earmark-pdf" aria-hidden="true"></i>
                    abrir
                  </button>
                  <button
                    class="botao botao--pequeno botao--contorno"
                    type="button"
                    title="Baixar o PDF"
                    @click="baixarPdf(o)"
                  >
                    <i class="bi bi-download" aria-hidden="true"></i>
                  </button>
                </div>
                <span v-else class="apagado pequeno">sem PDF</span>
                <button
                  v-if="podeCancelar && !o.cancelado_em"
                  class="botao botao--pequeno botao--contorno orc__editar"
                  type="button"
                  @click="abrirEditar(o)"
                >
                  editar
                </button>
                <button
                  v-if="podeCancelar && !o.cancelado_em"
                  class="botao botao--pequeno botao--fantasma orc__cancelar"
                  type="button"
                  @click="abrirCancelar(o)"
                >
                  cancelar
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 🆕 11/12, dele: o PDF abre em OUTRA ABA, no leitor do navegador. O
           visor que ficava aqui embaixo saiu. -->

      <nav v-if="dados.paginas > 1" class="linha orc__paginacao">
        <button
          class="botao botao--contorno botao--pequeno"
          :disabled="pagina <= 1"
          @click="pagina -= 1"
        >
          anterior
        </button>
        <span class="pequeno fraco">{{ pagina }} / {{ dados.paginas }}</span>
        <button
          class="botao botao--contorno botao--pequeno"
          :disabled="pagina >= dados.paginas"
          @click="pagina += 1"
        >
          próxima
        </button>
      </nav>
    </section>

    <EditarOrcamento v-if="editando" :orcamento-id="editando"
                     @fechar="editando = null" @salvo="aoSalvar" />

    <!-- 🆕 09/12 (M9): o motivo é obrigatório; o botão só liga com texto. -->
    <div v-if="cancelando" class="orc__fundo" @click.self="fecharCancelar">
      <div class="orc__dialogo" role="dialog" aria-modal="true" aria-label="Cancelar orçamento">
        <strong>Cancelar o orçamento nº {{ cancelando.numero }}</strong>
        <p class="pequeno apagado">
          O número continua gasto e o documento continua no histórico.
          <template v-if="cancelando.midia_id">O PDF já enviado na conversa continua lá.</template>
        </p>
        <label class="pequeno" for="orc_motivo">Motivo</label>
        <textarea id="orc_motivo" v-model="motivo" class="campo__entrada" rows="3" maxlength="500"></textarea>
        <p v-if="erroCancelar" class="aviso aviso--erro">{{ erroCancelar }}</p>
        <div class="linha orc__dialogo-acoes">
          <button class="botao botao--contorno" type="button" @click="fecharCancelar">voltar</button>
          <button
            class="botao botao--perigo"
            type="button"
            :disabled="!motivo.trim() || salvandoCancelar"
            @click="confirmarCancelar"
          >
            Cancelar orçamento
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.tela { max-width: 1240px; }

.tela__cabecalho {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--e-4);
  flex-wrap: wrap;
  margin-bottom: var(--e-5);
}
.tela__cabecalho p { max-width: var(--largura-texto); margin-top: var(--e-1); }

.tela__bloco { margin-bottom: var(--e-4); overflow: hidden; }

.orc__regra { margin-bottom: var(--e-4); }

.linha--quebra { flex-wrap: wrap; gap: var(--e-3); align-items: flex-end; }
.campo--curto { max-width: 120px; }
.campo--caixa { flex-direction: row; align-items: center; gap: var(--e-2); }

.orc__linha {
  display: flex;
  gap: var(--e-2);
  flex-wrap: wrap;
  align-items: baseline;
  margin: 0;
}

.orc__pdf { display: flex; gap: var(--e-2); align-items: center; flex-wrap: wrap; }
/* 🆕 09/12 (M9): o cancelado fica visível, apagado e riscado. */
.orc__cancelado td { opacity: .72; }
.orc__riscado { text-decoration: line-through; }
.orc__cancelar { margin-top: var(--e-2); }
.orc__editar { margin-top: var(--e-2); margin-right: var(--e-1); }
.orc__fundo {
  position: fixed; inset: 0; z-index: var(--z-flutuante);
  background: rgba(15, 23, 42, .35);
  display: flex; align-items: center; justify-content: center;
}
.orc__dialogo {
  background: var(--superficie); border: 1px solid var(--borda); border-radius: var(--r-md);
  box-shadow: var(--sombra-2); padding: var(--e-4); width: min(440px, 92vw);
  display: flex; flex-direction: column; gap: var(--e-2);
}
.orc__dialogo-acoes { justify-content: flex-end; gap: var(--e-2); }
.orc__os-pendente {
  display: inline-flex; align-items: center; gap: var(--e-1);
  color: var(--aviso-texto); font-size: var(--txt-xs); font-weight: var(--peso-forte);
}


.orc__paginacao { justify-content: center; gap: var(--e-3); padding: var(--e-3); }
</style>
