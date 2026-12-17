-- ============================================================================
-- 157 — A coluna "Pagamento técnicos" passa do Financeiro para o Serviço dos técnicos (16/12/2026)
--
-- 🔵 Dele, 16/12: *"Na aba 'Financeiro' a coluna inteira de pagamento técnicos, e suas
-- amarrações, chegadas e saídas, deve ir para a aba 'Serviço dos Técnicos' - deverá ser
-- a primeira coluna com o mesmo nome mesmo."*
--
-- A etapa (a coluna) muda de ABA: da `PNL_1.4` para a `PNL_1.6`, as duas do painel
-- `financeiro`. Com ela vão TODOS os cards de pedido de pagamento: os abertos (que já
-- estão nela) e os já finalizados, que estavam em "Atendimento feito" do Financeiro.
-- O destino do formulário `pagamento-tecnicos` é a própria etapa, então a chegada vai junto.
-- Sem coluna nova. O Financeiro volta a ter as 10 colunas dele.
-- ============================================================================
BEGIN;

UPDATE pipeline_etapa
   SET aba_id = (SELECT id FROM painel_aba WHERE codigo_tela = 'PNL_1.6'), ordem = 0
 WHERE id = (SELECT valor::int FROM config WHERE chave = 'pagamento_tecnicos_etapa_id');

UPDATE pipeline_card c
   SET aba_id = (SELECT id FROM painel_aba WHERE codigo_tela = 'PNL_1.6'),
       etapa_id = (SELECT valor::int FROM config WHERE chave = 'pagamento_tecnicos_etapa_id')
  FROM formulario_solicitacao s JOIN formulario f ON f.id = s.formulario_id
 WHERE s.id = c.solicitacao_id AND f.slug = 'pagamento-tecnicos';

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('157', now(),
        'a etapa Pagamento tecnicos e os cards de pedido de pagamento passam da aba PNL_1.4 (Financeiro) para a PNL_1.6 (Servico dos tecnicos) (16/12)');

COMMIT;
