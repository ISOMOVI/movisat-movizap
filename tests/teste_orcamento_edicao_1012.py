# -*- coding: utf-8 -*-
r"""Editar orçamento, trava, log, últimos do técnico e resumo do dia (10/12).

🔵 Dele: *"editar os orçamentos ... e reenviar ao técnico e fixar a alteração
mesmo - contudo, se já tiver saído da etapa 1 do serviço de fechamento dos
técnicos ... não poderá editar ... alterações e criações geram logs internos
sempre"*.

🚨 Escrito ANTES do código. O quadro do pagamento é dublado no FORMATO REAL de
`fpsl_ponte.quadro_do_pagamento` (medido 10/12: `colunas[].chave` =
movimentacao/preparacao/validacao/procfy/enviado, `cards[].artefatos[]` com
`numero_os`, `coluna`, `lote_id`). NADA envia nada.

⚠️ A EDIÇÃO GRAVADA precisa da migração 147 (`versao`, `orcamento_log`): sem ela
esses casos PULAM dizendo por quê -- e a rota responde 503.
"""
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco  # noqa: E402
from movizap import orcamento as orc  # noqa: E402
from movizap import rotas_orcamento_1012 as ro  # noqa: E402
from movizap.config import settings  # noqa: E402

NUMERO_SENTINELA = 9_999_101


def quadro(*artefatos):
    """O formato REAL do quadro: as 5 colunas, os artefatos dentro de cards."""
    colunas = {k: [] for k in ("movimentacao", "preparacao", "validacao", "procfy", "enviado")}
    for a in artefatos:
        colunas[a["coluna"]].append(a)
    return {"colunas": [{"chave": k, "total": len(v),
                         "cards": [{"artefatos": v}] if v else []} for k, v in colunas.items()]}


def art(numero_os, coluna, lote_id=None):
    return {"numero_os": numero_os, "coluna": coluna, "lote_id": lote_id, "id": numero_os}


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    _limpar()
    yield
    banco.abrir()
    _limpar()


def _limpar():
    banco.executar("DELETE FROM orcamento_item WHERE orcamento_id IN "
                   "(SELECT id FROM orcamento WHERE numero = %s)", (NUMERO_SENTINELA,))
    banco.executar("DELETE FROM orcamento WHERE numero = %s", (NUMERO_SENTINELA,))


# ---------------------------------------------------------------- a trava
class TestTrava:
    def test_na_etapa_1_pode_editar(self):
        g = {"ordens_os": [17105], "numero": 1}
        assert orc.trava_de_edicao(g, quadro=quadro(art(17105, "movimentacao"))) is None

    def test_os_que_nao_esta_no_quadro_pode_editar(self):
        g = {"ordens_os": [17105], "numero": 1}
        assert orc.trava_de_edicao(g, quadro=quadro(art(99, "validacao"))) is None

    def test_saiu_da_etapa_1_trava_e_diz_onde_esta(self):
        g = {"ordens_os": [17105, 16991], "numero": 1}
        t = orc.trava_de_edicao(g, quadro=quadro(art(17105, "movimentacao"),
                                                 art(16991, "validacao")))
        assert t and "16991" in t and "Validação" in t

    def test_em_lote_mesmo_na_coluna_1_trava(self):
        g = {"ordens_os": [17105], "numero": 1}
        assert orc.trava_de_edicao(g, quadro=quadro(art(17105, "movimentacao", lote_id=7)))

    def test_cancelado_trava(self):
        g = {"ordens_os": [17105], "numero": 1, "cancelado_em": "2026-12-10"}
        assert "cancelado" in orc.trava_de_edicao(g, quadro=quadro())

    def test_fpsl_sem_resposta_TRAVA(self, monkeypatch):
        """Na dúvida, trava: editar no escuro é o conflito que a regra evita."""
        from movizap import fpsl_ponte

        def estoura():
            raise fpsl_ponte.FpslIndisponivel("fora do ar")
        monkeypatch.setattr(fpsl_ponte, "quadro_do_pagamento", estoura)
        t = orc.trava_de_edicao({"ordens_os": [17105], "numero": 1})
        assert t and "não consegui conferir" in t


def test_pdf_da_versao_2_e_outro_papel():
    base = dict(numero=1, tecnico="T", ordens=[1],
                itens=[{"servico": "X", "unidade": "un", "preco_unit_centavos": 100,
                        "quantidade": 1, "valor_centavos": 100}], total_centavos=100)
    assert orc.montar_pdf(**base) != orc.montar_pdf(**base, versao=2)


# ---------------------------------------------------------------- HTTP
@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(ro.router)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def cab():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


def test_resumo_do_dia_exige_login(cliente):
    assert cliente.get("/api/agenda/do-dia?data=2026-12-11").status_code == 401


def test_resumo_do_dia_formato(cliente, cab):
    r = cliente.get("/api/agenda/do-dia?data=2026-12-10&de=17:00&ate=19:00", headers=cab)
    assert r.status_code == 200
    j = r.json()
    assert j["de"] == "17:00" and j["ate"] == "19:00"
    for a in j["agendamentos"]:
        assert {"inicio", "estado", "cliente_nome", "tecnico_nome", "ordens",
                "mesmo_tecnico"} <= set(a)


def test_resumo_do_dia_hora_invalida_e_400(cliente, cab):
    assert cliente.get("/api/agenda/do-dia?data=2026-12-10&de=xx",
                       headers=cab).status_code == 400


def test_ultimos_de_conversa_que_nao_e_de_tecnico_vem_vazio(cliente, cab):
    r = cliente.get("/api/orcamento/ultimos?conversa_id=0", headers=cab)
    assert r.status_code == 200 and r.json()["orcamentos"] == []


def test_ultimos_do_tecnico_no_maximo_5_e_com_trava(cliente, cab, monkeypatch):
    from movizap import fpsl_ponte
    monkeypatch.setattr(fpsl_ponte, "quadro_do_pagamento", lambda: quadro())
    linha = banco.um("SELECT conversa_id FROM orcamento WHERE conversa_id IS NOT NULL "
                     " AND tecnico_contato_id IS NOT NULL ORDER BY id DESC LIMIT 1")
    if not linha or not ro._tecnico_da_conversa(linha["conversa_id"]):
        pytest.skip("nenhuma conversa de técnico com orçamento")
    r = cliente.get(f"/api/orcamento/ultimos?conversa_id={linha['conversa_id']}", headers=cab)
    assert r.status_code == 200
    lista = r.json()["orcamentos"]
    assert 1 <= len(lista) <= 5
    assert all("editavel" in o and "trava" in o for o in lista)


def test_edicao_exige_login(cliente):
    assert cliente.get("/api/orcamentos/1/edicao").status_code == 401


def test_edicao_de_inexistente_e_404(cliente, cab):
    assert cliente.get("/api/orcamentos/0/edicao", headers=cab).status_code == 404


# ---------------------------------------------- a edição gravada (precisa da 147)
def _tem_147():
    banco.abrir()
    return orc.tem_log()


def _sentinela():
    banco.abrir()
    tec = banco.um("SELECT id FROM contato WHERE relacao = 'tecnico' ORDER BY id LIMIT 1")
    at = banco.um("SELECT id FROM atendente ORDER BY id LIMIT 1")
    # 🆕 10/12: `orcamento.conversa_id` é NOT NULL no banco -- o dublê sem
    # conversa era irreal (só apareceu quando a 147 tirou o skip).
    conv = banco.um("SELECT id FROM conversa ORDER BY id LIMIT 1")
    linha = banco.um(
        "INSERT INTO orcamento (numero, tecnico_contato_id, conversa_id, total_centavos, "
        " criado_por, ordens_os) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
        (NUMERO_SENTINELA, tec["id"], conv["id"], 10000, at["id"], [17105]))
    banco.executar(
        "INSERT INTO orcamento_item (orcamento_id, ordem, servico, preco_unit_centavos, "
        " quantidade, unidade, valor_centavos) VALUES (%s,1,'KM DESLOCAMENTO',100,100,'km',10000)",
        (linha["id"],))
    return linha["id"], at["id"]


@pytest.mark.skipif("not _tem_147()", reason="falta a migração 147 (versao/orcamento_log)")
class TestEdicaoGravada:
    def test_edita_mantem_numero_sobe_versao_e_loga(self):
        _limpar()
        oid, at = _sentinela()
        r = orc.editar(oid, itens=[{"servico": "KM DESLOCAMENTO", "unidade": "km",
                                    "preco_unit": "1.00", "quantidade": "55"}],
                       ordens=[17105], motivo="KM corrigido", atendente_id=at,
                       enviar_na_conversa=None, quadro=quadro(art(17105, "movimentacao")))
        assert r["numero"] == NUMERO_SENTINELA and r["versao"] == 2
        assert r["total_centavos"] == 5500
        h = orc.historico(oid)
        assert h[-1]["acao"] == "editado" and h[-1]["motivo"] == "KM corrigido"
        assert h[-1]["antes"]["total_centavos"] == 10000
        assert h[-1]["depois"]["total_centavos"] == 5500

    def test_travado_nao_grava_nada(self):
        _limpar()
        oid, at = _sentinela()
        with pytest.raises(PermissionError):
            orc.editar(oid, itens=[{"servico": "KM DESLOCAMENTO", "unidade": "km",
                                    "preco_unit": "1.00", "quantidade": "55"}],
                       ordens=[17105], motivo="x", atendente_id=at,
                       quadro=quadro(art(17105, "validacao")))
        assert orc.por_id(oid)["total_centavos"] == 10000

    def test_sem_motivo_e_recusado(self):
        _limpar()
        oid, at = _sentinela()
        with pytest.raises(ValueError):
            orc.editar(oid, itens=[{"servico": "KM DESLOCAMENTO", "unidade": "km",
                                    "preco_unit": "1.00", "quantidade": "55"}],
                       ordens=[17105], motivo="  ", atendente_id=at, quadro=quadro())

    def test_o_reenvio_manda_o_pdf_da_versao_nova(self):
        _limpar()
        oid, at = _sentinela()
        enviados = []

        def enviar(dados, mime, nome, legenda):   # o formato REAL de responder_com_arquivo
            enviados.append((mime, nome, legenda, len(dados)))
            return {"ok": True, "conversa_id": 1, "mensagem_id": None,
                    "midia_id": None, "id_externo": "ZZ-1012"}
        r = orc.editar(oid, itens=[{"servico": "KM DESLOCAMENTO", "unidade": "km",
                                    "preco_unit": "1.00", "quantidade": "60"}],
                       ordens=[17105], motivo="KM", atendente_id=at,
                       enviar_na_conversa=enviar, quadro=quadro())
        assert r["enviado"]["ok"] and enviados[0][0] == "application/pdf"


@pytest.mark.skipif("_tem_147()", reason="a 147 já está aplicada")
def test_sem_a_147_a_rota_de_editar_responde_503(cliente, cab):
    linha = banco.um("SELECT id FROM orcamento ORDER BY id DESC LIMIT 1")
    if not linha:
        pytest.skip("nenhum orçamento")
    r = cliente.put(f"/api/orcamentos/{linha['id']}", headers=cab,
                    json={"itens": [{"servico": "X", "unidade": "un", "preco_unit": "1.00",
                                     "quantidade": "1"}], "ordens": [], "motivo": "teste"})
    assert r.status_code == 503
