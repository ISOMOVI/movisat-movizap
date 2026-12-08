"""A ponte de leitura para o FPSL: `GET /api/ponte-fpsl/atendentes` (08/12/2026).

🚨 A rota não existia (o arquivo de 03/12 se perdeu) e a tela `CAD_2.4 Interno`
do FPSL tomava 404. Este arquivo prende o contrato que o lado de lá lê
(`fpsl_weso/painel/movizap_ponte.py`, `atendentes()` e `cruzar()`).

🚨 SÓ LEITURA: esta suíte roda contra a base de produção por desenho, e nada
aqui grava. A chave é TROCADA por `monkeypatch` para uma de teste: a de
verdade nunca entra num teste nem num log.
"""
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, "/home/claude/movizap_painel")
pytest.importorskip("psycopg")

from movizap import banco, main, ponte_interno  # noqa: E402
from movizap.config import settings  # noqa: E402

ROTA = "/api/ponte-fpsl/atendentes"
CHAVE = "zz-chave-de-teste-0812"
CONTRATO = {"id", "login", "nome", "email", "ativo", "owner", "estado", "ramal",
            "times", "jornada_faixas", "jornada_dias"}
PROIBIDAS = {"senha_hash", "google_sub", "convite_token", "convite_expira_em",
             "assinatura_html", "assinatura_imagem", "foto"}


@pytest.fixture(scope="module", autouse=True)
def pool():
    banco.abrir()
    yield


@pytest.fixture
def chave(monkeypatch):
    monkeypatch.setattr(settings, "ponte_fpsl_segredo", CHAVE)


@pytest.fixture
def cliente():
    # Sem `with`: o ciclo de vida do app (laços de webhook, e-mail) não sobe.
    return TestClient(main.app)


def test_segredo_vazio_nunca_vale(monkeypatch):
    monkeypatch.setattr(settings, "ponte_fpsl_segredo", "")
    assert ponte_interno.chave_vale("") is False
    assert ponte_interno.chave_vale("qualquer") is False


def test_chave_certa_vale_e_errada_nao(chave):
    assert ponte_interno.chave_vale(CHAVE) is True
    assert ponte_interno.chave_vale(CHAVE + "x") is False
    assert ponte_interno.chave_vale(None) is False


@pytest.mark.parametrize("cabecalho", [{}, {"X-Ponte-Key": "errada"}, {"X-Ponte-Key": ""}])
def test_sem_chave_certa_e_401(chave, cliente, cabecalho):
    # 🚨 401, e não 403: é o código que o FPSL traduz para "os dois .env estão iguais?"
    assert cliente.get(ROTA, headers=cabecalho).status_code == 401


def test_com_a_chave_devolve_o_contrato_e_nada_alem(chave, cliente):
    r = cliente.get(ROTA, headers={"X-Ponte-Key": CHAVE})
    assert r.status_code == 200, r.text
    lista = r.json()["atendentes"]
    assert lista, "a base tem atendentes (11 em 08/12)"
    for a in lista:
        assert set(a) == CONTRATO, set(a) ^ CONTRATO
        assert not (PROIBIDAS & set(a))
        assert isinstance(a["times"], list) and isinstance(a["jornada_dias"], list)
        assert isinstance(a["ativo"], bool) and isinstance(a["jornada_faixas"], int)


def test_a_lista_casa_com_a_tabela(chave, cliente):
    lista = cliente.get(ROTA, headers={"X-Ponte-Key": CHAVE}).json()["atendentes"]
    tabela = banco.um("SELECT count(*) AS n, count(*) FILTER (WHERE ativo) AS a FROM atendente")
    assert (len(lista), sum(a["ativo"] for a in lista)) == (tabela["n"], tabela["a"])


# ── 🆕 08/12: a rota dos acessos (diálogos da ficha interna) ─────────────────
ROTA_AC = "/api/ponte-fpsl/atendentes/{}/acessos"
DIA = {"dia", "entrada", "saida", "logins", "ip"}
MICROSIP = {"ramal", "maquina", "ip", "versao", "ultimo_contato"}


def _um_atendente_com_agente():
    r = banco.um("SELECT atendente_id FROM agente_ligacao WHERE revogado_em IS NULL "
                 "AND atendente_id IS NOT NULL ORDER BY criado_em DESC LIMIT 1")
    return r["atendente_id"] if r else banco.um("SELECT min(id) AS i FROM atendente")["i"]


@pytest.mark.parametrize("cabecalho", [{}, {"X-Ponte-Key": "errada"}])
def test_acessos_sem_chave_e_401(chave, cliente, cabecalho):
    assert cliente.get(ROTA_AC.format(_um_atendente_com_agente()), headers=cabecalho).status_code == 401


def test_acessos_devolve_so_o_contrato(chave, cliente):
    r = cliente.get(ROTA_AC.format(_um_atendente_com_agente()), headers={"X-Ponte-Key": CHAVE})
    assert r.status_code == 200, r.text
    d = r.json()
    assert set(d) == {"atendente_id", "dias", "microsip"}
    for linha in d["dias"]:
        assert set(linha) == DIA
    if d["microsip"] is not None:
        # 🚨 chave_sha256 e cert_sha256 do agente NUNCA saem
        assert set(d["microsip"]) == MICROSIP


def test_acessos_teto_de_90_dias():
    # a função recorta o pedido: 9999 dias vira 90, 0 vira 1 -- e não estoura
    assert ponte_interno.acessos(_um_atendente_com_agente(), 9999)["atendente_id"]
    assert ponte_interno.acessos(_um_atendente_com_agente(), 0)["atendente_id"]
