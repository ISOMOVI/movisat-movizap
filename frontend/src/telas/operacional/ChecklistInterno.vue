<script setup>
/* ============================================================================
   OPE_3.1 — Checklist interno. 14/12/2026. Dado no FPSL INTERNO.
   🔵 Dele: esta tela é SÓ do checklist do técnico (o que hoje é o "Serviços
   Técnicos" do DataScope). 🚨 NÃO é o "Checklist de Cards" (`CFG_17.1`), que é
   o checklist das ETAPAS do Painel de Operação e mora em Configurações: em
   14/12 eu pus aqui uma aba "Por etapa" apontando para lá e ele corrigiu --
   *"acho que confundiu o Checklist das etapas do painel operacional com o
   checklist do técnico"*. São duas coisas; uma não aponta para a outra.

   Abas: Respostas · Checklist técnico (o operador preenche, com as fotos que o
   técnico mandou) · Perguntas (as perguntas por TIPO de OS, `ChecklistPerguntas.vue`).
   O técnico preenche pelo LINK gerado dentro da OS. A resposta
   nasce ligada à OS e ao veículo: o número da OS carrega veículo, cliente e técnico.
   ============================================================================ */
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'

import { interno } from '../../api/fpslInterno.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import ChecklistPerguntas from './ChecklistPerguntas.vue'

const rota = useRoute()
const aba = ref('respostas')
const erro = ref('')
const aviso = ref('')
const txt = (e) => (e && e.message) || String(e)
const quando = (iso) => (iso || '').replace('T', ' ').slice(0, 16)
function limpar() { erro.value = ''; aviso.value = '' }
const ROTULO_ESTADO = { recebido: 'Recebido', aprovado: 'Aprovado', devolvido: 'Devolvido' }

/* ------------------------------- Respostas ------------------------------ */
const respostas = ref([])
const estado = ref('')
const aberta = ref(null)
const imagens = reactive({})       // id do arquivo -> URL do blob
const motivo = ref('')

async function carregar() {
  limpar()
  try { respostas.value = (await interno.get('checklist/respostas' + (estado.value ? '?estado=' + estado.value : ''))).itens } catch (e) { erro.value = txt(e) }
}
async function abrir(id) {
  limpar(); motivo.value = ''
  try {
    const d = await interno.get('checklist/resposta/' + id)
    aberta.value = d
    for (const a of d.arquivos) {
      if (!imagens[a.id]) interno.blob('checklist/arquivo/' + a.id).then((b) => { imagens[a.id] = URL.createObjectURL(b) }).catch(() => {})
    }
  } catch (e) { erro.value = txt(e) }
}
function rotuloDoCampo(nome) {
  const c = aberta.value.modelo.campos.find((x) => x.nome === nome)
  return c ? c.rotulo : nome
}
const valores = computed(() => {
  const d = aberta.value
  if (!d) return []
  return d.modelo.campos.filter((c) => !['foto', 'assinatura'].includes(c.tipo))
    .map((c) => [c.rotulo, Array.isArray(d.resposta.valores[c.nome]) ? d.resposta.valores[c.nome].join(', ') : d.resposta.valores[c.nome]])
    .filter((x) => x[1] !== undefined && x[1] !== '')
})
async function mudar(novo) {
  limpar()
  try {
    await interno.post(`checklist/resposta/${aberta.value.resposta.id}/estado`, { estado: novo, motivo: motivo.value })
    await abrir(aberta.value.resposta.id); carregar()
  } catch (e) { erro.value = txt(e) }
}

/* --------------------------- Checklist técnico -------------------------- */
const modelo = ref(null)
/* 🆕 14/12: as perguntas são por TIPO de OS (aba Perguntas). O tipo vem da OS carregada; o operador pode trocar. */
const tipos = ref([])
const tipoSlug = ref('checklist-servico')
async function trocarTipo() {
  limpar()
  try { modelo.value = await interno.get('checklist/modelo/' + tipoSlug.value) } catch (e) { erro.value = txt(e); return }
  form.valores = {}; form.arquivos = {}
  for (const c of modelo.value.campos) if (c.tipo === 'marcar') form.valores[c.nome] = []
  for (const k of Object.keys(assinou)) assinou[k] = false
}
const enviando = ref(false)
const form = reactive({ numero_os: '', veiculo_id: '', veiculo: '', cliente: '', tecnico: '', iniciado_em: '', valores: {}, arquivos: {} })
/* 🆕 14/12 (tarde): são DUAS assinaturas (quem acompanhou e o técnico), cada uma no seu canvas, pelo nome do campo.
   Quando é o operador que preenche, elas são opcionais (o servidor decide); pelo link do técnico, obrigatórias. */
const telas = {}                   // nome do campo -> canvas
const assinou = reactive({})       // nome do campo -> desenhou algo
let desenhando = false
function guardarTela(nome, el) { if (el) telas[nome] = el }

const etapas = computed(() => {
  const saida = []
  for (const c of (modelo.value ? modelo.value.campos : [])) {
    let e = saida.find((x) => x.titulo === c.etapa)
    if (!e) { e = { titulo: c.etapa, campos: [] }; saida.push(e) }
    e.campos.push(c)
  }
  return saida
})
async function preparar() {
  limpar()
  try {
    if (!tipos.value.length) tipos.value = (await interno.get('checklist/modelos')).itens.filter((m) => m.ativo)
    modelo.value = await interno.get('checklist/modelo/' + tipoSlug.value)
  } catch (e) { erro.value = txt(e); return }
  Object.assign(form, { veiculo_id: '', veiculo: '', cliente: '', tecnico: '', iniciado_em: new Date().toISOString(), valores: {}, arquivos: {} })
  for (const c of modelo.value.campos) if (c.tipo === 'marcar') form.valores[c.nome] = []
  for (const k of Object.keys(assinou)) assinou[k] = false
  await nextTick()
  for (const t of Object.values(telas)) {
    const g = t.getContext && t.getContext('2d')
    if (!g) continue                 // navegador sem canvas 2D: o campo fica, sem fundo pintado
    g.fillStyle = '#fff'; g.fillRect(0, 0, t.width, t.height)
    g.strokeStyle = '#111'; g.lineWidth = 2; g.lineCap = 'round'
  }
}
async function carregarOS() {
  limpar()
  if (!String(form.numero_os).trim()) { erro.value = 'Informe o número da OS.'; return }
  try {
    const d = await interno.get('os/' + String(form.numero_os).trim())
    form.veiculo_id = d.os.veiculo_id == null ? '' : String(d.os.veiculo_id)
    form.veiculo = d.os.placa || ''
    form.cliente = d.os.cliente_nome || ''
    if (d.checklist_modelo && d.checklist_modelo !== tipoSlug.value) { tipoSlug.value = d.checklist_modelo; await trocarTipo() }      // o tipo de checklist que vale para esta OS
    const resp = (d.tecnicos || []).find((t) => t.responsavel) || (d.tecnicos || [])[0]
    if (resp && !form.tecnico) form.tecnico = resp.nome
  } catch (e) { erro.value = txt(e) }
}
function ponto(t, e) {
  const r = t.getBoundingClientRect()
  return [(e.clientX - r.left) * (t.width / r.width), (e.clientY - r.top) * (t.height / r.height)]
}
function assinarInicio(nome, e) { desenhando = true; const t = telas[nome]; const [x, y] = ponto(t, e); const g = t.getContext('2d'); g.beginPath(); g.moveTo(x, y) }
function assinarMove(nome, e) {
  if (!desenhando) return
  const t = telas[nome]; const [x, y] = ponto(t, e); const g = t.getContext('2d'); g.lineTo(x, y); g.stroke(); assinou[nome] = true
}
function assinarFim() { desenhando = false }
function limparAssinatura(nome) {
  const t = telas[nome]; const g = t.getContext('2d')
  g.fillStyle = '#fff'; g.fillRect(0, 0, t.width, t.height); assinou[nome] = false
}
/* A foto do celular é reduzida no aparelho antes de subir (lado maior 1600 px). */
function reduzir(arquivo) {
  return new Promise((resolve) => {
    if (!arquivo.type || !arquivo.type.startsWith('image/')) { resolve(arquivo); return }
    const img = new Image()
    img.onload = () => {
      const k = Math.min(1, 1600 / Math.max(img.width, img.height))
      const c = document.createElement('canvas')
      c.width = Math.round(img.width * k); c.height = Math.round(img.height * k)
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height)
      c.toBlob((b) => resolve(b || arquivo), 'image/jpeg', 0.82)
      URL.revokeObjectURL(img.src)
    }
    img.onerror = () => resolve(arquivo)
    img.src = URL.createObjectURL(arquivo)
  })
}
async function escolherFoto(campo, e) {
  const novos = []
  for (const a of e.target.files) novos.push(await reduzir(a))
  form.arquivos[campo.nome] = campo.multiplo ? (form.arquivos[campo.nome] || []).concat(novos) : novos.slice(0, 1)
}
function posicao() {
  return new Promise((resolve) => {
    if (!navigator.geolocation) { resolve(null); return }
    navigator.geolocation.getCurrentPosition((p) => resolve(p.coords), () => resolve(null), { timeout: 5000 })
  })
}
async function enviar() {
  limpar(); enviando.value = true
  try {
    const f = new FormData()
    f.append('valores', JSON.stringify(form.valores))
    f.append('veiculo_id', form.veiculo_id)
    f.append('numero_os', String(form.numero_os).trim())
    f.append('tecnico', form.tecnico)
    f.append('modelo', tipoSlug.value)
    f.append('iniciado_em', form.iniciado_em)
    const onde = await posicao()
    if (onde) { f.append('latitude', String(onde.latitude)); f.append('longitude', String(onde.longitude)) }
    for (const [campo, lista] of Object.entries(form.arquivos)) lista.forEach((b, i) => f.append('arquivos', b, `${campo}__${campo}_${i}.jpg`))
    for (const [nome, fez] of Object.entries(assinou)) if (fez) f.append('arquivos', await new Promise((r) => telas[nome].toBlob(r, 'image/png')), `${nome}__${nome}.png`)
    const r = await interno.enviar('checklist/resposta', f)
    aba.value = 'respostas'; form.numero_os = ''
    await carregar()
    aviso.value = 'Checklist recebido (nº ' + r.id + ').'
  } catch (e) { erro.value = txt(e) } finally { enviando.value = false }
}

async function trocar(a) {
  aba.value = a; limpar()
  if (a === 'respostas') carregar()
  if (a === 'tecnico') await preparar()
}
onMounted(async () => {
  if (rota.query.os) {
    form.numero_os = String(rota.query.os)
    await trocar('tecnico'); await carregarOS()
  } else carregar()
})
</script>

<template>
  <div class="tela ope">
    <header class="tela__cabecalho">
      <div>
        <h1>Checklist interno</h1>
        <AjudaDaTela>
          O checklist do técnico: as <strong>respostas</strong> recebidas, o <strong>preenchimento</strong> pelo operador a partir do número da OS, e as <strong>perguntas</strong> de cada tipo de OS. O técnico preenche pelo link gerado dentro da OS.
        </AjudaDaTela>
      </div>
    </header>

    <nav class="ope__abas" role="tablist" aria-label="Abas do Checklist interno">
      <button type="button" role="tab" class="ope__aba" :class="{ 'ope__aba--ativa': aba === 'respostas' }" :aria-selected="aba === 'respostas'" @click="trocar('respostas')">Respostas</button>
      <button type="button" role="tab" class="ope__aba" :class="{ 'ope__aba--ativa': aba === 'tecnico' }" :aria-selected="aba === 'tecnico'" @click="trocar('tecnico')">Checklist técnico</button>
      <button type="button" role="tab" class="ope__aba" :class="{ 'ope__aba--ativa': aba === 'perguntas' }" :aria-selected="aba === 'perguntas'" @click="trocar('perguntas')">Perguntas</button>
    </nav>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
    <p v-if="aviso" class="ope__ok" role="status">{{ aviso }}</p>

    <!-- =============================== RESPOSTAS ============================== -->
    <section v-if="aba === 'respostas'">
      <div class="cartao ope__bloco">
        <div class="ope__filtros">
          <label class="ope__campo">Estado
            <select v-model="estado" @change="carregar">
              <option value="">Todos</option><option value="recebido">Recebido</option><option value="aprovado">Aprovado</option><option value="devolvido">Devolvido</option>
            </select>
          </label>
        </div>
        <table class="tabela">
          <thead><tr><th>Nº</th><th>OS</th><th>Veículo</th><th>Cliente</th><th>Técnico</th><th>Enviado</th><th>Arquivos</th><th>Estado</th><th></th></tr></thead>
          <tbody>
            <tr v-for="r in respostas" :key="r.id">
              <td>{{ r.id }}</td><td>{{ r.numero_os || '—' }}</td><td>{{ r.ident || '—' }}</td><td>{{ r.razao || '—' }}</td><td>{{ r.tecnico }}</td>
              <td>{{ quando(r.enviado_em) }}</td><td>{{ r.arquivos }}</td><td>{{ ROTULO_ESTADO[r.estado] }}</td>
              <td><button type="button" class="botao botao--contorno botao--pequeno" @click="abrir(r.id)">Abrir</button></td>
            </tr>
            <tr v-if="!respostas.length"><td colspan="9" class="apagado">Nenhum checklist.</td></tr>
          </tbody>
        </table>
      </div>

      <div v-if="aberta" class="cartao ope__bloco">
        <div class="ope__ficha-topo">
          <h2>Checklist nº {{ aberta.resposta.id }} · {{ ROTULO_ESTADO[aberta.resposta.estado] }}</h2>
          <button type="button" class="botao botao--contorno botao--pequeno" @click="aberta = null">Fechar</button>
        </div>
        <dl class="ope__dados">
          <dt>OS</dt><dd>{{ aberta.resposta.numero_os || '—' }}</dd>
          <dt>Veículo</dt><dd>{{ aberta.resposta.ident || '—' }} · {{ aberta.resposta.razao || '—' }}</dd>
          <dt>Técnico</dt><dd>{{ aberta.resposta.tecnico }}</dd>
          <dt>Início</dt><dd>{{ quando(aberta.resposta.iniciado_em) }}</dd>
          <dt>Envio</dt><dd>{{ quando(aberta.resposta.enviado_em) }}</dd>
          <template v-for="v in valores" :key="v[0]"><dt>{{ v[0] }}</dt><dd>{{ v[1] }}</dd></template>
        </dl>
        <div class="ope__fotos">
          <figure v-for="a in aberta.arquivos" :key="a.id">
            <img v-if="imagens[a.id]" :src="imagens[a.id]" :alt="rotuloDoCampo(a.campo)">
            <figcaption>{{ rotuloDoCampo(a.campo) }}</figcaption>
          </figure>
        </div>
        <div v-if="aberta.resposta.estado === 'recebido'" class="ope__rodape">
          <label class="ope__campo ope__campo--largo">Motivo da devolução<input v-model="motivo" type="text"></label>
          <button type="button" class="botao botao--contorno" @click="mudar('devolvido')">Devolver</button>
          <button type="button" class="botao" @click="mudar('aprovado')">Aprovar</button>
        </div>
        <p v-else-if="aberta.resposta.estado_por">{{ ROTULO_ESTADO[aberta.resposta.estado] }} por {{ aberta.resposta.estado_por }} em {{ quando(aberta.resposta.estado_em) }}<span v-if="aberta.resposta.estado_motivo"> · {{ aberta.resposta.estado_motivo }}</span></p>
      </div>
    </section>

    <!-- ========================== CHECKLIST TÉCNICO =========================== -->
    <ChecklistPerguntas v-if="aba === 'perguntas'" />

    <form v-if="aba === 'tecnico' && modelo" class="cartao ope__bloco" @submit.prevent="enviar">
      <h2>Checklist do serviço · {{ modelo.titulo }}</h2>
      <div class="ope__filtros">
        <label class="ope__campo">Nº da OS<input v-model="form.numero_os" type="text" inputmode="numeric" required @keydown.enter.prevent="carregarOS"></label>
        <button type="button" class="botao botao--contorno botao--pequeno" @click="carregarOS">Carregar OS</button>
        <label class="ope__campo">Veículo<input :value="form.veiculo" type="text" readonly></label>
        <label class="ope__campo ope__campo--largo">Cliente<input :value="form.cliente" type="text" readonly></label>
        <label class="ope__campo">Técnico<input v-model="form.tecnico" type="text" required></label>
        <label class="ope__campo">Tipo de checklist
          <select v-model="tipoSlug" aria-label="Tipo de checklist" @change="trocarTipo"><option v-for="t in tipos" :key="t.slug" :value="t.slug">{{ t.titulo }}</option></select>
        </label>
      </div>
      <fieldset v-for="e in etapas" :key="e.titulo" class="ope__etapa">
        <legend>{{ e.titulo }}</legend>
        <div class="ope__grade">
          <template v-for="c in e.campos" :key="c.nome">
            <label v-if="c.tipo === 'lista'" class="ope__campo">{{ c.rotulo }}
              <select v-model="form.valores[c.nome]" :required="c.obrigatorio"><option value="">Escolha</option><option v-for="o in c.opcoes" :key="o" :value="o">{{ o }}</option></select>
            </label>
            <label v-else-if="c.tipo === 'numero'" class="ope__campo">{{ c.rotulo }}<input v-model="form.valores[c.nome]" type="text" inputmode="decimal" :required="c.obrigatorio"></label>
            <label v-else-if="c.tipo === 'texto'" class="ope__campo">{{ c.rotulo }}<input v-model="form.valores[c.nome]" type="text" :required="c.obrigatorio"></label>
            <label v-else-if="c.tipo === 'texto_longo'" class="ope__campo ope__campo--inteiro">{{ c.rotulo }}<textarea v-model="form.valores[c.nome]" rows="2"></textarea></label>
            <div v-else-if="c.tipo === 'marcar'" class="ope__campo ope__campo--inteiro">{{ c.rotulo }}
              <div><label v-for="o in c.opcoes" :key="o" class="ope__marca"><input v-model="form.valores[c.nome]" type="checkbox" :value="o"> {{ o }}</label></div>
            </div>
            <label v-else-if="c.tipo === 'foto'" class="ope__campo ope__foto">{{ c.rotulo }}
              <input type="file" accept="image/*" :multiple="!!c.multiplo" @change="escolherFoto(c, $event)">
              <span class="apagado pequeno">{{ (form.arquivos[c.nome] || []).length ? (form.arquivos[c.nome].length + ' foto(s)') : (c.obrigatorio ? 'obrigatória' : 'opcional') }}</span>
            </label>
            <div v-else-if="c.tipo === 'assinatura'" class="ope__campo ope__campo--inteiro">{{ c.rotulo }}
              <canvas :ref="(el) => guardarTela(c.nome, el)" width="600" height="180" class="ope__assinatura"
                      @pointerdown.prevent="assinarInicio(c.nome, $event)" @pointermove.prevent="assinarMove(c.nome, $event)" @pointerup="assinarFim" @pointerleave="assinarFim"></canvas>
              <button type="button" class="botao botao--contorno botao--pequeno" @click="limparAssinatura(c.nome)">Limpar assinatura</button>
            </div>
          </template>
        </div>
      </fieldset>
      <div class="ope__rodape">
        <button type="submit" class="botao" :disabled="enviando">{{ enviando ? 'Enviando…' : 'Enviar checklist' }}</button>
      </div>
    </form>
  </div>
</template>

<style scoped src="./operacional.css"></style>
