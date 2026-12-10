<script setup>
/* ============================================================================
   CAD_3.2 — Empresas e Pessoas (migrada do FPSL `cadastros_empresas.html`,
   09/12/2026).

   A base UNIFICADA de clientes (FPSL + Harmonit) depois da mescla de 09/12.
   O FPSL é o dono da ficha e da regra; esta tela fala com as mesmas rotas
   (`/painel/api/cadastros/...`) pela ponte, e grava como quem está logado.

   🔵 O que veio de lá, como estava:
   - grade padrão de 08/12 (4 colunas + Abrir, nasce em 10, CSV);
   - ficha em abas; o vínculo com o Harmonit fica na aba Vínculos (dele:
     *"em um botao dentro de cada cadastro para consulta interna"*);
   - "Nova entidade" confere o documento no Harmonit AO VIVO antes de criar;
   - o envio ao Harmonit mostra o VEREDITO (total da base antes e depois), não
     o "ok": em 27/07 um `PUT` com 200 criou 88 veículos.
   - ⚠️ o envio nasce DESABILITADO até o interruptor responder.

   🆕 O que mudou na migração:
   - 🚨 SAIU "Preencher do que já se sabe". 🔵 Dele: *"sai quando a mescla
     rodar"* -- rodou em 09/12, e a rotina `cadastro_diario.py` (05:20/17:20)
     faz o mesmo trabalho sozinha.
   - O aviso de ORIGEM, sutil (dele: *"no painel e dentro da ficha, deve
     informar isso como comentario de forma sutil"*): ficha nascida do contrato,
     sem cadastro no Harmonit, leva uma nota apagada na lista e na ficha.
   - A aba Contatos: os contatos que o MoviZap tem para o documento (pode ser
     mais de uma ficha do Harmonit -- o N→1 da mescla).
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'

import { api } from '../../api/cliente.js'
import { fpsl } from '../../api/fpsl.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GradeCadastro from './GradeCadastro.vue'
import GavetaCadastro from './GavetaCadastro.vue'

/* 🚨 O DOCUMENTO SE MOSTRA FORMATADO E SE GUARDA LIMPO (regra do FPSL). */
function doc(d) {
  const s = String(d || '')
  if (s.length === 14) return s.replace(/(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})/, '$1.$2.$3/$4-$5')
  if (s.length === 11) return s.replace(/(\d{3})(\d{3})(\d{3})(\d{2})/, '$1.$2.$3-$4')
  return s
}
function quando(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return isNaN(d) ? String(iso) : d.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric' })
}
function telefoneBonito(e164) {
  const m = /^\+55(\d{2})(\d{4,5})(\d{4})$/.exec(e164 || '')
  return m ? `(${m[1]}) ${m[2]}-${m[3]}` : e164 || '—'
}
const semAcento = (s) => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
/* 08/12: o nome vem do Harmonit com espaço nas pontas (" ATENA"). */
const porNome = (a, b) => String(a || '').trim().localeCompare(String(b || '').trim(), 'pt-BR', { sensitivity: 'base', numeric: true })
const nomeFantasia = (l) => (l.fantasia || l.razao || '').trim()
const NOTA_CONTRATO = 'do contrato, sem cadastro no Harmonit'

const FONTES = { harmonit: 'Harmonit', contrato: 'Contrato', manual: 'Digitada' }

const COLUNAS = [
  { rotulo: 'Nome fantasia', largura: '28%', classe: 'cademp__forte', valor: nomeFantasia,
    nota: (l) => (l.fonte === 'contrato' ? NOTA_CONTRATO : '') },
  { rotulo: 'Razão social', largura: '32%', valor: (l) => (l.razao || '').trim() },
  { rotulo: 'CNPJ/CPF', largura: '18%', classe: 'mono', valor: (l) => doc(l.cnpj) },
  { rotulo: 'Responsável', largura: '18%', valor: (l) => [l.telefone, l.email].filter(Boolean).join(' · ') },
]
const FILTROS = [
  { chave: 'tipo', rotulo: 'Tipo', tipo: 'select', opcoes: [['cnpj', 'CNPJ'], ['cpf', 'CPF']],
    testar: (l, v) => (v === 'cnpj' ? String(l.cnpj).length === 14 : String(l.cnpj).length === 11) },
  { chave: 'uf', rotulo: 'UF', tipo: 'select',
    opcoes: (ls) => [...new Set(ls.map((l) => l.uf).filter(Boolean))].sort().map((u) => [u, u]),
    testar: (l, v) => l.uf === v },
  { chave: 'cidade', rotulo: 'Cidade', tipo: 'texto', placeholder: 'Qualquer cidade',
    testar: (l, v) => semAcento(l.cidade).includes(semAcento(v)) },
  { chave: 'contrato', rotulo: 'Contrato', tipo: 'select', opcoes: [['sim', 'Com contrato'], ['nao', 'Sem contrato']],
    testar: (l, v) => (v === 'sim') === !!l.tem_contrato },
  { chave: 'origem', rotulo: 'Origem', tipo: 'select', opcoes: [['harmonit', 'Harmonit'], ['contrato', 'Contrato']],
    testar: (l, v) => l.fonte === v },
  { chave: 'de', rotulo: 'Cadastrado de', tipo: 'data', testar: (l, v) => (l.criado_em || '').slice(0, 10) >= v },
  { chave: 'ate', rotulo: 'até', tipo: 'data', testar: (l, v) => (l.criado_em || '').slice(0, 10) <= v },
]
const ORDENS = [
  { rotulo: 'Nome fantasia (A→Z)', comparar: (a, b) => porNome(nomeFantasia(a), nomeFantasia(b)) },
  { rotulo: 'Nome fantasia (Z→A)', comparar: (a, b) => porNome(nomeFantasia(b), nomeFantasia(a)) },
  { rotulo: 'Razão social (A→Z)', comparar: (a, b) => porNome(a.razao, b.razao) },
  { rotulo: 'Mais recentes', comparar: (a, b) => String(b.criado_em || '').localeCompare(String(a.criado_em || '')) },
]
const textoDaLinha = (l) => [l.fantasia, l.razao, l.cnpj, doc(l.cnpj), l.email, l.telefone].join(' ')

const linhas = ref([])
const carregando = ref(true)
const erroLista = ref('')
const recado = ref({ texto: '', erro: false })
const grade = ref(null)

/* ⚠️ NASCE `false`: enquanto o interruptor não responde, enviar ao ERP fica
   desabilitado -- supor ligada por um instante ofereceria um clique que
   escreve no ERP. */
const escritaLigada = ref(false)

async function carregar() {
  erroLista.value = ''
  try {
    linhas.value = (await fpsl.get('cadastros/empresas?todos=1')).linhas || []
  } catch (e) {
    erroLista.value = 'Não deu para ler a lista: ' + (e?.message || 'erro')
  } finally {
    carregando.value = false
  }
}
async function lerInterruptor() {
  try {
    escritaLigada.value = !!(await fpsl.get('cadastros/interruptor')).ligada
  } catch {
    escritaLigada.value = false
  }
}

/* ------------------------------------------------------------- a gaveta */
const gaveta = ref(false)
const modo = ref('ficha')          // 'ficha' | 'nova'
const ficha = ref(null)
const vincular = ref(false)
const aba = ref('dados')
const carregandoFicha = ref(false)
const erroFicha = ref('')
const form = ref({})
const salvando = ref(false)
const msgFicha = ref({ texto: '', erro: false })
const envio = ref(null)            // { texto, erro, veredito? }
const historico = ref([])
const contatos = ref(null)         // null = ainda não lido

const CAMPOS = [
  ['razao', 'Razão social / nome'], ['fantasia', 'Nome fantasia'], ['email', 'E-mail', 'email'],
  ['telefone', 'Telefone'], ['cep', 'CEP'], ['endereco', 'Endereço'], ['numero', 'Número'],
  ['bairro', 'Bairro'], ['cidade', 'Cidade'], ['uf', 'UF'],
]

const tituloGaveta = computed(() => (modo.value === 'nova' && !ficha.value
  ? 'Nova entidade'
  : ((ficha.value?.fantasia || ficha.value?.razao || '').trim() || 'Nova entidade')))

function mostrarFicha(f, vinc = false) {
  modo.value = 'ficha'
  ficha.value = f
  vincular.value = vinc
  aba.value = 'dados'
  form.value = Object.fromEntries(CAMPOS.map(([k]) => [k, f[k] == null ? '' : String(f[k])]))
  msgFicha.value = { texto: '', erro: false }
  envio.value = null
  historico.value = []
  contatos.value = null
}

async function abrir(l) {
  gaveta.value = true
  modo.value = 'ficha'
  ficha.value = null
  erroFicha.value = ''
  carregandoFicha.value = true
  try {
    mostrarFicha(await fpsl.get('cadastros/empresas/' + encodeURIComponent(l.cnpj)))
  } catch (e) {
    erroFicha.value = 'Não deu para abrir: ' + (e?.message || 'erro')
  } finally {
    carregandoFicha.value = false
  }
}
function fechar() { gaveta.value = false }

async function salvar() {
  const corpo = { cnpj: ficha.value.cnpj }
  for (const [k] of CAMPOS) corpo[k] = String(form.value[k] ?? '').trim()
  if (vincular.value) corpo.vincular_harmonit = true
  salvando.value = true
  try {
    const d = await fpsl.post('cadastros/empresas', corpo)
    mostrarFicha(d)
    msgFicha.value = { texto: 'Gravado.', erro: false }
    carregar()
  } catch (e) {
    msgFicha.value = { texto: 'Não gravou: ' + (e?.message || 'erro'), erro: true }
  } finally {
    salvando.value = false
  }
}

async function irPara(nova) {
  aba.value = nova
  if (nova === 'vinculos' && ficha.value?.atualizado_em) verHistorico()
  if (nova === 'contatos' && contatos.value === null) lerContatos()
}

/* 🚨 O QUE A TELA MOSTRA DO ENVIO É O VEREDITO, NÃO O "ok". */
const COR_DO_VEREDITO = {
  atualizou: 'chip--ok', criou: 'chip--ok', DUPLICOU: 'chip--erro', 'nao criou': 'chip--aviso',
  suspeito: 'chip--erro', 'sem prova': 'chip--aviso', 'alvo nao encontrado': 'chip--aviso',
}
async function enviar() {
  const criar = ficha.value.harmonit_id == null
  if (!window.confirm(criar ? 'Criar este cliente no Harmonit?' : 'Atualizar este cliente no Harmonit?')) return
  envio.value = { texto: 'Enviando…', erro: false }
  try {
    const d = await fpsl.post(`cadastros/empresas/${encodeURIComponent(ficha.value.cnpj)}/enviar`, { criar })
    const base = `base ${d.antes == null ? '?' : d.antes} → ${d.depois == null ? '?' : d.depois}`
    if (d.ficha) mostrarFicha(d.ficha)
    aba.value = 'vinculos'
    envio.value = { texto: base, erro: !d.ok, veredito: d.veredito }
    carregar()
    verHistorico()
  } catch (e) {
    envio.value = { texto: 'Não enviou: ' + (e?.message || 'erro'), erro: true }
  }
}
async function verHistorico() {
  try {
    historico.value = (await fpsl.get(`cadastros/empresas/${encodeURIComponent(ficha.value.cnpj)}/envios`)).envios || []
  } catch {
    historico.value = []
  }
}

/* A aba Contatos: o MoviZap é quem tem os contatos (vêm do Harmonit pelo
   sync), e a busca dele entende documento. Mais de uma ficha com o mesmo
   documento (o N→1 da mescla) -> mostra todas, cada uma com o seu nome. */
const erroContatos = ref('')
async function lerContatos() {
  erroContatos.value = ''
  contatos.value = []
  try {
    const p = new URLSearchParams({ busca: ficha.value.cnpj, pagina: '1', apenas_ativos: 'false' })
    const r = await api.get(`/api/clientes?${p}`)
    const fichas = await Promise.all((r?.itens || []).map((i) => api.get(`/api/clientes/${i.id}`)))
    contatos.value = fichas
  } catch (e) {
    erroContatos.value = 'Não deu para ler os contatos: ' + (e?.message || 'erro')
  }
}

/* ------------------------------------------------------- nova entidade */
const novoDoc = ref('')
const conferindo = ref(false)
const conferencia = ref(null)      // resposta do /conferir, ou { erro }

function novaEntidade() {
  gaveta.value = true
  modo.value = 'nova'
  ficha.value = null
  novoDoc.value = ''
  conferencia.value = null
}
async function conferir() {
  const numero = novoDoc.value.replace(/\D/g, '')
  if (numero.length !== 11 && numero.length !== 14) {
    conferencia.value = { erro: 'CNPJ com 14 dígitos ou CPF com 11.' }
    return
  }
  conferindo.value = true
  conferencia.value = null
  try {
    const d = await fpsl.get('cadastros/empresas/conferir/' + numero)
    if (!d.ja_cadastrado && (d.no_harmonit || []).length === 0) {
      mostrarFicha({ cnpj: d.documento }, false)
      return
    }
    conferencia.value = d
  } catch (e) {
    conferencia.value = { erro: e?.message || 'erro' }
  } finally {
    conferindo.value = false
  }
}
function usarHarmonit(h) {
  mostrarFicha({ ...h, cnpj: conferencia.value.documento, no_harmonit: null }, true)
}
function doZero() { mostrarFicha({ cnpj: conferencia.value.documento }, false) }

/* ------------------------------------------------------------- espelho */
const trabalhando = ref(false)
async function atualizarEspelho() {
  if (!window.confirm('Ler todos os clientes ativos do Harmonit e refazer o espelho?\n\nSó leitura: nada é escrito no ERP.')) return
  trabalhando.value = true
  try {
    const d = await fpsl.post('cadastros/espelho/atualizar', {})
    recado.value = { texto: `Espelho: ${d.antes} → ${d.depois} linhas (o ERP contou ${d.contador_do_erp}).`, erro: false }
    carregar()
  } catch (e) {
    recado.value = { texto: 'Não deu certo: ' + (e?.message || 'erro'), erro: true }
  } finally {
    trabalhando.value = false
  }
}

onMounted(() => { lerInterruptor(); carregar() })
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <div>
        <h1>Empresas e Pessoas</h1>
        <AjudaDaTela>A base unificada de clientes. A ficha é do FPSL; o Harmonit é atualizado pela aba Vínculos.</AjudaDaTela>
      </div>
      <div class="linha cademp__topo">
        <span class="chip chip--codigo chip--acento">CAD_3.2</span>
        <button type="button" class="botao botao--contorno" @click="grade?.exportar('empresas_e_pessoas')">
          <i class="bi bi-download" aria-hidden="true"></i> Exportar
        </button>
        <button type="button" class="botao botao--contorno cademp__espelho" :disabled="trabalhando" @click="atualizarEspelho">
          {{ trabalhando ? 'Trabalhando…' : 'Atualizar espelho do Harmonit' }}
        </button>
        <button type="button" class="botao botao--primario" @click="novaEntidade">+ Nova entidade</button>
      </div>
    </header>

    <p v-if="recado.texto" class="aviso" :class="recado.erro ? 'aviso--erro' : 'aviso--ok'">{{ recado.texto }}</p>

    <GradeCadastro
      ref="grade"
      :linhas="linhas" :colunas="COLUNAS" :filtros="FILTROS" :ordens="ORDENS" :texto="textoDaLinha"
      placeholder="Nome fantasia, razão social ou CNPJ/CPF" rotulo-total="cadastros"
      :carregando="carregando" :erro="erroLista"
      @abrir="abrir"
    />

    <GavetaCadastro :aberta="gaveta" :titulo="tituloGaveta" :sub="ficha ? doc(ficha.cnpj) : ''" @fechar="fechar">
      <!-- ------------------------------------------------- nova entidade -->
      <template v-if="modo === 'nova' && !ficha">
        <section class="cartao"><div class="cartao__corpo pilha">
          <div class="linha cademp__conferir">
            <label class="cademp__campo">
              <span class="campo__rotulo">CNPJ ou CPF</span>
              <input id="cademp_novo" v-model="novoDoc" class="campo__entrada" inputmode="numeric"
                     autocomplete="off" @keydown.enter="conferir" />
            </label>
            <button type="button" class="botao botao--primario" :disabled="conferindo" @click="conferir">
              {{ conferindo ? 'Conferindo no Harmonit…' : 'Conferir' }}
            </button>
          </div>
          <template v-if="conferencia">
            <p v-if="conferencia.erro" class="aviso aviso--erro">{{ conferencia.erro }}</p>
            <p v-else-if="conferencia.ja_cadastrado" class="aviso aviso--ok cademp__existe">
              <span>Já cadastrada: {{ doc(conferencia.documento) }}</span>
              <button type="button" class="botao botao--contorno botao--pequeno"
                      @click="abrir({ cnpj: conferencia.documento })">Abrir ficha</button>
            </p>
            <div v-else-if="conferencia.no_harmonit.length === 1" class="cartao"><div class="cartao__corpo pilha">
              <strong>{{ conferencia.no_harmonit[0].razao }}</strong>
              <span class="pequeno fraco">
                {{ conferencia.no_harmonit[0].fantasia || '' }}
                <template v-if="conferencia.no_harmonit[0].cidade"> · {{ conferencia.no_harmonit[0].cidade }}{{ conferencia.no_harmonit[0].uf ? '/' + conferencia.no_harmonit[0].uf : '' }}</template>
                · Harmonit id {{ conferencia.no_harmonit[0].harmonit_id }}
              </span>
              <div class="linha">
                <button type="button" class="botao botao--primario" @click="usarHarmonit(conferencia.no_harmonit[0])">Usar estes dados</button>
                <button type="button" class="botao botao--contorno" @click="doZero">Cadastrar do zero</button>
              </div>
            </div></div>
            <template v-else>
              <p class="aviso aviso--erro">
                O Harmonit tem {{ conferencia.no_harmonit.length }} clientes com este documento
                (ids {{ conferencia.no_harmonit.map((h) => h.harmonit_id).join(', ') }}).
              </p>
              <button type="button" class="botao botao--contorno" @click="doZero">Cadastrar do zero</button>
            </template>
          </template>
        </div></section>
      </template>

      <!-- --------------------------------------------------------- ficha -->
      <template v-else>
        <p v-if="carregandoFicha" class="linha fraco"><span class="girando"></span> Carregando…</p>
        <p v-else-if="erroFicha" class="aviso aviso--erro">{{ erroFicha }}</p>
        <template v-else-if="ficha">
          <!-- 🔵 O aviso SUTIL de origem: comentário, não selo. -->
          <p v-if="ficha.fonte === 'contrato'" class="cademp__origem">
            <i class="bi bi-info-circle" aria-hidden="true"></i>
            Ficha nascida do contrato, sem cadastro no Harmonit.
          </p>

          <nav class="cademp__abas" role="tablist">
            <button v-for="[id, rot] in [['dados', 'Dados'], ['vinculos', 'Vínculos'], ['contatos', 'Contatos']]"
                    :key="id" type="button" role="tab" class="cademp__aba"
                    :class="{ 'cademp__aba--ativa': aba === id }" :aria-selected="aba === id"
                    @click="irPara(id)">{{ rot }}</button>
          </nav>

          <section v-if="aba === 'dados'" class="cartao"><div class="cartao__corpo">
            <div class="cademp__par">
              <label v-for="[k, rot, tipo] in CAMPOS" :key="k" class="cademp__campo">
                <span class="campo__rotulo">{{ rot }}</span>
                <input :id="'cademp_' + k" v-model="form[k]" class="campo__entrada" :type="tipo || 'text'" />
              </label>
            </div>
            <div class="linha cademp__rodape">
              <button type="button" class="botao botao--primario cademp__salvar" :disabled="salvando" @click="salvar">
                {{ salvando ? 'Gravando…' : 'Salvar' }}
              </button>
            </div>
            <p v-if="msgFicha.texto" class="aviso" :class="msgFicha.erro ? 'aviso--erro' : 'aviso--ok'">{{ msgFicha.texto }}</p>
          </div></section>

          <section v-else-if="aba === 'vinculos'" class="cartao"><div class="cartao__corpo pilha">
            <h3 class="cademp__sub">Harmonit</h3>
            <div v-if="ficha.no_harmonit">
              <strong>{{ (ficha.no_harmonit.nome || '').trim() }}</strong>
              <template v-if="ficha.no_harmonit.fantasia"> — {{ ficha.no_harmonit.fantasia }}</template>
              <div class="pequeno fraco">
                id {{ ficha.no_harmonit.id }} · {{ ficha.no_harmonit.situacao || '' }} · {{ ficha.no_harmonit.cidade || '' }}{{ ficha.no_harmonit.uf ? '/' + ficha.no_harmonit.uf : '' }}
              </div>
            </div>
            <div v-else class="pequeno fraco">{{ ficha.harmonit_id != null ? 'id ' + ficha.harmonit_id : '—' }}</div>
            <div>
              <button type="button" class="botao botao--contorno cademp__enviar" :disabled="!escritaLigada" @click="enviar">
                {{ ficha.harmonit_id != null ? 'Atualizar no Harmonit' : 'Criar no Harmonit' }}
              </button>
            </div>
            <p v-if="envio" class="aviso" :class="envio.erro ? 'aviso--erro' : 'aviso--ok'">
              <span v-if="envio.veredito" class="chip" :class="COR_DO_VEREDITO[envio.veredito] || 'chip--aviso'">{{ envio.veredito }}</span>
              {{ envio.texto }}
            </p>
            <div v-if="historico.length" class="tabela--rolavel">
              <table class="tabela">
                <thead><tr><th>Quando</th><th>Gesto</th><th>Base</th><th>Veredito</th><th>Por</th></tr></thead>
                <tbody>
                  <tr v-for="(e, i) in historico" :key="i">
                    <td class="pequeno fraco">{{ quando(e.em) }}</td>
                    <td>{{ e.gesto }}</td>
                    <td class="mono">{{ e.total_antes == null ? '?' : e.total_antes }} → {{ e.total_depois == null ? '?' : e.total_depois }}</td>
                    <td><span class="chip" :class="COR_DO_VEREDITO[e.veredito] || 'chip--aviso'">{{ e.veredito }}</span></td>
                    <td class="pequeno fraco">{{ e.por || '' }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <h3 class="cademp__sub">Contrato</h3>
            <div v-if="ficha.no_contrato">
              <strong>{{ ficha.no_contrato.nome }}</strong>
              <div class="pequeno fraco">{{ quando(ficha.no_contrato.em) }}</div>
            </div>
            <div v-else class="pequeno fraco">—</div>
            <h3 class="cademp__sub">Origem da ficha</h3>
            <div class="pequeno fraco">
              {{ FONTES[ficha.fonte] || ficha.fonte || '—' }}<template v-if="ficha.atualizado_em"> · {{ quando(ficha.atualizado_em) }}</template><template v-if="ficha.atualizado_por"> · {{ ficha.atualizado_por }}</template>
            </div>
          </div></section>

          <section v-else class="cartao"><div class="cartao__corpo pilha">
            <p v-if="erroContatos" class="aviso aviso--erro">{{ erroContatos }}</p>
            <p v-else-if="contatos === null" class="linha fraco"><span class="girando"></span> Lendo…</p>
            <p v-else-if="!contatos.length" class="apagado">Nenhum cliente do atendimento com este documento.</p>
            <div v-for="c in contatos || []" :key="c.id" class="pilha cademp__cliente">
              <strong v-if="contatos.length > 1">{{ c.nome }}</strong>
              <p v-if="!(c.contatos || []).length" class="apagado pequeno">Sem contatos.</p>
              <div v-for="p in c.contatos || []" :key="p.id" class="cademp__contato">
                <div class="linha">
                  <i class="bi bi-person" aria-hidden="true"></i>
                  <strong>{{ p.nome }}</strong>
                  <span v-if="p.relacao" class="chip">{{ p.relacao }}</span>
                </div>
                <ul class="cademp__fones">
                  <li v-for="t in p.telefones || []" :key="t.id" class="linha">
                    <span class="mono">{{ telefoneBonito(t.e164) }}</span>
                    <span v-if="t.principal" class="chip chip--acento">principal</span>
                    <span v-if="t.tem_whatsapp === true" class="chip chip--ok">tem WhatsApp</span>
                  </li>
                </ul>
              </div>
            </div>
          </div></section>
        </template>
      </template>
    </GavetaCadastro>
  </div>
</template>

<style scoped>
.tela__cabecalho { display: flex; align-items: center; justify-content: space-between; gap: var(--e-3); margin-bottom: var(--e-5); flex-wrap: wrap; }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.cademp__topo { flex-wrap: wrap; }
.cademp__forte { font-weight: var(--peso-forte); }
.cademp__origem { margin: 0; display: flex; gap: var(--e-2); align-items: center; font-size: var(--txt-sm); color: var(--texto-apagado); }
.cademp__abas { display: flex; gap: var(--e-1); border-bottom: var(--borda-fina) solid var(--borda); }
.cademp__aba {
  border: 0; border-bottom: 2px solid transparent; background: none; cursor: pointer;
  padding: var(--e-2) var(--e-3); font-family: inherit; font-size: var(--txt-md); color: var(--texto-fraco);
}
.cademp__aba--ativa { color: var(--acento-texto); border-bottom-color: var(--acento); font-weight: var(--peso-forte); }
.cademp__par { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: var(--e-3); }
.cademp__campo { display: flex; flex-direction: column; gap: var(--e-1); flex: 1 1 200px; }
.cademp__rodape { margin-top: var(--e-4); }
.cademp__sub { margin: var(--e-2) 0 0; font-size: var(--txt-sm); font-weight: var(--peso-forte); color: var(--texto-fraco); text-transform: uppercase; letter-spacing: .04em; }
.cademp__conferir { align-items: flex-end; flex-wrap: wrap; }
.cademp__existe { display: flex; justify-content: space-between; align-items: center; gap: var(--e-3); }
.cademp__cliente + .cademp__cliente { border-top: var(--borda-fina) solid var(--borda); padding-top: var(--e-3); }
.cademp__contato { display: flex; flex-direction: column; gap: var(--e-1); }
/* Ganchos dos botões de ação: não quebram o rótulo. */
.cademp__espelho, .cademp__salvar, .cademp__enviar { white-space: nowrap; }
.cademp__fones { list-style: none; margin: 0; padding: 0 0 0 var(--e-5); display: flex; flex-direction: column; gap: var(--e-1); }
</style>
