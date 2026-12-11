<script setup>
/* ============================================================================
   CTR_2.1 — Resumo do Contratual (migrada do FPSL `contratos_resumo.html`,
   09/12/2026).

   🔵 Dele: *"devem seguir o estilo do painel movizap"*. O FPSL continua dono
   do dado: tudo vem de `/api/fpsl/contratos/...` (passagem pela ponte), as
   mesmas rotas que o HTML de lá lia. Nada é recalculado aqui além de agrupar
   o que o servidor manda para desenhar.

   🚨 AS DUAS CONTAGENS DE PLACA LADO A LADO, E NÃO SOMADAS: o papel
   (`contrato_placa`) e a carteira (`carteira_placa`) respondem perguntas
   diferentes.
   ⚠️ Saiu, de propósito, a frase "A rotina não roda desde então: o que está
   aqui pode já ter sido resolvido" do cartão da Auditoria: a tela não comenta
   o dado (regra dele, 03/12). A data da rodada continua à vista.

   🔵 10/12, dele: *"Contratual mesmos dados [do Financeiro] mas ao invés de
   valores, quantidades totais nos cards por item de OS"*. A primeira fileira
   vem de `contratos/visao/cartoes` -- a MESMA leitura do Resumo do Financeiro,
   no FPSL -- e mostra só quantidade: linhas faturadas, termos e placas por
   tipo de OS, placas cobráveis e OS variáveis da expectativa.
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'

import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import { fpsl } from '../../api/fpsl.js'

const SIT = {
  ATIVA: 'Ativa', RESCINDIDA: 'Rescindida', SUBSTITUIDA: 'Substituída',
  EM_AVISO_PREVIO: 'Em aviso prévio', COBRAVEL: 'Cobrável', CALADA: 'Calada',
  ENCERRADA: 'Encerrada', ATIVO: 'Ativo', ENCERRADO: 'Encerrado',
}
const BOM = new Set(['ATIVA', 'COBRAVEL', 'ATIVO'])
const ACOES = {
  ENTRA: { rotulo: 'Entra', cor: 'ok' },
  SAI: { rotulo: 'Sai', cor: 'erro' },
  RESCINDE: { rotulo: 'Rescinde', cor: 'erro' },
  UPGRADE: { rotulo: 'Upgrade', cor: 'aviso' },
  ANULA: { rotulo: 'Anula', cor: 'aviso' },
  RESERVA: { rotulo: 'Reserva', cor: 'aviso' },
  FIM_CARNE: { rotulo: 'Fim de carnê', cor: 'aviso' },
  VALOR: { rotulo: 'Valor', cor: 'aviso' },
}
const daAcao = (a) => ACOES[a] || { rotulo: a, cor: 'aviso' }

const resumo = ref(null)
const erro = ref('')
const cartoesQtd = ref(null)
const erroCartoes = ref('')
const movimento = ref(null)
const erroMovimento = ref('')
const carteira = ref(null)
const erroCarteira = ref('')
const carregandoCarteira = ref(false)
const busca = ref('')
const situacao = ref('')

function quando(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  if (isNaN(d)) return String(iso)
  return d.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}
function mesBonito(m) {
  if (!m || m.length < 7) return m || ''
  const [a, mm] = m.split('-')
  return ['', 'jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'][+mm] + '/' + a
}
function linhasSituacao(bloco) {
  const s = (bloco && bloco.por_situacao) || {}
  return Object.keys(s).sort((a, b) => s[b] - s[a]).map((k) => ({ k, rotulo: SIT[k] || k, n: s[k], bom: BOM.has(k) }))
}

async function carregar() {
  erro.value = ''
  try {
    resumo.value = await fpsl.get('contratos/visao/resumo')
  } catch (e) {
    erro.value = 'Não deu para ler o resumo: ' + (e?.message || e)
  }
}

async function carregarCartoes() {
  erroCartoes.value = ''
  try {
    cartoesQtd.value = await fpsl.get('contratos/visao/cartoes')
  } catch (e) {
    erroCartoes.value = 'Não deu para ler: ' + (e?.message || e)
  }
}

/* Os quatro cartões de quantidade, na ordem dos do Financeiro. */
const qtd = computed(() => {
  const c = cartoesQtd.value
  if (!c || !c.faturado) return []
  const f = c.faturado || {}, en = c.entradas || {}, sa = c.saidas || {}, ex = c.expectativa || {}
  const tipos = (o) => (o.por_tipo || []).map((t) => ({
    k: t.tipo, rotulo: t.rotulo || t.tipo, pe: t.termos + ' termos · ' + t.placas + ' placas' }))
  return [
    { t: 'Faturado · ' + (f.competencia || '—'), v: f.linhas ?? '—', pe: 'linhas da planilha', tipos: [] },
    { t: 'Entradas · ' + (en.competencia || '—'), v: en.termos ?? '—', pe: (en.placas || 0) + ' placas', tipos: tipos(en) },
    { t: 'Saídas · ' + (sa.competencia || '—'), v: sa.termos ?? '—', pe: (sa.placas || 0) + ' placas', tipos: tipos(sa) },
    { t: 'Expectativa · ' + (ex.competencia || '—'), v: ex.placas ?? '—',
      pe: 'placas cobráveis · ' + (ex.os || 0) + ' OS', tipos: [] },
  ]
})

async function carregarMovimento() {
  erroMovimento.value = ''
  try {
    movimento.value = await fpsl.get('contratos/visao/movimentacao')
  } catch (e) {
    erroMovimento.value = 'Não deu para ler: ' + (e?.message || e)
  }
}

async function carregarCarteira() {
  const p = new URLSearchParams()
  const q = busca.value.trim()
  if (q) p.set('q', q)
  if (situacao.value) p.set('situacao', situacao.value)
  carregandoCarteira.value = true
  erroCarteira.value = ''
  try {
    const qs = p.toString()
    carteira.value = await fpsl.get('contratos/carteira' + (qs ? '?' + qs : ''))
  } catch (e) {
    erroCarteira.value = 'Erro: ' + (e?.message || e)
  } finally {
    carregandoCarteira.value = false
  }
}

function filtrarMotivo() {
  situacao.value = ''
  carregarCarteira()
}

/* O gráfico por mês: agrupa na ordem que a API mandou (mais novo primeiro). */
const meses = computed(() => {
  const por = (movimento.value && movimento.value.por_mes) || []
  const m = new Map()
  for (const x of por) {
    if (!m.has(x.mes)) m.set(x.mes, { total: 0, por: {} })
    const g = m.get(x.mes)
    g.total += x.quantos
    g.por[x.acao] = (g.por[x.acao] || 0) + x.quantos
  }
  return [...m.entries()].map(([mes, g]) => ({ mes, ...g }))
})
const vistas = computed(() => [...new Set(((movimento.value && movimento.value.por_mes) || []).map((x) => x.acao))])
const maior = computed(() => Math.max(1, ...meses.value.map((m) => m.total)))

const competencias = computed(() => {
  const linhas = (movimento.value && movimento.value.carteira_por_mes) || []
  const m = new Map()
  for (const x of linhas) {
    if (!m.has(x.mes)) m.set(x.mes, {})
    m.get(x.mes)[x.acao] = x.quantos
  }
  return [...m.entries()].map(([mes, por]) => ({ mes, por, total: Object.values(por).reduce((s, v) => s + v, 0) }))
})
const vistasCarteira = computed(() => [...new Set(((movimento.value && movimento.value.carteira_por_mes) || []).map((x) => x.acao))])

const tiles = computed(() => {
  const re = (carteira.value && carteira.value.resumo) || {}
  return [
    { t: 'Contratos', v: re.contratos, sub: `${re.contratos_ativos} ativos · ${re.contratos_encerrados} encerrados`, cor: '' },
    { t: 'Cobráveis', v: re.cobraveis, sub: `de ${re.placas} placas`, cor: '' },
    { t: 'Reservadas', v: re.reservadas, sub: 'conferir no termo', cor: 'aviso' },
    { t: 'Caladas', v: re.caladas,
      sub: (re.caladas_valor ? 'R$ ' + re.caladas_valor : 'sem valor') + (re.caladas_desde ? ' · desde ' + re.caladas_desde : ''), cor: 'erro' },
  ]
})

function corDoSelo(s) {
  return { 'cobrável': 'chip--ok', 'calada': 'chip--erro' }[s] || ''
}

/* O "Baixar" da tabela de tipos: o mesmo CSV que o FPSL gerava no navegador. */
function baixarPorTipo() {
  const tipos = (resumo.value && resumo.value.termos.por_tipo) || []
  const linhas = [['Tipo', 'Termos']].concat(tipos.map((x) => [x.tipo, x.quantos]))
  const csv = '﻿' + linhas.map((r) => r.map((v) => '"' + String(v).replace(/"/g, '""') + '"').join(';')).join('\r\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  a.download = 'contratos_por_tipo.csv'
  document.body.appendChild(a)
  a.click()
  a.remove()
}

onMounted(() => {
  carregarCartoes()
  carregar()
  carregarMovimento()
  carregarCarteira()
})
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Resumo</h1>
      <AjudaDaTela>
        Os contratos em números: o faturado do mês anterior, as entradas e saídas
        por tipo de termo, a expectativa do mês corrente, termos, placas no papel
        e na carteira, a última rodada da auditoria e os movimentos por mês.
      </AjudaDaTela>
      <span v-if="resumo" class="nota">{{ resumo.termos.total }} termos · {{ resumo.clientes }} clientes</span>
    </header>

    <p v-if="erroCartoes" class="aviso aviso--erro" role="alert">{{ erroCartoes }}</p>
    <div v-if="qtd.length" class="cartoes">
      <div v-for="c in qtd" :key="c.t" class="cartao tile qtd">
        <div class="tile__rot">{{ c.t }}</div>
        <div class="tile__val">{{ c.v }}</div>
        <div class="tile__pe">{{ c.pe }}</div>
        <ul v-if="c.tipos.length" class="qtd__tipos">
          <li v-for="x in c.tipos" :key="x.k"><span>{{ x.rotulo }}</span><span class="qtd__n">{{ x.pe }}</span></li>
        </ul>
      </div>
    </div>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <template v-if="resumo">
      <div class="cartoes">
        <div class="cartao tile">
          <div class="tile__rot">Clientes</div>
          <div class="tile__val">{{ resumo.clientes }}</div>
          <div class="tile__pe">com nome conhecido no contrato</div>
        </div>
        <div class="cartao tile">
          <div class="tile__rot">Termos</div>
          <div class="tile__val">{{ resumo.termos.total }}</div>
          <div class="tile__pe">{{ resumo.termos.assinados }} assinados · {{ resumo.termos.sem_assinar }} sem assinar</div>
        </div>
        <div class="cartao tile">
          <div class="tile__rot">A revisar</div>
          <div class="tile__val" :class="resumo.termos.a_revisar ? 'cor-aviso' : 'cor-ok'">{{ resumo.termos.a_revisar }}</div>
          <div class="tile__pe">{{ resumo.termos.sem_arquivo }} sem arquivo nenhum</div>
        </div>
        <div class="cartao tile">
          <div class="tile__rot">Movimentos registrados</div>
          <div class="tile__val">{{ resumo.eventos }}</div>
          <div class="tile__pe">{{ resumo.lancamentos_carteira }} lançamentos na carteira</div>
        </div>
      </div>

      <div class="duas">
        <section class="cartao bloco">
          <div class="cartao__cabecalho">
            <span>Termos, por tipo</span>
            <button type="button" class="botao botao--pequeno botao--contorno" @click="baixarPorTipo">
              <i class="bi bi-download" aria-hidden="true"></i> Baixar
            </button>
          </div>
          <div class="cartao__corpo">
            <table v-if="resumo.termos.por_tipo.length" class="tabela tabela-por-tipo">
              <thead><tr><th>Tipo</th><th class="num">Termos</th></tr></thead>
              <tbody>
                <tr v-for="x in resumo.termos.por_tipo" :key="x.tipo"><td>{{ x.tipo }}</td><td class="num">{{ x.quantos }}</td></tr>
              </tbody>
            </table>
            <div v-else class="vazio">Nenhum termo.</div>
          </div>
        </section>

        <section class="cartao bloco">
          <div class="cartao__cabecalho"><span>Placas: o papel e a carteira</span></div>
          <div class="cartao__corpo">
            <div class="duas">
              <div v-for="b in [{ t: 'No papel', d: resumo.placas_no_papel }, { t: 'Na carteira', d: resumo.placas_na_carteira }]" :key="b.t">
                <div class="nota"><b>{{ b.t }}</b></div>
                <table v-if="linhasSituacao(b.d).length" class="tabela">
                  <thead><tr><th>Situação</th><th class="num">Placas</th></tr></thead>
                  <tbody>
                    <tr v-for="l in linhasSituacao(b.d)" :key="l.k">
                      <td><span class="chip" :class="l.bom ? 'chip--ok' : 'chip--acento'">{{ l.rotulo }}</span></td>
                      <td class="num">{{ l.n }}</td>
                    </tr>
                    <tr><td><b>Total</b></td><td class="num"><b>{{ b.d.total }}</b></td></tr>
                  </tbody>
                </table>
                <div v-else class="vazio">Nada em {{ b.t.toLowerCase() }}.</div>
                <div class="de">de {{ b.d.de }}</div>
              </div>
            </div>
            <p class="nota">
              Contratos na carteira: {{ resumo.contratos_na_carteira.total }}
              ({{ Object.entries(resumo.contratos_na_carteira.por_situacao || {}).map(([k, v]) => (SIT[k] || k) + ' ' + v).join(' · ') }}).
            </p>
          </div>
        </section>
      </div>

      <section class="cartao bloco">
        <div class="cartao__cabecalho"><span>Auditoria</span></div>
        <div class="cartao__corpo">
          <template v-if="resumo.auditoria.total">
            <p class="nota">
              <span class="chip chip--aviso">{{ resumo.auditoria.total }} achados</span>
              {{ quando(resumo.auditoria.rodada_em) }}
            </p>
            <table class="tabela">
              <thead><tr><th>Tipo</th><th class="num">Achados</th></tr></thead>
              <tbody>
                <tr v-for="x in resumo.auditoria.por_tipo || []" :key="x.tipo"><td>{{ x.tipo }}</td><td class="num">{{ x.quantos }}</td></tr>
              </tbody>
            </table>
          </template>
          <div v-else class="vazio">A auditoria nunca rodou.</div>
        </div>
      </section>
    </template>

    <section class="cartao bloco">
      <div class="cartao__cabecalho">
        <span>Carteira</span>
        <span v-if="carteira && carteira.resumo && carteira.resumo.existe" class="nota">
          {{ carteira.resumo.soma_vigente ? 'Vigente: R$ ' + carteira.resumo.soma_vigente : 'Vigente: sem valor' }}
        </span>
      </div>
      <div class="cartao__corpo">
        <template v-if="carteira && carteira.resumo && carteira.resumo.existe">
          <div class="cartoes">
            <div v-for="x in tiles" :key="x.t" class="tile tile--borda">
              <div class="tile__rot">{{ x.t }}</div>
              <div class="tile__val" :class="x.cor ? 'cor-' + x.cor : ''">{{ x.v }}</div>
              <div class="tile__pe">{{ x.sub }}</div>
            </div>
          </div>
          <div class="motivos">
            <button v-for="(v, k) in carteira.resumo.por_motivo || {}" :key="k" type="button"
                    class="botao botao--pequeno botao--contorno" @click="filtrarMotivo">
              {{ k }}: <strong>{{ v }}</strong>
            </button>
          </div>
        </template>

        <form class="filtros" @submit.prevent="carregarCarteira">
          <label class="campo filtros__busca">
            <span class="campo__rotulo">Buscar na carteira</span>
            <input v-model="busca" class="campo__entrada" type="text" placeholder="placa, contrato, cliente ou CNPJ">
          </label>
          <label class="campo">
            <span class="campo__rotulo">Situação</span>
            <select v-model="situacao" class="campo__entrada" @change="carregarCarteira">
              <option value="">Todas</option>
              <option value="COBRAVEL">Cobrável</option>
              <option value="CALADA">Calada</option>
              <option value="ENCERRADA">Encerrada</option>
            </select>
          </label>
          <button type="submit" class="botao botao--primario"><i class="bi bi-search" aria-hidden="true"></i> Buscar</button>
        </form>

        <p v-if="erroCarteira" class="aviso aviso--erro">{{ erroCarteira }}</p>
        <div v-if="carregandoCarteira" class="vazio">Carregando…</div>
        <template v-else-if="carteira">
          <div v-if="!carteira.resumo || !carteira.resumo.existe" class="vazio">A carteira não foi carregada.</div>
          <div v-else-if="!carteira.linhas.length" class="vazio">Nada com esse filtro.</div>
          <div v-else class="rolo">
            <table class="tabela tabela-carteira">
              <thead>
                <tr><th>Cliente</th><th>Contrato</th><th>Placa</th><th class="num">Vigente</th><th>Desde</th>
                  <th class="num">Parcela</th><th>Situação</th><th>Termo</th></tr>
              </thead>
              <tbody>
                <tr v-for="(l, i) in carteira.linhas" :key="i">
                  <td>{{ l.cliente || '' }}<div class="nota mono">{{ l.cnpj }}</div></td>
                  <td class="mono">{{ l.contrato }}</td>
                  <td>{{ l.placa }}</td>
                  <td class="num">{{ l.valor || '—' }}</td>
                  <td>{{ l.desde || '—' }}</td>
                  <td class="num">{{ l.parcela == null ? '—' : l.parcela }}</td>
                  <td><span class="chip" :class="corDoSelo(l.situacao)">{{ l.situacao }}</span></td>
                  <td>
                    <span v-if="l.sem_termo" class="chip chip--aviso">fora da CTR</span>
                    <span v-else-if="l.reserva" class="chip chip--aviso">{{ l.reserva }}</span>
                    <span v-else class="chip">ativa</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <p v-if="carteira.resumo && carteira.resumo.existe" class="nota">{{ carteira.mostrando }} de {{ carteira.de }} na carteira.</p>
        </template>
      </div>
    </section>

    <section class="cartao bloco">
      <div class="cartao__cabecalho"><span>Movimentos por mês</span></div>
      <div class="cartao__corpo">
        <p v-if="erroMovimento" class="aviso aviso--erro">{{ erroMovimento }}</p>
        <template v-else-if="movimento">
          <div class="legenda">
            <span v-for="a in vistas" :key="a"><i class="marca" :class="'marca--' + daAcao(a).cor"></i>{{ daAcao(a).rotulo }}</span>
            <span v-if="movimento.fora_do_grafico" class="chip chip--aviso">{{ movimento.fora_do_grafico }} sem data de assinatura</span>
          </div>
          <div v-if="!meses.length" class="vazio">Nenhum movimento no período.</div>
          <div v-else class="rolo">
            <table class="tabela tabela-meses">
              <thead>
                <tr><th>Mês</th><th class="coluna-barra">Movimento</th><th class="num">Total</th>
                  <th v-for="a in vistas" :key="a" class="num">{{ daAcao(a).rotulo }}</th></tr>
              </thead>
              <tbody>
                <tr v-for="m in meses" :key="m.mes">
                  <td><b>{{ mesBonito(m.mes) }}</b></td>
                  <td>
                    <div class="barra" :style="{ width: Math.max(2, Math.round(m.total / maior * 100)) + '%' }">
                      <span v-for="a in vistas.filter((x) => m.por[x])" :key="a" class="marca" :class="'marca--' + daAcao(a).cor"
                            :style="{ width: Math.round(m.por[a] / m.total * 100) + '%' }"></span>
                    </div>
                  </td>
                  <td class="num"><b>{{ m.total }}</b></td>
                  <td v-for="a in vistas" :key="a" class="num">{{ m.por[a] || '' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
        <div v-else class="vazio">Carregando…</div>
      </div>
    </section>

    <section class="cartao bloco">
      <div class="cartao__cabecalho"><span>Carteira, por competência</span></div>
      <div class="cartao__corpo">
        <div v-if="movimento && !competencias.length" class="vazio">Nenhum lançamento no período.</div>
        <div v-else-if="competencias.length" class="rolo">
          <table class="tabela tabela-competencias">
            <thead>
              <tr><th>Competência</th><th v-for="a in vistasCarteira" :key="a" class="num">{{ daAcao(a).rotulo }}</th><th class="num">Total</th></tr>
            </thead>
            <tbody>
              <tr v-for="c in competencias" :key="c.mes">
                <td><b>{{ mesBonito(c.mes) }}</b></td>
                <td v-for="a in vistasCarteira" :key="a" class="num">{{ c.por[a] || '' }}</td>
                <td class="num"><b>{{ c.total }}</b></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.tela__cabecalho { display: flex; align-items: center; gap: var(--e-2); margin-bottom: var(--e-5); flex-wrap: wrap; }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.nota { margin: var(--e-2) 0 0; font-size: var(--txt-sm); color: var(--texto-fraco); }
.tela__cabecalho .nota { margin: 0; }
.bloco { margin-bottom: var(--e-4); }
.cartoes { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: var(--e-3); margin-bottom: var(--e-4); }
.duas { display: grid; grid-template-columns: repeat(auto-fit, minmax(330px, 1fr)); gap: var(--e-4); }
.tile { padding: var(--e-4); }
.tile--borda { border: var(--borda-fina) solid var(--borda); border-radius: var(--r-md); }
.tile__rot { font-size: var(--txt-xs); font-weight: var(--peso-forte); color: var(--texto-fraco); text-transform: uppercase; letter-spacing: .04em; }
.tile__val { font-size: var(--txt-2xl); font-weight: var(--peso-forte); margin-top: var(--e-1); font-variant-numeric: tabular-nums; }
.tile__pe { font-size: var(--txt-sm); color: var(--texto-fraco); margin-top: var(--e-1); }
.qtd__tipos { list-style: none; margin: var(--e-2) 0 0; padding: var(--e-2) 0 0; border-top: var(--borda-fina) solid var(--borda); display: flex; flex-direction: column; gap: var(--e-1); font-size: var(--txt-sm); }
.qtd__tipos li { display: flex; justify-content: space-between; gap: var(--e-2); }
.qtd__n { color: var(--texto-fraco); white-space: nowrap; font-variant-numeric: tabular-nums; }
.cor-ok { color: var(--ok); }
.cor-aviso { color: var(--aviso); }
.cor-erro { color: var(--erro); }
.num { text-align: right; font-variant-numeric: tabular-nums; }
.mono { font-family: var(--fonte-mono); }
.de { margin-top: var(--e-2); font-size: var(--txt-xs); color: var(--texto-fraco); font-family: var(--fonte-mono); }
.motivos { display: flex; gap: var(--e-2); flex-wrap: wrap; margin-bottom: var(--e-3); }
.filtros { display: flex; gap: var(--e-3); flex-wrap: wrap; align-items: flex-end; }
.filtros .campo { margin-bottom: 0; }
.filtros__busca { flex: 1; min-width: 240px; }
.rolo { overflow-x: auto; margin-top: var(--e-3); }
.legenda { display: flex; gap: var(--e-4); flex-wrap: wrap; align-items: center; font-size: var(--txt-sm); color: var(--texto-fraco); margin-bottom: var(--e-3); }
.legenda .marca { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: var(--e-1); }
.coluna-barra { width: 46%; }
.barra { height: 18px; border-radius: var(--r-sm); display: flex; overflow: hidden; min-width: 2px; }
.barra .marca { display: block; height: 100%; }
.marca--ok { background: var(--ok); }
.marca--erro { background: var(--erro); }
.marca--aviso { background: var(--aviso); }
</style>
