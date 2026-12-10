-- ===========================================================================
-- 135 — O RECADO "COMO VOCÊ ESTÁ HOJE?" E O LINK DO EVENTO DA AGENDA (09/12/2026)
-- ---------------------------------------------------------------------------
-- 🔵 Dele: *"ali um atalho para ajuste do status uma mensagem de 'como se
-- sente hoje?' igual tem no whatsapp e tinha no MSN - mesma regra do
-- whatsapp"*. Regra do WhatsApp: até 139 caracteres, com validade escolhida
-- (24 h, 7 dias ou até mudar). `recado_ate` NULL = até a pessoa mudar.
--
-- E, para o cartão da Agenda (dele: *"trazer os itens do meet ... para abrir
-- em outra aba com clique, como na aba inicial do chrome"*): `url` é o
-- `htmlLink` do evento no Google Agenda.
-- ===========================================================================
BEGIN;

ALTER TABLE atendente ADD COLUMN IF NOT EXISTS recado     text;
ALTER TABLE atendente ADD COLUMN IF NOT EXISTS recado_ate timestamptz;
ALTER TABLE atendente ADD COLUMN IF NOT EXISTS recado_em  timestamptz;
ALTER TABLE atendente DROP CONSTRAINT IF EXISTS atendente_recado_tamanho;
ALTER TABLE atendente ADD CONSTRAINT atendente_recado_tamanho
    CHECK (recado IS NULL OR char_length(recado) BETWEEN 1 AND 139);

ALTER TABLE agenda_evento ADD COLUMN IF NOT EXISTS url text;

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('135', now(), 'recado "como você está hoje?" (139, validade) e link do evento da agenda (09/12)');

COMMIT;
