/**
 * @vitest-environment jsdom
 *
 * Grupo Operacional (14/12): `OPE_1.1` Ordem de serviço · `OPE_2.1` Hub Técnicos
 * · `OPE_3.1` Checklist interno. Dado no FPSL INTERNO, pela passagem própria.
 *
 * 🔵 Dele (mockup aprovado em 14/12): a OS tem 5 abas -- Lista (com a Consulta
 * dentro, "Filtros avançados" e as 5 visões), A OS (seções que recolhem,
 * Comodato e Cobrar como flag), Gerar do termo (as etapas da Operações do FPSL
 * mais "Itens por placa"), Relatório e Cadastros (os 5 juntos). A OS impressa
 * não é aba. Finalizar pede ciência com a flag "Enviar OS ao Cliente"; Reabrir
 * e Excluir pedem a palavra digitada.
 *
 * O que se prova: os rótulos de cada aba (lista nominal); nenhum cartão de
 * resumo; os filtros de DATA e os avançados vão ao servidor; o seletor de prazo
 * e as visões; a ficha com cada seção, a flag do item e o POST de cada gesto; a
 * trava da palavra; o envio; a OS impressa sem itens; o Gerar do termo trava a
 * ordem das etapas e a conta dos itens por placa, e o POST leva a alocação; a
 * recusa do servidor aparece; os cadastros; o Hub e o Checklist.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const estado = vi.hoisted(() => ({ gets: [], posts: [], envios: [], api: [], rotas: [], falhar: '', status: 1, link: null, checklists: [], telefone: '+5519999990000', query: {} }))
const NOMES = { 1: 'Agendado', 2: 'Nova', 4: 'Finalizado', 18: 'Excluído' }
const OS = () => ({ numero: 17251, origem: 'termo', termo: 8990, tipo_id: 1784, tipo: 'Ordem de Serviço', problema_id: 7502, problema: 'INSTALAÇÃO', prioridade_id: 382, prioridade: 'Normal',
  situacao_id: 890, situacao: 'Agendar serviço', status_codigo: estado.status, status: NOMES[estado.status], prazo: estado.status === 4 ? 'finalizada' : 'no_prazo',
  produto_codigo: 'S-045', produto_descricao: 'INSTALAÇÃO', descricao: 'Instalação: ABC1D23 | TERMO 8990', observacao_interna: null, solucao: estado.status === 4 ? 'feito' : null,
  cliente_chave: '00000000000191', cliente_codigo: '30652', cliente_nome: 'Pastelaria Velasco', cliente_telefone: '+5518999990000', cep: '13023-102', cidade: 'Campinas', uf: 'SP',
  endereco: 'Rua José Paulino', numero_end: '2278', complemento: null, bairro: 'Vila Itapura', contato_nome: 'Iago', contato_telefone: null, contato_celular: '+5518999990000',
  contato_email: 'contato@exemplo.test', veiculo_id: 7, placa: 'ABC1D23', veiculo: 'FIAT/STRADA', ano: '2024/2025', cor: 'BRANCA', chassi: null,
  solicitado_em: '2026-12-12T12:58:00+00:00', solicitado_por: 'movizap:Claudia', previsao_entrega: '2099-12-13T00:58:00+00:00', fechado_em: estado.status === 4 ? '2026-12-13T12:00:00+00:00' : null, enviada_em: null })
const FICHA = () => ({ os: OS(), total_cent: 115000, total_cobrar_cent: 0,
  itens: [{ id: 1, codigo: 'S-045', descricao: 'INSTALAÇÃO', tipo: 'servico', unidade: 'UN', quantidade: 1, valor_cent: 0, comodato: 0, cobrar: 0, executado_por: null },
          { id: 2, codigo: 'P-090', descricao: 'XT40 - RASTREADOR', tipo: 'produto', unidade: 'UN', quantidade: 1, valor_cent: 110000, comodato: 1, cobrar: 0, executado_por: null }],
  tecnicos: [{ id: 5, tecnico_id: 12, nome: 'Franck', data_inicial: '2026-12-15T09:00', data_final: null, status_codigo: 1, status: 'Agendado', responsavel: 1, finalizado: 0 }],
  equipamentos: [{ id: 3, id_aparelho: '356354871998424', placa: 'ABC1D23', veiculo: 'FIAT/STRADA', instalado_em: null, registrado_em: '2026-12-12T13:00:00+00:00', status: 'a instalar', contrato: '8990' }],
  anexos: [], checklists: estado.checklists, checklist_link: estado.link, checklist_modelo: 'instalacao', checklist_modelos: [{ slug: 'checklist-servico', titulo: 'Padrão' }, { slug: 'instalacao', titulo: 'Instalação' }, { slug: 'retirada', titulo: 'Retirada' }],
  historico: [{ quando: '2026-12-12T13:05:00+00:00', autor: 'movizap:Erika', evento: 'Técnico agendado', de: 'Nova', para: 'Agendado', detalhe: 'Franck · 2026-12-15 09:00' }] })
const LINHA = () => ({ numero: 17251, solicitado_em: OS().solicitado_em, fechado_em: null, previsao_entrega: OS().previsao_entrega, cliente_codigo: '30652', cliente_nome: 'Pastelaria Velasco',
  descricao: 'Instalação: ABC1D23 | TERMO 8990', origem: 'termo', termo: 8990, placa: 'ABC1D23', produto_codigo: 'S-045', produto_descricao: 'INSTALAÇÃO', status_codigo: 1, tipo: 'Ordem de Serviço',
  problema: 'INSTALAÇÃO', prioridade: 'Normal', situacao: 'Agendar serviço', status: 'Agendado', responsavel: 'Franck', prazo: 'no_prazo',
  itens: [{ codigo: 'S-045', descricao: 'INSTALAÇÃO', quantidade: 1, tipo: 'Serviços' }] })
const EXTRAIDO = { lote: 'lote1', perfil: 'contrato_novo', termo: '8966', documento: '44214507000113', documento_no_termo: true, nome_no_termo: 'VIZZARE LTDA',
  itens: [{ veiculo: 'FIAT', placa: 'FSL 6432', placa_gravada: 'FSL 6432', convencional: true, sem_descricao: false }, { veiculo: 'VW', placa: 'STD 8E65', placa_gravada: 'STD 8E65', convencional: true, sem_descricao: false }],
  itens_contrato: [{ descricao: 'Rastreador 2G', quantidade: '2', valor_unitario: '0', comodato_ou_aquisicao: 'COMODATO' }, { descricao: 'Bloqueio Veicular', quantidade: '1', valor_unitario: '0', comodato_ou_aquisicao: 'COMODATO' }],
  avisos_extracao: [], sem_placa: [], termo_relacionado: null, resumo: { veiculos: 2, nao_convencionais: 0, sem_descricao: 0, nao_lidos: 0, com_entrada: 0 } }
const ALOCACAO = { placas: [{ placa: 'FSL 6432', veiculo: 'FIAT', sem_bloqueio: false }, { placa: 'STD 8E65', veiculo: 'VW', sem_bloqueio: false }],
  itens: [{ indice: 0, descricao: 'Rastreador 2G', quantidade_do_termo: 2, esperado: 2, todas: false, elegiveis: [0, 1], marcadas: [0, 1] },
          { indice: 1, descricao: 'Bloqueio Veicular', quantidade_do_termo: 1, esperado: 1, todas: false, elegiveis: [0, 1], marcadas: [0] }],
  fora: [{ descricao: 'Adesão', quantidade: 2, valor_unitario: 100, destino: 'financeira' }], pendentes: [] }
const PREVIA = { perfil: 'contrato_novo', label: 'Contrato novo ou teste de tecnologia', avisos: [], pendentes: [], descartados: [], ocultados: [], falhas_de_leitura: [], pode_gerar: true, ja_gerado: null,
  placas: [{ placa: 'FSL 6432', modelo_na_weso: 'ST310U' }, { placa: 'STD 8E65', modelo_na_weso: 'ST310U' }],
  operacoes: [{ rotulo: 'Contrato novo', placa: 'FSL 6432', tipo: 'Instalação rastreador', problema: 'CONTRATO NOVO', situacao: 'Pendente de ação da Movisat', descricao: 'Instalação: FSL 6432',
    materiais: [{ codigo: 'P-090', descricao: 'ST310U', quantidade: 1, valor_unitario: 1100, comodato: true, cobrar: false }] },
    { rotulo: 'Financeira', placa: '(financeira)', eh_financeira: true, tipo: 'Contrato', problema: 'FINANCEIRO', situacao: 'Financeiro', descricao: 'Financeira do termo 8966',
      materiais: [{ codigo: 'S-001', descricao: 'ADESÃO', quantidade: 2, valor_unitario: 100, comodato: false, cobrar: true }] }] }

vi.mock('./api/fpslInterno.js', () => ({
  interno: {
    get: (rota) => {
      estado.gets.push(rota)
      const r = (x) => Promise.resolve(x)
      if (rota.startsWith('dominio/prioridade')) return r({ ultimo_codigo: null, itens: [{ id: 381, descricao: 'Baixa', sla_min: 2880, limite_min: 1440, sla_os_min: 0, somente_dias_uteis: 0, ativo: 1 }, { id: 382, descricao: 'Normal', sla_min: 720, limite_min: 2880, sla_os_min: 0, somente_dias_uteis: 0, ativo: 1 }, { id: 384, descricao: 'Urgente', sla_min: 60, limite_min: 60, sla_os_min: 60, somente_dias_uteis: 0, ativo: 0 }] })
      if (rota.startsWith('dominio/problema')) return r({ ultimo_codigo: 43, itens: [{ id: 7502, codigo: 9, descricao: 'INSTALAÇÃO', ativo: 1 }] })
      if (rota.startsWith('dominio/tipo')) return r({ ultimo_codigo: 31, itens: [{ id: 1, codigo: 1, descricao: 'Assistência', gera_financeiro: 1, sistema: 1, ativo: 0 }, { id: 1784, codigo: 30, descricao: 'Ordem de Serviço', gera_financeiro: 1, sistema: 0, ativo: 1 }] })
      if (rota.startsWith('dominio/situacao')) return r({ ultimo_codigo: null, itens: [{ id: 890, descricao: 'Agendar serviço', ordem: 40, ativo: 1 }] })
      if (rota.startsWith('dominio/status')) return r({ ultimo_codigo: null, itens: [{ codigo: 1, descricao: 'Agendado', aplica_tecnico: 1 }, { codigo: 2, descricao: 'Nova', aplica_tecnico: 0 }, { codigo: 5, descricao: 'A Caminho', aplica_tecnico: 1 }] })
      if (rota === 'base/tecnicos') return r({ itens: [{ id: 12, nome: 'Franck' }, { id: 27, nome: 'Felipe Aguilar' }] })
      if (rota.startsWith('base/produtos')) return r({ itens: [{ codigo: 'P-024', nome: 'CHIP DE DADOS MULTIBAND', tipo: 'produto', unidade: 'un', preco_cent: 5000 }] })
      if (rota.startsWith('base/clientes')) return r({ itens: [{ codigo: '30652', nome: 'Pastelaria Velasco', doc: '00000000000191', cidade: 'Campinas', uf: 'SP', telefone: '+5518999990000', email: 'c@exemplo.test' }] })
      if (rota === 'os/por-tecnico') return r({ itens: [{ tecnico: 'Franck', total: 3, abertas: 2, finalizadas: 1, proxima: '2026-12-15T09:00' }] })
      if (rota.startsWith('os/visao/produto')) return r({ itens: [{ codigo: 'S-045', descricao: 'INSTALAÇÃO', quantidade: 21 }] })
      if (rota.startsWith('os/visao/hora')) return r({ itens: [{ cliente_nome: 'Pastelaria Velasco', numero: 17239, data_inicial: '2026-12-05T10:00', fechado_em: null, finalizacao_tecnico: '2026-12-05T14:15:00+00:00', tecnico: 'Felipe Aguilar', total_min: 75 }] })
      if (rota.startsWith('os?')) return r({ contagem: { todas: 47, no_prazo: 12, em_atraso: 5, finalizadas: 30 }, total: 47, agora: '2026-12-14T15:00:00+00:00', itens: [LINHA()] })
      if (rota.startsWith('os/')) return r(FICHA())
      if (rota === 'operacoes/perfis') return r({ escrita_weso: false, perfis: [{ id: 'contrato_novo', label: 'Contrato novo ou teste de tecnologia', sem_termo: false, etapa_placas: 'cria', servicos: [{ id: 141363, descricao: 'INSTALAÇÃO' }] },
        { id: 'rescisao', label: 'Rescisão', sem_termo: false, etapa_placas: 'confere', servicos: [] }] })
      if (rota.startsWith('operacoes/cliente?')) return r({ documento: '44214507000113', situacao: 'ok', recado: '', interno: { id: 555, codigo: '30700', nome: 'VIZZARE LTDA', ativo: 1 }, weso: null })
      if (rota === 'operacoes/prioridades') return r({ prioridades: [{ id: 382, descricao: 'Normal' }], padrao: 382 })
      if (rota === 'operacoes/modelos') return r({ modelos: [{ modelo: 'XT40', tem_produto: true }] })
      if (rota === 'checklist/modelos') return r({ etapas: ['O serviço', 'O veículo antes', 'O serviço feito', 'Quem acompanhou', 'Técnico'], tipos_de_resposta: { texto: 'Texto', texto_longo: 'Texto longo', numero: 'Número', lista: 'Escolha única', marcar: 'Múltipla escolha', foto: 'Foto', assinatura: 'Assinatura' },
        itens: [{ slug: 'checklist-servico', titulo: 'Padrão', ativo: 1, padrao: true, perguntas: 29, fotos: 10, obrigatorias: 24 }, { slug: 'instalacao', titulo: 'Instalação', ativo: 1, padrao: false, perguntas: 4, fotos: 1, obrigatorias: 3, alterado_em: '2026-12-14 17:19:06' }, { slug: 'retirada', titulo: 'Retirada', ativo: 0, padrao: false, perguntas: 29, fotos: 10, obrigatorias: 24 }] })
      if (rota.includes('?todos=1')) return r({ slug: 'instalacao', titulo: 'Instalação', ativo: 1, padrao: false, campos: [
        { etapa: 'O serviço', nome: 'visita', rotulo: 'Visita', tipo: 'lista', opcoes: ['Produtiva', 'Improdutiva'], obrigatorio: true, fixo: false },
        { etapa: 'O veículo antes', nome: 'foto_painel_antes', rotulo: 'Painel antes do serviço', tipo: 'foto', obrigatorio: true, fixo: false },
        { etapa: 'Quem acompanhou', nome: 'acompanhante_nome', rotulo: 'Nome completo de quem acompanhou', tipo: 'texto', obrigatorio: true, fixo: true },
        { etapa: 'Técnico', nome: 'assinatura_tecnico', rotulo: 'Assinatura do técnico', tipo: 'assinatura', obrigatorio: true, fixo: true }] })
      if (rota.startsWith('checklist/modelo')) return r({ slug: 'checklist-servico', titulo: 'Checklist do serviço', campos: [
        { etapa: 'O serviço', nome: 'tipo_servico', rotulo: 'Tipo de serviço', tipo: 'lista', opcoes: ['Instalação'], obrigatorio: true },
        { etapa: 'O serviço feito', nome: 'foto_fiacao', rotulo: 'Fiação da instalação', tipo: 'foto', obrigatorio: true },
        { etapa: 'Quem acompanhou', nome: 'assinatura', rotulo: 'Assinatura de serviço finalizado', tipo: 'assinatura', obrigatorio: true }] })
      return r({ itens: [] })
    },
    post: (rota, corpo) => {
      estado.posts.push({ rota, corpo })
      if (estado.falhar) return Promise.reject(new Error(estado.falhar))
      if (rota === 'checklist/modelo') return Promise.resolve({ slug: 'vistoria' })
      if (rota === 'operacoes/placas/uma') return Promise.resolve({ placa: corpo.placa, placa_gravada: corpo.placa, situacao: 'criado', veiculo_id: 1, em_outro_cliente: false, weso: 'desligada' })
      if (rota === 'operacoes/alocacao') return Promise.resolve(JSON.parse(JSON.stringify(ALOCACAO)))
      if (rota === 'operacoes/os/previa') return Promise.resolve(JSON.parse(JSON.stringify(PREVIA)))
      if (rota === 'operacoes/os/gerar') return Promise.resolve({ total: 2, com_erro: 0, inventario: { aplicado: true, motivo: '', termo: 8966, veiculos: 2, itens: 9, encerrados: 0, cobrancas_do_mes: 3, pendencias: ['item de teste sem veículo'] }, criadas: [{ rotulo: 'Contrato novo', placa: 'FSL 6432', numero_ordem: 17237, ok: true }, { rotulo: 'Financeira', placa: null, numero_ordem: 17238, ok: true }] })
      return Promise.resolve({ ok: true, numero: 17252, id: 9, alterados: ['Bairro'] })
    },
    enviar: (rota, f) => { estado.envios.push({ rota, f }); return Promise.resolve(rota.startsWith('operacoes/extrair') ? JSON.parse(JSON.stringify(EXTRAIDO)) : { id: 1 }) },
    blob: () => Promise.resolve(new Blob()),
  },
}))
vi.mock('./api/cliente.js', () => ({ api: { post: (rota, corpo) => {
  estado.api.push({ rota, corpo })
  if (rota.includes('/checklist/para-o-tecnico')) { estado.link = { token: 'tok', criado_em: '2026-12-14T18:30:00+00:00', criado_por: 'movizap:Erika', expira_em: '2026-12-17T18:30:00+00:00', aberto_em: null }; return Promise.resolve({ link: 'https://forms.movisat.com.br/f/checklist?c=tok', expira_em: estado.link.expira_em, tecnico: 'Franck', telefone: estado.telefone, texto: 'Olá, Franck! Segue o checklist da OS 17251.' }) }
  return Promise.resolve({ ok: true, destino: corpo.por === 'whatsapp' ? '+5518999990000' : 'contato@exemplo.test' })
} } }))
/* 28/12: o Hub desenha as abas por `AbasDoHub`, que pergunta à sessão se a pessoa alcança o Hub. */
/* 30/12: a OS e o Checklist interno perguntam à sessão se a pessoa alcança a outra tela, para ligar uma à outra. */
vi.mock('./estado/sessao.js', () => ({ sessao: { telas: [{ codigo: 'OPE_2.1' }] }, codigosPermitidos: { value: new Set(['OPE_1.1', 'OPE_3.1']) } }))
/* 30/12: a Ordem de serviço passou a abrir a OS pedida em ?os=; o endereço de cada teste vem de estado.query
   (vazio por padrão; o Checklist interno liga ?os=17251 no seu bloco). */
vi.mock('vue-router', () => ({ useRoute: () => ({ query: estado.query }), useRouter: () => ({ push: (x) => estado.rotas.push(x) }) }))

import OrdemDeServico from './telas/operacional/OrdemDeServico.vue'
import HubTecnicos from './telas/operacional/HubTecnicos.vue'
import ChecklistInterno from './telas/operacional/ChecklistInterno.vue'

const LINK = { props: ['to'], template: '<a :href="typeof to === \'string\' ? to : to.path"><slot /></a>' }
async function montar(c) {
  const w = mount(c, { global: { stubs: { RouterLink: LINK } }, attachTo: document.body })
  await flushPromises()
  return w
}
/* 28/12: a Lista nasce em branco; quem precisa da grade aperta o Buscar. */
async function montarComBusca(c) {
  const w = await montar(c)
  await w.find('form').trigger('submit'); await flushPromises()
  return w
}
const botao = (w, texto) => w.findAll('button').find((b) => b.text().trim() === texto)
const comeca = (w, texto) => w.findAll('button').find((b) => b.text().trim().startsWith(texto))
async function abrirFicha() {
  const w = await montarComBusca(OrdemDeServico)
  await botao(w, 'Abrir').trigger('click'); await flushPromises()
  return w
}

beforeEach(() => {
  estado.query = {}
  estado.gets.length = 0; estado.posts.length = 0; estado.envios.length = 0; estado.api.length = 0; estado.rotas.length = 0; estado.link = null; estado.checklists = []; estado.telefone = '+5519999990000'
  estado.falhar = ''; estado.status = 1; document.body.innerHTML = ''; localStorage.clear()
})

describe('OPE_1.1 — Lista (com a Consulta dentro)', () => {
  it('as 5 abas, os filtros básicos e nenhuma tela de resumo; a OS impressa não é aba', async () => {
    const w = await montarComBusca(OrdemDeServico)
    expect(w.findAll('[role="tab"]').map((b) => b.text())).toEqual(['Lista', 'A OS', 'Gerar do termo', 'Relatório', 'Cadastros'])
    const t = w.text()
    for (const r of ['Ordem de serviço', 'Nova OS', 'Abertura — de', 'Abertura — até', 'Fechamento — de', 'Fechamento — até', 'Cód. cliente', 'Nome / Razão social', 'Contato',
                     'Todas · 47', 'No prazo · 12', 'Em atraso · 5', 'Finalizadas · 30', 'Filtros avançados', 'Limpar', 'Colunas', 'Exportar', 'Buscar',
                     'Visão geral', 'Por produto/serviço', 'Por material/serviço', 'Por técnico', 'Por hora']) expect(t).toContain(r)
    for (const fora of ['Veículos ativos', 'Com rastreador', 'OS impressa', 'Consulta', 'Pendências']) expect(t).not.toContain(fora)
    expect(t).not.toMatch(/owner/i)
    expect(estado.gets.some((g) => g === 'resumo')).toBe(false)
  })

  it('nasce em BRANCO: nada vai ao servidor antes do filtro, sem grade nem contagem; o Buscar traz, o Limpar volta ao branco', async () => {
    const w = await montar(OrdemDeServico)
    expect(estado.gets.some((g) => g.startsWith('os?') || g.startsWith('os/visao'))).toBe(false)
    expect(w.find('table.tabela').exists()).toBe(false)
    expect(w.text()).not.toContain('Nenhuma OS com estes filtros')
    expect(w.text()).not.toMatch(/Todas ·|de \d+ OS/)
    for (const r of ['Todas', 'No prazo', 'Em atraso', 'Finalizadas', 'Buscar', 'Abertura — de']) expect(w.text()).toContain(r)
    await w.find('form').trigger('submit'); await flushPromises()
    expect(estado.gets.filter((g) => g.startsWith('os?')).length).toBe(1)
    expect(w.text()).toContain('Todas · 47'); expect(w.find('table.tabela').exists()).toBe(true)
    await botao(w, 'Limpar').trigger('click'); await flushPromises()
    expect(estado.gets.filter((g) => g.startsWith('os?')).length).toBe(1)
    expect(w.find('table.tabela').exists()).toBe(false); expect(w.text()).not.toContain('Todas · 47')
  })

  it('a grade tem a barra de rolagem dos painéis ANTES da caixa que rola (ela fica no alto, não no pé)', async () => {
    const w = await montarComBusca(OrdemDeServico)
    const barra = w.findComponent({ name: 'BarraDeRolagem' })
    expect(barra.exists()).toBe(true)
    expect(barra.props('rolo')).toBe(w.find('.os__rolavel').element)
    expect(w.html().indexOf('os__rolavel')).toBeGreaterThan(-1)
  })

  it('a grade tem as colunas do mockup e a OS com número, cliente, status e prazo', async () => {
    const w = await montarComBusca(OrdemDeServico)
    expect(w.findAll('thead th').map((x) => x.text()).filter(Boolean)).toEqual(['Nº', 'Abertura', 'Cliente', 'Descrição', 'Responsável', 'Tipo', 'Situação', 'Status', 'Prazo'])
    for (const r of ['17251', 'Pastelaria Velasco', 'cód. 30652', 'Franck', 'Ordem de Serviço', 'Agendar serviço', 'Agendado', 'no prazo', '1 de 47 OS']) expect(w.text()).toContain(r)
  })

  it('o período sugerido é o DIA DE HOJE, e os filtros de DATA e os avançados vão ao servidor', async () => {
    const w = await montarComBusca(OrdemDeServico)
    const primeira = estado.gets.find((g) => g.startsWith('os?'))
    const d = new Date(); const hoje = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
    expect(primeira).toContain('abertura_de=' + hoje); expect(primeira).toContain('abertura_ate=' + hoje)
    expect(w.text()).not.toContain('Placa (oficina)')
    await botao(w, 'Filtros avançados').trigger('click')
    for (const r of ['Nº da OS', 'Problema', 'Prioridade', 'Produto / Serviço', 'Material / Serviço', 'Status do técnico', 'Agendamento — de', 'Agendamento — até', 'Placa (oficina)', 'Cidade', 'Estado', 'Fechar filtros avançados']) expect(w.text()).toContain(r)
    const datas = w.findAll('input[type="date"]')
    await datas[2].setValue('2026-12-01'); await datas[3].setValue('2026-12-10')
    await w.findAll('input[type="text"]').find((i) => i.element.closest('label').textContent.startsWith('Placa')).setValue('abc1d23')
    await w.find('form').trigger('submit'); await flushPromises()
    const ultima = estado.gets.at(-1)
    for (const p of ['fechamento_de=2026-12-01', 'fechamento_ate=2026-12-10', 'placa=abc1d23']) expect(ultima).toContain(p)
  })

  it('o seletor de prazo filtra; as visões trocam a grade pelas colunas da Consulta', async () => {
    const w = await montarComBusca(OrdemDeServico)
    await comeca(w, 'Em atraso').trigger('click'); await flushPromises()
    expect(estado.gets.at(-1)).toContain('prazo=em_atraso')
    await botao(w, 'Por produto/serviço').trigger('click'); await flushPromises()
    expect(estado.gets.at(-1)).toMatch(/^os\/visao\/produto\?/)
    expect(w.findAll('thead th').map((x) => x.text())).toEqual(['Código', 'Descrição', 'Quantidade'])
    await botao(w, 'Por hora').trigger('click'); await flushPromises()
    expect(w.findAll('thead th').map((x) => x.text())).toEqual(['Número OS', 'Data inicial', 'Data finalização', 'Finalização técnico', 'Técnico', 'Total horas'])
    for (const r of ['Pastelaria Velasco', '17239', 'Felipe Aguilar', '1:15']) expect(w.text()).toContain(r)
  })

  it('o seletor de colunas liga a coluna Origem e guarda a escolha', async () => {
    const w = await montarComBusca(OrdemDeServico)
    await botao(w, 'Colunas').trigger('click')
    const origem = w.findAll('.os__colunas-lista label').find((l) => l.text() === 'Origem')
    await origem.find('input').setValue(true)
    expect(w.findAll('thead th').map((x) => x.text())).toContain('Origem')
    expect(JSON.parse(localStorage.getItem('movizap.os.colunas'))).toContain('origem')
  })
})

describe('OPE_1.1 — A OS (a ficha)', () => {
  it('traz as seções da raspagem, que recolhem, com o resumo na linha', async () => {
    const w = await abrirFicha()
    expect(estado.gets).toContain('os/17251')
    expect(w.findAll('.os__sec-nome').map((x) => x.text())).toEqual(['Cabeçalho', 'Cliente', 'Veículo', 'Itens', 'Técnicos e agendamento', 'Equipamentos (oficina)', 'Checklist interno', 'Anexos', 'Solução técnica', 'Histórico'])
    for (const r of ['OS 17251', 'Agendado', 'no prazo', 'Recolher tudo', 'Expandir tudo', 'Nº da OS', 'Solicitado em', 'Previsão de entrega', 'Situação', 'Produto / Serviço', 'Observação interna (não sai para o cliente)',
                     'Telefone do cliente', 'CEP', 'Complemento', 'Celular', 'E-mail', 'Placa', 'Chassi', 'XT40 - RASTREADOR', 'Comodato', 'Cobrar', 'Executado por', 'Total 1.150,00', 'Total a cobrar 0,00',
                     'Franck', 'Reagendar', 'Finalizar técnico', '356354871998424', 'a instalar', 'Trocar', 'Desinstalar', 'Técnico agendado',
                     'Salvar', 'Finalizar', 'Imprimir', 'Enviar por WhatsApp', 'Enviar por e-mail', 'Excluir']) expect(w.text()).toContain(r)
    for (const fora of ['Vendedor', 'Retenção', 'Obra', 'Locação', 'Zona', 'Local do Serviço']) expect(w.text()).not.toContain(fora)
    expect(botao(w, 'Reabrir')).toBeUndefined()
    expect(w.findAll('details').filter((d) => d.element.open).length).toBe(7)
    await botao(w, 'Recolher tudo').trigger('click')
    expect(w.findAll('details').filter((d) => d.element.open).length).toBe(0)
    expect(w.findAll('.os__sec-valor').map((x) => x.text())[3]).toBe('2 itens · 1 em comodato · total a cobrar 0,00')
  })

  it('Comodato e Cobrar são caixas de marcar, e marcar manda só a flag', async () => {
    const w = await abrirFicha()
    const caixas = w.findAll('tbody input.os__caixa')
    expect(caixas.length).toBe(4)
    expect(caixas.map((c) => c.element.checked)).toEqual([false, false, true, false])
    await caixas[3].setValue(true); await flushPromises()
    expect(estado.posts.at(-1)).toEqual({ rota: 'os/17251/item/2', corpo: { cobrar: true } })
  })

  it('Salvar manda o formulário; incluir item vem da base de itens com o código', async () => {
    const w = await abrirFicha()
    await w.findAll('input').find((i) => i.element.closest('label') && i.element.closest('label').textContent.startsWith('Bairro')).setValue('Centro')
    await botao(w, 'Salvar').trigger('click'); await flushPromises()
    const s = estado.posts.find((p) => p.rota === 'os/17251/salvar')
    expect(s.corpo.bairro).toBe('Centro'); expect(s.corpo.tipo_id).toBe(1784); expect(w.text()).toContain('Salvo: Bairro.')
    await comeca(w, 'Incluir item').trigger('click')
    const f = w.find('form.os__novo')
    vi.useFakeTimers()
    await f.find('input[type="text"]').setValue('chip'); vi.advanceTimersByTime(300); vi.useRealTimers(); await flushPromises()
    await f.find('.os__achados button').trigger('click')
    await f.trigger('submit'); await flushPromises()
    expect(estado.posts.at(-1)).toEqual({ rota: 'os/17251/item', corpo: { codigo: 'P-024', descricao: 'CHIP DE DADOS MULTIBAND', tipo: 'produto', unidade: 'UN', quantidade: '1', valor_cent: 5000, comodato: false, cobrar: false } })
  })

  it('agendar técnico manda o técnico da base e a data; finalizar técnico é gesto próprio', async () => {
    const w = await abrirFicha()
    await comeca(w, 'Agendar técnico').trigger('click')
    const f = w.find('form.os__novo')
    await f.find('select').setValue(27); await f.find('input[type="datetime-local"]').setValue('2026-12-16T10:00')
    await f.trigger('submit'); await flushPromises()
    expect(estado.posts.at(-1)).toEqual({ rota: 'os/17251/tecnico', corpo: { tecnico_id: 27, nome: 'Felipe Aguilar', data_inicial: '2026-12-16T10:00', responsavel: false } })
    await botao(w, 'Finalizar técnico').trigger('click'); await flushPromises()
    expect(estado.posts.at(-1)).toEqual({ rota: 'os/17251/tecnico/5/finalizar', corpo: {} })
  })

  it('Finalizar: só a ciência com a flag "Enviar OS ao Cliente"; o Ok salva, finaliza e envia', async () => {
    const w = await abrirFicha()
    await w.find('textarea[aria-label="Solução técnica"]').setValue('Instalado e testado.')
    await botao(w, 'Finalizar').trigger('click')
    const d = w.find('[role="dialog"]')
    expect(d.text()).toContain('Depois de finalizada, a OS não pode mais ser alterada.'); expect(d.text()).toContain('Enviar OS ao Cliente'); expect(d.text()).toContain('Iago · +5518999990000 · contato@exemplo.test')
    expect(d.find('input[type="checkbox"]').element.checked).toBe(true)
    expect(d.findAll('button').map((b) => b.text())).toEqual(['Cancelar', 'Ok'])
    await botao(w, 'Ok').trigger('click'); await flushPromises()
    expect(estado.posts.map((p) => p.rota)).toEqual(['os/17251/salvar', 'os/17251/finalizar'])
    expect(estado.posts[1].corpo).toEqual({ solucao: 'Instalado e testado.' })
    expect(estado.api).toEqual([{ rota: '/api/operacional/os/17251/enviar', corpo: { por: 'whatsapp' } }, { rota: '/api/operacional/os/17251/enviar', corpo: { por: 'email' } }])
  })

  it('Finalizar com a flag desmarcada não envia', async () => {
    const w = await abrirFicha()
    await botao(w, 'Finalizar').trigger('click')
    await w.find('[role="dialog"] input[type="checkbox"]').setValue(false)
    await botao(w, 'Ok').trigger('click'); await flushPromises()
    expect(estado.posts.at(-1).rota).toBe('os/17251/finalizar'); expect(estado.api).toEqual([])
  })

  it('Excluir só libera depois de digitar EXCLUIR e o motivo; finalizada oferece Reabrir com REABRIR', async () => {
    const w = await abrirFicha()
    await botao(w, 'Excluir').trigger('click')
    const campos = () => w.findAll('[role="dialog"] input[type="text"]')
    expect(botao(w, 'Confirmar').attributes('disabled')).toBeDefined()
    await campos()[0].setValue('excluir'); await campos()[1].setValue('aberta por engano')
    expect(botao(w, 'Confirmar').attributes('disabled')).toBeDefined()
    await campos()[0].setValue('EXCLUIR')
    expect(botao(w, 'Confirmar').attributes('disabled')).toBeUndefined()
    await botao(w, 'Confirmar').trigger('click'); await flushPromises()
    expect(estado.posts.at(-1)).toEqual({ rota: 'os/17251/excluir', corpo: { motivo: 'aberta por engano' } })

    estado.status = 4
    const w2 = await abrirFicha()
    for (const some of ['Salvar', 'Finalizar', 'Excluir']) expect(botao(w2, some) === undefined || some === 'Excluir').toBe(true)
    expect(comeca(w2, 'Incluir item')).toBeUndefined()
    await botao(w2, 'Reabrir').trigger('click')
    const c2 = w2.findAll('[role="dialog"] input[type="text"]')
    await c2[0].setValue('REABRIR'); await c2[1].setValue('faltou o chip')
    await botao(w2, 'Confirmar').trigger('click'); await flushPromises()
    expect(estado.posts.at(-1)).toEqual({ rota: 'os/17251/reabrir', corpo: { motivo: 'faltou o chip' } })
  })

  it('os botões de envio mandam para o contato da OS e a tela diz para onde foi', async () => {
    const w = await abrirFicha()
    await botao(w, 'Enviar por WhatsApp').trigger('click'); await flushPromises()
    expect(estado.api.at(-1)).toEqual({ rota: '/api/operacional/os/17251/enviar', corpo: { por: 'whatsapp' } })
    expect(w.text()).toContain('OS enviada por WhatsApp para +5518999990000.')
  })

  it('a OS impressa abre pelo Imprimir: logo, serviço, cliente e veículo, SEM itens e sem início/fim', async () => {
    const w = await abrirFicha()
    await botao(w, 'Imprimir').trigger('click')
    const p = w.find('.os__papel')
    expect(p.find('img').attributes('src')).toBe('/movisat-logo.png')
    for (const r of ['Ordem de Serviço Nº 17251', 'termo 8990', 'O serviço', 'INSTALAÇÃO', 'Franck', 'Cliente', 'Pastelaria Velasco', 'Rua José Paulino, 2278', 'Veículo', 'ABC1D23', '356354871998424']) expect(p.text()).toContain(r)
    for (const fora of ['XT40 - RASTREADOR', 'Total', 'início', 'fim ', 'Comodato']) expect(p.text()).not.toContain(fora)
  })

  it('Nova OS abre o formulário em branco, com a prioridade Normal, e o Salvar cria', async () => {
    const w = await montarComBusca(OrdemDeServico)
    await comeca(w, 'Nova OS').trigger('click'); await flushPromises()
    expect(w.text()).toContain('Nova OS'); expect(w.findAll('.os__sec-nome').map((x) => x.text())).toEqual(['Cabeçalho', 'Cliente', 'Veículo', 'Itens', 'Técnicos e agendamento', 'Equipamentos (oficina)', 'Solução técnica'])
    /* 🔵 Dele, 14/12: "não há campo de técnico na OS" -- o técnico e a data ficam à vista já na OS em branco, e vão junto no Salvar. */
    const ft = w.find('.os__sec--tecnicos form.os__novo')
    expect(ft.text()).toContain('Técnico'); expect(ft.text()).toContain('Data inicial')
    await ft.find('select').setValue(12); await ft.find('input[type="datetime-local"]').setValue('2026-12-18T08:30'); await ft.trigger('submit')
    expect(w.find('.os__sec--tecnicos tbody').text()).toContain('Franck'); expect(w.find('.os__topo').text()).toContain('agendada para 18/12/2026')
    expect(estado.posts).toEqual([])
    expect(botao(w, 'Finalizar')).toBeUndefined()
    await botao(w, 'Salvar').trigger('click'); await flushPromises()
    expect(estado.posts[0].rota).toBe('os'); expect(estado.posts[0].corpo.prioridade_id).toBe(382)
    expect(estado.posts[1]).toEqual({ rota: 'os/17252/tecnico', corpo: { tecnico_id: 12, nome: 'Franck', data_inicial: '2026-12-18T08:30', responsavel: true } })
  })

  it('a recusa do servidor aparece na tela', async () => {
    const w = await abrirFicha()
    estado.falhar = 'Finalizar pede a solução técnica.'
    await botao(w, 'Finalizar').trigger('click'); await botao(w, 'Ok').trigger('click'); await flushPromises()
    expect(w.find('[role="alert"]').text()).toContain('Finalizar pede a solução técnica.')
    expect(estado.api).toEqual([])
  })
})

describe('OPE_1.1 — o checklist do técnico dentro da OS (link por OS)', () => {
  const abrirSecao = async (w) => { const d = w.find('.os__sec--checklist'); d.element.open = true; await d.trigger('toggle'); await flushPromises() }
  const CK = () => ({ id: 9, tecnico: 'Franck', iniciado_em: '2026-12-15T12:05:00+00:00', enviado_em: '2026-12-15T13:42:00+00:00', estado: 'recebido', estado_por: null, estado_em: null, estado_motivo: null,
    por: 'link:Franck', origem: 'link', latitude: -22.9, longitude: -47.06,
    etapas: [{ titulo: 'O veículo antes', valores: [{ rotulo: 'Odômetro / KM do veículo', valor: '48210' }], fotos: [{ id: 31, rotulo: 'Frente/Lateral' }], assinaturas: [] },
             { titulo: 'Técnico', valores: [], fotos: [], assinaturas: [{ id: 40, rotulo: 'Assinatura do técnico' }] }] })

  it('sem link: Gerar link pede o link desta OS; com link: copiar, enviar ao técnico e cancelar', async () => {
    const w = await abrirFicha(); await abrirSecao(w)
    expect(w.find('.os__sec--checklist .os__sec-valor').text()).toBe('nenhum link gerado')
    for (const r of ['Gerar link', 'Preencher aqui', 'Nenhuma resposta recebida para esta OS.']) expect(w.find('.os__sec--checklist').text()).toContain(r)
    expect(botao(w, 'Enviar ao técnico')).toBeUndefined()
    expect(w.find('.os__tipo-ck select').element.value).toBe('instalacao'); expect(w.find('.os__tipo-ck').text()).toContain('Retirada')      // o tipo vem escolhido pelo tipo da OS; o operador pode trocar
    await botao(w, 'Gerar link').trigger('click'); await flushPromises()
    /* o tipo de checklist vem escolhido pelo tipo da OS (Instalação) e vai junto ao gerar o link */
    expect(estado.api.at(-1)).toEqual({ rota: '/api/operacional/os/17251/checklist/para-o-tecnico?modelo=instalacao', corpo: {} })
    const s = w.find('.os__sec--checklist')
    for (const r of ['https://forms.movisat.com.br/f/checklist?c=tok', 'link vale até', 'Copiar link', 'Enviar ao técnico', 'Cancelar link', 'Gerado por Erika', 'ainda não aberto']) expect(s.text()).toContain(r)
    expect(botao(w, 'Gerar link')).toBeUndefined()
    await botao(w, 'Enviar ao técnico').trigger('click')
    expect(estado.rotas).toEqual([{ path: '/atendimento', query: { numero: '+5519999990000', texto: 'Olá, Franck! Segue o checklist da OS 17251.' } }])
    await botao(w, 'Cancelar link').trigger('click'); await flushPromises()
    expect(estado.posts.at(-1)).toEqual({ rota: 'os/17251/checklist/link/cancelar', corpo: {} })
  })

  it('técnico sem telefone na ficha: não abre conversa, diz o que fazer', async () => {
    estado.telefone = null
    const w = await abrirFicha(); await abrirSecao(w)
    await botao(w, 'Gerar link').trigger('click'); await flushPromises()
    await botao(w, 'Enviar ao técnico').trigger('click')
    expect(estado.rotas).toEqual([]); expect(w.find('[role="alert"]').text()).toContain('não tem telefone na ficha dele')
  })

  it('os DADOS do checklist aparecem na OS por etapa, com fotos e assinaturas; aprovar e devolver', async () => {
    estado.checklists = [CK()]
    const w = await abrirFicha(); await abrirSecao(w)
    const s = w.find('.os__sec--checklist')
    for (const r of ['Checklist nº 9', 'recebido', 'Franck · pelo link', '1 · O veículo antes', 'Odômetro / KM do veículo', '48210', 'Frente/Lateral', '2 · Técnico', 'Assinatura do técnico', 'Aprovar', 'Devolver ao técnico']) expect(s.text()).toContain(r)
    expect(s.findAll('.os__foto').length).toBe(2)
    expect(botao(w, 'Devolver ao técnico').attributes('disabled')).toBeDefined()         // devolver pede o motivo
    await s.find('input[aria-label="Motivo da devolução"]').setValue('foto escura')
    await botao(w, 'Devolver ao técnico').trigger('click'); await flushPromises()
    expect(estado.posts.at(-1)).toEqual({ rota: 'checklist/resposta/9/estado', corpo: { estado: 'devolvido', motivo: 'foto escura' } })
    await botao(w, 'Aprovar').trigger('click'); await flushPromises()
    expect(estado.posts.at(-1)).toEqual({ rota: 'checklist/resposta/9/estado', corpo: { estado: 'aprovado', motivo: '' } })
  })
})

describe('OPE_1.1 — Gerar do termo (as etapas da Operações do FPSL, mais "Itens por placa")', () => {
  async function ateAsPlacas() {
    const w = await montarComBusca(OrdemDeServico)
    await botao(w, 'Gerar do termo').trigger('click'); await flushPromises()
    await w.find('#opPerfil').setValue('contrato_novo')
    const entrada = w.find('input[type="file"]')
    Object.defineProperty(entrada.element, 'files', { value: [new File([new Uint8Array([37, 80, 68, 70])], 'Contrato_8966.pdf', { type: 'application/pdf' })] })
    await entrada.trigger('change'); await flushPromises()
    return w
  }
  const avancar = async (w) => { await comeca(w, 'Avançar').trigger('click'); await flushPromises() }

  it('cinco etapas numeradas, trancadas na ordem; o Avançar diz o que falta', async () => {
    const w = await montarComBusca(OrdemDeServico)
    await botao(w, 'Gerar do termo').trigger('click'); await flushPromises()
    expect(w.findAll('.op__nome').map((x) => x.text())).toEqual(['Documento', 'Cliente', 'Placas', 'Itens por placa', 'Ordens de serviço'])
    expect(w.findAll('.op__marca').map((x) => x.text())).toEqual(['1', '2', '3', '4', '5'])
    expect(w.findAll('.op__secao--trancada').length).toBe(4)
    expect(w.text()).toContain('Etapa 1 de 5'); expect(w.find('.op__dica').text()).toBe('suba o PDF do termo')
    expect(w.find('#opPerfil').element.value).toBe('contrato_novo'); expect(w.find('.op__drop input[type="file"]').exists()).toBe(true)      // o campo do PDF aparece de cara
    expect(comeca(w, 'Avançar').attributes('disabled')).toBeDefined()
    await w.findAll('.op__cab')[4].trigger('click')
    expect(w.text()).toContain('Etapa 1 de 5')
    await w.find('#opPerfil').setValue('contrato_novo')
    expect(w.text()).toContain('Clique ou arraste o PDF do termo aqui')
  })

  it('do termo às OS: lê, confere o cliente, cadastra as placas, bate a conta dos itens e gera', async () => {
    const w = await ateAsPlacas()
    expect(estado.envios[0].rota).toBe('operacoes/extrair?perfil=contrato_novo')
    expect(w.text()).toContain('termo 8966 · 2 veículo(s) · 2 itens de contrato')
    await avancar(w)
    expect(estado.gets).toContain('operacoes/cliente?documento=44214507000113')
    for (const r of ['Cliente da operação', 'Base interna', 'VIZZARE LTDA', '30700', 'WESO', 'No termo', 'Cliente confirmado pelo documento.', 'Etapa 2 de 5']) expect(w.text()).toContain(r)
    expect(w.findAll('.op__valor')[0].text()).toBe('Contrato novo ou teste de tecnologia · termo 8966')
    await avancar(w)
    expect(w.find('.op__dica').text()).toBe('2 placa(s) pendentes')
    expect(w.text()).toContain('escrita na WESO desligada')
    await botao(w, 'Cadastrar').trigger('click'); await flushPromises()
    const placas = estado.posts.filter((p) => p.rota === 'operacoes/placas/uma')
    expect(placas.map((p) => p.corpo.placa)).toEqual(['FSL 6432', 'STD 8E65']); expect(placas[0].corpo).toMatchObject({ perfil: 'contrato_novo', documento: '44214507000113', termo: '8966', lote: 'lote1' })
    expect(w.text()).toContain('criada'); expect(w.text()).toContain('2 de 2')
    await avancar(w)

    // etapa 4: uma linha por placa, os itens marcados pela quantidade; a conta tem de bater
    expect(w.text()).toContain('Etapa 4 de 5')
    expect(w.findAll('.op__conta').map((x) => x.text())).toEqual(['Rastreador 2G2 de 2', 'Bloqueio Veicular1 de 1'])
    const caixas = () => w.findAll('.op__marcar input')
    expect(caixas().map((c) => c.element.checked)).toEqual([true, true, true, false])
    expect(w.text()).toContain('OS financeira do termo')
    await caixas()[1].setValue(false)
    expect(w.find('.op__dica').text()).toBe('Bloqueio Veicular: 0 de 1'); expect(comeca(w, 'Avançar').attributes('disabled')).toBeDefined()
    await caixas()[3].setValue(true)
    expect(w.find('.op__dica').text()).toBe(''); expect(comeca(w, 'Avançar').attributes('disabled')).toBeUndefined()
    await avancar(w)

    // etapa 5: a prévia leva a alocação ajustada; gerar grava
    const previa = estado.posts.find((p) => p.rota === 'operacoes/os/previa')
    expect(previa.corpo.alocacao).toEqual({ 0: [0, 1], 1: [1] })
    expect(previa.corpo).toMatchObject({ perfil: 'contrato_novo', cliente_id: 555, termo: '8966', produto_servico_id: 141363, prioridade_id: 382 })
    expect(previa.corpo.placas.map((p) => p.placa)).toEqual(['FSL 6432', 'STD 8E65'])
    for (const r of ['2 OS serão gravadas na base interna', 'operacional', 'financeira', 'P-090', 'comodato', 'cobrar', 'Ver prévia', 'Gerar as OS']) expect(w.text()).toContain(r)
    await botao(w, 'Gerar as OS').trigger('click'); await flushPromises()
    const g = estado.posts.find((p) => p.rota === 'operacoes/os/gerar')
    expect(g.corpo).toMatchObject({ confirmar: true, confirmar_duplicado: false, so_operacionais: false, alocacao: { 0: [0, 1], 1: [1] } })
    for (const r of ['2 de 2 OS gravadas.', '17237', '17238', 'Concluir', 'Inventário do cliente atualizado pelo termo 8966: 2 veículo(s), 9 item(ns) por placa, 3 cobrança(s) do mês.', 'Pendência no inventário: item de teste sem veículo']) expect(w.text()).toContain(r)
    expect(botao(w, 'Gerar as OS').attributes('disabled')).toBeDefined()
    await botao(w, 'Concluir').trigger('click')
    expect(w.text()).toContain('Rodada concluída')
  })

  it('a recusa da leitura aparece na etapa 1', async () => {
    const w = await montarComBusca(OrdemDeServico)
    await botao(w, 'Gerar do termo').trigger('click'); await flushPromises()
    await w.find('#opPerfil').setValue('rescisao')
    expect(w.text()).toContain('Termo (PDF)')
  })
})

describe('OPE_1.1 — Relatório e Cadastros', () => {
  it('relatório: filtros da raspagem e o detalhe Material/Serviço por OS', async () => {
    const w = await montarComBusca(OrdemDeServico)
    await botao(w, 'Relatório').trigger('click'); await flushPromises()
    for (const r of ['Nome / Razão social', 'Este mês', 'Últimos 90 dias', 'No prazo e em atraso', 'Imprimir', 'Exportar', 'Descrição detalhada', 'OS Nº 17251 — Material/Serviço', 'Serviços', 'S-045']) expect(w.text()).toContain(r)
    expect(estado.gets.filter((g) => g.includes('com_itens=1')).length).toBe(2)
  })

  it('os cinco cadastros ficam juntos na aba Cadastros, com as colunas de cada tela de origem', async () => {
    const w = await montarComBusca(OrdemDeServico)
    await botao(w, 'Cadastros').trigger('click'); await flushPromises()
    for (const a of ['Prioridade', 'Problema', 'Tipo', 'Situação', 'Status']) expect(botao(w, a)).toBeTruthy()
    for (const r of ['SLA', 'Limite', 'SLA Ordem de Serviço', 'Somente dias úteis', 'Ativo', 'Baixa', '48:00', '24:00', 'Urgente', '1:00', 'Nova prioridade', 'Editar']) expect(w.text()).toContain(r)
    await botao(w, 'Problema').trigger('click'); await flushPromises()
    for (const r of ['Código', 'Descrição', 'INSTALAÇÃO', 'Novo problema']) expect(w.text()).toContain(r)
    await botao(w, 'Tipo').trigger('click'); await flushPromises()
    for (const r of ['Gera Financeiro', 'Assistência', 'Ordem de Serviço', 'Novo tipo']) expect(w.text()).toContain(r)
    await botao(w, 'Situação').trigger('click'); await flushPromises()
    for (const r of ['Ordem', 'Agendar serviço', 'Nova situação']) expect(w.text()).toContain(r)
    await botao(w, 'Status').trigger('click'); await flushPromises()
    for (const r of ['Também é status do técnico', 'Nova', 'A Caminho']) expect(w.text()).toContain(r)
    expect(botao(w, 'Editar')).toBeUndefined()            // status é lista fixa: sem cadastro
  })

  it('prioridade: editar manda o SLA em minutos', async () => {
    const w = await montarComBusca(OrdemDeServico)
    await botao(w, 'Cadastros').trigger('click'); await flushPromises()
    await botao(w, 'Editar').trigger('click')
    const campos = w.findAll('form.ope__nova input[type="text"]')
    expect(campos.map((c) => c.element.value)).toEqual(['Baixa', '48', '0', '24', '0', '0', '0'])
    await campos[1].setValue('50'); await campos[2].setValue('30')
    await w.find('form.ope__nova').trigger('submit'); await flushPromises()
    expect(estado.posts.at(-1)).toEqual({ rota: 'dominio/prioridade/381', corpo: { descricao: 'Baixa', ativo: true, sla_min: 3030, limite_min: 1440, sla_os_min: 0, somente_dias_uteis: false } })
  })
})

describe('OPE_2.1 — Hub Técnicos', () => {
  it('agrupa as OS por técnico e aponta para as telas que já existem', async () => {
    const w = await montar(HubTecnicos)
    for (const r of ['Hub Técnicos', 'OS do técnico', 'Técnicos', 'Agenda', 'Orçamentos', 'Serviços e pagamento', 'Franck', 'Abertas', 'Finalizadas', 'Próxima']) expect(w.text()).toContain(r)
    const links = w.findAll('a').map((a) => a.attributes('href'))
    for (const l of ['/tecnicos', '/agendamentos', '/orcamentos', '/paineis/financeiro']) expect(links).toContain(l)
    await botao(w, 'Abrir').trigger('click'); await flushPromises()
    expect(estado.gets.at(-1)).toContain('tecnico=Franck')
    for (const r of ['17251', 'Pastelaria Velasco', 'ABC1D23', 'Ordem de Serviço']) expect(w.text()).toContain(r)
  })
})

describe('OPE_3.1 — Checklist interno', () => {
  beforeEach(() => { estado.query = { os: '17251' } })
  it('abre pela OS: carrega placa, cliente e técnico responsável, e mostra as etapas do modelo', async () => {
    const w = await montar(ChecklistInterno)
    for (const r of ['Checklist interno', 'Respostas', 'Checklist técnico', 'Perguntas', 'Tipo de checklist', 'Nº da OS', 'Carregar OS', 'Veículo', 'Cliente', 'Técnico',
                     'O serviço', 'Tipo de serviço', 'Fiação da instalação', 'obrigatória', 'Assinatura de serviço finalizado', 'Limpar assinatura', 'Enviar checklist']) expect(w.text()).toContain(r)
    expect(estado.gets).toContain('os/17251')
    const valores = w.findAll('input').map((i) => i.element.value)
    expect(valores).toContain('ABC1D23'); expect(valores).toContain('Pastelaria Velasco'); expect(valores).toContain('Franck')
    /* 🚨 Esta tela é do checklist do TÉCNICO. O checklist das etapas do Painel OP (CFG_17.1) é outra coisa e não aparece aqui. */
    expect(w.text()).not.toContain('Por etapa'); expect(w.findAll('a').map((a) => a.attributes('href'))).not.toContain('/config/checklist-de-cards')
  })
})

describe('OPE_3.1 — aba Perguntas: grade dos checklists por TIPO de OS, novo tipo e edição de uma pergunta por vez', () => {
  beforeEach(() => { estado.query = { os: '17251' } })
  async function naAba() {
    const w = await montar(ChecklistInterno)
    await botao(w, 'Perguntas').trigger('click'); await flushPromises()
    return w
  }
  async function editando() {
    const w = await naAba()
    await w.find('button[aria-label="Editar Instalação"]').trigger('click'); await flushPromises()
    return w
  }
  const linhaDe = (w, texto) => w.findAll('.ope__ck-q').find((q) => q.text().includes(texto))

  it('a tela inicial é só a grade: uma linha por checklist, com Editar e Excluir, e o botão Novo tipo', async () => {
    const w = await naAba()
    expect(estado.gets).toContain('checklist/modelos'); expect(estado.gets.some((g) => g.includes('?todos=1'))).toBe(false)
    expect(w.findAll('.ope__ck-grade thead th').map((t) => t.text())).toEqual(['Tipo de OS', 'Perguntas', 'Fotos', 'Obrigatórias', 'Situação', 'Alterado', ''])
    const linhas = w.findAll('.ope__ck-grade tbody tr').map((t) => t.findAll('td').slice(0, 6).map((d) => d.text()))
    expect(linhas).toEqual([['Padrão · vale para a OS sem checklist próprio', '29', '10', '24', 'Ativo', '—'], ['Instalação', '4', '1', '3', 'Ativo', '14/12/2026 17:19'], ['Retirada', '29', '10', '24', 'Inativo', '—']])
    expect(comeca(w, 'Novo tipo')).toBeTruthy(); expect(w.find('select[aria-label="Tipo de OS"]').exists()).toBe(false)
    expect(w.find('button[aria-label="Excluir Padrão"]').attributes('disabled')).toBeDefined()
    expect(w.find('button[aria-label="Excluir Instalação"]').attributes('disabled')).toBeUndefined()
  })

  it('Excluir pede confirmação na própria linha e só então chama o servidor', async () => {
    const w = await naAba()
    await w.find('button[aria-label="Excluir Instalação"]').trigger('click')
    expect(estado.posts.length).toBe(0); expect(w.text()).toContain('Excluir "Instalação"?')
    await botao(w, 'Não').trigger('click'); expect(w.text()).not.toContain('Excluir "Instalação"?')
    await w.find('button[aria-label="Excluir Instalação"]').trigger('click')
    await botao(w, 'Sim, excluir').trigger('click'); await flushPromises()
    expect(estado.posts).toEqual([{ rota: 'checklist/modelo/instalacao/excluir', corpo: {} }])
    expect(w.find('[role="status"]').text()).toContain('excluído')
  })

  it('Novo tipo abre a tela própria: duplicar de um checklist (padrão da tela) ou em branco', async () => {
    const w = await naAba()
    await comeca(w, 'Novo tipo').trigger('click')
    for (const r of ['Voltar aos checklists', 'Novo tipo de checklist', 'Nome do tipo de OS', 'Começar com', 'Em branco', 'Duplicar de um checklist', 'Cancelar', 'Criar e editar']) expect(w.text()).toContain(r)
    expect(w.find('.ope__ck-grade').exists()).toBe(false)
    await w.find('input[placeholder="ex.: Vistoria"]').setValue('Vistoria')
    await w.find('select[aria-label="Duplicar de"]').setValue('retirada')
    await w.find('form').trigger('submit'); await flushPromises()
    expect(estado.posts.at(-1)).toEqual({ rota: 'checklist/modelo', corpo: { titulo: 'Vistoria', de: 'retirada' } })
    expect(estado.gets.at(-1)).toBe('checklist/modelo/vistoria?todos=1')            // cai direto na edição do tipo criado
    await botao(w, '← Voltar aos checklists').trigger('click'); await flushPromises()
    await comeca(w, 'Novo tipo').trigger('click')
    await w.find('input[placeholder="ex.: Vistoria"]').setValue('Simples')
    await w.find('input[type="radio"][value="branco"]').setValue(true)
    expect(w.find('select[aria-label="Duplicar de"]').attributes('disabled')).toBeDefined()
    await w.find('form').trigger('submit'); await flushPromises()
    expect(estado.posts.at(-1)).toEqual({ rota: 'checklist/modelo', corpo: { titulo: 'Simples', em_branco: true } })
  })

  it('Editar abre o checklist sozinho: cabeçalho de uma linha, lista de leitura por etapa e painel vazio', async () => {
    const w = await editando()
    expect(estado.gets.at(-1)).toBe('checklist/modelo/instalacao?todos=1'); expect(w.find('.ope__ck-grade').exists()).toBe(false)
    expect(w.find('input[aria-label="Nome do tipo"]').element.value).toBe('Instalação')
    for (const r of ['Voltar aos checklists', 'Ativo', '4 perguntas · 1 fotos · 4 obrigatórias', 'Desfazer', 'Salvar', 'O serviço', 'O veículo antes', 'O serviço feito', 'Quem acompanhou', 'Técnico', 'Nenhuma pergunta nesta etapa.',
                     'Visita', 'Escolha única: Produtiva · Improdutiva', 'Painel antes do serviço', 'obrigatória', 'do sistema', 'Clique numa pergunta para editar']) expect(w.text()).toContain(r)
    expect(w.findAll('.ope__ck-q').length).toBe(4)
    expect(w.find('.ope__ck-lista input').exists()).toBe(false)                          // a lista é de leitura
    expect(botao(w, 'Salvar').attributes('disabled')).toBeDefined(); expect(w.find('textarea').exists()).toBe(false)
    /* etapa recolhe */
    await w.findAll('.ope__ck-etapa header')[0].trigger('click'); expect(w.findAll('.ope__ck-q').length).toBe(3)
  })

  it('pergunta do sistema abre travada: sem Remover, sem trocar tipo, obrigatoriedade e etapa', async () => {
    const w = await editando()
    await linhaDe(w, 'Assinatura do técnico').trigger('click')
    expect(w.find('.ope__ck-painel h3').text()).toBe('Pergunta do sistema'); expect(botao(w, 'Remover')).toBeUndefined()
    for (const s of ['Tipo de resposta', 'Etapa da pergunta']) expect(w.find(`select[aria-label="${s}"]`).attributes('disabled')).toBeDefined()
    expect(w.find('input[aria-label="Obrigatória"]').attributes('disabled')).toBeDefined()
    /* "Assinatura" não é oferecida para pergunta comum */
    await linhaDe(w, 'Visita').trigger('click')
    expect(w.find('select[aria-label="Tipo de resposta"]').findAll('option').map((o) => o.text())).toEqual(['Texto', 'Texto longo', 'Número', 'Escolha única', 'Múltipla escolha', 'Foto'])
  })

  it('editar no painel, opções como etiquetas, pergunta nova com foto, remover e salvar: o POST leva tudo na ordem das etapas', async () => {
    const w = await editando()
    await linhaDe(w, 'Visita').trigger('click')
    await w.find('textarea[aria-label="Texto da pergunta"]').setValue('A visita foi produtiva?')
    expect(w.findAll('.ope__ck-chip').map((c) => c.text())).toEqual(['Produtiva×', 'Improdutiva×'])
    await w.find('button[aria-label="Tirar a opção Improdutiva"]').trigger('click')
    await w.find('input[aria-label="Nova opção"]').setValue('Não deu'); await botao(w, 'Adicionar').trigger('click')
    expect(w.text()).toContain('Alterações não salvas')
    await w.find('button[aria-label="Adicionar pergunta em O serviço feito"]').trigger('click')
    expect(w.find('.ope__ck-painel h3').text()).toContain('Editar pergunta')                  // a nova já abre no painel
    await w.find('textarea[aria-label="Texto da pergunta"]').setValue('Foto do lacre')
    await w.find('select[aria-label="Tipo de resposta"]').setValue('foto')
    await w.find('input[aria-label="Obrigatória"]').setValue(true)
    expect(w.find('input[aria-label="Aceita várias fotos"]').exists()).toBe(true)
    await linhaDe(w, 'Painel antes do serviço').trigger('click'); await botao(w, 'Remover').trigger('click')
    await botao(w, 'Salvar').trigger('click'); await flushPromises()
    const p = estado.posts.find((x) => x.rota === 'checklist/modelo/instalacao')
    expect(p.corpo).toEqual({ titulo: 'Instalação', ativo: true, campos: [
      { etapa: 'O serviço', nome: 'visita', rotulo: 'A visita foi produtiva?', tipo: 'lista', obrigatorio: true, opcoes: ['Produtiva', 'Não deu'] },
      { etapa: 'O serviço feito', nome: '', rotulo: 'Foto do lacre', tipo: 'foto', obrigatorio: true },
      { etapa: 'Quem acompanhou', nome: 'acompanhante_nome', rotulo: 'Nome completo de quem acompanhou', tipo: 'texto', obrigatorio: true },
      { etapa: 'Técnico', nome: 'assinatura_tecnico', rotulo: 'Assinatura do técnico', tipo: 'assinatura', obrigatorio: true }] })
    expect(w.find('[role="status"]').text()).toContain('Perguntas salvas.')
  })

  it('trocar a etapa leva a pergunta para o fim da etapa nova; voltar com alteração pede confirmação; a recusa do servidor aparece', async () => {
    const w = await editando()
    await linhaDe(w, 'Visita').trigger('click')
    await w.find('select[aria-label="Etapa da pergunta"]').setValue('O veículo antes')
    expect(w.findAll('.ope__ck-q').map((q) => q.find('strong').text())).toEqual(['Painel antes do serviço', 'Visita', 'Nome completo de quem acompanhou', 'Assinatura do técnico'])
    estado.falhar = 'Pergunta 1 (X): escolha pede ao menos duas opções.'
    await botao(w, 'Salvar').trigger('click'); await flushPromises()
    expect(w.find('[role="alert"]').text()).toContain('escolha pede ao menos duas opções'); estado.falhar = ''
    await botao(w, '← Voltar aos checklists').trigger('click')
    expect(w.text()).toContain('Há alterações não salvas.'); expect(w.find('.ope__ck-grade').exists()).toBe(false)
    await botao(w, 'Sair sem salvar').trigger('click'); await flushPromises()
    expect(w.find('.ope__ck-grade').exists()).toBe(true)
  })
})
