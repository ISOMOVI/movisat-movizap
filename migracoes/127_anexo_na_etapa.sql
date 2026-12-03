-- ===========================================================================
-- 127 — O campo `Anexos` entra na ETAPA, senão o cliente nunca o vê (02/12)
-- ===========================================================================
-- 🔴 **CONSERTO DE UM DEFEITO MEU, e quem o achou foi uma trava.** A migração
-- **126** criou o campo `MZ_ANEXOS` nos cinco formulários — e **não o citou em
-- etapa nenhuma**. O `teste_etapas_dos_formularios.py` reprovou na hora, e o
-- docstring dele já dizia exatamente isto:
--
--   *"O defeito silencioso: a pergunta existe, é obrigatória, e o cliente nunca
--   a vê porque nenhuma etapa a cita."*
--
-- 🚨 **O FORMULÁRIO É DESENHADO PELAS ETAPAS, não pela tabela de campos.**
-- `formulario.etapas` é um JSON com o trilho de passos, e cada passo lista os
-- `nosso_nome` que desenha. Campo fora de toda etapa existe no banco, aceita
-- valor pelo servidor, e **não aparece na tela** — o pior dos dois mundos.
--
-- ⚠️ **ENTRA NO ÚLTIMO PASSO DE CADA UM, que é onde mora o Detalhe:**
--
--   administrativo ......... "A solicitação"         (detalhe-o-maximo...)
--   financeiro ............. "A solicitação"         (detalhe-sua-solicitacao)
--   rescisao ............... "A solicitação"         (detalhe-o-motivo)
--   demonstracao ........... "A solicitação"         (detalhe-sua-operacao...)
--   credenciamento-tecnico . "TABELA DE SERVIÇOS"    (caso-tenha-alguma-consid...)
--
-- ⚠️ E entra no **FIM** da lista de campos do passo, pela mesma razão da 126: o
-- anexo vem depois de a pessoa dizer do que se trata.
--
-- 🚨 IDEMPOTENTE: só acrescenta onde `anexos` ainda não está citado.
-- ===========================================================================

BEGIN;

-- ---------------------------------------------------------------------------
-- Acrescenta 'anexos' ao ÚLTIMO passo de cada um dos cinco
-- ---------------------------------------------------------------------------
-- ⚠️ `jsonb_set` no índice do último elemento: o caminho é
-- `{<ultimo>,campos}`, e `<ultimo>` é `jsonb_array_length(etapas) - 1`.
-- Reescrever o JSON inteiro à mão arriscaria perder título ou ordem de um passo.
UPDATE formulario f
   SET etapas = jsonb_set(
         f.etapas,
         ARRAY[(jsonb_array_length(f.etapas) - 1)::text, 'campos'],
         (f.etapas -> (jsonb_array_length(f.etapas) - 1) -> 'campos')
           || '["anexos"]'::jsonb)
 WHERE f.slug IN ('administrativo', 'financeiro', 'rescisao',
                  'credenciamento-tecnico', 'demonstracao')
   AND EXISTS (SELECT 1 FROM formulario_campo c
                WHERE c.formulario_id = f.id AND c.nome = 'MZ_ANEXOS')
   -- 🚨 A guarda da idempotência: não cita duas vezes.
   AND NOT (f.etapas::text LIKE '%"anexos"%');

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('127', now(),
             'o campo MZ_ANEXOS entra no ultimo passo das etapas dos 5 '
             'formularios da 126 -- campo fora de etapa nao aparece na tela '
             '(defeito pego pelo teste_etapas_dos_formularios) (02/12)')
ON CONFLICT (versao) DO NOTHING;

COMMIT;

-- ============================================================================
-- CONFERÊNCIA:
--
--   SELECT slug, etapas -> (jsonb_array_length(etapas)-1) -> 'campos'
--     FROM formulario
--    WHERE slug IN ('administrativo','financeiro','rescisao',
--                   'credenciamento-tecnico','demonstracao');
--     -- esperado: 'anexos' no FIM de cada lista, uma vez só
--
--   venv/bin/python -m pytest tests/teste_etapas_dos_formularios.py
--     -- esperado: verde. É esta trava que mede a regra.
-- ============================================================================
