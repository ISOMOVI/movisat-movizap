"""Registro central das telas do MoviZap — fonte única de verdade.

Espelha o contrato do `abas.py` do MoviServer, com uma diferença: aqui cada
tela tem um CÓDIGO IMUTÁVEL (`ATD_1.1`, `CAD_1.2`...), e é ele que aparece na
barra de status, no log de auditoria e na permissão.

Regras que não mudam:
  - tela que não está aqui NÃO EXISTE: rota sem código registrado não sobe;
  - o código é imutável -- título, rota e arquivo podem mudar, código não;
  - código aposentado NUNCA é reaproveitado (faria o log antigo mentir);
  - o owner enxerga tudo, independente do que estiver gravado;
  - conta nova nasce sem nenhuma tela: falha fechado.

Ver `docs/03_Registro_Telas.md`.
"""

# `fase` documenta quando a tela entra. Só as de fase 1 sobem agora; as demais
# ficam registradas para o código já estar reservado e nunca ser reusado.
TELAS = [
    # ---- INI: a porta de entrada ----
    # 🚨 PRIMEIRA DA LISTA DE PROPÓSITO. A rota `/` do frontend redireciona
    # para `sessao.telas[0].rota` -- ser a primeira é o que faz esta tela ser
    # o destino de todo login, por senha ou pelo Google.
    {
        "codigo": "INI_1.1",
        "titulo": "Início",
        "rota": "/inicio",
        "icone": "bi-house",
        "descricao": "O que precisa de gente agora.",
        "grupo": "Início",
        "permissao": "atendimento",
        "fase": 1,
    },
    # ---- ATD: atendimento ----
    {
        "codigo": "ATD_1.1",
        "titulo": "WhatsApp",
        "rota": "/atendimento",
        "icone": "bi-chat-dots",
        "descricao": "Conversas abertas, por canal e por time.",
        "grupo": "Atendimento",
        "permissao": "atendimento",
        "fase": 1,
    },
    {
        "codigo": "ATD_1.2",
        "titulo": "Conversa",
        "rota": "/atendimento/{id}",
        "icone": "bi-chat-text",
        "descricao": "A conversa em si, com a ficha do cliente ao lado.",
        "grupo": "Atendimento",
        "permissao": "atendimento",
        "fase": 1,
    },
    {
        "codigo": "ATD_6.1",
        "titulo": "Chat interno",
        "rota": "/chat",
        "icone": "bi-chat-left-dots",
        # ⚠️ "entre atendentes" e não "com cliente" -- a descrição aparece na
        # CFG_9.1 e é o que distingue esta tela da caixa de entrada.
        "descricao": "Conversa entre atendentes. Não sai para o cliente.",
        "grupo": "Atendimento",
        "permissao": "atendimento",
        "fase": 1,
    },
    {
        # 🚨 MÓDULO PRÓPRIO, NÃO ATD -- e continua sendo. Decisão do usuário em
        # 10/08: *"jamais misturemos whatsapp com gmail, nunca"*. Caixa
        # própria, marcadores próprios, fila própria, código `EML`, rota e
        # permissão próprias. Foi ela que aposentou a `ATD_4.1`.
        #
        # 🔵 22/10, decisão dele: no MENU o item passa a morar dentro de
        # "Atendimento", abaixo do Chat interno (*"pessoal deu feedback que é
        # melhor nessa ordem"*), e ele confirmou que é **só visual**. Por isso
        # muda o `grupo` e NADA mais: o módulo não se mistura, só o lugar em
        # que o menu o desenha. Grupo é apresentação, não permissão -- é o que
        # o cabeçalho deste arquivo diz desde 21/10.
        #
        # ⚠️ 09/12: o grupo "E-mail", que ficava declarado e VAZIO, saiu de
        # GRUPOS (a Fase 0 do menu passou a usar aquela lista como ordem).
        "codigo": "EML_1.1",
        "titulo": "E-mail",
        "rota": "/email",
        "icone": "bi-envelope",
        "descricao": "Caixa de e-mail, separada do WhatsApp.",
        "grupo": "Atendimento",
        "permissao": "atendimento",
        "fase": 1,
    },
    {
        "codigo": "ATD_1.3",
        "titulo": "Fila",
        "rota": "/atendimento/fila",
        "icone": "bi-list-ol",
        "descricao": "Conversas esperando atendente.",
        "grupo": "Atendimento",
        "permissao": "equipe",
        "fase": 1,
    },
    {
        # Submódulo 5 porque 2 é a ficha do contato e 3/4 estão reservados
        # (Informativos e E-mail). Código não se reaproveita -- ver o doc.
        "codigo": "ATD_5.1",
        "titulo": "Histórico",
        "rota": "/atendimento/historico",
        "icone": "bi-clock-history",
        "descricao": "Conversas encerradas, pesquisáveis.",
        "grupo": "Atendimento",
        "permissao": "equipe",
        "fase": 1,
    },
    {
        # 🔵 22/10, decisao dele depois de ver os tres mockups lado a lado:
        # *"vamos de A somente para a Operacao por enquanto, mas bem
        # documentado para as demais futuramente"*.
        #
        # 🚨 O PRIMEIRO HABITANTE DO GRUPO "Paineis", que nasceu declarado e
        # vazio em 19/10. As colunas sao as 11 situacoes da OS do Harmonit
        # mais "Sem OS" e "Sem situacao" -- e o painel existe para a situacao
        # PASSAR A SER USADA (*"hoje ainda nao usamos a situacao da OS"*).
        #
        # ⚠️ `owner` por ora, como o plano diz (Etapa 3). Nao e `equipe`: o
        # card mostra a OS do Harmonit ao lado da solicitacao, e mover o card
        # vai ESCREVER no ERP.
        #
        # ⚠️ MODULO PROPRIO `PNL`: painel nao e atendimento (nao se responde
        # ninguem por ele) nem relatorio (nao se le e fecha) -- e uma fila que
        # se movimenta. Os outros tres paineis entram como PNL_1.2, 1.3 e 1.4
        # quando ele decidir, cada um com modulo e rota propria.
        "codigo": "PNL_1.1",
        "titulo": "Operação",
        "rota": "/paineis/operacao",
        "icone": "bi-kanban",
        "descricao": "Solicitações da Operação pela situação da OS.",
        "grupo": "Painéis",
        "permissao": "owner",
        "fase": 1,
    },
    # 🔵 15/12: AQUI MORAVAM A `PNL_1.2` E A `PNL_1.3`, as duas abas do painel
    # Pos-venda (Treinamentos e Pos-venda, de 05/11). Eliminadas por ele:
    # *"pode eliminar, nada nasce ali ... vai parar no CRM externo"*. Nunca
    # tiveram card. Os dois codigos estao em `CODIGOS_APOSENTADOS` e NAO
    # voltam; as abas, as 8 etapas e as concessoes sairam na migracao 154.
    {
        # 🔵 06/11, pedido dele: *"do 1"* -- as colunas do Financeiro, que era
        # a pendência de 05/11 -- seguido da lista das dez e de *"conclua e
        # exiba o financeiro no paniel para owner"*.
        #
        # 🚨 UMA ENTRADA, E NÃO QUATRO. O Pós-venda tem duas porque ele
        # escreveu DUAS listas de colunas; aqui a lista é uma, sob o título
        # "Colunas". ⚠️ O que havia sobre "abas do financeiro" era o exemplo de
        # permissão que ele marcou como *"Apenas exemplo"*, e a lista do §2.1 do
        # `MoviZap_Formularios_PLANO.md`, que é de FORMULÁRIOS, não de etapas.
        # Repartir dez colunas entre quatro abas inventadas seria escopo meu.
        #
        # 🚨 `owner`, E É A PALAVRA DELE: *"exiba o financeiro no paniel para
        # owner"*. ⚠️ E agora isso tem consequência nova: a aba `CFG_15.1`
        # (06/11) concede o grupo "Painéis", e a lista de concedíveis sai do
        # REGISTRO -- então esta tela aparece lá para ele marcar **sozinha**,
        # sem uma linha de código a mais. Era o desenho; esta entrada é a
        # primeira prova dele.
        #
        # ⚠️ AS COLUNAS NÃO MORAM AQUI, moram no banco (`pipeline_etapa`,
        # migração 096). Esta entrada é a PORTA: código, rota e quem entra.
        #
        # ⚠️ Código conferido contra `CODIGOS_APOSENTADOS` (só `ATD_4.1`) e
        # contra os códigos em uso: `PNL_1.4` estava livre, e era o reservado
        # pelo comentário da `PNL_1.1` desde 22/10.
        "codigo": "PNL_1.4",
        "titulo": "Financeiro",
        "rota": "/paineis/financeiro",
        "icone": "bi-cash-coin",
        "descricao": "Financeiro: da solicitação ao atendimento, em dez etapas nossas.",
        "grupo": "Painéis",
        "permissao": "owner",
        "fase": 1,
    },
    {
        # 🔵 06/11, pedido dele: *"Depois gere a mesmta tela do 'Financeiro'
        # para o 'Contratual'"*, com a lista de colunas colada em seguida.
        #
        # 🚨 DUAS LINHAS DA LISTA DELE NÃO ENTRARAM, e é leitura minha:
        # *"Regras de automação e gatilhos"* e *"pesquisar"* são a moldura da
        # tela de onde ele copiou (o link de automação e a caixa de busca do
        # CRM), não etapas de contrato -- a lista do Financeiro, meia hora
        # antes, vinha com o cabeçalho literal "Colunas" no mesmo lugar.
        # ⚠️ Está escrito nos Próximos Passos como PERGUNTA ABERTA, e o
        # conserto é uma linha da migração 097.
        #
        # 🚨 `owner`, e é a palavra dele: *"eleas ja devem aparecer no menu
        # para owner"*. ⚠️ Com a `CFG_15.1` (de hoje mais cedo), esta tela
        # aparece na aba de permissão **sozinha** -- a lista de concedíveis sai
        # do grupo "Painéis" do registro, não de lista escrita à mão.
        #
        # ⚠️ AS COLUNAS NÃO MORAM AQUI, moram no banco (`pipeline_etapa`,
        # migração 097). Esta entrada é a PORTA: código, rota e quem entra.
        #
        # ⚠️ Código conferido contra `CODIGOS_APOSENTADOS` (só `ATD_4.1`) e
        # contra os códigos em uso: `PNL_1.5` estava livre. O comentário da
        # `PNL_1.1` reservava 1.2/1.3/1.4 para os outros três painéis -- o
        # Pós-venda gastou DUAS (1.2 e 1.3, porque são duas abas), então o
        # Financeiro ficou com 1.4 e o Contratual com 1.5.
        "codigo": "PNL_1.5",
        "titulo": "Contratual",
        "rota": "/paineis/contratual",
        "icone": "bi-file-earmark-text",
        "descricao": "Contratual: de elaborar o contrato aos três desfechos.",
        "grupo": "Painéis",
        "permissao": "owner",
        "fase": 1,
    },
    {
        # 🔵 18/11, pedido dele: *"Nova aba2 no painel do Financeiro Movizap:
        # 'Serviço dos técnicos'"* — as cinco colunas do pagamento de técnico,
        # da varredura automática até o arquivo do Procfy.
        #
        # 🚨 ESTA ABA NÃO É COMO AS OUTRAS, e por isso tem tela própria em vez
        # de reusar o `PainelAba.vue`: as cinco colunas **não são etapas
        # nossas nem situações do ERP** — são estados do *artefato de
        # pagamento*, que vive no FPSL. O `quadro_da_aba` desenharia cinco
        # colunas vazias para sempre.
        #
        # 🔵 *"É possível fazer tudo no FPSL com as rotas e etc, mas o painel é
        # aqui"*: os dados e os gestos moram lá (3 tabelas + 12 rotas de
        # ponte), e esta entrada é a PORTA.
        #
        # ⚠️ Código conferido contra `CODIGOS_APOSENTADOS` e contra os em uso:
        # `PNL_1.6` estava livre. O Financeiro já tinha a `PNL_1.4`, e 🔵 ele
        # disse em 06/11 que *"o financeiro tera suas proprias abas"* — esta é
        # a segunda.
        #
        # 🚨 NASCE SÓ OWNER, como toda aba nova. ⚠️ E aqui pesa mais que no
        # resto: esta tela move dinheiro e gera o arquivo que vai ao Procfy.
        "codigo": "PNL_1.6",
        "titulo": "Serviço dos técnicos",
        "rota": "/paineis/servico-dos-tecnicos",
        "icone": "bi-cash-coin",
        "descricao": "Pagamento dos técnicos: da movimentação ao arquivo do "
                     "Procfy, em cinco colunas.",
        "grupo": "Painéis",
        # 🚨 `aba_de` -> NÃO VIRA ITEM DE MENU, e é a correção dele de
        # 05/11: *"só aba principal no menu. As demais são dentro dela
        # já"*. A `PNL_1.3` já segue isso no Pós-venda.
        #
        # ⚠️ EU ERREI ISTO PRIMEIRO e o `teste_menu_grupos` me pegou: sem
        # este campo, o Financeiro ganharia DOIS itens de menu, que é
        # exatamente o que ele mandou não fazer. A tela continua
        # existindo, com rota e permissão próprias -- o que ela não ganha
        # é linha no menu, porque se chega nela pela TIRA DE ABAS de
        # dentro do Financeiro.
        "aba_de": "PNL_1.4",
        "permissao": "owner",
        "fase": 1,
    },
    {
        # 🔵 27/11, dele: *"proponha um novo de compras, sem vinculo de OS
        # somente por formularios e controle de compras, nao precisa propor
        # colunas alem da primeira: nova solicitacoes"*, e depois *"sera
        # somente interno"*.
        #
        # 🚨 ITEM PRÓPRIO NO MENU, escolha dele perguntada e respondida em
        # 27/11 -- por isso **sem `aba_de`**. Compras não é desdobramento de
        # painel nenhum: não é aba do Financeiro nem do Contratual.
        #
        # ⚠️ AS COLUNAS NÃO MORAM AQUI, moram no banco (`pipeline_etapa`,
        # migração 122) -- e é UMA só, "Nova solicitação". Esta entrada é a
        # PORTA: código, rota e quem entra.
        #
        # ⚠️ Código conferido contra `CODIGOS_APOSENTADOS` (só `ATD_4.1`) e
        # contra os códigos em uso: `PNL_1.7` estava livre. As seis anteriores
        # vão da `PNL_1.1` à `PNL_1.6`.
        #
        # 🚨 NASCE SÓ OWNER, como toda aba nova -- e aqui há um desencontro
        # DELIBERADO de permissão: quem **pede** compra usa o botão do Chat
        # interno (`ATD_6.1`, permissão `atendimento`); quem **vê o painel** é
        # owner. Se os dois fossem owner, nove de dez não poderiam pedir.
        #
        # 🆕 18/12 (lista dele de 17/12): *"Compras vira aba do Financeiro,
        # mantendo funcionamento e amarrações"*. A decisão de 27/11 ("item
        # próprio no menu, sem `aba_de`") foi trocada por ele. Mudou SÓ a
        # apresentação: `aba_de` aqui e `painel_aba.painel = 'financeiro'`
        # (migração 163). Código, rota, permissão, colunas, formulário e o
        # "Registrar compra" são os mesmos.
        # ⚠️ Quem tem Compras e NÃO tem o Financeiro (4 pessoas em 18/12)
        # continua com o item "Compras" no menu: o `MenuLateral` só esconde a
        # aba cuja tela-mãe a pessoa alcança.
        "codigo": "PNL_1.7",
        "titulo": "Compras",
        "rota": "/paineis/compras",
        "icone": "bi-cart",
        "descricao": "Compras: a sugestão interna que chega pelo formulário, "
                     "sem OS.",
        "grupo": "Painéis",
        "aba_de": "PNL_1.4",
        "permissao": "owner",
        "fase": 1,
    },
    {
        # 🔵 22/10: a tela que recebe o que chega pelos formularios proprios
        # (`forms.movisat.com.br`). Modulo `FRM`, nao ATD: formulario nao e
        # conversa -- tem definicao, tem campo obrigatorio e tem anexo, e
        # nenhuma dessas tres coisas existe numa mensagem.
        #
        # 🔵 11/11, DECISAO DELE: *"deixe exclusiva ao owner mesmo assim"*.
        # Era `equipe` (owner + admin) desde 22/10, pela mesma regua da Fila e
        # do Historico -- a solicitacao traz dado de cadastro (CNPJ, endereco,
        # valor) de quem ainda nao e cliente. Ele apertou mais.
        #
        # ✅ E ISSO CONSERTA UM DESENCONTRO MEDIDO em 11/11: a FRM_1.1 era
        # `equipe` e a PNL_1.1 (o painel que APONTA para ela, com o link "Ver o
        # chamado em Solicitacoes") e `owner` -- entao o admin via a
        # solicitacao e nao via o card. Agora as duas pedem o mesmo.
        #
        # ⚠️ EFEITO: o selo de solicitacoes novas no menu e o interruptor de
        # aviso da CFG_11.1 dependem de alcancar esta tela, entao os dois
        # deixam de existir para o admin. E consequencia da decisao, nao
        # defeito.
        #
        # ⚠️ O GRUPO E "Atendimento" DE PROPOSITO, e nao "Paineis": esta tela e
        # a CAIXA do que chega (ler, mudar estado, baixar anexo), e painel e
        # outra coisa -- fila que se movimenta pela situacao da OS.
        #
        # 🚨 22/10, fim do dia: o grupo "Paineis" DEIXOU de estar vazio -- a
        # `PNL_1.1` (Operacao) entrou nele. Esta tela continua em
        # "Atendimento", e e decisao, nao sobra.
        "codigo": "FRM_1.1",
        "titulo": "Solicitações",
        "rota": "/solicitacoes",
        "icone": "bi-ui-checks",
        "descricao": "O que chega pelos formulários próprios.",
        "grupo": "Atendimento",
        "permissao": "owner",
        "fase": 1,
    },
    # ---- 🆕 09/12: GRUPOS MIGRADOS DO FPSL (Financeiro, Contratual, Cadastro) ----
    # 🔵 Dele: *"devem seguir o estilo do painel movizap"* e *"abrir
    # inicialmente somente para o owner e depois irem para a tela de
    # permissões de visualização"* (CFG_15.1, uma página por grupo).
    # O FPSL continua DONO do dado e da regra: a tela fala com as mesmas rotas
    # do painel dele pela passagem `/api/fpsl/...` (`ponte_painel_fpsl.py`).
    # 🚨 `FIN_2.1` (Fechamento Técnicos) NÃO veio: extinta por ele em 09/12,
    # substituída pelo painel do MoviZap. Os códigos `REC/CAR/COB/FIN/CTR` são
    # os do FPSL; os do Cadastro viraram `CAD_3.x` (CAD_2.x já é Atendentes/Times).
    {
        "codigo": "REC_1.1",
        "titulo": "Resumo",
        "rota": "/financeiro/resumo",
        "icone": "bi-graph-up",
        "descricao": "Receita por competência: o que entrou e de onde.",
        "grupo": "Financeiro",
        "subgrupo": "Contas",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "CAR_1.1",
        "titulo": "Contas a Receber",
        "rota": "/financeiro/contas-a-receber",
        "icone": "bi-receipt",
        "descricao": "Pré-fatura por cliente: fixo do contrato e variável das OS.",
        "grupo": "Financeiro",
        "subgrupo": "Contas",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "CAR_1.2",
        "titulo": "Gerar Contas a Receber",
        "rota": "/financeiro/contas-a-receber/gerar",
        "icone": "bi-file-earmark-plus",
        "descricao": "Fechar a competência, gerar o CSV e marcar o recebido.",
        "grupo": "Financeiro",
        "subgrupo": "Contas",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "COB_1.1",
        "titulo": "Cobrança",
        "rota": "/financeiro/cobranca",
        "icone": "bi-cash-stack",
        "descricao": "O que foi cobrado, o que entrou e quem deve.",
        "grupo": "Financeiro",
        "subgrupo": "Contas",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "FIN_1.1",
        "titulo": "Conferência de Fechamento",
        "rota": "/financeiro/conferencia",
        "icone": "bi-clipboard-check",
        "descricao": "OS finalizadas conferidas antes do fechamento.",
        "grupo": "Financeiro",
        "subgrupo": "Técnicos",
        "permissao": "owner",
        "fase": 1,
    },
    {
        # 🆕 09/12, dele (E6): *"Hoje, com padrão meu"*. Canais, prazos e
        # modelos de mensagem da cobrança. 🚨 NASCEM DESLIGADAS e esta tela NÃO
        # envia nada: guardar a regra não é disparar -- ligar o envio é outra
        # decisão dele (o canal já foi restrito por disparo em 08/12).
        "codigo": "COB_2.1",
        "titulo": "Regras de Cobrança",
        "rota": "/financeiro/regras-de-cobranca",
        "icone": "bi-bell",
        "descricao": "Canais, prazos e modelos de mensagem da cobrança.",
        "grupo": "Financeiro",
        "subgrupo": "Contas",
        "permissao": "owner",
        "fase": 1,
    },
    {
        # 🆕 09/12, dele (E7): lançamento livre de gasto, com categoria e
        # centro de custo. `FIN_3.1` porque é a tela de DESPESA (o FPSL reservou
        # o raciocínio: FIN é despesa, REC é o que entra). Dinheiro em
        # CENTAVOS inteiros no FPSL (a lição do `SUM` em TEXT).
        "codigo": "FIN_3.1",
        "titulo": "Gastos",
        "rota": "/financeiro/gastos",
        "icone": "bi-wallet2",
        "descricao": "Lançamento de gastos por categoria e centro de custo.",
        "grupo": "Financeiro",
        "subgrupo": "Despesas",
        "permissao": "owner",
        "fase": 1,
    },
    {
        # 29/12/2026, dele: "ja pode propor a aba notas fiscais ... apenas a aba lista para consulta, no padrao
        # das demais"; mockup aprovado no mesmo dia. So consulta; o dado mora no FPSL interno (banco proprio de leitura).
        "codigo": "FIN_4.1",
        "titulo": "Notas fiscais",
        "rota": "/financeiro/notas-fiscais",
        "icone": "bi-file-earmark-text",
        "descricao": "Notas fiscais de serviço emitidas, para consulta.",
        "grupo": "Financeiro",
        "subgrupo": "Contas",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "CTR_2.1",
        "titulo": "Resumo",
        "rota": "/contratual/resumo",
        "icone": "bi-graph-up",
        "descricao": "Carteira, termos e movimentos dos contratos.",
        "grupo": "Contratual",
        "subgrupo": "Contratos",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "CTR_1.1",
        "titulo": "Gestão de Contratos",
        "rota": "/contratual/gestao",
        "icone": "bi-file-earmark-text",
        "descricao": "Contratos por cliente: ficha, termos e placas.",
        "grupo": "Contratual",
        "subgrupo": "Contratos",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "CTR_2.2",
        "titulo": "Movimentação",
        "rota": "/contratual/movimentacao",
        "icone": "bi-arrow-left-right",
        "descricao": "Conferir um termo e gravar no contrato do cliente.",
        "grupo": "Contratual",
        "subgrupo": "Contratos",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "CTR_2.3",
        "titulo": "Auditoria de Contratos",
        "rota": "/contratual/auditoria",
        "icone": "bi-search",
        "descricao": "O que o contrato diz contra o que a carteira tem.",
        "grupo": "Contratual",
        "subgrupo": "Contratos",
        "permissao": "owner",
        "fase": 1,
    },
    # ---- CAD: cadastro ----
    {
        "codigo": "CAD_3.1",
        "titulo": "Resumo",
        "rota": "/cadastro/resumo",
        "icone": "bi-graph-up",
        "descricao": "O cadastro unificado em números.",
        "grupo": "Cadastro",
        "subgrupo": "Entidades",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "CAD_3.2",
        "titulo": "Empresas e Pessoas",
        "rota": "/cadastro/empresas",
        "icone": "bi-buildings",
        "descricao": "A base unificada de clientes (FPSL + Harmonit).",
        "grupo": "Cadastro",
        "subgrupo": "Entidades",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "CAD_3.3",
        "titulo": "Parceiros",
        "rota": "/cadastro/parceiros",
        "icone": "bi-person-badge",
        "descricao": "Técnicos, oficinas e fornecedores.",
        "grupo": "Cadastro",
        "subgrupo": "Entidades",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "CAD_1.1",
        "titulo": "Clientes",
        "rota": "/cadastro/clientes",
        "icone": "bi-building",
        "descricao": "Clientes, sincronizados do Harmonit ou criados aqui.",
        "grupo": "Cadastro",
        "subgrupo": "Entidades",
        "permissao": "cadastro",
        "fase": 1,
    },
    {
        "codigo": "CAD_1.2",
        "titulo": "Contatos",
        "rota": "/cadastro/contatos",
        "icone": "bi-person-lines-fill",
        "descricao": "Pessoas, seus telefones e papéis.",
        "grupo": "Cadastro",
        "subgrupo": "Entidades",
        "permissao": "cadastro",
        "fase": 1,
    },
    {
        "codigo": "CAD_2.1",
        "titulo": "Atendentes",
        "rota": "/cadastro/atendentes",
        "icone": "bi-people",
        "descricao": "Contas do painel e o que cada uma enxerga.",
        # 🔵 `equipe` e não `owner` desde 24/09: o `admin` administra a equipe
        # (ver PERFIS). O que protege o owner DENTRO da tela está em `main.py`,
        # `_so_owner_mexe_no_owner` -- a permissão da tela não basta.
        "grupo": "Cadastro",
        "subgrupo": "Equipe",
        "permissao": "equipe",
        "fase": 1,
    },
    {
        "codigo": "CAD_2.2",
        "titulo": "Times",
        "rota": "/cadastro/times",
        "icone": "bi-diagram-2",
        "descricao": "Times que recebem transferência, e quem está em cada um.",
        "grupo": "Cadastro",
        "subgrupo": "Equipe",
        "permissao": "equipe",
        "fase": 1,
    },
    {
        "codigo": "CAD_3.4",
        "titulo": "Interno",
        "rota": "/cadastro/interno",
        "icone": "bi-house-gear",
        "descricao": "Cadastros internos da Movisat.",
        "grupo": "Cadastro",
        "subgrupo": "Equipe",
        "permissao": "owner",
        "fase": 1,
    },
    # 🆕 10/12: o CATÁLOGO de produtos e serviços (fase 1; migração 144).
    # 🔵 Dele: *"uma base de produtos e serviços ... como a do Harmonit, só
    # que aqui no MoviZap"*. Nasce `owner` e entra na página "Cadastro" da
    # CFG_15.1, como as demais do grupo. Dado do MoviZap (não passa pela ponte).
    # ---- 🆕 14/12: OPERACIONAL (OPE_1.1, 2.1, 3.1) -- dados no FPSL INTERNO (o
    # novo, `~/fpsl_interno`), pela passagem `/api/fpsl-interno`. 🔵 Dele: o grupo
    # tem TRÊS itens -- Ordem de serviço · Hub Técnicos · Checklist interno --,
    # *"inicialmente somente owner"*; o FPSL atual não participa. ⚠️ O inventário
    # do cliente NÃO é daqui: é do Contratual (aba na ficha do cliente, CTR_1.1).
    # A primeira versão de 14/12 era UMA tela com cartões e abas que ninguém
    # pediu (Veículos/Termo/Pendências); ele mandou refazer no mesmo dia.
    {
        "codigo": "OPE_1.1",
        "titulo": "Ordem de serviço",
        "rota": "/operacional/os",
        "icone": "bi-clipboard-check",
        "descricao": "As OS: lista, ficha, itens, técnico, finalizar e reabrir; gerar do termo.",
        "grupo": "Operacional",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "OPE_2.1",
        "titulo": "Hub Técnicos",
        "rota": "/operacional/tecnicos",
        "icone": "bi-person-gear",
        "descricao": "As OS de cada técnico, e o caminho para Técnicos, Agenda, Orçamentos e pagamento.",
        "grupo": "Operacional",
        # 🔵 28/12, dele, sobre tirar Técnicos, Agenda e Orçamentos do menu e pôr dentro do Hub:
        # *"só dê a mesma permissão dele para quem tem o 'técnicos'"*. A `TEC_1.1` é
        # `atendimento`; o Hub passa a ser também, e por isso as três podem ser `aba_de` dele
        # sem trancar a porta de ninguém (`teste_telas.py`).
        # 🚨 O Hub NÃO abre o resto do FPSL interno: quem só tem a `OPE_2.1` passa pela ponte
        # apenas para LER as OS por técnico (`ponte_fpsl_interno.conferir`).
        "permissao": "atendimento",
        "fase": 1,
    },
    {
        "codigo": "OPE_3.1",
        "titulo": "Checklist interno",
        "rota": "/operacional/checklist",
        "icone": "bi-card-checklist",
        "descricao": "O checklist do técnico (respostas e preenchimento) e a conferência por etapa.",
        "grupo": "Operacional",
        "permissao": "owner",
        "fase": 1,
    },
    # ---- 🆕 09/12: ESTOQUE (EST_1.x) -- dados no FPSL (`/painel/api/estoque`),
    # pela passagem `/api/fpsl/estoque`. 🔵 Dele: "seguindo a mesma lógica das
    # demais"; nascem `owner` e entram na página "Estoque" da CFG_15.1.
    # Saldo nasce zerado; o envio de compras ao Harmonit nasce desligado.
    {
        "codigo": "EST_1.1",
        "titulo": "Resumo",
        "rota": "/estoque/resumo",
        "icone": "bi-box-seam",
        "descricao": "Os itens do inventário por tipo, grupo e subgrupo, e o que está nos veículos.",
        "grupo": "Estoque",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "EST_1.2",
        "titulo": "Compras",
        "rota": "/estoque/compras",
        "icone": "bi-cart-plus",
        "descricao": "Compras de aparelhos, chips e acessórios; recebidas entram no saldo.",
        "grupo": "Estoque",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "EST_1.3",
        "titulo": "Inventário",
        "rota": "/estoque/inventario",
        "icone": "bi-clipboard-data",
        "descricao": "Itens do estoque com o código do catálogo, classificação, saldo por estado e contagem.",
        "grupo": "Estoque",
        "permissao": "owner",
        "fase": 1,
    },
    # 🔵 15/12, dele: *"o catálogo deve ser movido para esse grupo do estoque"*.
    # O código CAD_3.5 e a rota ficam (são a identidade das concessões e dos
    # favoritos); muda o GRUPO. O item do estoque é o produto do catálogo.
    {
        "codigo": "CAD_3.5",
        "titulo": "Catálogo",
        "rota": "/cadastro/catalogo",
        "icone": "bi-collection",
        "descricao": "Produtos, serviços e adicionais, com preço padrão.",
        "grupo": "Estoque",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "EST_1.4",
        "titulo": "Base tecnológica",
        "rota": "/estoque/base",
        "icone": "bi-cpu",
        "descricao": "Rastreadores e chips que estão nos veículos dos clientes.",
        "grupo": "Estoque",
        "permissao": "owner",
        "fase": 1,
    },
    {
        "codigo": "EST_1.5",
        "titulo": "Relatórios",
        "rota": "/estoque/relatorios",
        "icone": "bi-bar-chart",
        "descricao": "Fora de veículo e instalados por modelo, saldo por estado, chips.",
        "grupo": "Estoque",
        "permissao": "owner",
        "fase": 1,
    },
    # ---- CFG: configuração ----
    #
    # 🚨 AS SEIS TELAS DE CONFIGURAÇÃO VIRARAM ABAS DE UMA SÓ (27/08, decisão
    # do usuário). O campo `aba_de` é o que faz isso: a tela CONTINUA existindo
    # com código, rota e permissão próprios -- ela só deixa de ser item de
    # menu. Link antigo não quebra, a permissão continua valendo tela a tela e
    # o `teste_router.py` continua comparando registro contra roteador.
    #
    # 🚨 O `aba_de` PRECISA SAIR EM `do_usuario()` TAMBÉM. Descoberto validando
    # antes de escrever: aquela função monta a resposta à mão, com quatro
    # campos, e um campo novo aqui simplesmente não chegaria ao frontend --
    # falha calada, com o menu igual e a suíte verde.
    #
    # 🚨 A POSIÇÃO IMPORTA E NÃO É ESTÉTICA. A rota `/` do frontend manda para
    # `sessao.telas[0].rota`: a primeira tela do registro é a tela de entrada
    # de todo login. Por isso a CFG_0.1 entra AQUI, no bloco das CFG, e não no
    # topo -- a INI_1.1 continua sendo a primeira, como o comentário dela diz.
    #
    # 🚨 CÓDIGO NOVO, NUNCA REAPROVEITADO. `CFG_0.1` estava livre e não está em
    # CODIGOS_APOSENTADOS (que tem só `ATD_4.1`) -- conferido antes de
    # escrever. Reaproveitar código faz o log antigo mentir.
    {
        "codigo": "CFG_0.1",
        "titulo": "Configurações",
        "rota": "/config",
        "icone": "bi-sliders",
        "descricao": "As configurações do painel, em abas. O interruptor da IA mora aqui.",
        # 🚨 `atendimento` E NÃO `owner` DESDE 22/09, e a casca não concede nada:
        # cada aba continua com a permissão dela, e o `Configuracoes.vue` só
        # desenha as que `sessao.telas` traz. Owner vê as dez; atendente vê
        # uma -- Minha conta (Atalhos passou a `owner` em 24/09).
        #
        # ⚠️ ERA UMA PORTA TRANCADA. `CFG_6.1` e `CFG_10.1` nasceram
        # `atendimento` ("cada um mexe em SI MESMO"), mas têm `aba_de` -- e o
        # `MenuLateral` pula toda tela com `aba_de`. Sem item de menu e com o
        # `/config` em `owner`, as duas telas PESSOAIS não tinham entrada
        # nenhuma: 9 dos 10 atendentes ativos só chegariam nelas digitando a
        # URL. A tabela de preferência tinha UMA linha, a do owner.
        "grupo": "Configuração",
        "permissao": "atendimento",
        "fase": 1,
    },
    {
        "codigo": "CFG_1.1",
        "titulo": "Canais",
        "rota": "/config/canais",
        "icone": "bi-whatsapp",
        "descricao": "Conectar e acompanhar os números de WhatsApp.",
        "permissao": "owner",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        "codigo": "CFG_2.1",
        "titulo": "IA — prompt",
        "rota": "/config/ia/prompt",
        "icone": "bi-robot",
        "descricao": "Versões do prompt e o que a IA pode fazer.",
        "permissao": "owner",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        "codigo": "CFG_3.1",
        "titulo": "Sincronização",
        "rota": "/config/sync",
        "icone": "bi-arrow-repeat",
        "descricao": "Leitura do Harmonit: a cada 12h e sob demanda.",
        "permissao": "owner",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        "codigo": "CFG_4.1",
        "titulo": "Classificações",
        "rota": "/config/classificacoes",
        "icone": "bi-tags",
        "descricao": "Motivos de fechamento de conversa.",
        "permissao": "owner",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    # 🚨 CÓDIGO NOVO, NUNCA REAPROVEITADO. `CFG_5.1` estava livre e não está
    # em CODIGOS_APOSENTADOS -- conferido antes de escrever. Reaproveitar
    # código faz o log antigo mentir.
    {
        "codigo": "CFG_5.1",
        "titulo": "Automação por tipo",
        "rota": "/config/automacao",
        "icone": "bi-robot",
        "descricao": "O que roda sozinho quando chega mensagem, por tipo de contato.",
        "permissao": "owner",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        # 🚨 OS INTERRUPTORES DO SISTEMA MORAM AQUI (28/08). Ele mandou
        # conferir se todos tinham chegado à aba de Configurações, e dois não
        # tinham: `jornada_ativa` acionava em ATENDENTES, tela de cadastro, e
        # `avaliacao_ativa` não tinha acionador em tela nenhuma.
        #
        # ⚠️ `owner`: interruptor que muda o painel inteiro não é de quem
        # atende.
        "codigo": "CFG_7.1",
        "titulo": "Geral",
        "rota": "/config/geral",
        "icone": "bi-sliders",
        "descricao": "Os interruptores que valem para o painel inteiro.",
        "permissao": "owner",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        # 🚨 NASCE DE UMA PERGUNTA DELE QUE DERRUBOU UM RECURSO MEU: *"quem
        # pediu esses atalhos? ou eles já são nativos do WhatsApp?"*. Ninguém
        # pediu -- `j`/`k` vêm do Gmail --, e um deles (`a`) assumia conversa
        # sem perguntar. A resposta dele foi esta tela: *"crie nas
        # configurações tela de atalhos e interruptor desligado para eles e
        # permita edição por lá também"*.
        #
        # 🔵 `owner` DESDE 24/09, decisão dele: *"pode exibir a atalhos somente
        # para o owner tbm"*. Nasceu `atendimento` ("cada pessoa edita o
        # PRÓPRIO teclado").
        #
        # 🚨 O "ENVIAR COM ENTER" NÃO SAIU JUNTO. Ele morava nesta mesma
        # permissão, e a Caixa de entrada, o Chat interno e o E-mail o leem de
        # `/api/eu/atalhos`: fechar só a tela devolveria 403 aos atendentes, as
        # três telas cairiam no desligado em silêncio e a decisão de 22/09
        # (Enter ligado para todos) morreria sem ninguém ver. Ler as próprias
        # preferências e gravar o Enter passaram a `get_usuario`, como foto e
        # estado; ligar atalhos e trocar teclas continuam presos a esta tela.
        "codigo": "CFG_6.1",
        "titulo": "Atalhos de teclado",
        "rota": "/config/atalhos",
        "icone": "bi-keyboard",
        "descricao": "As teclas de cada tela. Nascem desligadas.",
        "permissao": "owner",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        # 🟡 S13, 15/09: a rota `/api/webhook/eventos` existia desde o começo
        # e só era alcançável por `curl`. Foi ela que achou, em 27/08, o
        # `listMessage` e o `listResponseMessage` que nenhuma consulta tinha
        # visto -- um deles era uma pessoa respondendo a um menu.
        "codigo": "CFG_8.1",
        "titulo": "Eventos do WhatsApp",
        "rota": "/config/eventos",
        "icone": "bi-broadcast",
        "descricao": "O que o WhatsApp mandou, cru. Para ver formato novo.",
        "permissao": "owner",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        "codigo": "CFG_9.1",
        "titulo": "Registro de telas",
        "rota": "/config/telas",
        "icone": "bi-list-check",
        "descricao": "Este registro, para conferência e auditoria.",
        "permissao": "owner",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        # 🔵 Pedido dele em 17/09: *"central de perfil 'minha conta' para foto
        # de usuario, dados de perfil, tipo de envio 'entrer ou clique'"*. O
        # status é 🟢 pedido do Rodrigo, trazido em 15/09.
        #
        # 🚨 O `atendente.estado` JÁ EXISTIA desde a 001, com três valores, e
        # não chegava a tela nenhuma -- por isso ele lembrava do status e não
        # o via. A 044 acrescentou o quarto (`offline`) e esta tela é o
        # produto que faltava em cima da coluna.
        #
        # ⚠️ `atendimento` e não `owner`: cada um mexe em SI MESMO. Era a mesma
        # razão da CFG_6.1 até 24/09, e é o contrário do que vale para as telas de
        # cadastro, onde se edita a ficha dos outros.
        "codigo": "CFG_10.1",
        "titulo": "Minha conta",
        "rota": "/config/minha-conta",
        "icone": "bi-person-circle",
        "descricao": "Sua foto, seus dados, como você envia e como você está.",
        "permissao": "atendimento",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        # 🔵 24/09: *"o sistema de notificações ficara em configuração, cada um
        # poderá ajustar o seu tom, volume - com minimo de 1 (1 até 5), pisca
        # aba obrigatoriamente"*. `atendimento` pela razão da Minha conta: cada
        # um mexe no SEU tom. O liga/desliga por pessoa é do owner e mora na
        # mesma tela, num bloco que só ele vê -- a trava está na rota.
        "codigo": "CFG_11.1",
        "titulo": "Notificações",
        "rota": "/config/notificacoes",
        "icone": "bi-bell",
        "descricao": "O som, a aba piscando e o aviso no canto da tela quando chega mensagem numa conversa sua.",
        "permissao": "atendimento",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        # 🔵 25/09 (Plano 3): *"pode criar uma aba disso nas configurações ...
        # Owner e admin criam as do tipo 'Padrões'; outra aba é 'Minhas Notas'
        # onde ela pode criar as notas dela"*, e *"Formulários"* (links).
        # `atendimento` pela razão da Minha conta: cada um mexe nas SUAS notas
        # -- e sem isso seria a porta trancada de 28/08. Quem escreve Padrões e
        # Formulários (owner e admin) é conferido na rota.
        "codigo": "CFG_12.1",
        "titulo": "Mensagens rápidas",
        "rota": "/config/mensagens-rapidas",
        "icone": "bi-lightning",
        "descricao": "Textos prontos para a conversa: padrões da equipe, suas notas e formulários.",
        "permissao": "atendimento",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        # 🚨 SUBIU PARA FASE 1 EM 07/08. Decisão do usuário: "o informativo é o
        # que vai enviar, sem resposta de cliente". O canal foi pareado no
        # mesmo dia e já entrega (TESTE BOT com DELIVERY_ACK em 2s).
        #
        # ⚠️ É a única tela do sistema que ALCANÇA CLIENTE DE VERDADE em lote.
        # O canal é irreversível: mensagem enviada não volta.
        "codigo": "ATD_3.1",
        "titulo": "Informativos",
        "rota": "/informativos",
        "icone": "bi-megaphone",
        "descricao": "Disparo de boleto e aviso, com ritmo e teto por hora.",
        "grupo": "Atendimento",
        "permissao": "informativos",
        "fase": 1,
    },
    # ---- reservados: código já ocupado, tela ainda não existe ----
    {
        "codigo": "CFG_2.2",
        "titulo": "IA — analytics",
        "rota": "/config/ia/analytics",
        "icone": "bi-graph-up",
        "descricao": "Custo, resolução sem humano e o que ela não soube.",
        # 12/08: era "admin". O perfil saiu do vocabulário -- ver PERFIS.
        "permissao": "owner",
        "fase": 2,
    },
    # ---- LIG: ligações do MicroSIP ----
    {
        # 🔵 15/10: *"considere que vamos precisar de uma aba nova no Movizap
        # para 'Ligações' - a idéia é um grid simples que tenha as ligações do
        # historico do MicroSip, consultadas por cliente - ja da base Movizap,
        # ou por Atendente, ou por data ou por numero, etc"*.
        #
        # 🚨 NASCEU SÓ DO OWNER E DUROU UM DIA. Em 15/10, poucas horas depois:
        # *"pode exibir a aba para todos"*. Virou permissão `atendimento` em
        # vez de permissão própria concedida a cada perfil, porque é isso que
        # o `test_admin_ve_exatamente_o_que_ele_decidiu` prevê ("tela nova de
        # atendimento entra sozinha -- é a permissão"): o conjunto fechado do
        # admin, que guarda a frase dele de 24/09, continua intacto.
        #
        # ⚠️ Fica de fora o perfil `cadastro` (só CAD_1.1/CAD_1.2). Se for para
        # lá também, volta a ser permissão própria, concedida perfil a perfil.
        #
        # 🚨 Todo atendente passa a poder OUVIR, BAIXAR e EXPORTAR. O rastro de
        # `ligacao_exportacao` deixa de ser detalhe: é a única resposta para
        # "quem levou o quê".
        #
        # ⚠️ Módulo novo (LIG). Até 21/10 o menu tirava o nome do grupo do
        # prefixo, e `LIG` precisava estar no mapa do `MenuLateral` para não
        # aparecer cru. 🔵 Em 19/10 ele pediu Ligações DENTRO de Atendimento:
        # por isso esta tela leva `grupo` explícito abaixo, e o prefixo `LIG`
        # sobrou só como fallback em `GRUPO_PELO_PREFIXO`.
        "codigo": "LIG_1.1",
        "titulo": "Ligações",
        "rota": "/ligacoes",
        "icone": "bi-telephone",
        "descricao": "Ligações do MicroSIP: por cliente, atendente, data ou número.",
        # 🔵 09/12, dele: Orçamentos, Técnicos e Ligações foram para o
        # "Cadastro" (subgrupo "Operação"). Só o lugar no menu muda.
        "grupo": "Cadastro",
        "subgrupo": "Operação",
        "permissao": "atendimento",
        "fase": 1,
    },
    # ---- ATD_7.1: a tela de Agendamentos (21/10) ----
    {
        # 🔵 Decisão 14 dele (19/10): **Agendamentos é TELA**, em Atendimento,
        # **aberta a todo atendente** -- por isso `atendimento`, e não
        # permissão própria concedida perfil a perfil.
        #
        # 🚨 ISTO NÃO É O `agenda.py`. Aquele é a agenda do Google que alimenta
        # a tela Início, e o topo dele diz desde que nasceu que **não é um
        # calendário** -- virar calendário faria a Início deixar de ser "o que
        # precisa de você". O calendário é esta tela.
        #
        # ⚠️ Código conferido contra `CODIGOS_APOSENTADOS` (só `ATD_4.1`).
        "codigo": "ATD_7.1",
        "titulo": "Agendamentos",
        "rota": "/agendamentos",
        # 🔵 28/12, dele: *"a aba 'Técnicos' já pode vir para dentro da aba dele em 'Hub
        # técnicos'; bem como agendas e orçamentos; 'Serviços e pagamentos' ainda não"*.
        # Só APRESENTAÇÃO: quem alcança o Hub (`OPE_2.1`) deixa de ver este item solto no
        # menu e chega por dentro do Hub; quem não alcança continua com o item, como antes
        # (a regra da mãe presente, do `MenuLateral`). Rota e permissão não mudam.
        "aba_de": "OPE_2.1",
        "icone": "bi-calendar-check",
        "descricao": "Os serviços agendados: semana, grid e as ações de cada compromisso.",
        "permissao": "atendimento",
        "grupo": "Atendimento",
        "fase": 1,
    },
    # ---- ORC_1.1: a aba Orçamentos (26/10) ----
    {
        # 🔵 26/10: *"Painel de orçamento salvo para consulta apenas;
        # Consultar em grid os orçamentos aba nova 'Orçamentos' (como das
        # ligações)"*.
        #
        # 🔵 Permissão decidida por ele no mesmo dia: **todo atendente**, igual
        # à LIG_1.1 que é o molde que ele pediu -- e coerente com quem EMITE,
        # que já precisa só de `ATD_1.2` (a mesma permissão `atendimento`).
        # Fica de fora só o perfil `cadastro`.
        #
        # ⚠️ A CFG_13.1, que configura a NUMERAÇÃO, continua só do owner. Ver e
        # configurar são coisas diferentes: aqui ninguém mexe no documento.
        #
        # 🚨 SÓ CONSULTA, e isto é regra do domínio, não falta de tempo:
        # orçamento emitido não muda de conteúdo (o `reenviar` remonta o MESMO
        # papel). A tela diz isso em texto, no molde do card do PNL_1.1 que
        # explica por que não se arrasta.
        #
        # ⚠️ Módulo novo (ORC). Painel não é a mesma coisa que documento
        # emitido: `ATD` é conversa, `LIG` é ligação, `ORC` é o papel que saiu
        # com número. Código conferido contra `CODIGOS_APOSENTADOS`.
        "codigo": "ORC_1.1",
        "titulo": "Orçamentos",
        "rota": "/orcamentos",
        # 🔵 28/12, dele: *"a aba 'Técnicos' já pode vir para dentro da aba dele em 'Hub
        # técnicos'; bem como agendas e orçamentos; 'Serviços e pagamentos' ainda não"*.
        # Só APRESENTAÇÃO: quem alcança o Hub (`OPE_2.1`) deixa de ver este item solto no
        # menu e chega por dentro do Hub; quem não alcança continua com o item, como antes
        # (a regra da mãe presente, do `MenuLateral`). Rota e permissão não mudam.
        "aba_de": "OPE_2.1",
        "icone": "bi-receipt-cutoff",
        "descricao": "Os orçamentos emitidos: número, técnico, valor, OS e o PDF.",
        "permissao": "atendimento",
        # 🔵 09/12, dele: Orçamentos, Técnicos e Ligações foram para o
        # "Cadastro" (subgrupo "Operação"). Só o lugar no menu muda.
        "grupo": "Cadastro",
        "subgrupo": "Operação",
        "fase": 1,
    },
    # ---- TEC_1.1 e TEC_1.2: os técnicos (04/11) ----
    {
        # 🔵 04/11: *"no Movizap, abaixo de 'orçamentos' vamos propor uma tela
        # CRUD dos tecnicos (...) mas vamos, nessa aba ter uma ficha de cada 1.
        # como no formulario de credenciamento (...) Dai o cadastro do tecnico e
        # validação dele passará por essa tela."*
        #
        # ⚠️ "abaixo de Orçamentos" é LITERAL: a ordem do menu é a ordem desta
        # lista, e esta entrada vem logo depois da ORC_1.1 de propósito.
        #
        # 🔵 Permissão decidida por ele no mesmo dia: *"Ler todo atendente,
        # escrever owner e admin."* Esta é a metade que LÊ -- quem monta
        # orçamento precisa ver o preço e o endereço do técnico, e um 403 aqui
        # derrubaria a tela de quem atende, que é exatamente o que aconteceu
        # com a lista de classificações até 23/09.
        #
        # ⚠️ Módulo novo (TEC). Técnico não é conversa (ATD), não é o cadastro
        # de clientes e contatos (CAD) e não é documento emitido (ORC): é
        # CADASTRO DE PRESTADOR, com credenciamento, tabela de preço e um
        # endereço que outra tela consome. Prefixo novo se registra também em
        # `tests/teste_telas.py`.
        "codigo": "TEC_1.1",
        "titulo": "Técnicos",
        "rota": "/tecnicos",
        # 🔵 28/12, dele: *"a aba 'Técnicos' já pode vir para dentro da aba dele em 'Hub
        # técnicos'; bem como agendas e orçamentos; 'Serviços e pagamentos' ainda não"*.
        # Só APRESENTAÇÃO: quem alcança o Hub (`OPE_2.1`) deixa de ver este item solto no
        # menu e chega por dentro do Hub; quem não alcança continua com o item, como antes
        # (a regra da mãe presente, do `MenuLateral`). Rota e permissão não mudam.
        "aba_de": "OPE_2.1",
        # ⚠️ NÃO é `bi-person-vcard`: aquele já é o da `CFG_14.1` (Vínculo dos
        # técnicos), e duas telas de técnico com o mesmo desenho no menu é o
        # tipo de detalhe que faz alguém clicar na errada.
        "icone": "bi-person-badge",
        "descricao": "A ficha de cada técnico: endereço fixo, tabela de preço e o credenciamento.",
        "permissao": "atendimento",
        # 🔵 09/12, dele: Orçamentos, Técnicos e Ligações foram para o
        # "Cadastro" (subgrupo "Operação"). Só o lugar no menu muda.
        "grupo": "Cadastro",
        "subgrupo": "Operação",
        "fase": 1,
    },
    {
        # 🚨 ESTA NÃO É UMA TELA: é a CHAVE DA ESCRITA. `aba_de` tira do menu,
        # e o que ela faz é dar um código para as rotas de gravar ficha, preço
        # e credenciamento exigirem.
        # ⚠️ Ela TEM rota no frontend (`/tecnicos/credenciar`, que redireciona
        # para `/tecnicos`), e não por capricho: `teste_router.py` cobra rota
        # para toda tela do registro, porque `aba_de` esconde do menu mas não
        # impede alguém de chegar pelo endereço -- e aí a tela seria "não
        # encontrada", como a ATD_5.1 em 06/08. É a régua da CFG_4.1 (ler é de quem usa, escrever é de quem
        # decide), com a diferença de que ali a casca é o /config e aqui a
        # tela-mãe é a própria TEC_1.1.
        #
        # 🔵 `equipe` É EXATAMENTE "OWNER E ADMIN", que foi o que ele pediu:
        # em `PERFIS`, `admin` concede {atendimento, equipe} e `atendimento`
        # concede só {atendimento}. Não foi preciso inventar permissão nova nem
        # mexer nos perfis -- mexer em PERFIS é decisão dele, não minha.
        #
        # ⚠️ EFEITO COLATERAL DECLARADO: `equipe` é a mesma permissão de Times
        # e Atendentes. Quem puder administrar a equipe passa a poder editar
        # preço de técnico. Hoje isso é o mesmo conjunto de pessoas (owner e
        # admin); se um dia ele quiser separar, aí sim nasce uma permissão
        # própria, com a palavra dele.
        #
        # 🚨 `aba_de` + PERMISSÃO APERTADA JÁ TRANCOU A PORTA DE 9 EM 10 (M10).
        # Aqui não tranca: a TEC_1.1 é `atendimento` e abre para todos. O que
        # falta a quem não tem esta chave são os BOTÕES, e a tela diz em texto
        # o que acontece -- não quem decidiu.
        # 🔵 13/11, DECISÃO DELE: *"a aba 'tecnicos' do MoviZap precisa aparecer
        # para todos e todos ter permissão de editar as fichas dos técnicos,
        # bem como o botão '+ novo tecnico'"* -- e, perguntado sobre o alcance,
        # *"sim, todos editam tudo"*.
        #
        # 🚨 O QUE ISSO ABRE, POR ESCRITO: todo atendente passa a poder mexer no
        # PREÇO DE CUSTO do técnico, credenciar e criar técnico novo. Era de
        # owner e admin (`equipe`) desde 04/11, pela regra dele de então: *"Ler
        # todo atendente, escrever owner e admin"*. A decisão de hoje substitui
        # aquela -- não é engano, é troca com autorização.
        # ⚠️ A chave CONTINUA existindo: ela é o código que as rotas de escrita
        # exigem. O que mudou foi quem a tem.
        "codigo": "TEC_1.2",
        "titulo": "Credenciamento de técnicos",
        "rota": "/tecnicos/credenciar",
        "icone": "bi-patch-check",
        "descricao": "Quem pode cadastrar técnico, mexer no valor dos serviços e credenciar.",
        "permissao": "atendimento",
        # 🔵 09/12, dele: Orçamentos, Técnicos e Ligações foram para o
        # "Cadastro" (subgrupo "Operação"). Só o lugar no menu muda.
        "grupo": "Cadastro",
        "subgrupo": "Operação",
        "fase": 1,
        "aba_de": "TEC_1.1",
    },
    # ---- CFG_13.1: a numeração do orçamento (21/10) ----
    {
        # 🔵 Decisão 9 dele: numeração própria do orçamento, com **aba de
        # configuração exclusiva do owner**.
        #
        # ⚠️ `aba_de` -> não vira item de menu, e é assim que as outras CFG_*
        # funcionam: a casca é o `/config`, e cada aba tem a permissão dela.
        "codigo": "CFG_13.1",
        "titulo": "Orçamento",
        "rota": "/config/orcamento",
        "icone": "bi-receipt",
        "descricao": "O próximo número de orçamento a ser emitido.",
        "permissao": "owner",
        "grupo": "Configuração",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    # ---- CFG_14.1: o vinculo dos tecnicos (21/10) ----
    {
        # 🟡 Ponta 4 do plano: a rota `/api/tecnicos-harmonit/pendencias`
        # entrou no ar em 21/10 **sem tela nenhuma** -- porta trancada, o
        # defeito que a casa já catalogou. A alternativa honesta era tirar
        # a rota.
        #
        # 🚨 SÓ LEITURA. Ela mostra os três buracos de cadastro; não
        # conserta nada. 🔵 A conclusão é dele, de 21/10: *"nenhuma regra
        # resolve -- é trabalho de cadastro"*. Quem vincula à mão é a ficha
        # do contato, na conversa.
        #
        # ⚠️ `aba_de` -> não vira item de menu: a casca é o `/config`, como
        # em todas as CFG_*.
        #
        # ⚠️ Código conferido contra `CODIGOS_APOSENTADOS` (só `ATD_4.1`).
        "codigo": "CFG_14.1",
        "titulo": "Vínculo dos técnicos",
        "rota": "/config/vinculo-tecnicos",
        "icone": "bi-person-vcard",
        "descricao": "O que falta para o agendamento achar o técnico na OS do Harmonit.",
        "permissao": "owner",
        "grupo": "Configuração",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        # 🔵 11/11, pedido dele: *"Em configurações tela nova de 'Disparos
        # Operação' -> Deixar o campo de menagens que são enviadas em cada etapa
        # do fluxo com interruptor de 'ligado e desligado'"* · *"nasce em branco
        # e com interruptor desligado ainda, na tela de config exclusiva
        # owner"*.
        #
        # 🚨 ESTA ABA GOVERNA A PRIMEIRA COISA DO PAINEL QUE FALA COM O CLIENTE
        # SOZINHA. Até aqui, nada no painel enviava nada sem alguém clicar. O
        # que protege é a mensagem nascer vazia e desligada -- e o banco não
        # deixar ligar vazia (CHECK da migração 102).
        #
        # 🔵 `owner` pela régua que ele fixou no mesmo dia: *"toda tela nova
        # nasce somente owner"*.
        #
        # ⚠️ Código reservado desde 11/11 de manhã, e havia trava provando que
        # seguia livre (`teste_checklist_de_cards`). A trava muda de alvo agora:
        # passa a afirmar que a `CFG_16.1` **existe** e é dos disparos.
        "codigo": "CFG_16.1",
        "titulo": "Disparos Operação",
        "rota": "/config/disparos-operacao",
        "icone": "bi-send",
        "descricao": "A mensagem que cada etapa manda ao cliente.",
        "permissao": "owner",
        "grupo": "Configuração",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        # 🔵 11/11, sugestão minha que ele aceitou: *"boa sugestão, pode fazer
        # uma outra aba só para isso de 'Checklist de Cards' vamos centralizar
        # os fixos ali"*.
        #
        # 🚨 ESTA ABA NASCE PARA ROTAS QUE JÁ EXISTIAM SEM TELA. As rotas de
        # modelo do checklist estão no ar desde 04/11, com permissão da Geral
        # (`CFG_7.1`) -- e **ninguém nunca pôde usá-las**, porque não havia tela
        # nenhuma e nenhuma trava as cobria. Código no ar sem porta e sem trava
        # é pior que código ausente: parece pronto.
        #
        # ⚠️ A PERMISSÃO DE ESCRITA MUDA DE `CFG_7.1` PARA CÁ, e é o certo:
        # mexer na lista da etapa muda o card de todo mundo, e agora existe uma
        # tela cuja única função é isso. Ler continua sendo de quem opera
        # (`PNL_1.1`) -- o card precisa saber onde há checklist.
        #
        # 🔵 `owner` por decisão dele de 11/11: *"toda tela nova nasce somente
        # owner"*.
        #
        # ⚠️ Código conferido contra `CODIGOS_APOSENTADOS` e contra os códigos
        # em uso: `CFG_17.1` está livre. A `CFG_16.1` fica reservada para os
        # *Disparos Operação*, que é a outra aba que ele pediu no mesmo dia.
        "codigo": "CFG_17.1",
        "titulo": "Checklist de Cards",
        "rota": "/config/checklist-de-cards",
        "icone": "bi-list-check",
        "descricao": "A lista fixa de cada etapa do painel da Operação.",
        "permissao": "owner",
        "grupo": "Configuração",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        # 🔵 29/12/2026, dele: "o Rodrigo logará em um painel e definirá neste
        # quem verá qual e-mail nas abas - [...] aba tela de configurações que
        # aparecerá para ele e owner apenas". Nasce `owner`; o Rodrigo entra por
        # concessão nomeada (`tela_concedida`, migração 172), não por perfil --
        # o perfil admin daria a aba também a quem não deve administrar caixa.
        # ⚠️ Código conferido contra os em uso e os aposentados: `CFG_18.1` livre.
        "codigo": "CFG_18.1",
        "titulo": "Caixas de e-mail",
        "rota": "/config/caixas-de-email",
        "icone": "bi-envelope-at",
        "descricao": "As caixas compartilhadas e quem vê cada uma na tela de E-mail.",
        "permissao": "owner",
        "grupo": "Configuração",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        # 🔵 06/11, pedido dele: *"em configuração, crie uma aba de permissão
        # para os paineis, ali vou definir quem pode ver o que e por aba tbm,
        # como notará que o pós venda ja possui abas"*.
        #
        # 🚨 ESTA ABA É A PRIMEIRA QUE CONCEDE TELA. Até 06/11 a permissão do
        # MoviZap era só por PERFIL (`PERFIS` abaixo), e perfil não sabe dizer
        # *"esta pessoa, esta aba"*. A tabela `tela_concedida` (migração 095) é
        # a lista de exceções nomeadas, e o `pode_acessar` lá embaixo a honra
        # ANTES de recusar tela `owner`.
        #
        # 🚨 ELA CONCEDE SÓ O GRUPO "PAINÉIS", e a trava é no backend
        # (`permissao_paineis.codigos_concediveis`), não na tela. Uma aba de
        # marcar caixas é fácil de generalizar por descuido, e generalizada ela
        # concederia `CFG_1.1` -- os canais do WhatsApp.
        #
        # ⚠️ `owner` E ASSIM FICA: quem concede painel é ele. Esta é a única
        # entrada do registro cuja permissão NÃO pode ser concedida por ela
        # mesma, porque não é do grupo "Painéis" -- escrito de propósito, para
        # ninguém se conceder a própria chave.
        #
        # ⚠️ Código conferido contra `CODIGOS_APOSENTADOS` (só `ATD_4.1`) e
        # contra os códigos em uso: `CFG_15.1` estava livre.
        "codigo": "CFG_15.1",
        "titulo": "Permissão dos painéis",
        "rota": "/config/permissao-paineis",
        "icone": "bi-shield-lock",
        "descricao": "Quem vê cada painel e cada aba de painel.",
        "permissao": "owner",
        "grupo": "Configuração",
        "fase": 1,
        "aba_de": "CFG_0.1",
    },
    {
        "codigo": "REL_1.1",
        "titulo": "Relatórios",
        "rota": "/relatorios",
        "icone": "bi-file-earmark-bar-graph",
        "descricao": "Volume, tempo de resposta, desfecho.",
        # 12/08: era "admin". O perfil saiu do vocabulário -- ver PERFIS.
        "permissao": "owner",
        "fase": 3,
    },
]

FASE_ATUAL = 1

# Perfis são conjuntos de permissão, e permissão só existe se alguma tela a usa.
# 🚨 `admin` SAIU EM 12/08, e o que ele destravava era NADA. Como permissão,
# aparecia em duas telas -- CFG_2.2 (Fase 2) e REL_1.1 (Fase 3) --, nenhuma das
# quais existe. Como perfil, dava `atendimento` + `cadastro` e mais o `admin`
# que não abria nada: o alcance real era idêntico a ter os dois outros. A doc,
# enquanto isso, prometia que um admin configuraria Canais e Sincronização --
# e o código nunca permitiu, porque `pode_acessar` recusa tela `owner` a quem
# não é owner. Ninguém usava: 1 owner e 3 atendimento na base.
#
# Decisão do usuário: **owner é o único administrador, e não nascem mais
# owners.** As duas telas futuras viraram `owner` e o CHECK de
# `atendente.perfil` perdeu o valor (migração 024).
#
# ⚠️ Perfil desconhecido devolve conjunto VAZIO, que é menu vazio. Se sobrasse
# alguém com `perfil = 'admin'`, ele perderia tudo em silêncio -- por isso a
# migração recusa rodar se existir linha assim, em vez de converter no escuro.
#
# 🔵 `admin` VOLTOU EM 24/09, com alcance novo e decidido por ele: *"o perfil
# admin deve possuir exibição de telas de atendimento + Times + Atendentes +
# Configurações > Minha conta, apenas"*. Não é mais o admin de 12/08: agora
# destrava uma permissão que existe (`equipe`, Times e Atendentes) e nada de
# `cadastro`. O owner continua único (migração 051). Minha conta já vem com
# `atendimento`, e as outras abas do /config são `owner`.
PERFIS = {
    "owner": None,  # None = tudo, inclusive o que é só do owner
    "admin": {"atendimento", "equipe"},
    "atendimento": {"atendimento"},
    "cadastro": {"cadastro"},
}

# 🚨 CÓDIGO APOSENTADO NUNCA VOLTA. Esta lista existe para ninguém
# "redescobrir" um número livre daqui a três meses e fazer o log antigo mentir.
#
#   ATD_4.1  reservado para e-mail na fase 2, quando e-mail seria mais um canal
#            de atendimento. Aposentado em 10/08: decisão do usuário de que
#            e-mail JAMAIS se mistura com WhatsApp -- virou EML_1.1, módulo
#            próprio. A tela nunca existiu, então nada foi logado com ele.
#
#   PNL_1.2  as duas abas do painel Pos-venda (Treinamentos e Pos-venda), de
#   PNL_1.3  05/11. Aposentadas em 15/12: decisao dele de eliminar o painel
#            (*"pode eliminar, nada nasce ali ... vai parar no CRM externo"*).
#            Nenhum card nasceu nelas; o log de acesso antigo as cita, e por
#            isso os numeros nao voltam.
CODIGOS_APOSENTADOS = {"ATD_4.1", "PNL_1.2", "PNL_1.3"}

CODIGOS_VALIDOS = {t["codigo"] for t in TELAS}
PERMISSOES_VALIDAS = {t["permissao"] for t in TELAS}

# ---------------------------------------------------------------------------
# Agrupamento do menu -- APRESENTAÇÃO, não permissão.
#
# 🚨 ATÉ 21/10 O GRUPO SAÍA DO PREFIXO DO CÓDIGO, dentro do `MenuLateral.vue`.
# Era isso que tornava impossível pôr "Ligações" dentro de Atendimento sem
# mudar o código da tela -- e código é imutável por regra deste registro.
# Agora o grupo é DADO da tela, e o prefixo virou só o fallback.
#
# ⚠️ O FALLBACK É OBRIGATÓRIO. Tela sem `grupo` continua caindo onde caía
# ontem; sem ele, toda tela que esta entrega não tocou mudaria de lugar, e
# rótulo que sai do lugar é regressão.
GRUPO_PELO_PREFIXO = {
    "ATD": "Atendimento",
    "CAD": "Cadastro",
    "CFG": "Configuração",
    "EML": "E-mail",
    "INI": "Início",
    "LIG": "Ligações",
    # 26/10: a ORC_1.1 leva `grupo` explícito ("Atendimento"), então este
    # fallback nunca é usado hoje -- ele existe para o dia em que alguém
    # acrescentar uma tela ORC sem `grupo` e o menu desenharia "ORC" cru.
    "ORC": "Atendimento",
    "REL": "Relatórios",
    # 04/11: idem para TEC -- a TEC_1.1 leva `grupo` explícito, e este fallback
    # existe para o dia em que alguém acrescentar uma tela TEC sem ele.
    "TEC": "Atendimento",
}

# Os grupos que EXISTEM, e os subgrupos de cada um.
#
# 🔵 19/10, decisão dele: o menu abre em "grupos e subgrupos", e um grupo
# pode ser criado aqui VAZIO -- ele só aparece na tela quando tiver a primeira
# tela dentro. É o `MenuLateral` que não desenha grupo sem item visível; esta
# lista só declara que ele existe.
#
# ⚠️ ATÉ 22/10 O EXEMPLO DISSO ERA "Painéis › Operacional". Não é mais: o
# grupo "Painéis" ganhou a `PNL_1.1` e o subgrupo saiu (ver abaixo). Quem
# ficou vazio e declarado é o **"E-mail"**, desde que o item do e-mail passou
# a morar dentro de "Atendimento" -- por decisão dele, no mesmo dia.
#
# 🆕 09/12 (Fase 0 do menu): A ORDEM NA TELA PASSOU A SAIR DAQUI. Até hoje
# ela saía da ordem de `TELAS` e esta lista era letra morta (📏 medido: ninguém
# a lia; "E-mail" estava declarado e nunca aparecia). `do_usuario` ordena
# pelos grupos NESTA ordem e, dentro do grupo, pela ordem do registro.
# ⚠️ "Início" continua o primeiro: a rota `/` redireciona para
# `sessao.telas[0].rota`. Financeiro e Contratual entram já declarados para a
# migração dos grupos do FPSL (ficam vazios -- e invisíveis -- até ter tela).
GRUPOS = {
    "Início": [],
    "Atendimento": [],
    "Painéis": [],
    # 🆕 14/12: o grupo do FPSL interno (OPE_1.x). ⚠️ Em 22/10 saiu daqui um
    # SUBGRUPO "Operacional" que nunca teve tela; este é GRUPO, e tem a OPE_1.1.
    "Operacional": [],
    "Financeiro": [],
    "Contratual": [],
    "Cadastro": [],
    "Estoque": [],
    "Configuração": [],
    "Relatórios": [],
    # 🔵 22/10: o subgrupo "Operacional" SAIU, e isto fecha a pendencia 6 do
    # plano (*"alinhar o nome do subgrupo com o painel"*). Ele foi declarado em
    # 19/10 e nunca teve tela; o painel dele chama-se "Operação", e manter os
    # dois nomes faria o menu desenhar "Paineis › Operacional › Operação".
    # Os quatro paineis sao ITENS do grupo, sem subgrupo.
}


def grupo_da(tela: dict) -> str:
    """O grupo de menu desta tela. Sem `grupo` gravado, vale o prefixo."""
    prefixo = tela["codigo"].split("_")[0]
    return tela.get("grupo") or GRUPO_PELO_PREFIXO.get(prefixo, prefixo)


class CodigoDeTelaInvalido(Exception):
    """Levantada quando uma rota referencia um código que não existe.

    É erro de programação, não de uso: por isso estoura em vez de degradar.
    """


def por_codigo(codigo: str) -> dict:
    for t in TELAS:
        if t["codigo"] == codigo:
            return t
    raise CodigoDeTelaInvalido(
        f"{codigo!r} não está no registro. Tela sem código registrado não sobe -- "
        f"ver docs/03_Registro_Telas.md"
    )


def ativas() -> list[dict]:
    """Só as telas da fase atual. As reservadas existem, mas não sobem."""
    return [t for t in TELAS if t["fase"] <= FASE_ATUAL]


def pode_acessar(usuario: dict, codigo: str) -> bool:
    """As TRÊS portas, nesta ordem: owner · concessão nomeada · perfil.

    🚨 A CONCESSÃO NOMEADA VENCE O `permissao: owner` DA TELA, e é a regra que
    06/11 acrescentou (migração 095, aba `CFG_15.1`). 🔵 Pedido dele: *"em
    configuração, crie uma aba de permissão para os paineis, ali vou definir
    quem pode ver o que e por aba tbm"*. Sem esta linha a aba nova gravaria sem
    efeito: as três telas de painel são `owner`, e o `return False` abaixo
    recusava todo mundo -- não existia caminho de concessão nenhum.

    ⚠️ A TELA NÃO É REBAIXADA. Ela continua `owner` no registro, e quem não tem
    linha em `tela_concedida` continua barrado. O que a concessão cria é uma
    exceção NOMEADA, com autor e hora -- e só o grupo "Painéis" é concedível,
    trava que vive no `permissao_paineis.py`, não aqui.

    ⚠️ `telas_concedidas` vem do `auth.buscar_usuario`, que a lê do banco a cada
    requisição. Ela NÃO está no token: revogar na aba vale no próximo clique da
    pessoa, e não no próximo login dela.
    """
    if usuario.get("owner"):
        return True
    if codigo in set(usuario.get("telas_concedidas") or ()):
        return True
    tela = por_codigo(codigo)
    if tela["permissao"] == "owner":
        return False
    return tela["permissao"] in set(usuario.get("permissoes") or [])


def do_usuario(usuario: dict) -> list[dict]:
    """As telas que ESTE usuário vê. Owner vê tudo que está ativo.

    🚨 ESTA FUNÇÃO MONTA A RESPOSTA À MÃO, e é por isso que o `aba_de` precisa
    estar listado aqui. Sem esta linha ele fica no registro e nunca chega ao
    frontend: o menu continuaria mostrando as seis telas de configuração, a
    suíte continuaria verde, e ninguém descobriria. Achado validando antes de
    escrever, em 27/08.

    ⚠️ ELA CONTINUA DEVOLVENDO AS TELAS-ABA. Tem de continuar: a guarda de rota
    do frontend usa `sessao.telas` para saber o que este usuário pode abrir --
    tirá-las daqui barraria `/config/canais`. Quem não desenha item de menu
    para elas é o `MenuLateral`, e a decisão é de APRESENTAÇÃO, não permissão.
    """
    ordem = {g: i for i, g in enumerate(GRUPOS)}
    visiveis = [t for t in ativas() if pode_acessar(usuario, t["codigo"])]
    # 🆕 09/12: ordenado pelos GRUPOS (estável: dentro do grupo, o registro).
    visiveis.sort(key=lambda t: ordem.get(grupo_da(t), len(ordem)))
    return [
        {
            "codigo": t["codigo"],
            "titulo": t["titulo"],
            "rota": t["rota"],
            "icone": t["icone"],
            "aba_de": t.get("aba_de"),
            # 21/10: o menu deixou de deduzir o grupo do prefixo. Vale a mesma
            # advertência do `aba_de` acima -- campo que não entra nesta
            # montagem à mão fica no registro e nunca chega à tela.
            "grupo": grupo_da(t),
            "subgrupo": t.get("subgrupo"),
        }
        for t in visiveis
    ]


def permissoes_do_perfil(perfil: str) -> set[str]:
    if perfil not in PERFIS:
        return set()
    concedidas = PERFIS[perfil]
    if concedidas is None:
        return set(PERMISSOES_VALIDAS)
    return set(concedidas)
