# -*- coding: utf-8 -*-
r"""O segredo que vai no CAMINHO não chega ao log do aplicativo (15/12) — POR HTTP, no app de verdade.

🚨 Medido em 15/12: `identificar_requisicao` registra `request.url.path` de todo pedido que passa de 1 s
ou dá erro, e o caminho do webhook do Evolution leva o segredo. O filtro `MascararSegredoDoCaminho` só
estava no log de acesso do uvicorn; o `log` do app escreveu o segredo 18 vezes no journal de 09/12 a 15/12.

O que se protege: pedido ao webhook com erro (o caso que registra) sai no log com `<segredo>` no lugar;
o mesmo para o link do checklist do técnico; caminho comum continua inteiro (o log serve para achar a rota).
O valor usado aqui é FALSO, de sentinela: o segredo de verdade nunca entra no teste.
"""
import logging
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from movizap import main  # noqa: E402

FALSO = "ZzSentinelaQueNaoEhSegredo1512"


@pytest.fixture(scope="module")
def cliente():
    with TestClient(main.app) as c:
        yield c


def _texto(caplog):
    return "\n".join(r.getMessage() for r in caplog.records)


def test_webhook_recusado_nao_escreve_o_que_veio_no_caminho(cliente, caplog):
    with caplog.at_level(logging.INFO, logger="movizap"):
        r = cliente.post("/api/webhook/evolution/" + FALSO, json={})
    assert r.status_code >= 400, "segredo errado tem de ser recusado (é a recusa que registra)"
    texto = _texto(caplog)
    assert "/api/webhook/evolution/<segredo>" in texto, texto[:300]
    assert FALSO not in texto


def test_link_do_checklist_tambem_nao_vai_para_o_log(cliente, caplog):
    with caplog.at_level(logging.INFO, logger="movizap"):
        r = cliente.get("/api/publico/checklist/" + FALSO)
    assert r.status_code >= 400
    texto = _texto(caplog)
    assert FALSO not in texto and "/api/publico/checklist/<segredo>" in texto, texto[:300]


def test_caminho_comum_continua_inteiro_no_log(cliente, caplog):
    with caplog.at_level(logging.INFO, logger="movizap"):
        assert cliente.get("/api/estoque/inventario").status_code == 401
    assert "/api/estoque/inventario" in _texto(caplog)


def test_o_filtro_esta_no_log_do_app_e_no_de_acesso():
    tem = lambda nome: any(isinstance(f, main.MascararSegredoDoCaminho) for f in logging.getLogger(nome).filters)  # noqa: E731
    assert tem("uvicorn.access") and tem(main.log.name)
