# 19 — A mescla do Cadastro: o `cliente` do MoviZap espelha o FPSL (09/12/2026)

🔵 Dele, 08/12: *"a aba no movizap 'cadastro'... deve ser caminho API para o
cadastros do FPSL, mesclado, deve permanecer em FPSL porém acessado pelo
movizap"*. As regras, dele em 09/12:
- duplicados no Harmonit são N clientes para 1 ficha;
- as 51 fichas só do FPSL *"já devem fazer parte daquela base unificada, porém
  especificando origem no banco"*;
- os sem documento entram "a conferir".

Do lado do FPSL: `docs/fpsl/35_Cadastros_e_Padrao_de_Tela.md` §6.

## 1. A cadeia diária (05:xx e 17:xx)

| hora | onde | o quê |
|---|---|---|
| 05:20 / 17:20 | FPSL `scripts/cadastro_diario.py` | recarrega o espelho `harmonit_clientes` e semeia `cadastro_empresa` (os mesmos 2 botões da tela) |
| 05:45 / 17:45 | MoviZap `scripts/rodar_sync.py` | sync do Harmonit: contatos e telefones; a identidade do cliente **não** (ver §3) |
| 05:50 / 17:50 | MoviZap `scripts/rodar_sync_fpsl.py --gravar` | o `cliente` espelha o Cadastro do FPSL |

Logs:
- `~/logs/fpsl_cadastro_diario.log`;
- `~/logs/movizap_sync_fpsl.log`.

## 2. `movizap/sync_fpsl.py`

- Lê `GET /api/cadastro/entidades` do FPSL (`X-Ponte-Key`; **só leitura**).
- **Casa por documento**, só dígitos e letras, porque o CNPJ novo tem letra. **Zerado não é documento.**
- Sem argumento, o script **só lista** (`plano`). `--um <id|doc>` grava uma ação. `--gravar` grava o lote.

| ação | regra |
|---|---|
| `atualizar` | nome, fantasia e e-mail de **todos** os clientes do documento; e-mail vazio na ficha **não apaga** |
| `criar` | entidade **sem `harmonit_id`** e sem cliente vira cliente `origem='fpsl'` (migração 133) |
| `espera_sync_harmonit` | entidade **com** `harmonit_id` e sem cliente: só relata. Quem cria é o sync do Harmonit, com o id certo; criada aqui, o upsert do `sync.py` (`WHERE origem='harmonit'`) a pularia e os contatos nunca chegariam |
| `casar_pelo_nome` | cliente sem documento cujo nome **é** um CNPJ com ficha ganha o documento, e a razão na mesma rodada |
| `a_conferir` | sem documento: `revisar=true`, motivo `sem documento: não liga ao Cadastro do FPSL (a conferir)` |
| duplicado no Harmonit (CNPJ) | mesmo CNPJ e `harmonit_id` diferente do da ficha: **só a razão** segue a ficha; fantasia e e-mail daquele cadastro ficam (HORSE 951 "SANASA" × 952 "UNICAMP") |
| `cpf_em_cadastros_diferentes` | mesmo CPF e `harmonit_id` diferente: **nada se grava**, só se relata ("RELISON POSSIDONIO" viraria "THIAGO TÉCNICO") |

🚨 **Nunca muda id e nunca apaga.** Cinco tabelas apontam para `cliente`:
- contato;
- disparo_destino;
- email_mensagem;
- formulario_solicitacao;
- formulario_convite.

Também não mexe em `ativo`, nem no `harmonit_id` ou na `origem` dos clientes que já existiam.

## 3. 2.2d — o sync do Harmonit e a identidade

`config.cliente_fonte = 'fpsl'` liga a regra. Com ela, o `_gravar_cliente` do `sync.py` **não reescreve** nome, nome_fantasia, documento e e-mail de um cliente que já existe. Cliente novo ainda nasce com o dado do Harmonit, e o `sync_fpsl` o alcança na rodada seguinte. Contatos e telefones seguem com o Harmonit.

Para desligar: `UPDATE config SET valor='harmonit' WHERE chave='cliente_fonte'`.

## 4. 2.3 — `GET /api/ponte-fpsl/contatos?documento=`

Para a ficha do FPSL, sem sessão e com a mesma chave `X-Ponte-Key` (`ponte_interno.chave_vale`). Devolve `{documento, clientes:[ids], contatos:[{id, nome, relacao, email, ativo, telefones:[{e164, whatsapp, principal}]}]}`. Só leitura; nada de conversa, mensagem ou nota. Código em `movizap/ponte_cadastro.py`.

## 5. A primeira rodada, medida (09/12/2026, 12:0x)

| | listado | gravado | relido |
|---|---|---|---|
| criados `origem='fpsl'` | 50 | 50 | 50 novos, todos `fpsl` |
| nome atualizado | 5 (217, 634, 951, 169, 162) | 5 | 5 nomes diferentes da cópia |
| documento tirado do nome | 2 (162, 169) | 2 | 2 |
| a conferir | 38 | 38 | `revisar` 39 = 38 + 1 anterior |
| fantasia / e-mail / `harmonit_id` / `ativo` / `origem` mudados | 0 | — | 0 |
| ids que sumiram | — | — | 0 |

Totais e o que ficou só relatado:
- `cliente`: 963 antes, 1013 depois;
- relatados sem gravar: 12 duplicados no Harmonit e 3 CPFs em cadastros diferentes (1149, 1150, 1392);
- `cliente` 139 (Pastelaria Velasco, CNPJ alfanumérico `WQ0P6GLD000108`) fica sem ficha no FPSL, porque o FPSL guarda o CNPJ só em dígitos.

A segunda listagem tem zero ações (é idempotente).

Cópia de antes: tabela `cliente_copia_mescla_0912` (963 linhas).

## 6. O que NÃO está aqui (pendente)

1. ~~A aba Contatos na ficha do FPSL~~ — **não feita, de propósito (09/12)**: a ficha passou a morar no MoviZap (`CAD_3.2`, abaixo), e a aba Contatos dela lê o próprio MoviZap (`/api/clientes?busca=<documento>` → `/api/clientes/{id}`). A rota do §4 fica disponível para o FPSL, sem consumidor de tela.
2. ✅ 09/12 — a tela 2.4 e o aviso discreto de origem (ver §7).
3. ✅ 09/12 — o botão "Preencher do que já se sabe" saiu de `fpsl_weso/frontend/cadastros_empresas.html` (cópia `.bak_2026-12-09_semear`) e não existe na tela migrada. ⚠️ A rota `POST /painel/api/cadastros/empresas/semear` **fica** no servidor: `tests/teste_cadastros.py` e `tests/teste_roteadores_painel.py` a usam, e a rotina `scripts/cadastro_diario.py` chama as funções direto (não a rota). Hoje ela não tem botão que a chame.
4. ✅ 09/12 — escrita pela ponte: decisão dele *"escrita já"*; a passagem é `/api/fpsl/...` (`movizap/ponte_painel_fpsl.py`, `docs/03`).
5. Parceiros, fora da mescla.
6. O CNPJ alfanumérico no FPSL (Velasco).

## 7. O frontend da mescla (09/12/2026)

O grupo **Cadastro** migrou do FPSL para o MoviZap, no estilo do MoviZap, nascendo só owner (`CFG_15.1`, página "Cadastro"):

| código | tela | origem no FPSL | o que faz |
|---|---|---|---|
| `CAD_3.1` | Resumo | `cadastros.html` | 3 cartões (Empresas e Pessoas, Parceiros, Interno), cada um abre a tela |
| `CAD_3.2` | Empresas e Pessoas | `cadastros_empresas.html` | grade padrão (busca, 7 filtros, 4 ordens, 10/25/50/100/Todos, CSV); ficha em abas **Dados** (grava os 10 campos), **Vínculos** (Harmonit, envio com veredito e histórico, contrato, origem da ficha), **Contatos** (do MoviZap); Nova entidade com conferência no Harmonit; Atualizar espelho |
| `CAD_3.3` | Parceiros | `cadastros_parceiros.html` | grade + ficha; grava pela ponte |
| `CAD_3.4` | Interno | `cadastros_interno.html` | grade (FPSL + só no MoviZap); ficha Dados/Acessos; setor, observação, sistemas, e-mails; entradas e saídas (7–90 dias) e máquina/ramal |

- Componentes: `frontend/src/telas/cadastro/` (a grade e a gaveta do grupo são `GradeCadastro.vue` e `GavetaCadastro.vue`, o mesmo contrato da `criarGrade`/`criarGaveta` do FPSL). Teste: `frontend/src/cadastro_migradas_0912.teste.js` (formas das respostas MEDIDAS no FPSL real em 09/12).
- 🔵 **O aviso de origem, sutil** (dele: *"no painel e dentro da ficha, deve informar isso como comentario de forma sutil"*):
  - na lista da `CAD_3.2`, nota apagada *"do contrato, sem cadastro no Harmonit"* sob o nome, e o filtro **Origem**;
  - na ficha da `CAD_3.2`, a linha *"Ficha nascida do contrato, sem cadastro no Harmonit."*;
  - na ficha do cliente do MoviZap (`CAD_1.1`, `Clientes.vue`), para `origem = 'fpsl'`: *"Ficha vinda do cadastro do FPSL (contrato), sem cadastro no Harmonit."*
- ⚠️ O que ficou diferente do HTML: o "Mais ações" virou um botão à vista (só sobrou o espelho nele); a aba Contatos é nova; o filtro Origem é novo.


## 29/12/2026 — O `ativo` do cliente é nosso

```
Objetivo:     "ativo" = cliente que mantém contrato ativo (dele, 29/12), e o
              MoviZap é a lei
Hoje:         o sync.py só define o ativo quando o cliente NASCE; em quem já
              existe ele não toca (no upsert: ativo = cliente.ativo)
Por quê:      o Harmonit mantinha gente ativa só para a consulta de OS; sem
              isso a limpeza era desfeita na rodada seguinte (05:45 e 17:45)
Reavaliar se: em 31/01/2027, quando rodar_sync.py for desligado
```

- **Não mudou:** o `ativo` do CONTATO e o `_inativar_sumidos` ainda seguem o Harmonit.
- **Limpeza feita:** 428 fichas sem contrato, sem placa ativa e sem sinal (conversa, OS aberta, WESO) passaram a inativas; cópia em `cliente_copia_ativo_2912`; lista com evidências na Área de Trabalho dele (`Clientes_Ativo_x_Inativo_proposta_2026-12-29.csv`). 68 "conferir antes" ficaram ativas. Os contatos dessas fichas não foram mexidos.
- **FPSL interno:** passa a obedecer esse `ativo` (`deploy/exportar_clientes_movizap.py` + gancho no `clonar_bases.py`).
- **Teste:** `test_ativo_de_quem_ja_existe_e_nosso` em `tests/teste_sync.py`. Cópia do arquivo anterior: `movizap/sync.py.bak_2026-12-29_ativo`.
