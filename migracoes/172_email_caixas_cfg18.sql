-- 172 — aba CFG_18.1 (caixas de e-mail compartilhadas) e a caixa própria automática (29/12/2026)
--
-- Dele, 29/12: a aba "aparecerá para ele [Rodrigo] e owner apenas"; a caixa
-- própria de cada um entra sozinha pelo domínio. Só DADO; nenhuma coluna.
-- Desligar a própria automática: UPDATE config SET valor='false' WHERE chave='email_caixa_propria_automatica';
-- Tirar a aba do Rodrigo: DELETE FROM tela_concedida WHERE codigo_tela='CFG_18.1' AND atendente_id=11168;
BEGIN;

INSERT INTO config (chave, valor) VALUES ('email_caixa_propria_automatica', 'true')
ON CONFLICT (chave) DO NOTHING;

INSERT INTO tela_concedida (atendente_id, codigo_tela, concedida_por)
SELECT r.id, 'CFG_18.1', (SELECT id FROM atendente WHERE owner AND ativo ORDER BY id LIMIT 1)
  FROM atendente r WHERE r.id = 11168 AND r.ativo
ON CONFLICT (atendente_id, codigo_tela) DO NOTHING;

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('172', now(), 'email: aba CFG_18.1 concedida ao Rodrigo e caixa propria automatica ligada (29/12)')
ON CONFLICT (versao) DO NOTHING;

COMMIT;
