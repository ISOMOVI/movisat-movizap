-- ============================================================================
-- 162 — VISITA IMPRODUTIVA: o formulário interno que o Painel operacional
--       usa para abrir o card na "Nova solicitação" do Financeiro (18/12)
-- ============================================================================
-- Pedido dele (lista de 17/12): *botão "Visita improdutiva" ao lado de "Mover
-- em grupo", que pede uma ou mais OS e abre card "Visita Improdutiva" na "Nova
-- solicitação" do Financeiro*.
--
-- 🚨 É FORMULÁRIO INTERNO (`interno = true`), como o de Compras (migração
-- 122): sem página pública, sem OS no Harmonit. O card nasce pelo motor de
-- sempre (`formulario_solicitacao` + `pipeline_card`), e por isso tem resumo,
-- observações, anexos e histórico como qualquer card de formulário.
-- ⚠️ Quem envia é a rota do Painel operacional (`PNL_1.1`), e não o botão
-- "Solicitar" do chat: o `formularios.internos()` deixa este de fora.
--
-- ⚠️ AS CHAVES DOS CAMPOS E O TAMANHO DELAS IMPORTAM: `valores` é `jsonb`, que
-- ordena as chaves por tamanho, e o resumo do card são as duas primeiras
-- respostas de texto. `OS` (2) e `OBSERVACAO` (10) vêm antes de `CONTACT_NAME`
-- (12) e `COMPANY_TITLE` (13): o card fechado lê "OS 17120, 17133 · observação".
-- ============================================================================

BEGIN;

INSERT INTO formulario (codigo, slug, titulo, setor, botao, descricao,
                        ativo, ordem, gera_os, painel, interno, formato,
                        bitrix_id)
     SELECT 'VISITA_IMPRODUTIVA', 'visita-improdutiva', 'Visita Improdutiva',
            'Operação', 'Abrir card',
            'Visita improdutiva apontada pelo Painel operacional. Vai para a '
            'Nova solicitação do Financeiro.',
            true, 110, false, 'financeiro', true, 'classico', NULL
      WHERE NOT EXISTS (SELECT 1 FROM formulario
                         WHERE codigo = 'VISITA_IMPRODUTIVA');

INSERT INTO formulario_campo
       (formulario_id, nome, nosso_nome, rotulo, tipo, obrigatorio,
        multiplo, visivel, ordem, opcoes, ajuda, linhas)
     SELECT f.id, t.nome, t.nosso_nome, t.rotulo, t.tipo, t.obrigatorio,
            false, true, t.ordem, '[]'::jsonb, t.ajuda, t.linhas
       FROM formulario f
       CROSS JOIN (VALUES
         ('OS',            'os',          'OS',
          'string', true,  1, 'As OS da visita improdutiva.', NULL::integer),
         ('COMPANY_TITLE', 'cliente',     'Cliente',
          'string', false, 2, 'O cliente das OS, quando o quadro sabe.', NULL),
         ('OBSERVACAO',    'observacao',  'Observação',
          'text',   false, 3, NULL, 3),
         ('CONTACT_NAME',  'solicitante', 'Solicitante',
          'string', true,  4, 'Vem de quem está logado.', NULL)
       ) AS t(nome, nosso_nome, rotulo, tipo, obrigatorio, ordem, ajuda, linhas)
      WHERE f.codigo = 'VISITA_IMPRODUTIVA'
        AND NOT EXISTS (SELECT 1 FROM formulario_campo c
                         WHERE c.formulario_id = f.id AND c.nome = t.nome);

UPDATE formulario f
   SET etapa_destino_id = e.id,
       atualizado_em    = now()
  FROM pipeline_etapa e
  JOIN painel_aba a ON a.id = e.aba_id
 WHERE f.codigo = 'VISITA_IMPRODUTIVA'
   AND a.codigo_tela = 'PNL_1.4'
   AND e.titulo = 'Nova solicitação'
   AND f.etapa_destino_id IS DISTINCT FROM e.id;

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('162', now(),
             'formulario interno Visita Improdutiva: enviado pelo Painel '
             'operacional, card na Nova solicitacao do Financeiro (18/12)')
ON CONFLICT (versao) DO NOTHING;

COMMIT;

-- ============================================================================
-- CONFERÊNCIA, depois de aplicar:
--
--   SELECT f.codigo, f.ativo, f.interno, f.painel, e.titulo, a.codigo_tela,
--          (SELECT count(*) FROM formulario_campo c WHERE c.formulario_id = f.id)
--     FROM formulario f
--     LEFT JOIN pipeline_etapa e ON e.id = f.etapa_destino_id
--     LEFT JOIN painel_aba a ON a.id = e.aba_id
--    WHERE f.codigo = 'VISITA_IMPRODUTIVA';
--   -- esperado: ativo, interno, financeiro, 'Nova solicitação', PNL_1.4, 4
-- ============================================================================
