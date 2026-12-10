"""Minha conta (09/12): escala de fonte e tons novos, salvos POR PESSOA, e a
sessão dizendo a escala e a foto. Escrito ANTES do código (M17.1).

🔵 Dele: *"opção de aumentar o tamanho das fontes em +1, +2 e +3 e salvar e
ficar"*; *"biblioteca com mais opções de som de notificação"*; *"anexar foto
também para identificação"*.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, main, preferencia  # noqa: E402

LOGIN = "teste_pref_0912"


def limpar():
    banco.abrir()
    banco.executar("DELETE FROM preferencia_atendente WHERE atendente_id IN "
                   "(SELECT id FROM atendente WHERE login = %s)", (LOGIN,))
    banco.executar("DELETE FROM atendente WHERE login = %s", (LOGIN,))


@pytest.fixture(scope="module")
def pessoa():
    limpar()
    aid = banco.um(
        "INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) "
        "VALUES ('Teste Pref', %s, %s, 'x', 'atendimento', true) RETURNING id",
        (LOGIN, LOGIN + "@movisat.com.br"))["id"]
    yield aid
    limpar()


@pytest.fixture(scope="module")
def cliente(pessoa):
    with TestClient(main.app) as c:
        yield c


def cab():
    return {"Authorization": f"Bearer {auth.criar_token(LOGIN)}"}


def test_escala_nasce_normal(pessoa):
    assert preferencia.escala_fonte(pessoa) == 0


def test_escala_grava_e_fica(pessoa):
    assert preferencia.definir_escala_fonte(pessoa, 2)["ok"] is True
    assert preferencia.escala_fonte(pessoa) == 2


@pytest.mark.parametrize("ruim", [-1, 4, 9])
def test_escala_fora_da_regua_e_recusada(pessoa, ruim):
    assert preferencia.definir_escala_fonte(pessoa, ruim)["ok"] is False


def test_ha_pelo_menos_10_tons_e_os_4_antigos_ficam():
    assert len(preferencia.TONS) >= 10
    for antigo in ("classico", "suave", "sino", "alerta"):
        assert antigo in preferencia.TONS


def test_tom_novo_grava(pessoa):
    novo = [t for t in preferencia.TONS if t not in ("classico", "suave", "sino", "alerta")][0]
    assert preferencia.definir_notificacao(pessoa, novo, 3)["ok"] is True
    assert preferencia.notificacao(pessoa)["tom"] == novo


def test_rota_da_fonte_e_a_sessao_dizem_a_escala(cliente, pessoa):
    r = cliente.put("/api/eu/fonte", headers=cab(), json={"escala": 3})
    assert r.status_code == 200, r.text
    assert r.json()["escala"] == 3
    eu = cliente.get("/api/sessao/eu", headers=cab()).json()
    assert eu["escala_fonte"] == 3
    assert eu["atendente_id"] == pessoa
    assert eu["tem_foto"] is False


def test_rota_da_fonte_recusa_fora_da_regua(cliente):
    assert cliente.put("/api/eu/fonte", headers=cab(), json={"escala": 7}).status_code == 422
