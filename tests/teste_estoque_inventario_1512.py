# -*- coding: utf-8 -*-
r"""Inventário do estoque no MoviZap (15/12, EST_1.3, migração 150) — POR HTTP.

🔵 Dele, 15/12: *"o catálogo deve ser movido para esse grupo do estoque e
certificar que todo produto ou serviço mapeado tenha um código, cadastre os
itens no inventário e use o mesmo código"* · *"todos eles podem nascer com a
quantidade 1"* · *"serviços não entram aqui"*.

O que se protege:
  · item novo entra no CATÁLOGO como produto e no estoque na mesma gravação,
    com o MESMO código, saldo 1 em "novo", provisório, e o movimento;
  · nome repetido é recusado e NADA fica pela metade (nem no catálogo);
  · renomear o item renomeia o produto do catálogo (um nome só);
  · a contagem grava o contado, tira o provisório e deixa o movimento com o
    ajuste; sem motivo, negativa ou com item repetido é recusada inteira;
  · tipo/grupo/subgrupo: nome repetido recusado; quem tem item ativo não se inativa;
  · o catálogo mora no grupo Estoque; as rotas vêm antes do curinga; sem login 401.

O banco é o real; tudo que o teste cria leva a MARCA e sai no fim.
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, main, telas  # noqa: E402
from movizap import permissao_paineis as pp  # noqa: E402
from movizap import rotas_estoque_1512 as re_  # noqa: E402
from movizap.config import settings  # noqa: E402

BASE = "/api/estoque/inventario"
SPA = "/{caminho:path}"
MARCA = "Zz Teste Estoque 1512"


def limpar():
    banco.executar("DELETE FROM estoque_item WHERE catalogo_id IN "
                   "(SELECT id FROM catalogo_item WHERE nome LIKE %s)", (MARCA + "%",))
    banco.executar("DELETE FROM estoque_contagem WHERE motivo LIKE %s", (MARCA + "%",))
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
    app.include_router(re_.router)
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def cab():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


@pytest.fixture(scope="module")
def arvore(cliente, cab):
    """tipo › grupo › subgrupo de sentinela."""
    t = cliente.post(BASE + "/cadastro/tipos", json={"nome": MARCA + " tipo", "controle": "quantidade"}, headers=cab)
    assert t.status_code == 201, t.text
    g = cliente.post(BASE + "/cadastro/grupos", json={"nome": MARCA + " grupo", "tipo_id": t.json()["id"]}, headers=cab)
    assert g.status_code == 201, g.text
    s = cliente.post(BASE + "/cadastro/subgrupos", json={"nome": MARCA + " sub", "grupo_id": g.json()["id"]}, headers=cab)
    assert s.status_code == 201, s.text
    return {"tipo": t.json()["id"], "grupo": g.json()["id"], "sub": s.json()["id"]}


def _item(cliente, cab, arvore, nome, **mais):
    return cliente.post(BASE + "/item", headers=cab,
                        json={"nome": f"{MARCA} {nome}", "subgrupo_id": arvore["sub"], **mais})


def teste_sem_login_401(cliente):
    assert cliente.get(BASE).status_code == 401
    assert cliente.post(BASE + "/item", json={}).status_code == 401
    assert cliente.post(BASE + "/contagem", json={"estado": "novo"}).status_code == 401


def teste_item_novo_entra_no_catalogo_com_o_mesmo_codigo_e_saldo_1(cliente, cab, arvore):
    r = _item(cliente, cab, arvore, "sensor A", minimo=2)
    assert r.status_code == 201, r.text
    i = r.json()
    assert i["codigo"].startswith("P-") and i["saldo"] == 1 and i["saldos"]["novo"] == 1
    assert i["provisorio"] is True and i["controle"] == "quantidade" and i["minimo"] == 2
    cat = banco.um("SELECT codigo, tipo, origem, ativo FROM catalogo_item WHERE id = %s", (i["catalogo_id"],))
    assert cat == {"codigo": i["codigo"], "tipo": "produto", "origem": "estoque", "ativo": True}
    assert [(m["origem"], m["delta"], m["saldo_depois"]) for m in i["movimentos"]] == [("nascimento", 1, 1)]
    todos = cliente.get(BASE, headers=cab).json()
    assert i["id"] in [x["id"] for x in todos["itens"]]
    assert {"tipos", "grupos", "subgrupos", "estados"} <= set(todos)


def teste_nome_repetido_e_recusado_e_nada_fica_pela_metade(cliente, cab, arvore):
    assert _item(cliente, cab, arvore, "repetido").status_code == 201
    antes = banco.um("SELECT count(*) n FROM catalogo_item WHERE nome LIKE %s", (MARCA + "%",))["n"]
    r = _item(cliente, cab, arvore, "REPETIDO")
    assert r.status_code == 400 and "Já existe" in r.json()["detail"]
    assert banco.um("SELECT count(*) n FROM catalogo_item WHERE nome LIKE %s", (MARCA + "%",))["n"] == antes


def teste_recusas_do_item(cliente, cab, arvore):
    assert cliente.post(BASE + "/item", json={"nome": "  ", "subgrupo_id": arvore["sub"]}, headers=cab).status_code == 400
    assert cliente.post(BASE + "/item", json={"nome": MARCA + " sem sub"}, headers=cab).status_code == 400
    assert _item(cliente, cab, arvore, "controle errado", controle="lote").status_code == 400
    assert _item(cliente, cab, arvore, "minimo negativo", minimo=-1).status_code == 400
    assert banco.um("SELECT count(*) n FROM catalogo_item WHERE nome LIKE %s",
                    (MARCA + " %errado%",))["n"] == 0


def teste_renomear_o_item_renomeia_o_produto_do_catalogo(cliente, cab, arvore):
    i = _item(cliente, cab, arvore, "nome velho").json()
    r = cliente.put(f"{BASE}/item/{i['id']}", json={"nome": MARCA + " nome novo", "minimo": 5, "controle": "serie"}, headers=cab)
    assert r.status_code == 200, r.text
    assert r.json()["nome"] == MARCA + " nome novo" and r.json()["minimo"] == 5 and r.json()["controle"] == "serie"
    assert r.json()["codigo"] == i["codigo"], "o código não muda"
    assert banco.um("SELECT nome FROM catalogo_item WHERE id = %s", (i["catalogo_id"],))["nome"] == MARCA + " nome novo"
    assert cliente.put(f"{BASE}/item/999999999", json={"nome": "x"}, headers=cab).status_code == 404


def teste_contagem_grava_o_contado_tira_o_provisorio_e_deixa_o_movimento(cliente, cab, arvore):
    a = _item(cliente, cab, arvore, "contado A").json()
    b = _item(cliente, cab, arvore, "contado B").json()
    r = cliente.post(BASE + "/contagem", headers=cab, json={
        "estado": "novo", "motivo": MARCA + " contagem inicial",
        "itens": [{"item_id": a["id"], "contado": 7}, {"item_id": b["id"], "contado": 1}]})
    assert r.status_code == 201, r.text
    assert r.json()["itens"] == 2 and r.json()["ajustes"] == 1
    a2 = cliente.get(f"{BASE}/item/{a['id']}", headers=cab).json()
    assert a2["saldos"]["novo"] == 7 and a2["saldo"] == 7 and a2["provisorio"] is False
    assert (a2["movimentos"][0]["origem"], a2["movimentos"][0]["delta"], a2["movimentos"][0]["saldo_depois"]) == ("contagem", 6, 7)
    b2 = cliente.get(f"{BASE}/item/{b['id']}", headers=cab).json()
    assert b2["provisorio"] is False and b2["movimentos"][0]["delta"] == 0
    # outro estado soma no total, sem mexer no "novo"
    r = cliente.post(BASE + "/contagem", headers=cab, json={
        "estado": "danificado", "motivo": MARCA + " bancada", "itens": [{"item_id": a["id"], "contado": 2}]})
    assert r.status_code == 201
    a3 = cliente.get(f"{BASE}/item/{a['id']}", headers=cab).json()
    assert a3["saldos"] == {"novo": 7, "rotativo": 0, "reutilizavel": 0, "danificado": 2} and a3["saldo"] == 9
    movs = cliente.get(BASE + "/movimentos", params={"busca": MARCA + " contado A", "origem": "contagem"}, headers=cab).json()["movimentos"]
    assert len(movs) == 2 and all(m["quem"] for m in movs)


def teste_contagem_recusada_inteira(cliente, cab, arvore):
    a = _item(cliente, cab, arvore, "recusa A").json()

    def contar(**corpo):
        return cliente.post(BASE + "/contagem", headers=cab, json={"estado": "novo", "motivo": MARCA + " x", **corpo})
    assert contar(motivo="   ", itens=[{"item_id": a["id"], "contado": 3}]).status_code == 400
    assert contar(itens=[]).status_code == 400
    assert contar(itens=[{"item_id": a["id"], "contado": -1}]).status_code == 400
    assert contar(itens=[{"item_id": a["id"], "contado": 3}, {"item_id": a["id"], "contado": 4}]).status_code == 400
    assert contar(itens=[{"item_id": a["id"], "contado": 3}, {"item_id": 999999999, "contado": 1}]).status_code == 400
    assert contar(estado="emprestado", itens=[{"item_id": a["id"], "contado": 3}]).status_code == 400
    depois = cliente.get(f"{BASE}/item/{a['id']}", headers=cab).json()
    assert depois["saldo"] == 1 and depois["provisorio"] is True and len(depois["movimentos"]) == 1


def teste_cadastros_nome_repetido_e_inativar_com_item(cliente, cab, arvore):
    r = cliente.post(BASE + "/cadastro/subgrupos", json={"nome": MARCA + " SUB", "grupo_id": arvore["grupo"]}, headers=cab)
    assert r.status_code == 400 and "Já existe" in r.json()["detail"]
    assert cliente.post(BASE + "/cadastro/grupos", json={"nome": MARCA + " sem tipo"}, headers=cab).status_code == 400
    assert cliente.post(BASE + "/cadastro/marcas", json={"nome": MARCA}, headers=cab).status_code == 400
    i = _item(cliente, cab, arvore, "prende o subgrupo").json()
    for qual, chave in (("subgrupos", "sub"), ("grupos", "grupo"), ("tipos", "tipo")):
        r = cliente.put(f"{BASE}/cadastro/{qual}/{arvore[chave]}", json={"ativo": False}, headers=cab)
        assert r.status_code == 400 and "mova os itens" in r.json()["detail"], qual
    r = cliente.put(f"{BASE}/cadastro/grupos/{arvore['grupo']}", json={"nome": MARCA + " grupo renomeado"}, headers=cab)
    assert r.status_code == 200
    assert cliente.get(f"{BASE}/item/{i['id']}", headers=cab).json()["grupo"] == MARCA + " grupo renomeado"


def teste_subgrupo_sem_item_ativo_inativa_e_nao_recebe_item_novo(cliente, cab, arvore):
    s = cliente.post(BASE + "/cadastro/subgrupos", json={"nome": MARCA + " vazio", "grupo_id": arvore["grupo"]}, headers=cab).json()
    assert cliente.put(f"{BASE}/cadastro/subgrupos/{s['id']}", json={"ativo": False}, headers=cab).status_code == 200
    r = cliente.post(BASE + "/item", json={"nome": MARCA + " em inativo", "subgrupo_id": s["id"]}, headers=cab)
    assert r.status_code == 400 and "inativo" in r.json()["detail"]


def teste_resolver_tira_o_ponto_a_revisar(cliente, cab, arvore):
    i = _item(cliente, cab, arvore, "com ponto").json()
    banco.executar("UPDATE estoque_item SET revisar = %s WHERE id = %s", (["vínculo sugerido", "possível repetido"], i["id"]))
    r = cliente.post(f"{BASE}/item/{i['id']}/resolver", json={"ponto": "vínculo sugerido"}, headers=cab)
    assert r.status_code == 200 and r.json()["revisar"] == ["possível repetido"]


def teste_o_catalogo_mora_no_grupo_estoque():
    t = telas.por_codigo("CAD_3.5")
    assert telas.grupo_da(t) == "Estoque" and t["permissao"] == "owner"
    assert "CAD_3.5" in pp.codigos_concediveis("Estoque")
    assert "CAD_3.5" not in pp.codigos_concediveis("Cadastro")
    assert telas.grupo_da(telas.por_codigo("EST_1.3")) == "Estoque"


def teste_no_app_de_verdade_as_rotas_vem_antes_do_curinga():
    caminhos = [getattr(r, "path", None) for r in main.app.routes]
    spa = caminhos.index(SPA)
    for p in (BASE, BASE + "/movimentos", BASE + "/item", BASE + "/item/{item_id}", BASE + "/contagem",
              BASE + "/cadastro/{qual}", BASE + "/cadastro/{qual}/{cadastro_id}", BASE + "/item/{item_id}/resolver"):
        assert p in caminhos and caminhos.index(p) < spa, p
