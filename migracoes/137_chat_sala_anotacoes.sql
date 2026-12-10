-- ===========================================================================
-- 139 — A SALA FIXA "ANOTAÇÕES" DO CHAT INTERNO (09/12/2026)
-- ---------------------------------------------------------------------------
-- 🔵 Dele: *"possibilidade de ter uma conversa fixa interna chamada
-- 'Anotações'"*. Uma por pessoa, sempre no topo, só ela dentro.
--
-- 🚨 TIPO NOVO, NÃO GRUPO DE UM. O grupo exige 2+ e aceita convidado; a sala
-- de anotações não aceita ninguém e não some da lista. Por isso `anotacoes`.
-- `par` = 'notas:<atendente_id>' -- a mesma chave única que impede sala
-- direta duplicada impede duas Anotações da mesma pessoa (dois cliques ao
-- mesmo tempo dão a mesma sala).
--
-- Reversão (só se nenhuma sala `anotacoes` existir):
--   DELETE FROM chat_sala WHERE tipo = 'anotacoes';  -- apaga as notas!
--   e recriar as duas CHECK como estavam na 026.
-- ===========================================================================
BEGIN;

ALTER TABLE chat_sala DROP CONSTRAINT chat_sala_tipo_check;
ALTER TABLE chat_sala ADD CONSTRAINT chat_sala_tipo_check
    CHECK (tipo IN ('direta', 'grupo', 'anotacoes'));

ALTER TABLE chat_sala DROP CONSTRAINT chat_sala_par_coerente;
ALTER TABLE chat_sala ADD CONSTRAINT chat_sala_par_coerente CHECK (
    (tipo = 'direta'    AND par IS NOT NULL AND nome IS NULL) OR
    (tipo = 'grupo'     AND par IS NULL     AND nome IS NOT NULL) OR
    (tipo = 'anotacoes' AND par LIKE 'notas:%' AND nome IS NULL));

INSERT INTO schema_migracao (versao, descricao)
VALUES ('137', 'chat interno: tipo de sala anotacoes (uma por pessoa)');

COMMIT;
