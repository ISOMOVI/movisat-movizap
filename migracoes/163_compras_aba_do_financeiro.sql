-- ============================================================================
-- 163 — COMPRAS VIRA ABA DO FINANCEIRO (18/12)
-- ============================================================================
-- Pedido dele (lista de 17/12): *"Compras vira aba do Financeiro, mantendo
-- funcionamento e amarrações"*.
--
-- 🚨 MUDA SÓ A QUAL PAINEL A ABA PERTENCE. A aba `PNL_1.7` continua com o
-- mesmo id, as mesmas 6 colunas, os mesmos cards, a mesma rota
-- (`/paineis/compras`) e a mesma permissão. O que muda na tela: a tira de abas
-- do Financeiro passa a ter "Financeiro · Serviço dos técnicos · Compras".
-- ⚠️ O formulário `COMPRAS` fica com `painel = 'compras'`: é o rótulo de
-- origem do formulário, e o card nasce pela `etapa_destino_id`, que não muda.
-- ⚠️ O valor 'compras' continua aceito no CHECK de `painel_aba`: desfazer é
-- um UPDATE de volta, sem mexer em restrição.
-- ============================================================================

BEGIN;

UPDATE painel_aba
   SET painel = 'financeiro',
       ordem  = (SELECT COALESCE(max(ordem), 0) + 1 FROM painel_aba
                  WHERE painel = 'financeiro' AND codigo_tela <> 'PNL_1.7')
 WHERE codigo_tela = 'PNL_1.7'
   AND painel = 'compras';

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('163', now(),
             'Compras (PNL_1.7) passa a ser aba do painel Financeiro; id, '
             'colunas, cards, rota e permissao nao mudam (18/12)')
ON CONFLICT (versao) DO NOTHING;

COMMIT;

-- ============================================================================
-- CONFERÊNCIA, depois de aplicar:
--   SELECT painel, ordem, codigo_tela, titulo FROM painel_aba ORDER BY 1, 2;
--   -- esperado em 'financeiro': 1 PNL_1.4 · 2 PNL_1.6 · 3 PNL_1.7 ; nenhuma em 'compras'
--   SELECT count(*) FROM pipeline_etapa e JOIN painel_aba a ON a.id = e.aba_id
--    WHERE a.codigo_tela = 'PNL_1.7';   -- esperado: 6 (INTACTO)
-- ============================================================================
