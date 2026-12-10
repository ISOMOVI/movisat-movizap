<script setup>
/* ============================================================================
   CTR_2.2 — Movimentação (migrada do FPSL `contratos_movimentacao.html`,
   09/12/2026).

   🔵 Dele, 08/12: o grid é o EXTRATO da aba Operações (tipo de termo · OS
   criadas · quem · dia · hora · resultado), e *"todos os botões de subir
   termo direcionam para a Movimentação"* -- a Gestão manda para cá com
   `?subir=1&cnpj=&nome=&termo=&numero=` e o "Subir termo" abre sozinho.

   O "Subir termo" é o assistente de 4 passos, NUMERADO de propósito (é passo
   a passo): 1 · o documento (conferir, nada grava) → 2 · o termo → 3 · o que
   ele faz com cada placa → 4 · gravar no contrato do cliente.

   🚨 O CNPJ VEM DO PASSO 4, NÃO DO PDF: o documento sugere, quem confirma é
   quem está olhando. Gravar em CNPJ diferente do documento pede confirmação.
   🚨 Escrita pela ponte (decisão dele, 09/12): `conferir` e `gravar` são
   multipart e vão por `fpsl.enviar`, com o nome de quem age.

   ⚠️ Conserto em relação ao HTML de origem: lá, `pintar()` usava um mapa
   `TAG` que só existe em `contratos.html` -- conferir um termo COM placas
   estourava "TAG is not defined". Aqui o mapa existe (o mesmo da Gestão).
   ============================================================================ */
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import { fpsl } from '../../api/fpsl.js'

const TAG = {
  ATIVA: ['chip--ok', 'Ativa'],
  EM_AVISO_PREVIO: ['chip--aviso', 'Em aviso prévio'],
  SUBSTITUIDA: ['chip--acento', 'Substituída'],
  RESCINDIDA: ['chip--erro', 'Rescindida'],
}
const tag = (s) => TAG[s] || ['chip--acento', s]
const PAGINA = 100
const diaIso = (d) => (d || '').split('/').reverse().join('-')

const rota = useRoute()
const roteador = useRouter()

/* ── o extrato ────────────────────────────────────────────────────────── */
const itens = ref([])
const carregando = ref(true)
const erro = ref('')
const busca = ref('')
const fPerfil = ref('')
const fResultado = ref('')
const fQuem = ref('')
const fDe = ref('')
const fAte = ref('')
const ordem = ref('recentes')
const limite = ref(PAGINA)
const lote = ref(null)

async function carregar() {
  carregando.value = true
  erro.value = ''
  try {
    itens.value = (await fpsl.get('contratos/visao/extrato-operacoes')).itens || []
  } catch (e) {
    erro.value = 'Não deu para ler o extrato: ' + (e?.message || e)
  } finally {
    carregando.value = false
  }
}

const opcoes = (campo) => computed(() => [...new Set(itens.value.map((l) => l[campo]).filter(Boolean))].sort())
const perfis = opcoes('perfil')
const resultados = opcoes('resultado')
const quens = opcoes('quem')

const filtradas = computed(() => {
  const q = busca.value.trim().toLowerCase()
  const ls = itens.value.filter((l) => {
    if (fPerfil.value && l.perfil !== fPerfil.value) return false
    if (fResultado.value && l.resultado !== fResultado.value) return false
    if (fQuem.value && l.quem !== fQuem.value) return false
    if (fDe.value && diaIso(l.dia) < fDe.value) return false
    if (fAte.value && diaIso(l.dia) > fAte.value) return false
    if (q && ![l.perfil, l.termo, l.quem, l.resultado].join(' ').toLowerCase().includes(q)) return false
    return true
  })
  const cmp = {
    recentes: (a, b) => String(b.criado_em || '').localeCompare(String(a.criado_em || '')),
    antigos: (a, b) => String(a.criado_em || '').localeCompare(String(b.criado_em || '')),
    os: (a, b) => (b.os_criadas || 0) - (a.os_criadas || 0),
  }[ordem.value]
  return [...ls].sort(cmp)
})
const visiveis = computed(() => filtradas.value.slice(0, limite.value))

function exportar() {
  const cab = ['Tipo de termo', 'Termo', 'OS criadas', 'Quem', 'Dia', 'Hora', 'Resultado']
  const ls = [cab].concat(filtradas.value.map((l) => [l.perfil, l.termo ?? '', l.os_criadas ?? '', l.quem ?? '', l.dia ?? '', l.hora ?? '', l.resultado ?? '']))
  const csv = '﻿' + ls.map((r) => r.map((v) => '"' + String(v).replace(/"/g, '""') + '"').join(';')).join('\r\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  a.download = 'movimentacao.csv'
  document.body.appendChild(a)
  a.click()
  a.remove()
}

/* ── o assistente "Subir termo" ───────────────────────────────────────── */
const modal = ref(false)
const ctx = ref({})
const termoAlvo = ref(null)
const perfilEscolhido = ref('')
const aceitos = ref([])
const recusados = ref([])
const arquivo = ref(null)
const arquivoHarmonit = ref(null)
const conferindo = ref(false)
const msgModal = ref('')
const msgModalErro = ref(false)
const conferencia = ref(null)
const cnpj = ref('')
const assinadoEm = ref('')
const saidas = ref([])
const candidatos = ref(null)       // null = não perguntado; [] = termo novo
const gravando = ref(false)
const msgGravar = ref('')
const msgGravarErro = ref(false)
const msgGravarRevisao = ref('')
const verGravar = ref(false)

function abrirModal(c) {
  ctx.value = c || {}
  termoAlvo.value = ctx.value.termoId || null
  cnpj.value = ctx.value.cnpj || ''
  conferencia.value = null
  candidatos.value = null
  msgModal.value = ''
  msgGravar.value = ''
  msgGravarRevisao.value = ''
  saidas.value = []
  verGravar.value = !!termoAlvo.value
  modal.value = true
  if (!aceitos.value.length) carregarPerfis()
}

function fecharModal() {
  modal.value = false
  if (arquivo.value) arquivo.value.value = ''
  if (arquivoHarmonit.value) arquivoHarmonit.value.value = ''
  conferencia.value = null
  candidatos.value = null
  verGravar.value = false
  termoAlvo.value = null
}

async function carregarPerfis() {
  try {
    const d = await fpsl.get('contratos/perfis')
    aceitos.value = d.aceitos || []
    recusados.value = d.recusados || []
    if (!perfilEscolhido.value && aceitos.value.length) perfilEscolhido.value = aceitos.value[0].id
  } catch (e) {
    msgModal.value = 'Não foi possível carregar os tipos de termo: ' + (e?.message || e)
    msgModalErro.value = true
  }
}

const textoContexto = computed(() => ctx.value.cnpj
  ? `${ctx.value.nome || ''} · ${ctx.value.cnpj}` + (termoAlvo.value && ctx.value.termoId ? ` · anexando ao termo ${ctx.value.numero || termoAlvo.value}` : '')
  : 'O cliente é confirmado no passo 4.')

function formulario() {
  const fd = new FormData()
  fd.append('arquivo', arquivo.value.files[0])
  const h = arquivoHarmonit.value && arquivoHarmonit.value.files[0]
  if (h) fd.append('arquivo_harmonit', h)
  return fd
}

async function conferir() {
  const arq = arquivo.value && arquivo.value.files[0]
  if (!arq) { msgModal.value = 'Escolha o PDF assinado.'; msgModalErro.value = true; return }
  conferindo.value = true
  conferencia.value = null
  try {
    const d = await fpsl.enviar('contratos/conferir?perfil=' + encodeURIComponent(perfilEscolhido.value), formulario())
    conferencia.value = d
    if (!cnpj.value) cnpj.value = d.cnpj || ''
    saidas.value = []
    verGravar.value = true
    await verDestino(d)
    msgModal.value = 'Documento lido. Nada foi gravado — confira abaixo e use o passo 4 para gravar.'
    msgModalErro.value = false
  } catch (e) {
    msgModal.value = 'Erro: ' + (e?.message || e)
    msgModalErro.value = true
  } finally {
    conferindo.value = false
  }
}

/* 🚨 ONDE ESTE PDF VAI PARAR: num termo que já existe, ou num termo novo?
   A carga gravou termos SEM hash de PDF; sem esta pergunta, subir o assinado
   criaria um SEGUNDO termo com o mesmo número. */
async function verDestino(d) {
  candidatos.value = null
  const doc = (cnpj.value || '').replace(/\D/g, '')
  if (!d.numero || doc.length < 11) return
  try {
    const j = await fpsl.get(`contratos/cliente/${doc}/candidatos?numero=${encodeURIComponent(d.numero)}`)
    const cands = j.candidatos || []
    candidatos.value = cands
    if (!cands.length) { termoAlvo.value = null; return }
    termoAlvo.value = cands.length === 1 ? cands[0].id : (termoAlvo.value || cands[0].id)
  } catch {
    /* o destino é uma ajuda; sem ela, o fluxo antigo segue valendo */
  }
}

const valores = computed(() => (conferencia.value && conferencia.value.valores) || {})
const ligados = computed(() => Object.entries(valores.value.por_placa || {}))

async function gravar() {
  const arq = arquivo.value && arquivo.value.files[0]
  const doc = (cnpj.value || '').replace(/\D/g, '')
  msgGravarRevisao.value = ''
  if (!arq) { msgGravar.value = 'O PDF assinado saiu do formulário — escolha de novo.'; msgGravarErro.value = true; return }
  if (doc.length !== 14 && doc.length !== 11) { msgGravar.value = 'Informe o CNPJ (14 dígitos) ou CPF (11).'; msgGravarErro.value = true; return }
  const c = conferencia.value
  if (c && c.cnpj && c.cnpj !== doc) {
    if (!window.confirm(`O documento traz o CNPJ ${c.cnpj} e você vai gravar em ${doc}.\n\nConfirma a gravação neste CNPJ?`)) return
  }
  const fd = formulario()
  fd.append('cnpj', doc)
  if (assinadoEm.value) fd.append('assinado_em', assinadoEm.value)
  if (saidas.value.length) fd.append('saida_confirmada', JSON.stringify(saidas.value))
  if (termoAlvo.value) fd.append('termo_id', String(termoAlvo.value))
  gravando.value = true
  try {
    const d = await fpsl.enviar('contratos/gravar?perfil=' + encodeURIComponent(perfilEscolhido.value), fd)
    const onde = d.modo === 'anexado'
      ? `Anexado ao termo ${d.gravado.numero} (id ${d.gravado.termo_id}).`
      : `Gravado no termo ${d.gravado.termo_id}.`
    const novos = d.gravado.eventos_novos || []
    const diff = novos.length
      ? ` Entraram ${novos.length} evento(s) que a base não tinha: ${novos.join(', ')}.`
      : (d.modo === 'anexado' ? ' Nenhum evento novo — o documento confirma o que já estava gravado.' : '')
    const nao = (d.gravado.nao_confirmados || []).length
      ? ` O assinado não confirma: ${d.gravado.nao_confirmados.join(', ')} — nada foi apagado, o termo ficou a revisar.`
      : ''
    msgGravar.value = onde + diff + nao + ` O contrato do cliente sustenta ${d.ficha.sustentadas.length} placa(s).`
    msgGravarRevisao.value = d.a_revisar ? (d.revisar_motivo || '') : ''
    msgGravarErro.value = !!d.a_revisar
    carregar()
  } catch (e) {
    msgGravar.value = 'Erro: ' + (e?.message || e)
    msgGravarErro.value = true
  } finally {
    gravando.value = false
  }
}

onMounted(() => {
  carregar()
  const q = rota?.query || {}
  if (q.subir === undefined) return
  const c = {}
  if (q.cnpj) c.cnpj = String(q.cnpj)
  if (q.nome) c.nome = String(q.nome)
  if (q.termo) { c.termoId = parseInt(q.termo, 10); c.numero = q.numero ? String(q.numero) : '' }
  abrirModal(c)
  roteador?.replace?.({ path: rota.path, query: {} })
})
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <h1>Movimentação</h1>
      <AjudaDaTela>
        O extrato dos termos enviados pela Operação e o envio de um termo
        assinado para o contrato do cliente.
      </AjudaDaTela>
      <button type="button" class="botao botao--contorno botao--pequeno" @click="exportar">
        <i class="bi bi-download" aria-hidden="true"></i> Exportar
      </button>
      <button type="button" class="botao botao--primario botao--pequeno subir" @click="abrirModal({})">
        <i class="bi bi-upload" aria-hidden="true"></i> Subir termo
      </button>
    </header>

    <p v-if="erro" class="aviso aviso--erro" role="alert">{{ erro }}</p>

    <section class="cartao bloco">
      <div class="cartao__corpo">
        <div class="filtros">
          <input v-model="busca" class="campo__entrada filtros__busca" type="search"
                 placeholder="Tipo de termo, termo ou quem enviou" aria-label="Buscar" @input="limite = PAGINA">
          <select v-model="fPerfil" class="campo__entrada" aria-label="Tipo de termo">
            <option value="">Tipo de termo</option>
            <option v-for="v in perfis" :key="v" :value="v">{{ v }}</option>
          </select>
          <select v-model="fResultado" class="campo__entrada" aria-label="Resultado">
            <option value="">Resultado</option>
            <option v-for="v in resultados" :key="v" :value="v">{{ v }}</option>
          </select>
          <select v-model="fQuem" class="campo__entrada" aria-label="Quem">
            <option value="">Quem</option>
            <option v-for="v in quens" :key="v" :value="v">{{ v }}</option>
          </select>
          <label class="filtros__data">De <input v-model="fDe" class="campo__entrada" type="date"></label>
          <label class="filtros__data">Até <input v-model="fAte" class="campo__entrada" type="date"></label>
          <select v-model="ordem" class="campo__entrada" aria-label="Ordem">
            <option value="recentes">Mais recentes</option>
            <option value="antigos">Mais antigos</option>
            <option value="os">Mais OS criadas</option>
          </select>
          <span class="nota total">{{ filtradas.length }} lotes</span>
        </div>

        <div v-if="carregando" class="vazio">Carregando…</div>
        <div v-else-if="!filtradas.length" class="vazio">Nenhum resultado.</div>
        <div v-else class="rolo">
          <table class="tabela">
            <thead>
              <tr><th>Tipo de termo</th><th>Termo</th><th class="num">OS criadas</th><th>Quem</th><th>Dia</th><th>Hora</th><th>Resultado</th><th></th></tr>
            </thead>
            <tbody>
              <tr v-for="l in visiveis" :key="l.id" class="grade__linha" @click="lote = l">
                <td><strong>{{ l.perfil }}</strong></td>
                <td>{{ l.termo || '' }}</td>
                <td class="num">{{ l.os_criadas }}</td>
                <td>{{ l.quem }}</td>
                <td>{{ l.dia }}</td>
                <td>{{ l.hora }}</td>
                <td>{{ l.resultado }}</td>
                <td><button type="button" class="botao botao--pequeno botao--fantasma" @click.stop="lote = l">Abrir</button></td>
              </tr>
            </tbody>
          </table>
          <button v-if="filtradas.length > limite" type="button" class="botao botao--contorno mais" @click="limite += PAGINA">
            Mostrar mais ({{ filtradas.length - limite }})
          </button>
        </div>
      </div>
    </section>

    <!-- a gaveta do lote -->
    <div v-if="lote" class="fundo" @click="lote = null"></div>
    <aside v-if="lote" class="gaveta" role="dialog" :aria-label="lote.perfil">
      <div class="gaveta__topo">
        <div>
          <h2>{{ lote.perfil }}</h2>
          <span class="nota">{{ (lote.termo ? 'Termo ' + lote.termo + ' · ' : '') + (lote.dia || '') + ' ' + (lote.hora || '') }}</span>
        </div>
        <button type="button" class="botao botao--icone botao--fantasma" aria-label="Fechar" @click="lote = null">
          <i class="bi bi-x-lg" aria-hidden="true"></i>
        </button>
      </div>
      <div class="gaveta__corpo">
        <dl class="dados">
          <template v-for="[rot, v] in [['Tipo de termo', lote.perfil], ['Termo', lote.termo], ['Quem', lote.quem], ['Dia', lote.dia],
                                         ['Hora', lote.hora], ['OS criadas', lote.os_criadas], ['OS incompletas', lote.os_incompletas],
                                         ['OS que falharam', lote.os_falharam], ['Etapa', lote.etapa], ['Resultado', lote.resultado],
                                         ['Encerrado em', lote.encerrado_em ? lote.encerrado_em.slice(0, 16).replace('T', ' ') : '']]" :key="rot">
            <dt>{{ rot }}</dt><dd>{{ v === '' || v == null ? '—' : v }}</dd>
          </template>
        </dl>
      </div>
    </aside>

    <!-- o assistente "Subir termo" -->
    <div v-if="modal" class="fundo" @click="fecharModal"></div>
    <div v-if="modal" class="janela" role="dialog" aria-label="Subir termo">
      <div class="janela__topo">
        <div>
          <h2>Subir termo</h2>
          <span class="nota">{{ textoContexto }}</span>
        </div>
        <button type="button" class="botao botao--icone botao--fantasma" aria-label="Fechar" @click="fecharModal">
          <i class="bi bi-x-lg" aria-hidden="true"></i>
        </button>
      </div>
      <div class="janela__corpo">
        <section class="cartao bloco">
          <div class="cartao__cabecalho"><span>1 · O documento</span></div>
          <div class="cartao__corpo">
            <div class="linha">
              <label class="campo">
                <span class="campo__rotulo">Tipo de termo</span>
                <select v-model="perfilEscolhido" class="campo__entrada">
                  <option v-for="p in aceitos" :key="p.id" :value="p.id">{{ p.label }}</option>
                </select>
              </label>
              <label class="campo">
                <span class="campo__rotulo">PDF assinado</span>
                <input ref="arquivo" class="campo__entrada" type="file" accept="application/pdf">
              </label>
              <label class="campo">
                <span class="campo__rotulo">PDF do Harmonit do mesmo termo (opcional)</span>
                <input ref="arquivoHarmonit" class="campo__entrada" type="file" accept="application/pdf">
              </label>
              <button type="button" class="botao botao--primario" :disabled="conferindo" @click="conferir">
                <i class="bi bi-search" aria-hidden="true"></i> {{ conferindo ? 'Lendo…' : 'Conferir' }}
              </button>
            </div>
            <p v-if="recusados.length" class="nota">
              Não entram aqui:
              <template v-for="(p, i) in recusados" :key="p.id"><strong>{{ p.id }}</strong> ({{ p.motivo }}){{ i < recusados.length - 1 ? ' · ' : '' }}</template>
            </p>
            <p v-if="msgModal" class="aviso" :class="msgModalErro ? 'aviso--erro' : 'aviso--ok'">{{ msgModal }}</p>
          </div>
        </section>

        <template v-if="conferencia">
          <section class="cartao bloco">
            <div class="cartao__cabecalho"><span>2 · O termo</span></div>
            <div class="cartao__corpo">
              <table class="tabela">
                <thead><tr><th>Termo</th><th>Tipo</th><th>CNPJ/CPF no documento</th><th>Cliente no documento</th></tr></thead>
                <tbody><tr>
                  <td class="mono"><strong>{{ conferencia.numero || '—' }}</strong></td>
                  <td>{{ conferencia.tipo }}</td>
                  <td class="mono">{{ conferencia.cnpj || '—' }}</td>
                  <td>{{ conferencia.cliente_nome_sugerido || '—' }}</td>
                </tr></tbody>
              </table>
            </div>
          </section>

          <section v-if="(conferencia.avisos || []).length" class="cartao bloco">
            <div class="cartao__cabecalho"><span>Confira antes de seguir</span></div>
            <div class="cartao__corpo">
              <p v-for="(a, i) in conferencia.avisos" :key="i" class="aviso aviso--atencao">
                <i class="bi bi-exclamation-triangle aviso__icone" aria-hidden="true"></i> {{ a }}
              </p>
            </div>
          </section>

          <section v-if="conferencia.troca_confirmar" class="cartao bloco decidir">
            <div class="cartao__cabecalho"><span>Troca de placa — falta dizer quem sai</span></div>
            <div class="cartao__corpo">
              <p class="nota">Anotação no PDF do Harmonit: <em>“{{ conferencia.troca_confirmar.anotacao }}”</em></p>
              <p class="nota"><strong>Entra:</strong> <span class="mono">{{ conferencia.troca_confirmar.entram.join(', ') }}</span> · <strong>Sai:</strong> —</p>
            </div>
          </section>

          <section v-if="(conferencia.vagas || []).length" class="cartao bloco">
            <div class="cartao__cabecalho"><span>Vaga aguardando placa</span></div>
            <div class="cartao__corpo">
              <p class="nota">“A definir” em {{ conferencia.vagas.length }} veículo(s) · na WESO como
                <span class="mono">{{ (conferencia.vagas[0] || {}).apelido_sugerido || '' }}</span></p>
            </div>
          </section>

          <section v-if="(valores.itens || []).length || (valores.sem_valor || []).length" class="cartao bloco">
            <div class="cartao__cabecalho"><span>Valor que o documento traz</span></div>
            <div class="cartao__corpo">
              <table v-if="(valores.itens || []).length" class="tabela">
                <thead><tr><th>Item</th><th class="num">Qtd</th><th class="num">Valor</th></tr></thead>
                <tbody>
                  <tr v-for="(i, k) in valores.itens" :key="k">
                    <td>{{ i.descricao || '' }}</td><td class="num">{{ i.quantidade || '' }}</td><td class="num mono">{{ i.valor_unitario || '' }}</td>
                  </tr>
                </tbody>
              </table>
              <template v-if="ligados.length">
                <p class="nota">Ligados à placa:</p>
                <table class="tabela">
                  <thead><tr><th>Placa</th><th>Valor mensal</th></tr></thead>
                  <tbody><tr v-for="[p, v] in ligados" :key="p"><td class="mono"><strong>{{ p }}</strong></td><td class="mono">{{ v }}</td></tr></tbody>
                </table>
              </template>
              <p v-if="(valores.sem_valor || []).length" class="aviso aviso--atencao">{{ valores.sem_valor.length }} placa(s) <strong>sem valor</strong></p>
            </div>
          </section>

          <section class="cartao bloco">
            <div class="cartao__cabecalho"><span>3 · O que o termo faz com cada placa</span></div>
            <div class="cartao__corpo">
              <p class="nota">Base da conferência: <strong>{{ conferencia.base_de_comparacao }}</strong> ·
                <strong>{{ (conferencia.sustentadas || []).length }}</strong> placa(s) sustentada(s)</p>
              <table v-if="(conferencia.placas || []).length" class="tabela tabela-placas">
                <thead><tr><th>Placa</th><th>Situação</th><th>Base</th><th>Aviso até</th><th>Observação</th></tr></thead>
                <tbody>
                  <tr v-for="p in conferencia.placas" :key="p.placa">
                    <td class="mono"><strong>{{ p.placa }}</strong></td>
                    <td><span class="chip" :class="tag(p.situacao)[0]">{{ tag(p.situacao)[1] }}</span></td>
                    <td>{{ p.base || '—' }}</td>
                    <td>{{ p.aviso_ate || '—' }}</td>
                    <td class="nota-celula">{{ p.obs || '' }}</td>
                  </tr>
                </tbody>
              </table>
              <div v-else class="vazio">O documento não trouxe nenhuma placa.</div>
            </div>
          </section>

          <section v-if="(conferencia.veiculos_sem_placa || []).length" class="cartao bloco">
            <div class="cartao__cabecalho"><span>Veículos sem placa no documento</span></div>
            <div class="cartao__corpo"><p class="nota">{{ conferencia.veiculos_sem_placa.length }} linha(s) com veículo e sem placa</p></div>
          </section>
        </template>

        <section v-if="verGravar" class="cartao bloco">
          <div class="cartao__cabecalho"><span>4 · Gravar no contrato do cliente</span></div>
          <div class="cartao__corpo">
            <div class="linha">
              <label class="campo">
                <span class="campo__rotulo">CNPJ/CPF do cliente (confirme — o do PDF é sugestão)</span>
                <input v-model="cnpj" class="campo__entrada" type="text" inputmode="numeric" placeholder="somente números">
              </label>
              <label class="campo">
                <span class="campo__rotulo">Assinado em</span>
                <input v-model="assinadoEm" class="campo__entrada" type="date">
              </label>
              <label v-if="conferencia && conferencia.troca_confirmar" class="campo">
                <span class="campo__rotulo">Qual placa SAI na troca</span>
                <select v-model="saidas" class="campo__entrada" multiple size="4">
                  <option v-for="p in conferencia.troca_confirmar.candidatas_saida" :key="p" :value="p">{{ p }}</option>
                </select>
              </label>
              <button type="button" class="botao botao--primario gravar" :disabled="gravando" @click="gravar">
                <i class="bi bi-save" aria-hidden="true"></i> {{ gravando ? 'Gravando…' : 'Gravar' }}
              </button>
            </div>

            <p v-if="candidatos && !candidatos.length && conferencia" class="nota">
              Este cliente não tem termo <strong>{{ conferencia.numero }}</strong> sem documento — vai entrar como <strong>termo novo</strong>.
            </p>
            <div v-if="candidatos && candidatos.length" class="destino">
              <p class="nota">O cliente já tem <strong>{{ candidatos.length }}</strong> termo(s) <strong>{{ conferencia && conferencia.numero }}</strong>
                sem PDF · gravar como novo duplicaria o contrato.</p>
              <label class="campo">
                <span class="campo__rotulo">Anexar a</span>
                <select class="campo__entrada" :value="termoAlvo == null ? '' : String(termoAlvo)"
                        @change="termoAlvo = parseInt($event.target.value) || null">
                  <option v-for="c in candidatos" :key="c.id" :value="String(c.id)">
                    termo {{ c.numero }} · {{ c.empresa }} · {{ c.tipo || 'tipo não reconhecido' }}
                    {{ c.assinado ? '· já marcado assinado' : '· sem assinatura' }} (id {{ c.id }})
                  </option>
                  <option value="">— gravar como termo novo —</option>
                </select>
              </label>
            </div>

            <div v-if="msgGravar" class="aviso" :class="msgGravarErro ? 'aviso--erro' : 'aviso--ok'" role="status">
              <div>{{ msgGravar }}<template v-if="msgGravarRevisao"><br><strong>Marcado para revisão:</strong> {{ msgGravarRevisao }}</template></div>
            </div>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>

<style scoped>
.tela__cabecalho { display: flex; align-items: center; gap: var(--e-2) var(--e-3); margin-bottom: var(--e-5); flex-wrap: wrap; }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.nota { margin: var(--e-2) 0 0; font-size: var(--txt-sm); color: var(--texto-fraco); }
.bloco { margin-bottom: var(--e-4); }
.filtros { display: flex; gap: var(--e-2); flex-wrap: wrap; align-items: center; margin-bottom: var(--e-3); }
.filtros .campo__entrada { width: auto; }
.filtros__busca { flex: 1; min-width: 230px; }
.filtros__data { display: inline-flex; gap: var(--e-1); align-items: center; font-size: var(--txt-sm); color: var(--texto-fraco); }
.total { margin: 0 0 0 auto; }
.rolo { overflow-x: auto; }
.num { text-align: right; font-variant-numeric: tabular-nums; }
.mono { font-family: var(--fonte-mono); }
.nota-celula { font-size: var(--txt-sm); color: var(--texto-fraco); }
.grade__linha { cursor: pointer; }
.mais { margin-top: var(--e-3); }
.linha { display: flex; gap: var(--e-3); flex-wrap: wrap; align-items: flex-end; }
.linha .campo { flex: 1; min-width: 220px; margin-bottom: 0; }
.destino { margin-top: var(--e-3); }
.decidir { border-color: var(--aviso-borda); }
.dados { display: grid; grid-template-columns: minmax(140px, 200px) 1fr; gap: var(--e-2) var(--e-4); margin: 0; }
.dados dt { color: var(--texto-fraco); font-size: var(--txt-sm); }
.dados dd { margin: 0; }
.fundo { position: fixed; inset: 0; background: rgba(15, 23, 42, .45); z-index: var(--z-modal); }
.gaveta {
  position: fixed; top: 0; right: 0; bottom: 0; width: min(640px, 100%);
  background: var(--fundo); border-left: var(--borda-fina) solid var(--borda);
  box-shadow: var(--sombra-2); z-index: var(--z-modal);
  display: flex; flex-direction: column;
}
.gaveta__topo, .janela__topo {
  display: flex; justify-content: space-between; align-items: center; gap: var(--e-3);
  padding: var(--e-4) var(--e-5); background: var(--superficie); border-bottom: var(--borda-fina) solid var(--borda);
}
.gaveta__topo h2, .janela__topo h2 { margin: 0; font-size: var(--txt-lg); }
.gaveta__topo .nota, .janela__topo .nota { margin: 0; }
.gaveta__corpo { padding: var(--e-5); overflow-y: auto; flex: 1; }
.janela {
  position: fixed; top: var(--e-6); left: 50%; transform: translateX(-50%);
  width: min(1100px, calc(100% - 2 * var(--e-4))); max-height: calc(100vh - 2 * var(--e-6));
  background: var(--fundo); border: var(--borda-fina) solid var(--borda); border-radius: var(--r-lg);
  box-shadow: var(--sombra-2); z-index: var(--z-modal); display: flex; flex-direction: column; overflow: hidden;
}
.janela__topo { position: sticky; top: 0; }
.janela__corpo { padding: var(--e-5); overflow-y: auto; }
</style>
