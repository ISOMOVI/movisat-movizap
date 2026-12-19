<script setup>
/* ============================================================================
   GERAR VENDA (18/12) — o chamado "Compra de equipamento" vira OS de venda.
   ----------------------------------------------------------------------------
   🔵 Dele (item 30 d, mockup aprovado): *"Gerar Venda" usa a função do FPSL e
   segue o mesmo modal de etapas da manutenção sem termo*. Os quatro passos do
   mockup: 1. Ler o PDF da venda · 2. Conferir cliente e itens · 3. Abrir a OS
   de venda · 4. Criar o card "Venda de Equipamento".
   🚨 A REGRA É A DO FPSL (perfil "Venda" da tela Operações): leitura do PDF,
   um item por venda, conferência do cliente por documento, prévia e geração
   com confirmação. O servidor (`movizap/venda_equipamento.py`) só repassa.
   ⚠️ O desenho copia o do "Gerar OS" (`GerarOsDoChamado.vue`) com nomes
   próprios: o estilo de lá é `scoped`, e reusar o nome daria marcação sem
   estilo.
   ============================================================================ */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { api, ErroDeApi } from '../api/cliente.js'

const props = defineProps({ card: { type: Object, required: true } })
const emit = defineEmits(['fechar', 'gerada'])

const BASE = `/api/paineis/operacao/chamado/${props.card.id}/gerar-venda`
const PASSOS = ['Ler o PDF da venda', 'Conferir cliente e itens',
                'Abrir a OS de venda', 'Criar o card "Venda de Equipamento"']

const passo = ref(1)
const ocupado = ref(false)
const erro = ref('')
const lido = ref(null)
const previa = ref(null)
const perguntandoGerar = ref(false)
const resultado = ref(null)

const venda = computed(() => lido.value?.venda || {})
const cliente = computed(() => lido.value?.cliente || null)
const produto = computed(() => venda.value.produto || null)
const podeConferir = computed(() => !!(cliente.value && cliente.value.harmonit
  && produto.value && produto.value.id && venda.value.numero))
const escolha = computed(() => ({
  cliente_id: cliente.value?.harmonit?.id,
  produto_servico_id: produto.value?.id,
  numero: String(venda.value.numero || ''),
  item: venda.value.item || {},
}))

function mensagem(e, padrao) {
  return e instanceof ErroDeApi ? e.message : padrao
}

async function ler() {
  ocupado.value = true
  erro.value = ''
  try {
    lido.value = await api.get(BASE)
    passo.value = 2
  } catch (e) {
    erro.value = mensagem(e, 'Não consegui ler o PDF da venda.')
  } finally {
    ocupado.value = false
  }
}

async function conferirPrevia() {
  ocupado.value = true
  erro.value = ''
  try {
    previa.value = await api.post(BASE + '/previa', escolha.value)
    passo.value = 3
  } catch (e) {
    erro.value = mensagem(e, 'O FPSL recusou a prévia.')
  } finally {
    ocupado.value = false
  }
}

async function gerar() {
  ocupado.value = true
  erro.value = ''
  try {
    resultado.value = await api.post(BASE + '/gerar', escolha.value)
    perguntandoGerar.value = false
    passo.value = 4
    if ((resultado.value.os_geradas || []).length) emit('gerada', resultado.value)
  } catch (e) {
    erro.value = mensagem(e, 'O FPSL não gerou a OS de venda.')
  } finally {
    ocupado.value = false
  }
}

function aoTeclar(e) {
  if (e.key !== 'Escape' || ocupado.value) return
  e.preventDefault()
  emit('fechar')
}
onMounted(() => { document.addEventListener('keydown', aoTeclar); ler() })
onBeforeUnmount(() => document.removeEventListener('keydown', aoTeclar))

const descricoes = computed(() => (previa.value?.operacoes || []).map((o) => o.descricao).filter(Boolean))
const avisosDaPrevia = computed(() => previa.value?.avisos || [])
</script>

<template>
  <Teleport to="body">
    <div class="modal modal--gerar-venda" role="dialog" aria-modal="true"
         aria-label="Gerar venda do chamado" @click.self="ocupado || emit('fechar')">
      <div class="modal__caixa gv__caixa">
        <header class="gv__topo">
          <h2 class="modal__titulo">Gerar Venda do chamado #{{ card.id }}</h2>
          <ol class="gv__passos">
            <li v-for="(t, i) in PASSOS" :key="t"
                :class="{ 'gv__passo--atual': passo === i + 1 }">{{ i + 1 }}. {{ t }}</li>
          </ol>
        </header>

        <div class="gv__corpo">
          <p v-if="passo === 1 && ocupado" class="gv__recado" role="status">Lendo o PDF da venda…</p>

          <!-- 2. CONFERIR CLIENTE E ITENS -->
          <section v-if="passo >= 2 && lido" aria-label="Conferir cliente e itens">
            <div class="gv__grade">
              <div class="gv__bloco">
                <h3 class="gv__subtitulo">O PDF da venda</h3>
                <p><strong>Venda</strong> {{ venda.numero || '—' }}<template v-if="venda.data"> · {{ venda.data }}</template></p>
                <p v-if="venda.item"><strong>Item</strong> {{ venda.item.quantidade }} ×
                  {{ venda.item.codigo }} {{ venda.item.descricao }}</p>
                <p><strong>Produto no Harmonit</strong>
                  {{ produto ? `${produto.codigo} ${produto.descricao}` : 'não casou' }}</p>
                <p class="gv__recado">Arquivo: {{ lido.pdf.nome }}</p>
              </div>
              <div class="gv__bloco">
                <h3 class="gv__subtitulo">Cliente</h3>
                <p><strong>Documento</strong> {{ venda.cliente_documento || '—' }}</p>
                <p><strong>Harmonit:</strong> {{ cliente && cliente.harmonit ? cliente.harmonit.nome : 'não encontrado' }}</p>
                <p><strong>WESO:</strong> {{ cliente && cliente.weso ? cliente.weso.nome : 'não encontrado' }}</p>
                <p v-if="cliente && cliente.recado" class="gv__recado">{{ cliente.recado }}</p>
              </div>
              <div class="gv__bloco">
                <h3 class="gv__subtitulo">O que o cliente pediu</h3>
                <p v-for="(r, i) in lido.pedido" :key="i"><strong>{{ r.rotulo }}</strong> {{ r.valor }}</p>
              </div>
            </div>
            <ul v-if="venda.avisos.length" class="aviso aviso--atencao gv__avisos">
              <li v-for="(a, i) in venda.avisos" :key="i">{{ a }}</li>
            </ul>
            <p v-if="!produto" class="aviso aviso--atencao">
              O código do item não casou com um produto do Harmonit. Gere esta venda pela
              tela Operações do FPSL, onde o produto se escolhe na mão.</p>
            <p v-else-if="!cliente || !cliente.harmonit" class="aviso aviso--atencao">
              O cliente do PDF não foi achado no Harmonit pelo documento.</p>
          </section>

          <!-- 3. ABRIR A OS DE VENDA -->
          <section v-if="passo >= 3 && previa" aria-label="Abrir a OS de venda" class="gv__previa">
            <h3 class="gv__subtitulo">A OS que será gravada</h3>
            <p v-for="(d, i) in descricoes" :key="i" class="gv__descricao">{{ d }}</p>
            <ul v-if="avisosDaPrevia.length" class="gv__lista">
              <li v-for="(a, i) in avisosDaPrevia" :key="i">{{ a }}</li>
            </ul>
            <div v-if="perguntandoGerar && !resultado" class="gv__pergunta">
              <p>Gravar a OS de venda no Harmonit?</p>
              <span class="gv__linha">
                <button class="botao" type="button" data-e="gv-confirmar" :disabled="ocupado"
                        @click="gerar">Gerar OS de venda</button>
                <button class="botao botao--fantasma" type="button" :disabled="ocupado"
                        @click="perguntandoGerar = false">Cancelar</button>
              </span>
            </div>
          </section>

          <!-- 4. RESULTADO -->
          <section v-if="resultado" aria-label="Resultado" class="gv__resultado" role="status">
            <template v-if="(resultado.os_geradas || []).length">
              <p class="aviso aviso--ok">OS de venda {{ resultado.os_geradas.join(', ') }} aberta em
                "Pendente de ação da Movisat".</p>
              <p v-if="resultado.card_financeiro">Card "Venda de Equipamento" criado na Nova solicitação do Financeiro.</p>
              <p v-else class="aviso aviso--erro">A OS nasceu, mas o card do Financeiro não foi criado.</p>
              <p v-if="resultado.chamado_finalizado">Chamado finalizado como "Virou OS".</p>
            </template>
            <p v-else class="aviso aviso--erro">O FPSL não criou a OS.
              <template v-for="(c, i) in resultado.criadas || []" :key="i"> {{ c.erro || '' }}</template></p>
          </section>

          <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
        </div>

        <footer class="modal__acoes gv__rodape">
          <button v-if="passo === 1 && !ocupado" class="botao" type="button" @click="ler">Ler de novo</button>
          <button v-if="passo === 2" class="botao" type="button" data-e="gv-previa"
                  :disabled="ocupado || !podeConferir" @click="conferirPrevia">Conferir prévia</button>
          <template v-if="passo === 3 && !resultado">
            <button class="botao botao--fantasma" type="button" :disabled="ocupado"
                    @click="passo = 2">Voltar</button>
            <button class="botao" type="button" data-e="gv-gerar"
                    :disabled="ocupado || perguntandoGerar || previa.pode_gerar === false"
                    @click="perguntandoGerar = true">Gerar OS de venda</button>
          </template>
          <button class="botao botao--fantasma" type="button" :disabled="ocupado"
                  @click="emit('fechar')">{{ resultado ? 'Fechar' : 'Cancelar' }}</button>
        </footer>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
/* Por cima do card do chamado (+5) e abaixo do aviso do disparo (+30), como o Gerar OS. */
.modal--gerar-venda { z-index: calc(var(--z-modal, 50) + 20); }
.gv__caixa {
  width: min(860px, 100%);
  max-width: min(860px, 100%);
  max-height: min(90vh, 900px);
  display: flex;
  flex-direction: column;
  padding: 0;
  overflow: hidden;
}
.gv__topo { padding: var(--e-4) var(--e-5) var(--e-2); border-bottom: 1px solid var(--borda); }
.gv__passos {
  display: flex; flex-wrap: wrap; gap: var(--e-2) var(--e-4);
  margin: 0; padding: 0; list-style: none;
  font-size: var(--txt-sm); color: var(--texto-fraco);
}
.gv__passo--atual { color: var(--acento); font-weight: var(--peso-forte); }
.gv__corpo { flex: 1 1 auto; overflow-y: auto; padding: var(--e-4) var(--e-5); min-width: 0; }
.gv__rodape { padding: var(--e-3) var(--e-5); border-top: 1px solid var(--borda); margin-top: 0; }
.gv__linha { display: flex; flex-wrap: wrap; gap: var(--e-2); align-items: center; }
.gv__grade { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: var(--e-3); }
.gv__bloco { min-width: 0; overflow-wrap: anywhere; }
.gv__bloco p { margin: 0 0 var(--e-1); }
.gv__subtitulo { margin: 0 0 var(--e-2); font-size: var(--txt-sm); color: var(--texto-fraco);
                 text-transform: uppercase; letter-spacing: .04em; }
.gv__recado { color: var(--texto-fraco); font-size: var(--txt-sm); }
.gv__avisos { margin: var(--e-3) 0 0; padding-left: var(--e-5); }
.gv__previa { margin-top: var(--e-4); }
.gv__descricao { margin: 0 0 var(--e-2); overflow-wrap: anywhere; }
.gv__lista { margin: 0 0 var(--e-2); padding-left: var(--e-5); font-size: var(--txt-sm); }
.gv__pergunta {
  margin-top: var(--e-3); padding: var(--e-3);
  border: 1px solid var(--borda); border-radius: var(--r-sm);
}
.gv__pergunta p { margin: 0 0 var(--e-2); }
.gv__resultado { margin-top: var(--e-3); }
.gv__resultado p { margin: 0 0 var(--e-2); }
</style>
