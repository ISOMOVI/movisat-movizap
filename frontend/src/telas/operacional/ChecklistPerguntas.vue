<script setup>
/* ============================================================================
   OPE_3.1 › aba Perguntas. 14/12/2026. As perguntas do checklist do técnico,
   por TIPO de OS. Dado e regra no FPSL INTERNO (`fpsl_interno/checklist.py`).

   🔵 Dele, 14/12: "crie uma nova aba que permita editar as perguntas do
   checklist do técnico, adicionar, remover, editar, se tiver imagem para pedir
   ou não, etc -- e daí salvar por tipo de OS".
   🔵 Dele, 14/12 (2º desenho, aprovado em mockup): "pode ter um grid com os
   checklists internos e daí botão de editar ou excluir, daí botão de novo tipo
   e abre tela para criar ou duplicar a partir de 1 -- tela inicial mais limpa".

   Três vistas, uma por vez:
   · grade ..... uma linha por checklist: Editar e Excluir; "Novo tipo".
   · novo ...... nome + em branco ou duplicar de um checklist.
   · editar .... cabeçalho de uma linha (nome, Ativo, Desfazer, Salvar); a
                 lista é de LEITURA, por etapa, e edita-se UMA pergunta por vez
                 no painel ao lado.
   · Quatro perguntas são do sistema e não saem nem mudam de tipo: nome e
     documento de quem acompanhou, a assinatura dele e a do técnico.
   · Excluir é marca no servidor: os checklists já recebidos continuam legíveis.
   🚨 Quem valida é o servidor; a tela mostra a recusa dele.
   ============================================================================ */
import { computed, onMounted, reactive, ref } from 'vue'

import { interno } from '../../api/fpslInterno.js'

const txt = (e) => (e && e.message) || String(e)
const vista = ref('grade')                       // 'grade' | 'novo' | 'editar'
const tipos = ref([]); const etapas = ref([]); const respostas = ref({})
const erro = ref(''); const aviso = ref(''); const ocupado = ref(false)

/* ---------- grade ---------- */
const excluindo = ref('')                        // slug da linha que pediu confirmação
function quando(s) { const m = /^(\d{4})-(\d{2})-(\d{2}) (\d{2}:\d{2})/.exec(s || ''); return m ? `${m[3]}/${m[2]}/${m[1]} ${m[4]}` : '—' }
async function listar() {
  const d = await interno.get('checklist/modelos')
  tipos.value = d.itens; etapas.value = d.etapas; respostas.value = d.tipos_de_resposta
}
async function excluir(t) {
  erro.value = ''; aviso.value = ''; ocupado.value = true
  try {
    await interno.post(`checklist/modelo/${t.slug}/excluir`, {})
    excluindo.value = ''; await listar()
    aviso.value = `Checklist "${t.titulo}" excluído. As OS desse tipo passam a usar o Padrão; os checklists já recebidos não mudam.`
  } catch (e) { erro.value = txt(e) } finally { ocupado.value = false }
}
async function paraGrade() { vista.value = 'grade'; saindo.value = false; excluindo.value = ''; try { await listar() } catch (e) { erro.value = txt(e) } }

/* ---------- novo tipo ---------- */
const novo = reactive({ titulo: '', origem: 'dup', de: '' })
function abrirNovo() { erro.value = ''; aviso.value = ''; Object.assign(novo, { titulo: '', origem: 'dup', de: (tipos.value[0] || {}).slug || '' }); vista.value = 'novo' }
async function criar() {
  erro.value = ''; ocupado.value = true
  try {
    const r = await interno.post('checklist/modelo', novo.origem === 'branco' ? { titulo: novo.titulo, em_branco: true } : { titulo: novo.titulo, de: novo.de })
    await listar(); await abrir(r.slug)
  } catch (e) { erro.value = txt(e) } finally { ocupado.value = false }
}

/* ---------- editar ---------- */
const slug = ref('')
const form = reactive({ titulo: '', ativo: true, padrao: false, campos: [] })
const sel = ref(null)                            // a pergunta aberta no painel
const fechadas = reactive(new Set())
const novaOpcao = ref(''); const saindo = ref(false)
let original = ''
const limpo = (c) => {
  const x = { etapa: c.etapa, nome: c.nome, rotulo: c.rotulo, tipo: c.tipo, obrigatorio: !!c.obrigatorio }
  if (c.tipo === 'lista' || c.tipo === 'marcar') x.opcoes = [...(c.opcoes || [])]
  if (c.tipo === 'foto' && c.multiplo) x.multiplo = true
  return x
}
const corpo = () => ({ titulo: form.titulo, ativo: form.ativo, campos: form.campos.map(limpo) })
const sujo = computed(() => !!slug.value && JSON.stringify(corpo()) !== original)
const daEtapa = (e) => form.campos.filter((c) => c.etapa === e)
const conta = computed(() => `${form.campos.length} perguntas · ${form.campos.filter((c) => c.tipo === 'foto').length} fotos · ${form.campos.filter((c) => c.obrigatorio).length} obrigatórias`)
const temOpcoes = (c) => c.tipo === 'lista' || c.tipo === 'marcar'
/* "Assinatura" só existe nas duas do sistema: não é oferecida para pergunta comum. */
const opcoesDeTipo = (c) => Object.entries(respostas.value).filter(([k]) => k !== 'assinatura' || c.fixo)
const resumo = (c) => (respostas.value[c.tipo] || c.tipo) + (temOpcoes(c) && (c.opcoes || []).length ? ': ' + c.opcoes.join(' · ') : '') + (c.tipo === 'foto' && c.multiplo ? ' · várias' : '')

async function abrir(s) {
  erro.value = ''; aviso.value = ''
  try {
    const m = await interno.get(`checklist/modelo/${s}?todos=1`)
    slug.value = m.slug; sel.value = null; saindo.value = false; novaOpcao.value = ''; fechadas.clear()
    Object.assign(form, { titulo: m.titulo, ativo: !!m.ativo, padrao: !!m.padrao, campos: m.campos.map((c) => ({ ...c, opcoes: [...(c.opcoes || [])] })) })
    original = JSON.stringify(corpo()); vista.value = 'editar'
  } catch (e) { erro.value = txt(e) }
}
function alternar(e) { fechadas.has(e) ? fechadas.delete(e) : fechadas.add(e) }
function adicionar(etapa) {
  /* entra no fim da etapa: depois da última pergunta dela ou, se a etapa está vazia, depois da última das etapas anteriores */
  const ordem = etapas.value.indexOf(etapa)
  let ultima = -1
  form.campos.forEach((c, i) => { if (etapas.value.indexOf(c.etapa) <= ordem) ultima = i })
  form.campos.splice(ultima + 1, 0, { etapa, nome: '', rotulo: '', tipo: 'texto', obrigatorio: false, fixo: false, opcoes: [] })
  sel.value = form.campos[ultima + 1]; fechadas.delete(etapa)
}
function remover() { form.campos = form.campos.filter((x) => x !== sel.value); sel.value = null }
function mover(c, passo) {
  const irmas = daEtapa(c.etapa); const alvo = irmas[irmas.indexOf(c) + passo]
  if (!alvo) return
  const a = form.campos.indexOf(c); const b = form.campos.indexOf(alvo)
  form.campos[a] = alvo; form.campos[b] = c
}
function mudouTipo() { const c = sel.value; if (temOpcoes(c) && !c.opcoes.length) c.opcoes = ['Sim', 'Não'] }
function mudouEtapa() {
  /* a pergunta vai para o fim da etapa nova; a ordem das demais não muda */
  const c = sel.value; const resto = form.campos.filter((x) => x !== c); const ordem = etapas.value.indexOf(c.etapa)
  let ultima = -1
  resto.forEach((x, i) => { if (etapas.value.indexOf(x.etapa) <= ordem) ultima = i })
  resto.splice(ultima + 1, 0, c); form.campos = resto; fechadas.delete(c.etapa)
}
function porOpcao() {
  const v = novaOpcao.value.trim()
  if (v && !sel.value.opcoes.includes(v)) sel.value.opcoes.push(v)
  novaOpcao.value = ''
}
async function salvar() {
  erro.value = ''; aviso.value = ''; ocupado.value = true
  try {
    await interno.post('checklist/modelo/' + slug.value, corpo())
    await abrir(slug.value)
    aviso.value = 'Perguntas salvas. Valem para os próximos links e preenchimentos; os checklists já recebidos não mudam.'
  } catch (e) { erro.value = txt(e) } finally { ocupado.value = false }
}
function voltar() { if (vista.value === 'editar' && sujo.value && !saindo.value) { saindo.value = true; return } erro.value = ''; aviso.value = ''; paraGrade() }

onMounted(async () => { try { await listar() } catch (e) { erro.value = txt(e) } })
</script>

<template>
  <section>
    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>
    <p v-if="aviso" class="ope__ok" role="status">{{ aviso }}</p>

    <!-- ===== a grade ===== -->
    <div v-if="vista === 'grade'" class="cartao ope__bloco">
      <div class="ope__ck-topo">
        <h2>Checklists por tipo de OS</h2>
        <button type="button" class="botao botao--primario botao--pequeno" @click="abrirNovo"><i class="bi bi-plus-lg" aria-hidden="true"></i> Novo tipo</button>
      </div>
      <table class="tabela ope__ck-grade">
        <thead><tr><th>Tipo de OS</th><th class="ope__num">Perguntas</th><th class="ope__num">Fotos</th><th class="ope__num">Obrigatórias</th><th>Situação</th><th>Alterado</th><th></th></tr></thead>
        <tbody>
          <tr v-for="t in tipos" :key="t.slug">
            <td><strong>{{ t.titulo }}</strong><span v-if="t.padrao" class="apagado pequeno"> · vale para a OS sem checklist próprio</span></td>
            <td class="ope__num">{{ t.perguntas }}</td><td class="ope__num">{{ t.fotos }}</td><td class="ope__num">{{ t.obrigatorias }}</td>
            <td><span class="ope__selo" :class="{ 'ope__selo--ok': t.ativo }">{{ t.ativo ? 'Ativo' : 'Inativo' }}</span></td>
            <td class="apagado pequeno">{{ quando(t.alterado_em) }}</td>
            <td class="ope__ck-acoes">
              <template v-if="excluindo === t.slug">
                <span class="pequeno">Excluir "{{ t.titulo }}"?</span>
                <button type="button" class="botao botao--perigo botao--pequeno" :disabled="ocupado" @click="excluir(t)">Sim, excluir</button>
                <button type="button" class="botao botao--contorno botao--pequeno" @click="excluindo = ''">Não</button>
              </template>
              <template v-else>
                <button type="button" class="botao botao--contorno botao--pequeno" :aria-label="'Editar ' + t.titulo" @click="abrir(t.slug)">Editar</button>
                <button type="button" class="botao botao--contorno botao--pequeno" :disabled="t.padrao" :title="t.padrao ? 'O padrão não se exclui' : ''" :aria-label="'Excluir ' + t.titulo" @click="excluindo = t.slug">Excluir</button>
              </template>
            </td>
          </tr>
          <tr v-if="!tipos.length"><td colspan="7" class="apagado">Nenhum checklist.</td></tr>
        </tbody>
      </table>
    </div>

    <!-- ===== novo tipo ===== -->
    <template v-else-if="vista === 'novo'">
      <p><button type="button" class="ope__volta" @click="voltar">← Voltar aos checklists</button></p>
      <form class="cartao ope__bloco ope__ck-novo" @submit.prevent="criar">
        <h2>Novo tipo de checklist</h2>
        <label class="ope__campo">Nome do tipo de OS<input v-model="novo.titulo" type="text" maxlength="60" placeholder="ex.: Vistoria" required></label>
        <span class="ope__ck-rot">Começar com</span>
        <label class="ope__ck-escolha" :class="{ 'ope__ck-escolha--on': novo.origem === 'branco' }"><input v-model="novo.origem" type="radio" value="branco">
          <span><strong>Em branco</strong><span class="apagado pequeno ope__ck-linha">Só as 4 perguntas do sistema: quem acompanhou, documento e as duas assinaturas.</span></span></label>
        <label class="ope__ck-escolha" :class="{ 'ope__ck-escolha--on': novo.origem === 'dup' }"><input v-model="novo.origem" type="radio" value="dup">
          <span class="ope__ck-cresce"><strong>Duplicar de um checklist</strong><span class="apagado pequeno ope__ck-linha">Copia todas as perguntas; depois é só tirar o que não serve.</span>
            <select v-model="novo.de" class="campo__entrada" :disabled="novo.origem !== 'dup'" aria-label="Duplicar de"><option v-for="t in tipos" :key="t.slug" :value="t.slug">{{ t.titulo }}</option></select></span></label>
        <div class="ope__rodape">
          <button type="button" class="botao botao--contorno" @click="voltar">Cancelar</button>
          <button type="submit" class="botao botao--primario" :disabled="ocupado">Criar e editar</button>
        </div>
      </form>
    </template>

    <!-- ===== editar o checklist ===== -->
    <template v-else>
      <p><button type="button" class="ope__volta" @click="voltar">← Voltar aos checklists</button>
        <span v-if="saindo" class="ope__ck-sair">Há alterações não salvas. <button type="button" class="botao botao--contorno botao--pequeno" @click="paraGrade">Sair sem salvar</button></span></p>
      <div class="cartao ope__ck-editar">
        <div class="ope__ck-cab">
          <label class="ope__campo">Tipo de OS<input v-model="form.titulo" type="text" maxlength="60" aria-label="Nome do tipo"></label>
          <label v-if="!form.padrao" class="ope__marca"><input v-model="form.ativo" type="checkbox" class="ope__caixa"> Ativo</label>
          <span v-else class="apagado pequeno">Vale para a OS sem checklist próprio.</span>
          <span class="apagado pequeno ope__ck-conta">{{ sujo ? 'Alterações não salvas · ' : '' }}{{ conta }}</span>
          <button type="button" class="botao botao--contorno" :disabled="!sujo || ocupado" @click="abrir(slug)">Desfazer</button>
          <button type="button" class="botao botao--primario" :disabled="!sujo || ocupado" @click="salvar">Salvar</button>
        </div>
        <div class="ope__ck-duas">
          <div class="ope__ck-lista">
            <section v-for="e in etapas" :key="e" class="ope__ck-etapa">
              <header @click="alternar(e)">
                <i class="bi" :class="fechadas.has(e) ? 'bi-chevron-right' : 'bi-chevron-down'" aria-hidden="true"></i>
                <strong>{{ e }}</strong><span class="apagado pequeno">{{ daEtapa(e).length }} {{ daEtapa(e).length === 1 ? 'pergunta' : 'perguntas' }}</span>
                <button type="button" class="botao botao--contorno botao--pequeno" :aria-label="'Adicionar pergunta em ' + e" @click.stop="adicionar(e)"><i class="bi bi-plus-lg" aria-hidden="true"></i> Pergunta</button>
              </header>
              <template v-if="!fechadas.has(e)">
                <div v-for="(c, i) in daEtapa(e)" :key="c.nome || e + i" class="ope__ck-q" :class="{ 'ope__ck-q--sel': c === sel }" @click="sel = c">
                  <span class="ope__ck-n">{{ i + 1 }}</span>
                  <span class="ope__ck-txt"><strong>{{ c.rotulo || 'pergunta sem texto' }}</strong><span class="apagado pequeno">{{ resumo(c) }}</span></span>
                  <span v-if="c.fixo" class="ope__selo ope__selo--sis">do sistema</span>
                  <span class="ope__selo" :class="{ 'ope__selo--ob': c.obrigatorio }">{{ c.obrigatorio ? 'obrigatória' : 'opcional' }}</span>
                  <span class="ope__ck-mover">
                    <button type="button" class="botao botao--contorno botao--pequeno" :disabled="i === 0" :aria-label="'Subir a pergunta ' + (i + 1) + ' de ' + e" @click.stop="mover(c, -1)">↑</button>
                    <button type="button" class="botao botao--contorno botao--pequeno" :disabled="i === daEtapa(e).length - 1" :aria-label="'Descer a pergunta ' + (i + 1) + ' de ' + e" @click.stop="mover(c, 1)">↓</button>
                  </span>
                </div>
                <p v-if="!daEtapa(e).length" class="apagado ope__ck-vazio">Nenhuma pergunta nesta etapa.</p>
              </template>
            </section>
          </div>

          <aside class="ope__ck-painel">
            <h3><span>{{ !sel ? 'Pergunta' : sel.fixo ? 'Pergunta do sistema' : 'Editar pergunta' }}</span>
              <button v-if="sel && !sel.fixo" type="button" class="botao botao--contorno botao--pequeno" @click="remover">Remover</button></h3>
            <p v-if="!sel" class="apagado ope__ck-vazio">Clique numa pergunta para editar, ou em "+ Pergunta" numa etapa.</p>
            <div v-else class="ope__ck-corpo">
              <label class="ope__campo">Pergunta<textarea v-model="sel.rotulo" rows="2" maxlength="160" aria-label="Texto da pergunta"></textarea></label>
              <label class="ope__campo">O técnico responde com
                <select v-model="sel.tipo" :disabled="sel.fixo" aria-label="Tipo de resposta" @change="mudouTipo"><option v-for="[k, r] in opcoesDeTipo(sel)" :key="k" :value="k">{{ r }}</option></select></label>
              <div v-if="temOpcoes(sel)">
                <span class="ope__ck-rot">Opções</span>
                <div class="ope__ck-chips"><span v-for="(o, i) in sel.opcoes" :key="o" class="ope__ck-chip">{{ o }}<button type="button" :aria-label="'Tirar a opção ' + o" @click="sel.opcoes.splice(i, 1)">×</button></span></div>
                <div class="ope__ck-add"><input v-model="novaOpcao" type="text" class="campo__entrada" maxlength="80" placeholder="nova opção" aria-label="Nova opção" @keydown.enter.prevent="porOpcao"><button type="button" class="botao botao--contorno" @click="porOpcao">Adicionar</button></div>
              </div>
              <label class="ope__marca"><input v-model="sel.obrigatorio" type="checkbox" class="ope__caixa" :disabled="sel.fixo" aria-label="Obrigatória"> Obrigatória <span class="apagado pequeno">(sem ela o técnico não consegue enviar)</span></label>
              <label v-if="sel.tipo === 'foto'" class="ope__marca"><input v-model="sel.multiplo" type="checkbox" class="ope__caixa" aria-label="Aceita várias fotos"> Aceita várias fotos</label>
              <label class="ope__campo">Etapa<select v-model="sel.etapa" :disabled="sel.fixo" aria-label="Etapa da pergunta" @change="mudouEtapa"><option v-for="e in etapas" :key="e">{{ e }}</option></select></label>
            </div>
          </aside>
        </div>
      </div>
    </template>
  </section>
</template>

<style scoped src="./operacional.css"></style>
