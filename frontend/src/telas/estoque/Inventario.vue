<script setup>
/* ============================================================================
   EST_1.3 — Estoque › Inventário (15/12/2026, migração 150). Dado do MoviZap.

   🔵 Dele, 15/12: *"o catálogo deve ser movido para esse grupo do estoque e
   certificar que todo produto ou serviço mapeado tenha um código, cadastre os
   itens no inventário e use o mesmo código"* · *"todos eles podem nascer com a
   quantidade 1 para termos validação na tela"* · *"se usar a mesma lógica das
   telas de OS com abas por interação, pode ser um bom caminho"*. Mockup
   aprovado no mesmo dia (`estoque_inventario.html`).

   Abas: Itens · O item · Contagem · Movimentos · Cadastros.
   · O item do estoque É o produto do catálogo: o código (P-001) é o mesmo.
   · Item novo nasce aqui com saldo 1 em "Novo", provisório até a 1ª contagem.
   🚨 A tela mostra o dado e age; não comenta o dado.
   ============================================================================ */
import { computed, onMounted, reactive, ref } from 'vue'

import { api, ErroDeApi } from '../../api/cliente.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'

const BASE = '/api/estoque/inventario'
const ABAS = [['itens', 'Itens'], ['item', 'O item'], ['contagem', 'Contagem'], ['movs', 'Movimentos'], ['cad', 'Cadastros']]
const CADS = [['tipos', 'Tipos'], ['grupos', 'Grupos'], ['subgrupos', 'Subgrupos'], ['estados', 'Estados']]
const ORIGENS = { nascimento: 'Carga inicial', contagem: 'Contagem', compra: 'Compra' }

const aba = ref('itens')
const d = ref({ itens: [], tipos: [], grupos: [], subgrupos: [], estados: [] })
const carregando = ref(true)
const erro = ref('')
const ok = ref('')
const ocupado = ref(false)

const nf = (n) => Number(n || 0).toLocaleString('pt-BR')
const rotEstado = (e) => (d.value.estados.find((x) => x.estado === e) || {}).rotulo || e
const rotControle = (c) => (c === 'serie' ? 'Por série' : 'Por quantidade')
const quando = (iso) => (iso ? new Date(iso).toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '')
const textoDoErro = (e, padrao) => (e instanceof ErroDeApi ? e.message : padrao)
const classePonto = (p) => (/repetido|classifica|identificar/.test(p) ? 'os__selo--aviso' : /sugerido/.test(p) ? 'os__selo--azul' : '')
function noHarmonit(i) {
  if (i.ref_total == null) return ''
  return i.tipo === 'Chip' ? `${nf(i.ref_total)} chips · ${nf(i.ref_fora)} sem rastreador` : `${nf(i.ref_total)} aparelhos · ${nf(i.ref_fora)} fora de veículo`
}

async function rodar(fn, padrao) {
  ocupado.value = true
  erro.value = ''
  try { await fn() } catch (e) { erro.value = textoDoErro(e, padrao) } finally { ocupado.value = false }
}
async function carregar() {
  try { d.value = await api.get(BASE); erro.value = '' } catch (e) { erro.value = textoDoErro(e, 'Não consegui carregar o inventário.') } finally { carregando.value = false }
}
onMounted(carregar)
function ir(a) { aba.value = a; ok.value = ''; if (a === 'movs') buscarMovs() }

/* ── Itens ─────────────────────────────────────────────────────────────── */
const f = reactive({ tipo: '', grupo: '', sub: '', controle: '', ponto: '', busca: '', visao: 'grupo' })
const tiposComItens = computed(() => d.value.tipos.filter((t) => d.value.itens.some((i) => i.tipo_id === t.id)))
const gruposDoFiltro = computed(() => d.value.grupos.filter((g) => !f.tipo || g.tipo_id === f.tipo))
const subsDoFiltro = computed(() => d.value.subgrupos.filter((s) => (!f.tipo || s.tipo_id === f.tipo) && (!f.grupo || s.grupo_id === f.grupo)))
const pontos = computed(() => {
  const conta = {}
  d.value.itens.forEach((i) => (i.revisar || []).forEach((p) => { conta[p] = (conta[p] || 0) + 1 }))
  return Object.keys(conta).sort().map((p) => [p, conta[p]])
})
function escolherTipo(id) { f.tipo = id; f.grupo = ''; f.sub = '' }
const filtrados = computed(() => {
  const q = f.busca.trim().toLowerCase()
  return d.value.itens.filter((i) => (!f.tipo || i.tipo_id === f.tipo) && (!f.grupo || i.grupo_id === f.grupo) && (!f.sub || i.subgrupo_id === f.sub)
    && (!f.controle || i.controle === f.controle)
    && (!f.ponto || (f.ponto === '*' ? (i.revisar || []).length : (i.revisar || []).includes(f.ponto)))
    && (!q || (i.nome + ' ' + i.codigo).toLowerCase().includes(q)))
})
const linhas = computed(() => {
  const saida = []
  let chave = null
  filtrados.value.forEach((i) => {
    if (f.visao === 'grupo' && i.grupo_id !== chave) {
      chave = i.grupo_id
      const doGrupo = filtrados.value.filter((x) => x.grupo_id === i.grupo_id)
      saida.push({ grupo: true, chave: 'g' + i.grupo_id, rotulo: `${i.tipo} › ${i.grupo}`, n: doGrupo.length, saldo: doGrupo.reduce((s, x) => s + x.saldo, 0) })
    }
    saida.push({ grupo: false, chave: 'i' + i.id, i })
  })
  return saida
})
const saldoFiltrado = computed(() => filtrados.value.reduce((s, x) => s + x.saldo, 0))

/* ── O item ────────────────────────────────────────────────────────────── */
const atual = ref(null)             // o item aberto (com movimentos), ou { novo: true }
const fi = reactive({ nome: '', unidade: 'un', tipo_id: '', grupo_id: '', subgrupo_id: '', controle: 'quantidade', minimo: 0 })
const aberta = reactive({ ident: true, classe: true, saldo: true, series: false, vinc: true, movs: false })
const gruposDaFicha = computed(() => d.value.grupos.filter((g) => g.tipo_id === fi.tipo_id && (g.ativo || g.id === fi.grupo_id)))
const subsDaFicha = computed(() => d.value.subgrupos.filter((s) => s.grupo_id === fi.grupo_id && (s.ativo || s.id === fi.subgrupo_id)))
function preencher(i) {
  Object.assign(fi, { nome: i.nome || '', unidade: i.unidade || 'un', tipo_id: i.tipo_id || '', grupo_id: i.grupo_id || '', subgrupo_id: i.subgrupo_id || '', controle: i.controle || 'quantidade', minimo: i.minimo || 0 })
}
async function abrirItem(id) {
  await rodar(async () => { atual.value = await api.get(`${BASE}/item/${id}`); preencher(atual.value); ir('item') }, 'Não consegui abrir o item.')
}
function novoItem() { atual.value = { novo: true, revisar: [], saldos: {}, movimentos: [] }; preencher({}); ir('item') }
function aoMudarTipo() { fi.grupo_id = ''; fi.subgrupo_id = ''; fi.controle = (d.value.tipos.find((t) => t.id === fi.tipo_id) || {}).controle || 'quantidade' }
function aoMudarGrupo() { fi.subgrupo_id = '' }
const faltaNaFicha = computed(() => (!fi.nome.trim() ? 'Escreva o nome.' : !fi.subgrupo_id ? 'Escolha tipo, grupo e subgrupo.' : ''))
async function salvarItem() {
  const corpo = { nome: fi.nome, unidade: fi.unidade, subgrupo_id: fi.subgrupo_id, controle: fi.controle, minimo: Number(fi.minimo) || 0 }
  await rodar(async () => {
    const novo = atual.value.novo
    atual.value = novo ? await api.post(`${BASE}/item`, corpo) : await api.put(`${BASE}/item/${atual.value.id}`, corpo)
    preencher(atual.value)
    await carregar()
    ok.value = novo ? `Item criado com o código ${atual.value.codigo} e saldo 1.` : 'Salvo.'
  }, 'Não consegui salvar o item.')
}
async function alternarAtivo() {
  await rodar(async () => { atual.value = await api.put(`${BASE}/item/${atual.value.id}`, { ativo: !atual.value.ativo }); await carregar() }, 'Não consegui mudar a situação.')
}
async function conferido(ponto) {
  await rodar(async () => { atual.value = await api.post(`${BASE}/item/${atual.value.id}/resolver`, { ponto }); await carregar() }, 'Não consegui gravar.')
}
function todas(v) { Object.keys(aberta).forEach((k) => { aberta[k] = v }) }

/* ── Contagem ──────────────────────────────────────────────────────────── */
const ct = reactive({ passo: 1, estado: 'novo', motivo: '', tipo: '', grupo: '', um: null, contado: {} })
function zerarCt() { Object.assign(ct, { passo: 1, estado: 'novo', motivo: '', tipo: '', grupo: '', um: null, contado: {} }) }
function novaContagem() { zerarCt(); ir('contagem') }
function contarEste() { const id = atual.value.id; zerarCt(); ct.um = id; ir('contagem') }
const listaCt = computed(() => (ct.um ? d.value.itens.filter((i) => i.id === ct.um)
  : d.value.itens.filter((i) => i.ativo && (!ct.tipo || i.tipo_id === ct.tipo) && (!ct.grupo || i.grupo_id === ct.grupo))))
const preenchido = (i) => /^\d+$/.test(String(ct.contado[i.id] ?? ''))
const atualDe = (i) => i.saldos[ct.estado] || 0
const diferenca = (i) => (preenchido(i) ? Number(ct.contado[i.id]) - atualDe(i) : null)
const comDiferenca = computed(() => listaCt.value.filter((i) => preenchido(i) && diferenca(i) !== 0))
const faltaCt = computed(() => {
  if (ct.passo === 1) return ct.motivo.trim() ? '' : 'Escreva o motivo da contagem.'
  if (ct.passo === 2) return listaCt.value.length ? '' : 'Escolha o que entra na contagem.'
  if (ct.passo === 3) return listaCt.value.every(preenchido) ? '' : 'Preencha o contado de todos os itens.'
  return ''
})
const resumoCt = computed(() => [
  `${(d.value.estados.find((e) => e.estado === ct.estado) || {}).local || ''} · ${rotEstado(ct.estado)}${ct.motivo ? ' · ' + ct.motivo : ''}`,
  ct.um ? (listaCt.value[0] || {}).nome || '' : `${(d.value.tipos.find((t) => t.id === ct.tipo) || {}).nome || 'Todos os tipos'}${ct.grupo ? ' › ' + (d.value.grupos.find((g) => g.id === ct.grupo) || {}).nome : ''} · ${listaCt.value.length} itens`,
  `${listaCt.value.filter(preenchido).length} de ${listaCt.value.length} contados`, ''])
const classeEtapa = (n) => ({ 'op__secao--aberta': n === ct.passo, 'op__secao--pronta': n < ct.passo, 'op__secao--trancada': n > ct.passo })
function repetirSaldo() { listaCt.value.forEach((i) => { ct.contado[i.id] = atualDe(i) }) }
async function gravarContagem() {
  const corpo = { estado: ct.estado, motivo: ct.motivo, itens: listaCt.value.map((i) => ({ item_id: i.id, contado: Number(ct.contado[i.id]) })) }
  await rodar(async () => {
    const r = await api.post(`${BASE}/contagem`, corpo)
    await carregar()
    zerarCt()
    ok.value = `Contagem gravada: ${r.itens} ${r.itens === 1 ? 'item' : 'itens'}, ${r.ajustes} com ajuste.`
  }, 'Não consegui gravar a contagem.')
}

/* ── Movimentos ────────────────────────────────────────────────────────── */
const movs = ref([])
const fm = reactive({ busca: '', origem: '' })
async function buscarMovs() {
  const q = new URLSearchParams()
  if (fm.busca.trim()) q.set('busca', fm.busca.trim())
  if (fm.origem) q.set('origem', fm.origem)
  await rodar(async () => { movs.value = (await api.get(`${BASE}/movimentos${q.toString() ? '?' + q : ''}`)).movimentos || [] }, 'Não consegui carregar os movimentos.')
}

/* ── Cadastros ─────────────────────────────────────────────────────────── */
const cad = reactive({ aba: 'tipos', tipo: '', grupo: '', nome: '', controle: 'quantidade' })
const renomeando = ref(null)        // { qual, id, nome }
const gruposDoCad = computed(() => d.value.grupos.filter((g) => !cad.tipo || g.tipo_id === cad.tipo))
const subsDoCad = computed(() => d.value.subgrupos.filter((s) => (!cad.tipo || s.tipo_id === cad.tipo) && (!cad.grupo || s.grupo_id === cad.grupo)))
const podeIncluir = computed(() => cad.nome.trim() && (cad.aba === 'tipos' || (cad.aba === 'grupos' && cad.tipo) || (cad.aba === 'subgrupos' && cad.grupo)))
function abrirCadastros(qual) { cad.aba = qual; ir('cad') }
async function incluir() {
  const corpo = { nome: cad.nome }
  if (cad.aba === 'tipos') corpo.controle = cad.controle
  if (cad.aba === 'grupos') corpo.tipo_id = cad.tipo
  if (cad.aba === 'subgrupos') corpo.grupo_id = cad.grupo
  await rodar(async () => { await api.post(`${BASE}/cadastro/${cad.aba}`, corpo); cad.nome = ''; await carregar() }, 'Não consegui incluir.')
}
async function alternarCad(qual, x) {
  await rodar(async () => { await api.put(`${BASE}/cadastro/${qual}/${x.id}`, { ativo: !x.ativo }); await carregar() }, 'Não consegui mudar a situação.')
}
async function salvarNome() {
  const r = renomeando.value
  await rodar(async () => { await api.put(`${BASE}/cadastro/${r.qual}/${r.id}`, { nome: r.nome }); renomeando.value = null; await carregar() }, 'Não consegui renomear.')
}
</script>

<template>
  <div class="tela ope est-inv">
    <header class="tela__cabecalho">
      <div>
        <h1>Inventário</h1>
        <AjudaDaTela>
          Os itens do estoque, com o mesmo código do Catálogo: a lista de <strong>Itens</strong>, a ficha de <strong>O item</strong>,
          a <strong>Contagem</strong> em quatro etapas, os <strong>Movimentos</strong> e os <strong>Cadastros</strong> de tipos, grupos e subgrupos.
        </AjudaDaTela>
      </div>
      <div class="linha">
        <button type="button" class="botao botao--contorno" data-e="contar" @click="novaContagem">Nova contagem</button>
        <button type="button" class="botao botao--primario" data-e="novo" @click="novoItem"><i class="bi bi-plus-lg" aria-hidden="true"></i> Novo item</button>
      </div>
    </header>

    <nav class="ope__abas" role="tablist" aria-label="Abas do Inventário">
      <button v-for="a in ABAS" :key="a[0]" type="button" role="tab" class="ope__aba" :class="{ 'ope__aba--ativa': aba === a[0] }" :aria-selected="aba === a[0]" @click="ir(a[0])">{{ a[1] }}</button>
    </nav>

    <p v-if="erro" class="aviso aviso--erro os__erro" role="alert">{{ erro }}</p>
    <p v-if="ok" class="os__ok" role="status">{{ ok }}</p>
    <p v-if="carregando" class="apagado">Carregando…</p>

    <!-- ITENS -->
    <section v-else-if="aba === 'itens'">
      <div class="cartao os__bloco">
        <div class="os__seg" role="group" aria-label="Tipo">
          <button type="button" :aria-pressed="f.tipo === ''" @click="escolherTipo('')">Todos · {{ d.itens.length }}</button>
          <button v-for="t in tiposComItens" :key="t.id" type="button" :aria-pressed="f.tipo === t.id" @click="escolherTipo(t.id)">{{ t.nome }} · {{ t.itens }}</button>
        </div>
        <div class="os__filtros est-inv__filtros">
          <label class="os__campo os__duplo">Buscar<input v-model="f.busca" type="search" name="busca" placeholder="nome ou código"></label>
          <label class="os__campo">Grupo<select v-model="f.grupo" name="grupo" @change="f.sub = ''"><option value="">Todos</option><option v-for="g in gruposDoFiltro" :key="g.id" :value="g.id">{{ g.nome }}</option></select></label>
          <label class="os__campo">Subgrupo<select v-model="f.sub" name="subgrupo"><option value="">Todos</option><option v-for="s in subsDoFiltro" :key="s.id" :value="s.id">{{ s.nome }}</option></select></label>
          <label class="os__campo">Controle<select v-model="f.controle" name="controle"><option value="">Todos</option><option value="serie">Por série</option><option value="quantidade">Por quantidade</option></select></label>
          <label class="os__campo">A revisar<select v-model="f.ponto" name="ponto"><option value="">Todos os itens</option><option value="*">Qualquer ponto a revisar</option><option v-for="p in pontos" :key="p[0]" :value="p[0]">{{ p[0] }} · {{ p[1] }}</option></select></label>
        </div>
      </div>
      <div class="os__barra est-inv__barra">
        <span class="os__fraco pequeno" data-e="conta">{{ filtrados.length }} de {{ d.itens.length }} itens · saldo {{ nf(saldoFiltrado) }}</span>
        <div class="os__seg" role="group" aria-label="Visão">
          <button type="button" :aria-pressed="f.visao === 'grupo'" @click="f.visao = 'grupo'">Por grupo</button>
          <button type="button" :aria-pressed="f.visao === 'lista'" @click="f.visao = 'lista'">Lista</button>
        </div>
      </div>
      <div class="cartao os__rolavel">
        <table class="tabela est-inv__tabela" data-e="grade">
          <thead><tr><th>Código</th><th>Item</th><th>Grupo › Subgrupo</th><th>Controle</th><th class="est-inv__num">Saldo</th><th>No Harmonit</th><th>A revisar</th><th></th></tr></thead>
          <tbody>
            <template v-for="l in linhas" :key="l.chave">
              <tr v-if="l.grupo" class="os__grupo-linha"><td colspan="4">{{ l.rotulo }} · {{ l.n }} {{ l.n === 1 ? 'item' : 'itens' }}</td><td class="est-inv__num">{{ nf(l.saldo) }}</td><td colspan="3"></td></tr>
              <tr v-else>
                <td class="os__mono os__nq">{{ l.i.codigo }}</td>
                <td>{{ l.i.nome }} <span v-if="!l.i.ativo" class="os__selo">inativo</span></td>
                <td>{{ l.i.grupo }} › {{ l.i.subgrupo }}</td>
                <td class="os__nq">{{ rotControle(l.i.controle) }}</td>
                <td class="est-inv__num os__nq">{{ nf(l.i.saldo) }} <span v-if="l.i.provisorio" class="os__selo">provisório</span></td>
                <td class="pequeno">{{ noHarmonit(l.i) || '—' }}</td>
                <td><span v-for="p in l.i.revisar" :key="p" class="os__selo est-inv__ponto" :class="classePonto(p)">{{ p }}</span></td>
                <td><button type="button" class="botao botao--contorno botao--pequeno" @click="abrirItem(l.i.id)">Abrir</button></td>
              </tr>
            </template>
            <tr v-if="!filtrados.length"><td colspan="8" class="os__fraco">Nenhum item com estes filtros.</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- O ITEM -->
    <section v-else-if="aba === 'item'">
      <div v-if="!atual" class="cartao os__bloco os__fraco">Abra um item pela aba Itens, ou use “Novo item”.</div>
      <template v-else>
        <div class="os__topo">
          <div><span class="os__numero">{{ atual.novo ? 'Novo item' : atual.nome }}</span><span v-if="!atual.novo" class="os__mono os__fraco">{{ atual.codigo }}</span>
            <span v-if="!atual.novo && !atual.ativo" class="os__selo">inativo</span></div>
          <div class="os__grupo">
            <button type="button" class="botao botao--contorno botao--pequeno" @click="todas(false)">Recolher tudo</button>
            <button type="button" class="botao botao--contorno botao--pequeno" @click="todas(true)">Expandir tudo</button>
          </div>
        </div>

        <details class="os__sec" :open="aberta.ident" @toggle="aberta.ident = $event.target.open">
          <summary><span class="os__seta"></span><span class="os__sec-nome">Identificação</span><span class="os__sec-valor">{{ fi.nome }}{{ atual.codigo ? ' · ' + atual.codigo : '' }}</span></summary>
          <div class="os__corpo os__grade">
            <label class="os__campo os__campo--dois">Nome<input v-model="fi.nome" type="text" name="nome" maxlength="160"></label>
            <label class="os__campo">Código<input type="text" name="codigo" :value="atual.codigo || ''" placeholder="gerado ao criar" readonly></label>
            <label class="os__campo">Unidade<input v-model="fi.unidade" type="text" name="unidade" maxlength="12"></label>
            <label class="os__campo">Controle<select v-model="fi.controle" name="controle"><option value="serie">Por série</option><option value="quantidade">Por quantidade</option></select></label>
            <label class="os__campo">Estoque mínimo<input v-model="fi.minimo" type="number" name="minimo" min="0"></label>
          </div>
        </details>

        <details class="os__sec os__sec--veiculo" :open="aberta.classe" @toggle="aberta.classe = $event.target.open">
          <summary><span class="os__seta"></span><span class="os__sec-nome">Classificação</span><span class="os__sec-valor">{{ atual.tipo }} › {{ atual.grupo }} › {{ atual.subgrupo }}</span></summary>
          <div class="os__corpo">
            <div class="os__grade">
              <label class="os__campo">Tipo<select v-model="fi.tipo_id" name="tipo" @change="aoMudarTipo"><option value="" disabled>escolha</option><option v-for="t in d.tipos.filter((x) => x.ativo || x.id === fi.tipo_id)" :key="t.id" :value="t.id">{{ t.nome }}</option></select></label>
              <label class="os__campo">Grupo<select v-model="fi.grupo_id" name="grupo" @change="aoMudarGrupo"><option value="" disabled>escolha</option><option v-for="g in gruposDaFicha" :key="g.id" :value="g.id">{{ g.nome }}</option></select></label>
              <label class="os__campo">Subgrupo<select v-model="fi.subgrupo_id" name="subgrupo"><option value="" disabled>escolha</option><option v-for="s in subsDaFicha" :key="s.id" :value="s.id">{{ s.nome }}</option></select></label>
            </div>
            <p class="os__nota"><button type="button" class="botao botao--contorno botao--pequeno" @click="abrirCadastros('grupos')">Abrir Cadastros de grupos e subgrupos</button></p>
          </div>
        </details>

        <template v-if="!atual.novo">
          <details class="os__sec os__sec--tecnicos" :open="aberta.saldo" @toggle="aberta.saldo = $event.target.open">
            <summary><span class="os__seta"></span><span class="os__sec-nome">Saldo</span><span class="os__sec-valor">{{ nf(atual.saldo) }} {{ atual.unidade }}{{ atual.provisorio ? ' · provisório' : '' }}</span></summary>
            <table class="tabela">
              <thead><tr><th>Estado</th><th>Local</th><th class="est-inv__num">Saldo</th><th></th></tr></thead>
              <tbody>
                <tr v-for="e in d.estados" :key="e.estado"><td>{{ e.rotulo }}</td><td>{{ e.local }}</td><td class="est-inv__num">{{ nf(atual.saldos[e.estado]) }}</td><td><span v-if="e.estado === 'novo' && atual.provisorio" class="os__selo">provisório</span></td></tr>
                <tr class="os__grupo-linha"><td colspan="2">Total</td><td class="est-inv__num">{{ nf(atual.saldo) }}</td><td></td></tr>
              </tbody>
            </table>
            <p v-if="noHarmonit(atual)" class="os__total">No Harmonit: <strong>{{ noHarmonit(atual) }}</strong></p>
          </details>

          <details v-if="atual.controle === 'serie'" class="os__sec os__sec--equip" :open="aberta.series" @toggle="aberta.series = $event.target.open">
            <summary><span class="os__seta"></span><span class="os__sec-nome">Séries</span><span class="os__sec-valor">{{ atual.ref_total != null ? nf(atual.ref_total) + ' no Harmonit' : 'nenhuma série ligada' }}</span></summary>
            <div class="os__corpo os__grupo"><span>{{ noHarmonit(atual) || 'Nenhuma série ligada a este item.' }}</span><a class="botao botao--contorno botao--pequeno" href="/estoque/base">Abrir a Base tecnológica</a></div>
          </details>

          <details class="os__sec os__sec--itens" :open="aberta.vinc" @toggle="aberta.vinc = $event.target.open">
            <summary><span class="os__seta"></span><span class="os__sec-nome">Vínculos</span><span class="os__sec-valor">Catálogo {{ atual.codigo }}{{ atual.harmonit_produtos.length ? ' · Harmonit ' + atual.harmonit_produtos.join(', ') : '' }}</span></summary>
            <div class="os__corpo est-inv__vinculos">
              <div><span class="os__fraco">Catálogo</span><span><span class="os__mono">{{ atual.codigo }}</span> · produto</span><a class="botao botao--contorno botao--pequeno" href="/cadastro/catalogo">Abrir o Catálogo</a></div>
              <div v-for="p in atual.harmonit_produtos" :key="p"><span class="os__fraco">Produto no Harmonit</span><span class="os__mono">{{ p }}</span><span></span></div>
              <div v-if="atual.harmonit_modelo_id"><span class="os__fraco">Modelo de equipamento</span><span class="os__mono">{{ atual.harmonit_modelo_id }}</span><span></span></div>
              <div v-if="atual.harmonit_operadora_id"><span class="os__fraco">Operadora no Harmonit</span><span class="os__mono">{{ atual.harmonit_operadora_id }}</span><span></span></div>
              <div v-for="p in atual.revisar" :key="p" data-e="revisar"><span class="os__fraco">A revisar</span><span><span class="os__selo" :class="classePonto(p)">{{ p }}</span></span>
                <button type="button" class="botao botao--contorno botao--pequeno" :disabled="ocupado" @click="conferido(p)">Conferido</button></div>
            </div>
          </details>

          <details class="os__sec os__sec--historico" :open="aberta.movs" @toggle="aberta.movs = $event.target.open">
            <summary><span class="os__seta"></span><span class="os__sec-nome">Movimentos</span><span class="os__sec-valor">{{ atual.movimentos.length }} {{ atual.movimentos.length === 1 ? 'movimento' : 'movimentos' }}</span></summary>
            <div class="os__rolavel"><table class="tabela">
              <thead><tr><th>Quando</th><th>Origem</th><th>Estado</th><th class="est-inv__num">Quantidade</th><th class="est-inv__num">Saldo depois</th><th>Quem</th><th>Motivo</th></tr></thead>
              <tbody><tr v-for="m in atual.movimentos" :key="m.id"><td class="os__nq">{{ quando(m.criado_em) }}</td><td>{{ ORIGENS[m.origem] || m.origem }}</td><td>{{ rotEstado(m.estado) }}</td><td class="est-inv__num">{{ m.delta > 0 ? '+' : '' }}{{ nf(m.delta) }}</td><td class="est-inv__num">{{ nf(m.saldo_depois) }}</td><td>{{ m.quem || 'sistema' }}</td><td>{{ m.motivo }}</td></tr></tbody>
            </table></div>
          </details>
        </template>

        <div class="os__acoes">
          <button type="button" class="botao botao--primario" data-e="salvar" :disabled="ocupado || !!faltaNaFicha" @click="salvarItem">{{ atual.novo ? 'Criar item' : 'Salvar' }}</button>
          <button v-if="!atual.novo" type="button" class="botao botao--contorno" @click="contarEste">Contar este item</button>
          <button type="button" class="botao botao--contorno" @click="ir('itens')">Voltar à lista</button>
          <span class="os__fraco pequeno">{{ faltaNaFicha }}</span>
          <span class="os__espaco"></span>
          <button v-if="!atual.novo" type="button" class="botao botao--contorno" :disabled="ocupado" @click="alternarAtivo">{{ atual.ativo ? 'Inativar' : 'Reativar' }}</button>
        </div>
      </template>
    </section>

    <!-- CONTAGEM -->
    <section v-else-if="aba === 'contagem'" class="op">
      <div class="op__secao" :class="classeEtapa(1)">
        <button type="button" class="op__cab" :disabled="ct.passo < 1" @click="ct.passo > 1 && (ct.passo = 1)"><span class="op__marca">{{ ct.passo > 1 ? '✓' : 1 }}</span><span class="op__nome">Onde</span><span v-if="ct.passo > 1" class="op__valor">{{ resumoCt[0] }}</span></button>
        <div v-if="ct.passo === 1" class="op__painel"><div class="os__grade">
          <label class="os__campo">Estado<select v-model="ct.estado" name="ct-estado"><option v-for="e in d.estados" :key="e.estado" :value="e.estado">{{ e.rotulo }}</option></select></label>
          <label class="os__campo">Local<input type="text" :value="(d.estados.find((e) => e.estado === ct.estado) || {}).local" readonly></label>
          <label class="os__campo os__campo--dois">Motivo<input v-model="ct.motivo" type="text" name="ct-motivo" maxlength="200" placeholder="ex.: contagem inicial, planilha de 12/2026"></label>
        </div></div>
      </div>
      <div class="op__secao" :class="classeEtapa(2)">
        <button type="button" class="op__cab" @click="ct.passo > 2 && (ct.passo = 2)"><span class="op__marca">{{ ct.passo > 2 ? '✓' : 2 }}</span><span class="op__nome">O quê</span><span v-if="ct.passo > 2" class="op__valor">{{ resumoCt[1] }}</span></button>
        <div v-if="ct.passo === 2" class="op__painel">
          <template v-if="ct.um"><p class="est-inv__p">{{ (listaCt[0] || {}).nome }} <span class="os__mono os__fraco">{{ (listaCt[0] || {}).codigo }}</span></p>
            <p class="est-inv__p"><button type="button" class="botao botao--contorno botao--pequeno" @click="ct.um = null">Contar um grupo inteiro</button></p></template>
          <template v-else><div class="os__grade">
            <label class="os__campo">Tipo<select v-model="ct.tipo" name="ct-tipo" @change="ct.grupo = ''"><option value="">Todos</option><option v-for="t in d.tipos" :key="t.id" :value="t.id">{{ t.nome }}</option></select></label>
            <label class="os__campo">Grupo<select v-model="ct.grupo" name="ct-grupo"><option value="">Todos</option><option v-for="g in d.grupos.filter((x) => !ct.tipo || x.tipo_id === ct.tipo)" :key="g.id" :value="g.id">{{ g.nome }}</option></select></label>
          </div><p class="op__dim est-inv__p">{{ listaCt.length }} {{ listaCt.length === 1 ? 'item entra' : 'itens entram' }} na contagem.</p></template>
        </div>
      </div>
      <div class="op__secao" :class="classeEtapa(3)">
        <button type="button" class="op__cab" @click="ct.passo > 3 && (ct.passo = 3)"><span class="op__marca">{{ ct.passo > 3 ? '✓' : 3 }}</span><span class="op__nome">Contar</span><span v-if="ct.passo > 3" class="op__valor">{{ resumoCt[2] }}</span></button>
        <div v-if="ct.passo === 3" class="op__painel">
          <p class="est-inv__p"><button type="button" class="botao botao--contorno botao--pequeno" data-e="repetir" @click="repetirSaldo">Repetir o saldo atual em todos</button></p>
          <div class="os__rolavel"><table class="op__tabela">
            <thead><tr><th>Código</th><th>Item</th><th>Grupo</th><th class="est-inv__num">Saldo atual</th><th class="est-inv__num">Contado</th><th class="est-inv__num">Diferença</th></tr></thead>
            <tbody><tr v-for="i in listaCt" :key="i.id"><td class="os__mono os__nq">{{ i.codigo }}</td><td>{{ i.nome }}</td><td>{{ i.grupo }}</td><td class="est-inv__num">{{ nf(atualDe(i)) }}</td>
              <td class="est-inv__num"><input v-model="ct.contado[i.id]" class="est-inv__contado" type="number" min="0" :name="'contado_' + i.id" :aria-label="'Contado de ' + i.nome"></td>
              <td class="est-inv__num" :class="{ 'est-inv__mais': diferenca(i) > 0, 'est-inv__menos': diferenca(i) < 0 }">{{ diferenca(i) == null ? '' : (diferenca(i) > 0 ? '+' : '') + nf(diferenca(i)) }}</td></tr></tbody>
          </table></div>
        </div>
      </div>
      <div class="op__secao" :class="classeEtapa(4)">
        <button type="button" class="op__cab"><span class="op__marca">4</span><span class="op__nome">Conferir e gravar</span></button>
        <div v-if="ct.passo === 4" class="op__painel">
          <p class="est-inv__p">{{ listaCt.length }} {{ listaCt.length === 1 ? 'item contado' : 'itens contados' }} em <strong>{{ (d.estados.find((e) => e.estado === ct.estado) || {}).local }}</strong>, estado <strong>{{ rotEstado(ct.estado) }}</strong>. Motivo: {{ ct.motivo }}.</p>
          <div v-if="comDiferenca.length" class="os__rolavel"><table class="op__tabela">
            <thead><tr><th>Item</th><th class="est-inv__num">Saldo atual</th><th class="est-inv__num">Contado</th><th class="est-inv__num">Ajuste</th></tr></thead>
            <tbody><tr v-for="i in comDiferenca" :key="i.id"><td>{{ i.nome }}</td><td class="est-inv__num">{{ nf(atualDe(i)) }}</td><td class="est-inv__num">{{ nf(ct.contado[i.id]) }}</td><td class="est-inv__num" :class="diferenca(i) > 0 ? 'est-inv__mais' : 'est-inv__menos'">{{ diferenca(i) > 0 ? '+' : '' }}{{ nf(diferenca(i)) }}</td></tr></tbody>
          </table></div>
          <p v-else class="op__dim est-inv__p">Nenhuma diferença nos itens contados.</p>
        </div>
      </div>
      <div class="op__rodape">
        <button type="button" class="botao botao--contorno" :disabled="ct.passo === 1" @click="ct.passo--">Voltar</button>
        <span class="op__contador">Etapa {{ ct.passo }} de 4</span>
        <span class="op__dica">{{ faltaCt }}</span>
        <button v-if="ct.passo < 4" type="button" class="botao botao--primario" data-e="avancar" :disabled="!!faltaCt" @click="ct.passo++">Avançar</button>
        <button v-else type="button" class="botao botao--primario" data-e="gravar" :disabled="ocupado" @click="gravarContagem">Gravar contagem</button>
      </div>
    </section>

    <!-- MOVIMENTOS -->
    <section v-else-if="aba === 'movs'">
      <form class="cartao os__bloco" @submit.prevent="buscarMovs"><div class="os__filtros">
        <label class="os__campo os__duplo">Item<input v-model="fm.busca" type="search" name="mov-busca" placeholder="nome ou código"></label>
        <label class="os__campo">Origem<select v-model="fm.origem" name="mov-origem" @change="buscarMovs"><option value="">Todas</option><option v-for="(r, k) in ORIGENS" :key="k" :value="k">{{ r }}</option></select></label>
        <div><button type="submit" class="botao botao--primario botao--pequeno">Buscar</button></div>
      </div></form>
      <p class="os__fraco pequeno">{{ movs.length }} movimentos</p>
      <div class="cartao os__rolavel"><table class="tabela">
        <thead><tr><th>Quando</th><th>Código</th><th>Item</th><th>Origem</th><th>Estado</th><th class="est-inv__num">Quantidade</th><th class="est-inv__num">Saldo depois</th><th>Quem</th><th>Motivo</th></tr></thead>
        <tbody>
          <tr v-for="m in movs" :key="m.id"><td class="os__nq">{{ quando(m.criado_em) }}</td><td class="os__mono os__nq">{{ m.codigo }}</td><td>{{ m.nome }}</td><td>{{ ORIGENS[m.origem] || m.origem }}</td><td>{{ rotEstado(m.estado) }}</td><td class="est-inv__num">{{ m.delta > 0 ? '+' : '' }}{{ nf(m.delta) }}</td><td class="est-inv__num">{{ nf(m.saldo_depois) }}</td><td>{{ m.quem || 'sistema' }}</td><td>{{ m.motivo }}</td></tr>
          <tr v-if="!movs.length"><td colspan="9" class="os__fraco">Nenhum movimento.</td></tr>
        </tbody>
      </table></div>
    </section>

    <!-- CADASTROS -->
    <section v-else>
      <div class="ope__seg" role="group" aria-label="Cadastro">
        <button v-for="c in CADS" :key="c[0]" type="button" :aria-pressed="cad.aba === c[0]" @click="cad.aba = c[0]; cad.nome = ''">{{ c[1] }}</button>
      </div>
      <div class="cartao">
        <form v-if="cad.aba !== 'estados'" class="os__novo" @submit.prevent="incluir">
          <label v-if="cad.aba !== 'tipos'" class="os__campo">Tipo<select v-model="cad.tipo" name="cad-tipo" @change="cad.grupo = ''"><option value="">Todos</option><option v-for="t in d.tipos" :key="t.id" :value="t.id">{{ t.nome }}</option></select></label>
          <label v-if="cad.aba === 'subgrupos'" class="os__campo">Grupo<select v-model="cad.grupo" name="cad-grupo"><option value="">Todos</option><option v-for="g in gruposDoCad" :key="g.id" :value="g.id">{{ g.nome }}</option></select></label>
          <label class="os__campo">{{ cad.aba === 'tipos' ? 'Novo tipo' : cad.aba === 'grupos' ? 'Novo grupo' : 'Novo subgrupo' }}<input v-model="cad.nome" type="text" name="cad-nome" maxlength="80"></label>
          <label v-if="cad.aba === 'tipos'" class="os__campo">Controle padrão<select v-model="cad.controle" name="cad-controle"><option value="quantidade">Por quantidade</option><option value="serie">Por série</option></select></label>
          <button type="submit" class="botao botao--primario" data-e="incluir" :disabled="ocupado || !podeIncluir">Incluir</button>
        </form>
        <table v-if="cad.aba === 'tipos'" class="tabela">
          <thead><tr><th>Tipo</th><th>Controle padrão</th><th class="est-inv__num">Grupos</th><th class="est-inv__num">Itens</th><th>Situação</th><th></th></tr></thead>
          <tbody><tr v-for="t in d.tipos" :key="t.id"><td>{{ t.nome }}</td><td>{{ rotControle(t.controle) }}</td><td class="est-inv__num">{{ t.grupos }}</td><td class="est-inv__num">{{ t.itens }}</td><td><span class="os__selo" :class="{ 'os__selo--ok': t.ativo }">{{ t.ativo ? 'ativo' : 'inativo' }}</span></td>
            <td class="est-inv__acoes"><button type="button" class="botao botao--contorno botao--pequeno" @click="renomeando = { qual: 'tipos', id: t.id, nome: t.nome }">Renomear</button> <button type="button" class="botao botao--contorno botao--pequeno" :disabled="ocupado" @click="alternarCad('tipos', t)">{{ t.ativo ? 'Inativar' : 'Reativar' }}</button></td></tr></tbody>
        </table>
        <table v-else-if="cad.aba === 'grupos'" class="tabela">
          <thead><tr><th>Grupo</th><th>Tipo</th><th class="est-inv__num">Subgrupos</th><th class="est-inv__num">Itens</th><th>Situação</th><th></th></tr></thead>
          <tbody><tr v-for="g in gruposDoCad" :key="g.id"><td>{{ g.nome }}</td><td>{{ g.tipo }}</td><td class="est-inv__num">{{ g.subgrupos }}</td><td class="est-inv__num">{{ g.itens }}</td><td><span class="os__selo" :class="{ 'os__selo--ok': g.ativo }">{{ g.ativo ? 'ativo' : 'inativo' }}</span></td>
            <td class="est-inv__acoes"><button type="button" class="botao botao--contorno botao--pequeno" @click="renomeando = { qual: 'grupos', id: g.id, nome: g.nome }">Renomear</button> <button type="button" class="botao botao--contorno botao--pequeno" :disabled="ocupado" @click="alternarCad('grupos', g)">{{ g.ativo ? 'Inativar' : 'Reativar' }}</button></td></tr></tbody>
        </table>
        <table v-else-if="cad.aba === 'subgrupos'" class="tabela">
          <thead><tr><th>Subgrupo</th><th>Grupo</th><th>Tipo</th><th class="est-inv__num">Itens</th><th>Situação</th><th></th></tr></thead>
          <tbody><tr v-for="s in subsDoCad" :key="s.id"><td>{{ s.nome }}</td><td>{{ s.grupo }}</td><td>{{ s.tipo }}</td><td class="est-inv__num">{{ s.itens }}</td><td><span class="os__selo" :class="{ 'os__selo--ok': s.ativo }">{{ s.ativo ? 'ativo' : 'inativo' }}</span></td>
            <td class="est-inv__acoes"><button type="button" class="botao botao--contorno botao--pequeno" @click="renomeando = { qual: 'subgrupos', id: s.id, nome: s.nome }">Renomear</button> <button type="button" class="botao botao--contorno botao--pequeno" :disabled="ocupado" @click="alternarCad('subgrupos', s)">{{ s.ativo ? 'Inativar' : 'Reativar' }}</button></td></tr></tbody>
        </table>
        <table v-else class="tabela">
          <thead><tr><th>Estado</th><th>Local</th><th class="est-inv__num">Saldo</th></tr></thead>
          <tbody><tr v-for="e in d.estados" :key="e.estado"><td>{{ e.rotulo }}</td><td>{{ e.local }}</td><td class="est-inv__num">{{ nf(d.itens.reduce((s, i) => s + (i.saldos[e.estado] || 0), 0)) }}</td></tr></tbody>
        </table>
      </div>
    </section>

    <div v-if="renomeando" class="os__fundo" @click.self="renomeando = null">
      <form class="os__dialogo" role="dialog" aria-modal="true" aria-label="Renomear" @submit.prevent="salvarNome">
        <h2>Renomear</h2>
        <div class="os__dialogo-corpo"><label class="os__campo">Nome<input v-model="renomeando.nome" type="text" name="renomear" maxlength="80"></label></div>
        <div class="os__dialogo-rodape"><button type="button" class="botao botao--contorno" @click="renomeando = null">Cancelar</button><button type="submit" class="botao botao--primario" :disabled="ocupado || !renomeando.nome.trim()">Salvar</button></div>
      </form>
    </div>
  </div>
</template>

<style scoped src="../operacional/operacional.css"></style>
<style scoped src="../operacional/os.css"></style>
<style scoped>
.est-inv__filtros { margin-top: var(--e-3); }
.est-inv__barra { margin: 0 0 var(--e-3); }
.est-inv__num { text-align: right; font-variant-numeric: tabular-nums; }
/* 🔵 15/12 (UX, item 15): no celular a grade media 1.032 px. Em tela estreita ficam código, item, saldo e o Abrir;
   grupo, controle, "No Harmonit" e "A revisar" continuam na ficha do item. Na linha de grupo, a 3ª célula é o resto vazio. */
@media (max-width: 700px) {
  .est-inv__tabela th:nth-child(3), .est-inv__tabela td:nth-child(3),
  .est-inv__tabela th:nth-child(4), .est-inv__tabela td:nth-child(4),
  .est-inv__tabela th:nth-child(6), .est-inv__tabela td:nth-child(6),
  .est-inv__tabela th:nth-child(7), .est-inv__tabela td:nth-child(7) { display: none; }
  /* 📏 Sem isto a grade ainda media 559 px numa caixa de 356 e o "Abrir" ficava fora da tela: o saldo da linha de
     grupo abria uma 5ª coluna. No celular a linha de grupo fica só com o nome e a contagem. */
  .est-inv__tabela .os__grupo-linha td:nth-child(2) { display: none; }
  .est-inv__tabela th, .est-inv__tabela td { padding-left: var(--e-2); padding-right: var(--e-2); }
  .est-inv__tabela .os__nq { white-space: normal; }
  /* nome de item com palavra comprida (código de modelo) segurava a coluna em 212 px */
  .est-inv__tabela td { overflow-wrap: anywhere; }
}
.est-inv__ponto { margin: 1px var(--e-1) 1px 0; white-space: normal; }
.est-inv__acoes { text-align: right; white-space: nowrap; }
.est-inv__p { margin: 0 0 var(--e-2); }
.est-inv__contado { max-width: 110px; text-align: right; min-height: 36px; font: inherit; padding: 0 var(--e-2); border: var(--borda-fina) solid var(--borda); border-radius: var(--r-md); background: var(--superficie); color: var(--texto); }
.est-inv__mais { color: var(--ok-texto); font-weight: var(--peso-forte); }
.est-inv__menos { color: var(--erro-texto); font-weight: var(--peso-forte); }
.est-inv__vinculos { display: grid; gap: 0; padding-top: var(--e-1); padding-bottom: var(--e-1); }
.est-inv__vinculos > div { display: grid; grid-template-columns: 180px 1fr auto; gap: var(--e-3); align-items: center; padding: var(--e-2) 0; border-bottom: var(--borda-fina) solid var(--borda); }
.est-inv__vinculos > div:last-child { border-bottom: 0; }
.op { max-width: none; }
</style>
