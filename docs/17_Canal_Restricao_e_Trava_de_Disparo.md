# 17 — A restrição de 08/12/2026, a trava de disparo e a volta do canal

## O que aconteceu

| Hora (08/12) | Fato medido |
|---|---|
| 10:50:45 → 11:09:34 | 58 mensagens "Bom dia, tudo bem?" idênticas pela rota `/responder`, numa só sessão (Claudia, confirmado por ele), para conversas **sem nenhuma mensagem havia 7 a 30+ dias**; em 12 delas o cliente nunca tinha escrito |
| 11:15:03 | `stream:error 401` com `conflict type="device_removed"`: o WhatsApp tirou o aparelho |
| 11:17 / 16:03 / 16:12 | três pedidos de QR (Claudia, Rodrigo, Claudia); dezenas de QRs gerados, **nenhum escaneamento chegou ao servidor**; o Evolution desistiu (`refused`, limite de QRs) |
| ~16:15 | o celular mostrou a **restrição de 24 h** (19 h restantes) — liberação prevista ~11:15 de 09/12 |

**Não foi a API da Meta nem volume:** o MoviZap usa Baileys (Evolution), não a
Cloud API, e o volume do dia era baixo (pico de 47 envios/hora). Zero
`rate-overlimit` no dia. Os 45 `rate-overlimit` de 30/11 vieram todos do
`groupMetadata`, no mesmo segundo, às 10:56 — 1,5 h depois do restart da
2.3.8, causa não estabelecida.

**O número já tinha histórico de disparo:** de 09/11 a 19/11 um aparelho "web"
que **não é o nosso Evolution** mandou ~456 mensagens fora do painel (133 em
13/11), avisos *"Olá X, a solicitação #N foi marcada como finalizada"* para
conversas paradas havia semanas. Parou depois de 19/11. Como achar: em
`webhook_evento`, `messages.upsert` com `de_mim` **sem** `send.message` do
mesmo `id_externo` (todo envio pela nossa API gera `send.message`; o `source`
do Evolution não separa, o nosso também é "web").

**Onde está o histórico do canal:** `canal_evento` (o que o painel viu, com
quem pediu QR) e `webhook_evento` (`connection.update`, `qrcode.updated`). O
`docker logs` do Evolution **não** mostra QR: `LOG_LEVEL=ERROR`.

## O que entrou no ar em 08/12

### 1. A trava de disparo (`movizap/trava_disparo.py`, no ar às 17:56)

Por atendente, numa janela de 10 min:

| Regra | Normal (máx. em 30 dias) | Claudia 08/12 | Barra a partir de |
|---|---|---|---|
| **Mesma mensagem** (10+ caracteres, sem pontuação/maiúsculas) para conversas distintas — sem contar resposta a quem escreveu nas últimas 24 h | 2 | 53 | 6ª conversa (o teto do próprio WhatsApp para encaminhar é 5) |
| **Retomar conversa parada** (nenhuma mensagem de nenhum lado há 7+ dias) | 8 (Aline, 03/12) | 53 | 11ª conversa |

- Pega responder, áudio, arquivo, encaminhar e o `+` (este antes de perguntar
  ao WhatsApp se o número existe). Grupo e envio automático não contam.
- Ao barrar: a atendente lê quanto falta para liberar; ele recebe um aviso no
  WhatsApp, no máximo um por hora por atendente.
- Falha ao consultar **libera** o envio (com `log.exception`).
- Números no `config`: `trava_disparo_mesmo_texto` (5), `trava_disparo_reativacao`
  (10), `trava_disparo_janela_min` (10). Mudar não pede deploy.
- 🔵 A 1ª versão ("o cliente não escreveu em 24 h") foi derrubada por ele —
  *"nem sempre ausência significa queda, pode ser demora"* — e a medição
  confirmou: 311 de 626 envios que ela chamaria de "frios" eram seguimento nosso.
- 📏 No replay de 08/12 a Claudia seria barrada às **10:58:58**, ~50 mensagens
  antes do fim.
- Travas: `tests/teste_trava_disparo_0812.py` (18 testes, replay contra o
  histórico real, só leitura). Com os 11 arquivos que enviam mensagem: 206 verdes.

⚠️ **Aderência:** a trava reduz o risco, não deixa o uso aderente. O WhatsApp
não autoriza clientes não oficiais nem envio em massa pelo app comum. O
caminho aderente é a API oficial (WhatsApp Business Platform), com modelos
aprovados — a frente de prospecção que espera o chip.

### 2. O Evolution guarda o histórico do pareamento

- `DATABASE_SAVE_DATA_HISTORIC: 'true'` no `/home/claude/movizap/docker-compose.yml`
  (backup `.bak_2026-12-08_historico`), container recriado às ~18:00.
- `MESSAGES_SET` acrescentado aos eventos do webhook do `atendimento`.
- Lido no código da 2.3.8: o Evolution **sempre** emite `messages.set` no
  `messaging-history.set`, mas só grava no banco com `HISTORIC=true` e só manda
  ao webhook se a instância assinar o evento. Antes de 08/12, nenhum dos dois:
  o que o cliente mandava com o aparelho fora ficava só no celular.

### 3. A importação do histórico (`scripts/importar_historico.py`)

- Lê do banco do Evolution as mensagens da janela (padrão: desde 08/12 11:15:03)
  que o painel ainda não tem (por `id_externo`, conjunto) e grava pelo mesmo
  caminho do webhook (`conversas._gravar_mensagem`), **sem automação** (sem
  boas-vindas, sem fora do expediente).
- Data gravada = a da mensagem; conversa resolvida dá lugar a uma nova, que
  entra na fila (decisão dele: *"ambos"* — volta para a fila e ganha o histórico).
- Sem `--gravar`, só lista. Rodar duas vezes é seguro.
- 📏 Validado em janelas conhecidas: 30/11 08:20–09:00 achou **as mesmas 10**
  mensagens da perda silenciosa daquele dia; 08/12 11:00–11:20 achou a das
  11:07 que o vigia acusou. **Nenhuma das duas foi importada** — decisão dele.
- Mídia do histórico entra como tipo, sem o arquivo.

### 4. Painel da Operação: o "Mover para" do card aberto

Os três 422 de 07 e 08/12 eram da lista do card aberto oferecendo as etapas
nossas (`Chamados`, `Serviço Realizado`) com valor nulo. Agora a etapa vai pela
rota dela (`/etapa-nossa`), como no arrasto, e `Chamados` não aparece para card
de OS. Travas: `frontend/src/mover_do_modal_0812.teste.js`; 15 arquivos de tela
do painel, 329 verdes. Build publicado às 18:02.

## Roteiro da volta (09/12, depois das ~11:15)

1. Conferir no celular que a restrição acabou.
2. **Abrir "Dispositivos conectados" e remover qualquer aparelho que não seja o
   nosso** — o que disparou de 09 a 19/11 pode voltar.
3. **Uma** pessoa pede **um** QR no painel e escaneia na hora (cada QR vale
   ~20 s). Não reiniciar o container.
4. Prova de volta: `connection.update` com `open` **e** a primeira
   `messages.upsert` de cliente depois disso.
5. `PYTHONPATH=. venv/bin/python scripts/importar_historico.py` (lista) e, conferido,
   `--gravar`.
5b. 🆕 09/12: **o histórico vem SEM os arquivos** (imagem, áudio, documento):
   a mídia só chega no `base64` do webhook ao vivo. **Desde 09/12 à noite o
   próprio `--gravar` busca os arquivos**: no fim ele chama
   `movizap/rebaixar_midia.py` para as mídias DO CLIENTE que acabou de gravar
   (`/chat/getBase64FromMediaMessage`, só leitura; guarda pelo mesmo caminho do
   webhook) e imprime `arquivos das mídias: {...recuperadas...}`. Conferir essa
   linha. 📏 Em 09/12 eram **10** mídias das 08:47–11:24 (a Claudia relatou
   "imagens não aparecem"); as 10 voltaram pelo passo manual, que fica para
   refazer: `PYTHONPATH=. venv/bin/python scripts/rebaixar_midia_0912.py
   --listar` / `--todas` (só as de hoje). Teste: `tests/teste_rebaixar_midia_0912.py`.
   ⚠️ As mídias que NÓS mandamos pelo celular (`saida`) continuam sem arquivo
   na importação -- o passo provado em 09/12 era só do cliente.
6. `scripts/canal_surdo.py --divergencia` para a régua 6.
7. Avisar a equipe das 48 respostas recusadas das 11:15 em diante (409 no log).

## Ainda aberto

- O vigia (`canal_surdo.py`) avisa pelo **mesmo** canal que vigia: das 11:20 às
  ~16:00 ele tentou 27 vezes e não conseguiu. Precisa de segunda via.

## 08/12, 19:38–20:00 — o reboot reconectou o canal, e o logout o fechou

- O reboot da VPS (kernel) reiniciou o Evolution, que **reconectou sozinho** a
  `atendimento`: ela estava gravada `connecting` desde o QR das 16:12, e o
  Evolution auto-conecta no boot toda instância `open`/`connecting`. Resultado:
  **7 QRs** (19:40–19:44), nenhum escaneado, nada enviado.
- 🔵 Dele: *"pode interromper a conexão e deixar pronto para o proximo QR code,
  como programado - evitar novos bricks é acima da meta"* → `DELETE
  /instance/logout/atendimento`: `close`, **instância preservada**, estado
  gravado `close` (um próximo restart não a toca). 2 minutos de vigia sem
  reconexão.
- O roteiro de 09/12 acima segue igual; o passo 3 (um QR, uma pessoa) usa a
  mesma instância.


## 09/12/2026 — o que entrou no ar (MoviZap)

**A trava de disparo foi refeita (decisão dele).** 🔵 *"essa regra não deve ser
sobre caracteres, devem ser sobre o tempo entre 1 envio e outro"* e *"o problema
não é o agente ter conversas, é disparar mensagens mais do 4 no mesmo instante"*.
- SAIU a regra "mesma mensagem" (por caracteres).
- ENTROU o ritmo (T1): até 4 envios em 5 s por atendente e 6 em 10 s no número;
  o excedente ESPERA e sai sozinho (teto de 12 s), sem recusa. 📏 30 dias: pico
  normal 4/5 s (sempre na mesma conversa) e 6/10 s na conta → ninguém esperaria.
- FICOU a regra das conversas paradas (7+ dias, mais de 10 em 10 min). 📏 Ela
  barraria 08/12 às **10:59:22** (11 mensagens de 58). ⚠️ O "10:58:58" deste
  documento era da regra que saiu.
- ⚠️ O ritmo sozinho não pegaria 08/12 (a Claudia mandava ~1 a cada 20 s). O
  outro disparo grande (09–19/11) saiu de OUTRO aparelho no número: só
  "Dispositivos conectados" resolve.

**O vigia ficou fático e ganhou segunda via** (`scripts/canal_surdo.py`).
🔵 *"o aviso em si é inútil se não for fático"*; só ele recebe.
- Texto da queda: desde quando, motivo (401 = sessão encerrada: aparelho
  removido ou logout), último cliente recebido, o que fazer.
- Teste de recibo automático quando uma régua de surdez acende com o canal
  `open`: manda ao número dele e espera o recibo (volta pelo caminho da
  entrada) por 120 s → "RECIBO VOLTOU" ou "SURDO confirmado".
- Segunda via: e-mail da conta Gmail do painel para ela mesma quando o WhatsApp
  não serve. Provado às 11:10 de 09/12 (canal `close`).

**O "conectado" falso:** `tests/teste_conversas.py` gravava `connection.update
open` em produção a cada rodada — eram **101** linhas desde 11/11 (não 5).
Apagadas pelo payload exato; o teste agora limpa o que grava. Prova de QR lido =
`open` COM `date_time` no payload.

**As respostas recusadas de 08/12:** 48 tentativas em 7 conversas (Erika 18,
Karla 12, Thiago 7, Claudia 7, Rodrigo 4). Aviso por sala direta a cada
atendente, depois do canal (`avisar_recusas_0912.py`). Nada a eliminar: 0
disparos, 0 mensagens de etapa pendentes, 0 eventos sem processar.

## 09/12/2026, 11:44–12:10 — a volta do canal e o defeito do `@lid` na importação

- QR às 11:44:00 (1 QR, Claudia), `open` real; recepção provada às 11:45:39.
- Histórico importado: 222 de 225 (3 descartes de propósito: aviso do WhatsApp e 2 invólucros de álbum).
- 🚨 **DEFEITO:** mensagem de histórico não traz `remoteJidAlt`; o `@lid` passou no E.164 e nasceram **24 conversas com telefone falso** (98 mensagens). Ele viu na tela: *"os números estão sem o número de telefone e nome"*.
  - Número real achado pelos RECIBOS (`messages.update` do `@lid` → nossa mensagem → conversa verdadeira): 16 de 24. 13 tiveram as mensagens movidas para a conversa aberta do número; 3 receberam o número certo.
  - 8 sem par em lugar nenhum (nem a API resolve): rotuladas "Número oculto pelo WhatsApp — aguarda o cliente escrever de novo"; o webhook ao vivo traz o par e aí se juntam (`reparar_lid_0912.py`).
  - 1 conversa mostrava `557599243794` (jid antigo, sem o 9) como nome: limpo.
  - `importar_historico.py` corrigido: `@lid` sem par não vira telefone; nome só-número não vira nome. Ao vivo: 0 casos (o webhook traz o par).
- Avisos das respostas recusadas: enviados às 11:45 por sala direta (5 atendentes). Fila e vigia: 28 verdes.

## 🆕 10/12/2026 (noite) — o aviso dizia "enviado" sem ter enviado; mídia sem arquivo

- 🚨 `conversas.iniciar_conversa` RECUSA SEM LEVANTAR (`{"ok": False, ...}`: sem WhatsApp, trava de ritmo, número inválido). `disparo_etapa.enviar_preparado` não olhava o `ok` e devolvia "enviou": **4 cards disseram "aviso enviado" sem mensagem** (OS 17189, 17190, 17192 em 03/12; 17192 em 10/12 09:17). Os dublês dos testes devolviam `{"conversa_id": 1}` — o sucesso REAL é `{"ok": True, "conversa_id": ...}` —, por isso nada ficava vermelho. Agora a recusa vira `_falha_envio`: sem WhatsApp → "telefone" (operador corrige); trava de ritmo → `trava_ritmo` (operador espera e usa "Tentar de novo"); o resto → "envio". Teste `tests/teste_envio_recusado_1012.py`. Achado ao mandar de verdade para a Velasco (o telefone da ficha dela, final 8157, não tem WhatsApp).
- A Evolution às vezes manda a mídia do cliente SEM `message.base64` (um PDF de 1,9 MB duas vezes em 10/12; 8 em 08/12) e o painel gravava a mensagem sem o arquivo, calado. Agora `conversas.processar_pendentes` anota e, DEPOIS do lote e fora da transação, chama `rebaixar_midia.buscar_agora` (`getBase64FromMediaMessage`, só leitura). As 10 foram recuperadas. Teste `tests/teste_midia_sem_base64_1012.py`; o `teste_conversas` tem dublê na borda. Conferir: mídia de entrada com `midia_id IS NULL` nos últimos 7 dias = 0.

## 🆕 11/12/2026 — o vigia do canal só avisa quando não é falta de cliente

🔵 Dele (11/12): *"erros de mensagens para grupos, acho que não precisamos -- se o vigia consegue validar e depois já retorna se for cliente, acho que ambas não precisam chegar a mim - só quando não for de cliente ... não é eliminar a ação, é ter a necessidade de me avisar, sendo que ele já sabe dizer e ver se é ok por motivos de cliente e não de surdez de fato"*.

📏 **O que foi medido no dia:** o vigia mandou 12 mensagens ao WhatsApp dele. 8 eram "saída presa em 'enviada'" de mensagem para GRUPO (as 17 saídas para grupo dos 7 dias anteriores estavam todas em `enviada`: grupo não devolve recibo de entrega neste canal). 4 eram "N min sem entrada" em que o próprio teste de recibo, na mesma mensagem, dizia "o canal ESTÁ ouvindo". 1 era a cópia em alta definição de uma foto que já estava na conversa. O canal esteve saudável o dia todo (0 erro e 0 pendente na fila).

**A regra, em `movizap/canal_vigia_regras.py` (usada por `scripts/canal_surdo.py`):**

| O que mudou | Como |
|---|---|
| Saída presa (régua 3) | não olha conversa de grupo (`SQL_PRESAS`, `conversa.grupo_jid IS NULL`) |
| Prova de que o canal ouve | antes do teste ativo, procura um recibo do APARELHO de quem recebeu (`DELIVERY_ACK`, `READ`, `PLAYED`) chegado nos últimos 15 min (`recibo_recente`). É a mesma prova do teste de 09/12, sem mandar mensagem. 🚨 `SERVER_ACK` NÃO vale como prova passiva: é a resposta do servidor ao nosso envio, e não está medido que pare numa surdez |
| Canal ouvindo | silêncio (régua 2) e saída presa (régua 3) ficam NO LOG e não vão para o WhatsApp dele (`o_que_ainda_avisa`). Sem recibo recente, o teste ativo roda como antes; recibo voltou, também não avisa (e a marca de repetição é gravada, para o teste não se repetir a cada 10 min) |
| O que avisa SEMPRE | estado do canal (régua 4), `groupsIgnore` (5), ciclo de erro no log (`r1-ciclo`, a impressão digital da surdez de 30/11), divergência Evolution × painel (6) e toda régua cega |
| Cópia em alta definição (régua 6) | `associatedChildMessage` só sai da divergência quando a ORIGINAL (`messageAssociation.parentMessageKey`) está no painel (`copias_com_original`). Cópia sem original, ou evento que o painel nem recebeu, continua avisando. 📏 20 em 30 dias (18 foto, 2 vídeo), todas com a original no painel |

🚨 **Nada deixa de ser medido nem de ser escrito no log** (`~/logs/movizap_canal_vigia.log`): muda só quando a mensagem sai para ele.
⚠️ **Mensagem de botão** (`buttonsMessage`, 10 recebidas em 90 dias, de robôs de outras empresas) não aparece no painel e conta na régua 6. Ele descartou tratar isso em 11/12.
Provas: `tests/teste_canal_vigia_regras_1112.py` (24). 🚨 Esse teste NÃO grava no banco: a suíte roda contra a produção e o vigia lê as mesmas tabelas a cada 10 min — saída "presa" ou recibo de mentira gravados por teste virariam alerta falso ou prova falsa.
