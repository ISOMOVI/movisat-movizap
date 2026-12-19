<!-- ===========================================================================
  Pagamento técnicos — desde 16/12/2026 a 1ª coluna da aba Serviço dos técnicos (migração 157,
  pedido dele); nasceu no Financeiro (10/12/2026, mockup aprovado:
  *"mockup perfeito"*). Os pedidos do formulário chegam aqui e aparecem
  AGRUPADOS por técnico e dia de pagamento (sexta). Abrir o grupo mostra cada
  pedido com o que diverge CAMPO A CAMPO (pedido × orçamento × ERP) e as ações.
  🔵 "sem técnico identificado" é só para ver: não aprova, não paga.
  Regra inteira em `movizap/pagamento_tecnicos.py`; rotas `/api/pagamento-tecnicos/*`.
=========================================================================== -->
<script setup>
import { computed, onMounted, ref } from 'vue'
import { api, ErroDeApi } from '../api/cliente.js'
import HistoricoDoPainel from './HistoricoDoPainel.vue'

const BASE = '/api/pagamento-tecnicos'
/* 16/12: quem hospeda a coluna relê o próprio quadro -- aprovar um pedido é o que põe o serviço
   na Movimentação. */
const emit = defineEmits(['mudou'])
const dados = ref(null)
const carregando = ref(true)
const erro = ref('')
const aviso = ref('')
const aberto = ref(null)          // o grupo do modal
const somenteVer = ref(false)     // o "sem técnico identificado"
const motivoDe = ref(null)        // { id, estado, texto }
const ocupado = ref(false)
/* 🆕 16/12, dele: *"filtro de data do formulário pedido e + a data atual da origem dos valores"* ·
   *"obviamente era dentro do card aberto, pois cada técnico é um fechamento"* · *"e mantenha o design
   dos filtros também"*. O filtro é DESTE técnico (a chave é o técnico, como no card da Movimentação),
   mora dentro do card aberto, com o mesmo desenho de lá, e filtra pela data em que o PEDIDO chegou.
   🚨 As duas travas da Movimentação valem aqui: o evento é `change` (valor comitado) e limite com ano
   implausível é limite que não existe -- senão digitar o ano esvazia o card. */
const FILTRO_VAZIO = { de: '', ate: '' }
const filtros = ref({})
const chaveDo = (g) => (somenteVer.value ? 'sem' : g.tecnico_contato_id)
const filtroDo = (g) => (g && filtros.value[chaveDo(g)]) || FILTRO_VAZIO
function definirFiltro(g, campo, valor) { filtros.value = { ...filtros.value, [chaveDo(g)]: { ...filtroDo(g), [campo]: valor } } }
function limparFiltro(g) { filtros.value = { ...filtros.value, [chaveDo(g)]: { de: '', ate: '' } } }
const limiteValido = (iso) => /^\d{4}-\d{2}-\d{2}$/.test(iso) && iso.slice(0, 4) >= '1900'
const limites = computed(() => { const f = filtroDo(aberto.value); return { de: limiteValido(f.de) ? f.de : '', ate: limiteValido(f.ate) ? f.ate : '' } })
const filtrando = computed(() => !!(limites.value.de || limites.value.ate))
/* ⚠️ Pedido sem data fica de fora de um filtro de período: ele não está "dentro". */
const pedidosVisiveis = computed(() => (aberto.value?.pedidos || []).filter((p) => {
  if (!filtrando.value) return true
  if (!p.data_iso) return false
  return (!limites.value.de || p.data_iso >= limites.value.de) && (!limites.value.ate || p.data_iso <= limites.value.ate)
}))
const foraDoPeriodo = computed(() => (aberto.value?.pedidos || []).length - pedidosVisiveis.value.length)
const brl = (centavos) => (centavos / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
/* As quatro caixas do card: sem filtro, as do servidor; com filtro, a mesma conta de lá só sobre o período. */
const resumo = computed(() => {
  const g = aberto.value
  if (!g) return null
  if (!filtrando.value) return { pedido: g.pedido, erp: g.erp, aprovados: g.aprovados, aprovado: g.aprovado, para_resolver: g.para_resolver }
  const r = { pedido: 0, erp: 0, aprovados: 0, aprovado: 0, para_resolver: 0 }
  for (const p of pedidosVisiveis.value) {
    if (['descartado', 'substituido'].includes(p.estado)) continue
    r.pedido += p.valor_centavos || 0
    r.erp += p.erp_centavos || 0
    if (p.estado === 'aprovado') { r.aprovados += 1; r.aprovado += p.valor_centavos || 0 } else if (!p.conferido) r.para_resolver += 1
  }
  return { pedido: brl(r.pedido), erp: brl(r.erp), aprovados: r.aprovados, aprovado: brl(r.aprovado), para_resolver: r.para_resolver }
})
function dataHora(iso) {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? '' : d.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

const CAMPO = {
  valor: 'Valor', os: 'OS', os_erp: 'OS', tecnico: 'Técnico',
  orcamento: 'Orçamento', duplicado: 'Duplicado',
}
const ESTADO = {
  aberto: '', aprovado: 'aprovado', devolvido: 'devolvido ao técnico',
  descartado: 'descartado', substituido: 'substituído', pago: 'pago',
}

function plural(n, um, varios) { return `${n} ${n === 1 ? um : varios}` }

async function carregar() {
  carregando.value = true
  erro.value = ''
  try {
    dados.value = await api.get(`${BASE}/grupos`)
    if (aberto.value) {
      const vivo = somenteVer.value
        ? dados.value.sem_tecnico
        : dados.value.grupos.find((g) => g.tecnico_contato_id === aberto.value.tecnico_contato_id)
      if (vivo && vivo.pedidos.length) aberto.value = vivo
      else fechar()
    }
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui ler os pedidos de pagamento.'
  } finally {
    carregando.value = false
  }
}

function abrir(grupo, soVer = false) {
  aberto.value = grupo
  somenteVer.value = soVer
  motivoDe.value = null
  aviso.value = ''
}
function fechar() {
  aberto.value = null
  motivoDe.value = null
  perguntandoFechar.value = false
}
/* 🆕 18/12 (item 30 b dele: *"'X' e clique fora em todos os cards abertos, perguntando se mantém as
   alterações"*). O que se perde ao fechar este card é o MOTIVO já digitado (devolver, descartar ou
   aprovar com justificativa). Sem ele, fecha direto; com ele, pergunta: Manter fecha e GUARDA o motivo
   (ele volta quando a mesma ação for pedida de novo naquele pedido), Descartar fecha e apaga,
   Continuar editando volta ao card. */
const perguntandoFechar = ref(false)
const rascunhos = ref({})            // `${pedido}:${estado}` -> texto
function pedirFechar() {
  if (motivoDe.value && String(motivoDe.value.texto || '').trim()) { perguntandoFechar.value = true; return }
  fechar()
}
function manterEFechar() {
  const m = motivoDe.value
  if (m) rascunhos.value = { ...rascunhos.value, [`${m.id}:${m.estado}`]: m.texto }
  fechar()
}
function descartarEFechar() {
  const m = motivoDe.value
  if (m) {
    const r = { ...rascunhos.value }
    delete r[`${m.id}:${m.estado}`]
    rascunhos.value = r
  }
  fechar()
}

async function agir(caminho, corpo, frase) {
  ocupado.value = true
  erro.value = ''
  aviso.value = ''
  try {
    const r = await api.post(`${BASE}${caminho}`, corpo || {})
    /* 🆕 17/12: aprovado com valor diferente do ERP, o valor do pedido foi gravado na OS -- a tela diz em quais. */
    const gravadas = ((r && r.valor_na_os && r.valor_na_os.os) || []).map((x) => x.numero_os)
    aviso.value = gravadas.length ? `${frase} Valor do pedido gravado na OS ${gravadas.join(', ')}.` : frase
    motivoDe.value = null
    await carregar()
    emit('mudou')
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'A ação não foi feita.'
  } finally {
    ocupado.value = false
  }
}

function aprovar(p) { return agir(`/pedido/${p.id}/estado`, { estado: 'aprovado' }, `#${p.id} aprovado.`) }
function desfazer(p) { return agir(`/pedido/${p.id}/estado`, { estado: 'aberto' }, `#${p.id} voltou a aberto.`) }
function pedirMotivo(p, estado) { motivoDe.value = { id: p.id, estado, texto: rascunhos.value[`${p.id}:${estado}`] || '' } }
function confirmarMotivo() {
  const m = motivoDe.value
  /* 16/12: `aprovado` passa por aqui quando o pedido tem divergência -- a justificativa é obrigatória. */
  const frase = m.estado === 'descartado' ? `#${m.id} descartado.`
    : m.estado === 'aprovado' ? `#${m.id} aprovado com justificativa.` : `#${m.id} devolvido ao técnico.`
  /* 🆕 18/12: o rascunho guardado por "Manter" sai quando o motivo é de fato enviado. */
  const r = { ...rascunhos.value }
  delete r[`${m.id}:${m.estado}`]
  rascunhos.value = r
  return agir(`/pedido/${m.id}/estado`, { estado: m.estado, motivo: m.texto }, frase)
}
function substituir(p, anteriorId) {
  return agir(`/pedido/${p.id}/substituir`, { anterior_id: anteriorId },
    `#${anteriorId} substituído pelo #${p.id}.`)
}
function aprovarConferidos() {
  /* 16/12: com o filtro do card, aprova só o período que está à vista. */
  return agir('/aprovar-conferidos', { tecnico_contato_id: aberto.value.tecnico_contato_id,
                                     de: limites.value.de || null, ate: limites.value.ate || null },
    'Conferidos aprovados.')
}
function concluirPagos() { return agir('/concluir-pagos', {}, 'Pagos concluídos.') }

/* 🆕 17/12, dele: *"não pode aprovar técnico sem cadastro"*. O servidor recusa; a tela já diz antes do clique.
   ⚠️ `=== null`, não "falso": resposta sem o campo não trava nada. */
const PORQUE_SEM_CADASTRO = 'Técnico sem cadastro no Harmonit: cadastre o técnico para poder aprovar.'
const semCadastro = computed(() => !!aberto.value && !somenteVer.value && aberto.value.harmonit_tecnico_id === null)
const conferidosAbertos = computed(() => pedidosVisiveis.value
  .filter((p) => p.estado === 'aberto' && p.conferido))
const anterioresVivos = (p) => (p.duplicado || []).filter((d) => d.anterior)
/* 16/12 (fluxo): os nomes das colunas para dizer onde o serviço já está, e por que o Desfazer está cinza. */
const COLUNA = { movimentacao: 'Movimentação', preparacao: 'Preparação', validacao: 'Validação', procfy: 'Procfy', enviado: 'Pagamento enviado' }
const porQueNaoDesfaz = (p) => (p.ja_seguiu || []).map((x) => `OS ${x.numero_os} já está em ${COLUNA[x.coluna] || x.coluna}`).join('; ')
  + ': devolva o serviço à Movimentação antes de desfazer.'
const ROTULO_DO_MOTIVO = { descartado: 'Motivo para descartar o', devolvido: 'Motivo para devolver o', aprovado: 'Justificativa para aprovar o' }

onMounted(carregar)
defineExpose({ carregar })
</script>

<template>
  <div class="pgt">
    <p v-if="erro && !aberto" class="pgt__erro" role="alert">{{ erro }}</p>
    <p v-if="aviso && !aberto" class="pgt__ok" role="status">{{ aviso }}</p>
    <p v-if="carregando && !dados" class="nota pequeno">Lendo os pedidos…</p>

    <template v-if="dados">
      <p class="pgt__resumo">
        <span>Pago em <strong>{{ dados.dia_de_pagamento }}</strong></span>
        <span>{{ plural(dados.grupos.length, 'grupo', 'grupos') }} ·
          {{ plural(dados.pedidos, 'pedido', 'pedidos') }}</span>
        <span>Pedido {{ dados.pedido }} · ERP {{ dados.erp }}</span>
      </p>
      <p v-if="!dados.erp_respondeu" class="pgt__aviso">
        O ERP não respondeu agora: o valor do ERP não foi conferido.
      </p>

      <button v-for="g in dados.grupos" :key="g.tecnico_contato_id"
              class="pgt__grupo" type="button" @click="abrir(g)">
        <span class="pgt__linha">
          <strong class="pgt__nome" :title="g.tecnico">{{ g.tecnico }}</strong>
          <span class="pgt__data">paga {{ g.dia_de_pagamento }}</span>
        </span>
        <span class="pgt__sub">
          {{ plural(g.pedidos.length, 'pedido', 'pedidos') }} · {{ g.os }} OS
          <template v-if="g.documento"> · {{ g.documento }}</template>
        </span>
        <span class="pgt__valores">
          <span class="pgt__valor">
            <span class="pgt__rotulo">Pedido</span><strong>{{ g.pedido }}</strong>
          </span>
          <span class="pgt__valor">
            <span class="pgt__rotulo">ERP (pag. + km)</span><strong>{{ g.erp }}</strong>
          </span>
        </span>
        <span class="pgt__selos">
          <span v-if="g.aprovados" class="pgt__selo pgt__selo--neutro">{{ g.aprovados }} aprovado(s)</span>
          <span v-if="g.conferidos" class="pgt__selo pgt__selo--neutro">{{ g.conferidos }} conferido(s)</span>
          <span v-if="g.para_resolver" class="pgt__selo pgt__selo--aviso">
            {{ g.para_resolver }} para resolver
          </span>
        </span>
      </button>

      <button v-if="dados.sem_tecnico.pedidos.length" class="pgt__grupo pgt__grupo--sem"
              type="button" @click="abrir(dados.sem_tecnico, true)">
        <span class="pgt__linha">
          <strong class="pgt__nome">sem técnico identificado</strong>
          <span class="pgt__data">{{ dados.sem_tecnico.pedido }}</span>
        </span>
        <span class="pgt__sub">
          {{ plural(dados.sem_tecnico.pedidos.length, 'pedido', 'pedidos') }} · só para ver,
          não gera pagamento
        </span>
      </button>

      <details v-if="dados.a_parte.length" class="pgt__aparte">
        <summary>À parte · {{ plural(dados.a_parte.length, 'pedido', 'pedidos') }}</summary>
        <ul class="pgt__lista">
          <li v-for="p in dados.a_parte" :key="p.id">#{{ p.id }} {{ p.nome }} — {{ p.por_que }}</li>
        </ul>
      </details>

      <p v-if="!dados.grupos.length && !dados.sem_tecnico.pedidos.length" class="nota pequeno">
        Nenhum pedido de pagamento aberto.
      </p>
      <button v-if="dados.grupos.some((g) => g.aprovados)" class="botao botao--contorno botao--pequeno"
              type="button" :disabled="ocupado" @click="concluirPagos">
        Concluir os pagos
      </button>
    </template>

    <Teleport to="body">
      <div v-if="aberto" class="pgt__fundo" @click.self="pedirFechar">
        <div class="pgt__modal" role="dialog" aria-modal="true"
             :aria-label="somenteVer ? 'Sem técnico identificado' : `Pagamento de ${aberto.tecnico}`">
          <div class="pgt__cabeca">
            <div>
              <h2 class="pgt__titulo">{{ somenteVer ? 'Sem técnico identificado' : aberto.tecnico }}</h2>
              <p class="pgt__sub">
                <template v-if="somenteVer">Só para ver: sem técnico, não gera pagamento.</template>
                <template v-else>Pagamento de {{ aberto.dia_de_pagamento }}<template v-if="aberto.documento"> · {{ aberto.documento }}</template></template>
              </p>
            </div>
            <!-- 🆕 16/12, dele: o histórico de alterações dos pedidos DESTE técnico, ao lado do Fechar. -->
            <div class="pgt__cabeca-acoes">
              <HistoricoDoPainel v-if="!somenteVer" codigo="PNL_1.6" :pedidos="aberto.pedidos.map((p) => p.id)" :nome="aberto.tecnico" />
              <button class="botao botao--contorno" type="button" @click="pedirFechar">Fechar</button>
              <!-- 🆕 18/12: o "X" no canto, pelo mesmo caminho do Fechar e do clique fora. -->
              <button class="pgt__x" type="button" aria-label="Fechar" title="Fechar" @click="pedirFechar">
                <i class="bi bi-x-lg" aria-hidden="true"></i>
              </button>
            </div>
          </div>

          <div v-if="!somenteVer" class="pgt__caixas">
            <div class="pgt__caixa"><span class="pgt__rotulo">Pedido pelo técnico</span><strong>{{ resumo.pedido }}</strong></div>
            <div class="pgt__caixa"><span class="pgt__rotulo">ERP, mesmas OS (pag. + km)</span><strong>{{ resumo.erp }}</strong></div>
            <div class="pgt__caixa"><span class="pgt__rotulo">Aprovados</span><strong>{{ resumo.aprovados }} · {{ resumo.aprovado }}</strong></div>
            <div class="pgt__caixa" :class="{ 'pgt__caixa--aviso': resumo.para_resolver }">
              <span class="pgt__rotulo">Para resolver</span><strong>{{ resumo.para_resolver }}</strong>
            </div>
          </div>
          <p v-if="dados.erp_respondeu && dados.erp_lido_em" class="pgt__nota" data-e="erp-lido">Valores do ERP lidos em {{ dataHora(dados.erp_lido_em) }}</p>

          <!-- 🆕 16/12 (dele): o filtro pela data do PEDIDO, dentro do card e DESTE técnico. É o mesmo quadro
               do filtro da Movimentação (`PainelServicoDosTecnicos.vue`): título, "de" e "até" lado a lado.
               ⚠️ `:value` + `@change`, e não `v-model`: o alvo é uma chamada de função, e o `change` só
               dispara com a data inteira. -->
          <div class="acoes">
            <div class="acoes__grupo">
              <p class="acoes__titulo">Filtrar pela data do pedido</p>
              <div class="card__filtro">
                <label class="campo__rotulo campo__rotulo--lado">
                  de
                  <input class="campo" type="date" name="pgt-de"
                         :value="filtroDo(aberto).de"
                         @change="definirFiltro(aberto, 'de', $event.target.value)" />
                </label>
                <label class="campo__rotulo campo__rotulo--lado">
                  até
                  <input class="campo" type="date" name="pgt-ate"
                         :value="filtroDo(aberto).ate"
                         @change="definirFiltro(aberto, 'ate', $event.target.value)" />
                </label>
                <button v-if="filtroDo(aberto).de || filtroDo(aberto).ate"
                        class="botao botao--contorno" type="button"
                        @click="limparFiltro(aberto)">
                  <i class="bi bi-x-lg" aria-hidden="true"></i>
                  Limpar o filtro
                </button>
              </div>
              <p v-if="foraDoPeriodo" class="pgt__nota" data-e="fora-do-periodo">{{ plural(foraDoPeriodo, 'pedido', 'pedidos') }} fora do período</p>
            </div>
          </div>

          <p v-if="semCadastro" class="pgt__erro" role="note" data-e="sem-cadastro">{{ PORQUE_SEM_CADASTRO }}</p>
          <p v-if="erro" class="pgt__erro" role="alert">{{ erro }}</p>
          <p v-if="aviso" class="pgt__ok" role="status">{{ aviso }}</p>

          <div class="pgt__tabela">
            <table>
              <thead>
                <tr>
                  <th>Pedido</th><th>Orçamento</th><th>OS</th>
                  <th class="pgt__num">Pedido</th><th class="pgt__num">ERP</th>
                  <th>Conferência</th><th v-if="!somenteVer">Ação</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="p in pedidosVisiveis" :key="p.id"
                    :class="{ 'pgt__fora': ['descartado', 'substituido'].includes(p.estado),
                              'pgt__resolver': p.estado === 'aberto' && !p.conferido }">
                  <td class="pgt__nowrap">
                    #{{ p.id }} · {{ p.data }}
                    <span v-if="p.atrasado_de" class="pgt__selo pgt__selo--alerta">da semana de {{ p.atrasado_de }}</span>
                  </td>
                  <td>{{ p.orcamentos.join(', ') || '—' }}</td>
                  <td>{{ p.os.join(', ') || '—' }}</td>
                  <td class="pgt__num">{{ p.valor }}</td>
                  <td class="pgt__num">{{ p.erp }}</td>
                  <td>
                    <span v-if="ESTADO[p.estado]" class="pgt__selo pgt__selo--neutro">
                      {{ ESTADO[p.estado] }}<template v-if="p.motivo"> — {{ p.motivo }}</template>
                    </span>
                    <span v-else-if="p.conferido" class="pgt__selo pgt__selo--neutro">confere</span>
                    <!-- 🆕 16/12: aprovar não leva a lugar nenhum a OS que não está nos serviços. -->
                    <span v-if="p.estado === 'aprovado' && (p.sem_servico || []).length" class="pgt__selo pgt__selo--alerta" data-e="sem-servico">
                      aprovado, mas a OS {{ p.sem_servico.join(', ') }} não está nos serviços
                    </span>
                    <ul v-if="p.divergencias.length" class="pgt__div">
                      <li v-for="(d, i) in p.divergencias" :key="i">
                        <strong>{{ CAMPO[d.campo] || d.campo }}:</strong> {{ d.texto }}
                      </li>
                    </ul>
                    <ul v-if="p.info.length" class="pgt__info">
                      <li v-for="(t, i) in p.info" :key="i">{{ t }}</li>
                    </ul>
                  </td>
                  <!-- 16/12: a célula é célula de TABELA; a faixa dos botões mora dentro dela (um `td` em flex
                       desalinhava a linha e quebrava os botões em três linhas tortas). -->
                  <td v-if="!somenteVer" class="pgt__acao-celula">
                    <div class="pgt__acoes">
                    <template v-if="p.estado === 'aberto'">
                      <!-- 🆕 16/12, dele: *"o objetivo não é aprovar com divergência ... pode aprovar justificando ou
                           alterar à mão ou pedir para gerar outro pedido"*. O que confere aprova direto; o que
                           diverge só aprova com a justificativa escrita. -->
                      <button v-if="p.conferido" class="botao botao--pequeno botao--primario"
                              type="button" :disabled="ocupado || semCadastro" :title="semCadastro ? PORQUE_SEM_CADASTRO : null"
                              @click="aprovar(p)">Aprovar</button>
                      <button v-else class="botao botao--pequeno botao--contorno pgt__larga"
                              type="button" :disabled="ocupado || semCadastro" :title="semCadastro ? PORQUE_SEM_CADASTRO : null"
                              @click="pedirMotivo(p, 'aprovado')">Aprovar com justificativa</button>
                      <button v-for="d in anterioresVivos(p)" :key="d.pedido_id"
                              class="botao botao--contorno botao--pequeno pgt__larga" type="button"
                              :disabled="ocupado" @click="substituir(p, d.pedido_id)">
                        Substituir o #{{ d.pedido_id }}
                      </button>
                      <button class="botao botao--contorno botao--pequeno" type="button"
                              :disabled="ocupado" @click="pedirMotivo(p, 'devolvido')">Devolver</button>
                      <button class="botao botao--perigo botao--pequeno" type="button"
                              :disabled="ocupado" @click="pedirMotivo(p, 'descartado')">Descartar</button>
                    </template>
                    <button v-else-if="p.estado === 'aprovado' || p.estado === 'devolvido'"
                            class="botao botao--contorno botao--pequeno" type="button"
                            :disabled="ocupado || (p.estado === 'aprovado' && p.pode_desfazer === false)"
                            :title="p.estado === 'aprovado' && p.pode_desfazer === false ? porQueNaoDesfaz(p) : null"
                            @click="desfazer(p)">Desfazer</button>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <form v-if="motivoDe" class="pgt__motivo" @submit.prevent="confirmarMotivo">
            <label class="pgt__rotulo" for="pgt-motivo">
              {{ ROTULO_DO_MOTIVO[motivoDe.estado] }} #{{ motivoDe.id }}<template v-if="motivoDe.estado === 'aprovado'"> com divergência</template>
            </label>
            <input id="pgt-motivo" v-model="motivoDe.texto" class="campo__entrada" maxlength="500" required />
            <button class="botao botao--primario botao--pequeno" type="submit"
                    :disabled="ocupado || !motivoDe.texto.trim()">Confirmar</button>
            <button class="botao botao--contorno botao--pequeno" type="button" @click="motivoDe = null">Cancelar</button>
          </form>

          <!-- 🆕 16/12 (etapa 6): os pedidos ENCERRADOS do técnico, recolhidos e só para consulta. -->
          <details v-if="!somenteVer && (aberto.encerrados || []).length" class="pgt__encerrados" data-e="encerrados">
            <summary>Pedidos encerrados · {{ aberto.encerrados.length }}</summary>
            <ul>
              <li v-for="e in aberto.encerrados" :key="e.id">
                #{{ e.id }} · {{ e.data }} · OS {{ e.os.join(', ') || '—' }} · {{ e.valor }} · {{ ESTADO[e.estado] || e.desfecho || e.estado }}<template v-if="e.motivo"> — {{ e.motivo }}</template>
              </li>
            </ul>
          </details>

          <div v-if="!somenteVer" class="pgt__rodape">
            <span>{{ plural(conferidosAbertos.length, 'conferido aberto', 'conferidos abertos') }}</span>
            <button class="botao botao--primario" type="button"
                    :disabled="ocupado || !conferidosAbertos.length || semCadastro"
                    :title="semCadastro ? PORQUE_SEM_CADASTRO : null" @click="aprovarConferidos">
              Aprovar os {{ conferidosAbertos.length }} conferidos
            </button>
          </div>
        </div>
      </div>
      <!-- 🆕 18/12: a pergunta, DEPOIS do card no DOM para empilhar sobre ele sem `z-index`. -->
      <div v-if="aberto && perguntandoFechar" class="pgt__fundo pgt__fundo--pergunta"
           data-e="manter-alteracoes" @click.self="perguntandoFechar = false">
        <div class="pgt__modal pgt__modal--curto" role="alertdialog" aria-modal="true"
             aria-labelledby="pgt-fechar-pergunta">
          <h2 id="pgt-fechar-pergunta" class="pgt__titulo">Manter as alterações?</h2>
          <p class="pgt__sub">O motivo digitado ainda não foi confirmado. Manter fecha e guarda o motivo; Descartar fecha e apaga.</p>
          <div class="pgt__cabeca-acoes">
            <button class="botao botao--fantasma" type="button" @click="perguntandoFechar = false">Continuar editando</button>
            <button class="botao botao--contorno" type="button" @click="descartarEFechar">Descartar</button>
            <button class="botao" type="button" @click="manterEFechar">Manter</button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
/* 🔵 16/12 — O FILTRO DO CARD, com os corpos do filtro da Movimentação (`PainelServicoDosTecnicos.vue`).
   ⚠️ É cópia de CSS de propósito: lá as regras são scoped, e copiar só o nome da classe daria marcação sem estilo. */
.acoes { display: flex; flex-direction: column; gap: var(--e-3);
         margin-top: var(--e-3); }
.acoes__grupo { margin: 0; }
.acoes__titulo {
  margin: 0 0 var(--e-2); font-size: var(--txt-xs); color: var(--texto-fraco);
  text-transform: uppercase; letter-spacing: .04em;
  font-weight: var(--peso-forte);
}
.card__filtro {
  display: flex; gap: var(--e-2); font-size: var(--txt-xs);
  align-items: center; flex-wrap: wrap;
}
.card__filtro input { font-size: var(--txt-campo); }
/* 16/12: faltava ESTA regra do rótulo -- sem ela o "de"/"até" ficava ao lado e torto; com ela fica em cima
   do campo, como no filtro da Movimentação. */
.campo__rotulo {
  display: flex; flex-direction: column; gap: var(--e-1);
  font-size: var(--txt-xs); color: var(--texto-fraco);
}
.campo__rotulo .campo { font-size: var(--txt-campo); }
.campo__rotulo--lado {
  display: flex; align-items: center; gap: var(--e-1);
  font-size: var(--txt-xs); color: var(--texto-fraco);
}
.campo__rotulo--lado .campo { width: auto; }
.pgt__nota { margin: var(--e-2) 0 0; font-size: var(--txt-xs); color: var(--texto-fraco); }
.pgt__cabeca-acoes { display: flex; align-items: center; gap: var(--e-1); flex: none; }
/* 🆕 18/12: o "X" do card aberto e a caixa curta da pergunta. */
.pgt__x { display: inline-flex; align-items: center; justify-content: center;
  min-width: var(--altura-toque); min-height: var(--altura-toque);
  border: var(--borda-fina) solid var(--borda); border-radius: var(--r-sm);
  background: var(--superficie); color: var(--texto); cursor: pointer; }
.pgt__x:hover { background: var(--superficie-2); }
.pgt__fundo--pergunta { align-items: center; }
.pgt__modal--curto { max-width: 420px; }
.pgt__encerrados { margin-top: var(--e-3); font-size: var(--txt-sm); color: var(--texto-fraco); }
.pgt__encerrados summary { cursor: pointer; font-weight: var(--peso-forte); }
.pgt__encerrados ul { margin: var(--e-2) 0 0; padding-left: var(--e-4); }
.pgt { display: flex; flex-direction: column; gap: var(--e-2); }
.pgt__resumo { display: flex; flex-wrap: wrap; gap: var(--e-1) var(--e-3); margin: 0;
  font-size: var(--txt-sm); color: var(--texto-fraco); }
.pgt__aviso { margin: 0; font-size: var(--txt-sm); color: var(--aviso-texto); background: var(--aviso-suave);
  border: 1px solid var(--aviso-borda); border-radius: var(--r-md); padding: var(--e-2); }
.pgt__erro { margin: 0; font-size: var(--txt-sm); color: var(--erro); background: var(--superficie);
  border: 1px solid var(--erro-borda); border-radius: var(--r-md); padding: var(--e-2); }
.pgt__ok { margin: 0; font-size: var(--txt-sm); color: var(--ok-texto); background: var(--ok-suave);
  border: 1px solid var(--ok-borda); border-radius: var(--r-md); padding: var(--e-2); }
.pgt__grupo { display: flex; flex-direction: column; gap: var(--e-2); width: 100%; text-align: left;
  font: inherit; color: var(--texto); background: var(--superficie); cursor: pointer;
  border: 1px solid var(--acento-borda); border-radius: var(--r-md); padding: var(--e-3); }
.pgt__grupo:hover { border-color: var(--acento); }
.pgt__grupo--sem { border-style: dashed; border-color: var(--borda-forte); background: var(--superficie-2); }
.pgt__linha { display: flex; justify-content: space-between; align-items: baseline; gap: var(--e-2); min-width: 0; }
.pgt__nome { font-size: var(--txt-md); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.pgt__data { font-size: var(--txt-xs); color: var(--texto-fraco); white-space: nowrap; }
.pgt__sub { font-size: var(--txt-sm); color: var(--texto-fraco); margin: 0; }
.pgt__valores { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--e-2); }
.pgt__valor { display: flex; flex-direction: column; background: var(--superficie-2);
  border-radius: var(--r-sm); padding: var(--e-1) var(--e-2); white-space: nowrap; min-width: 0; }
.pgt__rotulo { font-size: var(--txt-xs); color: var(--texto-fraco); }
.pgt__selos { display: flex; flex-wrap: wrap; gap: var(--e-1); }
/* 🆕 10/12: a regra de cor dos selos é a da F18, a mesma em todos os painéis —
   neutro = informação · âmbar = atenção · vermelho = atrasado/alerta. 📏 O
   vermelho é letra e borda vermelhas sobre BRANCO: `--erro` sobre
   `--erro-suave` dá 4,27:1 e reprova. */
.pgt__selo { display: inline-block; font-size: var(--txt-xs); font-weight: var(--peso-forte);
  padding: 1px var(--e-2); border-radius: var(--r-full); border: var(--borda-fina) solid var(--borda-forte);
  background: var(--superficie); color: var(--texto-fraco); }
.pgt__selo--neutro { background: var(--superficie); color: var(--texto-fraco); border-color: var(--borda-forte); }
.pgt__selo--aviso { background: var(--aviso-suave); color: var(--aviso-texto); border-color: var(--aviso-borda); }
.pgt__selo--alerta { background: var(--superficie); color: var(--erro); border-color: var(--erro-borda); }
.pgt__aparte { font-size: var(--txt-sm); border: 1px dashed var(--borda); border-radius: var(--r-md);
  padding: var(--e-2) var(--e-3); background: var(--superficie); }
.pgt__lista { margin: var(--e-2) 0 0; padding-left: var(--e-4); color: var(--texto-fraco); }
.pgt__fundo { position: fixed; inset: 0; z-index: var(--z-modal); background: rgba(17, 24, 39, .45);
  display: flex; align-items: flex-start; justify-content: center; padding: var(--e-4); overflow-y: auto; }
.pgt__modal { background: var(--superficie); border-radius: var(--r-lg); box-shadow: var(--sombra-2);
  width: 100%; max-width: 1180px; padding: var(--e-4); display: flex; flex-direction: column; gap: var(--e-3);
  box-sizing: border-box; min-width: 0; }
.pgt__cabeca { display: flex; justify-content: space-between; align-items: flex-start; gap: var(--e-3); }
.pgt__titulo { margin: 0; font-size: var(--txt-xl); }
.pgt__caixas { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: var(--e-2); }
.pgt__caixa { display: flex; flex-direction: column; background: var(--superficie-2); border-radius: var(--r-md);
  padding: var(--e-2) var(--e-3); white-space: nowrap; }
.pgt__caixa strong { font-size: var(--txt-lg); }
.pgt__caixa--aviso { background: var(--aviso-suave); color: var(--aviso-texto); }
.pgt__tabela { overflow-x: auto; border: 1px solid var(--borda); border-radius: var(--r-md); }
.pgt__tabela table { width: 100%; border-collapse: collapse; font-size: var(--txt-sm); }
.pgt__tabela th { text-align: left; background: var(--superficie-2); padding: var(--e-2); white-space: nowrap; }
.pgt__tabela td { padding: var(--e-2); border-top: 1px solid var(--borda-fina); vertical-align: top; }
.pgt__num { text-align: right; white-space: nowrap; }
.pgt__nowrap { white-space: nowrap; }
.pgt__resolver { background: var(--aviso-suave); }
.pgt__fora { color: var(--texto-apagado); }
.pgt__div { margin: var(--e-1) 0 0; padding-left: var(--e-4); color: var(--aviso-texto); }
.pgt__info { margin: var(--e-1) 0 0; padding-left: var(--e-4); color: var(--texto-fraco); }
/* 16/12: a faixa dos botões da linha. Todos com a mesma largura na fileira; "Aprovar com justificativa" e
   "Substituir" ocupam a fileira inteira. */
.pgt__acao-celula { min-width: 270px; }
.pgt__acoes { display: flex; flex-wrap: wrap; gap: var(--e-1); }
.pgt__acoes .botao { flex: 1 1 0; min-width: 78px; justify-content: center; }
.pgt__acoes .pgt__larga { flex-basis: 100%; }
.pgt__motivo { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); }
.pgt__motivo .campo__entrada { flex: 1 1 240px; }
.pgt__rodape { display: flex; flex-wrap: wrap; justify-content: flex-end; align-items: center; gap: var(--e-3);
  border-top: 1px solid var(--borda); padding-top: var(--e-3); font-size: var(--txt-sm); }
@media (max-width: 640px) {
  .pgt__fundo { padding: var(--e-2); }
  .pgt__modal { padding: var(--e-3); }
  .pgt__cabeca { flex-wrap: wrap; }
}
</style>
