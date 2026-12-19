# -*- coding: utf-8 -*-
r"""A coluna "Pagamento técnicos" na aba Serviço dos técnicos (16/12/2026, migração 157).

🔵 Dele, 16/12: *"Na aba 'Financeiro' a coluna inteira de pagamento técnicos, e suas
amarrações, chegadas e saídas, deve ir para a aba 'Serviço dos Técnicos' - deverá ser a
primeira coluna com o mesmo nome mesmo. O botão 'aprovar' são os itens que aparecerão na
coluna movimentação apenas. Então na coluna movimentação só aparece os valores que foram
clicados em aprovados pelo operador. Os itens aprovados, se forem antes da data de corte,
consultam mesmo assim. Restante do fluxo segue normalmente."*

O que se protege:
  · a etapa e TODO card de pedido de pagamento moram na aba `PNL_1.6`; o Financeiro
    (`PNL_1.4`) não tem mais a coluna nem card de pagamento, aberto ou finalizado;
  · as rotas da coluna pedem a tela `PNL_1.6` (quem só tem o Financeiro leva 403);
  · o quadro do Serviço dos técnicos abre com "Pagamento técnicos" em 1º lugar;
  · a Movimentação só traz OS de pedido APROVADO; o card refaz os totais, card que
    fica sem serviço sai, e o que ficou de fora é CONTADO (`sem_aprovacao`);
  · pedido aprovado conta mesmo com OS anterior ao corte (o corte não entra na conta);
    aberto, devolvido, descartado e finalizado não contam.

🚨 O dublê fica na BORDA (`fpsl_ponte.quadro_do_pagamento`) e devolve o formato real do
quadro do FPSL (chaves lidas da produção em 16/12). O que o teste grava leva a MARCA e sai.
"""
import copy
import inspect
import json
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, fpsl_ponte, main, paineis  # noqa: E402
from movizap import pagamento_tecnicos as pt  # noqa: E402
from movizap import rotas_pagamento_tecnicos_1012 as rp  # noqa: E402

MARCA = "Zz Teste Aba2 1612"
LOGIN = "teste_aba2_1612"
OS_A, OS_B, OS_C, OS_VELHA = 909711, 909712, 909713, 909001   # fictícias


def _artefato(i, numero_os, pagamento, km, **mais):
    return {"id": i, "numero_os": numero_os, "valor_pagamento": pagamento, "valor_km": km, "coluna": "movimentacao",
            "cliente": "CLIENTE", "cliente_id": 1, "data_os": "10/12/2026 09:00:00", "semaforo": "verde",
            "tecnico_id": 14262, "tecnico_nome": "Franck", "termo": None, "tipo_nome": "INSTALAÇÃO",
            "orcamento_numero": None, "orcamento_total": None, "sem_orcamento": True, "por_pedido": False,
            "antes_do_corte": False, "lote_id": None, "comprovante_arquivo": None, "comprovante_dispensa": None,
            "valor_do_comprovante": None, "justificativa": None, "ciente_em": None, "devolvido_em": None,
            "datascope_form_state": None, "etapa_nossa": None, "n_oficinas": 0, "situacao_do_erp": None,
            "situacao_id_os": 15694, "status_str": "Finalizado", **mais}


def _quadro():
    return {"desde": "2026-11-01", "varrido_em": "2026-12-16T08:10:00+00:00", "escondidos_pela_data": 56, "artefatos": 5,
            "colunas": [
                {"chave": "movimentacao", "total": 2, "cards": [
                    {"tecnico_id": 14262, "tecnico_nome": "Franck", "pode_preparar": True, "total_pagamento": 330.0, "total_km": 45.5,
                     "artefatos": [_artefato(1, OS_A, 100.0, 20.5), _artefato(2, OS_B, 130.0, 25.0),
                                   _artefato(3, OS_VELHA, 100.0, 0.0, antes_do_corte=True, por_pedido=True)]},
                    {"tecnico_id": 14300, "tecnico_nome": "Outro", "pode_preparar": True, "total_pagamento": 80.0, "total_km": 0.0,
                     "artefatos": [_artefato(4, OS_C, 80.0, 0.0, tecnico_id=14300, tecnico_nome="Outro")]}]},
                {"chave": "preparacao", "total": 0, "cards": []},
                {"chave": "validacao", "total": 1, "cards": [
                    {"lote": 8, "tecnico_id": 14262, "tecnico_nome": "Franck", "total_pagamento": 50.0, "total_km": 0.0,
                     "artefatos": [_artefato(9, 909799, 50.0, 0.0, coluna="validacao", lote_id=8)]}]},
                {"chave": "procfy", "total": 0, "cards": []},
                {"chave": "enviado", "total": 0, "cards": []}]}


def limpar():
    banco.abrir()
    banco.executar("DELETE FROM pagamento_pedido_log WHERE solicitacao_id IN "
                   "(SELECT id FROM formulario_solicitacao WHERE valores->>'DEAL_COMMENTS' = %s)", (MARCA,))
    banco.executar("DELETE FROM pagamento_pedido WHERE solicitacao_id IN "
                   "(SELECT id FROM formulario_solicitacao WHERE valores->>'DEAL_COMMENTS' = %s)", (MARCA,))
    banco.executar("DELETE FROM pipeline_card WHERE solicitacao_id IN "
                   "(SELECT id FROM formulario_solicitacao WHERE valores->>'DEAL_COMMENTS' = %s)", (MARCA,))
    banco.executar("DELETE FROM formulario_solicitacao WHERE valores->>'DEAL_COMMENTS' = %s", (MARCA,))
    banco.executar("DELETE FROM tela_concedida WHERE atendente_id IN (SELECT id FROM atendente WHERE login LIKE %s)", (LOGIN + "%",))
    banco.executar("DELETE FROM atendente WHERE login LIKE %s", (LOGIN + "%",))


@pytest.fixture(scope="module", autouse=True)
def base():
    limpar()
    yield
    limpar()


def _pedido(os_texto, estado=None, desfecho=None):
    """Um pedido de pagamento de sentinela, com card na coluna."""
    form = banco.um("SELECT id FROM formulario WHERE slug = %s", (pt.SLUG,))["id"]
    sol = banco.um("INSERT INTO formulario_solicitacao (formulario_id, valores) VALUES (%s, %s::jsonb) RETURNING id",
                   (form, json.dumps({pt.CAMPO["os"]: os_texto, pt.CAMPO["detalhe"]: MARCA, pt.CAMPO["nome"]: "Teste"})))["id"]
    etapa = banco.um("SELECT id, aba_id FROM pipeline_etapa WHERE id = %s", (pt.etapa_id(),))
    card = banco.um("INSERT INTO pipeline_card (aba_id, etapa_id, titulo, solicitacao_id) VALUES (%s, %s, %s, %s) RETURNING id",
                    (etapa["aba_id"], etapa["id"], MARCA, sol))["id"]
    if estado:
        with banco.cursor() as cur:
            pt._registrar(cur, sol, estado, MARCA if estado != "aprovado" else None, None)
    if desfecho:
        banco.executar("UPDATE pipeline_card SET desfecho = %s, desfecho_em = now() WHERE id = %s", (desfecho, card))
    return sol


# ── a migração 157: onde a coluna e os cards moram ─────────────────────────
def teste_a_etapa_e_os_cards_de_pagamento_moram_na_aba_servico_dos_tecnicos():
    banco.abrir()
    e = banco.um("SELECT e.titulo, a.codigo_tela FROM pipeline_etapa e JOIN painel_aba a ON a.id = e.aba_id WHERE e.id = %s",
                 (pt.etapa_id(),))
    assert e == {"titulo": "Pagamento técnicos", "codigo_tela": "PNL_1.6"}
    fora = banco.um("""SELECT count(*) AS n FROM pipeline_card c
                         JOIN formulario_solicitacao s ON s.id = c.solicitacao_id JOIN formulario f ON f.id = s.formulario_id
                         JOIN painel_aba a ON a.id = c.aba_id
                        WHERE f.slug = %s AND (a.codigo_tela <> 'PNL_1.6' OR c.etapa_id <> %s)""", (pt.SLUG, pt.etapa_id()))["n"]
    assert fora == 0, "há card de pedido de pagamento fora da coluna (aberto ou finalizado)"
    destino = banco.um("SELECT etapa_destino_id FROM formulario WHERE slug = %s", (pt.SLUG,))["etapa_destino_id"]
    assert destino == pt.etapa_id(), "a chegada do formulário é a própria coluna"


def teste_o_financeiro_nao_tem_mais_a_coluna_nem_card_de_pagamento():
    banco.abrir()
    for so_abertas in (True, False):
        q = paineis.quadro_da_aba("PNL_1.4", so_abertas=so_abertas)
        assert "Pagamento técnicos" not in [c["titulo"] for c in q["colunas"]]
        assert len(q["colunas"]) == 11   # 18/12 (migração 161): + "Dados corretos"
        assert not [c for col in q["colunas"] for c in col["cards"] if c.get("slug") == pt.SLUG]


# ── as rotas da coluna são da aba 2 ────────────────────────────────────────
def teste_as_rotas_da_coluna_pedem_a_tela_servico_dos_tecnicos():
    fonte = inspect.getsource(rp)
    assert "PNL_1.4" not in fonte.split('"""', 2)[2], "nenhuma rota da coluna pede mais a tela do Financeiro"
    assert fonte.count("Depends(_SERV)") == 7 and "_FIN" not in fonte.split('"""', 2)[2]
    banco.abrir()
    aid = banco.um("INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) VALUES (%s, %s, %s, 'x', 'atendimento', true) RETURNING id",
                   (MARCA, LOGIN, LOGIN + "@movisat.com.br"))["id"]
    banco.executar("INSERT INTO tela_concedida (atendente_id, codigo_tela, concedida_por) VALUES (%s, 'PNL_1.4', %s)", (aid, aid))
    app = FastAPI()
    app.include_router(rp.router)
    with TestClient(app) as c:
        cab = {"Authorization": f"Bearer {auth.criar_token(LOGIN)}"}
        assert c.get("/api/pagamento-tecnicos/grupos").status_code == 401
        assert c.get("/api/pagamento-tecnicos/grupos", headers=cab).status_code == 403, "só o Financeiro não basta"
        assert c.post("/api/pagamento-tecnicos/pedido/1/estado", json={"estado": "aprovado"}, headers=cab).status_code == 403
        assert c.post("/api/pagamento-tecnicos/concluir-pagos", headers=cab).status_code == 403


# ── a Movimentação só com o que foi aprovado ───────────────────────────────
def teste_o_filtro_deixa_so_as_os_aprovadas_e_refaz_as_contas():
    q = _quadro()
    fora = pt.so_aprovados_na_movimentacao(q, {OS_A, OS_VELHA, 909799})
    mov = q["colunas"][0]
    assert fora == 2 and mov["total"] == 1 and len(mov["cards"]) == 1, "o card do Outro ficou sem serviço e saiu"
    # 16/12 (fluxo): o que ficou fora não se perde -- vai numa lista só de consulta.
    assert [(x["numero_os"], x["tecnico"], x["valor_pagamento"], x["valor_km"]) for x in q["sem_aprovacao_lista"]] == [
        (OS_B, "Franck", 130.0, 25.0), (OS_C, "Outro", 80.0, 0.0)]
    franck = mov["cards"][0]
    assert [a["numero_os"] for a in franck["artefatos"]] == [OS_A, OS_VELHA], "aprovada anterior ao corte fica"
    assert franck["total_pagamento"] == 200.0 and franck["total_km"] == 20.5
    assert q["colunas"][2]["total"] == 1 and len(q["colunas"][2]["cards"][0]["artefatos"]) == 1, "as outras colunas não mudam"


def teste_sem_nada_aprovado_a_movimentacao_fica_vazia_e_conta_o_que_ficou_fora():
    q = _quadro()
    assert pt.so_aprovados_na_movimentacao(q, set()) == 4
    assert q["colunas"][0] == {"chave": "movimentacao", "total": 0, "cards": []}


def teste_so_pedido_aprovado_e_vivo_conta():
    antes = pt.os_aprovadas()
    assert not ({OS_A, OS_B, OS_C, OS_VELHA} & antes)
    na_coluna = pt.pedidos_na_coluna()
    _pedido(f"{OS_A}, {OS_VELHA}", "aprovado")
    _pedido(str(OS_B))                              # aberto
    _pedido(str(OS_C), "devolvido")
    _pedido("909714", "aprovado", desfecho="resolvido")   # aprovado, mas já finalizado
    agora = pt.os_aprovadas()
    assert agora - antes == {OS_A, OS_VELHA}
    assert pt.pedidos_na_coluna() == na_coluna + 3, "o finalizado não conta na coluna"


def teste_o_quadro_abre_com_pagamento_tecnicos_em_primeiro_e_a_movimentacao_filtrada(monkeypatch):
    banco.abrir()
    monkeypatch.setattr(fpsl_ponte, "quadro_do_pagamento", lambda: copy.deepcopy(_quadro()))
    monkeypatch.setattr(pt, "os_aprovadas", lambda: {OS_B})
    monkeypatch.setattr(pt, "pedidos_na_coluna", lambda: 12)
    q = main.quadro_do_servico(usuario={"id": 1, "owner": True})
    assert [c["chave"] for c in q["colunas"]] == ["pagamento_tecnicos", "movimentacao", "preparacao", "validacao", "procfy", "enviado"]
    assert q["colunas"][0] == {"chave": "pagamento_tecnicos", "nome": "Pagamento técnicos", "total": 12, "cards": []}
    mov = q["colunas"][1]
    assert [a["numero_os"] for c in mov["cards"] for a in c["artefatos"]] == [OS_B]
    assert q["sem_aprovacao"] == 3
    assert q["artefatos"] == 2, "o contador do cabeçalho acompanha o que a tela mostra (5 - 3)"


def teste_o_mesmo_quadro_entregue_duas_vezes_nao_ganha_a_coluna_em_dobro(monkeypatch):
    """16/12: a leitura do FPSL entrega um dicionário novo a cada pedido, mas a rota não pode depender disso."""
    banco.abrir()
    unico = _quadro()
    monkeypatch.setattr(fpsl_ponte, "quadro_do_pagamento", lambda: unico)
    monkeypatch.setattr(pt, "os_aprovadas", lambda: {OS_A, OS_B, OS_C, OS_VELHA})
    monkeypatch.setattr(pt, "pedidos_na_coluna", lambda: 2)
    for _ in range(3):
        q = main.quadro_do_servico(usuario={"id": 1, "owner": True})
        assert [c["chave"] for c in q["colunas"]].count("pagamento_tecnicos") == 1
        assert len(q["colunas"]) == 6


# ── 16/12 (11:30): filtro pela data do pedido e a data da origem dos valores ──
# 🔵 Dele: *"a primeira e nova coluna da aba 'serviços dos técnicos' precisa ter filtro de data do
# formulário pedido e + a data atual da origem dos valores"*.
import datetime as dt  # noqa: E402

CPF = "11144477735"


def _sol(i, dia, os_texto, valor="100,00"):
    """Uma linha de `carregar()["solicitacoes"]` no formato real (criada_em com fuso)."""
    return {"id": i, "criada_em": dt.datetime(2026, 12, dia, 15, 0, tzinfo=dt.timezone.utc), "card_id": 1000 + i, "etapa_id": 77, "desfecho": None,
            "valores": {pt.CAMPO["nome"]: "Fulano", pt.CAMPO["cpf"]: CPF, pt.CAMPO["os"]: os_texto, pt.CAMPO["valor"]: valor}}


def _montar(de=None, ate=None):
    fichas = {CPF: {"contato_id": 9, "cpf": CPF, "cnpj": None, "nome": "Fulano de Tal", "harmonit_tecnico_id": 5}}
    return pt.montar([_sol(1, 1, "909901"), _sol(2, 8, "909902", "50,00"), _sol(3, 15, "909903", "25,00")],
                     fichas=fichas, orcamentos={}, artefatos={}, internos=set(), estados={}, etapa_id=77,
                     hoje=dt.date(2026, 12, 16), de=de, ate=ate)


def teste_sem_periodo_vem_tudo_e_nada_fica_fora():
    d = _montar()
    assert d["pedidos"] == 3 and d["pedido_centavos"] == 17500 and d["fora_do_periodo"] == 0
    assert d["periodo"] == {"de": None, "ate": None}


def teste_o_periodo_filtra_pela_data_do_pedido_refaz_os_totais_e_conta_o_que_ficou_fora():
    d = _montar(de=dt.date(2026, 12, 8), ate=dt.date(2026, 12, 15))
    assert [p["id"] for g in d["grupos"] for p in g["pedidos"]] == [2, 3]
    assert d["pedidos"] == 2 and d["pedido_centavos"] == 7500 and d["grupos"][0]["pedido_centavos"] == 7500 and d["grupos"][0]["os"] == 2
    assert d["fora_do_periodo"] == 1 and d["periodo"] == {"de": "2026-12-08", "ate": "2026-12-15"}
    so_de = _montar(de=dt.date(2026, 12, 9))
    assert [p["id"] for g in so_de["grupos"] for p in g["pedidos"]] == [3] and so_de["fora_do_periodo"] == 2
    so_ate = _montar(ate=dt.date(2026, 12, 1))
    assert [p["id"] for g in so_ate["grupos"] for p in g["pedidos"]] == [1], "o dia do Até entra"
    vazio = _montar(de=dt.date(2027, 1, 1))
    assert vazio["grupos"] == [] and vazio["pedidos"] == 0 and vazio["fora_do_periodo"] == 3


def teste_o_duplicado_segue_sendo_visto_mesmo_com_o_anterior_fora_do_periodo():
    fichas = {CPF: {"contato_id": 9, "cpf": CPF, "cnpj": None, "nome": "Fulano de Tal", "harmonit_tecnico_id": 5}}
    d = pt.montar([_sol(1, 1, "909901"), _sol(2, 15, "909901")], fichas=fichas, orcamentos={}, artefatos={}, internos=set(),
                  estados={}, etapa_id=77, hoje=dt.date(2026, 12, 16), de=dt.date(2026, 12, 10), ate=None)
    (p,) = d["grupos"][0]["pedidos"]
    assert p["id"] == 2 and p["duplicado"], "o filtro de data não esconde que a OS já foi pedida antes"


def teste_a_rota_recusa_periodo_invertido_ou_data_torta_e_devolve_de_quando_sao_os_valores(monkeypatch):
    app = FastAPI()
    app.include_router(rp.router)
    visto = {}
    def falso(hoje=None, de=None, ate=None):
        visto["de"], visto["ate"] = de, ate
        return {"grupos": [], "erp_lido_em": "2026-12-16T08:10:00+00:00"}
    monkeypatch.setattr(pt, "grupos", falso)
    app.dependency_overrides[auth.get_usuario] = lambda: {"id": 1, "owner": True, "nome": "Dono"}
    with TestClient(app) as c:
        r = c.get("/api/pagamento-tecnicos/grupos?de=2026-12-08&ate=2026-12-15")
        assert r.status_code == 200 and visto == {"de": dt.date(2026, 12, 8), "ate": dt.date(2026, 12, 15)}
        assert r.json()["erp_lido_em"] == "2026-12-16T08:10:00+00:00"
        assert c.get("/api/pagamento-tecnicos/grupos").status_code == 200 and visto == {"de": None, "ate": None}
        r = c.get("/api/pagamento-tecnicos/grupos?de=2026-12-15&ate=2026-12-08")
        assert r.status_code == 400 and "período" in r.json()["detail"]
        assert c.get("/api/pagamento-tecnicos/grupos?de=15/12/2026").status_code == 400


def teste_a_data_da_origem_dos_valores_e_a_da_leitura_do_erp(monkeypatch):
    banco.abrir()
    monkeypatch.setattr(fpsl_ponte, "quadro_do_pagamento", lambda: copy.deepcopy(_quadro()))
    d = pt.grupos()
    assert d["erp_lido_em"] == "2026-12-16T08:10:00+00:00" and d["erp_respondeu"] is True
    def cai():
        raise RuntimeError("fora do ar")
    monkeypatch.setattr(fpsl_ponte, "quadro_do_pagamento", cai)
    d = pt.grupos()
    assert d["erp_lido_em"] is None and d["erp_respondeu"] is False


# ── 16/12 (11:40): o filtro é DENTRO do card aberto do técnico ──
# 🔵 Dele: *"ficou horrível o filtro, obviamente era dentro do card aberto, pois cada técnico é um fechamento"*.
def teste_cada_pedido_leva_a_data_inteira_para_o_filtro_do_card():
    d = _montar()
    assert [(p["id"], p["data"], p["data_iso"]) for g in d["grupos"] for p in g["pedidos"]] == [
        (1, "01/12", "2026-12-01"), (2, "08/12", "2026-12-08"), (3, "15/12", "2026-12-15")]


def teste_aprovar_os_conferidos_respeita_o_periodo_do_card(monkeypatch):
    visto = {}
    def falso(hoje=None, de=None, ate=None):
        visto["de"], visto["ate"] = de, ate
        return {"grupos": [{"tecnico_contato_id": 9, "harmonit_tecnico_id": 5, "pedidos": [{"id": 3, "estado": "aberto", "conferido": True}]}]}
    gravados = []
    monkeypatch.setattr(pt, "grupos", falso)
    monkeypatch.setattr(pt, "_registrar", lambda cur, sid, estado, motivo, por, substituido_por=None: gravados.append((sid, estado)))
    banco.abrir()
    r = pt.aprovar_conferidos(9, None, de=dt.date(2026, 12, 10), ate=dt.date(2026, 12, 16))
    assert visto == {"de": dt.date(2026, 12, 10), "ate": dt.date(2026, 12, 16)} and r["aprovados"] == [3] and gravados == [(3, "aprovado")]


# ── 16/12 (fluxo do fechamento, respostas dele) ───────────────────────────
# 🔵 Etapa 1: *"o objetivo não é aprovar com divergência, esse é justamente o trabalho do operador, encontrar onde a
# divergência está, se é no orçamento (OS) ou no pedido dele mesmo, por isso ele pode aprovar justificando ou alterar
# à mão ou pedir para gerar outro pedido"*. Etapa 2: *"a regra é eles pedirem ... só as aprovadas seguem"*.
# Etapa 6 e os demais ajustes: *"ok"* · *"os demais ajustes seus, também estão ok, com minhas ressalvas"*.
ART = {OS_A: {"id": 1, "numero_os": OS_A, "coluna": "movimentacao", "valor_pagamento": 100.0, "valor_km": 0.0, "tecnico_id": 5},
       OS_B: {"id": 2, "numero_os": OS_B, "coluna": "validacao", "valor_pagamento": 50.0, "valor_km": 0.0, "tecnico_id": 5}}


def _fluxo(estados=None, artefatos=ART, extra=()):
    fichas = {CPF: {"contato_id": 9, "cpf": CPF, "cnpj": None, "nome": "Fulano de Tal", "harmonit_tecnico_id": 5}}
    sols = [_sol(1, 1, str(OS_A)), _sol(2, 8, str(OS_B), "50,00"), _sol(3, 15, "909903", "25,00"), *extra]
    return pt.montar(sols, fichas=fichas, orcamentos={}, artefatos=artefatos, internos=set(), estados=estados or {},
                     etapa_id=77, hoje=dt.date(2026, 12, 16))


def _linha(d, pid):
    return next(p for g in d["grupos"] for p in g["pedidos"] if p["id"] == pid)


def teste_o_pedido_diz_as_os_que_nao_estao_nos_servicos():
    d = _fluxo()
    assert _linha(d, 1)["sem_servico"] == [] and _linha(d, 3)["sem_servico"] == [909903]
    assert _linha(_fluxo(artefatos=None), 3)["sem_servico"] == [], "ERP que não respondeu não acusa nada"


def teste_aprovado_so_desfaz_enquanto_o_servico_esta_na_movimentacao():
    d = _fluxo(estados={1: {"estado": "aprovado"}, 2: {"estado": "aprovado"}})
    assert _linha(d, 1)["pode_desfazer"] is True and _linha(d, 1)["ja_seguiu"] == []
    assert _linha(d, 2)["pode_desfazer"] is False and _linha(d, 2)["ja_seguiu"] == [{"numero_os": OS_B, "coluna": "validacao"}]


def teste_os_encerrados_do_tecnico_ficam_no_card_dele_so_para_consulta():
    pago = _sol(4, 2, "909904", "70,00"); pago["desfecho"] = "resolvido"
    d = _fluxo(estados={4: {"estado": "pago", "motivo": "OS em Enviado no Serviço dos técnicos"}}, extra=[pago])
    g = d["grupos"][0]
    assert [p["id"] for p in g["pedidos"]] == [1, 2, 3], "encerrado não volta para a lista de trabalho"
    assert g["encerrados"] == [{"id": 4, "data": "02/12", "os": [909904], "valor": "R$ 70,00", "estado": "pago",
                                "motivo": "OS em Enviado no Serviço dos técnicos", "desfecho": "atendimento feito"}]
    antigo = _sol(5, 3, "909905", "10,00"); antigo["desfecho"] = "nao_atendido"
    e = _fluxo(extra=[antigo])["grupos"][0]["encerrados"][0]
    assert (e["estado"], e["desfecho"]) == ("aberto", "não atendido"), "sem estado gravado, quem diz como terminou é o desfecho"
    assert d["pedidos"] == 3 and g["pedido_centavos"] == 17500, "encerrado não soma"


def _grupos_falsos(conferido):
    return lambda hoje=None, de=None, ate=None: {"grupos": [{"tecnico_contato_id": 9, "harmonit_tecnico_id": 5, "pedidos": [
        {"id": 321, "estado": "aberto", "conferido": conferido, "pode_desfazer": True, "ja_seguiu": [],
         "divergencias": [] if conferido else [{"campo": "valor", "texto": "pedido R$ 100,00 × ERP R$ 80,00"}]}]}],
        "sem_tecnico": {"pedidos": []}}


def teste_aprovar_pedido_com_divergencia_pede_a_justificativa(monkeypatch):
    banco.abrir()
    gravados = []
    monkeypatch.setattr(pt, "_pedido_da_coluna", lambda sid: {"id": sid, "card_id": 1, "etapa_id": 77, "desfecho": None})
    monkeypatch.setattr(pt, "_registrar", lambda cur, sid, estado, motivo, por, substituido_por=None: gravados.append((sid, estado, motivo)))
    monkeypatch.setattr(pt, "grupos", _grupos_falsos(conferido=False))
    with pytest.raises(pt.Recusa) as e:
        pt.mudar_estado(321, "aprovado", None, None)
    assert "justificativa" in str(e.value) and "pedido R$ 100,00 × ERP R$ 80,00" in str(e.value) and gravados == []
    with pytest.raises(pt.Recusa):
        pt.mudar_estado(321, "aprovado", "   ", None)
    assert pt.mudar_estado(321, "aprovado", "valor combinado com o Iago por telefone", None)["estado"] == "aprovado"
    assert gravados == [(321, "aprovado", "valor combinado com o Iago por telefone")]


def teste_aprovar_pedido_que_confere_nao_pede_nada(monkeypatch):
    banco.abrir()
    gravados = []
    monkeypatch.setattr(pt, "_pedido_da_coluna", lambda sid: {"id": sid, "card_id": 1, "etapa_id": 77, "desfecho": None})
    monkeypatch.setattr(pt, "_registrar", lambda cur, sid, estado, motivo, por, substituido_por=None: gravados.append((sid, estado, motivo)))
    monkeypatch.setattr(pt, "grupos", _grupos_falsos(conferido=True))
    pt.mudar_estado(321, "aprovado", None, None)
    assert gravados == [(321, "aprovado", None)]


def teste_desfazer_a_aprovacao_e_recusado_quando_o_servico_ja_seguiu(monkeypatch):
    banco.abrir()
    gravados = []
    monkeypatch.setattr(pt, "_pedido_da_coluna", lambda sid: {"id": sid, "card_id": 1, "etapa_id": 77, "desfecho": None})
    monkeypatch.setattr(pt, "_registrar", lambda cur, sid, estado, motivo, por, substituido_por=None: gravados.append((sid, estado)))
    def seguiu(hoje=None, de=None, ate=None):
        return {"grupos": [{"tecnico_contato_id": 9, "pedidos": [{"id": 321, "estado": "aprovado", "conferido": True, "divergencias": [],
                "pode_desfazer": False, "ja_seguiu": [{"numero_os": 17006, "coluna": "validacao"}]}]}], "sem_tecnico": {"pedidos": []}}
    monkeypatch.setattr(pt, "grupos", seguiu)
    with pytest.raises(pt.Recusa) as e:
        pt.mudar_estado(321, "aberto", None, None)
    assert "OS 17006" in str(e.value) and "Validação" in str(e.value) and gravados == []


def teste_a_conferencia_do_preparar_trava_o_que_nao_tem_pedido_aprovado():
    arts = {1: {"id": 1, "numero_os": OS_A, "tecnico_id": 5}, 2: {"id": 2, "numero_os": OS_B, "tecnico_id": 5}, 3: {"id": 3, "numero_os": OS_C, "tecnico_id": 5}}
    pedidos = [{"id": 10, "estado": "aprovado", "os": [OS_A], "divergencias": []},
               {"id": 11, "estado": "aberto", "os": [OS_B], "divergencias": []}]
    r = pt.previa_do_preparar([1, 2, 3], artefatos_por_id=arts, pedidos=pedidos)
    assert r["sem_pendencia"] == [1]
    assert [(p["numero_os"], p.get("trava")) for p in r["pendencias"]] == [(OS_B, True), (OS_C, True)]
    assert all("pedido aprovado" in p["texto"] for p in r["pendencias"])


def teste_o_preparar_recusa_servico_sem_pedido_aprovado(monkeypatch):
    banco.abrir()
    monkeypatch.setattr(pt, "_artefatos_do_erp", lambda: {OS_A: {"id": 1, "numero_os": OS_A}, OS_B: {"id": 2, "numero_os": OS_B}})
    monkeypatch.setattr(pt, "os_aprovadas", lambda: {OS_A})
    assert pt.sem_pedido_aprovado([1]) == [] and pt.sem_pedido_aprovado([1, 2]) == [OS_B]
    chamadas = []
    monkeypatch.setattr(fpsl_ponte, "preparar_pagamentos", lambda ids, por=None: chamadas.append(ids) or {"ok": True})
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as e:
        main.preparar_servicos(main.ArtefatosMarcados(artefatos=[1, 2]), usuario={"id": 1, "nome": "Dono", "owner": True})
    assert e.value.status_code == 422 and str(OS_B) in e.value.detail and chamadas == []
    main.preparar_servicos(main.ArtefatosMarcados(artefatos=[1]), usuario={"id": 1, "nome": "Dono", "owner": True})
    assert chamadas == [[1]]
    monkeypatch.setattr(pt, "_artefatos_do_erp", lambda: None)
    with pytest.raises(HTTPException) as e:
        main.preparar_servicos(main.ArtefatosMarcados(artefatos=[1]), usuario={"id": 1, "nome": "Dono", "owner": True})
    assert e.value.status_code == 502, "sem conseguir conferir, não prepara"


def teste_marcar_o_pagamento_como_enviado_conclui_os_pedidos_pagos(monkeypatch):
    banco.abrir()
    feito = []
    monkeypatch.setattr(fpsl_ponte, "enviar_pagamento", lambda lote, por=None: {"ok": True, "lote_id": lote})
    monkeypatch.setattr(pt, "concluir_pagos", lambda atendente_id: feito.append(atendente_id) or {"ok": True, "pagos": [501, 502]})
    monkeypatch.setattr(main, "_atendente_do_usuario", lambda u: 33)
    r = main.enviar_do_servico(8, usuario={"id": 1, "nome": "Dono", "owner": True})
    assert r["lote_id"] == 8 and r["pedidos_concluidos"] == [501, 502] and feito == [33]
    def cai(atendente_id):
        raise pt.Recusa("O ERP não respondeu agora; tente de novo em alguns minutos.")
    monkeypatch.setattr(pt, "concluir_pagos", cai)
    r = main.enviar_do_servico(8, usuario={"id": 1, "nome": "Dono", "owner": True})
    assert r["ok"] is True and r["pedidos_concluidos"] is None and "ERP não respondeu" in r["pedidos_erro"], "o envio vale; a conclusão fica dita"
