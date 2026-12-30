<script setup>
/* ============================================================================
   CFG_18.1 — Caixas de e-mail compartilhadas (29/12/2026).
   🔵 Dele: "o Rodrigo logará em um painel e definirá neste quem verá qual
   e-mail nas abas [...] cada usuário terá o seu - já logado pelo auth google -
   + o que ele definir com máximo de 3 por enquanto". Mockup aprovado em 29/12.
   ----------------------------------------------------------------------------
   🚨 NADA GRAVA ATÉ "Salvar": a grade é um rascunho, e a barra diz por extenso
   o que muda. O teto é conferido no servidor; aqui ele só trava a caixinha.
   ⚠️ A confirmação é sempre o estado que o servidor devolve (a grade inteira).
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'

import { api } from '../api/cliente.js'

const CORES = ['#2563EB', '#16A34A', '#D97706', '#9333EA', '#DB2777', '#0891B2']

const caixas = ref([])
const pessoas = ref([])
const teto = ref(3)
const administradores = ref([])
const rascunho = ref({})          // conta_id -> [atendente_id]
const carregando = ref(true)
const ocupado = ref(false)
const erro = ref('')
const previaDe = ref(null)

function receber(g) {
  caixas.value = g.caixas || []
  pessoas.value = g.pessoas || []
  teto.value = g.teto ?? 3
  administradores.value = g.administradores || []
  rascunho.value = Object.fromEntries(caixas.value.map((c) => [c.id, [...(c.pessoas || [])]]))
  if (!pessoas.value.some((p) => p.id === previaDe.value)) previaDe.value = pessoas.value[0]?.id ?? null
}

async function pedir(fn) {
  ocupado.value = true
  erro.value = ''
  try {
    receber(await fn())
    return true
  } catch (e) {
    erro.value = e?.message || 'Não deu certo.'
    return false
  } finally {
    ocupado.value = false
  }
}

onMounted(async () => {
  await pedir(() => api.get('/api/email/compartilhadas'))
  carregando.value = false
})

const ve = (contaId, pessoaId) => (rascunho.value[contaId] || []).includes(pessoaId)
const via = (c, pessoaId) => (c.pessoas || []).includes(pessoaId)
const quantas = (pessoaId) => caixas.value.filter((c) => ve(c.id, pessoaId)).length
const cor = (i) => CORES[i % CORES.length]
const nomeDa = (c) => c.nome_exibicao || c.endereco.split('@')[0]

function marcar(contaId, pessoaId, ligado) {
  const lista = (rascunho.value[contaId] || []).filter((p) => p !== pessoaId)
  if (ligado) lista.push(pessoaId)
  rascunho.value = { ...rascunho.value, [contaId]: lista }
}

const mudancas = computed(() => {
  const lista = []
  for (const c of caixas.value) {
    for (const p of pessoas.value) {
      const agora = ve(c.id, p.id)
      if (agora !== via(c, p.id)) lista.push({ chave: c.id + ':' + p.id, nome: p.nome, entra: agora, endereco: c.endereco })
    }
  }
  return lista
})

function desfazer() {
  rascunho.value = Object.fromEntries(caixas.value.map((c) => [c.id, [...(c.pessoas || [])]]))
  erro.value = ''
}

const salvar = () => pedir(() => api.put('/api/email/compartilhadas/acessos', { acessos: rascunho.value }))

/* ---- conectar ---------------------------------------------------------- */
const conectando = ref(false)
const novoEndereco = ref('')
const novoNome = ref('')
const erroConectar = ref('')

function abrirConectar() {
  novoEndereco.value = ''
  novoNome.value = ''
  erroConectar.value = ''
  conectando.value = true
}

async function conectar() {
  erroConectar.value = ''
  const pendente = mudancas.value.length
  if (pendente) { erroConectar.value = 'Salve ou desfaça as mudanças da grade antes.'; return }
  const ok = await pedir(() => api.post('/api/email/compartilhadas', {
    endereco: novoEndereco.value.trim(), nome_exibicao: novoNome.value.trim() || null,
  }))
  if (ok) conectando.value = false
  else { erroConectar.value = erro.value; erro.value = '' }
}

/* ---- remover / reconectar ---------------------------------------------- */
const removendo = ref(null)
const reconectar = (c) => pedir(() => api.post(`/api/email/compartilhadas/${c.id}/reconectar`))
async function remover() {
  const c = removendo.value
  removendo.value = null
  await pedir(() => api.del(`/api/email/compartilhadas/${c.id}`))
}

function quando(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
}

const pessoaDaPrevia = computed(() => pessoas.value.find((p) => p.id === previaDe.value) || null)
</script>

<template>
  <section class="cxmail">
    <header class="cxmail__topo">
      <h1>Caixas de e-mail</h1>
      <button class="botao botao--primario" type="button" data-acao="conectar" :disabled="ocupado" @click="abrirConectar">
        Conectar caixa
      </button>
    </header>

    <p v-if="carregando" class="apagado">Lendo…</p>
    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <template v-if="!carregando">
      <h2 class="cxmail__titulo">Caixas compartilhadas</h2>
      <p v-if="!caixas.length" class="vazio">Nenhuma caixa compartilhada conectada.</p>
      <div v-else class="cartao cxmail__rola">
        <table class="tabela">
          <thead>
            <tr><th>Caixa</th><th>Conexão</th><th>Estado</th><th>Última leitura</th><th>Quem vê</th><th></th></tr>
          </thead>
          <tbody>
            <tr v-for="(c, i) in caixas" :key="c.id">
              <td>
                <span class="cxmail__ponto" :style="{ background: cor(i) }"></span><b>{{ nomeDa(c) }}</b>
                <div class="cxmail__fraco">{{ c.endereco }}</div>
              </td>
              <td><span class="chip">{{ c.via === 'delegacao' ? 'fixa pelo domínio' : 'login Google' }}</span></td>
              <td>
                <span class="chip" :class="c.estado === 'ok' ? 'chip--ok' : 'chip--aviso'" :title="c.estado_motivo || undefined">{{ c.estado_legivel }}</span>
              </td>
              <td class="cxmail__fraco">{{ quando(c.ultima_leitura_em) }}</td>
              <td>{{ (c.pessoas || []).length }} {{ (c.pessoas || []).length === 1 ? 'pessoa' : 'pessoas' }}</td>
              <td class="cxmail__acoes">
                <button v-if="c.estado !== 'ok'" class="botao botao--pequeno botao--contorno" type="button"
                        :disabled="ocupado" @click="reconectar(c)">Reconectar</button>
                <button class="botao botao--pequeno botao--perigo" type="button" :data-remover="c.id"
                        :disabled="ocupado" @click="removendo = c">Remover</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <template v-if="caixas.length">
        <h2 class="cxmail__titulo">Quem vê cada caixa</h2>
        <div class="cartao cxmail__rola">
          <table class="tabela cxmail__grade">
            <thead>
              <tr>
                <th>Pessoa</th><th>Caixa própria</th>
                <th v-for="c in caixas" :key="c.id" class="cxmail__c">{{ nomeDa(c) }}</th>
                <th class="cxmail__c">Compartilhadas</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in pessoas" :key="p.id">
                <td><b>{{ p.nome }}</b></td>
                <td class="cxmail__fraco">{{ p.propria || '—' }}</td>
                <td v-for="c in caixas" :key="c.id" class="cxmail__c"
                    :class="{ 'cxmail__mudou': ve(c.id, p.id) !== via(c, p.id) }">
                  <input type="checkbox" :checked="ve(c.id, p.id)"
                         :disabled="ocupado || (!ve(c.id, p.id) && quantas(p.id) >= teto)"
                         :title="!ve(c.id, p.id) && quantas(p.id) >= teto ? `${p.nome} já tem ${teto} caixas compartilhadas` : undefined"
                         :aria-label="`${p.nome} vê ${c.endereco}`"
                         :data-marca="c.id + ':' + p.id"
                         @change="marcar(c.id, p.id, $event.target.checked)" />
                </td>
                <td class="cxmail__c">
                  <span class="cxmail__teto" :class="{ 'cxmail__teto--cheio': quantas(p.id) >= teto }">{{ quantas(p.id) }} de {{ teto }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-if="mudancas.length" class="cxmail__barra">
          <ul>
            <li v-for="m in mudancas" :key="m.chave"><b>{{ m.nome }}</b> {{ m.entra ? 'passa a ver' : 'deixa de ver' }} {{ m.endereco }}</li>
          </ul>
          <span class="cxmail__barra-acoes">
            <button class="botao" type="button" :disabled="ocupado" @click="desfazer">Desfazer</button>
            <button class="botao botao--primario" type="button" data-acao="salvar" :disabled="ocupado" @click="salvar">
              {{ ocupado ? 'Salvando…' : 'Salvar' }}
            </button>
          </span>
        </div>

        <h2 class="cxmail__titulo">Como fica a tela de E-mail de</h2>
        <select v-model="previaDe" class="campo__entrada cxmail__quem" aria-label="Pessoa da prévia">
          <option v-for="p in pessoas" :key="p.id" :value="p.id">{{ p.nome }}</option>
        </select>
        <div v-if="pessoaDaPrevia" class="cartao cxmail__previa">
          <span v-if="pessoaDaPrevia.propria" class="cxmail__aba cxmail__aba--ativa">
            <span class="cxmail__ponto" style="background: var(--texto-fraco)"></span>{{ pessoaDaPrevia.propria }}
          </span>
          <template v-for="(c, i) in caixas" :key="c.id">
            <span v-if="ve(c.id, pessoaDaPrevia.id)" class="cxmail__aba">
              <span class="cxmail__ponto" :style="{ background: cor(i) }"></span>{{ c.endereco }}
              <span v-if="c.estado !== 'ok'" class="chip chip--aviso">{{ c.estado_legivel }}</span>
            </span>
          </template>
        </div>
      </template>

      <h2 class="cxmail__titulo">Quem administra esta aba</h2>
      <p class="cxmail__adm">
        <span v-for="n in administradores" :key="n" class="chip chip--acento">{{ n }}</span>
      </p>
    </template>

    <div v-if="conectando" class="modal" role="dialog" aria-modal="true" aria-label="Conectar caixa" @keydown.esc="conectando = false">
      <form class="modal__caixa cxmail__modal" @submit.prevent="conectar">
        <h2 class="modal__titulo">Conectar caixa</h2>
        <label class="campo">
          <span class="campo__rotulo">Endereço</span>
          <input v-model="novoEndereco" data-campo="endereco" class="campo__entrada" type="email" required
                 placeholder="sac@movisat.com.br" />
        </label>
        <label class="campo">
          <span class="campo__rotulo">Nome que aparece na grade</span>
          <input v-model="novoNome" data-campo="nome" class="campo__entrada" type="text" maxlength="60" placeholder="SAC" />
        </label>
        <p class="cxmail__fraco">A caixa é conectada pelo domínio e fica fixa: não pede login de novo.</p>
        <p v-if="erroConectar" class="aviso aviso--erro" role="alert">{{ erroConectar }}</p>
        <div class="modal__acoes">
          <button class="botao" type="button" @click="conectando = false">Cancelar</button>
          <button class="botao botao--primario" type="submit" :disabled="ocupado || !novoEndereco.trim()">
            {{ ocupado ? 'Conectando…' : 'Conectar' }}
          </button>
        </div>
      </form>
    </div>

    <div v-if="removendo" class="modal" role="dialog" aria-modal="true" aria-label="Remover caixa">
      <div class="modal__caixa cxmail__modal">
        <h2 class="modal__titulo">Remover {{ removendo.endereco }}</h2>
        <p class="modal__texto">
          {{ (removendo.pessoas || []).length }} {{ (removendo.pessoas || []).length === 1 ? 'pessoa deixa' : 'pessoas deixam' }}
          de ver esta caixa e ela para de ser lida. As mensagens já guardadas ficam.
        </p>
        <div class="modal__acoes">
          <button class="botao" type="button" @click="removendo = null">Cancelar</button>
          <button class="botao botao--perigo" type="button" data-acao="confirmar-remover" @click="remover">Remover</button>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.cxmail { display: flex; flex-direction: column; gap: var(--e-3); min-width: 0; }
.cxmail__topo { display: flex; align-items: center; justify-content: space-between; gap: var(--e-4); }
.cxmail__topo h1 { margin: 0; font-size: var(--txt-xl); }
.cxmail__titulo { margin: var(--e-4) 0 0; font-size: var(--txt-lg); font-weight: var(--peso-forte); }
.cxmail__rola { overflow-x: auto; padding: 0; }
.cxmail__fraco { color: var(--texto-fraco); font-size: var(--txt-sm); margin: 0; }
.cxmail__ponto { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: var(--e-2); flex: none; }
.cxmail__acoes { text-align: right; white-space: nowrap; }
.cxmail__acoes .botao + .botao { margin-left: var(--e-2); }
.cxmail__c { text-align: center; }
.cxmail__grade th.cxmail__c { text-align: center; }
.cxmail__grade input[type="checkbox"] { width: 18px; height: 18px; accent-color: var(--acento); cursor: pointer; }
.cxmail__grade input[type="checkbox"]:disabled { cursor: not-allowed; }
.cxmail__mudou { background: var(--acento-suave); }
.cxmail__teto { font-variant-numeric: tabular-nums; font-weight: var(--peso-forte); }
.cxmail__teto--cheio { color: var(--aviso-texto); }
.cxmail__barra {
  position: sticky; bottom: var(--e-2); z-index: var(--z-rolagem);
  display: flex; align-items: center; justify-content: space-between; gap: var(--e-4);
  padding: var(--e-3) var(--e-4);
  border: var(--borda-fina) solid var(--acento-borda); border-radius: var(--r-md);
  background: var(--superficie); box-shadow: var(--sombra-2);
}
.cxmail__barra ul { margin: 0; padding-left: var(--e-4); font-size: var(--txt-sm); }
.cxmail__barra-acoes { display: flex; gap: var(--e-2); flex: none; }
.cxmail__quem { max-width: 280px; }
.cxmail__previa { display: flex; gap: 2px; align-items: flex-end; padding: var(--e-3) var(--e-3) 0; overflow-x: auto; }
.cxmail__aba {
  display: flex; align-items: center; gap: var(--e-1); flex: none;
  padding: var(--e-2) var(--e-3);
  border: var(--borda-fina) solid var(--borda); border-bottom: none;
  border-radius: var(--r-md) var(--r-md) 0 0;
  background: var(--superficie-2); color: var(--texto-fraco); font-size: var(--txt-sm); white-space: nowrap;
}
.cxmail__aba--ativa { background: var(--superficie); color: var(--texto); font-weight: var(--peso-forte); }
.cxmail__adm { display: flex; gap: var(--e-2); flex-wrap: wrap; margin: 0; }
.cxmail__modal { display: flex; flex-direction: column; gap: var(--e-3); }
</style>
