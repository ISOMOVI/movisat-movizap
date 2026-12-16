-- ===========================================================================
-- 150 — INVENTÁRIO DO ESTOQUE NO MOVIZAP (15/12/2026)
-- ---------------------------------------------------------------------------
-- 🔵 Dele, 15/12: *"o catálogo deve ser movido para esse grupo do estoque e
-- certificar que todo produto ou serviço mapeado tenha um código, cadastre os
-- itens no inventário e use o mesmo código"* · *"toda base de estoque sai
-- daqui"* · *"todos eles podem nascer com a quantidade 1 para termos validação
-- na tela"* · *"o inventário cuida de itens tangíveis, então serviços não
-- entram aqui"*.
--
-- · O ITEM do estoque É o produto do catálogo: `estoque_item.catalogo_id` é
--   único, e o código (P-001) e o nome moram em `catalogo_item`. Não há segundo
--   código nem segundo nome.
-- · Classificação em três níveis: tipo › grupo › subgrupo. O item aponta para o
--   SUBGRUPO. Desativa-se, não se apaga.
-- · Saldo por (item, estado). Os quatro estados são os dele de 09/12: novo,
--   rotativo, reutilizavel, danificado. Todo saldo muda por uma linha de
--   `estoque_item_movimento` (histórico que não se apaga).
-- · `provisorio` = o saldo de nascimento (1) ainda não foi contado.
-- · `revisar` = pontos que esperam ele (vínculo sugerido, possível repetido…).
-- · Só tabelas NOVAS; nada muda nas que existem. Idempotente.
-- ===========================================================================
BEGIN;

CREATE TABLE IF NOT EXISTS estoque_tipo (
    id        serial PRIMARY KEY,
    nome      text    NOT NULL CHECK (length(btrim(nome)) > 0),
    controle  text    NOT NULL DEFAULT 'quantidade' CHECK (controle IN ('serie', 'quantidade')),
    ordem     integer NOT NULL DEFAULT 0,
    ativo     boolean NOT NULL DEFAULT true
);
CREATE UNIQUE INDEX IF NOT EXISTS estoque_tipo_nome ON estoque_tipo (lower(btrim(nome)));

CREATE TABLE IF NOT EXISTS estoque_grupo (
    id       serial PRIMARY KEY,
    tipo_id  integer NOT NULL REFERENCES estoque_tipo(id),
    nome     text    NOT NULL CHECK (length(btrim(nome)) > 0),
    ativo    boolean NOT NULL DEFAULT true
);
CREATE UNIQUE INDEX IF NOT EXISTS estoque_grupo_nome ON estoque_grupo (tipo_id, lower(btrim(nome)));

CREATE TABLE IF NOT EXISTS estoque_subgrupo (
    id        serial PRIMARY KEY,
    grupo_id  integer NOT NULL REFERENCES estoque_grupo(id),
    nome      text    NOT NULL CHECK (length(btrim(nome)) > 0),
    ativo     boolean NOT NULL DEFAULT true
);
CREATE UNIQUE INDEX IF NOT EXISTS estoque_subgrupo_nome ON estoque_subgrupo (grupo_id, lower(btrim(nome)));

CREATE TABLE IF NOT EXISTS estoque_item (
    id                     bigserial PRIMARY KEY,
    catalogo_id            bigint  NOT NULL UNIQUE REFERENCES catalogo_item(id),
    subgrupo_id            integer NOT NULL REFERENCES estoque_subgrupo(id),
    controle               text    NOT NULL CHECK (controle IN ('serie', 'quantidade')),
    minimo                 integer NOT NULL DEFAULT 0 CHECK (minimo >= 0),
    harmonit_modelo_id     bigint,
    harmonit_operadora_id  bigint,
    harmonit_produtos      bigint[] NOT NULL DEFAULT '{}',
    ref_total              integer,
    ref_fora               integer,
    ref_em                 timestamptz,
    revisar                text[]  NOT NULL DEFAULT '{}',
    provisorio             boolean NOT NULL DEFAULT true,
    criado_em              timestamptz NOT NULL DEFAULT now(),
    criado_por             integer REFERENCES atendente(id) ON DELETE SET NULL,
    atualizado_em          timestamptz,
    atualizado_por         integer REFERENCES atendente(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS estoque_item_subgrupo ON estoque_item (subgrupo_id);
CREATE INDEX IF NOT EXISTS estoque_item_modelo ON estoque_item (harmonit_modelo_id) WHERE harmonit_modelo_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS estoque_contagem (
    id          bigserial PRIMARY KEY,
    estado      text NOT NULL CHECK (estado IN ('novo', 'rotativo', 'reutilizavel', 'danificado')),
    motivo      text NOT NULL CHECK (length(btrim(motivo)) > 0),
    criado_em   timestamptz NOT NULL DEFAULT now(),
    criado_por  integer REFERENCES atendente(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS estoque_item_saldo (
    item_id     bigint  NOT NULL REFERENCES estoque_item(id) ON DELETE CASCADE,
    estado      text    NOT NULL CHECK (estado IN ('novo', 'rotativo', 'reutilizavel', 'danificado')),
    quantidade  integer NOT NULL CHECK (quantidade >= 0),
    PRIMARY KEY (item_id, estado)
);

CREATE TABLE IF NOT EXISTS estoque_item_movimento (
    id            bigserial PRIMARY KEY,
    item_id       bigint  NOT NULL REFERENCES estoque_item(id) ON DELETE CASCADE,
    estado        text    NOT NULL CHECK (estado IN ('novo', 'rotativo', 'reutilizavel', 'danificado')),
    delta         integer NOT NULL,
    saldo_depois  integer NOT NULL CHECK (saldo_depois >= 0),
    origem        text    NOT NULL CHECK (origem IN ('nascimento', 'contagem', 'compra')),
    contagem_id   bigint  REFERENCES estoque_contagem(id),
    motivo        text,
    criado_em     timestamptz NOT NULL DEFAULT now(),
    criado_por    integer REFERENCES atendente(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS estoque_item_movimento_item ON estoque_item_movimento (item_id, id DESC);

COMMENT ON TABLE estoque_item IS
    'Item tangivel do estoque (15/12). E o produto do catalogo: codigo e nome moram em catalogo_item.';
COMMENT ON COLUMN estoque_item.provisorio IS
    'true = o saldo de nascimento (1) ainda nao foi contado.';
COMMENT ON COLUMN estoque_item.revisar IS
    'Pontos que esperam decisao dele: vinculo sugerido, possivel repetido, subgrupo a definir...';

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('150', now(), 'estoque: inventario no MoviZap, item = produto do catalogo (15/12)');

COMMIT;
