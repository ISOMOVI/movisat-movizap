<script setup>
/* ============================================================================
   EST_1.1 — Estoque › Resumo. 16/12/2026: passou para a BASE NOVA do MoviZap
   (`/api/estoque/resumo`). Até 15/12 lia o estoque do FPSL (espelho do
   Harmonit), que estava vazio.

   🔵 Dele, sobre o mockup de 09/12: "o resumo ficou bom mas o cabeçalho também
   deve ser o mesmo padrão dos demais e itens por grid ... cards no topo com
   resumo não devem permanecer". Por isso: cabeçalho padrão + GRADE (a árvore
   tipo › grupo › subgrupo do Inventário, linha a linha), e os números numa
   LINHA discreta, sem bloco de cartões.
   🔵 15/12 e 16/12, dele: trazer para a base nova. O que está em veículo vem da
   base dos veículos (FPSL interno); o que está em estoque é o saldo do Inventário.
   ⚠️ Saíram os dois interruptores do Harmonit ("Espelho diário" e "Compras vão
   ao Harmonit"): eram chaves do estoque do FPSL, que esta tela não lê mais.
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'

import { api, ErroDeApi } from '../../api/cliente.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GavetaFin from '../financeiro/GavetaFin.vue'
import GradeFin from '../financeiro/GradeFin.vue'
import { porNome, quando } from '../financeiro/formatos.js'

const resumo = ref(null)
const carregando = ref(true)
const erro = ref('')
const ficha = ref(null)

async function carregar() {
  carregando.value = true
  try {
    resumo.value = await api.get('/api/estoque/resumo')
    erro.value = ''
  } catch (e) {
    erro.value = 'Não deu para carregar o estoque' + (e instanceof ErroDeApi ? ': ' + e.message : '.')
  } finally {
    carregando.value = false
  }
}

/* A árvore vira LINHAS: tipo, grupo e subgrupo, cada um com a conta e o saldo. */
const linhas = computed(() => {
  const out = []
  for (const t of (resumo.value && resumo.value.arvore.grupos) || []) {
    out.push({ nivel: 1, tipo: t.nome, grupo: '', quantidade: t.quantidade, saldo: t.saldo, no: t })
    for (const g of t.filhos || []) {
      out.push({ nivel: 2, tipo: t.nome, grupo: g.nome, quantidade: g.quantidade, saldo: g.saldo, no: g })
      for (const s of g.filhos || []) {
        out.push({ nivel: 3, tipo: t.nome, grupo: g.nome + ' › ' + s.nome, quantidade: s.quantidade, saldo: s.saldo, no: s })
      }
    }
  }
  return out
})

const NIVEIS = { 1: 'Tipo', 2: 'Grupo', 3: 'Subgrupo' }
const COLUNAS = [
  { rotulo: 'Tipo', valor: (l) => l.tipo, forte: true },
  { rotulo: 'Grupo e subgrupo', valor: (l) => l.grupo },
  { rotulo: 'Nível', largura: '12%', valor: (l) => NIVEIS[l.nivel] },
  { rotulo: 'Itens', largura: '10%', num: true, valor: (l) => String(l.quantidade) },
  { rotulo: 'Saldo', largura: '10%', num: true, valor: (l) => String(l.saldo) },
]
const FILTROS = [
  { chave: 'nivel', rotulo: 'Nível', tipo: 'select', opcoes: [['1', 'Tipo'], ['2', 'Grupo'], ['3', 'Subgrupo']],
    testar: (l, v) => String(l.nivel) === v },
]
const ORDENS = [
  { rotulo: 'Árvore', comparar: () => 0 },
  { rotulo: 'Mais itens', comparar: (a, b) => b.quantidade - a.quantidade },
  { rotulo: 'Maior saldo', comparar: (a, b) => b.saldo - a.saldo },
  { rotulo: 'Tipo (A–Z)', comparar: (a, b) => porNome(a.tipo, b.tipo) || porNome(a.grupo, b.grupo) },
]
const textoDe = (l) => [l.tipo, l.grupo].join(' ')

const linhaNumeros = computed(() => {
  const r = resumo.value
  if (!r) return ''
  return `${r.produtos.total} itens · saldo em estoque: ${r.saldo_total} · ` +
    `rastreadores: ${r.rastreadores.instalados} em veículos, ${r.rastreadores.em_estoque} em estoque · ` +
    `chips: ${r.chips.em_rastreador} em veículos, ${r.chips.em_estoque} em estoque`
})

onMounted(carregar)
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Resumo</h1>
      <AjudaDaTela>
        Os itens do Inventário por tipo, grupo e subgrupo, com o saldo. Rastreadores e chips
        em veículos vêm da base dos veículos dos clientes; em estoque é o saldo do Inventário.
      </AjudaDaTela>
      <div class="est__topo">
        <button type="button" class="botao botao--contorno est__atualizar" :disabled="carregando"
                aria-label="Atualizar" title="Atualizar" @click="carregar">
          <i class="bi bi-arrow-repeat" aria-hidden="true"></i>
        </button>
      </div>
    </header>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
    <p v-if="resumo" class="est__linha">
      {{ linhaNumeros }}<template v-if="resumo.veiculos_lidos_em"> · veículos lidos em {{ quando(resumo.veiculos_lidos_em) }}</template>
    </p>

    <GradeFin
      :colunas="COLUNAS"
      :linhas="linhas"
      :filtros="FILTROS"
      :ordens="ORDENS"
      :texto="textoDe"
      placeholder="Tipo, grupo ou subgrupo"
      rotulo-total="linhas"
      :carregando="carregando"
      @abrir="(l) => (ficha = l)"
    />

    <GavetaFin :aberta="!!ficha" :titulo="ficha ? (ficha.grupo || ficha.tipo) : ''"
               :sub="ficha ? ficha.quantidade + ' itens · saldo ' + ficha.saldo : ''" @fechar="ficha = null">
      <div v-if="ficha" class="est__ficha">
        <p class="est__linha">Tipo: <strong>{{ ficha.tipo }}</strong></p>
        <table v-if="ficha.no && ficha.no.filhos && ficha.no.filhos.length" class="tabela">
          <thead><tr><th>{{ ficha.nivel === 1 ? 'Grupo' : 'Subgrupo' }}</th><th class="est__num">Itens</th><th class="est__num">Saldo</th></tr></thead>
          <tbody>
            <tr v-for="f in ficha.no.filhos" :key="f.id">
              <td>{{ f.nome }}</td><td class="est__num">{{ f.quantidade }}</td><td class="est__num">{{ f.saldo }}</td>
            </tr>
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
.est__atualizar { white-space: nowrap; }
.est__linha { margin: 0; color: var(--texto-fraco); font-size: var(--txt-sm); }
.est__ficha { display: flex; flex-direction: column; gap: var(--e-3); }
.est__num { text-align: right; }
</style>
