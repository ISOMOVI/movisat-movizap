-- ===========================================================================
-- 135 — SILENCIAR GRUPO, POR PESSOA (09/12/2026)
-- ---------------------------------------------------------------------------
-- 🔵 Dele: *"possibilidade de silenciar grupos para que não apareçam
-- notificações deles, também nas informações do grupo mesmo, como no
-- WhatsApp"*.
--
-- Por PESSOA: cada atendente silencia para si (como no WhatsApp). `ate` NULL
-- = para sempre; com data = até ali (8 horas, 1 semana). Silenciada NÃO conta
-- no selo das abas nem toca no Notificador (`/api/eu/notificacoes`); a lista
-- continua mostrando a conversa e a bolinha dela.
--
-- ⚠️ Só grupo por enquanto (a regra está em `conversas.silenciar`, não aqui:
-- abrir para conversa direta é decisão dele, e não pede migração).
-- ===========================================================================
BEGIN;

CREATE TABLE IF NOT EXISTS conversa_silenciada (
    atendente_id  bigint      NOT NULL REFERENCES atendente(id) ON DELETE CASCADE,
    conversa_id   bigint      NOT NULL REFERENCES conversa(id)  ON DELETE CASCADE,
    ate           timestamptz NULL,
    criada_em     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (atendente_id, conversa_id)
);

INSERT INTO schema_migracao (versao, descricao)
VALUES ('136', 'conversa silenciada por pessoa (grupos); era 135, renumerada em 09/12');

COMMIT;
