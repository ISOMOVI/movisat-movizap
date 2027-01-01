"""O interruptor `config.pagamento_fonte` (31/12/2026): o Serviço dos Técnicos também existe no FPSL interno, DESLIGADO.

Dele, 31/12: "deixe-os demais desligados pois quando precisarmos ja temos pronto para migrar".
O que se protege:
  · desligado (ausente ou outro valor), tudo segue pelo FPSL atual, como antes;
  · ligado, TODAS as chamadas do pagamento vão ao FPSL interno, com o mesmo caminho e os mesmos dados;
  · SEM VOLTA AUTOMÁTICA: o pagamento tem estado; interna que falha é falha dita, nunca uma gravação no FPSL atual;
  · a chamada leva a chave do serviço e o cabeçalho da ponte do pagamento;
  · a passagem genérica do Operacional (`/api/fpsl-interno/...`) não leva ao pagamento, nem para o owner.
"""
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movizap import fpsl_ponte, ponte_fpsl_interno  # noqa: E402
from movizap import telas as registro_telas  # noqa: E402


def _duplos(monkeypatch, ligado, interna):
    chamadas = []
    monkeypatch.setattr(fpsl_ponte, "_pagamento_da_interna", lambda: ligado)
    monkeypatch.setattr(fpsl_ponte, "_pedir", lambda caminho, params=None: (chamadas.append(("atual", "GET", caminho, params)), {"colunas": [], "fonte": "atual"})[1])
    monkeypatch.setattr(fpsl_ponte, "_postar", lambda caminho, corpo: (chamadas.append(("atual", "POST", caminho, corpo)), {"ok": True, "fonte": "atual"})[1])

    def na_interna(metodo, caminho, dados):
        chamadas.append(("interna", metodo, caminho, dados))
        if isinstance(interna, Exception):
            raise interna
        return interna
    monkeypatch.setattr(fpsl_ponte, "_pagamento_na_interna", na_interna)
    monkeypatch.setattr(fpsl_ponte, "_orcamento_por_os", lambda: {})
    return chamadas


def test_desligado_tudo_segue_pelo_fpsl_atual(monkeypatch):
    chamadas = _duplos(monkeypatch, False, {"ok": True, "fonte": "interna"})
    assert fpsl_ponte._pagamento("/ciente", {"artefato_id": 1})["fonte"] == "atual"
    assert fpsl_ponte._pagamento_get("/quadro")["fonte"] == "atual"
    assert fpsl_ponte.quadro_do_pagamento()["fonte"] == "atual"
    assert chamadas == [("atual", "POST", "/api/pagamento/ciente", {"artefato_id": 1}), ("atual", "GET", "/api/pagamento/quadro", {}),
                        ("atual", "GET", "/api/pagamento/quadro", {})]


def test_ligado_todas_as_chamadas_vao_ao_fpsl_interno_com_os_mesmos_dados(monkeypatch):
    chamadas = _duplos(monkeypatch, True, {"ok": True, "colunas": [], "fonte": "interna"})
    assert fpsl_ponte._pagamento("/preparar", {"artefatos": [{"id": 3}], "por": "Iago"})["fonte"] == "interna"
    assert fpsl_ponte.quadro_do_pagamento()["fonte"] == "interna"
    assert fpsl_ponte.trazer_os_do_pedido([17001], pedido="pedido #9", por="Iago")["fonte"] == "interna"
    assert chamadas == [("interna", "POST", "/preparar", {"artefatos": [{"id": 3}], "por": "Iago"}), ("interna", "GET", "/quadro", {}),
                        ("interna", "POST", "/varrer", {"horas": None, "os_do_pedido": [17001], "pedido": "pedido #9", "por": "Iago"})]


def test_ligado_e_a_interna_falha_nao_cai_no_fpsl_atual(monkeypatch):
    chamadas = _duplos(monkeypatch, True, fpsl_ponte.FpslIndisponivel("o FPSL interno respondeu 500"))
    r = fpsl_ponte._pagamento("/preparar", {"artefatos": []})
    assert r == {"ok": False, "motivo": "o FPSL interno respondeu 500"}
    with pytest.raises(fpsl_ponte.FpslIndisponivel):
        fpsl_ponte._pagamento_get("/quadro")
    assert [c[0] for c in chamadas] == ["interna", "interna"]          # nenhuma chamada ao FPSL atual


def test_dentro_de_teste_o_interruptor_de_verdade_fica_desligado(monkeypatch):
    # mesmo com a chave gravada como 'interna' no banco, dentro de teste a ponte não vai ao FPSL interno
    monkeypatch.setattr(fpsl_ponte.banco, "um", lambda sql, args=None: {"valor": "interna"})
    assert fpsl_ponte._pagamento_da_interna() is False


def test_o_interruptor_so_liga_com_a_palavra_interna(monkeypatch):
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    for valor, esperado in ((None, False), ({"valor": "atual"}, False), ({"valor": ""}, False), ({"valor": " Interna "}, True), ({"valor": "interna"}, True)):
        monkeypatch.setattr(fpsl_ponte.banco, "um", lambda sql, args=None, v=valor: v)
        assert fpsl_ponte._pagamento_da_interna() is esperado, valor

    def cai(sql, args=None):
        raise RuntimeError("banco fora")
    monkeypatch.setattr(fpsl_ponte.banco, "um", cai)
    assert fpsl_ponte._pagamento_da_interna() is False


def _rede(monkeypatch, resposta):
    pedidos = []

    def request(metodo, url, **k):
        pedidos.append((metodo, url, k))
        if isinstance(resposta, Exception):
            raise resposta
        return resposta
    monkeypatch.setattr(fpsl_ponte.httpx, "request", request)
    monkeypatch.setattr(ponte_fpsl_interno, "_chave", lambda: "chave-do-servico")
    return pedidos


def test_a_chamada_leva_a_chave_e_o_cabecalho_da_ponte_do_pagamento(monkeypatch):
    pedidos = _rede(monkeypatch, httpx.Response(200, json={"ok": True}))
    assert fpsl_ponte._pagamento_na_interna("POST", "/ciente", {"artefato_id": 7}) == {"ok": True}
    assert fpsl_ponte._pagamento_na_interna("GET", "/arquivo", {"lote_id": 2}) == {"ok": True}
    (m1, u1, k1), (m2, u2, k2) = pedidos
    assert (m1, u1) == ("POST", ponte_fpsl_interno.BASE + "/api/pagamento/ciente") and k1["json"] == {"artefato_id": 7} and k1["params"] is None
    assert (m2, u2) == ("GET", ponte_fpsl_interno.BASE + "/api/pagamento/arquivo") and k2["params"] == {"lote_id": 2} and k2["json"] is None
    for k in (k1, k2):
        assert k["headers"] == {"X-Interno-Key": "chave-do-servico", "X-Ponte-Pagamento": "1"}
        assert k["timeout"] == 60.0


@pytest.mark.parametrize("resposta", [httpx.Response(404, json={"detail": "Not Found"}), httpx.Response(500, text="erro"),
                                      httpx.Response(200, text="<html>"), httpx.ConnectError("recusada")])
def test_erro_da_interna_vira_fpsl_indisponivel(monkeypatch, resposta):
    _rede(monkeypatch, resposta)
    with pytest.raises(fpsl_ponte.FpslIndisponivel):
        fpsl_ponte._pagamento_na_interna("GET", "/quadro", {})


@pytest.mark.parametrize("caminho", ["pagamento/quadro", "/pagamento/varrer", "Pagamento/enviar", "pagamento"])
def test_a_passagem_do_operacional_nao_leva_ao_pagamento_nem_para_quem_tem_todas_as_telas(monkeypatch, caminho):
    monkeypatch.setattr(registro_telas, "pode_acessar", lambda usuario, tela: True)
    with pytest.raises(ponte_fpsl_interno.CaminhoInvalido):
        ponte_fpsl_interno.conferir({"login": "owner"}, caminho, "POST")


def test_a_passagem_continua_levando_o_resto(monkeypatch):
    monkeypatch.setattr(registro_telas, "pode_acessar", lambda usuario, tela: True)
    for caminho in ("os/17253", "os/17253/equipamento/3938/weso", "checklist/lista", "pagamentos"):
        ponte_fpsl_interno.conferir({"login": "owner"}, caminho, "POST")
