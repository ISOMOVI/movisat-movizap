-- ============================================================================
-- 170 — LIGA o espelho na hora da OS interna (29/12)
-- ============================================================================
-- Dele, 29/12: "sim, siga" à saída do Harmonit começando pela situação da OS.
-- Depois de gravar a situação de uma OS pela ponte, o MoviZap pede ao FPSL
-- interno para reler só aquela OS no Harmonit (`fpsl_ponte.espelhar_na_hora`,
-- publicado e reiniciado antes desta). Não cria coluna. Desligar:
--   UPDATE config SET valor = 'false' WHERE chave = 'os_espelho_na_hora';
-- ============================================================================

BEGIN;

INSERT INTO config (chave, valor) VALUES ('os_espelho_na_hora', 'true')
ON CONFLICT (chave) DO UPDATE SET valor = 'true';

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('170', now(), 'Espelho na hora da OS interna LIGADO: depois de gravar a situacao pela ponte (29/12)')
ON CONFLICT (versao) DO NOTHING;

COMMIT;
