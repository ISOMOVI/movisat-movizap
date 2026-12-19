-- ============================================================================
-- 167 — o campo "Solicitação de Produto/Serviço" SAI do formulário administrativo (18/12)
-- ============================================================================
-- Pedido dele, 18/12: *"remova o item de compra de equipamento do formulario
-- administrativo"* (proposta aprovada: *"pode aplicar a 167 e o ajuste no carregador"*).
--
-- O QUE SOBROU DA COMPRA: a 166 tirou a opção "Compra de Equipamento" (5462) do
-- "Tipo de Solicitação", mas ficou o campo que só ela abria -- "Solicitação de
-- Produto/Serviço" (DEAL_UF_CRM_1771949617: cartão e leitor RFID, iButton e leitor,
-- botão pânico, módulo de voz, sirene) -- e a regra "mostrar quando Tipo = 5462".
-- Escondido para sempre, obrigatório e sem efeito (o envio ignora campo escondido).
-- A compra agora é o formulário `compra-de-equipamento` (159/160, ligado em 18/12).
--
-- Sai: (1) o item da regra que o mostrava; (2) a citação na etapa "A solicitação";
-- (3) o campo. ⚠️ O mesmo corte está no `scripts/carregar_formularios.py`
-- (AJUSTES "fora" + REGRAS_FORA): sem ele, a próxima carga devolveria campo e regra.
-- ⚠️ A solicitação antiga de 03/12 (a única com 5462 e com este campo) guarda os
-- valores crus em `valores` e não é tocada.
-- 🚨 Como a 166: só mexe com o `COMPRA_EQUIPAMENTO` ligado.
-- ============================================================================

BEGIN;

UPDATE formulario_regra r
   SET lista = (SELECT COALESCE(jsonb_agg(i ORDER BY n), '[]'::jsonb)
                  FROM jsonb_array_elements(r.lista) WITH ORDINALITY AS x(i, n)
                 WHERE COALESCE(i #>> '{action,target}', '') <> 'DEAL_UF_CRM_1771949617')
  FROM formulario f
 WHERE f.id = r.formulario_id
   AND f.codigo = 'ADMINISTRATIVO'
   AND r.lista @> '[{"action": {"target": "DEAL_UF_CRM_1771949617"}}]'::jsonb
   AND EXISTS (SELECT 1 FROM formulario g WHERE g.codigo = 'COMPRA_EQUIPAMENTO' AND g.ativo);

UPDATE formulario f
   SET etapas = (SELECT jsonb_agg(
                          jsonb_set(e, '{campos}',
                                    (SELECT COALESCE(jsonb_agg(c ORDER BY m), '[]'::jsonb)
                                       FROM jsonb_array_elements(e->'campos') WITH ORDINALITY AS y(c, m)
                                      WHERE c #>> '{}' <> 'solicitacao-de-produto-servico'))
                          ORDER BY n)
                   FROM jsonb_array_elements(f.etapas) WITH ORDINALITY AS x(e, n)),
       atualizado_em = now()
 WHERE f.codigo = 'ADMINISTRATIVO'
   AND f.etapas::text LIKE '%solicitacao-de-produto-servico%'
   AND EXISTS (SELECT 1 FROM formulario g WHERE g.codigo = 'COMPRA_EQUIPAMENTO' AND g.ativo);

DELETE FROM formulario_campo c
 USING formulario f
 WHERE f.id = c.formulario_id
   AND f.codigo = 'ADMINISTRATIVO'
   AND c.nosso_nome = 'solicitacao-de-produto-servico'
   AND EXISTS (SELECT 1 FROM formulario g WHERE g.codigo = 'COMPRA_EQUIPAMENTO' AND g.ativo);

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('167', now(),
             'Campo Solicitacao de Produto/Servico (o que sobrou da Compra de Equipamento) '
             'sai do formulario administrativo, com a regra e a etapa (18/12)')
ON CONFLICT (versao) DO NOTHING;

COMMIT;

-- ============================================================================
-- CONFERÊNCIA:
--   SELECT count(*) FROM formulario_campo c JOIN formulario f ON f.id = c.formulario_id
--    WHERE f.codigo = 'ADMINISTRATIVO' AND c.nosso_nome = 'solicitacao-de-produto-servico';   -- 0
--   SELECT jsonb_array_length(r.lista) FROM formulario_regra r JOIN formulario f ON f.id = r.formulario_id
--    WHERE f.codigo = 'ADMINISTRATIVO';                                                           -- 3 (só PF/PJ)
--   SELECT etapas FROM formulario WHERE codigo = 'ADMINISTRATIVO';   -- "A solicitação" com 3 campos
-- ============================================================================
