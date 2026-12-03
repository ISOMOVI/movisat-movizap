-- ===========================================================================
-- 125 — As duas colunas finais no Compras e no Contratual, e o terceiro
--       desfecho: "Não atendido" (02/12)
-- ===========================================================================
-- 🔵 Ele, 02/12: *"Os painéis de compras, financeiro e contratual, devem ter
-- aquelas duas colunas finais de 'Atendimento realizado' e 'Não atendido',
-- igual ao do OP ... Os cards estão só desaparecendo após o finalizar, devem
-- vir para cá, como no Operacional"*. E, cobrando: *"foi por deliberação sua,
-- pois eu pedi elas sim!"*.
--
-- 🔴 **EU HAVIA RETIDO ISTO, e estava errado.** Ele deu a instrução E os nomes
-- na mesma frase. Eu tratei "nome de coluna é decisão dele" como se a decisão
-- ainda não tivesse sido tomada — e ela tinha, naquela mesma linha.
--
-- ⚠️ **O NOME ESCOLHIDO É O QUE JÁ EXISTE NO FINANCEIRO**, e isto está escrito
-- aqui para ele poder derrubar com uma linha de SQL. 📏 Medido: há TRÊS nomes
-- para a mesma ideia hoje -- no OP é *"Atendimento finalizado"* (e lá são
-- **situações do ERP**, 15694 e 16491, não colunas nossas), no Financeiro é
-- *"Atendimento feito"* (etapas nossas, cadastradas com as palavras dele em
-- 06/11), e ele escreveu *"Atendimento realizado"*. Usar o do Financeiro é o
-- que faz as três pipelines ficarem **iguais entre si** -- que é o pedido.
--
-- 🚨 **E O TERCEIRO DESFECHO É O QUE DESTRAVA O "VIR PARA CÁ".** Sem ele o card
-- não tem como parar em *Não atendido*: o `CHECK` só aceitava `resolvido` e
-- `virou_os`, e nenhum dos dois significa "não atendido". A coluna sem o
-- desfecho seria enfeite -- coluna que nenhum gesto alcança.
-- ===========================================================================

BEGIN;

-- ---------------------------------------------------------------------------
-- 1. O TERCEIRO DESFECHO
-- ---------------------------------------------------------------------------
-- ⚠️ Os dois antigos continuam valendo, com o mesmo nome: nenhum card existente
-- muda de desfecho, e `resolvido`/`virou_os` seguem sendo o que a Operação e o
-- Contratual gravam hoje.
ALTER TABLE pipeline_card DROP CONSTRAINT IF EXISTS pipeline_card_desfecho_conhecido;
ALTER TABLE pipeline_card
  ADD CONSTRAINT pipeline_card_desfecho_conhecido
  CHECK (desfecho IS NULL
         OR desfecho = ANY (ARRAY['resolvido'::text, 'virou_os'::text,
                                  'nao_atendido'::text]));

-- ---------------------------------------------------------------------------
-- 2. AS DUAS COLUNAS FINAIS, no Compras e no Contratual
-- ---------------------------------------------------------------------------
-- 🚨 O FINANCEIRO NÃO ENTRA: 📏 medido, ele **já tem** as duas (etapas 883 e
-- 884, as duas `final`). Inserir de novo criaria coluna repetida -- e é por
-- isto que o `INSERT` é idempotente pelo título dentro da aba.
--
-- ⚠️ A ORDEM É O FIM DA FILA, calculada: `max(ordem) + 1` e `+ 2` da própria
-- aba. Número fixo poria as duas no meio do Contratual, que já tem 6 colunas.
--
-- ⚠️ E AS COLUNAS PRÓPRIAS NÃO SAEM. O Contratual mantém *Assinado*,
-- *Não assinado* e *Desistiu de cancelar*: são o vocabulário daquele setor, ele
-- não pediu para trocar, e tirar coluna move card de lugar.
INSERT INTO pipeline_etapa (aba_id, titulo, ordem, ativo, final)
     SELECT a.id, t.titulo,
            (SELECT max(e.ordem) FROM pipeline_etapa e WHERE e.aba_id = a.id)
              + t.passo,
            true, true
       FROM painel_aba a
       CROSS JOIN (VALUES ('Atendimento feito', 1),
                          ('Não atendido', 2)) AS t(titulo, passo)
      WHERE a.painel IN ('compras', 'contratual')
        AND a.ativo
        AND NOT EXISTS (SELECT 1 FROM pipeline_etapa e
                         WHERE e.aba_id = a.id AND e.titulo = t.titulo);

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('125', now(),
             'Atendimento feito e Nao atendido no Compras e no Contratual, e o '
             'desfecho nao_atendido no CHECK -- o card finalizado passa a '
             'ANDAR para a coluna final (02/12)')
ON CONFLICT (versao) DO NOTHING;

COMMIT;

-- ============================================================================
-- CONFERÊNCIA, depois de aplicar — e a que importa é POR ABA:
--
--   SELECT a.painel, count(*) FROM pipeline_etapa e
--     JOIN painel_aba a ON a.id = e.aba_id GROUP BY 1 ORDER BY 1;
--     -- esperado: compras 4 -> 6 · contratual 6 -> 8 · financeiro 10 (INTACTO)
--     -- 🚨 O total geral não acusaria coluna posta no painel errado; o por aba sim.
--
--   SELECT a.painel, e.titulo, e.ordem FROM pipeline_etapa e
--     JOIN painel_aba a ON a.id = e.aba_id
--    WHERE e.final ORDER BY a.painel, e.ordem;
--     -- as finais de cada aba, na ordem; as duas novas no FIM da fila
--
--   SELECT count(*) FROM pipeline_card WHERE desfecho = 'nao_atendido';
--     -- esperado: 0 -- a migração não muda desfecho de card nenhum
-- ============================================================================
