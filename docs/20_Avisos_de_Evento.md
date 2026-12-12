# 20 — Avisos de evento

> 🆕 11/12/2026. O cartão que aparece no canto superior direito do painel antes
> de um compromisso. **No ar: só a agenda do Google.** A estrutura abaixo existe
> para receber as próximas fontes (tarefas, eventos internos) sem refazer nada.

🔵 Dele (11/12): *"notificações de eventos que aparecem na tela inicial para
cada colaborador, inicialmente o que está na agenda do google 30min antes e
depois 5min antes - em push, igual o de 'recarregar' botão rápido de Ok, ou
toast básico mesmo mas no canto superior, ele aparece e fica 10seg ou até
clicar em Ok"*. Ao aprovar o mockup: *"perfeito - documente a estrutura pois
futuramente outras tarefas e internas e da agenda tbm, mas com cores diferentes
e a fonte (oriundo) deve aparecer como no caso do 'google meet' - por enquanto
suba somente do google agenda"*.

Mockup aprovado: https://claude.ai/artifact/AsZKkc2kcKS984TCHBDQxo (opção B, cartão).

## 1. A regra (vale para toda fonte)

| # | Regra | Onde mora |
|---|---|---|
| 1 | Cada pessoa recebe só os avisos **dela**; o dono sai do token | `rotas_avisos_1112.py` |
| 2 | Dois momentos: **30 min** e **5 min** antes do início | `MOMENTOS` em `util/avisos.js` |
| 3 | Painel aberto entre os dois: **um** aviso com o tempo que falta de verdade ("Em 12 minutos"), depois o de 5 min. Aberto com menos de 5 min: só um. Depois que começou: nenhum | `momentoDe`, `rotuloDe` |
| 4 | Fica **10 s** ou até o **Ok**. O Ok só fecha: não grava nada | `DURACAO_MS`, `AvisosDeEvento.vue` |
| 5 | Os 10 s só correm com o painel **diante da pessoa** (aba à vista, janela em foco) e sem o mouse em cima | `andar()` |
| 6 | Aba oculta: não nasce cartão; sai o **balão do Windows** (para quem já o permitiu) e o cartão aparece quando a pessoa volta, se o evento não começou | `conferir()`, `mostrarBalaoAviso` |
| 7 | **Uma vez** por pessoa, evento, horário e momento: F5 e segunda aba não repetem; horário que muda avisa de novo | `chaveDe`, `marcarVisto` (localStorage) |
| 8 | Vários ao mesmo tempo **empilham**, cada um com o seu Ok. O de 5 min substitui o de 30 do mesmo evento | `conferir()` |
| 9 | Canto **superior direito**, em toda tela (mora na casca, `App.vue`). O "Recarregar" fica no canto inferior | CSS de `.avisos-ev` |
| 10 | **Sem som** | — |
| 11 | O botão de ação ("Entrar no Meet") só no aviso de **5 min** | `acaoDe()` |

## 2. O formato único do aviso

`GET /api/avisos` (qualquer pessoa logada) devolve:

```json
{ "agora": "<relógio do SERVIDOR, ISO>",
  "avisos": [ { "id": "agenda:<id do evento>", "tipo": "agenda",
                "origem": "Google Meet", "titulo": "…",
                "inicio": "<ISO>", "fim": "<ISO ou null>", "local": "… ou null",
                "acao": { "rotulo": "Entrar no Meet", "url": "https://…" },
                "abrir": "https://… ou null" } ] }
```

| Campo | O que é | Na tela |
|---|---|---|
| `id` | estável, começa pelo nome da fonte | chave do "já avisei" |
| `tipo` | a **família**: escolhe a COR e o ícone | classe `.aviso-ev--<tipo>` |
| `origem` | de onde vem, em texto | **sempre** na linha de apoio: `15:30 – 16:00 · Google Meet · Sala 2` |
| `titulo` | o nome do compromisso | negrito, até 2 linhas |
| `inicio` / `fim` | horário, com fuso | a conta dos minutos é contra `agora`, não contra o relógio do computador |
| `local` | opcional | depois da origem |
| `acao` | opcional: `{rotulo, url}`, só `https://` | botão azul, só no aviso de 5 min |
| `abrir` | opcional: o link do item na origem | guardado; a tela ainda não usa |

A rota entrega o que começa nos próximos **45 min** (`avisos.JANELA_MIN`): a
tela lê a cada 5 min e precisa já ter o evento quando ele cruza os 30.

## 3. As cores

| Família (`tipo`) | Origem que aparece | Cor no aviso de 30 min | No ar |
|---|---|---|---|
| `agenda` | "Google Meet" (evento com link do Meet) ou "Google Agenda" | azul (`--info`) | **sim, 11/12** |
| família sem bloco de cor | a que a fonte mandar | neutro (cinza) | — |

⚠️ O aviso de **5 min é âmbar em qualquer família** (`.aviso-ev--perto`, depois
dos blocos de família no CSS): a cor da família identifica a origem no primeiro
aviso, e o âmbar diz "é agora". A `origem` em texto continua na linha.
**Reavaliar se** ele quiser a cor da família também no de 5 min: basta tirar a
troca de cor do `--perto` e deixar só o fundo.

## 4. Como entra uma fonte nova (tarefa, evento interno)

1. **Servidor:** uma função `fn(atendente_id, janela_min) -> list[dict]` que
   devolve só o que é da pessoa, com hora marcada, ainda não começado e dentro
   da janela, no formato do §2. Registrar em `avisos.FONTES` (`movizap/avisos.py`).
   Campo fora de `avisos.CAMPOS` é descartado; fonte que quebra não cala as outras.
2. **Tela:** um bloco de cor em `AvisosDeEvento.vue` (quatro variáveis:
   `--ev-cor`, `--ev-suave`, `--ev-borda`, `--ev-texto`) **antes** do
   `.aviso-ev--perto`, e uma linha em `TIPOS` (`util/avisos.js`) com o ícone.
3. **Testes:** estender `tests/teste_avisos_1112.py` (a trava
   `test_hoje_a_unica_fonte_e_a_agenda_do_google` muda de propósito) e
   `frontend/src/avisos_de_evento_1112.teste.js`; acrescentar a linha da
   família na tabela do §3.

Nada mais muda: rota, regra dos momentos, "já avisei", balão e posição são da
estrutura, não da fonte.

## 5. A fonte "agenda do Google" (`agenda.avisos_da_pessoa`)

- Lê o cache `agenda_evento` da pessoa (o mesmo do cartão do Início).
- **Não avisa:** evento de dia inteiro, o que já começou e o que a pessoa
  **recusou** no Google (`agenda_evento.resposta = 'declined'`, migração 148).
  Sem resposta, "talvez" e evento criado só para si avisam.
- Sem agenda conectada, nada — o cache de quem desconectou não vira aviso.
- **Ressincronia:** ao ler os avisos com o cache acima de **10 min**
  (`AVISO_VELHO_MIN`), dispara a sincronização em segundo plano. 📏 Antes de
  11/12 o Google só era lido no login e quando o Início era aberto com o cache
  acima de 15 min: quem ficava na Caixa não saberia de reunião marcada no dia.
- "Google Meet" só para link `https://meet.google.com/…`; outra chamada de
  vídeo sai como "Google Agenda" com o botão "Entrar na chamada".
- ⚠️ O cartão da agenda no Início **não mudou**: continua listando tudo,
  inclusive o recusado.

## 6. Limites conhecidos

- Só avisa com uma aba do MoviZap aberta (o mesmo limite do balão, `util/balao.js`).
- Compromisso criado menos de ~15 min antes do início pode perder o aviso de
  30 min (10 min da ressincronia + 5 min da leitura da tela); o de 5 min sai.
- O "já avisei" é do navegador: em outro computador o aviso sai de novo.
- Quem tem o interruptor de notificações desligado (`CFG_11.1`) **recebe**
  estes avisos: aquele interruptor é das conversas.

## 7. Arquivos

| Arquivo | Papel |
|---|---|
| `movizap/avisos.py` | as fontes e o formato único |
| `movizap/agenda.py` (`avisos_da_pessoa`) | a fonte da agenda do Google |
| `movizap/rotas_avisos_1112.py` | `GET /api/avisos` |
| `migracoes/148_agenda_resposta.sql` | `agenda_evento.resposta` |
| `frontend/src/util/avisos.js` | a regra dos momentos e o "já avisei" |
| `frontend/src/componentes/AvisosDeEvento.vue` | o cartão |
| `frontend/src/util/balao.js` (`mostrarBalaoAviso`) | o balão do Windows |
| `tests/teste_avisos_1112.py` · `frontend/src/avisos_de_evento_1112.teste.js` | as provas |
