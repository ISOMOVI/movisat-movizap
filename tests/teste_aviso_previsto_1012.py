# -*- coding: utf-8 -*-
r"""O aviso ao cliente vai falhar? — antes de mover (10/12, preventivo 5).

🔵 Aprovado por ele: selo ao abrir o card (sem telefone / sem dado que uma etapa
LIGADA usa) e "sem termo" no quadro, com o "?" do porquê. As MESMAS regras do
aviso de verdade, contra a ficha que a tela já leu (nenhuma ida ao Harmonit).
A etapa 677 é a de teste dos disparos; o texto de PRODUÇÃO volta no fim.
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, disparo_etapa, main  # noqa: E402
from movizap.config import settings  # noqa: E402

ETAPA = 677
OS_TESTE = 99_906_188
SPA = "/{caminho:path}"
FICHA_OK = {"cliente_telefone": "+5518998116168",
            "descricao": "Retirada: TJN 0B09 | FABIANO ALPHA ROTA NORTE | x | TERMO 8952 | O.S: 1"}


@pytest.fixture(scope="module", autouse=True)
def producao():
    banco.abrir()
    antes = disparo_etapa.da_etapa(ETAPA)
    yield
    banco.abrir()
    if antes:
        banco.executar("UPDATE etapa_mensagem SET texto = %s, ativo = %s "
                       "WHERE situacao_id = %s", (antes["texto"], antes["ativo"], ETAPA))


def _texto(t, ativo=True):
    banco.executar("UPDATE etapa_mensagem SET texto = %s, ativo = %s "
                   "WHERE situacao_id = %s", (t, ativo, ETAPA))


def _da_677(r):
    return next((e for e in r["etapas"] if e["situacao_id"] == ETAPA), None)


def test_TERMO_que_falta_numa_etapa_ligada_aparece_com_o_nome_da_etapa():
    _texto("Termo {{Termo}}")
    r = disparo_etapa.checar_aviso(OS_TESTE, {"cliente_telefone": "+5518998116168",
                                              "descricao": "sem padrao"})
    e = _da_677(r)
    assert r["vai_falhar"] is True and e and e["faltando"] == ["{{Termo}}"]
    assert e["nome"] and r["porque_dado"]


def test_com_o_dado_a_etapa_NAO_aparece():
    _texto("Termo {{Termo}}")
    assert _da_677(disparo_etapa.checar_aviso(OS_TESTE, FICHA_OK)) is None


def test_etapa_DESLIGADA_nao_conta():
    _texto("Termo {{Termo}}", ativo=False)
    assert _da_677(disparo_etapa.checar_aviso(OS_TESTE, {"descricao": "x"})) is None


def test_SEM_TELEFONE_aparece_com_o_porque():
    _texto("Oi")
    r = disparo_etapa.checar_aviso(OS_TESTE, {"cliente_telefone": "", "cliente_id": None})
    assert r["vai_falhar"] is True and r["telefone"]["porque"]


def test_o_NOME_nao_faz_falhar():
    """O primeiro nome é opcional desde 10/12 ("senão sem nome")."""
    _texto("Olá {{Contato: Primeiro nome}}")
    assert _da_677(disparo_etapa.checar_aviso(OS_TESTE, {"cliente_telefone": "+5518998116168"})) is None


def test_etapas_que_EXIGEM_termo_fora_a_opcional():
    _texto("Termo {{Termo}}")
    exigem = disparo_etapa.etapas_que_exigem_termo()
    assert ETAPA in exigem
    assert 15694 not in exigem, "na 15694 o termo é opcional (decisão de 09/12)"


def test_CONFERIR_nao_vai_ao_harmonit(monkeypatch):
    from movizap import fpsl_ponte

    def proibido(n):
        raise AssertionError("checar_aviso não pode ler a ficha de novo")
    monkeypatch.setattr(fpsl_ponte, "ficha_da_os", proibido)
    _texto("Termo {{Termo}}")
    disparo_etapa.checar_aviso(OS_TESTE, FICHA_OK)


# ------------------------------------------------------------------ por HTTP
@pytest.fixture(scope="module")
def cliente():
    with TestClient(main.app) as c:
        yield c


@pytest.fixture
def cab():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


def test_rotas_antes_do_curinga_e_401(cliente):
    caminhos = [getattr(r, "path", None) for r in main.app.routes]
    for rota in ("/api/paineis/operacao/aviso-previsto", "/api/paineis/operacao/etapas-com-termo"):
        assert rota in caminhos and caminhos.index(rota) < caminhos.index(SPA)
    assert cliente.get("/api/paineis/operacao/etapas-com-termo").status_code == 401
    assert cliente.get("/api/paineis/operacao/aviso-previsto?numero_os=1").status_code == 401


def test_http_conferir_e_etapas(cliente, cab):
    _texto("Termo {{Termo}}")
    r = cliente.get("/api/paineis/operacao/aviso-previsto", headers=cab,
                    params={"numero_os": OS_TESTE, "cliente_telefone": "+5518998116168",
                            "descricao": "sem padrao"})
    assert r.status_code == 200, r.text
    assert _da_677(r.json())["faltando"] == ["{{Termo}}"]
    r2 = cliente.get("/api/paineis/operacao/etapas-com-termo", headers=cab)
    assert r2.status_code == 200 and ETAPA in r2.json()["etapas"] and r2.json()["porque"]
