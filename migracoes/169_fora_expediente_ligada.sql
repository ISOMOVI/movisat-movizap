-- ============================================================================
-- 169 — LIGA a mensagem de fora do expediente (18/12)
-- ============================================================================
-- Dele, 18/12: *"ligar ela para novas conversas"* e *"caso a mensagem sem dono
-- entre fora do expediente, mensagem de fora do expediente; se já tiver dono,
-- chega normalmente para o dono"*. A regra mudou no código
-- (`automacao.fora_do_expediente`, publicado e reiniciado antes desta): só
-- conversa SEM dono, quando ninguém da equipe está dentro da jornada.
-- Desligar é pela tela Geral (CFG_7.1).
-- ============================================================================

BEGIN;

INSERT INTO config (chave, valor) VALUES ('fora_expediente_ligada', 'true')
ON CONFLICT (chave) DO UPDATE SET valor = 'true';

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('169', now(), 'Mensagem de fora do expediente LIGADA, na regra nova: so conversa sem dono (18/12)')
ON CONFLICT (versao) DO NOTHING;

COMMIT;
