# -*- coding: utf-8 -*-
r"""O "Tentar de novo" do aviso ao cliente (10/12, preventivo 2) — POR HTTP.

🔵 Dele: *"respeitando tempos e com limites seguros de tentativas, e então
avisar-me"*. O que se protege:
  · a rota existe e vem antes do curinga da SPA; sem login é 401;
  · NÃO move o card (só prepara de novo) e devolve quantas tentativas restam;
  · respeita o intervalo entre tentativas;
  · no limite, para de tentar, diz isso e avisa o Iago;
  · se o FPSL voltou, a resposta traz a PERGUNTA (o operador decide enviar).
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, disparo_etapa, main  # noqa: E402
from movizap.config import settings  # noqa: E402

OS_TESTE = 99_906_177
ETAPA = 677
ROTA = "/api/paineis/operacao/disparo/tentar-de-novo"
SPA = "/{caminho:path}"


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    antes = disparo_etapa.da_etapa(ETAPA)
    yield
    banco.abrir()
    banco.executar("DELETE FROM os_passagem WHERE numero_os = %s", (OS_TESTE,))
    if antes:   # devolve a etapa de PRODUÇÃO como estava
        banco.executar("UPDATE etapa_mensagem SET texto = %s, ativo = %s "
                       "WHERE situacao_id = %s", (antes["texto"], antes["ativo"], ETAPA))


@pytest.fixture
def passagem():
    pid = banco.um("""INSERT INTO os_passagem (numero_os, para_situacao, ok)
                      VALUES (%s, %s, true) RETURNING id""", (OS_TESTE, ETAPA))["id"]
    disparo_etapa._TENTATIVAS.pop(pid, None)
    return pid


@pytest.fixture(scope="module")
def cliente():
    with TestClient(main.app) as c:
        yield c


@pytest.fixture
def cab():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


def _ficha(monkeypatch, estoura: bool):
    from movizap import evolution, fpsl_ponte

    def ler(n):
        if estoura:
            raise RuntimeError("o Harmonit nao respondeu")
        return {"cliente_telefone": "+5518998116168", "descricao": "x"}
    monkeypatch.setattr(fpsl_ponte, "ficha_da_os", ler)
    avisos = []
    monkeypatch.setattr(evolution, "enviar_texto", lambda i, n, t: avisos.append(t))
    monkeypatch.setattr(settings, "canal_aviso_numero", "+5599944440000")
    banco.executar("DELETE FROM config WHERE chave LIKE %s",
                   (disparo_etapa.PREFIXO_AVISO_IAGO + "%",))
    banco.executar("UPDATE etapa_mensagem SET texto = 'Oi', ativo = true "
                   "WHERE situacao_id = %s", (ETAPA,))
    return avisos


def teste_rota_antes_do_curinga_e_401_sem_login(cliente, passagem):
    caminhos = [getattr(r, "path", None) for r in main.app.routes]
    assert ROTA in caminhos and caminhos.index(ROTA) < caminhos.index(SPA)
    assert cliente.post(ROTA, json={"passagem_id": passagem}).status_code == 401


def teste_FPSL_ainda_fora_diz_quantas_restam(cliente, cab, passagem, monkeypatch):
    _ficha(monkeypatch, estoura=True)
    r = cliente.post(ROTA, headers=cab, json={"passagem_id": passagem})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["pergunta"] is False and j["causa"] == "ficha"
    assert j["restam"] == disparo_etapa.TENTATIVAS_MAX - 1


def teste_RESPEITA_o_intervalo(cliente, cab, passagem, monkeypatch):
    _ficha(monkeypatch, estoura=True)
    cliente.post(ROTA, headers=cab, json={"passagem_id": passagem})
    j = cliente.post(ROTA, headers=cab, json={"passagem_id": passagem}).json()
    assert j["espera_s"] > 0 and "Aguarde" in j["como"]


def teste_no_LIMITE_para_e_avisa_o_iago(cliente, cab, passagem, monkeypatch):
    avisos = _ficha(monkeypatch, estoura=True)
    t = disparo_etapa.time.monotonic()
    disparo_etapa._TENTATIVAS[passagem] = [t - 100, t - 80]   # 2 feitas, longe
    j = cliente.post(ROTA, headers=cab, json={"passagem_id": passagem}).json()
    assert j["restam"] == 0 and "Parei de tentar" in j["como"]
    assert j["iago_avisado"] is True and len(avisos) == 1
    j2 = cliente.post(ROTA, headers=cab, json={"passagem_id": passagem}).json()
    assert j2["restam"] == 0 and "Parei de tentar" in j2["como"]


def teste_FPSL_VOLTOU_traz_a_pergunta(cliente, cab, passagem, monkeypatch):
    _ficha(monkeypatch, estoura=False)
    j = cliente.post(ROTA, headers=cab, json={"passagem_id": passagem}).json()
    assert j["pergunta"] is True and j["passagem_id"] == passagem


def teste_NAO_MOVE_o_card(cliente, cab, passagem, monkeypatch):
    """Só prepara: nenhuma passagem nova, nada ao Harmonit."""
    _ficha(monkeypatch, estoura=True)
    antes = banco.um("SELECT count(*) n FROM os_passagem WHERE numero_os = %s", (OS_TESTE,))["n"]
    cliente.post(ROTA, headers=cab, json={"passagem_id": passagem})
    depois = banco.um("SELECT count(*) n FROM os_passagem WHERE numero_os = %s", (OS_TESTE,))["n"]
    assert depois == antes
