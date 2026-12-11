-- 147 — editar o orçamento (versão) e o log interno de orçamento (10/12/2026)
--
-- 🔵 Dele (10/12): *"editar os orçamentos pela tela de orçamentos e reenviar ao
-- técnico e fixar a alteração mesmo - contudo, se já tiver saído da etapa 1 do
-- serviço de fechamento dos técnicos - aba 2 financeiro - não poderá editar,
-- pois irá dar conflito - alterações e criações geram logs internos sempre"*.
--
-- · `orcamento.versao`: 1 na emissão; cada edição soma 1. O NÚMERO NÃO MUDA
--   (o PDF novo diz "Versão N — substitui a anterior").
-- · `orcamento.editado_em` / `editado_por`: a última edição.
-- · `orcamento_log`: TODO evento do orçamento (criado, editado, reenviado,
--   cancelado), com o antes e o depois (linhas, OS, total) e o motivo. Nada
--   se apaga: o histórico é o que explica, depois, por que o papel mudou.

BEGIN;

ALTER TABLE orcamento ADD COLUMN IF NOT EXISTS versao integer NOT NULL DEFAULT 1;
ALTER TABLE orcamento ADD COLUMN IF NOT EXISTS editado_em timestamptz;
ALTER TABLE orcamento ADD COLUMN IF NOT EXISTS editado_por integer
    REFERENCES atendente(id) ON DELETE SET NULL;

CREATE TABLE IF NOT EXISTS orcamento_log (
    id            serial PRIMARY KEY,
    orcamento_id  integer NOT NULL REFERENCES orcamento(id) ON DELETE CASCADE,
    acao          text NOT NULL CHECK (acao IN ('criado', 'editado', 'reenviado', 'cancelado')),
    versao        integer,
    antes         jsonb,
    depois        jsonb,
    motivo        text,
    atendente_id  integer REFERENCES atendente(id) ON DELETE SET NULL,
    em            timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_orcamento_log_orcamento ON orcamento_log (orcamento_id, em);

COMMENT ON TABLE orcamento_log IS
  'Log interno do orçamento (migração 147, dele 10/12): criado, editado, reenviado, cancelado — com antes/depois e motivo. Nada se apaga.';

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('147', now(), 'orçamento: versão + editado_em/por e orcamento_log (editar e reenviar ao técnico, 10/12)');

COMMIT;
