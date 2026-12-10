# 18 — Auditoria dos containers (08/12/2026)

🔵 Dele, 08/12: *"aproveite para auditar os conteinerer e encontrar sujeiras ou
posiveis travas de reuso ou quebras de orientação ou uso"* e, aprovando as
propostas, *"de 1 a 10 que propos - Ok"* e *"pode seguir com a correção do teste
proposto"*.

Feita logo depois do reboot da VPS (19:38, kernel 6.8.0-155), só leitura, com
todo segredo mascarado. Os scripts não ficam na VPS.

## O que foi achado e o que se fez

| # | achado (medido) | feito |
|---|---|---|
| 1 | **Healthcheck do Postgres** `pg_isready -U chatwoot` sem `-d`: o Postgres procura o banco `chatwoot`, que não existe → `FATAL` **a cada 10 s** desde 01/07; **1,43 milhão de linhas, 214 MB** de log | `-d postgres` no compose; 0 `FATAL` depois. Log antigo em `/root/movisat_postgres_log_ate_2026-12-08.json.gz` (25 MB) |
| 2 | **Nenhum container tinha teto de log** (sem `daemon.json`) | `logging: json-file, max-size 20m, max-file 3` nos 4 composes (6 containers). Escolhido no compose e **não** no `daemon.json` porque este pede reiniciar o Docker inteiro |
| 3 | **Nina, prosp e prospia em `evolution-api:latest`** (hoje 2.3.7, de maio): um `compose pull` trocaria a versão calado. A do atendimento já era fixa (2.3.8) | fixados no digest **que já rodavam** (`sha256:9666…7252`) — zero mudança de versão |
| 4 | **A Nina está conectada** (`nina-movisat`, `open`, 372 mensagens em 30 dias, última 08/12 16:50) e manda os eventos para uma função externa no Supabase | **nada** — pergunta para ele (ele disse *"a Nina não existirá nesse escopo"*, falando da importação) |
| 5 | **Redis `db0` com 123 chaves do Sidekiq do Chatwoot** (`stat:*`, `cron_job:*`, `alfred:ROUND_ROBIN_AGENTS`); os Evolutions usam 1–4 | `FLUSHDB` no 0; snapshot antes em `/root/redis_dump_antes_flush_db0_2026-12-08.rdb` e a lista de chaves em `/root/redis_db0_chaves_antes_2026-12-08.txt` |
| 6 | Nomes herdados do Chatwoot: superusuário `chatwoot`, `POSTGRES_DB=chatwoot_production` (o banco não existe) | **mantidos** — renomear superusuário mexe nas 4 URIs; o defeito real era o item 1 |
| 7 | Imagens `movisat_evolution:pre_correcao0_3011` e `:patched_correcao0_3011` (1,87 GB cada, **74 MB reais** — camadas compartilhadas): pontos de volta do conserto de 30/11 | **mantidas** até **7 dias de canal estável** depois da volta de 09/12 |
| 8 | `prosp` e `prospia` fechadas desde 05/10 e 15/10, ~310 MB de RAM | **mantidas** — esperam o chip |
| 9 | `SERVER_URL` do Evolution do atendimento é `http://212.85.17.184:8081`, porta que só escuta em 127.0.0.1 | **sem efeito medido**: o MoviZap não lê `mediaUrl`, e 0 eventos em 30 dias trazem esse endereço. Mudar exigiria recriar o Evolution — não vale |
| 10 | `ufw` com 4 regras mortas (`80 DENY` e `443 DENY`, v4 e v6, depois das liberações; a política padrão já é `deny`) · 4 kernels velhos no `/boot` | regras apagadas (cópia em `/root/ufw_antes_2026-12-08.txt`); `apt autoremove` (`/boot` 28% → 15%) |

Ficam como estão, e estão certos: todas as portas dos containers só em
`127.0.0.1`; cada Evolution com banco Postgres, `db` do Redis e prefixo próprios;
nenhum segredo repetido entre containers; nenhum volume ou rede órfã. A porta
**9000** aberta a todos é o servidor do Suntech (`pm2-claude.service`) — é por
ela que os rastreadores entregam.

## Antes de recriar qualquer Evolution

O Evolution 2.3.x, no boot, chama `connectToWhatsapp()` para toda instância cujo
`"Instance"."connectionStatus"` seja `open` ou `connecting`, e pula as `close`
(`dist/main.js`, `setInstance`). Em 08/12 o reboot reconectou a `atendimento`
(gravada `connecting`) durante a restrição de 24 h e gerou 7 QRs. **Antes de
reboot, `docker restart` ou `compose up` que toque um Evolution: ler o estado
gravado e fazer `DELETE /instance/logout/<nome>` no canal que não pode conectar.**
Ver `docs/17`, seção de 08/12 à noite.

Volta de cada item: os composes antigos estão em
`docker-compose.yml.bak_2026-12-08_auditoria` em cada pasta.

## 08/12, 20:10 — descarte das Evolutions da prospecção

🔵 Dele: *"não temos mais previsões de usar os chips aqui só o atendimento
mesmo e o informativos até a segunda ordem permanece off"* e *"siga as
propostas que montou"*. Sobre a Nina: *"está logada em outro painel tranquilo,
nao deve mexer mesmo"* — **ela fica**.

- **Guardado antes**, em `/root/descarte_prosp_2026-12-08/`: `pg_dump` dos dois
  bancos (37 tabelas cada), as duas pastas de compose (com o `.env`), os dois
  sites do nginx, o certificado do `prospeccaoia`, snapshot do Redis e os
  volumes (vazios — o estado vivia no Postgres).
- **Apagado:** containers e volumes `movisat_evolution_prosp`/`_prospia`
  (instâncias `prospect` e `prospecta-ai`, ambas `close`, últimas mensagens
  05/10 e 15/10); bancos `evolution_prosp_db`/`evolution_prospia_db` e os
  papéis; Redis `db3` e `db4`; o site `prospeccaoia.movisat.com.br` e o
  certificado.
- **Mantido:** `prospeccao.movisat.com.br` com **só** `/webhook/meta` → app
  `prospeccao` (8009, 0 requisições em 30 dias; decisão separada dele); a raiz
  devolve 404. Prova: o webhook respondeu 403 do próprio app ("handshake
  recusado", sem token) e o `nginx -t` passou.
- `/home/claude/Evolutions_URL_e_Chave.md` atualizado (cópia do anterior na
  mesma pasta de descarte).

Ficam 2 Evolutions: a principal (`atendimento` + `informativos` desligada) e a
Nina.

## 09/12/2026 — `prospeccao` apagado e logrotate no lugar certo

- 🔵 *"pode apagar, é lixo"*: unit `prospeccao.service` parada e desabilitada,
  site do nginx e certificado (`certbot delete`) removidos, fora do
  `backup_projetos.sh` e do autocommit, porta 8009 livre. Arquivo em
  `~/backups/prospeccao_2026-12-09.tar.gz` (sem `.env` nem venv); configs em
  `/root/descarte_prospeccao_2026-12-09/`. `prospectar.service` (ImagoHub) intacto.
- Logrotate: o `-f` e o horário 23:58 saíram do unit DO PACOTE (o `apt upgrade`
  os desfaria) para drop-ins em `/etc/systemd/system/logrotate.{service,timer}.d/`;
  pacote reinstalado (`dpkg -V` limpo); `AccuracySec=1s`; `claude-logs` com
  `daily` e `rotate 60`. Os 116 `.N` de antes do `dateext` foram para
  `~/backups/logs_pre_dateext_2026-12-09.tar.gz`.
