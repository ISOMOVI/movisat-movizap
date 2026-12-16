-- ===========================================================================
-- 153 — FORMULÁRIO DE SUBSTITUIÇÃO: LIGA OS PARES "SAI → ENTRA" (15/12/2026)
-- ---------------------------------------------------------------------------
-- 🔵 Dele, 15/12: *"mockup aprovado, pode subir"*.
--
-- · Só DUAS LINHAS de `formulario_campo` do `substituicao-veiculos` mudam, e só
--   a coluna `validacao`: o campo dos veículos passa a ser o par e a quantidade
--   passa a ser contada pelo servidor (marcas liberadas pela migração 152).
-- · O valor gravado continua a lista de textos de sempre; cada linha no formato
--   `Sai: ABC1D23 · FIAT/STRADA → Entra: XYZ9Z99 · VW/SAVEIRO`.
-- · A carga (`scripts/carregar_formularios.py`, `VALIDACOES["SUBSTITUICAO"]`)
--   leva as mesmas duas marcas -- ela é a fonte, e reescreve os campos.
--
-- 🚨 É O ÚLTIMO PASSO DA PUBLICAÇÃO, E A ORDEM IMPORTA: o servidor só cobra o
-- formato quando esta marca existe. Aplicar ANTES de a página pública nova
-- estar no ar faria o servidor novo recusar o texto livre que a página antiga
-- manda. Ordem: build da página pública (troca de pasta) -> reinício do
-- MoviZap -> esta migração. Não precisa de reinício depois: a definição é lida
-- do banco a cada pedido.
-- · Idempotente: só toca a linha que ainda está sem validação.
-- ===========================================================================
BEGIN;

UPDATE formulario_campo c
   SET validacao = 'par_sai_entra'
  FROM formulario f
 WHERE f.id = c.formulario_id
   AND f.slug = 'substituicao-veiculos'
   AND c.nosso_nome = 'substituicao-de-veiculos'
   AND c.validacao IS NULL;

UPDATE formulario_campo c
   SET validacao = 'conta_pares'
  FROM formulario f
 WHERE f.id = c.formulario_id
   AND f.slug = 'substituicao-veiculos'
   AND c.nosso_nome = 'quantidade-de-veiculos-que-serao-substit'
   AND c.validacao IS NULL;

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('153', now(), 'formulario de substituicao: liga os pares Sai -> Entra e a quantidade contada (15/12)');

COMMIT;
