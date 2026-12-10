<script setup>
/* ============================================================================
   CAD_3.3 — Parceiros (migrada do FPSL `cadastros_parceiros.html`, 09/12/2026).

   🔵 08/12: o mesmo cabeçalho e o mesmo grid de Empresas e Pessoas, com o
   contato no lugar do responsável (dele: *"com dados de contato como do
   outro"*). Fornecedor, parceiro ou prestador; o FPSL é o dono.
   ============================================================================ */
import { onMounted, ref } from 'vue'

import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GradeCadastro from './GradeCadastro.vue'
import GavetaCadastro from './GavetaCadastro.vue'

function doc(d) {
  const s = String(d || '').replace(/\D/g, '')
  if (s.length === 14) return s.replace(/(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})/, '$1.$2.$3/$4-$5')
  if (s.length === 11) return s.replace(/(\d{3})(\d{3})(\d{3})(\d{2})/, '$1.$2.$3-$4')
  return String(d || '')
}
const porNome = (a, b) => String(a || '').trim().localeCompare(String(b || '').trim(), 'pt-BR', { sensitivity: 'base', numeric: true })
const nomeFantasia = (l) => (l.fantasia || l.razao || '').trim()
const semAcento = (s) => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
const TIPOS = [['fornecedor', 'Fornecedor'], ['parceiro', 'Parceiro'], ['prestador', 'Prestador']]

const COLUNAS = [
  { rotulo: 'Nome fantasia', largura: '28%', classe: 'cadpar__forte', valor: nomeFantasia },
  { rotulo: 'Razão social', largura: '30%', valor: (l) => (l.razao || '').trim() },
  { rotulo: 'CNPJ/CPF', largura: '18%', classe: 'mono', valor: (l) => doc(l.cnpj) },
  { rotulo: 'Contato', largura: '20%', valor: (l) => [l.contato, l.email || l.telefone].filter(Boolean).join(' · ') },
]
const FILTROS = [
  { chave: 'tipo', rotulo: 'Tipo', tipo: 'select', opcoes: TIPOS, testar: (l, v) => l.tipo === v },
  { chave: 'uf', rotulo: 'UF', tipo: 'select',
    opcoes: (ls) => [...new Set(ls.map((l) => l.uf).filter(Boolean))].sort().map((u) => [u, u]),
    testar: (l, v) => l.uf === v },
  { chave: 'cidade', rotulo: 'Cidade', tipo: 'texto', placeholder: 'Qualquer cidade',
    testar: (l, v) => semAcento(l.cidade).includes(semAcento(v)) },
  { chave: 'situacao', rotulo: 'Situação', tipo: 'select', opcoes: [['ativo', 'Ativo'], ['inativo', 'Inativo']],
    testar: (l, v) => (v === 'ativo') === !!l.ativo },
]
const ORDENS = [
  { rotulo: 'Nome fantasia (A→Z)', comparar: (a, b) => porNome(nomeFantasia(a), nomeFantasia(b)) },
  { rotulo: 'Nome fantasia (Z→A)', comparar: (a, b) => porNome(nomeFantasia(b), nomeFantasia(a)) },
  { rotulo: 'Razão social (A→Z)', comparar: (a, b) => porNome(a.razao, b.razao) },
  { rotulo: 'Mais recentes', comparar: (a, b) => String(b.atualizado_em || '').localeCompare(String(a.atualizado_em || '')) },
]
const textoDaLinha = (l) => [l.fantasia, l.razao, l.cnpj, doc(l.cnpj), l.contato, l.email].join(' ')

const linhas = ref([])
const carregando = ref(true)
const erroLista = ref('')
const grade = ref(null)

async function carregar() {
  erroLista.value = ''
  try {
    linhas.value = (await fpsl.get('cadastros/parceiros')).linhas || []
  } catch (e) {
    erroLista.value = 'Não deu para ler a lista: ' + (e?.message || 'erro')
  } finally {
    carregando.value = false
  }
}

const gaveta = ref(false)
const atual = ref(null)          // o parceiro aberto ({} = novo)
const form = ref({})
const salvando = ref(false)
const msg = ref({ texto: '', erro: false })

const CAMPOS = [
  ['razao', 'Razão social / nome'], ['fantasia', 'Nome fantasia'], ['cnpj', 'CNPJ / CPF'],
  ['contato', 'Contato'], ['email', 'E-mail', 'email'], ['telefone', 'Telefone'],
  ['cidade', 'Cidade'], ['uf', 'UF'],
]

function abrir(p) {
  const base = p || { ativo: true, tipo: 'fornecedor' }
  atual.value = base
  form.value = {
    ...Object.fromEntries(CAMPOS.map(([k]) => [k, base[k] == null ? '' : String(base[k])])),
    cnpj: base.cnpj ? doc(base.cnpj) : '',
    tipo: base.tipo || 'fornecedor',
    ativo: base.ativo !== false ? '1' : '0',
    observacao: base.observacao || '',
  }
  msg.value = { texto: '', erro: false }
  gaveta.value = true
}

async function salvar() {
  const corpo = {}
  for (const k of ['razao', 'fantasia', 'cnpj', 'tipo', 'contato', 'email', 'telefone', 'cidade', 'uf']) {
    corpo[k] = String(form.value[k] ?? '').trim()
  }
  corpo.cnpj = corpo.cnpj.replace(/\D/g, '')
  corpo.observacao = String(form.value.observacao ?? '').trim()
  corpo.ativo = form.value.ativo === '1'
  if (atual.value.id) corpo.id = atual.value.id
  salvando.value = true
  try {
    const d = await fpsl.post('cadastros/parceiros', corpo)
    msg.value = { texto: 'Gravado.', erro: false }
    if (!atual.value.id && d?.id) atual.value = { ...atual.value, id: d.id }
    carregar()
  } catch (e) {
    msg.value = { texto: 'Não gravou: ' + (e?.message || 'erro'), erro: true }
  } finally {
    salvando.value = false
  }
}

onMounted(carregar)
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <div>
        <h1>Parceiros</h1>
        <AjudaDaTela>Fornecedores, parceiros e prestadores, com o contato de cada um.</AjudaDaTela>
      </div>
      <div class="linha">
        <span class="chip chip--codigo chip--acento">CAD_3.3</span>
        <button type="button" class="botao botao--contorno" @click="grade?.exportar('parceiros')">
          <i class="bi bi-download" aria-hidden="true"></i> Exportar
        </button>
        <button type="button" class="botao botao--primario cadpar__novo" @click="abrir(null)">+ Novo parceiro</button>
      </div>
    </header>

    <GradeCadastro
      ref="grade"
      :linhas="linhas" :colunas="COLUNAS" :filtros="FILTROS" :ordens="ORDENS" :texto="textoDaLinha"
      placeholder="Nome fantasia, razão social, CNPJ/CPF ou contato" rotulo-total="parceiros"
      :carregando="carregando" :erro="erroLista"
      @abrir="abrir"
    />

    <GavetaCadastro :aberta="gaveta" :titulo="atual?.id ? nomeFantasia(atual) : 'Novo parceiro'"
                    :sub="atual?.cnpj ? doc(atual.cnpj) : ''" @fechar="gaveta = false">
      <section class="cartao"><div class="cartao__corpo">
        <div class="cadpar__form">
          <label v-for="[k, rot, tipo] in CAMPOS" :key="k" class="cadpar__campo">
            <span class="campo__rotulo">{{ rot }}</span>
            <input :id="'cadpar_' + k" v-model="form[k]" class="campo__entrada" :type="tipo || 'text'" />
          </label>
          <label class="cadpar__campo">
            <span class="campo__rotulo">Tipo</span>
            <select id="cadpar_tipo" v-model="form.tipo" class="campo__entrada">
              <option v-for="[v, r] in TIPOS" :key="v" :value="v">{{ r }}</option>
            </select>
          </label>
          <label class="cadpar__campo">
            <span class="campo__rotulo">Situação</span>
            <select id="cadpar_ativo" v-model="form.ativo" class="campo__entrada">
              <option value="1">Ativo</option>
              <option value="0">Inativo</option>
            </select>
          </label>
        </div>
        <label class="cadpar__campo cadpar__obs">
          <span class="campo__rotulo">Observação</span>
          <textarea id="cadpar_obs" v-model="form.observacao" class="campo__entrada" rows="3"></textarea>
        </label>
        <div class="linha cadpar__rodape">
          <button type="button" class="botao botao--primario cadpar__salvar" :disabled="salvando" @click="salvar">
            {{ salvando ? 'Gravando…' : 'Salvar' }}
          </button>
        </div>
        <p v-if="msg.texto" class="aviso" :class="msg.erro ? 'aviso--erro' : 'aviso--ok'">{{ msg.texto }}</p>
      </div></section>
    </GavetaCadastro>
  </div>
</template>

<style scoped>
.tela__cabecalho { display: flex; align-items: center; justify-content: space-between; gap: var(--e-3); margin-bottom: var(--e-5); flex-wrap: wrap; }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.cadpar__forte { font-weight: var(--peso-forte); }
.cadpar__form { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: var(--e-3); }
.cadpar__campo { display: flex; flex-direction: column; gap: var(--e-1); }
.cadpar__obs { margin-top: var(--e-3); }
.cadpar__novo, .cadpar__salvar { white-space: nowrap; }
.cadpar__rodape { margin-top: var(--e-4); }
</style>
