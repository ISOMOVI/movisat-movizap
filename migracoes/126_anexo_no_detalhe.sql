-- ===========================================================================
-- 126 — O campo de ANEXOS em todo formulário que pede Detalhe e não tinha
--       como anexar nada (02/12)
-- ===========================================================================
-- 🔵 Ele, 02/12: *"nos formularios, tbm veja se no campo de OBS ja tem os
-- botões paa anexos - devemos ter liberdade ali tbm, conforme as regras de
-- anexo dos demais -- os administrativos tbm"*, e depois: *"proponha em todos
-- os campos de Detalhe, escreva sobre, etc que os forms tem - mesmos limites
-- do Movizap interno"*.
--
-- 📏 MEDIDO ANTES: dos 16 formulários ativos, **8 não têm NENHUM** campo de
-- arquivo. Cinco deles têm campo de Detalhe/observação e é onde ele apontou:
--
--   administrativo ......... "Detalhe o máximo a ocorrência/solicitação"
--   financeiro ............. "Detalhe sua solicitação"
--   rescisao ............... "Detalhe o motivo"
--   credenciamento-tecnico . "Caso tenha alguma consideração ou observação"
--   demonstracao ........... "Detalhe sua operação, dificuldade ou problemas"
--
-- ⚠️ Os outros três sem arquivo — `contato`, `ces` e `nps` — **ficam fora**: são
-- pesquisa e contato curto, não têm campo de Detalhe, e ele falou do campo de
-- OBS. Entrar ali seria alargar o pedido.
--
-- 🚨 **POR QUE MIGRAÇÃO E NÃO "DADO".** 📏 Medido em 27/11 e ainda de pé: não
-- existe rota, tela nem script que acrescente campo a um formulário. O
-- `gravar_definicao()` monta os campos a partir do bruto do loader do Bitrix e
-- é idempotente pelo `bitrix_id`. Para formulário que VEM do Bitrix, *"é dado"*
-- significaria **SQL sem rastro** — um `INSERT` solto que ninguém acha depois.
-- É a mesma frase da migração 123, e o P2 (campos nossos sem migração)
-- continua sendo o conserto de verdade.
--
-- ⚠️ **O CAMPO NASCE OPCIONAL.** Obrigatório travaria quem só quer escrever, e
-- ele pediu *"liberdade"*, não exigência.
--
-- ⚠️ E NASCE `multiplo`: anexar um arquivo só já é o caso raro — o Suporte, o
-- Aditivo e a Ficha cadastral são múltiplos desde que nasceram.
-- ===========================================================================

BEGIN;

-- ---------------------------------------------------------------------------
-- 1. O CAMPO, nos cinco
-- ---------------------------------------------------------------------------
-- 🚨 `nome` com prefixo `MZ_`, e isto é deliberado: os nomes do Bitrix são
-- `DEAL_UF_CRM_...` / `COMPANY_...`, e um campo NOSSO com cara de campo deles
-- seria confundido com o bruto do loader na próxima carga. 📏 O `COMPRAS` já
-- usa nome próprio (`ANEXO`), então o padrão não é novo — o prefixo só o torna
-- reconhecível.
--
-- ⚠️ `ordem`: `max(ordem) + 1` do próprio formulário, para o anexo ficar
-- **depois** do campo de Detalhe, que é onde ele o descreveu. Número fixo o
-- poria no meio de um e no fim de outro.
--
-- ⚠️ IDEMPOTENTE pelo par (formulário, nome): rodar duas vezes não duplica.
INSERT INTO formulario_campo
       (formulario_id, nome, nosso_nome, rotulo, tipo, obrigatorio, multiplo,
        visivel, ordem, opcoes, ajuda, validacao)
     SELECT f.id, 'MZ_ANEXOS', 'anexos', 'Anexos', 'file', false, true,
            true,
            (SELECT max(c2.ordem) + 1 FROM formulario_campo c2
              WHERE c2.formulario_id = f.id),
            -- ⚠️ `opcoes` e NOT NULL e o default da casa e lista vazia: campo
            -- `file` nao tem opcao, e `NULL` aqui quebra a insercao.
            '[]'::jsonb,
            'Se ajudar a explicar, anexe aqui (foto, PDF, planilha, compactado).',
            NULL
       FROM formulario f
      WHERE f.slug IN ('administrativo', 'financeiro', 'rescisao',
                       'credenciamento-tecnico', 'demonstracao')
        AND NOT EXISTS (SELECT 1 FROM formulario_campo c
                         WHERE c.formulario_id = f.id AND c.nome = 'MZ_ANEXOS');

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('126', now(),
             'campo MZ_ANEXOS (file, multiplo, opcional) nos 5 formularios que '
             'pedem Detalhe e nao tinham como anexar: administrativo, '
             'financeiro, rescisao, credenciamento-tecnico, demonstracao (02/12)')
ON CONFLICT (versao) DO NOTHING;

COMMIT;

-- ============================================================================
-- CONFERÊNCIA, depois de aplicar — e a que importa é POR FORMULÁRIO:
--
--   SELECT f.slug, count(*) FILTER (WHERE c.tipo='file') arquivos
--     FROM formulario f LEFT JOIN formulario_campo c ON c.formulario_id=f.id
--    WHERE f.ativo GROUP BY 1 ORDER BY 2, 1;
--     -- esperado: contato, ces e nps seguem em 0; os outros 13, em 1 ou mais
--     -- 🚨 O total geral não acusaria campo posto no formulário errado.
--
--   SELECT f.slug, c.ordem, c.rotulo FROM formulario_campo c
--     JOIN formulario f ON f.id=c.formulario_id
--    WHERE c.nome='MZ_ANEXOS' ORDER BY f.slug;
--     -- esperado: 5 linhas, cada uma com a ordem MAIOR que a do Detalhe
--
--   SELECT count(*) FROM formulario_campo WHERE nome='MZ_ANEXOS' AND obrigatorio;
--     -- esperado: 0 -- o campo nasce opcional
-- ============================================================================
