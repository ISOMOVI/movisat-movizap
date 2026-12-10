-- ===========================================================================
-- 134 — A AGENDA DO GOOGLE DE CADA PESSOA, SINCRONIZADA AO LOGAR (09/12/2026)
-- ---------------------------------------------------------------------------
-- 🔵 Dele: *"no início já trazer a agenda do google agenda que deve ser
-- sincronizada ao logar"*.
--
-- 📏 ATÉ AQUI: o login pelo Google pedia só `openid email profile` e não
-- guardava token; a única autorização de agenda vinha de "Conectar minha
-- caixa" (`email_conta`, 1 pessoa), e a rota `/api/agenda/hoje` lia a
-- PRIMEIRA caixa ativa — todo atendente via a agenda de quem conectou.
--
-- 🚨 TABELA PRÓPRIA, NÃO `email_conta`: linha em `email_conta` faz o Gmail
-- LER a caixa daquela pessoa. Guardar o token da agenda lá ligaria leitura de
-- e-mail de todo mundo que entrasse pelo Google.
--
-- `agenda_evento` é o CACHE do que a sincronização trouxe (hoje + 7 dias): o
-- Início lê daqui, rápido, e o Google só é chamado no login e a cada 15 min.
-- ===========================================================================
BEGIN;

CREATE TABLE IF NOT EXISTS agenda_conta (
    atendente_id     integer PRIMARY KEY REFERENCES atendente(id) ON DELETE CASCADE,
    email            text,
    refresh_token    text        NOT NULL,
    escopos          text,
    conectada_em     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS agenda_evento (
    atendente_id  integer     NOT NULL REFERENCES atendente(id) ON DELETE CASCADE,
    evento_id     text        NOT NULL,
    titulo        text        NOT NULL,
    inicio        timestamptz,
    dia           date,
    dia_inteiro   boolean     NOT NULL DEFAULT false,
    fim           timestamptz,
    local         text,
    link          text,
    lido_em       timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (atendente_id, evento_id)
);

-- O ESTADO da sincronização (quando e o último erro), de quem usa token
-- próprio OU o da caixa: o erro precisa ficar visível nos dois casos.
CREATE TABLE IF NOT EXISTS agenda_sincronia (
    atendente_id     integer PRIMARY KEY REFERENCES atendente(id) ON DELETE CASCADE,
    sincronizada_em  timestamptz,
    ultimo_erro      text,
    ultimo_erro_em   timestamptz
);

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('134', now(), 'agenda do Google por pessoa, sincronizada ao logar (09/12)');

COMMIT;
