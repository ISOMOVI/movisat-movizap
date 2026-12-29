# -*- coding: utf-8 -*-
r"""Os 3 atalhos do grupo Início (28/12) e a conta do chat interno para o toque — POR HTTP.

🔵 Dele, 28/12: *"vamos permitir criar mais 3 itens de atalho ali, que poderão ser escolhidos
com base na árvore do menu lateral ... itens da configuração não aparecem na árvore ... a árvore
pode ligar com os dados de telas e permissões para não ter a mais ou a menos, sem gerar
contrarregra"* · *"ao chegar mensagem interna, notificação com som, como do whatsapp externo"*.

O que se protege: nasce vazio; grava e relê; só entra tela que a pessoa alcança, fora o Início, a
Configuração e rota com parâmetro; a mesma tela não ocupa dois lugares; no máximo 3; sem login é
401; a rota vem antes do curinga da SPA; e `/api/eu/notificacoes` devolve `chat_nao_lidas`.
A preferência REAL da conta usada no teste é devolvida no fim.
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
VAZIO = [None, None, None]


@pytest.fixture(scope="module")
def cliente():
    with TestClient(main.app) as c:
        yield c


@pytest.fixture(scope="module")
def cab():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


@pytest.fixture
def original():
    """Guarda e devolve os atalhos REAIS (de todo mundo: o teste só grava na conta dele)."""
    banco.abrir()
    antes = banco.varios("SELECT atendente_id, valor FROM preferencia_atendente WHERE chave = %s", (preferencia.CHAVE_MENU_ATALHOS,))
    yield
    banco.executar("DELETE FROM preferencia_atendente WHERE chave = %s", (preferencia.CHAVE_MENU_ATALHOS,))
    for a in antes:
        banco.executar("INSERT INTO preferencia_atendente (atendente_id, chave, valor) VALUES (%s, %s, %s)",
                       (a["atendente_id"], preferencia.CHAVE_MENU_ATALHOS, a["valor"]))


def test_sem_login_e_401(cliente):
    assert cliente.put("/api/eu/menu-atalhos", json={"atalhos": []}).status_code == 401


def test_nasce_vazio_grava_rele_e_tira(cliente, cab, original):
    banco.executar("DELETE FROM preferencia_atendente WHERE chave = %s", (preferencia.CHAVE_MENU_ATALHOS,))
    assert cliente.get("/api/eu/menu", headers=cab).json()["atalhos"] == VAZIO
    r = cliente.put("/api/eu/menu-atalhos", json={"atalhos": ["ATD_1.1", None, "OPE_1.1"]}, headers=cab)
    if r.status_code == 400 and "vinculada" in r.text:
        pytest.skip("a conta de teste não está vinculada a um atendente")
    assert r.status_code == 200 and r.json() == {"ok": True, "atalhos": ["ATD_1.1", None, "OPE_1.1"]}, r.text
    assert cliente.get("/api/eu/menu", headers=cab).json()["atalhos"] == ["ATD_1.1", None, "OPE_1.1"]
    quem = banco.um("SELECT atendente_id FROM preferencia_atendente WHERE chave = %s", (preferencia.CHAVE_MENU_ATALHOS,))["atendente_id"]
    outro = banco.um("SELECT id FROM atendente WHERE id <> %s ORDER BY id LIMIT 1", (quem,))["id"]
    assert preferencia.menu_atalhos(outro) == VAZIO, "o atalho de um não muda o do outro"
    assert cliente.put("/api/eu/menu-atalhos", json={"atalhos": [None, None, None]}, headers=cab).json()["atalhos"] == VAZIO
    assert cliente.put("/api/eu/menu-atalhos", json={"atalhos": ["ATD_6.1"]}, headers=cab).json()["atalhos"] == ["ATD_6.1", None, None]


@pytest.mark.parametrize("codigo", ["CFG_0.1", "CFG_7.1", "CFG_10.1", "INI_1.1", "ATD_1.2", "NAO_EXISTE"])
def test_so_entra_tela_do_menu_da_pessoa_fora_inicio_e_configuracao(cliente, cab, original, codigo):
    r = cliente.put("/api/eu/menu-atalhos", json={"atalhos": [codigo]}, headers=cab)
    if r.status_code == 400 and "vinculada" in r.text:
        pytest.skip("a conta de teste não está vinculada a um atendente")
    assert r.status_code == 400 and "não está no seu menu" in r.json()["detail"], (codigo, r.text)


def test_a_mesma_tela_nao_ocupa_dois_lugares_e_o_teto_e_3(cliente, cab, original):
    r = cliente.put("/api/eu/menu-atalhos", json={"atalhos": ["ATD_1.1", "ATD_1.1"]}, headers=cab)
    if r.status_code == 400 and "vinculada" in r.text:
        pytest.skip("a conta de teste não está vinculada a um atendente")
    assert r.status_code == 400 and "outro atalho" in r.json()["detail"]
    assert cliente.put("/api/eu/menu-atalhos", json={"atalhos": ["ATD_1.1", "ATD_6.1", "OPE_1.1", "EML_1.1"]}, headers=cab).status_code == 422


def test_atalho_de_tela_que_a_pessoa_deixou_de_alcancar_volta_vazio(cliente, cab, original):
    eu = banco.um("SELECT id FROM atendente WHERE login = %s", (settings.admin_login,))
    if not eu:
        pytest.skip("a conta de teste não está vinculada a um atendente")
    preferencia.definir_menu_atalhos(eu["id"], ["ATD_1.1", "TELA_QUE_SAIU", "CFG_7.1"])
    assert cliente.get("/api/eu/menu", headers=cab).json()["atalhos"] == ["ATD_1.1", None, None]


def test_valor_torto_no_banco_nao_quebra_o_menu(original):
    eu = banco.um("SELECT id FROM atendente ORDER BY id LIMIT 1")["id"]
    for torto in ("isto não é json", '{"a": 1}', '[1, "", "ATD_1.1", "x", "y"]'):
        preferencia._gravar(eu, preferencia.CHAVE_MENU_ATALHOS, torto)
        lido = preferencia.menu_atalhos(eu)
        assert len(lido) == 3 and all(c is None or isinstance(c, str) for c in lido), (torto, lido)
    assert preferencia.menu_atalhos(None) == VAZIO


def test_a_rota_vem_antes_do_curinga_da_spa():
    caminhos = [getattr(r, "path", None) for r in main.app.routes]
    assert "/api/eu/menu-atalhos" in caminhos and caminhos.index("/api/eu/menu-atalhos") < caminhos.index(SPA)


def test_notificacoes_trazem_a_conta_do_chat_interno(cliente, cab):
    r = cliente.get("/api/eu/notificacoes", headers=cab).json()
    if "abas" in r and "tom" in r and "chat_nao_lidas" not in r and r.get("ativa") is False and r.get("assumidas") == []:
        pytest.skip("a conta de teste não está vinculada a um atendente")
    assert isinstance(r["chat_nao_lidas"], int) and r["chat_nao_lidas"] >= 0
