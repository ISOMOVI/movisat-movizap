<script setup>
/* ============================================================================
   COB_2.1 — Regras de Cobrança (09/12/2026, E6).

   🔵 Dele: *"Hoje, com padrão meu"*. Canais, prazos e modelos de mensagem da
   cobrança. As regras moram no FPSL (`/painel/api/cobranca/regras`), pela
   passagem `/api/fpsl`; nascem 5 padrão, DESLIGADAS.

   🚨 GUARDAR NÃO É DISPARAR. Nenhum caminho daqui envia mensagem, e nenhum
   laço do FPSL lê esta tabela: "ativa" marca a regra como pronta. O envio é
   outra decisão dele (o canal foi restrito por disparo em 08/12).
   🚨 O INTERRUPTOR PINTA O QUE O SERVIDOR DEVOLVEU, não o que foi clicado.
   ⚠️ A validação do modelo (só {{Nome}}, {{Valor}}, {{Vencimento}},
   {{Competencia}}) é do servidor: o 422 dele aparece na gaveta como veio.
   ============================================================================ */
import { onMounted, reactive, ref } from 'vue'

import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GavetaFin from './GavetaFin.vue'
import { textoDoErro } from './formatos.js'

const CANAL = { whatsapp: 'WhatsApp', email: 'E-mail' }
const ACAO = { lembrete: 'Lembrete', aviso: 'Aviso', inadimplencia: 'Inadimplência', bloqueio_sugerido: 'Bloqueio sugerido' }

const regras = ref([])
const canais = ref(['whatsapp', 'email'])
const acoes = ref(Object.keys(ACAO))
const chaves = ref(['Nome', 'Valor', 'Vencimento', 'Competencia'])
const carregando = ref(true)
const erro = ref('')
const msg = ref('')
const mudando = ref(0)

const gaveta = ref(null)          // { modo: 'nova' | 'editar', id }
const campos = reactive({ nome: '', dias: 0, canal: 'whatsapp', acao: 'lembrete', modelo: '' })
const erroGaveta = ref('')
const salvando = ref(false)

/* "{{Nome}}" como texto (no template, chaves duplas seriam interpolação). */
const marca = (k) => '{' + '{' + k + '}' + '}'

function quando(dias) {
  const n = Math.abs(Number(dias) || 0)
  const d = n === 1 ? '1 dia' : `${n} dias`
  if (Number(dias) < 0) return `${d} antes do vencimento`
  if (Number(dias) > 0) return `${d} depois do vencimento`
  return 'no dia do vencimento'
}

async function carregar() {
  try {
    const d = await fpsl.get('cobranca/regras')
    regras.value = d.regras || []
    if (d.canais) canais.value = d.canais
    if (d.acoes) acoes.value = d.acoes
    if (d.chaves) chaves.value = d.chaves
    erro.value = ''
  } catch (e) {
    erro.value = 'Não deu para carregar as regras: ' + textoDoErro(e)
  } finally {
    carregando.value = false
  }
}

async function alternar(r, e) {
  const querida = e.target.checked
  mudando.value = r.id
  try {
    const volta = await fpsl.put('cobranca/regras/' + r.id, { ativa: querida })
    regras.value = regras.value.map((x) => (x.id === r.id ? volta : x))
    msg.value = ''
  } catch (err) {
    msg.value = 'Não deu para mudar a regra: ' + textoDoErro(err)
  } finally {
    // o caixa mostra a verdade do servidor, mesmo quando ele não mudou nada
    const atual = regras.value.find((x) => x.id === r.id)
    e.target.checked = !!(atual && atual.ativa)
    mudando.value = 0
  }
}

function abrirNova() {
  Object.assign(campos, { nome: '', dias: 0, canal: canais.value[0], acao: acoes.value[0], modelo: '' })
  erroGaveta.value = ''
  gaveta.value = { modo: 'nova', id: null }
}

function abrirEdicao(r) {
  Object.assign(campos, { nome: r.nome, dias: r.dias, canal: r.canal, acao: r.acao, modelo: r.modelo })
  erroGaveta.value = ''
  gaveta.value = { modo: 'editar', id: r.id }
}

async function salvar() {
  salvando.value = true
  erroGaveta.value = ''
  const corpo = { nome: campos.nome, dias: Number(campos.dias), canal: campos.canal,
    acao: campos.acao, modelo: campos.modelo }
  try {
    if (gaveta.value.modo === 'nova') await fpsl.post('cobranca/regras', { ...corpo, ativa: false })
    else await fpsl.put('cobranca/regras/' + gaveta.value.id, corpo)
    gaveta.value = null
    await carregar()
  } catch (e) {
    erroGaveta.value = textoDoErro(e)
  } finally {
    salvando.value = false
  }
}

async function remover() {
  if (!window.confirm(`Remover a regra "${campos.nome}"? Ela fica desligada e guardada no histórico.`)) return
  salvando.value = true
  try {
    await fpsl.del('cobranca/regras/' + gaveta.value.id)
    gaveta.value = null
    await carregar()
  } catch (e) {
    erroGaveta.value = textoDoErro(e)
  } finally {
    salvando.value = false
  }
}

onMounted(carregar)
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Regras de Cobrança</h1>
      <AjudaDaTela>
        Quando, por qual canal e com que texto a cobrança fala com o cliente,
        contado a partir do vencimento. Uma regra ativa fica pronta para uso; o
        envio automático não existe ainda.
      </AjudaDaTela>
      <button type="button" class="botao botao--primario regras__nova" @click="abrirNova">
        <i class="bi bi-plus-lg" aria-hidden="true"></i> Nova regra
      </button>
    </header>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
    <p v-if="msg" class="aviso aviso--erro" role="status">{{ msg }}</p>

    <section class="cartao">
      <div class="regras__rolo">
        <table class="tabela">
          <thead>
            <tr>
              <th>Quando</th>
              <th>Canal</th>
              <th>Ação</th>
              <th>Regra</th>
              <th class="regras__col-ativa">Ativa</th>
              <th class="regras__col-acao"><span class="so-leitor">Editar</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="carregando"><td colspan="6" class="apagado">Carregando…</td></tr>
            <tr v-else-if="!regras.length"><td colspan="6" class="apagado">Nenhuma regra.</td></tr>
            <tr v-for="r in regras" v-else :key="r.id">
              <td>{{ quando(r.dias) }}</td>
              <td>{{ CANAL[r.canal] || r.canal }}</td>
              <td><span class="chip" :class="{ 'chip--aviso': r.acao === 'inadimplencia', 'chip--erro': r.acao === 'bloqueio_sugerido' }">{{ ACAO[r.acao] || r.acao }}</span></td>
              <td>
                <strong>{{ r.nome }}</strong>
                <div class="apagado pequeno regras__previa">{{ r.modelo }}</div>
              </td>
              <td class="regras__col-ativa">
                <label class="regras__chave">
                  <input type="checkbox" :checked="r.ativa" :disabled="mudando === r.id"
                         :aria-label="'Regra ativa: ' + r.nome" @change="alternar(r, $event)" />
                </label>
              </td>
              <td class="regras__col-acao">
                <button type="button" class="botao botao--contorno botao--pequeno" @click="abrirEdicao(r)">Editar</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <GavetaFin :aberta="!!gaveta" :titulo="gaveta && gaveta.modo === 'nova' ? 'Nova regra' : campos.nome"
               :sub="gaveta ? quando(campos.dias) : ''" @fechar="gaveta = null">
      <form v-if="gaveta" class="regras__form" @submit.prevent="salvar">
        <label class="campo">
          <span class="campo__rotulo">Nome</span>
          <input v-model="campos.nome" class="campo__entrada" name="nome" type="text" maxlength="120" required />
        </label>
        <label class="campo">
          <span class="campo__rotulo">Dias em relação ao vencimento (negativo = antes)</span>
          <input v-model.number="campos.dias" class="campo__entrada" name="dias" type="number" min="-60" max="180" />
        </label>
        <div class="regras__par">
          <label class="campo">
            <span class="campo__rotulo">Canal</span>
            <select v-model="campos.canal" class="campo__entrada" name="canal">
              <option v-for="c in canais" :key="c" :value="c">{{ CANAL[c] || c }}</option>
            </select>
          </label>
          <label class="campo">
            <span class="campo__rotulo">Ação</span>
            <select v-model="campos.acao" class="campo__entrada" name="acao">
              <option v-for="a in acoes" :key="a" :value="a">{{ ACAO[a] || a }}</option>
            </select>
          </label>
        </div>
        <label class="campo">
          <span class="campo__rotulo">Mensagem</span>
          <textarea v-model="campos.modelo" class="campo__entrada regras__modelo" name="modelo" rows="6" maxlength="2000"></textarea>
        </label>
        <div class="regras__chaves">
          <span v-for="k in chaves" :key="k" class="chip chip--codigo" v-text="marca(k)"></span>
        </div>
        <p v-if="erroGaveta" class="aviso aviso--erro" role="alert">{{ erroGaveta }}</p>
        <div class="regras__acoes">
          <button v-if="gaveta.modo === 'editar'" type="button" class="botao botao--perigo regras__remover"
                  :disabled="salvando" @click="remover">Remover</button>
          <button type="button" class="botao botao--fantasma" @click="gaveta = null">Cancelar</button>
          <button type="button" class="botao botao--primario regras__salvar" :disabled="salvando" @click="salvar">
            {{ salvando ? 'Salvando…' : 'Salvar' }}
          </button>
        </div>
      </form>
    </GavetaFin>
  </div>
</template>

<style scoped>
.tela { display: flex; flex-direction: column; gap: var(--e-4); }
.tela__cabecalho { display: flex; align-items: center; gap: var(--e-2); }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.regras__nova { margin-left: auto; }
/* 15/12 (UX, item 13): `position: relative` para segurar o rótulo `.so-leitor` da última coluna, que rolava a PÁGINA no celular. */
.regras__rolo { overflow-x: auto; position: relative; max-width: 100%; }
.regras__col-ativa { width: 70px; text-align: center; }
.regras__col-acao { width: 90px; text-align: right; }
.regras__previa { max-width: 520px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.regras__chave { display: inline-flex; align-items: center; justify-content: center; min-height: 44px; cursor: pointer; }
.regras__chave input { width: 20px; height: 20px; accent-color: var(--acento); }
.regras__form { display: flex; flex-direction: column; }
.regras__par { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: var(--e-3); }
.regras__modelo { resize: vertical; min-height: 120px; }
.regras__chaves { display: flex; flex-wrap: wrap; gap: var(--e-1); margin-bottom: var(--e-4); }
.regras__acoes { display: flex; justify-content: flex-end; gap: var(--e-2); }
.regras__salvar { min-width: 110px; }
.regras__remover { margin-right: auto; }
</style>
