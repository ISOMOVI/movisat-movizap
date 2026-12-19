# -*- coding: utf-8 -*-
r"""VENDA DE EQUIPAMENTO (18/12) — o caminho da Compra de equipamento (item 30 d).

🚨 NADA SAI PARA FORA: o FPSL é trocado NA BORDA (`venda_equipamento._fpsl`) e
cada chamada é registrada. Nada fala com o Harmonit nem com o WhatsApp. O que
este arquivo cria (solicitação "Zz Teste Venda 1812", cards, anexo, observações
da OS de sentinela 99.919.xxx) sai antes e depois, inclusive o PDF do disco.
"""
import json
import pathlib
import shutil
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from movizap import banco, formularios, pipeline  # noqa: E402
from movizap import venda_equipamento as ve  # noqa: E402
from movizap.operacao import DadoInvalido  # noqa: E402

NOME = "Zz Teste Venda 1812"
QUEM = {"id": None, "nome": NOME}
OS_SENTINELA = 99_919_001
PDF = b"%PDF-1.4\n% venda de teste\n%%EOF\n"


class Resposta:
    def __init__(self, status, corpo):
        self.status_code = status
        self._corpo = corpo

    def json(self):
        return self._corpo


@pytest.fixture
def fpsl(monkeypatch):
    """A borda do FPSL, dublada. `respostas[(metodo, sub)]` = (status, corpo)."""
    estado = {"chamadas": [], "respostas": {
        ("POST", "extrair"): (200, {"perfil": "venda", "termo": "439", "data": "02/12/2026",
                                    "cliente_documento": "12.345.678/0001-90",
                                    "item": {"codigo": "ST4305", "descricao": "ST4305 (SKD)",
                                             "quantidade": "2"},
                                    "produto": {"id": 6966, "codigo": "ST4305",
                                                "descricao": "ST4305 (SKD)"},
                                    "avisos": []}),
        ("GET", "cliente"): (200, {"documento": "12345678000190", "situacao": "ok",
                                   "recado": "", "harmonit": {"id": 257686, "nome": "Zz Cliente"},
                                   "weso": None}),
        ("POST", "os/previa"): (200, {"perfil": "venda", "operacoes": [
            {"descricao": "ENTREGA MATERIAL: 02 ST4305 (SKD) | VENDA 439"}], "avisos": []}),
        ("POST", "os/gerar"): (200, {"criadas": [{"ok": True, "numero_ordem": OS_SENTINELA}]}),
    }}

    def falso(usuario, metodo, sub, query, corpo, tipo):
        if (metodo, sub) not in ve.ROTAS:
            raise DadoInvalido("Caminho fora da geração de venda.")
        estado["chamadas"].append({"metodo": metodo, "sub": sub, "query": query,
                                   "corpo": corpo, "tipo": tipo})
        status, corpo_r = estado["respostas"][(metodo, sub)]
        return Resposta(status, corpo_r)

    monkeypatch.setattr(ve, "_fpsl", falso)
    return estado


def _limpar():
    sids = [r["id"] for r in banco.varios(
        """SELECT s.id FROM formulario_solicitacao s JOIN formulario f ON f.id = s.formulario_id
            WHERE f.codigo = 'COMPRA_EQUIPAMENTO' AND s.valores->>'CONTACT_NAME' = %s""", (NOME,))]
    if sids:
        origens = [r["id"] for r in banco.varios(
            "SELECT id FROM pipeline_card WHERE solicitacao_id = ANY(%s)", (sids,))]
        if origens:
            banco.executar("DELETE FROM pipeline_card WHERE origem_card_id = ANY(%s)", (origens,))
            banco.executar("DELETE FROM pipeline_card WHERE id = ANY(%s)", (origens,))
        for a in banco.varios("SELECT caminho FROM formulario_arquivo WHERE solicitacao_id = ANY(%s)",
                              (sids,)):
            pasta = pathlib.Path(a["caminho"]).parent
            if str(pasta).startswith(str(formularios.PASTA_ANEXOS)):
                shutil.rmtree(pasta, ignore_errors=True)
        banco.executar("DELETE FROM formulario_arquivo WHERE solicitacao_id = ANY(%s)", (sids,))
        banco.executar("DELETE FROM os_observacao WHERE solicitacao_id = ANY(%s)", (sids,))
        banco.executar("DELETE FROM formulario_solicitacao WHERE id = ANY(%s)", (sids,))
    banco.executar("DELETE FROM os_observacao WHERE numero_os = %s", (OS_SENTINELA,))


@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    _limpar()
    yield
    banco.abrir()
    _limpar()


@pytest.fixture(autouse=True)
def entre():
    yield
    _limpar()


def _card_de_compra() -> dict:
    """Um pedido de compra como o formulário criaria, no card do Contratual."""
    d = formularios.definicao(ve.SLUG_DA_COMPRA, so_ativo=False)
    r = formularios.registrar(d, {"CONTACT_NAME": NOME}, [], ip=None)
    destino = formularios.etapa_de_destino(ve.SLUG_DA_COMPRA)
    assert destino and destino["codigo_tela"] == "PNL_1.5"
    return pipeline.criar(destino["aba_id"], destino["id"], solicitacao_id=r["id"],
                          cliente_id=None, atendente_id=None) | {"solicitacao_id": r["id"]}


def _onde(card_id):
    return banco.um("""SELECT c.id, a.codigo_tela, e.titulo AS etapa, c.desfecho, c.titulo,
                              c.origem_card_id, c.solicitacao_id
                         FROM pipeline_card c JOIN painel_aba a ON a.id = c.aba_id
                         JOIN pipeline_etapa e ON e.id = c.etapa_id WHERE c.id = %s""", (card_id,))


# ---------------------------------------------------------- 1. Venda lançada
def test_venda_lancada_guarda_o_pdf_finaliza_e_abre_o_chamado():
    c = _card_de_compra()
    r = ve.venda_lancada(c["id"], "venda 439.pdf", PDF, "application/pdf", QUEM)
    assert r["ok"] and r["andou_para"]["titulo"] == "Atendimento feito"

    contratual = _onde(c["id"])
    assert contratual["codigo_tela"] == "PNL_1.5" and contratual["desfecho"] == "resolvido"
    assert contratual["etapa"] == "Atendimento feito"

    anexo = banco.um("SELECT campo, nome_original, caminho, bytes FROM formulario_arquivo WHERE id = %s",
                     (r["anexo_id"],))
    assert anexo["campo"] == ve.CAMPO_DO_PDF and anexo["nome_original"] == "venda 439.pdf"
    assert pathlib.Path(anexo["caminho"]).read_bytes() == PDF

    chamado = _onde(r["chamado_id"])
    assert chamado["codigo_tela"] == "PNL_1.1" and chamado["etapa"] == "Chamados"
    assert chamado["titulo"] == "Compra de equipamento"
    assert chamado["origem_card_id"] == c["id"] and chamado["solicitacao_id"] is None
    obs = banco.um("SELECT texto FROM os_observacao WHERE solicitacao_id = %s ORDER BY id DESC LIMIT 1",
                   (c["solicitacao_id"],))
    assert "Venda lançada" in obs["texto"] and "venda 439.pdf" in obs["texto"]


def test_a_ficha_do_chamado_mostra_o_pdf_do_pedido():
    """O PDF aparece no chamado da Operação pela solicitação de origem, sem cópia."""
    c = _card_de_compra()
    r = ve.venda_lancada(c["id"], "venda.pdf", PDF, None, QUEM)
    d = formularios.uma(c["solicitacao_id"])
    assert [a["campo"] for a in d["anexos"]] == [ve.CAMPO_DO_PDF]


@pytest.mark.parametrize("nome,dados", [("venda.pdf", b""), ("venda.txt", PDF),
                                        ("venda.pdf", b"nao e pdf")])
def test_sem_pdf_de_verdade_nada_muda(nome, dados):
    c = _card_de_compra()
    with pytest.raises(DadoInvalido):
        ve.venda_lancada(c["id"], nome, dados, None, QUEM)
    assert _onde(c["id"])["desfecho"] is None
    assert banco.um("SELECT count(*) n FROM formulario_arquivo WHERE solicitacao_id = %s",
                    (c["solicitacao_id"],))["n"] == 0
    assert banco.um("SELECT count(*) n FROM pipeline_card WHERE origem_card_id = %s",
                    (c["id"],))["n"] == 0


def test_venda_lancada_so_no_card_de_compra_e_uma_vez():
    c = _card_de_compra()
    ve.venda_lancada(c["id"], "venda.pdf", PDF, None, QUEM)
    with pytest.raises(DadoInvalido):   # já finalizado
        ve.venda_lancada(c["id"], "venda.pdf", PDF, None, QUEM)
    assert banco.um("SELECT count(*) n FROM pipeline_card WHERE origem_card_id = %s",
                    (c["id"],))["n"] == 1


# ------------------------------------------------------------ 2. Gerar Venda
def _chamado_pronto():
    c = _card_de_compra()
    r = ve.venda_lancada(c["id"], "venda 439.pdf", PDF, None, QUEM)
    return c, r["chamado_id"]


def test_ler_manda_o_pdf_ao_fpsl_no_perfil_venda_e_confere_o_cliente(fpsl):
    _c, chamado = _chamado_pronto()
    lido = ve.ler(chamado, QUEM)
    extrair, cliente = fpsl["chamadas"]
    assert extrair["sub"] == "extrair" and extrair["query"] == "perfil=venda"
    assert extrair["tipo"].startswith("multipart/form-data; boundary=")
    assert PDF in extrair["corpo"] and b'filename="venda 439.pdf"' in extrair["corpo"]
    assert cliente["sub"] == "cliente" and cliente["query"] == "documento=12345678000190"
    assert lido["venda"]["numero"] == "439" and lido["venda"]["produto"]["id"] == 6966
    assert lido["cliente"]["harmonit"]["id"] == 257686


def test_recusa_do_fpsl_na_leitura_volta_por_extenso(fpsl):
    _c, chamado = _chamado_pronto()
    fpsl["respostas"][("POST", "extrair")] = (400, {"detail": "Este termo tem 2 itens"})
    with pytest.raises(DadoInvalido, match="Este termo tem 2 itens"):
        ve.ler(chamado, QUEM)


ESCOLHA = {"cliente_id": 257686, "produto_servico_id": 6966, "numero": "439",
           "item": {"descricao": "ST4305 (SKD)", "quantidade": "2"}}


def test_previa_nao_confirma_e_gerar_confirma(fpsl):
    _c, chamado = _chamado_pronto()
    ve.previa(chamado, QUEM, ESCOLHA)
    corpo = json.loads(fpsl["chamadas"][-1]["corpo"])
    assert corpo["perfil"] == "venda" and corpo["confirmar"] is False
    assert corpo["placas"] == [] and corpo["termo"] == "439"
    assert corpo["itens"] == [{"descricao": "ST4305 (SKD)", "quantidade": "2"}]
    ve.gerar(chamado, QUEM, ESCOLHA)
    assert json.loads(fpsl["chamadas"][-1]["corpo"])["confirmar"] is True


def test_gerar_finaliza_o_chamado_e_abre_o_card_do_financeiro(fpsl):
    c, chamado = _chamado_pronto()
    d = ve.gerar(chamado, QUEM, ESCOLHA)
    assert d["os_geradas"] == [OS_SENTINELA] and d["chamado_finalizado"] is True
    assert _onde(chamado)["desfecho"] == "virou_os"

    fin = _onde(d["card_financeiro"])
    assert fin["codigo_tela"] == "PNL_1.4" and fin["etapa"] == "Nova solicitação"
    assert fin["titulo"] == "Venda de Equipamento"
    # 🚨 a origem é o card do CONTRATUAL: é ele que tem as respostas e o PDF
    assert fin["origem_card_id"] == c["id"]
    # a OS recebe o log de origem, e o pedido recebe o número da OS
    assert banco.um("SELECT count(*) n FROM os_observacao WHERE numero_os = %s",
                    (OS_SENTINELA,))["n"] >= 1
    marca = banco.um("SELECT texto FROM os_observacao WHERE solicitacao_id = %s "
                     "AND texto LIKE 'OS gerada por este chamado:%%'", (c["solicitacao_id"],))
    assert marca and str(OS_SENTINELA) in marca["texto"]


def test_o_card_do_financeiro_nao_se_repete(fpsl):
    c, _chamado = _chamado_pronto()
    origem = ve._card(c["id"])
    a = ve.abrir_no_financeiro(origem, QUEM)
    b = ve.abrir_no_financeiro(origem, QUEM)
    assert a == b


def test_fpsl_recusa_a_geracao_e_nada_muda(fpsl):
    c, chamado = _chamado_pronto()
    fpsl["respostas"][("POST", "os/gerar")] = (409, {"detail": "A venda 439 já gerou OS"})
    with pytest.raises(DadoInvalido, match="já gerou OS"):
        ve.gerar(chamado, QUEM, ESCOLHA)
    assert _onde(chamado)["desfecho"] is None
    assert banco.um("SELECT count(*) n FROM pipeline_card WHERE origem_card_id = %s AND titulo = %s",
                    (c["id"], "Venda de Equipamento"))["n"] == 0


def test_gerar_venda_so_no_chamado_de_compra(fpsl):
    c = _card_de_compra()
    with pytest.raises(DadoInvalido):
        ve.ler(c["id"], QUEM)            # card do Contratual não é o chamado
    assert fpsl["chamadas"] == []


def test_a_borda_verdadeira_tem_lista_fechada():
    for metodo, sub in (("POST", "lote"), ("POST", "placas/uma"), ("GET", "perfis")):
        with pytest.raises(DadoInvalido):
            ve._fpsl(QUEM, metodo, sub, "", b"", None)


# ------------------------------------------------------------------ rotas
ROTAS = ["/api/paineis/contratual/chamado/{card_id}/venda-lancada",
         "/api/paineis/operacao/chamado/{card_id}/gerar-venda",
         "/api/paineis/operacao/chamado/{card_id}/gerar-venda/previa",
         "/api/paineis/operacao/chamado/{card_id}/gerar-venda/gerar"]


def test_as_rotas_estao_no_roteador():
    """⚠️ Pelo roteador desta frente: incluí-lo no `main.py` é da sessão principal."""
    from movizap import rotas_venda_1812
    caminhos = [getattr(r, "path", "") for r in rotas_venda_1812.router.routes]
    for rota in ROTAS:
        assert caminhos.count(rota) == 1, rota


def test_as_rotas_pedem_login():
    from fastapi import FastAPI
    from movizap import rotas_venda_1812
    app = FastAPI()
    app.include_router(rotas_venda_1812.router)
    cliente = TestClient(app)
    assert cliente.get(ROTAS[1].format(card_id=1)).status_code in (401, 403)
    assert cliente.post(ROTAS[3].format(card_id=1), json=ESCOLHA).status_code in (401, 403)
