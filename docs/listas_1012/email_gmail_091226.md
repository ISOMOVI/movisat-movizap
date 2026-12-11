# E-mail do MoviZap: aderência ao Gmail e várias contas Google por abas

Levantamento de 09/12/2026, só leitura. Nada foi implementado.

Pedido dele: *"e-mail faltando recursos, deve ser 100% aderente ao Gmail e permitir por abas logar mais contas de google também, que ficarão fixas e não precisarão de recall, pois ficarão penduradas pelo usuário - essa info também deve ir à ficha interna de contas logadas"*.

---

## 1. Situação medida

| item | medido |
|---|---|
| Contas conectadas (`email_conta`) | **1**: `iago@movisat.com.br` (atendente 121), ativa, lida pela última vez em 09/12 às 14:40 |
| Mensagens guardadas | 1.137, a última recebida em 09/12 às 11:12 |
| Como a caixa é lida | cron a cada 2 min (`scripts/ler_caixa.py 40`), e a lixeira a cada 15 min. **É polling, não push** |
| Escopos pedidos | `gmail.modify`, `gmail.send` e `calendar.readonly` (`google_auth.ESCOPO_CAIXA`) |
| Fluxo OAuth da caixa | `access_type=offline` + `prompt=consent`. O refresh token vem e é guardado (`google_auth.conectar_caixa`). Sem refresh token, a conexão é recusada com o motivo |
| Quem pode conectar | **só `@movisat.com.br`**: o código recusa outro domínio |
| Várias caixas por pessoa | **o banco já permite**: a chave única é (atendente, endereço) desde a migração 030. Enviar já escolhe a caixa (`conta_id`), e não "a primeira" |
| Caminho sem consentimento | **existe e está no disco**: conta de serviço com delegação no domínio (`.google_sa.json`, permissão 600). Uma conta sem refresh token próprio lê e envia por delegação (`gmail._token_delegado`) |
| Refresh token guardado | **em texto puro** na coluna `email_conta.refresh_token` (formato do Google, sem cifra) |
| Token recusado pelo Google | a conta vira `ativa = false` e a tela pede "Autorize de novo" |
| Modo do app OAuth (Teste ou Produção, Interno ou Externo) | **não está escrito em lugar nenhum** (docs, `.env`, código). Precisa ser lido no Google Cloud Console |

**Leitura do último item.** A expiração de 7 dias vale para app *Externo em modo Teste*. Como o login é restrito ao domínio Workspace, o mais provável é que o app seja **Interno**, e nesse caso o token não expira por tempo. Mas isso é dedução, não medida. Se o app for Externo em Teste, o "sem recall" é impossível até publicar, e publicar com `gmail.modify` exige a verificação de escopo restrito do Google (avaliação de segurança paga). É a primeira coisa a conferir.

---

## 2. Aderência ao Gmail

Legenda: **sim** = existe e funciona · **parcial** · **não**. Esforço: P (até meio dia), M (1–2 dias), G (3 dias ou mais). Todos os faltantes são permitidos pela Gmail API, salvo o que está dito na coluna.

| recurso do Gmail | MoviZap hoje | API permite | esforço |
|---|---|---|---|
| Listar por marcador | sim (`/api/email/mensagens?marcador=`) | — | — |
| Categorias (Principal, Social, Promoções, Atualizações) | não | sim (`CATEGORY_*` são marcadores) | P |
| Fio (conversa agrupada) | sim (`/api/email/fio`) | — | — |
| Busca | **parcial**: só `ILIKE` no assunto e no remetente guardados | sim: `q=` com os operadores do Gmail (`from:`, `has:attachment`, `before:`, `label:`…) direto na API | M |
| Paginação | **não**: teto de 60 por lista | sim (`pageToken`) | P |
| Lida e não lida | sim | — | — |
| Estrela | sim | — | — |
| Arquivar | sim (`gmail.arquivar`, também em lote) | — | — |
| Lixeira e restaurar | sim | — | — |
| Ações em lote | sim (`/api/email/lote`) | — | — |
| Criar rótulo e aplicar rótulo à mão | **parcial**: lê e espelha os rótulos, mas não cria nem aplica livre | sim (`labels.create`, `messages.modify`) | M |
| Responder | sim (`In-Reply-To`, `References`, `threadId`) | — | — |
| Responder a todos | **não** | sim (montar Cc a partir do original) | P |
| Encaminhar | sim | — | — |
| CC e CCO | sim | — | — |
| Anexos: enviar, baixar | sim (os bytes nunca são guardados, só nome e tamanho) | — | — |
| Pré-visualizar anexo (PDF, imagem) | **parcial** | sim | P |
| Imagens no corpo (inline, `cid:`) | **não** | sim | M |
| Editor rico (negrito, lista, link) | **parcial**: o corpo é HTML, mas sem barra de formatação | — (é da tela) | M |
| Assinatura | sim (`/api/eu/assinatura`, com imagem) | — | — |
| Rascunhos | **não sincroniza**: o rascunho vive só na tela e some ao recarregar | sim (`drafts.*`) | M |
| Agendar envio | **não** | **não há na API**: precisaria de fila própria com envio na hora marcada | M |
| Desfazer envio | **não** | não há na API: espera de N segundos antes de mandar, na nossa fila | P |
| Contatos e autocompletar destinatário | **não** | sim (People API: escopo novo, `contacts.readonly`), ou o cadastro do MoviZap | M |
| Notificação de e-mail novo | **não** | sim | P (pelo Notificador que já existe) |
| Atualização instantânea | **não**: polling de 2 min | sim (`users.watch` + Pub/Sub). Exige tópico no Google Cloud e rota pública de recebimento | G |
| Filtros (regras automáticas) | **não** | sim (`settings.filters`, escopo `gmail.settings.basic`, que é escopo novo) | M |
| Resposta automática (férias) | **não** | sim (`settings.updateVacation`, mesmo escopo) | P |
| Silenciar fio, marcar importante, spam | **não** | sim (marcadores `IMPORTANT`, `SPAM`) | P |

**"100% aderente", com honestidade:** com tudo da tabela feito, a tela cobre o uso diário do Gmail. Agendar e desfazer envio não existem na API e teriam de ser feitos por nós. Push instantâneo é o item caro (Pub/Sub). Contatos e filtros pedem escopo novo, ou seja, **todas as caixas reconectam uma vez**.

---

## 3. Várias contas por abas, fixas e sem recall

**O desenho:**
1. **Contas `@movisat.com.br`: delegação de domínio, e não refresh token.** A conta de serviço já está no disco e o código já tem o caminho (`_token_delegado`). A conta fica "pendurada" no atendente sem consentimento nenhum e **nunca pede recall**: só para se o admin do Workspace tirar a delegação. É o caminho que cumpre o "sem recall" de verdade. ⚠️ A chave lê e envia como **qualquer** pessoa do domínio, então quem pode pendurar qual caixa em quem é regra a escrever (abaixo).
2. **Abas no topo da tela de E-mail**, uma por caixa pendurada no atendente, com o contador de não lidas por aba. A caixa ativa decide a lista e o "Enviar de". O banco já suporta (atendente, endereço); falta a tela e a regra de quem pendura.
3. **Pendurar uma caixa** = linha em `email_conta` (atendente, endereço, `via` = `delegacao` ou `oauth`, `pendurada_por`, `pendurada_em`). Pela delegação, quem pendura é o owner, numa tela de configuração. Pelo OAuth, é a própria pessoa no "Conectar".
4. **Contas fora do domínio** (`@gmail.com`, cliente, parceiro): só por OAuth com refresh token, e com a ressalva do modo do app (item 1). Hoje o código recusa, e continua recusando até ele decidir.
5. **Estado visível por caixa:** `ok` · `precisa reconectar` (o Google recusou o token: senha trocada, acesso revogado, conta suspensa) · `delegação recusada`. Hoje a recusa desliga a conta e some; passa a ficar marcada na aba e na ficha.
6. **Limites a respeitar:** o Google mantém até 100 refresh tokens por conta e por cliente OAuth, e reconectar muitas vezes derruba os mais antigos. Um token sem uso por 6 meses expira. A delegação não tem esses limites.
7. **Cifrar o refresh token no banco** (Fernet, chave numa variável nova do `.env` e do `Settings`, nas duas pontas). Hoje está em texto puro.

---

## 4. Na ficha interna (CAD_3.4 Interno)

A ficha do Interno já está no MoviZap (`telas/cadastro/Interno.vue`) e junta as contas do FPSL com as do MoviZap. A proposta é uma seção **"Contas Google"** na ficha da pessoa, lida do **próprio MoviZap** (não do FPSL), com uma linha por caixa: endereço · via (delegação ou OAuth) · pendurada desde · último uso (`ultima_leitura_em`) · escopos · estado (item 3.5) · quem pendurou. A agenda (`agenda_conta`) entra na mesma seção. Precisa de uma rota de leitura no MoviZap, liberada a quem abre o Interno.

---

## 5. Riscos

1. **A chave da conta de serviço é a credencial mais poderosa do servidor:** lê e envia como qualquer pessoa do domínio. Pendurar caixa alheia em alguém é dar a essa pessoa a caixa de outro. **LGPD: ele decide antes**, e toda pendurada fica registrada (quem, quando, para quem).
2. **Refresh token em texto puro no banco**: o backup do banco carrega credencial. Cifrar (item 3.7).
3. **Escopo novo = reconectar todas as caixas** (contatos, filtros). Juntar os escopos novos numa leva só.
4. **App Externo em Teste**: tokens de 7 dias. **App Externo publicado com `gmail.modify`**: verificação de escopo restrito do Google (avaliação anual paga). Conta fora do domínio só faz sentido se o app for Interno, ou depois dessa verificação.
5. **Memória (login Google e o `sub`):** conta Workspace reaproveitada cai no atendente antigo. Pendurar por endereço tem o mesmo risco: endereço reaproveitado leva a caixa antiga para a pessoa nova. A ficha precisa mostrar "desde" e quem pendurou.

---

## 6. Ordem sugerida de execução

| bloco | o que entra | depende de decisão dele? |
|---|---|---|
| **E0** | Ele confere no Google Cloud Console: tela de consentimento OAuth, **User type** (Interno ou Externo) e **status** (Teste ou Produção) | sim: só ele acessa o console |
| **E1** | Abas por caixa + "Enviar de" pela aba + estado da caixa visível + cifrar o refresh token | sim: **quem pode pendurar caixa de quem** (D1) |
| **E2** | Ficha Interno: seção "Contas Google" (e a agenda) | não |
| **E3** | Paginação, categorias, responder a todos, notificação de e-mail novo, silenciar, importante, spam, pré-visualizar anexo | não |
| **E4** | Busca com operadores do Gmail, rótulos (criar e aplicar), rascunhos sincronizados, editor com barra, imagens inline | não |
| **E5** | Agendar envio e desfazer envio (fila própria) | sim: o tempo do "desfazer" (D4) |
| **E6** | Contatos e autocompletar, filtros, resposta automática (escopos novos, todos reconectam uma vez) | sim (D3) |
| **E7** | Push instantâneo (`watch` + Pub/Sub) no lugar do polling de 2 min | sim: criar o tópico no Google Cloud (D5) |

**Decisões dele:**
- **D1.** Quem pode pendurar caixa de quem pela delegação (só o owner? caixas compartilhadas como financeiro@ e suporte@ em várias pessoas?).
- **D2.** Contas fora do domínio entram? Se sim, com qual app (Interno não deixa; Externo pede verificação).
- **D3.** Os escopos novos (contatos, filtros) valem o reconectar de todos?
- **D4.** O tempo do "desfazer envio" (5, 10 ou 30 s).
- **D5.** Push instantâneo agora, ou o polling de 2 min fica por enquanto.
