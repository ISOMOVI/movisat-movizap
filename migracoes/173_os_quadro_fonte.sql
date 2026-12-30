-- 173 — o quadro da Operação lê a OS INTERNA (29/12/2026, passo 3 da saída do Harmonit)
--
-- Dele, 29/12: "siga para o passo 3, o quadro da Operação". Só DADO.
-- Medido antes de ligar (deploy/comparar_quadro.py do FPSL interno): 147 de 147 OS iguais nas duas
-- fontes; só `produto_id` difere em 14 (item do de-para), e o quadro não usa esse campo.
-- VOLTAR ao FPSL atual, sem publicar: UPDATE config SET valor='atual' WHERE chave='os_quadro_fonte';
BEGIN;
INSERT INTO config (chave, valor) VALUES ('os_quadro_fonte', 'interna')
ON CONFLICT (chave) DO UPDATE SET valor = EXCLUDED.valor;
INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('173', now(), 'Quadro da Operacao le a OS interna (os_quadro_fonte = interna), com volta automatica ao FPSL atual (29/12)')
ON CONFLICT (versao) DO NOTHING;
COMMIT;
