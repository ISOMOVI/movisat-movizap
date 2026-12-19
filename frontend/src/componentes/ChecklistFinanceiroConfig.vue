<!-- =============================================================================
  CHECKLIST DO FINANCEIRO POR TIPO DE CARD (18/12) — a lista editável.
  🔵 Dele (lista de 17/12): *editável nas Configurações, aba de checklists*.
  Mora dentro da CFG_17.1 (Checklist de Cards). As rotas de escrita pedem a
  CFG_17.1: mudar a lista muda o card de todo mundo.
  ⚠️ As PALAVRAS do tipo são o que deduz o tipo pelo título/tipo da OS; o card
  aberto deixa escolher o tipo à mão.
  ⚠️ Desativar, nunca apagar: a marca já feita num card continua guardada.
============================================================================= -->
<script setup>
import { onMounted, ref } from 'vue'
import { api, ErroDeApi } from '../api/cliente.js'

const tipos = ref([])
const erro = ref('')
const salvando = ref('')
const aberto = ref(null)
const novo = ref({})
const formaNova = ref({})
const opcoesNovas = ref({})

const ROTULO_FORMA = { marcar: 'marcar', escolha: 'escolha', texto: 'texto' }

async function carregar() {
  erro.value = ''
  try {
    const r = await api.get('/api/config/checklist-financeiro')
    tipos.value = r.tipos || []
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui ler o checklist do Financeiro.'
  }
}
onMounted(carregar)

const lista = (texto) => String(texto || '').split(/[,;\n]+/).map((x) => x.trim()).filter(Boolean)
const ativos = (t) => (t.itens || []).filter((i) => i.ativo)

async function fazer(chave, gesto, falha) {
  if (salvando.value) return
  salvando.value = chave
  erro.value = ''
  try {
    await gesto()
    await carregar()
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : falha
  } finally {
    salvando.value = ''
  }
}

function salvarTipo(t, mudanca) {
  const corpo = { titulo: t.titulo, palavras: t.palavras || [], problemas: t.problemas || [],
                  nota: t.nota || null, ativo: t.ativo, ...mudanca }
  return fazer(`t-${t.chave}`, () => api.put(`/api/config/checklist-financeiro/tipo/${t.chave}`, corpo),
               'Não consegui salvar este tipo.')
}

function salvarItem(i, mudanca) {
  const corpo = { texto: i.texto, opcoes: i.opcoes || [], ordem: i.ordem, ativo: i.ativo, ...mudanca }
  return fazer(`i-${i.id}`, () => api.put(`/api/config/checklist-financeiro/item/${i.id}`, corpo),
               'Não consegui salvar este item.')
}

function acrescentar(t) {
  const texto = String(novo.value[t.chave] || '').trim()
  if (!texto) return
  const forma = formaNova.value[t.chave] || 'marcar'
  return fazer(`n-${t.chave}`, async () => {
    await api.post('/api/config/checklist-financeiro/item',
                   { tipo_chave: t.chave, texto, forma, opcoes: lista(opcoesNovas.value[t.chave]) })
    novo.value[t.chave] = ''
    opcoesNovas.value[t.chave] = ''
  }, 'Não consegui acrescentar este item.')
}
</script>

<template>
  <section class="ckfc" aria-labelledby="ckfc-titulo">
    <h2 id="ckfc-titulo" class="ckfc__titulo">Financeiro: checklist por tipo de card</h2>
    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <ul class="ckfc__tipos">
      <li v-for="t in tipos" :key="t.chave" class="ckfc__tipo" :class="{ 'ckfc__tipo--inativo': !t.ativo }">
        <button type="button" class="ckfc__porta" :aria-expanded="aberto === t.chave"
                @click="aberto = aberto === t.chave ? null : t.chave">
          <strong>{{ t.titulo }}</strong>
          <span class="ckfc__conta">{{ ativos(t).length }} {{ ativos(t).length === 1 ? 'item' : 'itens' }}</span>
        </button>

        <div v-if="aberto === t.chave" class="ckfc__corpo">
          <label class="ckfc__campo">
            <span>Título</span>
            <input class="campo__entrada" :value="t.titulo" :name="`ckfc-titulo-${t.chave}`"
                   @change="salvarTipo(t, { titulo: $event.target.value })">
          </label>
          <label class="ckfc__campo">
            <span>Palavras que dão este tipo (no título ou tipo da OS), separadas por vírgula</span>
            <input class="campo__entrada" :value="(t.palavras || []).join(', ')" :name="`ckfc-palavras-${t.chave}`"
                   @change="salvarTipo(t, { palavras: lista($event.target.value) })">
          </label>
          <label class="ckfc__campo">
            <span>Problemas do Harmonit que dão este tipo</span>
            <input class="campo__entrada" :value="(t.problemas || []).join(', ')" :name="`ckfc-problemas-${t.chave}`"
                   inputmode="numeric"
                   @change="salvarTipo(t, { problemas: lista($event.target.value).map(Number).filter((n) => n > 0) })">
          </label>
          <label class="ckfc__campo">
            <span>Nota no card</span>
            <input class="campo__entrada" :value="t.nota || ''" :name="`ckfc-nota-${t.chave}`"
                   @change="salvarTipo(t, { nota: $event.target.value })">
          </label>

          <ul class="ckfc__itens">
            <li v-for="i in t.itens" :key="i.id" class="ckfc__item" :class="{ 'ckfc__item--inativo': !i.ativo }">
              <input class="campo__entrada" :value="i.texto" :disabled="!i.ativo || salvando === `i-${i.id}`"
                     :aria-label="`Texto do item ${i.ordem} de ${t.titulo}`"
                     @change="salvarItem(i, { texto: $event.target.value })">
              <span class="ckfc__forma">{{ ROTULO_FORMA[i.forma] }}</span>
              <input v-if="i.forma === 'escolha'" class="campo__entrada" :value="(i.opcoes || []).join('; ')"
                     :disabled="!i.ativo" :aria-label="`Opções de ${i.texto}`"
                     @change="salvarItem(i, { opcoes: lista($event.target.value) })">
              <button type="button" class="botao botao--pequeno botao--fantasma"
                      :disabled="salvando === `i-${i.id}`" @click="salvarItem(i, { ativo: !i.ativo })">
                {{ i.ativo ? 'Desativar' : 'Reativar' }}
              </button>
            </li>
          </ul>

          <div class="ckfc__novo">
            <input v-model="novo[t.chave]" class="campo__entrada" :name="`ckfc-novo-${t.chave}`"
                   placeholder="+ Acrescentar item a este tipo" @keyup.enter="acrescentar(t)">
            <select v-model="formaNova[t.chave]" class="campo__entrada ckfc__curto" :aria-label="`Forma do item novo de ${t.titulo}`">
              <option :value="undefined">marcar</option>
              <option value="escolha">escolha</option>
              <option value="texto">texto</option>
            </select>
            <input v-if="formaNova[t.chave] === 'escolha'" v-model="opcoesNovas[t.chave]" class="campo__entrada"
                   placeholder="opções, separadas por ponto e vírgula">
            <button class="botao" type="button" :disabled="!String(novo[t.chave] || '').trim() || salvando === `n-${t.chave}`"
                    @click="acrescentar(t)">Acrescentar</button>
          </div>

          <button type="button" class="botao botao--pequeno botao--fantasma ckfc__desligar"
                  @click="salvarTipo(t, { ativo: !t.ativo })">
            {{ t.ativo ? 'Desligar este tipo' : 'Religar este tipo' }}
          </button>
        </div>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.ckfc { display: flex; flex-direction: column; gap: var(--e-2); }
.ckfc__titulo { margin: var(--e-4) 0 0; font-size: var(--txt-lg); }
.ckfc__tipos { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--e-2); }
.ckfc__tipo { border: 1px solid var(--borda); border-radius: var(--r-md); background: var(--superficie); overflow: hidden; }
.ckfc__tipo--inativo .ckfc__porta strong { text-decoration: line-through; opacity: .6; }
.ckfc__porta { width: 100%; display: flex; align-items: center; justify-content: space-between; gap: var(--e-3);
               padding: var(--e-3) var(--e-4); min-height: var(--altura-toque); background: none; border: 0;
               font: inherit; color: inherit; cursor: pointer; text-align: left; }
.ckfc__porta:hover { background: var(--superficie-2); }
.ckfc__conta, .ckfc__forma { font-size: var(--txt-xs); color: var(--texto-fraco); }
.ckfc__corpo { padding: 0 var(--e-4) var(--e-4); display: flex; flex-direction: column; gap: var(--e-3); }
.ckfc__campo { display: flex; flex-direction: column; gap: var(--e-1); font-size: var(--txt-sm); color: var(--texto-fraco); }
.ckfc__itens { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--e-2); }
.ckfc__item { display: flex; align-items: center; gap: var(--e-2); flex-wrap: wrap; }
.ckfc__item .campo__entrada { flex: 1 1 14rem; min-width: 0; }
.ckfc__item--inativo .campo__entrada { text-decoration: line-through; opacity: .6; }
.ckfc__novo { display: flex; gap: var(--e-2); flex-wrap: wrap; }
.ckfc__novo .campo__entrada { flex: 1 1 14rem; min-width: 0; }
.ckfc__novo .ckfc__curto { flex: 0 0 auto; }
.ckfc__desligar { align-self: flex-start; }
</style>
