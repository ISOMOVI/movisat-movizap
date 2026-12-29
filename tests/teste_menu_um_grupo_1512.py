# -*- coding: utf-8 -*-
r"""Menu lateral com um grupo aberto por vez, por pessoa (15/12) — POR HTTP, no app de verdade.

🔵 Dele, 15/12: *"somente 1 menu aberto na aba lateral do movizap ... mas coloque
interruptor nas configurações"* · *"o interruptor entra em minha conta, cada um gere o seu"*.

O que se protege: nasce LIGADO; cada pessoa grava o seu e a outra não muda; sem login é
401; as rotas vêm antes do curinga da SPA. O valor original de quem o teste usa é devolvido.
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, main, preferencia  # noqa: E402
from movizap.config import settings  # noqa: E402

SPA = "/{caminho:path}"


@pytest.fixture(scope="module")
def cliente():
    with TestClient(main.app) as c:
        yield c


@pytest.fixture(scope="module")
def cab():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


@pytest.fixture
def original(cliente, cab):
    """Guarda e devolve a preferência REAL da conta usada no teste."""
    banco.abrir()
    antes = banco.varios("SELECT atendente_id, valor FROM preferencia_atendente WHERE chave = %s", (preferencia.CHAVE_MENU_UM_GRUPO,))
    yield
    banco.executar("DELETE FROM preferencia_atendente WHERE chave = %s", (preferencia.CHAVE_MENU_UM_GRUPO,))
    for a in antes:
        banco.executar("INSERT INTO preferencia_atendente (atendente_id, chave, valor) VALUES (%s, %s, %s)",
                       (a["atendente_id"], preferencia.CHAVE_MENU_UM_GRUPO, a["valor"]))


def test_sem_login_e_401(cliente):
    assert cliente.get("/api/eu/menu").status_code == 401
    assert cliente.put("/api/eu/menu-um-grupo", json={"ligado": False}).status_code == 401


def test_nasce_ligado_e_cada_um_grava_o_seu(cliente, cab, original):
    banco.executar("DELETE FROM preferencia_atendente WHERE chave = %s", (preferencia.CHAVE_MENU_UM_GRUPO,))
    assert cliente.get("/api/eu/menu", headers=cab).json()["um_grupo"] is True      # 28/12: a resposta ganhou "atalhos"
    r = cliente.put("/api/eu/menu-um-grupo", json={"ligado": False}, headers=cab)
    if r.status_code == 400:
        pytest.skip("a conta de teste não está vinculada a um atendente")
    assert r.status_code == 200 and r.json() == {"ok": True, "um_grupo": False}
    assert cliente.get("/api/eu/menu", headers=cab).json()["um_grupo"] is False
    quem = banco.um("SELECT atendente_id FROM preferencia_atendente WHERE chave = %s", (preferencia.CHAVE_MENU_UM_GRUPO,))["atendente_id"]
    outro = banco.um("SELECT id FROM atendente WHERE id <> %s ORDER BY id LIMIT 1", (quem,))["id"]
    assert preferencia.menu_um_grupo(outro) is True, "a preferência de um não muda a do outro"
    assert cliente.put("/api/eu/menu-um-grupo", json={"ligado": True}, headers=cab).json()["um_grupo"] is True
    assert preferencia.menu_um_grupo(None) is True


def test_as_rotas_vem_antes_do_curinga_da_spa():
    caminhos = [getattr(r, "path", None) for r in main.app.routes]
    for p in ("/api/eu/menu", "/api/eu/menu-um-grupo"):
        assert p in caminhos and caminhos.index(p) < caminhos.index(SPA), p
