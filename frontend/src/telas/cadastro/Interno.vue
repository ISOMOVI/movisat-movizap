<script setup>
/* ============================================================================
   CAD_3.4 — Interno (migrada do FPSL `cadastros_interno.html`, 09/12/2026).

   🔵 08/12, dele: *"a mesma tela padrão das demais. Com fichas tbm, aqui
   manteremos os cadastros dos colaboradores, então é uma Ficha, só que
   interna"*. Uma linha por PESSOA: conta do FPSL, atendente do MoviZap, ou os
   dois (cruzados pelo e-mail). As permissões só se leem aqui -- quem concede
   é a tela de Configurações.
   ============================================================================ */
import { computed, onMounted, ref, watch } from 'vue'

import { fpsl } from '../../api/fpsl.js'
import { api as apiMz } from '../../api/cliente.js'
import AjudaDaTela from '../../componentes/AjudaDaTela.vue'
import GradeCadastro from './GradeCadastro.vue'
import GavetaCadastro from './GavetaCadastro.vue'

const porNome = (a, b) => String(a || '').trim().localeCompare(String(b || '').trim(), 'pt-BR', { sensitivity: 'base', numeric: true })
const DIAS_SEMANA = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb']

const setores = ref({})
const setorDe = (l) => setores.value[(l.email || '').toLowerCase()] || ''

const COLUNAS = [
  { rotulo: 'Nome', largura: '26%', classe: 'cadint__forte', valor: (l) => l.nome },
  { rotulo: 'E-mail', largura: '30%', valor: (l) => l.email || '' },
  { rotulo: 'Setor', largura: '18%', valor: setorDe },
  { rotulo: 'Situação', largura: '14%', valor: (l) => (l.ativo ? 'Ativo' : 'Inativo') },
]
const FILTROS = computed(() => [
  { chave: 'situacao', rotulo: 'Situação', tipo: 'select', opcoes: [['ativo', 'Ativo'], ['inativo', 'Inativo']],
    testar: (l, v) => (v === 'ativo') === !!l.ativo },
  { chave: 'onde', rotulo: 'Sistemas', tipo: 'select',
    opcoes: [['ambos', 'FPSL e MoviZap'], ['fpsl', 'Só FPSL'], ['movizap', 'Só MoviZap']],
    testar: (l, v) => (v === 'ambos' ? !!(l.fpsl && l.mz) : v === 'fpsl' ? !!(l.fpsl && !l.mz) : !!(!l.fpsl && l.mz)) },
  { chave: 'setor', rotulo: 'Setor', tipo: 'select',
    opcoes: () => [...new Set(Object.values(setores.value).filter(Boolean))].sort().map((s) => [s, s]),
    testar: (l, v) => setorDe(l) === v },
  { chave: 'time', rotulo: 'Time', tipo: 'select',
    opcoes: (ls) => [...new Set(ls.flatMap((l) => (l.mz && l.mz.times) || []))].sort().map((t) => [t, t]),
    testar: (l, v) => !!(l.mz && (l.mz.times || []).includes(v)) },
])
const ORDENS = [
  { rotulo: 'Nome (A→Z)', comparar: (a, b) => porNome(a.nome, b.nome) },
  { rotulo: 'Nome (Z→A)', comparar: (a, b) => porNome(b.nome, a.nome) },
]
const textoDaLinha = (l) => [l.nome, l.email, l.fpsl && l.fpsl.login, l.mz && l.mz.login].join(' ')

const linhas = ref([])
const carregando = ref(true)
const erroLista = ref('')
const grade = ref(null)

async function carregar() {
  erroLista.value = ''
  try {
    const d = await fpsl.get('cadastros/interno')
    setores.value = d.setores || {}
    linhas.value = (d.pessoas || []).map((p) => ({
      nome: (p.movizap && p.movizap.nome) || p.login, email: p.email,
      ativo: p.ativo, fpsl: p, mz: p.movizap || null,
    })).concat((d.so_no_movizap || []).map((a) => ({
      nome: a.nome || a.login, email: a.email, ativo: a.ativo, fpsl: null, mz: a,
    })))
  } catch (e) {
    erroLista.value = 'Não deu para ler a lista: ' + (e?.message || 'erro')
  } finally {
    carregando.value = false
  }
}

/* ------------------------------------------------------------- a ficha */
const gaveta = ref(false)
const pessoa = ref(null)
const ficha = ref({})
const aba = ref('dados')
const carregandoFicha = ref(false)
const salvando = ref(false)
const msg = ref({ texto: '', erro: false, onde: '' })

/* ---- 🆕 09/12 (e-mail E2): as contas Google da pessoa -----------------------
   Dele: *"essa info também deve ir à ficha interna de contas logadas"*. Lida
   do PRÓPRIO MoviZap (não do FPSL); D1: owner/admin penduram e tiram caixa
   pela delegação do domínio -- a caixa pendurada nunca pede reconexão. */
const contasGoogle = ref(null)
const erroContas = ref('')
const novaCaixa = ref('')
const pendurando = ref(false)

async function carregarContas() {
  const id = pessoa.value?.mz?.id
  contasGoogle.value = null
  erroContas.value = ''
  if (!id) { contasGoogle.value = { contas: [], agenda: null, pode_pendurar: false }; return }
  try {
    contasGoogle.value = await apiMz.get(`/api/atendentes/${id}/contas-google`)
  } catch (e) {
    erroContas.value = 'Não deu para ler as contas: ' + (e?.message || 'erro')
  }
}

async function pendurarCaixa() {
  const endereco = novaCaixa.value.trim().toLowerCase()
  if (!endereco) return
  pendurando.value = true
  erroContas.value = ''
  try {
    await apiMz.post('/api/email/contas/pendurar', { atendente_id: pessoa.value.mz.id, endereco })
    novaCaixa.value = ''
    await carregarContas()
  } catch (e) {
    erroContas.value = 'Não pendurou: ' + (e?.message || 'erro')
  } finally {
    pendurando.value = false
  }
}

async function tirarCaixa(c) {
  erroContas.value = ''
  try {
    await apiMz.post(`/api/email/contas/${c.id}/despendurar`)
    await carregarContas()
  } catch (e) {
    erroContas.value = 'Não tirou: ' + (e?.message || 'erro')
  }
}

function dataHora(iso) {
  return iso ? new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '—'
}

watch(() => aba.value, (nova) => { if (nova === 'contas') carregarContas() })

async function abrir(l) {
  pessoa.value = l
  aba.value = 'dados'
  ficha.value = { email: l.email }
  msg.value = { texto: '', erro: false, onde: '' }
  gaveta.value = true
  if (!l.email) return
  carregandoFicha.value = true
  try {
    ficha.value = { email: l.email, ...(await fpsl.get('cadastros/interno/ficha?email=' + encodeURIComponent(l.email))) }
  } catch {
    // a ficha abre vazia
  } finally {
    carregandoFicha.value = false
  }
}

async function salvar(onde) {
  const l = pessoa.value
  const f = ficha.value
  salvando.value = true
  try {
    await fpsl.post('cadastros/interno/ficha', {
      email: l.email, nome: l.nome, setor: (f.setor || '').trim(), observacao: (f.observacao || '').trim(),
      sistemas: (f.sistemas || '').trim(), emails: (f.emails || '').trim(),
    })
    msg.value = { texto: 'Gravado.', erro: false, onde }
    setores.value = { ...setores.value, [(l.email || '').toLowerCase()]: (f.setor || '').trim() || undefined }
  } catch (e) {
    msg.value = { texto: 'Não gravou: ' + (e?.message || 'erro'), erro: true, onde }
  } finally {
    salvando.value = false
  }
}

/* 🆕 09/12, dele: *"anexar foto também para identificação ... esses dados
   podem ficar armazenados na ficha dele na aba de interno"*. A foto é a da
   Minha conta (MoviZap), lida com o token (`pedirBlob`: `<img src>` não manda
   o cabeçalho). Sem foto (404), nada aparece. */
const fotoUrl = ref('')
watch(() => pessoa.value?.mz?.id, async (id) => {
  if (fotoUrl.value) URL.revokeObjectURL(fotoUrl.value)
  fotoUrl.value = ''
  if (!id) return
  try {
    const { pedirBlob } = await import('../../api/cliente.js')
    fotoUrl.value = URL.createObjectURL(await pedirBlob(`/api/atendentes/${id}/foto`))
  } catch {
    fotoUrl.value = ''
  }
})

const jornada = computed(() => {
  const m = pessoa.value?.mz
  return m && m.jornada_dias && m.jornada_dias.length ? m.jornada_dias.map((d) => DIAS_SEMANA[d] || d).join(', ') : ''
})
const permissoesFpsl = computed(() => {
  const f = pessoa.value?.fpsl
  if (!f) return ''
  return f.owner ? 'Todas' : (f.permissoes || []).map((p) => p.nome).join(', ')
})

/* ------------------------------------------- entradas e saídas, máquina */
const dialogo = ref(null)        // { tipo: 'logs'|'maquina', dias, d?, erro?, carregando }
async function verLogs(dias = 30) {
  dialogo.value = { tipo: 'logs', dias, carregando: true }
  try {
    const d = await fpsl.get(`cadastros/interno/acessos/${pessoa.value.mz.id}?dias=${dias}`)
    dialogo.value = { tipo: 'logs', dias, d, carregando: false }
  } catch (e) {
    dialogo.value = { tipo: 'logs', dias, erro: e?.message || 'erro', carregando: false }
  }
}
async function verMaquina() {
  dialogo.value = { tipo: 'maquina', carregando: true }
  try {
    const d = await fpsl.get(`cadastros/interno/acessos/${pessoa.value.mz.id}?dias=1`)
    dialogo.value = { tipo: 'maquina', d, carregando: false }
  } catch (e) {
    dialogo.value = { tipo: 'maquina', erro: e?.message || 'erro', carregando: false }
  }
}
const dia = (s) => String(s || '').split('-').reverse().join('/')

onMounted(carregar)
</script>

<template>
  <div class="tela">
    <header class="tela__cabecalho">
      <div>
        <h1>Interno</h1>
        <AjudaDaTela>Os colaboradores: conta do FPSL, atendente do MoviZap, ou os dois. As permissões se concedem em Configurações.</AjudaDaTela>
      </div>
      <div class="linha">
        <span class="chip chip--codigo chip--acento">CAD_3.4</span>
        <button type="button" class="botao botao--contorno" @click="grade?.exportar('interno')">
          <i class="bi bi-download" aria-hidden="true"></i> Exportar
        </button>
      </div>
    </header>

    <GradeCadastro
      ref="grade"
      :linhas="linhas" :colunas="COLUNAS" :filtros="FILTROS" :ordens="ORDENS" :texto="textoDaLinha"
      placeholder="Nome, e-mail ou login" rotulo-total="pessoas"
      :carregando="carregando" :erro="erroLista"
      @abrir="abrir"
    />

    <GavetaCadastro :aberta="gaveta" :titulo="pessoa?.nome || ''" :sub="pessoa?.email || ''" @fechar="gaveta = false">
      <template v-if="pessoa">
        <nav class="cadint__abas" role="tablist">
          <button v-for="[id, rot] in [['dados', 'Dados'], ['acessos', 'Acessos'], ['contas', 'Contas Google']]" :key="id" type="button"
                  role="tab" class="cadint__aba" :class="{ 'cadint__aba--ativa': aba === id }"
                  :aria-selected="aba === id" @click="aba = id">{{ rot }}</button>
        </nav>
        <p v-if="carregandoFicha" class="linha fraco"><span class="girando"></span> Carregando…</p>

        <template v-else-if="aba === 'dados'">
          <section class="cartao"><div class="cartao__corpo">
            <img v-if="fotoUrl" :src="fotoUrl" class="cadint__foto" :alt="`Foto de ${pessoa.nome || ''}`" />
            <dl class="cadint__dados">
              <div><dt>Nome</dt><dd>{{ pessoa.nome || '—' }}</dd></div>
              <div><dt>E-mail</dt><dd>{{ pessoa.email || '—' }}</dd></div>
              <div><dt>Situação</dt><dd>{{ pessoa.ativo ? 'Ativo' : 'Inativo' }}</dd></div>
              <div><dt>Login FPSL</dt><dd>{{ pessoa.fpsl?.login || '—' }}</dd></div>
              <div><dt>Login MoviZap</dt><dd>{{ pessoa.mz?.login || '—' }}</dd></div>
              <div><dt>Estado no MoviZap</dt><dd>{{ pessoa.mz?.estado || '—' }}</dd></div>
              <div><dt>Times</dt><dd>{{ (pessoa.mz?.times || []).join(', ') || '—' }}</dd></div>
              <div><dt>Jornada</dt><dd>{{ jornada || '—' }}</dd></div>
              <div><dt>Ramal</dt><dd>{{ pessoa.mz?.ramal || '—' }}</dd></div>
            </dl>
          </div></section>
          <section v-if="pessoa.email" class="cartao"><div class="cartao__corpo pilha">
            <label class="cadint__campo">
              <span class="campo__rotulo">Setor</span>
              <input id="cadint_setor" v-model="ficha.setor" class="campo__entrada" />
            </label>
            <label class="cadint__campo">
              <span class="campo__rotulo">Observação</span>
              <textarea id="cadint_observacao" v-model="ficha.observacao" class="campo__entrada" rows="3"></textarea>
            </label>
            <div class="linha">
              <button type="button" class="botao botao--primario cadint__salvar" :disabled="salvando" @click="salvar('dados')">Salvar</button>
            </div>
            <p v-if="msg.texto && msg.onde === 'dados'" class="aviso" :class="msg.erro ? 'aviso--erro' : 'aviso--ok'">{{ msg.texto }}</p>
          </div></section>
        </template>

        <!-- 🆕 09/12 (e-mail E2): as contas Google da pessoa -->
        <section v-else-if="aba === 'contas'" class="cartao"><div class="cartao__corpo pilha">
          <p v-if="erroContas" class="aviso aviso--erro">{{ erroContas }}</p>
          <p v-if="!contasGoogle && !erroContas" class="linha fraco"><span class="girando"></span> Lendo…</p>
          <template v-else-if="contasGoogle">
            <p v-if="!pessoa.mz" class="fraco">Sem conta no MoviZap.</p>
            <p v-else-if="!contasGoogle.contas.length" class="fraco">Nenhuma caixa de e-mail.</p>
            <div v-for="c in contasGoogle.contas" :key="c.id" class="cadint__conta">
              <div class="linha cadint__conta-topo">
                <strong>{{ c.endereco }}</strong>
                <span class="chip chip--pequeno">{{ c.via === 'delegacao' ? 'delegação (fixa)' : 'autorizada pela pessoa' }}</span>
                <span class="chip chip--pequeno" :class="c.estado === 'ok' ? 'chip--ok' : 'chip--aviso'">{{ c.estado_legivel }}</span>
                <button v-if="contasGoogle.pode_pendurar && c.ativa" type="button"
                        class="botao botao--pequeno botao--fantasma" @click="tirarCaixa(c)">Tirar</button>
              </div>
              <dl class="cadint__dados">
                <div><dt>Desde</dt><dd>{{ dataHora(c.pendurada_em) }}</dd></div>
                <div><dt>Pendurada por</dt><dd>{{ c.pendurada_por_nome || '—' }}</dd></div>
                <div><dt>Último uso</dt><dd>{{ dataHora(c.ultima_leitura_em) }}</dd></div>
                <div><dt>Permissões</dt><dd>{{ (c.permissoes || []).join(', ') || '—' }}</dd></div>
                <div v-if="c.escopos_faltando && c.escopos_faltando.length"><dt>Falta</dt><dd>reconectar uma vez (contatos, filtros, férias)</dd></div>
                <div v-if="c.removida_em"><dt>Removida</dt><dd>{{ dataHora(c.removida_em) }} · {{ c.removida_por_nome || '—' }}</dd></div>
              </dl>
            </div>
            <div v-if="contasGoogle.agenda" class="cadint__conta">
              <div class="linha cadint__conta-topo">
                <strong>Agenda: {{ contasGoogle.agenda.email || '—' }}</strong>
                <span class="chip chip--pequeno">desde {{ dataHora(contasGoogle.agenda.conectada_em) }}</span>
              </div>
            </div>
            <div v-if="contasGoogle.pode_pendurar && pessoa.mz" class="linha cadint__pendurar">
              <label class="cadint__campo">
                <span class="campo__rotulo">Pendurar caixa @movisat.com.br</span>
                <input v-model="novaCaixa" data-campo="pendurar" class="campo__entrada" type="email"
                       placeholder="financeiro@movisat.com.br" @keydown.enter="pendurarCaixa" />
              </label>
              <button type="button" class="botao botao--primario" :disabled="pendurando || !novaCaixa.trim()"
                      @click="pendurarCaixa">Pendurar caixa</button>
            </div>
          </template>
        </div></section>

        <section v-else class="cartao"><div class="cartao__corpo pilha">
          <dl class="cadint__dados">
            <div><dt>Permissões no FPSL</dt><dd>{{ permissoesFpsl || '—' }}</dd></div>
          </dl>
          <template v-if="pessoa.email">
            <label class="cadint__campo">
              <span class="campo__rotulo">Sistemas</span>
              <textarea id="cadint_sistemas" v-model="ficha.sistemas" class="campo__entrada" rows="3"></textarea>
            </label>
            <label class="cadint__campo">
              <span class="campo__rotulo">E-mails</span>
              <textarea id="cadint_emails" v-model="ficha.emails" class="campo__entrada" rows="3"></textarea>
            </label>
            <div class="linha">
              <button type="button" class="botao botao--primario" :disabled="salvando" @click="salvar('acessos')">Salvar</button>
            </div>
            <p v-if="msg.texto && msg.onde === 'acessos'" class="aviso" :class="msg.erro ? 'aviso--erro' : 'aviso--ok'">{{ msg.texto }}</p>
          </template>
          <div v-if="pessoa.mz" class="linha cadint__rodape">
            <button type="button" class="botao botao--contorno cadint__logs" @click="verLogs(30)">Entradas e saídas</button>
            <button type="button" class="botao botao--contorno" @click="verMaquina">Máquina e ramal</button>
          </div>
        </div></section>
      </template>
    </GavetaCadastro>

    <div v-if="dialogo" class="modal" @click.self="dialogo = null">
      <div class="cadint__caixa" role="dialog" aria-modal="true">
        <h2 class="modal__titulo">
          {{ dialogo.tipo === 'logs' ? 'Entradas e saídas' : 'Máquina e ramal' }} — {{ pessoa?.nome }}
        </h2>
        <p v-if="dialogo.carregando" class="linha fraco"><span class="girando"></span> Carregando…</p>
        <p v-else-if="dialogo.erro" class="aviso aviso--erro">{{ dialogo.erro }}</p>
        <p v-else-if="!dialogo.d.ligada" class="aviso aviso--erro">{{ dialogo.d.motivo || 'MoviZap indisponível' }}</p>
        <template v-else-if="dialogo.tipo === 'logs'">
          <label class="linha pequeno">Período
            <select class="campo__entrada cadint__dias" :value="dialogo.dias" @change="verLogs(+$event.target.value)">
              <option v-for="n in [7, 15, 30, 60, 90]" :key="n" :value="n">Últimos {{ n }} dias</option>
            </select>
          </label>
          <div v-if="dialogo.d.dias.length" class="tabela--rolavel">
            <table class="tabela">
              <thead><tr><th>Dia</th><th>Entrada</th><th>Última atividade</th><th class="cadint__num">Logins</th><th>IP</th></tr></thead>
              <tbody>
                <tr v-for="x in dialogo.d.dias" :key="x.dia">
                  <td>{{ dia(x.dia) }}</td><td>{{ x.entrada || '—' }}</td><td>{{ x.saida || '—' }}</td>
                  <td class="cadint__num">{{ x.logins }}</td><td>{{ x.ip || '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p v-else class="apagado">Nenhum registro no período.</p>
        </template>
        <template v-else>
          <dl v-if="dialogo.d.microsip" class="cadint__dados">
            <div><dt>Ramal</dt><dd>{{ dialogo.d.microsip.ramal || '—' }}</dd></div>
            <div><dt>Máquina</dt><dd>{{ dialogo.d.microsip.maquina || '—' }}</dd></div>
            <div><dt>IP</dt><dd>{{ dialogo.d.microsip.ip || '—' }}</dd></div>
            <div><dt>Versão do agente</dt><dd>{{ dialogo.d.microsip.versao || '—' }}</dd></div>
            <div><dt>Último contato</dt><dd>{{ dialogo.d.microsip.ultimo_contato || '—' }}</dd></div>
          </dl>
          <p v-else class="apagado">Sem agente do MicroSIP.</p>
        </template>
        <div class="modal__acoes">
          <button type="button" class="botao botao--contorno" @click="dialogo = null">Fechar</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.tela__cabecalho { display: flex; align-items: center; justify-content: space-between; gap: var(--e-3); margin-bottom: var(--e-5); flex-wrap: wrap; }
.tela__cabecalho h1 { margin: 0; font-size: var(--txt-xl); }
.cadint__forte { font-weight: var(--peso-forte); }
.cadint__abas { display: flex; gap: var(--e-1); border-bottom: var(--borda-fina) solid var(--borda); }
.cadint__aba {
  border: 0; border-bottom: 2px solid transparent; background: none; cursor: pointer;
  padding: var(--e-2) var(--e-3); font-family: inherit; font-size: var(--txt-md); color: var(--texto-fraco);
}
.cadint__aba--ativa { color: var(--acento-texto); border-bottom-color: var(--acento); font-weight: var(--peso-forte); }
.cadint__dados { display: grid; grid-template-columns: repeat(auto-fit, minmax(11rem, 1fr)); gap: var(--e-3); margin: 0; }
.cadint__dados dt { font-size: var(--txt-xs); color: var(--texto-fraco); text-transform: uppercase; letter-spacing: .04em; }
.cadint__dados dd { margin: 0; }
.cadint__campo { display: flex; flex-direction: column; gap: var(--e-1); }
/* 🆕 09/12 (e-mail E2) */
/* ⚠️ `chip--pequeno` é SCOPED nas telas que a definem: sem esta regra aqui a
   marcação sai sem estilo (a conferência do build não pega, o jsdom também não). */
.chip--pequeno { font-size: var(--txt-xs); padding: 1px 6px; }
.cadint__conta { display: flex; flex-direction: column; gap: var(--e-2); padding: var(--e-2) 0; border-bottom: var(--borda-fina) solid var(--borda); }
.cadint__conta-topo { flex-wrap: wrap; gap: var(--e-2); align-items: center; }
.cadint__pendurar { align-items: flex-end; gap: var(--e-2); flex-wrap: wrap; }
.cadint__salvar, .cadint__logs { white-space: nowrap; }
.cadint__rodape { border-top: var(--borda-fina) solid var(--borda); padding-top: var(--e-3); }
/* O diálogo dos logs leva uma tabela de 5 colunas: o `.modal__caixa` comum
   (teto de 420px) a espremeria. Caixa própria, mais larga, mesma roupa. */
.cadint__caixa {
  width: 100%; max-width: 640px; max-height: 85vh; overflow-y: auto;
  padding: var(--e-5); border: var(--borda-fina) solid var(--borda); border-radius: var(--r-md);
  background: var(--superficie); box-shadow: var(--sombra-2);
}
.cadint__dias { width: auto; }
.cadint__num { text-align: right; font-variant-numeric: tabular-nums; }
.cadint__foto { width: 96px; height: 96px; border-radius: 50%; object-fit: cover; margin-bottom: var(--e-3); }
</style>
