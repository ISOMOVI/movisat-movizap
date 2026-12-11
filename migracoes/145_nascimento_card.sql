-- ============================================================================
-- MoviZap — migração 145: o card NASCE na etapa certa, e o nascimento fica
--                         registrado (uma vez por OS)
--
-- 🔵 DELE, 10/12 (D21): *"os cards já nasçam nas etapas devidas e se tiver
--   disparos automáticos, 5 seg depois do card nascer, já dispara também -
--   isso deve ser em código e não em rotina"*.
--
-- 1. `etapa_inicial`: o MAPA tipo de OS (problema do Harmonit) -> etapa do
--    Painel OP. O FPSL pergunta por ele antes de criar a OS. Editável em
--    Configurações › Disparos Operação. Tipo fora do mapa nasce em 16487, como
--    sempre nasceu.
--    📏 O PADRÃO FOI MEDIDO, não escolhido: a 1ª saída de 16487 nas passagens
--    reais (os_passagem × os_historico do FPSL, 10/12): aditivo -> 251 (1 de
--    1), manutenção -> 251 (2 de 3), substituição retirada e instalação -> 890
--    (1 de 1 cada). Contrato novo segue o aditivo (mesma operação: instalar
--    equipamento novo). Rescisão ficou dividida (890 em 2 de 4) e tem o aviso
--    prévio (15797): fica em 16487. Transferência: as 5 abertas estão em
--    16487. Upgrade, ressarcimento e venda: sem medida, ficam em 16487.
--
-- 2. `os_passagem.nascimento`: o NASCIMENTO É UMA PASSAGEM sem etapa de
--    origem, e é nela que mora a decisão do aviso automático -- a mesma
--    garantia da migração 111 (uma decisão por passagem). O índice único
--    parcial faz o "uma vez por OS": o FPSL avisando duas vezes a mesma OS não
--    vira dois avisos ao cliente.
--    ⚠️ `de_situacao` NULA já existia ("o ERP tinha NULL", 16 linhas): por
--    isso o nascimento é uma COLUNA, e não "de_situacao IS NULL".
--
-- 🚨 Reiniciar o `movizap` NO MESMO MINUTO (coluna nova -> "cached plan").
-- ============================================================================

BEGIN;

ALTER TABLE os_passagem
    ADD COLUMN IF NOT EXISTS nascimento boolean NOT NULL DEFAULT false;

CREATE UNIQUE INDEX IF NOT EXISTS uq_os_passagem_um_nascimento
    ON os_passagem (numero_os) WHERE nascimento;

COMMENT ON COLUMN os_passagem.nascimento IS
  'A passagem é o NASCIMENTO do card (a OS foi criada pelo FPSL já nesta etapa) -- migração 145. Uma por OS (índice único parcial). A decisão do aviso automático mora nela, como na 111.';

CREATE TABLE IF NOT EXISTS etapa_inicial (
    problema_id    integer PRIMARY KEY,
    tipo           text NOT NULL,
    situacao_id    integer NOT NULL,
    atualizado_em  timestamptz NOT NULL DEFAULT now(),
    atualizado_por integer REFERENCES atendente(id) ON DELETE SET NULL
);

COMMENT ON TABLE etapa_inicial IS
  'Em que etapa do Painel OP nasce a OS de cada tipo (problema do Harmonit). O FPSL lê pela ponte antes de criar. Tipo fora daqui nasce em 16487. Migração 145, D21 dele (10/12).';

INSERT INTO etapa_inicial (problema_id, tipo, situacao_id) VALUES
    (7457, 'Contrato novo',               251),
    (7372, 'Aditivo',                     251),
    -- 10/12: a 251 exige o termo e a Manutenção não tem -> fica em 16487
    -- (como hoje) até alguém mudar no mapa (Configurações › Disparos Operação).
    (7384, 'Manutenção',                  16487),
    (7471, 'Substituição — retirada',     890),
    (7472, 'Substituição — instalação',   890),
    (7502, 'Rescisão',                    16487),
    (7474, 'Transferência de titularidade', 16487),
    (7484, 'Upgrade',                     16487),
    (7524, 'Ressarcimento',               16487),
    (7549, 'Venda (entrega de material)', 16487)
ON CONFLICT (problema_id) DO NOTHING;

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('145', now(), 'o card nasce na etapa do mapa (etapa_inicial) e o nascimento vira passagem, uma por OS');

COMMIT;
