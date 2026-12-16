-- ===========================================================================
-- 151 — COMPRAS DO ESTOQUE NO MOVIZAP (15/12/2026)
-- ---------------------------------------------------------------------------
-- 🔵 Dele, 15/12: *"para a coluna de comprado e botão final de vincular a
-- compra a qual item do inventário, adicionar comprovante e depois entra como
-- gasto no financeiro e entra no estoque de compras como registro e por fim
-- como saldo"*.
--
-- · A compra NASCE do card do painel Compras (PNL_1.7), na coluna "Comprado".
--   Uma compra viva por card.
-- · `item_id` é o item do inventário (migração 150). NULO = compra sem item de
--   estoque (um serviço, por exemplo): vai ao Financeiro e não tem "Receber".
-- · O comprovante é obrigatório e mora no disco (pasta sorteada, como o anexo
--   da observação); aqui ficam nome, caminho, tamanho e tipo.
-- · O gasto mora no FPSL (Financeiro): `gasto_id` quando o lançamento saiu,
--   `gasto_erro` com a frase quando não saiu. Os dois nulos = ainda não tentou.
-- · "Receber" dá a entrada no saldo do item (movimento de origem `compra`).
-- · Anula-se, não se apaga. Só tabela NOVA. Idempotente.
-- ===========================================================================
BEGIN;

CREATE TABLE IF NOT EXISTS estoque_compra (
    id                    bigserial PRIMARY KEY,
    card_id               integer REFERENCES pipeline_card(id) ON DELETE SET NULL,
    solicitacao_id        integer REFERENCES formulario_solicitacao(id) ON DELETE SET NULL,
    item_id               bigint  REFERENCES estoque_item(id),
    descricao             text    NOT NULL CHECK (length(btrim(descricao)) > 0),
    fornecedor            text    NOT NULL CHECK (length(btrim(fornecedor)) > 0),
    quantidade            integer NOT NULL CHECK (quantidade > 0),
    valor_total_centavos  bigint  NOT NULL CHECK (valor_total_centavos > 0),
    data                  date    NOT NULL,
    categoria             text    NOT NULL,
    centro_custo          text    NOT NULL,
    forma_pagamento       text,
    comprovante_nome      text    NOT NULL,
    comprovante_caminho   text    NOT NULL,
    comprovante_bytes     bigint  NOT NULL DEFAULT 0,
    comprovante_mime      text,
    gasto_id              bigint,
    gasto_erro            text,
    gasto_tentado_em      timestamptz,
    recebida_em           timestamptz,
    recebida_por          integer REFERENCES atendente(id) ON DELETE SET NULL,
    recebida_estado       text CHECK (recebida_estado IN ('novo', 'rotativo', 'reutilizavel', 'danificado')),
    anulada_em            timestamptz,
    anulada_por           integer REFERENCES atendente(id) ON DELETE SET NULL,
    anulada_motivo        text,
    criado_em             timestamptz NOT NULL DEFAULT now(),
    criado_por            integer REFERENCES atendente(id) ON DELETE SET NULL
);
-- Uma compra VIVA por card: registrar duas vezes o mesmo card seria dois gastos.
CREATE UNIQUE INDEX IF NOT EXISTS estoque_compra_card_vivo
    ON estoque_compra (card_id) WHERE card_id IS NOT NULL AND anulada_em IS NULL;
CREATE INDEX IF NOT EXISTS estoque_compra_item ON estoque_compra (item_id) WHERE item_id IS NOT NULL;

COMMENT ON TABLE estoque_compra IS
    'Compra registrada pelo card do painel Compras (15/12). Liga o card ao item do inventario, ao comprovante e ao gasto do Financeiro.';
COMMENT ON COLUMN estoque_compra.gasto_erro IS
    'A frase da recusa do Financeiro quando o gasto nao saiu. Nunca fica "ok" sem gasto_id.';

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('151', now(), 'estoque_compra: compra do card ate o gasto e o saldo (15/12)');

COMMIT;
