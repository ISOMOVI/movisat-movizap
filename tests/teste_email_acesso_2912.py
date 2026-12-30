"""Caixa de e-mail compartilhada: uma caixa, N acessos (29/12/2026, migração 171).

Dele, 29/12: "cada usuário terá o seu [...] + o que ele definir". A régua é
`email_contas.caixas_visiveis`: a PRÓPRIA (atendente_id, não compartilhada) e
as COMPARTILHADAS com linha ativa em `email_conta_acesso`. Sem acesso = 404.

Caixas de sentinela; nenhum teste fala com o Google.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, email_contas, main  # noqa: E402

LOGIN = "teste_acesso_2912"
PREF = "zz.teste.acesso2912"


def limpar():
    banco.abrir()
    banco.executar("DELETE FROM email_mensagem WHERE conta_id IN "
                   "(SELECT id FROM email_conta WHERE endereco LIKE %s)", (PREF + "%",))
    banco.executar("DELETE FROM email_conta WHERE endereco LIKE %s", (PREF + "%",))
    banco.executar("DELETE FROM atendente WHERE login LIKE %s", (LOGIN + "%",))


@pytest.fixture(scope="module", autouse=True)
def base():
    limpar()
    yield
    limpar()


def _pessoa(sufixo):
    return banco.um(
        "INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) "
        "VALUES (%s, %s, %s, 'x', 'atendimento', true) RETURNING id",
        (f"Teste Acesso {sufixo}", f"{LOGIN}_{sufixo}", f"{LOGIN}_{sufixo}@movisat.com.br"))["id"]


def _conta(atendente_id, nome, compartilhada=False):
    return banco.um(
        "INSERT INTO email_conta (atendente_id, endereco, provedor, puxar_desde, ativa, via, compartilhada) "
        "VALUES (%s, %s, 'gmail', DATE '2026-01-01', true, 'delegacao', %s) RETURNING id",
        (atendente_id, f"{PREF}.{nome}@movisat.com.br", compartilhada))["id"]


def _acesso(conta_id, atendente_id, ativo=True):
    banco.executar("INSERT INTO email_conta_acesso (conta_id, atendente_id, ativo) VALUES (%s, %s, %s)",
                   (conta_id, atendente_id, ativo))


@pytest.fixture(scope="module")
def cena():
    banco.abrir()
    ana, bia, rod = _pessoa("ana"), _pessoa("bia"), _pessoa("rod")
    c = {"ana": ana, "bia": bia, "rod": rod,
         "da_ana": _conta(ana, "ana"), "da_bia": _conta(bia, "bia"),
         # o "rod" CONECTOU as duas compartilhadas e não tem acesso a nenhuma
         "sac": _conta(rod, "sac", True), "fin": _conta(rod, "fin", True)}
    _acesso(c["sac"], ana)
    _acesso(c["fin"], bia)
    _acesso(c["fin"], ana, ativo=False)   # acesso que foi tirado
    return c


@pytest.fixture(scope="module")
def cliente():
    with TestClient(main.app) as c:
        yield c


def cab(sufixo):
    return {"Authorization": f"Bearer {auth.criar_token(LOGIN + '_' + sufixo)}"}


def _abas(cliente, sufixo):
    r = cliente.get("/api/email/caixas", headers=cab(sufixo))
    assert r.status_code == 200, r.text
    return [c["id"] for c in r.json()["caixas"]]


def test_a_propria_vem_primeiro_e_depois_a_compartilhada(cliente, cena):
    assert _abas(cliente, "ana") == [cena["da_ana"], cena["sac"]]
    assert _abas(cliente, "bia") == [cena["da_bia"], cena["fin"]]


def test_a_aba_diz_qual_e_compartilhada(cliente, cena):
    caixas = cliente.get("/api/email/caixas", headers=cab("ana")).json()["caixas"]
    assert [c["compartilhada"] for c in caixas] == [False, True]


def test_quem_conectou_a_compartilhada_nao_a_ve_sem_acesso(cliente, cena):
    assert _abas(cliente, "rod") == []
    assert email_contas.ids_visiveis(cena["rod"]) == []


def test_acesso_tirado_nao_abre_a_caixa(cliente, cena):
    assert cena["fin"] not in _abas(cliente, "ana")
    r = cliente.get("/api/email/marcadores", params={"conta_id": cena["fin"]}, headers=cab("ana"))
    assert r.status_code == 404, r.text


def test_rota_abre_a_compartilhada_com_acesso_e_fecha_a_alheia(cliente, cena):
    ok = cliente.get("/api/email/marcadores", params={"conta_id": cena["sac"]}, headers=cab("ana"))
    assert ok.status_code == 200, ok.text
    for alheia in (cena["da_bia"], cena["fin"]):
        r = cliente.get("/api/email/mensagens", params={"conta_id": alheia}, headers=cab("ana"))
        assert r.status_code == 404, r.text


def test_mensagem_da_compartilhada_so_para_quem_tem_acesso(cliente, cena):
    mid = banco.um(
        "INSERT INTO email_mensagem (conta_id, id_externo, remetente, assunto) "
        "VALUES (%s, 'zzacesso2912', 'x@y.z', 'sentinela') RETURNING id", (cena["sac"],))["id"]
    assert cliente.get(f"/api/email/mensagens/{mid}", headers=cab("ana")).status_code == 200
    assert cliente.get(f"/api/email/mensagens/{mid}", headers=cab("bia")).status_code == 404
    assert cliente.get(f"/api/email/mensagens/{mid}", headers=cab("rod")).status_code == 404


def test_sem_pessoa_nao_ha_caixa():
    assert email_contas.caixas_visiveis(None) == []
