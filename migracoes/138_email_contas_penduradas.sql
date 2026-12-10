-- 138 — caixas penduradas, estado visível e a base da cifra (09/12/2026)
--
-- 🔵 Dele, 09/12: "permitir por abas logar mais contas de google também, que
-- ficarão fixas e não precisarão de recall, pois ficarão penduradas pelo
-- usuário - essa info também deve ir à ficha interna de contas logadas".
-- D1: owner e admin penduram caixa em qualquer pessoa (delegação de domínio).
--
-- ⚠️ SÓ ACRESCENTA COLUNA, com padrão que o código de antes ignora: aplicar
-- antes do restart não muda o que está no ar.
-- ⚠️ A CIFRA DOS TOKENS EXISTENTES NÃO É ESTA MIGRAÇÃO: é o
-- `scripts/cifrar_tokens_email.py`, que roda DEPOIS do restart (o código no
-- ar antes dele não sabe decifrar). O código novo lê os dois formatos.
BEGIN;

ALTER TABLE email_conta
    ADD COLUMN IF NOT EXISTS via            text        NOT NULL DEFAULT 'oauth',
    ADD COLUMN IF NOT EXISTS escopos        text,
    ADD COLUMN IF NOT EXISTS estado         text        NOT NULL DEFAULT 'ok',
    ADD COLUMN IF NOT EXISTS estado_motivo  text,
    ADD COLUMN IF NOT EXISTS estado_em      timestamptz,
    ADD COLUMN IF NOT EXISTS pendurada_por  bigint      REFERENCES atendente(id),
    ADD COLUMN IF NOT EXISTS pendurada_em   timestamptz,
    ADD COLUMN IF NOT EXISTS removida_por   bigint      REFERENCES atendente(id),
    ADD COLUMN IF NOT EXISTS removida_em    timestamptz;

ALTER TABLE email_conta DROP CONSTRAINT IF EXISTS ck_email_conta_via;
ALTER TABLE email_conta ADD CONSTRAINT ck_email_conta_via
    CHECK (via IN ('oauth', 'delegacao'));
ALTER TABLE email_conta DROP CONSTRAINT IF EXISTS ck_email_conta_estado;
ALTER TABLE email_conta ADD CONSTRAINT ck_email_conta_estado
    CHECK (estado IN ('ok', 'reconectar', 'delegacao_recusada', 'removida'));

-- Conta sem token próprio já lia pela delegação (`gmail._token_delegado`).
UPDATE email_conta SET via = 'delegacao' WHERE refresh_token IS NULL;
UPDATE email_conta SET pendurada_em = criada_em, pendurada_por = atendente_id
 WHERE pendurada_em IS NULL;
-- Conta que o Google já tinha recusado (ativa = false) passa a dizer isso.
UPDATE email_conta SET estado = 'reconectar' WHERE NOT ativa AND estado = 'ok';

INSERT INTO schema_migracao (versao, descricao)
VALUES ('138', 'email_conta: via, escopos, estado e quem pendurou (abas fixas)');

COMMIT;
