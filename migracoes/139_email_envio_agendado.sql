-- 139 — desfazer envio e agendar envio (09/12/2026, bloco E5)
--
-- 🔵 Dele: "deve ser 100% aderente ao Gmail". A API do Gmail NÃO tem agendar
-- nem desfazer envio: os dois são nossos, e são a MESMA coisa -- um envio que
-- espera numa fila até `enviar_em`:
--   tipo 'desfazer' -> enviar_em = agora + 10 s (MOVIZAP_EMAIL_DESFAZER_S);
--   tipo 'agendado' -> enviar_em = a data/hora escolhida.
-- 🚨 O DESPACHO "TOMA" A LINHA (pendente -> enviando) num UPDATE só: o timer
-- do serviço e a rotina do cron nunca mandam a mesma mensagem duas vezes.
BEGIN;

CREATE TABLE IF NOT EXISTS email_envio_agendado (
    id            bigserial   PRIMARY KEY,
    conta_id      bigint      NOT NULL REFERENCES email_conta(id),
    atendente_id  bigint      REFERENCES atendente(id),
    tipo          text        NOT NULL CHECK (tipo IN ('desfazer', 'agendado')),
    dados         jsonb       NOT NULL,
    enviar_em     timestamptz NOT NULL,
    estado        text        NOT NULL DEFAULT 'pendente'
                  CHECK (estado IN ('pendente', 'enviando', 'enviado', 'cancelado', 'falhou')),
    motivo        text,
    id_externo    text,
    criado_em     timestamptz NOT NULL DEFAULT now(),
    atualizado_em timestamptz NOT NULL DEFAULT now(),
    enviado_em    timestamptz
);
CREATE INDEX IF NOT EXISTS ix_email_envio_agendado_fila
    ON email_envio_agendado (enviar_em) WHERE estado = 'pendente';
CREATE INDEX IF NOT EXISTS ix_email_envio_agendado_conta
    ON email_envio_agendado (conta_id, estado);

INSERT INTO schema_migracao (versao, descricao)
VALUES ('139', 'email_envio_agendado: desfazer envio (10 s) e agendar envio');

COMMIT;
