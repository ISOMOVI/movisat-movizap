<!--
  CFG_17.1 — CHECKLIST DE CARDS
  ============================================================================
  🔵 11/11, dele: *"boa sugestão, pode fazer uma outra aba só para isso de
  'Checklist de Cards' vamos centralizar os fixos ali"*.

  🚨 ESTA TELA NASCE PARA ROTAS QUE JÁ ESTAVAM NO AR SEM PORTA. As rotas de
  modelo do checklist existem desde 04/11 e **ninguém nunca pôde usá-las**: não
  havia tela e não havia trava. Até hoje, acrescentar item na lista de uma etapa
  só era possível escrevendo uma migração.

  🚨 MEXER AQUI MUDA O CARD DE TODO MUNDO, e é por isso que a aba é `owner` e as
  rotas de escrita pedem a `CFG_17.1` -- não a permissão do painel.

  ⚠️ MAS NÃO REESCREVE CARD JÁ ABERTO. O item do card é CÓPIA do modelo
  (migração 090): mudar o texto aqui não reescreve o que alguém já marcou, e
  desativar não tira o item de quem já o tinha. A tela diz isso em texto, porque
  é a primeira coisa que alguém supõe errado.

  ✅ E ACRESCENTAR É ADITIVO: item novo entra no card na próxima abertura
  daquela etapa, inclusive em card que já estava aberto -- sem tocar no que está
  marcado.
-->
<script setup>
import { computed, onMounted, ref } from 'vue'

import { api, ErroDeApi } from '../api/cliente.js'
import AjudaDaTela from '../componentes/AjudaDaTela.vue'
/* 🆕 18/12 (item 30 e): o checklist do Financeiro por tipo de card mora nesta aba. */
import ChecklistFinanceiroConfig from '../componentes/ChecklistFinanceiroConfig.vue'

const etapas = ref([])
const carregando = ref(true)
const erro = ref('')
const salvando = ref(0)

/* 🔵 03/12: os escopos de checklist, do servidor (migração 128). Hoje é um só
   -- Ressarcimento (problema 7524). 🚨 A LISTA VEM DE LÁ e não daqui: um id de
   problema do Harmonit escrito no frontend seria uma segunda fonte para a
   mesma coisa, e duas listas da mesma coisa discordam. */
const escopos = ref([])

/* O texto novo, por etapa: um campo por linha da lista, e não um só
   compartilhado -- com um campo único, escrever e trocar de etapa levaria o
   texto para a etapa errada. */
const novo = ref({})

/* O escopo escolhido no campo de acrescentar, por etapa. Vazio = toda OS. */
const escopoNovo = ref({})

/* ⚠️ Escopo sem nome aparece como "problema N", nunca em branco: id cru é a
   régua do grid do FPSL para estado desconhecido, e esconder faria a tela
   mentir sobre o que o item é. */
function nomeDoEscopo(problemaId) {
  if (!problemaId) return ''
  const achado = escopos.value.find((e) => e.problema_id === problemaId)
  return achado ? achado.nome : `problema ${problemaId}`
}

/* ⚠️ Etapa aberta, uma por vez: são 17 listas, e todas abertas de uma vez dão
   uma página de rolagem infinita em que ninguém acha nada. */
const aberta = ref(null)

const comLista = computed(
  () => etapas.value.filter((e) => e.itens.some((i) => i.ativo)).length)

async function carregar() {
  carregando.value = true
  erro.value = ''
  try {
    const r = await api.get('/api/config/checklist-de-cards')
    etapas.value = r.etapas || []
    escopos.value = r.escopos || []
  } catch (e) {
    erro.value = e instanceof ErroDeApi
      ? e.message : 'Não consegui ler as listas das etapas.'
  } finally {
    carregando.value = false
  }
}

function ativos(etapa) {
  return etapa.itens.filter((i) => i.ativo)
}

async function acrescentar(etapa) {
  const texto = String(novo.value[etapa.situacao_id] || '').trim()
  if (!texto || salvando.value) return
  salvando.value = etapa.situacao_id
  erro.value = ''
  try {
    /* A ordem é a próxima: quem acrescenta quer o item no FIM da lista, e não
       no meio dela.
       🚨 03/12: QUEM CONTA É O SERVIDOR, e passou a ser por isto -- com escopo
       (migração 128) a lista do Ressarcimento tem ordem própria, e
       `ativos(etapa).length + 1` somaria os itens das duas listas. ⚠️ O jeito
       antigo também errava sozinho: item desativado encurtava o `length` e o
       próximo nascia com uma ordem que já existia. `ordem: 0` é o combinado
       com a rota -- ela lê o maior DO ESCOPO e soma um. */
    const escopo = escopoNovo.value[etapa.situacao_id] || null
    await api.post('/api/paineis/operacao/checklist/modelo',
                   { situacao_id: etapa.situacao_id, texto, ordem: 0,
                     problema_id: escopo })
    novo.value[etapa.situacao_id] = ''
    await carregar()
  } catch (e) {
    erro.value = e instanceof ErroDeApi
      ? e.message : 'Não consegui acrescentar este item.'
  } finally {
    salvando.value = 0
  }
}

async function renomear(item, texto) {
  const limpo = String(texto || '').trim()
  if (!limpo || limpo === item.texto || salvando.value) return
  salvando.value = item.id
  erro.value = ''
  try {
    await api.put(`/api/paineis/operacao/checklist/modelo/${item.id}`,
                  { situacao_id: item.situacao_id, texto: limpo,
                    ordem: item.ordem, ativo: item.ativo })
    await carregar()
  } catch (e) {
    erro.value = e instanceof ErroDeApi
      ? e.message : 'Não consegui mudar este item.'
  } finally {
    salvando.value = 0
  }
}

/* 🚨 DESATIVAR, E NÃO APAGAR -- é a régua da casa, e aqui ela tem motivo
   concreto: o item apagado continuaria no card de quem já o tinha, e a lista
   deixaria de explicar de onde ele veio. */
async function alternar(item) {
  if (salvando.value) return
  salvando.value = item.id
  erro.value = ''
  try {
    await api.put(`/api/paineis/operacao/checklist/modelo/${item.id}`,
                  { situacao_id: item.situacao_id, texto: item.texto,
                    ordem: item.ordem, ativo: !item.ativo })
    await carregar()
  } catch (e) {
    erro.value = e instanceof ErroDeApi
      ? e.message : 'Não consegui mudar este item.'
  } finally {
    salvando.value = 0
  }
}

onMounted(carregar)
</script>

<template>
  <section class="checklist">
    <header class="tela__cabecalho">
      <div>
        <h1>Checklist de Cards</h1>
        <AjudaDaTela>
          Os itens fixos do checklist de cada etapa dos cards. Item novo entra no card na próxima abertura da etapa; mudar ou desativar não reescreve o que já está num card aberto.
        </AjudaDaTela>
      </div>
    </header>
    <header class="checklist__topo">
      <!-- 🚨 ESTADO, NÃO PARÁGRAFO. Ele já tirou texto explicativo de tela
           três vezes (*"atrapalha o profissionalismo"*), e a régua da casa é
           que a tela diga o ESTADO. O que o item desativado faz nos cards
           antigos está escrito na própria linha dele, onde é estado. -->
      <p class="nota pequeno">
        <strong>{{ comLista }} de {{ etapas.length }}</strong> etapas com lista
        · vale para os próximos cards
      </p>
    </header>

    <p v-if="carregando" class="nota pequeno">lendo…</p>
    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <ul v-if="!carregando" class="etapas">
      <li v-for="e in etapas" :key="e.situacao_id" class="etapa">
        <button type="button" class="etapa__porta"
                :aria-expanded="aberta === e.situacao_id"
                @click="aberta = aberta === e.situacao_id ? null : e.situacao_id">
          <strong>{{ e.nome }}</strong>
          <span class="pilula"
                :class="ativos(e).length ? 'pilula--pronto' : 'pilula--alerta'">
            {{ ativos(e).length }}
            {{ ativos(e).length === 1 ? 'item' : 'itens' }}
          </span>
        </button>

        <div v-if="aberta === e.situacao_id" class="etapa__corpo">
          <ul v-if="e.itens.length" class="itens">
            <li v-for="i in e.itens" :key="i.id" class="item"
                :class="{ 'item--inativo': !i.ativo }">
              <input class="campo__entrada" :value="i.texto"
                     :disabled="!i.ativo || salvando === i.id"
                     :aria-label="`Texto do item ${i.ordem} de ${e.nome}`"
                     @change="renomear(i, $event.target.value)" />
              <!-- 🔵 03/12: O ESCOPO, e ele tem de aparecer. 🚨 Sem este selo
                   a etapa mostraria 4 itens que na operação só surgem na OS de
                   ressarcimento, e quem editasse concluiria que toda OS da
                   coluna os recebe. Item sem escopo não ganha selo: o padrão
                   não precisa de rótulo. -->
              <span v-if="i.problema_id" class="pilula pilula--escopo">
                só {{ nomeDoEscopo(i.problema_id) }}
              </span>
              <!-- ⚠️ "Desativar"/"Reativar" por extenso: um ✕ aqui pareceria
                   apagar, e apagar é o que esta tela não faz. -->
              <button type="button" class="botao botao--pequeno botao--fantasma"
                      :disabled="salvando === i.id" @click="alternar(i)">
                {{ i.ativo ? 'Desativar' : 'Reativar' }}
              </button>
              <span v-if="!i.ativo" class="apagado pequeno">
                fora da lista — segue nos cards que já o tinham
              </span>
            </li>
          </ul>
          <p v-else class="nota pequeno">
            Esta etapa não tem lista: o card não mostra o botão do checklist, e
            mover para cá não dá aviso.
          </p>

          <div class="etapa__novo">
            <input v-model="novo[e.situacao_id]" class="campo__entrada"
                   placeholder="+ Acrescentar item a esta etapa"
                   :aria-label="`Acrescentar item a ${e.nome}`"
                   @keyup.enter="acrescentar(e)" />
            <!-- 🔵 03/12: para QUEM o item vale. ⚠️ Só aparece quando existe
                 escopo cadastrado: um <select> de uma opção seria um gesto que
                 não decide nada. O padrão continua "toda OS desta etapa". -->
            <select v-if="escopos.length" v-model="escopoNovo[e.situacao_id]"
                    class="campo__entrada campo__entrada--curto"
                    :aria-label="`Para quais OS vale o item novo de ${e.nome}`">
              <option :value="null">Toda OS desta etapa</option>
              <option v-for="s in escopos" :key="s.problema_id"
                      :value="s.problema_id">Só {{ s.nome }}</option>
            </select>
            <button class="botao" type="button"
                    :disabled="!String(novo[e.situacao_id] || '').trim()
                               || salvando === e.situacao_id"
                    @click="acrescentar(e)">Acrescentar</button>
          </div>
        </div>
      </li>
    </ul>

    <ChecklistFinanceiroConfig v-if="!carregando" />
  </section>
</template>

<style scoped>
.checklist { display: flex; flex-direction: column; gap: var(--e-4); }
.checklist__topo h2 { margin: 0 0 var(--e-1); font-size: var(--txt-lg); }
.checklist__topo .nota { margin: 0 0 var(--e-1); }

.etapas { list-style: none; margin: 0; padding: 0;
          display: flex; flex-direction: column; gap: var(--e-2); }

.etapa { border: 1px solid var(--borda); border-radius: var(--r-md);
         background: var(--superficie); overflow: hidden; }

.etapa__porta {
  width: 100%; display: flex; align-items: center; justify-content: space-between;
  gap: var(--e-3); padding: var(--e-3) var(--e-4);
  min-height: var(--altura-toque);
  background: none; border: 0; font: inherit; color: inherit;
  cursor: pointer; text-align: left;
}
.etapa__porta:hover { background: var(--superficie-2); }

.etapa__corpo { padding: 0 var(--e-4) var(--e-4);
                display: flex; flex-direction: column; gap: var(--e-3); }

.itens { list-style: none; margin: 0; padding: 0;
         display: flex; flex-direction: column; gap: var(--e-2); }

/* ⚠️ `wrap` e `min-width` no campo: em tela de celular os três elementos da
   linha não cabem lado a lado, e sem isto o botão sai da tela. */
.item { display: flex; align-items: center; gap: var(--e-2); flex-wrap: wrap; }
.item .campo__entrada { flex: 1 1 14rem; min-width: 0; }
.item--inativo .campo__entrada { text-decoration: line-through; opacity: .6; }

.etapa__novo { display: flex; gap: var(--e-2); flex-wrap: wrap; }
.etapa__novo .campo__entrada { flex: 1 1 14rem; min-width: 0; }

/* 🚨 A `.pilula` É SCOPED POR COMPONENTE nesta casa -- ela não existe em
   `estilo/*.css`. O `PainelOperacao` e o `PainelAba` definem cada um a sua, e
   tela nova que usa a classe sem declarar fica com o selo SEM ESTILO: não
   quebra, não avisa, só fica feio. ⚠️ Nenhuma trava de tela pega isso, porque
   o jsdom não faz layout.
   ⚠️ Os valores são os do `PainelAba`, para os selos da casa parecerem os
   mesmos selos. */
.pilula {
  display: inline-flex; align-items: center; gap: var(--e-1);
  align-self: flex-start;
  padding: 1px var(--e-2); border-radius: var(--r-full);
  background: var(--superficie-2); color: var(--texto-fraco);
  font-size: var(--txt-xs); font-weight: var(--peso-forte);
}
/* ⚠️ Os dois que alertam diferem em LUMINOSIDADE, não só em matiz -- âmbar e
   verde, nunca vermelho e verde. É a régua do card. */
.pilula--alerta {
  color: var(--aviso-texto); background: var(--aviso-suave);
}
.pilula--pronto {
  color: var(--ok-texto); background: var(--ok-suave);
}
.pilula--neutra {
  color: var(--texto-fraco); background: var(--superficie-2);
}
/* 🔵 03/12: o selo do ESCOPO. ⚠️ Âmbar, não verde nem vermelho: escopo não é
   bom nem ruim, é uma restrição que a pessoa precisa NOTAR antes de editar --
   a mesma régua de luminosidade dos dois vizinhos. 🚨 Declarado aqui porque a
   `.pilula` é scoped neste componente; herdar do `PainelAba` deixaria o selo
   sem estilo e nenhuma trava pegaria (o jsdom não faz layout). */
.pilula--escopo {
  color: var(--aviso-texto); background: var(--aviso-suave);
}

/* O seletor de escopo não compete com o campo de texto: ele não cresce.
   🚨 PRECISA DO `.etapa__novo` NA FRENTE: a regra vizinha
   `.etapa__novo .campo__entrada { flex: 1 1 14rem }` tem especificidade 0,2,0
   e venceria um `.campo__entrada--curto` solto (0,1,0) -- o <select> esticaria
   até 14rem e empurraria o botão para a linha de baixo. ⚠️ Nenhuma trava pega
   isto: o jsdom não calcula layout. */
.etapa__novo .campo__entrada--curto { flex: 0 0 auto; }
</style>
