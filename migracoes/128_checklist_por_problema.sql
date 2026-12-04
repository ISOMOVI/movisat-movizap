-- ============================================================================
-- MoviZap — migração 128: o checklist pode ser de UM PROBLEMA, não só da etapa
--
-- 🔵 Pedido dele em 03/12, sobre a OS de ressarcimento que passa a parar na
-- coluna "Pendente de ação da Movisat": *"e sempre que ele abrir no OP - abrir
-- com esse cheklist: Desativar placa na Weso / Desativar placa na Oficina /
-- Desativar Central 24h / Desativar Chip de Dados"*, e *"pode adicionar na
-- tela de cheklist tbm"*.
--
-- 🚨 POR QUE UMA COLUNA NOVA, E NÃO SÓ QUATRO LINHAS NA 16487. O modelo da 090
-- é chaveado por SITUAÇÃO, e situação é COLUNA: pendurar os 4 itens em 16487
-- sem escopo os poria em TODA OS que passasse por "Pendente de ação da
-- Movisat" -- instalação, manutenção, rescisão, qualquer uma. 📏 Medido em
-- 03/12: a 16487 tem HOJE zero modelos e zero itens, então o estrago apareceria
-- inteiro na primeira abertura, e em cima de OS de cliente.
--
-- ⚠️ `problema_id` NULO É O COMPORTAMENTO DE SEMPRE: "toda OS desta coluna".
-- 📏 Os 34 modelos que já existem (situações 251, 677, 890, 1316, 15797, 16488
-- e 16490) ficam nulos e não mudam de sentido -- e os 732 `checklist_item` já
-- marcados não são tocados, porque item é CÓPIA e não referência (regra da
-- 090).
--
-- 🚨 `checklist_item` NÃO MUDA, e isto foi LIDO antes de ser afirmado
-- (`pg_constraint`, não suposição): o `checklist_item_modelo_uma_vez
-- UNIQUE (numero_os, situacao_id, de_modelo_id)` já carrega o escopo dentro do
-- `de_modelo_id`, então a cópia idempotente continua idempotente sem uma linha
-- de alteração. Eu ia mexer nela e não precisava.
--
-- ⚠️ `problema_id` SEM chave estrangeira, pela mesma régua do `situacao_id` da
-- 090: o catálogo de problemas vive no Harmonit, não em tabela nossa. Inventar
-- uma tabela criaria uma segunda fonte para a mesma lista.
-- ============================================================================

BEGIN;

-- 1. A coluna ----------------------------------------------------------------
ALTER TABLE checklist_modelo
  ADD COLUMN IF NOT EXISTS problema_id integer;

COMMENT ON COLUMN checklist_modelo.problema_id IS
  'O problema da OS a que este item se aplica (id do Harmonit). NULO = toda OS '
  'daquela situação, que é o comportamento da 090. Preenchido = só a OS com '
  'aquele problema -- 7524 é o ressarcimento.';

-- 2. O índice passa a conhecer o escopo --------------------------------------
--
-- ⚠️ DROP + CREATE, não CREATE a mais: dois índices sobre a mesma consulta
-- fariam o planejador escolher um e o outro só custaria escrita.
DROP INDEX IF EXISTS checklist_modelo_etapa_idx;

CREATE INDEX IF NOT EXISTS checklist_modelo_etapa_idx
    ON checklist_modelo (situacao_id, problema_id, ordem) WHERE ativo;

-- 3. O SEED: os quatro itens do ressarcimento --------------------------------
--
-- 🔵 Os quatro textos são dele, literais, na ordem em que ele os escreveu.
--
-- ⚠️ "Desativar" aqui é item de MARCAR, e só: nenhum deles dispara nada. A
-- Weso, a oficina, a Central 24h e o chip se desativam fora do MoviZap, e o
-- item registra que alguém fez -- a mesma régua do "Nota Fiscal (emitir e
-- enviar)" da 090.
--
-- 🚨 16487 É UMA DAS 17, conferido na tupla `SITUACOES` de `paineis.py`: é por
-- isso que o `checklist._etapa_conhecida` aceita, e é por isso que a `CFG_17.1`
-- já tem a linha dela na tela.
INSERT INTO checklist_modelo (situacao_id, problema_id, texto, ordem) VALUES
  (16487, 7524, 'Desativar placa na Weso',     1),
  (16487, 7524, 'Desativar placa na Oficina',  2),
  (16487, 7524, 'Desativar Central 24h',       3),
  (16487, 7524, 'Desativar Chip de Dados',     4)
ON CONFLICT DO NOTHING;

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('128', now(), 'checklist_modelo.problema_id: o checklist pode ser de UM problema da etapa, e os 4 itens do ressarcimento (16487 / problema 7524) (03/12)');

COMMIT;

-- ----------------------------------------------------------------------------
-- CONFERÊNCIA (só leitura, depois de aplicar):
--
--   SELECT problema_id, count(*) FROM checklist_modelo GROUP BY 1 ORDER BY 1;
--     -- esperado: NULL -> 34 | 7524 -> 4
--
--   SELECT situacao_id, problema_id, texto, ordem FROM checklist_modelo
--    WHERE problema_id IS NOT NULL ORDER BY ordem;
--     -- esperado: as 4 linhas de 16487/7524, na ordem 1..4
--
--   SELECT indexdef FROM pg_indexes
--    WHERE indexname = 'checklist_modelo_etapa_idx';
--     -- esperado: (situacao_id, problema_id, ordem) WHERE ativo
--
--   SELECT count(*) FROM checklist_item;
--     -- esperado: 732 -- A MIGRAÇÃO NÃO CRIA ITEM DE CARD NENHUM. O item
--     -- nasce quando um card de ressarcimento abre a coluna 16487.
--
--   SELECT count(*) FROM checklist_item WHERE situacao_id = 16487;
--     -- esperado: 0 antes de alguém abrir o primeiro card
-- ----------------------------------------------------------------------------
