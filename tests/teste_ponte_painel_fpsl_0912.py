"""A passagem `/api/fpsl/...` (09/12/2026): as telas do Financeiro, Contratual
e Cadastro migradas falam com as MESMAS rotas do painel FPSL, pela ponte.

🔵 Dele, 09/12: *"escrita já"*. 🚨 Lista FECHADA de caminhos, e cada caminho
exige a tela dele no MoviZap; o nome de quem age segue para o FPSL como autor.
Escrito ANTES do código (M17.1). O FPSL aqui é um duplo na BORDA (o `httpx`).
"""
import sys
from pathlib import Path
from urllib.parse import unquote

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, main, ponte_painel_fpsl as pp  # noqa: E402
from movizap.config import settings  # noqa: E402

LOGIN = "teste_ponte_painel"


class Resposta:
    def __init__(self, status=200, corpo=b'{"ok": true}', tipo="application/json", extra=None):
        self.status_code = status
        self.content = corpo
        self.headers = {"content-type": tipo, **(extra or {})}


@pytest.fixture(scope="module")
def cliente():
    banco.abrir()
    banco.executar("DELETE FROM atendente WHERE login = %s", (LOGIN,))
    banco.executar(
        "INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) "
        "VALUES ('Teste Ponte', %s, %s, 'x', 'atendimento', true)", (LOGIN, LOGIN + "@movisat.com.br"))
    with TestClient(main.app) as c:
        yield c
    banco.abrir()
    banco.executar("DELETE FROM atendente WHERE login = %s", (LOGIN,))


@pytest.fixture()
def pedidos(monkeypatch):
    feitos = []

    def falso(metodo, url, **kw):
        feitos.append({"metodo": metodo, "url": url, **kw})
        return Resposta()

    monkeypatch.setattr(pp.httpx, "request", falso)
    return feitos


def owner():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


def test_sem_login_e_401(cliente, pedidos):
    assert cliente.get("/api/fpsl/receita/topo").status_code == 401
    assert pedidos == []


def test_sem_a_tela_e_403_e_nada_sai(cliente, pedidos):
    r = cliente.get("/api/fpsl/receita/topo",
                    headers={"Authorization": f"Bearer {auth.criar_token(LOGIN)}"})
    assert r.status_code == 403
    assert pedidos == []


def test_caminho_fora_da_lista_e_404(cliente, pedidos):
    r = cliente.get("/api/fpsl/usuarios", headers=owner())
    assert r.status_code == 404
    assert pedidos == []


def test_toda_tela_migrada_tem_caminho_e_existe_no_registro():
    from movizap import telas
    codigos = {c for cods in pp.CAMINHOS.values() for c in cods}
    for c in codigos:
        assert telas.por_codigo(c)["permissao"] == "owner", c


def test_leitura_segue_com_chave_query_e_quem_age(cliente, pedidos):
    r = cliente.get("/api/fpsl/car/clientes?competencia=2026-12&x=1", headers=owner())
    assert r.status_code == 200, r.text
    p = pedidos[0]
    assert p["metodo"] == "GET"
    assert p["url"].endswith("/painel/api/car/clientes?competencia=2026-12&x=1")
    assert p["headers"]["X-Ponte-Key"] == settings.ponte_fpsl_segredo
    assert unquote(p["headers"]["X-Ponte-Usuario"]).strip()


def test_escrita_segue_com_o_corpo_e_o_tipo(cliente, pedidos):
    r = cliente.post("/api/fpsl/car/gerar/fechamento/7/recebido", headers=owner(),
                     json={"cnpj": "1", "recebido": True})
    assert r.status_code == 200
    p = pedidos[0]
    assert p["metodo"] == "POST"
    assert b'"recebido"' in p["content"]
    assert p["headers"]["Content-Type"].startswith("application/json")


def test_resposta_do_fpsl_volta_com_status_e_anexo(cliente, monkeypatch):
    monkeypatch.setattr(pp.httpx, "request", lambda *a, **k: Resposta(
        422, b'{"detail": "recusado"}', extra={"content-disposition": "attachment; filename=x.csv"}))
    r = cliente.get("/api/fpsl/car/gerar/csv", headers=owner())
    assert r.status_code == 422
    assert r.json()["detail"] == "recusado"
    assert "x.csv" in r.headers.get("content-disposition", "")
