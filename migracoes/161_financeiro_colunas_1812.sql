-- ============================================================================
-- 161 — FINANCEIRO: dois nomes de coluna e a coluna "Dados corretos" (18/12)
-- ============================================================================
-- Pedido dele (lista de 17/12, item da aba Financeiro; cobrado em 18/12: *"o
-- que pedi ontem era para ser feito"*):
--
--   · "Aguardando prazo"      passa a se chamar "Aguardando Aviso Prévio";
--   · "Aguardando Datascope"  passa a se chamar "Aguardando Datascope + Oficina";
--   · coluna nova "Dados corretos", de onde o "Finalizar" leva o card para
--     "Atendimento feito".
--
-- 🚨 RENOMEAR É `UPDATE` NO TÍTULO, e o id fica: os cards que estão nas duas
-- colunas (1 e 7 em 18/12) continuam onde estão, sem passagem nova.
-- ⚠️ A `pipeline_passagem` guarda o título DA ÉPOCA em `de_titulo` /
-- `para_titulo`, e não é reescrita: o histórico diz o nome que a coluna tinha
-- no dia do movimento.
--
-- ⚠️ "Dados corretos" entra LOGO DEPOIS de "Aguardando Datascope + Oficina"
-- (posição escolhida por mim: é o passo seguinte do caminho que ele descreveu,
-- "Nova solicitação" → "Aguardando Datascope + Oficina" → "Dados corretos" →
-- "Atendimento feito"). As colunas de trás andam uma casa; nenhuma some.
-- ⚠️ Não é `final`: os dois fins continuam sendo "Atendimento feito" e
-- "Não atendido".
-- ============================================================================

BEGIN;

UPDATE pipeline_etapa e
   SET titulo = 'Aguardando Aviso Prévio'
  FROM painel_aba a
 WHERE a.id = e.aba_id AND a.codigo_tela = 'PNL_1.4'
   AND e.titulo = 'Aguardando prazo';

UPDATE pipeline_etapa e
   SET titulo = 'Aguardando Datascope + Oficina'
  FROM painel_aba a
 WHERE a.id = e.aba_id AND a.codigo_tela = 'PNL_1.4'
   AND e.titulo = 'Aguardando Datascope';

-- Abre a casa: tudo que vem depois de "Aguardando Datascope + Oficina" anda uma.
-- ⚠️ Só quando a coluna nova ainda não existe: a migração é repetível.
UPDATE pipeline_etapa e
   SET ordem = e.ordem + 1
  FROM painel_aba a
 WHERE a.id = e.aba_id AND a.codigo_tela = 'PNL_1.4'
   AND e.ordem > (SELECT x.ordem FROM pipeline_etapa x
                   WHERE x.aba_id = a.id
                     AND x.titulo = 'Aguardando Datascope + Oficina')
   AND NOT EXISTS (SELECT 1 FROM pipeline_etapa y
                    WHERE y.aba_id = a.id AND y.titulo = 'Dados corretos');

INSERT INTO pipeline_etapa (aba_id, titulo, ordem, ativo, final)
     SELECT a.id, 'Dados corretos', x.ordem + 1, true, false
       FROM painel_aba a
       JOIN pipeline_etapa x
         ON x.aba_id = a.id AND x.titulo = 'Aguardando Datascope + Oficina'
      WHERE a.codigo_tela = 'PNL_1.4'
        AND NOT EXISTS (SELECT 1 FROM pipeline_etapa y
                         WHERE y.aba_id = a.id AND y.titulo = 'Dados corretos');

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('161', now(),
             'Financeiro: Aguardando prazo vira Aguardando Aviso Previo, '
             'Aguardando Datascope vira Aguardando Datascope + Oficina, e '
             'nasce a coluna Dados corretos (18/12)')
ON CONFLICT (versao) DO NOTHING;

COMMIT;

-- ============================================================================
-- CONFERÊNCIA, depois de aplicar:
--
--   SELECT e.ordem, e.titulo, e.final,
--          (SELECT count(*) FROM pipeline_card c
--            WHERE c.etapa_id = e.id AND c.desfecho IS NULL) AS abertos
--     FROM pipeline_etapa e JOIN painel_aba a ON a.id = e.aba_id
--    WHERE a.codigo_tela = 'PNL_1.4' ORDER BY e.ordem;
--   -- esperado, 11 linhas:
--   --  1 Nova solicitação · 2 Contratos assinados ·
--   --  3 Contrato vinculado no financeiro · 4 Aguardando Aviso Prévio (1) ·
--   --  5 Aguardando Datascope + Oficina (7) · 6 Dados corretos (0) ·
--   --  7 Em tratativa · 8 Aguardando terceiros · 9 INADIMPLENTES ·
--   --  10 Atendimento feito (final) · 11 Não atendido (final)
-- ============================================================================
