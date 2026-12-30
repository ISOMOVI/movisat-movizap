/* ============================================================================
   Rotas do MoviZap.
   ----------------------------------------------------------------------------
   Toda rota de tela carrega `meta.codigo` — o mesmo código imutável do
   `movizap/telas.py`. É ele que a barra de status exibe e que a guarda usa.

   ⚠️ Rota sem `meta.codigo` não é tela: ou é pública (login), ou é auxiliar
   (sem permissão, não encontrada). Uma tela nova só entra aqui DEPOIS de
   existir no registro do backend — senão a guarda a barra na hora.

   As rotas listadas são as telas de FASE 1, e são exatamente as mesmas do
   `movizap/telas.py`. As reservadas (ATD_3.1, ATD_4.1, CFG_2.2, REL_1.1) não
   têm rota de propósito: o código está ocupado, a tela não existe.

   🚨 REGISTRO E ROTEADOR TÊM QUE ANDAR JUNTOS. O menu é gerado do registro do
   backend, então uma tela registrada lá e ausente daqui aparece no menu e
   leva para "não encontrada" -- e ninguém descobre até alguém clicar.
   Aconteceu em 06/08 com a ATD_5.1. O `teste_telas.py` agora compara os dois
   lados e reprova a divergência.
   ============================================================================ */
import { ehFalhaDeCarregarTela, recarregarNaTela } from './recarga.js'
import { createRouter, createWebHistory } from 'vue-router'

import { sessao, autenticado, codigosPermitidos, restaurar } from '../estado/sessao.js'
import { temToken } from '../api/cliente.js'
import { jornada, lerJornada, destinoDaJornada } from '../estado/jornada.js'

import Login from '../telas/Login.vue'
import Inicio from '../telas/Inicio.vue'
import Email from '../telas/Email.vue'
import Canais from '../telas/Canais.vue'
import Clientes from '../telas/Clientes.vue'
import Contatos from '../telas/Contatos.vue'
import CaixaDeEntrada from '../telas/CaixaDeEntrada.vue'
import Fila from '../telas/Fila.vue'
import Informativos from '../telas/Informativos.vue'
import Historico from '../telas/Historico.vue'
import Ligacoes from '../telas/Ligacoes.vue'
import Agendamentos from '../telas/Agendamentos.vue'
import Orcamentos from '../telas/Orcamentos.vue'
import Tecnicos from '../telas/Tecnicos.vue'
import FichaDoTecnico from '../telas/FichaDoTecnico.vue'
import ChatInterno from '../telas/ChatInterno.vue'
import Solicitacoes from '../telas/Solicitacoes.vue'
import PainelOperacao from '../telas/PainelOperacao.vue'
import PainelAba from '../telas/PainelAba.vue'
import PainelServicoDosTecnicos from '../telas/PainelServicoDosTecnicos.vue'
import Atendentes from '../telas/Atendentes.vue'
import Times from '../telas/Times.vue'
import Automacao from '../telas/Automacao.vue'
import Classificacoes from '../telas/Classificacoes.vue'
import IaPrompt from '../telas/IaPrompt.vue'
import Sincronizacao from '../telas/Sincronizacao.vue'
import RegistroDeTelas from '../telas/RegistroDeTelas.vue'
// A casca das abas. As seis telas acima continuam existindo e são montadas
// POR ELA -- os imports ficam porque o `teste_router.py` lê este arquivo e
// porque tirá-los não ganharia nada.
import Configuracoes from '../telas/Configuracoes.vue'
import SemPermissao from '../telas/SemPermissao.vue'
import NaoEncontrada from '../telas/NaoEncontrada.vue'

const rotas = [
  {
    path: '/login',
    name: 'login',
    component: Login,
    meta: { publica: true, titulo: 'Entrar' },
  },

  {
    path: '/inicio',
    name: 'INI_1.1',
    component: Inicio,
    meta: { codigo: 'INI_1.1', titulo: 'Início' },
  },

  {
    path: '/email',
    name: 'EML_1.1',
    component: Email,
    meta: { codigo: 'EML_1.1', titulo: 'E-mail' },
  },

  // ---- ATD: atendimento ----
  {
    path: '/atendimento',
    name: 'ATD_1.1',
    component: CaixaDeEntrada,
    meta: { codigo: 'ATD_1.1', titulo: 'WhatsApp', cheio: true },
  },
  {
    // antes de /atendimento/:id — senão "fila" vira um id
    path: '/atendimento/fila',
    name: 'ATD_1.3',
    component: Fila,
    meta: { codigo: 'ATD_1.3', titulo: 'Fila' },
  },
  {
    // antes de /atendimento/:id, pela mesma razão que a fila
    path: '/atendimento/historico',
    name: 'ATD_5.1',
    component: Historico,
    meta: { codigo: 'ATD_5.1', titulo: 'Histórico' },
  },
  {
    // 🔵 Decisão 14 dele (19/10): Agendamentos é tela, em Atendimento, aberta
    // a todo atendente. Fora de /atendimento no caminho porque não é uma
    // conversa: é o calendário do que foi combinado nas conversas.
    path: '/agendamentos',
    name: 'ATD_7.1',
    component: Agendamentos,
    meta: { codigo: 'ATD_7.1', titulo: 'Agendamentos' },
  },
  {
    // 🔵 26/10: a aba de consulta dos orçamentos emitidos. Fora de
    // /atendimento no caminho pelo mesmo motivo do /agendamentos: não é uma
    // conversa, é o que saiu das conversas -- com número de documento.
    path: '/orcamentos',
    name: 'ORC_1.1',
    component: Orcamentos,
    meta: { codigo: 'ORC_1.1', titulo: 'Orçamentos' },
  },
  {
    // 🔵 04/11: a ficha do técnico, *"abaixo de 'orçamentos'"* -- e o caminho
    // segue a mesma régua da ORC_1.1 e do /agendamentos: não é conversa, é
    // cadastro de quem executa o serviço.
    //
    // ⚠️ NÃO EXISTE ROTA PARA A `TEC_1.2`, e isso é de propósito: ela não é
    // tela, é a chave que as rotas de escrita exigem. A guarda de rota usa
    // `sessao.telas`, que continua trazendo as telas-aba -- e é de lá que esta
    // tela lê se desenha os botões.
    path: '/tecnicos',
    name: 'TEC_1.1',
    component: Tecnicos,
    meta: { codigo: 'TEC_1.1', titulo: 'Técnicos' },
  },
  {
    // 🚨 A `TEC_1.2` NÃO DESENHA TELA: ela é a permissão de escrever (criar
    // técnico, mexer no valor, credenciar), e quem a lê é a própria TEC_1.1
    // para decidir se mostra os botões.
    //
    // ⚠️ MESMO ASSIM ELA PRECISA DE ROTA, e isto foi achado pela suíte
    // (`teste_router.py`): toda tela do registro tem de existir aqui, porque
    // `aba_de` tira do menu mas não impede alguém de chegar pelo endereço --
    // e aí a tela certa seria "não encontrada". Daí o redirecionamento: cai
    // em /tecnicos, que é onde se credencia de verdade.
    path: '/tecnicos/credenciar',
    name: 'TEC_1.2',
    redirect: { name: 'TEC_1.1' },
    meta: { codigo: 'TEC_1.2', titulo: 'Credenciamento de técnicos' },
  },
  {
    // 🔵 04/11: a ficha saiu de dentro da lista e virou tela, com seta de
    // voltar -- *"não gosto desse modelo de quando clico em 'abrir ficha', ele
    // cria uma pagina em cima da atual. fica feio"*.
    //
    // ⚠️ Vem DEPOIS de `/tecnicos/credenciar` e com o segmento `ficha` no
    // caminho: `/tecnicos/:id` casaria "credenciar" como id.
    //
    // ⚠️ `meta.codigo` é a própria TEC_1.1 -- é a mesma tela, em outro
    // caminho. Quem pode abrir a lista pode abrir a ficha; gravar é que
    // depende da TEC_1.2.
    path: '/tecnicos/ficha/:contatoId',
    name: 'tecnico-ficha',
    component: FichaDoTecnico,
    meta: { codigo: 'TEC_1.1', titulo: 'Ficha do técnico' },
  },
  {
    // Fora de /atendimento: ligação do MicroSIP não é conversa de WhatsApp, e
    // a aba é de auditoria (só do owner), não de atendimento.
    path: '/ligacoes',
    name: 'LIG_1.1',
    component: Ligacoes,
    meta: { codigo: 'LIG_1.1', titulo: 'Ligações' },
  },
  {
    // 🚨 Fora de /atendimento de propósito: é conversa entre ATENDENTES, e
    // nada daqui sai para o cliente. Pendurar em /atendimento faria o log
    // misturar "falou com cliente" e "falou com colega".
    path: '/chat',
    name: 'ATD_6.1',
    component: ChatInterno,
    meta: { codigo: 'ATD_6.1', titulo: 'Chat interno' },
  },
  {
    // Mesmo componente da ATD_1.1: a conversa abre AO LADO da lista, como o
    // 06_Conteudo_das_Telas desenha. Esta rota só entra já com uma escolhida.
    path: '/atendimento/:id',
    name: 'ATD_1.2',
    component: CaixaDeEntrada,
    meta: { codigo: 'ATD_1.2', titulo: 'Conversa', cheio: true },
  },

  {
    // 🚨 Subiu para fase 1 em 07/08. É a única tela que alcança cliente de
    // verdade em lote — o canal é irreversível.
    path: '/informativos',
    name: 'ATD_3.1',
    component: Informativos,
    meta: { codigo: 'ATD_3.1', titulo: 'Informativos' },
  },

  // 🔵 22/10: o PRIMEIRO painel, o da Operacao (opcao A, kanban pelas
  // situacoes da OS). Escolha dele entre tres mockups: "vamos de A somente
  // para a Operacao por enquanto".
  // 🔵 05/11: a PNL_1.2 e a PNL_1.3 entraram (as duas abas do Pos-venda),
  // por pedido dele. ⚠️ E O *"cada um com tela propria"* desta nota NAO
  // valeu: elas dividem a `PainelAba`, porque as colunas estao no banco e a
  // tela e a mesma. O que e proprio de cada uma e a ENTRADA no `telas.py`,
  // por causa da permissao. A PNL_1.4 (Contratual/Financeiro) espera as
  // colunas dele.
  {
    path: '/paineis/operacao',
    name: 'PNL_1.1',
    component: PainelOperacao,
    meta: { codigo: 'PNL_1.1', titulo: 'Operação', largo: true },
  },

  // 🔵 15/12: as rotas `/paineis/pos-venda` (PNL_1.2) e
  // `/paineis/pos-venda/realizado` (PNL_1.3) SAIRAM: o painel Pos-venda foi
  // eliminado por ele (*"pode eliminar, nada nasce ali"*). Os dois codigos
  // estao aposentados no `telas.py` e nao voltam. Quem abrir o endereco
  // antigo cai na regra geral de rota desconhecida.
  {
    // 🔵 06/11, ele: *"conclua e exiba o financeiro no paniel para owner"*.
    // 🚨 MESMA `PainelAba` das abas do Pós-venda: as colunas vivem no banco
    // (`pipeline_etapa`), não no código -- uma tela por painel seria copiar o
    // mesmo kanban quatro vezes.
    path: '/paineis/financeiro',
    name: 'PNL_1.4',
    component: PainelAba,
    meta: { codigo: 'PNL_1.4', aba: 'PNL_1.4',
            titulo: 'Financeiro', largo: true },
  },
  {
    // 🔵 06/11, ele: *"gere a mesmta tela do 'Financeiro' para o
    // 'Contratual'"*. Mesma `PainelAba`: as colunas vivem no banco.
    path: '/paineis/contratual',
    name: 'PNL_1.5',
    component: PainelAba,
    meta: { codigo: 'PNL_1.5', aba: 'PNL_1.5',
            titulo: 'Contratual', largo: true },
  },
  {
    // 🔵 18/11, ele: *"Nova aba2 no painel do Financeiro Movizap: 'Serviço dos
    // técnicos'"*.
    // 🚨 TELA PRÓPRIA, e não a `PainelAba`: as cinco colunas NÃO são etapas
    // nossas nem situações do ERP -- são estados do *artefato de pagamento*,
    // que vive no FPSL. A `PainelAba` desenharia cinco colunas vazias para
    // sempre, porque ela lê `pipeline_etapa` e esta aba não tem nenhuma.
    // 🚨 REGISTRO E ROTEADOR ANDAM JUNTOS: tela registrada no backend e
    // ausente daqui aparece no menu e leva para "não encontrada" -- aconteceu
    // em 06/08 com a ATD_5.1, e o `teste_router.py` compara os dois lados.
    path: '/paineis/servico-dos-tecnicos',
    name: 'PNL_1.6',
    component: PainelServicoDosTecnicos,
    meta: { codigo: 'PNL_1.6', aba: 'PNL_1.6',
            titulo: 'Serviço dos técnicos', largo: true },
  },
  {
    // 🔵 27/11, ele: um painel de Compras *"sem vinculo de OS somente por
    // formularios"*, *"nao precisa propor colunas alem da primeira: nova
    // solicitacoes"*, e *"sera somente interno"*.
    // 🚨 A `PainelAba` OUTRA VEZ, e é o ponto: nenhum `.vue` de painel nasceu
    // por causa desta tela. O cabeçalho, a coluna, o card fechado
    // (`CorpoDoCard`), o card aberto (`DialogoDeChamado`) e o CSS vêm inteiros
    // daqui -- a única coluna vive no banco (`pipeline_etapa`), como nas
    // outras três. Em 25/11 EDITAR aquele arquivo mexeu em quatro painéis
    // dele sem pedir; reusá-lo sem tocar nele é o contrário disso.
    // 🚨 REGISTRO E ROTEADOR ANDAM JUNTOS: a `PNL_1.7` entrou no
    // `movizap/telas.py` primeiro e o `teste_router.py` ficou VERMELHO até
    // esta linha existir -- era a trava funcionando, e é o mesmo defeito da
    // `ATD_5.1` em 06/08.
    path: '/paineis/compras',
    name: 'PNL_1.7',
    component: PainelAba,
    meta: { codigo: 'PNL_1.7', aba: 'PNL_1.7',
            titulo: 'Compras', largo: true },
  },

  // 🔵 22/10: a FRM_1.1, o que chega pelos formularios proprios.
  // 🚨 REGISTRO E ROTEADOR ANDAM JUNTOS: tela registrada no backend e ausente
  // daqui aparece no menu e leva para "nao encontrada" -- aconteceu em 06/08
  // com a ATD_5.1, e o `teste_router.py` compara os dois lados desde entao.
  {
    path: '/solicitacoes',
    name: 'FRM_1.1',
    component: Solicitacoes,
    meta: { codigo: 'FRM_1.1', titulo: 'Solicitações' },
  },

  // ---- CAD: cadastro ----
  {
    path: '/cadastro/clientes',
    name: 'CAD_1.1',
    component: Clientes,
    meta: { codigo: 'CAD_1.1', titulo: 'Clientes' },
  },
  {
    // As abas CAD_1.2.1/.2/.3 vivem DENTRO desta tela e não têm rota própria.
    // O código delas existe só como âncora de auditoria — ver o registro.
    path: '/cadastro/contatos',
    name: 'CAD_1.2',
    component: Contatos,
    meta: { codigo: 'CAD_1.2', titulo: 'Contatos' },
  },
  {
    path: '/cadastro/atendentes',
    name: 'CAD_2.1',
    component: Atendentes,
    meta: { codigo: 'CAD_2.1', titulo: 'Atendentes' },
  },
  {
    path: '/cadastro/times',
    name: 'CAD_2.2',
    component: Times,
    meta: { codigo: 'CAD_2.2', titulo: 'Times' },
  },

  // 🆕 09/12: os grupos MIGRADOS DO FPSL (Financeiro, Contratual, Cadastro).
  // Carregadas sob demanda: são telas de escritório, e não pesam no pacote de
  // quem só atende. Falam com o FPSL por `api/fpsl.js` (passagem /api/fpsl).
  {
    path: '/financeiro/resumo',
    name: 'REC_1.1',
    component: () => import('../telas/financeiro/FinanceiroResumo.vue'),
    meta: { codigo: 'REC_1.1', titulo: 'Resumo', largo: true },
  },
  {
    path: '/financeiro/contas-a-receber',
    name: 'CAR_1.1',
    component: () => import('../telas/financeiro/ContasAReceber.vue'),
    meta: { codigo: 'CAR_1.1', titulo: 'Contas a Receber', largo: true },
  },
  {
    path: '/financeiro/contas-a-receber/gerar',
    name: 'CAR_1.2',
    component: () => import('../telas/financeiro/GerarContasAReceber.vue'),
    meta: { codigo: 'CAR_1.2', titulo: 'Gerar Contas a Receber', largo: true },
  },
  {
    path: '/financeiro/cobranca',
    name: 'COB_1.1',
    component: () => import('../telas/financeiro/Cobranca.vue'),
    meta: { codigo: 'COB_1.1', titulo: 'Cobrança', largo: true },
  },
  {
    path: '/financeiro/conferencia',
    name: 'FIN_1.1',
    component: () => import('../telas/financeiro/ConferenciaFechamento.vue'),
    meta: { codigo: 'FIN_1.1', titulo: 'Conferência de Fechamento', largo: true },
  },
  {
    path: '/financeiro/regras-de-cobranca',
    name: 'COB_2.1',
    component: () => import('../telas/financeiro/RegrasDeCobranca.vue'),
    meta: { codigo: 'COB_2.1', titulo: 'Regras de Cobrança', largo: true },
  },
  {
    path: '/financeiro/gastos',
    name: 'FIN_3.1',
    component: () => import('../telas/financeiro/Gastos.vue'),
    meta: { codigo: 'FIN_3.1', titulo: 'Gastos', largo: true },
  },
  {
    path: '/financeiro/notas-fiscais',
    name: 'FIN_4.1',
    component: () => import('../telas/financeiro/NotasFiscais.vue'),
    meta: { codigo: 'FIN_4.1', titulo: 'Notas fiscais', largo: true },
  },
  {
    path: '/contratual/resumo',
    name: 'CTR_2.1',
    component: () => import('../telas/contratual/ContratualResumo.vue'),
    meta: { codigo: 'CTR_2.1', titulo: 'Resumo', largo: true },
  },
  {
    path: '/contratual/gestao',
    name: 'CTR_1.1',
    component: () => import('../telas/contratual/GestaoContratos.vue'),
    meta: { codigo: 'CTR_1.1', titulo: 'Gestão de Contratos', largo: true },
  },
  {
    path: '/contratual/movimentacao',
    name: 'CTR_2.2',
    component: () => import('../telas/contratual/Movimentacao.vue'),
    meta: { codigo: 'CTR_2.2', titulo: 'Movimentação', largo: true },
  },
  {
    path: '/contratual/auditoria',
    name: 'CTR_2.3',
    component: () => import('../telas/contratual/AuditoriaContratos.vue'),
    meta: { codigo: 'CTR_2.3', titulo: 'Auditoria de Contratos', largo: true },
  },
  {
    path: '/cadastro/resumo',
    name: 'CAD_3.1',
    component: () => import('../telas/cadastro/CadastroResumo.vue'),
    meta: { codigo: 'CAD_3.1', titulo: 'Resumo', largo: true },
  },
  {
    path: '/cadastro/empresas',
    name: 'CAD_3.2',
    component: () => import('../telas/cadastro/EmpresasPessoas.vue'),
    meta: { codigo: 'CAD_3.2', titulo: 'Empresas e Pessoas', largo: true },
  },
  {
    path: '/cadastro/parceiros',
    name: 'CAD_3.3',
    component: () => import('../telas/cadastro/Parceiros.vue'),
    meta: { codigo: 'CAD_3.3', titulo: 'Parceiros', largo: true },
  },
  {
    path: '/cadastro/interno',
    name: 'CAD_3.4',
    component: () => import('../telas/cadastro/Interno.vue'),
    meta: { codigo: 'CAD_3.4', titulo: 'Interno', largo: true },
  },
  // 🆕 10/12: o Catálogo de produtos e serviços (fase 1).
  {
    path: '/cadastro/catalogo',
    name: 'CAD_3.5',
    component: () => import('../telas/Catalogo.vue'),
    meta: { codigo: 'CAD_3.5', titulo: 'Catálogo', largo: true },
  },
  // 🆕 14/12: Operacional (OPE_1.1, 2.1, 3.1), telas do FPSL INTERNO pela ponte própria.
  {
    path: '/operacional/os',
    name: 'OPE_1.1',
    component: () => import('../telas/operacional/OrdemDeServico.vue'),
    meta: { codigo: 'OPE_1.1', titulo: 'Ordem de serviço', largo: true },
  },
  {
    path: '/operacional/tecnicos',
    name: 'OPE_2.1',
    component: () => import('../telas/operacional/HubTecnicos.vue'),
    meta: { codigo: 'OPE_2.1', titulo: 'Hub Técnicos', largo: true },
  },
  {
    path: '/operacional/checklist',
    name: 'OPE_3.1',
    component: () => import('../telas/operacional/ChecklistInterno.vue'),
    meta: { codigo: 'OPE_3.1', titulo: 'Checklist interno', largo: true },
  },
  // 🆕 09/12: Estoque (EST_1.x), telas do FPSL pela ponte.
  {
    path: '/estoque/resumo',
    name: 'EST_1.1',
    component: () => import('../telas/estoque/EstoqueResumo.vue'),
    meta: { codigo: 'EST_1.1', titulo: 'Resumo', largo: true },
  },
  {
    path: '/estoque/compras',
    name: 'EST_1.2',
    component: () => import('../telas/estoque/Compras.vue'),
    meta: { codigo: 'EST_1.2', titulo: 'Compras', largo: true },
  },
  {
    path: '/estoque/inventario',
    name: 'EST_1.3',
    component: () => import('../telas/estoque/Inventario.vue'),
    meta: { codigo: 'EST_1.3', titulo: 'Inventário', largo: true },
  },
  {
    path: '/estoque/base',
    name: 'EST_1.4',
    component: () => import('../telas/estoque/BaseTecnologica.vue'),
    meta: { codigo: 'EST_1.4', titulo: 'Base tecnológica', largo: true },
  },
  {
    path: '/estoque/relatorios',
    name: 'EST_1.5',
    component: () => import('../telas/estoque/Relatorios.vue'),
    meta: { codigo: 'EST_1.5', titulo: 'Relatórios', largo: true },
  },

  // ---- CFG: configuração ----
  //
  // 🚨 AS SEIS VIRARAM ABAS DA CFG_0.1 EM 27/08, e todas as sete rotas montam
  // o MESMO componente: a casca lê `meta.codigo` e abre na aba certa. É isso
  // que faz link antigo, favorito e histórico do navegador continuarem
  // funcionando -- e é isso que mantém `meta.codigo` significando a mesma
  // coisa que sempre significou, para a guarda e para a barra de status.
  //
  // 🚨 ROTA LITERAL ANTES DA COM PARÂMETRO continua valendo, e aqui a ordem
  // também importa por outro motivo: `/config` é prefixo de `/config/canais`.
  // Com `path` exato (sem `:qualquer`), o vue-router não confunde -- mas a
  // ordem escrita é a que se lê, então a genérica fica em cima.
  {
    path: '/config',
    name: 'CFG_0.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_0.1', titulo: 'Configurações' },
  },
  {
    path: '/config/canais',
    name: 'CFG_1.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_1.1', titulo: 'Canais' },
  },
  {
    path: '/config/ia/prompt',
    name: 'CFG_2.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_2.1', titulo: 'IA — prompt' },
  },
  {
    path: '/config/sync',
    name: 'CFG_3.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_3.1', titulo: 'Sincronização' },
  },
  {
    path: '/config/classificacoes',
    name: 'CFG_4.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_4.1', titulo: 'Classificações' },
  },
  {
    path: '/config/automacao',
    name: 'CFG_5.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_5.1', titulo: 'Automação por tipo' },
  },
  {
    // ⚠️ Dentro de Configurações por `aba_de` no registro do backend: a
    // rota existe, e é a casca que a monta como aba.
    //
    // 🚨 ATÉ 25/09 ESTE COMENTÁRIO MENTIA. Nascida em 28/08, esta rota (e as
    // de Atalhos, Eventos, Minha conta, Notificações e Mensagens rápidas, que
    // copiaram o padrão) montava a PÁGINA direto, não a casca: clicar na aba
    // abria a tela sem a barra de abas, e a pessoa ficava presa nela. Achado
    // pelo owner, que não encontrava as Notificações. Agora todas montam a
    // casca -- e `config_rotas.teste.js` reprova se uma voltar a montar direto.
    path: '/config/geral',
    name: 'CFG_7.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_7.1', titulo: 'Geral' },
  },
  {
    path: '/config/atalhos',
    name: 'CFG_6.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_6.1', titulo: 'Atalhos de teclado' },
  },
  {
    path: '/config/eventos',
    name: 'CFG_8.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_8.1', titulo: 'Eventos do WhatsApp' },
  },
  {
    path: '/config/minha-conta',
    name: 'CFG_10.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_10.1', titulo: 'Minha conta' },
  },
  {
    path: '/config/notificacoes',
    name: 'CFG_11.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_11.1', titulo: 'Notificações' },
  },
  {
    // 🟡 Ponta 4 do plano (21/10): a rota de pendências do vínculo tinha
    // dado e não tinha tela. Só owner, como a aba do orçamento.
    path: '/config/vinculo-tecnicos',
    name: 'CFG_14.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_14.1', titulo: 'Vínculo dos técnicos' },
  },
  {
    // 🔵 06/11, pedido dele: *"em configuração, crie uma aba de permissão para
    // os paineis, ali vou definir quem pode ver o que e por aba tbm"*.
    // 🚨 Só owner, e esta é a única aba que NÃO pode ser concedida por ela
    // mesma: ela concede o grupo "Painéis", e `CFG_15.1` é "Configuração".
    path: '/config/permissao-paineis',
    name: 'CFG_15.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_15.1', titulo: 'Permissão dos painéis' },
  },
  {
    // 🔵 11/11: a aba do *Checklist de Cards* (`CFG_17.1`). As rotas de modelo
    // existiam desde 04/11 SEM TELA -- esta é a porta que faltava.
    path: '/config/checklist-de-cards',
    name: 'CFG_17.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_17.1', titulo: 'Checklist de Cards' },
  },
  {
    // 🔵 29/12: a aba das caixas de e-mail compartilhadas (`CFG_18.1`).
    path: '/config/caixas-de-email',
    name: 'CFG_18.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_18.1', titulo: 'Caixas de e-mail' },
  },
  {
    // 🔵 11/11: a aba dos *Disparos Operação* (`CFG_16.1`). 🚨 Governa a
    // primeira coisa do painel que fala com o cliente sozinha -- e é por isso
    // que tudo nela nasce desligado.
    path: '/config/disparos-operacao',
    name: 'CFG_16.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_16.1', titulo: 'Disparos Operação' },
  },
  {
    // 🔵 Decisão 9 dele (19/10): a numeração do orçamento, só do owner.
    path: '/config/orcamento',
    name: 'CFG_13.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_13.1', titulo: 'Orçamento' },
  },
  {
    // 🔵 25/09 (Plano 3): Padrões, Minhas notas e Formulários.
    path: '/config/mensagens-rapidas',
    name: 'CFG_12.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_12.1', titulo: 'Mensagens rápidas' },
  },
  {
    path: '/config/telas',
    name: 'CFG_9.1',
    component: Configuracoes,
    meta: { codigo: 'CFG_9.1', titulo: 'Registro de telas' },
  },

  // ---- auxiliares ----
  {
    path: '/sem-permissao',
    name: 'sem-permissao',
    component: SemPermissao,
    meta: { titulo: 'Sem permissão' },
  },
  {
    path: '/',
    name: 'raiz',
    // sem tela própria: manda para a primeira tela que ESTE usuário enxerga
    redirect: () => ({ path: sessao.telas[0]?.rota || '/atendimento' }),
  },
  {
    path: '/:qualquer(.*)*',
    name: 'nao-encontrada',
    component: NaoEncontrada,
    meta: { titulo: 'Não encontrada' },
  },
]

export const router = createRouter({
  history: createWebHistory(),
  routes: rotas,
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(async (para) => {
  if (para.meta.publica) {
    // já logado não fica olhando a tela de login
    return autenticado.value ? { path: '/' } : true
  }

  // Recarregou a página com token guardado: recuperar quem é antes de decidir.
  if (!autenticado.value && temToken()) {
    await restaurar()
  }

  if (!autenticado.value) {
    return { name: 'login', query: para.fullPath === '/' ? {} : { destino: para.fullPath } }
  }

  const codigo = para.meta.codigo
  if (codigo && !codigosPermitidos.value.has(codigo)) {
    // O backend não listou esta tela para este usuário. Negar aqui é cortesia:
    // a barreira que vale é a rota do backend, que checa de novo.
    return { name: 'sem-permissao', query: { codigo } }
  }

  /* 🆕 09/12, dele: *"até que o usuário volte e dê o play novamente ... não
     consegue trocar de aba sem dar o play"*. Em pausa ou sem turno iniciado,
     só o Início abre (com a faixa do play). A jornada é lida uma vez por
     pessoa logada e de novo ao voltar para a aba (ver abaixo). */
  const quem = sessao.usuario?.login || sessao.usuario?.nome || null
  if (!jornada.lida || jornada.de !== quem) await lerJornada(quem)
  const desvio = destinoDaJornada(para)
  if (desvio) return desvio

  return true
})

/* 🆕 17/12 (auditoria do Financeiro): A TELA QUE NÃO ABRE DEPOIS DE UMA
   PUBLICAÇÃO. Cada tela é um arquivo com o hash do build no nome; publicado um
   build novo, quem estava com o painel aberto pedia o arquivo antigo, recebia
   404 e o clique não fazia NADA (medido em 16/12 12:09: 6 cliques em
   Conferência e 2 em Gastos). Aqui a falha de carregar a tela recarrega a
   página JÁ NA TELA PEDIDA, que vem com o build novo.
   🚨 UMA VEZ POR TELA A CADA 30 s: se o arquivo faltar de verdade, recarregar
   de novo seria laço. */
router.onError((erro, para) => {
  if (ehFalhaDeCarregarTela(erro) && para && para.fullPath) recarregarNaTela(para.fullPath)
})

/* 🆕 09/12: voltou para a aba (pausa feita noutra janela, ou virou o dia e o
   turno ainda não começou)? Relê a jornada UMA vez e, se precisar do play,
   leva ao Início. Sem laço: a jornada só muda por gesto ou pela virada do dia. */
if (typeof document !== 'undefined') {
  document.addEventListener('visibilitychange', async () => {
    if (document.hidden || !autenticado.value) return
    await lerJornada(sessao.usuario?.login || sessao.usuario?.nome || null)
    const atual = router.currentRoute.value
    const desvio = destinoDaJornada(atual)
    if (desvio && atual.name !== desvio.name) router.replace(desvio)
  })
}
