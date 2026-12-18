-- ============================================================================
-- MoviZap — migração 159: o formulário "Compra de equipamento" (17/12/2026)
-- ============================================================================
-- 🔵 Dele, 17/12: *"propor formulário novo que deve substituir o item no
-- administrativo de 'Compra de equipamento' - o formulário deve seguir a mesma
-- lógica e na etapa 2, escolher o item que quer de uma lista por a quantidade e
-- solicitar o pedido que deve abrir como nova demanda ao contratual"*.
-- Visto o mockup: *"o mockup do compras deve usar o mesmo padrão dos
-- formulários atuais"* e *"os itens pode ser em campos de Tipo por exemplo:
-- 'Identificador de motorista', 'Rastreadores', 'Cartões de ID motorista',
-- 'Chaveiro iButton motorista', sabe, mais resumido, pois o contratual vai
-- precisar chamar no whats de qqer forma, mas daí já tem os dados para enviar a
-- ele a proposta"* · *"pode subir com esses também"*.
--
-- O QUE NASCE: formulário público, formato novo, três etapas.
--   1. Contrato     — os MESMOS quatro campos do administrativo (copiados dele)
--   2. Seus dados   — os MESMOS quatro campos do administrativo (copiados dele)
--   3. O pedido     — um campo de QUANTIDADE por tipo de item + observação
-- Destino: a primeira coluna do Contratual ("Elaborar contrato"), a mesma do
-- administrativo.
--
-- 🚨 CAMPO POR TIPO, E NÃO LINHA "ITEM + QUANTIDADE": o motor de formulários não
-- tem campo composto. Um campo por tipo dá o mesmo dado sem tipo novo de campo.
-- A quantidade é TEXTO: o motor não tem validação de número, e "2" ou "2 a 3"
-- servem ao Contratual, que vai falar com o cliente de qualquer forma.
-- ⚠️ "Outro item" é acréscimo meu: os quatro tipos vieram como EXEMPLO dele.
-- ⚠️ Nada obriga a preencher ao menos um tipo: o motor não tem regra de
-- "pelo menos um". Pedido em branco chega em branco.
--
-- 🚨 AS CHAVES (`nome`) SÃO LONGAS DE PROPÓSITO: o resumo do card sai da ordem
-- do jsonb, que ordena por TAMANHO da chave (lição da migração 156). Chave
-- mais curta que `CONTACT_NAME` passaria na frente e mudaria o resumo.
--
-- ⚠️ NASCE DESLIGADO (`ativo = false`), como todo formulário: quem liga é ele,
-- pelo interruptor da tela de formulários.
-- ⚠️ O item "Compra de Equipamento" do administrativo NÃO é mexido aqui.
-- ⚠️ Só dados: nenhuma coluna nova, não pede reinício.
-- ============================================================================
BEGIN;

INSERT INTO formulario (codigo, slug, titulo, setor, botao, descricao, ativo, ordem, gera_os,
                        painel, formato, etapas, etapa_destino_id, busca_cliente, interno)
SELECT 'COMPRA_EQUIPAMENTO', 'compra-de-equipamento', 'Compra de equipamento', 'Administrativo',
       'Solicitar pedido',
       'Pedido de compra de equipamento por tipo e quantidade. Abre como nova demanda no Contratual.',
       false, 170, false, 'contratual', 'novo',
       '[{"titulo": "Contrato", "campos": ["contrato-pessoa-fisica-ou-juridica", "empresa", "cnpj", "cpf"]},
         {"titulo": "Seus dados", "campos": ["primeiro-nome", "sobrenome", "e-mail", "telefone"]},
         {"titulo": "O pedido", "campos": ["rastreadores", "identificador-de-motorista", "cartoes-de-id-motorista",
                                           "chaveiro-ibutton-motorista", "outro-item", "observacao-do-pedido"]}]'::jsonb,
       (SELECT etapa_destino_id FROM formulario WHERE slug = 'administrativo'),
       true, false
 WHERE NOT EXISTS (SELECT 1 FROM formulario WHERE slug = 'compra-de-equipamento');

-- As etapas 1 e 2: cópia fiel dos campos do administrativo (mesmas chaves, rótulos, opções e validações).
INSERT INTO formulario_campo (formulario_id, nome, nosso_nome, rotulo, tipo, obrigatorio, multiplo, visivel,
                              ordem, opcoes, ajuda, validacao, fantasma, linhas, fonte)
SELECT novo.id, c.nome, c.nosso_nome, c.rotulo, c.tipo, c.obrigatorio, c.multiplo, c.visivel,
       c.ordem, c.opcoes, c.ajuda, c.validacao, c.fantasma, c.linhas, c.fonte
  FROM formulario_campo c
  JOIN formulario adm ON adm.id = c.formulario_id AND adm.slug = 'administrativo'
  CROSS JOIN (SELECT id FROM formulario WHERE slug = 'compra-de-equipamento') novo
 WHERE c.nosso_nome IN ('contrato-pessoa-fisica-ou-juridica', 'empresa', 'cnpj', 'cpf',
                        'primeiro-nome', 'sobrenome', 'e-mail', 'telefone')
   AND NOT EXISTS (SELECT 1 FROM formulario_campo x WHERE x.formulario_id = novo.id AND x.nosso_nome = c.nosso_nome);

-- A etapa 3: um campo de quantidade por tipo.
INSERT INTO formulario_campo (formulario_id, nome, nosso_nome, rotulo, tipo, obrigatorio, multiplo, visivel, ordem, ajuda)
SELECT novo.id, v.nome, v.nosso_nome, v.rotulo, 'string', false, false, true, v.ordem, v.ajuda
  FROM (SELECT id FROM formulario WHERE slug = 'compra-de-equipamento') novo
 CROSS JOIN (VALUES
   ('PEDIDO_QTD_RASTREADORES',           'rastreadores',               'Rastreadores',               20, 'Quantidade. Deixe em branco se não precisar.'),
   ('PEDIDO_QTD_IDENTIFICADOR_MOTORISTA','identificador-de-motorista', 'Identificador de motorista', 21, 'Quantidade. Deixe em branco se não precisar.'),
   ('PEDIDO_QTD_CARTOES_ID_MOTORISTA',   'cartoes-de-id-motorista',    'Cartões de ID motorista',    22, 'Quantidade. Deixe em branco se não precisar.'),
   ('PEDIDO_QTD_CHAVEIRO_IBUTTON',       'chaveiro-ibutton-motorista', 'Chaveiro iButton motorista', 23, 'Quantidade. Deixe em branco se não precisar.'),
   ('PEDIDO_OUTRO_ITEM_E_QUANTIDADE',    'outro-item',                 'Outro item',                 24, 'Se o que você precisa não está acima, escreva o item e a quantidade.'),
   ('PEDIDO_OBSERVACAO_DO_CLIENTE',      'observacao-do-pedido',       'Observação',                 25, NULL)
 ) AS v(nome, nosso_nome, rotulo, ordem, ajuda)
 WHERE NOT EXISTS (SELECT 1 FROM formulario_campo x WHERE x.formulario_id = novo.id AND x.nosso_nome = v.nosso_nome);

-- A regra de PF/PJ das etapas 1: as mesmas três ações do administrativo.
INSERT INTO formulario_regra (formulario_id, ordem, logica, lista)
SELECT novo.id, 0, 'or',
       '[{"action": {"type": "show", "value": null, "target": "COMPANY_TITLE"},
          "condition": {"event": "change", "value": "1756", "target": "CONTACT_UF_CRM_6227C13CCA255", "operation": "="}},
         {"action": {"type": "show", "value": null, "target": "COMPANY_UF_CRM_1646332310941"},
          "condition": {"event": "change", "value": "1756", "target": "CONTACT_UF_CRM_6227C13CCA255", "operation": "="}},
         {"action": {"type": "show", "value": null, "target": "CONTACT_UF_CRM_1646331183902"},
          "condition": {"event": "change", "value": "1754", "target": "CONTACT_UF_CRM_6227C13CCA255", "operation": "="}}]'::jsonb
  FROM (SELECT id FROM formulario WHERE slug = 'compra-de-equipamento') novo
 WHERE NOT EXISTS (SELECT 1 FROM formulario_regra r WHERE r.formulario_id = novo.id);

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('159', now(),
        'formulario Compra de equipamento: publico, formato novo, 3 etapas, quantidade por tipo de item; destino Contratual; nasce desligado (17/12)');

COMMIT;
