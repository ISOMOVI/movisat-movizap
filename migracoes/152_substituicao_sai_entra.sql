-- ===========================================================================
-- 152 — FORMULÁRIOS: DUAS VALIDAÇÕES NOVAS PERMITIDAS (15/12/2026)
-- ---------------------------------------------------------------------------
-- 🔵 Dele, 15/12: *"formulario de substituição, precisa ter veiculo que saira e
-- que entrara, pode ser um ao lado do outro ... para quando os dados entrarem
-- ficarem 'sai: -> Entra:'"*. Mockup aprovado no mesmo dia.
--
-- · `formulario_campo.validacao` tem uma lista fechada (migração 079). Esta
--   migração SÓ ALARGA a lista com as duas marcas novas:
--     `par_sai_entra` — o campo vira pares "Sai: ... → Entra: ...";
--     `conta_pares`   — a quantidade é contada pelo servidor.
-- · NENHUMA LINHA MUDA AQUI: nenhum formulário passa a usar as marcas. Quem
--   liga o formulário de Substituição é a migração 153, o ÚLTIMO passo da
--   publicação (depois da página pública nova no ar).
-- · Não muda tipo de coluna (a coluna segue varchar(16); as duas marcas cabem).
-- · Idempotente.
-- ===========================================================================
BEGIN;

ALTER TABLE formulario_campo DROP CONSTRAINT IF EXISTS formulario_campo_validacao_check;
ALTER TABLE formulario_campo
    ADD CONSTRAINT formulario_campo_validacao_check CHECK (
        validacao IS NULL OR validacao IN (
            'cpf', 'cnpj', 'placa', 'telefone', 'email', 'cep',
            'par_sai_entra', 'conta_pares'));

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('152', now(), 'formulario_campo.validacao: aceita par_sai_entra e conta_pares (15/12)');

COMMIT;
