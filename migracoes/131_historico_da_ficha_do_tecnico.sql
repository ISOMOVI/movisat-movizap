-- ============================================================================
-- MoviZap — migração 131: o histórico do campo da ficha do técnico
--
-- 🔵 Dele, 04/12: *"esse historico de dados do campo não deve ser perdido, deve
-- ficar internalizado na VPS, em breve puxaremos ele para outro a fazer"*.
--
-- 🚨 HOJE O VALOR ANTERIOR MORRE. `tecnico_ficha` é um UPSERT (`salvar`) e
-- `tecnico_preco` tem chave `(contato_id, servico_id)` -- os dois sobrescrevem
-- e não guardam nada. 📏 Medido em 04/12: 290 fichas e 99 linhas de preço, zero
-- histórico. Quando o botão "Enviar para ficha" começar a escrever o que o
-- técnico respondeu, o que estava lá antes desapareceria sem rastro.
-- ============================================================================

BEGIN;

CREATE TABLE IF NOT EXISTS tecnico_ficha_historico (
    id             bigserial   PRIMARY KEY,
    contato_id     bigint      NOT NULL,
    campo          varchar(64) NOT NULL,
    de             text,
    para           text        NOT NULL,
    origem         varchar(16) NOT NULL
                   CHECK (origem IN ('formulario', 'manual')),
    solicitacao_id bigint,
    quem           bigint,
    em             timestamptz NOT NULL DEFAULT now()
);

COMMENT ON TABLE tecnico_ficha_historico IS
  'Uma linha por campo que mudou na ficha do tecnico. Decisao dele (04/12): o '
  'valor anterior nao se perde e fica na VPS para ser puxado depois. Ver '
  'migracao 131.';

-- 🚨 UMA TABELA SÓ PARA TEXTO E PREÇO. Preço entra como `campo = 'preco:<id>'`
-- e `para` em centavos como texto. Duas tabelas seriam duas réguas para o mesmo
-- fato, e ele disse que o histórico será PUXADO DEPOIS para outra coisa: uma
-- linha por mudança é o formato que serve a qualquer leitor.
COMMENT ON COLUMN tecnico_ficha_historico.campo IS
  'A coluna de tecnico_ficha (cnpj, pagamento_dados, km_valor_centavos...) ou '
  '"preco:<servico_id>" quando o que mudou foi preco de servico.';

-- 🚨 `de` PODE SER NULO E ISSO É UM FATO, não falta de dado: primeira vez que o
-- campo é preenchido não tem valor anterior. Guardar string vazia no lugar
-- misturaria "não havia" com "havia e era vazio".
COMMENT ON COLUMN tecnico_ficha_historico.de IS
  'O valor anterior. NULO = nao havia valor antes (primeira vez), que e '
  'diferente de string vazia.';

COMMENT ON COLUMN tecnico_ficha_historico.origem IS
  'formulario = veio do botao "Enviar para ficha" de uma solicitacao de '
  'credenciamento; manual = alguem digitou na ficha.';

-- ⚠️ SEM CHAVE ESTRANGEIRA, de propósito, e por três motivos diferentes:
--   · `contato_id` -- apagar um contato não pode apagar o registro de que a
--     ficha dele mudou; é o molde do `pipeline_passagem`, que guarda o TÍTULO
--     de então em vez de apontar para a etapa;
--   · `solicitacao_id` -- a solicitação é de outro módulo e pode ser depurada;
--   · `quem` -- atendente desligado continua tendo assinado o que assinou.
CREATE INDEX IF NOT EXISTS idx_tecnico_hist_contato
    ON tecnico_ficha_historico (contato_id, em DESC);

-- ⚠️ ÍNDICE PELO CAMPO TAMBÉM: 🔵 *"em breve puxaremos ele para outro a
-- fazer"* -- quem vier puxar vai querer "como este campo andou", não só "o que
-- mudou nesta ficha".
CREATE INDEX IF NOT EXISTS idx_tecnico_hist_campo
    ON tecnico_ficha_historico (campo, em DESC);

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('131', now(), 'tecnico_ficha_historico: uma linha por campo que mudou na ficha do tecnico, com o valor de antes -- o historico nao se perde e fica na VPS (04/12)');

COMMIT;

-- ----------------------------------------------------------------------------
-- CONFERÊNCIA (só leitura, depois de aplicar):
--
--   SELECT count(*) FROM tecnico_ficha_historico;   -- esperado: 0
--
--   \d tecnico_ficha_historico
--     -- esperado: `de` aceita nulo, `para` nao, CHECK em origem
--
-- 🚨 ESTA MIGRAÇÃO SÓ CRIA A TABELA. Quem grava é o botão (`aplicar_da_solicitacao`),
-- e a gravação é NA MESMA TRANSAÇÃO do UPDATE da ficha: histórico escrito
-- depois pode faltar se o processo cair no meio, e aí o valor antigo some sem
-- registro -- exatamente o que ele pediu para não acontecer.
-- ----------------------------------------------------------------------------
