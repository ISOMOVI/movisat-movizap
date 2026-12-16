# -*- coding: utf-8 -*-
r"""Catálogo de produtos e serviços, fase 1 (10/12, CAD_3.5) — POR HTTP, no
Postgres de verdade (migração 144).

🔵 Dele: *"uma base de produtos e serviços ... como a do Harmonit, só que aqui
no MoviZap"*. O que se protege:
  · o código nasce aqui, por tipo (P-/S-/A- + número), em sequência, e não muda
    -- e o tipo também não;
  · nome é obrigatório e único por tipo (entre tipos pode);
  · cobrança nula = "a definir", e o filtro a acha; preço nulo = sem preço;
  · valor patrimonial só existe para produto;
  · desativar tira da lista padrão e não apaga;
  · quem criou e quem alterou ficam gravados;
  · sem login 401; a tela nasce `owner` e é concedível na página "Cadastro";
  · a rota fica antes do curinga da SPA no app de verdade.
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, main  # noqa: E402
from movizap import permissao_paineis as pp  # noqa: E402
from movizap import telas  # noqa: E402
from movizap import rotas_catalogo_1012 as rc  # noqa: E402
from movizap.config import settings  # noqa: E402

ROTA = "/api/catalogo"
SPA = "/{caminho:path}"
MARCA = "Zz Teste Catalogo 1012"


def limpar():
    banco.executar("DELETE FROM catalogo_item WHERE nome LIKE %s", (MARCA + "%",))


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


@pytest.fixture
def cab():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


def _criar(cliente, cab, **campos):
    corpo = {"tipo": "produto", **campos}
    corpo["nome"] = f"{MARCA} {campos.get('nome', 'item')}"
    return cliente.post(ROTA, json=corpo, headers=cab)


def _numero(codigo):
    return int(codigo.split("-")[1])


def teste_sem_login_401(cliente):
    assert cliente.get(ROTA).status_code == 401
    assert cliente.post(ROTA, json={}).status_code == 401


def teste_cria_com_codigo_do_tipo_e_em_sequencia(cliente, cab):
    a = _criar(cliente, cab, nome="rastreador A", cobranca="unica",
               valor_patrimonial_centavos=110000, harmonit_id=338502)
    assert a.status_code == 201, a.text
    b = _criar(cliente, cab, nome="rastreador B")
    s = _criar(cliente, cab, tipo="servico", nome="instalacao", cobranca="unica",
               preco_centavos=10000)
    ad = _criar(cliente, cab, tipo="adicional", nome="4G", cobranca="mensal")
    a, b, s, ad = a.json(), b.json(), s.json(), ad.json()
    assert a["codigo"].startswith("P-") and b["codigo"].startswith("P-")
    assert _numero(b["codigo"]) == _numero(a["codigo"]) + 1
    assert s["codigo"].startswith("S-") and ad["codigo"].startswith("A-")
    assert a["harmonit_id"] == 338502 and a["harmonit_tipo"] == "produto"
    assert a["valor_patrimonial_centavos"] == 110000 and a["preco_centavos"] is None
    assert s["preco_centavos"] == 10000 and s["harmonit_tipo"] is None
    assert a["criado_por_nome"], "quem criou tem de ficar gravado"
    assert a["ativo"] is True and a["origem"] == "manual"


def teste_recusas(cliente, cab):
    assert _criar(cliente, cab, tipo="combo", nome="x").status_code == 400
    r = cliente.post(ROTA, json={"tipo": "servico", "nome": "   "}, headers=cab)
    assert r.status_code == 400 and "obrigatório" in r.json()["detail"]
    assert _criar(cliente, cab, nome="cobra errado", cobranca="semanal").status_code == 400
    assert _criar(cliente, cab, nome="negativo", preco_centavos=-1).status_code == 400


def teste_nome_unico_por_tipo_mas_nao_entre_tipos(cliente, cab):
    assert _criar(cliente, cab, tipo="servico", nome="Bloqueio").status_code == 201
    r = _criar(cliente, cab, tipo="servico", nome="BLOQUEIO")
    assert r.status_code == 400 and "Já existe" in r.json()["detail"]
    assert _criar(cliente, cab, tipo="adicional", nome="Bloqueio").status_code == 201


def teste_patrimonial_so_em_produto(cliente, cab):
    r = _criar(cliente, cab, tipo="servico", nome="sem aparelho",
               valor_patrimonial_centavos=5000)
    assert r.status_code == 201 and r.json()["valor_patrimonial_centavos"] is None


def teste_editar_grava_quem_e_nao_muda_o_tipo(cliente, cab):
    item = _criar(cliente, cab, tipo="servico", nome="km", cobranca="por_unidade",
                  unidade="km", preco_centavos=100).json()
    r = cliente.put(f"{ROTA}/{item['id']}", headers=cab, json={
        **item, "nome": f"{MARCA} km deslocamento", "preco_centavos": 120})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["preco_centavos"] == 120 and d["unidade"] == "km"
    assert d["codigo"] == item["codigo"], "o código não muda"
    assert d["atualizado_por_nome"] and d["atualizado_em"]
    r = cliente.put(f"{ROTA}/{item['id']}", headers=cab, json={**d, "tipo": "produto"})
    assert r.status_code == 400 and "tipo não muda" in r.json()["detail"]
    assert cliente.put(f"{ROTA}/999999999", headers=cab,
                       json={"nome": "x"}).status_code == 404


def teste_desativar_tira_da_lista_e_nao_apaga(cliente, cab):
    item = _criar(cliente, cab, tipo="adicional", nome="vai sair", cobranca="mensal").json()
    r = cliente.put(f"{ROTA}/{item['id']}", headers=cab, json={**item, "ativo": False})
    assert r.status_code == 200 and r.json()["ativo"] is False
    padrao = cliente.get(ROTA, params={"busca": item["codigo"]}, headers=cab).json()["itens"]
    assert item["id"] not in [i["id"] for i in padrao]
    todos = cliente.get(ROTA, params={"busca": item["codigo"], "incluir_inativos": True},
                        headers=cab).json()["itens"]
    assert item["id"] in [i["id"] for i in todos]


def teste_filtros(cliente, cab):
    sem = _criar(cliente, cab, tipo="servico", nome="sem cobranca definida").json()
    assert sem["cobranca"] is None
    r = cliente.get(ROTA, params={"cobranca": "a_definir", "busca": MARCA}, headers=cab)
    ids = [i["id"] for i in r.json()["itens"]]
    assert sem["id"] in ids
    assert all(i["cobranca"] is None for i in r.json()["itens"])
    r = cliente.get(ROTA, params={"tipo": "adicional", "busca": MARCA}, headers=cab)
    assert r.json()["itens"] and all(i["tipo"] == "adicional" for i in r.json()["itens"])
    assert cliente.get(ROTA, params={"tipo": "combo"}, headers=cab).status_code == 400
    por_codigo = cliente.get(ROTA, params={"busca": sem["codigo"]}, headers=cab).json()["itens"]
    assert [i["id"] for i in por_codigo] == [sem["id"]]


def teste_a_tela_nasce_owner_e_concedivel_na_pagina_estoque():
    # 15/12, dele: "o catálogo deve ser movido para esse grupo do estoque".
    t = telas.por_codigo("CAD_3.5")
    assert t["permissao"] == "owner" and t["rota"] == "/cadastro/catalogo"
    assert telas.grupo_da(t) == "Estoque"
    assert "CAD_3.5" in pp.codigos_concediveis("Estoque")


def teste_no_app_de_verdade_vem_antes_do_curinga():
    caminhos = [getattr(r, "path", None) for r in main.app.routes]
    assert ROTA in caminhos
    assert caminhos.index(ROTA) < caminhos.index(SPA)
