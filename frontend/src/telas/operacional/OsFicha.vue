<script setup>
/* ============================================================================
   OPE_1.1 › A OS (a ficha). 14/12/2026. Campos: raspagem do hControl, 3.2,
   blocos A (Cabeçalho), B (Cliente), C (Veículo), E (Itens), G (Técnicos),
   K (Oficina), I (Checklist), J (Anexos), M (Solução técnica) e H (Histórico).
   Fora, por decisão dele: Obra/Imóvel, retenções, Vendedor, Zona/Partição,
   peso, Locação, Local do serviço e veículo na linha do técnico.

   🔵 Dele, 14/12: as seções RECOLHEM, como no Harmonit, e cada uma tem a sua
   cor; Comodato e Cobrar são FLAG na linha do item; Finalizar pede ciência
   ("depois de finalizado não dá para alterar") com a flag "Enviar OS ao
   Cliente"; Reabrir e Excluir pedem a palavra digitada; todos podem.
   🚨 A regra mora no FPSL interno (`ordem.py`); a tela mostra a recusa dele.
   ============================================================================ */
import { computed, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { codigosPermitidos } from '../../estado/sessao.js'

import { api } from '../../api/cliente.js'
import { interno } from '../../api/fpslInterno.js'
import OsImpressa from './OsImpressa.vue'
import { classeDoStatus, dataHora, din, paraCentavos, prazo, txt } from './osUtil.js'

const props = defineProps({ numero: { type: [Number, String], default: 'nova' } })
const emit = defineEmits(['aberta', 'mudou'])
const router = useRouter()

const CAMPOS = ['tipo_id', 'problema_id', 'prioridade_id', 'situacao_id', 'produto_codigo', 'produto_descricao', 'descricao', 'observacao_interna', 'solucao',
  'cliente_chave', 'cliente_codigo', 'cliente_nome', 'cliente_telefone', 'cep', 'cidade', 'uf', 'endereco', 'numero_end', 'complemento', 'bairro',
  'contato_nome', 'contato_telefone', 'contato_celular', 'contato_email', 'veiculo_id', 'placa', 'veiculo', 'ano', 'cor', 'chassi']
const TIPOS_ANEXO = ['Fotos', 'Vídeo', 'Ordem de Serviço finalizada', 'Assinatura']
const SECOES = ['cab', 'cliente', 'veiculo', 'itens', 'tecnicos', 'equip', 'checklist', 'anexos', 'solucao', 'historico']

const ficha = ref(null)
const form = reactive(Object.fromEntries(CAMPOS.map((c) => [c, null])))
const dom = reactive({ tipo: [], problema: [], prioridade: [], situacao: [], status: [], tecnicos: [] })
const aberta = reactive({ cab: true, cliente: true, veiculo: true, itens: true, tecnicos: true, equip: true, checklist: false, anexos: false, solucao: true, historico: false })
const erro = ref(''); const aviso = ref(''); const ocupado = ref(false)

const nova = computed(() => props.numero === 'nova' || !props.numero)
/* 30/12 (dele: "linkar os itens de OS interno e checklist interno"): da OS para a lista de checklists dela (`OPE_3.1`). */
const veChecklist = computed(() => codigosPermitidos.value.has('OPE_3.1'))
const os = computed(() => (ficha.value ? ficha.value.os : null))
/* 🔵 Dele, 14/12: "não há campo de técnico na OS" -- a Nova OS só mostrava Cabeçalho, Cliente e Veículo.
   Itens, Técnicos (o agendamento) e Equipamentos existem desde a OS em branco: ficam aqui até o Salvar,
   que cria a OS e grava cada um. */
const local = reactive({ itens: [], tecnicos: [], equipamentos: [] })
const totalDe = (itens, so) => itens.filter((i) => !so || i[so]).reduce((s, i) => s + Math.round(Number(i.quantidade) * i.valor_cent), 0)
const dados = computed(() => ficha.value || { itens: local.itens, tecnicos: local.tecnicos, equipamentos: local.equipamentos, anexos: [], checklists: [], historico: [],
  total_cent: totalDe(local.itens), total_cobrar_cent: totalDe(local.itens, 'cobrar') })
const agendamento = computed(() => { const t = dados.value.tecnicos.find((x) => x.responsavel) || dados.value.tecnicos[0]; return t && t.data_inicial ? `${dataHora(t.data_inicial)} · ${t.nome}` : '' })
const travada = computed(() => !!os.value && [4, 18].includes(os.value.status_codigo))
const finalizada = computed(() => !!os.value && os.value.status_codigo === 4)
const excluida = computed(() => !!os.value && os.value.status_codigo === 18)
const nomeDe = (lista, id, campo = 'id') => (lista.find((x) => x[campo] === id) || {}).descricao || ''
/* O cadastro da OS pode ter sido inativado depois: o valor que já está na OS continua aparecendo na lista. */
const opcoes = (qual, id, nome) => (id != null && !dom[qual].some((x) => x.id === id) ? [...dom[qual], { id, descricao: nome || String(id) }] : dom[qual])

function limparAvisos() { erro.value = ''; aviso.value = '' }
function todas(abre) { for (const s of SECOES) aberta[s] = abre }

async function carregarDominios() {
  if (dom.tipo.length) return
  const [tipo, problema, prioridade, situacao, status, tecnicos] = await Promise.all([interno.get('dominio/tipo?ativos=1'), interno.get('dominio/problema?ativos=1'),
    interno.get('dominio/prioridade?ativos=1'), interno.get('dominio/situacao?ativos=1'), interno.get('dominio/status'), interno.get('base/tecnicos')])
  Object.assign(dom, { tipo: tipo.itens, problema: problema.itens, prioridade: prioridade.itens, situacao: situacao.itens, status: status.itens, tecnicos: tecnicos.itens })
}

async function carregar() {
  limparAvisos()
  try {
    await carregarDominios()
    if (nova.value) {
      ficha.value = null
      for (const c of CAMPOS) form[c] = null
      form.prioridade_id = (dom.prioridade.find((p) => p.descricao === 'Normal') || dom.prioridade[0] || {}).id ?? null     // padrão do hControl: Normal
      Object.assign(local, { itens: [], tecnicos: [], equipamentos: [] })
      todas(true); aberta.historico = false; aberta.checklist = false; aberta.anexos = false
      tec.aberto = true                       // o campo do técnico e da data fica à vista na OS em branco
      return
    }
    ficha.value = await interno.get('os/' + props.numero)
    for (const c of CAMPOS) form[c] = ficha.value.os[c]
    tec.aberto = !ficha.value.tecnicos.length && ![4, 18].includes(ficha.value.os.status_codigo)
    ck.modelo = ficha.value.checklist_modelo || ''; ck.envio = null
  } catch (e) { erro.value = txt(e) }
}
watch(() => props.numero, carregar, { immediate: true })

async function agir(f, recado) {
  limparAvisos(); ocupado.value = true
  try { await f(); if (recado) aviso.value = recado; return true } catch (e) { erro.value = txt(e); return false } finally { ocupado.value = false }
}
async function recarregar() { ficha.value = await interno.get('os/' + props.numero); for (const c of CAMPOS) form[c] = ficha.value.os[c]; emit('mudou') }

/* ------------------------------- Salvar ------------------------------- */
const corpoDoForm = () => Object.fromEntries(CAMPOS.map((c) => [c, form[c] === '' ? null : form[c]]))
async function salvar() {
  if (nova.value) {
    await agir(async () => {
      const r = await interno.post('os', corpoDoForm())
      const falhou = []                       // a OS já nasceu: o que não entrar aparece na tela, e a OS abre para completar
      for (const i of local.itens) await interno.post(`os/${r.numero}/item`, { codigo: i.codigo, descricao: i.descricao, tipo: i.tipo, unidade: i.unidade, quantidade: i.quantidade, valor_cent: i.valor_cent, comodato: !!i.comodato, cobrar: !!i.cobrar }).catch((e) => falhou.push(`${i.descricao}: ${txt(e)}`))
      for (const t of local.tecnicos) await interno.post(`os/${r.numero}/tecnico`, { tecnico_id: t.tecnico_id, nome: t.nome, data_inicial: t.data_inicial || '', responsavel: !!t.responsavel }).catch((e) => falhou.push(`${t.nome}: ${txt(e)}`))
      for (const e of local.equipamentos) await interno.post(`os/${r.numero}/equipamento`, { id_aparelho: e.id_aparelho }).catch((x) => falhou.push(`${e.id_aparelho}: ${txt(x)}`))
      emit('mudou'); emit('aberta', r.numero)
      if (falhou.length) throw new Error(`OS ${r.numero} criada, mas não entrou: ` + falhou.join(' · '))
    })
    return
  }
  await agir(async () => { const r = await interno.post(`os/${props.numero}/salvar`, corpoDoForm()); await recarregar(); aviso.value = r.alterados.length ? 'Salvo: ' + r.alterados.join(', ') + '.' : 'Nada mudou.' })
}

/* --------------------- buscas: cliente, veículo, produto --------------------- */
const busca = reactive({ cliente: [], veiculo: [], produto: [], item: [] })
let relogio = null
function procurar(qual, rota) {
  clearTimeout(relogio)
  relogio = setTimeout(async () => { try { busca[qual] = (await interno.get(rota)).itens } catch (e) { erro.value = txt(e) } }, 250)
}
function buscarCliente() { if ((form.cliente_nome || '').trim().length >= 2) procurar('cliente', 'base/clientes?q=' + encodeURIComponent(form.cliente_nome.trim())); else busca.cliente = [] }
function escolherCliente(c) {
  Object.assign(form, { cliente_chave: c.doc, cliente_codigo: c.codigo, cliente_nome: c.nome, cliente_telefone: c.telefone, cep: c.cep, cidade: c.cidade, uf: c.uf,
    endereco: c.endereco, numero_end: c.numero, bairro: c.bairro, contato_celular: form.contato_celular || c.telefone, contato_email: form.contato_email || c.email })
  busca.cliente = []
}
function buscarVeiculo() {
  form.veiculo_id = null
  if (form.cliente_chave) procurar('veiculo', `base/veiculos?doc=${encodeURIComponent(form.cliente_chave)}&q=${encodeURIComponent(form.placa || '')}`)
}
function escolherVeiculo(v) { Object.assign(form, { veiculo_id: v.id, placa: v.ident, veiculo: v.descricao || form.veiculo }); busca.veiculo = [] }
function buscarProduto() {
  form.produto_codigo = null
  if ((form.produto_descricao || '').trim().length >= 2) procurar('produto', 'base/produtos?q=' + encodeURIComponent(form.produto_descricao.trim())); else busca.produto = []
}
function escolherProduto(p) { form.produto_codigo = p.codigo; form.produto_descricao = p.nome; busca.produto = [] }

/* -------------------------------- Itens -------------------------------- */
const item = reactive({ aberto: false, busca: '', codigo: '', descricao: '', tipo: 'produto', unidade: 'UN', quantidade: '1', valor: '', comodato: false, cobrar: false })
function buscarItem() { item.codigo = ''; if (item.busca.trim().length >= 2) procurar('item', 'base/produtos?q=' + encodeURIComponent(item.busca.trim())); else busca.item = [] }
function escolherItem(p) {
  Object.assign(item, { busca: `${p.codigo} · ${p.nome}`, codigo: p.codigo, descricao: p.nome, tipo: p.tipo === 'produto' ? 'produto' : 'servico', unidade: (p.unidade || 'UN').toUpperCase(),
    valor: p.preco_cent != null ? din(p.preco_cent) : '' })
  busca.item = []
}
async function incluirItem() {
  const valor = paraCentavos(item.valor)
  if (!item.codigo) { erro.value = 'Escolha o item na lista.'; return }
  if (valor == null) { erro.value = 'Valor inválido.'; return }
  const ok = nova.value ? (local.itens.push({ id: Date.now(), codigo: item.codigo, descricao: item.descricao, tipo: item.tipo, unidade: item.unidade, quantidade: Number(String(item.quantidade).replace(',', '.')) || 1,
    valor_cent: valor, comodato: item.comodato ? 1 : 0, cobrar: item.cobrar ? 1 : 0, executado_por: null }), true) : await agir(async () => {
    await interno.post(`os/${props.numero}/item`, { codigo: item.codigo, descricao: item.descricao, tipo: item.tipo, unidade: item.unidade, quantidade: item.quantidade, valor_cent: valor, comodato: item.comodato, cobrar: item.cobrar })
    await recarregar()
  })
  if (ok) Object.assign(item, { aberto: false, busca: '', codigo: '', descricao: '', quantidade: '1', valor: '', comodato: false, cobrar: false })
}
const marcarFlag = (i, flag, valor) => (nova.value ? (i[flag] = valor ? 1 : 0) : agir(async () => { await interno.post(`os/${props.numero}/item/${i.id}`, { [flag]: valor }); await recarregar() }))
const tirarItem = (i) => (nova.value ? (local.itens = local.itens.filter((x) => x !== i)) : agir(async () => { await interno.post(`os/${props.numero}/item/${i.id}/tirar`, {}); await recarregar() }))

/* ------------------------------- Técnicos ------------------------------- */
const tec = reactive({ aberto: false, tecnico_id: '', data: '', responsavel: false, reagendando: null, novaData: '' })
async function agendar() {
  const t = dom.tecnicos.find((x) => x.id === tec.tecnico_id)
  if (!t) { erro.value = 'Escolha o técnico.'; return }
  if (nova.value) {
    const resp = tec.responsavel || !local.tecnicos.length
    if (resp) local.tecnicos.forEach((x) => { x.responsavel = 0 })
    local.tecnicos.push({ id: Date.now(), tecnico_id: t.id, nome: t.nome, data_inicial: tec.data || null, data_final: null, status_codigo: 0, status: tec.data ? 'Agendado' : '—', responsavel: resp ? 1 : 0, finalizado: 0 })
    Object.assign(tec, { tecnico_id: '', data: '', responsavel: false }); limparAvisos()
    return
  }
  const ok = await agir(async () => { await interno.post(`os/${props.numero}/tecnico`, { tecnico_id: t.id, nome: t.nome, data_inicial: tec.data, responsavel: tec.responsavel }); await recarregar() })
  if (ok) Object.assign(tec, { aberto: false, tecnico_id: '', data: '', responsavel: false })
}
async function reagendar(t) {
  const ok = await agir(async () => { await interno.post(`os/${props.numero}/tecnico/${t.id}/reagendar`, { data_inicial: tec.novaData }); await recarregar() })
  if (ok) Object.assign(tec, { reagendando: null, novaData: '' })
}
const gestoTecnico = (t, gesto, corpo = {}) => (nova.value ? (local.tecnicos = local.tecnicos.filter((x) => x !== t)) : agir(async () => { await interno.post(`os/${props.numero}/tecnico/${t.id}/${gesto}`, corpo); await recarregar() }))

/* ----------------------------- Equipamentos ----------------------------- */
const eq = reactive({ aberto: false, id_aparelho: '', trocando: null, novo: '' })
async function adicionarEquipamento() {
  if (nova.value) {
    if (!eq.id_aparelho.trim()) { erro.value = 'Falta o Id do equipamento.'; return }
    local.equipamentos.push({ id: Date.now(), id_aparelho: eq.id_aparelho.trim(), placa: form.placa, veiculo: form.veiculo, instalado_em: null, registrado_em: null, status: 'a instalar', contrato: null })
    Object.assign(eq, { aberto: false, id_aparelho: '' }); limparAvisos()
    return
  }
  const ok = await agir(async () => { await interno.post(`os/${props.numero}/equipamento`, { id_aparelho: eq.id_aparelho }); await recarregar() })
  if (ok) Object.assign(eq, { aberto: false, id_aparelho: '' })
}
async function trocarEquipamento(e) {
  const ok = await agir(async () => { await interno.post(`os/${props.numero}/equipamento/${e.id}/trocar`, { id_aparelho: eq.novo }); await recarregar() })
  if (ok) Object.assign(eq, { trocando: null, novo: '' })
}
const gestoEquipamento = (e, gesto) => agir(async () => { await interno.post(`os/${props.numero}/equipamento/${e.id}/${gesto}`, {}); await recarregar() })

/* 🆕 31/12/2026 — dele: "pode ligar o desligado da weso pela oficina da OS interna somente, mas com a caixa de pergunta
   tbm ao confirmar, bem como caixa em caso de erro". Regra dele de 29/12: pergunta com Sim ou Não ao tirar o equipamento
   da oficina; UMA tentativa; "se der erro, deve devolver operador e fim" -- nada tenta de novo sozinho.
   Desinstalar abre a PERGUNTA; o Sim devolve sempre uma CAIXA com o que a WESO respondeu (feito, já estava ou erro).
   Quem decide e fala com a WESO é o FPSL interno (`weso_desativar.py`); aqui só se pergunta e se mostra a resposta. */
const WESO_FEITO = ['desativado', 'ja_desativado']
const WESO_ROTULO = { desativado: 'desativado', ja_desativado: 'já estava desativado', nao: 'não desativar', nao_confirmado: 'conferir', desligado: 'desligada' }
const WESO_TITULO = { desativado: 'Rastreador desativado na WESO', ja_desativado: 'Já estava desativado na WESO', nao_confirmado: 'Não deu para confirmar na WESO' }
const weso = reactive({ pergunta: null, desinstalar: false, resultado: null })
const wesoLigada = computed(() => !!(ficha.value && ficha.value.weso_ligada))
const rotuloWeso = (w) => 'WESO: ' + (WESO_ROTULO[w.resultado] || 'não desativou')
const classeWeso = (w) => (WESO_FEITO.includes(w.resultado) ? 'os__selo--ok' : w.resultado === 'nao' ? '' : 'os__selo--erro')
const podeTentarWeso = (e) => wesoLigada.value && e.status === 'desinstalado' && !!e.weso && !WESO_FEITO.includes(e.weso.resultado)
function pedirDesinstalar(e) {
  if (!wesoLigada.value) return gestoEquipamento(e, 'desinstalar')
  limparAvisos(); Object.assign(weso, { pergunta: e, desinstalar: true, resultado: null })
}
function perguntarWeso(e) { limparAvisos(); Object.assign(weso, { pergunta: e, desinstalar: false, resultado: null }) }
async function responderWeso(resposta) {
  const e = weso.pergunta; const desinstalar = weso.desinstalar
  weso.pergunta = null
  limparAvisos(); ocupado.value = true
  try {
    if (desinstalar) {
      try { await interno.post(`os/${props.numero}/equipamento/${e.id}/desinstalar`, {}) } catch (x) { erro.value = txt(x); return }   // não desinstalou: nada vai à WESO
    }
    let r
    try { r = await interno.post(`os/${props.numero}/equipamento/${e.id}/weso`, { resposta }) } catch (x) {
      r = { resultado: 'erro', frase: (desinstalar ? 'O equipamento foi desinstalado na OS, mas a pergunta da WESO não foi concluída: ' : '') + txt(x) }
    }
    try { await recarregar() } catch (x) { erro.value = txt(x) }
    if (resposta === 'sim') weso.resultado = { ...r, e }
    else if (r.resultado === 'nao') aviso.value = desinstalar ? 'Equipamento desinstalado. Não desativado na WESO.' : 'Não desativado na WESO.'
    else erro.value = r.frase
  } finally { ocupado.value = false }
}

/* -------------------------------- Anexos -------------------------------- */
const anexo = reactive({ tipo: 'Fotos', arquivo: null })
async function anexar() {
  if (!anexo.arquivo) { erro.value = 'Escolha o arquivo.'; return }
  const fd = new FormData(); fd.append('tipo', anexo.tipo); fd.append('arquivo', anexo.arquivo)
  const ok = await agir(async () => { await interno.enviar(`os/${props.numero}/anexo`, fd); await recarregar() })
  if (ok) anexo.arquivo = null
}
async function abrirAnexo(a) {
  await agir(async () => { const b = await interno.blob(`os/${props.numero}/anexo/${a.id}`); const u = URL.createObjectURL(b); window.open(u, '_blank'); setTimeout(() => URL.revokeObjectURL(u), 60000) })
}
const tirarAnexo = (a) => agir(async () => { await interno.post(`os/${props.numero}/anexo/${a.id}/tirar`, {}); await recarregar() })


/* -------------------------- Checklist do técnico --------------------------
   🔵 Dele, 14/12: "dentro da OS o operador clica em gerar link, ele gera e clica em enviar ao técnico, ao fazer isso
   abre a conversa dele do movizap já com o link no corpo de texto"; e os dados do checklist ficam dentro da OS. */
const ck = reactive({ envio: null, motivo: '', imagens: {}, modelo: '' })      // modelo = o TIPO de checklist (as perguntas são por tipo de OS)
const link = computed(() => (ficha.value ? ficha.value.checklist_link : null))
async function pedirEnvio() { ck.envio = await api.post(`/api/operacional/os/${props.numero}/checklist/para-o-tecnico${ck.modelo ? '?modelo=' + encodeURIComponent(ck.modelo) : ''}`, {}) }
const gerarLink = () => agir(async () => { await pedirEnvio(); await recarregar() }, 'Link do checklist gerado.')
const cancelarLink = () => agir(async () => { await interno.post(`os/${props.numero}/checklist/link/cancelar`, {}); ck.envio = null; await recarregar() }, 'Link cancelado.')
async function copiarLink() {
  limparAvisos()
  try { await navigator.clipboard.writeText(ck.envio.link); aviso.value = 'Link copiado.' } catch { erro.value = 'Não deu para copiar sozinho. O link: ' + ck.envio.link }
}
function enviarAoTecnico() {
  limparAvisos()
  if (!ck.envio.telefone) { erro.value = `${ck.envio.tecnico || 'O técnico'} não tem telefone na ficha dele (tela Técnicos). Copie o link e envie por onde ele atende.`; return }
  router.push({ path: '/atendimento', query: { numero: ck.envio.telefone, texto: ck.envio.texto } })
}
async function abrirChecklist() {
  if (!ficha.value) return
  if (link.value && !ck.envio) { try { await pedirEnvio() } catch (e) { erro.value = txt(e) } }
  for (const c of ficha.value.checklists) for (const e of c.etapas) for (const a of [...e.fotos, ...e.assinaturas]) {
    if (ck.imagens[a.id]) continue
    try { ck.imagens[a.id] = URL.createObjectURL(await interno.blob('checklist/arquivo/' + a.id)) } catch { /* a miniatura fica vazia; o Abrir tenta de novo */ }
  }
  // 29/12: os checklists do DataScope daquela OS (só consulta); as miniaturas vêm do arquivo baixado
  for (const d of ficha.value.checklists_datascope || []) for (const x of d.arquivos) {
    const k = 'ds' + d.id + '/' + x.codigo
    if (ck.imagens[k]) continue
    try { ck.imagens[k] = URL.createObjectURL(await interno.blob('checklist/datascope/' + d.id + '/arquivo/' + x.codigo)) } catch { /* a miniatura fica vazia */ }
  }
}
async function abrirArquivoDoChecklist(a) {
  await agir(async () => { const u = ck.imagens[a.id] || URL.createObjectURL(await interno.blob('checklist/arquivo/' + a.id)); window.open(u, '_blank') })
}
async function abrirPdfDoDataScope(d) { await agir(async () => { window.open(URL.createObjectURL(await interno.blob('checklist/datascope/' + d.id + '/pdf')), '_blank') }) }
function abrirImagemDoDataScope(d, x) { const u = ck.imagens['ds' + d.id + '/' + x.codigo]; if (u) window.open(u, '_blank') }
async function estadoDoChecklist(c, estado) {
  const ok = await agir(async () => { await interno.post(`checklist/resposta/${c.id}/estado`, { estado, motivo: estado === 'devolvido' ? ck.motivo : '' }); await recarregar() },
    estado === 'aprovado' ? 'Checklist aprovado.' : 'Checklist devolvido. Gere um link novo para o técnico refazer.')
  if (ok) ck.motivo = ''
}

/* ---------------- Finalizar · Reabrir · Excluir · Enviar · Imprimir ---------------- */
const dlg = reactive({ qual: '', enviar: true, palavra: '', motivo: '' })
const impressa = ref(false)
const destino = computed(() => [form.contato_nome, form.contato_celular || form.contato_telefone, form.contato_email].filter(Boolean).join(' · '))
function abrirDialogo(qual) { limparAvisos(); Object.assign(dlg, { qual, enviar: true, palavra: '', motivo: '' }) }

async function enviar(por) {
  return agir(async () => { const r = await api.post(`/api/operacional/os/${props.numero}/enviar`, { por }); await recarregar(); aviso.value = `OS enviada por ${por === 'whatsapp' ? 'WhatsApp' : 'e-mail'} para ${r.destino}.` })
}
async function confirmarFinalizar() {
  const querEnviar = dlg.enviar
  dlg.qual = ''
  const ok = await agir(async () => {
    await interno.post(`os/${props.numero}/salvar`, corpoDoForm())         // o que estava na tela entra antes de travar
    await interno.post(`os/${props.numero}/finalizar`, { solucao: form.solucao || '' })
    await recarregar()
  }, 'OS finalizada.')
  if (!ok || !querEnviar) return
  /* A flag "Enviar OS ao Cliente": vai pelo que a OS tiver de contato -- celular e e-mail. */
  const feitos = []
  for (const por of [form.contato_celular || form.contato_telefone ? 'whatsapp' : '', form.contato_email ? 'email' : ''].filter(Boolean)) {
    try { const r = await api.post(`/api/operacional/os/${props.numero}/enviar`, { por }); feitos.push(r.destino) } catch (e) { erro.value = 'OS finalizada, mas o envio falhou: ' + txt(e) }
  }
  if (feitos.length) { await recarregar(); aviso.value = 'OS finalizada e enviada para ' + feitos.join(' e ') + '.' } else if (!erro.value) erro.value = 'OS finalizada, mas não foi enviada: a OS não tem celular nem e-mail de contato.'
}
async function confirmarPalavra() {
  const qual = dlg.qual; const motivo = dlg.motivo
  dlg.qual = ''
  await agir(async () => { await interno.post(`os/${props.numero}/${qual}`, { motivo }); await recarregar() }, qual === 'reabrir' ? 'OS reaberta.' : 'OS excluída.')
}

const resumo = computed(() => {
  const f = dados.value; const itens = f.itens
  return {
    cab: [nomeDe(dom.tipo, form.tipo_id) || (os.value && os.value.tipo), nomeDe(dom.problema, form.problema_id) || (os.value && os.value.problema), nomeDe(dom.prioridade, form.prioridade_id),
      nomeDe(dom.situacao, form.situacao_id), os.value && os.value.termo ? 'termo ' + os.value.termo : ''].filter(Boolean).join(' · '),
    cliente: [form.cliente_nome, form.cliente_codigo ? 'cód. ' + form.cliente_codigo : '', [form.cidade, form.uf].filter(Boolean).join('/'), form.contato_nome ? 'contato ' + form.contato_nome : ''].filter(Boolean).join(' · '),
    veiculo: [form.placa, form.veiculo, form.ano, form.cor].filter(Boolean).join(' · '),
    itens: f ? `${itens.length} ${itens.length === 1 ? 'item' : 'itens'} · ${itens.filter((i) => i.comodato).length} em comodato · total a cobrar ${din(f.total_cobrar_cent)}` : '',
    tecnicos: f && f.tecnicos.length ? f.tecnicos.map((t) => [t.nome, t.data_inicial ? dataHora(t.data_inicial) : '', t.status].filter(Boolean).join(' · ')).join(' | ') : 'nenhum técnico',
    equip: f && f.equipamentos.length ? f.equipamentos.map((e) => `${e.id_aparelho} · ${e.status}`).join(' | ') : 'nenhum equipamento',
    checklist: (f.checklists.length ? `${f.checklists.length} resposta(s) · última ${f.checklists[0].estado}` : (link.value ? 'link gerado · aguardando o técnico' : 'nenhum link gerado')) + ((f.checklists_datascope || []).length ? ' · ' + f.checklists_datascope.length + ' do DataScope' : ''),
    anexos: f && f.anexos.length ? `${f.anexos.length} anexo(s)` : 'nenhum anexo',
    solucao: (form.solucao || '').trim() ? (form.solucao || '').trim().slice(0, 90) : 'em branco · obrigatória para finalizar',
    historico: f && f.historico.length ? `${f.historico.length} registros · último ${dataHora(f.historico[0].quando)}, ${f.historico[0].evento}` : '',
  }
})
</script>

<template>
  <section>
    <p v-if="erro" class="aviso aviso--erro os__erro" role="alert">{{ erro }}</p>
    <p v-if="aviso" class="os__ok" role="status">{{ aviso }}</p>

    <div class="os__topo">
      <div>
        <span class="os__numero">{{ nova ? 'Nova OS' : 'OS ' + numero }}</span>
        <template v-if="os">
          <span class="os__selo" :class="classeDoStatus(os.status_codigo)">{{ os.status }}</span>
          <span v-if="prazo(os).classe" class="os__selo" :class="prazo(os).classe">{{ prazo(os).rotulo }}</span>
          <span v-if="os.enviada_em" class="os__selo">enviada ao cliente em {{ dataHora(os.enviada_em) }}</span>
        </template>
        <span v-if="agendamento" class="os__selo os__selo--azul">agendada para {{ agendamento }}</span>
      </div>
      <div class="os__grupo">
        <button type="button" class="botao botao--contorno botao--pequeno" @click="todas(false)">Recolher tudo</button>
        <button type="button" class="botao botao--contorno botao--pequeno" @click="todas(true)">Expandir tudo</button>
      </div>
    </div>

    <!-- A) Cabeçalho -->
    <details class="os__sec" :open="aberta.cab" @toggle="aberta.cab = $event.target.open">
      <summary><span class="os__seta"></span><span class="os__sec-nome">Cabeçalho</span><span class="os__sec-valor">{{ resumo.cab }}</span></summary>
      <fieldset class="os__corpo os__grade" :disabled="travada" style="border:0;margin:0;min-width:0">
        <label class="os__campo">Nº da OS<input :value="nova ? 'automático' : numero" readonly></label>
        <label class="os__campo">Solicitado em<input :value="os ? dataHora(os.solicitado_em) : 'automático'" readonly></label>
        <label class="os__campo">Status<input :value="os ? os.status : 'Nova'" readonly></label>
        <label class="os__campo"><span>Tipo <span class="os__obrigatorio">*</span></span>
          <select v-model="form.tipo_id"><option :value="null" disabled>escolha</option><option v-for="x in opcoes('tipo', os && os.tipo_id, os && os.tipo)" :key="x.id" :value="x.id">{{ x.descricao }}</option></select></label>
        <label class="os__campo"><span>Problema <span class="os__obrigatorio">*</span></span>
          <select v-model="form.problema_id"><option :value="null" disabled>escolha</option><option v-for="x in opcoes('problema', os && os.problema_id, os && os.problema)" :key="x.id" :value="x.id">{{ x.descricao }}</option></select></label>
        <label class="os__campo"><span>Prioridade <span class="os__obrigatorio">*</span></span>
          <select v-model="form.prioridade_id"><option v-for="x in opcoes('prioridade', os && os.prioridade_id, os && os.prioridade)" :key="x.id" :value="x.id">{{ x.descricao }}</option></select></label>
        <label class="os__campo">Previsão de entrega<input :value="os ? dataHora(os.previsao_entrega) : 'pelo SLA da prioridade'" readonly></label>
        <label class="os__campo">Situação
          <select v-model="form.situacao_id"><option :value="null">—</option><option v-for="x in opcoes('situacao', os && os.situacao_id, os && os.situacao)" :key="x.id" :value="x.id">{{ x.descricao }}</option></select></label>
        <label class="os__campo">Termo<input :value="os && os.termo ? os.termo : '—'" readonly></label>
        <label class="os__campo os__campo--inteiro os__busca"><span>Produto / Serviço <span class="os__obrigatorio">*</span></span>
          <input v-model="form.produto_descricao" type="text" placeholder="digite para buscar na base de itens" autocomplete="off" @input="buscarProduto">
          <ul v-if="busca.produto.length" class="os__achados"><li v-for="p in busca.produto" :key="p.codigo"><button type="button" @click="escolherProduto(p)"><span class="os__mono">{{ p.codigo }}</span> · {{ p.nome }}</button></li></ul>
          <span v-if="form.produto_codigo" class="os__fraco">código {{ form.produto_codigo }}</span>
        </label>
        <label class="os__campo os__campo--inteiro">Descrição<textarea v-model="form.descricao" rows="2" maxlength="3000"></textarea></label>
        <label class="os__campo os__campo--inteiro">Observação interna (não sai para o cliente)<textarea v-model="form.observacao_interna" rows="2" maxlength="3000"></textarea></label>
      </fieldset>
    </details>

    <!-- B) Cliente: contato e local de prestação ficam gravados na OS -->
    <details class="os__sec os__sec--cliente" :open="aberta.cliente" @toggle="aberta.cliente = $event.target.open">
      <summary><span class="os__seta"></span><span class="os__sec-nome">Cliente</span><span class="os__sec-valor">{{ resumo.cliente }}</span></summary>
      <fieldset class="os__corpo os__grade" :disabled="travada" style="border:0;margin:0;min-width:0">
        <label class="os__campo">Código<input :value="form.cliente_codigo || '—'" readonly></label>
        <label class="os__campo os__campo--dois os__busca"><span>Cliente <span class="os__obrigatorio">*</span></span>
          <input v-model="form.cliente_nome" type="text" placeholder="nome, código ou documento" autocomplete="off" @input="buscarCliente">
          <ul v-if="busca.cliente.length" class="os__achados"><li v-for="c in busca.cliente" :key="c.codigo"><button type="button" @click="escolherCliente(c)">{{ c.nome }} <span class="os__fraco">· cód. {{ c.codigo }}<template v-if="c.cidade"> · {{ c.cidade }}/{{ c.uf }}</template></span></button></li></ul>
        </label>
        <label class="os__campo">Telefone do cliente<input :value="form.cliente_telefone || '—'" readonly></label>
        <label class="os__campo">CEP<input v-model="form.cep" type="text" maxlength="18"></label>
        <label class="os__campo">Cidade<input v-model="form.cidade" type="text"></label>
        <label class="os__campo">Estado<input v-model="form.uf" type="text" maxlength="2"></label>
        <label class="os__campo os__campo--dois">Endereço<input v-model="form.endereco" type="text"></label>
        <label class="os__campo">Número<input v-model="form.numero_end" type="text"></label>
        <label class="os__campo">Complemento<input v-model="form.complemento" type="text"></label>
        <label class="os__campo">Bairro<input v-model="form.bairro" type="text"></label>
        <label class="os__campo">Contato<input v-model="form.contato_nome" type="text"></label>
        <label class="os__campo">Telefone<input v-model="form.contato_telefone" type="text"></label>
        <label class="os__campo">Celular<input v-model="form.contato_celular" type="text"></label>
        <label class="os__campo">E-mail<input v-model="form.contato_email" type="email"></label>
      </fieldset>
    </details>

    <!-- C) Veículo -->
    <details class="os__sec os__sec--veiculo" :open="aberta.veiculo" @toggle="aberta.veiculo = $event.target.open">
      <summary><span class="os__seta"></span><span class="os__sec-nome">Veículo</span><span class="os__sec-valor">{{ resumo.veiculo }}</span></summary>
      <fieldset class="os__corpo os__grade" :disabled="travada" style="border:0;margin:0;min-width:0">
        <label class="os__campo os__busca">Placa
          <input v-model="form.placa" type="text" autocomplete="off" @input="buscarVeiculo" @focus="buscarVeiculo">
          <ul v-if="busca.veiculo.length" class="os__achados"><li v-for="v in busca.veiculo" :key="v.id"><button type="button" @click="escolherVeiculo(v)"><span class="os__mono">{{ v.ident }}</span> · {{ v.descricao || '—' }}</button></li></ul>
        </label>
        <label class="os__campo os__campo--dois">Veículo<input v-model="form.veiculo" type="text" maxlength="60"></label>
        <label class="os__campo">Ano<input v-model="form.ano" type="text" maxlength="20"></label>
        <label class="os__campo">Cor<input v-model="form.cor" type="text" maxlength="30"></label>
        <label class="os__campo">Chassi<input v-model="form.chassi" type="text" maxlength="60"></label>
      </fieldset>
    </details>

    <template v-if="nova || ficha">
      <!-- E) Itens: Comodato e Cobrar são flags -->
      <details class="os__sec os__sec--itens" :open="aberta.itens" @toggle="aberta.itens = $event.target.open">
        <summary><span class="os__seta"></span><span class="os__sec-nome">Itens</span><span class="os__sec-valor">{{ resumo.itens }}</span>
          <button v-if="!travada" type="button" class="botao botao--contorno botao--pequeno" @click.prevent="item.aberto = !item.aberto; aberta.itens = true"><i class="bi bi-plus-lg" aria-hidden="true"></i> Incluir item</button></summary>
        <form v-if="item.aberto && !travada" class="os__novo" @submit.prevent="incluirItem">
          <label class="os__campo os__busca" style="flex:3 1 280px">Material / Serviço
            <input v-model="item.busca" type="text" placeholder="digite para buscar na base de itens" autocomplete="off" @input="buscarItem">
            <ul v-if="busca.item.length" class="os__achados"><li v-for="p in busca.item" :key="p.codigo"><button type="button" @click="escolherItem(p)"><span class="os__mono">{{ p.codigo }}</span> · {{ p.nome }}</button></li></ul>
          </label>
          <label class="os__campo os__estreito">Qtd.<input v-model="item.quantidade" type="text" inputmode="decimal"></label>
          <label class="os__campo os__estreito">Valor<input v-model="item.valor" type="text" inputmode="decimal" placeholder="0,00"></label>
          <label class="os__marca"><input v-model="item.comodato" type="checkbox"> Comodato</label>
          <label class="os__marca"><input v-model="item.cobrar" type="checkbox"> Cobrar</label>
          <button type="submit" class="botao botao--primario botao--pequeno" :disabled="ocupado">Adicionar</button>
        </form>
        <div class="os__rolavel" style="margin:0">
          <table class="tabela">
            <thead><tr><th>Código</th><th>Descrição</th><th>UN</th><th>Qtd.</th><th>Valor</th><th>Valor total</th><th class="os__centro">Comodato</th><th class="os__centro">Cobrar</th><th>Executado por</th><th></th></tr></thead>
            <tbody>
              <tr v-for="i in dados.itens" :key="i.id">
                <td class="os__mono os__nq">{{ i.codigo }}</td><td>{{ i.descricao }}</td><td>{{ i.unidade }}</td><td>{{ i.quantidade }}</td><td class="os__nq">{{ din(i.valor_cent) }}</td><td class="os__nq">{{ din(Math.round(i.quantidade * i.valor_cent)) }}</td>
                <td class="os__centro"><input type="checkbox" class="os__caixa" :checked="!!i.comodato" :disabled="travada || ocupado" :aria-label="'Comodato: ' + i.descricao" @change="marcarFlag(i, 'comodato', $event.target.checked)"></td>
                <td class="os__centro"><input type="checkbox" class="os__caixa" :checked="!!i.cobrar" :disabled="travada || ocupado" :aria-label="'Cobrar: ' + i.descricao" @change="marcarFlag(i, 'cobrar', $event.target.checked)"></td>
                <td>{{ i.executado_por || '—' }}</td>
                <td><button v-if="!travada" type="button" class="botao botao--contorno botao--pequeno" :disabled="ocupado" @click="tirarItem(i)">Tirar</button></td>
              </tr>
              <tr v-if="!dados.itens.length"><td colspan="10" class="os__fraco">Nenhum item.</td></tr>
            </tbody>
          </table>
        </div>
        <div class="os__total">Total {{ din(dados.total_cent) }} · <strong>Total a cobrar {{ din(dados.total_cobrar_cent) }}</strong></div>
      </details>

      <!-- G) Técnicos -->
      <details class="os__sec os__sec--tecnicos" :open="aberta.tecnicos" @toggle="aberta.tecnicos = $event.target.open">
        <summary><span class="os__seta"></span><span class="os__sec-nome">Técnicos e agendamento</span><span class="os__sec-valor">{{ resumo.tecnicos }}</span>
          <button v-if="!travada" type="button" class="botao botao--contorno botao--pequeno" @click.prevent="tec.aberto = !tec.aberto; aberta.tecnicos = true"><i class="bi bi-plus-lg" aria-hidden="true"></i> Agendar técnico</button></summary>
        <form v-if="tec.aberto && !travada" class="os__novo" @submit.prevent="agendar">
          <label class="os__campo" style="flex:2 1 220px">Técnico<select v-model="tec.tecnico_id"><option value="" disabled>escolha</option><option v-for="t in dom.tecnicos" :key="t.id" :value="t.id">{{ t.nome }}</option></select></label>
          <label class="os__campo">Data inicial<input v-model="tec.data" type="datetime-local"></label>
          <label class="os__marca"><input v-model="tec.responsavel" type="checkbox"> Responsável</label>
          <button type="submit" class="botao botao--primario botao--pequeno" :disabled="ocupado">Adicionar técnico</button>
        </form>
        <div class="os__rolavel" style="margin:0">
          <table class="tabela">
            <thead><tr><th>Nome</th><th>Data inicial</th><th>Data final</th><th>Status</th><th>Responsável</th><th>Finalizado</th><th></th></tr></thead>
            <tbody>
              <tr v-for="t in dados.tecnicos" :key="t.id">
                <td><strong>{{ t.nome }}</strong></td><td class="os__nq">{{ dataHora(t.data_inicial) }}</td><td class="os__nq">{{ dataHora(t.data_final) }}</td>
                <td>
                  <select v-if="!nova && !travada && !t.finalizado" class="campo__entrada campo__entrada--compacto" :value="t.status_codigo" :aria-label="'Status de ' + t.nome" @change="gestoTecnico(t, 'status', { status_codigo: Number($event.target.value) })">
                    <option v-if="!dom.status.some((s) => s.aplica_tecnico && s.codigo === t.status_codigo)" :value="t.status_codigo">{{ t.status || '—' }}</option>
                    <option v-for="s in dom.status.filter((x) => x.aplica_tecnico)" :key="s.codigo" :value="s.codigo">{{ s.descricao }}</option>
                  </select>
                  <span v-else class="os__selo" :class="classeDoStatus(t.status_codigo)">{{ t.status || '—' }}</span>
                </td>
                <td>{{ t.responsavel ? 'sim' : 'não' }}</td><td>{{ t.finalizado ? 'sim' : 'não' }}</td>
                <td class="os__nq">
                  <button v-if="nova" type="button" class="botao botao--contorno botao--pequeno" @click="gestoTecnico(t, 'tirar')">Tirar</button>
                  <template v-else-if="!travada">
                    <template v-if="tec.reagendando === t.id">
                      <input v-model="tec.novaData" type="datetime-local" class="campo__entrada campo__entrada--compacto" :aria-label="'Nova data de ' + t.nome">
                      <button type="button" class="botao botao--primario botao--pequeno" :disabled="ocupado" @click="reagendar(t)">Ok</button>
                      <button type="button" class="botao botao--contorno botao--pequeno" @click="tec.reagendando = null">Cancelar</button>
                    </template>
                    <template v-else>
                      <button type="button" class="botao botao--contorno botao--pequeno" @click="tec.reagendando = t.id; tec.novaData = t.data_inicial || ''">Reagendar</button>
                      <button v-if="!t.finalizado" type="button" class="botao botao--contorno botao--pequeno" :disabled="ocupado" @click="gestoTecnico(t, 'finalizar')">Finalizar técnico</button>
                      <button type="button" class="botao botao--contorno botao--pequeno" :disabled="ocupado" @click="gestoTecnico(t, 'tirar')">Tirar</button>
                    </template>
                  </template>
                </td>
              </tr>
              <tr v-if="!dados.tecnicos.length"><td colspan="7" class="os__fraco">Nenhum técnico.</td></tr>
            </tbody>
          </table>
        </div>
      </details>

      <!-- K) Oficina: equipamentos -->
      <details class="os__sec os__sec--equip" :open="aberta.equip" @toggle="aberta.equip = $event.target.open">
        <summary><span class="os__seta"></span><span class="os__sec-nome">Equipamentos (oficina)</span><span class="os__sec-valor">{{ resumo.equip }}</span>
          <button v-if="!travada" type="button" class="botao botao--contorno botao--pequeno" @click.prevent="eq.aberto = !eq.aberto; aberta.equip = true"><i class="bi bi-plus-lg" aria-hidden="true"></i> Adicionar</button></summary>
        <form v-if="eq.aberto && !travada" class="os__novo" @submit.prevent="adicionarEquipamento">
          <label class="os__campo" style="flex:2 1 220px">Id equipamento<input v-model="eq.id_aparelho" type="text"></label>
          <button type="submit" class="botao botao--primario botao--pequeno" :disabled="ocupado">Adicionar</button>
        </form>
        <div class="os__rolavel" style="margin:0">
          <table class="tabela">
            <thead><tr><th>Id equipamento</th><th>Placa</th><th>Veículo</th><th>Instalado em</th><th>Registrado em</th><th>Status</th><th>Nº contrato</th><th></th></tr></thead>
            <tbody>
              <tr v-for="e in dados.equipamentos" :key="e.id">
                <td class="os__mono">{{ e.id_aparelho }}</td><td>{{ e.placa || '—' }}</td><td>{{ e.veiculo || '—' }}</td><td class="os__nq">{{ dataHora(e.instalado_em) }}</td><td class="os__nq">{{ dataHora(e.registrado_em) }}</td>
                <td><span class="os__selo" :class="{ 'os__selo--ok': e.status === 'instalado' }">{{ e.status }}</span>
                  <span v-if="e.weso" class="os__selo" :class="classeWeso(e.weso)" :title="e.weso.frase">{{ rotuloWeso(e.weso) }}</span></td><td>{{ e.contrato || '—' }}</td>
                <td class="os__nq">
                  <button v-if="nova" type="button" class="botao botao--contorno botao--pequeno" @click="local.equipamentos = local.equipamentos.filter((x) => x !== e)">Tirar</button>
                  <template v-else-if="!travada && e.status !== 'trocado' && e.status !== 'desinstalado'">
                    <template v-if="eq.trocando === e.id">
                      <input v-model="eq.novo" type="text" class="campo__entrada campo__entrada--compacto" placeholder="Id que entra" aria-label="Id do equipamento que entra">
                      <button type="button" class="botao botao--primario botao--pequeno" :disabled="ocupado" @click="trocarEquipamento(e)">Ok</button>
                      <button type="button" class="botao botao--contorno botao--pequeno" @click="eq.trocando = null">Cancelar</button>
                    </template>
                    <template v-else>
                      <button v-if="e.status === 'a instalar'" type="button" class="botao botao--contorno botao--pequeno" :disabled="ocupado" @click="gestoEquipamento(e, 'instalar')">Instalado</button>
                      <button type="button" class="botao botao--contorno botao--pequeno" @click="eq.trocando = e.id; eq.novo = ''">Trocar</button>
                      <button type="button" class="botao botao--contorno botao--pequeno" :disabled="ocupado" @click="pedirDesinstalar(e)">Desinstalar</button>
                    </template>
                  </template>
                  <button v-else-if="podeTentarWeso(e)" type="button" class="botao botao--contorno botao--pequeno" :disabled="ocupado" @click="perguntarWeso(e)">Desativar na WESO</button>
                </td>
              </tr>
              <tr v-if="!dados.equipamentos.length"><td colspan="8" class="os__fraco">Nenhum equipamento.</td></tr>
            </tbody>
          </table>
        </div>
      </details>

      <!-- I) Checklist do técnico: o link desta OS, o envio ao técnico e os DADOS do checklist recebido -->
      <details v-if="!nova && ficha" class="os__sec os__sec--checklist" :open="aberta.checklist" @toggle="aberta.checklist = $event.target.open; if (aberta.checklist) abrirChecklist()">
        <summary><span class="os__seta"></span><span class="os__sec-nome">Checklist interno</span><span class="os__sec-valor">{{ resumo.checklist }}</span>
          <span v-if="link" class="os__selo os__selo--aviso">link vale até {{ dataHora(link.expira_em) }}</span></summary>
        <div class="os__corpo">
          <div v-if="!excluida" class="os__grupo">
            <template v-if="link">
              <span class="os__link">{{ ck.envio ? ck.envio.link : 'link gerado' }}</span>
              <button type="button" class="botao botao--contorno botao--pequeno" :disabled="!ck.envio" @click="copiarLink">Copiar link</button>
              <button type="button" class="botao botao--primario botao--pequeno" :disabled="ocupado || !ck.envio" @click="enviarAoTecnico">Enviar ao técnico</button>
            </template>
            <template v-else>
              <label v-if="(ficha.checklist_modelos || []).length" class="os__campo os__tipo-ck">Tipo de checklist
                <select v-model="ck.modelo" aria-label="Tipo de checklist"><option v-for="m in ficha.checklist_modelos" :key="m.slug" :value="m.slug">{{ m.titulo }}</option></select></label>
              <button type="button" class="botao botao--primario botao--pequeno" :disabled="ocupado" @click="gerarLink">Gerar link</button>
            </template>
            <RouterLink class="botao botao--contorno botao--pequeno" :to="{ path: '/operacional/checklist', query: { os: String(numero) } }">Preencher aqui</RouterLink>
            <button v-if="link" type="button" class="botao botao--contorno botao--pequeno" :disabled="ocupado" @click="cancelarLink">Cancelar link</button>
          </div>
          <p v-if="link" class="os__fraco pequeno os__nota"><template v-if="link.modelo_titulo">Checklist: {{ link.modelo_titulo }} · </template>Gerado por {{ (link.criado_por || '').replace('movizap:', '') }} em {{ dataHora(link.criado_em) }} · {{ link.aberto_em ? 'aberto pelo técnico em ' + dataHora(link.aberto_em) : 'ainda não aberto' }}</p>

          <article v-for="c in ficha.checklists" :key="c.id" class="os__ck">
            <header class="os__ck-topo">
              <strong>Checklist nº {{ c.id }}<template v-if="c.modelo_titulo"> · {{ c.modelo_titulo }}</template></strong>
              <span class="os__selo" :class="{ 'os__selo--ok': c.estado === 'aprovado', 'os__selo--erro': c.estado === 'devolvido', 'os__selo--azul': c.estado === 'recebido' }">{{ c.estado }}</span>
              <span class="os__fraco pequeno">{{ c.tecnico }} · {{ c.origem === 'link' ? 'pelo link' : 'preenchido por ' + (c.por || '').replace('movizap:', '') }} · início {{ dataHora(c.iniciado_em) }} · envio {{ dataHora(c.enviado_em) }}</span>
            </header>
            <div v-if="c.estado === 'recebido' && !excluida" class="os__grupo os__ck-acoes">
              <button type="button" class="botao botao--primario botao--pequeno" :disabled="ocupado" @click="estadoDoChecklist(c, 'aprovado')">Aprovar</button>
              <input v-model="ck.motivo" type="text" class="campo__entrada campo__entrada--compacto" placeholder="motivo da devolução" aria-label="Motivo da devolução">
              <button type="button" class="botao botao--contorno botao--pequeno" :disabled="ocupado || !ck.motivo.trim()" @click="estadoDoChecklist(c, 'devolvido')">Devolver ao técnico</button>
            </div>
            <p v-else-if="c.estado_por" class="os__fraco pequeno os__nota">{{ c.estado }} por {{ (c.estado_por || '').replace('movizap:', '') }} em {{ dataHora(c.estado_em) }}<template v-if="c.estado_motivo"> · {{ c.estado_motivo }}</template></p>
            <table class="tabela os__ck-tabela">
              <tbody>
                <template v-for="(e, n) in c.etapas" :key="e.titulo">
                  <tr class="os__grupo-linha"><td colspan="2">{{ n + 1 }} · {{ e.titulo }}</td></tr>
                  <tr v-for="v in e.valores" :key="v.rotulo"><td class="os__ck-rotulo">{{ v.rotulo }}</td><td>{{ v.valor }}</td></tr>
                  <tr v-if="e.fotos.length || e.assinaturas.length"><td colspan="2">
                    <div class="os__fotos">
                      <figure v-for="a in [...e.fotos, ...e.assinaturas]" :key="a.id">
                        <button type="button" class="os__foto" :aria-label="'Abrir: ' + a.rotulo" @click="abrirArquivoDoChecklist(a)"><img v-if="ck.imagens[a.id]" :src="ck.imagens[a.id]" :alt="a.rotulo"><span v-else>…</span></button>
                        <figcaption>{{ a.rotulo }}</figcaption>
                      </figure>
                    </div></td></tr>
                </template>
              </tbody>
            </table>
          </article>
          <article v-for="d in ficha.checklists_datascope || []" :key="'ds' + d.id" class="os__ck">
            <header class="os__ck-topo">
              <strong>Checklist nº {{ d.id }} · {{ d.tipo }}</strong>
              <span class="os__selo os__selo--azul">DataScope</span>
              <span class="os__selo">{{ d.estado }}</span>
              <span class="os__fraco pequeno">{{ d.tecnico }} · envio {{ dataHora(d.enviado_em) }}</span>
              <button v-if="d.tem_pdf" type="button" class="botao botao--contorno botao--pequeno" :disabled="ocupado" @click="abrirPdfDoDataScope(d)">PDF</button>
            </header>
            <table class="tabela os__ck-tabela">
              <tbody>
                <tr v-for="(c, i) in d.campos" :key="i"><td class="os__ck-rotulo">{{ c.pergunta }}</td><td>{{ c.valor }}</td></tr>
                <tr v-if="d.arquivos.length"><td colspan="2">
                  <div class="os__fotos">
                    <figure v-for="x in d.arquivos" :key="x.codigo">
                      <button type="button" class="os__foto" :aria-label="'Abrir: ' + x.pergunta" @click="abrirImagemDoDataScope(d, x)"><img v-if="ck.imagens['ds' + d.id + '/' + x.codigo]" :src="ck.imagens['ds' + d.id + '/' + x.codigo]" :alt="x.pergunta"><span v-else>…</span></button>
                      <figcaption>{{ x.pergunta }}</figcaption>
                    </figure>
                  </div></td></tr>
              </tbody>
            </table>
          </article>
          <p v-if="!ficha.checklists.length && !(ficha.checklists_datascope || []).length" class="os__fraco os__nota">Nenhuma resposta recebida para esta OS.</p>
          <p v-else-if="veChecklist" class="os__nota"><RouterLink :to="{ path: '/operacional/checklist', query: { ver: props.numero } }">Abrir na lista de checklists</RouterLink></p>
        </div>
      </details>

      <!-- J) Anexos -->
      <details v-if="!nova && ficha" class="os__sec os__sec--anexos" :open="aberta.anexos" @toggle="aberta.anexos = $event.target.open">
        <summary><span class="os__seta"></span><span class="os__sec-nome">Anexos</span><span class="os__sec-valor">{{ resumo.anexos }}</span></summary>
        <form v-if="!excluida" class="os__novo" @submit.prevent="anexar">
          <label class="os__campo">Tipo<select v-model="anexo.tipo"><option v-for="t in TIPOS_ANEXO" :key="t">{{ t }}</option></select></label>
          <label class="os__campo" style="flex:2 1 260px">Arquivo<input type="file" @change="anexo.arquivo = $event.target.files[0] || null"></label>
          <button type="submit" class="botao botao--primario botao--pequeno" :disabled="ocupado">Anexar</button>
        </form>
        <div class="os__corpo">
          <table v-if="ficha.anexos.length" class="tabela">
            <thead><tr><th>Tipo</th><th>Arquivo</th><th>Incluído em</th><th>Por</th><th></th></tr></thead>
            <tbody><tr v-for="a in ficha.anexos" :key="a.id"><td>{{ a.tipo }}</td><td>{{ a.nome }}</td><td class="os__nq">{{ dataHora(a.criado_em) }}</td><td>{{ (a.por || '').replace('movizap:', '') }}</td>
              <td class="os__nq"><button type="button" class="botao botao--contorno botao--pequeno" @click="abrirAnexo(a)">Abrir</button>
                <button v-if="!travada" type="button" class="botao botao--contorno botao--pequeno" :disabled="ocupado" @click="tirarAnexo(a)">Tirar</button></td></tr></tbody>
          </table>
          <span v-else class="os__fraco">Nenhum anexo.</span>
        </div>
      </details>
    </template>

    <!-- M) Solução técnica -->
    <details class="os__sec os__sec--solucao" :open="aberta.solucao" @toggle="aberta.solucao = $event.target.open">
      <summary><span class="os__seta"></span><span class="os__sec-nome">Solução técnica</span><span class="os__sec-valor">{{ resumo.solucao }}</span></summary>
      <div class="os__corpo"><label class="os__campo"><span class="os__fraco">Obrigatória para finalizar</span><textarea v-model="form.solucao" rows="3" maxlength="2000" :disabled="travada" aria-label="Solução técnica"></textarea></label></div>
    </details>

    <!-- H) Histórico -->
    <details v-if="ficha" class="os__sec os__sec--historico" :open="aberta.historico" @toggle="aberta.historico = $event.target.open">
      <summary><span class="os__seta"></span><span class="os__sec-nome">Histórico</span><span class="os__sec-valor">{{ resumo.historico }}</span></summary>
      <div class="os__corpo os__historico">
        <div v-for="(h, i) in ficha.historico" :key="i">{{ dataHora(h.quando) }} · <strong>{{ h.evento }}</strong> · {{ (h.autor || '').replace('movizap:', '') }}
          <template v-if="h.de != null || h.para != null"> · {{ h.de ?? '—' }} → {{ h.para ?? '—' }}</template><template v-if="h.detalhe"> · {{ h.detalhe }}</template></div>
      </div>
    </details>

    <div class="os__acoes">
      <button v-if="!travada" type="button" class="botao botao--primario" :disabled="ocupado" @click="salvar">Salvar</button>
      <template v-if="!nova && ficha">
        <button v-if="!travada" type="button" class="botao botao--contorno" :disabled="ocupado" @click="abrirDialogo('finalizar')">Finalizar</button>
        <button v-if="finalizada" type="button" class="botao botao--contorno" :disabled="ocupado" @click="abrirDialogo('reabrir')">Reabrir</button>
        <span class="os__espaco"></span>
        <button type="button" class="botao botao--contorno" @click="impressa = true">Imprimir</button>
        <button v-if="!excluida" type="button" class="botao botao--contorno" :disabled="ocupado" title="Envia a OS para o celular do contato gravado na OS" @click="enviar('whatsapp')">Enviar por WhatsApp</button>
        <button v-if="!excluida" type="button" class="botao botao--contorno" :disabled="ocupado" title="Envia a OS para o e-mail do contato gravado na OS" @click="enviar('email')">Enviar por e-mail</button>
        <button v-if="!excluida" type="button" class="botao botao--perigo" :disabled="ocupado" @click="abrirDialogo('excluir')">Excluir</button>
      </template>
    </div>

    <!-- Finalizar: só a ciência, com a flag de envio -->
    <div v-if="dlg.qual === 'finalizar'" class="os__fundo" role="dialog" aria-modal="true" aria-label="Finalizar a OS">
      <div class="os__dialogo">
        <h2>Finalizar a OS {{ numero }}</h2>
        <div class="os__dialogo-corpo">
          Depois de finalizada, a OS não pode mais ser alterada.
          <label class="os__ciencia"><input v-model="dlg.enviar" type="checkbox" class="os__caixa"> Enviar OS ao Cliente</label>
          <p class="os__ciencia-nota">A OS e o checklist do técnico vão para o contato gravado na OS: {{ destino || 'sem contato gravado' }}</p>
        </div>
        <div class="os__dialogo-rodape">
          <button type="button" class="botao botao--contorno" @click="dlg.qual = ''">Cancelar</button>
          <button type="button" class="botao botao--primario" @click="confirmarFinalizar">Ok</button>
        </div>
      </div>
    </div>

    <!-- Reabrir e Excluir: digitar a palavra -->
    <div v-if="dlg.qual === 'reabrir' || dlg.qual === 'excluir'" class="os__fundo" role="dialog" aria-modal="true" :aria-label="(dlg.qual === 'reabrir' ? 'Reabrir' : 'Excluir') + ' a OS'">
      <div class="os__dialogo">
        <h2>{{ dlg.qual === 'reabrir' ? 'Reabrir' : 'Excluir' }} a OS {{ numero }}</h2>
        <div class="os__dialogo-corpo">
          <label class="os__campo">Para confirmar, digite {{ dlg.qual === 'reabrir' ? 'REABRIR' : 'EXCLUIR' }}<input v-model="dlg.palavra" type="text" autocomplete="off"></label>
          <label class="os__campo" style="margin-top:12px">Motivo<input v-model="dlg.motivo" type="text"></label>
        </div>
        <div class="os__dialogo-rodape">
          <button type="button" class="botao botao--contorno" @click="dlg.qual = ''">Cancelar</button>
          <button type="button" class="botao botao--primario" :disabled="dlg.palavra.trim() !== (dlg.qual === 'reabrir' ? 'REABRIR' : 'EXCLUIR') || !dlg.motivo.trim()" @click="confirmarPalavra">Confirmar</button>
        </div>
      </div>
    </div>

    <!-- 31/12: a pergunta da WESO ao tirar o equipamento da oficina -->
    <div v-if="weso.pergunta" class="os__fundo" role="dialog" aria-modal="true" aria-label="Desativar na WESO">
      <div class="os__dialogo">
        <h2>Desativar este rastreador na WESO?</h2>
        <div class="os__dialogo-corpo">
          <p class="os__weso-linha"><b>Placa</b> {{ weso.pergunta.placa || form.placa || '—' }}</p>
          <p class="os__weso-linha"><b>Nº de série</b> <span class="os__mono">{{ weso.pergunta.id_aparelho }}</span></p>
          <p class="os__weso-linha"><b>Cliente</b> {{ form.cliente_nome || '—' }}</p>
          <p class="os__weso-nota">{{ weso.desinstalar ? 'O equipamento sai da oficina desta OS nas duas respostas.' : 'O equipamento já foi desinstalado nesta OS.' }} Com Sim, o rastreador volta ao estoque na WESO e o veículo para de transmitir.</p>
        </div>
        <div class="os__dialogo-rodape os__weso-rodape">
          <button type="button" class="botao botao--contorno" @click="weso.pergunta = null">Cancelar</button>
          <button type="button" class="botao botao--contorno" @click="responderWeso('nao')">{{ weso.desinstalar ? 'Não, só desinstalar' : 'Não' }}</button>
          <button type="button" class="botao botao--primario" @click="responderWeso('sim')">Sim, desativar</button>
        </div>
      </div>
    </div>

    <!-- 31/12: o que a WESO respondeu ao Sim -- feito, já estava ou erro. Nada tenta de novo sozinho. -->
    <div v-if="weso.resultado" class="os__fundo" role="alertdialog" aria-modal="true" aria-label="Resposta da WESO">
      <div class="os__dialogo">
        <h2>{{ WESO_TITULO[weso.resultado.resultado] || 'A WESO não desativou o rastreador' }}</h2>
        <div class="os__dialogo-corpo">
          <p :class="WESO_FEITO.includes(weso.resultado.resultado) ? 'os__weso-frase' : 'os__weso-frase os__weso-frase--erro'">{{ weso.resultado.frase }}</p>
          <p class="os__weso-linha"><b>Placa</b> {{ weso.resultado.e.placa || form.placa || '—' }} · <b>Nº de série</b> <span class="os__mono">{{ weso.resultado.e.id_aparelho }}</span></p>
        </div>
        <div class="os__dialogo-rodape">
          <button v-if="weso.resultado.resultado === 'erro'" type="button" class="botao botao--contorno" :disabled="ocupado" @click="perguntarWeso(weso.resultado.e)">Tentar de novo</button>
          <button type="button" class="botao botao--primario" @click="weso.resultado = null">Fechar</button>
        </div>
      </div>
    </div>

    <OsImpressa v-if="impressa && ficha" :ficha="ficha" @fechar="impressa = false" />
  </section>
</template>

<style scoped src="./os.css"></style>
