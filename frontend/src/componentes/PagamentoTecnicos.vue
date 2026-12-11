<!-- ===========================================================================
  Pagamento técnicos — a coluna do Financeiro (10/12/2026, mockup aprovado:
  *"mockup perfeito"*). Os pedidos do formulário chegam aqui e aparecem
  AGRUPADOS por técnico e dia de pagamento (sexta). Abrir o grupo mostra cada
  pedido com o que diverge CAMPO A CAMPO (pedido × orçamento × ERP) e as ações.
  🔵 "sem técnico identificado" é só para ver: não aprova, não paga.
  Regra inteira em `movizap/pagamento_tecnicos.py`; rotas `/api/pagamento-tecnicos/*`.
=========================================================================== -->
<script setup>
import { computed, onMounted, ref } from 'vue'
import { api, ErroDeApi } from '../api/cliente.js'

const BASE = '/api/pagamento-tecnicos'
const dados = ref(null)
const carregando = ref(true)
const erro = ref('')
const aviso = ref('')
const aberto = ref(null)          // o grupo do modal
const somenteVer = ref(false)     // o "sem técnico identificado"
const motivoDe = ref(null)        // { id, estado, texto }
const ocupado = ref(false)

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
}

async function agir(caminho, corpo, frase) {
  ocupado.value = true
  erro.value = ''
  aviso.value = ''
  try {
    await api.post(`${BASE}${caminho}`, corpo || {})
    aviso.value = frase
    motivoDe.value = null
    await carregar()
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'A ação não foi feita.'
  } finally {
    ocupado.value = false
  }
}

function aprovar(p) { return agir(`/pedido/${p.id}/estado`, { estado: 'aprovado' }, `#${p.id} aprovado.`) }
function desfazer(p) { return agir(`/pedido/${p.id}/estado`, { estado: 'aberto' }, `#${p.id} voltou a aberto.`) }
function pedirMotivo(p, estado) { motivoDe.value = { id: p.id, estado, texto: '' } }
function confirmarMotivo() {
  const m = motivoDe.value
  const frase = m.estado === 'descartado' ? `#${m.id} descartado.` : `#${m.id} devolvido ao técnico.`
  return agir(`/pedido/${m.id}/estado`, { estado: m.estado, motivo: m.texto }, frase)
}
function substituir(p, anteriorId) {
  return agir(`/pedido/${p.id}/substituir`, { anterior_id: anteriorId },
    `#${anteriorId} substituído pelo #${p.id}.`)
}
function aprovarConferidos() {
  return agir('/aprovar-conferidos', { tecnico_contato_id: aberto.value.tecnico_contato_id },
    'Conferidos aprovados.')
}
function concluirPagos() { return agir('/concluir-pagos', {}, 'Pagos concluídos.') }

const conferidosAbertos = computed(() => (aberto.value?.pedidos || [])
  .filter((p) => p.estado === 'aberto' && p.conferido))
const anterioresVivos = (p) => (p.duplicado || []).filter((d) => d.anterior)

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
      <button v-if="dados.grupos.some((g) => g.aprovados)" class="botao botao--fantasma botao--pequeno"
              type="button" :disabled="ocupado" @click="concluirPagos">
        Concluir os pagos
      </button>
    </template>

    <Teleport to="body">
      <div v-if="aberto" class="pgt__fundo" @click.self="fechar">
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
            <button class="botao botao--fantasma" type="button" @click="fechar">Fechar</button>
          </div>

          <div v-if="!somenteVer" class="pgt__caixas">
            <div class="pgt__caixa"><span class="pgt__rotulo">Pedido pelo técnico</span><strong>{{ aberto.pedido }}</strong></div>
            <div class="pgt__caixa"><span class="pgt__rotulo">ERP, mesmas OS (pag. + km)</span><strong>{{ aberto.erp }}</strong></div>
            <div class="pgt__caixa"><span class="pgt__rotulo">Aprovados</span><strong>{{ aberto.aprovados }} · {{ aberto.aprovado }}</strong></div>
            <div class="pgt__caixa" :class="{ 'pgt__caixa--aviso': aberto.para_resolver }">
              <span class="pgt__rotulo">Para resolver</span><strong>{{ aberto.para_resolver }}</strong>
            </div>
          </div>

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
                <tr v-for="p in aberto.pedidos" :key="p.id"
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
                    <ul v-if="p.divergencias.length" class="pgt__div">
                      <li v-for="(d, i) in p.divergencias" :key="i">
                        <strong>{{ CAMPO[d.campo] || d.campo }}:</strong> {{ d.texto }}
                      </li>
                    </ul>
                    <ul v-if="p.info.length" class="pgt__info">
                      <li v-for="(t, i) in p.info" :key="i">{{ t }}</li>
                    </ul>
                  </td>
                  <td v-if="!somenteVer" class="pgt__acoes">
                    <template v-if="p.estado === 'aberto'">
                      <button class="botao botao--pequeno"
                              :class="p.conferido ? 'botao--primario' : 'botao--contorno'"
                              type="button" :disabled="ocupado" @click="aprovar(p)">Aprovar</button>
                      <button v-for="d in anterioresVivos(p)" :key="d.pedido_id"
                              class="botao botao--contorno botao--pequeno" type="button"
                              :disabled="ocupado" @click="substituir(p, d.pedido_id)">
                        Substituir o #{{ d.pedido_id }}
                      </button>
                      <button class="botao botao--fantasma botao--pequeno" type="button"
                              :disabled="ocupado" @click="pedirMotivo(p, 'devolvido')">Devolver</button>
                      <button class="botao botao--perigo botao--pequeno" type="button"
                              :disabled="ocupado" @click="pedirMotivo(p, 'descartado')">Descartar</button>
                    </template>
                    <button v-else-if="p.estado === 'aprovado' || p.estado === 'devolvido'"
                            class="botao botao--fantasma botao--pequeno" type="button"
                            :disabled="ocupado" @click="desfazer(p)">Desfazer</button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <form v-if="motivoDe" class="pgt__motivo" @submit.prevent="confirmarMotivo">
            <label class="pgt__rotulo" for="pgt-motivo">
              Motivo para {{ motivoDe.estado === 'descartado' ? 'descartar' : 'devolver' }} o #{{ motivoDe.id }}
            </label>
            <input id="pgt-motivo" v-model="motivoDe.texto" class="campo__entrada" maxlength="500" required />
            <button class="botao botao--primario botao--pequeno" type="submit"
                    :disabled="ocupado || !motivoDe.texto.trim()">Confirmar</button>
            <button class="botao botao--fantasma botao--pequeno" type="button" @click="motivoDe = null">Cancelar</button>
          </form>

          <div v-if="!somenteVer" class="pgt__rodape">
            <span>{{ plural(conferidosAbertos.length, 'conferido aberto', 'conferidos abertos') }}</span>
            <button class="botao botao--primario" type="button"
                    :disabled="ocupado || !conferidosAbertos.length" @click="aprovarConferidos">
              Aprovar os {{ conferidosAbertos.length }} conferidos
            </button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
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
.pgt__acoes { display: flex; flex-wrap: wrap; gap: var(--e-1); min-width: 180px; }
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
