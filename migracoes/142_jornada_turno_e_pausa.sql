-- ===========================================================================
-- 142 — JORNADA: "INICIAR TURNO" E "PAUSA" (09/12/2026)
-- ---------------------------------------------------------------------------
-- 🔵 Dele (pergunta 5, Desktop\propostas_091226.md): ninguém recebe conversa
-- pela FILA antes de apertar "Iniciar turno" no Início; e *"botão de pausa que
-- impede novas conversas também e muda o status para Ausente"*.
--
-- · `atendente_dia.turno_iniciado_em`: o clique do dia (1 linha por pessoa
--   por dia já existe desde a 132).
-- · `atendente.pausa_desde`: a pausa MANUAL. ⚠️ Não basta `estado='ausente'`:
--   a régua põe ausente sozinha depois de minutos sem escrever, e quem só está
--   lendo não pode sair da fila por isso.
--
-- 🚨 SEM SUSTO NA PUBLICAÇÃO: quem já LOGOU HOJE quando esta migração é aplicada
-- ganha o turno iniciado agora -- senão a fila pararia para todo mundo que está
-- trabalhando e ainda não viu o botão.
-- ===========================================================================
BEGIN;

ALTER TABLE atendente_dia ADD COLUMN IF NOT EXISTS turno_iniciado_em timestamptz;
ALTER TABLE atendente     ADD COLUMN IF NOT EXISTS pausa_desde      timestamptz;

INSERT INTO atendente_dia (atendente_id, dia, turno_iniciado_em)
SELECT a.id,
       (now() AT TIME ZONE COALESCE(a.fuso, 'America/Sao_Paulo'))::date,
       now()
  FROM atendente a
 WHERE a.ativo
   AND a.logou_em IS NOT NULL
   AND (a.logou_em AT TIME ZONE COALESCE(a.fuso, 'America/Sao_Paulo'))::date
       = (now() AT TIME ZONE COALESCE(a.fuso, 'America/Sao_Paulo'))::date
ON CONFLICT (atendente_id, dia)
DO UPDATE SET turno_iniciado_em = COALESCE(atendente_dia.turno_iniciado_em, now());

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('142', now(), 'jornada: turno iniciado por dia e pausa manual fora da fila (09/12)');

COMMIT;
