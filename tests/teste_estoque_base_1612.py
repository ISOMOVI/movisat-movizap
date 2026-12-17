# -*- coding: utf-8 -*-
r"""Estoque › Resumo, Base tecnológica e Relatórios na BASE NOVA (16/12) — POR HTTP.

🔵 Dele, 15/12 e 16/12: trazer as três telas para a base nova do MoviZap.

O que se protege:
  · as três rotas existem, vêm antes do curinga da SPA e pedem login (401);
  · o Resumo conta os itens ATIVOS do Inventário, soma o saldo e monta a árvore
    tipo › grupo › subgrupo; o que está em veículo vem da base dos veículos;
  · "em estoque" é o saldo do Inventário SEM o danificado, só dos itens cujo
    tipo é Rastreador (ou Chip);
  · a Base tecnológica devolve a série com placa, modelo, código e chip; `tipo`
    desconhecido é 400;
  · os Relatórios: instalados por modelo (da base dos veículos), fora de veículo
    por item (do saldo), saldo por estado e danificados;
  · base dos veículos fora do ar vira 502 com a frase, NUNCA zero.

🚨 O dublê fica NA BORDA (a leitura do FPSL interno) e devolve o dado no formato
REAL da rota `base/equipamentos` (as chaves de `equipamento_instalado`).
O banco é o real; o que o teste cria leva a MARCA e sai no fim.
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
from movizap import estoque_base as eb  # noqa: E402
from movizap import rotas_estoque_1512 as r_inv  # noqa: E402
from movizap import rotas_estoque_1612 as r_base  # noqa: E402
from movizap.config import settings  # noqa: E402

INV = "/api/estoque/inventario"
SPA = "/{caminho:path}"
MARCA = "Zz Teste Base 1612"

# O formato real de `GET base/equipamentos` do FPSL interno (16/12).
EQUIPAMENTOS = [
    {"veiculo_id": 3, "placa": "ABC1D23", "cliente_chave": "11222333000181", "rastreador_serie": "356354871998424",
     "rastreador_modelo": "XT40", "rastreador_codigo": "P-106", "chip_iccid": "8955170000208189143",
     "chip_numero": "44792499218914", "chip_operadora": "ESEYE", "chip_codigo": "P-024", "lido_em": "2026-12-14T14:14:51+00:00"},
    {"veiculo_id": 4, "placa": "RDABC1D23", "cliente_chave": "11222333000181", "rastreador_serie": "1700035899",
     "rastreador_modelo": "XT40", "rastreador_codigo": "P-106", "chip_iccid": None, "chip_numero": None,
     "chip_operadora": None, "chip_codigo": None, "lido_em": "2026-12-14T14:14:51+00:00"},
    {"veiculo_id": 5, "placa": "XYZ9K88", "cliente_chave": "99888777000166", "rastreador_serie": "999000111",
     "rastreador_modelo": "Suntech ST8300", "rastreador_codigo": "P-094", "chip_iccid": "8955170000201225472",
     "chip_numero": "44762497417535", "chip_operadora": "ESEYE", "chip_codigo": "P-024", "lido_em": "2026-12-15T10:00:00+00:00"},
]


def limpar():
    banco.executar("DELETE FROM estoque_item WHERE catalogo_id IN "
                   "(SELECT id FROM catalogo_item WHERE nome LIKE %s)", ("%" + MARCA + "%",))
    banco.executar("DELETE FROM estoque_contagem WHERE motivo LIKE %s", ("%" + MARCA + "%",))
    banco.executar("DELETE FROM catalogo_item WHERE nome LIKE %s", ("%" + MARCA + "%",))
    banco.executar("DELETE FROM estoque_subgrupo WHERE nome LIKE %s", ("%" + MARCA + "%",))
    banco.executar("DELETE FROM estoque_grupo WHERE nome LIKE %s", ("%" + MARCA + "%",))
    banco.executar("DELETE FROM estoque_tipo WHERE nome LIKE %s", ("%" + MARCA + "%",))


@pytest.fixture(scope="module", autouse=True)
def base_limpa():
    banco.abrir()
    limpar()
    yield
    banco.abrir()
    limpar()


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(r_inv.router)
    app.include_router(r_base.router)
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def cab():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


@pytest.fixture()
def veiculos(monkeypatch):
    monkeypatch.setattr(eb, "equipamentos", lambda: [dict(e) for e in EQUIPAMENTOS])


@pytest.fixture(scope="module")
def item(cliente, cab):
    """Um item de sentinela num tipo que começa com "Rastreador", com 3 novos e 2 danificados."""
    t = cliente.post(INV + "/cadastro/tipos", json={"nome": "Rastreador " + MARCA, "controle": "serie"}, headers=cab)
    assert t.status_code == 201, t.text
    g = cliente.post(INV + "/cadastro/grupos", json={"nome": MARCA + " grupo", "tipo_id": t.json()["id"]}, headers=cab)
    s = cliente.post(INV + "/cadastro/subgrupos", json={"nome": MARCA + " sub", "grupo_id": g.json()["id"]}, headers=cab)
    assert s.status_code == 201, s.text
    i = cliente.post(INV + "/item", headers=cab, json={"nome": MARCA + " aparelho", "subgrupo_id": s.json()["id"]})
    assert i.status_code == 201, i.text
    for estado, contado in (("novo", 3), ("danificado", 2)):
        r = cliente.post(INV + "/contagem", headers=cab,
                         json={"estado": estado, "motivo": MARCA + " contagem", "itens": [{"item_id": i.json()["id"], "contado": contado}]})
        assert r.status_code == 201, r.text
    return {"id": i.json()["id"], "codigo": i.json()["codigo"], "tipo_id": t.json()["id"],
            "grupo_id": g.json()["id"], "sub_id": s.json()["id"]}


def teste_sem_login_401(cliente):
    for rota in ("/api/estoque/resumo", "/api/estoque/base", "/api/estoque/relatorios"):
        assert cliente.get(rota).status_code == 401, rota


def teste_no_app_de_verdade_as_rotas_vem_antes_do_curinga():
    caminhos = [getattr(r, "path", None) for r in main.app.routes]
    spa = caminhos.index(SPA)
    for p in ("/api/estoque/resumo", "/api/estoque/base", "/api/estoque/relatorios"):
        assert p in caminhos and caminhos.index(p) < spa, p
        assert caminhos.count(p) == 1, f"{p} registrada mais de uma vez: a primeira vence"


def teste_resumo_conta_o_inventario_e_os_veiculos(cliente, cab, veiculos, item):
    r = cliente.get("/api/estoque/resumo", headers=cab)
    assert r.status_code == 200, r.text
    d = r.json()
    ativos = banco.um("SELECT count(*) n FROM estoque_item i JOIN catalogo_item c ON c.id = i.catalogo_id WHERE c.ativo")["n"]
    saldo = banco.um("SELECT COALESCE(sum(s.quantidade), 0) n FROM estoque_item_saldo s JOIN estoque_item i ON i.id = s.item_id "
                     "JOIN catalogo_item c ON c.id = i.catalogo_id WHERE c.ativo")["n"]
    assert d["produtos"]["total"] == ativos and d["saldo_total"] == saldo
    assert d["rastreadores"]["instalados"] == 3 and d["chips"]["em_rastreador"] == 2
    assert d["veiculos_lidos_em"] == "2026-12-15T10:00:00+00:00"
    no = [t for t in d["arvore"]["grupos"] if t["id"] == item["tipo_id"]]
    assert len(no) == 1 and no[0]["quantidade"] == 1 and no[0]["saldo"] == 5
    assert no[0]["filhos"][0]["id"] == item["grupo_id"] and no[0]["filhos"][0]["filhos"][0]["id"] == item["sub_id"]
    assert sum(t["quantidade"] for t in d["arvore"]["grupos"]) == ativos


def teste_em_estoque_e_o_saldo_sem_o_danificado(cliente, cab, veiculos, item):
    antes = cliente.get("/api/estoque/resumo", headers=cab).json()["rastreadores"]["em_estoque"]
    r = cliente.post(INV + "/contagem", headers=cab,
                     json={"estado": "novo", "motivo": MARCA + " contagem 2", "itens": [{"item_id": item["id"], "contado": 7}]})
    assert r.status_code == 201, r.text
    depois = cliente.get("/api/estoque/resumo", headers=cab).json()["rastreadores"]["em_estoque"]
    assert depois - antes == 4, "novo foi de 3 para 7; o danificado (2) não entra"
    r = cliente.post(INV + "/contagem", headers=cab,
                     json={"estado": "novo", "motivo": MARCA + " contagem 3", "itens": [{"item_id": item["id"], "contado": 3}]})
    assert r.status_code == 201, r.text


def teste_base_tecnologica_por_serie(cliente, cab, veiculos):
    r = cliente.get("/api/estoque/base?tipo=rastreador", headers=cab)
    assert r.status_code == 200, r.text
    itens = r.json()["itens"]
    assert len(itens) == 3
    assert itens[0] == {"equipamento": "356354871998424", "modelo": "XT40", "codigo": "P-106", "instalado": True,
                        "placa": "ABC1D23", "numero_chip": "8955170000208189143"}
    chips = cliente.get("/api/estoque/base?tipo=chip", headers=cab).json()["itens"]
    assert len(chips) == 2, "veículo sem chip não vira linha de chip"
    assert chips[0] == {"numero_chip": "8955170000208189143", "numero_linha": "44792499218914", "operadora": "ESEYE",
                        "codigo": "P-024", "rastreador": "356354871998424", "placa": "ABC1D23"}
    assert cliente.get("/api/estoque/base?tipo=outro", headers=cab).status_code == 400


def teste_relatorios(cliente, cab, veiculos, item):
    r = cliente.get("/api/estoque/relatorios", headers=cab)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["instalados_por_modelo"] == [{"modelo": "Suntech ST8300", "quantidade": 1}, {"modelo": "XT40", "quantidade": 2}]
    meu = [x for x in d["fora_de_veiculo_por_modelo"] if x["modelo"].startswith(item["codigo"] + " ")]
    assert meu and meu[0]["quantidade"] == 3
    dan = [x for x in d["danificados"] if x["item_ref"] == item["codigo"]]
    assert dan and dan[0]["quantidade"] == 2
    assert [x["estado"] for x in d["saldo_por_estado"]] == ["novo", "rotativo", "reutilizavel", "danificado"]
    total = banco.um("SELECT COALESCE(sum(s.quantidade), 0) n FROM estoque_item_saldo s JOIN estoque_item i ON i.id = s.item_id "
                     "JOIN catalogo_item c ON c.id = i.catalogo_id WHERE c.ativo")["n"]
    assert sum(x["quantidade"] for x in d["saldo_por_estado"]) == total
    assert d["chips_em_rastreador"] == 2 and isinstance(d["chips_em_estoque"], int)


def teste_base_dos_veiculos_fora_do_ar_vira_502_e_nao_zero(cliente, cab, monkeypatch):
    def cair():
        raise eb.BaseIndisponivel("a base dos veículos não respondeu (ConnectError)")
    monkeypatch.setattr(eb, "equipamentos", cair)
    for rota in ("/api/estoque/resumo", "/api/estoque/base", "/api/estoque/relatorios"):
        r = cliente.get(rota, headers=cab)
        assert r.status_code == 502 and "não respondeu" in r.json()["detail"], (rota, r.text)


def teste_a_leitura_da_borda_recusa_resposta_que_nao_e_200(monkeypatch):
    class Resp:
        status_code = 401

        def json(self):
            return {}
    monkeypatch.setattr(eb.ponte, "_chave", lambda: "x")
    monkeypatch.setattr(eb.httpx, "get", lambda *a, **k: Resp())
    with pytest.raises(eb.BaseIndisponivel):
        eb.equipamentos()
