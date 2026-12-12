# -*- coding: utf-8 -*-
r"""Salvar o orçamento grava o valor na OS (11/12/2026).

🔵 Dele: *"proponha regra que altere o orçamento, no ato de salvá-lo já dispara
alteração do valor para a OS"* · *"com isso libero o financeiro e previno recall
de orçamento com OS"* · aprovada: *"siga com as duas propostas"*.

🚨 Escrito ANTES do código. NADA fala com o FPSL nem com o Harmonit: o dublê
está NA BORDA (`fpsl_ponte._postar`, com o corpo e a resposta no formato real da
rota `/api/os/valores-de-servico`). O interruptor de PRODUÇÃO não é tocado: os
testes dublam `orcamento_os.ligado`/`definir`.

📏 Os casos têm os números medidos em 11/12: nº 48 (uma OS, 230 + km 63,80),
nº 23 ("3 x 130" + km 35,30 para as OS 17006/07/08) e nº 47 (duas linhas de
serviço diferentes para duas OS).
"""
import pathlib
import sys
from decimal import Decimal

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
pytest.importorskip("psycopg")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from movizap import auth, banco, fpsl_ponte  # noqa: E402
from movizap import orcamento as orc  # noqa: E402
from movizap import orcamento_os  # noqa: E402
from movizap import rotas_orcamento_1012 as ro  # noqa: E402
from movizap.config import settings  # noqa: E402

NUMERO = 9_999_111
LOGIN = "teste_orcamento_os_1112"


def item(servico, valor, *, unidade="un", quantidade="1", os_=None):
    return {"servico": servico, "unidade": unidade, "quantidade": Decimal(quantidade),
            "valor_centavos": valor, "ordens_os": os_}


# ------------------------------------------------------------ a repartição
class TestValoresPorOs:
    def test_uma_os_recebe_tudo(self):
        r = orc.valores_por_os([item("INSTALAÇÃO COM BLOQUEIO", 13000), item("INSTALAÇÃO SIMPLES", 10000),
                                item("KM DESLOCAMENTO", 6380, unidade="km", quantidade="63.8")], [17132])
        assert r == {"por_os": {17132: {"pagamento": 23000, "km": 6380}}}

    def test_sem_os_nao_ha_o_que_gravar(self):
        assert orc.valores_por_os([item("X", 100)], []) == {"por_os": {}}

    def test_servico_com_quantidade_igual_ao_numero_de_os_reparte_igual(self):
        """📏 nº 23: PAGAMENTO DE TECNICO 3 un = 390 para 3 OS; o km diz a OS dele."""
        r = orc.valores_por_os([item("PAGAMENTO DE TECNICO", 39000, quantidade="3"),
                                item("KM DESLOCAMENTO", 3530, unidade="km", quantidade="35.3",
                                     os_=[17006])], [17006, 17007, 17008])
        assert r == {"por_os": {17006: {"pagamento": 13000, "km": 3530},
                                17007: {"pagamento": 13000, "km": 0},
                                17008: {"pagamento": 13000, "km": 0}}}

    def test_a_linha_que_diz_a_os_vai_para_ela(self):
        """📏 nº 47: retirada de 70 na 17219, instalação de 100 na 17220."""
        r = orc.valores_por_os([item("RETIRADA SIMPLES", 7000, os_=[17219]),
                                item("INSTALAÇÃO COM BLOQUEIO", 10000, os_=[17220])], [17219, 17220])
        assert r == {"por_os": {17219: {"pagamento": 7000, "km": 0},
                                17220: {"pagamento": 10000, "km": 0}}}

    def test_o_centavo_que_sobra_fica_com_a_primeira(self):
        r = orc.valores_por_os([item("X", 10000, os_=[1, 2, 3])], [1, 2, 3])
        assert [r["por_os"][n]["pagamento"] for n in (1, 2, 3)] == [3334, 3333, 3333]

    def test_km_sem_os_em_orcamento_de_varias_e_indefinido(self):
        """🚨 Não se chuta em qual OS vai o deslocamento."""
        r = orc.valores_por_os([item("PAGAMENTO DE TECNICO", 16000, quantidade="2"),
                                item("KM DESLOCAMENTO", 1998, unidade="km", quantidade="22.2")],
                               [17039, 17040])
        assert "por_os" not in r and "KM DESLOCAMENTO" in r["indefinido"]

    def test_servico_sem_os_e_quantidade_que_nao_bate_e_indefinido(self):
        r = orc.valores_por_os([item("RETIRADA SIMPLES", 7000), item("INSTALAÇÃO", 10000)], [1, 2])
        assert "indefinido" in r


def test_calcular_guarda_a_os_da_linha_e_recusa_os_torta():
    linhas, _ = orc.calcular([{"servico": "X", "preco_unit": "70.00", "quantidade": "1",
                               "unidade": "un", "os": [17220, 17219, 17220]},
                              {"servico": "Y", "preco_unit": "1.00", "quantidade": "1", "os": []}])
    assert linhas[0]["ordens_os"] == [17219, 17220] and linhas[1]["ordens_os"] is None
    with pytest.raises(ValueError):
        orc.calcular([{"servico": "X", "preco_unit": "1", "quantidade": "1", "os": ["abc"]}])


def test_os_da_linha_tem_de_ser_do_orcamento():
    linhas, _ = orc.calcular([{"servico": "X", "preco_unit": "1", "quantidade": "1", "os": [999]}])
    with pytest.raises(ValueError) as e:
        orc.conferir_os_das_linhas(linhas, [17219])
    assert "999" in str(e.value)
    orc.conferir_os_das_linhas(linhas, [999])


# ---------------------------------------------------------------- o banco
@pytest.fixture(scope="module", autouse=True)
def base():
    banco.abrir()
    _limpar()
    yield
    banco.abrir()
    _limpar()


def _limpar():
    banco.executar("DELETE FROM orcamento_item WHERE orcamento_id IN "
                   "(SELECT id FROM orcamento WHERE numero = %s)", (NUMERO,))
    banco.executar("DELETE FROM orcamento WHERE numero = %s", (NUMERO,))
    banco.executar("DELETE FROM atendente WHERE login = %s", (LOGIN,))


def test_a_migracao_149_esta_aplicada_e_o_interruptor_nasce_desligado_ou_e_dele():
    """M15: presença se afirma lendo a definição."""
    def tem(tabela, coluna):
        return banco.um("SELECT 1 FROM information_schema.columns WHERE table_name = %s "
                        "AND column_name = %s", (tabela, coluna))
    assert tem("orcamento_item", "ordens_os") and tem("orcamento", "os_gravacao")
    assert tem("orcamento", "os_gravada_em")
    linha = banco.um("SELECT valor FROM config WHERE chave = %s", (orcamento_os.CHAVE,))
    assert linha and linha["valor"] in ("0", "1")


def _sentinela(ordens, linhas):
    _limpar()
    tec = banco.um("SELECT id FROM contato WHERE relacao = 'tecnico' ORDER BY id LIMIT 1")
    at = banco.um("SELECT id FROM atendente ORDER BY id LIMIT 1")
    conv = banco.um("SELECT id FROM conversa ORDER BY id LIMIT 1")
    o = banco.um(
        "INSERT INTO orcamento (numero, tecnico_contato_id, conversa_id, total_centavos, "
        " criado_por, ordens_os) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
        (NUMERO, tec["id"], conv["id"], sum(l[3] for l in linhas), at["id"], ordens))
    for n, (servico, unidade, quantidade, valor, os_) in enumerate(linhas, start=1):
        banco.executar(
            "INSERT INTO orcamento_item (orcamento_id, ordem, servico, preco_unit_centavos, "
            " quantidade, unidade, valor_centavos, ordens_os) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (o["id"], n, servico, valor, quantidade, unidade, valor, os_))
    return o["id"], at["id"]


@pytest.fixture()
def ponte(monkeypatch):
    chamadas = []
    estado = {"resposta": lambda corpo: {"ok": True, "gravou": True, "mudou": True,
                                         "numero_os": corpo["numero_os"]}}

    def postar(caminho, corpo):
        chamadas.append((caminho, corpo))
        return estado["resposta"](corpo)

    monkeypatch.setattr(fpsl_ponte, "_postar", postar)
    monkeypatch.setattr(orcamento_os, "ligado", lambda: True)
    return chamadas, estado


def _guardado(oid):
    return banco.um("SELECT os_gravacao, os_gravada_em FROM orcamento WHERE id = %s", (oid,))


class TestGravar:
    def test_desligado_nao_chama_ninguem_e_nao_grava_nada(self, monkeypatch):
        chamadas = []
        monkeypatch.setattr(fpsl_ponte, "_postar", lambda *a: chamadas.append(a) or {})
        monkeypatch.setattr(orcamento_os, "ligado", lambda: False)
        oid, _ = _sentinela([17132], [("INSTALAÇÃO", "un", 1, 23000, None)])
        assert orcamento_os.gravar(oid, por="Erika") == {"ligado": False, "os": []}
        assert chamadas == [] and _guardado(oid)["os_gravacao"] is None

    def test_ligado_manda_por_os_em_reais_e_guarda_o_resultado(self, ponte):
        chamadas, _ = ponte
        oid, _ = _sentinela([17219, 17220], [("RETIRADA SIMPLES", "un", 1, 7000, [17219]),
                                             ("INSTALAÇÃO COM BLOQUEIO", "un", 1, 10000, [17220])])
        r = orcamento_os.gravar(oid, por="Erika")
        assert chamadas == [
            ("/api/os/valores-de-servico", {"numero_os": 17219, "pagamento": 70.0, "km": 0.0,
                                            "por": "Erika", "detalhe": f"orçamento nº {NUMERO} v1",
                                            "conferir": False}),
            ("/api/os/valores-de-servico", {"numero_os": 17220, "pagamento": 100.0, "km": 0.0,
                                            "por": "Erika", "detalhe": f"orçamento nº {NUMERO} v1",
                                            "conferir": False})]
        assert r["ligado"] is True and [x["ok"] for x in r["os"]] == [True, True]
        guardado = _guardado(oid)
        assert guardado["os_gravada_em"] is not None
        assert [x["numero_os"] for x in guardado["os_gravacao"]["os"]] == [17219, 17220]

    def test_os_que_o_fpsl_recusa_fica_dita_com_o_motivo(self, ponte):
        _, estado = ponte
        estado["resposta"] = lambda corpo: {
            "ok": False, "gravou": False, "causa": "em_lote", "numero_os": corpo["numero_os"],
            "motivo": "a OS 17132 já está em validacao no Serviço dos técnicos: o valor não é "
                      "alterado depois que entra em lote"}
        oid, _ = _sentinela([17132], [("INSTALAÇÃO", "un", 1, 23000, None)])
        r = orcamento_os.gravar(oid)
        assert r["os"][0]["ok"] is False and "validacao" in r["os"][0]["motivo"]
        assert _guardado(oid)["os_gravacao"]["os"][0]["causa"] == "em_lote"

    def test_fpsl_fora_do_ar_nao_estoura(self, monkeypatch):
        def cai(caminho, corpo):
            raise fpsl_ponte.FpslIndisponivel("zz fora do ar")

        monkeypatch.setattr(fpsl_ponte, "_postar", cai)
        monkeypatch.setattr(orcamento_os, "ligado", lambda: True)
        oid, _ = _sentinela([17132], [("INSTALAÇÃO", "un", 1, 23000, None)])
        r = orcamento_os.gravar(oid)
        assert r["os"][0]["ok"] is False and "zz fora do ar" in r["os"][0]["motivo"]

    def test_reparticao_indefinida_nao_chama_o_fpsl_e_diz_o_que_falta(self, ponte):
        chamadas, _ = ponte
        oid, _ = _sentinela([17039, 17040], [("INSTALAÇÃO COM BLOQUEIO", "un", 2, 16000, None),
                                             ("KM DESLOCAMENTO", "km", 22.2, 1998, None)])
        r = orcamento_os.gravar(oid)
        assert chamadas == [] and r["os"] == [] and "KM DESLOCAMENTO" in r["motivo"]
        assert "KM DESLOCAMENTO" in _guardado(oid)["os_gravacao"]["motivo"]

    def test_cancelado_e_inexistente_nao_gravam(self, ponte):
        chamadas, _ = ponte
        oid, _ = _sentinela([17132], [("INSTALAÇÃO", "un", 1, 23000, None)])
        banco.executar("UPDATE orcamento SET cancelado_em = now(), cancelado_motivo = 'zz' "
                       "WHERE id = %s", (oid,))
        assert "cancelado" in orcamento_os.gravar(oid)["motivo"]
        assert "não encontrado" in orcamento_os.gravar(0)["motivo"]
        assert chamadas == []


# ------------------------------------------------- o gancho no salvar
def _quadro_vazio():
    return {"colunas": []}


class TestOGanchoNoSalvar:
    def test_editar_grava_a_os_da_linha_e_chama_o_gancho_depois_do_commit(self):
        oid, at = _sentinela([17219, 17220], [("RETIRADA SIMPLES", "un", 1, 7000, None),
                                              ("INSTALAÇÃO SIMPLES", "un", 1, 8000, None)])
        visto = []

        def gancho(orcamento_id):
            # 🚨 já está no banco quando o gancho roda
            visto.append(orc.por_id(orcamento_id)["itens"])
            return {"ligado": True, "os": [{"numero_os": 17220, "ok": True}]}

        r = orc.editar(oid, motivo="valor da instalação", atendente_id=at, ordens=[17219, 17220],
                       itens=[{"servico": "RETIRADA SIMPLES", "unidade": "un", "preco_unit": "70.00",
                               "quantidade": "1", "os": [17219]},
                              {"servico": "INSTALAÇÃO COM BLOQUEIO", "unidade": "un",
                               "preco_unit": "100.00", "quantidade": "1", "os": [17220]}],
                       enviar_na_conversa=None, quadro=_quadro_vazio(), gravar_na_os=gancho)
        assert r["os"] == {"ligado": True, "os": [{"numero_os": 17220, "ok": True}]}
        assert [[int(o) for o in i["ordens_os"]] for i in visto[0]] == [[17219], [17220]]

    def test_gancho_que_estoura_nao_desfaz_nem_derruba_a_edicao(self):
        oid, at = _sentinela([17132], [("INSTALAÇÃO", "un", 1, 13000, None)])

        def estoura(_):
            raise RuntimeError("zz quebra")

        r = orc.editar(oid, motivo="x", atendente_id=at, ordens=[17132],
                       itens=[{"servico": "INSTALAÇÃO", "unidade": "un", "preco_unit": "230.00",
                               "quantidade": "1"}],
                       enviar_na_conversa=None, quadro=_quadro_vazio(), gravar_na_os=estoura)
        assert r["versao"] == 2 and r["os"]["os"] == [] and "RuntimeError" in r["os"]["motivo"]
        assert orc.por_id(oid)["total_centavos"] == 23000

    def test_sem_gancho_nada_muda_para_quem_ja_chamava(self):
        oid, at = _sentinela([17132], [("INSTALAÇÃO", "un", 1, 13000, None)])
        r = orc.editar(oid, motivo="x", atendente_id=at, ordens=[17132],
                       itens=[{"servico": "INSTALAÇÃO", "unidade": "un", "preco_unit": "231.00",
                               "quantidade": "1"}],
                       enviar_na_conversa=None, quadro=_quadro_vazio())
        assert r["os"] is None

    def test_mudar_so_a_os_da_linha_e_uma_alteracao(self):
        oid, at = _sentinela([1, 2], [("X", "un", 1, 13000, None)])
        r = orc.editar(oid, motivo="a OS certa", atendente_id=at, ordens=[1, 2],
                       itens=[{"servico": "X", "unidade": "un", "preco_unit": "130.00",
                               "quantidade": "1", "os": [2]}],
                       enviar_na_conversa=None, quadro=_quadro_vazio())
        assert r["versao"] == 2

    def test_os_da_linha_fora_do_orcamento_e_recusada_sem_gravar(self):
        oid, at = _sentinela([17132], [("INSTALAÇÃO", "un", 1, 13000, None)])
        with pytest.raises(ValueError):
            orc.editar(oid, motivo="x", atendente_id=at, ordens=[17132],
                       itens=[{"servico": "INSTALAÇÃO", "unidade": "un", "preco_unit": "230.00",
                               "quantidade": "1", "os": [999]}],
                       enviar_na_conversa=None, quadro=_quadro_vazio())
        assert orc.por_id(oid)["total_centavos"] == 13000


# ------------------------------------------------------------------ HTTP
@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(ro.router)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def cab():
    return {"Authorization": f"Bearer {auth.criar_token(settings.admin_login)}"}


@pytest.fixture
def cab_comum():
    banco.executar("DELETE FROM atendente WHERE login = %s", (LOGIN,))
    banco.executar(
        "INSERT INTO atendente (nome, login, email, senha_hash, perfil, ativo) "
        "VALUES ('Teste Orcamento OS', %s, %s, 'x', 'atendimento', true)",
        (LOGIN, f"{LOGIN}@exemplo.invalid"))
    yield {"Authorization": f"Bearer {auth.criar_token(LOGIN)}"}
    banco.executar("DELETE FROM atendente WHERE login = %s", (LOGIN,))


class TestORotas:
    def test_o_interruptor_exige_login_e_e_so_de_quem_tem_a_aba_da_numeracao(self, cliente, cab_comum,
                                                                           monkeypatch):
        gravados = []
        monkeypatch.setattr(orcamento_os, "definir", lambda v: gravados.append(v) or v)
        assert cliente.get("/api/config/orcamento-escreve-os").status_code == 401
        assert cliente.put("/api/config/orcamento-escreve-os", json={"ligado": True}).status_code == 401
        assert cliente.get("/api/config/orcamento-escreve-os", headers=cab_comum).status_code == 403
        r = cliente.put("/api/config/orcamento-escreve-os", headers=cab_comum, json={"ligado": True})
        assert r.status_code == 403 and gravados == []

    def test_o_interruptor_le_e_grava(self, cliente, cab, monkeypatch):
        gravados = []
        monkeypatch.setattr(orcamento_os, "ligado", lambda: False)
        monkeypatch.setattr(orcamento_os, "definir", lambda v: gravados.append(v) or v)
        assert cliente.get("/api/config/orcamento-escreve-os", headers=cab).json() == {"ligado": False}
        r = cliente.put("/api/config/orcamento-escreve-os", headers=cab, json={"ligado": True})
        assert r.status_code == 200 and r.json() == {"ligado": True} and gravados == [True]
        assert cliente.put("/api/config/orcamento-escreve-os", headers=cab,
                           json={"ligado": "talvez"}).status_code == 422

    def test_gravar_de_novo_exige_login_e_orcamento_que_exista(self, cliente, cab):
        assert cliente.post(f"/api/orcamentos/1/gravar-na-os").status_code == 401
        assert cliente.post("/api/orcamentos/0/gravar-na-os", headers=cab).status_code == 404

    def test_gravar_de_novo_por_http(self, cliente, cab, ponte):
        chamadas, _ = ponte
        oid, _ = _sentinela([17132], [("INSTALAÇÃO", "un", 1, 23000, None),
                                      ("KM DESLOCAMENTO", "km", 63.8, 6380, None)])
        r = cliente.post(f"/api/orcamentos/{oid}/gravar-na-os", headers=cab)
        assert r.status_code == 200, r.text
        assert r.json()["os"][0]["ok"] is True
        assert chamadas[0][1]["pagamento"] == 230.0 and chamadas[0][1]["km"] == 63.8

    def test_a_tela_de_edicao_sabe_se_o_interruptor_esta_ligado_e_a_os_de_cada_linha(self, cliente, cab,
                                                                                    monkeypatch):
        monkeypatch.setattr(fpsl_ponte, "quadro_do_pagamento", _quadro_vazio)
        monkeypatch.setattr(orcamento_os, "ligado", lambda: True)
        oid, _ = _sentinela([17219, 17220], [("RETIRADA SIMPLES", "un", 1, 7000, [17219])])
        j = cliente.get(f"/api/orcamentos/{oid}/edicao", headers=cab).json()
        assert j["escreve_os"] is True
        assert [int(o) for o in j["orcamento"]["itens"][0]["ordens_os"]] == [17219]
