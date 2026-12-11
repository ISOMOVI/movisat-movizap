"""Duplicado no FORMULÁRIO PÚBLICO de pagamento (10/12/2026) — resposta 6 dele:
*"avisa que já foi pedido com log na tela do form ... ou talvez avisar que já
foi e perguntar se quer substituir o primeiro pelo segundo"*.

🚨 Escrito ANTES do código. Formato REAL: `valores` com as chaves do Bitrix do
formulário 336; solicitação como a linha do banco; log como
`pagamento_pedido_log`. Nada grava: a leitura e a escrita são dubladas na borda
(`checar_duplicados`, `substituir`). Os outros 14 formulários são lidos do
banco (só leitura) para provar que nunca passam por aqui.
"""
import datetime as dt
import sys

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")

from movizap import pagamento_tecnicos as pt  # noqa: E402

CPF = "21645959805"
UTC = dt.timezone.utc


def valores(os_, cpf=CPF, cnpj=""):
    return {"CONTACT_NAME": "Franck", "CONTACT_LAST_NAME": "Salustiano",
            "CONTACT_UF_CRM_1646331183902": cpf, "CONTACT_UF_CRM_1647878128": cnpj,
            "DEAL_UF_CRM_DEAL_1707489721530": os_, "DEAL_UF_CRM_DEAL_1729011424110": ["16"],
            "DEAL_UF_CRM_DEAL_1704743556137": "70,00"}


def sol(i, dia, os_, cpf=CPF):
    return {"id": i, "criada_em": dt.datetime(2026, 12, dia, 18, 0, tzinfo=UTC), "valores": valores(os_, cpf)}


def test_mesmo_tecnico_ve_numero_data_estado_e_log():
    logs = {8060: [{"estado": "devolvido", "motivo": "falta a nota", "em": dt.datetime(2026, 12, 4, 13, 0, tzinfo=UTC)}]}
    d = pt.duplicados_de(valores(["12217"]), [sol(8060, 3, ["12217"])],
                         {8060: {"estado": "devolvido"}}, logs)
    assert d == [{"pedido_id": 8060, "os": [12217], "mesmo_tecnico": True, "data": "03/12",
                  "estado": "devolvido para correção", "pode_substituir": True,
                  "log": [{"quando": "03/12 15:00", "o_que": "enviado"},
                          {"quando": "04/12 10:00", "o_que": "devolvido para correção — falta a nota"}]}]


def test_outro_tecnico_so_sabe_que_a_os_ja_foi_pedida():
    d = pt.duplicados_de(valores(["12217"]), [sol(77, 3, ["12217"], cpf="39536860899")], {}, {})
    assert d == [{"os": [12217], "mesmo_tecnico": False}]


def test_aprovado_e_pago_nao_se_substituem_e_descartado_nao_conta():
    est = {1: {"estado": "aprovado"}, 2: {"estado": "pago"}, 3: {"estado": "descartado"},
           4: {"estado": "substituido"}}
    d = pt.duplicados_de(valores(["9"]), [sol(1, 3, ["9"]), sol(2, 3, ["9"]), sol(3, 3, ["9"]),
                                          sol(4, 3, ["9"])], est, {})
    assert [(x["pedido_id"], x["pode_substituir"]) for x in d] == [(1, False), (2, False)]


def test_sem_os_repetida_nao_ha_aviso():
    assert pt.duplicados_de(valores(["17153"]), [sol(1, 3, ["12217"])], {}, {}) == []


DUP = [{"pedido_id": 8060, "os": [12217], "mesmo_tecnico": True, "data": "03/12",
        "estado": "em conferência no Financeiro", "pode_substituir": True, "log": []},
       {"os": [12217], "mesmo_tecnico": False}]


def test_so_o_formulario_de_pagamento_pergunta(monkeypatch):
    monkeypatch.setattr(pt, "checar_duplicados", lambda v, excluir=None: DUP)
    r = pt.conferir_envio("pagamento-tecnicos", valores(["12217"]), "")
    assert r["duplicados"] == DUP and "repete OS" in r["detail"]
    assert pt.conferir_envio("pagamento-tecnicos", valores(["12217"]), "substituir") is None
    assert pt.conferir_envio("pagamento-tecnicos", valores(["12217"]), "manter") is None


def test_os_outros_14_formularios_nunca_passam_por_aqui(monkeypatch):
    from movizap import banco
    banco.abrir()
    slugs = [r["slug"] for r in banco.varios("SELECT slug FROM formulario WHERE slug <> %s", (pt.SLUG,))]
    assert len(slugs) >= 14
    monkeypatch.setattr(pt, "checar_duplicados", lambda v, excluir=None: DUP)
    for s in slugs:
        assert pt.conferir_envio(s, valores(["12217"]), "") is None, s
        assert pt.depois_do_envio(s, 1, valores(["12217"]), "substituir") == [], s


def test_substituir_so_o_anterior_do_mesmo_tecnico_que_ainda_pode(monkeypatch):
    feitos = []
    monkeypatch.setattr(pt, "checar_duplicados", lambda v, excluir=None: DUP + [
        {"pedido_id": 1, "os": [12217], "mesmo_tecnico": True, "pode_substituir": False, "log": []}])
    monkeypatch.setattr(pt, "substituir", lambda novo, ant, at, motivo=None: feitos.append((novo, ant, motivo)))
    assert pt.depois_do_envio("pagamento-tecnicos", 9999, valores(["12217"]), "substituir") == [8060]
    assert feitos == [(9999, 8060, "substituído pelo #9999: o técnico confirmou no formulário")]
    assert pt.depois_do_envio("pagamento-tecnicos", 9999, valores(["12217"]), "manter") == []
