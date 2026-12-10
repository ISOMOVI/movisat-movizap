-- ===========================================================================
-- 140 — ORÇAMENTO CANCELADO (09/12/2026, M9)
-- ---------------------------------------------------------------------------
-- 🔵 Dele, 09/12: "3 sim" a "Orçamento com 'cancelar': marcar como cancelado
-- com motivo, sem apagar?".
--
-- MARCA, NÃO APAGA: o número continua gasto e o documento continua existindo
-- (pode ter sido enviado ao cliente). Cancelado sai da soma/contagem de
-- emitidos e do vínculo OS -> orçamento do card; o anterior válido volta.
-- O motivo é obrigatório (CHECK abaixo, e a rota recusa vazio antes).
-- ===========================================================================
BEGIN;

ALTER TABLE orcamento
    ADD COLUMN IF NOT EXISTS cancelado_em     timestamptz NULL,
    ADD COLUMN IF NOT EXISTS cancelado_por    bigint      NULL REFERENCES atendente(id),
    ADD COLUMN IF NOT EXISTS cancelado_motivo text        NULL;

ALTER TABLE orcamento DROP CONSTRAINT IF EXISTS orcamento_cancelado_com_motivo;
ALTER TABLE orcamento
    ADD CONSTRAINT orcamento_cancelado_com_motivo
    CHECK (cancelado_em IS NULL
           OR (cancelado_motivo IS NOT NULL AND length(btrim(cancelado_motivo)) > 0));

INSERT INTO schema_migracao (versao, descricao)
VALUES ('140', 'orcamento cancelado com motivo (09/12)');

COMMIT;
