# 22 — Caixas de e-mail compartilhadas (`CFG_18.1`) — PROPOSTA de 29/12/2026

**NO AR em 29/12/2026 (seções 9 e 10). As seções 3 a 6 são a proposta; o que vale é a 10.** Mockup navegável: `C:\Users\Lenovo\Desktop\Mockup_Caixas_de_Email_2026-12-29.html`.

## 1. O pedido (dele, 29/12)

> "o painel de e-mail foi feito para ter mais de um e-mail. Então o Rodrigo logará em um painel e definirá neste quem verá qual e-mail nas abas - proponha em aba tela de configurações que aparecerá para ele e owner apenas; ali ele logará e-mails e também escolherá para quem aparecerá cada um. Então cada usuário terá o seu - já logado pelo auth Google - + o que ele definir com máximo de 3 por enquanto para validarmos o uso das caixas de e-mail"

## 2. Como está hoje (medido em 29/12)

- **Uma caixa só na base:** `iago@movisat.com.br` (OAuth, 1.248 mensagens). Nenhuma outra pessoa tem caixa.
- **A caixa pertence a quem a conectou** (`email_conta.atendente_id`, migração 030). Duas pessoas com o mesmo endereço são duas linhas, duas sincronizações e a mesma mensagem guardada duas vezes. A própria migração 030 e o `06_Conteudo_das_Telas.md` já diziam: quando alguém precisar ver caixa que não conectou, o conserto é **uma caixa, N acessos**, por tabela de acesso.
- **"Pendurar" já existe** (09/12, `email_contas.py`, migração 138): owner e admin penduram uma caixa `@movisat.com.br` em uma pessoa pela delegação do domínio, sem login e sem reconexão. Mora na ficha Interno (`CAD_3.4`), pessoa por pessoa. Não há teto.
- **"Conectar minha caixa"** (login Google da própria pessoa) só aparece para quem tem `CFG_1.1`, ou seja, só para ele.
- **Quem é admin hoje:** Rodrigo, Claudia e Karla. O pedido é mais estreito que isso: só o Rodrigo e ele.
- **Leitura:** `scripts/ler_caixa.py` a cada 2 minutos, por conta.
- **Toda rota de e-mail confere a dona da caixa** por `_conta_do_pedido` (caixa alheia responde 404).

## 3. A proposta

### 3.1 A tela — aba `CFG_18.1` "Caixas de e-mail", grupo Atendimento das Configurações

Quatro blocos, todos de ação:

1. **Caixas compartilhadas** — lista com endereço, nome da aba, tipo de conexão, estado (conectada / precisa reconectar), última leitura, quantas pessoas veem; botões Reconectar e Remover. Botão **Conectar caixa** no topo.
2. **Quem vê cada caixa** — grade pessoa × caixa com caixa de seleção. A coluna "Caixa própria" é fixa (o endereço da pessoa). A última coluna conta **"n de 3"**; no terceiro marcado, os outros da linha travam. Nada grava até **Salvar**; a barra de salvar lista as mudanças por extenso ("Erika passa a ver sac@...").
3. **Como fica a tela de E-mail de [pessoa]** — a fileira de abas daquela pessoa, para conferir antes de salvar.
4. **Quem administra esta aba** — os nomes (hoje: Iago e Rodrigo).

### 3.2 Conectar caixa (o "logar")

Dois caminhos no mesmo diálogo, e a linha guarda qual (`via`, que já existe):

- **Pelo domínio (recomendado):** digita o endereço `@movisat.com.br`; o sistema prova a delegação antes de gravar (já é assim no `pendurar`). Fica fixa, nunca pede login de novo.
- **Entrar com o Google desta caixa:** abre o login do Google para aquela caixa. Serve quando a delegação recusar. Pode pedir reconexão no futuro, e quem reconecta é quem administra a aba.

Regra mantida (D2 de 09/12): só `@movisat.com.br`.

### 3.3 A caixa própria de cada um

Hoje ninguém além dele tem caixa, porque conectar pede `CFG_1.1`. Proposta: a caixa própria (o e-mail do cadastro da pessoa) entra **sozinha, pela delegação do domínio**, na primeira vez que ela abrir o E-mail. Não passa pelo Rodrigo, não pede segundo consentimento e **não conta no teto de 3**.

### 3.4 O teto

3 caixas compartilhadas por pessoa, além da própria. Mora em `config.email_caixas_compartilhadas_teto = 3` e é conferido **no servidor**, não só na tela. Mudar o número é trocar um valor.

### 3.5 Quem vê a aba

Nasce só dele (regra de aba nova). O Rodrigo entra por uma **lista nominal** de quem administra as caixas (`config.email_caixas_administradores`, ids), editável só por ele. Motivo: o grupo "Configuração" não é concedível pela `CFG_15.1`, e a proposta não muda essa trava; e o perfil `admin` daria a aba também a Claudia e Karla.

## 4. Estrutura (uma caixa, N acessos)

- **Migração 171** — tabela `email_conta_acesso (conta_id, atendente_id, concedido_por, concedido_em, removido_por, removido_em)`, uma linha ativa por par; coluna `email_conta.compartilhada boolean default false`. Só acrescenta. A caixa dele vira "própria" com um acesso (ele mesmo).
- **`email_contas.py`** — `abas_do_atendente` passa a devolver a própria + as compartilhadas a que a pessoa tem acesso; `conectar_compartilhada`, `definir_acessos` (com o teto), `remover_compartilhada`; `garantir_propria`.
- **`_conta_do_pedido`** (o ponto único que confere a dona) passa de "é minha" para "é minha ou tenho acesso". Caixa sem acesso continua 404. É a mudança de maior risco: todas as rotas de e-mail passam por ela.
- **Rotas novas** (4): listar caixas e grade, conectar, salvar acessos, remover. Todas fecham em "administra as caixas".
- **Frontend** — `telas/config/CaixasEmail.vue`, registro em `telas.py` e em `Configuracoes.vue` (grupo Atendimento). A `Email.vue` não muda de desenho: já tem as abas de caixa, o chip "fixa" e o "De:" que herda a aba.
- **Ficha Interno** — a seção "Contas Google" continua mostrando o histórico (quem deu, quando, quem tirou); o campo "Pendurar caixa" sai de lá e a ação passa a ser só na aba nova.

## 5. Efeitos que ele precisa saber antes de aprovar

1. **Lida, estrela, arquivada e lixeira são da caixa, não da pessoa.** Se a Erika lê uma mensagem do `sac@`, ela aparece lida para todos que veem o `sac@` (é o estado do próprio Gmail).
2. **Quem vê também responde** como aquele endereço (o compositor herda a aba). O envio registra quem enviou. Se for para alguém só ler, é um nível a mais por acesso (não está no mockup).
3. **Claudia e Karla perdem o "pendurar"** que têm hoje como admin (nunca usaram: não há caixa pendurada). É mudança de permissão e só entra com a palavra dele.
4. **Remover uma caixa** tira a aba de todos e para a leitura; as mensagens já guardadas ficam, e a linha não é apagada (estado `removida`, como hoje).
5. **Assinatura, férias e filtros do Gmail** de caixa compartilhada: proposta é só quem administra mexer.

## 6. Ordem de entrega (cada passo publicável sozinho)

1. Migração 171 + `_conta_do_pedido` por acesso + testes (nada muda na tela: só ele tem caixa).
2. Rotas e aba `CFG_18.1` (visível só para ele); conectar a primeira caixa compartilhada de verdade.
3. Lista de administradores; Rodrigo passa a ver a aba.
4. Caixa própria automática para os outros 8.
5. Tirar o "Pendurar caixa" da ficha Interno.

Prova de cada passo: teste HTTP por rota nova; teste de que caixa sem acesso responde 404; teste do teto no servidor; tela aberta no navegador com a Pastelaria Velasco fora disso (é e-mail interno); e o item só fecha quando ele e o Rodrigo usarem.

## 7. Perguntas a ele

1. Caixa própria automática para todos pela delegação (3.3), ou cada um conecta a sua?
2. Quem vê a caixa compartilhada também responde por ela, ou há quem só leia?
3. Confirma que Claudia e Karla deixam de poder pendurar caixa?
4. Quais caixas entram primeiro (`sac@`, `financeiro@`...)? As do mockup são exemplos.


## 8. Respostas dele (29/12, tarde) — não perguntar de novo

- **Mockup:** aprovado ("ok").
- **1. Caixa própria:** entra sozinha pelo domínio, como proposto em 3.3; não passa pelo Rodrigo e não conta no teto.
- **2. Quem vê também responde** pela caixa compartilhada. Não há nível "só leitura".
- **3. Claudia e Karla deixam de poder pendurar caixa.** Só ele e o Rodrigo administram.
- **4. Primeira caixa:** a que o Rodrigo quiser conectar; provavelmente o `sac@`.

**Ainda não autorizado:** a implementação (seção 6). Nada no ar.


## 9. Passo 1 NO AR — 29/12/2026, 12:37 (dele: "pode fazer sim, tranquilo")

- **Migração 171:** `email_conta.compartilhada` (padrão false) e a tabela `email_conta_acesso` (uma linha ATIVA por par caixa × pessoa; as removidas ficam como histórico); `config.email_caixas_compartilhadas_teto = 3` (ainda não lido por código: o teto entra com a rota de salvar acessos, no passo 2).
- **A régua única:** `email_contas.caixas_visiveis` / `ids_visiveis` — a PRÓPRIA (`atendente_id`, não compartilhada) primeiro, depois as COMPARTILHADAS com acesso ativo. Quem conectou a compartilhada não a vê por isso.
- **Quem lê a régua:** `main._caixas_do_usuario` (por onde passam `_caixa_permitida`, `_conta_do_pedido` e `_exige_mensagem_minha`, ou seja, todas as rotas de e-mail), `email_contas.abas_do_atendente` (as abas; cada uma traz `compartilhada`) e o selo de não lidas do menu.
- **Nada muda na tela hoje:** só existe a caixa dele, própria.
- **Testes:** `tests/teste_email_acesso_2912.py` (7); com os 6 arquivos de e-mail que já existiam, 106 verdes. Suíte inteira não rodou (horário de uso).
- **Cópias:** `movizap/main.py.bak_2026-12-29_acesso` e `movizap/email_contas.py.bak_2026-12-29_acesso`. O código anterior ignora a coluna e a tabela novas: voltar é copiar os dois e reiniciar.
- **Fica para o passo 2 (junto de quando a primeira compartilhada puder existir):** `agenda.py` (linha 72) e `google_auth.py` (linha 138) escolhem "a caixa da pessoa" por `atendente_id` e precisam ignorar as compartilhadas; `os_envio.py` usa a primeira aba para enviar OS (a própria já vem primeiro).


## 10. Passos 2 a 5 NO AR — 29/12/2026 (dele: "pode fazer e subir, já falei que é para fazer e subir")

**Backend (migração 172, reinício 12:57)**

- **Aba `CFG_18.1` "Caixas de e-mail"** no registro (`telas.py`), `owner`; o Rodrigo entra por concessão nomeada (`tela_concedida`, gravada pela migração 172). Claudia e Karla (admin) não veem.
- **Rotas (todas `CFG_18.1`):** `GET /api/email/compartilhadas` (a grade) · `POST /api/email/compartilhadas` (conectar) · `PUT /api/email/compartilhadas/acessos` (quem vê) · `POST /api/email/compartilhadas/{id}/reconectar` · `DELETE /api/email/compartilhadas/{id}`.
- **Regras (`email_contas.py`):** só `@movisat.com.br`; delegação provada antes de gravar; e-mail que é a caixa própria de alguém não vira compartilhada; caixa repetida = 409; a caixa nasce sem ninguém vendo; o teto (`config.email_caixas_compartilhadas_teto`, 3) é conferido no servidor e um pedido recusado não grava nada; remover desliga os acessos e guarda linha e mensagens; conectar de novo reaproveita a linha, sem acessos.
- **Caixa própria automática:** `garantir_propria`, chamada quando a pessoa abre o E-mail. Pendura pela delegação a caixa do e-mail do cadastro, lendo os **últimos 30 dias**; só age em quem nunca teve a própria; se o Google recusar, tenta de novo só depois de 10 min; nunca derruba a tela. Interruptor: `config.email_caixa_propria_automatica` (ligado). Dentro de teste fica desligada.
- **Pendurar pela ficha Interno:** `pode_pendurar` deixou de ser "owner e admin" e passou a ser "quem tem a `CFG_18.1`". O campo continua na ficha (não foi removido): só aparece para quem administra.
- **Só o caminho pelo domínio foi feito.** O "Entrar com o Google desta caixa" do mockup NÃO existe na tela: a delegação do domínio foi provada em 29/12 e cobre toda caixa `@movisat.com.br`. Se uma caixa for recusada pela delegação, esse caminho entra depois.
- `agenda.py` e `google_auth.py` não precisaram mudar: procuram caixa com token próprio (`refresh_token` / `via = 'oauth'`), e a compartilhada e a própria automática são por delegação.

**Frontend (publicado por troca de pasta, `dist_anterior_2912a`)**

- `telas/CaixasEmail.vue`; aba no grupo Atendimento das Configurações, ao lado de Canais; rota `/config/caixas-de-email`.
- Quatro blocos, como no mockup: caixas compartilhadas · grade "quem vê cada caixa" com "n de 3" e barra de Salvar · prévia das abas de uma pessoa · quem administra.

**Provas**

- Python: `tests/teste_email_compartilhadas_2912.py` (12) e `teste_email_acesso_2912.py` (7); com e-mail, telas, rotas, permissão e agenda: 350 + 262 verdes. Suíte inteira do Python não rodou (horário de uso).
- JavaScript: `src/caixas_email_2912.teste.js` (4); suíte inteira: 1.962 de 1.964. As 2 que falham são do `visual_1612.teste.js` (botão de texto `botao--fantasma` sem borda em `PainelServicoDosTecnicos.vue` e `PagamentoTecnicos.vue`, arquivos de 18/12): já falhavam antes desta entrega e não têm relação com ela. Corrigidas no mesmo dia (ver `05_Frontend.md`); a suíte do frontend ficou sem falha conhecida.
- Navegador (sonda `~/fpsl_interno/sonda/sonda_cx.cjs`, usuário efêmero, na prévia e no painel publicado): a aba abre, a grade marca sem gravar, a barra descreve a mudança, Desfazer limpa, o modal de conectar abre; zero erro de página, zero resposta 400+, zero gravação.
- Delegação do domínio: token obtido de verdade em 29/12 (sem ler caixa).

**Não provado**

- Conectar uma caixa real e a leitura dela chegar (é o teste do Rodrigo com o `sac@`).
- A caixa própria automática de uma pessoa real (acontece quando o primeiro deles abrir o E-mail).
- A tela de E-mail com duas abas de caixa lado a lado em uso real.

**Voltar atrás:** `*.bak_2026-12-29_cfg18` (`main.py`, `email_contas.py`, `telas.py`, `Configuracoes.vue`, `router/index.js`) + reinício e `dist_anterior_2912a`; ou só desligar a própria automática pelo interruptor e tirar a concessão do Rodrigo.
