# 07 — Canais (CFG_1.1)

**Implementada em 2026-08-05.** Primeira tela do MoviZap com conteúdo real
depois da `CFG_9.1`. É onde o WhatsApp é pareado e onde se vê o que está
conectado.

---

## 1. 🚨 Duas fontes, e não são a mesma coisa

```
banco       o que a Movisat DECIDIU que existe   (canal cadastrado)
Evolution   o que está acontecendo AGORA         (conectado, caiu, sem QR)
```

O banco é a verdade sobre **configuração**. O Evolution é a verdade sobre
**estado**.

**Guardar estado no banco e confiar nele é como se descobre, três dias
depois, que parou de chegar mensagem.** Por isso `GET /api/canais` consulta o
Evolution a cada chamada — o banco nunca é a fonte do estado atual.

O que o banco guarda é a **mudança**: `canal_evento`. E ele grava só quando o
estado muda. Gravar a cada leitura encheria a tabela de linhas iguais e
afogaria a única pergunta que ela existe para responder: **quando** mudou.

## 2. O vigia — e por que ele precisou existir

Na primeira versão, `canal_evento` só era escrito quando **alguém abria a
tela**. A auditoria pegou o problema no mesmo dia:

> Se ninguém abrisse a CFG_1.1 por três dias e o canal caísse no primeiro, a
> queda seria registrada no terceiro — no instante em que alguém olhou, não
> no instante em que aconteceu.

**Tabela de histórico que só avança quando observada não é histórico: é uma
foto tirada na hora errada.** E o pior tipo de erro, porque a resposta *parece*
certa.

`movizap/vigia.py` é um laço no processo do painel, a cada 60 s.

| Decisão | Por quê |
|---|---|
| Evolution fora do ar **não** grava `desconectado` | seria registrar uma queda que nunca houve, na tabela que existe para datar quedas |
| avisa só depois de 5 rondas sem resposta | rede piscando não é incidente |
| exceção na ronda **não** mata o laço | vigia que morre em silêncio é pior que vigia nenhum |
| roda no processo, não por cron | com 1 worker basta e não precisa de agendador |

⚠️ **Com mais de um worker isto quebra:** cada um vigiaria por conta própria e
a mesma mudança entraria em duplicidade. Aí o vigia sai para um processo só.

## 3. 🚨 `_uma_ronda` é síncrona, e isso não é detalhe

Na primeira versão era `async def`, e `rodar()` chamava
`await asyncio.to_thread(_uma_ronda)`.

`to_thread` roda função **comum** numa thread. Recebendo uma corrotina, ele a
executou na thread, ela devolveu o objeto-corrotina, e ninguém o aguardou.

**O vigia subiu, escreveu "ativo" no log, e não rodou uma ronda sequer.** O
único sinal foi um `RuntimeWarning` que não aparece em produção.

Apareceu porque tentei **provar** que funcionava, não porque reli o código.
`tests/teste_vigia.py::TestARondaEhSincrona` reprova se voltar a ser `async`.

## 4. O QR

Expira em **~60 s** no Baileys.

- a tela conta o tempo e **pede outro sozinha** — pedir F5 no meio do
  pareamento é o detalhe que faz a pessoa desistir;
- enquanto o QR está na tela, o estado é consultado **a cada 3 s**: só o
  Evolution sabe quando o celular leu;
- ao ver `conectado`, a tela chama `/confirmar`.

## 5. 🚨 As settings entram no pareamento, não no arranque

```python
groupsIgnore    = True    # grupo é Fase 3, e a IA nunca responde em grupo
syncFullHistory = False   # o histórico que importa vem da ficha, não do balão
readMessages    = False   # quem marca lido é o atendente
```

Aplicadas **antes** de a instância conectar, elas não pegam — e o silêncio faz
parecer que pegaram. Por isso vão em `confirmar_pareamento`, depois de o
Evolution responder `open`.

## 6. Estado desconhecido cai para `desconectado`

`canal_evento.estado` tem `CHECK` no banco. Se uma versão futura do Evolution
inventar um estado e gravarmos cru, o `INSERT` quebra **longe da causa**.

`canais.traduzir()` mapeia o vocabulário deles para o nosso, e há teste
garantindo que **todo** valor traduzido passa no CHECK — inclusive os que não
existem.

⚠️ **`indisponivel` é da tela, não do banco.** Quando o Evolution não
responde, a tela mostra "Evolution fora do ar" — dizer "desconectado" seria
mentira e mandaria o atendente esperar um QR que nunca vem.

## 7. Rotas

| Rota | Faz |
|---|---|
| `GET /api/canais` | canais do banco + estado ao vivo + marcos |
| `GET /api/canais/{id}/eventos` | o histórico |
| `POST /api/canais/{id}/conectar` | pede um QR novo |
| `POST /api/canais/{id}/confirmar` | aplica as settings depois de conectar |
| `POST /api/canais/{id}/desconectar` | desfaz o pareamento |

Todas exigem a tela **`CFG_1.1`** (permissão `admin`). Pedir QR muda estado
real no WhatsApp: não pode ser rota aberta.

## 8. Segredo

`EVOLUTION_API_KEY` vive só no `.env` (modo 600). Há teste garantindo que ela
não aparece em **nenhuma** resposta da API, e que `settings.dsn_seguro()` não
carrega a senha do banco.

⚠️ `settings.avisos()` é separado de `faltando()`: chave ausente **loga aviso
e deixa o painel subir**. Derrubar o painel inteiro porque uma tela não vai
funcionar seria trocar um problema por um maior.

## 9. O que esta tela NÃO faz

- **não envia mensagem** — Fase 1 é receber. Quando o envio entrar, entra no
  `evolution.py`, com ritmo e teto;
- **não cadastra canal** — canal nasce por migração. Canal criado pela tela
  seria canal sem código, e o registro de telas perderia sentido;
- **não trata o canal `informativos`** — Fase 2.

## 10. Lição que ficou dos testes

A primeira versão de `teste_vigia.py` rodou contra o canal **de produção** com
o Evolution simulado, e deixou no histórico duas transições para `conectado`
que nunca aconteceram — na tabela cujo único propósito é não mentir sobre
isso.

**Teste que escreve em tabela de produção precisa da própria linha e precisa
levar embora o que criou.** Por isso `_uma_ronda` ganhou `apenas_canal_id`:
sem ele a ronda varre todos os canais ativos, e um teste que finge
"conectado" contamina o real.

---

## Decisões

### O estado vem do Evolution, o histórico fica no banco (05/08)
```
Objetivo:     saber o que está acontecendo agora E quando mudou
Hoje:         = o objetivo. GET consulta ao vivo; canal_evento grava mudança
Por quê:      estado guardado no banco envelhece sem avisar, e é assim que se
              descobre tarde demais que parou de chegar mensagem
Reavaliar se: o Evolution passar a mandar webhook de mudança de conexão --
              aí o vigia vira ouvinte em vez de perguntador
```

### Vigia dentro do processo do painel (05/08)
```
Objetivo:     histórico avançar mesmo sem ninguém olhando a tela
Hoje:         = o objetivo. Laço a cada 60 s, no processo do uvicorn
Por quê:      antes só a tela escrevia; a queda ficava datada na hora em que
              alguém abriu a CFG_1.1, não na hora em que houve
Reavaliar se: o serviço rodar com mais de um worker -- aí cada um vigia por
              conta e a mesma mudança entra duas vezes
```

### Canal nasce por migração, não pela tela (05/08)
```
Objetivo:     todo canal existir de propósito, com histórico desde o começo
Hoje:         = o objetivo. A 003 cadastra o `atendimento` e grava o estado
              inicial explícito
Por quê:      sem a linha inicial o histórico começaria na primeira consulta
              da tela, e "desde quando está assim?" responderia a hora errada
Reavaliar se: houver mais de um canal por semana entrando -- hoje são dois no
              total, e um deles é Fase 2
```

---

## O que a PRIMEIRA MENSAGEM REAL ensinou (2026-08-07)

O chip do Atendimento foi pareado em 07/08. Em poucas horas: 13 conversas, 69
mensagens. Duas coisas apareceram no payload que **não estão na documentação
do Evolution 2.3.7** — contra a qual todos os parsers foram escritos.

> É exatamente para isto que o `webhook_evento` guarda o corpo cru antes de
> interpretar: descobrir a divergência com **uma** mensagem, não com catorze
> telas construídas em cima da suposição.

### 🚨 O Evolution manda a PRÓPRIA API KEY dentro do corpo

Os 72 primeiros payloads guardaram, no campo `apikey`, a chave que comanda o
canal. Ela iria para o banco, para os backups e para qualquer exportação, para
sempre.

**Correção:** `webhook._sem_segredo` troca por marcador **antes** do INSERT.
O campo continua existindo, com `[removido pelo MoviZap -- credencial nao se
guarda]`: campo ausente e campo omitido de propósito são coisas diferentes na
hora de conferir formato, e conferir formato é a razão da tabela existir.

As 72 linhas antigas foram limpas com `scripts/limpar_apikey_webhook.py`
(`jsonb_set`, nenhum evento apagado, conferido relendo).

> "Gravar cru" não pode significar guardar credencial.

**Rotação:** não foi feita, e no meu julgamento não é necessária — a chave
ficou no nosso banco, no nosso servidor, mesma fronteira de confiança do
`.env`. Decisão do usuário se quiser rotacionar.

### 🚨 `addressingMode: "lid"` — o `remoteJid` pode não ser telefone

Não existe na doc do 2.3.7. Nesse modo o WhatsApp identifica a pessoa por um
id interno (`...@lid`), e **o telefone vai no `remoteJidAlt`**.

```json
"key": {
  "id": "3EB00D6F60EDEC1EE754C3",
  "remoteJid": "5511982049709@s.whatsapp.net",
  "remoteJidAlt": "5511982049709@s.whatsapp.net",
  "addressingMode": "lid"
}
```

Nos 7 primeiros casos o `remoteJid` ainda veio como `@s.whatsapp.net`. Tratado
mesmo assim em `webhook._jid_do_cliente`: se o principal terminar em `@lid` e
houver alternativo, usa o alternativo.

⚠️ Sem isso, um dia a conversa se ligaria ao **contato errado, em silêncio** —
o normalizador receberia um número interno e o trataria como telefone.

### O que bateu com a documentação

`data.key.id`, `data.key.fromMe`, `data.messageTimestamp`, `data.messageType`,
`data.message.conversation`. Os parsers acertaram no resto.

### 🚨 A identificação é o achado de projeto

**12 das 13 primeiras conversas não foram identificadas.** Quem escreve quase
nunca está no cadastro do Harmonit.

Isso **não é defeito** — é como a operação realmente é, e muda o desenho:

- "não identificado" é caso **normal e frequente**, não exceção;
- a tela distingue dois motivos, que pedem ações diferentes: *"não está no
  cadastro"* (pode não ser cliente, ou o telefone estar velho lá) × *"o número
  responde por N cadastros"* (central de empresa — e aí **ninguém** é
  escolhido, porque chutar produz ficha errada, que é pior que ficha nenhuma);
- ⚠️ **quando a IA entrar, ela vai precisar PERGUNTAR quem é** na maioria das
  conversas, em vez de assumir que já sabe.


## 17/12/2026 — o que a Evolution manda × o que recebemos, `.jfif`, GIF e o alerta falso do vigia

**1. Verificação do webhook (pedido dele: *"verifique se existem coisas que api whatsapp nos envia que estamos
sem receber ao invés de receber e descartar"*).** Resultado: em ordem.

- A instância `atendimento` assina 8 eventos (`MESSAGES_UPSERT`, `MESSAGES_UPDATE`, `MESSAGES_DELETE`,
  `MESSAGES_EDITED`, `MESSAGES_SET`, `SEND_MESSAGE`, `CONNECTION_UPDATE`, `QRCODE_UPDATED`) e os 8 chegaram em
  30 dias, com zero pendente e zero ignorado (edited 181, delete 42, set 14 no pareamento de 09/12).
- A Evolution 2.3.8 sabe emitir 30. Os 22 não assinados não têm código que os espere. Os que tocam a operação,
  caso ele queira: `CALL`, `GROUP_PARTICIPANTS_UPDATE`, `GROUPS_UPSERT`, `GROUPS_UPDATE`, `CONTACTS_UPSERT`,
  `CONTACTS_UPDATE`, `PRESENCE_UPDATE`. Assinar é decisão dele.
- Entrega: a Evolution retenta até 10 vezes. Em 30 dias, 2 falhas (502 em 10/12 15:36 e 11/12 16:20, reinício do
  painel); os dois eventos entraram 5 e 6 s depois.
- **Corrigido:** `scripts/configurar_webhook_evolution.py` listava 6 eventos (de 17/09) e tiraria `EDITED` e
  `SET` se fosse rodado; agora lista os 8. `scripts/rotacionar_webhook.py` passou a mandar rodar o
  `reapontar_webhook_preservando.py --executar` (no cabeçalho e na instrução impressa).
- A instância `informativos` assina 6 e está `close` por decisão dele.

**2. Imagem `.jfif` não chegava.** A Evolution 2.3.8 ignora o `mimetype` do `sendMedia` e deriva o tipo pela
extensão do `fileName` (`lookup(fileName)` no `prepareMediaMessage`, lido no bundle). Extensão que ela não
conhece vira `mimetype: false` e a mensagem fica "enviada" para sempre. Medido em 30 dias, imagem para pessoa:
`.png` 117 de 117 com recibo, `.jpg`/`.jpeg` 2 de 2, `.jfif` 0 de 3, `.gif` 0 de 2.
**Corrigido:** `evolution.nome_para_evolution` (JPEG, PNG e WebP saem com a extensão do tipo real; o nome
guardado no painel não muda; documento, áudio, vídeo e GIF não são tocados). `tests/teste_nome_para_evolution.py`
(14). **Falta ele usar:** enviar um `.jfif` pelo painel para o número de teste; depois do conserto nenhum foi
enviado ainda.

**3. GIF.** Medido no aparelho dele: a Evolution 2.3.8 devolve `gifPlayback: False` mesmo pedindo `True` e não tem
rota de encaminhar. O MP4 de um GIF que o WhatsApp gerou (veio do cliente), reenviado como vídeo, chega como
GIF; MP4 convertido por nós com ffmpeg chega como vídeo comum, mesmo com o bloco `loop` copiado do arquivo do
WhatsApp. O que diferencia os dois arquivos não foi achado. A conversão de `.gif` em figurinha animada entrou
e saiu no mesmo dia, por decisão dele: *"não precisa converter Gif para figurinha, Gif é Gif, Figurinha é
figurinha"*. **Estado:** `.gif` anexado pelo atendente segue saindo como imagem sem recibo, sem aviso na tela.
GIF que o cliente manda chega como `videoMessage` com `gifPlayback: true` e o painel o guarda como vídeo.

**4. Alerta falso do vigia (`scripts/canal_surdo.py`, régua 6).** Em 17/12 16:14 ele avisou "1 mensagem que o
Evolution recebeu e o painel não mostra, de Danielle". As 11 mensagens dela em 3 horas tinham entrado em 1 a 2 s.
Causa: a mensagem das 15:09:01 caiu no limite exato da janela de 65 min; o lado da Evolution compara em segundos
inteiros e o do painel com frações. **Não corrigido** (não foi pedido).

**5. Backups na VPS (verificação pedida por ele).** Disco em 43% (56 GB livres de 96). O que se poderia apagar soma
menos de 1 GB. Dele: *"pode deixar, mas anote que fizemos a verificação"*. Nada apagado.
