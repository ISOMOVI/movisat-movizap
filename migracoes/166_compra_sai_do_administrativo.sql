-- ============================================================================
-- 166 — "Compra de Equipamento" SAI do formulário administrativo (18/12)
-- ============================================================================
-- Pedido dele (lista de 17/12, item 30 d): o formulário "Compra de
-- equipamento" (migrações 159 e 160) deve *substituir o item no
-- administrativo*.
--
-- 🚨 SÓ VALE COM O FORMULÁRIO NOVO LIGADO. Ligar é gesto dele, na tela de
-- formulários. Se esta migração rodar com o `COMPRA_EQUIPAMENTO` desligado, ela
-- NÃO MEXE em nada e NÃO se registra em `schema_migracao` -- tirar a opção antes
-- deixaria o cliente sem caminho para pedir compra. Pode ser aplicada de novo
-- depois de ligar.
--
-- ⚠️ A opção sai das OPÇÕES do campo "Tipo de Solicitação" (valor `5462`). As
-- solicitações antigas guardam o número cru e continuam legíveis (0 em 18/12).
-- ⚠️ O mesmo corte está em `scripts/carregar_formularios.py` (AJUSTES): sem ele,
-- a próxima carga devolveria a opção.
-- ============================================================================

BEGIN;

UPDATE formulario_campo c
   SET opcoes = (SELECT COALESCE(jsonb_agg(o ORDER BY n), '[]'::jsonb)
                   FROM jsonb_array_elements(c.opcoes) WITH ORDINALITY AS x(o, n)
                  WHERE o->>'value' <> '5462')
  FROM formulario f
 WHERE f.id = c.formulario_id
   AND f.codigo = 'ADMINISTRATIVO'
   AND c.nosso_nome = 'tipo-de-solicitacao'
   AND c.opcoes @> '[{"value": "5462"}]'::jsonb
   AND EXISTS (SELECT 1 FROM formulario g
                WHERE g.codigo = 'COMPRA_EQUIPAMENTO' AND g.ativo);

-- 18/12, 13h: aplicada DEPOIS de o formulario novo ser ligado (por ordem dele). O registro passou a
-- `VALUES` porque o `scripts/aplicar_migracao.py` so reconhece a versao nessa forma; a trava de
-- "so com o formulario ligado" continua no UPDATE acima.
INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('166', now(),
             'Compra de Equipamento (5462) sai do formulario administrativo: '
             'o formulario Compra de equipamento substitui (18/12)')
ON CONFLICT (versao) DO NOTHING;

COMMIT;

-- ============================================================================
-- CONFERÊNCIA:
--   SELECT ativo FROM formulario WHERE codigo = 'COMPRA_EQUIPAMENTO';
--   SELECT jsonb_array_length(c.opcoes), c.opcoes @> '[{"value":"5462"}]'
--     FROM formulario_campo c JOIN formulario f ON f.id = c.formulario_id
--    WHERE f.codigo = 'ADMINISTRATIVO' AND c.nosso_nome = 'tipo-de-solicitacao';
--   -- ligado: 11 opções e falso; desligado: 12 e verdadeiro (nada mudou)
-- ============================================================================
