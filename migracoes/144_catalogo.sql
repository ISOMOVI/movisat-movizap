-- ===========================================================================
-- 144 — CATÁLOGO DE PRODUTOS E SERVIÇOS, FASE 1 (10/12/2026)
-- ---------------------------------------------------------------------------
-- 🔵 Dele, 10/12: *"uma base de produtos e serviços para relacionar aos
-- contratos como vínculo de inventário ... como a do Harmonit, só que aqui no
-- MoviZap, pois em breve o Harmonit não existirá mais"*. Mockup 4 aprovado no
-- mesmo dia (proposta 3 de `Desktop\propostas_financeiro_catalogo_101226.md`).
--
-- · FASE 1 = o catálogo, a tela (CAD_3.5) e a semente. Ligar a linha do
--   contrato ao item (o inventário) é a FASE 2; exceção de preço por cliente
--   ou termo também.
-- · `codigo` é gerado pelo MoviZap (P-001, S-001, A-001: a letra é o tipo) e
--   NÃO muda: por isso o `tipo` também não muda depois de criado.
-- · `cobranca` NULA = ainda não definida (a semente do Harmonit não diz se o
--   serviço é mensal ou único, e o MoviZap não adivinha).
-- · `preco_centavos` NULO = sem preço. `valor_patrimonial_centavos` é o valor
--   do aparelho (o do FPSL, `painel_modelos_produto`), que NÃO é preço de venda.
-- · Desativa-se, não se apaga (a fase 2 vai apontar para cá).
-- · Idempotente: pode rodar de novo sem efeito.
-- ===========================================================================
BEGIN;

CREATE TABLE IF NOT EXISTS catalogo_item (
    id                          bigserial PRIMARY KEY,
    codigo                      text    NOT NULL UNIQUE,
    nome                        text    NOT NULL CHECK (length(btrim(nome)) > 0),
    tipo                        text    NOT NULL
                                CHECK (tipo IN ('produto', 'servico', 'adicional')),
    cobranca                    text
                                CHECK (cobranca IN ('mensal', 'unica', 'por_unidade')),
    unidade                     text    NOT NULL DEFAULT 'un',
    preco_centavos              bigint  CHECK (preco_centavos >= 0),
    valor_patrimonial_centavos  bigint  CHECK (valor_patrimonial_centavos >= 0),
    harmonit_id                 bigint,
    harmonit_tipo               text    CHECK (harmonit_tipo IN ('produto', 'servico')),
    origem                      text    NOT NULL DEFAULT 'manual',
    ativo                       boolean NOT NULL DEFAULT true,
    criado_em                   timestamptz NOT NULL DEFAULT now(),
    criado_por                  integer REFERENCES atendente(id) ON DELETE SET NULL,
    atualizado_em               timestamptz,
    atualizado_por              integer REFERENCES atendente(id) ON DELETE SET NULL
);

-- O mesmo nome duas vezes no mesmo tipo seria o mesmo item cobrado de dois
-- jeitos. Entre tipos pode (o "BLOQUEIO" produto e o adicional mensal).
CREATE UNIQUE INDEX IF NOT EXISTS catalogo_item_tipo_nome
    ON catalogo_item (tipo, lower(btrim(nome)));
CREATE INDEX IF NOT EXISTS catalogo_item_harmonit
    ON catalogo_item (harmonit_tipo, harmonit_id) WHERE harmonit_id IS NOT NULL;

COMMENT ON TABLE catalogo_item IS
    'Catalogo de produtos e servicos do MoviZap (10/12, fase 1). Substitui o do '
    'Harmonit. Codigo e tipo nao mudam; desativa-se, nao se apaga.';
COMMENT ON COLUMN catalogo_item.cobranca IS
    'mensal | unica | por_unidade (com `unidade`, ex. km). NULO = ainda nao definida.';
COMMENT ON COLUMN catalogo_item.valor_patrimonial_centavos IS
    'Valor do aparelho (FPSL painel_modelos_produto). Nao e preco de venda.';

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('144', now(), 'catalogo_item: catalogo de produtos e servicos, fase 1 (10/12)');

COMMIT;
