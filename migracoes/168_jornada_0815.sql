-- ============================================================================
-- 168 — jornada nova de todos e o horário na mensagem de fora do expediente (18/12)
-- ============================================================================
-- Pedido dele, 18/12: *"ajustar os novos horários de todos -- Entrada 08h15,
-- Saída 18h00; às sextas-feiras: Entrada 08h15, Saída 17h30"* e *"está
-- individual a jornada também, ajustar lá e na mensagem de fora do expediente"*.
--
-- ANTES (medido em 18/12, 17:40): as 10 pessoas ativas (Aline, Claudia, Erika,
-- Fabio, Iago, Karla Financeiro, Ludmila, Relison, Rodrigo, Thiago) com a MESMA
-- jornada: segunda a sexta (dia_semana 1 a 5; 0 = domingo), 08:00-18:00, uma
-- faixa por dia. Cópia das linhas de antes em `atendente_jornada_bak_168`.
--
-- ⚠️ A régua da jornada só age na BORDA (`presenca.aplicar_jornada`): mudar o
-- horário depois das 17:30 de sexta não desconecta ninguém.
-- ⚠️ A mensagem CONTINUA como está (ligada/desligada): só o texto muda.
-- ============================================================================

BEGIN;

CREATE TABLE IF NOT EXISTS atendente_jornada_bak_168 AS
SELECT *, now() AS copiado_em FROM atendente_jornada;

UPDATE atendente_jornada
   SET inicio = '08:15',
       fim    = CASE WHEN dia_semana = 5 THEN time '17:30' ELSE time '18:00' END
 WHERE dia_semana BETWEEN 1 AND 5;

UPDATE config
   SET valor = replace(valor, '🕒 08:00 as 18:00;',
                       '🕒 Segunda a Quinta: 08h15 às 18h00;' || chr(10) || '🕒 Sexta: 08h15 às 17h30;')
 WHERE chave = 'fora_expediente_texto'
   AND valor LIKE '%🕒 08:00 as 18:00;%';

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
     VALUES ('168', now(),
             'Jornada de todos: seg-qui 08:15-18:00, sex 08:15-17:30; horario na mensagem de fora do expediente (18/12)')
ON CONFLICT (versao) DO NOTHING;

COMMIT;

-- CONFERÊNCIA:
--   SELECT dia_semana, inicio, fim, count(*) FROM atendente_jornada GROUP BY 1,2,3 ORDER BY 1;
--   SELECT valor FROM config WHERE chave = 'fora_expediente_texto';
