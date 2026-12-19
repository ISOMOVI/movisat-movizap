<script setup>
/* ============================================================================
   EST_1.2 — Estoque › Compras (15/12/2026, migração 151). Dado do MoviZap.

   🔵 Dele, 15/12: *"para a coluna de comprado e botão final de vincular a
   compra a qual item do inventário, adicionar comprovante e depois entra como
   gasto no financeiro e entra no estoque de compras como registro e por fim
   como saldo"*.

   A compra NASCE no card da aba Compras do Financeiro (desde 18/12, migração 163; antes, painel próprio) (coluna Comprado, "Registrar
   compra"). Aqui ela é o registro: a lista, a ficha e o "Receber", que dá a
   entrada no saldo do item. Abas: Compras · A compra (o padrão do Inventário).
   🚨 Gasto que não saiu aparece como "não lançado", com a frase do Financeiro
   e o botão "Tentar o gasto de novo".
   🚨 A tela mostra o dado e age; não comenta o dado.
   ============================================================================ */
import { computed, onMounted, reactive, ref } from 'vue'

import { api, ErroDeApi, pedirBlob } from '../../api/cliente.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import RegistrarCompra from '../../componentes/RegistrarCompra.vue'
import { paraReais } from '../../util/dinheiro.js'

const BASE = '/api/estoque/compras'
const ABAS = [['lista', 'Compras'], ['compra', 'A compra']]
const SITUACOES = { a_receber: 'A receber', recebida: 'Recebida', sem_item: 'Sem item de estoque', anulada: 'Anulada' }
const CLASSE = { a_receber: 'os__selo--aviso', recebida: 'os__selo--ok', anulada: 'os__selo--erro' }

const aba = ref('lista')
const compras = ref([])
const estados = ref([])
const carregando = ref(true)
const ocupado = ref(false)
const erro = ref('')
const ok = ref('')
const atual = ref(null)
const nova = ref(false)   // 16/12: "Nova compra" direto pelo Estoque, sem card
const f = reactive({ busca: '', situacao: '', anuladas: false })
const acao = reactive({ estado: 'novo', motivo: '', anulando: false })

const din = (c) => 'R$ ' + paraReais(c)
const data = (iso) => (iso ? iso.slice(0, 10).split('-').reverse().join('/') : '')
const quando = (iso) => (iso ? new Date(iso).toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '')
const rotEstado = (e) => (estados.value.find((x) => x.estado === e) || {}).rotulo || e
const textoDoErro = (e, padrao) => (e instanceof ErroDeApi ? e.message : padrao)
const filtradas = computed(() => {
  const q = f.busca.trim().toLowerCase()
  return compras.value.filter((c) => (!f.situacao || c.situacao === f.situacao)
    && (!q || [c.id, c.item_codigo, c.item_nome, c.descricao, c.fornecedor].join(' ').toLowerCase().includes(q)))
})
const total = computed(() => filtradas.value.filter((c) => c.situacao !== 'anulada').reduce((s, c) => s + c.valor_total_centavos, 0))

async function rodar(fn, padrao) {
  ocupado.value = true
  erro.value = ''
  try { await fn() } catch (e) { erro.value = textoDoErro(e, padrao) } finally { ocupado.value = false }
}
async function carregar() {
  try {
    const d = await api.get(BASE + (f.anuladas ? '?incluir_anuladas=true' : ''))
    compras.value = d.compras || []
    estados.value = d.estados || []
    erro.value = ''
  } catch (e) { erro.value = textoDoErro(e, 'Não consegui carregar as compras.') } finally { carregando.value = false }
}
onMounted(carregar)
function ir(a) { aba.value = a; ok.value = '' }
async function aoRegistrar(c) {
  await carregar()
  ok.value = `Compra #${c.id} registrada` + (c.gasto_id ? `; gasto nº ${c.gasto_id} lançado no Financeiro.` : '; o gasto não foi lançado.')
}
function abrir(c) { atual.value = c; Object.assign(acao, { estado: 'novo', motivo: '', anulando: false }); ir('compra') }
async function depois(nova, frase) { atual.value = nova; await carregar(); ok.value = frase }

async function receber() {
  await rodar(async () => {
    const c = await api.post(`${BASE}/${atual.value.id}/receber`, { estado: acao.estado })
    await depois(c, `Compra #${c.id} recebida: ${c.quantidade} em ${rotEstado(c.recebida_estado)}.`)
  }, 'Não consegui receber a compra.')
}
async function tentarGasto() {
  await rodar(async () => {
    const c = await api.post(`${BASE}/${atual.value.id}/gasto`)
    await depois(c, c.gasto_id ? `Gasto nº ${c.gasto_id} lançado no Financeiro.` : '')
  }, 'Não consegui lançar o gasto.')
}
async function anular() {
  await rodar(async () => {
    const c = await api.post(`${BASE}/${atual.value.id}/anular`, { motivo: acao.motivo })
    acao.anulando = false
    await depois(c, `Compra #${c.id} anulada.`)
  }, 'Não consegui anular a compra.')
}
async function baixar() {
  await rodar(async () => {
    const blob = await pedirBlob(`${BASE}/${atual.value.id}/comprovante`)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = atual.value.comprovante_nome
    a.click()
    URL.revokeObjectURL(url)
  }, 'Não consegui baixar o comprovante.')
}
</script>

<template>
  <div class="tela ope">
    <header class="tela__cabecalho">
      <div>
        <h1>Compras</h1>
        <AjudaDaTela>
          As compras registradas pelo card da aba <strong>Compras</strong> do Financeiro, na coluna Comprado, e as lançadas aqui em
          <strong>Nova compra</strong>. Aqui se abre a compra,
          se dá o <strong>Receber</strong> (entrada no saldo do item) e se vê o gasto lançado no Financeiro.
        </AjudaDaTela>
      </div>
      <div class="linha">
        <a class="botao botao--contorno" href="/paineis/compras">Abrir Compras no Financeiro</a>
        <button type="button" class="botao botao--primario" data-e="nova-compra" @click="nova = true">Nova compra</button>
      </div>
    </header>

    <RegistrarCompra v-if="nova" @fechar="nova = false" @registrada="aoRegistrar" />

    <nav class="ope__abas" role="tablist" aria-label="Abas das Compras">
      <button v-for="a in ABAS" :key="a[0]" type="button" role="tab" class="ope__aba" :class="{ 'ope__aba--ativa': aba === a[0] }" :aria-selected="aba === a[0]" @click="ir(a[0])">{{ a[1] }}</button>
    </nav>

    <p v-if="erro" class="aviso aviso--erro os__erro" role="alert">{{ erro }}</p>
    <p v-if="ok" class="os__ok" role="status">{{ ok }}</p>
    <p v-if="carregando" class="apagado">Carregando…</p>

    <!-- LISTA -->
    <section v-else-if="aba === 'lista'">
      <div class="cartao os__bloco">
        <div class="os__filtros">
          <label class="os__campo os__duplo">Buscar<input v-model="f.busca" type="search" name="busca" placeholder="número, item, descrição ou fornecedor"></label>
          <label class="os__campo">Situação<select v-model="f.situacao" name="situacao"><option value="">Todas</option><option v-for="(r, k) in SITUACOES" :key="k" :value="k">{{ r }}</option></select></label>
          <label class="os__marca est-cp__marca"><input v-model="f.anuladas" type="checkbox" name="anuladas" @change="carregar"> Mostrar anuladas</label>
        </div>
      </div>
      <p class="os__fraco pequeno" data-e="conta">{{ filtradas.length }} de {{ compras.length }} compras · total {{ din(total) }}</p>
      <div class="cartao os__rolavel">
        <table class="tabela" data-e="grade">
          <thead><tr><th>Nº</th><th>Data</th><th>Item</th><th>Fornecedor</th><th class="est-cp__num">Qtd.</th><th class="est-cp__num">Valor total</th><th>Gasto</th><th>Situação</th><th></th></tr></thead>
          <tbody>
            <tr v-for="c in filtradas" :key="c.id">
              <td class="os__nq"><strong>{{ c.id }}</strong></td>
              <td class="os__nq">{{ data(c.data) }}</td>
              <td><template v-if="c.item_codigo"><span class="os__mono">{{ c.item_codigo }}</span> · {{ c.item_nome }}</template><template v-else>{{ c.descricao }}</template></td>
              <td>{{ c.fornecedor }}</td>
              <td class="est-cp__num">{{ c.quantidade }}</td>
              <td class="est-cp__num os__nq">{{ din(c.valor_total_centavos) }}</td>
              <td class="os__nq"><template v-if="c.gasto_id">nº {{ c.gasto_id }}</template><span v-else class="os__selo os__selo--erro">não lançado</span></td>
              <td><span class="os__selo" :class="CLASSE[c.situacao]">{{ SITUACOES[c.situacao] }}</span></td>
              <td><button type="button" class="botao botao--contorno botao--pequeno" @click="abrir(c)">Abrir</button></td>
            </tr>
            <tr v-if="!filtradas.length"><td colspan="9" class="os__fraco">Nenhuma compra com estes filtros.</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- A COMPRA -->
    <section v-else>
      <div v-if="!atual" class="cartao os__bloco os__fraco">Abra uma compra pela aba Compras.</div>
      <template v-else>
        <div class="os__topo">
          <div><span class="os__numero">Compra #{{ atual.id }}</span><span class="os__selo" :class="CLASSE[atual.situacao]">{{ SITUACOES[atual.situacao] }}</span></div>
        </div>

        <details class="os__sec" open>
          <summary><span class="os__seta"></span><span class="os__sec-nome">A compra</span><span class="os__sec-valor">{{ atual.descricao }}</span></summary>
          <dl class="os__corpo est-cp__dados">
            <dt>Item</dt><dd><template v-if="atual.item_codigo"><span class="os__mono">{{ atual.item_codigo }}</span> · {{ atual.item_nome }}</template><template v-else>Sem item de estoque</template></dd>
            <dt>Descrição</dt><dd>{{ atual.descricao }}</dd>
            <dt>Quantidade</dt><dd>{{ atual.quantidade }} {{ atual.item_unidade || '' }}</dd>
            <dt>Valor total</dt><dd>{{ din(atual.valor_total_centavos) }}</dd>
            <dt>Fornecedor</dt><dd>{{ atual.fornecedor }}</dd>
            <dt>Data</dt><dd>{{ data(atual.data) }}</dd>
            <dt>Registrada</dt><dd>{{ quando(atual.criado_em) }}{{ atual.criado_por_nome ? ' · ' + atual.criado_por_nome : '' }}</dd>
            <dt>Card</dt><dd><template v-if="atual.card_id">#{{ atual.card_id }}</template><template v-else>—</template></dd>
            <dt>Comprovante</dt><dd>{{ atual.comprovante_nome }} <button type="button" class="botao botao--contorno botao--pequeno" data-e="baixar" :disabled="ocupado" @click="baixar">Baixar</button></dd>
          </dl>
        </details>

        <details class="os__sec os__sec--itens" open>
          <summary><span class="os__seta"></span><span class="os__sec-nome">Financeiro</span><span class="os__sec-valor">{{ atual.gasto_id ? 'gasto nº ' + atual.gasto_id : 'gasto não lançado' }}</span></summary>
          <dl class="os__corpo est-cp__dados">
            <dt>Gasto</dt>
            <dd v-if="atual.gasto_id"><span class="os__selo os__selo--ok">nº {{ atual.gasto_id }}</span></dd>
            <dd v-else><span class="os__selo os__selo--erro">não lançado</span> {{ atual.gasto_erro }}
              <button v-if="atual.situacao !== 'anulada'" type="button" class="botao botao--primario botao--pequeno" data-e="tentar-gasto" :disabled="ocupado" @click="tentarGasto">Tentar o gasto de novo</button></dd>
            <dt>Categoria</dt><dd>{{ atual.categoria }}</dd>
            <dt>Centro de custo</dt><dd>{{ atual.centro_custo }}</dd>
            <dt>Forma de pagamento</dt><dd>{{ atual.forma_pagamento || '—' }}</dd>
          </dl>
        </details>

        <details class="os__sec os__sec--tecnicos" open>
          <summary><span class="os__seta"></span><span class="os__sec-nome">Estoque</span><span class="os__sec-valor">{{ SITUACOES[atual.situacao] }}</span></summary>
          <div class="os__corpo">
            <p v-if="atual.situacao === 'recebida'" class="est-cp__p">Recebida em {{ quando(atual.recebida_em) }}{{ atual.recebida_por_nome ? ' · ' + atual.recebida_por_nome : '' }} · {{ atual.quantidade }} em {{ rotEstado(atual.recebida_estado) }}.</p>
            <p v-else-if="atual.situacao === 'sem_item'" class="est-cp__p">Sem item de estoque.</p>
            <p v-else-if="atual.situacao === 'anulada'" class="est-cp__p">Anulada em {{ quando(atual.anulada_em) }}: {{ atual.anulada_motivo }}</p>
            <div v-else class="os__grupo">
              <label class="os__campo est-cp__estado">Entra no estado<select v-model="acao.estado" name="estado"><option v-for="e in estados" :key="e.estado" :value="e.estado">{{ e.rotulo }}</option></select></label>
              <button type="button" class="botao botao--primario" data-e="receber" :disabled="ocupado" @click="receber">Receber {{ atual.quantidade }} no estoque</button>
            </div>
          </div>
        </details>

        <div class="os__acoes">
          <button type="button" class="botao botao--contorno" @click="ir('lista')">Voltar à lista</button>
          <span class="os__espaco"></span>
          <template v-if="atual.situacao === 'a_receber' || atual.situacao === 'sem_item'">
            <template v-if="acao.anulando">
              <label class="os__campo est-cp__motivo">Motivo<input v-model="acao.motivo" type="text" name="motivo" maxlength="200"></label>
              <button type="button" class="botao botao--primario" data-e="confirmar-anular" :disabled="ocupado || !acao.motivo.trim()" @click="anular">Anular compra</button>
              <button type="button" class="botao botao--fantasma" @click="acao.anulando = false">Cancelar</button>
            </template>
            <button v-else type="button" class="botao botao--contorno" data-e="anular" @click="acao.anulando = true">Anular</button>
          </template>
        </div>
      </template>
    </section>
  </div>
</template>

<style scoped src="../operacional/operacional.css"></style>
<style scoped src="../operacional/os.css"></style>
<style scoped>
.est-cp__num { text-align: right; font-variant-numeric: tabular-nums; }
.est-cp__marca { align-self: center; }
.est-cp__dados { display: grid; grid-template-columns: max-content 1fr; gap: var(--e-2) var(--e-4); margin: 0; }
.est-cp__dados dt { color: var(--texto-fraco); font-size: var(--txt-sm); }
.est-cp__dados dd { margin: 0; overflow-wrap: anywhere; }
.est-cp__p { margin: 0; }
.est-cp__estado { max-width: 240px; }
.est-cp__motivo { flex: 1 1 240px; }
</style>
