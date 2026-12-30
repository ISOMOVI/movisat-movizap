<script setup>
/* ============================================================================
   CFG_0.1 — Configurações. A casca com abas.
   ----------------------------------------------------------------------------
   Pedido do usuário em 27/08: *"precisamos ter uma aba para as configurações e
   os acionadores dos interruptores devem ficar lá"*.

   🚨 ESTA TELA NÃO REESCREVE NENHUMA DAS SEIS. Ela monta os componentes que já
   existem, cada um continuando no seu arquivo, com seu código e sua rota. É o
   que faz link antigo continuar abrindo e o `teste_router.py` continuar
   comparando registro contra roteador do mesmo jeito.

   🚨 A CASCA NÃO TEM `<h1>` PRÓPRIO, DE PROPÓSITO. Cada tela filha já traz o
   seu cabeçalho e o seu chip de código; um segundo `<h1>` aqui daria dois
   títulos na mesma página. Quem diz onde você está é a barra de abas.

   ⚠️ QUEM SOME DO MENU É QUEM TEM `aba_de`, e isso é decidido no REGISTRO do
   backend (`movizap/telas.py`), não aqui. Esta tela nem sabe quais telas
   existem: ela lê a mesma lista que o menu lê.

   🚨 A ESCADA DA IA FICA NO TOPO DA ABA DA IA. Era o pedido de fundo: os três
   interruptores viviam em três telas diferentes e o usuário não achou nenhum.
   ============================================================================ */
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { sessao } from '../estado/sessao.js'
import EscadaIa from '../componentes/EscadaIa.vue'

import Atalhos from './Atalhos.vue'
import Geral from './Geral.vue'
import Canais from './Canais.vue'
import IaPrompt from './IaPrompt.vue'
import Sincronizacao from './Sincronizacao.vue'
import Classificacoes from './Classificacoes.vue'
import Automacao from './Automacao.vue'
import EventosWebhook from './EventosWebhook.vue'
import RegistroDeTelas from './RegistroDeTelas.vue'
import MinhaConta from './MinhaConta.vue'
import Notificacoes from './Notificacoes.vue'
import MensagensRapidas from './MensagensRapidas.vue'
import OrcamentoNumeracao from './OrcamentoNumeracao.vue'
import VinculoTecnicos from './VinculoTecnicos.vue'
import PermissaoPaineis from './PermissaoPaineis.vue'
import ChecklistDeCards from './ChecklistDeCards.vue'
import DisparosOperacao from './DisparosOperacao.vue'
import CaixasEmail from './CaixasEmail.vue'

const route = useRoute()
const router = useRouter()

/* A ordem é a ordem de uso, não a ordem do código: a IA primeiro, porque é o
   que está sendo montado agora e é onde moram os interruptores. */
const COMPONENTE = {
  'CFG_7.1': Geral,
  'CFG_2.1': IaPrompt,
  'CFG_1.1': Canais,
  'CFG_5.1': Automacao,
  'CFG_4.1': Classificacoes,
  'CFG_3.1': Sincronizacao,
  'CFG_6.1': Atalhos,
  'CFG_8.1': EventosWebhook,
  'CFG_9.1': RegistroDeTelas,
  'CFG_10.1': MinhaConta,
  'CFG_11.1': Notificacoes,
  'CFG_12.1': MensagensRapidas,
  'CFG_13.1': OrcamentoNumeracao,
  'CFG_14.1': VinculoTecnicos,
  'CFG_15.1': PermissaoPaineis,
  'CFG_17.1': ChecklistDeCards,
  'CFG_16.1': DisparosOperacao,
  'CFG_18.1': CaixasEmail,
}
// Atalhos fica ANTES de Telas: e preferencia de quem usa, nao registro do
// sistema -- e quem procura ajuste pessoal nao vai olhar no fim da fila.
// Geral vem PRIMEIRO: e o que vale para o painel inteiro.
// "Minha conta" fica ao lado de Atalhos: as duas são da PESSOA, não do
// sistema, e quem procura ajuste pessoal procura as duas juntas.
// "Notificações" (24/09) fica junto de Minha conta: é ajuste da PESSOA.
// 'Orçamento' (21/10) entra junto das do SISTEMA, antes das da pessoa: é
// numeração de documento, não preferência de quem usa.
// 'Vínculo dos técnicos' (21/10) entra junto das do SISTEMA, ao lado de
// Sincronização: as duas falam do que vem de fora e do que não casou.
// 'Permissão dos painéis' (06/11) entra junto das do SISTEMA e ANTES das da
// pessoa: é quem alcança o quê, não preferência de quem usa. Fica ao lado do
// 'Registro de telas' seria o oposto do que ele vai fazer -- ali se LÊ o
// catálogo, aqui se CONCEDE -- então vem na frente, com as de operação.
// 🔵 11/11: a `CFG_17.1` entra junto das do SISTEMA, depois da
// permissão dos painéis -- as duas são do painel da Operação, e
// quem for mexer numa vai olhar a outra.
// 🔵 29/12: 'Caixas de e-mail' (CFG_18.1) fica ao lado de Canais -- as duas são
// "por onde a mensagem entra".
const ORDEM = ['CFG_7.1', 'CFG_2.1', 'CFG_1.1', 'CFG_18.1', 'CFG_5.1', 'CFG_4.1', 'CFG_3.1', 'CFG_15.1', 'CFG_17.1', 'CFG_16.1', 'CFG_14.1', 'CFG_13.1', 'CFG_10.1', 'CFG_11.1', 'CFG_12.1', 'CFG_6.1', 'CFG_8.1', 'CFG_9.1']

/* Título curto para a aba. O do registro é bom para o menu e comprido para uma
   barra de abas ("IA — prompt" vira só "IA", porque a escada mora aqui). */
const ROTULO = {
  'CFG_7.1': 'Geral',
  'CFG_2.1': 'IA',
  'CFG_1.1': 'Canais',
  'CFG_5.1': 'Automação',
  'CFG_4.1': 'Classificações',
  'CFG_3.1': 'Sincronização',
  'CFG_6.1': 'Atalhos',
  'CFG_8.1': 'Eventos',
  'CFG_9.1': 'Telas',
  'CFG_10.1': 'Minha conta',
  'CFG_11.1': 'Notificações',
  'CFG_12.1': 'Mensagens rápidas',
  'CFG_13.1': 'Orçamento',
  'CFG_14.1': 'Vínculo dos técnicos',
  // ⚠️ "Painéis" seco seria ambíguo na barra -- existe o GRUPO "Painéis" no
  // menu lateral, e a aba não é ele.
  'CFG_15.1': 'Permissão dos painéis',
  'CFG_17.1': 'Checklist de Cards',
  'CFG_16.1': 'Disparos Operação',
  'CFG_18.1': 'Caixas de e-mail',
}

/* 🚨 SÓ AS ABAS QUE ESTE USUÁRIO ENXERGA. A permissão continua sendo por tela,
   como sempre foi -- a casca não concede nada. Se um dia uma das seis for
   liberada para um perfil que não vê as outras, ele vê uma aba só. */
const abas = computed(() =>
  ORDEM
    .filter((codigo) => sessao.telas.some((t) => t.codigo === codigo))
    .map((codigo) => ({ codigo, rotulo: ROTULO[codigo] })),
)

const ativa = ref(null)

/* 🆕 17/12 (mockup aprovado: *"mockup novo das configurações ok"*; e antes,
   *"fica melhor com as abas mesmo, se não o menu lateral fica muito longo"*).
   AS 17 ABAS NUMA BARRA SÓ VIRARAM DUAS FILEIRAS DE ABAS: em cima o GRUPO,
   embaixo só as abas do grupo escolhido (no máximo cinco).
   🚨 NADA SE PERDE: as mesmas 17 abas, os mesmos componentes e as mesmas rotas
   -- o grupo é só o caminho até a aba. Aba que não estiver em grupo nenhum
   cai em "Sistema" em vez de sumir.
   ⚠️ A permissão continua por tela: grupo sem nenhuma aba visível não aparece. */
const GRUPOS = [
  { nome: 'Geral', codigos: ['CFG_7.1', 'CFG_10.1', 'CFG_11.1', 'CFG_6.1'] },
  { nome: 'Atendimento', codigos: ['CFG_1.1', 'CFG_18.1', 'CFG_4.1', 'CFG_12.1', 'CFG_5.1', 'CFG_2.1'] },
  { nome: 'Operação e painéis', codigos: ['CFG_15.1', 'CFG_17.1', 'CFG_16.1', 'CFG_14.1', 'CFG_13.1'] },
  { nome: 'Sistema', codigos: ['CFG_3.1', 'CFG_8.1', 'CFG_9.1'] },
]
const grupos = computed(() => {
  const visiveis = new Map(abas.value.map((a) => [a.codigo, a]))
  const agrupados = new Set(GRUPOS.flatMap((g) => g.codigos))
  const soltas = abas.value.filter((a) => !agrupados.has(a.codigo))
  return GRUPOS
    .map((g) => ({
      nome: g.nome,
      abas: [...g.codigos.filter((c) => visiveis.has(c)).map((c) => visiveis.get(c)),
             ...(g.nome === 'Sistema' ? soltas : [])],
    }))
    .filter((g) => g.abas.length)
})
const grupoDe = (codigo) => grupos.value.find((g) => g.abas.some((a) => a.codigo === codigo))?.nome || null
const grupoAtivo = computed(() => grupoDe(ativa.value))

/* A busca atravessa os grupos: acha pelo nome da aba ou pelo código. */
const busca = ref('')
const termo = computed(() => busca.value.trim().toLowerCase())
const abasDaFileira = computed(() => {
  if (termo.value) {
    return grupos.value.flatMap((g) => g.abas
      .filter((a) => `${a.rotulo} ${a.codigo}`.toLowerCase().includes(termo.value))
      .map((a) => ({ ...a, grupo: g.nome })))
  }
  return grupos.value.find((g) => g.nome === grupoAtivo.value)?.abas || []
})

/* Ao trocar de grupo, volta para a última aba usada nele (nesta visita). */
const ultimaDoGrupo = {}
watch(ativa, (codigo) => { const g = grupoDe(codigo); if (g) ultimaDoGrupo[g] = codigo })
function abrirGrupo(grupo) {
  busca.value = ''
  const guardada = ultimaDoGrupo[grupo.nome]
  abrir(grupo.abas.some((a) => a.codigo === guardada) ? guardada : grupo.abas[0].codigo)
}
function abrirDaBusca(codigo) {
  busca.value = ''
  abrir(codigo)
}

/* A rota manda: `/config/canais` abre na aba de Canais. É isso que faz link
   antigo, favorito e histórico do navegador continuarem funcionando. */
function daRota() {
  const codigo = route.meta?.codigo
  if (codigo && codigo !== 'CFG_0.1' && COMPONENTE[codigo]) return codigo
  return abas.value[0]?.codigo || null
}

watch(() => route.fullPath, () => { ativa.value = daRota() }, { immediate: true })

const componenteAtivo = computed(() => COMPONENTE[ativa.value] || null)

/* Trocar de aba TROCA A ROTA. Sem isso o endereço mentiria sobre onde o
   usuário está, e recarregar a página o jogaria para outro lugar. */
function abrir(codigo) {
  const tela = sessao.telas.find((t) => t.codigo === codigo)
  if (tela && tela.rota !== route.path) router.push(tela.rota)
  else ativa.value = codigo
}
</script>

<template>
  <div class="config">
    <div v-if="abas.length" class="config__topo">
      <nav class="config__grupos" aria-label="Grupos de configuração">
        <button v-for="g in grupos" :key="g.nome"
                class="config__grupo"
                :class="{ 'config__grupo--ativo': !termo && g.nome === grupoAtivo }"
                type="button"
                :aria-current="!termo && g.nome === grupoAtivo ? 'true' : undefined"
                @click="abrirGrupo(g)">
          {{ g.nome }}
          <span class="config__conta">{{ g.abas.length }}</span>
        </button>
      </nav>
      <input v-model="busca" class="campo__entrada config__busca" type="search"
             name="config-busca" placeholder="buscar configuração"
             aria-label="Buscar configuração" />
    </div>

    <nav v-if="abas.length" class="config__abas" aria-label="Configurações">
      <button v-for="aba in abasDaFileira" :key="aba.codigo"
              class="config__aba"
              :class="{ 'config__aba--ativa': aba.codigo === ativa }"
              type="button"
              :aria-current="aba.codigo === ativa ? 'page' : undefined"
              :title="aba.codigo"
              @click="termo ? abrirDaBusca(aba.codigo) : abrir(aba.codigo)">
        {{ aba.rotulo }}
        <span v-if="aba.grupo" class="config__de">{{ aba.grupo }}</span>
        <span class="config__codigo">{{ aba.codigo }}</span>
      </button>
      <span v-if="termo && !abasDaFileira.length" class="config__nada">Nada com esse nome.</span>
    </nav>

    <p v-if="!abas.length" class="aviso aviso--info">
      <i class="bi bi-info-circle aviso__icone" aria-hidden="true"></i>
      <span>Nenhuma configuração liberada para esta conta.</span>
    </p>

    <div class="config__conteudo">
      <!-- A escada vem ANTES do conteúdo da aba da IA: é o que o usuário
           precisa ver primeiro, e o que ele não achava. -->
      <EscadaIa v-if="ativa === 'CFG_2.1'" @ir-para="abrir" />

      <component :is="componenteAtivo" v-if="componenteAtivo" :key="ativa" />
    </div>
  </div>
</template>

<style scoped>
.config { display: flex; flex-direction: column; min-height: 0; }

/* 🆕 17/12: duas fileiras de abas. As duas ROLAM DE LADO em vez de quebrar
   linha -- quebrar linha era justamente o "jogado" da barra de 17 nomes. */
.config__topo {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--e-4);
  border-bottom: var(--borda-fina) solid var(--borda);
}
.config__grupos { display: flex; gap: var(--e-5); overflow-x: auto; min-width: 0; }
.config__grupo {
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: var(--e-2);
  min-height: var(--altura-toque);
  padding: 0 0 var(--e-1);
  border: 0;
  border-bottom: 3px solid transparent;
  background: transparent;
  color: var(--texto-fraco);
  font-family: inherit;
  font-size: var(--txt-lg);
  font-weight: var(--peso-medio);
  white-space: nowrap;
  cursor: pointer;
}
.config__grupo:hover { color: var(--texto); }
.config__grupo--ativo { color: var(--texto); font-weight: var(--peso-forte); border-bottom-color: var(--acento); }
.config__grupo:focus-visible { outline: 2px solid var(--foco); outline-offset: 2px; }
.config__conta {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 20px;
  height: 20px;
  padding: 0 var(--e-1);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-full);
  background: var(--superficie-2);
  color: var(--texto-fraco);
  font-size: var(--txt-xs);
  font-weight: var(--peso-medio);
}
.config__grupo--ativo .config__conta { background: var(--acento); border-color: var(--acento); color: #fff; }
.config__busca { flex: none; width: 230px; max-width: 40vw; margin-bottom: var(--e-2); }

.config__abas {
  display: flex;
  align-items: center;
  gap: var(--e-1);
  min-height: calc(var(--altura-toque) + var(--e-3) * 2);
  padding: var(--e-3) var(--e-3);
  margin-bottom: var(--e-4);
  background: var(--superficie-2);
  border-bottom: var(--borda-fina) solid var(--borda);
  overflow-x: auto;
}

.config__aba {
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: var(--e-2);
  min-height: var(--altura-toque);
  padding: 0 var(--e-4);
  border: var(--borda-fina) solid transparent;
  border-radius: var(--r-full);
  background: transparent;
  color: var(--texto-fraco);
  font-family: inherit;
  font-size: var(--txt-md);
  font-weight: var(--peso-medio);
  white-space: nowrap;
  cursor: pointer;
  transition: background var(--tempo-rapido) var(--curva),
              color var(--tempo-rapido) var(--curva);
}
.config__aba:hover { background: var(--superficie-3); color: var(--texto); }
.config__aba--ativa {
  background: var(--superficie);
  border-color: var(--borda-forte);
  color: var(--texto);
  font-weight: var(--peso-forte);
  box-shadow: var(--sombra-1);
}
.config__aba--ativa:hover { background: var(--superficie); }
.config__aba:focus-visible { outline: 2px solid var(--foco); outline-offset: 2px; }
.config__codigo { font-family: var(--fonte-mono); font-size: var(--txt-xs); font-weight: var(--peso-normal); color: var(--texto-apagado); }
.config__de { font-size: var(--txt-xs); font-weight: var(--peso-normal); color: var(--texto-fraco); }
.config__nada { color: var(--texto-fraco); font-style: italic; }

@media (max-width: 720px) {
  .config__topo { flex-direction: column; align-items: stretch; gap: var(--e-2); }
  .config__busca { width: 100%; max-width: none; }
}

.config__conteudo { min-height: 0; }
</style>
