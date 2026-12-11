-- ===========================================================================
-- 143 — "CONCLUIR" NO "PRECISA DE VOCÊ" DOS AGENDAMENTOS (10/12/2026)
-- ---------------------------------------------------------------------------
-- 🔵 Dele, 10/12: *"cada card deve ter um botão de concluir tbm, que dará esse
-- mini card como concluso, é só uma anotação mesmo"*.
--
-- · `concluido_em` / `concluido_por`: a ANOTAÇÃO. Não muda `estado`, não vai
--   ao Harmonit e não fala com o cliente -- só tira o compromisso da faixa
--   "Precisa de você".
-- · É DO COMPROMISSO, NÃO DA PESSOA (diferente do "Visto", migração 121): a
--   faixa é trabalho da equipe, e o que uma pessoa resolveu não pode continuar
--   pedindo ação às outras.
--
-- 🚨 COLUNA NOVA EM TABELA LIDA NO AR: aplicar e reiniciar o serviço no MESMO
-- minuto (09/12: "cached plan", 8 erros 500 em 22 s).
-- ===========================================================================
BEGIN;

ALTER TABLE agendamento ADD COLUMN IF NOT EXISTS concluido_em  timestamptz;
ALTER TABLE agendamento ADD COLUMN IF NOT EXISTS concluido_por integer
    REFERENCES atendente(id) ON DELETE SET NULL;

COMMENT ON COLUMN agendamento.concluido_em IS
    'Anotacao "Concluir" do Precisa de voce (10/12). Nao e estado: nao vai ao '
    'Harmonit nem ao cliente. Do compromisso, nao da pessoa.';

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('143', now(), 'agendamento: anotacao Concluir do Precisa de voce (10/12)');

COMMIT;
