-- 146 — Pagamento técnicos (10/12/2026, mockup aprovado: "mockup perfeito").
--
-- · A COLUNA "Pagamento técnicos" no Financeiro (`PNL_1.4`), a primeira
--   (`ordem` 0). O id dela vai para `config.pagamento_tecnicos_etapa_id`: é por
--   ele que o código a reconhece (o quadro agrupa os pedidos por técnico ali, e
--   `formularios.destino_padrao` manda SÓ o `pagamento-tecnicos` para ela --
--   os outros formulários do Financeiro seguem nascendo em "Nova solicitação").
-- · `pagamento_pedido`: o estado de cada pedido (aprovado, devolvido,
--   descartado, substituído, pago), com motivo; `pagamento_pedido_log`: tudo o
--   que mudou, nunca apagado (resposta 6 dele: substituir deixa o anterior no
--   log). Sem linha = "aberto".
-- · NÃO mexe nos cards: os pedidos abertos vão para a coluna pelo script
--   `scripts/pagamento_tecnicos_levar_1012.py` (simulação por padrão).
BEGIN;

INSERT INTO pipeline_etapa (aba_id, titulo, ordem, ativo, final)
SELECT a.id, 'Pagamento técnicos', 0, true, false
  FROM painel_aba a
 WHERE a.codigo_tela = 'PNL_1.4'
   AND NOT EXISTS (SELECT 1 FROM pipeline_etapa e
                    WHERE e.aba_id = a.id AND e.titulo = 'Pagamento técnicos');

INSERT INTO config (chave, valor, descricao, atualizado_em)
SELECT 'pagamento_tecnicos_etapa_id', e.id::text,
       'A coluna "Pagamento técnicos" do Financeiro (migração 146): o quadro agrupa os pedidos do formulário por técnico nela.',
       now()
  FROM pipeline_etapa e JOIN painel_aba a ON a.id = e.aba_id
 WHERE a.codigo_tela = 'PNL_1.4' AND e.titulo = 'Pagamento técnicos'
ON CONFLICT (chave) DO UPDATE SET valor = EXCLUDED.valor, atualizado_em = now();

UPDATE formulario
   SET etapa_destino_id = (SELECT valor::int FROM config WHERE chave = 'pagamento_tecnicos_etapa_id')
 WHERE slug = 'pagamento-tecnicos';

CREATE TABLE IF NOT EXISTS pagamento_pedido (
    solicitacao_id  integer PRIMARY KEY REFERENCES formulario_solicitacao(id) ON DELETE CASCADE,
    estado          text NOT NULL CHECK (estado IN ('aberto', 'aprovado', 'descartado', 'devolvido', 'substituido', 'pago')),
    motivo          text,
    substituido_por integer REFERENCES formulario_solicitacao(id) ON DELETE SET NULL,
    atualizado_por  integer REFERENCES atendente(id) ON DELETE SET NULL,
    atualizado_em   timestamptz NOT NULL DEFAULT now()
);
COMMENT ON TABLE pagamento_pedido IS
  'O estado de cada pedido do formulário pagamento-tecnicos na coluna Pagamento técnicos (migração 146). Sem linha = aberto. Nada aqui paga nem escreve no ERP.';

CREATE TABLE IF NOT EXISTS pagamento_pedido_log (
    id              serial PRIMARY KEY,
    solicitacao_id  integer NOT NULL REFERENCES formulario_solicitacao(id) ON DELETE CASCADE,
    estado          text NOT NULL,
    motivo          text,
    substituido_por integer,
    por             integer REFERENCES atendente(id) ON DELETE SET NULL,
    em              timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_pagamento_pedido_log_sol ON pagamento_pedido_log (solicitacao_id, em);

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('146', now(), 'Pagamento técnicos: a coluna do Financeiro, o estado e o log dos pedidos');

COMMIT;
