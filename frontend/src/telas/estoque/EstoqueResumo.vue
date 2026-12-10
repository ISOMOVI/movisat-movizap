<script setup>
/* ============================================================================
   EST_1.1 — Estoque › Resumo (09/12/2026). Dados no FPSL
   (`/painel/api/estoque/...`), pela passagem `/api/fpsl`.

   🔵 Dele, sobre o mockup: "o resumo ficou bom mas o cabeçalho também deve ser
   o mesmo padrão dos demais e itens por grid ... cards no topo com resumo não
   devem permanecer ... nas telas de resumos, até podem, mas ainda não mapeei".
   Por isso: cabeçalho padrão + GRADE (a árvore de grupos de produto, linha a
   linha), e os números numa LINHA discreta, sem bloco de cartões.
   🔵 Saldo "pode nascer zerado"; o envio de compras ao Harmonit "nasce
   desligado" -- os dois interruptores ficam aqui, gravando pelo servidor.
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'

import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GavetaFin from '../financeiro/GavetaFin.vue'
import GradeFin from '../financeiro/GradeFin.vue'
import { porNome, quando, textoDoErro } from '../financeiro/formatos.js'

const resumo = ref(null)
const arvore = ref({ grupos: [], sem_grupo: 0 })
const carregando = ref(true)
const erro = ref('')
const rodando = ref(false)
const ficha = ref(null)

async function carregar() {
  carregando.value = true
  try {
    const [r, a] = await Promise.all([fpsl.get('estoque/resumo'), fpsl.get('estoque/arvore')])
    resumo.value = r
    arvore.value = a
    erro.value = ''
  } catch (e) {
    erro.value = 'Não deu para carregar o estoque: ' + textoDoErro(e)
  } finally {
    carregando.value = false
  }
}

async function atualizarAgora() {
  rodando.value = true
  try {
    await fpsl.post('estoque/espelho/rodar', {})
    await carregar()
  } catch (e) {
    erro.value = 'Não deu para ler o Harmonit: ' + textoDoErro(e)
  } finally {
    rodando.value = false
  }
}

async function alternar(chave, valor) {
  try {
    const r = await fpsl.put('estoque/interruptores', { [chave]: valor })
    resumo.value = { ...resumo.value, interruptores: r }
  } catch (e) {
    erro.value = textoDoErro(e)
  }
}

/* A árvore vira LINHAS: grupo, subgrupo e terceiro nível, cada um com a conta. */
const linhas = computed(() => {
  const out = []
  for (const g of arvore.value.grupos || []) {
    out.push({ nivel: 1, grupo: g.nome, subgrupo: '', quantidade: g.quantidade, no: g })
    for (const s of g.filhos || []) {
      out.push({ nivel: 2, grupo: g.nome, subgrupo: s.nome, quantidade: s.quantidade, no: s })
      for (const t of s.filhos || []) {
        out.push({ nivel: 3, grupo: g.nome, subgrupo: s.nome + ' › ' + t.nome, quantidade: t.quantidade, no: t })
      }
    }
  }
  if (arvore.value.sem_grupo) {
    out.push({ nivel: 1, grupo: 'Sem grupo', subgrupo: '', quantidade: arvore.value.sem_grupo, no: null })
  }
  return out
})

const COLUNAS = [
  { rotulo: 'Grupo', valor: (l) => l.grupo, forte: true },
  { rotulo: 'Subgrupo', valor: (l) => l.subgrupo },
  { rotulo: 'Nível', largura: '10%', valor: (l) => String(l.nivel) },
  { rotulo: 'Produtos', largura: '12%', num: true, valor: (l) => String(l.quantidade) },
]
const FILTROS = [
  { chave: 'nivel', rotulo: 'Nível', tipo: 'select', opcoes: [['1', 'Grupo'], ['2', 'Subgrupo'], ['3', 'Terceiro nível']],
    testar: (l, v) => String(l.nivel) === v },
]
const ORDENS = [
  { rotulo: 'Árvore', comparar: () => 0 },
  { rotulo: 'Mais produtos', comparar: (a, b) => b.quantidade - a.quantidade },
  { rotulo: 'Grupo (A–Z)', comparar: (a, b) => porNome(a.grupo, b.grupo) || porNome(a.subgrupo, b.subgrupo) },
]
const textoDe = (l) => [l.grupo, l.subgrupo].join(' ')

const linhaNumeros = computed(() => {
  const r = resumo.value
  if (!r) return ''
  return `${r.produtos.total} produtos · ${r.rastreadores.total} rastreadores (${r.rastreadores.instalados} instalados, ` +
    `${r.rastreadores.fora_de_veiculo} fora de veículo) · ${r.chips.total} chips (${r.chips.soltos} soltos) · ` +
    `saldo contado: ${r.saldo_total}`
})

onMounted(carregar)
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Resumo</h1>
      <AjudaDaTela>
        O estoque lido do Harmonit: grupos de produto, rastreadores e chips. O saldo
        por estado nasce zerado e passa a existir pelas Compras recebidas e pelo Inventário.
      </AjudaDaTela>
      <div class="est__topo">
        <label class="est__chave">
          <input type="checkbox" name="espelho_ativo" :checked="resumo && resumo.interruptores.espelho_ativo"
                 @change="alternar('espelho_ativo', $event.target.checked)" />
          Espelho diário
        </label>
        <label class="est__chave">
          <input type="checkbox" name="harmonit_compras_ativo"
                 :checked="resumo && resumo.interruptores.harmonit_compras_ativo"
                 @change="alternar('harmonit_compras_ativo', $event.target.checked)" />
          Compras vão ao Harmonit
        </label>
        <button type="button" class="botao botao--contorno est__atualizar" :disabled="rodando" @click="atualizarAgora">
          <i class="bi bi-arrow-repeat" aria-hidden="true"></i> {{ rodando ? 'Lendo…' : 'Atualizar agora' }}
        </button>
      </div>
    </header>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
    <p v-if="resumo" class="est__linha">
      {{ linhaNumeros }} · lido em {{ resumo.espelho.lido_em ? quando(resumo.espelho.lido_em) : '—' }}
    </p>

    <GradeFin
      :colunas="COLUNAS"
      :linhas="linhas"
      :filtros="FILTROS"
      :ordens="ORDENS"
      :texto="textoDe"
      placeholder="Grupo ou subgrupo"
      rotulo-total="grupos"
      :carregando="carregando"
      @abrir="(l) => (ficha = l)"
    />

    <GavetaFin :aberta="!!ficha" :titulo="ficha ? (ficha.subgrupo || ficha.grupo) : ''"
               :sub="ficha ? ficha.quantidade + ' produtos' : ''" @fechar="ficha = null">
      <div v-if="ficha" class="est__ficha">
        <p class="est__linha">Grupo: <strong>{{ ficha.grupo }}</strong></p>
        <table v-if="ficha.no && ficha.no.filhos && ficha.no.filhos.length" class="tabela">
          <thead><tr><th>Subgrupo</th><th class="est__num">Produtos</th></tr></thead>
          <tbody>
            <tr v-for="f in ficha.no.filhos" :key="f.id"><td>{{ f.nome }}</td><td class="est__num">{{ f.quantidade }}</td></tr>
          </tbody>
        </table>
      </div>
    </GavetaFin>
  </div>
</template>

<style scoped>
.tela { display: flex; flex-direction: column; gap: var(--e-4); }
.tela__cabecalho { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-2); }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.est__topo { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e-3); margin-left: auto; }
.est__chave { display: inline-flex; align-items: center; gap: var(--e-1); font-size: var(--txt-sm); cursor: pointer; }
.est__atualizar { white-space: nowrap; }
.est__linha { margin: 0; color: var(--texto-fraco); font-size: var(--txt-sm); }
.est__ficha { display: flex; flex-direction: column; gap: var(--e-3); }
.est__num { text-align: right; }
</style>
