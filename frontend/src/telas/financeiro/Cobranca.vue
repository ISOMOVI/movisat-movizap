<script setup>
/* ============================================================================
   COB_1.1 — Cobrança. Migrada do FPSL (`cobranca.html`) em 09/12/2026: mesmas
   rotas (`cobranca/macros`, `car/gerar/em-aberto` e o "Recebido" do
   fechamento), pela passagem `/api/fpsl`.

   🔵 08/12, dele: *"depois dos fechamentos gerados, os nao pagos que abrirão
   cobrança"* -- o que não tem "Recebido" no fechamento gerado aparece aqui, e
   o "Recebido" também se marca daqui (a mesma rota da tela Gerar).
   🚨 `null` vira travessão, NUNCA R$ 0,00: zero afirmaria que ninguém pagou.
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'

import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GavetaFin from './GavetaFin.vue'
import GradeFin from './GradeFin.vue'
import { competenciaAtual, dataBr, isoCurto, porNome, textoDoErro } from './formatos.js'

const competencia = ref(competenciaAtual())
const macros = ref(null)
const erro = ref('')
const emAberto = ref([])
const erroAberto = ref('')
const carregandoAberto = ref(true)
const grade = ref(null)
const aberto = ref(null)
const msgAberto = ref('')
const gravando = ref(false)

async function carregar() {
  if (!competencia.value) return
  erro.value = ''
  try {
    macros.value = await fpsl.get('cobranca/macros?competencia=' + encodeURIComponent(competencia.value))
  } catch (e) {
    erro.value = 'Erro: ' + textoDoErro(e)
  }
}

async function carregarEmAberto() {
  carregandoAberto.value = true
  erroAberto.value = ''
  try {
    const d = await fpsl.get('car/gerar/em-aberto')
    emAberto.value = d.itens || []
  } catch (e) {
    erroAberto.value = 'Não deu para ler: ' + textoDoErro(e)
  } finally {
    carregandoAberto.value = false
  }
}

const contraprova = computed(() => (macros.value && macros.value.contraprova) || {})
const rotina = computed(() => (macros.value && macros.value.rotina) || {})

const COLUNAS = [
  { rotulo: 'Cliente', largura: '34%', forte: true, valor: (x) => String(x.cliente || '').trim() },
  { rotulo: 'CNPJ/CPF', largura: '18%', num: true, valor: (x) => x.cnpj },
  { rotulo: 'Competência', largura: '12%', valor: (x) => dataBr(x.competencia) },
  { rotulo: 'Vencimento', largura: '12%', valor: (x) => dataBr(x.vencimento) },
  { rotulo: 'Total', largura: '14%', num: true, valor: (x) => (x.total ? 'R$ ' + x.total : '') },
]
const FILTROS = [
  { chave: 'comp', rotulo: 'Competência', tipo: 'select',
    opcoes: (ls) => [...new Set(ls.map((x) => x.competencia))].sort().reverse().map((c) => [c, dataBr(c)]),
    testar: (x, v) => x.competencia === v },
  { chave: 'vencido', rotulo: 'Vencimento', tipo: 'select', opcoes: [['sim', 'Vencidos'], ['nao', 'A vencer']],
    testar: (x, v) => { const hoje = new Date().toISOString().slice(0, 10); return (v === 'sim') === ((x.vencimento || '9999') < hoje) } },
]
const ORDENS = [
  { rotulo: 'Vencimento mais antigo', comparar: (a, b) => String(a.vencimento || '').localeCompare(String(b.vencimento || '')) },
  { rotulo: 'Cliente (A→Z)', comparar: (a, b) => porNome(a.cliente, b.cliente) },
]
const textoDe = (x) => [x.cliente, x.cnpj].join(' ')

function abrir(x) { aberto.value = x; msgAberto.value = '' }

async function marcarRecebido() {
  const x = aberto.value
  if (!x) return
  gravando.value = true
  msgAberto.value = ''
  try {
    await fpsl.post('car/gerar/fechamento/' + x.leitura_id + '/recebido', { cnpj: x.cnpj, recebido: true })
    aberto.value = null
    carregarEmAberto()
  } catch (e) {
    msgAberto.value = 'Não marcou: ' + textoDoErro(e)
  } finally {
    gravando.value = false
  }
}

function exportar() { if (grade.value) grade.value.exportar('cobranca_em_aberto') }

onMounted(() => { carregar(); carregarEmAberto() })
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Cobrança</h1>
      <AjudaDaTela>
        O que o contrato diz contra o que o ERP cobrou e o que entrou; os
        fechamentos gerados ainda sem "Recebido"; quem deve e há quanto tempo.
      </AjudaDaTela>
      <span class="cob__espaco"></span>
      <label class="cob__campo">
        Competência
        <input v-model="competencia" type="month" name="competencia" @change="carregar" />
      </label>
      <button type="button" class="botao botao--contorno botao--pequeno" @click="exportar">
        <i class="bi bi-download" aria-hidden="true"></i> Exportar
      </button>
    </header>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <!-- 09/12, dele: "cards no topo com resumo não devem permanecer em nenhuma
         aba - o padrão é o cabeçalho e o grid". Os 4 números do topo saíram. -->
    <h2 class="cob__titulo">Em aberto nos fechamentos</h2>
    <GradeFin
      ref="grade"
      :colunas="COLUNAS"
      :linhas="emAberto"
      :filtros="FILTROS"
      :ordens="ORDENS"
      :texto="textoDe"
      placeholder="Cliente ou CNPJ"
      rotulo-total="em aberto"
      :carregando="carregandoAberto"
      :erro="erroAberto"
      @abrir="abrir"
    />

    <section class="cartao">
      <div class="cartao__corpo">
        <h2 class="cob__titulo">Envelhecimento do atraso</h2>
        <table class="tabela">
          <thead><tr><th>Faixa</th><th class="cob__num">Clientes</th><th class="cob__num">Valor</th></tr></thead>
          <tbody>
            <tr v-for="f in (macros && macros.faixas) || []" :key="f.faixa">
              <td>{{ f.faixa }}</td>
              <td class="cob__num apagado">{{ f.clientes == null ? '—' : f.clientes }}</td>
              <td class="cob__num apagado">{{ f.valor == null ? '—' : f.valor }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <div class="cob__dupla">
      <section class="cartao">
        <div class="cartao__corpo">
          <h2 class="cob__titulo">Quem deve</h2>
          <table v-if="macros && macros.devedores && macros.devedores.length" class="tabela">
            <thead><tr><th>Cliente</th><th class="cob__num">Valor</th><th>Desde</th></tr></thead>
            <tbody>
              <tr v-for="(x, i) in macros.devedores" :key="i">
                <td>{{ x.cliente }}</td><td class="cob__num">{{ x.valor }}</td><td>{{ x.desde }}</td>
              </tr>
            </tbody>
          </table>
          <p v-else class="apagado">Sem registros.</p>
        </div>
      </section>

      <section class="cartao cob__contraprova">
        <div class="cartao__corpo">
          <h2 class="cob__titulo">O contrato cobra, o termo não sustenta</h2>
          <template v-if="contraprova.existe">
            <div class="cob__achados">
              <strong>{{ contraprova.achados }}</strong>
              <span>de {{ contraprova.placas }} placas em {{ contraprova.competencia }}</span>
            </div>
            <table class="tabela">
              <tbody>
                <tr v-for="(v, k) in contraprova.por_situacao || {}" :key="k">
                  <td>{{ k }}</td><td class="cob__num"><strong>{{ v }}</strong></td>
                </tr>
              </tbody>
            </table>
          </template>
          <p v-else class="apagado">Sem carteira nesta competência.</p>
        </div>
      </section>
    </div>

    <section class="cartao">
      <div class="cartao__corpo">
        <h2 class="cob__titulo">Rotina de inadimplência</h2>
        <div class="cob__rotina">
          <label class="cob__liga">
            <input type="checkbox" disabled :checked="!!rotina.ligada" />
            Marcar inadimplente na WESO
          </label>
          <label class="cob__campo">
            Carência, em dias
            <input type="text" disabled :value="rotina.carencia_dias || '—'" />
          </label>
        </div>
        <table class="tabela">
          <tbody>
            <tr>
              <td>Estado</td>
              <td class="cob__num">
                <strong :class="rotina.ligada ? 'cob__ok' : 'cob__erro'">{{ rotina.ligada ? 'ligada' : 'desligada' }}</strong>
              </td>
            </tr>
            <tr><td>Última passada</td><td class="cob__num">{{ isoCurto(rotina.ultima_em) || '—' }}</td></tr>
            <tr><td>Resultado</td><td class="cob__num">{{ rotina.resultado || '—' }}</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <GavetaFin :aberta="!!aberto" :titulo="aberto ? String(aberto.cliente || '').trim() : ''"
               :sub="aberto ? aberto.cnpj : ''" @fechar="aberto = null">
      <template v-if="aberto">
        <section class="cartao">
          <div class="cartao__corpo">
            <dl class="cob__ficha">
              <dt>Competência</dt><dd>{{ dataBr(aberto.competencia) }}</dd>
              <dt>Vencimento</dt><dd>{{ dataBr(aberto.vencimento) || '—' }}</dd>
              <dt>Lançamentos</dt><dd>{{ aberto.lancamentos }}</dd>
              <dt>Total</dt><dd>{{ aberto.total ? 'R$ ' + aberto.total : '—' }}</dd>
            </dl>
            <button type="button" class="botao botao--primario" :disabled="gravando" @click="marcarRecebido">Recebido</button>
            <p v-if="msgAberto" class="aviso aviso--erro">{{ msgAberto }}</p>
          </div>
        </section>
      </template>
    </GavetaFin>
  </div>
</template>

<style scoped>
.tela { display: flex; flex-direction: column; gap: var(--e-4); }
.tela__cabecalho { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.cob__espaco { flex: 1; }
.cob__campo { display: flex; flex-direction: column; gap: var(--e-1); font-size: var(--txt-sm); color: var(--texto-fraco); }
.cob__campo input {
  min-height: var(--altura-toque);
  padding: var(--e-1) var(--e-2);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md);
  background: var(--superficie);
  color: var(--texto);
  font-size: var(--txt-campo);
}
.tela__cabecalho .cob__campo { flex-direction: row; align-items: center; }
.cob__titulo { margin: 0 0 var(--e-3); font-size: var(--txt-lg); }
.cob__num { text-align: right; font-variant-numeric: tabular-nums; }
.cob__dupla { display: grid; grid-template-columns: repeat(auto-fit, minmax(330px, 1fr)); gap: var(--e-4); }
.cob__contraprova { border-color: var(--aviso-borda); }
.cob__achados { display: flex; align-items: baseline; gap: var(--e-2); margin-bottom: var(--e-3); }
.cob__achados strong { font-size: var(--txt-2xl); color: var(--aviso); }
.cob__rotina {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: var(--e-4);
  padding: var(--e-3);
  margin-bottom: var(--e-3);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md);
}
.cob__liga { flex: 1; min-width: 260px; display: flex; align-items: center; gap: var(--e-2); }
.cob__liga input { width: 20px; height: 20px; }
.cob__ok { color: var(--ok); }
.cob__erro { color: var(--erro); }
.cob__ficha { display: grid; grid-template-columns: 140px 1fr; gap: var(--e-2) var(--e-4); margin: 0 0 var(--e-4); }
.cob__ficha dt { color: var(--texto-fraco); }
.cob__ficha dd { margin: 0; }
</style>
