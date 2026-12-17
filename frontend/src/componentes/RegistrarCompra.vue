<script setup>
/* ============================================================================
   REGISTRAR COMPRA — o botão final do card na coluna "Comprado" (15/12/2026).

   🔵 Dele, 15/12: *"para a coluna de comprado e botão final de vincular a
   compra a qual item do inventário, adicionar comprovante e depois entra como
   gasto no financeiro e entra no estoque de compras como registro e por fim
   como saldo"*.

   Três etapas: O quê · Comprovante · Conferir e gravar. Gravar cria a compra
   no Estoque e lança o gasto no Financeiro; o saldo entra no "Receber" da tela
   Estoque › Compras.
   🚨 Gasto que não sai fica DITO: a compra mostra a frase do Financeiro e o
   botão "Tentar o gasto de novo". Nunca "lançado" sem o número do gasto.
   · Dinheiro vai em centavos inteiros (`util/dinheiro.js`).
   🆕 16/12 (dele: "ok"): SEM CARD é a "Nova compra" direto pelo Estoque (EST_1.2) -- o mesmo
   passo a passo, gravando em `/api/estoque/compras`. E o item que o pedido já trouxe
   (campo "Item do inventário" do formulário de sugestão) nasce escolhido.
   ============================================================================ */
import { computed, onMounted, reactive, ref } from 'vue'

import { api, enviarFormulario, ErroDeApi } from '../api/cliente.js'
import { paraReais } from '../util/dinheiro.js'

const props = defineProps({ card: { type: Object, default: null } })
const emit = defineEmits(['fechar', 'registrada'])

const rota = computed(() => (props.card ? `/api/paineis/compras/card/${props.card.id}/compra` : '/api/estoque/compras'))
const rotaDosDados = computed(() => (props.card ? rota.value : '/api/estoque/compras/nova'))
const dados = ref(null)
const compra = ref(null)
const passo = ref(1)
const ocupado = ref(false)
const erro = ref('')
const arquivo = ref(null)
const busca = ref('')
const hoje = new Date().toISOString().slice(0, 10)
const f = reactive({ comItem: true, item_id: '', descricao: '', quantidade: '1', valor: '', fornecedor: '', data: hoje,
  categoria: '', centro_custo: '', forma_pagamento: '' })

const textoDoErro = (e, padrao) => (e instanceof ErroDeApi ? e.message : padrao)
const din = (c) => 'R$ ' + paraReais(c)
const itens = computed(() => {
  const q = busca.value.trim().toLowerCase()
  return ((dados.value && dados.value.itens) || []).filter((i) => !q || (i.codigo + ' ' + i.nome).toLowerCase().includes(q))
})
const item = computed(() => ((dados.value && dados.value.itens) || []).find((i) => i.id === f.item_id) || null)
/* 🚨 LEITURA pt-BR ESTRITA E SEM FLOAT. `paraCentavos` (util/dinheiro.js) lê "1.000" como R$ 1,00 -- é o
   formato canônico de lá. Aqui quem digita é o comprador, em reais: "1.000" é mil, "1234,56" e
   "1.234,56" valem, e "12.5" ou "1,234" são RECUSADOS (undefined), nunca adivinhados. */
function centavosDe(texto) {
  let t = String(texto ?? '').replace(/\s|R\$/g, '')
  if (!t) return null
  if (/^\d{1,3}(\.\d{3})+(,\d{1,2})?$/.test(t)) t = t.replace(/\./g, '')
  if (!/^\d+(,\d{1,2})?$/.test(t)) return undefined
  const [inteiro, decimal = ''] = t.split(',')
  return Number(inteiro) * 100 + Number((decimal + '00').slice(0, 2))
}
const centavos = computed(() => centavosDe(f.valor))
const falta = computed(() => {
  if (passo.value === 1) {
    if (f.comItem && !f.item_id) return 'Escolha o item, ou marque “Sem item de estoque”.'
    if (!f.descricao.trim()) return 'Escreva a descrição.'
    if (!/^[1-9]\d*$/.test(String(f.quantidade).trim())) return 'Quantidade: número inteiro maior que zero.'
    if (!centavos.value || centavos.value <= 0) return 'Informe o valor total (ex.: 1234,56).'
    if (!f.fornecedor.trim()) return 'Informe o fornecedor.'
    if (!f.data || f.data > hoje) return 'Informe a data da compra (até hoje).'
    if (!f.categoria || !f.centro_custo) return 'Escolha a categoria e o centro de custo do gasto.'
  }
  if (passo.value === 2 && !arquivo.value) return 'Anexe o comprovante (nota ou recibo).'
  return ''
})
const classeEtapa = (n) => ({ 'op__secao--aberta': n === passo.value, 'op__secao--pronta': n < passo.value, 'op__secao--trancada': n > passo.value })

async function rodar(fn, padrao) {
  ocupado.value = true
  erro.value = ''
  try { await fn() } catch (e) { erro.value = textoDoErro(e, padrao) } finally { ocupado.value = false }
}
onMounted(() => rodar(async () => {
  dados.value = await api.get(rotaDosDados.value)
  compra.value = dados.value.compra
  const p = dados.value.pedido || {}
  f.descricao = (p.justificativa || '').slice(0, 300)
  const doPedido = p.item_codigo && (dados.value.itens || []).find((i) => i.codigo === p.item_codigo)
  if (doPedido) f.item_id = doPedido.id
  const o = dados.value.opcoes || {}
  if ((o.centros_custo || []).length === 1) f.centro_custo = o.centros_custo[0]
}, 'Não consegui abrir o registro da compra.'))

function aoEscolherArquivo(e) { arquivo.value = (e.target.files && e.target.files[0]) || null }
function aoMudarTipo() { if (!f.comItem) f.item_id = '' }

async function gravar() {
  const corpo = new FormData()
  corpo.append('descricao', f.descricao.trim())
  corpo.append('fornecedor', f.fornecedor.trim())
  corpo.append('quantidade', String(f.quantidade).trim())
  corpo.append('valor_total_centavos', String(centavos.value))
  corpo.append('data', f.data)
  corpo.append('categoria', f.categoria)
  corpo.append('centro_custo', f.centro_custo)
  corpo.append('forma_pagamento', f.forma_pagamento || '')
  corpo.append('item_id', f.comItem && f.item_id ? String(f.item_id) : '')
  corpo.append('comprovante', arquivo.value)
  await rodar(async () => {
    compra.value = await enviarFormulario(rota.value, corpo)
    emit('registrada', compra.value)
  }, 'Não consegui registrar a compra.')
}
async function tentarGasto() {
  await rodar(async () => {
    compra.value = await api.post(`/api/estoque/compras/${compra.value.id}/gasto`)
    emit('registrada', compra.value)
  }, 'Não consegui lançar o gasto.')
}
</script>

<template>
  <Teleport to="body">
    <div class="modal rc" role="dialog" aria-modal="true" aria-label="Registrar compra" @click.self="emit('fechar')">
      <div class="modal__caixa rc__caixa">
        <header class="rc__topo"><h2 class="modal__titulo">{{ compra ? 'Compra #' + compra.id : (card ? 'Registrar compra' : 'Nova compra') }}<template v-if="card"> · card #{{ card.id }}</template></h2></header>

        <div class="rc__corpo">
          <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
          <p v-if="!dados && !erro" class="apagado">Carregando…</p>

          <!-- A COMPRA JÁ REGISTRADA -->
          <div v-if="compra" class="rc__feita" data-e="feita">
            <dl class="rc__dados">
              <dt>Item</dt><dd><template v-if="compra.item_codigo"><span class="os__mono">{{ compra.item_codigo }}</span> · {{ compra.item_nome }}</template><template v-else>Sem item de estoque</template></dd>
              <dt>Descrição</dt><dd>{{ compra.descricao }}</dd>
              <dt>Quantidade</dt><dd>{{ compra.quantidade }}</dd>
              <dt>Valor total</dt><dd>{{ din(compra.valor_total_centavos) }}</dd>
              <dt>Fornecedor</dt><dd>{{ compra.fornecedor }}</dd>
              <dt>Data</dt><dd>{{ compra.data }}</dd>
              <dt>Comprovante</dt><dd>{{ compra.comprovante_nome }}</dd>
              <dt>Gasto no Financeiro</dt>
              <dd v-if="compra.gasto_id"><span class="os__selo os__selo--ok">gasto nº {{ compra.gasto_id }}</span></dd>
              <dd v-else><span class="os__selo os__selo--erro">não lançado</span> {{ compra.gasto_erro }}</dd>
              <dt>Estoque</dt>
              <dd v-if="compra.situacao === 'recebida'"><span class="os__selo os__selo--ok">recebida</span></dd>
              <dd v-else-if="compra.situacao === 'sem_item'">—</dd>
              <dd v-else><span class="os__selo os__selo--aviso">a receber</span> <a href="/estoque/compras">Abrir Estoque › Compras</a></dd>
            </dl>
          </div>

          <!-- O PASSO A PASSO -->
          <div v-else-if="dados" class="op rc__op">
            <div class="op__secao" :class="classeEtapa(1)">
              <button type="button" class="op__cab" @click="passo > 1 && (passo = 1)"><span class="op__marca">{{ passo > 1 ? '✓' : 1 }}</span><span class="op__nome">O quê</span>
                <span v-if="passo > 1" class="op__valor">{{ item ? item.codigo + ' · ' + item.nome : 'Sem item de estoque' }} · {{ f.quantidade }} × total {{ din(centavos) }} · {{ f.fornecedor }}</span></button>
              <div v-if="passo === 1" class="op__painel">
                <div class="rc__tipo" role="radiogroup" aria-label="Tipo da compra">
                  <label class="os__marca"><input v-model="f.comItem" type="radio" name="rc-tipo" :value="true" @change="aoMudarTipo"> Item do inventário</label>
                  <label class="os__marca"><input v-model="f.comItem" type="radio" name="rc-tipo" :value="false" @change="aoMudarTipo"> Sem item de estoque</label>
                </div>
                <div v-if="f.comItem" class="os__grade">
                  <label class="os__campo">Buscar item<input v-model="busca" type="search" name="rc-busca" placeholder="código ou nome"></label>
                  <label class="os__campo os__campo--dois">Item<select v-model="f.item_id" name="rc-item"><option value="" disabled>escolha</option><option v-for="i in itens" :key="i.id" :value="i.id">{{ i.codigo }} · {{ i.nome }}</option></select></label>
                </div>
                <div class="os__grade">
                  <label class="os__campo os__campo--inteiro">Descrição<input v-model="f.descricao" type="text" name="rc-descricao" maxlength="300"></label>
                  <label class="os__campo">Quantidade<input v-model="f.quantidade" type="number" name="rc-quantidade" min="1" step="1"></label>
                  <label class="os__campo">Valor total (R$)<input v-model="f.valor" type="text" name="rc-valor" inputmode="decimal" placeholder="1234,56"></label>
                  <label class="os__campo">Fornecedor<input v-model="f.fornecedor" type="text" name="rc-fornecedor" maxlength="200"></label>
                  <label class="os__campo">Data da compra<input v-model="f.data" type="date" name="rc-data" :max="hoje"></label>
                  <label class="os__campo">Categoria do gasto<select v-model="f.categoria" name="rc-categoria"><option value="" disabled>escolha</option><option v-for="c in dados.opcoes.categorias" :key="c" :value="c">{{ c }}</option></select></label>
                  <label class="os__campo">Centro de custo<select v-model="f.centro_custo" name="rc-centro"><option value="" disabled>escolha</option><option v-for="c in dados.opcoes.centros_custo" :key="c" :value="c">{{ c }}</option></select></label>
                  <label class="os__campo">Forma de pagamento<select v-model="f.forma_pagamento" name="rc-forma"><option value="">—</option><option v-for="c in dados.opcoes.formas_pagamento" :key="c" :value="c">{{ c }}</option></select></label>
                </div>
              </div>
            </div>
            <div class="op__secao" :class="classeEtapa(2)">
              <button type="button" class="op__cab" @click="passo > 2 && (passo = 2)"><span class="op__marca">{{ passo > 2 ? '✓' : 2 }}</span><span class="op__nome">Comprovante</span><span v-if="passo > 2" class="op__valor">{{ arquivo && arquivo.name }}</span></button>
              <div v-if="passo === 2" class="op__painel">
                <label class="os__campo">Nota ou recibo<input type="file" name="rc-comprovante" @change="aoEscolherArquivo"></label>
                <p v-if="arquivo" class="op__dim">{{ arquivo.name }}</p>
              </div>
            </div>
            <div class="op__secao" :class="classeEtapa(3)">
              <button type="button" class="op__cab"><span class="op__marca">3</span><span class="op__nome">Conferir e gravar</span></button>
              <div v-if="passo === 3" class="op__painel">
                <dl class="rc__dados" data-e="conferir">
                  <dt>Item</dt><dd><template v-if="item"><span class="os__mono">{{ item.codigo }}</span> · {{ item.nome }}</template><template v-else>Sem item de estoque</template></dd>
                  <dt>Descrição</dt><dd>{{ f.descricao }}</dd>
                  <dt>Quantidade</dt><dd>{{ f.quantidade }}</dd>
                  <dt>Valor total</dt><dd>{{ din(centavos) }}</dd>
                  <dt>Fornecedor</dt><dd>{{ f.fornecedor }}</dd>
                  <dt>Data</dt><dd>{{ f.data }}</dd>
                  <dt>Gasto</dt><dd>{{ f.categoria }} · {{ f.centro_custo }}{{ f.forma_pagamento ? ' · ' + f.forma_pagamento : '' }}</dd>
                  <dt>Comprovante</dt><dd>{{ arquivo && arquivo.name }}</dd>
                </dl>
              </div>
            </div>
          </div>
        </div>

        <footer class="rc__rodape">
          <template v-if="compra">
            <button v-if="!compra.gasto_id && compra.situacao !== 'anulada'" type="button" class="botao botao--primario" data-e="tentar-gasto" :disabled="ocupado" @click="tentarGasto">Tentar o gasto de novo</button>
          </template>
          <template v-else-if="dados">
            <button type="button" class="botao botao--contorno" :disabled="passo === 1 || ocupado" @click="passo--">Voltar</button>
            <span class="rc__dica">{{ falta }}</span>
            <button v-if="passo < 3" type="button" class="botao botao--primario" data-e="avancar" :disabled="!!falta" @click="passo++">Avançar</button>
            <button v-else type="button" class="botao botao--primario" data-e="gravar" :disabled="ocupado" @click="gravar">Registrar compra</button>
          </template>
          <button type="button" class="botao botao--fantasma" @click="emit('fechar')">{{ compra ? 'Fechar' : 'Cancelar' }}</button>
        </footer>
      </div>
    </div>
  </Teleport>
</template>

<style scoped src="../telas/operacional/os.css"></style>
<style scoped>
/* Por cima do card (+5) e abaixo do aviso do disparo (+30): a mesma camada do Gerar OS. */
.rc { z-index: calc(var(--z-modal, 50) + 20); }
.rc__caixa { width: min(860px, 100%); max-width: min(860px, 100%); max-height: min(90vh, 900px); display: flex; flex-direction: column; padding: 0; overflow: hidden; }
.rc__topo { padding: var(--e-4) var(--e-5) var(--e-3); border-bottom: var(--borda-fina) solid var(--borda); }
.rc__corpo { flex: 1 1 auto; overflow-y: auto; padding: var(--e-4) var(--e-5); min-width: 0; }
.rc__rodape { display: flex; flex-wrap: wrap; gap: var(--e-2); align-items: center; justify-content: flex-end; padding: var(--e-3) var(--e-5); border-top: var(--borda-fina) solid var(--borda); }
.rc__dica { flex: 1; text-align: right; font-size: var(--txt-sm); color: var(--texto-fraco); }
.rc__op { padding: 0; border: 0; box-shadow: none; max-width: none; }
.rc__tipo { display: flex; flex-wrap: wrap; gap: var(--e-4); }
.rc__dados { display: grid; grid-template-columns: max-content 1fr; gap: var(--e-2) var(--e-4); margin: 0; }
.rc__dados dt { color: var(--texto-fraco); font-size: var(--txt-sm); }
.rc__dados dd { margin: 0; overflow-wrap: anywhere; }
.rc__feita { padding: var(--e-1) 0; }
</style>
