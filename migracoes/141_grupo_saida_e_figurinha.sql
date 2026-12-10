-- ===========================================================================
-- 141 — SAIR DO GRUPO e COLEÇÃO DE FIGURINHAS (09/12/2026)
-- ---------------------------------------------------------------------------
-- 🔵 Dele, 09/12:
--  (6) "Sair do grupo": só owner e admin, com confirmação dupla; a conversa do
--      grupo fica marcada e não aceita mais envio (`_recusa_se_bloqueada`).
--  (11) Figurinhas: "salvar figurinha recebida na minha coleção" e reenviar.
--      Coleção POR PESSOA (`atendente_id`), e pronta para um pacote "da casa"
--      (`atendente_id` NULL + `pacote`) quando houver arte.
--
-- ⚠️ A figurinha aponta para a `midia` que já está no disco: salvar não copia
-- arquivo. `chave` impede a mesma figurinha duas vezes na coleção da pessoa
-- (o hash da mídia, ou o id dela quando não houver hash).
-- ===========================================================================
BEGIN;

ALTER TABLE conversa ADD COLUMN IF NOT EXISTS saimos_do_grupo_em  timestamptz NULL;
ALTER TABLE conversa ADD COLUMN IF NOT EXISTS saimos_do_grupo_por bigint NULL
    REFERENCES atendente(id) ON DELETE SET NULL;

CREATE TABLE IF NOT EXISTS figurinha (
    id                  bigserial   PRIMARY KEY,
    atendente_id        bigint      NULL REFERENCES atendente(id) ON DELETE CASCADE,
    pacote              text        NULL,
    midia_id            bigint      NOT NULL REFERENCES midia(id) ON DELETE CASCADE,
    chave               text        NOT NULL,
    origem_mensagem_id  bigint      NULL,
    criada_em           timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_figurinha_da_pessoa
    ON figurinha (atendente_id, chave) WHERE atendente_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS ux_figurinha_da_casa
    ON figurinha (pacote, chave) WHERE atendente_id IS NULL;

INSERT INTO schema_migracao (versao, descricao)
VALUES ('141', 'saida do grupo e colecao de figurinhas (09/12)');

COMMIT;
