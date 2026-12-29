# -*- coding: utf-8 -*-
r"""A passagem para o FPSL INTERNO (14/12, OPE_1.1) -- por HTTP, no app de verdade.

🔵 Dele, 14/12: a OS, o termo, o inventário do veículo e o checklist nascem no
FPSL novo e vêm para o MoviZap como aba, *"inicialmente somente owner"*; o
FPSL atual *"não se mexe"*. O que se protege:
  · sem login, 401; logado sem a tela, 403 -- e NADA sai para o serviço;
  · com a tela, o pedido é repetido no FPSL interno com o caminho, a query, o
    corpo e o nome de quem age, e a resposta volta como veio (status e tipo);
  · caminho com `..` não passa;
  · a rota fica ANTES do curinga da SPA, e não é a rota do FPSL atual;
  · a tela nasce `owner`, com item de menu, no grupo "Operacional";
  · serviço fora do ar vira 502, não 500.
🚨 O duplo fica NA BORDA (a rede), com a resposta no formato real do serviço.
"""
import pathlib
import sys

import httpx
import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, main, telas  # noqa: E402
from movizap import ponte_fpsl_interno as ponte  # noqa: E402

ROTA = "/api/fpsl-interno/{caminho:path}"
SPA = "/{caminho:path}"
OWNER = {"id": 1, "nome": "Dono de Teste", "owner": True, "permissoes": []}
COMUM = {"id": 2, "nome": "Atendente de Teste", "owner": False, "permissoes": ["atendimento", "financeiro"], "telas_concedidas": []}


@pytest.fixture()
def pedidos(monkeypatch):
    """A borda: o que sairia para o serviço. Devolve o que ele devolve de verdade."""
    feitos = []

    def falso(metodo, url, headers=None, content=None, timeout=None):
        feitos.append({"metodo": metodo, "url": url, "headers": dict(headers or {}), "corpo": content})
        return httpx.Response(200, json={"clientes": 275, "veiculos_ativos": 1897, "pendencias": 0},
                              headers={"content-type": "application/json"})
    monkeypatch.setattr(ponte.httpx, "request", falso)
    monkeypatch.setattr(ponte, "_chave", lambda: "chave-de-teste")
    return feitos


def _cliente(usuario):
    main.app.dependency_overrides[auth.get_usuario] = lambda: usuario
    return TestClient(main.app)      # sem `with`: os laços de fundo do app NÃO sobem


@pytest.fixture(autouse=True)
def limpa_override():
    yield
    main.app.dependency_overrides.pop(auth.get_usuario, None)


def test_sem_login_e_401(pedidos):
    r = TestClient(main.app).get("/api/fpsl-interno/resumo")
    assert r.status_code == 401
    assert pedidos == []


def test_sem_a_tela_e_403_e_nada_sai(pedidos):
    r = _cliente(COMUM).get("/api/fpsl-interno/resumo")
    assert r.status_code == 403
    assert pedidos == []


def test_concessao_nomeada_abre_a_tela(pedidos):
    r = _cliente(dict(COMUM, telas_concedidas=["OPE_1.1"])).get("/api/fpsl-interno/resumo")
    assert r.status_code == 200 and len(pedidos) == 1


def test_owner_repassa_caminho_query_e_autor(pedidos):
    r = _cliente(OWNER).get("/api/fpsl-interno/veiculos?q=ABC1D23&situacao=ATIVO")
    assert r.status_code == 200
    assert r.json()["veiculos_ativos"] == 1897
    p = pedidos[0]
    assert p["metodo"] == "GET"
    assert p["url"] == ponte.BASE + "/api/veiculos?q=ABC1D23&situacao=ATIVO"
    assert p["headers"]["X-Interno-Key"] == "chave-de-teste"
    assert p["headers"]["X-Ponte-Usuario"] == "Dono%20de%20Teste"


def test_escrita_leva_o_corpo(pedidos):
    r = _cliente(OWNER).post("/api/fpsl-interno/veiculo/7/placa", json={"placa": "ABC1D23"})
    assert r.status_code == 200
    assert pedidos[0]["metodo"] == "POST" and b"ABC1D23" in pedidos[0]["corpo"]
    assert pedidos[0]["url"].endswith("/api/veiculo/7/placa")


def test_a_recusa_do_servico_volta_como_veio(monkeypatch):
    monkeypatch.setattr(ponte, "_chave", lambda: "x")
    monkeypatch.setattr(ponte.httpx, "request", lambda *a, **k: httpx.Response(
        422, json={"detail": "Falta dizer em qual veículo vai: Bloqueio Veicular"}))
    r = _cliente(OWNER).post("/api/fpsl-interno/termo/aplicar", json={"token": "abc", "amarracao": {}})
    assert r.status_code == 422
    assert "Bloqueio Veicular" in r.json()["detail"]


def test_servico_fora_do_ar_e_502(monkeypatch):
    def cai(*a, **k):
        raise httpx.ConnectError("recusada")
    monkeypatch.setattr(ponte, "_chave", lambda: "x")
    monkeypatch.setattr(ponte.httpx, "request", cai)
    assert _cliente(OWNER).get("/api/fpsl-interno/resumo").status_code == 502


def test_caminho_com_ponto_ponto_nao_passa(pedidos):
    with pytest.raises(ponte.CaminhoInvalido):
        ponte.conferir(OWNER, "veiculo/../../etc")
    with pytest.raises(ponte.CaminhoInvalido):
        ponte.conferir(OWNER, "")
    assert pedidos == []


def test_a_rota_fica_antes_do_curinga_da_spa_e_nao_e_a_do_fpsl_atual():
    caminhos = [getattr(r, "path", "") for r in main.app.routes]
    assert ROTA in caminhos
    if SPA in caminhos:
        assert caminhos.index(ROTA) < caminhos.index(SPA)
    assert ponte.BASE.endswith(":8016")
    from movizap import ponte_painel_fpsl
    assert "fpsl-interno" not in "".join(ponte_painel_fpsl.CAMINHOS)


def test_o_grupo_tem_os_tres_itens_que_ele_pediu_todos_owner_e_com_menu():
    # 🔵 Dele, 14/12: Ordem de serviço · Hub Técnicos · Checklist interno. A
    # primeira versão era UMA tela "Operacional" com resumo e abas inventadas.
    esperado = {"OPE_1.1": ("Ordem de serviço", "/operacional/os"),
                "OPE_2.1": ("Hub Técnicos", "/operacional/tecnicos"),
                "OPE_3.1": ("Checklist interno", "/operacional/checklist")}
    do_grupo = {t["codigo"]: t for t in telas.TELAS if telas.grupo_da(t) == "Operacional"}
    assert set(do_grupo) == set(esperado)
    for codigo, (titulo, rota) in esperado.items():
        t = do_grupo[codigo]
        # 🔵 28/12, dele: o Hub Técnicos tem a MESMA permissão da tela Técnicos (`atendimento`);
        # a Ordem de serviço e o Checklist interno seguem só owner.
        assert (t["titulo"], t["rota"], t["permissao"]) == (titulo, rota, "atendimento" if codigo == "OPE_2.1" else "owner")
        assert "aba_de" not in t
    assert set(ponte.TELAS) == set(esperado)
    do_owner = [x["codigo"] for x in telas.do_usuario(OWNER)]
    assert all(c in do_owner for c in esperado)
    do_comum = [x["codigo"] for x in telas.do_usuario(COMUM)]
    assert "OPE_2.1" in do_comum and "OPE_1.1" not in do_comum and "OPE_3.1" not in do_comum
    assert telas.por_codigo("OPE_2.1")["permissao"] == telas.por_codigo("TEC_1.1")["permissao"], "o Hub segue a tela Técnicos"
    for filha in ("TEC_1.1", "ATD_7.1", "ORC_1.1"):
        assert telas.por_codigo(filha).get("aba_de") == "OPE_2.1", filha


def test_quem_so_tem_o_hub_so_le_as_os_por_tecnico_2812(pedidos):
    """🚨 A ponte repassa qualquer caminho do FPSL interno. O Hub abriu para `atendimento` em 28/12;
    quem tem SÓ ele lê as OS por técnico e mais nada -- não cria, não finaliza, não exclui, não abre ficha."""
    c = _cliente(COMUM)
    assert c.get("/api/fpsl-interno/os/por-tecnico").status_code == 200
    assert c.get("/api/fpsl-interno/os?limite=300&tecnico=Franck").status_code == 200
    for metodo, caminho in (("get", "os/17231"), ("post", "os"), ("post", "os/17231/finalizar"), ("post", "os/17231/excluir"),
                            ("get", "checklist/modelos"), ("get", "inventario/cliente/1"), ("post", "os/17231/salvar"),
                            ("get", "dominio/tipo"), ("post", "os/por-tecnico")):
        r = getattr(c, metodo)("/api/fpsl-interno/" + caminho)
        assert r.status_code == 403, (metodo, caminho, r.status_code)
    # quem tem a Ordem de serviço continua passando por tudo
    assert _cliente(dict(COMUM, telas_concedidas=["OPE_1.1"])).get("/api/fpsl-interno/os/17231").status_code == 200


def test_cada_uma_das_tres_telas_abre_a_ponte(pedidos):
    for codigo in ("OPE_1.1", "OPE_2.1", "OPE_3.1"):
        r = _cliente(dict(COMUM, telas_concedidas=[codigo])).get("/api/fpsl-interno/os")
        assert r.status_code == 200, codigo
