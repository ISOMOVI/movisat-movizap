-- 148 — a resposta da pessoa ao convite, no cache da agenda (11/12/2026)
--
-- 🔵 Dele (11/12), ao aprovar o aviso de agenda (30 min e 5 min antes): evento
-- RECUSADO não avisa. Até aqui a sincronização não guardava a resposta ao
-- convite, e o recusado era um compromisso como qualquer outro.
--
-- · `agenda_evento.resposta`: o `responseStatus` do participante `self` no
--   Google (`accepted`, `declined`, `tentative`, `needsAction`). NULL = evento
--   sem lista de participantes (o que a própria pessoa criou só para si) ou
--   linha sincronizada antes desta migração -- os dois AVISAM.
--
-- ⚠️ O cartão da agenda no Início NÃO muda: ele continua listando tudo.

BEGIN;

ALTER TABLE agenda_evento ADD COLUMN IF NOT EXISTS resposta text;

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('148', now(), 'agenda_evento.resposta: recusado não gera aviso (11/12)');

COMMIT;
