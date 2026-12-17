<script setup>
/* ============================================================================
   Checklist do técnico pelo LINK da OS (`forms.movisat.com.br/f/checklist?c=<token>`).
   14/12/2026. Página pública, sem login: quem abre é o técnico, no navegador
   do celular. Mora no bundle público (o mesmo dos formulários), nunca no painel.

   🔵 Dele, 14/12: "precisa ser objetivo pro técnico pegar e já iniciar o
   preenchimento, podendo voltar e preencher como ele quiser as abas, que
   nascem fechadas mesmo"; "vários campos já podem ser preenchidos com dados da
   OS e não precisam aparecer nas etapas"; "permitir tirar foto de cada etapa
   ou escolher da biblioteca"; identificação e documento de quem acompanhou,
   assinatura dele na tela e a do técnico também.

   · O que a OS já sabe (serviço, cliente, placa, técnico) vem pronto no topo e
     NÃO é campo. As etapas nascem fechadas e não trancam: a ordem é do técnico.
   · 🆕 16/12 (dele): link novo sobre o mesmo atendimento REABRE a resposta já enviada -- a página nasce
     preenchida (`ctx.anterior`), foto e assinatura que não forem refeitas continuam valendo.
   · O link é só desta OS, vence, e morre ao enviar. O que vale é o servidor:
     ele confere tudo de novo e diz o que falta.
   · O texto digitado fica guardado no aparelho enquanto o link vale (as fotos
     não: o navegador não deixa guardar arquivo escolhido).
   ============================================================================ */
import { computed, nextTick, onMounted, reactive, ref } from 'vue'

import logo from './movisat_logo.png'

const token = new URLSearchParams(window.location.search).get('c') || ''
const CHAVE = 'movisat.checklist.' + token
const estado = ref('carregando')        // carregando | pronto | invalido | enviado
const ctx = ref(null)
const valores = reactive({})
const arquivos = reactive({})           // campo -> [{ blob, url }]
const assinou = reactive({})            // campo -> desenhou
const telas = {}
const aberta = ref('')                  // título da etapa aberta ('' = todas fechadas)
const erro = ref('')
const enviando = ref(false)
const iniciadoEm = new Date().toISOString()
const recebido = ref(null)
const jaTem = reactive({})              // campo -> quantos arquivos a resposta já enviada tem (correção pelo link novo)

const etapas = computed(() => {
  const saida = []
  for (const c of (ctx.value ? ctx.value.modelo.campos : [])) {
    let e = saida.find((x) => x.titulo === c.etapa)
    if (!e) { e = { titulo: c.etapa, campos: [] }; saida.push(e) }
    e.campos.push(c)
  }
  return saida
})
function preenchido(c) {
  if (c.tipo === 'foto') return (arquivos[c.nome] || []).length > 0 || (jaTem[c.nome] || 0) > 0
  if (c.tipo === 'assinatura') return !!assinou[c.nome] || (jaTem[c.nome] || 0) > 0
  const v = valores[c.nome]
  return Array.isArray(v) ? v.length > 0 : String(v ?? '').trim() !== ''
}
const faltam = (e) => e.campos.filter((c) => c.obrigatorio && !preenchido(c))
const totalFaltando = computed(() => etapas.value.reduce((n, e) => n + faltam(e).length, 0))
const quando = (iso) => { if (!iso) return ''; const d = new Date(iso); return Number.isNaN(d.getTime()) ? iso : d.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }).replace(',', '') }

function guardar() { try { localStorage.setItem(CHAVE, JSON.stringify(valores)) } catch { /* aparelho sem espaço: segue sem guardar */ } }
async function abrir(titulo) {
  aberta.value = aberta.value === titulo ? '' : titulo
  await nextTick()
  for (const t of Object.values(telas)) if (t && !t.dataset.pronto && t.getContext && t.getContext('2d')) { pintar(t); t.dataset.pronto = '1' }
  if (aberta.value) document.getElementById('etapa-' + etapas.value.findIndex((e) => e.titulo === titulo))?.scrollIntoView({ block: 'start', behavior: 'smooth' })
}
function irParaOQueFalta() { const e = etapas.value.find((x) => faltam(x).length); if (e && aberta.value !== e.titulo) abrir(e.titulo) }

/* ------------------------------- fotos ------------------------------- */
/* A foto é reduzida no aparelho antes de subir (lado maior 1600 px): 10 fotos de celular passariam do teto do envio. */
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
async function escolher(campo, e) {
  const novos = []
  for (const a of e.target.files) { const b = await reduzir(a); novos.push({ blob: b, url: URL.createObjectURL(b) }) }
  e.target.value = ''
  if (!novos.length) return
  arquivos[campo.nome] = campo.multiplo ? (arquivos[campo.nome] || []).concat(novos) : novos.slice(0, 1)
}
function tirarFoto(campo, i) { arquivos[campo.nome] = arquivos[campo.nome].filter((_, k) => k !== i) }

/* ----------------------------- assinaturas ----------------------------- */
let desenhando = false
function guardarTela(nome, el) { if (el) telas[nome] = el; else delete telas[nome] }
function pintar(t) { const g = t.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, t.width, t.height); g.strokeStyle = '#111'; g.lineWidth = 3; g.lineCap = 'round' }
function ponto(t, e) { const r = t.getBoundingClientRect(); return [(e.clientX - r.left) * (t.width / r.width), (e.clientY - r.top) * (t.height / r.height)] }
function assinarInicio(nome, e) { const t = telas[nome]; desenhando = true; t.setPointerCapture?.(e.pointerId); const g = t.getContext('2d'); g.beginPath(); g.moveTo(...ponto(t, e)) }
function assinarMove(nome, e) { if (!desenhando) return; const t = telas[nome]; const g = t.getContext('2d'); g.lineTo(...ponto(t, e)); g.stroke(); assinou[nome] = true }
function assinarFim() { desenhando = false }
function limparAssinatura(nome) { pintar(telas[nome]); assinou[nome] = false }
/* A assinatura some quando a etapa fecha (o canvas sai da tela): guarda a imagem ao fechar e ao enviar. */
const assinaturas = {}
async function guardarAssinaturas() { for (const [nome, t] of Object.entries(telas)) if (assinou[nome]) assinaturas[nome] = await new Promise((r) => t.toBlob(r, 'image/png')) }

function posicao() {
  return new Promise((resolve) => {
    if (!navigator.geolocation) { resolve(null); return }
    navigator.geolocation.getCurrentPosition((p) => resolve(p.coords), () => resolve(null), { timeout: 5000 })
  })
}
async function enviar() {
  erro.value = ''
  if (totalFaltando.value) { irParaOQueFalta(); erro.value = `Faltam ${totalFaltando.value} item(ns) obrigatório(s).`; return }
  enviando.value = true
  try {
    await guardarAssinaturas()
    const f = new FormData()
    f.append('valores', JSON.stringify(valores)); f.append('iniciado_em', iniciadoEm)
    const onde = await posicao()
    if (onde) { f.append('latitude', String(onde.latitude)); f.append('longitude', String(onde.longitude)) }
    for (const [campo, lista] of Object.entries(arquivos)) lista.forEach((a, i) => f.append('arquivos', a.blob, `${campo}__${campo}_${i}.jpg`))
    for (const [nome, b] of Object.entries(assinaturas)) if (assinou[nome] && b) f.append('arquivos', b, `${nome}__${nome}.png`)
    const r = await fetch('/api/publico/checklist/' + encodeURIComponent(token), { method: 'POST', body: f })
    const j = await r.json().catch(() => ({}))
    if (r.status === 404) { estado.value = 'invalido'; return }
    if (!r.ok) throw new Error(typeof j.detail === 'string' ? j.detail : 'Não foi possível enviar. Tente de novo.')
    recebido.value = j
    try { localStorage.removeItem(CHAVE) } catch { /* nada a limpar */ }
    estado.value = 'enviado'; window.scrollTo(0, 0)
  } catch (e) { erro.value = e.message || 'Não foi possível enviar. Tente de novo.' } finally { enviando.value = false }
}
async function fechandoEtapa(titulo) { await guardarAssinaturas(); abrir(titulo) }

onMounted(async () => {
  if (!/^[A-Za-z0-9_-]{20,80}$/.test(token)) { estado.value = 'invalido'; return }
  try {
    const r = await fetch('/api/publico/checklist/' + encodeURIComponent(token))
    if (!r.ok) { estado.value = 'invalido'; return }
    ctx.value = await r.json()
    for (const c of ctx.value.modelo.campos) if (c.tipo === 'marcar') valores[c.nome] = []
    if (ctx.value.anterior) {            // a resposta já enviada; o rascunho do aparelho, se houver, vem por cima
      Object.assign(valores, ctx.value.anterior.valores || {})
      Object.assign(jaTem, ctx.value.anterior.arquivos || {})
    }
    try { Object.assign(valores, JSON.parse(localStorage.getItem(CHAVE) || '{}')) } catch { /* rascunho ilegível: começa em branco */ }
    document.title = `Checklist · OS ${ctx.value.os.numero} · Movisat`
    estado.value = 'pronto'
    await nextTick()
    for (const t of Object.values(telas)) if (t.getContext && t.getContext('2d')) { pintar(t); t.dataset.pronto = '1' }      // as etapas ficam montadas (só escondidas): a assinatura não se perde ao fechar
  } catch { estado.value = 'invalido' }
})
</script>

<template>
  <main class="ck">
    <header class="ck__topo"><img :src="logo" alt="Movisat"><strong>Checklist do serviço</strong></header>

    <p v-if="estado === 'carregando'" class="ck__aviso">Abrindo…</p>

    <section v-else-if="estado === 'invalido'" class="ck__cartao ck__centro">
      <h1>Este link não vale mais.</h1>
      <p>O link do checklist é de uma OS só, tem validade e deixa de valer depois de enviado. Peça um link novo à Movisat.</p>
    </section>

    <section v-else-if="estado === 'enviado'" class="ck__cartao ck__centro">
      <h1>{{ ctx.anterior ? 'Checklist corrigido e enviado.' : 'Checklist enviado.' }}</h1>
      <p>OS {{ ctx.os.numero }} · recebido pela Movisat<template v-if="recebido && recebido.id"> (nº {{ recebido.id }})</template>.</p>
      <p class="ck__fraco">Este link não vale mais.</p>
    </section>

    <template v-else>
      <p class="ck__validade">Este link é só da OS {{ ctx.os.numero }} e vale até {{ quando(ctx.expira_em) }}.</p>
      <p v-if="ctx.anterior" class="ck__validade" data-e="correcao">Este checklist já foi enviado em {{ quando(ctx.anterior.enviado_em) }}. Corrija o que precisar e envie de novo: o que você não mexer continua como está.</p>
      <section class="ck__cartao ck__os">
        <strong>OS {{ ctx.os.numero }} · {{ ctx.os.servico }}</strong>
        <span>{{ ctx.os.cliente }}<template v-if="ctx.os.cidade"> · {{ ctx.os.cidade }}</template></span>
        <span v-if="ctx.os.placa || ctx.os.veiculo">{{ [ctx.os.placa, ctx.os.veiculo].filter(Boolean).join(' · ') }}</span>
        <span class="ck__fraco">Técnico: {{ ctx.tecnico || '—' }}<template v-if="ctx.agendada_para"> · agendada para {{ quando(ctx.agendada_para) }}</template></span>
      </section>

      <section class="ck__etapas">
        <div v-for="(e, n) in etapas" :id="'etapa-' + n" :key="e.titulo" class="ck__etapa" :class="{ 'ck__etapa--aberta': aberta === e.titulo, 'ck__etapa--pronta': !faltam(e).length }">
          <button type="button" class="ck__cab" :aria-expanded="aberta === e.titulo" @click="fechandoEtapa(e.titulo)">
            <span class="ck__marca">{{ faltam(e).length ? n + 1 : '✓' }}</span>
            <span class="ck__nome">{{ e.titulo }}</span>
            <span class="ck__valor">{{ faltam(e).length ? 'falta ' + faltam(e).length : 'pronta' }}</span>
          </button>
          <div v-show="aberta === e.titulo" class="ck__painel">
            <template v-for="c in e.campos" :key="c.nome">
              <label v-if="c.tipo === 'lista'" class="ck__campo">{{ c.rotulo }}
                <select v-model="valores[c.nome]" @change="guardar"><option value="">escolha</option><option v-for="o in c.opcoes" :key="o" :value="o">{{ o }}</option></select></label>
              <label v-else-if="c.tipo === 'numero'" class="ck__campo">{{ c.rotulo }}<input v-model="valores[c.nome]" type="text" inputmode="decimal" @input="guardar"></label>
              <label v-else-if="c.tipo === 'texto'" class="ck__campo">{{ c.rotulo }}<input v-model="valores[c.nome]" type="text" @input="guardar"></label>
              <label v-else-if="c.tipo === 'texto_longo'" class="ck__campo">{{ c.rotulo }}<textarea v-model="valores[c.nome]" rows="2" @input="guardar"></textarea></label>
              <div v-else-if="c.tipo === 'marcar'" class="ck__campo">{{ c.rotulo }}
                <div class="ck__marcas"><label v-for="o in c.opcoes" :key="o"><input v-model="valores[c.nome]" type="checkbox" :value="o" @change="guardar"> {{ o }}</label></div></div>
              <div v-else-if="c.tipo === 'foto'" class="ck__foto" :class="{ 'ck__foto--feita': (arquivos[c.nome] || []).length }">
                <strong>{{ c.rotulo }}</strong> <span v-if="c.obrigatorio" class="ck__obrigatoria">obrigatória</span>
                <p v-if="jaTem[c.nome]" class="ck__fraco" data-e="ja-tem">{{ jaTem[c.nome] }} foto(s) já enviada(s). Enviar nova substitui.</p>
                <div class="ck__botoes">
                  <label class="botao ck__botao">Tirar foto<input type="file" accept="image/*" capture="environment" @change="escolher(c, $event)"></label>
                  <label class="botao ck__botao">Escolher da galeria<input type="file" accept="image/*" :multiple="!!c.multiplo" @change="escolher(c, $event)"></label>
                </div>
                <figure v-for="(a, i) in arquivos[c.nome] || []" :key="a.url"><img :src="a.url" :alt="c.rotulo"><button type="button" class="botao botao--pequeno" @click="tirarFoto(c, i)">Tirar esta foto</button></figure>
              </div>
              <div v-else-if="c.tipo === 'assinatura'" class="ck__campo">{{ c.rotulo }} (assine com o dedo)
                <p v-if="jaTem[c.nome]" class="ck__fraco" data-e="ja-tem">Assinatura já enviada. Assinar de novo substitui.</p>
                <canvas :ref="(el) => guardarTela(c.nome, el)" width="700" height="260" class="ck__assinatura"
                        @pointerdown.prevent="assinarInicio(c.nome, $event)" @pointermove.prevent="assinarMove(c.nome, $event)" @pointerup="assinarFim" @pointerleave="assinarFim"></canvas>
                <button type="button" class="botao botao--pequeno" @click="limparAssinatura(c.nome)">Limpar assinatura</button>
              </div>
            </template>
          </div>
        </div>
      </section>

      <p v-if="erro" class="ck__erro" role="alert">{{ erro }}</p>
      <footer class="ck__rodape">
        <button v-if="totalFaltando" type="button" class="ck__falta" @click="irParaOQueFalta">Faltam {{ totalFaltando }} item(ns)</button>
        <span v-else class="ck__ok">Tudo preenchido</span>
        <button type="button" class="botao botao--primario ck__enviar" :disabled="enviando" @click="enviar">{{ enviando ? 'Enviando…' : 'Enviar checklist' }}</button>
      </footer>
    </template>
  </main>
</template>

<style scoped>
.ck { max-width: 560px; margin: 0 auto; padding: 0 0 96px; min-height: 100vh; background: var(--fundo); }
.ck__topo { display: flex; align-items: center; gap: var(--e-3); padding: var(--e-3) var(--e-4); background: var(--superficie); border-bottom: var(--borda-fina) solid var(--borda); }
.ck__topo img { height: 28px; }
.ck__aviso { padding: var(--e-5); color: var(--texto-fraco); }
.ck__validade { margin: 0; padding: var(--e-2) var(--e-4); background: var(--aviso-suave); color: var(--aviso-texto); font-size: var(--txt-sm); border-bottom: var(--borda-fina) solid var(--aviso-borda); }
.ck__cartao { background: var(--superficie); border: var(--borda-fina) solid var(--borda); border-radius: var(--r-md); margin: var(--e-3); padding: var(--e-3) var(--e-4); }
.ck__centro { text-align: center; margin-top: var(--e-7); padding: var(--e-6) var(--e-4); }
.ck__centro h1 { font-size: var(--txt-xl); margin: 0 0 var(--e-3); }
.ck__os { display: grid; gap: 2px; }
.ck__fraco { color: var(--texto-fraco); }
.ck__etapas { background: var(--superficie); border: var(--borda-fina) solid var(--borda); border-radius: var(--r-lg); margin: var(--e-3); padding: var(--e-1) var(--e-3); }
.ck__etapa { border-bottom: var(--borda-fina) solid var(--borda); border-left: 3px solid transparent; padding-left: var(--e-2); }
.ck__etapa:last-child { border-bottom: 0; }
.ck__etapa--aberta { border-left-color: var(--acento); background: var(--fundo); }
.ck__cab { display: flex; align-items: center; gap: var(--e-3); width: 100%; min-height: var(--altura-toque); padding: var(--e-3) var(--e-1); border: 0; background: none; font: inherit; color: var(--texto); text-align: left; cursor: pointer; }
.ck__marca { width: 28px; height: 28px; flex: none; display: inline-flex; align-items: center; justify-content: center; border: 1.5px solid var(--borda); border-radius: var(--r-full); background: var(--superficie); color: var(--texto-fraco); font-size: var(--txt-sm); font-weight: var(--peso-forte); }
.ck__etapa--aberta .ck__marca { background: var(--acento); border-color: var(--acento); color: var(--acento-texto); }
.ck__etapa--pronta .ck__marca { background: var(--ok-suave); border-color: var(--ok); color: var(--ok-texto); }
.ck__nome { font-weight: var(--peso-forte); }
.ck__etapa--aberta .ck__nome { color: var(--acento); }
.ck__valor { margin-left: auto; font-size: var(--txt-sm); color: var(--texto-fraco); }
.ck__etapa--pronta .ck__valor { color: var(--ok-texto); }
.ck__painel { display: flex; flex-direction: column; gap: var(--e-3); padding: var(--e-1) var(--e-1) var(--e-4); }
.ck__campo { display: flex; flex-direction: column; gap: var(--e-1); font-size: var(--txt-sm); color: var(--texto-fraco); }
.ck__campo input[type='text'], .ck__campo select, .ck__campo textarea { font: inherit; font-size: var(--txt-campo); color: var(--texto); min-height: var(--altura-toque); padding: 0 var(--e-3); border: var(--borda-fina) solid var(--borda); border-radius: var(--r-md); background: var(--superficie); width: 100%; }
.ck__campo textarea { padding: var(--e-2) var(--e-3); }
.ck__marcas { display: flex; flex-wrap: wrap; gap: var(--e-2) var(--e-4); color: var(--texto); font-size: var(--txt-md); }
.ck__marcas input { width: 20px; height: 20px; vertical-align: middle; }
.ck__foto { border: var(--borda-fina) solid var(--borda); border-radius: var(--r-md); background: var(--superficie); padding: var(--e-3); }
.ck__foto--feita { border-color: var(--ok-borda); background: var(--ok-suave); }
.ck__obrigatoria { color: var(--erro-texto); font-size: var(--txt-xs); font-weight: var(--peso-forte); }
.ck__botoes { display: flex; gap: var(--e-2); margin-top: var(--e-2); }
.ck__botao { flex: 1; min-height: var(--altura-toque); justify-content: center; text-align: center; cursor: pointer; }
.ck__botao input { display: none; }
.ck__foto figure { margin: var(--e-2) 0 0; display: grid; gap: var(--e-1); }
.ck__foto img { width: 100%; max-height: 220px; object-fit: cover; border-radius: var(--r-sm); }
.ck__assinatura { width: 100%; height: 170px; border: var(--borda-fina) dashed var(--borda-forte); border-radius: var(--r-md); background: var(--superficie); touch-action: none; }
.ck__erro { margin: var(--e-3); padding: var(--e-2) var(--e-3); background: var(--erro-suave); color: var(--erro-texto); border: var(--borda-fina) solid var(--erro-borda); border-radius: var(--r-md); }
.ck__rodape { position: fixed; left: 0; right: 0; bottom: 0; display: flex; align-items: center; gap: var(--e-3); padding: var(--e-3) var(--e-4); background: var(--superficie); border-top: var(--borda-fina) solid var(--borda); max-width: 560px; margin: 0 auto; }
.ck__falta { border: 0; background: none; font: inherit; font-size: var(--txt-sm); color: var(--aviso-texto); text-decoration: underline; cursor: pointer; padding: 0; }
.ck__ok { font-size: var(--txt-sm); color: var(--ok-texto); }
.ck__enviar { margin-left: auto; min-height: var(--altura-toque); }
</style>
