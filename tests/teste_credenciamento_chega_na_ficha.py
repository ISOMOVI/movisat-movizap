# -*- coding: utf-8 -*-
r"""O CREDENCIAMENTO CHEGA NA FICHA DO TÉCNICO — 02/12/2026.

🔵 Retorno da Erika, por ele: *"o formulário de credenciamento está só
vinculando os valores dos serviços, o restante nao tá salvando na ficha do
técnico"*. E ele, em seguida: *"o campo de dados de pagamento tbm notei que não
estão unindo via form, e é importante para o fechamento dos técnicos"*. Depois:
*"1 ok arrume"*.

📏 **O QUE FOI MEDIDO ANTES DE MEXER, e desmontou a hipótese de "campo
quebrado":** 290 fichas · **0** com `solicitacao_id` · **0** com
`pagamento_dados` · **0** com `pagamento_forma` · **23** técnicos **com preço**
(os pagáveis) e nenhum com dados de pagamento · e as **2 de 2** solicitações do
`CREDENCIAMENTO` com **`contato_id` nulo**.

🚨 **A CAUSA ERA UMA SÓ, e não um campo:** o formulário tem
`busca_cliente = false` — ele não resolve cliente, porque quem preenche é
técnico **novo**. Sem `contato_id`, a tela não desenhava o botão *"Conferir e
credenciar"* (`v-if="podeEscrever && c.contato_id"`), e **não havia caminho** do
formulário até a ficha. ⚠️ A sugestão sempre funcionou: 21 campos, com
`pagamento_dados` e `pagamento_forma` preenchidos. Ela era **inalcançável**.

⚠️ **E os preços que a Erika via salvando são outro mecanismo:** rota própria
(`PUT /api/tecnicos/{id}/precos`), digitados à mão. 📏 As 290 fichas foram
preenchidas em **01/12** e as duas primeiras solicitações chegaram em **02/12**.
Eram **dois mecanismos**, nunca um pela metade.

🚨 **O QUE ESTE ARQUIVO PRENDE:**

1. o candidato **com CNPJ conhecido** vem com o contato e **com a procedência**;
2. o casamento **grava** o `contato_id` na solicitação (senão o candidato volta
   a aparecer para sempre);
3. o técnico **novo** ganha contato criado — `relacao = 'tecnico'`,
   `origem = 'movizap'`, `cliente_id` **nulo**;
4. 🚨 **idempotente**: dois cliques não criam dois contatos;
5. 🚨 a porta é a de **escrita** (`TEC_1.2`), porque isto cria linha em
   `contato` a partir de formulário público;
6. ⚠️ e a sugestão traz os campos de **pagamento** — o que ele apontou.

⚠️ Escreve em produção e desfaz o que criou.

Roda:  venv/bin/python -m pytest tests/teste_credenciamento_chega_na_ficha.py
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

pytest.importorskip("psycopg")

from movizap import auth, banco, tecnico_ficha, telas  # noqa: E402
from movizap.config import settings  # noqa: E402
from movizap.operacao import DadoInvalido  # noqa: E402

ENV = RAIZ / ".env"
pytestmark = pytest.mark.skipif(
    not ENV.exists() or "MOVIZAP_DB_SENHA" not in ENV.read_text(encoding="utf-8"),
    reason="banco nao configurado no .env")

ROTA = "/api/tecnicos/da-solicitacao/{}/contato"


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    yield


@pytest.fixture(scope="module")
def cliente():
    from fastapi.testclient import TestClient
    from movizap import main as app_main
    return TestClient(app_main.app)


@pytest.fixture(scope="module")
def cab():
    return {"Authorization": "Bearer " + auth.criar_token(settings.admin_login)}


@pytest.fixture
def quem_pode(monkeypatch):
    estado = {"permitidas": set()}
    monkeypatch.setattr(telas, "pode_acessar",
                        lambda u, c: c in estado["permitidas"])
    return estado


def _formulario_id():
    linha = banco.um("SELECT id FROM formulario WHERE codigo = %s",
                     (tecnico_ficha.CODIGO_DO_FORMULARIO,))
    if not linha:
        pytest.skip("o formulario CREDENCIAMENTO nao esta neste banco")
    return linha["id"]


@pytest.fixture
def solicitacao_nova():
    """Uma solicitação de credenciamento de um CNPJ que NÃO existe na base.

    🚨 CNPJ inventado e conferido como inexistente: se eu reusasse um real, o
    caso do técnico novo mediria o caminho do casamento.
    """
    fid = _formulario_id()
    cnpj = "99888777000166"
    if banco.um("SELECT 1 FROM tecnico_ficha WHERE cnpj = %s", (cnpj,)):
        pytest.skip("o CNPJ de teste passou a existir na base")
    de_para = tecnico_ficha._por_nosso_nome(fid)
    valores = {
        de_para.get("cnpj", "cnpj"): cnpj,
        de_para.get("nome-da-empresa-fantasia", "x"): "zz Oficina de Teste",
        de_para.get("e-mail", "y"): "zz@teste.invalido",
    }
    import json
    linha = banco.um(
        """INSERT INTO formulario_solicitacao (formulario_id, valores, estado)
           VALUES (%s, %s, 'nova') RETURNING id""", (fid, json.dumps(valores)))
    yield linha["id"]
    criado = banco.um("""SELECT contato_id FROM formulario_solicitacao
                          WHERE id = %s""", (linha["id"],))
    banco.executar("DELETE FROM formulario_solicitacao WHERE id = %s",
                   (linha["id"],))
    if criado and criado["contato_id"]:
        banco.executar("DELETE FROM tecnico_ficha WHERE contato_id = %s",
                       (criado["contato_id"],))
        banco.executar("DELETE FROM contato WHERE id = %s",
                       (criado["contato_id"],))


# ============================================================================
# 1 — O CANDIDATO JÁ VEM COM O CONTATO, quando o CNPJ é conhecido
# ============================================================================
def test_o_candidato_traz_o_contato_e_a_PROCEDENCIA():
    """🔴 VERMELHO ANTES: `contato_id` vinha nulo em 2 de 2, e a lista dizia
    *"sem contato ligado"*.

    🚨 **E a procedência vai junto.** Dizer *de onde* saiu aquele contato é o
    que permite desconfiar antes de credenciar o técnico errado — um id sozinho
    não se confere.
    """
    c = tecnico_ficha.candidatos()
    if not c.get("itens"):
        pytest.skip("nenhum credenciamento recebido")
    com_contato = [i for i in c["itens"] if i.get("contato_id")]
    assert com_contato, "nenhum candidato casou com contato algum"
    for i in com_contato:
        assert i.get("casado_por"), i
        # ⚠️ E o contato existe de verdade: id órfão é pior que nulo.
        assert banco.um("SELECT 1 FROM contato WHERE id = %s",
                        (i["contato_id"],)), i


def test_o_casamento_por_cnpj_aponta_a_ficha_DAQUELE_cnpj():
    """⚠️ A conferência que importa: o contato oferecido tem ficha com o MESMO
    CNPJ da solicitação. Casar por nome ou por cidade acertaria às vezes."""
    for i in tecnico_ficha.candidatos().get("itens") or []:
        if i.get("casado_por") != "CNPJ da ficha":
            continue
        cnpj = tecnico_ficha._so_digitos(i["resumo"].get("cnpj"))
        ficha = banco.um("SELECT cnpj FROM tecnico_ficha WHERE contato_id = %s",
                         (i["contato_id"],))
        assert ficha and ficha["cnpj"] == cnpj, (i, ficha)


# ============================================================================
# 2 — RESOLVER GRAVA, e é o que tira o candidato da fila
# ============================================================================
def test_resolver_grava_o_contato_na_solicitacao(solicitacao_nova):
    """🚨 Sem gravar, o candidato volta a aparecer **para sempre**: a lista é
    *"solicitações que ainda não têm ficha"*, e a ficha nasce pelo contato."""
    r = tecnico_ficha.resolver_contato(solicitacao_nova, atendente_id=None)
    assert r["contato_id"]
    gravado = banco.um("""SELECT contato_id FROM formulario_solicitacao
                           WHERE id = %s""", (solicitacao_nova,))
    assert gravado["contato_id"] == r["contato_id"]


def test_tecnico_novo_ganha_contato_criado_com_a_marca_certa(solicitacao_nova):
    """🔵 *"1 ok arrume"* — e este é o caminho que **escreve** no cadastro.

    ⚠️ `cliente_id` NULO: técnico não é cliente, e pendurá-lo num cliente por
    causa do CNPJ inventaria vínculo comercial que ninguém afirmou.
    """
    r = tecnico_ficha.resolver_contato(solicitacao_nova, atendente_id=None)
    assert r["criado"] is True, r
    c = banco.um("""SELECT nome, relacao, origem, cliente_id, ativo
                      FROM contato WHERE id = %s""", (r["contato_id"],))
    assert c["relacao"] == "tecnico"
    assert c["origem"] == "movizap"
    assert c["cliente_id"] is None
    assert c["ativo"] is True
    assert c["nome"] == "zz Oficina de Teste"


def test_o_nome_NAO_vem_no_formato_herdado(solicitacao_nova):
    """⚠️ 287 dos 303 contatos de técnico trazem `Nome | Cidade - UF`.

    Aquilo é herança de importação e serve como **sugestão a conferir**
    (decisão de 04/11). Montá-lo aqui faria o formulário público criar nome num
    formato que ninguém revisou — e cidade e UF vão para as COLUNAS da ficha,
    que é onde o KM as lê.
    """
    r = tecnico_ficha.resolver_contato(solicitacao_nova, atendente_id=None)
    nome = banco.um("SELECT nome FROM contato WHERE id = %s",
                    (r["contato_id"],))["nome"]
    assert "|" not in nome, nome


def test_dois_cliques_nao_criam_dois_contatos(solicitacao_nova):
    """🚨 Regra 4. O botão fica numa tela de uso diário."""
    a = tecnico_ficha.resolver_contato(solicitacao_nova, atendente_id=None)
    b = tecnico_ficha.resolver_contato(solicitacao_nova, atendente_id=None)
    assert a["contato_id"] == b["contato_id"]
    assert b["criado"] is False
    n = banco.um("""SELECT count(*) n FROM contato
                     WHERE nome = 'zz Oficina de Teste'""")
    assert n["n"] == 1, "criou %s contatos" % n["n"]


def test_solicitacao_de_outro_formulario_e_recusada():
    """⚠️ A rota é do credenciamento. Sem a recusa, ela criaria contato de
    técnico a partir de um formulário de cliente."""
    outra = banco.um(
        """SELECT s.id FROM formulario_solicitacao s
             JOIN formulario f ON f.id = s.formulario_id
            WHERE f.codigo <> %s ORDER BY s.id DESC LIMIT 1""",
        (tecnico_ficha.CODIGO_DO_FORMULARIO,))
    if not outra:
        pytest.skip("nenhuma solicitacao de outro formulario")
    with pytest.raises(DadoInvalido):
        tecnico_ficha.resolver_contato(outra["id"], atendente_id=None)


# ============================================================================
# 3 — A PORTA: é a chave de ESCRITA
# ============================================================================
def test_a_rota_pede_a_TEC_1_2_e_nao_a_de_leitura(cliente, cab, quem_pode,
                                                  solicitacao_nova):
    """🚨 Esta rota **cria linha em `contato`** a partir de formulário público.

    É a única porta nova para dentro do cadastro, e ela não fica atrás da
    permissão de leitura do menu (`TEC_1.1`, que os 9 atendentes têm).
    """
    quem_pode["permitidas"] = {"TEC_1.1"}
    r = cliente.post(ROTA.format(solicitacao_nova), headers=cab)
    assert r.status_code == 403, r.text[:200]

    quem_pode["permitidas"] = {"TEC_1.2"}
    r = cliente.post(ROTA.format(solicitacao_nova), headers=cab)
    assert r.status_code == 201, r.text[:300]
    assert r.json()["contato_id"]


def test_sem_token_e_401(cliente, solicitacao_nova):
    assert cliente.post(ROTA.format(solicitacao_nova)).status_code == 401


# ============================================================================
# 4 — O QUE ELE APONTOU: os campos de pagamento chegam na sugestão
# ============================================================================
def test_a_sugestao_traz_os_dados_de_PAGAMENTO():
    """🔵 *"o campo de dados de pagamento tbm notei que não estão unindo via
    form, e é importante para o fechamento dos técnicos"*.

    📏 O formulário pergunta os dois, **os dois obrigatórios**: *"Dados para
    pagamento (chave PIX, ou banco, agência e conta)"* e *"Forma de
    pagamento"*. O dado chegou e está guardado — faltava o caminho.
    """
    itens = tecnico_ficha.candidatos().get("itens") or []
    if not itens:
        pytest.skip("nenhum credenciamento recebido")
    achou = False
    for i in itens:
        s = tecnico_ficha.sugestao_da_solicitacao(i["id"]).get("sugestao") or {}
        if s.get("pagamento_dados"):
            achou = True
            # ⚠️ As duas metades: o dado livre e a FORMA, que é lista com CHECK.
            assert s.get("pagamento_forma"), s
    assert achou, ("nenhuma solicitacao traz pagamento_dados na sugestao -- "
                   "o campo e obrigatorio no formulario")


def test_as_colunas_de_pagamento_sao_gravaveis_pela_ficha():
    """🚨 Campo novo não entra sozinho: quem devolve → quem grava → quem lê.

    Se `pagamento_dados` não estiver entre os campos que a ficha grava, a
    sugestão o mostra, a pessoa salva, e ele é **descartado em silêncio**.
    """
    graváveis = set(tecnico_ficha.CAMPOS)
    assert {"pagamento_dados", "pagamento_forma"} <= graváveis
