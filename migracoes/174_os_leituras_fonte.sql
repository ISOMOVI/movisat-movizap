-- 174 — as outras leituras da OS vêm da OS INTERNA (29/12/2026, passo 3 da saída do Harmonit)
--
-- Dele, 29/12: "siga pelos que faltam e não precisa parar". Só DADO.
-- Vale para: OS do cliente e clientes com OS (aba Agendar), endereço da OS e a ficha do card aberto.
-- A ficha usada pelo disparo de mensagem e pela auditoria segue lendo o Harmonit ao vivo.
-- Medido antes de ligar (deploy/comparar_leituras.py do FPSL interno): 60 de 60 fichas e endereços
-- iguais ao Harmonit ao vivo; nas listas, onde difere a OS interna é a que bate com o Harmonit.
-- VOLTAR ao FPSL atual, sem publicar: UPDATE config SET valor='atual' WHERE chave='os_leituras_fonte';
BEGIN;
INSERT INTO config (chave, valor) VALUES ('os_leituras_fonte', 'interna')
ON CONFLICT (chave) DO UPDATE SET valor = EXCLUDED.valor;
INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('174', now(), 'Leituras da OS (cliente, endereco, ficha da tela) vem da OS interna (os_leituras_fonte = interna), com volta automatica ao FPSL atual (29/12)')
ON CONFLICT (versao) DO NOTHING;
COMMIT;
