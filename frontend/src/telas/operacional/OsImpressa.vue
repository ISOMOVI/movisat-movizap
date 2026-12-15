<script setup>
/* ============================================================================
   OPE_1.1 › a OS impressa. 14/12/2026. Abre pelo botão Imprimir da ficha (não
   é aba). 🔵 Dele: "não precisa dos itens, o objetivo é mais dos itens do
   cabeçalho e dados da placa -- o cliente é quem precisa saber o que é a OS";
   logo da Movisat no canto superior esquerdo; sem início e fim. O checklist
   do técnico segue junto quando a OS é finalizada e enviada.
   ============================================================================ */
import { ref } from 'vue'

import { dataCurta, dataHora } from './osUtil.js'

const props = defineProps({ ficha: { type: Object, required: true } })
const emit = defineEmits(['fechar'])
const papel = ref(null)

const o = () => props.ficha.os
const tecnico = () => (props.ficha.tecnicos || []).find((t) => t.responsavel) || (props.ficha.tecnicos || [])[0] || null
const equipamento = () => (props.ficha.equipamentos || []).filter((e) => e.status !== 'trocado' && e.status !== 'desinstalado').map((e) => e.id_aparelho).join(' · ')
const endereco = () => [[o().endereco, o().numero_end].filter(Boolean).join(', '), o().complemento, o().bairro].filter(Boolean).join(' — ')
const cidade = () => [[o().cidade, o().uf].filter(Boolean).join('/'), o().cep].filter(Boolean).join(' · ')
const contato = () => [o().contato_nome, o().contato_celular || o().contato_telefone || o().cliente_telefone].filter(Boolean).join(' · ')

/* Imprime SÓ o papel: janela própria com o estilo do papel, para o menu e a ficha não saírem junto. */
const ESTILO = `body{margin:24px;font:12.5px/1.45 Arial,Helvetica,sans-serif;color:#000}
.topo{display:flex;justify-content:space-between;align-items:center;border-bottom:2px solid #0F172A;padding-bottom:10px}.topo img{height:46px}
.topo h3{font-size:18px;margin:0;text-align:right}.topo p{margin:0;text-align:right}
.t{font-size:10.5px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#334155;margin:16px 0 6px;border-bottom:1.5px solid #0F172A;padding-bottom:2px}
.dois{display:grid;grid-template-columns:1fr 1fr;gap:5px 24px}.rot{color:#475569}.caixa{border:1px solid #94A3B8;border-radius:4px;padding:8px 10px;margin-top:8px;white-space:pre-wrap}
.pe{margin-top:22px;padding-top:8px;border-top:1px solid #94A3B8;font-size:11px;color:#475569;display:flex;justify-content:space-between;gap:16px}`
function imprimir() {
  const j = window.open('', '_blank')
  if (!j) return
  const html = papel.value.innerHTML.replace(/os__papel-/g, '').replace(/ data-v-[a-z0-9]+=""/g, '')
  j.document.write(`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>OS ${o().numero}</title><base href="${location.origin}/"><style>${ESTILO}</style></head><body>${html}</body></html>`)
  j.document.close()
  j.onload = () => { j.focus(); j.print() }
}
</script>

<template>
  <div class="os__fundo" role="dialog" aria-modal="true" :aria-label="'OS ' + ficha.os.numero + ' impressa'" @click.self="emit('fechar')">
    <div class="os__dialogo os__dialogo--largo">
      <h2>OS {{ ficha.os.numero }} — como sai impressa e como vai para o cliente</h2>
      <div class="os__dialogo-corpo">
        <div ref="papel" class="os__papel">
          <div class="os__papel-topo">
            <img src="/movisat-logo.png" alt="Movisat">
            <div><h3>Ordem de Serviço Nº {{ ficha.os.numero }}</h3><p>aberta em {{ dataCurta(ficha.os.solicitado_em) }}<template v-if="ficha.os.termo"> · termo {{ ficha.os.termo }}</template></p></div>
          </div>

          <div class="os__papel-t">O serviço</div>
          <div class="os__papel-dois">
            <div><span class="os__papel-rot">Tipo:</span> {{ ficha.os.tipo || '—' }}</div>
            <div><span class="os__papel-rot">Serviço:</span> <b>{{ ficha.os.produto_descricao }}</b></div>
            <div><span class="os__papel-rot">Situação:</span> {{ ficha.os.situacao || ficha.os.status }}</div>
            <div><span class="os__papel-rot">Agendado:</span> {{ tecnico() && tecnico().data_inicial ? dataHora(tecnico().data_inicial) : '—' }}</div>
            <div><span class="os__papel-rot">Técnico:</span> {{ tecnico() ? tecnico().nome : '—' }}</div>
            <div><span class="os__papel-rot">Prioridade:</span> {{ ficha.os.prioridade || '—' }}</div>
          </div>
          <div v-if="ficha.os.descricao" class="os__papel-caixa">{{ ficha.os.descricao }}</div>

          <div class="os__papel-t">Cliente</div>
          <div class="os__papel-dois">
            <div><b>{{ ficha.os.cliente_nome }}</b><template v-if="ficha.os.cliente_codigo"> · cód. {{ ficha.os.cliente_codigo }}</template></div>
            <div><span class="os__papel-rot">Contato:</span> {{ contato() || '—' }}</div>
            <div>{{ endereco() || '—' }}</div>
            <div>{{ cidade() || '—' }}</div>
          </div>

          <div class="os__papel-t">Veículo</div>
          <div class="os__papel-dois">
            <div><span class="os__papel-rot">Placa:</span> <b>{{ ficha.os.placa || '—' }}</b></div>
            <div><span class="os__papel-rot">Veículo:</span> {{ ficha.os.veiculo || '—' }}</div>
            <div><span class="os__papel-rot">Ano:</span> {{ ficha.os.ano || '—' }} · <span class="os__papel-rot">Cor:</span> {{ ficha.os.cor || '—' }}</div>
            <div><span class="os__papel-rot">Chassi:</span> {{ ficha.os.chassi || '—' }}</div>
            <div><span class="os__papel-rot">Equipamento:</span> {{ equipamento() || '—' }}</div>
            <div></div>
          </div>

          <div class="os__papel-pe"><span>MOVISAT · CNPJ 12.585.917/0001-84 · (19) 7428-2223</span><span>O checklist do técnico segue junto ao finalizar.</span></div>
        </div>
      </div>
      <div class="os__dialogo-rodape">
        <button type="button" class="botao botao--contorno" @click="emit('fechar')">Fechar</button>
        <button type="button" class="botao botao--primario" @click="imprimir">Imprimir</button>
      </div>
    </div>
  </div>
</template>

<style scoped src="./os.css"></style>
