-- ============================================================================
-- 155 — Sugestão de compras: o campo "Item do inventário" (16/12/2026)
--
-- 🔵 Dele, 15/12: campo "item do inventário" no formulário de sugestão -- "ok";
--    16/12: "sim".
--
-- O campo é uma LISTA cujas opções NÃO ficam no banco: `fonte = 'estoque_itens'`
-- manda o servidor ler os itens ativos do Inventário na hora (o valor gravado é
-- o código do item, o mesmo do catálogo). Opcional: pedido sem item continua
-- valendo. Entra logo depois da Justificativa.
--
-- Sem coluna nova: só a restrição de `fonte` ganha um valor e o formulário
-- `compras` ganha uma linha de campo.
-- ============================================================================
BEGIN;

ALTER TABLE formulario_campo DROP CONSTRAINT formulario_campo_fonte_check;
ALTER TABLE formulario_campo ADD CONSTRAINT formulario_campo_fonte_check
      CHECK (fonte IS NULL OR fonte::text = ANY (ARRAY['weso_placas'::text, 'estoque_itens'::text]));

UPDATE formulario_campo SET ordem = ordem + 1
 WHERE formulario_id = (SELECT id FROM formulario WHERE slug = 'compras') AND ordem >= 2;

INSERT INTO formulario_campo
       (formulario_id, nome, nosso_nome, rotulo, tipo, obrigatorio, multiplo, visivel, ordem, opcoes, ajuda, fonte)
SELECT id, 'ITEM', 'item', 'Item do inventário', 'list', false, false, true, 2, '[]'::jsonb,
       'Se a compra for de um item do estoque, escolha qual. Se não for, deixe em branco.', 'estoque_itens'
  FROM formulario WHERE slug = 'compras';

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('155', now(),
        'formulario compras ganha o campo ITEM (lista lida do Inventario: fonte estoque_itens), depois da Justificativa (16/12)');

COMMIT;
