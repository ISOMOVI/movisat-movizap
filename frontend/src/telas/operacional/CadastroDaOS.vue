<script setup>
/* ============================================================================
   Os cadastros que REGULAM a OS (abas da OPE_1.1): Prioridade · Problema ·
   Tipo · Situação · Status. 14/12/2026. Dado no FPSL INTERNO (`dominios.py`).

   Forma: a raspagem do hControl de 10/12 (seções 2.1 a 2.6) -- as mesmas
   colunas de grade e os mesmos campos de formulário de cada tela de lá.
   Registros: os do Harmonit, com os mesmos ids.

   Regras que a tela mostra, e o servidor decide:
     · Problema: o código é informado e é único.
     · Tipo: o código é sequencial; tipo de sistema só muda o "Ativo".
     · Status: lista fixa de 18 códigos, sem cadastro.
     · Nada se apaga: inativa-se (o histórico usa os inativos).
   ============================================================================ */
import { computed, onMounted, reactive, ref, watch } from 'vue'

import { interno } from '../../api/fpslInterno.js'

const props = defineProps({ qual: { type: String, required: true } })

const DEF = {
  prioridade: { novo: 'Nova prioridade', colunas: ['Prioridade', 'SLA', 'Limite', 'SLA Ordem de Serviço', 'Somente dias úteis', 'Ativo'] },
  problema: { novo: 'Novo problema', colunas: ['Código', 'Descrição', 'Ativo'] },
  tipo: { novo: 'Novo tipo', colunas: ['Código', 'Descrição', 'Gera Financeiro', 'Ativo'] },
  situacao: { novo: 'Nova situação', colunas: ['Ordem', 'Descrição', 'Ativo'] },
  status: { novo: '', colunas: ['Código', 'Status', 'Também é status do técnico'] },
}
const def = computed(() => DEF[props.qual])
const itens = ref([])
const ultimoCodigo = ref(null)
const erro = ref('')
const aviso = ref('')
const soAtivos = ref(false)
const aberto = ref(false)
const salvando = ref(false)
const f = reactive({ id: null, sistema: false, descricao: '', codigo: '', ordem: '', gera_financeiro: false, somente_dias_uteis: false, ativo: true,
                     sla_h: '', sla_m: '', limite_h: '', limite_m: '', sla_os_h: '', sla_os_m: '' })
const txt = (e) => (e && e.message) || String(e)
const hm = (min) => `${Math.floor((min || 0) / 60)}:${String((min || 0) % 60).padStart(2, '0')}`
const simNao = (v) => (v ? 'Sim' : 'Não')
const visiveis = computed(() => (soAtivos.value && props.qual !== 'status' ? itens.value.filter((x) => x.ativo) : itens.value))

async function carregar() {
  erro.value = ''
  try {
    const d = await interno.get('dominio/' + props.qual)
    itens.value = d.itens; ultimoCodigo.value = d.ultimo_codigo
  } catch (e) { erro.value = txt(e) }
}
function celulas(x) {
  if (props.qual === 'prioridade') return [x.descricao, hm(x.sla_min), hm(x.limite_min), hm(x.sla_os_min), simNao(x.somente_dias_uteis), simNao(x.ativo)]
  if (props.qual === 'problema') return [x.codigo, x.descricao, simNao(x.ativo)]
  if (props.qual === 'tipo') return [x.codigo, x.descricao, simNao(x.gera_financeiro), simNao(x.ativo)]
  if (props.qual === 'situacao') return [x.ordem, x.descricao, simNao(x.ativo)]
  return [x.codigo, x.descricao, simNao(x.aplica_tecnico)]
}
function abrir(x) {
  erro.value = ''; aviso.value = ''
  const h = (min) => String(Math.floor((min || 0) / 60)), m = (min) => String((min || 0) % 60)
  Object.assign(f, {
    id: x ? x.id : null, sistema: !!(x && x.sistema), descricao: x ? x.descricao : '', codigo: x && x.codigo != null ? String(x.codigo) : '',
    ordem: x && x.ordem != null ? String(x.ordem) : '', gera_financeiro: !!(x && x.gera_financeiro), somente_dias_uteis: !!(x && x.somente_dias_uteis),
    ativo: x ? !!x.ativo : true, sla_h: h(x && x.sla_min), sla_m: m(x && x.sla_min), limite_h: h(x && x.limite_min), limite_m: m(x && x.limite_min),
    sla_os_h: h(x && x.sla_os_min), sla_os_m: m(x && x.sla_os_min),
  })
  aberto.value = true
}
const minutos = (h, m) => (parseInt(h, 10) || 0) * 60 + (parseInt(m, 10) || 0)
async function salvar() {
  erro.value = ''; salvando.value = true
  const corpo = { descricao: f.descricao, ativo: f.ativo }
  if (props.qual === 'prioridade') Object.assign(corpo, { sla_min: minutos(f.sla_h, f.sla_m), limite_min: minutos(f.limite_h, f.limite_m), sla_os_min: minutos(f.sla_os_h, f.sla_os_m), somente_dias_uteis: f.somente_dias_uteis })
  if (props.qual === 'problema') corpo.codigo = f.codigo
  if (props.qual === 'tipo') corpo.gera_financeiro = f.gera_financeiro
  if (props.qual === 'situacao') corpo.ordem = f.ordem
  try {
    await interno.post('dominio/' + props.qual + (f.id ? '/' + f.id : ''), corpo)
    aberto.value = false; aviso.value = 'Salvo.'
    await carregar()
  } catch (e) { erro.value = txt(e) } finally { salvando.value = false }
}
watch(() => props.qual, () => { aberto.value = false; aviso.value = ''; carregar() })
onMounted(carregar)
</script>

<template>
  <section class="cartao ope__bloco">
    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
    <p v-if="aviso" class="ope__ok" role="status">{{ aviso }}</p>

    <div v-if="qual !== 'status'" class="ope__filtros">
      <label class="ope__marca"><input v-model="soAtivos" type="checkbox"> Só ativos</label>
      <button type="button" class="botao botao--pequeno" @click="abrir(null)">{{ def.novo }}</button>
    </div>

    <form v-if="aberto" class="ope__nova" @submit.prevent="salvar">
      <div class="ope__filtros">
        <template v-if="qual === 'problema'">
          <label class="ope__campo">Código<input v-model="f.codigo" type="text" inputmode="numeric" required></label>
          <span class="apagado pequeno">Último código cadastrado: {{ ultimoCodigo == null ? '—' : ultimoCodigo }}</span>
        </template>
        <label v-if="qual === 'tipo' && f.id" class="ope__campo">Código<input :value="f.codigo" type="text" readonly></label>
        <label class="ope__campo ope__campo--largo">{{ qual === 'prioridade' ? 'Prioridade do Atendimento' : 'Descrição' }}
          <input v-model="f.descricao" type="text" maxlength="120" required :readonly="f.sistema">
        </label>
        <label v-if="qual === 'situacao'" class="ope__campo">Ordem<input v-model="f.ordem" type="text" inputmode="numeric"></label>
      </div>
      <div v-if="qual === 'prioridade'" class="ope__filtros">
        <label class="ope__campo">SLA (horas)<input v-model="f.sla_h" type="text" inputmode="numeric"></label>
        <label class="ope__campo">SLA (minutos)<input v-model="f.sla_m" type="text" inputmode="numeric"></label>
        <label class="ope__campo">Limite (horas)<input v-model="f.limite_h" type="text" inputmode="numeric"></label>
        <label class="ope__campo">Limite (minutos)<input v-model="f.limite_m" type="text" inputmode="numeric"></label>
        <label class="ope__campo">SLA Ordem de Serviço (horas)<input v-model="f.sla_os_h" type="text" inputmode="numeric"></label>
        <label class="ope__campo">SLA Ordem de Serviço (minutos)<input v-model="f.sla_os_m" type="text" inputmode="numeric"></label>
      </div>
      <div class="ope__filtros">
        <label v-if="qual === 'prioridade'" class="ope__marca"><input v-model="f.somente_dias_uteis" type="checkbox"> Somente dias úteis</label>
        <label v-if="qual === 'tipo'" class="ope__marca"><input v-model="f.gera_financeiro" type="checkbox" :disabled="f.sistema"> Gera Financeiro</label>
        <label class="ope__marca"><input v-model="f.ativo" type="checkbox"> Ativo</label>
        <span v-if="f.sistema" class="apagado pequeno">Tipo de sistema: só o campo Ativo pode mudar.</span>
        <button type="submit" class="botao botao--pequeno" :disabled="salvando">{{ salvando ? 'Salvando…' : 'Salvar' }}</button>
        <button type="button" class="botao botao--contorno botao--pequeno" @click="aberto = false">Cancelar</button>
      </div>
    </form>

    <p class="apagado pequeno ope__conta">{{ visiveis.length }} de {{ itens.length }} registros</p>
    <table class="tabela">
      <thead><tr><th v-for="c in def.colunas" :key="c">{{ c }}</th><th v-if="qual !== 'status'"></th></tr></thead>
      <tbody>
        <tr v-for="x in visiveis" :key="x.id || x.codigo">
          <td v-for="(v, i) in celulas(x)" :key="i">{{ v }}</td>
          <td v-if="qual !== 'status'"><button type="button" class="botao botao--contorno botao--pequeno" @click="abrir(x)">Editar</button></td>
        </tr>
        <tr v-if="!visiveis.length"><td :colspan="def.colunas.length + 1" class="apagado">Nenhum registro.</td></tr>
      </tbody>
    </table>
  </section>
</template>

<style scoped src="./operacional.css"></style>
