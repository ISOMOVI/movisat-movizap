"""Pagamento técnicos (10/12/2026) — mockup aprovado por ele: "mockup perfeito".

🚨 Escrito ANTES do código. Os dados têm o FORMATO REAL (medido em produção em
10/12): `valores` com as chaves do Bitrix do formulário 336, `orcamento` como a
linha do banco (`ordens_os` bigint[], `total_centavos`), artefato como o quadro
do Serviço dos técnicos (`valor_pagamento`/`valor_km` em reais, `tecnico_id` do
Harmonit). Nada lê nem escreve em produção: a regra é pura (`montar`) e as rotas
usam dublê NA BORDA (`pagamento_tecnicos.carregar` e a escrita).
"""
import datetime as dt
import sys
from pathlib import Path

import pytest

sys.path.insert(0, "/home/claude/movizap_painel")

from movizap import pagamento_tecnicos as pt  # noqa: E402

CPF_FRANCK = "21645959805"
CNPJ_FRANCK = "64977724000172"
FRANCK = {"contato_id": 56298, "cpf": CPF_FRANCK, "cnpj": CNPJ_FRANCK,
          "nome": "Franck | Campinas - SP", "harmonit_tecnico_id": 14262}
PEDRO = {"contato_id": 91383, "cpf": "39536860899", "cnpj": "",
         "nome": "Felipe Aguilar", "harmonit_tecnico_id": 14316}
FICHAS = {CPF_FRANCK: FRANCK, CNPJ_FRANCK: FRANCK, "39536860899": PEDRO}
ETAPA = 9001
HOJE = dt.date(2026, 12, 10)  # quinta: o pagamento é amanhã, 11/12


def sol(i, dia, nome, sobrenome, *, cpf="", cnpj="", orc=None, os_=None, valor="",
        etapa=ETAPA, desfecho=None):
    v = {"CONTACT_NAME": nome, "CONTACT_LAST_NAME": sobrenome, "DEAL_COMMENTS": "80,00",
         "CONTACT_UF_CRM_1646331183902": cpf, "CONTACT_UF_CRM_1647878128": cnpj,
         "DEAL_UF_CRM_DEAL_1729011424110": orc or [],
         "DEAL_UF_CRM_DEAL_1707489721530": os_ or [],
         "DEAL_UF_CRM_DEAL_1704743556137": valor}
    return {"id": i, "criada_em": dt.datetime(2026, 12, dia, 13, 0, tzinfo=dt.timezone.utc),
            "valores": v, "card_id": i + 100000, "etapa_id": etapa, "desfecho": desfecho}


def orc(numero, contato, total, ordens, cancelado=False):
    return {"numero": numero, "tecnico_contato_id": contato, "total_centavos": total,
            "ordens_os": ordens, "cancelado": cancelado, "tecnico_nome": "x"}


def art(os_, tec, pag, km=0.0, coluna="movimentacao", id_=None):
    return {"id": id_ or os_, "numero_os": os_, "tecnico_id": tec, "tecnico_nome": "Franck",
            "valor_pagamento": pag, "valor_km": km, "coluna": coluna}


def montar(sols, orcs=None, arts=None, internos=frozenset({"erika", "erika ito"}), estados=None):
    return pt.montar(sols, fichas=FICHAS, orcamentos={o["numero"]: o for o in (orcs or [])},
                     artefatos=arts, internos=set(internos), estados=estados or {},
                     etapa_id=ETAPA, hoje=HOJE)


# ------------------------------------------------------------- os campos
def test_dinheiro_do_tecnico_em_centavos():
    assert pt.centavos("1.010,10") == 101010
    assert pt.centavos("156,60") == 15660
    assert pt.centavos("R$ 300") == 30000
    assert pt.centavos("239.40") == 23940
    assert pt.centavos("") is None


def test_os_em_lista_com_virgula_dentro():
    assert pt.numeros(["17006,17007, 17008"]) == [17006, 17007, 17008]
    assert pt.numeros(["17166", "17166"]) == [17166]


# ------------------------------------------------------ o dia de pagamento
def test_pago_na_sexta_da_semana_e_fim_de_semana_vai_para_a_seguinte():
    assert pt.dia_de_pagamento(dt.date(2026, 12, 10)) == dt.date(2026, 12, 11)  # qui -> sex
    assert pt.dia_de_pagamento(dt.date(2026, 12, 11)) == dt.date(2026, 12, 11)  # sex -> sex
    assert pt.dia_de_pagamento(dt.date(2026, 12, 12)) == dt.date(2026, 12, 18)  # sáb -> sex seguinte


def test_o_trabalho_desta_semana_e_pago_amanha_e_o_atrasado_entra_com_selo():
    r = montar([sol(1, 9, "Franck", "Salustiano", cpf=CPF_FRANCK, orc=[24], os_=[17186], valor="239,40"),
                sol(2, 3, "Franck", "Salustiano", cpf=CPF_FRANCK, orc=[15], os_=[17166], valor="300,00")],
               orcs=[orc(24, 56298, 23940, [17186]), orc(15, 56298, 30000, [17166])],
               arts={17186: art(17186, 14262, 239.4), 17166: art(17166, 14262, 300.0)})
    g = r["grupos"][0]
    assert r["dia_de_pagamento"] == "11/12" and g["dia_de_pagamento"] == "11/12"
    atrasos = {p["id"]: p["atrasado_de"] for p in g["pedidos"]}
    assert atrasos == {1: None, 2: "04/12"}


# ------------------------------------------------------------- o grupo
def test_agrupa_pelo_documento_mesmo_com_nome_escrito_de_dois_jeitos():
    r = montar([sol(1, 9, "Franck", "Salustiano", cpf=CPF_FRANCK, os_=[1], valor="10,00"),
                sol(2, 9, "Franck Salustiano", "Salustiano", cnpj=CNPJ_FRANCK, os_=[2], valor="5,00")],
               arts={})
    assert len(r["grupos"]) == 1
    g = r["grupos"][0]
    assert g["tecnico_contato_id"] == 56298 and g["pedido_centavos"] == 1500
    assert g["documento"].endswith("-05") and CPF_FRANCK not in str(r)
    assert [p["nome"] for p in g["pedidos"]] == ["Franck Salustiano", "Franck Salustiano"]


def test_so_os_pedidos_da_coluna_entram():
    r = montar([sol(1, 9, "Franck", "S", cpf=CPF_FRANCK, os_=[1], valor="1,00"),
                sol(2, 9, "Franck", "S", cpf=CPF_FRANCK, os_=[2], valor="1,00", etapa=883),
                sol(3, 9, "Franck", "S", cpf=CPF_FRANCK, os_=[3], valor="1,00", desfecho="resolvido")],
               arts={})
    assert [p["id"] for p in r["grupos"][0]["pedidos"]] == [1]


# ------------------------------------------------------ a conferência
def test_confere_pelo_orcamento_e_pelo_erp():
    r = montar([sol(1, 9, "Franck", "S", cpf=CPF_FRANCK, orc=[7], os_=[17153], valor="271,00")],
               orcs=[orc(7, 56298, 27100, [17153])], arts={17153: art(17153, 14262, 271.0)})
    p = r["grupos"][0]["pedidos"][0]
    assert p["conferido"] is True and p["divergencias"] == []
    assert r["grupos"][0]["conferidos"] == 1


def test_divergencia_de_valor_e_dita_campo_a_campo_com_os_dois_numeros():
    r = montar([sol(1, 10, "Felipe", "Aguilar", cpf="39536860899", orc=[48], os_=[17132], valor="393,80")],
               orcs=[orc(48, 91383, 29380, [17132])], arts={17132: art(17132, 14316, 263.8, 30.0)})
    p = r["grupos"][0]["pedidos"][0]
    textos = [d["texto"] for d in p["divergencias"]]
    assert "pedido R$ 393,80, orçamento R$ 293,80 (a mais R$ 100,00)" in textos
    assert "pedido R$ 393,80, ERP R$ 293,80 (a mais R$ 100,00)" in textos
    assert {d["campo"] for d in p["divergencias"]} == {"valor"}
    assert r["grupos"][0]["para_resolver"] == 1


def test_orcamento_antigo_com_valor_batendo_com_a_os_nao_e_divergencia():
    """Resposta 2: *"estando certo e com valor batendo com a OS, tranquilo"*."""
    r = montar([sol(1, 9, "Franck", "S", cpf=CPF_FRANCK, orc=[1711], os_=[17149], valor="285,00")],
               arts={17149: art(17149, 14262, 285.0)})
    p = r["grupos"][0]["pedidos"][0]
    assert p["conferido"] is True
    assert any("numeração antiga" in i for i in p["info"])


def test_orcamento_de_outro_tecnico_e_os_fora_do_quadro():
    r = montar([sol(1, 9, "Franck", "S", cpf=CPF_FRANCK, orc=[1], os_=[12217], valor="70,00")],
               orcs=[orc(1, 127350, 7000, [12217])], arts={})
    campos = {d["campo"] for d in r["grupos"][0]["pedidos"][0]["divergencias"]}
    assert campos == {"tecnico", "os_erp"}


def test_duplicado_diz_qual_pedido_e_a_data():
    r = montar([sol(8060, 3, "Franck", "S", cpf=CPF_FRANCK, os_=[12217], valor="70,00", etapa=883),
                sol(8061, 3, "Franck", "S", cpf=CPF_FRANCK, os_=[12217], valor="70,00")], arts={})
    p = r["grupos"][0]["pedidos"][0]
    assert p["duplicado"] == [{"pedido_id": 8060, "os": [12217], "data": "03/12", "anterior": True}]
    assert "OS 12217 também pedida no #8060 em 03/12" in [d["texto"] for d in p["divergencias"]]


def test_substituido_e_descartado_saem_do_duplicado_e_da_soma():
    est = {8060: {"estado": "substituido", "motivo": "substituído pelo #8061", "substituido_por": 8061}}
    r = montar([sol(8060, 3, "Franck", "S", cpf=CPF_FRANCK, os_=[12217], valor="70,00"),
                sol(8061, 3, "Franck", "S", cpf=CPF_FRANCK, os_=[12217], valor="70,00")],
               arts={}, estados=est)
    g = r["grupos"][0]
    assert g["pedido_centavos"] == 7000
    novo = next(p for p in g["pedidos"] if p["id"] == 8061)
    assert novo["duplicado"] == []


# --------------------------------------------- à parte e sem técnico (9)
def test_usuario_interno_e_teste_ficam_a_parte_e_nao_somam():
    r = montar([sol(7413, 1, "Erika", "Ito", cpf="23634052856", os_=[12345], valor="129,90"),
                sol(5990, 1, "zz TESTE 23/11 Primeiro Nome", "zz", os_=[1], valor="1,00")], arts={})
    assert r["grupos"] == [] and r["sem_tecnico"]["pedidos"] == []
    assert {p["id"]: p["por_que"] for p in r["a_parte"]} == {
        7413: "usuário interno não é técnico pago", 5990: "pedido de teste"}


def test_sem_tecnico_identificado_e_so_visual():
    r = montar([sol(9, 9, "Fulano", "De Tal", cpf="11122233344", os_=[17196], valor="161,00")],
               arts={17196: art(17196, None, 161.0)})
    st = r["sem_tecnico"]
    assert st["titulo"] == "sem técnico identificado"
    assert [p["id"] for p in st["pedidos"]] == [9] and st["pedido_centavos"] == 16100
    assert r["grupos"] == []


def test_erp_mudo_nao_derruba_e_diz():
    r = montar([sol(1, 9, "Franck", "S", cpf=CPF_FRANCK, os_=[1], valor="10,00")], arts=None)
    p = r["grupos"][0]["pedidos"][0]
    assert r["erp_respondeu"] is False
    assert any("ERP não respondeu" in i for i in p["info"])


# --------------------------------------------- o aviso do Preparar (8)
# 🔵 16/12 (dele): *"só as aprovadas seguem"*. A conferência do Preparar deixou de só listar: serviço sem pedido
# aprovado é TRAVA (o nome do teste ficou; a regra de 10/12, "nada é barrado", foi trocada por ele).
def test_previa_do_preparar_lista_o_que_vai_sem_acordo_e_nao_barra():
    r = montar([sol(1, 9, "Franck", "S", cpf=CPF_FRANCK, orc=[7], os_=[17153], valor="271,00"),
                sol(2, 9, "Franck", "S", cpf=CPF_FRANCK, os_=[17154], valor="999,00")],
               orcs=[orc(7, 56298, 27100, [17153])],
               arts={17153: art(17153, 14262, 271.0, id_=78), 17154: art(17154, 14262, 50.0, id_=79),
                     17155: art(17155, 14262, 10.0, id_=80)},
               estados={1: {"estado": "aprovado"}})
    pedidos = r["grupos"][0]["pedidos"]
    por_id = {78: art(17153, 14262, 271.0, id_=78), 79: art(17154, 14262, 50.0, id_=79),
              80: art(17155, 14262, 10.0, id_=80), 81: art(17196, None, 1.0, id_=81)}
    v = pt.previa_do_preparar([78, 79, 80, 81], artefatos_por_id=por_id, pedidos=pedidos)
    assert v["sem_pendencia"] == [78]
    texto = {x["numero_os"]: x["texto"] for x in v["pendencias"]}
    assert texto[17155] == "sem pedido aprovado: o técnico não pediu o pagamento desta OS"
    assert texto[17154] == "pedido #2 ainda sem pedido aprovado na coluna Pagamento técnicos"
    assert all(x.get("trava") for x in v["pendencias"]), "nada sem pedido aprovado entra no lote"
    assert texto[17196] == "sem técnico identificado: não gera pagamento"


# ------------------------------------------------------------ as rotas
@pytest.fixture()
def cliente(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from movizap import auth, banco, rotas_pagamento_tecnicos_1012 as rotas
    from movizap.config import settings
    banco.abrir()
    app = FastAPI()
    app.include_router(rotas.router)
    dados = {"solicitacoes": [sol(1, 9, "Franck", "S", cpf=CPF_FRANCK, orc=[7], os_=[17153], valor="271,00")],
             "fichas": FICHAS, "orcamentos": {7: orc(7, 56298, 27100, [17153])},
             "artefatos": {17153: art(17153, 14262, 271.0, id_=78)}, "internos": set(), "estados": {}}
    monkeypatch.setattr(pt, "carregar", lambda: dados)
    monkeypatch.setattr(pt, "etapa_id", lambda: ETAPA)
    gravados = []
    monkeypatch.setattr(pt, "mudar_estado",
                        lambda i, e, m, a: gravados.append((i, e, m)) or {"ok": True, "id": i, "estado": e})
    with TestClient(app) as c:
        c.h = {"Authorization": "Bearer " + auth.criar_token(settings.admin_login)}
        c.gravados = gravados
        yield c


def test_rota_dos_grupos_e_a_prevista(cliente):
    r = cliente.get("/api/pagamento-tecnicos/grupos", headers=cliente.h)
    assert r.status_code == 200
    assert r.json()["grupos"][0]["pedidos"][0]["conferido"] is True
    assert cliente.get("/api/pagamento-tecnicos/grupos").status_code == 401
    v = cliente.post("/api/pagamento-tecnicos/preparar/previa", json={"artefatos": [78]}, headers=cliente.h)
    assert v.status_code == 200 and v.json()["pendencias"][0]["numero_os"] == 17153


def test_rota_do_estado_grava_pela_regra(cliente):
    r = cliente.post("/api/pagamento-tecnicos/pedido/1/estado",
                     json={"estado": "aprovado"}, headers=cliente.h)
    assert r.status_code == 200 and cliente.gravados == [(1, "aprovado", None)]


def test_descartar_sem_motivo_e_recusado_com_a_frase():
    with pytest.raises(pt.Recusa, match="motivo"):
        pt.mudar_estado(1, "descartado", "  ", None)


def test_o_prefixo_nao_cai_no_curinga_dos_paineis():
    fonte = Path(pt.__file__).with_name("rotas_pagamento_tecnicos_1012.py").read_text(encoding="utf-8")
    assert "/api/paineis/" not in fonte.split('"""', 2)[2]


def test_a_migracao_registra_a_versao_no_formato_do_aplicador():
    sql = (Path(pt.__file__).parent.parent / "migracoes" / "146_pagamento_tecnicos.sql").read_text(encoding="utf-8")
    assert "VALUES ('146', now()," in sql
    assert "'pagamento_tecnicos_etapa_id'" in sql and "ordem" in sql
