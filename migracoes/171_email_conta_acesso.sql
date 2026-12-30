-- 171 — caixa de e-mail compartilhada: uma caixa, N acessos (29/12/2026)
--
-- Dele, 29/12: "o Rodrigo logará em um painel e definirá neste quem verá qual
-- e-mail nas abas [...] cada usuário terá o seu + o que ele definir com máximo
-- de 3 por enquanto". Plano: docs/22_Email_Caixas_Compartilhadas.md.
--
-- SÓ ACRESCENTA. A caixa PRÓPRIA continua sendo a de `atendente_id` (nada muda
-- para as linhas que existem: compartilhada = false). A caixa COMPARTILHADA é
-- vista só por quem tem linha ativa em `email_conta_acesso`; o `atendente_id`
-- dela guarda quem conectou e não dá acesso.
BEGIN;

ALTER TABLE email_conta
    ADD COLUMN IF NOT EXISTS compartilhada boolean NOT NULL DEFAULT false;

CREATE TABLE IF NOT EXISTS email_conta_acesso (
    id            bigserial PRIMARY KEY,
    conta_id      bigint NOT NULL REFERENCES email_conta(id) ON DELETE CASCADE,
    atendente_id  bigint NOT NULL REFERENCES atendente(id),
    ativo         boolean NOT NULL DEFAULT true,
    concedido_por bigint REFERENCES atendente(id),
    concedido_em  timestamptz NOT NULL DEFAULT now(),
    removido_por  bigint REFERENCES atendente(id),
    removido_em   timestamptz
);
-- Uma linha ATIVA por par; as removidas ficam como histórico.
CREATE UNIQUE INDEX IF NOT EXISTS ux_email_conta_acesso_ativo
    ON email_conta_acesso (conta_id, atendente_id) WHERE ativo;
CREATE INDEX IF NOT EXISTS ix_email_conta_acesso_pessoa
    ON email_conta_acesso (atendente_id) WHERE ativo;

INSERT INTO config (chave, valor) VALUES ('email_caixas_compartilhadas_teto', '3')
ON CONFLICT (chave) DO NOTHING;

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('171', now(), 'email: caixa compartilhada por tabela de acesso (uma caixa, N acessos)')
ON CONFLICT (versao) DO NOTHING;

COMMIT;
