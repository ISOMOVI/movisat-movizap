"""Pagamento técnicos × data de corte (11/12/2026).

🔵 Dele: *"Se tiver alguma OS antes [do corte] exiba ela neste, mas informe
isso - e se houver pedido de técnico de OS antes da data corte, consulte apenas
ela - para as próximas"*.

Pedido ABERTO NA COLUNA cuja OS não está no Serviço dos técnicos faz o MoviZap
pedir ao FPSL só aquela OS (`fpsl_ponte.trazer_os_do_pedido`), e a conferência
diz quando a OS é anterior ao corte.

🚨 Escrito ANTES do código. Nada fala com o FPSL: o dublê está NA BORDA (o
`_postar` da ponte, com o corpo no formato real da rota `/api/pagamento/varrer`)
e a regra é exercitada com as linhas no formato de produção.
"""
import datetime as dt
import sys

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")

from movizap import fpsl_ponte  # noqa: E402
from movizap import pagamento_tecnicos as pt  # noqa: E402

ETAPA = 9001
PEDRO = {"contato_id": 91383, "cpf": "39536860899", "cnpj": "",
         "nome": "Felipe Aguilar", "harmonit_tecnico_id": 14316}


def sol(i, nome, *, os_, valor="425,30", orc=None, etapa=ETAPA, desfecho=None):
    v = {"CONTACT_NAME": nome, "CONTACT_LAST_NAME": "", "DEAL_COMMENTS": "x",
         "CONTACT_UF_CRM_1646331183902": "39536860899", "CONTACT_UF_CRM_1647878128": "",
         "DEAL_UF_CRM_DEAL_1729011424110": orc or [],
         "DEAL_UF_CRM_DEAL_1707489721530": os_,
         "DEAL_UF_CRM_DEAL_1704743556137": valor}
    return {"id": i, "criada_em": dt.datetime(2026, 12, 7, 13, 0, tzinfo=dt.timezone.utc),
            "valores": v, "card_id": i + 100000, "etapa_id": etapa, "desfecho": desfecho}


def art(os_, pag, km=0.0, **extra):
    return {"id": os_, "numero_os": os_, "tecnico_id": 14316, "tecnico_nome": "Pedro Felipe",
            "valor_pagamento": pag, "valor_km": km, "coluna": "movimentacao", **extra}


@pytest.fixture(autouse=True)
def limpo(monkeypatch):
    monkeypatch.setattr(pt, "_PEDIDAS", {})


@pytest.fixture()
def ponte(monkeypatch):
    """O FPSL de mentira, na borda: guarda o que foi postado e responde como a rota."""
    chamadas = []
    estado = {"resposta": lambda corpo: {"ok": True, "os": {str(n): "no_quadro"
                                                           for n in corpo["os_do_pedido"]}}}

    def postar(caminho, corpo):
        chamadas.append((caminho, corpo))
        return estado["resposta"](corpo)

    monkeypatch.setattr(fpsl_ponte, "_postar", postar)
    relido = {17006: art(17006, 130.0, 35.3, antes_do_corte=True, por_pedido="pedido #8258",
                         data_os="13/10/2026 16:41:00")}
    monkeypatch.setattr(pt, "_artefatos_do_erp", lambda: dict(relido))
    return chamadas, estado


def test_pedido_aberto_com_os_fora_do_quadro_pede_so_essa_os(ponte):
    chamadas, _ = ponte
    saida = pt._trazer_os_dos_pedidos(
        [sol(8258, "Felipe Aguilar", os_=["17006"]), sol(9465, "Felipe Aguilar", os_=["17132"])],
        {}, {17132: art(17132, 230.0, 63.8)}, ETAPA, agora=1000.0)
    assert chamadas == [("/api/pagamento/varrer",
                         {"horas": None, "os_do_pedido": [17006], "pedido": "pedido #8258",
                          "por": "pagamento técnicos"})]
    # entrou no quadro: os artefatos são relidos
    assert 17006 in saida and saida[17006]["antes_do_corte"] is True


def test_tudo_no_quadro_nao_chama_o_fpsl(ponte):
    chamadas, _ = ponte
    arte = {17132: art(17132, 230.0, 63.8)}
    assert pt._trazer_os_dos_pedidos([sol(9465, "Felipe Aguilar", os_=["17132"])],
                                     {}, arte, ETAPA, agora=1000.0) is arte
    assert chamadas == []


@pytest.mark.parametrize("pedido,estados", [
    (sol(1, "Felipe Aguilar", os_=["17006"], etapa=883), {}),              # fora da coluna
    (sol(2, "Felipe Aguilar", os_=["17006"], desfecho="resolvido"), {}),   # card finalizado
    (sol(3, "Felipe Aguilar", os_=["17006"]), {3: {"estado": "substituido"}}),
    (sol(4, "Felipe Aguilar", os_=["17006"]), {4: {"estado": "descartado"}}),
    (sol(5, "Felipe Aguilar", os_=["17006"]), {5: {"estado": "pago"}}),
    (sol(6, "zz TESTE 23/11", os_=["17006"]), {}),                         # pedido de teste
])
def test_so_pedido_vivo_da_coluna_puxa_os(ponte, pedido, estados):
    chamadas, _ = ponte
    pt._trazer_os_dos_pedidos([pedido], estados, {}, ETAPA, agora=1000.0)
    assert chamadas == []


def test_os_que_o_fpsl_nao_tem_nao_e_pedida_de_novo_por_10_minutos(ponte):
    chamadas, estado = ponte
    estado["resposta"] = lambda corpo: {"ok": True, "os": {"16925": "fora_do_cache"}}
    pedidos = [sol(6766, "Felipe Aguilar", os_=["16925"])]
    arte = {}
    assert pt._trazer_os_dos_pedidos(pedidos, {}, arte, ETAPA, agora=1000.0) is arte
    pt._trazer_os_dos_pedidos(pedidos, {}, arte, ETAPA, agora=1000.0 + 599)
    assert len(chamadas) == 1
    pt._trazer_os_dos_pedidos(pedidos, {}, arte, ETAPA, agora=1000.0 + 601)
    assert len(chamadas) == 2


def test_fpsl_fora_do_ar_nao_derruba_a_tela(monkeypatch):
    def cai(caminho, corpo):
        raise fpsl_ponte.FpslIndisponivel("zz fora do ar")

    monkeypatch.setattr(fpsl_ponte, "_postar", cai)
    arte = {}
    assert pt._trazer_os_dos_pedidos([sol(8258, "Felipe Aguilar", os_=["17006"])],
                                     {}, arte, ETAPA, agora=1000.0) is arte


def test_quadro_que_nao_respondeu_nao_pede_nada(ponte):
    chamadas, _ = ponte
    assert pt._trazer_os_dos_pedidos([sol(8258, "Felipe Aguilar", os_=["17006"])],
                                     {}, None, ETAPA, agora=1000.0) is None
    assert chamadas == []


def test_a_conferencia_informa_a_os_anterior_ao_corte():
    p = pt.normalizar(sol(8258, "Felipe Aguilar", os_=["17006"], valor="165,30"))
    antiga = {17006: art(17006, 130.0, 35.3, antes_do_corte=True, por_pedido="pedido #8258",
                         data_os="13/10/2026 16:41:00")}
    c = pt.conferir_pedido(p, ficha=PEDRO, orcamentos={}, artefatos=antiga, outros=[])
    assert c["info"] == ["OS 17006 é anterior à data de corte do Serviço dos técnicos "
                         "(13/10/2026): entrou pelo pedido do técnico"]
    # 🚨 informar não é divergir: o pedido que bate segue conferido
    assert c["divergencias"] == [] and c["conferido"] is True
    # OS dentro do corte não ganha a frase
    nova = {17006: art(17006, 130.0, 35.3, antes_do_corte=False)}
    assert pt.conferir_pedido(p, ficha=PEDRO, orcamentos={}, artefatos=nova, outros=[])["info"] == []
