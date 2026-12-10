-- ===========================================================================
-- 133 — O CLIENTE PODE NASCER DO FPSL (09/12/2026, a mescla do Cadastro)
-- ---------------------------------------------------------------------------
-- 🔵 Dele, 08/12: *"a aba no movizap 'cadastro'... deve ser caminho API para o
-- cadastros do FPSL, mesclado"*; e, em 09/12, sobre as 51 fichas que o FPSL
-- tem e o Harmonit não: *"já devem fazer parte daquela base unificada, porém
-- especificando origem no banco"*.
--
-- 📏 51 fichas de fonte "contrato" no FPSL, 0 com `harmonit_id`, 50 fora do
-- MoviZap. Elas entram como `cliente` com `origem = 'fpsl'` -- e o CHECK só
-- aceitava 'harmonit' e 'movizap'.
--
-- ⚠️ Nada mais muda: ids, FKs (5 tabelas apontam para `cliente`) e as
-- linhas existentes ficam como estão.
-- ===========================================================================
BEGIN;

ALTER TABLE cliente DROP CONSTRAINT cliente_origem_check;
ALTER TABLE cliente ADD CONSTRAINT cliente_origem_check
    CHECK (origem = ANY (ARRAY['harmonit'::text, 'movizap'::text, 'fpsl'::text]));

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('133', now(), 'cliente.origem aceita fpsl: a mescla do Cadastro (09/12)');

COMMIT;
