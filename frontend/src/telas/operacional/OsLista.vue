<script setup>
/* ============================================================================
   OPE_1.1 › Lista. 14/12/2026. A Lista e a Consulta do hControl numa aba só
   (decisão dele: "acho que podem ser unificadas"): os filtros básicos à vista,
   o resto em "Filtros avançados", e as 5 visões da Consulta em cima da grade.

   Filtros e colunas: raspagem do hControl, 3.1 (Lista) e 4 (Consulta).
   🚨 A tela mostra o dado e age; não comenta o dado.

   🔵 28/12 (dele, com as 1.532 OS de 2026 importadas): *"abre em branco,
   aguardando dados do filtro, para evitar carregar tudo isso de tela"* e *"o
   espaço no grid também não cabe na tela, então precisamos de um scroll fixo
   abaixo do cabeçalho e não no fim da tela"*. A Lista nasce SEM buscar: só o
   Buscar (ou o seletor de prazo, ou uma visão) vai ao servidor; o Limpar volta
   ao branco. A grade ganhou a `BarraDeRolagem` dos painéis, grudada no alto.
   ============================================================================ */
import { computed, onMounted, reactive, ref } from 'vue'

import BarraDeRolagem from '../../componentes/BarraDeRolagem.vue'
import { interno } from '../../api/fpslInterno.js'
import { baixarCsv, classeDoStatus, dataHora, din, horas, prazo, txt } from './osUtil.js'

const emit = defineEmits(['abrir'])

/* 28/12 (dele): *"o filtro sugerido também pode ser sempre do dia de hoje, para evitar clique automático e
   lotar a base"*. O período sugerido é HOJE (data local), não o mês. */
const agora = new Date(); const p2 = (n) => String(n).padStart(2, '0')
const hoje = `${agora.getFullYear()}-${p2(agora.getMonth() + 1)}-${p2(agora.getDate())}`
const VAZIO = { abertura_de: hoje, abertura_ate: hoje, fechamento_de: '', fechamento_ate: '', cliente_codigo: '', cliente: '', contato: '',
  numero: '', tipo_id: '', problema_id: '', prioridade_id: '', situacao_id: '', status_codigo: '', produto: '', material: '', tecnico: '',
  status_tecnico: '', agendamento_de: '', agendamento_ate: '', placa: '', placa_oficina: '', cidade: '', uf: '' }
const f = reactive({ ...VAZIO })
const avancados = ref(false)
const prazoSel = ref('')
const visao = ref('geral')
const dados = ref({ contagem: { todas: 0, no_prazo: 0, em_atraso: 0, finalizadas: 0 }, total: 0, itens: [], agora: '' })
const linhasVisao = ref([])
const dom = reactive({ tipo: [], problema: [], prioridade: [], situacao: [], status: [], tecnicos: [] })
const erro = ref('')
const carregando = ref(false)
const buscou = ref(false)          // a Lista nasce em branco: nada vem do servidor antes do primeiro gesto
const rolo = ref(null)             // a caixa que rola a grade de lado; a barra do alto é um controle para ela
const SEM_DADOS = () => ({ contagem: { todas: 0, no_prazo: 0, em_atraso: 0, finalizadas: 0 }, total: 0, itens: [], agora: '' })

const PRAZOS = [['', 'Todas', 'todas'], ['no_prazo', 'No prazo', 'no_prazo'], ['em_atraso', 'Em atraso', 'em_atraso'], ['finalizadas', 'Finalizadas', 'finalizadas']]
const VISOES = [['geral', 'Visão geral'], ['produto', 'Por produto/serviço'], ['material', 'Por material/serviço'], ['tecnico', 'Por técnico'], ['hora', 'Por hora']]
/* As colunas: as 8 da grade do hControl (Nº, Cód. cliente, Cliente, Descrição, Responsável, Tipo, Status, Origem)
   mais Abertura, Situação e Prazo, aprovadas no mockup. O seletor "Colunas" liga e desliga cada uma. */
const COLUNAS = [['numero', 'Nº'], ['abertura', 'Abertura'], ['cliente', 'Cliente'], ['descricao', 'Descrição'], ['responsavel', 'Responsável'], ['tipo', 'Tipo'],
  ['situacao', 'Situação'], ['status', 'Status'], ['prazo', 'Prazo'], ['origem', 'Origem'], ['problema', 'Problema'], ['prioridade', 'Prioridade'], ['placa', 'Placa'], ['termo', 'Termo']]
const PADRAO = ['numero', 'abertura', 'cliente', 'descricao', 'responsavel', 'tipo', 'situacao', 'status', 'prazo']
const CHAVE_COLUNAS = 'movizap.os.colunas'
const visiveis = ref(PADRAO.slice())
const colunasAberto = ref(false)
try { const g = JSON.parse(localStorage.getItem(CHAVE_COLUNAS) || 'null'); if (Array.isArray(g) && g.length) visiveis.value = g.filter((c) => COLUNAS.some((x) => x[0] === c)) } catch { /* fica o padrão */ }
const colunas = computed(() => COLUNAS.filter((c) => visiveis.value.includes(c[0])))
function alternarColuna(c) {
  visiveis.value = visiveis.value.includes(c) ? visiveis.value.filter((x) => x !== c) : [...visiveis.value, c]
  localStorage.setItem(CHAVE_COLUNAS, JSON.stringify(visiveis.value))
}

function consulta() {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(f)) if (String(v).trim()) p.set(k, String(v).trim())
  return p
}
async function buscar() {
  erro.value = ''; carregando.value = true; buscou.value = true
  try {
    const p = consulta()
    if (visao.value === 'geral') {
      if (prazoSel.value) p.set('prazo', prazoSel.value)
      dados.value = await interno.get('os?' + p.toString())
    } else {
      linhasVisao.value = (await interno.get(`os/visao/${visao.value}?` + p.toString())).itens
    }
  } catch (e) { erro.value = txt(e) } finally { carregando.value = false }
}
function limpar() { Object.assign(f, VAZIO); prazoSel.value = ''; visao.value = 'geral'; buscou.value = false; dados.value = SEM_DADOS(); linhasVisao.value = [] }
function escolherPrazo(p) { prazoSel.value = p; visao.value = 'geral'; buscar() }
function escolherVisao(v) { visao.value = v; buscar() }

const celula = (o, c) => ({ numero: o.numero, abertura: dataHora(o.solicitado_em), cliente: o.cliente_nome, descricao: o.descricao || '', responsavel: o.responsavel || '—',
  tipo: o.tipo || '—', situacao: o.situacao || '—', status: o.status, prazo: prazo(o, dados.value.agora).rotulo, origem: o.origem === 'manual' ? 'Manual' : 'Termo',
  problema: o.problema || '—', prioridade: o.prioridade || '—', placa: o.placa || '—', termo: o.termo || '—' })[c]

function exportar() {
  if (visao.value === 'geral') {
    baixarCsv('ordens_de_servico.csv', [...colunas.value.map((c) => c[1]), 'Cód. cliente'], dados.value.itens.map((o) => [...colunas.value.map((c) => celula(o, c[0])), o.cliente_codigo || '']))
  } else if (visao.value === 'hora') {
    baixarCsv('os_por_hora.csv', ['Cliente', 'Número OS', 'Data inicial', 'Data finalização', 'Finalização técnico', 'Técnico', 'Total horas'],
      linhasVisao.value.map((l) => [l.cliente_nome, l.numero, dataHora(l.data_inicial), dataHora(l.fechado_em), dataHora(l.finalizacao_tecnico), l.tecnico, horas(l.total_min)]))
  } else if (visao.value === 'material') {
    baixarCsv('os_por_material.csv', ['Código', 'Descrição', 'Quantidade', 'Quantidade de materiais', 'Valor de custo', 'Valor total'],
      linhasVisao.value.map((l) => [l.codigo, l.descricao, l.quantidade, l.quantidade_materiais, din(l.valor_custo_cent), din(l.valor_total_cent)]))
  } else {
    baixarCsv(`os_por_${visao.value}.csv`, ['Código', 'Descrição', 'Quantidade'], linhasVisao.value.map((l) => [l.codigo ?? '', l.descricao, l.quantidade]))
  }
}

const porCliente = computed(() => {
  const grupos = []
  for (const l of linhasVisao.value) {
    const g = grupos[grupos.length - 1]
    if (g && g.cliente === l.cliente_nome) g.linhas.push(l); else grupos.push({ cliente: l.cliente_nome, linhas: [l] })
  }
  return grupos
})

async function carregarDominios() {
  try {
    const [tipo, problema, prioridade, situacao, status, tecnicos] = await Promise.all([interno.get('dominio/tipo?ativos=1'), interno.get('dominio/problema?ativos=1'),
      interno.get('dominio/prioridade?ativos=1'), interno.get('dominio/situacao?ativos=1'), interno.get('dominio/status'), interno.get('base/tecnicos')])
    Object.assign(dom, { tipo: tipo.itens, problema: problema.itens, prioridade: prioridade.itens, situacao: situacao.itens, status: status.itens, tecnicos: tecnicos.itens })
  } catch (e) { erro.value = txt(e) }
}
onMounted(() => { carregarDominios() })
defineExpose({ buscar })
</script>

<template>
  <section>
    <p v-if="erro" class="aviso aviso--erro os__erro" role="alert">{{ erro }}</p>

    <form class="cartao os__bloco" @submit.prevent="buscar">
      <div class="os__filtros">
        <label class="os__campo">Abertura — de<input v-model="f.abertura_de" type="date"></label>
        <label class="os__campo">Abertura — até<input v-model="f.abertura_ate" type="date"></label>
        <label class="os__campo">Fechamento — de<input v-model="f.fechamento_de" type="date"></label>
        <label class="os__campo">Fechamento — até<input v-model="f.fechamento_ate" type="date"></label>
        <label class="os__campo">Cód. cliente<input v-model="f.cliente_codigo" type="text"></label>
        <label class="os__campo os__duplo">Nome / Razão social<input v-model="f.cliente" type="text" placeholder="cliente"></label>
        <label class="os__campo">Contato<input v-model="f.contato" type="text"></label>
      </div>

      <div v-if="avancados" class="os__avancados">
        <strong>Filtros avançados</strong>
        <div class="os__filtros">
          <label class="os__campo">Nº da OS<input v-model="f.numero" type="text" inputmode="numeric"></label>
          <label class="os__campo">Tipo<select v-model="f.tipo_id"><option value="">Todos</option><option v-for="x in dom.tipo" :key="x.id" :value="x.id">{{ x.descricao }}</option></select></label>
          <label class="os__campo">Problema<select v-model="f.problema_id"><option value="">Todos</option><option v-for="x in dom.problema" :key="x.id" :value="x.id">{{ x.descricao }}</option></select></label>
          <label class="os__campo">Prioridade<select v-model="f.prioridade_id"><option value="">Todas</option><option v-for="x in dom.prioridade" :key="x.id" :value="x.id">{{ x.descricao }}</option></select></label>
          <label class="os__campo">Situação<select v-model="f.situacao_id"><option value="">Todas</option><option v-for="x in dom.situacao" :key="x.id" :value="x.id">{{ x.descricao }}</option></select></label>
          <label class="os__campo">Status<select v-model="f.status_codigo"><option value="">Todos</option><option v-for="x in dom.status" :key="x.codigo" :value="x.codigo">{{ x.descricao }}</option></select></label>
          <label class="os__campo os__duplo">Produto / Serviço<input v-model="f.produto" type="text" placeholder="código ou nome"></label>
          <label class="os__campo os__duplo">Material / Serviço<input v-model="f.material" type="text" placeholder="código ou nome"></label>
          <label class="os__campo">Técnico<select v-model="f.tecnico"><option value="">Todos</option><option v-for="x in dom.tecnicos" :key="x.id" :value="x.nome">{{ x.nome }}</option></select></label>
          <label class="os__campo">Status do técnico<select v-model="f.status_tecnico"><option value="">Todos</option><option v-for="x in dom.status.filter((s) => s.aplica_tecnico)" :key="x.codigo" :value="x.codigo">{{ x.descricao }}</option></select></label>
          <label class="os__campo">Agendamento — de<input v-model="f.agendamento_de" type="date"></label>
          <label class="os__campo">Agendamento — até<input v-model="f.agendamento_ate" type="date"></label>
          <label class="os__campo">Placa<input v-model="f.placa" type="text"></label>
          <label class="os__campo">Placa (oficina)<input v-model="f.placa_oficina" type="text"></label>
          <label class="os__campo">Cidade<input v-model="f.cidade" type="text"></label>
          <label class="os__campo">Estado<input v-model="f.uf" type="text" maxlength="2"></label>
        </div>
      </div>

      <div class="os__barra">
        <div class="os__seg" role="group" aria-label="Prazo">
          <button v-for="p in PRAZOS" :key="p[0]" type="button" :aria-pressed="prazoSel === p[0] && visao === 'geral'" @click="escolherPrazo(p[0])">{{ p[1] }}<template v-if="buscou"> · {{ dados.contagem[p[2]] }}</template></button>
        </div>
        <div class="os__grupo">
          <button type="button" class="botao botao--contorno botao--pequeno" @click="avancados = !avancados">{{ avancados ? 'Fechar filtros avançados' : 'Filtros avançados' }}</button>
          <button type="button" class="botao botao--contorno botao--pequeno" @click="limpar">Limpar</button>
          <div class="os__colunas">
            <button type="button" class="botao botao--contorno botao--pequeno" :aria-expanded="colunasAberto" @click="colunasAberto = !colunasAberto">Colunas</button>
            <div v-if="colunasAberto" class="os__colunas-lista">
              <label v-for="c in COLUNAS" :key="c[0]" class="os__marca"><input type="checkbox" :checked="visiveis.includes(c[0])" @change="alternarColuna(c[0])"> {{ c[1] }}</label>
            </div>
          </div>
          <button type="button" class="botao botao--contorno botao--pequeno" @click="exportar">Exportar</button>
          <button type="submit" class="botao botao--primario botao--pequeno">Buscar</button>
        </div>
      </div>
    </form>

    <div class="os__seg os__visoes" role="group" aria-label="Visão">
      <button v-for="v in VISOES" :key="v[0]" type="button" :aria-pressed="visao === v[0]" @click="escolherVisao(v[0])">{{ v[1] }}</button>
    </div>

    <template v-if="buscou">
    <p v-if="carregando" class="apagado">Carregando…</p>

    <template v-else-if="visao === 'geral'">
      <BarraDeRolagem :rolo="rolo" rotulo="lista de OS" />
      <div ref="rolo" class="cartao os__rolavel">
        <table class="tabela">
          <thead><tr><th v-for="c in colunas" :key="c[0]">{{ c[1] }}</th><th></th></tr></thead>
          <tbody>
            <tr v-for="o in dados.itens" :key="o.numero">
              <td v-for="c in colunas" :key="c[0]" :class="{ os__nq: ['numero', 'abertura', 'responsavel', 'placa'].includes(c[0]) }">
                <strong v-if="c[0] === 'numero'">{{ o.numero }}</strong>
                <template v-else-if="c[0] === 'cliente'">{{ o.cliente_nome }}<div v-if="o.cliente_codigo" class="os__fraco pequeno">cód. {{ o.cliente_codigo }}</div></template>
                <span v-else-if="c[0] === 'status'" class="os__selo" :class="classeDoStatus(o.status_codigo)">{{ o.status }}</span>
                <template v-else-if="c[0] === 'prazo'">
                  <span v-if="prazo(o, dados.agora).classe" class="os__selo" :class="prazo(o, dados.agora).classe">{{ prazo(o, dados.agora).rotulo }}</span>
                  <span v-else class="os__fraco">{{ prazo(o, dados.agora).rotulo }}</span>
                </template>
                <template v-else>{{ celula(o, c[0]) }}</template>
              </td>
              <td><button type="button" class="botao botao--contorno botao--pequeno" @click="emit('abrir', o.numero)">Abrir</button></td>
            </tr>
            <tr v-if="!dados.itens.length"><td :colspan="colunas.length + 1" class="os__fraco">Nenhuma OS com estes filtros.</td></tr>
          </tbody>
        </table>
      </div>
      <p class="os__fraco pequeno">{{ dados.itens.length }} de {{ dados.total }} OS</p>
    </template>

    <div v-else-if="visao === 'hora'" class="cartao os__rolavel">
      <table class="tabela">
        <thead><tr><th>Número OS</th><th>Data inicial</th><th>Data finalização</th><th>Finalização técnico</th><th>Técnico</th><th>Total horas</th></tr></thead>
        <tbody>
          <template v-for="g in porCliente" :key="g.cliente">
            <tr class="os__grupo-linha"><td colspan="6">{{ g.cliente }}</td></tr>
            <tr v-for="(l, i) in g.linhas" :key="g.cliente + i"><td><strong>{{ l.numero }}</strong></td><td>{{ dataHora(l.data_inicial) }}</td><td>{{ dataHora(l.fechado_em) }}</td><td>{{ dataHora(l.finalizacao_tecnico) }}</td><td>{{ l.tecnico }}</td><td>{{ horas(l.total_min) }}</td></tr>
          </template>
          <tr v-if="!linhasVisao.length"><td colspan="6" class="os__fraco">Nenhum agendamento com estes filtros.</td></tr>
        </tbody>
      </table>
    </div>

    <div v-else-if="visao === 'material'" class="cartao os__rolavel">
      <table class="tabela">
        <thead><tr><th>Código</th><th>Descrição</th><th>Quantidade</th><th>Quantidade de materiais</th><th>Valor de custo</th><th>Valor total</th></tr></thead>
        <tbody>
          <tr v-for="l in linhasVisao" :key="l.codigo + l.descricao"><td class="os__mono">{{ l.codigo }}</td><td>{{ l.descricao }}</td><td>{{ l.quantidade }}</td><td>{{ l.quantidade_materiais }}</td><td>{{ din(l.valor_custo_cent) }}</td><td>{{ din(l.valor_total_cent) }}</td></tr>
          <tr v-if="!linhasVisao.length"><td colspan="6" class="os__fraco">Nenhum item com estes filtros.</td></tr>
        </tbody>
      </table>
    </div>

    <div v-else class="cartao os__rolavel">
      <table class="tabela">
        <thead><tr><th>Código</th><th>Descrição</th><th>Quantidade</th></tr></thead>
        <tbody>
          <tr v-for="l in linhasVisao" :key="String(l.codigo) + l.descricao"><td class="os__mono">{{ l.codigo ?? '—' }}</td><td>{{ l.descricao }}</td><td>{{ l.quantidade }}</td></tr>
          <tr v-if="!linhasVisao.length"><td colspan="3" class="os__fraco">Nada com estes filtros.</td></tr>
        </tbody>
      </table>
    </div>
    </template>
  </section>
</template>

<style scoped src="./os.css"></style>
