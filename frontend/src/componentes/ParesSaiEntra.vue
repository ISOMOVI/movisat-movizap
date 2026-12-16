<script setup>
/* ============================================================================
   O campo de PARES "veículo que sai → veículo que entra" (15/12/2026).
   ----------------------------------------------------------------------------
   🔵 Dele, 15/12: *"formulario de substituição, precisa ter veiculo que saira e
   que entrara, pode ser um ao lado do outro ... para quando os dados entrarem
   ficarem 'sai: -> Entra:'"*. Mockup aprovado no mesmo dia
   (`formulario_substituicao.html`).

   · Quem liga é o DADO: `formulario_campo.validacao = 'par_sai_entra'`.
   · O que vai gravado continua sendo a lista de textos que o campo já era, uma
     linha por par: `Sai: ABC1D23 · FIAT/STRADA → Entra: XYZ9Z99 · VW/SAVEIRO`.
   · A quantidade (`conta_pares`) é o número de pares: este componente a
     escreve no campo contador, e o servidor a conta de novo no envio.
   🚨 NADA AQUI RECUSA ENVIO: quem recusa é `movizap/formularios.py:validar`.
   A conta do que falta é a de `validacao_campo.js`, a mesma do Avançar.
   ============================================================================ */
import { computed, reactive, watch } from 'vue'

import { linhaDoPar, parDaLinha, placaDoPar, problemasDoPar } from '../util/validacao_campo.js'

const props = defineProps({
  campo: { type: Object, required: true },
  valores: { type: Object, required: true },
  // Nome do campo que guarda a quantidade de pares ('' = nenhum).
  contador: { type: String, default: '' },
  // A página tentou avançar ou enviar: mostra o que falta em todos os pares.
  mostrarErros: { type: Boolean, default: false },
  travado: { type: Boolean, default: false },
})

let proximo = 0
function novo(par) {
  proximo += 1
  return { id: proximo, sai: { placa: '', modelo: '' }, entra: { placa: '', modelo: '' }, ...(par || {}) }
}

/* O que já veio no valor (convite, voltar de etapa) vira par; o resto começa
   com um par em branco. Texto fora do formato não é adivinhado. */
function doValor() {
  const bruto = props.valores[props.campo.nome]
  const linhas = Array.isArray(bruto) ? bruto : [bruto]
  const lidos = linhas.map((l) => parDaLinha(l)).filter(Boolean).map((p) => novo(p))
  return lidos.length ? lidos : [novo()]
}

const pares = reactive(doValor())
const tocados = reactive({})

watch(pares, () => {
  props.valores[props.campo.nome] = pares.map((p) => linhaDoPar(p))
  if (props.contador) props.valores[props.contador] = String(pares.length)
}, { deep: true, immediate: true })

function adicionar() { pares.push(novo()) }
function remover(id) {
  const k = pares.findIndex((p) => p.id === id)
  if (k > -1 && pares.length > 1) pares.splice(k, 1)
}

/* A mesma placa não sai em dois pares: a frase fica no segundo. */
const erros = computed(() => {
  const vistas = new Set()
  return pares.map((par) => {
    const e = problemasDoPar(par)
    const sai = placaDoPar(par.sai.placa)
    if (sai && vistas.has(sai) && !e.sai_placa) e.sai_placa = 'Esta placa já sai em outra substituição.'
    if (sai) vistas.add(sai)
    return e
  })
})

function frase(k, chave) {
  if (!props.mostrarErros && !tocados[`${pares[k].id}:${chave}`]) return ''
  return erros.value[k][chave] || ''
}
function tocar(par, chave) { tocados[`${par.id}:${chave}`] = true }

const LADOS = [
  { lado: 'sai', nome: 'Veículo que sai', placa: 'ABC1D23', modelo: 'Fiat Strada' },
  { lado: 'entra', nome: 'Veículo que entra', placa: 'XYZ9Z99', modelo: 'VW Saveiro' },
]
</script>

<template>
  <div class="campo pares" data-e="pares">
    <span class="campo__rotulo">
      {{ campo.rotulo || campo.nome }}
      <span v-if="campo.obrigatorio" class="pares__obrigatorio" aria-hidden="true">*</span>
    </span>

    <div v-for="(par, k) in pares" :key="par.id" class="par" data-e="par">
      <div class="par__topo">
        <span class="par__n">Substituição {{ k + 1 }}</span>
        <button v-if="pares.length > 1" type="button" class="par__tirar" data-e="remover"
                :disabled="travado" @click="remover(par.id)">Remover</button>
      </div>
      <div class="par__lados">
        <template v-for="(l, i) in LADOS" :key="l.lado">
          <div v-if="i === 1" class="par__seta" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12h15M13 6l6 6-6 6" /></svg>
          </div>
          <div class="par__lado" :data-lado="l.lado">
            <span class="par__nome">{{ l.nome }}</span>
            <label class="par__campo">
              <span class="par__rotulo">Placa <span class="pares__obrigatorio" aria-hidden="true">*</span></span>
              <input v-model="par[l.lado].placa" class="campo__entrada par__placa" type="text" maxlength="20"
                     autocomplete="off" autocapitalize="characters" :placeholder="l.placa" :disabled="travado"
                     :name="`${l.lado}_placa_${k + 1}`" :aria-label="`${l.nome} — placa — substituição ${k + 1}`"
                     :aria-invalid="!!frase(k, l.lado + '_placa')" @blur="tocar(par, l.lado + '_placa')" />
              <span v-if="frase(k, l.lado + '_placa')" class="par__frase" role="alert">{{ frase(k, l.lado + '_placa') }}</span>
            </label>
            <label class="par__campo">
              <span class="par__rotulo">Marca e modelo</span>
              <input v-model="par[l.lado].modelo" class="campo__entrada" type="text" maxlength="60" autocomplete="off"
                     :placeholder="l.modelo" :disabled="travado" :name="`${l.lado}_modelo_${k + 1}`"
                     :aria-label="`${l.nome} — marca e modelo — substituição ${k + 1}`" />
            </label>
          </div>
        </template>
      </div>
    </div>

    <button type="button" class="pares__mais" data-e="mais" :disabled="travado" @click="adicionar">
      + Adicionar outra substituição
    </button>
  </div>
</template>

<style scoped>
/* 🚨 Só tokens (`src/estilo/tokens.css`). `.campo`, `.campo__rotulo` e
   `.campo__entrada` são os da casa (`componentes.css`); aqui só o que é do par. */
.pares { display: flex; flex-direction: column; gap: var(--e-3); margin-bottom: 0; }
.pares__obrigatorio { color: var(--erro); }
.par {
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md);
  background: var(--superficie);
  padding: var(--e-3);
}
.par__topo { display: flex; align-items: center; justify-content: space-between; gap: var(--e-2); margin-bottom: var(--e-2); }
.par__n { font-size: var(--txt-sm); font-weight: var(--peso-forte); color: var(--texto-fraco); }
.par__tirar {
  min-height: var(--altura-toque);
  padding: 0 var(--e-3);
  border: var(--borda-fina) solid var(--borda);
  border-radius: var(--r-md);
  background: var(--superficie);
  color: var(--texto-fraco);
  font-size: var(--txt-sm);
  cursor: pointer;
}
.par__tirar:disabled { opacity: .45; cursor: not-allowed; }
.par__lados { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); gap: var(--e-3); align-items: start; }
.par__lado { display: flex; flex-direction: column; gap: var(--e-2); min-width: 0; padding: var(--e-3); border-radius: var(--r-md); background: var(--superficie-2); }
.par__lado[data-lado='entra'] { background: var(--acento-suave); }
.par__nome { font-weight: var(--peso-forte); }
.par__campo { display: flex; flex-direction: column; gap: var(--e-1); margin: 0; }
.par__rotulo { font-size: var(--txt-sm); color: var(--texto-fraco); }
.par__placa { text-transform: uppercase; }
.par__frase { color: var(--erro); font-size: var(--txt-sm); }
.par__seta { align-self: center; width: var(--e-5); height: var(--e-5); color: var(--acento); }
.par__seta svg { display: block; width: 100%; height: 100%; }
.pares__mais {
  align-self: flex-start;
  min-height: var(--altura-toque);
  padding: var(--e-2) var(--e-4);
  border: var(--borda-fina) solid var(--acento);
  border-radius: var(--r-md);
  background: var(--acento-suave);
  color: var(--acento);
  font-size: var(--txt-md);
  font-weight: var(--peso-medio);
  cursor: pointer;
}
.pares__mais:disabled { opacity: .45; cursor: not-allowed; }
/* No celular os lados empilham, "sai" em cima, e a seta aponta para baixo. */
@media (max-width: 640px) {
  .par__lados { grid-template-columns: minmax(0, 1fr); }
  .par__seta { justify-self: center; transform: rotate(90deg); }
}
</style>
