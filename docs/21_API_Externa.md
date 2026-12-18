# API Movisat v1 — integração com o CRM e o Prospect

> **Situação em 16/12/2026: PREPARADA, NÃO LIGADA.** O código (`movizap/api_externa.py`, `movizap/rotas_api_externa.py`) está no disco e não é importado pelo `main.py`; a migração está em `migracoes/158_api_externa.sql.proposta` e não foi aplicada; o subdomínio não existe no nginx. Ligar é publicação e exige a palavra dele. As seções 1 a 7 são o que se entrega ao CRM e ao Prospect; a seção 8 é interna.

## 1. O que a API faz

| Quem | Consultar o catálogo | Enviar termo assinado |
|---|---|---|
| CRM | sim | sim |
| Prospect | sim | não |

- O **catálogo** devolve só dados: código, nome, tipo, forma de cobrança, unidade e situação. **Sem valores.**
- O **código do catálogo é a chave** de propostas e contratos. O nome do item não é usado para casar nada.
- O **termo assinado** enviado pelo CRM vira um chamado no painel da Operação, com os dados, o PDF e os anexos. A API não cria cliente, ordem de serviço nem contrato.

Endereço base: `https://api.movisat.com.br/v1` (HTTPS obrigatório). Chamadas de servidor para servidor; a API não aceita chamada feita do navegador.

## 2. Autenticação

Cada sistema recebe **uma chave** (`mvz_crm_...` ou `mvz_prospect_...`) e, no caso do CRM, um **segredo de assinatura**. Os dois são mostrados uma única vez, na entrega.

Toda chamada leva o cabeçalho:

```
X-Api-Key: mvz_crm_0a1b2c3d_...
```

A chave vai sempre no cabeçalho, nunca no endereço. Guardem em cofre de segredos ou variável de ambiente do servidor; nunca em código, repositório, planilha ou conversa.

### Assinatura do envio (só `POST /termos-assinados`)

Além da chave, o envio leva:

```
X-Timestamp: 1797429600          (horário Unix, em segundos, de agora)
X-Signature: <64 caracteres hexadecimais>
```

Como calcular:

1. `hash_do_corpo` = SHA-256, em hexadecimal minúsculo, do corpo da requisição **exatamente como é enviado** (os bytes do `multipart/form-data`, com os arquivos).
2. `texto` = `X-Timestamp` + `.` + `POST` + `.` + `/v1/termos-assinados` + `.` + `hash_do_corpo`
3. `X-Signature` = HMAC-SHA256 de `texto`, com o segredo de assinatura como chave, em hexadecimal minúsculo.

O horário precisa estar a no máximo **5 minutos** do relógio do servidor (mantenham o relógio sincronizado).

Exemplo em Python:

```python
import hashlib, hmac, time, requests

chave, segredo = "mvz_crm_...", "..."          # do cofre de segredos
req = requests.Request("POST", "https://api.movisat.com.br/v1/termos-assinados",
    data={"dados": json_do_termo, "termo_sha256": sha256_do_pdf},
    files=[("termo", ("termo.pdf", pdf, "application/pdf"))]).prepare()
horario = str(int(time.time()))
texto = f"{horario}.POST./v1/termos-assinados.{hashlib.sha256(req.body).hexdigest()}"
req.headers.update({"X-Api-Key": chave, "X-Timestamp": horario,
    "X-Signature": hmac.new(segredo.encode(), texto.encode(), hashlib.sha256).hexdigest()})
resposta = requests.Session().send(req, timeout=60)
```

## 3. Consulta ao catálogo

### `GET /v1/catalogo`

Filtros opcionais: `tipo` (`produto`, `servico`, `adicional`), `ativo` (`true`/`false`), `atualizado_desde` (data e hora ISO 8601, para trazer só o que mudou).

```json
{
  "total": 2,
  "itens": [
    { "codigo": "P-012", "nome": "RASTREADOR ST310", "tipo": "produto",
      "cobranca": "unica", "unidade": "un", "ativo": true,
      "atualizado_em": "2026-12-15T11:40:00-03:00" },
    { "codigo": "S-156", "nome": "PLANO FULL MANAGER + CHECKLIST", "tipo": "servico",
      "cobranca": "mensal", "unidade": "un", "ativo": true,
      "atualizado_em": "2026-12-15T11:40:00-03:00" }
  ]
}
```

`cobranca` pode ser `mensal`, `unica`, `por_unidade` ou vazio (ainda não definida). Item com `ativo: false` não deve entrar em proposta nova.

### `GET /v1/catalogo/{codigo}`

Devolve um item, no mesmo formato, ou `404`.

### `GET /v1/saude`

Teste de conexão e de chave: `{ "ok": true, "consumidor": "crm" }`.

## 4. Envio do termo assinado

### `POST /v1/termos-assinados` (só o CRM)

`multipart/form-data` com os campos:

| Campo | O que é |
|---|---|
| `dados` | o JSON abaixo, como texto |
| `termo` | o PDF assinado (até 25 MB) |
| `termo_sha256` | o SHA-256 do PDF, em hexadecimal; é conferido na chegada |
| `anexos` | de 0 a 5 PDFs (até 25 MB cada) |

```json
{
  "id_externo": "identificador do contrato no CRM (nunca muda, nunca se repete)",
  "tipo_operacao": "contrato | aditivo | rescisao | substituicao | transferencia | upgrade",
  "numero_termo": "8990",
  "teste": false,
  "cliente": {
    "documento": "12345678000195",
    "razao_social": "…", "fantasia": "…",
    "contato": { "nome": "…", "telefone": "+5518999999999", "email": "…" }
  },
  "assinatura": {
    "plataforma": "…", "id_envelope": "…", "assinado_em": "2026-12-16T10:00:00-03:00",
    "signatarios": [ { "nome": "…", "documento": "…" } ]
  },
  "condicoes": {
    "dia_vencimento": 10, "forma_pagamento": "boleto", "fidelidade_meses": 12,
    "inicio_vigencia": "2026-12-20", "reajuste": "IGPM, anual", "adesao_centavos": 0
  },
  "itens": [
    { "codigo": "S-156", "quantidade": 3, "modalidade": "mensal",
      "valor_unitario_centavos": 7990, "desconto_centavos": 0, "valor_final_centavos": 23970 }
  ],
  "veiculos": [
    { "placa": "ABC1D23", "chassi": "…", "marca_modelo": "…", "itens": ["S-156"], "sai": false }
  ],
  "observacoes": "…"
}
```

Regras:

- **Dinheiro é sempre inteiro, em centavos** (`7990` = R$ 79,90). Texto, vírgula ou número com casas decimais é recusado.
- `numero_termo`: a sequência de termos em uso (só dígitos).
- `modalidade`: `comodato`, `compra` ou `mensal`.
- `veiculos[].itens`: os códigos que vão naquele veículo. Veículo ainda sem placa e sem chassi é aceito e marcado como "a definir".
- `veiculos[].sai`: `true` para o veículo que sai (rescisão, substituição, transferência).
- `teste: true`: o chamado nasce marcado como teste e não é executado.
- **Código fora do catálogo não recusa o envio**: o termo entra e o chamado nasce com a pendência anotada.

Resposta (`201` na primeira vez):

```json
{ "id_externo": "…", "protocolo": "3f9a1c0b7e2d4a6f8b1c", "recebido_em": "2026-12-16T10:00:02-03:00",
  "numero_termo": "8990", "chamado": 6021, "teste": false, "pendencias": [], "repetido": false }
```

**Reenviar é seguro**: o mesmo `id_externo` devolve `200` com o mesmo chamado e `"repetido": true`. Em caso de falha de rede ou erro `5xx`, reenviem o mesmo envio (com `X-Timestamp` e assinatura novos).

O `protocolo` é o identificador de rastreio da operação: guardem junto do contrato.

### `GET /v1/termos-assinados/{id_externo}`

Diz se o termo chegou e qual chamado nasceu (mesmo formato), ou `404`.

## 5. Erros

| Código | Quando | O que fazer |
|---|---|---|
| `401` | chave ausente, errada ou revogada; assinatura ou horário que não conferem | conferir chave, segredo e relógio; a resposta não diz qual dos três |
| `403` | a chave não tem esta permissão | o Prospect não envia termo |
| `404` | código ou termo não encontrado | — |
| `413` | envio maior que o teto | reduzir os arquivos |
| `422` | dado inválido; o campo `detail` diz qual | corrigir e reenviar |
| `429` | chamadas demais | esperar e tentar de novo |
| `5xx` | falha nossa | reenviar o mesmo envio depois de alguns segundos |

## 6. Limites

- Consulta: 60 chamadas por minuto por sistema. Envio de termo: 10 por minuto. (Ajustados pelo uso medido.)
- O catálogo muda pouco: usem `atualizado_desde` ou guardem cópia, em vez de consultar a cada tela.

## 7. Entrega e troca de chave

- A chave é entregue ao responsável técnico de cada sistema, diretamente, uma única vez.
- Troca: emitimos a chave nova, as duas valem durante a virada, e a antiga é revogada quando o sistema confirmar o uso da nova.
- Suspeita de vazamento: avisem na hora; a chave é revogada imediatamente.

---

## 8. Interno (não vai para o CRM nem para o Prospect)

**Onde está:** regra em `movizap/api_externa.py`; rotas em `movizap/rotas_api_externa.py`; testes em `tests/teste_api_externa_1612.py` (sem banco e sem rede); tabelas `api_externa_chave`, `api_externa_chamada`, `api_externa_termo` e o formulário interno `termo-assinado` na migração proposta.

**Decisões dele (16/12):** os dois consultam catálogo e código, sem valores · o CRM envia o assinado, nascendo no chamado da Operação · termos de lá já vêm no padrão novo, com código, independente do nome · valores completos no envio (inventário e financeiro) · numeração do termo: a mesma sequência, com o Harmonit e depois dele · subdomínio e limites confirmados, ajustados por medição · no futuro, botão para rodar o FPSL sobre esses chamados e gerar a OS, com hash de rastreio (o `protocolo` já nasce aqui).

**Segurança, o que o código garante e o teste prova:** chave só em SHA-256 no banco · permissão pelo consumidor gravado no banco, não pelo texto da chave · 401 igual para toda recusa · assinatura cobre horário, método, caminho e corpo · catálogo sai por lista fixa de campos, e a consulta nem pede preço ao banco · só PDF, pelo conteúdo, com teto e hash conferido · `id_externo` reservado antes de gravar (reenvio e envio simultâneo não duplicam) · falha na gravação desfaz a reserva.

**Falta para ligar (cada passo com a palavra dele):**
1. Aplicar a migração 158 e reiniciar no mesmo minuto.
2. Incluir o router no `main.py` **só no endereço da API** (o painel não deve responder em `/v1`), e tirar o teste que trava a ligação.
3. nginx: subdomínio `api.movisat.com.br`, só `/v1/`, `limit_req`, `client_max_body_size`, lista de IPs se o CRM tiver IP fixo, e o registro de acesso sem cabeçalhos (pede `vps-root`).
4. Tela ou script para emitir e revogar chave (hoje só a função `gerar_chave`).
5. Aviso para ele em recusas seguidas de chave (a tabela `api_externa_chamada` já guarda o dado).
6. Prova com banco de verdade: um envio `teste: true` da Pastelaria Velasco de ponta a ponta, conferindo o card e os anexos na tela. 🚨 Conferir o resumo do card: chave curta em `valores` muda a ordem do resumo (jsonb ordena por tamanho).
7. Vincular o card ao cliente pelo documento (hoje nasce sem `cliente_id`).

**Depende das respostas do CRM e do Prospect:** ver a seção 9.

## 9. Estado em 16/12/2026 e o que fecha em 17/12 (interno)

**Linha do tempo de 16/12**
1. Proposta apresentada a ele (desenho, rotas, JSON do termo, segurança, 7 dúvidas).
2. Respostas dele: os termos de lá já vêm no padrão novo, com código, independente do nome · valores COMPLETOS no envio · o número do termo segue a mesma sequência, com o Harmonit e depois dele · "chamado da OP" confirmado; no futuro, botão para rodar o FPSL sobre esses chamados e gerar a OS (externa agora, interna depois), com hash de rastreio · subdomínio e limites confirmados, ajustados por medição.
3. Preparado no mesmo dia, SEM LIGAR: regra, rotas, 42 testes sem banco, migração como `.proposta`, este documento.
4. Documento para o CRM e o Prospect responderem (retorno esperado em 17/12): `Desktop\API_Movisat_Dados_que_precisamos_do_CRM_e_Prospect.md` — 46 perguntas (1–25 ligação técnica; 26–46 ecossistema comercial, acrescentadas à tarde).

**O que as respostas de 17/12 podem mudar no que está pronto**

| Resposta esperada | O que muda aqui |
|---|---|
| Prospect chama do navegador (pergunta 1) | precisa de intermediário no servidor deles; a API não muda |
| IP fixo (2) | entra a lista de IPs no nginx |
| Não conseguem `multipart` ou HMAC (3) | rever o formato do envio (arquivo em base64 dentro do JSON) ou a assinatura |
| De onde o CRM lê o próximo número do termo (13) | pode pedir uma rota nossa de "próximo número"; hoje não existe |
| Tipos de operação além dos seis (14) | acrescentar em `TIPOS_DE_OPERACAO` |
| Itens sem valor por linha, ou com preço de tabela e concedido (18, 32) | campos de valor do item |
| Pacotes ou kits numa linha só (33) | regra para abrir o kit nos códigos do catálogo |
| Cliente novo com dados cadastrais (37) e contatos por função (38) | ampliar o bloco `cliente` |
| Local e janela de instalação (40) | bloco novo `servico` no JSON |
| Termo de origem em aditivo e afins (41) | campo `termo_relacionado` |
| Opção da rescisão: aviso pago × cumprido (42) | campo `aviso_previo: {modo, dias}`; hoje o FPSL lê isso da frase do PDF (`docs/fpsl/28_Operacoes.md`, seção de 16/12) |
| Vendedor (44) | campo `vendedor` |
| Querem retorno nosso (45) | rotas de consulta de situação ou aviso para um endereço deles; fora do que está pronto |
| Anulação ou correção de termo enviado (46) | rota ou tipo de operação próprio; hoje o `id_externo` repetido devolve o mesmo chamado e NÃO aceita correção |

**Campos que o JSON de hoje ainda NÃO tem** (propostos acima, sem código): `termo_relacionado`, `aviso_previo`, `servico` (local e janela), `vendedor`, dados cadastrais completos do cliente, contatos por função.

**Decisões minhas que ele pode trocar:** código fora do catálogo vira pendência no chamado, não recusa · até 5 anexos, só PDF, 25 MB cada · janela da assinatura de 5 minutos · o card nasce sem vínculo com o cadastro do cliente (a ligação pelo documento ficou para a hora de ligar).

**Para fechar em 17/12:** ler as respostas → ajustar o JSON e os testes → revisar as seções 1 a 7 → só então os 7 passos da seção 8, cada um com a palavra dele.

## 10. Respostas do CRM e do Proposta (17/12/2026) e o que elas mudam (interno)

Arquivo recebido (com ele): `API_Movisat_Dados_que_precisamos_do_CRM_e_Prospect_respondido_CRM_e_Proposta.md`. As 46 perguntas foram respondidas pelos dois. **Nada foi ligado nem alterado no código; é PROPOSTA, espera a validação dele.**

**O que as respostas confirmam (não muda nada aqui)**
- Os dois chamam de servidor (TypeScript em Deno, Lovable Cloud), guardam a chave em cofre e conseguem cabeçalho próprio, HMAC-SHA256, SHA-256 e `multipart`.
- Não há IP fixo de saída: a lista de IPs no nginx NÃO entra; o controle é a chave e a assinatura.
- Volume baixo: uma leitura do catálogo por dia e atualização manual (menos de 10 consultas por dia cada).
- Plano é UMA linha com UM código (ex.: S-157); acessório e adicional são linhas próprias. Não precisa de regra para abrir kit.

**O que muda no que está pronto**
1. Não existe ambiente de teste do lado deles (prévia e publicado usam o mesmo backend): começa com chave de TESTE e o cliente de teste; a chave de produção só depois da validação conjunta.
2. Catálogo: os dois guardam cópia e querem ler só o que mudou. Acrescentar o parâmetro `alterado_desde` e a data de alteração em cada item; item desativado continua saindo, marcado como inativo (hoje já sai o `ativo`).
3. `id_externo` do termo: o CRM propõe o UUID do negócio (`deals.id`) mais a chave do documento no ClickSign. Fica `id_externo` = negócio + documento; correção com documento novo no mesmo negócio é um envio novo que cita o anterior (campo `substitui`), hoje não previsto.
4. Tipos de operação do CRM: `contrato_novo`, `aditivo`, `orcamento_venda`, quatro distratos (parcial/total × imediato/cumprindo aviso), `upgrade`, `downgrade`, `troca_tecnologia`, `substituicao`, `teste_gratuito`. Transferência de titularidade NÃO existe lá. Aqui faltam: downgrade, troca de tecnologia, teste gratuito e orçamento de venda; os quatro distratos viram rescisão com `aviso_previo`.
5. Campos novos do JSON, todos opcionais até o CRM conseguir preencher: `termo_relacionado`, `aviso_previo {modo, dias, data_retirada}`, `servico {endereco, contato, janela, local}`, `vendedor`, cadastro completo do cliente, contatos por função, e por linha `modalidade`, `valor_tabela` e `desconto`.
6. Retorno: o CRM quer saber que o termo chegou (com o número do chamado) e acompanhar instalação e ativação. Proposta: primeiro uma consulta `GET /v1/termos/{id_externo}`; aviso ativo para um endereço deles fica para depois. O Proposta só quer o catálogo.

**O que NÃO depende de nós e trava o envio do termo**
- O CRM ainda NÃO envia termo: não há gatilho, pacote (JSON + PDF assinado + anexo), fila nem nova tentativa. Tudo a construir do lado deles.
- O código oficial se perde no meio do caminho: o Proposta manda `ref_code`, o CRM não guarda (só `item_code`) e o PDF não imprime código.
- O CRM não tem, por linha: modalidade, preço de tabela e desconto. Não tem veículo estruturado (chassi, marca, modelo, ano, tipo), nem item por veículo, nem par "sai/entra", nem documento do novo titular.
- Não tem gerador do número do termo (`contract_number` é texto digitado).
- Dados de cada signatário (data, hora, documento) não ficam guardados; precisam ser buscados no ClickSign.
- Rescisão: o termo de lá não explicita aviso pago × cumprido, dias e data de retirada.

**Proposta de ordem (cada passo com a palavra dele)**
1. Fase 1, só o catálogo (os dois já conseguem usar): migração 158, router só no endereço da API, nginx `api.movisat.com.br` sem lista de IPs, script de emitir e revogar chave, `alterado_desde`. Chave de teste para cada um.
2. Fase 2, no papel: versão 1.1 do JSON do termo com os campos do item 5 e os tipos do item 4, testes sem banco, e o documento reenviado aos dois.
3. Fase 3, quando o CRM tiver o envio pronto: prova de ponta a ponta com a Pastelaria Velasco, depois a chave de produção.

**Decisões dele**
1. Número do termo: o CRM não tem de onde ler o próximo. Criamos uma rota nossa de reserva do próximo número (o número precisa estar no PDF antes da assinatura)?
2. Downgrade, troca de tecnologia, teste gratuito e orçamento de venda entram como tipos de operação?
3. Nomes e contatos que ficaram como [Preencher]: responsável técnico de cada sistema e quem administra as chaves.
4. Vendedor do termo: o dono do negócio (`owner`) ou quem fechou (`closer`)?
5. Prazo de guarda dos dados de pessoa física (os dois pediram a decisão da Movisat).

**2ª rodada de perguntas (para o CRM, salvo indicação)**
1. Quando o CRM passa a guardar o `ref_code` do Proposta e a imprimir o código no termo?
2. Previsão para o envio do termo existir (gatilho no documento finalizado, PDF assinado, fila e nova tentativa).
3. Uma amostra real autorizada: um contrato e um aditivo ou distrato, com o PDF final.
4. Proposta: incluir no envio ao CRM a modalidade por linha e o preço de tabela com o desconto.
5. O CRM consegue colher veículo estruturado e dizer qual item vai em qual veículo? E o par "sai/entra" na substituição?
6. Transferência de titularidade: vai existir como tipo, com o documento do novo titular?
7. Distrato: registrar a escolha (aviso pago ou cumprido), os dias e a data de retirada como campos.
8. Cliente novo: endereço completo, inscrição estadual, contato do financeiro e responsável legal passam a ser obrigatórios antes do envio?
9. Local e janela de instalação: onde o CRM vai colher?
10. Confirmam `id_externo` = negócio + documento do ClickSign, e o campo `substitui` para correção?
