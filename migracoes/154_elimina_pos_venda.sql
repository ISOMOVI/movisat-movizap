-- 154 — elimina o painel Pos-venda (15/12/2026)
--
-- 🔵 Dele, 15/12: *"pode eliminar, nada nasce ali ... vai parar no CRM externo"*.
--
-- Medido antes (15/12, 20:30): painel `pos_venda` com 2 abas (161 `PNL_1.2`
-- Treinamentos, 162 `PNL_1.3` Pos-venda), 8 etapas (465 a 472), 0 cards em
-- toda a vida, 1 destino de situacao (15695 -> etapa 469), 4 formularios
-- apontando para a etapa 469 (`ces`, `nps`, `contato` ativos; `ideias-sugestoes`
-- desligado), 8 linhas em `tela_concedida` (4 pessoas x 2 telas).
--
-- O que muda:
--   1. os 4 formularios ficam SEM painel e SEM destino: a resposta continua
--      entrando em Solicitacoes (`formulario_solicitacao`), sem card;
--   2. as concessoes das duas telas saem (as telas deixam de existir no
--      registro; concessao de tela inexistente e linha que nenhuma tela mostra);
--   3. as duas abas saem; as etapas e o destino da 15695 saem pela cascata;
--   4. `pos_venda` sai dos dois CHECK: ausencia se le na definicao (M15).
--
-- 🚨 PARA se houver card: apagar aba com card apagaria o card pela cascata.
-- Para desfazer: a 094 recria abas e etapas; a 108 e a carga dos formularios
-- reapontam; os CHECK voltam com a lista antiga.

BEGIN;

DO $$
DECLARE n int;
BEGIN
    SELECT count(*) INTO n
      FROM pipeline_card c JOIN painel_aba a ON a.id = c.aba_id
     WHERE a.painel = 'pos_venda';
    IF n <> 0 THEN
        RAISE EXCEPTION 'ha % card(s) no painel Pos-venda: nao apago', n;
    END IF;
    SELECT count(*) INTO n
      FROM pipeline_card c JOIN pipeline_etapa e ON e.id = c.etapa_id
      JOIN painel_aba a ON a.id = e.aba_id
     WHERE a.painel = 'pos_venda';
    IF n <> 0 THEN
        RAISE EXCEPTION 'ha % card(s) em etapa do Pos-venda: nao apago', n;
    END IF;
END $$;

UPDATE formulario
   SET painel = NULL,
       etapa_destino_id = NULL,
       atualizado_em = now()
 WHERE painel = 'pos_venda'
    OR etapa_destino_id IN (SELECT e.id FROM pipeline_etapa e
                              JOIN painel_aba a ON a.id = e.aba_id
                             WHERE a.painel = 'pos_venda');

DELETE FROM tela_concedida WHERE codigo_tela IN ('PNL_1.2', 'PNL_1.3');

DELETE FROM painel_aba WHERE painel = 'pos_venda';

DO $$
DECLARE n int;
BEGIN
    SELECT count(*) INTO n FROM painel_aba WHERE painel = 'pos_venda';
    IF n <> 0 THEN RAISE EXCEPTION 'sobrou aba do Pos-venda'; END IF;
    SELECT count(*) INTO n FROM pipeline_etapa WHERE id BETWEEN 465 AND 472;
    IF n <> 0 THEN RAISE EXCEPTION 'sobrou etapa do Pos-venda (%)', n; END IF;
    SELECT count(*) INTO n FROM pipeline_destino WHERE situacao = 15695;
    IF n <> 0 THEN RAISE EXCEPTION 'sobrou destino da situacao 15695'; END IF;
    SELECT count(*) INTO n FROM formulario WHERE painel = 'pos_venda';
    IF n <> 0 THEN RAISE EXCEPTION 'sobrou formulario no Pos-venda'; END IF;
END $$;

ALTER TABLE painel_aba DROP CONSTRAINT painel_aba_painel_conhecido;
ALTER TABLE painel_aba ADD CONSTRAINT painel_aba_painel_conhecido
      CHECK (painel = ANY (ARRAY['operacao'::text, 'contratual'::text,
                                 'financeiro'::text, 'compras'::text]));

ALTER TABLE formulario DROP CONSTRAINT formulario_painel_check;
ALTER TABLE formulario ADD CONSTRAINT formulario_painel_check
      CHECK (painel IS NULL OR painel::text = ANY (ARRAY['operacao'::text,
             'contratual'::text, 'financeiro'::text, 'compras'::text]));

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('154', now(),
        'elimina o painel Pos-venda: abas PNL_1.2 e PNL_1.3, 8 etapas, destino da 15695, concessoes; CES, NPS, Contato e Ideias ficam sem painel (15/12)');

COMMIT;
