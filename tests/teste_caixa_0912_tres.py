"""09/12, dele: (2) "Encerrar para todos" só na aba Time, com registro de quem
encerrou; (3) silenciar GRUPOS, por pessoa, sem notificação.

🚨 Escrito ANTES do código (M17.1). As rotas são medidas com `conversas`
substituído na BORDA (as funções que tocam o banco); a tolerância à tabela
ainda não criada é medida contra o banco real (só leitura).
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, conversas, main  # noqa: E402
from movizap.config import settings  # noqa: E402


@pytest.fixture(scope="module")
def cliente():
    banco.abrir()
    with TestClient(main.app) as c:
        yield c


def owner():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


# ---------------------------------------------------------------- (2) Time
def test_encerrar_tem_o_modo_para_todos(cliente, monkeypatch):
    chamadas = []
    monkeypatch.setattr(conversas, "encerrar_para_todos",
                        lambda cid, aid, cl=None, co=None: chamadas.append((cid, aid)) or
                        {"ok": True, "conversa_id": cid, "para_todos": True, "time": "Suporte"})
    monkeypatch.setattr(main, "_exige_estar_na_conversa",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("não pode exigir estar dentro")))
    r = cliente.post("/api/conversas/9/encerrar", headers=owner(), json={"para_todos": True})
    assert r.status_code == 200, r.text
    assert r.json()["para_todos"] is True
    assert chamadas and chamadas[0][0] == 9


def test_para_todos_fora_do_meu_time_e_409(cliente, monkeypatch):
    monkeypatch.setattr(conversas, "encerrar_para_todos",
                        lambda *a, **k: {"ok": False, "motivo": "Esta conversa não é de um time seu."})
    r = cliente.post("/api/conversas/9/encerrar", headers=owner(), json={"para_todos": True})
    assert r.status_code == 409
    assert "time" in r.json()["detail"]


def test_sem_para_todos_continua_o_caminho_de_sempre(cliente, monkeypatch):
    monkeypatch.setattr(conversas, "encerrar_para_todos",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("não era para todos")))
    monkeypatch.setattr(main, "_exige_estar_na_conversa", lambda *a, **k: 1)
    monkeypatch.setattr(conversas, "encerrar", lambda *a, **k: {"ok": True, "conversa_id": 9})
    r = cliente.post("/api/conversas/9/encerrar", headers=owner(), json={})
    assert r.status_code == 200


def test_o_evento_de_para_todos_e_proprio(monkeypatch):
    gravados = []
    monkeypatch.setattr(conversas, "_time_da_conversa_se_meu", lambda cid, aid: {"id": 3, "nome": "Suporte"})
    monkeypatch.setattr(conversas, "encerrar",
                        lambda cid, cl=None, co=None, atendente_id=None, texto_evento=None:
                        gravados.append(texto_evento) or {"ok": True, "conversa_id": cid})
    r = conversas.encerrar_para_todos(9, 5)
    assert r["ok"] and r["para_todos"] and r["time"] == "Suporte"
    assert gravados == ["encerrou para todos (time Suporte)"]


def test_recorte_encerradas_tem_rota(cliente, monkeypatch):
    monkeypatch.setattr(conversas, "encerradas_para_todos", lambda aid, dias=7: [
        {"id": 9, "nome": "Cliente X", "time_nome": "Suporte", "encerrada_por": "Erika",
         "encerrada_em": "2026-12-09T12:00:00-03:00"}])
    r = cliente.get("/api/time/encerradas", headers=owner())
    assert r.status_code == 200, r.text
    assert r.json()[0]["encerrada_por"] == "Erika"


# --------------------------------------------------------------- (3) silenciar
def test_silenciar_aceita_os_tres_prazos_e_recusa_outro(cliente, monkeypatch):
    feitos = []
    monkeypatch.setattr(conversas, "silenciar",
                        lambda cid, aid, prazo: feitos.append(prazo) or {"ok": True, "ate": None})
    for prazo in ("8h", "1sem", "sempre"):
        assert cliente.post("/api/conversas/9/silenciar", headers=owner(),
                            json={"prazo": prazo}).status_code == 200
    assert cliente.post("/api/conversas/9/silenciar", headers=owner(),
                        json={"prazo": "1ano"}).status_code == 422
    assert feitos == ["8h", "1sem", "sempre"]


def test_reativar_tem_rota(cliente, monkeypatch):
    monkeypatch.setattr(conversas, "reativar", lambda cid, aid: {"ok": True})
    assert cliente.delete("/api/conversas/9/silenciar", headers=owner()).status_code == 200


def test_silenciar_so_grupo(monkeypatch):
    monkeypatch.setattr(conversas.banco, "um", lambda *a, **k: {"tipo": "direta"})
    r = conversas.silenciar(9, 5, "8h")
    assert r["ok"] is False and "grupo" in r["motivo"]


def test_notificacoes_nao_contam_nem_tocam_silenciada(cliente, monkeypatch):
    lista = [{"id": 1, "atendente_id": None, "nao_lidas": 2},
             {"id": 2, "atendente_id": None, "nao_lidas": 1}]
    monkeypatch.setattr(conversas, "listar", lambda *a, **k: [dict(x) for x in lista])
    monkeypatch.setattr(conversas, "silenciadas_de", lambda aid: {2: None})
    r = cliente.get("/api/eu/notificacoes", headers=owner())
    assert r.status_code == 200, r.text
    assert r.json()["abas"]["time"] == 1
    assert r.json()["abas"]["minhas"] == 1


def test_a_lista_marca_a_silenciada(cliente, monkeypatch):
    monkeypatch.setattr(conversas, "listar", lambda *a, **k: [{"id": 1}, {"id": 2}])
    monkeypatch.setattr(conversas, "silenciadas_de", lambda aid: {2: None})
    r = cliente.get("/api/conversas", headers=owner())
    assert [c["silenciada"] for c in r.json()] == [False, True]


def test_silenciadas_de_tolera_tabela_ainda_nao_criada():
    # Banco REAL, só leitura: antes da migração 135 a tabela não existe e a
    # leitura NÃO pode derrubar a Caixa nem o Notificador.
    assert isinstance(conversas.silenciadas_de(1), dict)
