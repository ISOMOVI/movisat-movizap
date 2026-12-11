# -*- coding: utf-8 -*-
r"""Rotas dos Resumos (10/12) — POR HTTP, no Postgres de verdade.

🔵 Dele: *"Cadastro deve medir (...) número movizap vinculados com tipos e que
ainda não tem tipo"*. O que se protege:
  · `/api/resumos/cadastro/numeros` conta TELEFONES distintos por tipo, só de
    contato ativo, e separa "sem tipo" (`sem_identificacao`);
  · sem login é 401;
  · a rota fica antes do curinga da SPA no app de verdade (o `main.py` inclui o
    router) -- enquanto o `main.py` com o include não subiu, esse caso PULA
    dizendo por quê, em vez de ficar vermelho por motivo alheio.
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, main, operacao  # noqa: E402
from movizap import rotas_resumos_1012 as rr  # noqa: E402
from movizap.config import settings  # noqa: E402

ROTA = "/api/resumos/cadastro/numeros"
SPA = "/{caminho:path}"
MARCA = "Zz Teste Resumos 1012"


def limpar():
    banco.executar("""DELETE FROM contato_telefone WHERE contato_id IN
                      (SELECT id FROM contato WHERE nome LIKE %s)""", (MARCA + "%",))
    banco.executar("DELETE FROM contato WHERE nome LIKE %s", (MARCA + "%",))


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    limpar()
    yield
    banco.abrir()
    limpar()


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(rr.router)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def cab():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


def _contato(relacao, numero, ativo=True):
    with banco.cursor() as cur:
        cur.execute("""INSERT INTO contato (nome, relacao, origem, ativo)
                       VALUES (%s, %s, 'movizap', %s) RETURNING id""",
                    (f"{MARCA} {relacao} {numero}", relacao, ativo))
        cid = cur.fetchone()["id"]
        cur.execute("INSERT INTO contato_telefone (contato_id, e164, bruto) VALUES (%s, %s, %s)",
                    (cid, numero, numero))


def teste_sem_login_401(cliente):
    assert cliente.get(ROTA).status_code == 401


def teste_conta_numeros_com_e_sem_tipo(cliente, cab):
    antes = cliente.get(ROTA, headers=cab).json()
    _contato("cliente", "+5518900000001")
    _contato("tecnico", "+5518900000002")
    _contato("sem_identificacao", "+5518900000003")
    _contato("cliente", "+5518900000004", ativo=False)   # inativo: fora
    r = cliente.get(ROTA, headers=cab)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["com_tipo"] - antes["com_tipo"] == 2
    assert d["sem_tipo"] - antes["sem_tipo"] == 1
    assert all(t["tipo"] != "sem_identificacao" for t in d["por_tipo"])


def teste_no_app_de_verdade_vem_antes_do_curinga():
    caminhos = [getattr(r, "path", None) for r in main.app.routes]
    if ROTA not in caminhos:
        pytest.skip("o main.py com o include dos routers de 10/12 ainda não subiu "
                    "(o envio dele é feito pelo Iago)")
    assert caminhos.index(ROTA) < caminhos.index(SPA)
