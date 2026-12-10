<script setup>
/* ============================================================================
   CTR_2.3 — Auditoria de Contratos (migrada do FPSL `contratos_auditoria.html`,
   09/12/2026).

   Uma linha por CLIENTE, montada aqui a partir dos achados (nenhum cliente
   fica de fora por teto: acima de 2.000, um pedido por tipo, como no FPSL).
   A ficha abre na gaveta. A rotina (ligar/desligar, rodar agora) mora aqui.

   🚨 Escrita pela ponte (decisão dele, 09/12: *"escrita já"*): o interruptor
   e o "Rodar agora" gravam no FPSL com o nome de quem age. A tela redesenha
   do que o servidor RELEU, não do que mandou.
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'

import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import { fpsl } from '../../api/fpsl.js'

const PAGINA = 100
const porNome = (a, b) => String(a || '').trim().localeCompare(String(b || '').trim(), 'pt-BR', { sensitivity: 'base', numeric: true })

const linhas = ref([])
const resumo = ref([])
const oQueE = ref({})
const rodada = ref('')
const carregando = ref(true)
const erro = ref('')
const recado = ref('')
const erroRecado = ref(false)

const busca = ref('')
const filtroTipo = ref('')
const filtroDono = ref('')
const ordem = ref('achados')
const limite = ref(PAGINA)
const aberta = ref(null)

const rotina = ref(null)
const rodando = ref(false)

async function lerAchados() {
  const d = await fpsl.get('contratos/auditoria/achados?limite=2000')
  const r = d.resumo || []
  let lista = d.achados || []
  const total = r.reduce((s, x) => s + x.quantos, 0)
  if (lista.length < total) {
    const partes = await Promise.all(r.map((x) =>
      fpsl.get('contratos/auditoria/achados?limite=2000&tipo=' + encodeURIComponent(x.tipo)).catch(() => ({ achados: [] }))))
    lista = partes.flatMap((p) => p.achados || [])
  }
  return { lista, resumo: r, rodada: d.rodada_em }
}

async function carregar() {
  carregando.value = true
  erro.value = ''
  try {
    const [a, rc] = await Promise.all([
      lerAchados(),
      fpsl.get('contratos/visao/auditoria-por-cliente').catch(() => ({ linhas: [] })),
    ])
    resumo.value = a.resumo
    const oq = {}
    a.resumo.forEach((x) => { oq[x.tipo] = x.o_que_e || '' })
    oQueE.value = oq
    const nomes = {}
    ;(rc.linhas || []).forEach((x) => { if (x.cnpj) nomes[x.cnpj] = x.cliente })
    const grupos = new Map()
    for (const x of a.lista) {
      const k = x.cnpj || ''
      if (!grupos.has(k)) grupos.set(k, { cnpj: x.cnpj || null, nome: x.cnpj ? (nomes[x.cnpj] || x.cnpj) : 'Sem cliente', itens: [] })
      grupos.get(k).itens.push(x)
    }
    linhas.value = [...grupos.values()]
    rodada.value = a.rodada || ''
  } catch (e) {
    erro.value = 'Não deu para ler a auditoria: ' + (e?.message || e)
  } finally {
    carregando.value = false
  }
}

const tiposDe = (l) => [...new Set(l.itens.map((x) => x.tipo))]

const filtradas = computed(() => {
  const q = busca.value.trim().toLowerCase()
  let ls = linhas.value.filter((l) => {
    if (filtroTipo.value && !l.itens.some((x) => x.tipo === filtroTipo.value)) return false
    if (filtroDono.value && ((filtroDono.value === 'sem') !== !l.cnpj)) return false
    if (q && ![l.nome, l.cnpj, l.itens.map((x) => x.placa).join(' ')].join(' ').toLowerCase().includes(q)) return false
    return true
  })
  ls = [...ls].sort(ordem.value === 'nome'
    ? (a, b) => porNome(a.nome, b.nome)
    : (a, b) => b.itens.length - a.itens.length)
  return ls
})
const visiveis = computed(() => filtradas.value.slice(0, limite.value))

function quando(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  if (isNaN(d)) return String(iso)
  return d.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

function exportar() {
  const ls = [['Cliente', 'CNPJ/CPF', 'Tipo', 'Placa', 'Detalhe']].concat(
    filtradas.value.flatMap((l) => l.itens.map((x) => [l.nome, l.cnpj || '', x.tipo, x.placa || '', x.detalhe || ''])))
  const csv = '﻿' + ls.map((r) => r.map((v) => '"' + String(v).replace(/"/g, '""') + '"').join(';')).join('\r\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  a.download = 'auditoria_achados.csv'
  document.body.appendChild(a)
  a.click()
  a.remove()
}

function avisar(t, ehErro) { recado.value = t; erroRecado.value = !!ehErro }

/* Ler o interruptor pode dar 403 (no FPSL, a rotina pede a permissão de
   configuração): aí os controles somem e a tela segue inteira. */
async function carregarRotina() {
  try {
    rotina.value = await fpsl.get('contratos/auditoria/interruptor')
  } catch {
    rotina.value = null
  }
}
const passada = computed(() => {
  const d = rotina.value
  if (!d || d.sem_registro) return 'Última passada: —'
  const q = new Date(d.ultima_em)
  const t = isNaN(q) ? d.ultima_em : q.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
  return 'Última passada: ' + t + (d.ultimo_resultado ? ' — ' + d.ultimo_resultado : '')
})

async function mudarRotina(ev) {
  const ativa = ev.target.value === 'true'
  try {
    const d = await fpsl.put('contratos/auditoria/interruptor', { ativa })
    rotina.value = { ...(rotina.value || {}), ...d }
    avisar(d.ativa ? 'Rotina ligada.' : 'Rotina desligada.', false)
  } catch (e) {
    avisar('Erro: ' + (e?.message || e), true)
  }
}

async function rodarAgora() {
  rodando.value = true
  try {
    const d = await fpsl.post('contratos/auditoria/rodar-agora', {})
    if (!d.rodou) { avisar('Não rodou: ' + d.motivo, true); return }
    avisar(`${d.achados} achado(s) sobre ${d.veiculos_weso} veículos da WESO`
      + (d.idade_h != null ? ` (cache de ${Math.round(d.idade_h)}h).` : '.'), false)
    await carregar()
    await carregarRotina()
  } catch (e) {
    avisar('Erro: ' + (e?.message || e), true)
  } finally {
    rodando.value = false
  }
}

function fechar() { aberta.value = null }

onMounted(() => {
  carregarRotina()
  carregar()
})
</script>

<template>
  <div class="tela" @keydown.esc="fechar">
    <header class="tela__cabecalho">
      <h1>Auditoria de Contratos</h1>
      <AjudaDaTela>
        O que o contrato diz contra o que está em uso na WESO, por cliente. A
        ficha de cada cliente abre com os achados dele.
      </AjudaDaTela>
      <span v-if="rodada" class="nota">Rodada de {{ rodada }}</span>
      <span v-if="rotina" class="rotina">
        <label class="rotina__campo">Rotina
          <select class="campo__entrada campo__entrada--compacto" :value="rotina.ativa ? 'true' : 'false'" @change="mudarRotina">
            <option value="false">Desligada</option>
            <option value="true">Ligada</option>
          </select>
        </label>
        <span class="nota">{{ passada }}</span>
        <button type="button" class="botao botao--contorno botao--pequeno" :disabled="rodando" @click="rodarAgora">
          {{ rodando ? 'Rodando…' : 'Rodar agora' }}
        </button>
      </span>
      <button type="button" class="botao botao--contorno botao--pequeno" @click="exportar">
        <i class="bi bi-download" aria-hidden="true"></i> Exportar
      </button>
    </header>

    <p v-if="recado" class="aviso" :class="erroRecado ? 'aviso--erro' : 'aviso--ok'" role="status">{{ recado }}</p>
    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <section class="cartao bloco">
      <div class="cartao__corpo">
        <div class="filtros">
          <input v-model="busca" class="campo__entrada filtros__busca" type="search" placeholder="Cliente, CNPJ ou placa"
                 aria-label="Buscar" @input="limite = PAGINA">
          <select v-model="filtroTipo" class="campo__entrada" aria-label="Tipo de achado" @change="limite = PAGINA">
            <option value="">Tipo de achado</option>
            <option v-for="x in resumo" :key="x.tipo" :value="x.tipo">{{ x.tipo }} ({{ x.quantos }})</option>
          </select>
          <select v-model="filtroDono" class="campo__entrada" aria-label="Cliente" @change="limite = PAGINA">
            <option value="">Cliente</option>
            <option value="com">Com cliente</option>
            <option value="sem">Sem cliente</option>
          </select>
          <select v-model="ordem" class="campo__entrada" aria-label="Ordem">
            <option value="achados">Mais achados</option>
            <option value="nome">Cliente (A→Z)</option>
          </select>
          <span class="nota total">{{ filtradas.length }} clientes com achado</span>
        </div>

        <div v-if="carregando" class="vazio">Carregando…</div>
        <div v-else-if="!filtradas.length" class="vazio">Nenhum resultado.</div>
        <div v-else class="rolo">
          <table class="tabela grade">
            <thead><tr><th>Cliente</th><th>CNPJ/CPF</th><th class="num">Achados</th><th>Tipos</th><th></th></tr></thead>
            <tbody>
              <tr v-for="l in visiveis" :key="l.cnpj || 'sem'" class="grade__linha" @click="aberta = l">
                <td><strong>{{ l.nome }}</strong></td>
                <td class="mono">{{ l.cnpj || '' }}</td>
                <td class="num">{{ l.itens.length }}</td>
                <td class="nota-celula">{{ tiposDe(l).join(' · ') }}</td>
                <td><button type="button" class="botao botao--pequeno botao--fantasma" @click.stop="aberta = l">Abrir</button></td>
              </tr>
            </tbody>
          </table>
          <button v-if="filtradas.length > limite" type="button" class="botao botao--contorno mais" @click="limite += PAGINA">
            Mostrar mais ({{ filtradas.length - limite }})
          </button>
        </div>
      </div>
    </section>

    <div v-if="aberta" class="fundo" @click="fechar"></div>
    <aside v-if="aberta" class="gaveta" role="dialog" :aria-label="aberta.nome">
      <div class="gaveta__topo">
        <div>
          <h2>{{ aberta.nome }}</h2>
          <span class="nota mono">{{ aberta.cnpj || '' }}</span>
        </div>
        <button type="button" class="botao botao--icone botao--fantasma" aria-label="Fechar" @click="fechar">
          <i class="bi bi-x-lg" aria-hidden="true"></i>
        </button>
      </div>
      <div class="gaveta__corpo">
        <table class="tabela">
          <thead><tr><th>Tipo</th><th>Placa</th><th>Detalhe</th></tr></thead>
          <tbody>
            <tr v-for="(x, i) in aberta.itens" :key="i">
              <td :title="oQueE[x.tipo] || ''">{{ x.tipo }}</td>
              <td class="mono">{{ x.placa || '—' }}</td>
              <td>{{ x.detalhe || '' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </aside>
  </div>
</template>

<style scoped>
.tela__cabecalho { display: flex; align-items: center; gap: var(--e-2) var(--e-3); margin-bottom: var(--e-5); flex-wrap: wrap; }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.nota { font-size: var(--txt-sm); color: var(--texto-fraco); }
.rotina { display: inline-flex; gap: var(--e-2); align-items: center; flex-wrap: wrap; }
.rotina__campo { display: inline-flex; gap: var(--e-2); align-items: center; font-size: var(--txt-sm); color: var(--texto-fraco); }
.bloco { margin-bottom: var(--e-4); }
.filtros { display: flex; gap: var(--e-2); flex-wrap: wrap; align-items: center; margin-bottom: var(--e-3); }
.filtros .campo__entrada { width: auto; }
.filtros__busca { flex: 1; min-width: 230px; }
.total { margin-left: auto; }
.rolo { overflow-x: auto; }
.num { text-align: right; font-variant-numeric: tabular-nums; }
.mono { font-family: var(--fonte-mono); }
.nota-celula { font-size: var(--txt-sm); color: var(--texto-fraco); }
.grade__linha { cursor: pointer; }
.mais { margin-top: var(--e-3); }
.fundo { position: fixed; inset: 0; background: rgba(15, 23, 42, .45); z-index: var(--z-modal); }
.gaveta {
  position: fixed; top: 0; right: 0; bottom: 0; width: min(760px, 100%);
  background: var(--fundo); border-left: var(--borda-fina) solid var(--borda);
  box-shadow: var(--sombra-2); z-index: var(--z-modal);
  display: flex; flex-direction: column;
}
.gaveta__topo {
  display: flex; justify-content: space-between; align-items: center; gap: var(--e-3);
  padding: var(--e-4) var(--e-5); background: var(--superficie); border-bottom: var(--borda-fina) solid var(--borda);
}
.gaveta__topo h2 { margin: 0; font-size: var(--txt-lg); }
.gaveta__corpo { padding: var(--e-5); overflow-y: auto; flex: 1; }
</style>
