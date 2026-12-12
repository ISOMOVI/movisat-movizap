-- 149 — o orçamento diz de qual OS é cada linha, e guarda o que gravou na OS (11/12/2026)
--
-- 🔵 Dele (11/12): *"proponha regra que altere o orçamento, no ato de salvá-lo
-- já dispara alteração do valor para a OS"* e, aprovada, *"siga com as duas
-- propostas"*. A referência do pagamento é o pedido do técnico + o orçamento;
-- a OS é cópia, e até aqui a cópia era digitada à mão no Harmonit.
--
-- · `orcamento_item.ordens_os`: as OS a que a LINHA pertence. NULL = a regra
--   decide (orçamento de uma OS só: tudo nela; serviço com quantidade igual ao
--   número de OS: uma parte para cada). O orçamento guardava um TOTAL para
--   várias OS, e sem isto não há como gravar quanto é de cada uma.
-- · `orcamento.os_gravacao` / `os_gravada_em`: o resultado da ÚLTIMA gravação
--   na OS (por OS: gravou, já estava igual, ou não atualizou e por quê). É o
--   que a tela mostra como "OS não atualizada".
-- · `config.orcamento_escreve_os`: o interruptor. Nasce DESLIGADO ('0'); quem
--   liga é o owner, na aba da numeração (CFG_13.1), depois de validar com uma OS.

BEGIN;

ALTER TABLE orcamento_item ADD COLUMN IF NOT EXISTS ordens_os bigint[];
ALTER TABLE orcamento ADD COLUMN IF NOT EXISTS os_gravacao jsonb;
ALTER TABLE orcamento ADD COLUMN IF NOT EXISTS os_gravada_em timestamptz;

INSERT INTO config (chave, valor) VALUES ('orcamento_escreve_os', '0')
ON CONFLICT (chave) DO NOTHING;

INSERT INTO schema_migracao (versao, aplicada_em, descricao)
VALUES ('149', now(), 'orçamento por OS: orcamento_item.ordens_os, orcamento.os_gravacao e o interruptor orcamento_escreve_os (11/12)');

COMMIT;
