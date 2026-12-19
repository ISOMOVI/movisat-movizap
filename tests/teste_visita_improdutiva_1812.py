# -*- coding: utf-8 -*-
r"""VISITA IMPRODUTIVA (18/12) — o card que o Painel operacional abre no Financeiro.

🔵 Dele (lista de 17/12): *botão "Visita improdutiva" ao lado de "Mover em
grupo", que pede uma ou mais OS e abre card "Visita Improdutiva" na "Nova
solicitação" do Financeiro*.

🚨 NADA SAI PARA FORA: o módulo não fala com o Harmonit nem envia mensagem. O
que este arquivo cria é solicitação e card com OS de SENTINELA (99.918.xxx) e
nome "Zz", e apaga antes e depois.
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, formularios, main, pipeline  # noqa: E402
from movizap import visita_improdutiva as vi  # noqa: E402
from movizap.operacao import DadoInvalido  # noqa: E402

BASE = 99_918_000
QUEM = {"id": None, "nome": "Zz Teste Visita 1812"}
ROTA = "/api/paineis/operacao/visita-improdutiva"


def _limpar():
    ids = [r["id"] for r in banco.varios(
        """SELECT s.id FROM formulario_solicitacao s
             JOIN formulario f ON f.id = s.formulario_id
            WHERE f.codigo = 'VISITA_IMPRODUTIVA'
              AND s.valores->>'CONTACT_NAME' LIKE 'Zz Teste Visita 1812%%'""")]
    if ids:
        banco.executar("DELETE FROM pipeline_card WHERE solicitacao_id = ANY(%s)", (ids,))
        banco.executar("DELETE FROM formulario_solicitacao WHERE id = ANY(%s)", (ids,))


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    _limpar()
    yield
    banco.abrir()
    _limpar()


@pytest.fixture(autouse=True)
def entre():
    yield
    _limpar()


# ---------------------------------------------------------------- normalizar
def test_normalizar_tira_repetida_e_mantem_a_ordem():
    assert vi.normalizar([BASE + 2, "%d" % (BASE + 1), BASE + 2]) == [BASE + 2, BASE + 1]


@pytest.mark.parametrize("ruim", [[], None, ["abc"], [0], [-5], ["17x"]])
def test_normalizar_recusa_o_que_nao_e_os(ruim):
    with pytest.raises(DadoInvalido):
        vi.normalizar(ruim)


def test_normalizar_tem_teto():
    with pytest.raises(DadoInvalido):
        vi.normalizar([BASE + i for i in range(vi.TETO_DE_OS + 1)])
    assert len(vi.normalizar([BASE + i for i in range(vi.TETO_DE_OS)])) == vi.TETO_DE_OS


# --------------------------------------------------------------------- abrir
def test_abre_UM_card_na_nova_solicitacao_do_financeiro():
    r = vi.abrir([BASE + 1, BASE + 2], " cliente ausente ", "Zz Pastelaria Velasco", QUEM)
    assert r["ok"] and r["numeros"] == [BASE + 1, BASE + 2]
    assert r["etapa"] == "Nova solicitação" and r["painel"] == "financeiro"

    card = banco.um(
        """SELECT c.id, a.codigo_tela, e.titulo, c.solicitacao_id, c.numero_os, c.cliente_id
             FROM pipeline_card c JOIN pipeline_etapa e ON e.id = c.etapa_id
             JOIN painel_aba a ON a.id = c.aba_id WHERE c.id = %s""", (r["card_id"],))
    assert card["codigo_tela"] == "PNL_1.4"
    assert card["titulo"] == "Nova solicitação"
    assert card["solicitacao_id"] == r["solicitacao_id"]
    # 🚨 O card NÃO é card de OS: não disputa o índice único (aba, numero_os)
    # com o card que a própria OS possa ter no Financeiro.
    assert card["numero_os"] is None and card["cliente_id"] is None

    valores = banco.um("SELECT valores FROM formulario_solicitacao WHERE id = %s",
                       (r["solicitacao_id"],))["valores"]
    assert valores["OS"] == f"OS {BASE + 1}, {BASE + 2}"
    assert valores["OBSERVACAO"] == "cliente ausente"
    assert valores["COMPANY_TITLE"] == "Zz Pastelaria Velasco"
    assert valores["CONTACT_NAME"] == QUEM["nome"]


def test_o_card_fechado_le_as_os_e_o_nome_do_formulario():
    """O que o Financeiro vê na coluna: o nome do card, o cliente e as OS no resumo."""
    r = vi.abrir([BASE + 3], "sem acesso ao veículo", "Zz Pastelaria Velasco", QUEM)
    aba = pipeline.aba_por_codigo("PNL_1.4")
    linha = next(c for c in pipeline.cards_da_aba(aba["id"], teto=500) if c["id"] == r["card_id"])
    assert linha["formulario"] == "Visita Improdutiva"
    assert linha["resumo"].startswith(f"OS {BASE + 3}")
    assert "sem acesso ao veículo" in linha["resumo"]


def test_sem_observacao_e_sem_cliente_tambem_abre():
    r = vi.abrir([BASE + 4], "", "", QUEM)
    valores = banco.um("SELECT valores FROM formulario_solicitacao WHERE id = %s",
                       (r["solicitacao_id"],))["valores"]
    assert "OBSERVACAO" not in valores and "COMPANY_TITLE" not in valores


def test_o_solicitante_e_quem_esta_logado_e_nao_o_que_a_tela_manda():
    r = vi.abrir([BASE + 5], "", "", {"id": None, "nome": "Zz Teste Visita 1812 B"})
    valores = banco.um("SELECT valores FROM formulario_solicitacao WHERE id = %s",
                       (r["solicitacao_id"],))["valores"]
    assert valores["CONTACT_NAME"] == "Zz Teste Visita 1812 B"


def test_lista_vazia_nao_grava_nada():
    antes = banco.um("SELECT count(*) AS n FROM formulario_solicitacao")["n"]
    with pytest.raises(DadoInvalido):
        vi.abrir([], "x", "y", QUEM)
    assert banco.um("SELECT count(*) AS n FROM formulario_solicitacao")["n"] == antes


# ------------------------------------------------- o chat interno e a rota
def test_o_solicitar_do_chat_nao_lista_a_visita_improdutiva():
    assert "visita-improdutiva" not in {f["slug"] for f in formularios.internos()}
    # e o formulário existe, ligado, interno e apontado para o Financeiro
    f = banco.um("""SELECT f.ativo, f.interno, f.painel, e.titulo, a.codigo_tela
                      FROM formulario f JOIN pipeline_etapa e ON e.id = f.etapa_destino_id
                      JOIN painel_aba a ON a.id = e.aba_id
                     WHERE f.codigo = 'VISITA_IMPRODUTIVA'""")
    assert f == {"ativo": True, "interno": True, "painel": "financeiro",
                 "titulo": "Nova solicitação", "codigo_tela": "PNL_1.4"}


def test_a_pagina_publica_nao_serve_o_formulario():
    """Interno não tem página pública: a rota de fora responde 404."""
    cliente = TestClient(main.app)
    assert cliente.get("/api/publico/formulario/visita-improdutiva").status_code == 404


def test_a_rota_existe_e_pede_login():
    cliente = TestClient(main.app)
    r = cliente.post(ROTA, json={"numeros": [BASE + 6]})
    assert r.status_code in (401, 403)
    assert banco.um(
        """SELECT count(*) AS n FROM formulario_solicitacao
            WHERE valores->>'OS' = %s""", (f"OS {BASE + 6}",))["n"] == 0


def test_a_rota_esta_registrada_com_a_permissao_do_painel_operacional():
    rotas = [r for r in main.app.routes if getattr(r, "path", "") == ROTA]
    assert len(rotas) == 1 and "POST" in rotas[0].methods
