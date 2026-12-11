<!-- ===========================================================================
  GERAR OS DO CHAMADO (10/12/2026, F14).

  🔵 Dele: *"ao clicar [em 'Gerar OS'], permite gerar as funções de 'Manutenção
  com troca de tecnologia', 'Manutenção com troca' e 'Manutenção no local' do
  FPSL -- o objetivo será 'converter' os dados possíveis à função e em um modal
  na tela conforme as etapas do FPSL, o operador criar a OS [...] as regras são
  as mesmas e validações também"*.

  🚨 AS ETAPAS SÃO AS DA TELA "OPERAÇÕES" DO FPSL, E AS ROTAS TAMBÉM: tudo passa
  por `/api/paineis/operacao/chamado/<id>/gerar-os/fpsl/...`, que repete o
  pedido nas MESMAS rotas do FPSL, pela lista fechada de `chamado_gera_os.py`.
  Quem valida é o FPSL; a tela mostra o que ele disse.

  1. Tipo — as três manutenções (a lista vem do FPSL, recortada no servidor).
  2. Cliente — pelo DOCUMENTO, nunca pelo nome (regra do FPSL).
  3. Placas — da base do cliente; o recipiente de bancada (só na WESO) entra
     sozinho nos perfis que o pedem. "Conferir"/"Cadastrar" escreve: pergunta antes.
  4. Conferir e gerar — prévia do FPSL (o MESMO texto que será gravado) e,
     com ela limpa, "Gerar OS". Nascida a OS, o chamado vira "Virou OS".

  ⚠️ TIPO DO VEÍCULO: a tela do FPSL pré-escolhe "Carro" nos perfis que criam
  veículo. Aqui o padrão é "(manter)" -- manda `null`, e o FPSL não mexe no tipo
  do veículo que já existe (a regra do servidor é a mesma; só o padrão da tela).
=========================================================================== -->
<script setup>
import { computed, onMounted, ref } from 'vue'
import { api, ErroDeApi } from '../api/cliente.js'

const props = defineProps({ card: { type: Object, required: true } })
const emit = defineEmits(['fechar', 'gerada'])

const TIPOS_VEICULO = [['carro', 'Carro'], ['moto', 'Moto'], ['caminhao', 'Caminhão'],
  ['portatil', 'Portátil'], ['maquina', 'Máquina'], ['onibus', 'Ônibus'], ['trator', 'Trator']]

const base = computed(() => `/api/paineis/operacao/chamado/${props.card.id}/gerar-os`)
const fpsl = (sub) => `${base.value}/fpsl/${sub}`

const passo = ref(1)
const ocupado = ref(false)
const erro = ref('')
const recado = ref('')

const dados = ref(null)
const perfis = ref([])
const perfilId = ref('')
const perfil = computed(() => perfis.value.find((p) => p.id === perfilId.value) || null)
const cria = computed(() => !!perfil.value && perfil.value.etapa_placas !== 'confere')

const documento = ref('')
const cliente = ref(null)

const daBase = ref([])
const escolhida = ref('')
const linhas = ref([])
const lote = ref(null)
const perguntandoPlacas = ref(false)
let proxId = 1

const prioridades = ref([])
const prioridadeId = ref(382)
const servicoId = ref(0)
const observacao = ref('')
const modelos = ref([])
const previa = ref(null)
const perguntandoGerar = ref(false)
const resultado = ref(null)

function textoDoErro(e, padrao) {
  return e instanceof ErroDeApi ? e.message : padrao
}

async function rodar(fn, padrao) {
  ocupado.value = true
  erro.value = ''
  try {
    await fn()
  } catch (e) {
    erro.value = textoDoErro(e, padrao)
  } finally {
    ocupado.value = false
  }
}

onMounted(() => rodar(async () => {
  dados.value = await api.get(base.value)
  documento.value = dados.value.documento || ''
  observacao.value = dados.value.observacao || ''
  perfis.value = (await api.get(fpsl('perfis'))).perfis || []
}, 'Não consegui abrir a geração de OS.'))

/* ── 1 → 2 ─────────────────────────────────────────────────────────────── */
function escolherTipo() {
  if (!perfil.value) return
  // trocar de tipo recomeça a rodada (no FPSL também: `zerarRodada`)
  linhas.value = []
  lote.value = null
  previa.value = null
  servicoId.value = (perfil.value.servicos && perfil.value.servicos[0])
    ? perfil.value.servicos[0].id : 0
  passo.value = 2
}

/* ── 2: cliente pelo documento ────────────────────────────────────────── */
async function conferirCliente() {
  const doc = documento.value.replace(/\D/g, '')
  if (!doc) { erro.value = 'Informe o CNPJ ou o CPF do cliente.'; return }
  await rodar(async () => {
    cliente.value = await api.get(fpsl(`cliente?documento=${encodeURIComponent(doc)}`))
  }, 'Não consegui conferir o cliente.')
}

async function irParaPlacas() {
  if (!cliente.value || !cliente.value.harmonit) return
  await rodar(async () => {
    const d = await api.get(fpsl(
      `placas/do-cliente?cliente_harmonit_id=${encodeURIComponent(cliente.value.harmonit.id)}`))
    daBase.value = d.veiculos || []
    if (!linhas.value.length) {
      // as placas que o chamado citou e que estão na base entram sozinhas
      const doChamado = (dados.value && dados.value.placas) || []
      daBase.value
        .filter((v) => doChamado.includes(String(v.placa || '').replace(/[\s-]/g, '').toUpperCase()))
        .forEach(adicionarVeiculo)
    }
    passo.value = 3
  }, 'Não consegui ler os veículos do cliente.')
}

/* ── 3: placas ────────────────────────────────────────────────────────── */
function novaLinha(extra) {
  return { id: proxId++, situacao: null, tipo_veiculo: '', modelo_escolhido: '', ...extra }
}

function adicionarVeiculo(v) {
  if (linhas.value.some((l) => !l.recipiente && l.placa === v.placa)) return
  const saida = novaLinha({ placa: v.placa, veiculo: v.veiculo || '', daBase: true })
  linhas.value.push(saida)
  if (perfil.value && perfil.value.recipiente) {
    linhas.value.push(novaLinha({ placa: String(v.placa).replace(/\s+/g, '') + perfil.value.recipiente,
                                  veiculo: '(bancada)', recipiente: true, origem: saida.id }))
  }
}

function adicionar() {
  const v = daBase.value[+escolhida.value]
  if (!v) { erro.value = 'Escolha um veículo da lista.'; return }
  erro.value = ''
  adicionarVeiculo(v)
}

function remover(l) {
  linhas.value = linhas.value.filter((x) => x.id !== l.id && x.origem !== l.id)
}

function falhou(s) {
  if (!s) return false
  return ['harmonit', 'weso'].some(
    (sis) => s[sis] && ['confere_falta', 'falhou'].includes(s[sis].acao))
}

function situacaoTexto(s) {
  if (!s) return 'a conferir'
  const verbo = { criado: 'criado', ja_existia: 'já existia', confere_ok: 'conferido',
                  confere_falta: 'não encontrado', falhou: 'falhou' }
  return ['harmonit', 'weso'].filter((sis) => s[sis])
    .map((sis) => `${sis === 'weso' ? 'WESO' : 'Harmonit'}: ${verbo[s[sis].acao] || s[sis].acao}`
      + (s[sis].erro ? ` (${s[sis].erro})` : '')).join(' · ')
}

const pendentes = computed(() => linhas.value.filter((l) => !l.situacao || falhou(l.situacao)))
const resumoDasLinhas = computed(() => {
  const bancadas = pendentes.value.filter((l) => l.recipiente).length
  const doCliente = pendentes.value.filter((l) => !l.recipiente).length
  const partes = []
  if (doCliente) partes.push(`${doCliente} veículo(s) da base do Harmonit: confere lá e garante na WESO`)
  if (bancadas) partes.push(`${bancadas} recipiente(s) de bancada: só na WESO`)
  return partes
})
const placasProntas = computed(() => linhas.value.some((l) => !l.recipiente)
  && linhas.value.every((l) => l.situacao && !falhou(l.situacao)))

function pedirPlacas() {
  if (!pendentes.value.length) return
  // 🚨 confirma só quando ESCREVE (a regra do FPSL): `confere` só lê
  if (cria.value) perguntandoPlacas.value = true
  else gravarPlacas()
}

async function garantirLote() {
  if (lote.value) return
  const r = await api.post(fpsl('lote'), {
    perfil: perfilId.value, termo: null, documento: cliente.value.documento,
    cliente_harmonit_id: cliente.value.harmonit ? cliente.value.harmonit.id : null,
    cliente_weso_id: cliente.value.weso ? cliente.value.weso.id : null })
  lote.value = r.lote
}

async function gravarPlacas() {
  perguntandoPlacas.value = false
  await rodar(async () => {
    await garantirLote()
    // 🚨 SEQUENCIAL, como no FPSL: a WESO oscila, e falha por tempo pode ter gravado
    for (const l of pendentes.value) {
      recado.value = `Conferindo ${l.placa}…`
      try {
        l.situacao = await api.post(fpsl('placas/uma'), {
          lote: lote.value, placa: l.placa, descricao: l.veiculo, recipiente: !!l.recipiente,
          cliente_harmonit_id: cliente.value.harmonit ? cliente.value.harmonit.id : null,
          documento: cliente.value.documento })
      } catch (e) {
        l.situacao = { weso: { acao: 'falhou', erro: textoDoErro(e, 'sem resposta') } }
      }
    }
    recado.value = ''
    const ruins = linhas.value.filter((l) => falhou(l.situacao)).length
    if (ruins) erro.value = `${ruins} linha(s) com problema. Corrija e tente de novo.`
  }, 'Não consegui conferir as placas.')
}

async function irParaConferir() {
  if (!placasProntas.value) return
  await rodar(async () => {
    if (!prioridades.value.length) {
      const d = await api.get(fpsl('prioridades'))
      prioridades.value = d.prioridades || []
      prioridadeId.value = d.default || 382
      modelos.value = (await api.get(fpsl('modelos'))).modelos || []
    }
    previa.value = null
    passo.value = 4
  }, 'Não consegui carregar o cabeçalho da OS.')
}

/* ── 4: prévia e geração ──────────────────────────────────────────────── */
function corpoOS(confirmar) {
  return {
    perfil: perfilId.value,
    cliente_id: cliente.value && cliente.value.harmonit ? cliente.value.harmonit.id : 0,
    lote: lote.value, termo: '', termo_relacionado: '',
    observacao: observacao.value,
    valor_ressarcimento: null, motivo_financeira_zero: '', problema_id: null,
    produto_servico_id: +servicoId.value || 0,
    prioridade_id: +prioridadeId.value || 382,
    placas: linhas.value.filter((l) => !l.recipiente).map((l) => ({
      placa: l.placa, veiculo: l.veiculo, placa_entrada: null, veiculo_entrada: '',
      modelo_escolhido: l.modelo_escolhido || null, novo_contrato: null,
      tipo_veiculo: cria.value ? (l.tipo_veiculo || null) : null,
      weso_veiculo_id: (l.situacao && l.situacao.weso && l.situacao.weso.id) || null,
    })),
    itens: [], confirmar: !!confirmar, confirmar_duplicado: false, so_operacionais: false,
  }
}

const semModelo = computed(() => (previa.value && previa.value.placas || [])
  .filter((p) => !p.modelo_na_weso))

function linhaDaPlaca(placa) {
  return linhas.value.find((l) => !l.recipiente && l.placa === placa)
}

async function conferirPrevia() {
  perguntandoGerar.value = false
  await rodar(async () => {
    previa.value = await api.post(fpsl('os/previa'), corpoOS(false))
  }, 'Não consegui montar a prévia.')
}

async function gerar() {
  perguntandoGerar.value = false
  await rodar(async () => {
    resultado.value = await api.post(`${base.value}/gerar`, corpoOS(true))
    if (resultado.value.chamado_finalizado) emit('gerada', resultado.value)
  }, 'Não consegui gerar a OS.')
}

const corDoSemaforo = { verde: 'chip--ok', amarelo: 'chip--aviso', vermelho: 'chip--erro' }
</script>

<template>
  <Teleport to="body">
    <div class="modal modal--gerar-os" role="dialog" aria-modal="true"
         aria-label="Gerar OS do chamado" @click.self="emit('fechar')">
      <div class="modal__caixa gos__caixa">
        <header class="gos__topo">
          <h2 class="modal__titulo">Gerar OS do chamado #{{ card.id }}</h2>
          <ol class="gos__passos">
            <li v-for="(t, i) in ['Tipo', 'Cliente', 'Placas', 'Conferir e gerar']" :key="t"
                :class="{ 'gos__passo--atual': passo === i + 1 }">{{ i + 1 }}. {{ t }}</li>
          </ol>
        </header>

        <div class="gos__corpo">
          <!-- 1. TIPO -->
          <section v-if="passo === 1" aria-label="Tipo de manutenção">
            <label v-for="p in perfis" :key="p.id" class="gos__opcao">
              <input v-model="perfilId" type="radio" name="gos-perfil" :value="p.id">
              <span>{{ p.label }}</span>
            </label>
          </section>

          <!-- 2. CLIENTE -->
          <section v-else-if="passo === 2" aria-label="Cliente">
            <label class="gos__campo">CNPJ ou CPF
              <span class="gos__linha">
                <input v-model="documento" class="campo__entrada" name="gos-documento"
                       inputmode="numeric" @keyup.enter="conferirCliente">
                <button class="botao botao--contorno" type="button" :disabled="ocupado"
                        @click="conferirCliente">Conferir</button>
              </span>
            </label>
            <div v-if="cliente" class="gos__cliente">
              <p><strong>Harmonit:</strong> {{ cliente.harmonit ? cliente.harmonit.nome : 'não encontrado' }}</p>
              <p><strong>WESO:</strong> {{ cliente.weso ? cliente.weso.nome : 'não encontrado' }}</p>
              <p v-if="cliente.recado" class="gos__recado">{{ cliente.recado }}</p>
            </div>
          </section>

          <!-- 3. PLACAS -->
          <section v-else-if="passo === 3" aria-label="Placas">
            <span class="gos__linha">
              <select v-model="escolhida" class="campo__entrada" name="gos-veiculo">
                <option value="" disabled>Veículo da base do cliente</option>
                <option v-for="(v, n) in daBase" :key="v.placa" :value="String(n)">
                  {{ v.placa }} — {{ v.veiculo }}</option>
              </select>
              <button class="botao botao--contorno" type="button" @click="adicionar">Adicionar</button>
            </span>
            <table v-if="linhas.length" class="tabela gos__tabela">
              <thead><tr><th>Placa</th><th>Veículo</th><th v-if="cria">Tipo</th>
                <th>Situação</th><th></th></tr></thead>
              <tbody>
                <tr v-for="l in linhas" :key="l.id" :class="{ 'gos__falhou': falhou(l.situacao) }">
                  <td><strong>{{ l.placa }}</strong></td>
                  <td>{{ l.veiculo }}</td>
                  <td v-if="cria">
                    <select v-if="!l.recipiente" v-model="l.tipo_veiculo" class="campo__entrada"
                            :name="`gos-tipo-${l.id}`">
                      <option value="">(manter)</option>
                      <option v-for="[v, r] in TIPOS_VEICULO" :key="v" :value="v">{{ r }}</option>
                    </select>
                  </td>
                  <td class="gos__situacao">{{ situacaoTexto(l.situacao) }}</td>
                  <td><button v-if="!l.recipiente && !l.situacao" class="botao botao--fantasma botao--pequeno"
                              type="button" @click="remover(l)">Tirar</button></td>
                </tr>
              </tbody>
            </table>
            <p v-if="recado" class="gos__recado">{{ recado }}</p>
            <div v-if="perguntandoPlacas" class="gos__pergunta">
              <p>Prosseguir com {{ pendentes.length }} linha(s)?</p>
              <ul><li v-for="t in resumoDasLinhas" :key="t">{{ t }}</li></ul>
              <span class="gos__linha">
                <button class="botao" type="button" :disabled="ocupado" @click="gravarPlacas">Prosseguir</button>
                <button class="botao botao--fantasma" type="button" @click="perguntandoPlacas = false">Cancelar</button>
              </span>
            </div>
          </section>

          <!-- 4. CONFERIR E GERAR -->
          <section v-else aria-label="Conferir e gerar">
            <div class="gos__grade">
              <label class="gos__campo">Serviço
                <select v-model="servicoId" class="campo__entrada" name="gos-servico">
                  <option v-for="s in (perfil && perfil.servicos) || []" :key="s.id" :value="s.id">
                    {{ s.descricao }} (#{{ s.id }})</option>
                </select>
              </label>
              <label class="gos__campo">Prioridade
                <select v-model="prioridadeId" class="campo__entrada" name="gos-prioridade">
                  <option v-for="p in prioridades" :key="p.id" :value="p.id">{{ p.descricao }}</option>
                </select>
              </label>
            </div>
            <label class="gos__campo">Observação
              <textarea v-model="observacao" class="campo__entrada" name="gos-observacao" rows="4"></textarea>
            </label>

            <div v-if="semModelo.length" class="gos__modelos">
              <p><strong>Modelo do equipamento</strong></p>
              <label v-for="p in semModelo" :key="p.placa" class="gos__campo">
                {{ p.placa }} — {{ p.recado || p.motivo }}
                <select v-if="linhaDaPlaca(p.placa)" v-model="linhaDaPlaca(p.placa).modelo_escolhido"
                        class="campo__entrada" :name="`gos-modelo-${p.placa}`">
                  <option value="">(deixar em branco)</option>
                  <option v-for="m in modelos" :key="m.modelo" :value="m.modelo">{{ m.modelo }}</option>
                </select>
              </label>
            </div>

            <div v-if="previa && !resultado" class="gos__previa">
              <p v-for="a in previa.avisos || []" :key="a" class="aviso aviso--atencao">{{ a }}</p>
              <p v-for="p in previa.pendentes || []" :key="p" class="aviso aviso--erro">{{ p }}</p>
              <ol class="gos__oss">
                <li v-for="(o, i) in previa.operacoes || []" :key="i">{{ o.descricao }}</li>
              </ol>
            </div>

            <div v-if="resultado" class="gos__resultado">
              <p v-for="(c, i) in resultado.criadas || []" :key="i">
                <span class="chip" :class="corDoSemaforo[c.semaforo]">
                  {{ c.ok ? `OS ${c.numero_ordem || c.os_id}` : 'Não criada' }}</span>
                {{ c.placa }} {{ c.erro || '' }}
                <template v-if="c.materiais_erro && c.materiais_erro.length">
                  — materiais recusados: {{ c.materiais_erro.join('; ') }}</template>
              </p>
              <p v-if="resultado.chamado_finalizado" class="aviso aviso--ok">
                Chamado finalizado como "Virou OS".</p>
            </div>

            <div v-if="perguntandoGerar" class="gos__pergunta">
              <p>Gerar {{ (previa.operacoes || []).length }} OS no Harmonit?</p>
              <span class="gos__linha">
                <button class="botao" type="button" :disabled="ocupado" @click="gerar">Gerar OS</button>
                <button class="botao botao--fantasma" type="button" @click="perguntandoGerar = false">Cancelar</button>
              </span>
            </div>
          </section>

          <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
        </div>

        <footer class="modal__acoes gos__rodape">
          <button v-if="passo > 1 && !resultado" class="botao botao--fantasma" type="button"
                  :disabled="ocupado" @click="passo -= 1">Voltar</button>
          <button v-if="passo === 1" class="botao" type="button" :disabled="!perfil"
                  @click="escolherTipo">Avançar</button>
          <button v-else-if="passo === 2" class="botao" type="button"
                  :disabled="ocupado || !cliente || !cliente.harmonit" @click="irParaPlacas">Avançar</button>
          <template v-else-if="passo === 3">
            <button class="botao botao--contorno" type="button"
                    :disabled="ocupado || !pendentes.length" @click="pedirPlacas">
              {{ cria ? 'Cadastrar' : 'Conferir' }}</button>
            <button class="botao" type="button" :disabled="ocupado || !placasProntas"
                    @click="irParaConferir">Avançar</button>
          </template>
          <template v-else-if="!resultado">
            <button class="botao botao--contorno" type="button" :disabled="ocupado"
                    @click="conferirPrevia">Conferir prévia</button>
            <button class="botao" type="button"
                    :disabled="ocupado || !previa || !previa.pode_gerar || perguntandoGerar"
                    @click="perguntandoGerar = true">Gerar OS</button>
          </template>
          <button class="botao botao--fantasma" type="button" @click="emit('fechar')">
            {{ resultado ? 'Fechar' : 'Cancelar' }}</button>
        </footer>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
/* Por cima do card do chamado (+5) e abaixo do aviso do disparo (+30). */
.modal--gerar-os { z-index: calc(var(--z-modal, 50) + 20); }
.gos__caixa {
  width: min(860px, 100%);
  max-width: min(860px, 100%);
  max-height: min(90vh, 900px);
  display: flex;
  flex-direction: column;
  padding: 0;
  overflow: hidden;
}
.gos__topo { padding: var(--e-4) var(--e-5) var(--e-2); border-bottom: 1px solid var(--borda); }
.gos__passos {
  display: flex; flex-wrap: wrap; gap: var(--e-2) var(--e-4);
  margin: 0; padding: 0; list-style: none;
  font-size: var(--txt-sm); color: var(--texto-fraco);
}
.gos__passo--atual { color: var(--acento); font-weight: var(--peso-forte); }
.gos__corpo { flex: 1 1 auto; overflow-y: auto; padding: var(--e-4) var(--e-5); min-width: 0; }
.gos__rodape { padding: var(--e-3) var(--e-5); border-top: 1px solid var(--borda); margin-top: 0; }
.gos__opcao { display: flex; align-items: center; gap: var(--e-2); padding: var(--e-2) 0; cursor: pointer; }
.gos__campo {
  display: flex; flex-direction: column; gap: var(--e-1);
  margin-bottom: var(--e-3); font-size: var(--txt-sm); color: var(--texto-fraco); min-width: 0;
}
.gos__linha { display: flex; flex-wrap: wrap; gap: var(--e-2); align-items: center; }
.gos__linha .campo__entrada { flex: 1 1 200px; min-width: 0; }
.gos__grade { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: var(--e-3); }
.gos__cliente { margin-top: var(--e-3); }
.gos__cliente p { margin: 0 0 var(--e-1); }
.gos__recado { color: var(--texto-fraco); font-size: var(--txt-sm); }
.gos__tabela { width: 100%; margin-top: var(--e-3); display: block; overflow-x: auto; }
.gos__situacao { font-size: var(--txt-sm); }
.gos__falhou { background: var(--erro-suave); }
.gos__pergunta {
  margin-top: var(--e-3); padding: var(--e-3);
  border: 1px solid var(--borda); border-radius: var(--r-sm);
}
.gos__pergunta p { margin: 0 0 var(--e-2); }
.gos__pergunta ul { margin: 0 0 var(--e-2); padding-left: var(--e-5); }
.gos__modelos { margin-top: var(--e-2); }
.gos__previa { margin-top: var(--e-3); }
.gos__oss { margin: var(--e-2) 0 0; padding-left: var(--e-5); font-size: var(--txt-sm); }
.gos__resultado { margin-top: var(--e-3); }
.gos__resultado p { margin: 0 0 var(--e-2); }
</style>
