-- ============================================================================
-- 156 — Sugestão de compras: a chave do campo do item passa a ITEM_DO_INVENTARIO (16/12/2026)
--
-- A 155 (minutos antes) criou o campo com a chave `ITEM`. 🚨 O resumo do card é
-- "as duas primeiras respostas de texto" na ordem do jsonb, que ordena a chave
-- por TAMANHO: `ITEM` (4) passaria na frente de `VALOR` (5) e de `SUGESTAO` (8)
-- e tiraria a justificativa do resumo. Com 18 letras a chave fica DEPOIS de
-- `CONTACT_NAME` (12) e o resumo do card não muda.
-- Nenhuma solicitação foi gravada com a chave antiga (conferido antes de aplicar).
-- ============================================================================
BEGIN;

UPDATE formulario_campo SET nome = 'ITEM_DO_INVENTARIO', nosso_nome = 'item_do_inventario'
 WHERE formulario_id = (SELECT id FROM formulario WHERE slug = 'compras') AND nome = 'ITEM';

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('156', now(),
        'formulario compras: a chave do campo do item vira ITEM_DO_INVENTARIO, para ficar depois de CONTACT_NAME e nao mudar o resumo do card (16/12)');

COMMIT;
