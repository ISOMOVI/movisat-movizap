-- ===========================================================================
-- 132 — ENTRADA E SAÍDA DE CADA ATENDENTE, POR DIA (08/12/2026)
-- ---------------------------------------------------------------------------
-- 🔵 Pedido dele para a ficha interna do FPSL (`CAD_2.4`): *"la ficarão
-- controle de logs ocultos por botões com caixa de dialogo de hora de login e
-- logout por dia e se possivel dados de MicroSIP e IP e nome maquina"*.
--
-- 📏 ATÉ AQUI NADA GUARDAVA ISSO: `atendente.logou_em` é só o ÚLTIMO login, e
-- `painel_visto_em` só o último sinal da aba. O histórico começa nesta
-- migração — dias anteriores não existem e a tela não os inventa.
--
-- 🚨 UMA LINHA POR PESSOA E POR DIA (America/Sao_Paulo), não um evento por
-- batimento: a aba aberta fala a cada 55 s, e 11 pessoas × 10 h dariam ~7 mil
-- linhas por dia para responder duas perguntas — a que horas entrou e até que
-- horas ficou.
--
-- ⚠️ "SAÍDA" É O ÚLTIMO SINAL DO PAINEL, não um clique em "sair": o MoviZap não
-- tem logout explícito, e a aba fechada só se percebe pelo silêncio. Por isso
-- a coluna se chama `ultimo_visto`, e a tela a chama de "Última atividade".
--
-- `ip_ultimo` vem só do login por senha (é onde a rota tem o `request`); o
-- login pelo Google não passa o IP.
-- ===========================================================================
BEGIN;

CREATE TABLE IF NOT EXISTS atendente_dia (
    atendente_id   integer     NOT NULL REFERENCES atendente(id) ON DELETE CASCADE,
    dia            date        NOT NULL,
    primeiro_login timestamptz,
    ultimo_login   timestamptz,
    logins         integer     NOT NULL DEFAULT 0,
    primeiro_visto timestamptz,
    ultimo_visto   timestamptz,
    ip_ultimo      text,
    PRIMARY KEY (atendente_id, dia)
);

CREATE INDEX IF NOT EXISTS atendente_dia_dia_idx ON atendente_dia (dia);

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('132', now(), 'atendente_dia: entrada e ultima atividade de cada atendente por dia, para a ficha interna do FPSL (08/12)');

COMMIT;
