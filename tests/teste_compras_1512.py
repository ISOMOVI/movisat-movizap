# -*- coding: utf-8 -*-
r"""Compras: do card "Comprado" ao gasto e ao saldo (15/12, migração 151) — POR HTTP.

🔵 Dele, 15/12: *"para a coluna de comprado e botão final de vincular a compra a
qual item do inventário, adicionar comprovante e depois entra como gasto no
financeiro e entra no estoque de compras como registro e por fim como saldo"*.

O que se protege:
  · só o card do painel Compras, na coluna Comprado, registra compra; um card, uma compra viva;
  · sem comprovante NÃO há compra (e nada fica no banco nem no disco);
  · a compra grava item (ou "sem item"), quantidade, valor em centavos, fornecedor e data,
    e o card ganha a observação `[sistema]` com o número da compra, o item e o gasto;
  · o gasto vai ao Financeiro com o valor em reais escrito ("1234,56") e a categoria;
  · 🚨 se o Financeiro recusa ou cai, a compra FICA, com a frase em `gasto_erro` e sem
    `gasto_id` -- e "tentar de novo" lança; com gasto lançado, tentar de novo é 409;
  · "Receber" soma no saldo do item com movimento de origem `compra`; duas vezes é 409;
    compra sem item não se recebe; recebida não se anula;
  · as rotas vêm antes do curinga; sem login 401; sem a tela 403.

🚨 O FPSL é fingido NA BORDA (`estoque_compras._fpsl`): nenhum teste lança gasto de verdade.
O banco é o real; tudo que o teste cria leva a MARCA e sai no fim (inclusive os arquivos).
"""
import datetime as dt
import json
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, main  # noqa: E402
from movizap import estoque_compras as compras  # noqa: E402
from movizap import estoque_inventario as inv  # noqa: E402
from movizap import rotas_compras_1512 as rc  # noqa: E402
from movizap.config import settings  # noqa: E402

MARCA = "Zz Teste Compras 1512"
TITULO = "ZZ-1512-compra-sentinela"
SPA = "/{caminho:path}"
HOJE = dt.date.today().isoformat()
BASE = "/api/estoque/compras"


class Resp:
    def __init__(self, status, corpo):
        self.status_code = status
        self._corpo = corpo

    def json(self):
        if self._corpo is None:
            raise ValueError("sem corpo")
        return self._corpo


def limpar_compras():
    """As compras do teste E os arquivos de comprovante delas."""
    for c in banco.varios("SELECT comprovante_caminho FROM estoque_compra WHERE descricao LIKE %s", (MARCA + "%",)):
        p = pathlib.Path(c["comprovante_caminho"])
        p.unlink(missing_ok=True)
        if p.parent.name and p.parent.parent == compras.PASTA and p.parent.exists():
            p.parent.rmdir()
    banco.executar("DELETE FROM estoque_compra WHERE descricao LIKE %s", (MARCA + "%",))


def limpar():
    limpar_compras()
    banco.executar("DELETE FROM pipeline_card WHERE titulo = %s", (TITULO,))
    banco.executar("DELETE FROM estoque_item WHERE catalogo_id IN (SELECT id FROM catalogo_item WHERE nome LIKE %s)", (MARCA + "%",))
    banco.executar("DELETE FROM catalogo_item WHERE nome LIKE %s", (MARCA + "%",))
    banco.executar("DELETE FROM estoque_subgrupo WHERE nome LIKE %s", (MARCA + "%",))
    banco.executar("DELETE FROM estoque_grupo WHERE nome LIKE %s", (MARCA + "%",))
    banco.executar("DELETE FROM estoque_tipo WHERE nome LIKE %s", (MARCA + "%",))


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    limpar()
    yield
    banco.abrir()
    limpar()


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(rc.router)
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def cab():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


@pytest.fixture(scope="module")
def item():
    t = inv.criar_cadastro("tipos", {"nome": MARCA + " tipo", "controle": "quantidade"})
    g = inv.criar_cadastro("grupos", {"nome": MARCA + " grupo", "tipo_id": t["id"]})
    s = inv.criar_cadastro("subgrupos", {"nome": MARCA + " sub", "grupo_id": g["id"]})
    return inv.criar_item({"nome": MARCA + " buzzer", "subgrupo_id": s["id"]}, None)


def _card(etapa="Comprado", codigo="PNL_1.7"):
    aba = banco.um("SELECT id FROM painel_aba WHERE codigo_tela = %s", (codigo,))
    e = banco.um("SELECT id FROM pipeline_etapa WHERE aba_id = %s AND (%s::text IS NULL OR titulo = %s) ORDER BY ordem LIMIT 1",
                 (aba["id"], etapa, etapa))
    return banco.um("INSERT INTO pipeline_card (aba_id, etapa_id, titulo) VALUES (%s, %s, %s) RETURNING id",
                    (aba["id"], e["id"], TITULO))["id"]


@pytest.fixture
def fpsl(monkeypatch):
    """O Financeiro fingido: guarda o que recebeu e responde o que o teste mandar."""
    estado = {"chamadas": [], "gasto": Resp(200, {"id": 4321}), "lista": [], "lista_resp": None}

    def falso(usuario, metodo, caminho, corpo=None):
        estado["chamadas"].append((metodo, caminho, corpo))
        if caminho == "gastos/categorias":
            return Resp(200, {"categorias": ["Equipamentos e rastreadores", "Outros"], "centros_custo": ["Operação"],
                              "formas_pagamento": ["PIX"]})
        if metodo == "GET" and caminho == "gastos":
            # 16/12: a listagem do Financeiro, no formato real de `listar_gastos` do FPSL.
            return estado["lista_resp"] or Resp(200, {"gastos": estado["lista"], "total_centavos": 0,
                                                    "total": "0,00", "por_categoria": []})
        if callable(estado["gasto"]):
            return estado["gasto"]()
        return estado["gasto"]
    monkeypatch.setattr(compras, "_fpsl", falso)
    return estado


def _registrar(cliente, cab, card, arquivo=True, **campos):
    dados = {"descricao": MARCA + " buzzer 12V", "fornecedor": "Fornecedor X", "quantidade": "10",
             "valor_total_centavos": "123456", "data": HOJE, "categoria": "Equipamentos e rastreadores",
             "centro_custo": "Operação", "forma_pagamento": "PIX", **{k: str(v) for k, v in campos.items()}}
    files = {"comprovante": ("nota fiscal.pdf", b"%PDF-1.4 teste", "application/pdf")} if arquivo else None
    return cliente.post(f"/api/paineis/compras/card/{card}/compra", data=dados, files=files, headers=cab)


def _gastos(fpsl):
    return [c for c in fpsl["chamadas"] if c[0] == "POST" and c[1] == "gastos"]


def teste_sem_login_401(cliente):
    assert cliente.get("/api/paineis/compras/card/1/compra").status_code == 401
    assert cliente.post("/api/paineis/compras/card/1/compra", data={}).status_code == 401
    assert cliente.get(BASE).status_code == 401
    assert cliente.post(BASE + "/1/receber", json={}).status_code == 401


def teste_so_o_card_do_compras_na_coluna_comprado(cliente, cab, fpsl):
    fora = _card(etapa="Em cotação")
    r = _registrar(cliente, cab, fora)
    assert r.status_code == 400 and "coluna Comprado" in r.json()["detail"]
    outro = _card(etapa=None, codigo="PNL_1.1")
    r = _registrar(cliente, cab, outro)
    assert r.status_code == 400 and "painel Compras" in r.json()["detail"]
    assert cliente.get(f"/api/paineis/compras/card/{fora}/compra", headers=cab).status_code == 400
    assert not _gastos(fpsl)


def teste_o_passo_a_passo_recebe_o_pedido_e_as_listas_do_financeiro(cliente, cab, fpsl, item):
    card = _card()
    d0 = cliente.get(f"/api/paineis/compras/card/{card}/compra", headers=cab).json()
    meu = [i for i in d0["itens"] if i["id"] == item["id"]]
    assert meu == [{"id": item["id"], "codigo": item["codigo"], "nome": item["nome"], "unidade": "un", "grupo": MARCA + " grupo"}]
    d = cliente.get(f"/api/paineis/compras/card/{card}/compra", headers=cab)
    assert d.status_code == 200, d.text
    d = d.json()
    assert d["compra"] is None and d["opcoes"]["categorias"] == ["Equipamentos e rastreadores", "Outros"]
    assert [e["estado"] for e in d["estados"]] == ["novo", "rotativo", "reutilizavel", "danificado"]


def teste_financeiro_fora_do_ar_ao_abrir_e_502(cliente, cab, monkeypatch):
    def cai(*a, **k):
        raise RuntimeError("sem rede")
    monkeypatch.setattr(compras, "_fpsl", cai)
    r = cliente.get(f"/api/paineis/compras/card/{_card()}/compra", headers=cab)
    assert r.status_code == 502 and "Financeiro" in r.json()["detail"]


def teste_sem_comprovante_nao_ha_compra(cliente, cab, fpsl, item):
    card = _card()
    antes = len(list(compras.PASTA.glob("*"))) if compras.PASTA.exists() else 0
    r = _registrar(cliente, cab, card, arquivo=False, item_id=item["id"])
    assert r.status_code == 400 and "comprovante é obrigatório" in r.json()["detail"]
    assert banco.um("SELECT count(*) n FROM estoque_compra WHERE card_id = %s", (card,))["n"] == 0
    assert (len(list(compras.PASTA.glob("*"))) if compras.PASTA.exists() else 0) == antes
    assert not _gastos(fpsl)


@pytest.mark.parametrize("campo,valor", [("quantidade", "0"), ("quantidade", "1,5"), ("valor_total_centavos", "0"),
                                         ("valor_total_centavos", "12.5"), ("fornecedor", "  "), ("data", "15/12/2026"),
                                         ("data", "2999-01-01"), ("categoria", ""), ("item_id", "999999999")])
def teste_recusas_nao_gravam_nada(cliente, cab, fpsl, campo, valor):
    card = _card()
    r = _registrar(cliente, cab, card, **{campo: valor})
    assert r.status_code == 400, (campo, r.text)
    assert banco.um("SELECT count(*) n FROM estoque_compra WHERE card_id = %s", (card,))["n"] == 0
    assert not _gastos(fpsl)


def teste_registra_a_compra_lanca_o_gasto_e_avisa_o_card(cliente, cab, fpsl, item):
    card = _card()
    r = _registrar(cliente, cab, card, item_id=item["id"])
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["item_id"] == item["id"] and c["item_codigo"] == item["codigo"] and c["quantidade"] == 10
    assert c["valor_total_centavos"] == 123456 and c["fornecedor"] == "Fornecedor X" and c["data"] == HOJE
    assert c["gasto_id"] == 4321 and c["gasto_erro"] is None and c["situacao"] == "a_receber"
    assert c["comprovante_nome"] == "nota fiscal.pdf" and c["criado_por_nome"]
    assert "comprovante_caminho" not in c, "o caminho do disco não vai para a tela"
    corpo = _gastos(fpsl)[0][2]
    assert corpo["valor"] == "1234,56" and corpo["categoria"] == "Equipamentos e rastreadores"
    assert corpo["centro_custo"] == "Operação" and corpo["fornecedor"] == "Fornecedor X" and corpo["data"] == HOJE
    assert f"Compra #{c['id']}" in corpo["descricao"] and item["codigo"] in corpo["descricao"]
    # o arquivo está no disco, e a rota devolve o conteúdo
    b = cliente.get(f"{BASE}/{c['id']}/comprovante", headers=cab)
    assert b.status_code == 200 and b.content == b"%PDF-1.4 teste"
    # um card, uma compra viva
    r2 = _registrar(cliente, cab, card, item_id=item["id"])
    assert r2.status_code == 409 and len(_gastos(fpsl)) == 1
    d = cliente.get(f"/api/paineis/compras/card/{card}/compra", headers=cab).json()
    assert d["compra"]["id"] == c["id"] and d["opcoes"] is None
    assert c["id"] in [x["id"] for x in cliente.get(BASE, headers=cab).json()["compras"]]


def teste_a_observacao_do_card_traz_compra_item_e_gasto(cliente, cab, fpsl, item):
    form = banco.um("SELECT id FROM formulario WHERE slug = 'compras'")
    sol = banco.um("INSERT INTO formulario_solicitacao (formulario_id, valores, estado) VALUES (%s, %s::jsonb, 'concluida') RETURNING id",
                   (form["id"], json.dumps({"SUGESTAO": MARCA + " pedido", "VALOR": "R$ 1.300,00", "CONTACT_NAME": "Teste"})))["id"]
    try:
        card = _card()
        banco.executar("UPDATE pipeline_card SET solicitacao_id = %s WHERE id = %s", (sol, card))
        d = cliente.get(f"/api/paineis/compras/card/{card}/compra", headers=cab).json()
        assert d["pedido"] == {"justificativa": MARCA + " pedido", "valor_estimado": "R$ 1.300,00", "solicitante": "Teste",
                               "item_codigo": ""}   # 16/12: o pedido passou a dizer o item (vazio quando não escolheu)
        c = _registrar(cliente, cab, card, item_id=item["id"]).json()
        obs = banco.varios("SELECT texto FROM os_observacao WHERE solicitacao_id = %s", (sol,))
        assert len(obs) == 1
        t = obs[0]["texto"]
        assert t.startswith(f"[sistema] compra #{c['id']} registrada: {item['codigo']} ")
        assert "R$ 1234,56" in t and "gasto nº 4321 lançado no Financeiro" in t
    finally:
        limpar_compras()        # a compra E o arquivo do comprovante, antes de soltar a solicitação
        banco.executar("DELETE FROM estoque_compra WHERE solicitacao_id = %s", (sol,))
        banco.executar("DELETE FROM pipeline_card WHERE solicitacao_id = %s", (sol,))
        banco.executar("DELETE FROM formulario_solicitacao WHERE id = %s", (sol,))


@pytest.mark.parametrize("resposta,frase", [
    (Resp(422, {"detail": "categoria fora da lista: 'X'"}), "categoria fora da lista"),
    (Resp(200, {"ok": True}), "sem número de gasto"),
    (Resp(500, None), "respondeu 500"),
    ("cai", "Não foi possível falar com o Financeiro"),
])
def teste_gasto_que_nao_sai_deixa_a_compra_com_o_erro_dito(cliente, cab, fpsl, item, resposta, frase):
    def cai():
        raise RuntimeError("sem rede")
    fpsl["gasto"] = cai if resposta == "cai" else resposta
    card = _card()
    r = _registrar(cliente, cab, card, item_id=item["id"])
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["gasto_id"] is None and frase in c["gasto_erro"], c["gasto_erro"]
    # tentar de novo, agora com o Financeiro respondendo
    fpsl["gasto"] = Resp(200, {"id": 777})
    t = cliente.post(f"{BASE}/{c['id']}/gasto", headers=cab)
    assert t.status_code == 200 and t.json()["gasto_id"] == 777 and t.json()["gasto_erro"] is None
    assert cliente.post(f"{BASE}/{c['id']}/gasto", headers=cab).status_code == 409
    assert len(_gastos(fpsl)) == 2, "com gasto lançado, não sai um terceiro pedido"


def teste_receber_soma_no_saldo_com_movimento_de_compra(cliente, cab, fpsl, item):
    card = _card()
    c = _registrar(cliente, cab, card, item_id=item["id"], quantidade=4).json()
    antes = inv.obter(item["id"])
    r = cliente.post(f"{BASE}/{c['id']}/receber", json={"estado": "rotativo"}, headers=cab)
    assert r.status_code == 200, r.text
    assert r.json()["situacao"] == "recebida" and r.json()["recebida_estado"] == "rotativo" and r.json()["recebida_por_nome"]
    depois = inv.obter(item["id"])
    assert depois["saldos"]["rotativo"] == antes["saldos"]["rotativo"] + 4 and depois["saldo"] == antes["saldo"] + 4
    m = depois["movimentos"][0]
    assert (m["origem"], m["delta"], m["estado"]) == ("compra", 4, "rotativo") and f"compra #{c['id']}" in m["motivo"]
    assert cliente.post(f"{BASE}/{c['id']}/receber", json={}, headers=cab).status_code == 409
    assert inv.obter(item["id"])["saldo"] == depois["saldo"]
    a = cliente.post(f"{BASE}/{c['id']}/anular", json={"motivo": "engano"}, headers=cab)
    assert a.status_code == 409 and "Contagem" in a.json()["detail"]


def teste_receber_sem_estado_cai_em_novo_e_estado_errado_e_recusado(cliente, cab, fpsl, item):
    c = _registrar(cliente, cab, _card(), item_id=item["id"], quantidade=2).json()
    assert cliente.post(f"{BASE}/{c['id']}/receber", json={"estado": "emprestado"}, headers=cab).status_code == 400
    antes = inv.obter(item["id"])["saldos"]["novo"]
    assert cliente.post(f"{BASE}/{c['id']}/receber", json={}, headers=cab).json()["recebida_estado"] == "novo"
    assert inv.obter(item["id"])["saldos"]["novo"] == antes + 2


def teste_compra_sem_item_vai_so_ao_financeiro(cliente, cab, fpsl):
    c = _registrar(cliente, cab, _card())
    assert c.status_code == 201
    c = c.json()
    assert c["item_id"] is None and c["situacao"] == "sem_item" and c["gasto_id"] == 4321
    r = cliente.post(f"{BASE}/{c['id']}/receber", json={}, headers=cab)
    assert r.status_code == 400 and "sem item" in r.json()["detail"]


def teste_anular_libera_o_card_e_sai_da_lista(cliente, cab, fpsl, item):
    card = _card()
    c = _registrar(cliente, cab, card, item_id=item["id"]).json()
    assert cliente.post(f"{BASE}/{c['id']}/anular", json={"motivo": " "}, headers=cab).status_code == 400
    a = cliente.post(f"{BASE}/{c['id']}/anular", json={"motivo": "lançada no card errado"}, headers=cab)
    assert a.status_code == 200 and a.json()["situacao"] == "anulada"
    assert c["id"] not in [x["id"] for x in cliente.get(BASE, headers=cab).json()["compras"]]
    assert c["id"] in [x["id"] for x in cliente.get(BASE, params={"incluir_anuladas": True}, headers=cab).json()["compras"]]
    assert cliente.post(f"{BASE}/{c['id']}/receber", json={}, headers=cab).status_code == 409
    assert _registrar(cliente, cab, card, item_id=item["id"]).status_code == 201, "anulada, o card registra outra"


def teste_reais_escreve_os_centavos_sem_float():
    assert [compras.reais(n) for n in (1, 10, 100, 123456, 20053, 7990)] == ["0,01", "0,10", "1,00", "1234,56", "200,53", "79,90"]


def teste_sem_a_tela_e_403(cliente, monkeypatch):
    comum = {"id": 2, "nome": "Atendente de Teste", "owner": False, "permissoes": ["atendimento"], "telas_concedidas": []}
    cliente.app.dependency_overrides[auth.get_usuario] = lambda: comum
    try:
        assert cliente.get(BASE).status_code == 403
        assert cliente.post(BASE + "/1/receber", json={}).status_code == 403
        card = _card()
        assert cliente.get(f"/api/paineis/compras/card/{card}/compra").status_code == 403
        assert cliente.post(f"/api/paineis/compras/card/{card}/compra", data={}).status_code == 403
    finally:
        cliente.app.dependency_overrides.clear()


def teste_no_app_de_verdade_as_rotas_vem_antes_do_curinga():
    caminhos = [getattr(r, "path", None) for r in main.app.routes]
    spa = caminhos.index(SPA)
    for p in ("/api/paineis/compras/card/{card_id}/compra", BASE, BASE + "/{compra_id}", BASE + "/{compra_id}/comprovante",
              BASE + "/{compra_id}/receber", BASE + "/{compra_id}/gasto", BASE + "/{compra_id}/anular"):
        assert p in caminhos and caminhos.index(p) < spa, p


# ── 16/12: CHAVE CONTRA GASTO EM DOBRO ────────────────────────────────────
# 🔵 Dele, 15/12 e 16/12: "ok" para a chave contra gasto em dobro.
# O caso: o Financeiro GRAVOU o gasto e a resposta se perdeu (rede, tempo). A compra fica
# "não lançado" e o "Tentar o gasto de novo" lançaria o SEGUNDO gasto da mesma compra.
# A chave: antes de tentar de novo, procurar no Financeiro o gasto com a marca da compra.
def _gasto_do_financeiro(compra_id, gid=555, **mais):
    """Uma linha de `GET gastos` no formato real do FPSL (`_gasto`)."""
    return {"id": gid, "data": HOJE, "descricao": f"Compra #{compra_id}: x", "valor_centavos": 123456, "valor": "1.234,56",
            "categoria": "Equipamentos e rastreadores", "centro_custo": "Operação", "fornecedor": "Fornecedor X",
            "observacao": f"MoviZap · compra #{compra_id} · card #1 · 10 un", "anulado_em": None, "anulado": False, **mais}


def _compra_com_gasto_que_caiu(cliente, cab, fpsl, item):
    def cai():
        raise RuntimeError("a resposta se perdeu")
    fpsl["gasto"] = cai
    r = _registrar(cliente, cab, _card(), item_id=item["id"])
    assert r.status_code == 201 and r.json()["gasto_id"] is None, r.text
    assert not [c for c in fpsl["chamadas"] if c[0] == "GET" and c[1] == "gastos"], "na 1ª tentativa não há o que conferir"
    fpsl["gasto"] = Resp(200, {"id": 777})
    return r.json()


def teste_gasto_que_ja_existe_no_financeiro_e_adotado_e_nao_sai_outro(cliente, cab, fpsl, item):
    c = _compra_com_gasto_que_caiu(cliente, cab, fpsl, item)
    fpsl["lista"] = [_gasto_do_financeiro(c["id"] + 1000000, gid=554), _gasto_do_financeiro(c["id"], gid=555)]
    t = cliente.post(f"{BASE}/{c['id']}/gasto", headers=cab)
    assert t.status_code == 200 and t.json()["gasto_id"] == 555 and t.json()["gasto_erro"] is None, t.text
    assert len(_gastos(fpsl)) == 1, "o gasto já existia: não sai um segundo pedido de lançamento"


def teste_marca_de_outra_compra_ou_gasto_anulado_nao_valem(cliente, cab, fpsl, item):
    c = _compra_com_gasto_que_caiu(cliente, cab, fpsl, item)
    fpsl["lista"] = [_gasto_do_financeiro(int(str(c["id"]) + "9"), gid=600),            # compra #129 não é a #12
                     _gasto_do_financeiro(c["id"], gid=601, anulado_em="2026-12-16T10:00:00", anulado=True),
                     {**_gasto_do_financeiro(c["id"], gid=602), "observacao": None}]
    t = cliente.post(f"{BASE}/{c['id']}/gasto", headers=cab)
    assert t.status_code == 200 and t.json()["gasto_id"] == 777, t.text
    assert len(_gastos(fpsl)) == 2


@pytest.mark.parametrize("resposta", [Resp(500, None), Resp(200, {"ok": True}), Resp(200, None)])
def teste_sem_conseguir_conferir_nao_lanca(cliente, cab, fpsl, item, resposta):
    c = _compra_com_gasto_que_caiu(cliente, cab, fpsl, item)
    fpsl["lista_resp"] = resposta
    t = cliente.post(f"{BASE}/{c['id']}/gasto", headers=cab)
    assert t.status_code == 200 and t.json()["gasto_id"] is None, t.text
    assert "conferir" in t.json()["gasto_erro"]
    assert len(_gastos(fpsl)) == 1, "sem saber se o gasto existe, não se lança outro"
    # o Financeiro volta a responder a listagem: aí sim lança
    fpsl["lista_resp"] = None
    t = cliente.post(f"{BASE}/{c['id']}/gasto", headers=cab)
    assert t.status_code == 200 and t.json()["gasto_id"] == 777 and len(_gastos(fpsl)) == 2


# ── 16/12: "NOVA COMPRA" DIRETO PELO ESTOQUE (sem card) ───────────────────
# 🔵 Dele, 15/12 e 16/12: "Nova compra" direto pelo Estoque -- "ok"/"sim".
def _nova(cliente, cab, arquivo=True, **campos):
    dados = {"descricao": MARCA + " compra avulsa", "fornecedor": "Fornecedor Y", "quantidade": "3",
             "valor_total_centavos": "45000", "data": HOJE, "categoria": "Equipamentos e rastreadores",
             "centro_custo": "Operação", "forma_pagamento": "PIX", **{k: str(v) for k, v in campos.items()}}
    files = {"comprovante": ("recibo.pdf", b"%PDF-1.4 teste", "application/pdf")} if arquivo else None
    return cliente.post(BASE, data=dados, files=files, headers=cab)


def teste_nova_compra_pede_login_e_a_tela(cliente):
    assert cliente.get(BASE + "/nova").status_code == 401
    assert cliente.post(BASE, data={}).status_code == 401


def teste_a_rota_nova_nao_e_engolida_pela_rota_do_numero():
    caminhos = [getattr(r, "path", None) for r in main.app.routes]
    assert caminhos.index(BASE + "/nova") < caminhos.index(BASE + "/{compra_id}") < caminhos.index(SPA)


def teste_o_passo_a_passo_da_nova_compra_traz_itens_e_listas(cliente, cab, fpsl, item):
    r = cliente.get(BASE + "/nova", headers=cab)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["card_id"] is None and d["compra"] is None and d["pedido"] == {}
    assert item["id"] in [i["id"] for i in d["itens"]]
    assert d["opcoes"]["categorias"] and d["opcoes"]["centros_custo"]


def teste_nova_compra_grava_sem_card_lanca_o_gasto_e_recebe(cliente, cab, fpsl, item):
    r = _nova(cliente, cab, item_id=item["id"])
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["card_id"] is None and c["solicitacao_id"] is None and c["item_id"] == item["id"]
    assert c["gasto_id"] == 4321 and c["situacao"] == "a_receber"
    corpo = _gastos(fpsl)[0][2]
    assert f"compra #{c['id']}" in corpo["observacao"] and "card #" not in corpo["observacao"]
    assert c["id"] in [x["id"] for x in cliente.get(BASE, headers=cab).json()["compras"]]
    antes = inv.obter(item["id"])["saldos"]["novo"]
    rec = cliente.post(f"{BASE}/{c['id']}/receber", json={"estado": "novo"}, headers=cab)
    assert rec.status_code == 200 and inv.obter(item["id"])["saldos"]["novo"] == antes + 3


def teste_a_mesma_nova_compra_duas_vezes_seguidas_e_recusada(cliente, cab, fpsl, item):
    a = _nova(cliente, cab, item_id=item["id"], descricao=MARCA + " duplo clique")
    assert a.status_code == 201, a.text
    b = _nova(cliente, cab, item_id=item["id"], descricao=MARCA + " duplo clique")
    assert b.status_code == 409 and f"#{a.json()['id']}" in b.json()["detail"], b.text
    assert banco.um("SELECT count(*) n FROM estoque_compra WHERE descricao = %s", (MARCA + " duplo clique",))["n"] == 1
    assert len(_gastos(fpsl)) == 1, "a repetida não lança gasto"
    # outra compra de verdade (valor diferente) passa
    assert _nova(cliente, cab, item_id=item["id"], descricao=MARCA + " duplo clique", valor_total_centavos="45001").status_code == 201


def teste_nova_compra_sem_comprovante_ou_sem_valor_nao_grava(cliente, cab, fpsl):
    antes = banco.um("SELECT count(*) n FROM estoque_compra")["n"]
    assert _nova(cliente, cab, arquivo=False, descricao=MARCA + " sem nota").status_code == 400
    assert _nova(cliente, cab, descricao=MARCA + " sem valor", valor_total_centavos="0").status_code == 400
    assert banco.um("SELECT count(*) n FROM estoque_compra")["n"] == antes


# ── 16/12: o campo "Item do inventário" no formulário de sugestão de compras ──
def teste_o_formulario_de_sugestao_tem_o_item_do_inventario_lido_na_hora(item):
    from movizap import formularios
    d = formularios.definicao("compras")
    campo = [c for c in d["campos"] if c["nome"] == "ITEM_DO_INVENTARIO"]
    assert len(campo) == 1, "o campo do item não existe no formulário compras"
    campo = campo[0]
    assert campo["tipo"] == "list" and campo["fonte"] == "estoque_itens" and campo["obrigatorio"] is False
    assert [c["nome"] for c in d["campos"]][:2] == ["SUGESTAO", "ITEM_DO_INVENTARIO"]
    # 🚨 A chave fica DEPOIS de CONTACT_NAME na ordem do jsonb (por tamanho): o resumo do card não muda.
    from movizap.paineis import _resumo
    com = {"SUGESTAO": "Cabo de rede", "VALOR": "R$ 184,00", "CONTACT_NAME": "Fulano", "ITEM_DO_INVENTARIO": item["codigo"]}
    sem = {k: v for k, v in com.items() if k != "ITEM_DO_INVENTARIO"}
    assert _resumo(com) == _resumo(sem)
    so_texto = {"SUGESTAO": "Cabo de rede", "CONTACT_NAME": "Fulano"}
    assert _resumo({**so_texto, "ITEM_DO_INVENTARIO": item["codigo"]}) == _resumo(so_texto)
    ativos = [i for i in inv.listar() if i["ativo"]]
    assert len(campo["opcoes"]) == len(ativos)
    minha = [o for o in campo["opcoes"] if o["value"] == item["codigo"]]
    assert minha == [{"value": item["codigo"], "label": f"{item['codigo']} {item['nome']}"}]


def teste_o_card_leva_o_item_do_pedido_para_o_registro(cliente, cab, fpsl, item):
    form = banco.um("SELECT id FROM formulario WHERE slug = 'compras'")["id"]
    sol = banco.um("INSERT INTO formulario_solicitacao (formulario_id, valores) VALUES (%s, %s::jsonb) RETURNING id",
                   (form, json.dumps({"SUGESTAO": MARCA + " pedido com item", "ITEM_DO_INVENTARIO": item["codigo"], "CONTACT_NAME": "Teste"})))["id"]
    card = _card()
    banco.executar("UPDATE pipeline_card SET solicitacao_id = %s WHERE id = %s", (sol, card))
    try:
        d = cliente.get(f"/api/paineis/compras/card/{card}/compra", headers=cab).json()
        assert d["pedido"]["item_codigo"] == item["codigo"]
    finally:
        banco.executar("DELETE FROM pipeline_card WHERE id = %s", (card,))
        banco.executar("DELETE FROM formulario_solicitacao WHERE id = %s", (sol,))
