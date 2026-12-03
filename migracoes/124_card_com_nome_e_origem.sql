-- ===========================================================================
-- 124 — O card com NOME PRÓPRIO e o ponteiro para quem o gerou (02/12)
-- ===========================================================================
-- 🔵 Ele, 02/12: *"No financeiro, depois de abrir a outra aba do FPSL para
-- subir o termo, abrir na tela do Movizap uma caixa de diálogo que pergunta:
-- 'O termo foi enviado pelo painel?' SIM = move para coluna de finalizado /
-- NÃO = gera um card de nova solicitação para o Operacional chamado 'Termo
-- assinado', ali proponha os dados do card para que a operação passe ele no
-- painel"*.
--
-- 🚨 **POR QUE PRECISA DE MIGRAÇÃO, e eu tentei primeiro sem.** O plano óbvio
-- era o card novo reusar a MESMA solicitação do card do Financeiro: viria com
-- o nome do cliente, as respostas e os anexos de graça. 📏 Medido antes de
-- escrever: existe `ux_pipeline_card_solicitacao`, UNIQUE em
-- `solicitacao_id`. Dois cards não dividem uma solicitação, e é regra boa --
-- ela é o que impede o semeador de duplicar card de OS. Então o card novo
-- nasce **sem solicitação**, e um card sem solicitação **não tem nome**:
-- `CorpoDoCard.vue` escreve `card.formulario || 'Card ' + card.id`, e o dele
-- sairia *"Card 5731"* em vez de *"Termo assinado"*.
--
-- ⚠️ **DUAS COLUNAS, E A SEGUNDA NÃO É ENFEITE.** Sem `origem_card_id`, o card
-- da Operação é um bilhete anônimo: *"Termo assinado"* de qual contrato, de
-- qual cliente, com qual anexo? O ponteiro é o que leva de volta à solicitação
-- que tem as respostas e o PDF. 🚨 **E é UM ponteiro, não dois:** o caminho de
-- volta se descobre por `WHERE origem_card_id = N`, e dois ponteiros a manter
-- em sincronia divergem na primeira exceção.
--
-- ⚠️ NADA É OBRIGATÓRIO E NADA MUDA DE COMPORTAMENTO AQUI. As duas colunas
-- nascem nulas nos 56 cards que existem, e nenhuma consulta de hoje as lê. O
-- gesto novo vem no código, não nesta migração.
-- ===========================================================================

BEGIN;

-- ---------------------------------------------------------------------------
-- 1. O NOME DO CARD, para o card que não vem de formulário
-- ---------------------------------------------------------------------------
-- ⚠️ `text` e não `varchar(N)`: teto de texto neste banco é decisão dele, e
-- aqui quem escreve é o servidor, com uma frase que o código fixa.
ALTER TABLE pipeline_card ADD COLUMN IF NOT EXISTS titulo text;

COMMENT ON COLUMN pipeline_card.titulo IS
  'Nome do card quando ele nao vem de formulario. A tela mostra '
  'titulo > formulario > "Card N", nesta ordem.';

-- ---------------------------------------------------------------------------
-- 2. O PONTEIRO: qual card gerou este
-- ---------------------------------------------------------------------------
-- 🚨 `ON DELETE SET NULL`, e não `CASCADE`: apagar o card do Financeiro não
-- pode apagar a tarefa que ele criou para a Operação. O card novo perde a
-- procedência e continua existindo -- que é o comportamento certo, porque a
-- tarefa continua precisando ser feita.
ALTER TABLE pipeline_card
  ADD COLUMN IF NOT EXISTS origem_card_id integer
  REFERENCES pipeline_card(id) ON DELETE SET NULL;

COMMENT ON COLUMN pipeline_card.origem_card_id IS
  'O card que gerou este. Hoje: o card do Financeiro que respondeu NAO a '
  '"O termo foi enviado pelo painel?".';

-- ⚠️ O ÍNDICE É PARA O CAMINHO DE VOLTA, que é a leitura que a ficha faz:
-- "este card gerou algum?" é `WHERE origem_card_id = N`, e sem índice isso é
-- varredura da tabela em toda abertura de card.
CREATE INDEX IF NOT EXISTS idx_pipeline_card_origem
    ON pipeline_card (origem_card_id)
 WHERE origem_card_id IS NOT NULL;

-- ---------------------------------------------------------------------------
-- 3. UM CARD NÃO É ORIGEM DE SI MESMO
-- ---------------------------------------------------------------------------
-- ⚠️ Barato de prender e impossível de achar depois: um laço de um nó faria a
-- ficha mostrar o card apontando para ele mesmo, e a tela desenharia *"gerou o
-- card 4303"* dentro do card 4303.
ALTER TABLE pipeline_card
  DROP CONSTRAINT IF EXISTS pipeline_card_origem_nao_e_ela_mesma;
ALTER TABLE pipeline_card
  ADD CONSTRAINT pipeline_card_origem_nao_e_ela_mesma
  CHECK (origem_card_id IS NULL OR origem_card_id <> id);

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('124', now(),
             'pipeline_card.titulo e origem_card_id: card com nome proprio e '
             'o ponteiro do "Termo assinado" (02/12)')
ON CONFLICT (versao) DO NOTHING;

COMMIT;

-- ============================================================================
-- CONFERÊNCIA, depois de aplicar:
--
--   SELECT count(*) FROM pipeline_card WHERE titulo IS NOT NULL;
--     -- esperado: 0 -- a migração não nomeia card nenhum
--
--   SELECT count(*) FROM pipeline_card WHERE origem_card_id IS NOT NULL;
--     -- esperado: 0 -- nenhum par existe antes do gesto novo
--
--   SELECT conname FROM pg_constraint
--    WHERE conrelid = 'pipeline_card'::regclass
--      AND conname = 'pipeline_card_origem_nao_e_ela_mesma';
--     -- esperado: 1 linha
-- ============================================================================
