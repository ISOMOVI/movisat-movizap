<script setup>
/* ============================================================================
   FIN_4.1 — Notas fiscais. 29/12/2026. Dado no FPSL INTERNO (banco próprio, só leitura).
   🔵 Dele, 29/12: "ja pode propor a aba notas fiscais ... por enquanto, apenas a aba 'lista' para consulta, no
   padrao das demais"; mockup aprovado ("mockup aprovado - go"). As notas vêm dos XML de NFS-e raspados (prefeitura,
   lote, ABRASF e padrão nacional). Esta tela só consulta: não emite, não altera e não cancela nota.
   Nasce como a Lista de OS: datas em hoje, em branco até o primeiro gesto (Buscar ou um recorte).
   ============================================================================ */
import { reactive, ref } from 'vue'

import { interno } from '../../api/fpslInterno.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'

const txt = (e) => (e && e.message) || String(e)
const hoje = (() => { const d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0') })()
const VAZIO = { de: hoje, ate: hoje, numero: '', doc: '', nome: '', competencia: '', serie: '', situacao: '', servico: '', valor_de: '', valor_ate: '', recorte: '' }
const f = reactive({ ...VAZIO })
const SEM_DADOS = () => ({ contagem: null, total: 0, soma_servico_cent: 0, soma_liquido_cent: 0, itens: [], series: [], situacoes: [] })
const dados = ref(SEM_DADOS())
const erro = ref('')
const buscou = ref(false)
const avancados = ref(false)
const aberta = ref(null)
const RECORTES = [['', 'Todas', 'todas'], ['com_cliente', 'Com cliente', 'com_cliente'], ['sem_cliente', 'Sem cliente', 'sem_cliente'], ['canceladas', 'Canceladas', 'canceladas']]
const COLUNAS = [['numero', 'Nº'], ['emissao', 'Emissão'], ['competencia', 'Competência'], ['tomador', 'Tomador'], ['doc', 'CNPJ / CPF'], ['servico', 'Serviço'], ['valor', 'Valor do serviço'], ['liquido', 'Valor líquido'], ['situacao', 'Situação']]
const visiveis = ref(COLUNAS.map((c) => c[0]))
const colunasAberto = ref(false)
const ve = (c) => visiveis.value.includes(c)
function alternarColuna(c) { visiveis.value = COLUNAS.map((x) => x[0]).filter((x) => (x === c ? !ve(c) : ve(x))) }

const dinheiro = (cent) => (cent == null ? '—' : (cent / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }))
const dia = (t) => (t ? t.slice(8, 10) + '/' + t.slice(5, 7) + '/' + t.slice(0, 4) : '—')
const diaHora = (t) => (t ? dia(t) + (t.length > 10 ? ' ' + t.slice(11, 16) : '') : '—')
const mes = (t) => (t ? t.slice(5, 7) + '/' + t.slice(0, 4) : '—')
const documento = (d) => {
  d = String(d || '')
  if (d.length === 14) return d.replace(/(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})/, '$1.$2.$3/$4-$5')
  if (d.length === 11) return d.replace(/(\d{3})(\d{3})(\d{3})(\d{2})/, '$1.$2.$3-$4')
  return d || '—'
}

async function buscar() {
  erro.value = ''; buscou.value = true
  try {
    const p = new URLSearchParams()
    for (const [k, v] of Object.entries(f)) if (String(v).trim()) p.set(k, String(v).trim())
    dados.value = await interno.get('notas/lista' + (p.toString() ? '?' + p.toString() : ''))
  } catch (e) { erro.value = txt(e) }
}
function escolherRecorte(r) { f.recorte = r; buscar() }
function limpar() { Object.assign(f, VAZIO); buscou.value = false; aberta.value = null; dados.value = { ...SEM_DADOS(), series: dados.value.series, situacoes: dados.value.situacoes }; erro.value = '' }
async function abrir(n) { erro.value = ''; try { aberta.value = await interno.get('notas/' + encodeURIComponent(n.chave)) } catch (e) { erro.value = txt(e) } }
async function baixarXml(n) {
  erro.value = ''
  try {
    const a = document.createElement('a')
    a.href = URL.createObjectURL(await interno.blob('notas/' + encodeURIComponent(n.chave) + '/xml')); a.download = 'NFSe-' + n.chave + '.xml'; a.click()
  } catch (e) { erro.value = txt(e) }
}
function exportar() {
  const cel = (v) => '"' + String(v == null ? '' : v).replace(/"/g, '""') + '"'
  const linhas = [COLUNAS.map((c) => cel(c[1])).join(';')]
  for (const n of dados.value.itens) linhas.push([n.numero, diaHora(n.emitida_em), mes(n.competencia), n.tomador, documento(n.tomador_doc), n.servico, dinheiro(n.valor_servico_cent), dinheiro(n.valor_liquido_cent), n.situacao].map(cel).join(';'))
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([String.fromCharCode(0xFEFF) + linhas.join('\n')], { type: 'text/csv;charset=utf-8' })); a.download = 'notas_fiscais.csv'; a.click()
}
</script>

<template>
  <div class="tela ope">
    <header class="tela__cabecalho">
      <div>
        <h1>Notas fiscais</h1>
        <AjudaDaTela>
          As <strong>notas fiscais de serviço</strong> emitidas, para consulta: busca por emissão, número, tomador e valor,
          com a soma do que foi encontrado. O <strong>XML</strong> de cada nota pode ser baixado.
        </AjudaDaTela>
      </div>
    </header>

    <nav class="ope__abas" role="tablist" aria-label="Abas de Notas fiscais">
      <span class="ope__aba ope__aba--ativa" role="tab" aria-selected="true">Lista</span>
    </nav>

    <p v-if="erro" class="aviso aviso--erro os__erro" role="alert">{{ erro }}</p>

    <section>
      <form class="cartao os__bloco" @submit.prevent="buscar">
        <div class="os__filtros">
          <label class="os__campo">Emissão — de<input v-model="f.de" type="date"></label>
          <label class="os__campo">Emissão — até<input v-model="f.ate" type="date"></label>
          <label class="os__campo">Nº da nota<input v-model="f.numero" type="text" inputmode="numeric"></label>
          <label class="os__campo">CNPJ / CPF<input v-model="f.doc" type="text"></label>
          <label class="os__campo os__duplo">Nome / Razão social<input v-model="f.nome" type="text" placeholder="tomador"></label>
        </div>

        <div v-if="avancados" class="os__avancados">
          <strong>Filtros avançados</strong>
          <div class="os__filtros">
            <label class="os__campo">Competência<input v-model="f.competencia" type="month"></label>
            <label class="os__campo">Série<select v-model="f.serie"><option value="">Todas</option><option v-for="s in dados.series" :key="s" :value="s">{{ s }}</option></select></label>
            <label class="os__campo">Situação<select v-model="f.situacao"><option value="">Todas</option><option v-for="s in dados.situacoes" :key="s" :value="s">{{ s }}</option></select></label>
            <label class="os__campo os__duplo">Descrição do serviço<input v-model="f.servico" type="text"></label>
            <label class="os__campo">Valor — de<input v-model="f.valor_de" type="text" inputmode="decimal"></label>
            <label class="os__campo">Valor — até<input v-model="f.valor_ate" type="text" inputmode="decimal"></label>
          </div>
        </div>

        <div class="os__barra">
          <div class="os__seg" role="group" aria-label="Recorte">
            <button v-for="r in RECORTES" :key="r[0]" type="button" :aria-pressed="f.recorte === r[0]" @click="escolherRecorte(r[0])">{{ r[1] }}<template v-if="buscou && dados.contagem"> · {{ dados.contagem[r[2]] }}</template></button>
          </div>
          <div class="os__grupo">
            <button type="button" class="botao botao--contorno botao--pequeno" @click="avancados = !avancados">{{ avancados ? 'Fechar filtros avançados' : 'Filtros avançados' }}</button>
            <button type="button" class="botao botao--contorno botao--pequeno" @click="limpar">Limpar</button>
            <div class="os__colunas">
              <button type="button" class="botao botao--contorno botao--pequeno" :aria-expanded="colunasAberto" @click="colunasAberto = !colunasAberto">Colunas</button>
              <div v-if="colunasAberto" class="os__colunas-lista">
                <label v-for="c in COLUNAS" :key="c[0]" class="os__marca"><input type="checkbox" :checked="ve(c[0])" @change="alternarColuna(c[0])"> {{ c[1] }}</label>
              </div>
            </div>
            <button type="button" class="botao botao--contorno botao--pequeno" @click="exportar">Exportar</button>
            <button type="submit" class="botao botao--primario botao--pequeno">Buscar</button>
          </div>
        </div>
      </form>

      <template v-if="buscou">
        <div class="cartao os__bloco os__rolavel">
          <table class="tabela">
            <thead><tr><template v-for="c in COLUNAS" :key="c[0]"><th v-if="ve(c[0])" :class="{ 'os__centro': c[0] === 'valor' || c[0] === 'liquido' }">{{ c[1] }}</th></template><th></th></tr></thead>
            <tbody>
              <tr v-for="n in dados.itens" :key="n.chave">
                <td v-if="ve('numero')"><strong>{{ n.numero }}</strong></td>
                <td v-if="ve('emissao')">{{ diaHora(n.emitida_em) }}</td>
                <td v-if="ve('competencia')">{{ mes(n.competencia) }}</td>
                <td v-if="ve('tomador')">{{ n.tomador || '—' }} <span v-if="n.tomador_doc && !n.cliente" class="os__selo os__selo--aviso">sem cliente</span></td>
                <td v-if="ve('doc')">{{ documento(n.tomador_doc) }}</td>
                <td v-if="ve('servico')">{{ n.servico || '—' }}</td>
                <td v-if="ve('valor')" class="os__mono">{{ dinheiro(n.valor_servico_cent) }}</td>
                <td v-if="ve('liquido')" class="os__mono">{{ dinheiro(n.valor_liquido_cent) }}</td>
                <td v-if="ve('situacao')"><span v-if="n.situacao" class="os__selo" :class="n.situacao === 'Cancelada' ? 'os__selo--erro' : (n.situacao === 'Autorizada' ? 'os__selo--ok' : '')">{{ n.situacao }}</span><template v-else>—</template></td>
                <td><button type="button" class="botao botao--contorno botao--pequeno" @click="abrir(n)">Abrir</button></td>
              </tr>
              <tr v-if="!dados.itens.length"><td :colspan="visiveis.length + 1" class="apagado">Nenhuma nota com estes filtros.</td></tr>
            </tbody>
          </table>
        </div>
        <p class="os__fraco pequeno">{{ dados.itens.length }} de {{ dados.total }} notas · serviço {{ dinheiro(dados.soma_servico_cent) }} · líquido {{ dinheiro(dados.soma_liquido_cent) }}</p>

        <div v-if="aberta" class="cartao ope__bloco">
          <div class="ope__ficha-topo">
            <h2>Nota fiscal nº {{ aberta.numero }}<template v-if="aberta.situacao"> · {{ aberta.situacao }}</template></h2>
            <div class="linha">
              <button type="button" class="botao botao--contorno botao--pequeno" @click="baixarXml(aberta)">XML</button>
              <button type="button" class="botao botao--contorno botao--pequeno" @click="aberta = null">Fechar</button>
            </div>
          </div>
          <dl class="ope__dados">
            <dt>Emissão</dt><dd>{{ diaHora(aberta.emitida_em) }}</dd>
            <dt>Competência</dt><dd>{{ mes(aberta.competencia) }}</dd>
            <dt>Série</dt><dd>{{ aberta.serie || '—' }}</dd>
            <dt>Prestador</dt><dd>{{ documento(aberta.emitente_doc) }}</dd>
            <dt>Tomador</dt><dd>{{ aberta.tomador || '—' }} · {{ documento(aberta.tomador_doc) }}</dd>
            <dt>Cliente no cadastro</dt><dd>{{ aberta.cliente ? 'sim' : 'não' }}</dd>
            <dt>Contrato</dt><dd>{{ aberta.contrato || '—' }}</dd>
            <dt>Serviço</dt><dd>{{ aberta.servico || '—' }}</dd>
            <dt>Código do serviço</dt><dd>{{ aberta.codigo_servico || '—' }}</dd>
            <dt>Valor do serviço</dt><dd>{{ dinheiro(aberta.valor_servico_cent) }}</dd>
            <dt>Valor líquido</dt><dd>{{ dinheiro(aberta.valor_liquido_cent) }}</dd>
            <dt>ISS</dt><dd>{{ dinheiro(aberta.iss_cent) }}<template v-if="aberta.iss_retido"> · retido</template></dd>
            <dt>Chave</dt><dd class="os__mono">{{ aberta.chave }}</dd>
          </dl>
        </div>
      </template>
    </section>
  </div>
</template>

<style scoped src="../operacional/operacional.css"></style>
<style scoped src="../operacional/os.css"></style>
