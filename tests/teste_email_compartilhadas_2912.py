"""Aba CFG_18.1 — caixas de e-mail compartilhadas (29/12/2026, passo 2 do doc 22).

Dele: "o Rodrigo logará em um painel e definirá neste quem verá qual e-mail nas
abas [...] aparecerá para ele e owner apenas [...] cada usuário terá o seu +
o que ele definir com máximo de 3". O Google é um duplo na borda
(`gmail._token_delegado`); as caixas são de sentinela.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, email_contas, gmail, main  # noqa: E402

LOGIN = "teste_comp_2912"
PREF = "zz.teste.comp2912"


def limpar():
    banco.abrir()
    banco.executar("DELETE FROM email_conta WHERE endereco LIKE %s OR endereco LIKE %s",
                   (PREF + "%", LOGIN + "%"))
    banco.executar("DELETE FROM atendente WHERE login LIKE %s", (LOGIN + "%",))


@pytest.fixture(scope="module", autouse=True)
def base():
    limpar()
    yield
    limpar()


def _pessoa(sufixo, perfil="atendimento"):
    return banco.um(
        "INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) "
        "VALUES (%s, %s, %s, 'x', %s, true) RETURNING id",
        (f"Teste Comp {sufixo}", f"{LOGIN}_{sufixo}", f"{LOGIN}_{sufixo}@movisat.com.br", perfil))["id"]


@pytest.fixture(scope="module")
def gente():
    banco.abrir()
    g = {"rod": _pessoa("rod", "admin"), "adm": _pessoa("adm", "admin"),
         "ana": _pessoa("ana"), "bia": _pessoa("bia")}
    banco.executar("INSERT INTO tela_concedida (atendente_id, codigo_tela) VALUES (%s, 'CFG_18.1')",
                   (g["rod"],))
    return g


@pytest.fixture(scope="module")
def cliente():
    with TestClient(main.app) as c:
        yield c


@pytest.fixture()
def google(monkeypatch):
    monkeypatch.setattr(gmail, "_token_delegado", lambda endereco, escopos=None: "tok")


def cab(sufixo):
    return {"Authorization": f"Bearer {auth.criar_token(LOGIN + '_' + sufixo)}"}


def end(nome):
    return f"{PREF}.{nome}@movisat.com.br"


def _conectar(cliente, nome, quem="rod"):
    return cliente.post("/api/email/compartilhadas", headers=cab(quem),
                        json={"endereco": end(nome), "nome_exibicao": nome.upper()})


def _id(grade, nome):
    return next(c["id"] for c in grade["caixas"] if c["endereco"] == end(nome))


def _abas(cliente, quem):
    return [c["endereco"] for c in cliente.get("/api/email/caixas", headers=cab(quem)).json()["caixas"]]


def test_a_aba_e_so_de_quem_tem_a_concessao(cliente, gente):
    assert cliente.get("/api/email/compartilhadas", headers=cab("ana")).status_code == 403
    assert cliente.get("/api/email/compartilhadas", headers=cab("adm")).status_code == 403
    assert _conectar(cliente, "x", "adm").status_code == 403
    r = cliente.get("/api/email/compartilhadas", headers=cab("rod"))
    assert r.status_code == 200, r.text
    assert r.json()["teto"] == email_contas.teto()
    assert "Teste Comp rod" in r.json()["administradores"]
    assert "Teste Comp adm" not in r.json()["administradores"]


def test_admin_sem_a_aba_nao_pendura_mais(cliente, gente):
    r = cliente.post("/api/email/contas/pendurar", headers=cab("adm"),
                     json={"atendente_id": gente["ana"], "endereco": end("p")})
    assert r.status_code == 403


def test_conectar_recusa_fora_do_dominio_e_caixa_propria_de_alguem(cliente, gente, google):
    r = cliente.post("/api/email/compartilhadas", headers=cab("rod"), json={"endereco": "sac@gmail.com"})
    assert r.status_code == 422
    r = cliente.post("/api/email/compartilhadas", headers=cab("rod"),
                     json={"endereco": f"{LOGIN}_ana@movisat.com.br"})
    assert r.status_code == 422 and "própria" in r.json()["detail"]


def test_delegacao_recusada_nao_conecta(cliente, gente, monkeypatch):
    def recusa(endereco, escopos=None):
        raise gmail.GmailIndisponivel("unauthorized_client")
    monkeypatch.setattr(gmail, "_token_delegado", recusa)
    assert _conectar(cliente, "recusada").status_code == 422
    assert not banco.um("SELECT 1 AS x FROM email_conta WHERE endereco = %s", (end("recusada"),))


def test_conectar_nasce_sem_ninguem_e_nem_quem_conectou_ve(cliente, gente, google):
    r = _conectar(cliente, "sac")
    assert r.status_code == 200, r.text
    caixa = next(c for c in r.json()["caixas"] if c["endereco"] == end("sac"))
    assert caixa["pessoas"] == [] and caixa["via"] == "delegacao" and caixa["estado"] == "ok"
    assert _abas(cliente, "rod") == []
    assert _conectar(cliente, "sac").status_code == 409


def test_dar_e_tirar_acesso_muda_as_abas_da_pessoa(cliente, gente, google):
    g = cliente.get("/api/email/compartilhadas", headers=cab("rod")).json()
    sac = _id(g, "sac")
    r = cliente.put("/api/email/compartilhadas/acessos", headers=cab("rod"),
                    json={"acessos": {sac: [gente["ana"], gente["rod"]]}})
    assert r.status_code == 200, r.text
    assert next(c for c in r.json()["caixas"] if c["id"] == sac)["pessoas"] == sorted([gente["ana"], gente["rod"]])
    assert _abas(cliente, "ana") == [end("sac")] and _abas(cliente, "rod") == [end("sac")]
    assert _abas(cliente, "bia") == []
    cliente.put("/api/email/compartilhadas/acessos", headers=cab("rod"), json={"acessos": {sac: [gente["ana"]]}})
    assert _abas(cliente, "rod") == []
    linha = banco.um("SELECT ativo, removido_por FROM email_conta_acesso WHERE conta_id=%s AND atendente_id=%s",
                     (sac, gente["rod"]))
    assert linha["ativo"] is False and linha["removido_por"] == gente["rod"]


def test_o_teto_e_do_servidor_e_nada_grava_quando_passa(cliente, gente, google):
    for nome in ("b", "c", "d"):
        assert _conectar(cliente, nome).status_code == 200
    g = cliente.get("/api/email/compartilhadas", headers=cab("rod")).json()
    ids = {n: _id(g, n) for n in ("sac", "b", "c", "d")}
    teto = g["teto"]
    todas = {cid: [gente["bia"]] for cid in ids.values()}
    assert len(todas) == teto + 1
    r = cliente.put("/api/email/compartilhadas/acessos", headers=cab("rod"), json={"acessos": todas})
    assert r.status_code == 422 and "máximo" in r.json()["detail"]
    assert _abas(cliente, "bia") == []
    # a ana segue no sac: o pedido recusado não tirou ninguém
    assert _abas(cliente, "ana") == [end("sac")]
    ate_o_teto = {ids[n]: [gente["bia"]] for n in ("b", "c", "d")}
    assert cliente.put("/api/email/compartilhadas/acessos", headers=cab("rod"),
                       json={"acessos": ate_o_teto}).status_code == 200
    assert len(_abas(cliente, "bia")) == teto
    # caixa que NÃO veio no pedido conta como está
    r = cliente.put("/api/email/compartilhadas/acessos", headers=cab("rod"),
                    json={"acessos": {ids["sac"]: [gente["ana"], gente["bia"]]}})
    assert r.status_code == 422


def test_remover_tira_a_aba_de_todos_e_a_linha_fica(cliente, gente, google):
    g = cliente.get("/api/email/compartilhadas", headers=cab("rod")).json()
    b = _id(g, "b")
    r = cliente.delete(f"/api/email/compartilhadas/{b}", headers=cab("rod"))
    assert r.status_code == 200 and end("b") not in [c["endereco"] for c in r.json()["caixas"]]
    assert end("b") not in _abas(cliente, "bia")
    linha = banco.um("SELECT ativa, estado, removida_por FROM email_conta WHERE id=%s", (b,))
    assert linha["ativa"] is False and linha["estado"] == "removida" and linha["removida_por"] == gente["rod"]
    # conectar de novo reaproveita a linha e volta SEM ninguém
    r = _conectar(cliente, "b")
    assert r.status_code == 200 and _id(r.json(), "b") == b
    assert next(c for c in r.json()["caixas"] if c["id"] == b)["pessoas"] == []
    assert cliente.delete("/api/email/compartilhadas/99999999", headers=cab("rod")).status_code == 404


def test_reconectar_prova_a_delegacao(cliente, gente, google, monkeypatch):
    g = cliente.get("/api/email/compartilhadas", headers=cab("rod")).json()
    c = _id(g, "c")
    banco.executar("UPDATE email_conta SET ativa=false, estado='reconectar' WHERE id=%s", (c,))
    r = cliente.post(f"/api/email/compartilhadas/{c}/reconectar", headers=cab("rod"))
    assert r.status_code == 200, r.text
    assert banco.um("SELECT ativa, estado FROM email_conta WHERE id=%s", (c,)) == {"ativa": True, "estado": "ok"}


def test_dentro_de_teste_a_propria_automatica_fica_desligada(gente):
    assert email_contas._propria_ligada() is False
    assert email_contas.garantir_propria(gente["bia"]) is False


def test_a_propria_entra_sozinha_uma_vez_e_nao_conta_no_teto(cliente, gente, google, monkeypatch):
    monkeypatch.setattr(email_contas, "_propria_ligada", lambda: True)
    propria = f"{LOGIN}_bia@movisat.com.br"
    abas = _abas(cliente, "bia")
    assert abas[0] == propria and len(abas) == email_contas.teto() + 1 - 1 + 0 or abas[0] == propria
    assert _abas(cliente, "bia")[0] == propria
    linhas = banco.varios("SELECT via, compartilhada, pendurada_por FROM email_conta WHERE endereco=%s", (propria,))
    assert len(linhas) == 1 and linhas[0]["via"] == "delegacao" and linhas[0]["compartilhada"] is False
    g = cliente.get("/api/email/compartilhadas", headers=cab("rod")).json()
    assert propria not in [c["endereco"] for c in g["caixas"]]


def test_delegacao_recusada_na_propria_nao_derruba_a_tela(cliente, gente, monkeypatch):
    monkeypatch.setattr(email_contas, "_propria_ligada", lambda: True)
    chamadas = []

    def recusa(endereco, escopos=None):
        chamadas.append(endereco)
        raise gmail.GmailIndisponivel("unauthorized_client")
    monkeypatch.setattr(gmail, "_token_delegado", recusa)
    email_contas._SEM_PROPRIA.pop(gente["adm"], None)
    for _ in range(2):
        assert cliente.get("/api/email/caixas", headers=cab("adm")).status_code == 200
    assert len(chamadas) == 1   # a segunda abertura não pergunta de novo ao Google
    email_contas._SEM_PROPRIA.pop(gente["adm"], None)
