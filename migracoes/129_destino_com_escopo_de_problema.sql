-- ============================================================================
-- MoviZap — migração 129: o destino do card pode ter ESCOPO DE PROBLEMA
--
-- 🔵 Decisão dele, 04/12, sobre o ressarcimento: *"nasce nos dois ja disse, é
-- hibirda o checklist é só para o card do OP. Mas como tem OS, a do OP deve ir
-- para 'pendente movisat'"*.
--
-- 🚨 O QUE MUDOU LÁ FORA, e é o que obriga esta migração. O FPSL passou a gerar
-- a OS de ressarcimento na situação **16487** (Pendente de ação da Movisat) em
-- vez de 15746 (Financeiro). O motivo é o checklist: `checklist.do_card` é
-- chaveado pela situação REAL da OS, e os quatro itens que ele pediu em 03/12
-- (migração 128, situação 16487 + problema 7524) **nunca podiam aparecer**
-- enquanto a OS nascia em 15746. 📏 Medido em 04/12: os 4 modelos existem e
-- `checklist_item` para 16487 é ZERO.
--
-- 🚨 E É POR ISSO QUE O ESCOPO É NECESSÁRIO. A etapa 875 ("Nova solicitação" do
-- Financeiro) recebia a situação 15746. Apontá-la para 16487 sem escopo faria
-- TODA OS que passa por "Pendente de ação da Movisat" -- instalação,
-- manutenção, rescisão, qualquer uma -- nascer um card no painel Financeiro.
-- É o mesmo estrago que a 128 evitou no checklist, e o remédio é o mesmo:
-- escopo por problema.
--
-- ⚠️ `recebe_problema` NULO É O COMPORTAMENTO DE SEMPRE: "toda OS daquela
-- situação". As outras duas reendereçadas (15695 Pós venda, 16492 Contratual)
-- ficam nulas e não mudam de sentido.
--
-- ⚠️ SEM CHAVE ESTRANGEIRA em `recebe_problema`, pela mesma régua do
-- `recebe_situacao` da 106 e do `problema_id` da 128: o catálogo de problemas
-- vive no Harmonit, não em tabela nossa.
-- ============================================================================

BEGIN;

-- 1. A coluna ----------------------------------------------------------------
ALTER TABLE pipeline_etapa
    ADD COLUMN IF NOT EXISTS recebe_problema integer;

COMMENT ON COLUMN pipeline_etapa.recebe_problema IS
  'O problema da OS (id do Harmonit) a que este destino se aplica. NULO = toda '
  'OS daquela situacao, que e o comportamento da 106. Preenchido = so a OS com '
  'aquele problema -- 7524 e o ressarcimento. Ver migracao 129 (04/12).';

-- 2. O índice único passa a conhecer o escopo --------------------------------
--
-- 🚨 ERA "UMA SITUAÇÃO, UMA ETAPA" (106), e é isso que impedia o híbrido de
-- ser REGRA. 📏 Medido em 04/12: os 5 cards de ressarcimento que existiam nas
-- duas abas (1 e 301) só existiam porque o cadastro mudou no caminho -- com o
-- índice de antes, as duas linhas nunca podiam coexistir.
--
-- ⚠️ A UNICIDADE NÃO ACABOU, MUDOU DE GRÃO: continua proibido dois destinos
-- para o MESMO par (situação, problema). O que passa a ser permitido é a mesma
-- situação apontando para abas diferentes com problemas diferentes.
-- 🚨 `coalesce(-1)` porque NULO NÃO COLIDE COM NULO em índice único do
-- Postgres: sem ele, duas etapas com (16487, NULL) voltariam a conviver, e aí
-- o `semear_os` criaria card nas duas para qualquer OS daquela coluna.
DROP INDEX IF EXISTS idx_pipeline_etapa_recebe_unica;

CREATE UNIQUE INDEX IF NOT EXISTS idx_pipeline_etapa_recebe_unica
    ON pipeline_etapa (recebe_situacao, coalesce(recebe_problema, -1))
 WHERE recebe_situacao IS NOT NULL;

-- 3. O destino do ressarcimento ----------------------------------------------
--
-- 🚨 A ETAPA É A MESMA, O QUE MUDA É O QUE ELA RECEBE. A "Nova solicitação" do
-- Financeiro continua sendo o destino do card financeiro; ela deixa de ouvir
-- "situação 15746" e passa a ouvir "situação 16487 com problema 7524".
--
-- ⚠️ O `WHERE` CARREGA O ESTADO QUE EU MEDI: se a etapa que recebe 15746 não
-- for exatamente uma, nada acontece e a conferência abaixo mostra. Mudar
-- cadastro às cegas é como os 5 cards foram parar na coluna errada.
UPDATE pipeline_etapa
   SET recebe_situacao = 16487,
       recebe_problema = 7524
 WHERE recebe_situacao = 15746
   AND (SELECT count(*) FROM pipeline_etapa WHERE recebe_situacao = 15746) = 1;

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('129', now(), 'pipeline_etapa.recebe_problema: o destino do card pode ter escopo de problema, e o ressarcimento passa a nascer em 16487+7524 nas duas abas (04/12)');

COMMIT;

-- ----------------------------------------------------------------------------
-- CONFERÊNCIA (só leitura, depois de aplicar):
--
--   SELECT id, aba_id, titulo, recebe_situacao, recebe_problema
--     FROM pipeline_etapa WHERE recebe_situacao IS NOT NULL
--    ORDER BY recebe_situacao;
--     -- esperado: 16487/7524 (a "Nova solicitacao" do Financeiro, aba 301),
--     --           15695/NULL e 16492/NULL, inalteradas
--
--   SELECT indexdef FROM pg_indexes
--    WHERE indexname = 'idx_pipeline_etapa_recebe_unica';
--     -- esperado: (recebe_situacao, COALESCE(recebe_problema, -1))
--
--   SELECT count(*) FROM pipeline_etapa WHERE recebe_situacao = 15746;
--     -- esperado: 0 -- se for 1, o UPDATE nao rodou porque havia mais de uma
--
-- 🚨 ESTA MIGRAÇÃO NÃO MEXE EM CARD NENHUM. Os 5 cards de ressarcimento que
-- estão hoje na etapa 1 ("Chamados") da aba 1 continuam lá: as OS deles estão
-- em 15746 no ERP e só mudariam de coluna se alguém as movesse LÁ. Isso é
-- escrita no Harmonit, em 5 OS de cliente, e é decisão dele -- não entra numa
-- migração.
-- ----------------------------------------------------------------------------
