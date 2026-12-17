# -*- coding: utf-8 -*-
r"""Histórico de alterações das duas abas do Financeiro (16/12/2026) — POR HTTP.

🔵 Dele, 16/12: *"nas abas financeiro, em ambas, botão para ver o histórico de logs de alteração,
botão sutil, pode ser um ícone"*.

O que se protege: a rota existe para as DUAS abas e só para elas, vem antes do curinga da SPA, pede
login e a tela da aba; devolve chegada, mudança de coluna e finalização de card com quem e quando,
do mais novo para o mais velho; na aba Serviço dos técnicos entra também cada mudança de estado de
pedido de pagamento com o motivo, e a resposta DIZ o que fica de fora (o registro do FPSL).
O que o teste grava leva a MARCA e sai no fim.
"""
import json
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, main, pipeline  # noqa: E402
from movizap import pagamento_tecnicos as pt  # noqa: E402
from movizap import rotas_historico_1612 as rh  # noqa: E402
from movizap.config import settings  # noqa: E402

MARCA = "Zz Teste Historico 1612"
LOGIN = "teste_hist_1612"
ROTA = "/api/historico-do-painel/"


def limpar():
    banco.abrir()
    ids = "(SELECT id FROM formulario_solicitacao WHERE valores->>'DEAL_COMMENTS' = %s)"
    banco.executar(f"DELETE FROM pagamento_pedido_log WHERE solicitacao_id IN {ids}", (MARCA,))
    banco.executar(f"DELETE FROM pagamento_pedido WHERE solicitacao_id IN {ids}", (MARCA,))
    banco.executar("DELETE FROM pipeline_passagem WHERE card_id IN (SELECT id FROM pipeline_card WHERE titulo = %s)", (MARCA,))
    banco.executar("DELETE FROM pipeline_card WHERE titulo = %s", (MARCA,))
    banco.executar("DELETE FROM formulario_solicitacao WHERE valores->>'DEAL_COMMENTS' = %s", (MARCA,))
    banco.executar("DELETE FROM tela_concedida WHERE atendente_id IN (SELECT id FROM atendente WHERE login LIKE %s)", (LOGIN + "%",))
    banco.executar("DELETE FROM atendente WHERE login LIKE %s", (LOGIN + "%",))


@pytest.fixture(scope="module", autouse=True)
def base():
    limpar()
    yield
    limpar()


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(rh.router)
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def cab():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


def teste_pede_login_so_vale_para_as_duas_abas_e_vem_antes_do_curinga(cliente, cab):
    assert cliente.get(ROTA + "PNL_1.4").status_code == 401
    assert cliente.get(ROTA + "PNL_1.1", headers=cab).status_code == 404
    assert cliente.get(ROTA + "CFG_1.1", headers=cab).status_code == 404
    caminhos = [getattr(r, "path", None) for r in main.app.routes]
    assert caminhos.index("/api/historico-do-painel/{codigo_tela}") < caminhos.index("/{caminho:path}")


def teste_quem_so_tem_uma_aba_nao_le_o_historico_da_outra(cliente):
    banco.abrir()
    aid = banco.um("INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) VALUES (%s, %s, %s, 'x', 'atendimento', true) RETURNING id",
                   (MARCA, LOGIN, LOGIN + "@movisat.com.br"))["id"]
    banco.executar("INSERT INTO tela_concedida (atendente_id, codigo_tela, concedida_por) VALUES (%s, 'PNL_1.4', %s)", (aid, aid))
    cab = {"Authorization": f"Bearer {auth.criar_token(LOGIN)}"}
    assert cliente.get(ROTA + "PNL_1.4", headers=cab).status_code == 200
    assert cliente.get(ROTA + "PNL_1.6", headers=cab).status_code == 403


def teste_financeiro_chegada_mudanca_de_coluna_e_finalizacao(cliente, cab):
    banco.abrir()
    aba = pipeline.aba_por_codigo("PNL_1.4")
    etapas = pipeline.etapas(aba["id"])
    eu = banco.um("SELECT id, nome FROM atendente WHERE owner AND ativo LIMIT 1")
    card = banco.um("INSERT INTO pipeline_card (aba_id, etapa_id, titulo) VALUES (%s, %s, %s) RETURNING id",
                    (aba["id"], etapas[0]["id"], MARCA))["id"]
    pipeline.mover(card, etapas[1]["id"], eu["id"])
    pipeline.finalizar(card, "resolvido", eu["id"])
    d = cliente.get(ROTA + "PNL_1.4", headers=cab).json()
    assert d["aba"] == "PNL_1.4" and d["fora"] is None and d["tem_mais"] in (True, False)
    meus = [e for e in d["eventos"] if MARCA in e["alvo"]]
    assert [e["acao"] for e in meus][0] == "finalizou" and meus[0]["para"] == "Resolvido" and meus[0]["quem"] == eu["nome"]
    moveu = [e for e in meus if e["acao"] == "moveu"]
    assert moveu and moveu[-1]["de"] == etapas[0]["titulo"] and moveu[-1]["para"] == etapas[1]["titulo"] and moveu[-1]["quem"] == eu["nome"]
    assert f"#{card}" in meus[0]["alvo"]
    quandos = [e["quando"] for e in d["eventos"]]
    assert quandos == sorted(quandos, reverse=True), "do mais novo para o mais velho"
    assert not [e for e in d["eventos"] if e["acao"] == "pedido"], "pedido de pagamento não é desta aba"


def teste_servico_dos_tecnicos_traz_o_estado_do_pedido_com_o_motivo_e_diz_o_que_fica_fora(cliente, cab):
    banco.abrir()
    form = banco.um("SELECT id FROM formulario WHERE slug = %s", (pt.SLUG,))["id"]
    sol = banco.um("INSERT INTO formulario_solicitacao (formulario_id, valores) VALUES (%s, %s::jsonb) RETURNING id",
                   (form, json.dumps({pt.CAMPO["os"]: "909801", pt.CAMPO["detalhe"]: MARCA, pt.CAMPO["nome"]: "Fulano",
                                      pt.CAMPO["sobrenome"]: "de Teste"})))["id"]
    eu = banco.um("SELECT id, nome FROM atendente WHERE owner AND ativo LIMIT 1")
    with banco.cursor() as cur:
        pt._registrar(cur, sol, "aprovado", None, eu["id"])
        pt._registrar(cur, sol, "devolvido", "valor não confere com a OS", eu["id"])
    d = cliente.get(ROTA + "PNL_1.6", headers=cab).json()
    meus = [e for e in d["eventos"] if e["alvo"] == f"pedido #{sol} · Fulano de Teste"]
    assert [(e["acao"], e["para"], e["detalhe"], e["quem"]) for e in meus] == [
        ("pedido", "devolveu ao técnico", "valor não confere com a OS", eu["nome"]),
        ("pedido", "aprovou", None, eu["nome"])]
    # 16/12 (11:50): o registro do FPSL passou a ser lido; `fora` só existe quando a leitura falha.
    assert d["fora"] is None or "não foi possível ler" in d["fora"]


def teste_o_limite_corta_e_avisa():
    from movizap import historico_painel
    banco.abrir()
    d = historico_painel.do_painel("PNL_1.6", limite=1)
    assert len(d["eventos"]) == 1 and d["tem_mais"] is True and d["limite"] == 1
    with pytest.raises(historico_painel.AbaSemHistorico):
        historico_painel.do_painel("PNL_1.1")


# ── 16/12 (11:50): O HISTÓRICO DE CADA CARD das etapas do fechamento técnico ──
# 🔵 Dele: *"não encontrei o ícone para verificar os logs de alteração nos cards das etapas do fechamento
# técnico - proponha e corrija se precisar"*. O que acontece com o serviço (preparar, devolver, ciente,
# comprovante, arquivo...) é registrado pelo FPSL em `pagamento_evento`; o MoviZap LÊ esse registro, só
# leitura, direto do arquivo do banco do FPSL (o FPSL não é alterado nem reiniciado).
import sqlite3  # noqa: E402

from movizap import historico_painel as hp  # noqa: E402


@pytest.fixture()
def fpsl(tmp_path, monkeypatch):
    """Um banco com as DUAS tabelas no formato real do FPSL (colunas lidas da produção em 16/12)."""
    arq = tmp_path / "fpsl.db"
    con = sqlite3.connect(arq)
    con.executescript("""
        CREATE TABLE pagamento_artefato (id INTEGER PRIMARY KEY, tecnico_id INTEGER, tecnico_nome TEXT, numero_os INTEGER,
            valor_pagamento REAL, valor_km REAL, coluna TEXT, lote_id INTEGER);
        CREATE TABLE pagamento_evento (id INTEGER PRIMARY KEY AUTOINCREMENT, artefato_id INTEGER, lote_id INTEGER,
            acao TEXT NOT NULL, de TEXT, para TEXT, detalhe TEXT, por TEXT, em TEXT NOT NULL);
        INSERT INTO pagamento_artefato (id, tecnico_nome, numero_os, coluna, lote_id) VALUES
            (31, 'Franck', 17006, 'validacao', 8), (32, 'Franck', 17007, 'movimentacao', NULL), (40, 'Outro', 17100, 'movimentacao', NULL);
        INSERT INTO pagamento_evento (artefato_id, lote_id, acao, de, para, detalhe, por, em) VALUES
            (31, NULL, 'atualizar_valor', '120.00 + 0.00', '130.00 + 0.00', 'a OS mudou no Harmonit (pagamento + km)', 'varredura', '2026-12-11T19:22:38+00:00'),
            (31, 8, 'preparar', 'movimentacao', 'preparacao', NULL, 'Karla Financeiro', '2026-12-12T13:00:00+00:00'),
            (NULL, 8, 'montar_arquivo', NULL, NULL, '2 artefatos', 'Karla Financeiro', '2026-12-12T14:00:00+00:00'),
            (32, NULL, 'ciente', NULL, NULL, NULL, 'Erika', '2026-12-13T10:00:00+00:00'),
            (40, NULL, 'devolver', 'preparacao', 'movimentacao', 'valor errado', 'Karla Financeiro', '2026-12-14T10:00:00+00:00'),
            (NULL, NULL, 'definir_desde', '2026-11-16', '2026-11-01', NULL, 'Iago', '2026-12-11T12:00:00+00:00');
    """)
    con.commit(); con.close()
    monkeypatch.setattr(hp, "FPSL_DB", str(arq))
    return arq


def teste_o_card_de_servico_traz_so_os_registros_dos_servicos_dele_e_do_lote_dele(fpsl):
    banco.abrir()
    d = hp.do_card(artefatos=[31, 32], pedidos=[])
    assert [(e["alvo"], e["para"], e["quem"]) for e in d["eventos"]] == [
        ("OS 17007", "marcou ciente", "Erika"),
        ("lote 8", "montou o arquivo do Procfy", "Karla Financeiro"),
        ("OS 17006", "preparou para pagamento", "Karla Financeiro"),
        ("OS 17006", "valor atualizado", "varredura")]
    # 16/12 (dele: "histórico: ok"): coluna pelo NOME que a tela usa e dinheiro em reais, não o texto cru do FPSL.
    assert d["eventos"][3]["de"] == "R$ 120,00 + R$ 0,00 de km"
    assert d["eventos"][3]["detalhe"] == "R$ 130,00 + R$ 0,00 de km · a OS mudou no Harmonit (pagamento + km)"
    assert d["eventos"][2]["de"] == "Movimentação" and d["eventos"][2]["detalhe"] == "Preparação"
    assert hp._legivel("1.234.50 + 63.80") == "1.234.50 + 63.80", "o que não é o formato conhecido fica como veio"
    assert hp._legivel("enviado") == "Pagamento enviado" and hp._legivel(None) is None
    assert all(e["acao"] == "servico" for e in d["eventos"]) and d["fora"] is None
    assert not [e for e in d["eventos"] if e["alvo"] == "OS 17100"], "serviço de outro card não entra"


def teste_acao_que_o_movizap_nao_conhece_aparece_com_o_nome_cru(fpsl):
    con = sqlite3.connect(fpsl)
    con.execute("INSERT INTO pagamento_evento (artefato_id, acao, por, em) VALUES (32, 'acao_nova_do_fpsl', 'x', '2026-12-15T10:00:00+00:00')")
    con.commit(); con.close()
    d = hp.do_card(artefatos=[32], pedidos=[])
    assert d["eventos"][0]["para"] == "acao_nova_do_fpsl"


def teste_o_card_do_tecnico_na_coluna_de_pedidos_traz_o_registro_dos_pedidos_dele(fpsl):
    banco.abrir()
    form = banco.um("SELECT id FROM formulario WHERE slug = %s", (pt.SLUG,))["id"]
    ids = []
    for i in (1, 2):
        ids.append(banco.um("INSERT INTO formulario_solicitacao (formulario_id, valores) VALUES (%s, %s::jsonb) RETURNING id",
                            (form, json.dumps({pt.CAMPO["os"]: f"90981{i}", pt.CAMPO["detalhe"]: MARCA, pt.CAMPO["nome"]: "Fulano"})))["id"])
    with banco.cursor() as cur:
        pt._registrar(cur, ids[0], "aprovado", None, None)
        pt._registrar(cur, ids[1], "devolvido", "sem OS", None)
    d = hp.do_card(artefatos=[], pedidos=[ids[0]])
    assert [(e["acao"], e["alvo"], e["para"]) for e in d["eventos"]] == [("pedido", f"pedido #{ids[0]} · Fulano", "aprovou")]


def teste_banco_do_fpsl_fora_de_alcance_nao_derruba_e_a_resposta_diz(monkeypatch):
    banco.abrir()
    monkeypatch.setattr(hp, "FPSL_DB", "/caminho/que/nao/existe/fpsl.db")
    d = hp.do_card(artefatos=[31], pedidos=[])
    assert d["eventos"] == [] and "não foi possível ler" in d["fora"]


def teste_o_historico_da_aba_passa_a_incluir_o_registro_do_fpsl(fpsl):
    banco.abrir()
    d = hp.do_painel("PNL_1.6")
    servicos = [e for e in d["eventos"] if e["acao"] == "servico"]
    assert len(servicos) == 6 and d["fora"] is None
    assert [e for e in servicos if e["alvo"] == "todos os serviços" and e["para"] == "mudou a data de corte"]
    assert not [e for e in hp.do_painel("PNL_1.4")["eventos"] if e["acao"] == "servico"], "o registro do fechamento técnico não é da aba Financeiro"


def teste_a_rota_do_card_pede_a_tela_e_recusa_lista_torta(cliente, cab, fpsl):
    r = cliente.get(ROTA + "PNL_1.6/card?artefatos=31,32", headers=cab)
    assert r.status_code == 200 and len(r.json()["eventos"]) == 4
    assert cliente.get(ROTA + "PNL_1.6/card?artefatos=31,32").status_code == 401
    assert cliente.get(ROTA + "PNL_1.6/card?artefatos=31;drop", headers=cab).status_code == 400
    assert cliente.get(ROTA + "PNL_1.6/card", headers=cab).status_code == 400, "sem serviço nem pedido não há card"
    assert cliente.get(ROTA + "PNL_1.4/card?artefatos=31", headers=cab).status_code == 404, "só a aba do fechamento técnico tem card com registro"
    caminhos = [getattr(r_, "path", None) for r_ in main.app.routes]
    assert caminhos.index("/api/historico-do-painel/{codigo_tela}/card") < caminhos.index("/{caminho:path}")


def teste_a_ordem_mistura_as_duas_fontes_pela_hora_de_verdade_e_nao_pelo_texto():
    """O Postgres entrega -03:00 e o FPSL escreve UTC: 16:30-03:00 é DEPOIS de 19:22+00:00."""
    import datetime as dt
    brt = dt.timezone(dt.timedelta(hours=-3))
    eventos = [{"quando": "2026-12-11T19:22:38+00:00"}, {"quando": dt.datetime(2026, 12, 11, 16, 30, tzinfo=brt)},
               {"quando": "2026-12-11T19:40:00+00:00"}, {"quando": "torto"}]
    eventos.sort(key=lambda e: hp._iso(e["quando"]), reverse=True)
    assert [str(e["quando"])[:16] for e in eventos] == ["2026-12-11T19:40", "2026-12-11 16:30", "2026-12-11T19:22", "torto"]
