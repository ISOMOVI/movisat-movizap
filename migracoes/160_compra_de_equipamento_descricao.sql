-- ============================================================================
-- MoviZap — migração 160: a descrição do "Compra de equipamento" fala com o CLIENTE (17/12/2026)
-- ============================================================================
-- 🚨 A 159 gravou em `descricao` uma frase interna ("Abre como nova demanda no
-- Contratual"), e a página pública MOSTRA a descrição logo abaixo do título.
-- Visto na foto da etapa 3, antes de o formulário ser ligado. Texto do cliente,
-- sem nome de setor nosso.
-- ⚠️ Só dado: não pede reinício.
-- ============================================================================
BEGIN;

UPDATE formulario
   SET descricao = 'Informe o tipo de equipamento e a quantidade. Nossa equipe entra em contato com a proposta.',
       atualizado_em = now()
 WHERE slug = 'compra-de-equipamento';

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('160', now(),
        'formulario Compra de equipamento: a descricao passa a falar com o cliente, sem nome de setor interno (17/12)');

COMMIT;
