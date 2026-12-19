-- ============================================================================
-- 164 — CHECKLIST POR TIPO DE CARD DO FINANCEIRO (18/12)
-- ============================================================================
-- Pedido dele (lista de 17/12, item 30 e): *checklist por TIPO de card do
-- Financeiro (`Checklist de processos.docx`, 4 tipos), editável nas
-- Configurações, aba de checklists*.
--
-- O docx (Downloads\Checklist de processos.docx), copiado item a item:
--   1. Rescisão imediata / Aviso prévio
--   2. Ressarcimento – Manutenção (origem: escolha; motivo: texto)
--   3. Aditivo contratual / Contrato novo
--   4. Transferência de titularidade
--
-- 🚨 O TIPO DO CARD SAI DO TEXTO ("Tipo por título", no docx): palavras que,
-- achadas no título/tipo da OS do card ou das OS do mesmo termo, dizem o tipo.
-- Ordem de teste = `ordem` (o mais específico primeiro). As palavras são
-- EDITÁVEIS na aba Checklist de Cards, e o card aberto deixa escolher o tipo à
-- mão (`checklist_fin_card`), que vale sobre a dedução.
-- ⚠️ As palavras iniciais são leitura minha dos dados de 18/12 (tipos de OS:
-- Retirada, Instalação rastreador, Upgrade, Substituição/..., problema 7524 do
-- ressarcimento). Ele ajusta na tela.
--
-- ⚠️ É SEPARADO do `checklist_modelo` da Operação (que é por SITUAÇÃO do ERP e
-- vive na OS): aqui a chave é o TIPO do card e a marca é do CARD do Financeiro.
-- ============================================================================

BEGIN;

CREATE TABLE IF NOT EXISTS checklist_fin_tipo (
    chave         text PRIMARY KEY,
    titulo        text NOT NULL CHECK (btrim(titulo) <> ''),
    palavras      text[] NOT NULL DEFAULT '{}',
    problemas     integer[] NOT NULL DEFAULT '{}',
    nota          text,
    ordem         integer NOT NULL DEFAULT 0,
    ativo         boolean NOT NULL DEFAULT true,
    atualizado_em timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS checklist_fin_item (
    id         serial PRIMARY KEY,
    tipo_chave text NOT NULL REFERENCES checklist_fin_tipo(chave),
    texto      text NOT NULL CHECK (btrim(texto) <> ''),
    forma      text NOT NULL DEFAULT 'marcar'
               CHECK (forma IN ('marcar', 'escolha', 'texto')),
    opcoes     jsonb NOT NULL DEFAULT '[]'::jsonb,
    ordem      integer NOT NULL DEFAULT 0,
    ativo      boolean NOT NULL DEFAULT true,
    criado_em  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_checklist_fin_item_tipo
    ON checklist_fin_item (tipo_chave, ordem, id);

-- O tipo escolhido À MÃO no card aberto (vale sobre a dedução).
CREATE TABLE IF NOT EXISTS checklist_fin_card (
    card_id    integer PRIMARY KEY REFERENCES pipeline_card(id) ON DELETE CASCADE,
    tipo_chave text REFERENCES checklist_fin_tipo(chave),
    por        integer,
    em         timestamptz NOT NULL DEFAULT now()
);

-- A marca de cada item, POR CARD.
CREATE TABLE IF NOT EXISTS checklist_fin_marca (
    card_id integer NOT NULL REFERENCES pipeline_card(id) ON DELETE CASCADE,
    item_id integer NOT NULL REFERENCES checklist_fin_item(id),
    feito   boolean NOT NULL DEFAULT false,
    valor   text,
    por     integer,
    em      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (card_id, item_id)
);

INSERT INTO checklist_fin_tipo (chave, titulo, palavras, problemas, nota, ordem)
VALUES
  ('ressarcimento', 'Ressarcimento – Manutenção',
   ARRAY['RESSARC'], ARRAY[7524], NULL, 1),
  ('transferencia', 'Transferência de titularidade',
   ARRAY['TRANSFER', 'TITULAR'], '{}', NULL, 2),
  ('rescisao', 'Rescisão imediata / Aviso prévio',
   ARRAY['RESCIS', 'AVISO PREVIO', 'CANCELAMENT', 'RETIRADA'], '{}',
   'No aviso prévio, colocar a data do prazo.', 3),
  ('aditivo', 'Aditivo contratual / Contrato novo',
   ARRAY['ADITIVO', 'CONTRATO NOVO', 'ADESAO', 'INSTALACAO', 'UPGRADE'], '{}',
   'Cliente novo: criar mensalidades.', 4)
ON CONFLICT (chave) DO NOTHING;

INSERT INTO checklist_fin_item (tipo_chave, texto, forma, opcoes, ordem)
SELECT t.tipo, t.texto, t.forma, t.opcoes::jsonb, t.ordem
  FROM (VALUES
    ('rescisao', 'Finalizar OS de cobrança', 'marcar', '[]', 1),
    ('rescisao', 'Emitir e enviar NF e boleto', 'marcar', '[]', 2),
    ('rescisao', 'Cancelar mensalidades (respeitar aviso prévio)', 'marcar', '[]', 3),
    ('rescisao', 'Validar execução no Datascope', 'marcar', '[]', 4),
    ('ressarcimento', 'Origem do ressarcimento', 'escolha',
     '["Manutenção – equipamento não recuperado", "Retirada – equipamento não devolvido ou extraviado", "Outros"]', 1),
    ('ressarcimento', 'Motivo / descrição do ressarcimento', 'texto', '[]', 2),
    ('ressarcimento', 'Finalizar OS de cobrança', 'marcar', '[]', 3),
    ('ressarcimento', 'Emitir e enviar NF e boleto', 'marcar', '[]', 4),
    ('aditivo', 'Finalizar OS de cobrança', 'marcar', '[]', 1),
    ('aditivo', 'Emitir e enviar NF e boleto', 'marcar', '[]', 2),
    ('aditivo', 'Incluir e ativar mensalidades, vincular ao contrato principal', 'marcar', '[]', 3),
    ('aditivo', 'Validar execução no Datascope', 'marcar', '[]', 4),
    ('transferencia', 'Finalizar OS de cobrança', 'marcar', '[]', 1),
    ('transferencia', 'Emitir e enviar NF e boleto', 'marcar', '[]', 2),
    ('transferencia', 'Incluir e ativar mensalidades, vincular ao novo contrato', 'marcar', '[]', 3),
    ('transferencia', 'Cancelar contrato/mensalidades do antigo titular', 'marcar', '[]', 4),
    ('transferencia', 'Validar execução no Datascope', 'marcar', '[]', 5)
  ) AS t(tipo, texto, forma, opcoes, ordem)
 WHERE NOT EXISTS (SELECT 1 FROM checklist_fin_item i
                    WHERE i.tipo_chave = t.tipo AND i.texto = t.texto);

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('164', now(),
             'checklist por tipo de card do Financeiro: 4 tipos do docx, '
             'itens editaveis, tipo escolhido a mao e marca por card (18/12)')
ON CONFLICT (versao) DO NOTHING;

COMMIT;

-- ============================================================================
-- CONFERÊNCIA, depois de aplicar:
--   SELECT t.ordem, t.chave, t.titulo, count(i.*) FROM checklist_fin_tipo t
--     LEFT JOIN checklist_fin_item i ON i.tipo_chave = t.chave
--    GROUP BY 1, 2, 3 ORDER BY 1;
--   -- esperado: ressarcimento 4 · transferencia 5 · rescisao 4 · aditivo 4
-- ============================================================================
