<script setup>
/* ============================================================================
   PARTICIPANTES DO GRUPO, com acesso ao contato (09/12/2026).

   🔵 Dele: *"verifique de ter acesso ao contato dos grupos"*. Cada participante
   com nome, número, "Abrir contato" (quando há cadastro e a pessoa vê Contatos)
   e "Conversar" (abre a conversa direta, ou a Nova conversa com o número já
   preenchido -- nada é enviado sem a pessoa escrever).

   🚨 QUEM SÓ TEM `@lid` APARECE "SEM NÚMERO". Medido em 09/12: o normalizador
   transformava o lid num telefone inventado; o servidor agora devolve
   `telefone: null` e esta tela nunca escreve um número que não veio.
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'

import { api, ErroDeApi } from '../api/cliente.js'

const props = defineProps({
  conversaId: { type: Number, required: true },
  podeAbrirContato: { type: Boolean, default: false },
  nomeGrupo: { type: String, default: '' },
})
const emit = defineEmits(['conversar', 'abrir-contato', 'saiu'])

const pessoas = ref([])
const carregando = ref(true)
const erro = ref('')

/* 🆕 09/12, dele: "Sair do grupo" -- só owner e admin (o SERVIDOR diz quem
   pode: `pode_sair`), confirmação DUPLA: 1) o aviso; 2) digitar o nome do
   grupo ou SAIR. O servidor confere a segunda de novo. */
const podeSair = ref(false)
const saimosEm = ref(null)
const etapaSaida = ref(0)          // 0 nada · 1 aviso · 2 digitar
const digitado = ref('')
const saindo = ref(false)
const confirmaOk = computed(() => {
  const d = digitado.value.trim().toLocaleLowerCase('pt-BR')
  return !!d && (d === 'sair' || d === (props.nomeGrupo || '').trim().toLocaleLowerCase('pt-BR'))
})
async function sair() {
  if (!confirmaOk.value) return
  saindo.value = true
  erro.value = ''
  try {
    await api.post(`/api/conversas/${props.conversaId}/sair-do-grupo`, { confirmacao: digitado.value })
    saimosEm.value = new Date().toISOString()
    etapaSaida.value = 0
    emit('saiu')
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui sair do grupo.'
  } finally {
    saindo.value = false
  }
}
function quando(iso) {
  return iso ? new Date(iso).toLocaleString('pt-BR', {
    day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : ''
}

function telefoneBonito(e164) {
  const m = /^\+55(\d{2})(\d{4,5})(\d{4})$/.exec(e164 || '')
  return m ? `(${m[1]}) ${m[2]}-${m[3]}` : e164
}

onMounted(async () => {
  try {
    const r = await api.get(`/api/conversas/${props.conversaId}/participantes-grupo`)
    pessoas.value = r.participantes || []
    podeSair.value = !!r.pode_sair
    saimosEm.value = r.saimos_em || null
    if (r.erro) erro.value = r.erro
  } catch (e) {
    erro.value = e instanceof ErroDeApi ? e.message : 'Não consegui ler o grupo agora.'
  } finally {
    carregando.value = false
  }
})
</script>

<template>
  <div class="part">
    <p class="part__titulo">
      Participantes <span v-if="!carregando" class="part__fraco">{{ pessoas.length }}</span>
    </p>
    <p v-if="carregando" class="part__fraco">Lendo…</p>
    <p v-else-if="erro && !pessoas.length" class="part__fraco">{{ erro }}</p>
    <ul v-else class="part__lista">
      <li v-for="(p, i) in pessoas" :key="(p.telefone || 'sem') + i" class="part__linha">
        <div class="part__quem">
          <strong class="part__nome">{{ p.nome }}</strong>
          <span class="part__fraco">
            {{ p.telefone ? telefoneBonito(p.telefone) : 'sem número' }}
            <span v-if="p.admin" class="part__admin">admin</span>
          </span>
        </div>
        <div class="part__acoes">
          <button v-if="p.contato_id && podeAbrirContato" type="button"
                  class="botao botao--fantasma botao--pequeno"
                  @click="emit('abrir-contato', p.contato_id)">Abrir contato</button>
          <button v-if="p.telefone" type="button" class="botao botao--contorno botao--pequeno"
                  @click="emit('conversar', p)">Conversar</button>
        </div>
      </li>
    </ul>

    <p v-if="saimosEm" class="part__saida-feita">Saímos deste grupo em {{ quando(saimosEm) }}.</p>
    <template v-else-if="podeSair && !carregando">
      <button v-if="etapaSaida === 0" type="button" class="botao botao--fantasma botao--pequeno part__sair"
              @click="etapaSaida = 1">
        <i class="bi bi-box-arrow-right" aria-hidden="true"></i> Sair do grupo
      </button>
      <div v-else class="part__confirma" role="alertdialog" aria-label="Sair do grupo">
        <template v-if="etapaSaida === 1">
          <p class="part__aviso">O número da empresa sai deste grupo no WhatsApp e a conversa deixa
            de aceitar envio. Isto não dá para voltar pelo painel.</p>
          <div class="part__acoes">
            <button type="button" class="botao botao--contorno botao--pequeno part__continuar"
                    @click="etapaSaida = 2">Continuar</button>
            <button type="button" class="botao botao--fantasma botao--pequeno"
                    @click="etapaSaida = 0">Cancelar</button>
          </div>
        </template>
        <template v-else>
          <label class="part__rotulo">Digite o nome do grupo ou SAIR
            <input v-model="digitado" class="campo__entrada part__digitar" autocomplete="off" />
          </label>
          <div class="part__acoes">
            <button type="button" class="botao botao--perigo botao--pequeno part__confirmar"
                    :disabled="!confirmaOk || saindo" @click="sair">
              {{ saindo ? 'Saindo…' : 'Sair do grupo' }}
            </button>
            <button type="button" class="botao botao--fantasma botao--pequeno"
                    @click="etapaSaida = 0; digitado = ''">Cancelar</button>
          </div>
        </template>
      </div>
    </template>
  </div>
</template>

<style scoped>
.part { display: flex; flex-direction: column; gap: var(--e-2); }
.part__titulo { margin: 0; font-weight: var(--peso-forte); font-size: var(--txt-sm); }
.part__fraco { color: var(--texto-fraco); font-size: var(--txt-xs); }
.part__lista { list-style: none; margin: 0; padding: 0; max-height: 280px; overflow-y: auto; display: flex; flex-direction: column; gap: var(--e-1); }
.part__linha { display: flex; align-items: center; justify-content: space-between; gap: var(--e-2); padding: var(--e-1) 0; border-bottom: 1px solid var(--borda); }
.part__quem { display: flex; flex-direction: column; min-width: 0; }
.part__nome { font-size: var(--txt-sm); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.part__acoes { display: flex; gap: var(--e-1); flex: none; }
.part__admin { margin-left: var(--e-1); padding: 0 var(--e-1); border: 1px solid var(--borda); border-radius: var(--r-sm); }
.part__sair { align-self: flex-start; }
.part__confirma { display: flex; flex-direction: column; gap: var(--e-2); padding: var(--e-2); border: 1px solid var(--borda); border-radius: var(--r-sm); }
.part__aviso, .part__saida-feita { margin: 0; font-size: var(--txt-xs); color: var(--texto-fraco); }
.part__rotulo { display: flex; flex-direction: column; gap: var(--e-1); font-size: var(--txt-xs); }
.part__digitar { font-size: var(--txt-sm); }
.part__continuar, .part__confirmar { min-width: 96px; }
</style>
