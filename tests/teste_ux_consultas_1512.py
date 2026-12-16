# -*- coding: utf-8 -*-
r"""Bloco D de UX: um pedido no lugar de cada par das consultas automáticas (15/12) — POR HTTP, no app de verdade.

📏 Em 7 dias a Caixa pediu `/api/conversas` e `/api/conversas/resumo` sempre em par (55 mil
de cada) e o menu pediu `/api/chat/nao-lidas` e `/api/chat/mencoes` sempre em par (51,8 mil).

O que se protege:
  · `/api/conversas?com_resumo=1` devolve a MESMA lista e o MESMO resumo das duas rotas, juntos;
  · sem o parâmetro a resposta continua sendo a lista pura (a tela antiga aberta não quebra);
  · `/api/chat/pendentes` devolve a mesma conta de `/api/chat/nao-lidas` e as mesmas salas
    de `/api/chat/mencoes`; as duas antigas continuam existindo;
  · os filtros da lista valem igual com `com_resumo=1`;
  · sem login é 401; a rota nova vem antes do curinga da SPA e antes de `/api/chat/salas/{id}`.

Só leitura: nenhuma linha é criada (a lista carimba a presença de quem pede, como sempre fez).
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, main  # noqa: E402
from movizap.config import settings  # noqa: E402

SPA = "/{caminho:path}"


@pytest.fixture(scope="module")
def cliente():
    with TestClient(main.app) as c:
        yield c


@pytest.fixture(scope="module")
def cab():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


def test_sem_login_e_401(cliente):
    assert cliente.get("/api/conversas", params={"com_resumo": 1}).status_code == 401
    assert cliente.get("/api/chat/pendentes").status_code == 401


def test_lista_e_resumo_juntos_sao_os_mesmos_das_duas_rotas(cliente, cab):
    junto = cliente.get("/api/conversas", params={"com_resumo": 1}, headers=cab)
    assert junto.status_code == 200, junto.text
    d = junto.json()
    assert set(d) == {"conversas", "resumo"}
    lista = cliente.get("/api/conversas", headers=cab).json()
    resumo = cliente.get("/api/conversas/resumo", headers=cab).json()
    assert isinstance(lista, list), "sem o parâmetro a resposta continua sendo a lista pura"
    assert [c["id"] for c in d["conversas"]] == [c["id"] for c in lista]
    assert set(d["resumo"]) == set(resumo)
    if lista:
        assert set(d["conversas"][0]) == set(lista[0]), "cada linha tem os mesmos campos nas duas formas"
        assert "silenciada" in d["conversas"][0]


def test_os_filtros_valem_igual_com_o_resumo_junto(cliente, cab):
    for filtro in ({"sem_dono": "true"}, {"minhas": "true"}, {"escopo": "grupos"}, {"busca": "zzz-nao-existe-1512"}):
        pura = cliente.get("/api/conversas", params=filtro, headers=cab).json()
        junta = cliente.get("/api/conversas", params={**filtro, "com_resumo": 1}, headers=cab).json()
        assert [c["id"] for c in junta["conversas"]] == [c["id"] for c in pura], filtro


def test_pendentes_do_chat_e_a_mesma_conta_das_duas_rotas(cliente, cab):
    r = cliente.get("/api/chat/pendentes", headers=cab)
    assert r.status_code == 200, r.text
    d = r.json()
    assert set(d) == {"nao_lidas", "mencoes"} and isinstance(d["mencoes"], list)
    antiga = cliente.get("/api/chat/nao-lidas", headers=cab)
    assert antiga.status_code == 200 and antiga.json()["nao_lidas"] == d["nao_lidas"]
    mencoes = cliente.get("/api/chat/mencoes", headers=cab)
    if mencoes.status_code == 200:
        assert mencoes.json() == d["mencoes"]
    else:
        # conta sem vínculo de atendimento: a antiga recusa (409) e a nova devolve vazio
        assert mencoes.status_code == 409 and d == {"nao_lidas": 0, "mencoes": []}


def test_a_rota_nova_vem_antes_dos_curingas_e_as_antigas_ficam():
    caminhos = [getattr(r, "path", None) for r in main.app.routes]
    for p in ("/api/chat/pendentes", "/api/chat/nao-lidas", "/api/chat/mencoes", "/api/conversas", "/api/conversas/resumo"):
        assert p in caminhos and caminhos.index(p) < caminhos.index(SPA), p
    assert caminhos.index("/api/chat/pendentes") < caminhos.index("/api/chat/salas/{sala_id}")
    assert caminhos.index("/api/conversas/resumo") < caminhos.index("/api/conversas/{conversa_id}")
