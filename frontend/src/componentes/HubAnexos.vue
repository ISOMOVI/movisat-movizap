<script setup>
/* ============================================================================
   O HUB DE ANEXOS, EM MODAL -- um só para o chat interno e para a conversa do
   WhatsApp (unificado em 09/12/2026, à noite).

   🔵 Dele: *"fichas de anexos no whatsapp e interno também, o hub de anexos;
   também a partir dele, andar nas mídias, por tipo, para esquerda e direita"*
   -- e, sobre o mockup com a coluna à direita: *"se o menu não fechar, a tela
   fica espremida, talvez os anexos possam abrir em modal?"*. Decidido: modal.

   Nasceram DOIS no mesmo dia, em frentes paralelas (`HubAnexos` do interno e
   `HubAnexosConversa` do WhatsApp). Este é a junção: a fonte muda pela prop
   (`salaId` → `/api/chat/salas/{id}/anexos`, `conversaId` →
   `/api/conversas/{id}/anexos`), e as duas respostas viram a MESMA lista:
   `{ midia_id, tipo, nome, de, quando, legenda, tamanho }`.

   ⚠️ A ORDEM É DO MAIS RECENTE PARA O MAIS ANTIGO nas duas fontes (a do
   interno já vinha assim; a da conversa vem ao contrário e é virada aqui), e
   o hub abre no mais recente -- ou no anexo pedido (`inicialMidiaId`).
   Abas por tipo com a contagem (a vazia fica desligada), ‹ › e ← → dentro do
   tipo dando a volta, faixa de miniaturas, Esc e o fundo fecham.
   ⚠️ Cada arquivo vem pelo `pedirBlob` (o token vai no cabeçalho; `<img
   src="/api/...">` daria 401) e é buscado UMA vez; só o item aberto e as
   miniaturas de imagem da aba são baixados.
   ============================================================================ */
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { api, pedirBlob, ErroDeApi } from '../api/cliente.js'

const props = defineProps({
  salaId: { type: Number, default: null },
  conversaId: { type: Number, default: null },
  inicialMidiaId: { type: Number, default: null },
})
const emit = defineEmits(['fechar'])

const TIPOS = [
  { chave: 'imagem', nome: 'Imagens', icone: 'bi-image' },
  { chave: 'video', nome: 'Vídeos', icone: 'bi-camera-video' },
  { chave: 'audio', nome: 'Áudios', icone: 'bi-mic' },
  { chave: 'documento', nome: 'Documentos', icone: 'bi-file-earmark' },
  { chave: 'figurinha', nome: 'Figurinhas', icone: 'bi-emoji-smile' },
]
const COM_MINIATURA = ['imagem', 'figurinha']

const itens = ref([])
const tipo = ref('imagem')
const pos = ref(0)
const carregando = ref(true)
const erro = ref('')
const urls = reactive({})   // midia_id -> object URL ('' = em andamento, null = falhou)

const contagem = computed(() => {
  const c = {}
  for (const x of itens.value) c[x.tipo] = (c[x.tipo] || 0) + 1
  return c
})
/* A aba de figurinhas só aparece onde elas existem (a conversa do WhatsApp,
   ou uma sala que tenha alguma): aba sempre vazia é ruído. */
const abas = computed(() => TIPOS.filter((t) =>
  t.chave !== 'figurinha' || props.conversaId || contagem.value.figurinha))
const doTipo = computed(() => itens.value.filter((x) => x.tipo === tipo.value))
const atual = computed(() => doTipo.value[pos.value] || null)

/* As duas respostas viram a mesma forma. */
function normalizar(r) {
  if (props.salaId) {
    return (r?.itens || []).map((x) => ({
      chave: `m${x.mensagem_id}`, midia_id: x.midia_id, tipo: x.tipo, nome: x.nome || '',
      de: x.autor || '', quando: x.criada_em, legenda: '', tamanho: x.tamanho || null,
    }))
  }
  return (r?.anexos || []).map((x) => ({
    chave: `a${x.midia_id}`, midia_id: x.midia_id, tipo: x.tipo, nome: x.nome || '',
    de: x.de || '', quando: x.quando, legenda: x.legenda || '', tamanho: x.tamanho || null,
  })).reverse()
}

async function carregarUrl(item) {
  if (!item || urls[item.midia_id] !== undefined) return
  urls[item.midia_id] = ''
  try {
    urls[item.midia_id] = URL.createObjectURL(await pedirBlob(`/api/midia/${item.midia_id}/ver`))
  } catch {
    urls[item.midia_id] = null
  }
}

function escolherTipo(chave) {
  tipo.value = chave
  pos.value = 0
}

function irPara(i) {
  const n = doTipo.value.length
  if (!n) return
  pos.value = (i + n) % n
}
const andar = (passo) => irPara(pos.value + passo)

async function baixar(item) {
  try {
    const blob = await pedirBlob(`/api/midia/${item.midia_id}`)
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = item.nome || `midia-${item.midia_id}`
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(a.href), 1000)
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui baixar o arquivo.'
  }
}

function tecla(e) {
  if (e.key === 'Escape') { e.preventDefault(); emit('fechar') }
  else if (e.key === 'ArrowRight') { e.preventDefault(); andar(1) }
  else if (e.key === 'ArrowLeft') { e.preventDefault(); andar(-1) }
}

function quando(iso) {
  return iso ? new Date(iso).toLocaleString('pt-BR', {
    day: '2-digit', month: '2-digit', year: '2-digit', hour: '2-digit', minute: '2-digit' }) : ''
}
function tamanho(b) {
  if (!b) return ''
  if (b < 1024 * 1024) return `${Math.max(1, Math.round(b / 1024))} KB`
  return `${(b / 1024 / 1024).toFixed(1)} MB`
}
function icone(t) {
  return (TIPOS.find((x) => x.chave === t) || {}).icone || 'bi-file-earmark'
}

watch([atual, tipo], () => {
  carregarUrl(atual.value)
  if (COM_MINIATURA.includes(tipo.value)) doTipo.value.slice(0, 60).forEach(carregarUrl)
})

onMounted(async () => {
  window.addEventListener('keydown', tecla)
  const rota = props.salaId
    ? `/api/chat/salas/${props.salaId}/anexos`
    : `/api/conversas/${props.conversaId}/anexos`
  try {
    itens.value = normalizar(await api.get(rota))
    const alvo = props.inicialMidiaId && itens.value.find((x) => x.midia_id === props.inicialMidiaId)
    if (alvo) {
      tipo.value = alvo.tipo
      pos.value = doTipo.value.indexOf(alvo)
    } else {
      const primeiro = TIPOS.find((t) => contagem.value[t.chave])
      if (primeiro) tipo.value = primeiro.chave
      pos.value = 0
    }
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : (e?.message || 'Não consegui ler os anexos.')
  } finally {
    carregando.value = false
  }
})

onUnmounted(() => {
  window.removeEventListener('keydown', tecla)
  for (const u of Object.values(urls)) if (u) URL.revokeObjectURL(u)
})
</script>

<template>
  <div class="hub__fundo" @click.self="emit('fechar')">
    <section class="hub" role="dialog" aria-modal="true" aria-label="Anexos da conversa">
      <header class="hub__topo">
        <h2 class="hub__titulo">Anexos</h2>
        <span class="hub__total">{{ itens.length }} nesta conversa</span>
        <button type="button" class="botao botao--fantasma botao--pequeno" aria-label="Fechar"
                @click="emit('fechar')">
          <i class="bi bi-x-lg" aria-hidden="true"></i>
        </button>
      </header>

      <nav class="hub__abas" role="tablist">
        <button v-for="t in abas" :key="t.chave" type="button" role="tab" class="hub__aba"
                :class="{ 'hub__aba--ativa': tipo === t.chave }" :aria-selected="tipo === t.chave"
                :disabled="!contagem[t.chave]" @click="escolherTipo(t.chave)">
          <i class="bi" :class="t.icone" aria-hidden="true"></i>
          {{ t.nome }} <span class="hub__qtd">{{ contagem[t.chave] || 0 }}</span>
        </button>
      </nav>

      <p v-if="carregando" class="hub__vazio">Lendo…</p>
      <p v-else-if="erro" class="aviso aviso--erro">{{ erro }}</p>
      <p v-else-if="!itens.length" class="hub__vazio">Nenhum anexo nesta conversa.</p>
      <p v-else-if="!atual" class="hub__vazio">Nenhum anexo deste tipo.</p>

      <template v-else>
        <div class="hub__palco">
          <button type="button" class="hub__seta hub__seta--esq" aria-label="Anterior"
                  :disabled="doTipo.length < 2" @click="andar(-1)">
            <i class="bi bi-chevron-left" aria-hidden="true"></i>
          </button>
          <template v-if="urls[atual.midia_id]">
            <img v-if="COM_MINIATURA.includes(atual.tipo)" :src="urls[atual.midia_id]"
                 class="hub__midia" :alt="atual.legenda || atual.nome || 'anexo'" />
            <video v-else-if="atual.tipo === 'video'" :src="urls[atual.midia_id]"
                   class="hub__midia" controls></video>
            <audio v-else-if="atual.tipo === 'audio'" :src="urls[atual.midia_id]" controls
                   class="hub__audio"></audio>
            <div v-else class="hub__doc">
              <i class="bi bi-file-earmark-text" aria-hidden="true"></i>
            </div>
          </template>
          <p v-else-if="urls[atual.midia_id] === null" class="hub__aviso">Arquivo indisponível.</p>
          <p v-else class="hub__aviso">Abrindo…</p>
          <button type="button" class="hub__seta hub__seta--dir" aria-label="Próximo"
                  :disabled="doTipo.length < 2" @click="andar(1)">
            <i class="bi bi-chevron-right" aria-hidden="true"></i>
          </button>
        </div>

        <div class="hub__legenda">
          <span class="hub__nome">{{ atual.nome || 'arquivo' }}</span>
          <span class="hub__meta">
            {{ atual.de }}<template v-if="atual.de && atual.quando"> · </template>{{ quando(atual.quando) }}
            <template v-if="atual.tamanho"> · {{ tamanho(atual.tamanho) }}</template>
          </span>
          <span class="hub__pos">{{ pos + 1 }} de {{ doTipo.length }}</span>
          <button type="button" class="botao botao--contorno botao--pequeno" @click="baixar(atual)">
            <i class="bi bi-download" aria-hidden="true"></i> Baixar
          </button>
        </div>
        <p v-if="atual.legenda" class="hub__texto">{{ atual.legenda }}</p>

        <div class="hub__faixa">
          <button v-for="(x, i) in doTipo" :key="x.chave" type="button" class="hub__mini"
                  :class="{ 'hub__mini--ativa': i === pos }" :aria-label="x.nome || `anexo ${i + 1}`"
                  @click="irPara(i)">
            <img v-if="COM_MINIATURA.includes(x.tipo) && urls[x.midia_id]" :src="urls[x.midia_id]" alt="" />
            <i v-else class="bi" :class="icone(x.tipo)" aria-hidden="true"></i>
          </button>
        </div>
      </template>
    </section>
  </div>
</template>

<style scoped>
.hub__fundo {
  position: fixed;
  inset: 0;
  z-index: var(--z-modal);
  background: rgba(15, 23, 42, 0.55);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: var(--e-5);
}
.hub {
  width: min(1000px, 100%);
  max-height: 100%;
  display: flex;
  flex-direction: column;
  gap: var(--e-3);
  padding: var(--e-5);
  background: var(--superficie);
  color: var(--texto);
  border-radius: var(--r-lg);
  box-shadow: var(--sombra-2);
  overflow: auto;
}
.hub__topo { display: flex; align-items: center; gap: var(--e-3); }
.hub__titulo { margin: 0; font-size: var(--txt-lg); font-weight: var(--peso-forte); flex: 1; }
.hub__total { font-size: var(--txt-sm); color: var(--texto-fraco); }
.hub__abas { display: flex; gap: var(--e-2); flex-wrap: wrap; }
.hub__aba {
  height: 32px;
  padding: 0 var(--e-3);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-full);
  background: var(--superficie);
  color: var(--texto);
  font-size: var(--txt-sm);
  display: inline-flex;
  align-items: center;
  gap: var(--e-1);
  cursor: pointer;
}
.hub__aba:disabled { opacity: .45; cursor: default; }
.hub__aba--ativa {
  border-color: var(--acento);
  background: var(--acento-suave);
  color: var(--acento-texto);
  font-weight: var(--peso-forte);
}
.hub__qtd { opacity: 0.8; }
.hub__vazio { margin: 0; padding: var(--e-6) 0; text-align: center; color: var(--texto-fraco); }
.hub__palco {
  position: relative;
  min-height: 320px;
  max-height: 60vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--texto);
  border-radius: var(--r-md);
  overflow: hidden;
}
.hub__midia { max-width: 100%; max-height: 60vh; object-fit: contain; }
.hub__audio { width: min(520px, 80%); }
.hub__aviso { margin: 0; color: var(--superficie); font-size: var(--txt-sm); opacity: .8; }
/* Ícone, não texto: tamanho de desenho em px de propósito (ver a varredura
   dos 26 px de 09/12). */
.hub__doc { color: var(--superficie); font-size: 72px; opacity: 0.8; }
.hub__seta {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  width: 44px;
  height: 44px;
  border: 0;
  border-radius: var(--r-full);
  background: var(--superficie);
  color: var(--texto);
  font-size: var(--txt-lg);
  cursor: pointer;
  z-index: 1;
}
.hub__seta:disabled { opacity: 0.4; cursor: default; }
.hub__seta--esq { left: var(--e-3); }
.hub__seta--dir { right: var(--e-3); }
.hub__legenda { display: flex; align-items: center; gap: var(--e-3); flex-wrap: wrap; }
.hub__nome { font-weight: var(--peso-forte); overflow-wrap: anywhere; }
.hub__meta { color: var(--texto-fraco); font-size: var(--txt-sm); flex: 1; }
.hub__pos { color: var(--texto-fraco); font-size: var(--txt-sm); font-variant-numeric: tabular-nums; }
.hub__texto { margin: 0; font-size: var(--txt-sm); }
.hub__faixa {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(72px, 1fr));
  gap: var(--e-2);
}
.hub__mini {
  aspect-ratio: 1;
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-sm);
  background: var(--superficie-2);
  color: var(--texto-fraco);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  cursor: pointer;
  padding: 0;
}
.hub__mini img { width: 100%; height: 100%; object-fit: cover; }
.hub__mini--ativa { border: 2px solid var(--acento); }
</style>
