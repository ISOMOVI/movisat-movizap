-- ============================================================================
-- MoviZap — migração 130: o destino do card vira TABELA, e uma coluna pode ser
-- alimentada por MAIS DE UMA situação
--
-- 🚨 ESTA MIGRAÇÃO CONSERTA A 129, APLICADA HOJE MESMO. A 129 repontou a etapa
-- 875 ("Nova solicitação" do Financeiro) de 15746 para 16487+7524 -- e isso
-- deixou a situação **15746 SEM DESTINO NENHUM**.
--
-- 🚨 POR QUE AQUILO ERA GRAVE, e não cosmético: 15746 NÃO É uma das 17 colunas
-- do painel da Operação. Ela saiu das 17 na migração 106 e vive em
-- `paineis.SITUACOES_REENDERECADAS`. Uma OS em 15746 só era visível pelo card
-- do Financeiro. Sem destino, ela desapareceria de TODAS as telas -- o `M12` na
-- forma mais cara, e nada acusaria: o card simplesmente não estaria lá.
-- 📏 Quem pegou foi a trava `teste_destino_do_card.py` ::
-- `test_toda_situacao_reenderecada_tem_etapa_que_a_recebe`, escrita em 11/11
-- exatamente para este caso. Ela reprovou na suíte e o defeito não subiu.
--
-- 🚨 E POR QUE UMA SEGUNDA COLUNA NÃO SERVE. A frase dele é *"deveria ter
-- nascido no painel Financeiro, na etapa correta 'Nova solicitação'"*. Criar
-- uma coluna nova "Ressarcimento" ao lado partiria em duas a fila que ele
-- nomeou. O que a realidade pede é o contrário: UMA coluna, alimentada por
-- DUAS situações -- 15746 (o que já existe) e 16487+7524 (o ressarcimento
-- novo). O modelo de uma coluna por etapa não cabia nisso.
--
-- ⚠️ `pipeline_etapa.recebe_situacao` CONTINUA EXISTINDO e volta ao valor de
-- antes. Ela não é mais a lista de destinos -- é o que a TELA lê para saber que
-- aquela coluna recebe de fora (`pipeline.py:144` e `paineis.py:1144`). Mexer
-- nesses dois leitores para ler a tabela nova seria mexer no desenho do painel
-- numa migração que fala de destino. A trava nova exige que as duas fontes não
-- divirjam.
-- ============================================================================

BEGIN;

-- 1. A tabela -----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pipeline_destino (
    id         bigserial PRIMARY KEY,
    etapa_id   bigint      NOT NULL REFERENCES pipeline_etapa(id) ON DELETE CASCADE,
    situacao   integer     NOT NULL,
    problema   integer,
    criado_em  timestamptz NOT NULL DEFAULT now()
);

COMMENT ON TABLE pipeline_destino IS
  'Que situacao do ERP (e, opcionalmente, que problema) alimenta cada coluna. '
  'Uma coluna pode ter VARIAS linhas aqui: a "Nova solicitacao" do Financeiro '
  'recebe 15746 e tambem 16487+7524 (o ressarcimento). Ver migracao 130.';

COMMENT ON COLUMN pipeline_destino.problema IS
  'NULO = toda OS daquela situacao, que e o comportamento da 106. Preenchido = '
  'so a OS com aquele problema -- 7524 e o ressarcimento. Sem chave estrangeira '
  'porque o catalogo de problemas vive no Harmonit, nao em tabela nossa.';

-- 🚨 A UNICIDADE É DO PAR, NÃO DA SITUAÇÃO. Duas linhas com o mesmo
-- (situação, problema) fariam o `semear_os` criar card duas vezes para a mesma
-- OS, em abas diferentes, sem ninguém pedir.
-- 🚨 `coalesce(-1)` porque NULO NÃO COLIDE COM NULO em índice único do
-- Postgres: sem ele, dois destinos "toda OS de 16487" voltariam a conviver.
CREATE UNIQUE INDEX IF NOT EXISTS idx_pipeline_destino_par
    ON pipeline_destino (situacao, coalesce(problema, -1));

CREATE INDEX IF NOT EXISTS idx_pipeline_destino_etapa
    ON pipeline_destino (etapa_id);

-- 2. A etapa 875 volta ao que era --------------------------------------------
--
-- ⚠️ DESFAZ O `UPDATE` DA 129. O escopo do ressarcimento passa a viver na
-- tabela nova; aqui a coluna volta a dizer "esta coluna recebe 15746", que é a
-- verdade que a tela lê desde 11/11.
UPDATE pipeline_etapa
   SET recebe_situacao = 15746,
       recebe_problema = NULL
 WHERE id = 875
   AND recebe_situacao = 16487;

-- 3. Semeia a tabela com o que já existia ------------------------------------
--
-- 🚨 LÊ DE `pipeline_etapa`, NÃO DE LISTA ESCRITA À MÃO. Três ids digitados
-- aqui seriam três chances de errar, e um destino perdido na semeadura é uma
-- fila invisível. O `ON CONFLICT` deixa esta migração ser relida sem estrago.
INSERT INTO pipeline_destino (etapa_id, situacao, problema)
SELECT id, recebe_situacao, recebe_problema
  FROM pipeline_etapa
 WHERE recebe_situacao IS NOT NULL
ON CONFLICT DO NOTHING;

-- 4. O destino novo: o ressarcimento na MESMA coluna -------------------------
--
-- 🔵 *"nasce nos dois ja disse, é hibirda o checklist é só para o card do OP.
--     Mas como tem OS, a do OP deve ir para 'pendente movisat'"* (04/12).
--
-- 🚨 O CARD DO OP NÃO VEM DAQUI. A OS de ressarcimento passou a nascer na
-- situação 16487, que É uma das 17 colunas do painel da Operação -- então o
-- card do OP é desenhado nativamente pela ponte, na coluna "Pendente de ação da
-- Movisat". O que esta linha resolve é o OUTRO lado do híbrido: o card do
-- Financeiro, que sem ela deixaria de nascer.
--
-- ⚠️ O ESCOPO POR PROBLEMA É O QUE IMPEDE O ESTRAGO: sem ele, TODA OS que passa
-- por "Pendente de ação da Movisat" -- instalação, manutenção, rescisão --
-- abriria card no painel Financeiro.
INSERT INTO pipeline_destino (etapa_id, situacao, problema)
SELECT 875, 16487, 7524
 WHERE EXISTS (SELECT 1 FROM pipeline_etapa WHERE id = 875)
ON CONFLICT DO NOTHING;

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('130', now(), 'pipeline_destino: o destino do card vira tabela e UMA coluna pode receber VARIAS situacoes -- conserta a 129, que deixou 15746 sem destino, e poe o ressarcimento (16487+7524) na mesma "Nova solicitacao" do Financeiro (04/12)');

COMMIT;

-- ----------------------------------------------------------------------------
-- CONFERÊNCIA (só leitura, depois de aplicar):
--
--   SELECT d.situacao, d.problema, d.etapa_id, e.titulo, a.painel
--     FROM pipeline_destino d
--     JOIN pipeline_etapa e ON e.id = d.etapa_id
--     JOIN painel_aba a ON a.id = e.aba_id
--    ORDER BY d.situacao, d.problema;
--     -- esperado: 4 linhas
--     --   15695 / NULL -> 469 Nova solicitacao   (pos_venda)
--     --   15746 / NULL -> 875 Nova solicitacao   (financeiro)
--     --   16487 / 7524 -> 875 Nova solicitacao   (financeiro)  <- o novo
--     --   16492 / NULL -> 885 Elaborar contrato  (contratual)
--
--   -- as duas fontes não divergem: toda coluna que diz "recebo" tem linha
--   SELECT e.id FROM pipeline_etapa e
--    WHERE e.recebe_situacao IS NOT NULL
--      AND NOT EXISTS (SELECT 1 FROM pipeline_destino d
--                       WHERE d.etapa_id = e.id
--                         AND d.situacao = e.recebe_situacao);
--     -- esperado: nenhuma linha
-- ----------------------------------------------------------------------------
