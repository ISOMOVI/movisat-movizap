<script setup>
/* ============================================================================
   FRM_1.1 — Solicitações.
   ----------------------------------------------------------------------------
   O que chega pelos formulários próprios (`forms.movisat.com.br`). Lista à
   esquerda, a solicitação aberta à direita -- o mesmo arranjo do Histórico,
   porque é o mesmo gesto: varrer uma lista e ler um item.

   🚨 O ESTADO É DE TRÊS VALORES (`nova`, `em_andamento`, `concluida`) e é ele
   que o selo do menu conta -- a MESMA coluna, para a bolinha nunca discordar
   da lista. Em 22/10 um selo de e-mail nasceu de uma cópia do `WHERE` da aba
   e mostrou 61 onde a verdade era 5.

   ⚠️ A FICHA MOSTRA O RÓTULO, NÃO O NOME DO CAMPO: `DEAL_UF_CRM_DEAL_164944…`
   é o nome de origem do Bitrix, e o número dentro dele é o timestamp em que
   alguém criou o campo. Quem traduz é o servidor, com a definição de agora.

   ⚠️ Campo que SAIU da definição continua aparecendo, pela chave crua e
   marcado -- sumi-lo seria a tela mentir sobre o que a pessoa respondeu.

   🔵 22/10: ligar/desligar formulário é do OWNER (abrir um formulário é abrir
   uma porta para a internet). A rota também recusa quem não é.
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { api, ErroDeApi } from '../api/cliente.js'
import { baixarArquivo } from '../util/baixar.js'
import { sessao } from '../estado/sessao.js'
import AjudaDaTela from '../componentes/AjudaDaTela.vue'

const ESTADOS = [
  { valor: 'nova', rotulo: 'Nova' },
  { valor: 'em_andamento', rotulo: 'Em andamento' },
  { valor: 'concluida', rotulo: 'Concluída' },
]

const formularios = ref([])
const solicitacoes = ref([])
const aberta = ref(null)
const filtroFormulario = ref('')
const filtroEstado = ref('')
const carregando = ref(true)
const erro = ref('')
const recado = ref('')

const souOwner = computed(() => Boolean(sessao.usuario?.owner))

/* 🆕 10/12, dele: *"pode colocar os flags de ativo em uma aba e o relatório dos
   formulários em outra"*. O Relatório abre primeiro: é o uso do dia a dia (e o
   link `?solicitacao=` do painel cai nele). Os interruptores ficam na aba
   Formulários. */
const ABAS = [
  { chave: 'relatorio', rotulo: 'Relatório' },
  { chave: 'formularios', rotulo: 'Formulários' },
]
const aba = ref('relatorio')
const novasNoTotal = computed(() => formularios.value.reduce((n, f) => n + (Number(f.novas) || 0), 0))
const noAr = computed(() => formularios.value.filter((f) => f.ativo).length)
function contadorDa(chave) {
  return chave === 'relatorio'
    ? (novasNoTotal.value ? `${novasNoTotal.value} nova(s)` : '')
    : `${noAr.value} de ${formularios.value.length} no ar`
}

async function carregar() {
  carregando.value = true
  erro.value = ''
  try {
    const busca = new URLSearchParams()
    if (filtroFormulario.value) busca.set('formulario', filtroFormulario.value)
    if (filtroEstado.value) busca.set('estado', filtroEstado.value)
    const sufixo = busca.toString() ? `?${busca}` : ''
    ;[formularios.value, solicitacoes.value] = await Promise.all([
      api.get('/api/formularios'),
      api.get(`/api/solicitacoes${sufixo}`),
    ])
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message
      : 'Não consegui ler as solicitações.'
  } finally {
    carregando.value = false
  }
}

async function abrir(id) {
  erro.value = ''
  try {
    aberta.value = await api.get(`/api/solicitacoes/${id}`)
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui abrir.'
  }
}

async function mudarEstado(estado) {
  if (!aberta.value) return
  try {
    const r = await api.put(`/api/solicitacoes/${aberta.value.id}/estado`, { estado })
    aberta.value = { ...aberta.value, estado: r.estado, lida_em: r.lida_em }
    recado.value = 'Estado salvo.'
    await carregar()
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui salvar.'
  }
}

async function alternarFormulario(f) {
  try {
    const r = await api.put(`/api/formularios/${f.codigo}/ativo`, { ativo: !f.ativo })
    recado.value = r.ativo
      ? `${f.titulo} está no ar em /f/${r.slug}`
      : `${f.titulo} saiu do ar — o link responde "não encontrado".`
    await carregar()
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui mudar.'
  }
}

function quando(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
}

function resumo(s) {
  /* As duas primeiras respostas, só para a pessoa reconhecer a linha. */
  const valores = Object.values(s.valores || {}).filter((v) => typeof v === 'string')
  return valores.slice(0, 2).join(' · ') || '—'
}

function valorLegivel(resposta) {
  return Array.isArray(resposta.valor) ? resposta.valor.join(', ') : resposta.valor
}

/* 🚨 BAIXAR PASSA PELO TOKEN. Ver `util/baixar.js` para o rastro das quatro
   vezes que este mesmo defeito apareceu. ⚠️ A falha é DITA: antes, o 401 era
   silencioso -- o clique abria uma aba com o erro da API, ou nada. */
const baixando = ref(null)

async function baixarAnexo(a) {
  baixando.value = a.id
  erro.value = ''
  try {
    await baixarArquivo(`/api/solicitacoes/${aberta.value.id}/arquivo/${a.id}`,
                        a.nome_original)
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui baixar o anexo.'
  } finally {
    baixando.value = null
  }
}

function tamanho(bytes) {
  if (!bytes) return '—'
  return bytes < 1024 * 1024
    ? `${Math.round(bytes / 1024)} KB`
    : `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

/* 🔵 22/10: o painel da Operacao manda para ca com `?solicitacao=<id>` -- a
   ficha completa e desta tela, e o painel nao repete a leitura dos 34 campos
   do credenciamento. ⚠️ A lista carrega primeiro: abrir a ficha de uma
   solicitacao que nao esta na lista filtrada ainda e correto -- o link veio de
   fora. */
const rota = useRoute()

onMounted(async () => {
  await carregar()
  const pedida = Number(rota.query.solicitacao)
  if (pedida) {
    aba.value = 'relatorio'
    await abrir(pedida)
  }
})
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Solicitações</h1>
      <AjudaDaTela>
        O que chega pelos formulários próprios, em
        <strong>forms.movisat.com.br</strong>. Cada formulário tem um link, e só
        o owner o põe no ar. A solicitação é um <strong>retrato</strong>: fica
        como a pessoa escreveu, mesmo que o formulário mude depois.
      </AjudaDaTela>
    </header>

    <nav class="abas-sol" role="tablist" aria-label="Solicitações">
      <button v-for="a in ABAS" :key="a.chave" type="button" role="tab" class="abas-sol__aba"
              :class="{ 'abas-sol__aba--ativa': aba === a.chave }" :aria-selected="aba === a.chave"
              @click="aba = a.chave">
        {{ a.rotulo }}
        <span v-if="contadorDa(a.chave)" class="abas-sol__conta">{{ contadorDa(a.chave) }}</span>
      </button>
    </nav>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
    <p v-if="recado" class="aviso aviso--ok">{{ recado }}</p>

    <section v-if="aba === 'formularios'" class="cartao tela__bloco" role="tabpanel" aria-label="Formulários">
      <div class="cartao__corpo sol__rolo">
        <table class="tabela">
          <thead>
            <tr>
              <th>Formulário</th><th>Setor</th><th>Link</th>
              <th>Novas</th><th>Total</th><th>Última</th><th></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="f in formularios" :key="f.codigo">
              <td>{{ f.titulo }}</td>
              <td class="apagado">{{ f.setor }}</td>
              <td><code>/f/{{ f.slug }}</code></td>
              <td>{{ f.novas }}</td>
              <td class="apagado">{{ f.solicitacoes }}</td>
              <td class="apagado">{{ quando(f.ultima_em) }}</td>
              <td>
                <span v-if="!souOwner" class="apagado pequeno">
                  {{ f.ativo ? 'no ar' : 'fora do ar' }}
                </span>
                <label v-else class="interruptor">
                  <input type="checkbox" :checked="f.ativo" @change="alternarFormulario(f)" />
                  <span>{{ f.ativo ? 'No ar' : 'Fora do ar' }}</span>
                </label>
              </td>
            </tr>
            <tr v-if="!formularios.length && !carregando">
              <td colspan="7" class="apagado">
                Nenhum formulário carregado ainda.
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <div v-if="aba === 'relatorio'" class="colunas" :class="{ 'colunas--com-ficha': aberta }"
         role="tabpanel" aria-label="Relatório">
      <section class="cartao">
        <div class="cartao__corpo pilha">
          <div class="filtros">
            <select v-model="filtroFormulario" @change="carregar">
              <option value="">Todos os formulários</option>
              <option v-for="f in formularios" :key="f.slug" :value="f.slug">
                {{ f.titulo }}
              </option>
            </select>
            <select v-model="filtroEstado" @change="carregar">
              <option value="">Todos os estados</option>
              <option v-for="e in ESTADOS" :key="e.valor" :value="e.valor">
                {{ e.rotulo }}
              </option>
            </select>
          </div>

          <p v-if="carregando" class="apagado">Lendo…</p>
          <p v-else-if="!solicitacoes.length" class="apagado">
            Nada chegou ainda com esses filtros.
          </p>
          <!-- 🔵 13/11, DELE: *"a entrada dos cards pode ser convertida em um
               grid de visualização na tela mesmo, para quando eu quiser"*, no
               lugar do selo de notificação que saiu do menu.

               🚨 GRID NO LUGAR DA LISTA, E SEM PERDER O QUE A LISTA FAZIA:
               clicar na linha continua abrindo a solicitação inteira ao lado,
               com respostas, anexos e a troca de estado. O que a grade
               ACRESCENTA é a coluna do CARD -- a ligação que não existia em
               tela nenhuma.
               ⚠️ A linha inteira é clicável e a célula do card NÃO é um link:
               o card vive noutra tela, com permissão própria, e um link que dá
               403 é pior que um texto que informa. -->
          <div v-else class="sol__rolo">
            <table class="tabela">
              <thead>
                <tr>
                  <th>Quando</th>
                  <th>Formulário</th>
                  <th>Quem</th>
                  <th>Card</th>
                  <th>Estado</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="s in solicitacoes"
                  :key="s.id"
                  class="grade__linha"
                  :class="{ 'grade__linha--aberta': aberta && aberta.id === s.id }"
                  @click="abrir(s.id)"
                >
                  <td class="pequeno">{{ quando(s.criada_em) }}</td>
                  <td>
                    <strong>{{ s.titulo }}</strong>
                    <span v-if="s.anexos" class="apagado pequeno">
                      · {{ s.anexos }} anexo(s)
                    </span>
                  </td>
                  <td class="pequeno">{{ resumo(s) }}</td>
                  <td class="pequeno">
                    <template v-if="s.card_id">
                      {{ s.card_aba }} › {{ s.card_etapa }}
                    </template>
                    <span v-else class="apagado" title="O envio não abriu card nenhum">
                      sem card
                    </span>
                  </td>
                  <td>
                    <span class="etiqueta" :class="`etiqueta--${s.estado}`">
                      {{ ESTADOS.find((e) => e.valor === s.estado)?.rotulo || s.estado }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section v-if="aberta" class="cartao">
        <div class="cartao__corpo pilha">
          <h2 class="cartao__titulo">{{ aberta.titulo }}</h2>
          <p class="apagado pequeno">
            {{ aberta.setor }} · {{ quando(aberta.criada_em) }}
            <template v-if="aberta.lida_por_nome"> · lida por {{ aberta.lida_por_nome }}</template>
          </p>

          <div class="filtros">
            <button
              v-for="e in ESTADOS"
              :key="e.valor"
              class="botao botao--contorno"
              :class="{ 'botao--ativo': aberta.estado === e.valor }"
              @click="mudarEstado(e.valor)"
            >
              {{ e.rotulo }}
            </button>
          </div>

          <dl class="ficha">
            <template v-for="r in aberta.respostas" :key="r.nome">
              <dt>
                {{ r.rotulo }}
                <span v-if="r.fora_da_definicao" class="apagado pequeno">
                  (campo que saiu do formulário)
                </span>
              </dt>
              <dd>{{ valorLegivel(r) }}</dd>
            </template>
          </dl>

          <div v-if="aberta.anexos && aberta.anexos.length" class="pilha">
            <strong>Anexos</strong>
            <ul class="anexos">
              <li v-for="a in aberta.anexos" :key="a.id">
                <!-- 🚨 O `href` FICA, mas quem baixa é o `@click.prevent`, e isto
                     era um defeito: a rota é protegida por `Bearer` e **navegação
                     de link não manda cabeçalho `Authorization`** -- todo clique
                     era **401**, medido no log (4 pedidos, 4 recusas). 🔵 Ele:
                     *"quando clico neles, não baixam direto"*.
                     ⚠️ O mesmo desenho do `ChatInterno`: o `href` continua ali
                     para o endereço aparecer e para "abrir em nova aba" do menu
                     do navegador não virar um link morto. -->
                <a :href="`/api/solicitacoes/${aberta.id}/arquivo/${a.id}`"
                   @click.prevent="baixarAnexo(a)">
                  {{ a.nome_original }}
                </a>
                <span class="apagado pequeno"> · {{ tamanho(a.bytes) }}</span>
              </li>
            </ul>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.tela__cabecalho { display: flex; align-items: center; gap: var(--e-2); margin-bottom: var(--e-5); }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.tela__bloco { margin-bottom: var(--e-4); }

/* ⚠️ `.cartao__titulo` e `.interruptor` nao existem no `componentes.css`: sao
   de tela, e os valores sao COPIADOS da CFG_11.1 (Notificacoes.vue), nao
   "parecidos" -- quase a mesma medida le como defeito, nao como escolha. */
.cartao__titulo { display: flex; align-items: center; gap: var(--e-2); margin: 0; font-size: var(--txt-lg); }
.interruptor { display: flex; align-items: center; gap: var(--e-2); cursor: pointer; }
.interruptor input { width: 18px; height: 18px; accent-color: var(--acento); }

/* 🆕 10/12: as abas (padrão das abas em pílula da `MensagensRapidas`). */
.abas-sol { display: flex; flex-wrap: wrap; gap: var(--e-2); margin-bottom: var(--e-4); }
.abas-sol__aba {
  display: inline-flex; align-items: center; gap: var(--e-2);
  min-height: var(--altura-toque); padding: 0 var(--e-4);
  border: var(--borda-fina) solid var(--borda); border-radius: var(--r-full);
  background: var(--superficie); color: inherit; font: inherit; cursor: pointer;
}
.abas-sol__aba--ativa { border-color: var(--acento); background: var(--acento-suave); color: var(--acento); font-weight: var(--peso-medio); }
.abas-sol__conta { font-size: var(--txt-xs); color: var(--texto-fraco); }
.abas-sol__aba--ativa .abas-sol__conta { color: var(--acento); }

/* 🆕 10/12 — o DIMENSIONAMENTO, medido no Chromium a 1440 px: a lista vivia
   numa coluna fixa de 380 px e a tabela dela (574 px) escondia 228 px na
   rolagem lateral. Agora a lista ocupa a largura toda; com uma solicitação
   aberta, divide 3/2 com a ficha. `min-width: 0` deixa a grade encolher. */
.colunas { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--e-4); align-items: start; }
.colunas > * { min-width: 0; }
.colunas--com-ficha { grid-template-columns: minmax(0, 3fr) minmax(320px, 2fr); }
@media (max-width: 980px) { .colunas--com-ficha { grid-template-columns: minmax(0, 1fr); } }
.sol__rolo { overflow-x: auto; }
.grade__linha { cursor: pointer; }
.grade__linha--aberta td { background: var(--acento-suave); }

.filtros { display: flex; flex-wrap: wrap; gap: var(--e-2); }
.filtros select {
  min-height: var(--altura-toque);
  padding: var(--e-2);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md);
  background: var(--superficie);
  color: var(--texto);
  font-size: var(--txt-campo);
}

.lista { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--e-2); }
.lista__item {
  width: 100%;
  min-height: var(--altura-toque);
  display: flex; flex-direction: column; gap: 2px;
  padding: var(--e-3);
  text-align: left;
  background: var(--superficie);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md);
  color: var(--texto);
  cursor: pointer;
}
.lista__item:hover { background: var(--superficie-2); }
.lista__item--aberta { border-color: var(--acento); background: var(--acento-suave); }
.lista__topo { display: flex; align-items: center; justify-content: space-between; gap: var(--e-2); }

.etiqueta { padding: 2px var(--e-2); border-radius: var(--r-full); font-size: var(--txt-xs); border: var(--borda-fina) solid var(--borda); }
.etiqueta--nova { background: var(--acento-suave); border-color: var(--acento-borda); color: var(--acento); }
.etiqueta--em_andamento { background: var(--aviso-suave); border-color: var(--aviso); color: var(--aviso); }
.etiqueta--concluida { background: var(--ok-suave); border-color: var(--ok-borda); color: var(--ok); }

.ficha { display: grid; grid-template-columns: minmax(140px, 240px) 1fr; gap: var(--e-2) var(--e-4); margin: 0; }
.ficha dt { color: var(--texto-fraco); font-size: var(--txt-sm); }
.ficha dd { margin: 0; white-space: pre-wrap; }

.anexos { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--e-1); }
.botao--ativo { border-color: var(--acento); color: var(--acento); }
.tabela code { font-family: var(--fonte-mono); font-size: var(--txt-sm); }
</style>
